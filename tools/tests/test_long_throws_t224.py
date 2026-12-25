"""Landed throws whose damage comes late (T-224, 2026-12-24).

Some grabs' damage is never in the hit log and lands as the hold ends, more than 100 frames after the grab (JP's and Sagat's back throw,
Lily's H and OD Mexican Typhoon). capture_combos looked for it within 100 frames, so the throw was missing from hits and read 'teched' in
the oki rows. The other way round, a grab with a logged hit 91 to 100 frames in, or with damage before its logged hit, got two rows.
Rule: one row per grab, with the damage of its whole hold, and nothing of the combo before or after.
Synthetic captures only (ADR 0006)."""
import json

import pytest

import shared_core_analyze as A
import shared_core_turns as T

GRAB = 40   # frame index of the grab
NAMES = {'p1': {'0001': 'BAS_STD_Loop', '0715': 'NGS', '0720': 'NGA_4', '0600': 'ATK_5LP'}, 'p2': {'0001': 'BAS_STD_Loop', '0400': 'BAS_DMG_STD', '0721': 'NGD_4'}}


def capture(hold, drops, log=(), after=(), tech=False, ticks=(GRAB,), n=500, down=40):
    """P1 grabs P2 at GRAB for hold frames. drops: {frame index: life lost}; log: logged hits (frame index, combo count, combo damage);
    after: (first index, frames) of later spells in hitstun."""
    fr, hp = [], 10000
    for k in range(n):
        hp -= dict(drops).get(k, 0)
        held, fall = GRAB <= k < GRAB + hold, GRAB + hold <= k < GRAB + hold + down
        p1 = dict(act_st_name='CATCH' if held else 'FOOTWORK', action_id=720 if held else 1)
        p2 = dict(act_st_name='HOLD', action_id=721) if held else dict(act_st_name='UKEMI' if tech else 'DAMAGE', action_id=400) if fall else dict(act_st_name='FOOTWORK', action_id=1)
        if any(a <= k < a + m for a, m in after): p2 = dict(act_st_name='DAMAGE', action_id=400, hitstun=9)
        if GRAB - 5 <= k < GRAB: p1 = dict(act_st_name='ATCK', action_id=715)
        full = lambda **kw: dict(dict(action_frame=0, blockstun=0, burnout=False, drive=60000, hitstun=0, hitstop=0, input=0, hp=10000, hp_recoverable_cap=10000,
                                      posX=0.0, posY=0.0, super=0), **kw)
        fr.append(dict(fight_st=4, i=k + 1, round=0, round_timer=90, stage_timer=k, p1=full(**p1), p2=full(**{**p2, 'hp': hp, 'hp_recoverable_cap': hp, 'posX': 1.5})))
    hits = [dict(attacker='p1', victim='p2', frame=k + 1, round=0, stage_timer=k, attacker_action_id=fr[k]['p1']['action_id'], victim_action_id=1, attacker_action_frame=5,
                 attacker_combo_count=c, attacker_combo_damage=dm, victim_counter=dict(dm=False, fw=False, trg=0),
                 victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=20), victim_hp=fr[k]['p2']['hp'], victim_posY=0.0) for k, c, dm in log]
    stats = [dict(player='p1', frame=1, round=0, changed={'Throw': 0, 'ThrowTech': 0}), dict(player='p2', frame=1, round=0, changed={'ThrowTech': 0})]
    stats += [dict(player='p1', frame=t + 1, round=0, changed={'Throw': i + 1}) for i, t in enumerate(ticks)]
    if tech: stats.append(dict(player='p2', frame=GRAB + hold, round=0, changed={'ThrowTech': 1}))
    info = dict(battle_type=0, p1_char='JP', p1_control=0, p1_name='P1-Test', p1_cfn_id=None, p1_mr=None, p1_lp=None, p1_char_id=1, p2_char='Ryu', p2_control=0, p2_name='P2-Test',
                p2_cfn_id=None, p2_mr=None, p2_lp=None, p2_char_id=2, player_fields=[], replay_id='TESTT224A', round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=fr, hits=hits, info=info, move_names=NAMES, projectiles=[], stats=sorted(stats, key=lambda s: s['frame']))


def combos(cap):
    fr = cap['frames']
    return [(c['first']['frame'] - 1, c['damage']) for c in A.capture_combos(cap, fr, {f['i']: k for k, f in enumerate(fr)}, cap['move_names'])[0]]


@pytest.mark.parametrize('hold', [65, 99, 100, 103, 112, 116, 200, 700])
def test_the_damage_lands_as_the_hold_ends(hold):
    assert combos(capture(hold, {GRAB + hold: 1200}, n=900)) == [(GRAB, 1200)]


@pytest.mark.parametrize('at', [40, 93, 101, 146])
def test_a_logged_grab_is_one_row(at):
    # 93: the stat's row and the logged one both counted
    assert combos(capture(160, {GRAB + at: 1200}, log=[(GRAB + at, 1, 1200)])) == [(GRAB + at, 1200)]


def test_damage_before_the_logged_hit_is_the_same_grabs():
    # A.K.I.'s Entrapment: many small drops, then the one hit the log has. Before: two rows, 780 and 80
    drops = {GRAB + 78 + 3 * j: 70 for j in range(10)}
    assert combos(capture(220, {**drops, GRAB + 185: 80}, log=[(GRAB + 185, 1, 780)])) == [(GRAB + 185, 780)]


def test_an_od_grab_keeps_its_od():
    # the log's hit is in the grab's last part, whose name has no OD
    cap = capture(120, {GRAB + 96: 2600}, log=[(GRAB + 96, 1, 2600)])
    cap['move_names'] = {**NAMES, 'p1': {**NAMES['p1'], '0720': 'SPA_EMBRACE_OD', '0730': 'SPA_EMBRACE_END'}}
    cap['hits'][0]['attacker_action_id'] = 730
    fr = cap['frames']
    c, = A.capture_combos(cap, fr, {f['i']: k for k, f in enumerate(fr)}, cap['move_names'])[0]
    assert (c['first']['attacker_action_id'], c['first']['frame'], c['damage']) == (720, GRAB + 97, 2600) and cap['hits'][0]['attacker_action_id'] == 730


def test_a_logged_grab_that_had_one_row_keeps_its_label():
    cap = capture(120, {GRAB + 80: 2600}, log=[(GRAB + 80, 1, 2600)])
    cap['move_names'] = {**NAMES, 'p1': {**NAMES['p1'], '0720': 'SPA_EMBRACE_OD', '0730': 'SPA_EMBRACE_END'}}
    cap['hits'][0]['attacker_action_id'] = 730
    fr = cap['frames']
    c, = A.capture_combos(cap, fr, {f['i']: k for k, f in enumerate(fr)}, cap['move_names'])[0]
    assert (c['first']['attacker_action_id'], c['damage']) == (730, 2600)


def test_that_grabs_row_starts_from_the_life_before_it(tmp_path):
    p = tmp_path / 'cap.json'
    p.write_text(json.dumps(capture(220, {**{GRAB + 78 + 3 * j: 70 for j in range(10)}, GRAB + 185: 80}, log=[(GRAB + 185, 1, 780)])), encoding='utf-8')
    row, = A.analyze(str(p), 1, 'P1-Test')['rows']
    assert (row['victim_hp_before'], row['damage'], row['victim_hp_after']) == (10000, 780, 9220)


def test_a_combo_that_goes_into_a_grab_stays_one_row():
    cap = capture(134, {20: 500, GRAB + 101: 255}, log=[(20, 1, 500), (GRAB + 101, 2, 755)], after=[(20, 20)])
    assert combos(cap) == [(20, 755)]


def test_a_teched_grab_is_no_throw():
    poison = {GRAB + j: 1 for j in range(12)}   # a victim who loses life by itself while held
    assert combos(capture(6, {}, tech=True)) == [] and combos(capture(6, poison, tech=True)) == []
    later = capture(6, {120: 600}, tech=True, log=[(120, 1, 600)], after=[(120, 20)])
    assert combos(later) == [(120, 600)]


def test_a_grab_without_damage_takes_nothing_from_the_next_combo():
    assert combos(capture(30, {GRAB + 95: 600}, log=[(GRAB + 95, 1, 600)], after=[(GRAB + 95, 20)])) == [(GRAB + 95, 600)]


@pytest.mark.parametrize('hold', [60, 112])
def test_a_juggle_after_the_throw_has_its_own_damage(hold):
    # the next combo starts while the thrown player still falls: neither row takes the other's damage
    e = GRAB + hold
    assert combos(capture(hold, {e: 1200, e + 20: 600}, log=[(e + 20, 1, 600)], after=[(e + 20, 20)])) == [(GRAB, 1200), (e + 20, 600)]


def test_the_combo_before_the_grab_keeps_its_own_damage():
    # grabbed on the way out of hitstun: the combo's damage ran on through the hold and took the throw's
    cap = capture(112, {GRAB - 30: 600, GRAB + 112: 1200}, log=[(GRAB - 30, 1, 600)], after=[(GRAB - 30, 30)])
    assert combos(cap) == [(GRAB - 30, 600), (GRAB, 1200)]


def test_the_oki_and_press_readers_find_the_throw(tmp_path):
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(capture(112, {GRAB + 112: 1200})), encoding='utf-8')
    row, = A.analyze(str(p), 1, 'P1-Test')['rows']
    assert (row['damage'], row['hit_kind'], row['starter']) == (1200, 'throw', 'Throw')
    assert row['victim_hp_after'] == 8800
    fr = capture(112, {GRAB + 112: 1200})['frames']
    assert T._held(fr, 'p1', 'p2', GRAB, {GRAB + 1: [row]}, {'p1': 'P1-Test', 'p2': 'P2-Test'})[0] == 'hit'
    assert A.held_damage_row(fr, GRAB, 'p2', {GRAB + 1: row}) is row
