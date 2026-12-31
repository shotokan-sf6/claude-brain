"""What the move that starts a combo costs, and the OD of its later parts (T-310, T-311, 2026-12-31).

T-310: a super's bars go on its first frame and its first hit lands long after, so super_spent was 0 for a combo that starts with one; the
same for the 2 bars of an OD special that takes over 20 frames to hit. Each bar counts for one combo.
T-311: a hit from a later part of an OD special read plain: the frames point at the OD id, the hit list didn't.
Synthetic captures and made-up values only (ADR 0006); the cases marked "as before" pin what must not change.
"""
import pytest

import shared_core_analyze as A
from test_move_names_t219 import IDLE, _map, capture

RYU = {600: 'ATK_5LP', 615: 'ATK_2MK', 900: 'SPA_HADO_L', 906: 'SPA_HADO_OD', 1210: 'SAA_HADOUKEN_START', 1211: 'SAA_HADOUKEN', 1250: 'SAA_SHINSYORYU_START',
       1251: 'CAA_SHINSYORYU'}
SUPER = 'SUPER'


def cap_of(names, script, hits, char='Ryu', drive=None, sup=None):
    """capture() with the attacker's super gauge: sup {frame index: gauge from there}, 30000 before; and one combo per group of hits that
    touch within 60 frames (the count starts over after a longer gap, as in the game's log)."""
    cap = capture(char, names, script, hits=[h for g in hits for h in g], drive=drive or {})
    s = 30000
    for k, f in enumerate(cap['frames']): s = (sup or {}).get(k, s); f['p1']['super'] = s
    first = {h + 1: (n, sum(1 for x in g if x <= h)) for n, g in enumerate(hits) for h in g}
    for h in cap['hits']:
        n = first[h['frame']][1]; h.update(attacker_combo_count=n, attacker_combo_damage=300 * n)
    return cap


def analyze(tmp_path, cap):
    import json
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(cap), encoding='utf-8')
    r = A.analyze(str(p), 1, 'P1-Test')
    return r['rows'], next(x for x in r['resources'] if x['player'] == 'P1-Test')


def spent(rows): return [(r['starter'], r['super_spent'], r['drive_spent']) for r in rows]


# 1. the bars of a super that starts the combo
@pytest.mark.parametrize('freeze', [10, 60, 250])
def test_a_super_that_starts_a_combo_is_paid_by_it(tmp_path, freeze):
    # 10: inside the 20 frames, as before
    cap = cap_of(RYU, [(IDLE, 100), (1210, freeze - 5, 0, SUPER), (1211, 60, 0, SUPER), (IDLE, 60)], [[100 + freeze]], sup={100: 20000})
    rows, res = analyze(tmp_path, cap)
    assert spent(rows) == [('SA1 Shinku Hadoken', 1.0, 0.0)] and res['super_bars'] == 1.0


def test_a_critical_art_is_paid_from_its_level_three_start(tmp_path):
    # it starts under the level 3's name and connects under its own, in the grab state
    cap = cap_of(RYU, [(IDLE, 100), (1250, 60, 0, SUPER), (1251, 60, 0, 'CATCH'), (IDLE, 60)], [[160]], sup={100: 0})
    rows, _ = analyze(tmp_path, cap)
    assert rows[0]['starter'].startswith('Critical Art') and rows[0]['super_spent'] == 3.0


def test_a_super_that_travels_is_paid_by_its_first_combo_only(tmp_path):
    # the player walks behind it; it hits, and hits again after the opponent was free
    cap = cap_of(RYU, [(IDLE, 100), (1210, 60, 0, SUPER), (1211, 30, 0, SUPER), (9, 200, 0, 'WALK')], [[230], [320]], sup={100: 20000})
    for h in cap['hits']: h['attacker_action_id'] = 1211
    rows, res = analyze(tmp_path, cap)
    assert [r['starter'] for r in rows] == ['SA1 Shinku Hadoken'] * 2
    assert [r['super_spent'] for r in rows] == [1.0, 0.0] and res['super_bars'] == 1.0


def test_bars_a_super_takes_after_it_started_count_too(tmp_path):
    # an extended super (Terry's level 2 takes a third bar)
    cap = cap_of(RYU, [(IDLE, 100), (1210, 60, 0, SUPER), (1211, 90, 0, SUPER), (IDLE, 60)], [[165, 200]], sup={100: 10000, 185: 0})
    rows, res = analyze(tmp_path, cap)
    assert [r['super_spent'] for r in rows] == [3.0] and res['super_bars'] == 3.0


def test_a_super_later_in_a_combo_is_paid_once_as_before(tmp_path):
    cap = cap_of(RYU, [(IDLE, 100), (615, 15), (1210, 60, 0, SUPER), (1211, 60, 0, SUPER), (IDLE, 60)], [[105, 180, 190]], sup={115: 20000})
    rows, res = analyze(tmp_path, cap)
    assert [(r['starter'], r['super_spent']) for r in rows] == [('2MK', 1.0)] and res['super_bars'] == 1.0


def test_a_super_that_starts_its_own_combo_is_not_paid_by_the_one_before(tmp_path):
    # 2MK hit, the opponent was free, then the super: the first combo ends on the frame the bar goes
    cap = cap_of(RYU, [(IDLE, 100), (615, 40), (1210, 60, 0, SUPER), (1211, 60, 0, SUPER), (IDLE, 60)], [[105], [205]], sup={140: 20000})
    rows, res = analyze(tmp_path, cap)
    assert [(r['starter'], r['super_spent']) for r in rows] == [('2MK', 0.0), ('SA1 Shinku Hadoken', 1.0)] and res['super_bars'] == 1.0


def test_a_super_inside_a_combo_stays_with_it_when_the_count_starts_over(tmp_path):
    # the log starts a new combo in the middle of the super: the first one spent the bar
    cap = cap_of(RYU, [(IDLE, 100), (615, 15), (1210, 60, 0, SUPER), (1211, 90, 0, SUPER), (IDLE, 60)], [[105, 180], [220]], sup={115: 20000})
    rows, _ = analyze(tmp_path, cap)
    assert [r['super_spent'] for r in rows] == [1.0, 0.0]


def test_a_super_that_missed_is_not_paid_by_the_next_combo(tmp_path):
    cap = cap_of(RYU, [(IDLE, 100), (1210, 60, 0, SUPER), (1211, 30, 0, SUPER), (IDLE, 30), (600, 20)], [[225]], sup={100: 20000})
    rows, res = analyze(tmp_path, cap)
    assert spent(rows) == [('5LP', 0.0, 0.0)] and res['super_bars'] == 1.0


# 2. the bars of a slow OD special
@pytest.mark.parametrize('land, end', [(10, 45), (30, 45), (70, 45)])
def test_an_od_special_is_paid_whenever_it_hits(tmp_path, land, end):
    # 10: as before; 70: a fireball that hits after its player recovered
    cap = cap_of(RYU, [(IDLE, 100), (906, end, 0x30), (9, 100, 0, 'WALK')], [[100 + land]], drive={102: 40000})
    for h in cap['hits']: h['attacker_action_id'] = 906
    rows, res = analyze(tmp_path, cap)
    assert spent(rows) == [('Hadoken (OD)', 0.0, 2.0)] and res['drive_total_bars'] == 2.0


def test_a_plain_special_right_after_an_od_one_is_not_charged_for_it(tmp_path, monkeypatch):
    # straight out of the OD one's recovery, the same move by name: a use of its own
    _map(tmp_path, monkeypatch, 'Ryu', {900: ('SPA_HADO', 'pure', 'L', 200), 906: ('SPA_HADO', 'od', None, 30), 909: ('SPA_HADO', 'part', None, 0)})
    names = {900: 'SPA_HADO', 906: 'SPA_HADO', 909: 'SPA_HADO'}
    cap = cap_of(names, [(IDLE, 100), (906, 20, 0x30), (909, 20), (900, 45, 0x10), (IDLE, 60)], [[170]], drive={102: 40000})
    rows, _ = analyze(tmp_path, cap)
    assert spent(rows) == [('Hadoken (L)', 0.0, 0.0)]


def test_a_follow_up_is_charged_for_the_od_move_it_comes_out_of(tmp_path):
    ring = {963: 'SPA_236K_OD', 967: 'SPA_236K_LP'}
    cap = cap_of(ring, [(IDLE, 100), (963, 26, 0x180), (967, 45), (IDLE, 60)], [[152]], char='Arjun', drive={102: 40000})
    rows, _ = analyze(tmp_path, cap)
    assert rows[0]['starter'].startswith('Breathing Shockwave') and rows[0]['drive_spent'] == 2.0


def test_drive_a_first_combo_had_is_not_counted_again_for_the_second(tmp_path):
    cap = cap_of(RYU, [(IDLE, 100), (906, 45, 0x30), (9, 150, 0, 'WALK')], [[115], [160]], drive={102: 40000})
    for h in cap['hits']: h['attacker_action_id'] = 906
    rows, _ = analyze(tmp_path, cap)
    assert [r['drive_spent'] for r in rows] == [2.0, 0.0]


def test_a_button_keeps_its_window(tmp_path):
    # as before: a Drive drop over 20 frames before a normal isn't the normal's
    cap = cap_of(RYU, [(IDLE, 100), (906, 45, 0x30), (600, 20)], [[150]], drive={102: 40000})
    rows, _ = analyze(tmp_path, cap)
    assert spent(rows) == [('5LP', 0.0, 0.0)]


# 3. the OD of a later part (T-311)

GOU = {904: 'SPA_GOHADO_OD', 909: 'SPA_GOHADO_Half', 910: 'SPA_GOHADO_H'}


def hits_of(script, hits, drive):
    cap = capture('Akuma', GOU, script, hits=hits, drive=drive); _, nm = A.label_capture(cap)
    return [A.pretty(A.mname(nm, 'p1', h['attacker_action_id']), 'Akuma') for h in cap['hits']], cap


def test_a_hit_from_a_later_part_of_an_od_special_is_od():
    lab, cap = hits_of([(IDLE, 100), (904, 12, 0x30), (909, 40), (IDLE, 60)], (120,), {102: 40000}); h, = cap['hits']
    assert lab == ['Gou Hadoken (OD)']
    assert h['attacker_action_id'] == cap['frames'][120]['p1']['action_id'] == 900909   # the frame and the hit name the same move
    assert h['attacker_raw_action_id'] == 909                                          # the game's own id stays


@pytest.mark.parametrize('drive', [{}, {60: 40000}])
def test_a_hit_from_a_plain_special_gains_nothing(drive):
    # as before; the second: 2 bars spent on something else before it
    lab, cap = hits_of([(IDLE, 100), (910, 12, 0x40), (909, 40), (IDLE, 60)], (120,), drive)
    assert '(OD)' not in lab[0] and cap['hits'][0]['attacker_action_id'] // 100000 != 9


def test_a_plain_use_after_an_od_one_stays_plain():
    lab, _ = hits_of([(IDLE, 100), (904, 12, 0x30), (909, 30), (IDLE, 20), (910, 12, 0x40), (909, 40), (IDLE, 60)], (120, 185), {102: 40000})
    assert ['(OD)' in x for x in lab] == [True, False]


def test_a_knockdown_from_a_later_part_of_an_od_special_is_od():
    # knockdowns.kd_move reads the same hit list
    from shotokan import safejump as SJ
    cap = capture('Akuma', GOU, [(IDLE, 100), (904, 12, 0x30), (909, 40), (IDLE, 120)], hits=(120,), drive={102: 40000})
    for k in range(138, 230): cap['frames'][k]['p2'].update(act_st_name='DOWN' if k < 200 else 'GETUP', action_id=400)
    char, mn = A.label_capture(cap)
    assert [r['kd_move'] for r in SJ.facts_from_capture(None, loaded=(cap, char, mn))[0]] == ['Akuma Gou Hadoken (OD)']


# 4. the redo of some sets only
def test_a_backfill_takes_a_list_of_sets_and_a_file_of_them(tiny_db, tmp_path):
    from shotokan import cli, turnsfill as TF
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, name) VALUES (9001, 'P1-Test'), (9002, 'P2-Test')")
    for n, k in enumerate(('SETA', 'SETB', 'SETC')):
        con.execute('INSERT INTO sets (set_key, focus_player_id, opp_player_id) VALUES (?, 9001, 9002)', (k,))
        con.execute('INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id) VALUES (?, ?, 1, 9001, 9002)', (k, f'TESTT310{n}'))
    f = tmp_path / 'sets.txt'; f.write_text('SETA\nSETC\n', encoding='utf-8')
    assert cli._ids(f'@{f}') == cli._ids('seta, SETC') == ['SETA', 'SETC']
    assert list(TF.plan(con, ['SETA', 'SETC'])) == ['SETA', 'SETC']
    assert list(TF.plan(con, 'SETB')) == ['SETB'] and len(TF.plan(con)) == 3   # as before
