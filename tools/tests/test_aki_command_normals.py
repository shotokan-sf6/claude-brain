"""A.K.I.'s command normals (T-148, shog 2026-12-19): the game's motion names don't follow the input. ATK_4HK is her 6HK
(Qiu Niu: every Classic start in the captures held forward + HK, side-aware; 14f startup and +2 on block, as the wiki's
6HK) and ATK_6MP is her 6HP (Chi Wen: forward + HP, 16f). A.K.I. has no 4HK or 6MP. Before, 166 presses read '4HK', 0
read '6HK', and the frame data keyed by those names (wiki block advantage and frames, measured reach) never met.

  - labels: the analyzer names them 6HK / 6HP, so block_adv finds +2 / -3; other characters' 4HK keeps its name
  - normal_input(): the shared raw name -> input rule (whiff_reach.py, the whiff windows); bare-input labels win
  - whiff windows: her 6HK whiff (raw ATK_4HK) makes a window from the wiki's 6HK frames (before: no window, no '4HK' frames)
  - whiff_reach.py keys her contact reach '6HK', the wiki frames' key
Synthetic frames only (ADR 0006): made-up captures carrying the game's move names; no real player or replay.
"""
import gzip, json

import pytest

import shared_core_analyze as A
import shared_core_whiffs as W

LP, MP, HP, LK, MK, HK = 0x10, 0x20, 0x40, 0x80, 0x100, 0x200
RIGHT = 0x8
IDLE = 1
AKI_NAMES = {'0668': 'ATK_4HK', '0656': 'ATK_6MP', '0615': 'ATK_5HK', '0637': 'ATK_2HK'}


def _capture(char, names, presses):
    """p1 = char, from neutral: per press (action id, input bits on its first frame), 20 frames each with 15 idle between."""
    frames = []

    def add(aid, n, st, inp=0):
        for j in range(n):
            frames.append(dict(fight_st=4, i=len(frames), round=0, round_timer=99,
                               p1=dict(act_st_name=st, action_id=aid, drive=60000, input=inp if j == 0 else 0, input_side=0, blockstun=0, hitstop=0, posX=0.0),
                               p2=dict(act_st_name='FOOTWORK', action_id=IDLE, drive=60000, input=0, input_side=1, blockstun=0, hitstop=0, posX=1.5)))
    add(IDLE, 12, 'FOOTWORK')
    starts = []
    for aid, inp in presses:
        starts.append(len(frames)); add(aid, 20, 'ATCK', inp); add(IDLE, 15, 'FOOTWORK')
    nm = dict(names, **{'%04d' % IDLE: 'BAS_STD_Loop'})
    d = dict(info=dict(p1_char=char, p2_char='Ryu', replay_id='TESTAKI01'), frames=frames, hits=[],
             move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    return d, starts


def test_aki_forward_hk_and_forward_hp_read_6hk_6hp(monkeypatch):
    monkeypatch.setattr(A, '_actionids', lambda: None)
    d, starts = _capture('AKI', AKI_NAMES, [(668, RIGHT | HK), (656, RIGHT | HP), (615, HK)])
    chars, mn = A.label_capture(d)
    got = [A.pretty(mn['p1']['%04d' % d['frames'][k]['p1']['action_id']], chars['p1']) for k in starts]
    assert got == ['6HK', '6HP', '5HK']        # before T-148: ['4HK', '6MP', '5HK']
    # the labels now meet the wiki frame data: 6HK +2 on block (the ticket's measured +2), 6HP -3
    assert A.block_adv('AKI', got[0]) == 2 and A.block_adv('AKI', got[1]) == -3
    assert A.block_adv('AKI', '4HK') is None   # A.K.I. has no 4HK


def test_other_characters_keep_their_4hk():
    # the fix is A.K.I.'s table, not a direction flip: Cammy's and M. Bison's ATK_4HK are held back (4HK) in the captures
    assert A.pretty('ATK_4HK', 'Cammy') == '4HK'
    assert A.pretty('ATK_4HK', 'M Bison') == '4HK'
    assert A.pretty('ATK_4HK', 'AKI') == '6HK'
    assert A.pretty('ATK_6MP', 'AKI') == '6HP'


def test_normal_input():
    assert A.normal_input('ATK_4HK', 'AKI') == '6HK'
    assert A.normal_input('ATK_6MP', 'AKI') == '6HP'
    assert A.normal_input('ATK_4HK', 'Cammy') == '4HK'
    assert A.normal_input('ATK_5HP_Y2', 'Ryu') == '5HP'
    assert A.normal_input('ATK_5MP_MP', 'Akuma') == '5MP'      # a target combo keeps its starter's input, as before
    assert A.normal_input('ATK_6HK_HIT', 'Sagat') == '6HK'
    assert A.normal_input('ATK_82HP', 'AKI') is None            # j.2HP is no ground normal
    assert A.normal_input('SPA_Jatoben_L', 'AKI') is None
    assert A.normal_input(None) is None


def test_move_key_takes_a_bare_input_label():
    assert W.move_key('ATK_4HK', '6HK') == '6HK'
    assert W.move_key('ATK_4HK') == '4HK'
    assert W.move_key('ATK_5MP_MP', 'Viscera Piercer (5MP~MP)') == '5MP'
    assert W.move_key('NGS_ATTACK', None) == 'LPLK'


# ---------------------------------------------------------------- whiff windows

def _side(aid, af=0, st='WALK', x=0.0, margin=None):
    return dict(action_id=aid, action_frame=af, act_st_name=st, posX=x, margin_frame=margin, hitstun=0, blockstun=0)


def _whiff_frames(aid, n, margin, gap=2.5, total=70):
    out = [dict(fight_st=4, round=0, round_timer=99, p1=_side(1, k, 'STAND'), p2=_side(9, k, 'WALK', gap)) for k in range(5)]
    for af in range(n):
        out.append(dict(fight_st=4, round=0, round_timer=99, p1=_side(aid, af, 'ATCK', 0.0, margin), p2=_side(9, af, 'WALK', gap)))
    while len(out) < total:
        out.append(dict(fight_st=4, round=0, round_timer=98, p1=_side(1, 0, 'STAND'), p2=_side(9, 0, 'WALK', gap)))
    return out


def test_aki_6hk_whiff_makes_a_window(monkeypatch):
    monkeypatch.setattr(W, '_BOX', {'aki': None, 'testpunisher': None})
    monkeypatch.setattr(W, '_LEARNED', {'fronts': {}}, raising=False)
    fd = {'AKI': {'frames': {'6HK': [14, 11, 16]}},
          'TestPunisher': {'frames': {'5LP': [4, 2, 8]}, 'reach': {'5LP': [0.8, 1.0, 9]}, 'reach_vs_move': {'5LP': [0.8, 1.0, 9]}}}
    names = {'p1': {668: 'ATK_4HK', 1: 'BAS_STD_Loop'}, 'p2': {9: 'BAS_FORWARD_START'}}
    mname = lambda nm, s, aid: nm.get(s, {}).get(aid, '_%d' % aid) if aid is not None else ''
    fr = _whiff_frames(668, 41, 41)   # 14 + 11 active, margin 41 -> recovery from frame 24, window 17
    rows = W.whiff_windows(fr, names, {'p1': 'A', 'p2': 'P'}, {'p1': 'AKI', 'p2': 'TestPunisher'}, {'p1': 'p2', 'p2': 'p1'},
                           lambda c: fd.get(c, {}), mname, A.pretty, 'R1')
    rows = [r for r in rows if r['whiffer'] == 'A']
    assert len(rows) == 1                      # before T-148: none, the raw '4HK' had no wiki frames
    assert rows[0]['move'] == '6HK' and rows[0]['window'] == 17


# ---------------------------------------------------------------- whiff_reach.py

def test_whiff_reach_keys_aki_6hk(tmp_path):
    import whiff_reach
    fr = []
    for k in range(30):
        busy = 10 <= k < 30
        fr.append(dict(fight_st=4, round=0, round_timer=99,
                       p1=dict(action_id=668 if busy else 1, posX=0.0, hitstun=0, blockstun=0, act_st_name='ATCK' if busy else 'STAND'),
                       p2=dict(action_id=9, posX=1.4, hitstun=0, blockstun=12 if k >= 22 else 0, act_st_name='GUARD' if k >= 22 else 'WALK')))
    d = dict(info=dict(p1_char='AKI', p2_char='Ryu', replay_id='TESTAKI02'), frames=fr, hits=[],
             move_names={'p1': {'0668': 'ATK_4HK', '0001': 'BAS_STD_Loop'}, 'p2': {'0009': 'BAS_FORWARD_START'}})
    p = tmp_path / 'TESTAKI02.json.gz'
    with gzip.open(p, 'wt', encoding='utf-8') as f:
        json.dump(d, f)
    got = [(ch, b) for ch, b, dx, vm in whiff_reach.contacts(str(p))]
    assert got == [('aki', '6HK')]             # before T-148: [('aki', '4HK')], a key the wiki frames don't have
