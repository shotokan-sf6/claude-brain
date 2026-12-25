"""Move labels for three characters' specials (T-127 / T-135, shog 2026-12-18).

  - Terry (T-135): SPA_SP5 is Power Charge (236K), SPA_SP4_EX Quick Burn (214LP; its _EX is not OD, the Drive drain decides),
    SPA_SP3 Burning Knuckle (214MP / HP). Before, SP5 read Quick Burn / Burning Knuckle, SP3 Power Charge and every LP Quick
    Burn 'Power Charge (OD)'. T-140 (shog 2026-12-18): Quick Burn reads 'Burning Knuckle (Quick Burn) (L)' / '(OD)', the
    strength last so every reader that takes the strength off the end still finds it.
  - Sagat (T-127 L1): the Tiger Nexus follow-ups SPA_3_L_HIT / 3_M_HIT / 3_H_HIT are Mighty / Greedy / Nova Tiger (LK / MK / HK),
    not 'Tiger Nexus'.
  - E. Honda (T-127 L2): the Sumo Step slaps are Teppo Double Slap (first P, SUMOSTEP_5TC) and Teppo Triple Slap (second P,
    SUMOSTEP_5TC_TC), not 'Teppo Triple Slap 1 / 2'.
Synthetic captures only (ADR 0006): made-up frames carrying the game's move-name styles.
"""
import shared_core_analyze as A

LP, MP, HP, LK, MK, HK = 0x10, 0x20, 0x40, 0x80, 0x100, 0x200
IDLE = 1


def _capture(char, names, moves):
    """moves: [(action id, frames, drain, input bit, follow-ups)], each from neutral; follow-ups: [(action id, frames, input bit)]
    played right after it in SPECIAL state. Returns (capture, [first frame index of every action played])."""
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
        for faid, fn, finp in follow:
            add(faid, fn, 'SPECIAL', finp)
        before = len(frames); add(IDLE, 15, 'FOOTWORK'); starts.pop()
        drive = 60000
        for f in frames[before:]: f['p1']['drive'] = drive
    nm = dict(names, **{'%04d' % IDLE: 'BAS_STD_Loop'})
    d = dict(info=dict(p1_char=char, p2_char='Ryu', replay_id='TESTLAB02'), frames=frames, hits=[],
             move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    return d, starts


def _labels(char, names, moves):
    d, starts = _capture(char, names, moves)
    chars, mn = A.label_capture(d)
    fr = d['frames']
    return [A.pretty(mn['p1']['%04d' % fr[k]['p1']['action_id']], chars['p1']) for k in starts]


def test_terry_power_charge_quick_burn_burning_knuckle(monkeypatch):
    """T-135: the game's motion names, as the captures carry them (one id per strength), read as the move the input made."""
    monkeypatch.setattr(A, '_actionids', lambda: None)
    names = {'0915': 'SPA_SP5_L', '0916': 'SPA_SP5_L', '0917': 'SPA_SP5_H', '0918': 'SPA_SP5_H',
             '0925': 'SPA_SP4_EX_1_2', '0928': 'SPA_SP4_EX_1_2', '0931': 'SPA_SP3_M', '0933': 'SPA_SP3_H', '0934': 'SPA_SP3_H'}
    got = _labels('Terry', names, [(915, 20, False, LK, []), (916, 20, False, MK, []), (917, 20, False, HK, []),
                                   (918, 20, True, LK | MK, []),
                                   (925, 20, False, LP, []), (928, 20, True, LP | MP, []),
                                   (931, 20, False, MP, []), (933, 20, False, HP, []), (934, 20, True, MP | HP, [])])
    assert got == ['Power Charge (L)', 'Power Charge (M)', 'Power Charge (H)', 'Power Charge (OD)',
                   'Burning Knuckle (Quick Burn) (L)', 'Burning Knuckle (Quick Burn) (OD)',
                   'Burning Knuckle (M)', 'Burning Knuckle (H)', 'Burning Knuckle (OD)']


def test_terry_quick_burn_ex_is_not_od_by_name():
    """SPA_SP4_EX_1_2 is LP and OD Quick Burn alike: the name says nothing about OD (before T-135 every LP read OD)."""
    assert not A.od_name('SPA_SP4_EX_1_2', 'Terry')
    assert A.od_name('SPA_SP4_EX_1_2_OD', 'Terry')
    assert A.od_name('SPA_SP4_EX_1_2', 'Ryu')          # the exception is Terry's only
    assert A.pretty('SPA_SP4_EX_1_2', 'Terry') == 'Burning Knuckle (Quick Burn)'


def test_sagat_tiger_nexus_follow_ups(monkeypatch):
    """T-127 L1: the follow-up is picked by the kick pressed after the starter, whatever the starter's strength."""
    monkeypatch.setattr(A, '_actionids', lambda: None)
    names = {'0951': 'SPA_03_L', '0953': 'SPA_03_M', '0955': 'SPA_03_H',
             '0958': 'SPA_3_L_HIT', '0960': 'SPA_3_M_HIT', '0963': 'SPA_3_H_HIT'}
    got = _labels('Sagat', names, [(951, 20, False, LK, [(958, 20, LK)]), (953, 20, False, MK, [(960, 20, MK)]),
                                   (955, 20, False, HK, [(963, 20, HK)]), (951, 20, False, LK, [(963, 20, HK)])])
    assert got == ['Tiger Nexus (L)', 'Mighty Tiger (Tiger Nexus~6LK)', 'Tiger Nexus (M)', 'Greedy Tiger (Tiger Nexus~6MK)',
                   'Tiger Nexus (H)', 'Nova Tiger (Tiger Nexus~6HK)', 'Tiger Nexus (L)', 'Nova Tiger (Tiger Nexus~6HK)']


def test_honda_teppo_slaps_in_order():
    """T-127 L2: the first P after Sumo Step is Teppo Double Slap, the second Teppo Triple Slap (the cache's names)."""
    assert A.pretty('SPA_SUMOSTEP_5TC_Y4', 'E Honda') == 'Teppo Double Slap'
    assert A.pretty('SPA_SUMOSTEP_5TC', 'E Honda') == 'Teppo Double Slap'
    assert A.pretty('SPA_SUMOSTEP_5TC_OD', 'E Honda') == 'Teppo Double Slap (OD)'
    assert A.pretty('SPA_SUMOSTEP_5TC_TC', 'E Honda') == 'Teppo Triple Slap'
    assert A.pretty('SPA_SUMOSTEP_2TC', 'E Honda') == 'Taiho Cannon Lift'


def test_new_labels_have_frame_data_aliases():
    """The new labels map to the cache's inputs (aliases are our own field, kept in the public copies)."""
    al = lambda c: A.frame_data(c).get('aliases', {})
    assert al('Sagat')['Mighty Tiger (Tiger Nexus~6LK)'] == '214K~6LK'
    assert al('Sagat')['Nova Tiger (Tiger Nexus~6HK)'] == '214K~6HK'
    assert al('E Honda')['Teppo Double Slap'] == '236K~P' and al('E Honda')['Teppo Triple Slap'] == '236K~P~P'
    assert al('Terry')['Power Charge'] == '236?K' and al('Terry')['Burning Knuckle (Quick Burn) (L)'] == '214LP'


def test_terry_quick_burn_reads_as_burning_knuckle_and_finds_its_frame_data():
    """T-140: 214LP reads as Burning Knuckle with Quick Burn in brackets, the strength last, and still finds the cache's
    LP / OD Quick Burn rows (not MP Burning Knuckle's) through block_adv, invuln.lookup (aliases, then invuln.NAME_ALIASES)
    and the moveframes input and cache name match."""
    from shotokan import invuln, moveframes as MF
    assert A.pretty('SPA_SP4_EX_1_2_L', 'Terry') == 'Burning Knuckle (Quick Burn) (L)'
    assert A.pretty('SPA_SP4_EX_1_2_OD', 'Terry') == 'Burning Knuckle (Quick Burn) (OD)'
    assert A.pretty('SPA_SP3_M', 'Terry') == 'Burning Knuckle (M)' and A.pretty('SPA_SP3_OD', 'Terry') == 'Burning Knuckle (OD)'
    assert MF.base_label('Burning Knuckle (Quick Burn) (L)') == 'Burning Knuckle (Quick Burn)'   # its own row, apart from SP3
    fd = A.frame_data('Terry')
    assert A.block_adv('Terry', 'Burning Knuckle (Quick Burn) (L)') == fd['block_adv']['214LP']
    invuln.lookup.cache_clear()
    assert invuln.lookup('Terry', 'Burning Knuckle (Quick Burn) (L)')['name'] == 'LP Quick Burn'
    assert invuln.lookup('Terry', 'Burning Knuckle (Quick Burn) (OD)')['name'] == 'OD Quick Burn'
    assert invuln.lookup('Terry', 'Burning Knuckle (Quick Burn)')['name'] == 'LP Quick Burn'   # no strength read: not MP Burning Knuckle
    assert invuln.lookup('Terry', 'Burning Knuckle (M)')['name'] == 'MP Burning Knuckle'
    assert MF._names_match('Burning Knuckle (Quick Burn)', 'OD Quick Burn', 'Terry') == 2
    assert MF._names_match('Burning Knuckle (Quick Burn)', 'MP Burning Knuckle', 'Terry') == 0
    inp, how = MF.assign_input('Terry', 'SPA_SP4_EX_1_2', 'Burning Knuckle (Quick Burn) (L)', 'L', False, 'P', None, (), fd, 'special')
    assert (inp, how) == ('214LP', 'ours')
