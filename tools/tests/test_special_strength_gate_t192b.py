"""Which specials come in strengths, second part (T-192, 2026-12-23).

1. A Modern side's special takes its strength from the move id map under the same per-name gate as a Classic side; its
   input is never read.
2. A special the map knows as one version whatever the button (one id shared by several strengths) is never labelled by
   the capture-derived fallback (an OD version played in the same capture), on either side.
3. A follow-up its own button picks never takes the starter's strength; later phases of the start still do.
Synthetic captures and a made-up map only.
"""
import json

import shared_core_analyze as A

LP, MP, HP, LK, MK, HK = 0x10, 0x20, 0x40, 0x80, 0x100, 0x200
IDLE = 1


def _labels(char, names, moves, control=0):
    """moves: chains of [(action id, input bit)]; every chain starts from neutral, its parts follow each other directly."""
    frames, starts = [], []

    def add(aid, n, st, inp=0):
        for j in range(n):
            frames.append(dict(fight_st=4, i=len(frames), round=0, round_timer=99,
                               p1=dict(act_st_name=st, action_id=aid, drive=60000, input=inp if j == 0 else 0, blockstun=0,
                                       hitstop=0, posX=0.0),
                               p2=dict(act_st_name='FOOTWORK', action_id=IDLE, drive=60000, input=0, blockstun=0, hitstop=0,
                                       posX=1.0)))
    add(IDLE, 12, 'FOOTWORK')
    for chain in moves:
        for aid, inp in chain:
            starts.append(len(frames)); add(aid, 20, 'SPECIAL', inp)
        add(IDLE, 15, 'FOOTWORK')
    nm = dict({'%04d' % k: v for k, v in names.items()}, **{'%04d' % IDLE: 'BAS_STD_Loop'})
    d = dict(info=dict(p1_char=char, p2_char='Ryu', replay_id='TESTLAB02', p1_control=control, p2_control=0),
             frames=frames, hits=[], move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    chars, mn = A.label_capture(d)
    return [A.pretty(mn['p1']['%04d' % d['frames'][k]['p1']['action_id']], chars['p1']) for k in starts]


def _map(tmp_path, monkeypatch, char, *patches):
    """patches: one {raw id: (name, status, strength)} per patch."""
    p = tmp_path / 'action_ids.json'
    p.write_text(json.dumps({'patches': {str(20261013 + i): {char: {
        '%04d' % k: dict(name=n, status=st, strength=s) for k, (n, st, s) in e.items()}} for i, e in enumerate(patches)}}),
        encoding='utf-8')
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p))


ELENA = {900: 'SPA_01_RHINO_HORN', 901: 'SPA_01_RHINO_HORN', 902: 'SPA_01_RHINO_HORN'}
ELENA_MAP = {900: ('SPA_01_RHINO_HORN', 'pure', 'L'), 901: ('SPA_01_RHINO_HORN', 'pure', 'M'),
             902: ('SPA_01_RHINO_HORN', 'pure', 'H')}


# 1. Modern sides

def test_modern_strength_from_the_id_without_od_in_the_capture(tmp_path, monkeypatch):
    # no OD Rhino Horn in the capture: a Modern side read plain before; the id says H and L. The button (always MK here, as
    # Modern's special button sets the M bit) is not read
    _map(tmp_path, monkeypatch, 'Elena', ELENA_MAP)
    assert _labels('Elena', ELENA, [[(902, MK)], [(900, MK)]], control=1) == ['Rhino Horn (H)', 'Rhino Horn (L)']


def test_modern_never_reads_the_input(tmp_path, monkeypatch):
    # an id the map doesn't pin stays unlabelled on a Modern side, though the special comes in strengths and HK is pressed
    _map(tmp_path, monkeypatch, 'Elena', {**ELENA_MAP, 902: ('SPA_01_RHINO_HORN', 'unknown', None)})
    assert _labels('Elena', ELENA, [[(902, HK)]], control=1) == ['Rhino Horn']
    assert _labels('Elena', ELENA, [[(902, HK)]], control=0) == ['Rhino Horn (H)']


# 2. One version whatever the button

AKI = {990: 'SPA_Akidako', 995: 'SPA_Akidako_EX', 998: 'SPA_Akidako_Jarenko'}   # 995: the capture's own (wrong) sign of strengths
AKI_MAP = {990: ('SPA_Akidako', 'shared', None), 998: ('SPA_Akidako_Jarenko', 'pure', 'L')}


def test_shared_id_never_takes_the_fallback(tmp_path, monkeypatch):
    # the OD name in the capture's list put the family in has_str, so LP read "Sinister Slide (L)" and its follow-up took it
    _map(tmp_path, monkeypatch, 'AKI', AKI_MAP)
    assert _labels('AKI', AKI, [[(990, LP), (998, HK)], [(990, HP)]]) == \
        ['Sinister Slide', 'Heel Strike (Sinister Slide)', 'Sinister Slide']


def test_shared_family_on_modern_too(tmp_path, monkeypatch):
    # Heel Strike's own id is pinned L (most players press LK), but the special is one version: no label on a Modern side
    _map(tmp_path, monkeypatch, 'AKI', AKI_MAP)
    assert _labels('AKI', AKI, [[(998, MK)]], control=1) == ['Heel Strike (Sinister Slide)']


def test_special_the_map_does_not_know_keeps_the_fallback(tmp_path, monkeypatch):
    _map(tmp_path, monkeypatch, 'AKI', {1: ('SPA_Other', 'unknown', None), 990: ('SPA_Akidako', 'unknown', None)})
    assert _labels('AKI', AKI, [[(990, LP)]]) == ['Sinister Slide (L)']


def test_shared_id_beside_pinned_ones_keeps_its_strength(tmp_path, monkeypatch):
    # Chun-Li's Spinning Bird Kick: L and M pinned, the H id's votes split. The special comes in strengths, the button decides
    nm = {942: 'SPA_SPIN_START', 943: 'SPA_SPIN_START', 944: 'SPA_SPIN_START'}
    _map(tmp_path, monkeypatch, 'Chun-Li', {942: ('SPA_SPIN_START', 'pure', 'L'), 943: ('SPA_SPIN_START', 'pure', 'M'),
                                            944: ('SPA_SPIN_START', 'shared', None)})
    assert _labels('Chun-Li', nm, [[(944, HK)]]) == ['Spinning Bird Kick (H)']


def test_one_version_name_inside_a_family_with_strengths(tmp_path, monkeypatch):
    # Ken's Quick Dash Shoryuken is one version; his plain Shoryuken comes in strengths
    nm = {955: 'SPA_SYORYU_START', 957: 'SPA_SYORYU_START', 958: 'SPA_SYORYU_START_FUNJIN_EX', 959: 'SPA_SYORYU_START_FUNJIN'}
    _map(tmp_path, monkeypatch, 'Ken', {955: ('SPA_SYORYU_START', 'pure', 'L'), 957: ('SPA_SYORYU_START', 'pure', 'H'),
                                        959: ('SPA_SYORYU_START_FUNJIN', 'shared', None)})
    assert _labels('Ken', nm, [[(959, HP)], [(957, HP)]]) == ['Shoryuken', 'Shoryuken (H)']


def test_name_the_move_list_gives_in_strengths_keeps_the_input(tmp_path, monkeypatch):
    # Cammy's dive kick: the move list names L / M / H starts; the shared airborne part keeps reading the button
    nm = {1005: 'SPA_CANNONSTRIKE_L_START', 1022: 'SPA_CANNONSTRIKE_H_START', 1013: 'SPA_CANNONSTRIKE'}
    _map(tmp_path, monkeypatch, 'Cammy', {1013: ('SPA_CANNONSTRIKE', 'shared', None),
                                          1005: ('SPA_CANNONSTRIKE_L_START', 'pure', 'L'),
                                          1022: ('SPA_CANNONSTRIKE_H_START', 'pure', 'H')})
    assert _labels('Cammy', nm, [[(1013, LK)]]) == ['Cannon Strike (dive kick) (L)']


def test_map_one_version_rule(tmp_path, monkeypatch):
    _map(tmp_path, monkeypatch, 'Blanka',
         {926: ('SPA_THUNDER_START', 'shared', None),                                             # one id, every button
          1: ('SPA_ROLLING_F_WTM', 'pure', 'L'), 2: ('SPA_ROLLING_F_WTM', 'pure', 'H'),
          3: ('SPA_ROLLING_F_WTM', 'shared', None),                                               # beside pinned ids
          4: ('SPA_ROLLING_F_Loop_CR', 'shared', None),                                           # a later phase of it
          5: ('SPA_ROLLING_X', 'pure', 'L'),
          6: ('ATK_5LK', 'shared', None), 7: ('SPA_WILD_OD', 'shared', None)},                    # not a special; OD by name
         {5: ('SPA_ROLLING_X', 'shared', None)})                                                  # shared on a later patch
    assert A.map_one_version('Blanka') == ({'SPA_ROLLING_X'}, {'THUNDER'})
    assert A.map_one_version('Ryu') == (frozenset(), frozenset())
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
    assert A.map_one_version('Blanka') == (frozenset(), frozenset())


# 3. Button-picked follow-ups

SONG = {939: 'SPA_03_MOVE_1', 940: 'SPA_03_MOVE_1', 971: 'SPA_03_LP2', 975: 'SPA_03_HP2', 973: 'SPA_03_MP_2'}
SONG_MAP = {939: ('SPA_03_MOVE_1', 'pure', 'L'), 940: ('SPA_03_MOVE_1', 'pure', 'M')}


def test_numbered_button_follow_ups_do_not_inherit(tmp_path, monkeypatch):
    _map(tmp_path, monkeypatch, 'Elena', SONG_MAP)
    assert _labels('Elena', SONG, [[(939, LP), (971, LK)], [(939, LP), (975, HK)], [(940, MP), (973, MK)]]) == \
        ['Lynx Song (L)', 'Leopard Snap (Lynx Song~6LK)', 'Lynx Song (L)', 'Mallet Smash (Lynx Song~6HK)',
         'Lynx Song (M)', 'Harvest Circle (Lynx Song~6MK)']


def test_listed_follow_ups_do_not_inherit(tmp_path, monkeypatch):
    nm = {998: 'SPA_236K_START', 1001: 'SPA_236K_START', 1011: 'SPA_236K_ATK', 1012: 'SPA_236K_ATK2', 1016: 'SPA_236K_ATK_P'}
    _map(tmp_path, monkeypatch, 'Yasmine', {998: ('SPA_236K_START', 'pure', 'L'), 1001: ('SPA_236K_START', 'pure', 'H')})
    assert _labels('Yasmine', nm, [[(998, LK), (1016, HP)], [(998, LK), (1011, HK), (1012, HK)]]) == \
        ['Mukha ng Langit (L)', 'Ulan (Mukha ng Langit~P)', 'Mukha ng Langit (L)', 'Kulog (Mukha ng Langit~K)',
         'Kulog (Mukha ng Langit~K)']


def test_later_phases_still_carry_the_strength(tmp_path, monkeypatch):
    nm = {955: 'SPA_SYORYU_START', 957: 'SPA_SYORYU_START', 960: 'SPA_SYORYU_END'}
    _map(tmp_path, monkeypatch, 'Ken', {955: ('SPA_SYORYU_START', 'pure', 'L'), 957: ('SPA_SYORYU_START', 'pure', 'H')})
    assert _labels('Ken', nm, [[(957, HP), (960, 0)]]) == ['Shoryuken (H)', 'Shoryuken (H)']


def test_button_followup_names():
    for n in ('SPA_Hayagake_LP', 'SPA_03_MP_2', 'SPA_03_LP2', 'SPA_03_HP2'):
        assert A.button_followup(n)
    for n in ('SPA_CANNONSPIKE_H', 'SPA2_P_K', 'SPA_214P_H_Stock1', 'SPA_236K_START', 'SPA_HAZANNSHU'):
        assert not A.button_followup(n, 'Yasmine')
    assert A.button_followup('SPA_236K_ATK_P_END', 'Yasmine') and not A.button_followup('SPA_236K_ATK_P', 'Mai')
