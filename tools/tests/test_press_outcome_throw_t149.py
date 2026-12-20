"""T-149 (2026-12-20): a decision press that ends in a grab carries the grab's damage.

A throw's or command grab's damage lands well after the grab (median 49 frames, up to 185), but the press outcome window
stopped on the first frame the victim was held and kept damage 0 unless the hit row landed on that very frame: press_outcomes
'throw' averaged about 222 per landed throw against about 1,235. The mirror case: a presser who was grabbed left their move
(HOLD is not a move state), and 25 frames later the window closed as 'whiffed / nothing' before the damage landed.

Seams: shared_core_analyze.press_outcome() / held_damage_row() (new in T-149) on hand-built frame lists, and the whole
analyzer on a hand-built capture (written to tmp_path; P1-Test / P2-Test, no real player or replay), which also fails on the
old code, where the window lived inline in analyze()."""
import json

import pytest

import shared_core_analyze as A

THROW_DMG = 1200
N = 420

# ---- frame-list level -------------------------------------------------------------------------------------------------


def _frames(n, scenes):
    """n frames, both players standing; scenes: (side, first, last, fields) applied in order."""
    fr = []
    for i in range(n):
        f = {'i': i + 1, 'round': 0, 'p1': {'act_st_name': 'FOOTWORK', 'blockstun': 0}, 'p2': {'act_st_name': 'FOOTWORK', 'blockstun': 0}}
        for side, a, b, fields in scenes:
            if a <= i <= b: f[side] = dict(f[side], **fields)
        fr.append(f)
    return fr


SIDE_NAME = {'p1': 'P1-Test', 'p2': 'P2-Test'}


def _rows(p1=(), p2=()):
    return {'P1-Test': {fr_i: {'hit_kind': kind, 'damage': dmg} for fr_i, kind, dmg in p1},
            'P2-Test': {fr_i: {'hit_kind': kind, 'damage': dmg} for fr_i, kind, dmg in p2}}


def test_throw_damage_lands_after_the_grab():
    # P1 throws at index 10, P2 is held from 15, the damage lands 49 frames after the grab (index 64 = frame 65)
    fr = _frames(200, [('p1', 10, 14, {'act_st_name': 'THROW'}), ('p1', 15, 90, {'act_st_name': 'CATCH'}),
                       ('p2', 15, 70, {'act_st_name': 'HOLD'}), ('p2', 71, 90, {'act_st_name': 'DAMAGE'})])
    assert A.press_outcome(fr, 10, 'p1', 'p2', _rows(p1=[(65, 'throw', THROW_DMG)]), SIDE_NAME) == ('throw', THROW_DMG)


def test_throw_damage_past_the_70_frame_window():
    # a long command grab: damage 150 frames after the grab, far past the ~70-frame press window
    fr = _frames(300, [('p1', 10, 14, {'act_st_name': 'SPECIAL'}), ('p1', 15, 200, {'act_st_name': 'CATCH'}),
                       ('p2', 15, 170, {'act_st_name': 'HOLD'}), ('p2', 171, 200, {'act_st_name': 'DAMAGE'})])
    assert A.press_outcome(fr, 10, 'p1', 'p2', _rows(p1=[(166, 'throw', 2500)]), SIDE_NAME) == ('throw', 2500)


def test_teched_throw_borrows_no_later_hit():
    # held for 8 frames, then both tech (UKEMI): no damage; a later, separate hit is not the throw's
    fr = _frames(200, [('p1', 10, 14, {'act_st_name': 'THROW'}), ('p2', 15, 22, {'act_st_name': 'HOLD'}),
                       ('p1', 23, 65, {'act_st_name': 'UKEMI'}), ('p2', 23, 65, {'act_st_name': 'UKEMI'}),
                       ('p2', 100, 120, {'act_st_name': 'DAMAGE'})])
    assert A.press_outcome(fr, 10, 'p1', 'p2', _rows(p1=[(101, 'clean hit', 600)]), SIDE_NAME) == ('throw', 0)


def test_grabbed_presser_reads_got_throw():
    # P2 presses at 10 (recovery to 30), P1 grabs P2 at 22 out of the recovery; the damage lands 49 frames later
    fr = _frames(200, [('p2', 10, 21, {'act_st_name': 'ATCK'}), ('p2', 22, 70, {'act_st_name': 'HOLD'}), ('p2', 71, 90, {'act_st_name': 'DAMAGE'}),
                       ('p1', 18, 21, {'act_st_name': 'THROW'}), ('p1', 22, 90, {'act_st_name': 'CATCH'})])
    assert A.press_outcome(fr, 10, 'p2', 'p1', _rows(p1=[(72, 'throw', THROW_DMG)]), SIDE_NAME) == ('got throw', -THROW_DMG)


def test_held_damage_row_stops_at_round_end():
    fr = _frames(100, [('p2', 10, 60, {'act_st_name': 'HOLD'})])
    for f in fr[40:]: f['round'] = 1
    assert A.held_damage_row(fr, 10, 'p2', {55: {'hit_kind': 'throw', 'damage': 999}}) is None


@pytest.mark.parametrize('outcome', ['blocked', 'clean hit'])
def test_other_outcomes_unchanged(outcome):
    # a blocked press and a landed press still end the window on their first frame, as before T-149
    if outcome == 'blocked':
        fr = _frames(100, [('p1', 10, 20, {'act_st_name': 'ATCK'}), ('p2', 16, 30, {'act_st_name': 'DEF', 'blockstun': 12})])
        assert A.press_outcome(fr, 10, 'p1', 'p2', _rows(), SIDE_NAME) == ('blocked', 0)
    else:
        fr = _frames(100, [('p1', 10, 20, {'act_st_name': 'ATCK'}), ('p2', 16, 40, {'act_st_name': 'DAMAGE'})])
        assert A.press_outcome(fr, 10, 'p1', 'p2', _rows(p1=[(17, 'clean hit', 800)]), SIDE_NAME) == ('clean hit', 800)


# ---- whole analyzer on a hand-built capture ---------------------------------------------------------------------------

SIDE_KEYS = dict(act_st_name='FOOTWORK', action_frame=0, action_id=1, blockstun=0, burnout=False, drive=60000, hitstun=0,
                 hp=10000, hp_recoverable_cap=10000, posX=0.0, posY=0.0, super=0)
NAMES = {'p1': {'0001': 'BAS_STD_Loop', '0300': 'NGA_FTHROW', '0100': 'ATK_5LP'},
         'p2': {'0001': 'BAS_STD_Loop', '0100': 'ATK_5LP', '0500': 'BAS_HOLD', '0400': 'BAS_DMG_STD'}}
# frame numbers (1-based 'i'): scene 1, P1's throw lands; scene 2, P2's 5LP is grabbed in its recovery
S1_PRESS, S1_GRAB, S1_DMG = 40, 45, 94      # damage 49 frames after the grab
S2_PRESS, S2_GRAB, S2_DMG = 220, 232, 281


def _capture():
    frames, hp2 = [], 10000
    for i in range(1, N + 1):
        p1 = dict(SIDE_KEYS, posX=-0.5); p2 = dict(SIDE_KEYS, posX=0.5)
        # scene 1
        if S1_PRESS <= i < S1_GRAB: p1.update(act_st_name='THROW', action_id=300, action_frame=i - S1_PRESS)
        if S1_GRAB <= i <= S1_DMG + 20: p1.update(act_st_name='CATCH', action_id=300, action_frame=i - S1_PRESS)
        if S1_GRAB <= i < S1_DMG: p2.update(act_st_name='HOLD', action_id=500)
        if S1_DMG <= i <= S1_DMG + 20: p2.update(act_st_name='DAMAGE', action_id=400, hitstun=S1_DMG + 20 - i)
        # scene 2
        if S2_PRESS <= i < S2_GRAB: p2.update(act_st_name='ATCK', action_id=100, action_frame=i - S2_PRESS)
        if S2_GRAB - 4 <= i < S2_GRAB: p1.update(act_st_name='THROW', action_id=300, action_frame=i - S2_GRAB + 4)
        if S2_GRAB <= i <= S2_DMG + 20: p1.update(act_st_name='CATCH', action_id=300, action_frame=i - S2_GRAB + 4)
        if S2_GRAB <= i < S2_DMG: p2.update(act_st_name='HOLD', action_id=500)
        if S2_DMG <= i <= S2_DMG + 20: p2.update(act_st_name='DAMAGE', action_id=400, hitstun=S2_DMG + 20 - i)
        if i in (S1_DMG, S2_DMG): hp2 -= THROW_DMG
        p2.update(hp=hp2, hp_recoverable_cap=hp2)
        frames.append(dict(fight_st=4, i=i, p1=p1, p2=p2, round=0, round_timer=99 - i // 60, stage_timer=i))
    hits = [dict(attacker='p1', attacker_action_frame=f - s, attacker_action_id=300, attacker_combo_count=1, attacker_combo_damage=THROW_DMG,
                 frame=f, round=0, stage_timer=f, victim='p2', victim_action_id=500, victim_counter=dict(dm=False, fw=False, trg=0),
                 victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=20),
                 victim_hit=dict(ComboAdd=1, DmgKind=0, DmgType=3, DmgValue=THROW_DMG, HitStun=20),
                 victim_hp=10000 - THROW_DMG * (n + 1), victim_posY=0.0)
            for n, (s, f) in enumerate(((S1_PRESS, S1_DMG), (S2_GRAB - 4, S2_DMG)))]
    info = dict(battle_type=0, note='synthetic test capture (T-149)', p1_cfn_id=None, p1_char='Ryu', p1_char_id=1, p1_control=0,
                p1_lp=None, p1_mr=None, p1_name='P1-Test', p2_cfn_id=None, p2_char='Ken', p2_char_id=2, p2_control=0, p2_lp=None,
                p2_mr=None, p2_name='P2-Test', player_fields=[], replay_id='TESTCAP02',
                round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=frames, hits=hits, info=info, move_names=NAMES, projectiles=[], stats=[])


@pytest.fixture(scope='module')
def decisions(tmp_path_factory):
    p = tmp_path_factory.mktemp('t149') / 'throws.json'
    p.write_text(json.dumps(_capture()), encoding='utf-8')
    return A.analyze(str(p), 1, 'P1-Test')['decisions']


def test_analyzer_landed_throw_carries_its_damage(decisions):
    mine = [x for x in decisions if x['player'] == 'P1-Test' and x['outcome'] == 'throw']
    assert mine and all(x['damage'] == THROW_DMG for x in mine)   # old code: damage 0


def test_analyzer_grabbed_presser_got_throw(decisions):
    theirs = [x for x in decisions if x['player'] == 'P2-Test']
    assert [(x['outcome'], x['damage']) for x in theirs] == [('got throw', -THROW_DMG)]   # old code: ('whiffed / nothing', 0)
