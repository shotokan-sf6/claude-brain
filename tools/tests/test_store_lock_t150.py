"""Chunked locks, the wait list, short holds and one backup per lock window (T-150, shog 2026-12-19).

The lock file's wait list hands the lock over on release (short jobs first, then the long job that yielded, then waiting
long jobs); a short hold is capped at 10 minutes; a long job's chunk() lets a waiting short job in every 25 sets and gets
the lock back before a second long job; the first full backup in a lock window is the window's backup. Temp databases and
fake wait entries only (a waiter is any live process: this test's own pid, or a child that waits for real)."""
import datetime
import json
import os
import subprocess
import sys
import threading
import time

import pytest

from shotokan import store
from shotokan.store import lock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.fixture
def db(tmp_path):
    p = str(tmp_path / 'sf6.db')
    open(p, 'wb').close()
    yield p
    lock._held.pop(lock.path(p), None)
    lock._chunks.pop(lock.path(p), None)
    for f in (lock.path(p), lock.path(p) + '.mu', lock.path(p) + '.ended', lock.path(p) + '.log'):
        if os.path.exists(f):
            os.remove(f)


def _dead_pid():
    pr = subprocess.Popen([sys.executable, '-c', 'pass']); pr.wait()
    return pr.pid


def _waiter(label, role, pid=None, since=None, **kw):
    return dict(label=label, role=role, pid=pid or os.getpid(), host=__import__('socket').gethostname(),
                since=since or datetime.datetime.now().isoformat(timespec='milliseconds'), **kw)


def _add_waiters(db, *ws):
    cur = json.load(open(lock.path(db), encoding='utf-8'))
    cur['waiters'] = (cur.get('waiters') or []) + list(ws)
    json.dump(cur, open(lock.path(db), 'w', encoding='utf-8'))


def _wait_for(cond, secs=10):
    t0 = time.time()
    while time.time() - t0 < secs:
        if cond():
            return True
        time.sleep(0.05)
    return False


# ---------------------------------------------------------------- the wait list and hand-over

def test_release_hands_over_in_order(db):
    """Release gives the lock to the first short waiter (not the earlier long one); a dead waiter is skipped."""
    lock.acquire('batch', db, kind='session', session='batch', hours=1)
    _add_waiters(db, _waiter('long-b', 'long', since='2026-01-01T00:00:00.000', hours=2),
                 _waiter('short-dead', 'short', pid=_dead_pid(), since='2026-01-01T00:00:01.000'),
                 _waiter('short-c', 'short', since='2026-01-01T00:00:02.000'))
    lock.release(db, session='batch')
    cur = lock.status(db)
    assert cur['session'] == 'short-c' and cur['short'] and cur['live']
    assert [w['label'] for w in cur['waiters']] == ['long-b']       # the dead waiter is gone, the long one still waits
    lock.release(db, session='short-c')
    cur = lock.status(db)
    assert cur['session'] == 'long-b' and not cur.get('short') and not cur.get('waiters')
    lock.release(db, session='long-b')
    assert lock.status(db) is None                                  # nobody waits: the file goes


def test_refused_writer_is_told_about_short_wait(db):
    lock.acquire('batch', db, kind='session', session='batch', hours=1)
    with pytest.raises(lock.Locked, match='--short --wait'):
        lock.acquire('a writer', db)


def test_wait_blocks_until_handed_over(db):
    """A real waiter in another process: `acquire(short=True, wait=True)` joins the list, blocks, and gets the lock on
    release; it then holds a 10-minute short session."""
    lock.acquire('batch', db, kind='session', session='batch', hours=1)
    code = ('import sys, json; sys.path.insert(0, sys.argv[1]); from shotokan.store import lock; '
            'i = lock.acquire("short-x", sys.argv[2], kind="session", short=True, wait=True, timeout=30); print(json.dumps(i))')
    pr = subprocess.Popen([sys.executable, '-c', code, TOOLS, db], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          env=dict(os.environ, PYTHONPATH=TOOLS))
    try:
        assert _wait_for(lambda: any(w['label'] == 'short-x' for w in (lock.status(db) or {}).get('waiters') or []), 20)
        assert lock.status(db)['session'] == 'batch'                # still the batch's while it waits
        lock.release(db, session='batch')
        out, err = pr.communicate(timeout=30)
    finally:
        if pr.poll() is None: pr.kill()
    assert pr.returncode == 0, err
    got = json.loads(out.strip().splitlines()[-1])
    assert got['session'] == 'short-x' and got['short']
    assert lock.status(db)['session'] == 'short-x'


def test_wait_times_out_and_leaves_the_list(db):
    lock.acquire('batch', db, kind='session', session='batch', hours=1)
    code = ('import sys; sys.path.insert(0, sys.argv[1]); from shotokan.store import lock\n'
            'try:\n    lock.acquire("short-y", sys.argv[2], kind="session", short=True, wait=True, timeout=1)\n'
            'except lock.Locked as e:\n    print("gave up")\n')
    out = subprocess.run([sys.executable, '-c', code, TOOLS, db], capture_output=True, text=True, timeout=60)
    assert 'gave up' in out.stdout, out.stderr
    assert not lock.status(db).get('waiters')


# ---------------------------------------------------------------- the short-hold cap

def test_short_hold_is_capped(db):
    info = lock.acquire('short-a', db, kind='session', session='short-a', short=True, hours=6)   # --hours is ignored
    span = datetime.datetime.fromisoformat(info['expires']) - datetime.datetime.fromisoformat(info['started'])
    assert span == datetime.timedelta(minutes=lock.SHORT_MINUTES)
    with pytest.raises(lock.Locked, match='capped'):
        lock.renew('short-a', 1, db)


def test_expired_short_hold_warns_and_passes_on(db):
    lock.acquire('short-a', db, kind='session', session='short-a', short=True)
    cur = json.load(open(lock.path(db), encoding='utf-8'))
    cur['expires'] = (datetime.datetime.now() - datetime.timedelta(minutes=3)).replace(microsecond=0).isoformat()
    cur['waiters'] = [_waiter('short-b', 'short')]
    json.dump(cur, open(lock.path(db), 'w', encoding='utf-8'))
    assert 'over the 10-min short cap' in lock.describe(lock.status(db))
    with pytest.raises(lock.Locked):          # a writer finds it expired: it goes to the waiter, not to the writer
        lock.acquire('late writer', db)
    assert lock.status(db)['session'] == 'short-b'


# ---------------------------------------------------------------- chunk release

def test_chunk_yields_to_a_short_job_and_resumes_before_a_long_one(db, monkeypatch):
    """The batch's chunk() does nothing for 24 sets; at the 25th it commits and hands the lock to the waiting short job,
    blocks, and gets it back when the short job releases, ahead of a second long job that waited first."""
    monkeypatch.setattr(lock, 'POLL', 0.05)
    lock.acquire('batch', db, kind='session', session='batch', hours=1, bind_pid=True)
    _add_waiters(db, _waiter('long-b', 'long', since='2026-01-01T00:00:00.000', hours=1),
                 _waiter('short-c', 'short', since='2026-01-01T00:00:01.000'))

    class Con:
        commits = 0
        def commit(self): Con.commits += 1
    con = Con()
    assert not any(lock.chunk(con, db) for _ in range(lock.CHUNK_SETS - 1))
    assert Con.commits == 0 and lock.status(db)['session'] == 'batch'
    res = {}
    t = threading.Thread(target=lambda: res.setdefault('y', lock.chunk(con, db)))
    t.start()
    assert _wait_for(lambda: (lock.status(db) or {}).get('session') == 'short-c')
    roles = sorted(w['role'] for w in lock.status(db)['waiters'])
    assert roles == ['long', 'resume'] and t.is_alive()             # the batch waits to resume
    lock.release(db, session='short-c')
    t.join(10)
    assert res.get('y') is True and Con.commits == 1
    cur = lock.status(db)
    assert cur['session'] == 'batch' and cur.get('bind_pid') == os.getpid()   # the batch's own lock, not long-b's
    assert [w['label'] for w in cur['waiters']] == ['long-b']
    lock.release(db, session='batch')
    assert lock.status(db)['session'] == 'long-b'                   # the second long job got it when the batch ended


def test_chunk_keeps_the_lock_when_nobody_waits(db):
    lock.acquire('batch', db, kind='session', session='batch', hours=1, bind_pid=True)
    assert not any(lock.chunk(db=db) for _ in range(lock.CHUNK_SETS * 2))
    assert lock.status(db)['session'] == 'batch'


def test_chunk_never_yields_someone_elses_session(db, monkeypatch):
    """A writer inside a coordinator's session (SHOTOKAN_SESSION) doesn't give that session away."""
    info = lock.acquire('coord', db, kind='session', session='coord', hours=1)
    cur = json.load(open(lock.path(db), encoding='utf-8')); cur['pid'] = _dead_pid()   # created by an exited CLI process
    json.dump(cur, open(lock.path(db), 'w', encoding='utf-8'))
    _add_waiters(db, _waiter('short-c', 'short'))
    monkeypatch.setenv(lock.SESSION_ENV, 'coord')
    assert not lock.yield_to_short(db)
    assert lock.status(db)['session'] == 'coord'


# ---------------------------------------------------------------- one full backup per lock window

@pytest.fixture
def real_db(tiny_db):
    con, p = tiny_db
    lock.release(p, force=True)   # tiny_db's store.connect held the process lock; each test takes the lock it needs
    yield con, p


def _backups(p):
    return sorted(f for f in os.listdir(os.path.dirname(p)) if '.bak-' in f and f.endswith('.gz') and 'migrate' not in f)


def test_backup_once_per_window(real_db):
    """In one window the first backup stands, even after writes (a chain's later steps, a batch after a chunk boundary)."""
    con, p = real_db
    lock.acquire('batch', p, kind='session', session='batch', hours=1, bind_pid=True)
    b1 = store.backup_recent(p, 'batch-start')
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T150-A', '2026-12-19')"); con.commit()
    assert store.backup_recent(p, 'later-step') == b1
    assert lock.status(p)['backup'] == b1                           # recorded in the lock file: child processes see it
    assert len(_backups(p)) == 1
    lock.release(p, session='batch')
    lock.acquire('next', p, kind='session', session='next', hours=1, bind_pid=True)   # a new window backs up again
    assert store.backup_recent(p, 'next-window') != b1
    lock.release(p, session='next')


def test_child_in_session_reuses_the_window_backup(real_db, monkeypatch):
    con, p = real_db
    lock.acquire('batch', p, kind='session', session='batch', hours=1, bind_pid=True)
    b1 = store.backup_recent(p, 'batch-start')
    cur = json.load(open(lock.path(p), encoding='utf-8')); cur['pid'] = cur['bind_pid'] = _dead_pid() + 0
    cur.pop('bind_pid')   # as a child process sees it: the session isn't its own
    json.dump(cur, open(lock.path(p), 'w', encoding='utf-8'))
    monkeypatch.setenv(lock.SESSION_ENV, 'batch')
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T150-B', '2026-12-19')"); con.commit()
    assert store.backup_recent(p, 'child') == b1


def test_short_jobs_take_no_full_backup(real_db):
    con, p = real_db
    assert store.backup_recent(p, 'ingest', short=True) is None     # a single-set ingest, any window
    lock.acquire('short-a', p, kind='session', session='short-a', short=True)
    assert store.backup_recent(p, 'in-short-hold') is None
    assert _backups(p) == []
    lock.release(p, session='short-a')


# ---------------------------------------------------------------- the CLI

def test_cli_short_hold_status_and_prune_dry_run(capsys):
    """`db lock acquire LABEL --short`, `db lock status` (short cap shown), `db lock release LABEL`, and `db prune-backups`
    without --apply (nothing deleted). On the tests' temp paths.DB (conftest), never the live database."""
    import paths
    from shotokan import cli
    fake = [paths.DB + f'.bak-2026-01-0{i}-x.gz' for i in range(2, 7)]   # the 3rd is outside the rule (Jan 2 is the month's first, 4-6 the newest 3)
    for f in fake:
        open(f, 'wb').write(b'x')
    try:
        cli.main(['db', 'lock', 'acquire', 't150-cli', '--short'])
        cli.main(['db', 'lock', 'status'])
        out = capsys.readouterr().out
        assert 'sf6.db short lock: t150-cli' in out and 'min left of the 10-min short cap' in out
        cli.main(['db', 'lock', 'release', 't150-cli'])
        assert lock.status(paths.DB) is None
        cli.main(['db', 'prune-backups'])
        out = capsys.readouterr().out
        assert 'would delete 1' in out and os.path.exists(paths.DB + '.bak-2026-01-03-x.gz')
        assert 'only after the first --apply' in out
    finally:
        for f in fake:
            if os.path.exists(f): os.remove(f)
        if lock.status(paths.DB): lock.release(paths.DB, force=True)


# ---------------------------------------------------------------- checker fixes (T-150 review)

def test_mutex_excludes_another_process_and_reuses_a_leftover_file(db):
    """The mutex is an OS lock: a second process waits while it is held; an old .mu file left behind doesn't block."""
    m = lock.path(db) + '.mu'
    open(m, 'w').write('left by a crash')
    os.utime(m, (1, 1))
    code = ('import sys, time; sys.path.insert(0, sys.argv[1]); from shotokan.store import lock\n'
            'with lock._mutex(lock.path(sys.argv[2])):\n    print("in", flush=True); time.sleep(1.5)\n')
    pr = subprocess.Popen([sys.executable, '-c', code, TOOLS, db], stdout=subprocess.PIPE, text=True)
    try:
        assert pr.stdout.readline().strip() == 'in'
        t0 = time.time()
        with lock._mutex(lock.path(db)):
            waited = time.time() - t0
        assert waited > 0.8                       # it waited for the child's hold
    finally:
        pr.wait(20)
    with lock._mutex(lock.path(db)):              # re-entrant within a thread
        with lock._mutex(lock.path(db)):
            pass


def test_expired_short_hold_writers_are_refused(db, monkeypatch, capsys):
    """A writer under a short hold that ran out is refused at store.connect / acquire and at commit points (assert_held),
    whether the file was handed on, moved aside or released; the reclaim is logged loudly."""
    lock.acquire('rev-x', db, kind='session', session='rev-x', short=True)
    cur = json.load(open(lock.path(db), encoding='utf-8'))
    cur['expires'] = (datetime.datetime.now() - datetime.timedelta(minutes=1)).replace(microsecond=0).isoformat()
    json.dump(cur, open(lock.path(db), 'w', encoding='utf-8'))
    monkeypatch.setenv(lock.SESSION_ENV, 'rev-x')
    with pytest.raises(lock.Locked, match='short hold rev-x is over'):
        lock.assert_held(db)                      # past its cap, still in the file
    with pytest.raises(lock.Locked, match='short hold rev-x is over'):
        lock.acquire('late write', db)            # store.connect's path: no fresh process lock for it
    assert lock.status(db) is None or lock.status(db)['session'] != 'rev-x'
    assert 'ran past its 10-min cap' in capsys.readouterr().err
    assert 'rev-x' in open(lock.path(db) + '.log', encoding='utf-8').read()
    with pytest.raises(lock.Locked):
        lock.assert_held(db)                      # and later, with the file gone
    monkeypatch.delenv(lock.SESSION_ENV)
    lock.acquire('rev-x', db, kind='session', session='rev-x', short=True)   # the same label queued again works
    monkeypatch.setenv(lock.SESSION_ENV, 'rev-x')
    lock.assert_held(db)
    lock.release(db, session='rev-x')
    with pytest.raises(lock.Locked, match='released'):
        lock.assert_held(db)                      # released: its writers stop too


def test_handed_on_short_hold_cannot_write(db, monkeypatch):
    lock.acquire('rev-y', db, kind='session', session='rev-y', short=True)
    cur = json.load(open(lock.path(db), encoding='utf-8'))
    cur['expires'] = (datetime.datetime.now() - datetime.timedelta(minutes=1)).replace(microsecond=0).isoformat()
    cur['waiters'] = [_waiter('batch-b', 'long', hours=1)]
    json.dump(cur, open(lock.path(db), 'w', encoding='utf-8'))
    monkeypatch.setenv(lock.SESSION_ENV, 'rev-y')
    with pytest.raises(lock.Locked):
        lock.acquire('late write', db)
    assert lock.status(db)['session'] == 'batch-b'   # reclaimed and handed on, not to the late writer
    with pytest.raises(lock.Locked):
        lock.chunk(db=db, sets=lock.CHUNK_SETS)       # a chunk point stops it too


def test_resumed_batch_is_not_born_stale():
    holder = dict(kind='session', owner='batch', session='batch', pid=os.getpid(), started='2026-12-19T08:00:00',
                  expires='2026-12-19T08:05:00', bind_pid=os.getpid())
    info = lock._grant(_waiter('batch', 'resume', holder=holder), [])
    left = datetime.datetime.fromisoformat(info['expires']) - datetime.datetime.now()
    assert left > datetime.timedelta(minutes=lock.SHORT_MINUTES - 1)
    far = dict(holder, expires=(datetime.datetime.now() + datetime.timedelta(hours=5)).replace(microsecond=0).isoformat())
    assert lock._grant(_waiter('batch', 'resume', holder=far), [])['expires'] == far['expires']   # a later expiry is kept


def test_busy_lock_file_is_retried_on_create_and_remove(db, monkeypatch):
    """Windows: a reader holding the lock file open makes create / delete raise PermissionError once; the lock retries
    instead of failing release or acquire (checker, T-150)."""
    real_open, real_remove = os.open, os.remove
    hits = {'open': 0, 'remove': 0}

    def flaky_open(path, *a, **k):
        if path == lock.path(db) and not hits['open']:
            hits['open'] += 1; raise PermissionError('in use')
        return real_open(path, *a, **k)

    def flaky_remove(path):
        if path == lock.path(db) and not hits['remove']:
            hits['remove'] += 1; raise PermissionError('in use')
        return real_remove(path)
    monkeypatch.setattr(lock.os, 'open', flaky_open)
    monkeypatch.setattr(lock.os, 'remove', flaky_remove)
    lock.acquire('flaky', db, kind='session', session='flaky', hours=1)
    assert lock.status(db)['session'] == 'flaky'
    lock.release(db, session='flaky')
    assert lock.status(db) is None and hits == {'open': 1, 'remove': 1}
