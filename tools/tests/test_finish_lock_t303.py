r"""T-303: set_key indexes for the per-set steps; `code finish` keeps its sf6.db lock alive while a step runs, lets a waiting
short job in at the step's clean points, and shows a step's lines as they come. Temp databases, fake steps, real processes."""
import datetime, json, os, socket, subprocess, sys, threading, time

import pytest

from shotokan import codefinish as CF
from shotokan import codegate as CG
from shotokan import store
from shotokan.store import lock as L

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# ---------------------------------------------------------------- the indexes

def _set_children(con):
    """Tables whose rows go with their set (REFERENCES sets ON DELETE CASCADE)."""
    return [t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
            if any(r[2] == 'sets' and r[3] == 'set_key' for r in con.execute(f'PRAGMA foreign_key_list("{t}")'))]


def _scans(con, t, sql='SELECT * FROM {t} WHERE set_key = ?'):
    return any(r[3].startswith('SCAN') for r in con.execute('EXPLAIN QUERY PLAN ' + sql.format(t=t), ('K',)))


def test_no_per_set_read_or_delete_scans_a_table(tiny_db):
    con, _ = tiny_db
    kids = _set_children(con)
    assert {'game_stats', 'punish_windows', 'timings', 'events'} <= set(kids)
    assert [t for t in kids + ['press_outcomes', 'combo_routes'] if _scans(con, t)] == []
    assert not _scans(con, 'game_stats', "SELECT * FROM {t} WHERE set_key = ? AND metric IN ('a', 'b')")   # punish.recount


def test_an_older_database_gets_the_indexes(tiny_db, capsys):
    con, p = tiny_db
    idx = [n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'index' AND name IN ('ix_game_stats_set', 'ix_punish_windows_set')")]
    assert len(idx) == 2
    for n in idx: con.execute(f'DROP INDEX {n}')
    v = next(v for v, name, _ in store.migrations() if 't303' in name)
    con.execute(f'PRAGMA user_version = {v - 1}'); con.commit()
    assert _scans(con, 'game_stats')
    capsys.readouterr(); store.ensure(con, p)
    assert '13 of 13 new set_key indexes' in capsys.readouterr().out
    assert not _scans(con, 'game_stats') and store.check(con) == []


# ---------------------------------------------------------------- keeping the lock

@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.delenv(L.SESSION_ENV, raising=False); monkeypatch.delenv(L.YIELD_ENV, raising=False)
    monkeypatch.setattr(L, 'POLL', 0.05)
    p = str(tmp_path / 'sf6.db')
    open(p, 'wb').close()
    yield p
    L._chunks.pop(L.path(p), None)


def _file(db):
    return json.load(open(L.path(db), encoding='utf-8'))


def _put(db, **kw):
    L._write_replace(L.path(db), dict(_file(db), **kw))


def _in(minutes):
    return (L._now() + datetime.timedelta(minutes=minutes)).isoformat()


def _left(db):
    return (datetime.datetime.fromisoformat(_file(db)['expires']) - L._now()).total_seconds() / 60


def _wait_for(cond, secs=20):
    t0 = time.time()
    while time.time() - t0 < secs:
        if cond(): return True
        time.sleep(0.02)
    return False


def _short(label, pid=None):
    return dict(label=label, role='short', pid=pid or os.getpid(), host=socket.gethostname(), since=L._now().isoformat())


def test_renewed_only_when_due_and_only_up_to_the_cap(db):
    L.acquire('fin', db, kind='session', session='fin', hours=4)
    far = L._now() + datetime.timedelta(hours=12)
    assert L._renew_if_due('fin', db, far) == 'held' and 235 < _left(db) <= 240      # a long window isn't touched
    _put(db, expires=_in(30), backup='b.gz')
    assert L._renew_if_due('fin', db, far) == 'renewed' and 115 < _left(db) <= 120
    assert _file(db)['backup'] == 'b.gz'
    _put(db, expires=_in(30))
    assert L._renew_if_due('fin', db, L._now() + datetime.timedelta(minutes=45)) == 'renewed' and _left(db) <= 45
    assert L._renew_if_due('fin', db, L._now() + datetime.timedelta(minutes=10)) == 'capped' and _left(db) > 40


def test_only_the_live_holder_renews(db):
    L.acquire('fin', db, kind='session', session='fin', hours=1)
    _put(db, pid=4, expires=_in(5))                                                   # another process's lock, same label
    assert L._renew_if_due('fin', db, L._now() + datetime.timedelta(hours=9)) == 'lost' and _left(db) <= 5


def test_the_block_keeps_the_lock_and_stops_with_it(db, monkeypatch):
    monkeypatch.setattr(L, 'RENEW_TICK', 0.05)
    L.acquire('fin', db, kind='session', session='fin', hours=1)
    _put(db, expires=_in(-1))                                                         # ran out a minute ago, nobody took it yet
    with L.renewing('fin', db):
        assert _wait_for(lambda: _left(db) > 60)
    _put(db, expires=_in(5)); time.sleep(0.3)
    assert _left(db) <= 5                                                             # after the block nobody renews
    said = []
    with L.renewing('fin', db, say=said.append):
        L.release(db, session='fin')
        assert _wait_for(lambda: said)
    time.sleep(0.2)
    assert len(said) == 1 and 'WARNING' in said[0] and L.status(db) is None           # said once; the lock isn't taken back


# ---------------------------------------------------------------- lending the lock at a step's clean point

@pytest.fixture
def owner():
    """A live process that isn't this one: the `code finish` run that owns the lock."""
    pr = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'])
    yield pr
    pr.kill(); pr.wait()


def _word(db, pid):
    return L.lender_env('fin', db)[L.YIELD_ENV].replace(str(os.getpid()), str(pid), 1)


def _as_step(db, owner_pid, monkeypatch, *waiting):
    """This process is a step of the finish run `fin` that owner_pid runs."""
    L.acquire('fin', db, kind='session', session='fin', hours=1)
    _put(db, pid=owner_pid, waiters=list(waiting))
    monkeypatch.setenv(L.SESSION_ENV, 'fin'); monkeypatch.setenv(L.YIELD_ENV, _word(db, owner_pid))
    monkeypatch.setattr(L, 'CHUNK_SETS', 1)


def _chunk_in_thread(db):
    got = []

    def run():
        try: got.append(L.chunk(db=db))
        except L.Locked as e: got.append(e)
    t = threading.Thread(target=run, daemon=True); t.start()
    return t, got


def test_a_step_lends_the_lock_and_gets_it_back(db, owner, monkeypatch):
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    t, got = _chunk_in_thread(db)
    assert _wait_for(lambda: _file(db)['session'] == 's1')
    time.sleep(0.2)
    assert t.is_alive() and got == []                                                 # the step waits while s1 writes
    L.release(db, session='s1'); t.join(10)
    cur = _file(db)
    assert got == [True] and (cur['session'], cur['pid']) == ('fin', owner.pid) and not cur.get('waiters')


def test_no_lending_without_the_finish_runs_word(db, owner, monkeypatch):
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    monkeypatch.delenv(L.YIELD_ENV)                                                   # inside someone's session: as before
    assert L.chunk(db=db) is False and _file(db)['session'] == 'fin'


def test_the_owner_dies_while_the_lock_is_lent(db, owner, monkeypatch):
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    t, got = _chunk_in_thread(db)
    assert _wait_for(lambda: _file(db)['session'] == 's1')
    owner.kill(); owner.wait(); t.join(10)
    assert got and isinstance(got[0], L.Locked)                                       # the step stops ...
    assert _file(db)['session'] == 's1'                                               # ... the short job keeps its hold ...
    L.release(db, session='s1')
    assert L.status(db) is None                                                       # ... and nothing stays locked after it


def test_the_step_dies_while_the_lock_is_lent(db):
    """The owner (this process) finds its step dead and releases: the lock must not come back to it after the short job."""
    L.acquire('fin', db, kind='session', session='fin', hours=1)
    _put(db, waiters=[_short('s1')])
    code = 'import sys; sys.path.insert(0, sys.argv[1]); from shotokan.store import lock as L; L.CHUNK_SETS = 1; L.chunk(db=sys.argv[2])'
    pr = subprocess.Popen([sys.executable, '-c', code, TOOLS, db], env=dict(os.environ, **{L.SESSION_ENV: 'fin'}, **L.lender_env('fin', db)))
    try:
        assert _wait_for(lambda: _file(db)['session'] == 's1')
    finally:
        pr.kill(); pr.wait()
    assert L._renew_if_due('fin', db, L._now() + datetime.timedelta(hours=9)) == 'lent'   # no false alarm meanwhile
    L.release(db, session='fin')
    assert _file(db)['session'] == 's1'
    L.release(db, session='s1')
    assert L.status(db) is None


def test_the_short_job_dies_while_it_has_the_lock(db, owner, monkeypatch):
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    t, got = _chunk_in_thread(db)
    assert _wait_for(lambda: _file(db)['session'] == 's1')
    _put(db, expires=_in(-1)); t.join(10)                                             # its 10 minutes are over
    assert got == [True] and _file(db)['session'] == 'fin'
    monkeypatch.setenv(L.SESSION_ENV, 's1')
    with pytest.raises(L.Locked): L.assert_held(db)                                   # a late s1 may not write


def test_a_step_left_over_from_a_crashed_run_stops(db, owner, monkeypatch):
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    monkeypatch.setenv(L.YIELD_ENV, _word(db, 4))                                        # the lock is the next run's, same label
    with pytest.raises(L.Locked): L.chunk(db=db)
    assert _file(db)['session'] == 'fin' and _file(db)['pid'] == owner.pid
    L.release(db, session='fin')                                                      # and with the lock gone to someone else
    with pytest.raises(L.Locked): L.chunk(db=db)
    assert _file(db)['session'] == 's1'


def test_the_owner_dies_while_the_step_writes(db, owner, monkeypatch):
    """Not lent: the step stops at its next clean point, keeps its finished sets and frees the lock."""
    _as_step(db, owner.pid, monkeypatch)
    con = store.sqlite3.connect(db); con.execute('CREATE TABLE t (x)'); con.execute('INSERT INTO t VALUES (1)')
    assert L.chunk(con, db) is False
    con.execute('INSERT INTO t VALUES (2)')
    owner.kill(); owner.wait()
    with pytest.raises(L.Locked, match='ended'): L.chunk(con, db)
    con.rollback(); n = con.execute('SELECT COUNT(*) FROM t').fetchone()[0]; con.close()
    assert n == 2 and L.status(db) is None


@pytest.mark.parametrize('how', ['released', 'file deleted'])
def test_a_lock_taken_away_while_lent_is_not_taken_back(db, owner, monkeypatch, how):
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    t, got = _chunk_in_thread(db)
    assert _wait_for(lambda: _file(db)['session'] == 's1')
    if how == 'released':
        L.release(db, session='fin'); L.release(db, session='s1')
    else:
        with L._mutex(L.path(db)): L._remove(L.path(db))
    t.join(10)
    assert got and isinstance(got[0], L.Locked) and L.status(db) is None


def test_a_step_on_another_database_is_left_alone(db, owner, tmp_path, monkeypatch):
    """A lock step that works on a copy: the run's lock says nothing about that file."""
    _as_step(db, owner.pid, monkeypatch, _short('s1'))
    other = str(tmp_path / 'copy.db')
    con = store.sqlite3.connect(other); con.execute('CREATE TABLE t (x)')
    assert L.chunk(con) is False
    con.close()
    assert L.status(other) is None and _file(db)['session'] == 'fin'                  # and s1 isn't let in by it


# ---------------------------------------------------------------- code finish

STEP = r'''import json, os, sys, time
sys.path.insert(0, %(tools)r)
from shotokan.store import lock as L
home = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); db = os.path.join(home, 'history', 'sf6.db')
journal = os.path.join(home, 'journal.txt')
def note(x):
    with open(journal, 'a') as f: f.write(x + '\n')
def wait(cond):
    t0 = time.time()
    while not cond():
        if time.time() - t0 > 20: sys.exit(5)
        time.sleep(0.02)
what = sys.argv[1]
if what == 'say':        # a line without a flush; go on once the test has read it in finish.log
    print('a line from the step')
    wait(lambda: os.path.exists(os.path.join(home, 'seen')))
elif what == 'expiry':   # until the lock's expiry is pushed out
    e = json.load(open(L.path(db)))['expires']
    wait(lambda: json.load(open(L.path(db)))['expires'] > e)
elif what == 'write':    # a long step: writes between clean points until a short job has been in
    L.CHUNK_SETS = 1; L.POLL = 0.05
    for i in range(400):
        note('step in'); time.sleep(0.02); note('step out')
        if L.chunk(db=db): break
    else: sys.exit(6)
    note('step in'); note('step out')
''' % dict(tools=TOOLS)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv(L.SESSION_ENV, raising=False); monkeypatch.delenv(L.YIELD_ENV, raising=False)
    h = str(tmp_path); root = os.path.join(h, 'tools'); folder = os.path.join(h, 'work', 't9')
    for d in (root, folder, os.path.join(h, 'history')): os.makedirs(d)
    with open(os.path.join(root, 'step.py'), 'w', encoding='utf-8') as f: f.write(STEP)
    dbp = os.path.join(h, 'history', 'sf6.db')
    con = store.sqlite3.connect(dbp); con.execute('CREATE TABLE t (x)'); con.commit(); con.close()
    rec = os.path.join(h, 'approved.json'); CG.record('approve', root=root, path=rec)
    return dict(home=h, root=root, rec=rec, db=dbp, folder=folder)


def _finish(e, what, **kw):
    with open(os.path.join(e['folder'], 'after.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(ticket='T-9', steps=[dict(run=f'py tools\\step.py {what}', lock=True)], **kw), f)
    lines = []
    return CF.finish('T-9', folder=e['folder'], home=e['home'], db=e['db'], root=e['root'], path=e['rec'], say=lines.append), lines


def test_finish_log_shows_a_line_while_the_step_runs(home):
    logf = os.path.join(home['folder'], 'finish.log')

    def watch():
        if _wait_for(lambda: os.path.exists(logf) and 'a line from the step' in open(logf, encoding='utf-8').read()):
            open(os.path.join(home['home'], 'seen'), 'w').close()
    t = threading.Thread(target=watch, daemon=True); t.start()
    code, lines = _finish(home, 'say'); t.join(30)
    assert code == 0, lines


def test_finish_renews_its_lock_during_a_step(home, monkeypatch):
    monkeypatch.setattr(L, 'RENEW_TICK', 0.5)
    code, lines = _finish(home, 'expiry', hours=0.5)
    assert code == 0, lines
    assert L.status(home['db']) is None


def test_a_waiting_short_job_gets_in_during_a_finish_step(home):
    """A real short job in another process: it writes while the step waits, never at the same time, and the run goes on."""
    code = ('import sys, time; sys.path.insert(0, sys.argv[1]); from shotokan.store import lock as L\n'
            'while not L.status(sys.argv[2]): time.sleep(0.02)\n'
            'with L.short_job("import", sys.argv[2]):\n'
            '    for x in ("short in", "short out"):\n'
            '        open(sys.argv[3], "a").write(x + "\\n"); time.sleep(0.3)\n')
    journal = os.path.join(home['home'], 'journal.txt')
    pr = subprocess.Popen([sys.executable, '-c', code, TOOLS, home['db'], journal], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        rc, lines = _finish(home, 'write')
        out, _ = pr.communicate(timeout=30)
    finally:
        if pr.poll() is None: pr.kill()
    assert rc == 0 and pr.returncode == 0, (lines, out)
    seq = open(journal).read().split('\n')[:-1]
    assert 'short in' in seq and all(a.split()[0] == b.split()[0] and b.endswith('out') for a, b in zip(seq[::2], seq[1::2])), seq
    assert seq[-1] == 'step out' and seq.index('short out') < len(seq) - 2            # the step wrote on after it
    assert L.status(home['db']) is None
    assert any('handed to import-' in x for x in lines)                               # and the log says why it waited
