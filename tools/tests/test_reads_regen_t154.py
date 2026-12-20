"""T-154 B1: `cli.py reads regen` (shotokan/readsregen.py) re-writes the generated Quick reads of stored sets.

Only sets whose reads and habits were all generated (reanalyze.generated_reads) are re-written; the stored source label is
kept; hand-written reads / habits, Full and Tournament sets and review_docs are left as stored; it runs as a long job
(session lock taken and released, one backup, store.chunk per set) and counts the rows changed / added / removed per
habit. quick_review_reads.main is replaced by a fake writer (the real one needs whole sets of facts; T-153's tests cover
what it builds). Synthetic set keys and players only, on the tiny_db fixture.
"""
import json
import os

import pytest

import quick_review_reads as Q
from shotokan import readsregen as RR, reanalyze as RA, store
from shotokan.store import lock

GEN = 'generated from capture stats (quick-dashboard, Set 7)'   # an older batch's label: must survive the re-write
NEW = 'generated from capture stats (quick-dashboard, Set 1)'   # what quick_review_reads.main writes for a lone --set


def _habit(key, pid, habit, times=1, kind='Leak', src=GEN, seen='G1 R1 @50'):
    return (key, pid, kind, 'Neutral', habit, seen, times, 'fix text', 'Medium', src)


@pytest.fixture
def db(tiny_db):
    con, p = tiny_db
    lock.release(p, force=True)   # tiny_db's store.connect held the process lock; the run takes its own
    for k, review in (('GEN-A', 'Quick'), ('GEN-B', 'Quick'), ('MIXED', 'Quick'), ('HAND', 'Quick'), ('FULL', 'Full'), ('NONE', 'Quick')):
        con.execute('INSERT INTO sets (set_key, played_date, review) VALUES (?, ?, ?)', (k, '2026-01-0' + str(len(k) % 9 + 1), review))
    reads = [('GEN-A', 1, GEN), ('GEN-A', 2, GEN), ('GEN-B', 1, GEN), ('MIXED', 1, GEN), ('HAND', 1, 'shog, hand-written'), ('FULL', 1, GEN)]
    for k, pid, src in reads:
        con.execute('INSERT INTO reads (set_key, player_id, character, archetype, lean, confidence, evidence, counter_note, source) '
                    'VALUES (?,?,?,?,?,?,?,?,?)', (k, pid, 'Cammy', 'Rushdown', 'old lean', 'Medium', 'ev', 'cn', src))
    habits = [_habit('GEN-A', 1, 'Counter hits in pressure', 25, 'Strength'), _habit('GEN-A', 1, 'Throws landed', 3, 'Strength'),
              _habit('GEN-A', 1, 'Anti-airs 2 vs 9', 9), _habit('GEN-A', 2, 'Their first action after blocking', 4, 'Pattern'),
              _habit('GEN-B', 1, 'Counter hits in pressure', 30, 'Strength'),
              _habit('MIXED', 1, 'Throws landed', 2, 'Strength', src='checked by hand'),
              _habit('HAND', 1, 'Throws landed', 2, 'Strength', src='shog, hand-written'), _habit('FULL', 1, 'Throws landed', 2, 'Strength')]
    con.executemany('INSERT INTO habits (set_key, player_id, kind, area, habit, seen, times, fix, confidence, source) VALUES (?,?,?,?,?,?,?,?,?,?)', habits)
    con.execute("INSERT INTO review_docs (set_key, dataset, rows, updated) VALUES ('GEN-A', 'story', ?, '2026-01-01')",
                (json.dumps([{'headline': 'Their jumps were answered', 'by': 'hand'}]),))
    con.commit()
    yield con, p
    lock._held.pop(lock.path(p), None)
    lock._chunks.pop(lock.path(p), None)


def fake_main(calls):
    """Stands in for quick_review_reads.main(db, out, write_reads, only): re-writes the set's reads and habits as the fixed
    code would (count fixed, a strength dropped, a leak's count changed in its name, a habit added), with its own label."""
    import sqlite3

    def main(db, out, write_reads=False, only=None):
        assert write_reads and len(only) == 1
        k = only[0]
        calls.append(dict(key=k, lock=lock.status(db), session=os.environ.get(lock.SESSION_ENV)))
        con = sqlite3.connect(db)
        con.execute('DELETE FROM reads WHERE set_key = ?', (k,)); con.execute('DELETE FROM habits WHERE set_key = ?', (k,))
        con.execute('INSERT INTO reads (set_key, player_id, character, archetype, lean, confidence, evidence, counter_note, source) '
                    'VALUES (?,?,?,?,?,?,?,?,?)', (k, 1, 'Cammy', 'Rushdown', 'new lean', 'Medium', 'ev', 'cn', NEW))
        rows = [_habit(k, 1, 'Counter hits in pressure', 5, 'Strength', src=NEW), _habit(k, 1, 'Anti-airs 3 vs 5', 5, src=NEW),
                _habit(k, 1, 'Hit out of your Drive Rush or Drive Impact', 4, src=NEW)]
        if k == 'GEN-A':
            rows.append(_habit(k, 2, 'Their first action after blocking', 4, 'Pattern', src=NEW))
        con.executemany('INSERT INTO habits (set_key, player_id, kind, area, habit, seen, times, fix, confidence, source) VALUES (?,?,?,?,?,?,?,?,?,?)', rows)
        con.commit(); con.close()
    return main


def _rows(con, t, k):
    return [dict(zip([d[0] for d in con.execute(f'SELECT * FROM {t} LIMIT 0').description], r))
            for r in con.execute(f'SELECT * FROM {t} WHERE set_key = ? ORDER BY rowid', (k,))]


def test_plan_takes_only_all_generated_quick_sets(db):
    con, p = db
    assert RR.plan(con) == sorted(RR.plan(con), key=lambda k: (con.execute('SELECT played_date FROM sets WHERE set_key=?', (k,)).fetchone()[0], k))
    assert set(RR.plan(con)) == {'GEN-A', 'GEN-B'}   # not MIXED (one hand row), HAND, FULL (Full review), NONE (no rows)
    for k in RR.plan(con):   # the SQL agrees with reanalyze.generated_reads
        assert RA.generated_reads(RR.snap(con, k))


def test_regen_rewrites_generated_sets_only_and_keeps_the_label(db, monkeypatch):
    con, p = db
    calls, chunks = [], []
    monkeypatch.setattr(Q, 'main', fake_main(calls))
    real_chunk = store.chunk
    monkeypatch.setattr(store, 'chunk', lambda *a, **kw: (chunks.append(kw.get('db')), real_chunk(*a, **kw))[1])
    keep = {k: (_rows(con, 'reads', k), _rows(con, 'habits', k)) for k in ('MIXED', 'HAND', 'FULL')}
    docs = con.execute("SELECT rows, updated FROM review_docs WHERE set_key = 'GEN-A'").fetchall()
    res = RR.main(db=p, say=lambda m: None)
    assert [c['key'] for c in calls] == RR.plan(con) and res['done'] == 2 and not res['failed']
    # a long job: its own session lock while it writes, the writers inside it, released at the end; one backup; a chunk per set
    assert all(c['lock']['kind'] == 'session' and c['lock']['session'].startswith('reads-regen-') for c in calls)
    assert all(c['session'] == c['lock']['session'] for c in calls)
    assert lock.status(p) is None and os.environ.get(lock.SESSION_ENV) is None
    assert res['backup'] and os.path.exists(res['backup'])
    assert chunks == [p, p]
    # the old batch label stays on the new rows
    for k in ('GEN-A', 'GEN-B'):
        assert {r['source'] for r in _rows(con, 'reads', k) + _rows(con, 'habits', k)} == {GEN}
    assert [r['times'] for r in _rows(con, 'habits', 'GEN-A') if r['habit'] == 'Counter hits in pressure'] == [5]
    # hand-written rows, Full sets and review_docs untouched
    for k, (r, h) in keep.items():
        assert (_rows(con, 'reads', k), _rows(con, 'habits', k)) == (r, h)
    assert con.execute("SELECT rows, updated FROM review_docs WHERE set_key = 'GEN-A'").fetchall() == docs
    # counts per habit, digits read as N
    hb = res['habits']
    assert hb['Counter hits in pressure'] == {'changed': 2}
    assert hb['Anti-airs N vs N'] == {'changed': 1, 'added': 1}
    assert hb['Throws landed'] == {'removed': 1}
    assert hb['Hit out of your Drive Rush or Drive Impact'] == {'added': 2}
    assert hb['Their first action after blocking'] == {'same': 1}
    assert res['reads'] == {'changed': 2, 'removed': 1}
    out = '\n'.join(RR.report(res))
    assert '2 of 2 sets re-written' in out and 'habits: 3 changed, 3 added, 1 removed, 1 unchanged' in out
    assert 'Their first action after blocking' not in out and '(1 other habits unchanged)' in out   # only habits that moved are listed


def test_sets_option_leaves_other_sets_alone_and_says_why(db, monkeypatch):
    con, p = db
    calls, said = [], []
    monkeypatch.setattr(Q, 'main', fake_main(calls))
    res = RR.main(sets=['GEN-B', 'HAND', 'FULL', 'MIXED', 'NONE', 'NO-SUCH'], db=p, say=said.append)
    assert [c['key'] for c in calls] == ['GEN-B']
    assert res['skipped'] == {'HAND': 'hand-written reads or habits', 'FULL': 'Full review', 'MIXED': 'hand-written reads or habits',
                              'NONE': 'no reads or habits', 'NO-SUCH': 'not in sf6.db'}
    assert any(m.startswith('skip HAND:') for m in said)
    assert {r['source'] for r in _rows(con, 'habits', 'GEN-A')} == {GEN} and len(_rows(con, 'habits', 'GEN-A')) == 4   # not in --sets


def test_a_failing_set_is_listed_and_the_rest_run(db, monkeypatch):
    con, p = db
    calls = []
    good = fake_main(calls)

    def flaky(db_, out, write_reads=False, only=None):
        if only == ['GEN-A']:
            raise SystemExit('no set GEN-A')   # quick_review_reads stops this way on a set it can't build
        return good(db_, out, write_reads, only)
    monkeypatch.setattr(Q, 'main', flaky)
    res = RR.main(db=p, say=lambda m: None)
    assert list(res['failed']) == ['GEN-A'] and res['done'] == 1
    assert lock.status(p) is None


def test_dry_run_writes_nothing(db, monkeypatch):
    con, p = db
    calls = []
    monkeypatch.setattr(Q, 'main', fake_main(calls))
    before = {k: (_rows(con, 'reads', k), _rows(con, 'habits', k)) for k in ('GEN-A', 'GEN-B')}
    res = RR.main(dry=True, db=p, say=lambda m: None)
    assert res['dry'] and res['done'] == 2 and res['habits']['Counter hits in pressure'] == {'changed': 2}
    assert all(os.path.normcase(c['key']) for c in calls)
    assert {k: (_rows(con, 'reads', k), _rows(con, 'habits', k)) for k in ('GEN-A', 'GEN-B')} == before
    assert not [f for f in os.listdir(os.path.dirname(p)) if '.bak-' in f and 'migrate' not in f]   # no backup either
    assert 'dry run: 2 of 2 sets' in RR.report(res)[0]


def test_cli_reads_regen(db, monkeypatch, capsys):
    import paths
    from shotokan import cli
    con, p = db
    monkeypatch.setattr(paths, 'DB', p)
    monkeypatch.setattr(Q, 'main', fake_main([]))
    cli.main(['reads', 'regen', '--sets', 'gen-a', '--dry'])
    out = capsys.readouterr().out
    assert 'dry run: 1 of 1 sets re-written' in out and 'Counter hits in pressure' in out
    with pytest.raises(SystemExit):
        cli.main(['reads', 'nothing'])


def test_habit_names_read_digits_as_n():
    assert RR.habit_name({'habit': 'Anti-airs 2 vs 9'}) == RR.habit_name({'habit': 'Anti-airs 13 vs 5'}) == 'Anti-airs N vs N'
    assert RR.habit_name({'habit': 'Burned out 2×'}) == 'Burned out N×'
    assert RR.habit_name({'habit': '2MK was a top damage starter'}) == '2MK was a top damage starter'   # move names stay
    assert RR.habit_name({'habit': 'Anti-airs 1,204 vs 3'}) == 'Anti-airs N vs N'


def test_a_failed_sets_leaked_write_lock_does_not_fail_the_rest(db, monkeypatch):
    """Found on a scratch run (2026-12-19): one set's commit timed out and its connection, kept alive by a reference cycle,
    held the write lock, so every later set failed 'database is locked'. The run now collects it and goes on."""
    import sqlite3
    con, p = db
    calls = []
    good = fake_main(calls)

    def leaky(db_, out, write_reads=False, only=None):
        if only == ['GEN-A']:
            c = sqlite3.connect(db_)
            c.execute("DELETE FROM habits WHERE set_key = 'GEN-A'")   # an open write transaction
            cyc = {'con': c}; cyc['self'] = cyc                         # left alive by a cycle, as the real one was
            raise sqlite3.OperationalError('database is locked')
        return good(db_, out, write_reads, only)
    monkeypatch.setattr(Q, 'main', leaky)
    res = RR.main(db=p, say=lambda m: None)
    assert list(res['failed']) == ['GEN-A'] and res['done'] == 1 and not res['stopped']
    assert len(_rows(con, 'habits', 'GEN-A')) == 4                       # rolled back, as stored


def test_run_stops_past_the_failure_limit(db, monkeypatch):
    con, p = db

    def broken(db_, out, write_reads=False, only=None):
        raise RuntimeError('boom')
    monkeypatch.setattr(Q, 'main', broken)
    res = RR.run(p, say=lambda m: None, max_errors=0)
    assert res['stopped'] == '1 failed sets, past the limit of 0' and len(res['failed']) == 1
    assert 'STOPPED' in RR.report(res)[0]
