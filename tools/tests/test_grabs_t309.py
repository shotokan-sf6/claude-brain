"""Landed command grabs: the strength in their name and the Drive they cost (T-309, 2026-12-30).

1. Blanka's Wild Hunt plays an animation the game names _EX when it connects, at every strength, so each landed one read (OD).
2. A grab is paid for as it starts and its damage lands long after, so an OD one's 2 bars were gone before the window hits.drive_spent counts.
Synthetic captures and made-up values only (ADR 0006); the cases marked "as before" pin what must not change.
"""
import pytest

import shared_core_analyze as A
from test_move_names_t219 import IDLE, capture, run

LK, MK, HK = 0x80, 0x100, 0x200
HUNT = {1012: 'SPA_WILDHUNT_START', 1013: 'SPA_WILDHUNT_AIR', 1014: 'SPA_WILDHUNT_LAND', 1015: 'SPA_WILDHUNT_EX', 1017: 'SPA_WILDHUNT_EX',
        1018: 'SPA_WILDHUNT_START', 1019: 'SPA_WILDHUNT_AIR', 1020: 'SPA_WILDHUNT_LAND', 1021: 'SPA_WILDHUNT_EX', 1022: 'SPA_WILDHUNT_EX',
        1023: 'SPA_ROLLING_LAND', 1024: 'SPA_WILDHUNT_AIR', 1025: 'SPA_WILDHUNT_LAND', 1026: 'SPA_WILDHUNT_EX', 1027: 'SPA_WILDHUNT_EX',
        1028: 'SPA_WILDHUNT_START', 1029: 'SPA_WILDHUNT_AIR', 1030: 'SPA_WILDHUNT_LAND', 1031: 'SPA_WILDHUNT_EX', 1032: 'SPA_WILDHUNT_EX',
        990: 'SPA_ROLLING_8_H_START', 991: 'SPA_ROLLING_F_Loop'}
PILE = {940: 'SPA_PILEDRIVER_NGS_EX', 941: 'SPA_PILEDRIVER_EX', 930: 'SPA_PILEDRIVER_NGS_H', 931: 'SPA_PILEDRIVER_H', 700: 'ATK_CTA_RUSH', 950: 'SPA_LARIAT_EX'}
NAME = 'Wild Hunt (command grab)'


def grab(char, names, parts, land, hold=140, drive=(), before=(), tick=None):
    """parts: the grab's (id, frames, input) up to the hold, then the id that plays while it holds; land: frames into the hold its damage is
    logged; before: what the grabber does first (script of `capture`); tick: the grab is only in the Throw stat, not in the hit log."""
    *start, held = parts
    lead = [(IDLE, 60), *before]
    k = sum(x[1] for x in lead) + sum(x[1] for x in start)
    at = {k + f: v for f, v in dict(drive).items()}   # drive: {frames from the hold: Drive from there}
    cap = capture(char, names, [*lead, *((*x, 'SPECIAL') if len(x) == 3 else x for x in start), (held, hold, 0, 'CATCH'), (IDLE, 60)], hits=(k + land,), drive=at)
    for j in range(k, k + hold): cap['frames'][j]['p2'].update(act_st_name='HOLD', action_id=721, hitstun=0)
    if tick:
        cap['hits'] = []
        cap['stats'] = [dict(player='p1', frame=1, round=0, changed={'Throw': 0}), dict(player='p1', frame=k + 1, round=0, changed={'Throw': 1})]
    return cap


def row(tmp_path, cap):
    r, = run(tmp_path, cap)['hits']
    assert r['hit_kind'] == 'throw'
    return r


# 1. the strength of a landed Wild Hunt
OD_PAID = {-27: 40000}
LANDED = [((1012, 1013, 1015), LK, (), 'L'), ((1012, 1013, 1017), LK, (), 'L'), ((1018, 1019, 1021), MK, (), 'M'), ((1018, 1019, 1022), MK, (), 'M'),
          ((1023, 1024, 1026), HK, (), 'H'), ((1023, 1024, 1027), HK, (), 'H'), ((1028, 1029, 1031), LK | MK, OD_PAID, 'OD'), ((1028, 1029, 1032), LK | MK, OD_PAID, 'OD')]


@pytest.mark.parametrize('ids, button, drive, st', LANDED)
def test_a_landed_wild_hunt_has_the_strength_it_was_pressed_with(tmp_path, ids, button, drive, st):
    a, b, held = ids
    cap = grab('Blanka', HUNT, [(a, 8, button), (b, 21, 0), held], 40, drive=drive)
    out = run(tmp_path, cap); r, = out['hits']
    assert (r['starter'], r['route'], r['hit_kind']) == (f'{NAME} ({st})', f'{NAME} ({st})', 'throw')
    assert {k: v for k, v in out['usage'].items() if 'Wild Hunt' in k} == {f'{NAME} ({st})': 1}   # one use, not a second one as it connects


def test_an_od_wild_hunt_done_with_the_last_drive_is_od(tmp_path):
    cap = grab('Blanka', HUNT, [(1028, 8, LK | HK), (1029, 21, 0), 1031], 40, drive={-60: 9000, -27: 0})
    r = row(tmp_path, cap)
    assert (r['starter'], r['drive_spent']) == (f'{NAME} (OD)', 0.9)


def test_an_od_wild_hunt_whose_second_button_came_late_is_od(tmp_path):
    r = row(tmp_path, grab('Blanka', HUNT, [(1023, 1, HK), (1028, 8, HK | LK), (1029, 21, 0), 1031], 40, drive=OD_PAID))
    assert (r['starter'], r['route'], r['drive_spent']) == (f'{NAME} (OD)', f'{NAME} (OD)', 2.0)


FC = {947: 'SPA_FC_HOLD', 948: 'SPA_FC_START', 951: 'SPA_FC_L_START', 965: 'SPA_S_STEP', 970: 'SPA_FC_THROW_MISS', 972: 'SPA_FC_THROW_HIT', 975: 'SPA_FC_THROW_MISS',
      976: 'SPA_FC_THROW_EX_HIT', 977: 'SPA_FC_THROW_EX_HIT', 979: 'SPA_FC_THROW_MISS', 980: 'SPA_FC_THROW_EX_HIT'}
TWIST = 'Fatal Leg Twister (Hooligan~LPLK)'


@pytest.mark.parametrize('held', [976, 977])
def test_the_leg_twister_out_of_a_charged_hooligan_is_the_h_one(tmp_path, held):
    # the same cause for Cammy: named _EX, no Drive spent
    r = row(tmp_path, grab('Cammy', FC, [(947, 38, 0x40), (975, 9, 0), held], 31))
    assert (r['starter'], r['drive_spent']) == (f'{TWIST} (H)', 0.0)


# 2. the Drive a grab cost
@pytest.mark.parametrize('parts', [[(951, 21, 0x60), (979, 9, 0), 980], [(951, 20, 0x60), (965, 1, 0), (979, 9, 0), 980]])
def test_an_od_leg_twister_has_the_cost_of_its_hooligan(tmp_path, parts):
    # the second: another follow-up shows for a frame before it becomes the throw
    r = row(tmp_path, grab('Cammy', FC, parts, 31, drive={-28: 40000}))
    assert (r['starter'], r['drive_spent']) == (f'{TWIST} (OD)', 2.0)


def test_an_od_grab_costs_its_two_bars(tmp_path):
    r = row(tmp_path, grab('Zangief', PILE, [(940, 5, 0x30), 941], 125, drive={-3: 40000}))
    assert (r['starter'], r['drive_spent']) == ('Screw Piledriver (OD)', 2.0)


def test_a_slow_grab_is_counted_from_its_own_start(tmp_path):
    # paid 27 frames before the hold: more than the 20 frames a strike looks back
    assert row(tmp_path, grab('Blanka', HUNT, [(1028, 8, LK | MK), (1029, 21, 0), 1031], 40, drive=OD_PAID))['drive_spent'] == 2.0


@pytest.mark.parametrize('land', [2, 14, 40, 125])
def test_the_cost_is_the_same_whenever_the_damage_lands(tmp_path, land):
    # as before at 2 and 14, where the window reached the start
    assert row(tmp_path, grab('Zangief', PILE, [(940, 5, 0x30), 941], land, drive={-3: 40000}))['drive_spent'] == 2.0


def test_a_grab_the_hit_log_leaves_out_isnt_counted_twice(tmp_path):
    assert row(tmp_path, grab('Zangief', PILE, [(940, 5, 0x30), 941], 100, drive={-3: 40000}, tick=True))['drive_spent'] == 2.0


def test_a_plain_grab_is_free(tmp_path):
    r = row(tmp_path, grab('Zangief', PILE, [(930, 5, 0x40), 931], 105))
    assert (r['starter'], r['drive_spent']) == ('Screw Piledriver (H)', 0.0)


def test_a_drive_rush_into_a_grab_counts_as_it_does_for_a_strike(tmp_path):
    r = row(tmp_path, grab('Zangief', PILE, [(930, 5, 0x40), 931], 105, before=[(700, 12, 0, 'ATCK')], drive={-15: 50000}))
    assert r['drive_spent'] == 1.0


def test_an_od_special_before_the_grab_isnt_the_grabs(tmp_path):
    # Blanka's OD Vertical Rolling, 41 frames before the hold, straight into Wild Hunt (H): special after special, but another move
    r = row(tmp_path, grab('Blanka', HUNT, [(1023, 8, HK), (1024, 21, 0), 1026], 40, before=[(990, 12, LK | HK, 'SPECIAL')], drive={-40: 40000}))
    assert (r['starter'], r['drive_spent']) == (f'{NAME} (H)', 0.0)


def test_drive_lost_to_a_block_before_the_grab_isnt_spent(tmp_path):
    cap = grab('Zangief', PILE, [(930, 5, 0x40), 931], 105, before=[(IDLE, 10)], drive={-10: 55000})
    k = 60 + 10 + 5
    for j in range(k - 15, k - 5): cap['frames'][j]['p1'].update(act_st_name='DEF', blockstun=5)
    assert row(tmp_path, cap)['drive_spent'] == 0.0


def test_a_strike_is_counted_as_before(tmp_path):
    # an OD strike that connects 27 frames after it was paid for: the window of a combo that is no grab hasn't moved
    cap = capture('Zangief', PILE, [(IDLE, 60), (950, 60, 0x30), (IDLE, 60)], hits=(90,), drive={63: 40000})
    r, = run(tmp_path, cap)['hits']
    assert r['hit_kind'] != 'throw' and r['drive_spent'] == 0.0


def test_the_round_total_has_the_grabs_cost_once(tmp_path):
    import json
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(grab('Zangief', PILE, [(940, 5, 0x30), 941], 125, drive={-3: 40000})), encoding='utf-8')
    res = next(x for x in A.analyze(str(p), 1, 'P1-Test')['resources'] if x['player'] == 'P1-Test')
    assert res['drive_total_bars'] == res['drive_bars']['OD specials'] == 2.0   # as before


def test_a_grab_with_two_rows_has_its_cost_once(tmp_path):
    # Jamie's Tenshin (OD): the log starts a new combo in the same hold
    cap = grab('Zangief', PILE, [(940, 5, 0x30), 941], 20, drive={-3: 40000})
    k = cap['hits'][0]['frame'] + 50
    cap['hits'].append(dict(cap['hits'][0], frame=k, stage_timer=k - 1, victim_hp=9000))
    for f in cap['frames'][k - 1:]: f['p2'].update(hp=9000, hp_recoverable_cap=9000)
    out = run(tmp_path, cap)['hits']
    assert [(r['hit_kind'], r['drive_spent']) for r in out] == [('throw', 2.0), ('throw', 0.0)]


def test_a_grab_right_after_another_one_isnt_charged_for_it():
    # the same grab again straight out of the first one's animation: it starts after the first one's hold
    fr = [dict(round=0, p1=dict(act_st_name='SPECIAL', action_id=a), p2=dict(act_st_name=v)) for a, v, n in
          ((940, 'FOOTWORK', 5), (941, 'HOLD', 30), (941, 'DOWN', 10), (930, 'DOWN', 5), (931, 'HOLD', 30)) for _ in range(n)]
    assert A.grab_start(fr, 'p1', 'p2', 70, lambda j: PILE[fr[j]['p1']['action_id']]) == (50, 35)
    assert A.grab_start(fr, 'p1', 'p2', 40, lambda j: PILE[fr[j]['p1']['action_id']]) is None
