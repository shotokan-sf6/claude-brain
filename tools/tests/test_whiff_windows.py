"""Whiff-punish windows (T-137, shog approved 2026-12-18; shared_core_whiffs.py, shotokan/whiffs.py) on hand-built frames:
W1 a landed punish of a 15f+ window while free is a chance whatever the reach says (short windows and 'busy' stay out);
a move whose action ID changes part-way is one move; W2 a whiffer without a box library takes the learned hurtbox front
when the punisher has a library; whiffs learn builds that table from punished whiffs. Made-up characters only."""
import pytest

import shared_core_whiffs as W
from shotokan import framedata as F, whiffs as WF

P, WH = 'TestPunisher', 'TestWhiffer'   # not real characters: their frame data and boxes exist only in these tests
FD = {
    WH: {'frames': {'2MP': [7, 3, 16], '5MK': [9, 3, 18], '5LP': [4, 2, 8]}},
    P: {'frames': {'2MK': [8, 3, 18], '5LP': [4, 2, 8]}, 'reach_vs_move': {'2MK': [1.0, 1.3, 9], '5LP': [0.8, 1.0, 9]},
        'reach': {'2MK': [1.0, 1.3, 9], '5LP': [0.8, 1.0, 9]}},
}
NAMES = {'p1': {627: 'ATK_2MP', 629: 'ATK_2MP', 640: 'ATK_5MK', 650: 'ATK_5LP'},
         'p2': {632: 'ATK_2MK', 1: 'BAS_STD_Loop', 9: 'BAS_FORWARD_START', 217: 'DMG_DM'}}


def mname(names, side, aid):
    return names.get(side, {}).get(aid, '_%d' % aid) if aid is not None else ''


def side(aid, af=0, st='WALK', x=0.0, margin=None):
    return dict(action_id=aid, action_frame=af, act_st_name=st, posX=x, margin_frame=margin, hitstun=0, blockstun=0)


def frames(whiff, n_before=5, gap=1.5, punisher=None, hit_at=None, total=60):
    """p1 whiffs: whiff = [(action id, frames, margin)] run back to back (the action frame counts on across them);
    p2 stands `gap` away walking, or punisher(i) -> p2 side dict; hit_at: frame index where p1 goes into DAMAGE."""
    out, i = [], 0
    for k in range(n_before):
        out.append(dict(fight_st=4, round=0, round_timer=99, p1=side(1, k, 'STAND', 0.0), p2=side(9, k, 'WALK', gap)))
    af = 0
    for aid, n, margin in whiff:
        for _ in range(n):
            out.append(dict(fight_st=4, round=0, round_timer=99, p1=side(aid, af, 'ATCK', 0.0, margin), p2=side(9, af, 'WALK', gap)))
            af += 1
    while len(out) < total:
        out.append(dict(fight_st=4, round=0, round_timer=98, p1=side(1, 0, 'STAND', 0.0), p2=side(9, 0, 'WALK', gap)))
    for i, f in enumerate(out):
        if punisher: f['p2'] = punisher(i, f['p2'])
        if hit_at is not None and hit_at <= i < hit_at + 10:
            f['p1'] = side(217, i - hit_at, 'DAMAGE', 0.0, 19)
    return out


def run(fr, chars=None):
    chars = chars or {'p1': WH, 'p2': P}
    return W.whiff_windows(fr, NAMES, {'p1': 'W', 'p2': 'P'}, chars, {'p1': 'p2', 'p2': 'p1'},
                           lambda c: FD.get(c, {}), mname, lambda n, c=None: (n or '').replace('ATK_', ''), 'R1')


@pytest.fixture(autouse=True)
def no_boxes(monkeypatch):
    """No box libraries and no learned fronts unless a test sets them (the real frame_data\\ files stay out)."""
    monkeypatch.setattr(W, '_BOX', {'testpunisher': None, 'testwhiffer': None})
    monkeypatch.setattr(W, '_LEARNED', {'fronts': {}}, raising=False)   # raising=False: the pre-T-137 module has none


def test_move_split_over_two_action_ids_is_one_whiff():
    # 2MP runs as action 627 (frames 0-9) then 629 (frames 10-25, the frame count going on); margins 26 and 28 -> recovery from
    # frame 9, window 19 (the whiff's own let-go, T-264; 17 before). p2 is free (walking) when it starts and presses 2MK on 2MP frame 14, hitting on frame 21.
    press = 5 + 14
    def p2(i, s):
        return side(632, i - press, 'ATCK', 1.5) if press <= i < press + 18 else s
    fr = frames([(627, 10, 26), (629, 11, 28)], punisher=p2, hit_at=5 + 21)
    rows = [r for r in run(fr) if r['whiffer'] == 'W']
    # before T-137: the 627 part was skipped (cut short) and the 629 part read as a new whiff with its window starting
    # on 2MP frame 19, where p2's own 2MK was already out: 'busy', no chance
    assert len(rows) == 1
    r = rows[0]
    assert (r['move'], r['window'], r['punisher_state'], r['result']) == ('2MP', 19, 'WALK', 'punished')
    assert r['chance'] and r['why'] is None


def test_continues_only_when_the_action_frame_counts_on():
    # a new action ID carries the move on only with the same move name and the next action frame; frame 0 is a new move
    assert W.continues(dict(round=0, p1=side(627, 9)), dict(round=0, p1=side(629, 10)), 'p1', NAMES, mname)
    assert not W.continues(dict(round=0, p1=side(627, 9)), dict(round=0, p1=side(629, 0)), 'p1', NAMES, mname)
    assert not W.continues(dict(round=0, p1=side(627, 9)), dict(round=1, p1=side(627, 10)), 'p1', NAMES, mname)


def test_punish_out_of_contact_reach_counts_as_a_chance():
    # 5MK (9 + 3 active, margin 30 -> window 19) whiffs at 2.5 units; p2's contact reach is 1.0 / 0.8: out of reach.
    # p2 walks in and hits it anyway: W1, the hit proves the reach
    press = 5 + 16
    def p2(i, s):
        return side(632, i - press, 'ATCK', 1.2) if press <= i < press + 18 else s
    fr = frames([(640, 30, 30)], gap=2.5, punisher=p2, hit_at=5 + 23)
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert r['result'] == 'punished' and r['window'] == 19
    assert r['chance'] and r['why'] is None          # before T-137: chance False, why 'out of reach'


def test_unpunished_out_of_reach_stays_out():
    fr = frames([(640, 30, 30)], gap=2.5)
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert r['result'] == 'no chance' and not r['chance'] and r['why'] == 'out of reach'


def test_punished_short_window_stays_out():
    # 5LP: 4 + 2 active, margin 14 -> window 9: under MIN_WINDOW, a punish there is a spacing trap, not a chance
    press = 5 + 6
    def p2(i, s):
        return side(632, i - press, 'ATCK', 1.0) if press <= i < press + 18 else s
    fr = frames([(650, 14, 14)], gap=1.0, punisher=p2, hit_at=5 + 12)
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert r['result'] == 'punished' and r['window'] == 9
    assert not r['chance'] and r['why'] == 'short window'


def test_punished_while_busy_stays_out():
    # p2 is in their own move (an attack started before the whiff) when the recovery starts: 'busy' is unchanged by T-137
    def p2(i, s):
        return side(632, i, 'ATCK', 1.0) if i < 5 + 30 else s
    fr = frames([(640, 30, 30)], gap=1.0, punisher=p2, hit_at=5 + 25)
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert r['result'] == 'punished' and not r['chance'] and r['why'] == 'busy'


def _pressed_during_active(before):
    # 5MK (9 + 3 active, margin 30): starts on frame 5, recovery from frame 16. p2 is `before` until frame 13, then presses
    # 2MK (action 632) during the 5MK's active frames; it is still out at the window start and hits on frame 25
    press = 5 + 8
    def p2(i, s):
        if i < press: return side(1, i, before, 1.0)
        return side(632, i - press, 'ATCK', 1.0) if i < press + 18 else s
    return frames([(640, 30, 30)], gap=1.0, punisher=p2, hit_at=5 + 20)


def test_button_pressed_into_the_whiff_is_not_busy():
    # G6 R3 @98 kind (shog, 2026-12-18): the button out at the window start is the punish itself, pressed after the whiff
    # started from a free state. Before T-137: 'busy', no chance
    r = [x for x in run(_pressed_during_active('SIT')) if x['whiffer'] == 'W'][0]
    assert r['punisher_state'] == 'ATCK' and r['result'] == 'punished'
    assert r['chance'] and r['why'] is None


def test_wake_up_reversal_into_a_meaty_stays_busy():
    # G2 R2 @95 kind: the punisher was getting up, the action is a reversal, not a button pressed into a whiff
    r = [x for x in run(_pressed_during_active('GETUP')) if x['whiffer'] == 'W'][0]
    assert r['result'] == 'punished' and not r['chance'] and r['why'] == 'busy'


def _lib(reach):
    return {'moves': {}, '_by_input': dict(reach), 'idle': {'stand': 0.4}}


def test_learned_front_for_a_whiffer_without_boxes(monkeypatch):
    # p2 has a box library (2MK hitbox reach 1.5 from where it starts); the whiffer has none. 5MK whiffs at 2.0:
    # contact reach (1.0) says out of reach; 1.5 + the learned front 0.6 = 2.1 reaches
    monkeypatch.setitem(W._BOX, 'testpunisher', _lib({'2MK': 1.5, '5LP': 1.0}))
    fr = frames([(640, 30, 30)], gap=2.0)
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert r['why'] == 'out of reach'                 # no learned front for this move yet: contact reach, as before
    monkeypatch.setattr(W, '_LEARNED', {'fronts': {'testwhiffer': {'5MK': [0.6, 9]}}})
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert r['chance'] and r['result'] == 'missed' and r['best'] == '2MK'
    monkeypatch.setattr(W, '_LEARNED', {'fronts': {'testwhiffer': {'5MK': [0.4, 9]}}})
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert not r['chance'] and r['why'] in ('edge of reach', 'out of reach')   # 1.5 + 0.4 = 1.9 < 2.0


def test_learned_front_needs_the_punishers_library(monkeypatch):
    # no punisher library: contact reach stays (it is centre to centre against a live opponent, not a hitbox)
    monkeypatch.setattr(W, '_LEARNED', {'fronts': {'testwhiffer': {'5MK': [0.9, 9]}}})
    fr = frames([(640, 30, 30)], gap=2.0)
    r = [x for x in run(fr) if x['whiffer'] == 'W'][0]
    assert not r['chance'] and r['why'] == 'out of reach'


def _seed(con, rows):
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, focus_player_id, opp_player_id) VALUES ('S1', 1, 2)")
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES ('R1', 'S1', 1, 1, 2, ?, ?)", (WH, P))
    con.executemany("INSERT INTO whiff_windows (set_key, replay_id, round, round_timer, whiffer_id, punisher_id, move, window, distance, result, punish) "
                    "VALUES ('S1', 'R1', 1, 99, 1, 2, ?, 19, ?, ?, ?)", rows)


def test_learn_low_percentile_floor_and_min_n(tiny_db, monkeypatch):
    con, _ = tiny_db
    monkeypatch.setitem(W._BOX, 'testpunisher', _lib({'2MK': 1.5}))
    d5mk = [2.3, 2.4, 2.5, 2.6, 2.7, 2.8, 2.9, 3.0, 3.1, 3.2]           # samples 0.8 .. 1.7: the 20th percentile is 1.0
    d2mp = [1.6, 1.7, 1.8, 1.9, 2.0]                                     # samples 0.1 .. 0.5: under the body, floored
    rows = [('5MK', d, 'punished', '2MK') for d in d5mk] + [('2MP', d, 'punished', '2MK') for d in d2mp]
    rows += [('5LP', 2.5, 'punished', '2MK')] * 4                        # under MIN_N
    rows += [('5LP', 2.5, 'missed', None), ('5LP', 2.5, 'punished', 'Shoryuken')] * 3   # not punished / not a ground normal
    _seed(con, rows)
    t = WF.learn(con)
    f = t['fronts']['testwhiffer']
    assert f['5MK'] == [pytest.approx(1.0), 10]
    assert f['2MP'] == [WF.BODY, 5]
    assert '5LP' not in f
    assert any('testwhiffer' in line for line in WF.check(t))


def test_whiff_front_ships_whole():
    assert F.ships('whiff_front.json') and not F.is_character_file('whiff_front.json')
