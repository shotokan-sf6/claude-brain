"""T-294 (2026-12-29): the (OD) labels T-290 left over.

1. Ids the game names _EX that are a later part of a plain move, or a move of its own that costs no Drive.
2. OD versions whose id carries the plain move's name.
3. Ken's OD Tatsumaki: the game names its id after Dragonlash Kick.
4. Kimberly's plain Sprint right after an OD follow-up of Sprint.
Synthetic captures and made-up values only (ADR 0006); the cases marked "as before" pin what must not change.
"""
import json

import pytest

import shared_core_analyze as A
import shared_core_antiair as AA
import shared_core_turns as T
from shotokan import capcom as K
from shotokan import movelabels as MV
from shotokan import punish as P
from test_move_names_t219 import IDLE, _map, capture, labels, run

REST = (IDLE, 14)
sp = lambda *parts: [(i, n, inp, 'SPECIAL') for i, n, inp in ((*p, 0)[:3] for p in parts)]
use = lambda tmp_path, cap, fam: {k: v for k, v in run(tmp_path, cap)['usage'].items() if fam in k}


# 1. later parts of a plain move
LATER = [('Cammy', {904: 'SPA_SPIRALARROW_H', 906: 'SPA_SPIRALARROW_EX', 910: 'SPA_SPIRALARROW_H'}, ((904, 60, 0x200), (906, 20)), ((910, 60, 0x300),), 'Spiral Arrow', 'H'),
         ('Cammy', {919: 'SPA_CANNONSPIKE_H', 920: 'SPA_CANNONSPIKE_EX', 928: 'SPA_CANNONSPIKE_LAND', 923: 'SPA_CANNONSPIKE_H'},
          ((919, 32, 0x200), (920, 70), (928, 12)), ((923, 60, 0x300),), 'Cannon Spike', 'H'),
         ('Rashid', {956: 'SPA_SPINING_MIXER_M_START', 967: 'SPA_SPINING_MIXER_M_START', 963: 'SPA_SPINING_MIXER_EX_LAND', 958: 'SPA_SPINING_MIXER_EX_START'},
          ((956, 12, 0x20), (967, 100), (963, 20)), ((958, 100, 0x30), (963, 20)), 'Spinning Mixer', 'M')]


def _pinned(tmp_path, monkeypatch, char, names, plain, st, od):
    _map(tmp_path, monkeypatch, char, {i: (n, 'od' if i == od else 'pure' if i == plain else 'part', st if i == plain else None, 60) for i, n in names.items()})


@pytest.mark.parametrize('char, names, plain, od, name, st', LATER)
def test_a_later_part_keeps_the_plain_moves_label(tmp_path, monkeypatch, char, names, plain, od, name, st):
    _pinned(tmp_path, monkeypatch, char, names, plain[0][0], st, od[0][0])
    cap = lambda: capture(char, names, [REST, *sp(*plain), REST])
    n = sum(p[1] for p in plain)
    assert set(labels(cap())[14:14 + n]) == {f'{name} ({st})'}
    assert use(tmp_path, cap(), name) == {f'{name} ({st})': 1}


@pytest.mark.parametrize('char, names, plain, od, name, st', LATER)
def test_the_real_od_one_is_od_to_its_end(tmp_path, monkeypatch, char, names, plain, od, name, st):   # as before
    _pinned(tmp_path, monkeypatch, char, names, plain[0][0], st, od[0][0])
    cap = lambda: capture(char, names, [REST, *sp(*od), REST], drive={15: 40000})
    n = sum(p[1] for p in od)
    assert set(labels(cap())[14:14 + n]) == {f'{name} (OD)'}
    assert use(tmp_path, cap(), name) == {f'{name} (OD)': 1}


@pytest.mark.parametrize('od', [False, True])
def test_a_punish_on_the_landing_stays_in_the_window(tmp_path, monkeypatch, od):
    """The landing is part of the blocked move, OD or not. The OD case is as before; as ..._LAND_OD it was a new action and the punish was lost."""
    char, names, plain, odp, name, st = LATER[2]
    _pinned(tmp_path, monkeypatch, char, names, plain[0][0], st, odp[0][0])
    cap = capture(char, names, [REST, *sp(*(odp if od else plain)), REST], drive={15: 40000} if od else ())
    fr = cap['frames']; land = next(k for k, f in enumerate(fr) if f['p1']['action_id'] == 963)
    for k, f in enumerate(fr):
        f.update(fight_st=4, round=0, round_timer=90)
        f['p1'].update(posX=0.0, posY=0.0, hitstun=0, blockstun=0); f['p2'].update(posX=1.0, posY=0.0, hitstun=0, blockstun=12 if 30 <= k < 42 else 0)
        if 42 <= k < land + 8: f['p2']['act_st_name'] = 'ATCK' if k >= land - 4 else 'FOOTWORK'
        if k >= land + 5: f['p1'].update(act_st_name='DAMAGE', hitstun=20)
    chars, nm = A.label_capture(cap)
    w = [x for x in A.block_punish_windows(fr, nm, {'p1': 'A', 'p2': 'B'}, chars, {'p1': 'p2', 'p2': 'p1'}, 'TEST') if x['defender'] == 'B']
    assert [(x['move'], x['result'], x['hit_frame']) for x in w] == [(f'{name} (OD)' if od else f'{name} ({st})', 'punished', fr[land + 5]['i'])]


def test_reverse_edges_landing_is_its_own():
    names = {987: 'SPA_REVEDGE', 992: 'SPA_REVEDGE_LAND_EX'}
    assert set(labels(capture('Cammy', names, [REST, *sp((987, 60), (992, 13)), REST]))[14:87]) == {'Reverse Edge (Hooligan~2K)'}


# 1b. Ken's Dragonlash Kick out of Quick Dash: free, and a move of its own
DASH = {680: 'KK_LK_FUNJIN', 983: 'SPA_RYUBIKYAKU_EX', 984: 'SPA_RYUBIKYAKU_EX', 985: 'SPA_RYUBIKYAKU_EX', 986: 'SPA_RYUBIKYAKU_EX', 982: 'SPA_RYUBIKYAKU_H'}
RUN = 'Dragonlash Kick (Quick Dash)'


def test_kens_dragonlash_out_of_quick_dash(tmp_path):
    cap = lambda: capture('Ken', DASH, [REST, (680, 12, 0x300, 'ATCK'), *sp((983, 24, 0x200), (984, 40)), REST])
    got = labels(cap())
    assert set(got[14:26]) == {'Quick Dash'} and set(got[26:90]) == {RUN}
    assert use(tmp_path, cap(), 'Dragonlash') == {RUN: 1}


def test_kens_other_dragonlash_kicks(tmp_path):   # as before
    cap = capture('Ken', DASH, [REST, *sp((985, 23, 0x300), (986, 40)), REST, *sp((982, 40, 0x200)), REST], drive={15: 40000})
    got = labels(cap)
    assert set(got[14:77]) == {'Dragonlash Kick (OD)'} and set(got[91:131]) == {'Dragonlash Kick (H)'}


def test_a_light_dragonlash_right_after_it_keeps_its_strength(tmp_path, monkeypatch):   # as before
    _map(tmp_path, monkeypatch, 'Ken', {980: ('SPA_RYUBIKYAKU', 'pure', 'L', 60), 981: ('SPA_RYUBIKYAKU_M', 'pure', 'M', 60), 983: ('SPA_RYUBIKYAKU_EX', 'shared', None, 60)})
    names = {**DASH, 980: 'SPA_RYUBIKYAKU', 981: 'SPA_RYUBIKYAKU_M'}
    cap = lambda: capture('Ken', names, [REST, (680, 12, 0x300, 'ATCK'), *sp((983, 24, 0x200), (984, 40), (980, 40, 0x80)), REST])
    assert set(labels(cap())[90:130]) == {'Dragonlash Kick (L)'}
    assert use(tmp_path, cap(), 'Dragonlash') == {RUN: 1, 'Dragonlash Kick (L)': 1}


def test_how_the_quick_dash_label_is_read():
    assert K._norm_name(RUN) == K._norm_name('[Quick Dash] Dragonlash Kick') != K._norm_name('Dragonlash Kick')   # as Capcom writes it
    assert MV.is_follow_up(RUN) and MV.parents('Ken', RUN) == ('Quick Dash',)
    assert not P.is_starter(RUN)                                          # its 9 frames start from the dash, never from standing
    assert AA.is_neutral_skip(RUN) and AA.is_neutral_skip('Dragonlash Kick (H)')
    ap = lambda lab: bool(T.APPROACH.match(MV.ref_label(lab)))
    assert not ap(RUN) and ap('Quick Dash') and ap('Emergency Stop (Quick Dash~LK)')
    assert not MV.is_follow_up('Dragonlash Kick (OD)') and P.is_starter('Dragonlash Kick (OD)')


def test_capcoms_row_for_it(tmp_path):
    """Its own row, not Quick Dash's (named in the brackets) and not the plain Dragonlash Kick's (the same buttons)."""
    row = lambda name, inp, st=None, od=False, **v: dict(section='Special Moves', name=name, input=inp, strength=st, od=od, raw={}, **v)
    (tmp_path / 'ken.json').write_text(json.dumps(dict(moves=[row('Quick Dash', '5KK'), row('H Dragonlash Kick', '623HK', 'H', startup=99),
        row('OD Dragonlash Kick', '623KK', None, True, startup=98), row('[Quick Dash] Dragonlash Kick', 'KK > 623K', startup=97)])), encoding='utf-8')
    got = lambda lab, inp: K.match_move('Ken', dict(label=lab, input=inp), str(tmp_path))[0]
    assert [got(RUN, i) for i in ('KK > 623K', '623HK', None)] == [3, 3, 3]
    assert got('Dragonlash Kick (H)', '623HK') == 1 and got('Dragonlash Kick (OD)', '623KK') == 2 and got('Quick Dash', '5KK') == 0   # as before


# 2. OD versions under the plain move's name
def test_bisons_head_press_out_of_an_od_shadow_rise():
    names = {943: 'HEADPRESS_START', 944: 'HEADPRESS_AIR', 947: 'SPA_HEADPRESS_K', 954: 'SPA_HEADPRESS_K', 910: 'HEADPRESS_START', 913: 'HEADPRESS_AIR', 918: 'SPA_HEADPRESS_K', 920: 'SPA_HEADPRESS_K'}
    cap = capture('M Bison', names, [REST, *sp((943, 7), (944, 20), (947, 20), (954, 20)), REST, *sp((910, 7), (913, 20), (918, 20), (920, 20)), REST], drive={15: 40000})
    got = labels(cap)
    assert set(got[14:41]) == {'Shadow Rise (OD)'} and set(got[41:81]) == {'Head Press (OD)'}
    assert set(got[95:122]) == {'Shadow Rise'} and set(got[122:162]) == {'Head Press'}   # as before


def test_jps_od_amnesia_is_od_when_the_drive_goes_late():
    names = {995: 'SPA_SP4_ATE', 996: 'SPA_SP4_OUT', 1000: 'SPA_SP4_ATE', 1001: 'SPA_SP4_OUT'}
    cap = lambda first, second, drive: labels(capture('JP', names, [REST, *sp((first, 15), (second, 30)), REST], drive=drive))[14:59]
    assert set(cap(1000, 1001, {29: 40000})) == {'Amnesia (counter) (OD)'}   # hit on its way in: the 2 bars went on frame 15
    assert set(cap(995, 996, {})) == {'Amnesia (counter)'}                   # as before


# 3. Ken's OD Tatsumaki
def test_kens_od_tatsumaki(tmp_path):
    names = {1005: 'SPA_RYUBIKYAKU', 1006: 'SPA_TATSUMAKI_EX_END', 1001: 'SPA_TATSUMAKI_START'}
    cap = lambda *first: capture('Ken', names, [REST, *sp(*first, (1005, 120, 0x180), (1006, 12)), REST], drive={16: 40000})
    assert set(labels(cap())[14:146]) == {'Tatsumaki (OD)'}
    assert use(tmp_path, cap(), 'Kick') == {} and use(tmp_path, cap(), 'Tatsumaki') == {'Tatsumaki (OD)': 1}   # its end was a second one before
    assert set(labels(cap((1001, 1, 0x100)))[14:147]) == {'Tatsumaki (OD)'}   # the second kick a frame late


# 4. Kimberly's plain Sprint after an OD one
SPRINT = {900: 'SPA_Hayagake_Start', 901: 'SPA_Hayagake_Start', 903: 'SPA_Hayagake_Start', 904: 'SPA_Hayagake_Start', 908: 'SPA_Hayagake_LK', 913: 'SPA_Hayagake_HK'}


def _sprint(tmp_path, monkeypatch):
    _map(tmp_path, monkeypatch, 'Kimberly', {900: ('SPA_Hayagake_Start', 'shared', None, 60), 901: ('SPA_Hayagake_Start', 'shared', None, 60),
                                             903: ('SPA_Hayagake_Start', 'od', None, 60), 904: ('SPA_Hayagake_Start', 'part', None, 60)})


@pytest.mark.parametrize('starts', [((900, 3), (901, 6)), ((901, 8),)])
def test_a_plain_sprint_right_after_an_od_follow_up(tmp_path, monkeypatch, starts):
    _sprint(tmp_path, monkeypatch)
    cap = capture('Kimberly', SPRINT, [REST, *sp((903, 6, 0x180), (904, 4), (913, 50, 0x200), *starts, (908, 30, 0x80)), REST], drive={15: 40000})
    got = labels(cap); n = sum(s[1] for s in starts)
    assert set(got[14:24]) == {'Sprint (Hayagake) (OD)'} and set(got[24:74]) == {'Neck Hunter (Sprint~HK) (OD)'}   # as before
    assert set(got[74:74 + n]) == {'Sprint (Hayagake)'} and set(got[74 + n:104 + n]) == {'Torso Cleaver (Sprint~LK)'}


def test_an_od_sprint_whose_second_kick_comes_late(tmp_path, monkeypatch):   # as before
    _sprint(tmp_path, monkeypatch)
    cap = capture('Kimberly', SPRINT, [REST, *sp((900, 1, 0x80), (903, 6, 0x180), (904, 4), (913, 50, 0x200)), REST], drive={16: 40000})
    got = labels(cap)
    assert set(got[14:25]) == {'Sprint (Hayagake) (OD)'} and set(got[25:75]) == {'Neck Hunter (Sprint~HK) (OD)'}


def test_only_kimberlys_games_are_redone_for_it():
    """PLAIN_STARTS counts in the signature of the characters it lists, and in nobody else's (their games would be redone for nothing)."""
    a, b = MV.signature('Kimberly'), MV.signature('Ryu')
    keep = dict(MV.PLAIN_STARTS); MV.PLAIN_STARTS.clear()
    try: assert MV.signature('Kimberly') != a and MV.signature('Ryu') == b
    finally: MV.PLAIN_STARTS.update(keep)
