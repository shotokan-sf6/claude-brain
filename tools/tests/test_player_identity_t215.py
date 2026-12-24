"""T-215: which player a set without a CFN ID belongs to (shared_core_db.player / past_player / set_player_ids).

A re-ingest keeps the stored player IDs whatever the players are called now; a first-time ingest goes by the current name,
then by the one player with a CFN ID who had the name around the set's date, else a new player. A CFN ID decides when the
capture has one. Also reanalyze's warning when a run changed a player ID. Made-up players and set keys only (tiny_db).
"""
import json

import pytest

import shared_core_db as D
from shotokan import reanalyze as RA
from shotokan.store import lock

OLD, NEW = '2026-01-01', '2026-03-01'   # a set of OLD, and a later one the players played under other names


@pytest.fixture
def con(tiny_db):
    return tiny_db[0]


def ingest(con, tmp_path, rids, sides, date=OLD, focus=None, winner=None):
    """ingest_set on analyzer output without hits. sides: one ((p1 name, p1 CFN ID), (p2 name, p2 CFN ID)) for every game, or a
    list with one per game."""
    sides = sides if isinstance(sides, list) else [sides] * len(rids)
    winner = winner or sides[0][0][0]
    out = tmp_path / 'out'
    out.mkdir(exist_ok=True)
    games = [dict(game_id=r, game_no=n, winner=winner, round_score='2-0', round_winners=f'{winner},{winner}') for n, r in enumerate(rids, 1)]
    for n, rows in (('hits', []), ('events', []), ('timings', []), ('games', games)):
        (out / f'{n}.json').write_text(json.dumps(rows), encoding='utf-8')
    infos = {r: dict(p1_name=a, p1_cfn_id=ca, p1_char='Cammy', p2_name=b, p2_cfn_id=cb, p2_char='Ken') for r, ((a, ca), (b, cb)) in zip(rids, sides)}
    paths = {r: f'{r}.json' for r in rids}
    return D.ingest_set(con, str(out), dict(set_key='_'.join(rids), focus=focus or sides[0][0][0], played_date=date, format='FT2', captures=paths,
                                            captures_local=paths, capture_infos=infos, battle_versions={r: 1 for r in rids}))


def pids(con, rid):
    return con.execute('SELECT p1_player_id, p2_player_id FROM games WHERE replay_id = ?', (rid,)).fetchone()


def players(con):
    return con.execute('SELECT player_id, cfn_id, name FROM players ORDER BY player_id').fetchall()


def seed(con, *rows):
    """rows: (player_id, cfn_id, current name, {name: (first seen, last seen)})"""
    for pid, cfn, name, seen in rows:
        con.execute('INSERT INTO players (player_id, cfn_id, name, first_seen, last_seen) VALUES (?,?,?,?,?)',
                    (pid, cfn, name, min(a for a, _ in seen.values()), max(b for _, b in seen.values())))
        con.executemany('INSERT INTO player_names VALUES (?,?,?,?)', [(pid, n, a, b) for n, (a, b) in seen.items()])
    con.commit()


# ---- a re-ingest keeps the stored players ---------------------------------------------------------------------------

def test_reingest_after_a_rename_keeps_the_player(con, tmp_path):
    ingest(con, tmp_path, ['OLD1', 'OLD2'], (('Alpha-Test', None), ('Beta-Test', None)))
    a, b = pids(con, 'OLD1')
    con.execute("UPDATE players SET cfn_id = '901' WHERE player_id = ?", (a,))
    ingest(con, tmp_path, ['NEW1'], (('Renamed-Test', '901'), ('Gamma-Test', '903')), date=NEW)
    before = players(con)
    assert pids(con, 'NEW1')[0] == a and (a, '901', 'Renamed-Test') in before
    ingest(con, tmp_path, ['OLD1', 'OLD2'], (('Alpha-Test', None), ('Beta-Test', None)))
    assert pids(con, 'OLD1') == pids(con, 'OLD2') == (a, b)
    assert players(con) == before                       # no new player, and the old set doesn't bring the old name back
    s = con.execute("SELECT focus_player_id, opp_player_id, winner_player_id FROM sets WHERE set_key = 'OLD1_OLD2'").fetchone()
    assert s == (a, b, a)


def test_reingest_when_both_names_changed_keeps_the_sides(con, tmp_path):
    """The sides swap in game 2, and each player's current name is the other one's old name: only the side can tell."""
    g = [(('Alpha-Test', None), ('Beta-Test', None)), (('Beta-Test', None), ('Alpha-Test', None))]
    ingest(con, tmp_path, ['OLD1', 'OLD2'], g)
    a, b = pids(con, 'OLD1')
    con.execute("UPDATE players SET name = 'Beta-Test', cfn_id = '901', last_seen = ? WHERE player_id = ?", (NEW, a))
    con.execute("UPDATE players SET name = 'Alpha-Test', cfn_id = '902', last_seen = ? WHERE player_id = ?", (NEW, b))
    before = players(con)
    ingest(con, tmp_path, ['OLD1', 'OLD2'], g)
    assert (pids(con, 'OLD1'), pids(con, 'OLD2')) == ((a, b), (b, a)) and players(con) == before


def test_reingest_with_two_players_of_one_name(con, tmp_path):
    """The stored set's player shared the name with another player, who has it now."""
    seed(con, (1, '901', 'Later-Test', {'Shared-Test': (OLD, OLD), 'Later-Test': (NEW, NEW)}), (2, '902', 'Shared-Test', {'Shared-Test': (OLD, NEW)}),
         (3, '903', 'Opp-Test', {'Opp-Test': (OLD, OLD)}))
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id) VALUES ('OLD1', ?, 1, 3)", (OLD,))
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id) VALUES ('OLD1', 'OLD1', 1, 1, 3)")
    con.commit()
    ingest(con, tmp_path, ['OLD1'], (('Shared-Test', None), ('Opp-Test', None)))
    assert pids(con, 'OLD1') == (1, 3)


def test_a_game_added_to_the_set_gets_the_stored_players(con, tmp_path):
    ingest(con, tmp_path, ['OLD1'], (('Alpha-Test', None), ('Beta-Test', None)))
    a, b = pids(con, 'OLD1')
    con.execute("UPDATE players SET name = 'Renamed-Test', last_seen = ? WHERE player_id = ?", (NEW, a))
    ingest(con, tmp_path, ['OLD0', 'OLD1'], (('Alpha-Test', None), ('Beta-Test', None)))   # the new game comes first
    assert pids(con, 'OLD0') == pids(con, 'OLD1') == (a, b) and len(players(con)) == 2


# ---- a CFN ID decides -----------------------------------------------------------------------------------------------

def test_a_cfn_id_beats_the_stored_player(con, tmp_path):
    ingest(con, tmp_path, ['OLD1'], (('Alpha-Test', None), ('Beta-Test', None)))
    a, b = pids(con, 'OLD1')
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (50, '950', 'Someone-Test')")
    ingest(con, tmp_path, ['OLD1'], (('Alpha-Test', '950'), ('Beta-Test', None)))
    assert pids(con, 'OLD1') == (50, b)


def test_nothing_stays_under_the_old_player(con, tmp_path):
    """The rows a set's delete doesn't reach: gone for the player who left the set, kept for the one who stayed; the games are
    done again by the extras step only when a player changed."""
    sides = (('Alpha-Test', None), ('Beta-Test', '902'))
    ingest(con, tmp_path, ['OLD1'], sides)
    a, b = pids(con, 'OLD1')
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (50, '950', 'Someone-Test')")
    con.executemany("INSERT INTO spectra (set_key, player_id, axis, score) VALUES ('OLD1', ?, 'Offense mix', 3)", [(a,), (b,)])
    con.execute("INSERT INTO capture_extras_done (replay_id, version) VALUES ('OLD1', 1)")
    left = lambda: ({p for p, in con.execute('SELECT player_id FROM spectra')}, con.execute('SELECT COUNT(*) FROM capture_extras_done').fetchone()[0])
    ingest(con, tmp_path, ['OLD1'], sides)
    assert left() == ({a, b}, 1)
    ingest(con, tmp_path, ['OLD1'], (('Alpha-Test', '950'), ('Beta-Test', '902')))
    assert left() == ({b}, 0)


def test_a_new_cfn_id_is_not_merged_into_a_namesake(con):
    seed(con, (1, '901', 'Shared-Test', {'Shared-Test': (OLD, OLD)}))
    assert D.player(con, 'Shared-Test', '902', NEW) != 1
    assert [c for _, c, _ in players(con)] == ['901', '902']


def test_a_player_stored_by_name_gets_the_cfn_id(con):
    p = D.player(con, 'Alpha-Test', None, OLD)
    assert D.player(con, 'Alpha-Test', '901', NEW) == p and players(con) == [(p, '901', 'Alpha-Test')]


def test_an_id_in_one_game_counts_for_the_set(con, tmp_path):
    seed(con, (1, '901', 'Renamed-Test', {'Renamed-Test': (NEW, NEW)}))
    ingest(con, tmp_path, ['OLD1', 'OLD2'], [(('Alpha-Test', None), ('Beta-Test', '902')), (('Alpha-Test', '901'), ('Beta-Test', None))])
    assert pids(con, 'OLD1') == pids(con, 'OLD2') and pids(con, 'OLD1')[0] == 1 and len(players(con)) == 2


# ---- a first-time ingest of an old set ------------------------------------------------------------------------------

def test_first_ingest_of_an_old_set_finds_the_renamed_player(con, tmp_path):
    seed(con, (1, '901', 'Renamed-Test', {'Alpha-Test': ('2025-12-20', '2025-12-25'), 'Renamed-Test': (NEW, NEW)}))
    ingest(con, tmp_path, ['OLD1'], (('Alpha-Test', None), ('Beta-Test', None)))
    assert pids(con, 'OLD1')[0] == 1
    assert players(con)[0] == (1, '901', 'Renamed-Test')
    assert con.execute("SELECT first_seen, last_seen FROM player_names WHERE player_id = 1 AND name = 'Alpha-Test'").fetchone() == ('2025-12-20', OLD)


def test_first_ingest_takes_the_current_name_first(con):
    seed(con, (1, '901', 'Renamed-Test', {'Alpha-Test': (OLD, OLD), 'Renamed-Test': (NEW, NEW)}), (2, None, 'Alpha-Test', {'Alpha-Test': (OLD, OLD)}))
    assert D.player(con, 'Alpha-Test', None, OLD) == 2


def test_two_past_holders_of_a_name_make_a_new_player(con, capsys):
    seed(con, (1, '901', 'One-Test', {'Shared-Test': (OLD, OLD), 'One-Test': (NEW, NEW)}), (2, '902', 'Two-Test', {'Shared-Test': (OLD, OLD), 'Two-Test': (NEW, NEW)}))
    assert D.player(con, 'Shared-Test', None, OLD) == 3 and players(con)[-1] == (3, None, 'Shared-Test')
    assert '2 players had that name' in capsys.readouterr().err


@pytest.mark.parametrize('cfn, first, last, seen, found', [
    ('901', '2026-02-01', '2026-02-10', '2026-01-02', True),    # 30 days before the first sighting
    ('901', '2026-02-01', '2026-02-10', '2026-01-01', False),   # 31
    ('901', '2026-02-01', '2026-02-10', '2026-03-12', True),    # 30 days after the last
    ('901', '2026-02-01', '2026-02-10', '2026-03-13', False),
    ('901', '2026-02-01', '2026-02-10', None, False),           # no date: nothing to check it against
    (None, '2026-02-01', '2026-02-10', '2026-02-05', False),    # a past holder without a CFN ID doesn't count
])
def test_a_past_name_counts_only_around_its_dates(con, cfn, first, last, seen, found):
    seed(con, (1, cfn, 'Renamed-Test', {'Alpha-Test': (first, last), 'Renamed-Test': ('2026-06-01', '2026-06-01')}))
    assert (D.player(con, 'Alpha-Test', None, seen) == 1) is found


def test_the_opponent_is_never_the_past_holder(con, tmp_path):
    """The opponent (known by CFN ID, on side 2) once had the name of the player without one."""
    seed(con, (1, '901', 'Renamed-Test', {'Alpha-Test': (OLD, OLD), 'Renamed-Test': (OLD, NEW)}))
    ingest(con, tmp_path, ['OLD1'], (('Alpha-Test', None), ('Renamed-Test', '901')))
    assert pids(con, 'OLD1') == (2, 1)


# ---- reanalyze: a changed player ID is a warning --------------------------------------------------------------------

def _game(con, key, rid, p1, p2):
    con.execute('INSERT OR IGNORE INTO sets (set_key, played_date, review) VALUES (?, ?, ?)', (key, OLD, 'Full'))
    con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id) VALUES (?, ?, 1, ?, ?)', (rid, key, p1, p2))


def test_reanalyze_ends_with_a_warning_for_a_changed_player(tiny_db, tmp_path):
    con, db = tiny_db
    lock.release(db, force=True)
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '901', 'Renamed-Test'), (2, '902', 'Beta-Test'), (3, NULL, 'Alpha-Test')")
    _game(con, 'SPLIT', 'GA1', 3, 2); _game(con, 'BACK', 'GB1', 1, 2)   # after the run
    con.commit()
    R = RA.Run(str(tmp_path / 'run'), quiet=True)
    R.progress(key='SPLIT', status='started', players={'GA1': [1, 2]})   # the run died after this set's ingest
    R.progress(key='SPLIT', status='started', players={'GA1': [3, 2]})   # resumed: the stored players are the new ones already
    R.progress(key='SPLIT', status='done')
    R.progress(key='BACK', status='started', players={'GB1': [1, 2]})    # died here and never resumed: not done
    out = RA.summary(db, R, dict(keys=['SPLIT', 'BACK']))
    assert out['player_changes'] == [dict(key='SPLIT', changes=[{'from': 1, 'from_name': 'Renamed-Test', 'to': 3, 'to_name': 'Alpha-Test'}])]
    assert (out['sets']['done'], out['sets']['not_run']) == (1, 1)
    log = (tmp_path / 'run' / 'run.log').read_text(encoding='utf-8').splitlines()
    assert 'WARNING: 1 set(s)' in log[-2] and 'player 1 (Renamed-Test) -> 3 (Alpha-Test)' in log[-1]
    R.logf.close()


@pytest.mark.parametrize('now', [(3, 2), (1, 3), (2, 1), (2, 3), (1, 2)])   # one side, the other, a swap, a chain, nobody
def test_hand_written_reads_and_habits_move_with_their_side(con, now):
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'One-Test'), (2, 'Two-Test'), (3, 'Three-Test')")
    _game(con, 'HAND', 'GH1', 1, 2)
    for p, side in ((1, 'p1'), (2, 'p2')):
        con.execute("INSERT INTO reads (set_key, player_id, evidence, source) VALUES ('HAND', ?, ?, 'by hand')", (p, side))
        con.execute("INSERT INTO habits (set_key, player_id, habit, source) VALUES ('HAND', ?, ?, 'by hand')", (p, side))
    snap = RA.snapshot(con, 'HAND', ['GH1'])
    assert not RA.generated_reads(snap)
    con.execute("DELETE FROM sets WHERE set_key = 'HAND'")   # the re-ingest, which puts these players on the sides
    _game(con, 'HAND', 'GH1', *now)
    RA.restore(con, 'HAND', snap, False)
    for t, col in (('reads', 'evidence'), ('habits', 'habit')):
        assert dict(con.execute(f"SELECT {col}, player_id FROM {t} WHERE set_key = 'HAND'").fetchall()) == dict(p1=now[0], p2=now[1])


def test_the_stored_players_are_noted_before_the_ingest(tiny_db, tmp_path, monkeypatch):
    """per_set writes the `started` line before it re-ingests: here the ingest itself dies."""
    from shotokan.review import ingest as I
    con, db = tiny_db
    lock.release(db, force=True)
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'One-Test'), (2, 'Two-Test')")
    _game(con, 'DIES', 'GD1', 1, 2)
    con.commit()

    class Now:                                            # the worker pool, in this process
        def __init__(self, **_): pass
        def __enter__(self): return self
        def __exit__(self, *_): return False
        def shutdown(self, **_): pass
        def submit(self, fn, j):
            from concurrent.futures import Future
            f = Future(); f.set_result(dict(key=j['key'], ok=True, focus='One-Test', infos={}, facts={}, out=j['out'], secs=0)); return f

    def dies(*_, **__):
        raise KeyboardInterrupt
    monkeypatch.setattr('concurrent.futures.ProcessPoolExecutor', Now)
    monkeypatch.setattr(RA, 'job', lambda con, k, root: dict(key=k, ids=['GD1'], caps=['GD1.json'], missing=[], out=str(tmp_path / 'o')))
    monkeypatch.setattr(I, 'ingest', dies)
    R = RA.Run(str(tmp_path / 'run'), quiet=True)
    with pytest.raises(KeyboardInterrupt):
        RA.per_set(db, R, 'x', None, None, 1, False, None, code={})
    assert R.first_players() == {'DIES': {'GD1': [1, 2]}} and R.done()['DIES']['status'] == 'started'
    R.logf.close()


def test_reanalyze_without_a_changed_player_has_no_warning(tiny_db, tmp_path):
    con, db = tiny_db
    R = RA.Run(str(tmp_path / 'run'), quiet=True)
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'One-Test'), (2, 'Two-Test')")
    _game(con, 'SAME', 'GA1', 1, 2); con.commit()
    R.progress(key='SAME', status='started', players={'GA1': [1, 2]})
    R.progress(key='SAME', status='done', record={'GA1.round_score': ['2-0', '2-1']})
    assert RA.summary(db, R, dict(keys=['SAME']))['player_changes'] == []
    assert 'WARNING' not in (tmp_path / 'run' / 'run.log').read_text(encoding='utf-8')
    R.logf.close()
