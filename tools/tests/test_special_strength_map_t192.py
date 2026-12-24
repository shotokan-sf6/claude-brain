"""Which specials come in strengths, from the move id map (T-192, 2026-12-23).

label_capture reads a Classic-side special's strength from the input bitmask only for specials that come in strengths.
Before T-192 that set came from the capture itself (the move list's _L / _M / _H names, or the special's OD version played
in the same capture), so a special whose animation name carries no strength (Elena's SPA_00_SPIN_SYTHE plays at every
strength) stayed unlabelled in every capture without its OD. Now the move id map (shotokan/actionids.py) decides it per
character and special: separate ids pinned (status pure) to 2+ strengths. Synthetic captures and a made-up map only.
"""
import json

import shared_core_analyze as A

LP, LK, MK, HK = 0x10, 0x80, 0x100, 0x200
IDLE = 1


def _capture(char, names, moves, control=0):
    """moves: [(action id, frames, input bit)], each from neutral with the button pressed on its first frame."""
    frames, starts = [], []

    def add(aid, n, st, inp=0):
        starts.append(len(frames))
        for j in range(n):
            frames.append(dict(fight_st=4, i=len(frames), round=0, round_timer=99,
                               p1=dict(act_st_name=st, action_id=aid, drive=60000, input=inp if j == 0 else 0, blockstun=0,
                                       hitstop=0, posX=0.0),
                               p2=dict(act_st_name='FOOTWORK', action_id=IDLE, drive=60000, input=0, blockstun=0, hitstop=0,
                                       posX=1.0)))
    add(IDLE, 12, 'FOOTWORK'); starts.clear()
    for aid, n, inp in moves:
        add(aid, n, 'SPECIAL', inp)
        add(IDLE, 15, 'FOOTWORK'); starts.pop()
    nm = dict(names, **{'%04d' % IDLE: 'BAS_STD_Loop'})
    d = dict(info=dict(p1_char=char, p2_char='Ryu', replay_id='TESTLAB01', p1_control=control, p2_control=0),
             frames=frames, hits=[], move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    return d, starts


def _labels(char, names, moves, control=0):
    d, starts = _capture(char, names, moves, control)
    chars, mn = A.label_capture(d)
    return [A.pretty(mn['p1']['%04d' % d['frames'][k]['p1']['action_id']], chars['p1']) for k in starts]


def _map(tmp_path, monkeypatch, char, entries):
    """entries: {raw id: (name, status, strength)} on one patch."""
    p = tmp_path / 'action_ids.json'
    p.write_text(json.dumps({'patches': {'20261013': {char: {
        '%04d' % k: dict(name=n, status=st, strength=s) for k, (n, st, s) in entries.items()}}}}), encoding='utf-8')
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p))


ELENA = {'0900': 'SPA_01_RHINO_HORN', '0901': 'SPA_01_RHINO_HORN', '0902': 'SPA_01_RHINO_HORN',
         '0920': 'SPA_00_SPIN_SYTHE', '0921': 'SPA_00_SPIN_SYTHE', '0922': 'SPA_00_SPIN_SYTHE',
         '0956': 'SPA_03_MOVE_2'}
ELENA_MAP = {900: ('SPA_01_RHINO_HORN', 'pure', 'L'), 901: ('SPA_01_RHINO_HORN', 'pure', 'M'),
             902: ('SPA_01_RHINO_HORN', 'pure', 'H'),
             920: ('SPA_00_SPIN_SYTHE', 'pure', 'L'), 921: ('SPA_00_SPIN_SYTHE', 'pure', 'M'),
             922: ('SPA_00_SPIN_SYTHE', 'pure', 'H'),
             956: ('SPA_03_MOVE_2', 'shared', None)}   # one id whatever the button: no strengths


def test_strength_without_od_in_capture(tmp_path, monkeypatch):
    # The T-192 case: HK Spinning Scythe and LK Rhino Horn in a capture with no OD version of either. Before T-192 both
    # stayed unlabelled (has_str held neither family); the map now says both come in strengths.
    _map(tmp_path, monkeypatch, 'Elena', ELENA_MAP)
    got = _labels('Elena', ELENA, [(922, 20, HK), (900, 20, LK), (921, 20, MK)])
    assert got == ['Spinning Scythe (H)', 'Rhino Horn (L)', 'Spinning Scythe (M)']


def test_no_map_keeps_the_capture_rule(tmp_path, monkeypatch):
    # without the map (a copy of the tools without action_ids.json) the capture's own sign is all there is, as before
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
    assert _labels('Elena', ELENA, [(922, 20, HK), (900, 20, LK)]) == ['Spinning Scythe', 'Rhino Horn']


def test_shared_id_stays_unlabelled(tmp_path, monkeypatch):
    # Lynx Whirl shares Lynx Song's family token ('03') but plays one id whatever the button: a start of it on its own
    # never reads the input, map or not (a family-token rule would have labelled it)
    m = {**ELENA_MAP, 939: ('SPA_03_MOVE_1', 'pure', 'L'), 940: ('SPA_03_MOVE_1', 'pure', 'M')}
    _map(tmp_path, monkeypatch, 'Elena', m)
    assert _labels('Elena', ELENA, [(956, 20, LP)]) == ['Lynx Whirl']


def test_map_strength_names_rule(tmp_path, monkeypatch):
    _map(tmp_path, monkeypatch, 'Elena', {
        900: ('SPA_01_RHINO_HORN', 'pure', 'L'), 901: ('SPA_01_RHINO_HORN', 'pure', 'M'),   # 2 strengths: counts
        928: ('SPA_04_1_L', 'pure', 'L'), 931: ('SPA_04_1', 'pure', 'H'),                   # _L stripped: one family
        934: ('SPA_04_ADD', 'pure', 'L'), 935: ('SPA_04_ADD_OD', 'pure', 'L'),             # one strength only (and an OD name)
        956: ('SPA_03_MOVE_2', 'shared', None), 957: ('SPA_03_MOVE_2', 'unknown', None),   # never pinned
        903: ('SPA_01_RHINO_HORN', 'od', None),
        600: ('ATK_5LK', 'pure', 'L'), 601: ('ATK_5LK_2', 'pure', 'M')})                   # not a special
    assert A.map_strength_names('Elena') == {'SPA_01_RHINO_HORN', 'SPA_04_1'}
    assert A.map_strength_names('Ryu') == frozenset()


def test_modern_side_without_the_map_entry(tmp_path, monkeypatch):
    # a Modern side never reads the input: with no map entry for the ids the starts stay unlabelled, whatever the button
    # (T-192's second part gave Modern sides the same per-name gate: test_special_strength_gate_t192b.py)
    _map(tmp_path, monkeypatch, 'Elena', {956: ELENA_MAP[956]})
    assert _labels('Elena', ELENA, [(922, 20, HK), (900, 20, LK)], control=1) == ['Spinning Scythe', 'Rhino Horn']
