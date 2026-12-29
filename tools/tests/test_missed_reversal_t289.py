"""T-289 (2026-12-29): a special or super right after waking up is a reversal although a walk, a crouch or a normal shows first.

The first-action search stopped at the end of a walk or crouch (state FOOTWORK, a frame or two between the wake-up and the
special) and at a normal that showed for one frame because the buttons came a frame apart, so the reversal read as none while
the wake-up option saw it. The cases marked "as before" pin what must not change: a real normal, also one cancelled into an OD
or a super, and a jump. Synthetic captures: Ryu (p1) knocks down Ken (p2).
"""
import json

import pytest

import shared_core_analyze as A
from shotokan import reversal as R
from test_driveimpact_t162 import NAMES as BASE, STAND
from test_wakeup_tech_t254 import WAKE, capture

DP, DP_OD, SUPER, NORMAL, WALK, WALK_END, CROUCH_END = 850, 853, 720, 110, 9, 11, 340
NAMES = {s: {**n, '0850': 'SPA_SYORYU_H', '0853': 'SPA_SYORYU_OD', '0720': 'SA1_START', '0110': 'ATK_2MK', '0009': 'BAS_FORWARD_START',
             '0011': 'BAS_FORWARD_END', '0340': 'BAS_DN_STD_AO'} for s, n in BASE.items()}
WALKED = [('WALK', WALK)] + [('FOOTWORK', WALK_END)] * 2          # a step forward, let go
ROSE = [('FOOTWORK', CROUCH_END)]                                   # up from the crouch
KARA = [('ATCK', NORMAL)]                                           # the second button came a frame late


def cap(first, move=DP_OD, state='SPECIAL'):
    """Ken wakes up, shows the (state, action id) frames of `first`, then does `move` for 40 frames (none: nothing more)."""
    c = capture(); k = WAKE + len(first)
    c.set('p2', WAKE, 320, act_st_name='STD', action_id=STAND)
    c.set('p2', 1, 320, drive=60000, super=30000)
    for i, (st, aid) in enumerate(first): c.set('p2', WAKE + i, WAKE + i, act_st_name=st, action_id=aid, action_frame=0)
    if move:
        c.set('p2', k, k + 40, act_st_name=state, action_id=move, action_frame=lambda i: i - k)
        if move == DP_OD: c.set('p2', k + 1, 320, drive=40000)
        if state == 'SUPER': c.set('p2', k + 1, 320, super=20000)
    return dict(charge=None, frames=c.frames, hits=c.hits, move_names=json.loads(json.dumps(NAMES)), projectiles=[], stats=[],
                info=dict(p1_char='Ryu', p2_char='Ken', p1_name='P1-Test', p2_name='P2-Test', replay_id='TESTT289', round_results=[dict(finish_type=0, round=1, win_player=0)]))


def wake(*a, **kw):
    d = cap(*a, **kw)
    char, mn = A.label_capture(d)
    wakes, _, _ = R.facts_from_capture(None, loaded=(d, char, mn))
    assert len(wakes) == 1
    return wakes[0]


@pytest.mark.parametrize('first', [WALKED, ROSE, KARA, WALKED + KARA, KARA * 3, ROSE * 6])
def test_an_od_is_a_reversal(first):
    w = wake(first)
    assert (w['reversal'], w['reversal_move'], w['rev_drive']) == ('od', 'Shoryuken (OD)', 2.0)
    assert (w['def_move'], w['def_frames'], w['ev_drive']) == ('Ken Shoryuken (OD)', len(first), 2.0)   # both steps see the same one


@pytest.mark.parametrize('first', [WALKED, KARA])
def test_a_plain_special_and_a_super_are_too(first):
    w = wake(first, move=DP)
    assert (w['reversal'], w['rev_drive']) == ('special', 0.0)
    w = wake(first, move=SUPER, state='SUPER')
    assert (w['reversal'], w['rev_level'], w['rev_super']) == ('super', 'SA1', 1.0)
    assert not w['reversal_move'].startswith('2MK')                  # named by the super, not by the normal before it


@pytest.mark.parametrize('first, move, option', [
    (KARA * 12, DP_OD, 'normal'),                # a real 2MK cancelled into the OD on its 13th frame
    (KARA * 4, DP_OD, 'normal'),                 # the first length at which a normal can have hit
    (WALKED + KARA * 12, DP_OD, 'normal'),
    (KARA * 20, None, 'normal'),
    ([('JUMP', STAND)] * 4, DP_OD, 'njump'),
    (ROSE * 7, DP_OD, 'invrev'),                 # past the reversal window
])
def test_no_reversal(first, move, option):   # as before
    w = wake(first, move=move)
    assert (w['reversal'], w['rev_drive']) == (None, 0.0)
    if option != 'njump': assert w['def_option'] == option


@pytest.mark.parametrize('first', [WALKED, ROSE])
def test_a_normal_after_a_step_cancelled_into_a_super(first):   # as before: the super 5 frames later belongs to the 2MK
    w = wake(first + KARA * 5, move=SUPER, state='SUPER')
    assert (w['reversal'], w['rev_super'], w['def_option'], w['def_move']) == (None, 0.0, 'normal', 'Ken 2MK')


@pytest.mark.parametrize('n', [4, 11, 19])
def test_a_wakeup_normal_cancelled_into_a_super(n):   # not a reversal either: the first action is the 2MK (shog, 2026-12-29)
    w = wake(KARA * n, move=SUPER, state='SUPER')
    assert (w['reversal'], w['rev_super'], w['def_option'], w['def_move']) == (None, 0.0, 'normal', 'Ken 2MK')


def test_the_backfill_changes_only_the_missed_ones(tiny_db, tmp_path):
    con, db = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    for sk, first in (('S1', WALKED), ('S2', KARA * 12)):
        p = tmp_path / f'{sk}.json'; p.write_text(json.dumps(cap(first)), encoding='utf-8')
        con.execute("INSERT INTO sets (set_key, focus_player_id, opp_player_id) VALUES (?, 1, 2)", (sk,))
        con.execute("INSERT INTO games (set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?, ?, 1, ?, 1, 2, 'Ryu', 'Ken')", (sk, 'G' + sk, str(p)))
        R.store(con, sk)
    con.execute("UPDATE wake_ups SET reversal = NULL, reversal_move = NULL, rev_drive = 0, rev_result = NULL")   # as the old code stored them
    con.commit(); R.rescore(con)
    stat = lambda sk, m: con.execute('SELECT value FROM set_stats WHERE set_key = ? AND player_id = 1 AND metric = ?', (sk, m)).fetchone()[0]
    rows = lambda: con.execute('SELECT * FROM wake_ups ORDER BY set_key').fetchall()
    before = rows(); assert stat('S1', 'rev_faced') == 0
    out = R.backfill_missed(db, workers=1, quiet=True)
    assert (out['checked'], out['games'], out['changed'], out['sets'], out['skipped'], out['kinds']) == (1, 1, 1, 1, 0, {'od': 1})
    assert con.execute("SELECT reversal, reversal_move, rev_drive FROM wake_ups WHERE set_key = 'S1'").fetchone() == ('od', 'Shoryuken (OD)', 2.0)
    assert rows()[1] == before[1]
    assert (stat('S1', 'rev_faced'), stat('S2', 'rev_faced')) == (1, 0)
    assert R.backfill_missed(db, workers=1, quiet=True)['changed'] == 0
