"""Single-set writers queue as short jobs by themselves (T-151, shog 2026-12-19; T-150 E3).

Before T-151 a review ingest, a prediction store or `shared_core_db.py ingest` was refused (Locked) while a batch held
sf6.db. Now they join the lock file's wait list as a short job, wait (up to 15 min by default) for the batch's next chunk
boundary, write inside a short hold and hand the lock back. Inside a session (SHOTOKAN_SESSION) they never re-queue; with
sf6.db free they take the process lock as before. A child process plays the batch (a session lock, chunk() in a loop);
tiny_db temp databases and stand-in ingest steps only."""
import json
import os
import subprocess
import sys
import time

import pytest

from shotokan.review import ingest as I
from shotokan.store import lock

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BATCH = 'batch-t151'

# The batch: holds a long session lock (as a queue run does) and calls chunk() every 50 ms; chunk() hands the lock to a
# waiting short job every 3 calls and blocks until it comes back. Stops after argv[3] yields (or 60 s), then releases.
BATCH_CODE = r'''
import json, sys, time
sys.path.insert(0, sys.argv[1])
from shotokan.store import lock
db, want = sys.argv[2], int(sys.argv[3])
lock.POLL = 0.05; lock.CHUNK_SETS = 3
lock.acquire("%s", db, kind="session", session="%s", hours=1, bind_pid=True)
print("held", flush=True)
yields, t0 = 0, time.time()
while yields < want and time.time() - t0 < 60:
    time.sleep(0.05)
    if lock.chunk(db=db):
        yields += 1
        print("resumed " + json.dumps(lock.status(db).get("session")), flush=True)
lock.release(db, session="%s")
print("done", flush=True)
''' % (BATCH, BATCH, BATCH)


@pytest.fixture
def db(tiny_db, monkeypatch):
    con, p = tiny_db
    con.close()
    lock.release(p, force=True)   # tiny_db's store.connect held this process's lock; the batch child takes it
    lock._held.pop(lock.path(p), None)
    monkeypatch.setattr(lock, 'POLL', 0.05)
    monkeypatch.delenv(lock.SESSION_ENV, raising=False)
    yield p
    lock._held.pop(lock.path(p), None)
    if lock.status(p):
        lock.release(p, force=True)


def _batch(db, yields=1):
    pr = subprocess.Popen([sys.executable, '-c', BATCH_CODE, TOOLS, db, str(yields)], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, env=dict(os.environ, PYTHONPATH=TOOLS))
    assert pr.stdout.readline().strip() == 'held', pr.stderr.read()
    return pr


def _finish(pr):
    try:
        out, err = pr.communicate(timeout=60)
    finally:
        if pr.poll() is None:
            pr.kill()
    assert pr.returncode == 0, err
    return out


def _stand_in_steps(monkeypatch, seen):
    def _set(ctx):
        cur = lock.status(ctx['db'])
        seen.append(dict(session=cur and cur.get('session'), short=cur and cur.get('short'), env=os.environ.get(lock.SESSION_ENV)))
        ctx['con'].execute("INSERT INTO sets (set_key, played_date) VALUES ('T151SET', '2026-12-20')")
        ctx['key'] = 'T151SET'
        return 'set'

    def _late(ctx):
        ctx['con'].execute("INSERT INTO settings (key, value) VALUES ('t151-late', 'x')")
        return 'late'
    monkeypatch.setattr(I, 'STEPS', [('set', _set, True, ''), ('commit', I._commit, True, None), ('late', _late, False, '')])


def _rows(db, sql):
    import sqlite3
    con = sqlite3.connect(db)
    try:
        return con.execute(sql).fetchall()
    finally:
        con.close()


def test_ingest_waits_for_the_batch_and_writes_after_a_chunk_yield(db, monkeypatch, capsys):
    """The batch holds sf6.db; the ingest queues, gets a short hold at the batch's chunk boundary, writes every step under
    it and hands the lock back (old code: refused at once with Locked)."""
    seen = []
    _stand_in_steps(monkeypatch, seen)
    pr = _batch(db)
    try:
        assert I.ingest('unused', {}, db=db, quiet=True) == 'T151SET'
    finally:
        out = _finish(pr)
    assert seen and seen[0]['short'] and seen[0]['session'] == seen[0]['env'] != BATCH   # written in its own short hold
    assert _rows(db, "SELECT set_key FROM sets") == [('T151SET',)]
    assert _rows(db, "SELECT key FROM settings WHERE key = 't151-late'") == [('t151-late',)]   # after `commit` too
    assert f'resumed "{BATCH}"' in out and 'done' in out                # the batch got its own lock back
    err = capsys.readouterr().err
    assert 'queued as short job' in err and 'waiting for the sf6.db lock' in err and 'waits up to 15 min' in err
    assert os.environ.get(lock.SESSION_ENV) is None                     # the session env goes with the hold
    assert lock.status(db) is None                                      # the batch released at its end: nothing left


def test_prediction_store_waits_for_the_batch(db, tmp_path, monkeypatch):
    from shotokan.review import folder as FD
    pr = _batch(db)
    try:
        pid = FD.predict(str(tmp_path), dict(replays=['T151A', 'T151B'], written_at='2026-12-20T01:00:00', winner='P1'), db=db)
    finally:
        out = _finish(pr)
    assert pid and _rows(db, 'SELECT replay_ids FROM predictions') == [('T151A,T151B',)]
    assert f'resumed "{BATCH}"' in out
    assert json.load(open(tmp_path / 'prediction.json', encoding='utf-8'))['winner'] == 'P1'


def test_shared_core_db_ingest_waits_in_a_child_process(db, tmp_path):
    """`shared_core_db.py ingest DB OUT META` as its own process (stand-in steps): it queued behind the batch and wrote."""
    code = r'''
import os, runpy, sys
tools = sys.argv[1]
sys.path.insert(0, tools)
from shotokan.review import ingest as I
from shotokan.store import lock
lock.POLL = 0.05
def _set(ctx):
    ctx['con'].execute("INSERT INTO sets (set_key, played_date, note) VALUES ('T151CLI', '2026-12-20', ?)",
                       (lock.status(ctx['db']).get('session'),))
    ctx['key'] = 'T151CLI'; return 'set'
I.STEPS = [('set', _set, True, ''), ('commit', I._commit, True, None)]
sys.argv = ['shared_core_db.py', 'ingest', sys.argv[2], 'unused', sys.argv[3]]
runpy.run_path(os.path.join(tools, 'shared_core_db.py'), run_name='__main__')
'''
    meta = tmp_path / 'meta.json'
    meta.write_text('{}', encoding='utf-8')
    pr = _batch(db)
    try:
        r = subprocess.run([sys.executable, '-c', code, TOOLS, db, str(meta)], capture_output=True, text=True, timeout=90,
                           env=dict(os.environ, PYTHONPATH=TOOLS))
    finally:
        out = _finish(pr)
    assert r.returncode == 0, r.stderr
    assert 'queued as short job' in r.stderr
    (note,), = _rows(db, "SELECT note FROM sets WHERE set_key = 'T151CLI'")
    assert note.startswith('shared_core_db-ingest-')                    # the short hold it wrote under
    assert f'resumed "{BATCH}"' in out


def test_wait_times_out_and_leaves_the_list(db, monkeypatch):
    """A batch that never reaches a chunk boundary: the ingest gives up after its wait (SHOTOKAN_LOCK_WAIT), leaves the
    wait list, writes nothing."""
    seen = []
    _stand_in_steps(monkeypatch, seen)
    lock.acquire('coord', db, kind='session', session='coord', hours=1)   # someone's claim (no chunk points)
    cur = json.load(open(lock.path(db), encoding='utf-8'))
    pr = subprocess.Popen([sys.executable, '-c', 'pass']); pr.wait()
    cur['pid'] = pr.pid                                                 # created by a CLI process that has exited
    json.dump(cur, open(lock.path(db), 'w', encoding='utf-8'))
    monkeypatch.setenv('SHOTOKAN_LOCK_WAIT', '0.02')                         # 1.2 s
    t0 = time.time()
    with pytest.raises(lock.Locked, match='gave up'):
        I.ingest('unused', {}, db=db, quiet=True)
    assert time.time() - t0 < 30
    assert not seen and _rows(db, 'SELECT COUNT(*) FROM sets') == [(0,)]
    st = lock.status(db)
    assert st['session'] == 'coord' and not st.get('waiters')
    assert os.environ.get(lock.SESSION_ENV) is None


def test_inside_a_session_it_never_requeues(db, monkeypatch):
    """SHOTOKAN_SESSION names the session that holds sf6.db: the ingest writes under it, no wait entry, no short hold.
    Naming a session that doesn't hold it: refused at once, as before (no queueing)."""
    seen = []
    _stand_in_steps(monkeypatch, seen)
    lock.acquire('coord', db, kind='session', session='coord', hours=1)
    monkeypatch.setenv(lock.SESSION_ENV, 'coord')
    assert I.ingest('unused', {}, db=db, quiet=True) == 'T151SET'
    assert seen[0]['session'] == 'coord' and not seen[0]['short']
    st = lock.status(db)
    assert st['session'] == 'coord' and not st.get('waiters')
    monkeypatch.setenv(lock.SESSION_ENV, 'another-session')
    with pytest.raises(lock.Locked):
        I.ingest('unused', {}, db=db, quiet=True)
    assert not lock.status(db).get('waiters')
    monkeypatch.delenv(lock.SESSION_ENV)
    lock.release(db, session='coord')


def test_free_database_takes_the_process_lock_as_before(db, monkeypatch):
    seen = []
    _stand_in_steps(monkeypatch, seen)
    assert I.ingest('unused', {}, db=db, quiet=True) == 'T151SET'
    st = lock.status(db)
    assert st['kind'] == 'process' and st['pid'] == os.getpid() and not st.get('short')   # held to the end of the process
    assert seen[0]['env'] is None and not seen[0]['short']
