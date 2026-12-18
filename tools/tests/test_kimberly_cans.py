"""Kimberly's spray cans (T-136, shog 2026-12-18, K1-K4). Synthetic frames and captures only (ADR 0006).

K1 the can count (kimberly_stocks.timeline): starts at 2, carries over rounds, refill +1, OD refill fills to 3, a single
   throw uses 1 and a double 2 once the can leaves her hand (frame 17), a held Kimberly running the ids is no throw.
K2 names: the refill (973 / 974) and the double throw (981-983) get the cache's names, and SpraySmoke is Hidden Variable
   (before T-136: 'Spray can (L)' for a refill, 'Spray can (H)' for a double, 'Spray can (smoke)' for the teleport).
K3 a can's hit is the can's: hits.starter, the combo route and the strings (before T-136 the hit went to the button she was
   pressing when the can landed, and a can thrown in a string ended it as a whiff).
K4 stocks_before is the cans held before the throw; combo_library counts a route's cans; the lethal check's affordability
   compares the two.
"""
import json

import pytest

import kimberly_stocks as K
import shared_core_analyze as A
import shared_core_turns as T

IDLE, MP5, LP2, LP5, DMG, BLOCK = 1, 100, 101, 102, 400, 401
NAMES = {'%04d' % IDLE: 'BAS_STD_Loop', '%04d' % MP5: 'ATK_5MP', '%04d' % LP2: 'ATK_2LP', '%04d' % LP5: 'ATK_5LP',
         '0965': 'SPA_SpraySmoke', '0966': 'SPA_SpraySmoke', '0970': 'SPA_SpraySmoke', '0973': 'SPA_SprayBomb_R',
         '0974': 'SPA_SprayBomb_R', '0975': 'SPA_SprayBomb_L', '0977': 'SPA_SprayBomb_M', '0979': 'SPA_SprayBomb_H',
         '0980': 'SPA_SprayBomb_H', '0981': 'SPA_SprayBomb_L', '0982': 'SPA_SprayBomb_M', '0983': 'SPA_SprayBomb_H'}
OPP = {'%04d' % IDLE: 'BAS_STD_Loop', '%04d' % DMG: 'BAS_DMG_STD', '%04d' % BLOCK: '5060_DRD_STD_L_START'}
SIDE = dict(act_st_name='FOOTWORK', action_frame=0, action_id=IDLE, blockstun=0, burnout=False, drive=60000, hitstun=0,
            hp=10000, hp_recoverable_cap=10000, posX=0.0, posY=0.0, super=0, input=0, end_frame=60, margin_frame=0)


def frames_of(script, n=None, rnd=None):
    """Kimberly (p1) frames from [(action id, frames, state)] played back to back."""
    out = []
    for aid, k, st in script:
        for j in range(k):
            out.append(dict(i=len(out) + 1, round=0, p1=dict(act_st_name=st, action_id=aid, action_frame=j), p2=dict(act_st_name='FOOTWORK')))
    if rnd:
        for f in out[rnd:]: f['round'] = 1
    return out


# ---------------------------------------------------------------- K1: the count
def test_starts_with_two_and_throws_use_cans():
    fr = frames_of([(IDLE, 5, 'FOOTWORK'), (979, 44, 'SPECIAL'), (IDLE, 5, 'FOOTWORK'), (973, 44, 'SPECIAL'), (983, 44, 'SPECIAL'), (IDLE, 5, 'FOOTWORK')])
    c = K.timeline(fr, 'p1')
    assert c[0] == 2
    assert c[5 + K.THROW_AT - 2] == 2 and c[5 + K.THROW_AT - 1] == 1   # the can leaves on the throw's 17th frame
    assert c[54 + K.REFILL_AT - 1] == 2                                  # the refill counts from its 30th frame
    assert c[-1] == 0 and K.audit(fr, 'p1') == []                       # a double uses 2


def test_double_after_a_single_with_too_few_cans_is_flagged():
    fr = frames_of([(979, 44, 'SPECIAL'), (IDLE, 3, 'FOOTWORK'), (979, 44, 'SPECIAL'), (IDLE, 3, 'FOOTWORK'), (983, 44, 'SPECIAL')])
    assert [e['kind'] for e in K.events(fr, 'p1')] == ['single', 'single', 'double']
    assert K.audit(fr, 'p1') == [dict(k=94, problem='too few cans')]
    assert K.timeline(fr, 'p1')[-1] == 0   # never below zero


def test_refill_adds_one_up_to_three_and_od_fills():
    fr = frames_of([(973, 44, 'SPECIAL'), (IDLE, 3, 'FOOTWORK'), (973, 44, 'SPECIAL'), (IDLE, 3, 'FOOTWORK'),
                    (983, 44, 'SPECIAL'), (983, 44, 'SPECIAL'), (IDLE, 3, 'FOOTWORK'), (974, 44, 'SPECIAL'), (IDLE, 2, 'FOOTWORK')])
    c = K.timeline(fr, 'p1')
    assert c[46] == 3 and c[93] == 3                     # 2 + 1, then a refill at full stays 3
    assert c[94 + 44 + 43] == 0                          # two doubles: 3 - 2, then 1 - 2 clamps (audited)
    assert c[-1] == K.MAX_CANS                           # the OD refill fills
    assert [b['problem'] for b in K.audit(fr, 'p1')] == ['refill at full', 'too few cans']


def test_interrupted_moves_use_and_add_nothing():
    fr = frames_of([(979, K.THROW_AT - 1, 'SPECIAL'), (DMG, 10, 'DAMAGE'), (973, K.REFILL_AT - 1, 'SPECIAL'), (DMG, 10, 'DAMAGE')])
    assert set(K.timeline(fr, 'p1')) == {2} and K.events(fr, 'p1') == []


def test_cans_carry_over_rounds():
    fr = frames_of([(979, 44, 'SPECIAL'), (IDLE, 10, 'FOOTWORK'), (IDLE, 10, 'FOOTWORK')], rnd=50)
    assert K.timeline(fr, 'p1')[-1] == 1


def test_held_kimberly_running_the_ids_is_no_throw():
    fr = frames_of([(983, 44, 'HOLD')])   # a grab plays the thrower's animation ids on her
    assert set(K.timeline(fr, 'p1')) == {2}


def test_single_turning_into_double_costs_two():
    fr = frames_of([(979, 20, 'SPECIAL'), (983, 30, 'SPECIAL')])   # 979 > 983: one double throw
    assert [(e['kind'], e['cost']) for e in K.events(fr, 'p1')] == [('double', 2)]
    assert K.timeline(fr, 'p1')[-1] == 0


def test_cans_in_route():
    assert K.cans_in('2HP > Vagabond Edge (M) > Double Spray Cans (H) > 2HP > Spray can (L) > SA2 Bushin Scramble') == 3
    assert K.cans_in('Refill Spray Cans > 5MP') == 0 and K.cans_in(None) == 0


def test_library_stocks_count_cans_and_homura():
    import combo_library as L
    assert L.route_stocks('Spray can (H) > 5MP > Double Spray Cans (M)') == 3
    assert L.route_stocks('2MP > Ryuuenbu (H) (Homura) > Hissatsu Shinobi Bachi (L) (Homura)') == 2


def test_lethal_check_is_can_aware():
    import lethal_check as LC
    r = dict(route='Spray can (H) > 5MP > Double Spray Cans (M)', super=0, drive=0, stocks=3)
    assert not LC.affordable(r, 6, 0, 2) and LC.affordable(r, 6, 0, 3)


# ---------------------------------------------------------------- K2: names
def test_labels_from_the_move_list():
    nm = K.rename(dict(NAMES))
    lab = lambda aid: A.pretty(nm['%04d' % aid], 'Kimberly')
    assert lab(973) == 'Refill Spray Cans' and lab(974) == 'Refill Spray Cans (OD)'
    assert lab(983) == 'Double Spray Cans (H)' and lab(981) == 'Double Spray Cans (L)'
    assert lab(979) == 'Spray can (H)' and lab(965) == 'Hidden Variable'
    assert K.rename(dict(nm)) == nm   # idempotent


def test_label_capture_gives_the_refill_no_strength():
    """A refill pressed with LK read 'Spray can (L)' before T-136; with its own name it mustn't take the kick's strength."""
    fr = []
    for aid, n, inp in ((IDLE, 10, 0), (973, 44, 0x80), (IDLE, 10, 0), (974, 44, 0x100 | 0x200), (IDLE, 10, 0)):
        for j in range(n):
            drv = 60000 - (20000 if aid == 974 and j >= 1 else 0)
            fr.append(dict(i=len(fr), round=0, round_timer=99, p1=dict(act_st_name='SPECIAL' if aid != IDLE else 'FOOTWORK', action_id=aid,
                      drive=drv, input=inp if j == 0 else 0, blockstun=0, hitstop=0, posX=0.0),
                      p2=dict(act_st_name='FOOTWORK', action_id=IDLE, drive=60000, input=0, blockstun=0, hitstop=0, posX=1.0)))
    d = dict(info=dict(p1_char='Kimberly', p2_char='Ryu', replay_id='TESTKIM01'), frames=fr, hits=[],
             move_names={'p1': dict(NAMES), 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    sc, names = A.label_capture(d)
    labs = [A.pretty(A.mname(names, 'p1', fr[k]['p1']['action_id']), 'Kimberly') for k in (12, 66)]
    assert labs == ['Refill Spray Cans', 'Refill Spray Cans (OD)']


# ---------------------------------------------------------------- K3 / K4: a can's hit, its route and stocks
THROW_AT_FRAME, CONTACT = 20, 140


def _capture():
    """Kimberly (p1) throws a heavy can at frame 20 (979, 44 frames), presses 5MP at 132; the can lands at 140, while the
    hit log names her 5MP (as the game does). p2 is in hitstun 140-170."""
    frames = []
    for i in range(1, 231):
        p1, p2 = dict(SIDE, posX=-1.0), dict(SIDE, posX=1.0)
        if THROW_AT_FRAME <= i < THROW_AT_FRAME + 44: p1.update(act_st_name='SPECIAL', action_id=979, action_frame=i - THROW_AT_FRAME, input=0x40 if i == THROW_AT_FRAME else 0)
        if 132 <= i <= 150: p1.update(act_st_name='ATCK', action_id=MP5, action_frame=i - 132)
        if CONTACT <= i <= 170: p2.update(act_st_name='DAMAGE', action_id=DMG, action_frame=i - CONTACT, hitstun=170 - i)
        if i >= CONTACT: p2.update(hp=9200, hp_recoverable_cap=9200)
        frames.append(dict(fight_st=4, i=i, p1=p1, p2=p2, round=0, round_timer=99 - i // 60, stage_timer=i))
    obj = lambda f, **kw: dict(frame=f, slot=1, fields=dict(dict(mActionId=5, mActUniqueId=7, mMasterActId=979, pl_no=0, routine_0=1,
                                                               attack_cnt=0, hit_st=0), **kw))
    proj = [obj(THROW_AT_FRAME + 17), obj(CONTACT, routine_0=2, attack_cnt=1, hit_st=0x80010000), obj(CONTACT + 1, routine_0=3, attack_cnt=1)]
    hits = [dict(attacker='p1', attacker_action_frame=8, attacker_action_id=MP5, attacker_combo_count=1, attacker_combo_damage=800,
                 frame=CONTACT, round=0, stage_timer=CONTACT, victim='p2', victim_action_id=DMG, victim_counter=dict(dm=False, fw=False, trg=0),
                 victim_damage_info=dict(time=30), victim_hit=dict(ComboAdd=1, DmgValue=800, HitStun=30), victim_hp=9200, victim_posY=0.0)]
    info = dict(battle_type=0, note='synthetic test capture (T-136)', p1_cfn_id=None, p1_char='Kimberly', p1_char_id=3, p1_control=0,
                p1_lp=None, p1_mr=None, p1_name='P1-Test', p2_cfn_id=None, p2_char='Ryu', p2_char_id=1, p2_control=0, p2_lp=None,
                p2_mr=None, p2_name='P2-Test', player_fields=[], replay_id='TESTKIM02', round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=frames, hits=hits, info=info, move_names={'p1': dict(NAMES), 'p2': dict(OPP)}, projectiles=proj, stats=[])


@pytest.fixture(scope='module')
def can_hit(tmp_path_factory):
    p = tmp_path_factory.mktemp('kim') / 'cap.json'
    p.write_text(json.dumps(_capture()), encoding='utf-8')
    return A.analyze(str(p), 1, 'P1-Test')


def test_can_hit_is_the_cans_not_the_button(can_hit):
    (r,) = [x for x in can_hit['rows'] if x['attacker'] == 'P1-Test']
    assert r['starter'] == 'Spray can (H)'   # before T-136: '5MP', the button she was in


def test_route_starts_with_the_can_and_stocks_are_before_the_throw(can_hit):
    (r,) = [x for x in can_hit['rows'] if x['attacker'] == 'P1-Test']
    assert r['route'] == 'Spray can (H)'    # the 5MP never hit: not a step
    assert r['stocks_before'] == 2          # read before the throw, so the route's can is in it (None before T-136)


# ---------------------------------------------------------------- K3: strings
FD = {'frames': {'5LP': [4], '2LP': [4]}}


def _string_frames(presses, blocks):
    """Kimberly (p1) presses [(start, action id, frames, state)], p2 blocks [(start, end)] (blockstun counting down)."""
    fr = []
    for i in range(0, 260):
        a = dict(act_st_name='FOOTWORK', action_id=IDLE, action_frame=0, posX=0.0)
        o = dict(act_st_name='FOOTWORK', action_id=IDLE, blockstun=0, posX=1.0)
        for t0, aid, n, st in presses:
            if t0 <= i < t0 + n: a.update(act_st_name=st, action_id=aid, action_frame=i - t0)
        for s0, s1 in blocks:
            if s0 <= i < s1: o.update(act_st_name='DEF', action_id=BLOCK, blockstun=s1 - i)
        fr.append(dict(i=i, round=0, round_timer=90, p1=a, p2=o))
    return fr


def _pressure(fr, cans):
    return [x for x in T.pressure_strings(fr, {'p1': dict(NAMES), 'p2': dict(OPP)}, {'p1': 'K', 'p2': 'R'}, {'p1': 'Kimberly', 'p2': 'Ryu'},
                                          {'p1': 'p2', 'p2': 'p1'}, A.mname, A.pretty, 'TESTKIM03', [], lambda c: FD, lambda a, b: False,
                                          lambda c, m: None, {}, cans=cans) if x['attacker'] == 'K']


# 5LP blocked at 10, a can thrown at 30, 2LP at 80 blocked, the can lands at 135, 5LP at 150 (p2 still in the can's blockstun)
IN_STRING = [(10, LP5, 12, 'ATCK'), (30, 979, 44, 'SPECIAL'), (80, LP2, 12, 'ATCK'), (150, LP5, 12, 'ATCK')]
BLOCKS = [(14, 26), (84, 96), (135, 155), (154, 168)]


def test_can_in_a_pressure_string():
    rows = _pressure(_string_frames(IN_STRING, BLOCKS), {'p1': [dict(k=30, k_obj=47, kc=135, outcome='blocked')]})
    # the can is a press with its own result and doesn't end the turn; its block keeps the turn after the 2LP, and the
    # 5LP is judged against the can's blockstun (before T-136 the can was a whiff that ended the string)
    assert [(x['idx'], x['move'], x['kind'], x['result']) for x in rows] == [
        (1, '5LP', 'opener', 'blocked'), (2, 'Spray can (H)', 'unknown startup', 'blocked'), (3, '2LP', 'gapped', 'blocked'),
        (4, '5LP', 'blockstring', 'blocked')]
    assert rows[2]['follow'] == 'can' and rows[1]['ends_turn'] == 0


def test_can_hit_ends_the_string_on_the_press_it_landed_after():
    blocks = [(14, 26), (84, 96)]
    rows = _pressure(_string_frames(IN_STRING, blocks), {'p1': [dict(k=30, k_obj=47, kc=135, outcome='hit')]})
    assert [x['move'] for x in rows] == ['5LP', 'Spray can (H)', '2LP']
    assert rows[1]['result'] == 'hit' and rows[-1]['end_reason'] == 'can hit' and rows[-1]['follow'] == 'end'


def test_can_thrown_before_the_string_gets_its_own_row():
    presses = [(0, 979, 44, 'SPECIAL'), (60, LP5, 12, 'ATCK'), (100, LP2, 12, 'ATCK'), (150, LP5, 12, 'ATCK')]
    blocks = [(64, 76), (104, 116), (135, 155), (154, 168)]
    rows = _pressure(_string_frames(presses, blocks), {'p1': [dict(k=0, k_obj=17, kc=135, outcome='blocked')]})
    assert [(x['move'], x['kind'], x['result']) for x in rows] == [
        ('5LP', 'opener', 'blocked'), ('2LP', 'gapped', 'blocked'), ('Spray can (H)', 'can', 'blocked'), ('5LP', 'blockstring', 'blocked')]


def test_a_cans_block_is_not_a_presss():
    """A blocked can landing during a poke isn't the poke's block (T-136): without cans the 2LP below reads blocked."""
    fr = _string_frames([(100, LP2, 12, 'ATCK')], [(105, 120)])
    pk = lambda cans: [x['result'] for x in T.pokes(fr, {'p1': dict(NAMES), 'p2': dict(OPP)}, {'p1': 'K', 'p2': 'R'}, {'p1': 'Kimberly', 'p2': 'Ryu'},
                                                     {'p1': 'p2', 'p2': 'p1'}, A.mname, A.pretty, 'TESTKIM05', [], lambda c: FD, lambda a, b: False,
                                                     cans=cans) if x['attacker'] == 'K']
    assert pk(None) == ['blocked'] and pk({'p1': [dict(k=0, k_obj=17, kc=105, outcome='blocked')]}) == ['whiff']
