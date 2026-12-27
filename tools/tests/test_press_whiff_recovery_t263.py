"""One press that goes on under another action id is one press (T-263). Synthetic frames only.

Many normals finish a whiff on a second action id with the same name (2MP -> 2MP at frame 10, the count running on); the
press rule read the change as another press, so one whiff became a 'whiff' and a second poke, often 'got punish counter'.
A real press always starts its action from the first frame, whatever the ids are.
"""
import pytest

import shared_core_turns as T

IDLE, MP, MP_W, LP, LP2, HP, HP_HIT, HP_OD, KK, ODD, WH = 1, 627, 629, 600, 601, 606, 607, 608, 616, 609, 605
NAMES = {IDLE: 'BAS_STD_Loop', MP: '2MP', MP_W: '2MP', LP: '5LP', LP2: '5LP', HP: '5HP', HP_HIT: '5HP_HIT', HP_OD: 'Kick_OD', KK: 'Kick',
         ODD: '_609', WH: '4HP'}
FD = {'frames': {'2MP': [7, 3, 13], '5LP': [4, 3, 8], '5HP': [9, 4, 20], '4HP': [9, 4, 20]}}   # [startup, active, recovery]
P = 60


def game(steps, n=200, d_state=None, start=P, extra=None):
    """p1 does steps [(action id, first action frame, frames)] back to back from `start`, idle elsewhere; the defender stands
    unless d_state(k) gives (state, blockstun)."""
    acts, k = {}, start
    for aid, af, ln in steps:
        for j in range(ln): acts[k + j] = (aid, af + j)
        k += ln
    fr = []
    for i in range(n):
        aid, af = acts.get(i, (IDLE, i % 40))
        st, bs = d_state(i) if d_state else ('FOOTWORK', 0)
        fr.append(dict(i=i + 1, round=0, round_timer=90,
                       p1=dict(act_st_name='ATCK' if i in acts and aid != IDLE else 'FOOTWORK', action_id=aid, action_frame=af, blockstun=0, posX=0.0),
                       p2=dict(act_st_name=st, action_id=IDLE, action_frame=0, blockstun=bs, posX=3.0)))
    for i, kw in (extra or {}).items(): fr[i]['p1'].update(kw)
    return fr


mname = lambda names, side, aid: NAMES.get(aid, '')
presses = lambda fr: T._presses(fr, 'p1', 1, len(fr), None, mname, lambda a, b: False)


def pokes(fr, hits=()):
    return T.pokes(fr, None, {'p1': 'A', 'p2': 'D'}, {'p1': 'Cammy', 'p2': 'Ryu'}, {'p1': 'p2', 'p2': 'p1'}, mname, lambda n, c: n, 'R1',
                   list(hits), lambda c: FD, lambda a, b: False)


WHIFF = [(MP, 0, 10), (MP_W, 10, 16)]        # 627 for 10 frames, then 629 from its frame 10


def test_a_whiffed_normal_with_a_second_id_is_one_press():
    fr = game(WHIFF)
    assert presses(fr) == [P]                                  # before T-263: [P, P + 10]
    assert [(r['move'], r['result']) for r in pokes(fr)] == [('2MP', 'whiff')]


def test_punished_in_the_whiff_recovery_is_one_got_punish_counter():
    """The punisher hits on the second id: one row, with what happened to the press, like a normal without a second id."""
    k = P + 15
    fr = game([(MP, 0, 10), (MP_W, 10, 5)])
    for j in range(k, k + 25): fr[j]['p1'].update(act_st_name='DAMAGE', action_id=IDLE)
    hit = dict(frame=fr[k]['i'], attacker='D', victim='A', damage=900, hit_kind='punish counter', starter='2MP', blocked=False)
    rows = pokes(fr, [hit])
    assert [(r['result'], r['reward']) for r in rows] == [('got punish counter', -900)]   # before: a whiff row too, and the damage twice
    m = T.metrics([], [], 'A', [], rows)
    assert (m['pokes'] + m['neutral_cancellables'], m['poke_whiffs'] + m['neutral_cancellable_whiffs'], m['poke_got_hit'] + m['neutral_cancellable_got_hit']) == (1, 0, 1)


def test_after_a_whiff_the_next_press_is_the_next_action():
    fr = game([*WHIFF, (IDLE, 0, 3), (LP, 0, 14)])
    a, b = pokes(fr)
    assert (a['result'], a['follow'], a['next_move']) == ('whiff', 'button', '5LP')   # before: follow 'button', next_move '2MP'
    assert b['move'] == '5LP'


@pytest.mark.parametrize('steps, n', [
    ([(LP, 0, 9), (LP2, 0, 9)], 2),                 # rapid lights: the next one starts from its own first frame
    ([(LP, 0, 9), (LP, 0, 9), (LP, 0, 14)], 3),     # the same id again
    ([(MP, 0, 10), (MP_W, 10, 16), (MP, 0, 10), (MP_W, 10, 16)], 2),   # two whiffs, the second pressed as the first ends
    ([(LP, 0, 9), (HP, 0, 20)], 2),                 # a chain into another normal
    ([(LP, 0, 9), (HP, 1, 20)], 2),                 # ... first seen on its frame 1
])
def test_real_presses_stay_presses(steps, n):
    assert len(presses(game(steps))) == n


def test_a_new_use_stays_a_press_whatever_the_count():
    assert len(presses(game(WHIFF, extra={P + 10: dict(use_start=True)}))) == 2   # T-214: the label pass saw a new use


@pytest.mark.parametrize('steps', [
    [(WH, 0, 12), (ODD, 12, 20)],                    # a second id the move list has no name for
    [(HP, 0, 9), (HP_HIT, 0, 20)],                   # the part on hit, counted from 0
])
def test_other_ways_a_normal_goes_on(steps):
    assert presses(game(steps)) == [P]


def test_a_tap_out_of_a_hold_or_tap_start_is_one_press():
    """Ed's 5HP: a shared start (tap_start, labelled by the move it became), then the tap's own id from 0."""
    fr = game([(HP, 0, 5), (HP_HIT, 0, 20)])
    NAMES_ = dict(NAMES); NAMES_[HP_HIT] = '5HP'
    for j in range(P, P + 5): fr[j]['p1']['tap_start'] = True
    f = lambda: T._presses(fr, 'p1', 1, len(fr), None, lambda n, s, a: NAMES_.get(a, ''), lambda a, b: False)
    assert f() == [P]
    for j in range(P, P + 5): del fr[j]['p1']['tap_start']
    assert f() == [P, P + 5]                          # without the mark: two uses of the same button


def test_the_od_version_is_another_move():
    a = dict(act_st_name='SPECIAL', action_id=HP_OD, action_frame=8); b = dict(act_st_name='SPECIAL', action_id=KK, action_frame=7)
    assert not T.goes_on(None, 'p1', mname, a, b)
    a.update(act_st_name='ATCK', action_id=HP_HIT, action_frame=0); b.update(act_st_name='ATCK', action_id=HP, action_frame=9)
    assert T.goes_on(None, 'p1', mname, a, b)
    a['act_st_name'] = 'SPECIAL'
    assert not T.goes_on(None, 'p1', mname, a, b)     # a part counted from 0 joins normals only


def test_a_blocked_normal_with_a_second_id_leaves_the_attacker_free():
    """After a block the second id isn't the attacker going on: the measured advantage counts to the first free frame."""
    fr = game([(MP, 0, 10), (MP_W, 10, 12)])
    assert T._att_free(fr, 'p1', P + 7, P, None, mname, lambda a, b: False) == (P + 22, 'free')   # before: (P + 10, 'press')
    fr = game([(LP, 0, 9), (LP2, 0, 9)])
    assert T._att_free(fr, 'p1', P + 4, P, None, mname, lambda a, b: False) == (P + 9, 'press')
