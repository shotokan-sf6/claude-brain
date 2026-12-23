"""T-180 (2026-12-22): the oki section's 'Startup / on block' column and the 'plus on block' row read our measured move
property reference (frame_data/move_frames.json, T-114), not the wiki, with a dash where the samples are too few or missing.

Would have failed on the old code: it read the wiki `frames` / `block_adv` and labelled the column '(wiki)'. Synthetic
character and values only.
"""
from shotokan.reports import coaching as K

_F = lambda v, n, few=False: dict(value=v, n=n, agree=1.0, few=few)
EXPORT = {'characters': {'Tester': {
    '20261013': [{'id': 1, 'input': '2MK', 'starts': 50, 'fields': {'startup': _F(9, 50), 'block_adv': _F(-9, 20)}}],
    '20261217': [
        {'id': 1, 'input': '2MK', 'starts': 40, 'fields': {'startup': _F(8, 40), 'block_adv': _F(-7, 30)}},
        {'id': 2, 'input': '2MK', 'starts': 90, 'variant_of': 1, 'fields': {'startup': _F(1, 90), 'block_adv': _F(9, 90)}},
        {'id': 3, 'input': '5HP', 'starts': 10, 'fields': {'startup': _F(10, 10), 'block_adv': _F(2, 2, few=True)}},
        {'id': 4, 'input': '4MK', 'starts': 2, 'fields': {'startup': _F(None, 0, few=True)}},
    ]}}}


def test_measured_values_newest_patch_main_entry():
    assert K._frames('Tester', '2MK', EXPORT) == (8, -7)          # newest patch, not the variant
    assert K._onblock('Tester', '2MK', EXPORT) == '8f / -7'


def test_few_or_missing_is_a_dash():
    assert K._onblock('Tester', '5HP', EXPORT) == f'10f / {K.DASH}'   # block advantage under the sample floor
    assert K._onblock('Tester', '4MK', EXPORT) == K.DASH              # nothing measured
    assert K._onblock('Tester', 'Throw attempt', EXPORT) == K.DASH
    assert K._onblock('Nobody', '2MK', EXPORT) == K.DASH


def test_oki_table_says_measured(tiny_db, monkeypatch):
    con, _ = tiny_db
    con.executemany('insert into players (player_id, cfn_id, name) values (?, ?, ?)', [(1, '901', 'Subject-Test'), (2, '902', 'Rival-Test')])
    con.execute("insert into sets (set_key, played_date, ranked, focus_player_id, opp_player_id, focus_char, opp_char) values ('s1', '2026-01-01', 1, 1, 2, 'Tester', 'Tester')")
    con.executemany("insert into set_stats (set_key, player_id, metric, value) values ('s1', ?, 'rounds', 30)", [(1,), (2,)])
    con.executemany("insert into press_outcomes (set_key, player_id, character, ctx, move, opp, dist, outcome, damage) values ('s1', 1, 'Tester', 'oki', ?, 'pressing', 2.0, 'blocked', 0)",
                    [('2MK',), ('5HP',)])
    con.commit()
    monkeypatch.setitem(K._MF, 'export', EXPORT)
    blocks = K.oki(dict(con=con, player_id=1, name='Subject-Test', char='Tester', columns=None), who={'player': '901', 'char': 'Tester'}, groups=[])
    heads = blocks[1][1]
    assert heads[1] == 'Startup / on block (measured)' and not any('wiki' in h for h in heads)
    assert any(r[0].strip().startswith('plus on block (measured') for r in blocks[0][2])
    plus = next(r for r in blocks[0][2] if r[0].strip().startswith('plus on block'))
    assert plus[1] == '0%'   # 2MK -7 counts, 5HP (few samples) is left out
    cells = {r[0]: r[1] for r in blocks[1][2]}
    assert cells == {'2MK': '8f / -7', '5HP': f'10f / {K.DASH}'}
    assert 'wiki' not in blocks[2][1]
