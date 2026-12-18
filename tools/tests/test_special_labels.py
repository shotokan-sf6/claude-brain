"""OD and strength labels for every special-name style (T-109 / T-112, shog 2026-12-17, Y1-Y4).

label_capture's OD pass (a 2-bar Drive drain at the start, per action id) and strength-from-input pass read a name as a
special through shared_core_analyze.special_split: SPA_ (most characters), SPA<digit> (Jamie), ATK_SPA_ (Yasmine, Terry)
and SP_ (Ed). Synthetic captures only (ADR 0006): made-up frames with the game's move-name styles.
"""
import shared_core_analyze as A

LP, MP, HP, LK, MK = 0x10, 0x20, 0x40, 0x80, 0x100
IDLE = 1


def _capture(char, names, moves):
    """moves: [(action id, frames, drain, input bit, follow-ups)], each starting from neutral; follow-ups: [(action id, frames)]
    played right after it (SPECIAL state, no new start). Returns (capture dict, [first frame index of every action played])."""
    frames, starts, drive = [], [], 60000

    def add(aid, n, st, inp=0, drain=False):
        nonlocal drive
        starts.append(len(frames))
        for j in range(n):
            if drain and j == 1: drive -= 20000
            frames.append(dict(fight_st=4, i=len(frames), round=0, round_timer=99,
                               p1=dict(act_st_name=st, action_id=aid, drive=drive, input=inp if j == 0 else 0, blockstun=0, hitstop=0, posX=0.0),
                               p2=dict(act_st_name='FOOTWORK', action_id=IDLE, drive=60000, input=0, blockstun=0, hitstop=0, posX=1.0)))
    add(IDLE, 12, 'FOOTWORK'); starts.clear()
    for aid, n, drain, inp, follow in moves:
        add(aid, n, 'SPECIAL', inp, drain)
        for faid, fn in follow:
            add(faid, fn, 'SPECIAL')
        frames_before = len(frames); add(IDLE, 15, 'FOOTWORK'); starts.pop()
        drive = 60000   # Drive back for the next move (a refill between moves; the pass reads each start's drop)
        for f in frames[frames_before:]: f['p1']['drive'] = drive
    nm = dict(names, **{'%04d' % IDLE: 'BAS_STD_Loop'})
    d = dict(info=dict(p1_char=char, p2_char='Ryu', replay_id='TESTLAB01'), frames=frames, hits=[],
             move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    return d, starts


def _labels(char, names, moves):
    d, starts = _capture(char, names, moves)
    chars, mn = A.label_capture(d)
    fr = d['frames']
    return [A.pretty(mn['p1']['%04d' % fr[k]['p1']['action_id']], chars['p1']) for k in starts]


def test_special_split_styles():
    assert A.special_split('SPA_CANNONSPIKE_H') == ('SPA_', 'CANNONSPIKE_H')
    assert A.special_split('SPA2_P_K') == ('SPA', '2_P_K')
    assert A.special_split('ATK_SPA_236P_01_L') == ('ATK_SPA_', '236P_01_L')
    assert A.special_split('SP_01_PsychoFlicker_Start') == ('SP_', '01_PsychoFlicker_Start')
    assert A.special_split('ATK_5MP') == (None, None)
    assert A.special_base('SPA_4_L_Start', letters=True) is None and A.special_base('SPA_4_L_Start') == '4'
    assert A.special_base('SPA2_EX_P') == 'SPA2' and A.special_base('ATK_SPA_236P_02') == 'ATK_SPA_236P'
    assert A.special_base('SP_01_PsychoFlicker_Shoot_L') == 'SP_01_PsychoFlicker' != A.special_base('SP_01_PsychoAnchor')


def test_od_name_rules():
    assert A.od_name('SPA_SYORYU_START_OD') and A.od_name('SPA_TENSENRIN_EX')
    assert not A.od_name('SPA2_EX_P', 'Jamie')                   # enhanced, not OD
    assert A.od_name('SPA2_EX_P_OD', 'Jamie')
    assert not A.od_name('ATK_SPA_SP1_M_H_EX_START', 'Terry')     # shared by M, H and OD
    assert A.od_name('SPA_JINRAI_L_EX', 'Ken')                    # one strength before _EX: OD by name, as before


def test_spa_style_od_from_drain_and_strength_from_input():
    names = {'0900': 'SPA_SPIRALARROW_L', '0901': 'SPA_SPIRALARROW_H', '0902': 'SPA_SPIRALARROW_H'}
    got = _labels('Cammy', names, [(900, 20, False, MK, []), (901, 20, False, HP, []), (902, 20, True, LK | MK, [])])
    assert got == ['Spiral Arrow (M)', 'Spiral Arrow (H)', 'Spiral Arrow (OD)']


def test_spa_digit_style_jamie(monkeypatch):
    names = {'0900': 'SPA2_P', '0901': 'SPA2_P_P', '0904': 'SPA2_P', '0921': 'SPA2_P_K', '0912': 'SPA2_P', '0913': 'SPA2_P_P',
             '0934': 'SPA2_EX_P', '0938': 'SPA2_EX_P_P', '0941': 'SPA2_EX_P', '0942': 'SPA2_EX_P_P'}
    got = _labels('Jamie', names, [
        (900, 20, False, LP, [(901, 20)]),     # L rekka, punch 2 carries L
        (904, 20, False, MP, [(921, 20)]),     # M rekka, kick 2 carries M
        (912, 20, True, LP | MP, [(913, 20)]), # OD (2 bars): hit 1 and punch 2 read OD
        (934, 20, False, LP, [(938, 20)]),     # enhanced: no Drive, not OD (was 'Freeflow Strikes (OD)' before T-109)
        (941, 20, True, LP | MP, [(942, 20)]), # enhanced OD
    ])
    assert got == ['Freeflow Strikes (L)', 'Freeflow Strikes 2 (L)', 'Freeflow Strikes (M)', 'Freeflow Kicks 2 (M)',
                   'Freeflow Strikes (OD)', 'Freeflow Strikes 2 (OD)', 'Freeflow Strikes (enhanced)', 'Freeflow Strikes 2 (enhanced)',
                   'Freeflow Strikes (enhanced) (OD)', 'Freeflow Strikes 2 (enhanced) (OD)']
    # the rekka stage labels resolve through Jamie's aliases (ours, shipped) to inputs; block advantage is the wiki's and
    # stays out of the public copies (T-118), so the test lays made-up values over the real aliases
    fd = dict(A.frame_data('Jamie'), block_adv={'236LP': -101, '236MP~6K': -102})
    monkeypatch.setitem(A._FD, A._norm('Jamie'), fd)
    assert A.block_adv('Jamie', 'Freeflow Strikes (L)') == -101 and A.block_adv('Jamie', 'Freeflow Kicks 2 (M)') == -102


def test_atk_spa_style_yasmine_od_id_named_like_l():
    # the OD Daloy ng Tubig has its own id (0940) but the L name; the drain makes it OD, and its stage 2 inherits it (T-112)
    names = {'0928': 'ATK_SPA_236P_01_L', '0929': 'ATK_SPA_236P_02', '0932': 'ATK_SPA_236P_01_M', '0936': 'ATK_SPA_236P_01_H',
             '0940': 'ATK_SPA_236P_01_L', '0941': 'ATK_SPA_236P_02'}
    got = _labels('Yasmine', names, [(928, 20, False, LP, [(929, 20)]), (940, 20, True, LP | MP, [(941, 20)])])
    assert got == ['Daloy ng Tubig (L)', 'Alon (L)', 'Daloy ng Tubig (OD)', 'Alon (OD)']


def test_atk_spa_style_terry_shared_ex_name():
    names = {'0940': 'ATK_SPA_SP1_L_START', '0941': 'ATK_SPA_SP1_M_H_EX_START', '0943': 'ATK_SPA_SP1_M_H_EX_START',
             '0945': 'ATK_SPA_SP1_END', '0946': 'ATK_SPA_SP1_END'}
    got = _labels('Terry', names, [(941, 20, False, HP, [(945, 10)]), (943, 20, True, MP | HP, [(946, 10)]),
                                   (940, 20, False, LP, [])])
    assert got == ['Rising Tackle (H)', 'Rising Tackle (H)', 'Rising Tackle (OD)', 'Rising Tackle (OD)', 'Rising Tackle (L)']


def test_sp_style_ed():
    names = {'0934': 'SP_01_PsychoFlicker_Start', '0936': 'SP_01_PsychoFlicker_Shoot_L', '0944': 'SP_01_PsychoFlicker_Shoot_M',
             '0959': 'SP_01_PsychoFlicker_Start'}
    got = _labels('Ed', names, [(934, 20, False, LP, []), (959, 20, True, LP | MP, [])])
    assert got == ['Psycho Flicker (L)', 'Psycho Flicker (OD)']
