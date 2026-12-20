"""T-141: the character baseline table's Drive Rush column.

Before T-141 character_baselines.py had one 'Drive Rush' column taken from move usage, which counts every Drive Rush
start (raw plus pressure, combo and whiff cancels), while reviewers compared players' raw Drive Rushes with it. The table
now has 'Raw Drive Rush' (game_stats raw_drive_rush per round, the registry count) beside 'All Drive Rushes' (usage).
Synthetic players, replay ids and set keys only (tiny_db).
"""
import character_baselines as CB

ME = 'P1-Test'   # the configured player in tests (conftest SHOTOKAN_PLAYER)


def _seed(con):
    con.executemany('insert into players (player_id, cfn_id, name) values (?, ?, ?)',
                    [(1, '9000000001', 'Synth A'), (2, '9000000002', 'Synth B'), (3, '9000000003', ME)])
    con.execute("insert into sets (set_key, played_date) values ('SYN-SET-1', '2026-01-01')")
    # two games of Synth A (Ryu) vs Synth B (Ken), 3 rounds each; one game of the configured player (Ryu) vs Synth B, 2 rounds
    games = [('SYNG1', 1, 2, 'Ryu', 'Ken', '2-1'), ('SYNG2', 1, 2, 'Ryu', 'Ken', '1-2'), ('SYNG3', 3, 2, 'Ryu', 'Ken', '2-0')]
    con.executemany("insert into games (replay_id, set_key, p1_player_id, p2_player_id, p1_char, p2_char, round_score) "
                    "values (?, 'SYN-SET-1', ?, ?, ?, ?, ?)", games)
    usage = [('SYNG1', 1, 'Drive Rush', 7), ('SYNG2', 1, 'Drive Rush', 5),      # Synth A: 12 starts, raw + cancels
             ('SYNG1', 2, 'Drive Rush', 3), ('SYNG2', 2, 'Drive Rush', 3),      # Synth B: 6
             ('SYNG3', 3, 'Drive Rush', 20), ('SYNG3', 2, 'Drive Rush', 2),
             ('SYNG1', 1, 'Throw', 2), ('SYNG1', 1, 'Throw tech', 1)]
    con.executemany("insert into usage (set_key, replay_id, player_id, move, n) values ('SYN-SET-1', ?, ?, ?, ?)", usage)
    stats = [('SYNG1', 1, 'Ryu', 'raw_drive_rush', 4), ('SYNG2', 1, 'Ryu', 'raw_drive_rush', 2),   # Synth A: 6 raw
             ('SYNG1', 2, 'Ken', 'raw_drive_rush', 1), ('SYNG2', 2, 'Ken', 'raw_drive_rush', 2),
             ('SYNG3', 3, 'Ryu', 'raw_drive_rush', 10), ('SYNG3', 2, 'Ken', 'raw_drive_rush', 1),
             ('SYNG1', 1, 'Ryu', 'pressure_drive_rush_cancel', 3)]                                 # not a raw rush
    con.executemany("insert into game_stats (set_key, replay_id, player_id, character, metric, value) "
                    "values ('SYN-SET-1', ?, ?, ?, ?, ?)", stats)
    con.commit()


def _rows(text):
    lines = [l for l in text.splitlines() if l.startswith('|')]
    head = [c.strip() for c in lines[0].strip('|').split('|')]
    return head, {r[0]: dict(zip(head, r)) for r in ([c.strip() for c in l.strip('|').split('|')] for l in lines[2:])}


def test_raw_and_all_drive_rush_columns(tiny_db):
    con, path = tiny_db
    _seed(con)
    text, small, me = CB.table(path, min_rounds=1)
    head, rows = _rows(text)
    assert 'Raw Drive Rush' in head and 'All Drive Rushes' in head
    assert 'Drive Rush' not in head                       # the old ambiguous label is gone
    assert head.index('Raw Drive Rush') < head.index('All Drive Rushes')
    ryu = rows['Ryu']                                     # configured player left out: Synth A only, 6 rounds
    assert ryu['Rounds'] == '6' and ryu['Players'] == '1'
    assert ryu['Raw Drive Rush'] == '1.00'                # 6 raw (game_stats) / 6 rounds; cancels not counted
    assert ryu['All Drive Rushes'] == '2.00'              # 12 usage starts / 6 rounds
    assert ryu['Throw presses'] == '0.50'
    ken = rows['Ken']                                     # 3 games, 8 rounds: raw 4, all 8
    assert ken['Raw Drive Rush'] == '0.50' and ken['All Drive Rushes'] == '1.00'
    assert me == 3


def test_include_player_adds_configured_player(tiny_db):
    con, path = tiny_db
    _seed(con)
    text, _, me = CB.table(path, include_player=True, min_rounds=1)
    _, rows = _rows(text)
    ryu = rows['Ryu']                                     # 8 rounds: raw 16, all 32
    assert me is None and ryu['Rounds'] == '8'
    assert ryu['Raw Drive Rush'] == '2.00' and ryu['All Drive Rushes'] == '4.00'


def test_notes_name_both_columns():
    assert 'Raw Drive Rush' in CB.NOTES and 'All Drive Rushes' in CB.NOTES
