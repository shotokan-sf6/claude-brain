"""T-245 stage 1: a queue run does the whole-database steps (baseline, combo sheets, archetypes) once, after its last set;
a run that stops leaves them done or clearly due; the site is never built from half-rebuilt tables; and the per-set queries
don't scan game_stats. Stand-in steps and made-up sets on a temp database."""
import contextlib
import gzip
import json
import os
import sys

import pytest

import paths
from shotokan import globalsteps as GS
from shotokan import store
from shotokan.review import ingest as I
from shotokan.review import queue as Q
from shotokan.store import lock


@pytest.fixture
def db(tiny_db, monkeypatch):
    con, p = tiny_db
    con.close()
    monkeypatch.setattr(paths, 'DB', p)
    return p


@pytest.fixture
def ran(monkeypatch):
    """The three steps replaced by a log of [(step, characters)]."""
    log = []

    def step(name):
        def f(db, d):
            import sqlite3
            with contextlib.closing(sqlite3.connect(db)) as con:
                log.append((name, GS._chars(con, d)))
        return f
    monkeypatch.setattr(GS, 'RUN', {s: step(s) for s in GS.GLOBAL_STEPS})
    return log


@pytest.fixture
def batch(db, ran, monkeypatch, tmp_path):
    """Three sets of one game each; prediction, analyzer, note, captures and reads stand in. `fail` = {set number: exception}."""
    sets = [dict(ids=[f'T245-{n}'], focus='P1-Test', focus_cfn='1', opp=f'P2-{n}', opp_cfn=str(n), fc='Cammy', oc=oc, ranked=True, bt=1,
                 times=[], before='2026-01-02 03:04') for n, oc in ((1, 'Ryu'), (2, 'Ken'), (3, 'Ryu'))]
    f = tmp_path / 'q' / 'sets.json'
    f.parent.mkdir(); f.write_text(json.dumps(sets), encoding='utf-8')
    fail, seen = {}, []
    monkeypatch.setattr(paths, 'HOME', str(tmp_path))
    monkeypatch.setattr(Q, '_predict', lambda s, D, F: (dict(manifest=dict(players=[dict(name=F, mr=1500)])), s['opp']))
    monkeypatch.setattr(Q.FD, 'analyze', lambda *a: None)
    monkeypatch.setattr(Q.FD, 'capture_path', lambda rid: rid)
    monkeypatch.setattr(Q.K, 'gzip_verified', lambda p: p)
    monkeypatch.setattr(Q, '_note_and_grade', lambda *a: ('note', {}, True, 'actual', 'verdict'))
    monkeypatch.setattr(store, 'backup_recent', lambda *a, **k: 'none')
    monkeypatch.setattr(Q, '_reads', lambda D, k: None)

    def ingest(outdir, meta, **kw):
        n = int(meta['set_key'][-1])
        seen.append((n, tuple(kw.get('skip') or ()), GS.read(paths.DB)))
        if n in fail:
            raise fail[n]
        con = store.connect(paths.DB)
        con.execute('INSERT INTO sets (set_key) VALUES (?)', (meta['set_key'],))
        con.execute("INSERT INTO games (replay_id, set_key, p1_char, p2_char) VALUES (?, ?, 'Cammy', ?)", (meta['set_key'], meta['set_key'], sets[n - 1]['oc']))
        con.commit(); con.close()
    monkeypatch.setattr(I, 'ingest', ingest)
    return dict(file=str(f), fail=fail, seen=seen, ran=ran, db=db)


def test_once_after_the_last_set(batch):
    Q._run(batch['file'])
    assert [(n, skip) for n, skip, _ in batch['seen']] == [(n, GS.GLOBAL_STEPS) for n in (1, 2, 3)]   # skipped per set
    assert batch['ran'] == [(s, ['Cammy', 'Ken', 'Ryu']) for s in GS.GLOBAL_STEPS]                    # once, for every character of the batch
    assert GS.read(batch['db']) is None


def test_marker_is_there_before_each_ingest(batch):
    Q._run(batch['file'])
    assert [m['sets'] for _, _, m in batch['seen']] == [['T245-1'], ['T245-1', 'T245-2'], ['T245-1', 'T245-2', 'T245-3']]
    assert all(GS.live(m) for _, _, m in batch['seen'])


@pytest.mark.parametrize('stop', [RuntimeError('boom'), SystemExit('stopped'), KeyboardInterrupt()], ids=['error', 'exit', 'ctrl-c'])
def test_a_stopped_run_still_rebuilds(batch, stop):
    batch['fail'][3] = stop
    with pytest.raises(type(stop)):
        Q._run(batch['file'])
    assert [s for s, _ in batch['ran']] == list(GS.GLOBAL_STEPS) and GS.read(batch['db']) is None


def _killed(db, sets=('T245-9',), chars=('Ken',)):
    """The marker as a killed run leaves it."""
    d = GS.begin(sets, chars, db, label='queue run t245')
    GS._write(dict(d, pid=2 ** 22 + 1), db)   # not a multiple of 4: never a Windows process ID
    assert not GS.live(GS.read(db))


def test_next_run_does_a_killed_runs_rebuild_even_with_nothing_to_ingest(batch):
    Q._run(batch['file']); batch['ran'].clear()
    _killed(batch['db'])
    Q._run(batch['file'])   # every set is in sf6.db: skipped
    assert batch['ran'] == [(s, ['Ken']) for s in GS.GLOBAL_STEPS] and GS.read(batch['db']) is None


def test_failed_step_stays_due_and_is_reported(batch, monkeypatch, capsys):
    good = GS.RUN['combos']
    monkeypatch.setitem(GS.RUN, 'combos', lambda db, d: 1 / 0)
    with pytest.raises(SystemExit) as e:
        Q._run(batch['file'])
    assert 'queue finish' in str(e.value) and 'character_combos are out of date' in capsys.readouterr().out
    assert GS.read(batch['db'])['steps'] == ['combos']            # the other two ran and aren't owed
    assert 'step=combos' in open(os.path.join(os.path.dirname(batch['db']), I.FAILURE_LOG), encoding='utf-8').read()
    monkeypatch.setitem(GS.RUN, 'combos', good); batch['ran'].clear()
    assert Q.finish() is True                                     # by hand, after the fix
    assert [s for s, _ in batch['ran']] == ['combos'] and GS.read(batch['db']) is None


def test_finish_leaves_a_running_batch_alone(db, ran):
    GS.begin(['T245-1'], ['Ryu'], db, 'queue run t245')           # this process: alive
    assert Q.finish() is False and ran == [] and GS.read(db)


def test_marker_goes_stale(db):
    d = GS.begin(['T245-1'], ['Ryu'], db, 'x')
    assert not GS.live(dict(d, touched='2026-01-01T00:00:00'))    # a reused process ID can't keep it live for ever
    assert not GS.live(dict(d, host='another-pc'))


def test_unreadable_marker_means_every_character(db, ran):
    open(GS.path(db), 'w').write('{')
    assert 'could not be read' in GS.text(db)
    assert GS.run(db, say=lambda m: None) == [] and ran == [(s, None) for s in GS.GLOBAL_STEPS] and GS.read(db) is None


def _steps(log):
    def set_(ctx):
        ctx['con'].execute("INSERT INTO sets (set_key) VALUES ('T245-S')"); ctx['key'] = 'T245-S'
    return [('set', set_, True, ''), ('commit', I._commit, True, None)] + [
        (s, lambda ctx, s=s: log.append(s), False, '') for s in GS.GLOBAL_STEPS]


def test_single_ingest_as_before(db, ran, monkeypatch):
    log = []
    monkeypatch.setattr(I, 'STEPS', _steps(log))
    I.ingest('unused', {}, db=db, backup=False, quiet=True)
    assert log == list(GS.GLOBAL_STEPS) and ran == [] and not os.path.exists(GS.path(db))


def test_single_ingest_catches_up_a_killed_batch(db, ran, monkeypatch):
    log = []
    monkeypatch.setattr(I, 'STEPS', _steps(log))
    _killed(db)
    I.ingest('unused', {}, db=db, backup=False, quiet=True)
    assert log == list(GS.GLOBAL_STEPS)
    assert ran == [('combos', ['Ken'])] and GS.read(db) is None   # the other two just ran for the whole database


def test_single_ingest_during_a_batch_leaves_its_marker(db, ran, monkeypatch):
    monkeypatch.setattr(I, 'STEPS', _steps([]))
    GS.begin(['T245-1'], ['Ryu'], db, 'queue run t245')
    I.ingest('unused', {}, db=db, backup=False, quiet=True)
    assert ran == [] and GS.read(db)['sets'] == ['T245-1']


def test_publish_rebuilds_first_or_waits(db, ran, monkeypatch):
    from shotokan import publishing as P
    monkeypatch.setattr(store, 'backup_recent', lambda *a, **k: 'none')
    assert P._due_rebuild() is None
    GS.begin(['T245-1'], ['Ryu'], db, 'queue run t245')           # still running: the hour is skipped
    assert P._due_rebuild()[1] == 0 and P._due_rebuild()[0].startswith('deferred') and ran == []
    _killed(db)
    try:
        assert P._due_rebuild() is None                           # stopped: rebuilt here, then the site is built
        assert [s for s, _ in ran] == list(GS.GLOBAL_STEPS) and GS.read(db) is None
        _killed(db); monkeypatch.setitem(GS.RUN, 'archetypes', lambda db, d: 1 / 0)
        out, code = P._due_rebuild()
        assert code == 1 and out.startswith('failed once-per-batch steps')   # and nothing is built
    finally:
        lock.release(db, force=True)


def test_publish_auto_asks_before_no_changes(db, ran, monkeypatch):
    """The rebuild comes before the 'nothing changed' shortcut and before the build."""
    from shotokan import publishing as P, codegate, publishhold
    monkeypatch.setattr(P, '_cfg', lambda: dict(upload_target='x', admin_host='y'))
    monkeypatch.setattr(codegate, 'status', lambda *a, **k: {}); monkeypatch.setattr(codegate, 'short', lambda s: None)
    monkeypatch.setattr(publishhold, 'text', lambda *a: None)
    monkeypatch.setattr(P, '_load_state', lambda: dict(published=dict(stat='same'))); monkeypatch.setattr(P, 'quick_stat', lambda c: 'same')
    monkeypatch.setattr(P, 'busy', lambda **k: None)
    assert P._auto() == ('no changes', 0)
    GS.begin(['T245-1'], ['Ryu'], db, 'queue run t245')
    out, code = P._auto()
    assert out.startswith('deferred (queue run t245 is ingesting') and code == 0


def test_reads_in_process_start_fresh(db, monkeypatch, tmp_path):
    """quick_review_reads runs in the queue's process: another set's focus player or connection must not carry over."""
    import quick_review_reads as R
    got = []

    def main(p, out, write, only):
        got.append((p, os.path.basename(out), write, only, R.ME)); R.ME = 'P9-Other'; R.SP.CON = 'its own'; print('noise')
    monkeypatch.setattr(R, 'main', main); monkeypatch.setattr(R.SP, 'CON', 'before')
    Q._reads(str(tmp_path), 'K1'); Q._reads(str(tmp_path), 'K2')
    assert got == [(db, 'quick', True, [k], paths.PLAYER) for k in ('K1', 'K2')] and R.SP.CON == 'before'
    monkeypatch.setattr(R, 'main', lambda *a: 1 / 0)
    with pytest.raises(SystemExit, match='quick_review_reads failed'):
        Q._reads(str(tmp_path), 'K3')


# --- the per-set queries ---------------------------------------------------------------------------------------------------

@pytest.fixture
def two_sets(tiny_db):
    con, p = tiny_db
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")
    for k in ('T245A', 'T245B'):
        con.execute("INSERT INTO sets (set_key, played_date) VALUES (?, '2026-01-02')", (k,))
        con.execute("INSERT INTO games (replay_id, set_key, p1_player_id, p2_player_id, p1_char, p2_char, played_time) VALUES (?, ?, 1, 2, 'Cammy', 'Ryu', '10:00')", (k, k))
        con.executemany('INSERT INTO game_stats VALUES (?, ?, 1, ?, ?, ?)', [(k, k, 'Cammy', m, 5) for m in ('cf_games', 'rounds', 'decision_presses')])
    con.commit()
    return con


def _scans(con, fn):
    """The statements fn runs that read all of game_stats."""
    sql = []
    con.set_trace_callback(sql.append)
    try:
        out = fn()
    finally:
        con.set_trace_callback(None)
    q = [s for s in sql if 'game_stats' in s and s.lstrip().upper().startswith(('SELECT', 'DELETE'))]
    assert q
    return out, [s for s in q if any('SCAN game_stats' in r[3] for r in con.execute('EXPLAIN QUERY PLAN ' + s))]


def test_per_set_steps_dont_scan_game_stats(two_sets):
    from shotokan import carry, counterflags, economy, rekka
    con = two_sets
    assert _scans(con, lambda: counterflags.flagged(con, set_key='T245A')) == ({'T245A'}, [])
    assert _scans(con, lambda: carry._rounds(con, 'T245A')) == ({('T245A', 1): 5}, [])
    out, scans = _scans(con, lambda: economy.counters(con, 'T245A'))
    assert not scans and {k[1] for k in out} == {'T245A'} and next(d for k, d in out.items() if k[2] == 1)['set_decision_presses'] == 5
    for fn in (lambda: economy._write(con, {}, 'T245A'), lambda: rekka._write(con, 'T245A', [], {}),
               lambda: carry._write(con, carry._games(con, 'T245A'), [], {})):
        assert _scans(con, fn)[1] == []


def test_deletes_only_touch_the_set(two_sets):
    from shotokan import economy
    con = two_sets
    con.executemany('INSERT INTO game_stats VALUES (?, ?, 1, ?, ?, ?)', [(k, k, 'Cammy', 'econ_drive_spent', 3) for k in ('T245A', 'T245B')])
    economy._write(con, {}, 'T245A')
    assert [r[0] for r in con.execute("SELECT set_key FROM game_stats WHERE metric = 'econ_drive_spent'")] == ['T245B']


def test_history_reads_the_times_once(two_sets):
    import shared_core_db as D
    con = two_sets; sql = []
    con.execute("UPDATE games SET played_time = '2026-01-02 12:00' WHERE set_key = 'T245A'")
    con.execute('UPDATE sets SET focus_player_id = 1, opp_player_id = 2')
    con.set_trace_callback(sql.append)
    h = D.history(con, 'P2-Test', 'Ryu', 'P1-Test', 'Cammy', '2026-01-02 18:00')
    con.set_trace_callback(None)
    assert [r['set_key'] for r in h['vs_player']] == ['T245B', 'T245A']                           # played order, HH:MM and full times
    assert [r['set_key'] for r in D.history(con, 'P2-Test', 'Ryu', 'P1-Test', 'Cammy', '2026-01-02 11:00')['vs_player']] == ['T245B']
    assert sum('played_time' in s for s in sql) == 1


def test_capture_info_without_the_whole_capture(tmp_path, monkeypatch):
    import shared_core_blind_manifest as BM
    import shared_core_db as D
    info = dict(battle_type=1, p1_cfn_id=1, p2_cfn_id=2, p1_name='P1-Test', p2_name='P2-テスト', p1_mr=1500, p2_mr=1600)
    p = str(tmp_path / 'c.json.gz')
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        json.dump(dict(frames=[], info=info), f, ensure_ascii=False)
    assert D.load_info(p) == info
    reads = []
    monkeypatch.setattr(BM, 'load_info', lambda x: reads.append(x) or D.load_info(x))
    assert [x['name'] for x in BM.manifest([p])['players']] == ['P1-Test', 'P2-テスト'] and reads == [p]   # one capture: read once
    old = str(tmp_path / 'old.json')                                                                       # no battle_type: the whole file
    json.dump(dict(info=dict(p1_name='x')), open(old, 'w'))
    assert D.load_info(old) == dict(p1_name='x')


def test_battle_logs_read_again_only_when_changed(tmp_path, monkeypatch):
    import shared_core_db as D
    (tmp_path / 'batch').mkdir(); f = tmp_path / 'batch' / 'x_replays.json'
    monkeypatch.setattr(D, '__file__', str(tmp_path / 'shared_core_db.py')); monkeypatch.setattr(D, '_VERSIONS', {})
    f.write_text(json.dumps([dict(replay_id='T245A', battle_version=7)]))
    assert D.battle_versions(['T245A', 'T245B']) == dict(T245A=7)
    n = []; real = json.load
    monkeypatch.setattr(D.json, 'load', lambda fh: n.append(1) or real(fh))
    assert D.battle_versions(['T245A']) == dict(T245A=7) and n == []
    f.write_text(json.dumps([dict(replay_id='T245A', battle_version=7), dict(replay_id='T245B', battle_version=8)]))
    assert D.battle_versions(['T245B']) == dict(T245B=8) and n == [1]


def test_marker_write_waits_for_a_reader(tmp_path, monkeypatch):
    """Windows refuses os.replace while another process has the marker open: try again, don't stop the batch."""
    from shotokan import globalsteps as GS
    real, calls = os.replace, []
    def busy(a, b):
        calls.append(1)
        if len(calls) < 3: raise PermissionError(13, 'in use')
        return real(a, b)
    monkeypatch.setattr(GS.os, 'replace', busy); monkeypatch.setattr(GS.time, 'sleep', lambda s: None)
    db = str(tmp_path / 'x.db'); GS._write({'sets': ['A']}, db)
    assert len(calls) == 3 and json.load(open(GS.path(db), encoding='utf-8')) == {'sets': ['A']}


def test_failed_reads_release_their_connection(tmp_path, monkeypatch):
    """A failed reads step must not keep its open write alive: the rebuild right after it would find sf6.db locked."""
    import sqlite3, pytest
    from shotokan.review import queue as Q
    import quick_review_reads as R
    db = str(tmp_path / 'x.db'); c = sqlite3.connect(db); c.execute('create table t(a)'); c.commit(); c.close()
    def boom(*a, **k):
        con = sqlite3.connect(db); con.execute('insert into t values(1)'); raise RuntimeError('reads broke')
    monkeypatch.setattr(R, 'main', boom)
    try:
        Q._reads(str(tmp_path), 'K')
    except SystemExit as e:
        assert 'reads broke' in str(e)
        c = sqlite3.connect(db, timeout=0.2); c.execute('insert into t values(2)'); c.commit(); c.close()
    else:
        pytest.fail('no exit')
