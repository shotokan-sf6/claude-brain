"""Report coaching sections (neutral, oki): column headers name the column, not the report's subject (T-142).

Synthetic rows only (tiny_db): three made-up players on one character, one set each side, enough rounds to clear min_rounds.
"""
from shotokan.reports import coaching


def _ctx(tiny_db):
    con, _ = tiny_db
    con.executemany('insert into players (player_id, cfn_id, name) values (?, ?, ?)',
                    [(1, '901', 'Subject-Test'), (2, '902', 'Rival-Test'), (3, '903', 'Third-Test')])
    con.executemany('insert into sets (set_key, played_date, ranked, focus_player_id, opp_player_id, focus_char, opp_char) values (?, ?, ?, ?, ?, ?, ?)',
                    [('s1', '2026-01-01', 1, 1, 2, 'Cammy', 'Cammy'), ('s2', '2026-01-02', 1, 3, 2, 'Cammy', 'Cammy')])
    con.executemany("insert into set_stats (set_key, player_id, metric, value) values (?, ?, 'rounds', 30)", [('s1', 1), ('s1', 2), ('s2', 3), ('s2', 2)])
    con.executemany("insert into press_outcomes (set_key, player_id, character, ctx, move, opp, dist, outcome, damage) values (?, ?, 'Cammy', ?, '2MK', 'pressing', 2.0, 'blocked', 0)",
                    [(k, p, c) for k, p in [('s1', 1), ('s1', 2), ('s2', 3), ('s2', 2)] for c in ('neutral', 'oki')])
    con.commit()
    return dict(con=con, player_id=1, name='Subject-Test', char='Cammy', columns=None)


SUBJ = {'label': 'Subject before (patch)', 'player': '901', 'char': 'Cammy'}
RIVAL = {'label': 'Rival column', 'player': '902', 'char': 'Cammy'}
THIRD = {'player': 'Third-Test', 'char': 'Cammy'}   # no label: the column's own player names it


def _heads(blocks):
    return blocks[0][1], blocks[1][1]


def test_neutral_player_columns_use_their_label_or_their_player(tiny_db):
    t1, t2 = _heads(coaching.neutral(_ctx(tiny_db), who=SUBJ, groups=[RIVAL, THIRD]))
    assert t1[1].startswith('Subject before (patch) (1 pl.,')
    assert t1[2].startswith('Rival column (1 pl.,')
    assert t1[3].startswith('Third-Test (1 pl.,')
    assert t2[1] == 'Subject before (patch) a round'   # a label with brackets isn't cut at ' ('
    assert t2[5:] == ['Rival column a round', 'Third-Test a round']


def test_oki_player_columns_use_their_label_or_their_player(tiny_db):
    t1, t2 = _heads(coaching.oki(_ctx(tiny_db), who=RIVAL, groups=[THIRD, {'player': 1, 'char': 'Cammy'}]))
    assert [h.split(' (')[0] for h in t1[1:]] == ['Rival column', 'Third-Test', 'Subject-Test']
    assert t2[2] == 'Rival column: share' and t2[5:] == ['Third-Test: share', 'Subject-Test: share']


def test_presets_and_char_groups_keep_their_names(tiny_db):
    groups = [{'label': 'notable-ish', 'char': '@', 'exclude_subject': True}]
    t1, _ = _heads(coaching.neutral(_ctx(tiny_db), groups=groups))
    assert t1[1].startswith('Subject-Test (1 pl.,') and t1[2].startswith('Cammy notable-ish (2 pl.,')
