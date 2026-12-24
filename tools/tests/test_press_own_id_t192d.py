"""A press takes its own move id's measured value when its label answers nothing (T-192, fourth part, 2026-12-23).

One label can cover versions with different values (Honda's Sumo Headbutt, Dee Jay's Double Rolling Sobat), so
framedata.lookup answers nothing for it; the frame's move id still names the version. The startup, gap, kind and follow of
strings, pokes' startup and the reference block advantage fall back to it. Before, those rows lost all of them.
Synthetic frames and made-up numbers only (ADR 0006).
"""
import json, os

import pytest

import shared_core_analyze as A
import shared_core_turns as T
from shotokan import framedata as FD

IDLE, M1, M2, STANCE, POKE, HELD = 1, 974, 976, 990, 659, 606
P1, P2 = '20261013', '20261217'
NAMES = {IDLE: 'BAS_STD_Loop', M1: 'Test Sobat', M2: 'Test Sobat', STANCE: 'Test Stance', POKE: '9HK', HELD: '5[HP]'}


def _mv(id, label, starts=9, **vals):
    f = {k: dict(dict(value=v[0], n=9, few=False), **v[1]) if isinstance(v, tuple) else dict(value=v, n=9, few=False) for k, v in vals.items()}
    return dict(id=id, name=label, label=label, input=None, kind='special', starts=starts, fields=f)


@pytest.fixture
def ref(tmp_path, monkeypatch):
    """ref(char, *moves): the measured table every reader sees (newest patch); no Capcom file."""
    monkeypatch.setenv('SHOTOKAN_FRAME_REF', str(tmp_path))

    def put(char, *moves, older=()):
        by = {P2: list(moves)}
        if older: by[P1] = list(older)
        json.dump({'characters': {char: by}}, open(tmp_path / 'move_frames.json', 'w'))
        FD.clear_cache(); T._MF.clear()
    yield put
    FD.clear_cache(); T._MF.clear()


def frames(presses, n=160, block=()):
    """p1 idle except presses [(first frame, id, frames)]; p2 stands, in blockstun over block [(first frame, frames)]."""
    fr = []
    for k in range(n):
        st, aid, af = 'FOOTWORK', IDLE, 0
        for p, a, ln in presses:
            if p <= k < p + ln: st, aid, af = 'ATCK', a, k - p
        bs = next((b + ln - k for b, ln in block if b <= k < b + ln), 0)
        fr.append(dict(i=k + 1, round=0, round_timer=90, p1=dict(act_st_name=st, action_id=aid, action_frame=af, blockstun=0, posX=0.0),
                       p2=dict(act_st_name='DEF' if bs else 'FOOTWORK', action_id=IDLE, action_frame=0, blockstun=bs, posX=1.0)))
    return fr


ARGS = (None, {'p1': 'A', 'p2': 'D'}, {'p1': 'Dee Jay', 'p2': 'Ryu'}, {'p1': 'p2', 'p2': 'p1'}, lambda names, side, aid: NAMES.get(aid % 100000, ''))
WIKI = {'character': 'Dee Jay'}


def pressure(fr):
    return T.pressure_strings(fr, *ARGS, lambda n, c: n, 'R1', [], lambda c: WIKI, lambda a, b: False, A.block_adv)


SOBAT = (_mv(M1, 'Test Sobat', startup=12, block_adv=6), _mv(M2, 'Test Sobat', startup=15, block_adv=-11))


def test_string_rows_take_the_press_ids_values(ref):
    ref('Dee Jay', *SOBAT)
    assert FD.lookup('Dee Jay', 'Test Sobat', 'startup') == (None, None)
    # M1 blocked and plus, the defender free on frame 50; M2 pressed on 52 is active on 52 + 14, a 4f button on 50 + 3
    rows = pressure(frames([(20, M1, 25), (52, M2, 30)], block=[(31, 19), (66, 10)]))
    assert [(r['startup'], r['wiki_adv'], r['kind'], r['gap']) for r in rows] == [(12, 6, 'opener', None), (15, -11, 'gapped', 13)]
    assert rows[0]['follow'] == 'gapped'                       # was 'next press' and 'unknown startup'


def test_after_block_and_punish_window_take_the_blocked_ids_advantage(ref):
    ref('Dee Jay', *SOBAT)
    ab = T.after_block(frames([(20, M2, 60)], block=[(31, 19)]), *ARGS, lambda n, c: n, 'R1', [], lambda a, b: False, A.block_adv)
    assert [(r['move'], r['wiki_adv']) for r in ab] == [('Test Sobat', -11)]
    fr = frames([(20, M2, 41)], block=[(31, 19)])
    for f in fr: f['fight_st'] = 4
    names = {'p1': {'%04d' % k: v for k, v in NAMES.items()}, 'p2': {'0001': 'BAS_STD_Loop'}}
    w = A.block_punish_windows(fr, names, *ARGS[1:4], 'R1')
    assert [(x['adv'], x['wiki_adv'], x['check']) for x in w] == [(-11, -11, 'ok (wiki -11)')]   # was 'unverified'


@pytest.mark.parametrize('left, kept', [(30, True), (3, False)])
def test_a_measured_punish_window_outweighs_the_ids_usual_advantage(ref, left, kept):
    """The id is +2 on its usual hit; blocked early the attacker still had 30 frames left when hit: a real window, kept as
    before. With 3 left it was none, and the id's value now says so (it was a window without a reference)."""
    ref('Dee Jay', _mv(M1, 'Test Sobat', block_adv=6), _mv(M2, 'Test Sobat', block_adv=2))
    fr = frames([(20, M2, 60)], block=[(31, 9)])
    for f in fr: f['fight_st'] = 4
    for k in range(20, 80): fr[k]['p1'].update(margin_frame=20 + left, end_frame=99)   # free `left` frames after the block ends
    fr[42]['p1'].update(act_st_name='DAMAGE', hitstun=10)
    w = A.block_punish_windows(fr, {'p1': {'%04d' % k: v for k, v in NAMES.items()}, 'p2': {'0001': 'BAS_STD_Loop'}}, *ARGS[1:4], 'R1')
    assert [(x['result'], x['adv'], x['wiki_adv'], x['check']) for x in w] == ([('punished', -30, None, 'unverified')] if kept else [])


def test_a_poke_takes_its_own_ids_startup(ref):
    ref('Dee Jay', _mv(POKE, '9HK', startup=10), _mv(687, '9HK', startup=11))
    rows = T.pokes(frames([(20, POKE, 30)]), *ARGS, lambda n, c: n, 'R1', [], lambda c: WIKI, lambda a, b: False)
    assert [(r['move'], r['startup']) for r in rows] == [('9HK', 10)]


def test_a_label_with_an_answer_keeps_it(ref):
    ref('Dee Jay', _mv(M1, 'Test Sobat', startup=12), _mv(M2, 'Test Sobat', startup=(15, {'few': True})))
    assert T.press_frames(WIKI, 'Test Sobat', 'Dee Jay', M2) == (12, None)


def test_only_a_firm_value_of_the_id_counts(ref):
    ref('Dee Jay', _mv(M1, 'X', block_adv=(-3, {'few': True})), _mv(M2, 'X', block_adv=(-3, {'varies': 'height'})), _mv(5, 'X'),
        older=[_mv(5, 'X', block_adv=-3)])
    assert [T.measured_block('Dee Jay', i) for i in (M1, M2, None)] == [None] * 3
    assert T.measured_block('Dee Jay', 5) == -3                          # nothing on the newest patch says otherwise
    ref('Dee Jay', *SOBAT)
    assert T.measured_block('Dee Jay', 900000 + M2) == T.measured_block('Dee Jay', 7300000 + M2) == -11   # label_capture's ids


def test_the_value_is_the_replays_own_patchs(ref):
    """An id can be another move on another patch (13 frames of startup, then 21 and plus on block)."""
    ref('Dee Jay', _mv(M1, 'X', startup=21, block_adv=2), older=[_mv(M1, 'X', startup=13)])
    on = lambda p, id=M1: (T.measured_frames('Dee Jay', id, patch=p)[0], T.measured_block('Dee Jay', id, patch=p))
    assert on(P2) == on(None) == on('20270101') == (21, 2)
    assert on(P1) == on('20260101') == (13, None)                        # the +2 is the other move's
    # a value carried to the newest patch, whose own few samples differ: nothing (Yasmine's Alon 2 (H), 22 then 13)
    ref('Dee Jay', _mv(M1, 'X', startup=(22, {'carried': P1, 'new': {'value': 13, 'n': 2}})), older=[_mv(M1, 'X', startup=22)])
    assert (on(P1)[0], on(P2)[0]) == (22, None)
    ref('Dee Jay', _mv(M1, 'X', startup=(22, {'carried': P1, 'new': {'value': 22, 'n': 2}})), older=[_mv(M1, 'X', startup=22)])
    assert on(P2)[0] == 22
    ref('Dee Jay', _mv(M1, 'X', startup=22), older=[_mv(M1, 'X', startup=(21, {'few': True}))])
    assert on(P1)[0] is None


def test_a_replay_without_a_sidecar_gets_its_patch_from_the_file(tmp_path, monkeypatch):
    """Half the stored captures are older than the sidecars; as 'patch unknown' they took the newest patch's values."""
    import datetime as dt, paths
    from shotokan import actionids
    p = tmp_path / 'TESTCAP09.json.gz'; p.write_bytes(b'')
    monkeypatch.setattr(actionids, 'patch_of_replay', lambda rid: None)
    monkeypatch.setattr(paths, 'find_capture', lambda rid, extra=(): str(p) if rid == 'TESTCAP09' else None)
    for day, patch in ((dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc), P1), (dt.datetime(2026, 12, 20, tzinfo=dt.timezone.utc), P2)):
        os.utime(p, (day.timestamp(),) * 2)
        assert T.replay_patch('TESTCAP09') == patch
    assert T.replay_patch('R1') is None


NONE_THERE = {'value': None, 'n': 0, 'few': True}   # blocked, but never on the startup's own frame


def test_a_startup_its_own_contacts_speak_against(ref):
    """Two stray contacts gave a 43-frame move 4 frames on one patch; none of its 40 blocks was there."""
    on = lambda p: (T.measured_frames('Dee Jay', M1, patch=p)[0], T.measured_block('Dee Jay', M1, patch=p))
    stray = lambda su, blocks=40, **k: _mv(M1, 'X', startup=su, block_adv=(None, NONE_THERE), hitstop_block=(15, {'n': blocks}), **k)
    ref('Dee Jay', _mv(M1, 'X', startup=43, block_adv=2), older=[stray(4)])
    assert on(P1) == on(P2) == (43, 2)
    ref('Dee Jay', stray(4), older=[_mv(M1, 'X', startup=43, block_adv=2)])     # and the other way round
    assert on(P1) == on(P2) == (43, 2)
    ref('Dee Jay', stray(17), older=[stray(10)])                                # neither patch supports its own
    assert on(P1) == on(P2) == (None, None)
    ref('Dee Jay', stray(11), older=[stray(11)])                                # both measured the same one by themselves
    assert on(P1)[0] == on(P2)[0] == 11
    carried = _mv(M1, 'X', startup=(8, {'carried': P1}), block_adv=(None, dict(NONE_THERE, carried=P1)))
    ref('Dee Jay', carried, older=[stray(8)])                                   # a carried value is no second measurement
    assert on(P1)[0] is on(P2)[0] is None
    ref('Dee Jay', _mv(M1, 'X', startup=43), older=[stray(4, blocks=2)])        # two blocks say nothing
    assert on(P1)[0] == 4
    ref('Dee Jay', _mv(M1, 'X', startup=43), older=[_mv(M1, 'X', startup=6, block_adv=(4, {'varies': 'height'}), hitstop_block=9)])
    assert on(P1)[0] == 6                                                       # an air move's contacts come at any height
    ref('Dee Jay', _mv(M1, 'X', startup=15), older=[_mv(M1, 'X', startup=10, block_adv=(-6, {'varies': 'spacing'}), hitstop_block=9)])
    assert on(P1)[0] == 15                                                      # a spacing range without a first-frame value
    ref('Dee Jay', _mv(M1, 'X', startup=15), older=[_mv(M1, 'X', startup=10, block_adv=(-6, {'varies': 'spacing', 'first': -9}), hitstop_block=9)])
    assert on(P1)[0] == 10


def test_gzipping_a_capture_keeps_its_date(tmp_path):
    """The patch of a replay without a sidecar comes from that date."""
    from shotokan.intake import captures as K
    p = tmp_path / 'TESTCAP10.json'; p.write_text('{}'); os.utime(p, (1_790_000_000,) * 2)
    assert int(os.path.getmtime(K.gzip_verified(str(p)))) == 1_790_000_000


def test_contradicts():
    """One rule for strings, after-block and punish windows: the other side of -5, or of plus."""
    c = T.contradicts
    assert c(2, -20) and c(-3, -5) and c(2, -20, turn=False)
    assert c(-3, 1) and c(2, 0) and not c(-3, 1, turn=False)
    assert not any(c(*x) for x in ((-3, -1), (-6, -4), (-6, -30), (2, 6), (0, -1), (None, 3), (3, None)))


def test_strings_and_after_block_leave_out_a_contradicted_value(ref):
    ref('Dee Jay', _mv(M1, 'Test Sobat', block_adv=2), _mv(M2, 'Test Sobat', block_adv=-11))
    late = frames([(20, M1, 60)], block=[(31, 19)])            # the attacker stays 30 frames longer than the block: -30
    r, = pressure(late)
    assert (r['measured_adv'], r['wiki_adv'], r['end_reason']) == (-30, None, 'not plus')
    a, = T.after_block(late, *ARGS, lambda n, c: n, 'R1', [], lambda a, b: False, A.block_adv)
    assert (a['measured_adv'], a['wiki_adv'], a['adv_sign']) == (-30, None, 'minus')
    r = pressure(frames([(20, M2, 25), (52, M1, 30)], block=[(31, 19)]))   # the id says minus, the capture +5: still the turn
    assert (r[0]['measured_adv'], r[0]['wiki_adv'], r[0]['ends_turn'], len(r)) == (5, None, 0, 2)
    r, = pressure(frames([(20, M1, 27)], block=[(31, 19)]))   # +3 against +2: no contradiction
    assert (r['measured_adv'], r['wiki_adv']) == (3, 2)


def test_a_press_that_connected_sooner_does_not_take_the_startup(ref):
    """Rashid's Arabian Cyclone (L): the table times its projectile (19), the kick lands at 15."""
    ref('Dee Jay', _mv(POKE, '9HK', startup=19), _mv(687, '9HK', startup=11))
    poke = lambda at: T.pokes(frames([(20, POKE, 40)], block=[(at, 12)]), *ARGS, lambda n, c: n, 'R1', [], lambda c: WIKI, lambda a, b: False)[0]['startup']
    assert (poke(34), poke(38), poke(45)) == (None, 19, 19)               # contact on frame 15, 19 (as listed), 26 (a later active frame)


def test_an_earlier_projectiles_contact_is_not_the_presss(ref):
    """Sun Shot lands during Vanishing Sun's startup: only the defender is stopped; the move's own contact stops both."""
    ref('Dee Jay', _mv(POKE, '9HK', startup=19), _mv(687, '9HK', startup=11))

    def poke(stop):
        fr = frames([(20, POKE, 40)], block=[(30, 12)])
        for f in fr: f['p1']['hitstop'] = 0
        fr[30]['p1']['hitstop'] = stop; fr[30]['p2']['hitstop'] = 8
        return T.pokes(fr, *ARGS, lambda n, c: n, 'R1', [], lambda c: WIKI, lambda a, b: False)[0]['startup']
    assert (poke(0), poke(8), poke(None)) == (19, None, None)               # None: a capture without the field, as before


def test_hold_and_no_hitbox_moves_stay_empty(ref):
    stance = dict(_mv(STANCE, 'Test Stance', startup=3, block_adv=-12), no_hitbox=True)
    ref('Dee Jay', stance, older=[_mv(STANCE, 'Test Stance', startup=3)])
    assert T.press_frames(WIKI, 'Test Stance', 'Dee Jay', STANCE) == (None, None)
    assert T.ref_block(A.block_adv, 'Dee Jay', 'Test Stance', STANCE) is None
    ref('Ed', _mv(HELD, '5HP', startup=10, block_adv=-4))
    assert T.press_frames({'character': 'Ed'}, '5[HP]', 'Ed', HELD) == (None, None)
    assert T.ref_block(A.block_adv, 'Ed', '5[HP]', HELD) is None
    assert T.ref_block(A.block_adv, 'Ed', '5HP', HELD) == -4


def test_an_id_never_started_in_the_newest_patch_does_not_silence_the_label(ref):
    # Rashid's 9HK, Alex's Prowler throw: the label answers with the ids in use, a press of the other id with its own value
    ref('Rashid', _mv(POKE, '9HK', 2, startup=10), _mv(660, '9HK', 1, startup=10), _mv(687, '9HK', 0, startup=11))
    assert FD.lookup('Rashid', '9HK', 'startup') == (10, 'measured')
    assert FD.by_started('Rashid', '9HK', 'startup') and not FD.by_started('Rashid', '9HK', 'block_adv')
    fd = {'character': 'Rashid'}
    assert [T.press_frames(fd, '9HK', 'Rashid', i)[0] for i in (POKE, 687, 5)] == [10, 11, 10]
    ref('Rashid', _mv(POKE, '9HK', 0, startup=10), _mv(687, '9HK', 0, startup=11))
    assert FD.lookup('Rashid', '9HK', 'startup') == (None, None)          # none in use: nothing to prefer


def test_capcom_still_answers_before_the_ids_in_use(ref, tmp_path):
    # a super whose only id started lately is a cinematic version (Akuma's SA3)
    row = dict(section='Super Arts', name='Test Sobat', input='236K', strength=None, od=False, startup=8, active=None, recovery=None,
               hit_adv=None, block_adv=None, damage=0, jump=False, raw={'input_raw': '236K'})
    os.makedirs(tmp_path / 'capcom'); json.dump(dict(character='Dee Jay', slug='deejay', moves=[row]), open(tmp_path / 'capcom' / 'deejay.json', 'w'))
    ref('Dee Jay', _mv(M1, 'Test Sobat', 1, startup=96), _mv(M2, 'Test Sobat', 0, startup=8))
    assert FD.lookup('Dee Jay', 'Test Sobat', 'startup') == (8, 'capcom')
