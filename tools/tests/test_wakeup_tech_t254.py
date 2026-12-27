"""T-254 / T-248 (2026-12-26): what a wake-up option is when no animation shows it, and knockdown advantage across a screen freeze.

T-254. A throw that is already on the player when they tech never shows a throw animation: the capture goes straight into HOLD, and
def_option read 'block' (about 4,200.0 wake-ups, most successful techs). It read 'block' too when the player stood guarding
for a few frames (state DEF, no blockstun) and then acted. T-248. The attacker's Drive Rush (or super) stops the other player, and
those frames were counted as knockdown advantage: 27 for a real 17.

Every test fails on the code before (the cases that pin what stays the same are marked). Synthetic captures only: made-up players,
Ryu (p1) knocks down Ken (p2).
"""
import json

import pytest

import shared_core_analyze as A
from shotokan import reversal as R
from shotokan import safejump as SJ
from test_driveimpact_t162 import Cap, NAMES as BASE, DMG, HP5, STAND, GUARD

THROW, RUSH, SUPER, PARRY = 600, 700, 720, 800
NAMES = {s: {**n, '0600': 'NGA_FRONT', '0700': 'ATK_CTA_DASH', '0720': 'SA1_START', '0800': 'DPA_STD_START'} for s, n in BASE.items()}
WAKE = 121   # Ken's first frame out of GETUP


def capture(rush=None, name=RUSH, freeze=10):
    """Ryu's hit on frame 40 knocks Ken down; Ryu is free on 61, Ken wakes up on WAKE. rush: the frame Ryu's Drive Rush starts, which
    stops Ken for `freeze` frames from the frame after."""
    c = Cap(320)
    c.set('p1', 30, 60, act_st_name='ATCK', action_id=HP5, action_frame=lambda i: i - 30, margin_frame=31, end_frame=40)
    c.set('p2', 40, 70, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 71 - i, action_frame=lambda i: i - 40)
    c.set('p2', 71, 90, act_st_name='DOWN', action_id=DMG, action_frame=lambda i: i - 40)
    c.set('p2', 91, WAKE - 1, act_st_name='GETUP', action_id=DMG + 1, action_frame=lambda i: i - 91)
    c.set('p2', 40, 320, hp=9000, hp_recoverable_cap=9000)
    c.hit('p1', 40, HP5, 1000)
    c.set('p2', WAKE, 320, act_st_name='FOOTWORK', action_id=STAND, action_frame=lambda i: i - WAKE)
    if rush:
        c.set('p1', rush, rush + 23, act_st_name='SPECIAL', action_id=name, action_frame=lambda i: i - rush, posX=lambda i: -1.0 + max(0, i - rush - 11) * .05)
        c.set('p2', rush + 1, rush + freeze, action_frame=rush - 91)
        c.set('p2', rush + freeze + 1, WAKE - 1, action_frame=lambda i: i - 91 - freeze)
    return c


def loaded(c):
    d = dict(charge=None, frames=c.frames, hits=c.hits, move_names=json.loads(json.dumps(NAMES)), projectiles=[], stats=[],
             info=dict(p1_char='Ryu', p2_char='Ken', p1_name='P1-Test', p2_name='P2-Test', replay_id='TESTWK01',
                       round_results=[dict(finish_type=0, round=1, win_player=0)]))
    char, mn = A.label_capture(d)
    return d, char, mn


def wake(c):
    wakes, _, _ = R.facts_from_capture(None, loaded=loaded(c))
    assert len(wakes) == 1
    return wakes[0]['def_option'], wakes[0]['def_frames'], wakes[0]['def_move']


# ---- T-254: the option ----------------------------------------------------------------------------------------------------

def held(c, start, end):
    c.set('p1', start - 4, end, act_st_name='CATCH', action_id=THROW, action_frame=lambda i: i - start + 4)
    c.set('p2', start, end, act_st_name='HOLD', action_id=DMG, action_frame=lambda i: i - start)


def test_a_teched_throw_is_a_throw_tech():
    c = capture(); held(c, WAKE + 3, WAKE + 10)
    c.set('p2', WAKE + 11, WAKE + 30, act_st_name='UKEMI', action_id=DMG)
    assert wake(c) == ('tech', 3, 'Ken Throw attempt')


def test_a_throw_that_lands_is_no_tech():   # as before
    c = capture(); held(c, WAKE + 3, WAKE + 60)
    c.set('p2', WAKE + 61, WAKE + 90, act_st_name='DAMAGE', action_id=DMG)
    c.hit('p1', WAKE + 65, THROW, 1200)     # its damage lands just after the hold
    assert wake(c) == ('block', None, None)


def test_a_throw_that_lands_without_a_logged_hit_is_no_tech():   # as before: some throws are missing from the capture's hit log
    c = capture(); held(c, WAKE + 3, WAKE + 80)
    c.set('p2', WAKE + 81, WAKE + 110, act_st_name='DAMAGE', action_id=DMG)
    c.set('p2', WAKE + 81, 320, hp=7800)
    assert wake(c) == ('block', None, None)


def test_a_hold_the_recording_cuts_off_is_no_tech():   # as before
    c = capture(); held(c, WAKE + 3, 320)
    assert wake(c)[0] == 'block'


@pytest.mark.parametrize('state, action, want', [('PARRY', PARRY, 'parry'), ('ATCK', HP5, 'normal'), ('CATCH', THROW, 'tech')])
def test_an_action_after_a_few_frames_of_guard_counts(state, action, want):
    c = capture()
    c.set('p2', WAKE, WAKE + 4, act_st_name='DEF', action_id=GUARD)
    c.set('p2', WAKE + 5, WAKE + 30, act_st_name=state, action_id=action, action_frame=lambda i: i - WAKE - 5)
    assert wake(c)[:2] == (want, 5)


def test_blocking_and_waiting_stay_block():   # as before
    c = capture()
    c.set('p2', WAKE + 2, WAKE + 20, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: WAKE + 21 - i)
    c.set('p2', WAKE + 21, WAKE + 40, act_st_name='ATCK', action_id=HP5)
    assert wake(c)[0] == 'block'            # blocked first; the press is after blocking
    c = capture(); c.set('p2', WAKE, WAKE + 13, act_st_name='DEF', action_id=GUARD)
    c.set('p2', WAKE + 13, WAKE + 40, act_st_name='ATCK', action_id=HP5)
    assert wake(c)[0] == 'block'            # one frame past the window


def test_a_parry_that_catches_the_meaty_at_once():
    c = capture(); c.set('p2', WAKE, WAKE + 14, act_st_name='PARRY', action_id=PARRY, blockstun=lambda i: WAKE + 15 - i)
    assert wake(c)[:2] == ('parry', 0)


def test_a_button_that_turns_into_a_throw_tech():
    c = capture(); c.set('p2', WAKE + 5, WAKE + 5, act_st_name='ATCK', action_id=HP5)
    c.set('p2', WAKE + 6, WAKE + 30, act_st_name='ATCK', action_id=THROW)
    assert wake(c)[:2] == ('tech', 6)
    c = capture(); c.set('p2', WAKE + 5, WAKE + 9, act_st_name='ATCK', action_id=HP5)     # as before: the button came out
    c.set('p2', WAKE + 10, WAKE + 30, act_st_name='ATCK', action_id=THROW)
    assert wake(c)[:2] == ('normal', 5)


@pytest.mark.parametrize('presses, counter, want', [
    ({-2: 0x10, 0: 0x90}, True, 'tech'),        # LP, then LK two frames later: a throw tech
    ({-1: 0x40}, True, 'normal'), ({}, True, 'block'),
    ({-1: 0x40}, False, 'block')])              # hit while not pressing in time: no counter hit, as before
def test_a_press_beaten_on_its_first_frame(presses, counter, want):
    c = capture()
    c.set('p2', WAKE, WAKE + 20, act_st_name='DAMAGE', action_id=DMG)
    for j, bits in presses.items(): c.set('p2', WAKE + j, WAKE + 5, input=bits)
    c.hit('p1', WAKE, HP5, 800); c.hits[-1]['victim_counter']['dm'] = counter
    assert wake(c)[0] == want


# ---- T-248: the freeze ----------------------------------------------------------------------------------------------------

def knockdown(c):
    rows, _ = SJ.facts_from_capture(None, loaded=loaded(c))
    r = [x for x in rows if x['side_def'] == 'p2']
    assert len(r) == 1
    return r[0]['kd_adv']


def hit_kd(tmp_path, c):
    d = loaded(c)[0]
    p = tmp_path / 'c.json'; p.write_text(json.dumps(dict(d, move_names=NAMES)), encoding='utf-8')
    return [r['kd_adv'] for r in A.analyze(str(p), 1, 'P1-Test')['rows'] if r['attacker'] == 'P1-Test']


def test_a_drive_rush_freeze_is_no_knockdown_advantage(tmp_path):
    plain = knockdown(capture())
    assert plain == WAKE - 61 == 60 and hit_kd(tmp_path, capture()) == [60]          # as before
    c = capture(rush=95)
    assert knockdown(c) == 50 and hit_kd(tmp_path, c) == [50]                         # 60 before T-248
    assert knockdown(capture(rush=95, name=SUPER, freeze=15)) == 45                   # a super's flash the same way


def test_only_the_other_players_freeze_counts():
    raw = lambda n: lambda j: n
    c = capture(rush=95); fr = c.frames
    assert A.flash_frames(fr, 'p1', 60, 120, raw('ATK_CTA_DASH')) == 10
    assert A.flash_frames(fr, 'p1', 99, 120, raw('ATK_CTA_DASH')) == 5                # only what lies in between
    assert A.flash_frames(fr, 'p1', 60, 120, raw('ATK_5HP')) == 0                     # someone standing still is no flash
    c.set('p2', 96, 105, hitstop=5)
    assert A.flash_frames(fr, 'p1', 60, 120, raw('ATK_CTA_DASH')) == 0                # hitstop is counted elsewhere
