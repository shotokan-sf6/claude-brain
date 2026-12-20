"""A mid-set character switch (T-152): the set's character is the most-played one, games pool by their own character.

Synthetic rows only (tiny_db): made-up players and set keys. Player 2 plays CharA-like Chun-Li in game 1 and Elena in
games 2-3 of a three-game set against player 1's Cammy.
"""
import importlib.util
import json
import os

import pytest

from shotokan import chars as CH


# ---- the pure helpers (Q1, Q4) --------------------------------------------------------------------------------------

def test_main_char_is_the_most_played_ties_to_the_first():
    assert CH.main_char(['Chun-Li', 'Elena', 'Elena']) == 'Elena'
    assert CH.main_char(['Chun-Li', 'Elena']) == 'Chun-Li'               # a tie goes to the one played first
    assert CH.main_char(['Elena', 'Chun-Li', 'Chun-Li', 'Elena']) == 'Elena'
    assert CH.main_char([None, 'Ryu']) == 'Ryu' and CH.main_char([]) is None


def test_label_and_switch_note():
    assert CH.label(['Chun-Li'] + ['Elena'] * 6) == 'Elena (G1 Chun-Li)'
    assert CH.label(['Ryu', 'Ryu']) == 'Ryu'
    assert CH.label(['Ken', 'Ken', 'Ryu', 'Ryu', 'Ryu', 'Ken', 'Ryu']) == 'Ryu (G1-2, G6 Ken)'
    assert CH.label(['Ken', 'Ryu', 'Ryu', 'Akuma']) == 'Ryu (G1 Ken; G4 Akuma)'
    assert CH.switch_note(['Chun-Li'] + ['Elena'] * 6) == 'G1 Chun-Li, G2-7 Elena'
    assert CH.switch_note(['Ryu', 'Ryu']) is None
    assert CH.ordered(['Chun-Li', 'Elena', 'Elena']) == ['Elena', 'Chun-Li']


# ---- synthetic database ---------------------------------------------------------------------------------------------

def _seed(con, stored_opp='Chun-Li'):
    """Set M1 (mixed: player 2 Chun-Li G1, Elena G2-3; player 1 won G1, lost G2-3) and set P1 (plain Cammy vs Ken)."""
    con.executemany('insert into players (player_id, cfn_id, name) values (?, ?, ?)',
                    [(1, '801', 'Subject-Test'), (2, '802', 'Switcher-Test'), (3, '803', 'Plain-Test')])
    con.executemany('insert into sets (set_key, played_date, ranked, focus_player_id, opp_player_id, focus_char, opp_char, '
                    'focus_games, opp_games, winner_player_id) values (?, ?, 1, ?, ?, ?, ?, ?, ?, ?)',
                    [('M1', '2026-01-01', 1, 2, 'Cammy', stored_opp, 1, 2, 2), ('P1', '2026-01-02', 1, 3, 'Cammy', 'Ken', 2, 0, 1)])
    con.executemany('insert into games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char, winner_player_id) '
                    'values (?, ?, ?, ?, ?, ?, ?, ?)',
                    [('GA1', 'M1', 1, 1, 2, 'Cammy', 'Chun-Li', 1), ('GA2', 'M1', 2, 2, 1, 'Elena', 'Cammy', 2),
                     ('GA3', 'M1', 3, 1, 2, 'Cammy', 'Elena', 2),
                     ('GB1', 'P1', 1, 1, 3, 'Cammy', 'Ken', 1), ('GB2', 'P1', 2, 1, 3, 'Cammy', 'Ken', 1)])
    con.executemany("insert into set_stats (set_key, player_id, metric, value) values (?, ?, ?, ?)",
                    [(k, p, m, v) for k, p in (('M1', 1), ('M1', 2), ('P1', 1), ('P1', 3)) for m, v in (('rounds', 6), ('presses', 60))])
    con.commit()


def test_per_set_game_records_and_switches(tiny_db):
    con, _ = tiny_db
    _seed(con)
    assert CH.per_set(con, ['M1'])[('M1', 2)] == ['Chun-Li', 'Elena', 'Elena']
    assert CH.switches(con) == [('M1', 2, ['Chun-Li', 'Elena', 'Elena'])]
    rec = CH.game_records(con, ['M1'])
    assert rec[('M1', 1)] == {('Cammy', 'Chun-Li'): [1, 0], ('Cammy', 'Elena'): [0, 2]}
    assert rec[('M1', 2)] == {('Chun-Li', 'Cammy'): [0, 1], ('Elena', 'Cammy'): [2, 0]}


def test_game_char_sql_takes_the_game_not_the_set(tiny_db):
    con, _ = tiny_db
    _seed(con)
    con.executemany('insert into after_block (set_key, replay_id, defender_id, attacker_id, move) values (?, ?, 1, 2, ?)',
                    [('M1', 'GA1', 'x'), ('M1', 'GA3', 'y'), ('M1', 'NOGAME', 'z')])
    got = dict(con.execute(f"""select a.move, {CH.game_char_sql('a.attacker_id')} from after_block a join sets s on s.set_key = a.set_key
                               left join games g on g.replay_id = a.replay_id"""))
    assert got == {'x': 'Chun-Li', 'y': 'Elena', 'z': 'Chun-Li'}   # no game row: the set's character


# ---- migration 0027 -------------------------------------------------------------------------------------------------

def _migration():
    from shotokan import store
    p = os.path.join(store.MIGRATIONS, '0027_set_main_char.py')
    spec = importlib.util.spec_from_file_location('m0027', p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def test_migration_0027_recomputes_the_set_character(tiny_db, capsys):
    con, _ = tiny_db
    _seed(con)                                    # stored as before T-152: game 1's character
    _migration().up(con)
    assert con.execute("select focus_char, opp_char from sets where set_key='M1'").fetchone() == ('Cammy', 'Elena')
    assert con.execute("select focus_char, opp_char from sets where set_key='P1'").fetchone() == ('Cammy', 'Ken')
    assert 'switched mid-set' in capsys.readouterr().out


def test_migration_0027_keeps_a_hand_override(tiny_db):
    con, _ = tiny_db
    _seed(con, stored_opp='Some Override')        # a character no game has: a META override, left alone
    _migration().up(con)
    assert con.execute("select opp_char from sets where set_key='M1'").fetchone()[0] == 'Some Override'


# ---- the ingest (Q1, Q4) --------------------------------------------------------------------------------------------

def test_ingest_stores_the_most_played_character_and_warns(tiny_db, tmp_path, capsys):
    import shared_core_db as D
    con, _ = tiny_db
    games = [dict(game_id=f'GX{n}', game_no=n, winner=w, round_score='2-0', round_winners=f'{w},{w}')
             for n, w in ((1, 'Subject-Test'), (2, 'Switcher-Test'), (3, 'Switcher-Test'))]
    sides = {1: ('Subject-Test', 'Cammy', 'Switcher-Test', 'Chun-Li'), 2: ('Switcher-Test', 'Elena', 'Subject-Test', 'Cammy'),
             3: ('Subject-Test', 'Cammy', 'Switcher-Test', 'Elena')}
    infos = {f'GX{n}': dict(p1_name=a, p1_char=ca, p1_cfn_id='801' if a == 'Subject-Test' else '802',
                            p2_name=b, p2_char=cb, p2_cfn_id='801' if b == 'Subject-Test' else '802') for n, (a, ca, b, cb) in sides.items()}
    for n, rows in (('hits', []), ('events', []), ('timings', []), ('games', games), ('resources', []), ('parries', [])):
        (tmp_path / f'{n}.json').write_text(json.dumps(rows), encoding='utf-8')
    meta = dict(set_key='GX1_GX2_GX3', focus='Subject-Test', played_date='2026-01-03', ranked=1, review='Quick', format='FT2',
                captures={g: f'{g}.json' for g in infos}, captures_local={g: f'{g}.json' for g in infos}, capture_infos=infos,
                battle_versions={g: 1 for g in infos})
    try:
        D.ingest_set(con, str(tmp_path), meta, commit=False)
    except Exception as e:   # later tables need analyzer output this synthetic set doesn't have; the set row is written first
        if not con.execute("select 1 from sets where set_key='GX1_GX2_GX3'").fetchone():
            pytest.fail(f'ingest_set failed before writing the set: {e!r}')
    assert con.execute("select focus_char, opp_char from sets where set_key='GX1_GX2_GX3'").fetchone() == ('Cammy', 'Elena')
    err = capsys.readouterr().err
    assert 'Switcher-Test switched character mid-set (G1 Chun-Li, G2-3 Elena)' in err


def test_set_chars_follows_the_player_across_side_swaps():
    import shared_core_db as D
    games = [dict(game_id='a', game_no=1), dict(game_id='b', game_no=2)]
    infos = {'a': dict(p1_name='X', p1_char='Ryu', p2_name='Y', p2_char='Ken'), 'b': dict(p1_name='Y', p1_char='Ken', p2_name='X', p2_char='Akuma')}
    assert D.set_chars(games, infos, {'X': 1, 'Y': 2}) == {1: ['Ryu', 'Akuma'], 2: ['Ken', 'Ken']}


# ---- reports (Q2, Q3) -----------------------------------------------------------------------------------------------

def _ctx(con, pid=1, char='Cammy'):
    return dict(con=con, player_id=pid, name='Subject-Test', char=char, columns=None)


def test_matchup_records_count_games_under_the_matchup_played(tiny_db):
    from shotokan.reports import coaching
    con, _ = tiny_db
    _seed(con, stored_opp='Elena')                # as after migration 0027
    rec = {c: (n, gw, gl) for c, n, gw, gl, _d in coaching.matchup_records(_ctx(con))}
    assert rec['Chun-Li'] == (1, 1, 0)            # game 1 only (old code: nothing under Chun-Li)
    assert rec['Elena'] == (1, 0, 2)              # games 2-3 (old code: 1-2, game 1 counted under Elena)
    assert rec['Ken'] == (1, 2, 0)                # a set without a switch keeps the set's games


def test_switcher_side_matchup_records(tiny_db):
    from shotokan.reports import coaching
    con, _ = tiny_db
    _seed(con, stored_opp='Elena')
    assert {c: (n, gw, gl) for c, n, gw, gl, _d in coaching.matchup_records(_ctx(con, 2, 'Chun-Li'))} == {'Cammy': (1, 0, 1)}
    assert {c: (n, gw, gl) for c, n, gw, gl, _d in coaching.matchup_records(_ctx(con, 2, 'Elena'))} == {'Cammy': (1, 2, 0)}


def test_matchup_table_counts_games_under_the_matchup_played(tiny_db):
    from shotokan.reports import sections
    con, _ = tiny_db
    _seed(con, stored_opp='Elena')
    rows = {r[0]: (r[1], r[2]) for r in sections.matchup_table(_ctx(con), min_sets=1)[0][2]}
    assert rows == {'Chun-Li': (1, '1-0'), 'Elena': (1, '0-2'), 'Ken': (1, '2-0')}


def test_oki_flow_set_mode_finds_a_player_who_switched_to_the_character(tiny_db):
    from shotokan import okiflow
    con, _ = tiny_db
    _seed(con, stored_opp='Elena')
    con.execute("update games set p2_char='Cammy' where replay_id='GA3'")   # player 2: Chun-Li, Elena, Cammy (set character Chun-Li)
    con.execute("update games set p1_char='Ken' where replay_id in ('GA1', 'GA3')")   # player 1: Ken in every game
    con.execute("update games set p2_char='Ken' where replay_id='GA2'")
    con.execute("update sets set focus_char='Ken', opp_char='Chun-Li' where set_key='M1'")
    keep, title = okiflow._sets(con, set_key='M1', player=None)
    assert keep is not None, title                # old code: 'no Cammy player' (the set said Chun-Li)
    assert keep(dict(set_key='M1', attacker_id=2)) and not keep(dict(set_key='M1', attacker_id=1))


# ---- MR per character (Q2: MR bands) --------------------------------------------------------------------------------

def test_mr_start_and_changes_follow_the_set_character(tiny_db):
    import shared_core_db as D
    con, _ = tiny_db
    _seed(con, stored_opp='Elena')
    # player 2: Chun-Li at 2000 in game 1, then Elena at 2200 (MR is per character); player 1 at 1700 throughout
    for rid, m1, m2 in (('GA1', 1700, 2000), ('GA2', 2200, 1700), ('GA3', 1700, 2200)):
        con.execute('update games set p1_mr=?, p2_mr=? where replay_id=?', (m1, m2, rid))
    D.mr_changes(con, 'M1')
    assert con.execute("select opp_mr_start from sets where set_key='M1'").fetchone()[0] == 2200   # old code: 2000 (game 1, Chun-Li)
    src = con.execute("select mr_change_source from games where replay_id='GA1'").fetchone()[0]
    assert src == 'calculated'                    # old code: 'observed; formula says ...' (+200 across the switch)
