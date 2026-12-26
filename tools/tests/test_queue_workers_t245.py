"""T-245 stage 2: `queue run --workers N`. Workers only analyze sets whose blind prediction is stored; this process predicts
and ingests in set order, so the tables are the ones a one-at-a-time run gives. Made-up captures (fixtures\\drive_lens.json
with other names and IDs) go through the real analyzer, ingest and worker processes."""
import collections as C
import contextlib
import json
import os
import shutil
import sqlite3
import time
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool

import pytest

import paths
from shotokan import capturefacts as CF
from shotokan import globalsteps as GS
from shotokan import store
from shotokan.capturefacts import quick_set
from shotokan.review import folder as FD
from shotokan.review import queue as Q

CLOCK = {'ingested_at', 'reviewed_at', 'updated', 'updated_at', 'done_at', 'stored_at', 'written_at', 'graded_at', 'built_at', 'queued_at', 'code_version', 'first_seen',
         'last_seen'}


@pytest.fixture
def batch(tmp_path, monkeypatch, capture_path):
    """make(name) -> a fresh database; .file: sets.json of five sets by one focus player: P2-A, P2-B, P2-C, P2-A again
    (later the same day), P2-D."""
    cap = json.load(open(capture_path, encoding='utf-8'))
    os.makedirs(paths.REPLAYS, exist_ok=True)
    monkeypatch.setattr(paths, 'HOME', str(tmp_path))
    monkeypatch.setattr(store, 'backup_recent', lambda *a, **k: 'none')
    monkeypatch.setattr(GS, 'RUN', {s: (lambda db, d: None) for s in GS.GLOBAL_STEPS})
    sets, made = [], []
    for n, (opp, cfn, games) in enumerate((('P2-A', '21', 2), ('P2-B', '22', 1), ('P2-C', '23', 1), ('P2-A', '21', 1), ('P2-D', '24', 1)), 1):
        ids = []
        for g in range(1, games + 1):
            rid = f'T245W{n}G{g}'; d = json.loads(json.dumps(cap)); i = d['info']
            i.update(replay_id=rid, p1_name='P1-Test', p1_cfn_id=11, p2_name=opp, p2_cfn_id=int(cfn), battle_type=1, p1_mr=1500, p2_mr=1450 + n,
                     round_results=[dict(finish_type=1, round=1, win_player=n % 2)])
            p = os.path.join(paths.REPLAYS, rid + '.json'); json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False); made.append(rid); ids.append(rid)
        sets.append(dict(ids=ids, focus='P1-Test', focus_cfn='11', opp=opp, opp_cfn=cfn, fc=i['p1_char'], oc=i['p2_char'], bt=1, ranked=True,
                         times=[f'2026-01-02 1{n}:0{g}' for g in range(games)], before='2026-01-03 00:00', untimed=False))
    f = tmp_path / 'q' / 'sets.json'; f.parent.mkdir(); f.write_text(json.dumps(sets), encoding='utf-8')

    def make(name):
        p = str(tmp_path / f'{name}.db'); store.connect(p).close()
        monkeypatch.setattr(paths, 'DB', p)
        shutil.rmtree(tmp_path / 'reviews', ignore_errors=True)
        import spectra as SP
        for r in made: SP.BEH.pop(r, None)
        return p
    yield type('B', (), dict(file=str(f), make=staticmethod(make), ids=made, sets=sets, tmp=tmp_path))
    for r in made:
        for e in ('.json', '.json.gz'):
            with contextlib.suppress(FileNotFoundError): os.remove(os.path.join(paths.REPLAYS, r + e))


def _tables(p):
    out = {}
    with contextlib.closing(sqlite3.connect(p)) as con:
        for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
            cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")') if r[1] not in CLOCK]
            if cols: out[t] = [_body(r) for r in con.execute(f'SELECT {",".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}" ORDER BY rowid')] if not _norowid(con, t) else []
    return out


def _norowid(con, t):
    return 'WITHOUT ROWID' in (con.execute('SELECT sql FROM sqlite_master WHERE name = ?', (t,)).fetchone()[0] or '').upper()


def _body(row):
    """JSON cells without their clock fields."""
    def strip(o):
        if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if k not in CLOCK}
        return [strip(x) for x in o] if isinstance(o, list) else o
    return tuple(json.dumps(strip(json.loads(v)), sort_keys=True) if isinstance(v, str) and v[:1] in ('{', '[') else v for v in row)


def test_same_tables_as_one_at_a_time(batch):
    """The whole path: real analyzer, worker processes, ingest and reads. Row numbers included: sets go in in order."""
    one = batch.make('one'); Q._run(batch.file, source='t')
    two = batch.make('two'); Q._run(batch.file, source='t', workers=2)
    a, b = _tables(one), _tables(two)
    assert len(a['sets']) == 5 and len(a['games']) == 6 and a['spectra_raw'] and a['predictions']
    assert {t for t in a if a[t] != b.get(t)} == set()
    with contextlib.closing(sqlite3.connect(two)) as con:   # the rematch still knew of the first set
        said = [json.loads(x)['inputs'].split('; ')[-1] for (x,) in con.execute('SELECT body FROM predictions ORDER BY prediction_id')]
    assert [s[0] for s in said] == ['0', '0', '0', '1', '0']


class Pool:
    """Runs a set's worker only when its result is asked for, and logs; `answer` (set number -> result or exception) replaces the worker."""
    log, answer = [], {}

    def __init__(self, n, initializer=None): pass

    def submit(self, fn, j):
        n = int(j['ids'][0][5]); log, answer = self.log, self.answer
        with contextlib.closing(sqlite3.connect(j['db'])) as con:   # what sf6.db holds when the set is handed over
            log.append(('submit', n, con.execute('SELECT COUNT(*) FROM predictions').fetchone()[0]))

        class F(Future):
            def result(self, timeout=None):
                log.append(('result', n))
                r = answer.get(n)
                if isinstance(r, Exception): raise r
                return r or fn(j)
        return F()

    def shutdown(self, **k): self.log.append(('shutdown',))


@pytest.fixture
def pool(batch, monkeypatch):
    import concurrent.futures as F
    Pool.log, Pool.answer = [], {}
    monkeypatch.setattr(F, 'ProcessPoolExecutor', Pool)
    man = FD.manifest
    monkeypatch.setattr(FD, 'manifest', lambda d, i: Pool.log.append(('manifest', int(i[5]))) or man(d, i))
    return Pool


def _in_db(p):
    with contextlib.closing(sqlite3.connect(p)) as con:
        return [k for (k,) in con.execute('SELECT set_key FROM sets ORDER BY rowid')]


def test_blind_order(batch, pool):
    p = batch.make('order'); Q._run(batch.file, workers=2)
    log = [x for x in pool.log if x[0] != 'shutdown']
    for n in range(1, 6):   # prediction n is in sf6.db when set n goes out, and only then the next manifest is opened
        assert ('submit', n, n) in log
        if n > 1: assert log.index(('manifest', n)) > log.index(('submit', n - 1, n - 1))
    assert log.index(('result', 1)) < log.index(('manifest', 4))         # the rematch waits for the first set against P2-A
    assert log.index(('manifest', 3)) < log.index(('result', 1))         # the others don't
    assert _in_db(p) == ['_'.join(s['ids']) for s in batch.sets]


def test_at_most_two_ahead_per_worker(batch, pool):
    batch.make('ahead'); Q._run(batch.file, workers=1)
    out = most = 0
    for x in pool.log:
        out += {'submit': 1, 'result': -1}.get(x[0], 0); most = max(most, out)
    assert most == 2


def test_failed_worker_stops_the_run_after_the_sets_before_it(batch, pool):
    p = batch.make('fail'); pool.answer = {2: dict(ok=False, err='analyzer: boom')}
    with pytest.raises(RuntimeError, match='set 2: analyzer: boom'):
        Q._run(batch.file, workers=2)
    assert _in_db(p) == ['T245W1G1_T245W1G2'] and GS.read(p) is None and pool.log[-1] == ('shutdown',)
    pool.answer = {}
    with contextlib.closing(sqlite3.connect(p)) as con: before = con.execute('SELECT prediction_id, body FROM predictions').fetchall()
    Q._run(batch.file, workers=2)   # the rerun does the rest, with the blind predictions already stored
    assert len(_in_db(p)) == 5
    with contextlib.closing(sqlite3.connect(p)) as con: assert set(before) <= set(con.execute('SELECT prediction_id, body FROM predictions').fetchall())


def test_dead_workers_past_the_restarts_are_made_up_for(batch, pool, capsys):
    p = batch.make('dead'); pool.answer = {2: BrokenProcessPool('killed')}   # every time
    Q._run(batch.file, workers=2)
    out = capsys.readouterr().out
    assert _in_db(p) == ['_'.join(s['ids']) for s in batch.sets]
    assert out.count('NOTE: set 2: a worker process died; new workers started') == 2 and 'analyzing one set at a time' in out


def _bad_worker(j):
    """In a worker process: set 2 hangs, or kills its process the first time."""
    if j['ids'] == ['T245W2G1']:
        if os.environ['T245_BAD'] == 'hang': time.sleep(300)
        flag = os.path.join(os.path.dirname(j['db']), 'died')
        if not os.path.exists(flag): open(flag, 'w').close(); os._exit(3)
    return quick_set(j)


@pytest.mark.parametrize('bad', ['hang', 'die'])
def test_real_worker_hangs_or_dies(batch, monkeypatch, capsys, bad):
    """A hung worker used to hold sf6.db for ever. Its set is left out and reported, the others go in; a dead one's set is done again."""
    from shotokan.intake import review_lists as RL
    monkeypatch.setenv('T245_BAD', bad); monkeypatch.setattr(CF, 'quick_set', _bad_worker)
    monkeypatch.setattr(Q, '_limit', lambda s: 25)
    p = batch.make(bad); ended = []; stop = Q._Pool.stop

    def watch(self, kill=False):
        procs = list((self.ex._processes or {}).values()); stop(self, kill); ended.extend(not x.is_alive() for x in procs)
    monkeypatch.setattr(Q._Pool, 'stop', watch)
    keys = ['_'.join(s['ids']) for s in batch.sets]
    with (pytest.raises(SystemExit, match=r'set\(s\) 2 not in sf6.db') if bad == 'hang' else contextlib.nullcontext()):
        Q._run(batch.file, workers=2)
    log = [x for x in map(RL.safe_line, capsys.readouterr().out.splitlines()) if x and 'NOTE' in x]
    assert len(log) == 1 and ('set 2 FAILED' in log[0] if bad == 'hang' else 'a worker process died; new workers started' in log[0])
    assert _in_db(p) == [k for k in keys if bad == 'die' or k != 'T245W2G1'] and ended and all(ended) and GS.read(p) is None
    if bad == 'hang':
        monkeypatch.setattr(CF, 'quick_set', quick_set); Q._run(batch.file, workers=2)   # the rerun does it
        assert sorted(_in_db(p)) == sorted(keys)


def test_every_worker_hanging_stops_the_run(batch, pool):
    p = batch.make('hangs'); pool.answer = {n: TimeoutError() for n in range(1, 6)}
    with pytest.raises(RuntimeError, match='failed 3 times'):
        Q._run(batch.file, workers=2)
    assert _in_db(p) == []


def test_limit_grows_with_the_games():
    assert Q._limit(dict(ids=['a', 'b'])) == 420 and Q._limit(dict(ids=['a'] * 20)) == 1500


@pytest.mark.parametrize('workers', [0, 2])
def test_a_set_someone_else_ingested_meanwhile_is_left_alone(batch, pool, monkeypatch, capsys, workers):
    """A short job at the chunk boundary after set 1 ingests set 2 as a Full review: before set 2's worker looks (it refuses then)
    and, one at a time, between the analyzer and the ingest."""
    p = batch.make(f'taken{workers}')

    def full(*a, **k):
        with contextlib.closing(sqlite3.connect(p)) as con:
            if not con.execute("SELECT 1 FROM sets WHERE set_key = 'T245W2G1'").fetchone():
                con.execute("INSERT INTO sets (set_key, review, played_date) VALUES ('T245W2G1', 'Full', '2026-01-02')"); con.execute("INSERT INTO games (replay_id, set_key) VALUES ('T245W2G1', 'T245W2G1')"); con.commit()
    if workers:
        monkeypatch.setattr(store, 'chunk', full)
    else:
        real = FD.analyze
        monkeypatch.setattr(FD, 'analyze', lambda d, f, fmt, ids: (real(d, f, fmt, ids), full() if ids == ['T245W2G1'] else None))
    Q._run(batch.file, workers=workers)
    with contextlib.closing(sqlite3.connect(p)) as con:
        assert con.execute('SELECT set_key, review FROM sets WHERE review <> ?', ('Quick',)).fetchall() == [('T245W2G1', 'Full')]
    assert len(_in_db(p)) == 5 and 'NOTE: set 2 was added to sf6.db by someone else' in capsys.readouterr().out
    assert not os.path.exists(os.path.join(Q._set_folder(2, batch.sets[1]), 'meta.json'))


def test_split_leaves_the_others(batch, pool, monkeypatch):
    p = batch.make('split'); real = Q._note_and_grade

    def note(s, *a):
        if s['opp'] == 'P2-B': raise Q.Split('SPLIT NEEDED after game 1')
        return real(s, *a)
    monkeypatch.setattr(Q, '_note_and_grade', note)
    Q._run(batch.file, workers=2)
    assert len(_in_db(p)) == 4 and 'T245W2G1' not in _in_db(p)


def test_worker_refuses_without_a_stored_prediction(batch, monkeypatch):
    p = batch.make('refuse'); done = []
    monkeypatch.setattr(FD, 'analyze', lambda *a: done.append(a))
    j = dict(folder=str(batch.tmp / 'x'), focus='P1-Test', fmt='FT2', ids=['T245W2G1'], db=p)
    r = CF.quick_set(j)
    assert not r['ok'] and r['err'].startswith('refused: no blind prediction') and done == []
    Q._start(2, batch.sets[1])
    assert CF.quick_set(j)['ok'] and len(done) == 1
    with contextlib.closing(sqlite3.connect(p)) as con:   # and once the set is in, its result is known
        con.execute("INSERT INTO games (replay_id) VALUES ('T245W2G1')"); con.commit()
    assert not CF.quick_set(j)['ok'] and len(done) == 1


def test_behaviour_counts_are_saved_in_batches_and_read_from_memory(batch, monkeypatch):
    """The reads need counts that aren't in beh_cache.json yet (88 spectra values were lost while they ran as a child process)."""
    import spectra as SP, spectra_backfill as SB
    saved = []
    monkeypatch.setattr(SB, '_save', lambda new: new and saved.append(sorted(new)))
    batch.make('beh')
    seen, reads = [], Q._reads
    monkeypatch.setattr(Q, '_reads', lambda D, k: seen.append((all(r in SP.BEH for r in k.split('_')), len(saved))) or reads(D, k))
    Q._run(batch.file, workers=2)
    assert seen == [(True, 0)] * 5 and saved == [sorted(batch.ids)]


def test_keep_leaves_current_counts_alone(monkeypatch):
    import behavior, spectra as SP, spectra_backfill as SB
    monkeypatch.setattr(SP, 'BEH', dict(A=dict(_v=behavior.VERSION, n=1))); monkeypatch.setattr(SB, '_UNSAVED', {}); monkeypatch.setattr(SB, '_SETS', [0])
    saved = []; monkeypatch.setattr(SB, '_save', saved.append)
    SB.keep(dict(A=dict(_v=behavior.VERSION, n=2), B=dict(_v=behavior.VERSION, n=3)))
    assert SP.BEH['A']['n'] == 1 and SP.BEH['B']['n'] == 3
    SB.flush(every=2); assert saved == []
    SB.flush(); SB.flush(); assert saved == [dict(B=dict(_v=behavior.VERSION, n=3))]


def test_facts_equal_what_the_steps_read(capture_path):
    """of_set gives each step what it reads itself, and the extras only for the characters they were read with."""
    import behavior
    from shotokan import driveimpact, timeline
    infos, facts = CF.of_set(['R1'], [capture_path])
    assert infos['R1'] == json.load(open(capture_path, encoding='utf-8'))['info']
    assert facts['driveimpact']['R1'] == driveimpact.facts_from_capture(capture_path) and facts['timeline']['R1'] == timeline.facts_from_capture(capture_path)
    assert facts['behavior']['R1'] == dict(behavior.counts(capture_path), _v=behavior.VERSION) and set(facts['extras']['R1']) == {'chars', 'decisions', 'rushes'}
    _, f2 = CF.of_set(['R1'], [capture_path], extras=(), behavior={'R2'})
    assert f2['extras'] == {} and f2['behavior'] == {}


def test_facts_that_fail_are_left_to_the_step(capture_path, monkeypatch):
    from shotokan import burnout
    monkeypatch.setattr(burnout, 'facts_from_capture', lambda *a: 1 / 0)
    _, facts = CF.of_set(['R1'], [capture_path], extras=False, behavior=False)
    assert 'R1' not in facts['burnout'] and 'R1' in facts['timeline']
    with pytest.raises(ZeroDivisionError):   # reanalyze: a set whose facts can't be read is not re-ingested
        CF.of_set(['R1'], [capture_path], extras=False, behavior=False, strict=True)


def test_reanalyze_only_warns_about_drive_impacts(capture_path, monkeypatch):
    """An optional step's error must not keep a set from its re-ingest: the step reads the capture itself and reports it."""
    from shotokan import driveimpact
    monkeypatch.setattr(driveimpact, 'facts_from_capture', lambda *a: 1 / 0)
    _, facts = CF.of_set(['R1'], [capture_path], extras=False, behavior=False, strict=True)
    assert facts['driveimpact'] == {} and 'R1' in facts['moveframes']


def test_extras_read_with_other_characters_are_not_used(batch, monkeypatch):
    import capture_extras as CE
    p = batch.make('extras'); info = json.load(open(os.path.join(paths.REPLAYS, 'T245W2G1.json'), encoding='utf-8'))['info']
    with contextlib.closing(sqlite3.connect(p)) as con:
        con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-B')"); con.execute("INSERT INTO sets (set_key) VALUES ('T245W2G1')")
        con.execute("INSERT INTO games (replay_id, set_key, p1_player_id, p2_player_id, p1_char, p2_char) VALUES ('T245W2G1', 'T245W2G1', 1, 2, ?, ?)", (info['p1_char'], info['p2_char']))
        con.commit()
    n = []; real = CE.A.analyze
    monkeypatch.setattr(CE.A, 'analyze', lambda *a: n.append(1) or real(*a))
    f = CE.facts_from_capture(os.path.join(paths.REPLAYS, 'T245W2G1.json'), 1, info); n.clear()
    assert CE.process(p, ['T245W2G1'], quiet=True, facts={'T245W2G1': f})[0] == 1 and n == []
    assert CE.process(p, ['T245W2G1'], quiet=True, force=True, facts={'T245W2G1': dict(f, chars=('Lily', 'Lily'))})[0] == 1 and n == [1]


def test_cli_workers(monkeypatch):
    from shotokan import cli
    got = []
    monkeypatch.setattr(Q, 'run', lambda *a, **k: got.append((a, k)))
    for argv in (['queue', 'run', 'q.json'], ['queue', 'run', 'q.json', '2', '5', '--workers', '0']):
        monkeypatch.setattr('sys.argv', ['cli.py', *argv]); cli.main()
    assert got == [(('q.json', 1, None), dict(workers=Q.WORKERS)), (('q.json', 2, 5), dict(workers=0))] and Q.WORKERS == 3
