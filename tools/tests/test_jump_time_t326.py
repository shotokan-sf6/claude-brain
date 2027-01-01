"""T-326 (2027-01-01): an anti-air special that came just too late, a throw at a jump, the frames left after the defender's own button and
how long a DP took to input: the jump_ins columns, their counters and metrics, and the stored sets.

Every test fails on the code before: a late one read 'none', a throw 'other button', and the columns did not exist. Synthetic captures
only (the helpers of test_jump_answers_t321): Ryu (p1) jumps at Ken (p2) on frame 100, the jump kick arrives on 138.
"""
import sqlite3

import pytest

import shared_core_antiair as J
from shotokan import jumpanswers as JA, metrics as M, store
from test_jump_answers_t321 import (names, db, q, quiet, bits, jump, stick, move, read, answer, row,   # noqa: F401  (fixtures)
                                    START, HIT, LP, MP, LK, LP5, MP5, HADO, DP, DMG)

THROW = 960


@pytest.fixture(autouse=True)
def throw_name(names, monkeypatch):
    import test_wakeup_tech_t254 as W
    monkeypatch.setattr(W, 'NAMES', {s: {**n, '0960': 'NGS_STD'} for s, n in W.NAMES.items()})


def hit(n=320):
    c = jump(block=False, n=n); c.set('p2', HIT, HIT + 20, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: HIT + 21 - i); return c


# ---- late ------------------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('after, want', [(1, 'late'), (3, 'late'), (4, 'none')])
def test_a_finished_623_up_to_three_frames_after_the_hit_is_late(after, want):
    c = hit(); stick(c, HIT + after, 6, 2, 3, button=LP)
    assert answer(c) == (want, None, 0)   # not an attempt in time: the misinput share keeps its base


def test_late_needs_the_motion_the_button_and_a_hit():
    c = hit(); stick(c, HIT + 2, 6, 3, button=LP); assert answer(c)[0] == 'none'            # a walk up into a crouch
    c = hit(); stick(c, HIT + 2, 6, 2, 3, button=MP | LK); assert answer(c)[0] == 'none'      # a throw, Drive Impact or parry
    c = hit(); stick(c, HIT + 2, 6, 2, 3, button=LK); assert answer(c)[0] == 'none'           # not the anti-air's button
    c = jump(); stick(c, HIT + 2, 6, 2, 3, button=LP); assert answer(c)[0] == 'none'          # blocked: that many come by accident
    c = hit(); stick(c, HIT + 2, 6, 2, 3, button=LP); assert answer(c, control=1) == ('none', None, None)


def test_a_motion_begun_after_the_hit_is_not_late():
    c = hit()
    for i, n in ((HIT + 1, 6), (HIT + 2, 2), (HIT + 3, 3)): c.set('p2', i, i, input=bits(n, 1) | (LP if n == 3 else 0), input_side=1)
    assert answer(c)[0] == 'none'


def test_a_button_without_a_move_before_it_is_late_too_and_a_move_is_not():
    c = hit(); stick(c, HIT + 2, 6, 2, 3, button=LP); c.set('p2', 130, 131, input=MP)
    assert answer(c)[0] == 'late'
    move(c, 130, MP5)
    assert answer(c)[:2] == ('other button', '5MP')


def test_only_the_motions_that_hold_up():
    assert set(J.LATE_MOTIONS) <= set(J.MOTIONS) and J.LATE_MOTIONS['236'] == ('Ingrid',) and '214' not in J.LATE_MOTIONS
    fr = [dict(p2=dict(input=bits(int(n), 0) | (LP if i == 9 else 0), input_side=0)) for i, n in enumerate('55522233666')]
    assert J.late_press(fr, 'p2', 7, 'Ingrid', {('236', J.PUNCH)}) and not J.late_press(fr, 'p2', 7, 'Rashid', {('236', J.PUNCH)})
    fr = [dict(p2=dict(input=bits(int(n), 0) | (LP if i == 9 else 0), input_side=0)) for i, n in enumerate('55555555236')]
    assert not J.late_press(fr, 'p2', 7, 'Ingrid', {('236', J.PUNCH)})   # begun after the hit


# ---- a throw ----------------------------------------------------------------------------------------------------------------------

def test_a_throw_at_the_jump_is_its_own_answer():
    c = jump(); stick(c, 120, 4, button=LP | LK); move(c, 120, THROW)
    assert answer(c) == ('throw', 'Throw attempt', 0)


def test_a_throw_from_before_they_could_react_is_no_answer():
    c = hit(); stick(c, START, 6, button=LP | LK); move(c, START, THROW, last=129); c.set('p2', START, 129, margin_frame=30)
    r = read(c); assert (r['answer'], r['frames_left']) == ('none', 8)


# ---- frames left ------------------------------------------------------------------------------------------------------------------

def own(c, last, start=90, aid=MP5, margin=20):
    move(c, start, aid, last=last); c.set('p2', start, last, margin_frame=margin); return c


def test_frames_left_from_the_frame_they_are_free():
    assert read(own(jump(), 109))['frames_left'] == 28      # free on 110, the jump arrives 38 after 100
    assert read(own(jump(), 111))['frames_left'] == 26      # a whiff that runs 2 frames past its let-go frame
    assert read(jump())['frames_left'] is None
    assert read(own(jump(), 95))['frames_left'] is None     # over before the jump


def test_frames_left_when_the_jump_cut_the_button_short():
    c = own(jump(block=False), HIT - 1, start=99, margin=41); c.set('p2', HIT, HIT + 20, act_st_name='DAMAGE', action_id=DMG, hitstun=9)
    r = read(c); assert (r['defender_free'], r['frames_left']) == (False, -2)


def test_no_frames_left_when_it_cannot_be_read():
    c = own(jump(), 109); c.set('p2', 103, 106, hitstop=3); assert read(c)['frames_left'] is None           # the button met the jump
    c = own(jump(), 104); move(c, 105, LP5, last=115); assert read(c)['frames_left'] is None                  # the next button came before they could react
    c = own(jump(), 109); c.set('p2', 90, 109, act_st_name='SPECIAL', action_id=HADO); assert read(c)['frames_left'] is None
    c = own(jump(), 109); c.set('p2', 90, 109, posY=0.5); assert read(c)['frames_left'] is None
    for lab in ('Drive Rush', '5[HK] (hold)', '5MP~MP', 'Prowler Stance', 'j.HK'): assert J.NOT_A_BUTTON.match(lab), lab
    assert not J.NOT_A_BUTTON.match('5MP') and not J.NOT_A_BUTTON.match('Throw attempt')


def test_a_move_that_goes_on_under_a_second_id_is_one_button():
    c = own(jump(), 112, margin=23); c.set('p2', 100, 112, action_id=LP5)   # the count runs on (T-263)
    assert read(c)['frames_left'] == 25


def test_the_arrival_goes_by_the_jumper_and_the_zones_are_seans():
    assert (J.arrives('Ryu', 'forward'), J.arrives('Dhalsim', 'neutral'), J.arrives('someone new', 'forward')) == (38, 48, 38)
    assert [J.zone(n) for n in (None, -5, 0, 6, 7, 14, 15, 30)] == [None, 'nt', 'nt', 'f1', 'f7', 'f7', 'f15', 'f15']
    assert (J.zone(1), [z[1] for z in J.ZONES]) == ('f1', ['no time', '1-6 frames', '7-14 frames', '15 frames or more'])
    assert [z[0] for z in M.JUMP_ZONES] == [z[0] for z in J.ZONES]


# ---- DP input time ----------------------------------------------------------------------------------------------------------------

def dp(text, at=128):
    """Ken's stick as one digit a frame, the button on the last one, and the DP that comes out."""
    c = jump(block=False); c.set('p1', at + 4, at + 20, act_st_name='DAMAGE', action_id=DMG); c.set('p2', 1, 320, input_side=1)
    for i, n in enumerate(text): c.set('p2', at - len(text) + 1 + i, at - len(text) + 1 + i, input=bits(int(n), 1) | (LP if i == len(text) - 1 else 0))
    return read(move(c, at, DP, 'SPECIAL'))


@pytest.mark.parametrize('text, want', [
    ('5623', 3), ('566223333', 8), ('56563323', 5),     # the best there is; a slower one; the 6 before it was not the motion's
    ('566632336', 8), ('5666666623', 9),                 # 6 3 2 3 6 began at the 6; 7 frames of it still a slow start
    ('56666666623', None), ('666666666666623', None),    # 8 and more: a walk, where the motion began can't be seen
])
def test_dp_input_time(text, want):
    r = dp(text); assert (r['answer'], r['dp_input']) == ('stopped', want)


def test_only_a_dp_has_an_input_time():
    c = jump(); stick(c, 128, 6, 2, 3, button=LP); move(c, 128, LP5); assert read(c)['dp_input'] is None   # a misinput
    c = jump(); stick(c, 126, 5, button=MP); move(c, 126, MP5); assert read(c)['dp_input'] is None


def test_what_the_frames_left_leave_for_a_dp():
    """Begun on the first free frame, an 8-frame DP is out 8 - 1 frames later and must be out a frame before the arrival: 8 left is enough, 7 isn't."""
    assert J.DP_FRAMES == 8 and J.dp_time(None) is None
    assert [J.dp_time(n) for n in (-3, 0, 1, 7, 8, 30)] == ['none', 'none', 'early', 'early', 'after', 'after']
    assert [J.dp_time(n, 12) for n in (0, 1, 11, 12)] == ['none', 'early', 'early', 'after']
    assert [J.dp_time(n, 10.3) for n in (10, 11)] == ['early', 'after'] and J.dp_time(1, 1) == 'after'   # a player's own average


# ---- counters, metrics, stored sets -------------------------------------------------------------------------------------------------

def test_the_counters():
    rows = [row('late'), row('throw'), row('none'), row('stopped', sp=1), row(None, free=False)]
    for x, left, dp_ in zip(rows, (None, 7, 14, 30, 2), (None, None, None, 9, None)): x.update(frames_left=left, dp_input=dp_, late_read=True)
    m = J.summary(rows, 'p2')
    assert [m['jump_ins_' + k] for k in ('ans_n', 'ready', 'went', 'went_stopped', 'late', 'threw', 'aa_special', 'misinput')] == [4, 3, 2, 1, 1, 1, 1, 0]
    assert [m['jump_ins_' + k] for k in ('nt', 'f1', 'f7', 'f15', 'f1_ans', 'f7_ans', 'f7_none', 'f15_ans', 'dp_in_n', 'dp_in_f')] == [0, 1, 2, 1, 0, 2, 1, 1, 1, 9]
    assert m['jump_ins_throw'] == 0   # the context after a throw keeps its own counter
    assert J.zone_counts([row('none'), {**row('none'), 'answer': None}]) == {}   # unknown, not zero


def test_the_late_share_is_of_the_jumps_a_late_one_can_be_read_for():
    a = [dict(row('late'), late_read=True)] * 2 + [dict(row('none'), late_read=True)] * 18; b = [dict(row('none'), late_read=False)] * 30
    assert M.compute('anti_air_late_pct', J.answer_counts(a + b)) == 10.0
    m = J.answer_counts(b); assert m['jump_ins_late_n'] == 0 and M.compute('anti_air_late_pct', m) is None   # Modern or an unreadable motion: no value, not 0%
    m = J.answer_counts([row('none')] * 30); assert 'jump_ins_late_n' not in m and M.compute('anti_air_late_pct', m) is None   # rows from before


def test_who_a_late_one_can_be_read_for():
    got = {ch: bool(J.late_motions(ch, J.motions_of(ch, False))) for ch in ('Cammy', 'Ryu', 'Ingrid', 'Chun-Li', 'Guile', 'Rashid', 'AKI', 'C.Viper', 'Zangief')}
    assert got == {**dict.fromkeys(('Cammy', 'Ryu', 'Ingrid', 'Chun-Li', 'Guile'), True), **dict.fromkeys(('Rashid', 'AKI', 'C.Viper', 'Zangief'), False)}
    assert not J.late_motions('Cammy', J.motions_of('Cammy', True)) and not J.late_motions('Cammy', J.motions_of('Cammy', None))
    assert read(jump())['late_read'] is True and read(jump(), control=1)['late_read'] is False


def test_a_jump_with_no_time_left_is_apart_and_not_called_a_miss():
    rows = [dict(row('none'), frames_left=n) for n in (-4, 0, 1, 6)] + [dict(row(None, free=False), frames_left=-1)]
    m = J.summary(rows, 'p2')
    assert [m['jump_ins_' + k] for k in ('nt', 'nt_ans', 'nt_none', 'f1', 'f1_ans', 'f1_none')] == [3, 2, 2, 2, 2, 2]
    assert (m['jump_ins_ans_n'], m['jump_ins_ready']) == (4, 0)   # they still count in the not-ready base
    by = {x.key: x for x in M.ALL}
    assert 'inhuman reaction time' in by['jump_faced_nt'].meaning and 'not missed anti-airs' in by['jump_faced_nt'].meaning
    assert 'anti_air_not_ready_nt_pct' not in by and 'jump_faced_f0' not in by and by['anti_air_not_ready_f1_pct'].den == 'jump_ins_f1_ans'


def test_the_metrics_read_them_and_blame_nobody():
    by = {m.key: m for m in M.ALL}; used = {n for m in M.ALL for n in m.stored()}
    assert {'jump_ins_late', 'jump_ins_threw', 'jump_ins_dp_in_f', 'jump_ins_nt', 'jump_ins_f1', 'jump_ins_late_n', 'jump_ins_f7_none', 'jump_ins_f15_ans'} <= used
    for k in ('anti_air_late_pct', 'anti_air_threw_pct', 'dp_input_frames', 'jump_faced_f7', 'anti_air_not_ready_f7_pct'):
        assert not any(w in f'{by[k].label} {by[k].meaning}'.lower() for w in ("didn't", 'did nothing', 'pressed nothing', 'tried')), k
    assert (by['dp_input_frames'].kind, by['dp_input_frames'].min_n) == ('ratio', 10)
    t = by['anti_air_threw_pct']; assert 'throw or tech' in t.label and 'threw' not in f'{t.label} {t.meaning}'.lower()   # the same buttons


def test_a_set_stored_by_t321_gets_the_new_columns_and_keeps_the_rest(db, tmp_path):
    con = store.connect(db); con.execute("UPDATE jump_ins SET answer = 'none', aa_special = 0, pressed = 'kept'"); con.commit(); con.close()
    c = str(tmp_path / 'cache.db'); assert JA.write(db, None, 1, c, say=quiet)['sets'] == 1
    assert q(db, 'SELECT answer, answer_move, aa_special, frames_left, dp_input, pressed, jump_attack FROM jump_ins') == [('misinput', '5LP', 1, None, None, 'kept', 'an old name')]
    got = dict(q(db, "SELECT metric, value FROM set_stats WHERE player_id = 2")); assert (got['jump_ins_late'], got['jump_ins_late_n'], got['jump_ins_f7'], got['jump_ins_dp_in_n']) == (0, 1, 0, 0)


def test_the_table_has_the_zones_and_the_input_times():
    con = sqlite3.connect(':memory:')
    con.executescript('CREATE TABLE sets (set_key, played_date, ranked, excluded); CREATE TABLE games (set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char, p1_mr, p2_mr, p1_control, p2_control);'
                      'CREATE TABLE jump_ins (set_key, replay_id, defender_id, answer, aa_special, context, after_whiff, defender_free, cancel_from, jump_type, direction, frames_left, dp_input)')
    con.execute("INSERT INTO sets VALUES ('A', '2027-01-01', 1, NULL)"); con.execute("INSERT INTO games VALUES ('A', 'A', 1, 2, 'Ryu', 'Ken', 1500, 1500, 0, 0)")
    for n, a, free, left, t in ((11, 'stopped', 1, None, 9), (2, 'none', 1, 8, None), (1, 'late', 1, 8, None), (1, None, 0, -2, None)):
        con.executemany("INSERT INTO jump_ins VALUES ('A', 'A', 2, ?, 0, 'neutral', NULL, ?, NULL, 'jump', 'forward', ?, ?)", [(a, free, left, t)] * n)
    L = JA.table(con).splitlines(); rows = [l for l in L if l.startswith('everyone')]
    assert rows[0].split()[1] == '14' and '7.1%' in rows[0]                          # the one they were never free for isn't an answer; late 1 of 14
    assert [x for x in rows[2].split('  ') if x.strip()][1].strip() == '1, not ready - of 0' and '3, not ready 66.7% of 3' in rows[2]
    assert rows[3].split() == ['everyone', '11', '9.0', '9.0', '1', '0', '3', '0', 'of', '4']   # no time, begin early, whole input at 8; at their average of 9
    assert any('inhuman reaction time' in l and 'not missed anti-airs' in l for l in L)
    con.execute('UPDATE games SET p2_control = 1'); k = [l for l in JA.table(con).splitlines() if l.startswith('everyone')][0]
    assert '7.1%' not in k.split('66')[0] and len(k.split()) == len(rows[0].split())    # Modern: no late share, not 0%
