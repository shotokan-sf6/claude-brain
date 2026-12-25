"""Move names in combo routes and stats (T-219, 2026-12-24): shotokan/movelabels.py.

1. Jamie's drink marks are part of the shown name only: matching, inputs and frame-data lookups find the move without them.
   His 5LP with drinks is another move than the plain one (-3 / +4 on block) and stays apart.
2. A follow-up's name is one route step; a move's later parts are neither a press, a use nor a step.
3. Names by the game's move ids where the move list gives two moves one name, and where a patch moved the ids.
4. Lily's Mexican Typhoon isn't a throw, Luke's DDT isn't a Drive Reversal.
5. A combo with no move step of its own takes the projectile that hit.
Synthetic captures and made-up values only (ADR 0006).
"""
import json, re

import pytest

import shared_core_analyze as A
from shotokan import actionids as ID, capcom as CC, framedata as FD, guard as G, movelabels as MV, moveframes as MF, punish as PU

IDLE = 1
LP, LK, HP = 0x10, 0x80, 0x40
BIT1, BIT2 = 'Bitter Strikes (5LP~LK) (requires 1+ drink)', 'Bitter Strikes (5LP~LK~MP) (requires 1+ drink)'
JAMIE = {600: 'ATK_5LP', 603: 'ATK_5LP_DRK', 604: 'ATK_5LP_DRK_TC1', 605: 'ATK_5LP_DRK_TC2', 641: 'ATK_2HK_HK', 659: 'ATK_6MK', 660: 'ATK_6MK_DRK',
         661: 'ATK_6MK_MK_Y3', 673: 'ATK_4HP', 674: 'ATK_4HP_DRK', 675: 'ATK_4HP_HP', 679: 'ATK_6HK', 680: 'ATK_6HK_DRK', 681: 'ATK_6HK_WALK'}


def side(**kw):
    return dict(dict(act_st_name='FOOTWORK', action_frame=0, action_id=IDLE, blockstun=0, burnout=False, drive=60000, hitstun=0, hitstop=0, input=0,
                     hp=10000, hp_recoverable_cap=10000, posX=0.0, posY=0.0, super=0), **kw)


def capture(char, names, script, hits=(), projectiles=(), replay_id='TESTT219A', drive=()):
    """script: (action id, frames[, input[, state]]) of char on p1; hits: frame indexes where P1 hits Ryu; drive: {frame index: Drive from there}."""
    fr, hp = [], 10000
    stun = {k + j for k in hits for j in range(18)}
    d1 = 60000
    for aid, n, *more in script:
        inp = more[0] if more else 0
        st = more[1] if len(more) > 1 else 'FOOTWORK' if aid == IDLE else 'SPECIAL' if names.get(aid, '').startswith(('SPA', 'NG')) else 'ATCK'
        for j in range(n):
            k = len(fr); d1 = dict(drive).get(k, d1)
            if k in hits: hp -= 300
            fr.append(dict(fight_st=4, i=k + 1, round=0, round_timer=90, stage_timer=k,
                           p1=side(act_st_name=st, action_id=aid, action_frame=j, input=inp if j == 0 else 0, drive=d1),
                           p2=side(posX=1.5, hp=hp, hp_recoverable_cap=hp, **(dict(act_st_name='DAMAGE', action_id=400, hitstun=9) if k in stun else {}))))
    hs = [dict(attacker='p1', victim='p2', frame=k + 1, round=0, stage_timer=k, attacker_action_id=fr[k]['p1']['action_id'], victim_action_id=IDLE,
               attacker_action_frame=5, attacker_combo_count=n + 1, attacker_combo_damage=300 * (n + 1), victim_counter=dict(dm=False, fw=False, trg=0),
               victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=20),
               victim_hit=dict(ComboAdd=1, DmgKind=0, DmgType=3, DmgValue=300, HitStun=20), victim_hp=10000 - 300 * (n + 1), victim_posY=0.0)
          for n, k in enumerate(sorted(hits))]
    nm = {'%04d' % i: n for i, n in {**names, IDLE: 'BAS_STD_Loop', 9: 'BAS_FORWARD_START'}.items()}
    info = dict(battle_type=0, p1_char=char, p1_control=0, p1_name='P1-Test', p1_cfn_id=None, p1_mr=None, p1_lp=None, p1_char_id=1, p2_char='Ryu',
                p2_control=0, p2_name='P2-Test', p2_cfn_id=None, p2_mr=None, p2_lp=None, p2_char_id=2, player_fields=[], replay_id=replay_id,
                round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=fr, hits=hs, info=info, move_names={'p1': nm, 'p2': {'0001': 'BAS_STD_Loop', '0400': 'BAS_DMG_STD'}},
                projectiles=list(projectiles), stats=[])


def run(tmp_path, cap):
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(cap), encoding='utf-8')
    r = A.analyze(str(p), 1, 'P1-Test')
    return dict(hits=r['rows'], usage=dict(r['usage']['P1-Test']))


def labels(cap):
    _, nm = A.label_capture(cap)
    return [A.pretty(nm['p1'].get('%04d' % f['p1']['action_id'], ''), cap['info']['p1_char']) for f in cap['frames']]


# 1. Jamie's drinks

def test_jamie_labels():
    nm = {'%04d' % i: n for i, n in JAMIE.items()}; MV.rename('Jamie', nm)
    got = {i: A.pretty(nm['%04d' % i], 'Jamie') for i in JAMIE}
    assert got[600] == '5LP' and got[603] == '5LP (1+ drink)'
    assert (got[604], got[605]) == (BIT1, BIT2)
    assert got[659] == got[660] == '6MK' and got[673] == got[674] == '4HP' and got[679] == got[680] == '6HK'
    assert got[661] == 'Full Moon Kick (6MK~MK) (requires 2+ drinks)'
    assert got[675] == 'Intoxicated Assault (4HP~HP) (requires 3+ drinks)'
    assert got[681] == 'Ransui Haze (6HK~4HK) (requires 4 drinks)'
    assert got[641] == 'Phantom Sway (2HK~HK)'


def test_the_mark_is_display_only():
    for lab, plain, inp in ((BIT1, 'Bitter Strikes (5LP~LK)', '5LP~LK'), (BIT2, 'Bitter Strikes (5LP~LK~MP)', '5LP~LK~MP'),
                            ('Ransui Haze (6HK~4HK) (requires 4 drinks)', 'Ransui Haze (6HK~4HK)', '6HK~4HK')):
        assert MV.plain(lab) == MV.ref_label(lab) == MV.alias_label(lab) == plain
        assert MV.input_of(lab) == MV.input_of(plain) == inp and MV.drink_mark(lab) and not MV.drink_mark(plain)
    # the one bare normal with a mark is another move than the normal; its input is the same button
    assert MV.plain('5LP (1+ drink)') == '5LP (1+ drink)' and MV.input_of('5LP (1+ drink)') == '5LP'


def test_marked_steps_keep_their_input_in_a_route():
    import combo_efficiency as E, lethal_check as L, shared_core_turns as T
    assert E.step_input('Jamie', BIT1) == '5LP~LK' and E.step_input('Jamie', BIT2) == '5LP~LK~MP'
    for light in ('5LP', '5LP (1+ drink)'):
        assert T.LIGHT.match(light) and L.LIGHT.match(light) and L.lone_ok(light, 'Jamie')
    assert not T.LIGHT.match(BIT1)


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / 'fd'; (d / 'capcom').mkdir(parents=True); FD.clear_cache(); yield d; FD.clear_cache()


def _val(i, label, inp, starts, **vals):
    return dict(id=i, label=label, input=inp, kind='normal', starts=starts, fields={k: dict(value=v, n=20, few=False) for k, v in vals.items()})


def test_frame_data_finds_the_move_with_its_mark(folder):
    mf = {'characters': {'Jamie': {'20261217': [
        _val(600, 'Stand LP', '5LP', 50, block_adv=4, startup=4), _val(603, '5LP (1+ drink)', None, 400, block_adv=-3, startup=4),
        _val(604, 'Bitter Strikes (requires 1+ drink)', '5LP~5LK', 200, block_adv=-8, startup=9),
        _val(605, 'Bitter Strikes (requires 1+ drink)', '5LP~5LK~5MP', 180, block_adv=-10, startup=12),
        _val(660, 'Falling Star Kick', '6MK', 90, block_adv=-3, startup=21)]}}}
    ask = lambda lab, f='block_adv': FD.lookup('Jamie', lab, f, mf=mf, cc_dir=str(folder / 'capcom'), fd={})
    assert ask('5LP') == (4, 'measured') and ask('5LP (1+ drink)') == (-3, 'measured')     # never blended
    assert ask(BIT1) == ask('Bitter Strikes (5LP~LK)') == (-8, 'measured')
    assert ask(BIT2) == (-10, 'measured') and ask(BIT2, 'startup') == (12, 'measured')
    assert ask('6MK') == (-3, 'measured')


def test_capcom_and_guard_find_the_move_with_its_mark(folder):
    row = lambda name, inp, **kw: dict(dict(section='Normal Moves', name=name, input=inp, strength=None, od=False, startup=None, active=None,
                                            recovery=None, hit_adv=None, block_adv=None, damage=0, jump=False, raw={'input_raw': inp}), **kw)
    (folder / 'capcom' / 'jamie.json').write_text(json.dumps(dict(character='jamie', slug='jamie', moves=[
        row('Bitter Strikes 1', '5LP~5LK', startup=9, block_adv=-8), row('Freeflow', '236P', startup=16)])), encoding='utf-8')
    (folder / 'capcom' / 'kimberly.json').write_text(json.dumps(dict(character='kimberly', slug='kimberly', moves=[
        row('Sprint', '236K'), row('Shadow Slide', '236K > MK', startup=20, damage=700)])), encoding='utf-8')
    cc = str(folder / 'capcom'); mf = {'characters': {}}
    assert (CC.find('Jamie', BIT1, cc, mf) or {}).get('startup') == 9 or CC.match_move('Jamie', {'label': BIT1, 'input': '5LP~5LK'}, cc)[0] == 0
    # a follow-up reads as its own row, not its starter's
    assert CC.find('Kimberly', 'Shadow Slide (Sprint~MK)', cc, mf)['damage'] == 700
    assert CC.no_attack('Kimberly', 'Shadow Slide (Sprint~MK)', None, cc) is False and CC.no_attack('Kimberly', 'Sprint', '236K', cc) is True
    assert G.lookup('Jamie', BIT1) == G.lookup('Jamie', 'Bitter Strikes (5LP~LK)')


def test_move_frames_rows(folder):
    inp = lambda name, lab, kind='normal', fd=None, **kw: MF.assign_input('Jamie', name, lab, kw.get('st'), kw.get('od', False), None, None, (), fd or {}, kind)[0]
    assert inp('ATK_5LP_DRK_TC1', BIT1) == '5LP~5LK' and inp('ATK_5LP', '5LP') == '5LP'
    assert inp('ATK_5LP_DRK', '5LP (1+ drink)') is None                                    # not a second 5LP row
    assert MF.common_name({'move_names': {'5LP~5LK': 'Bitter Strikes 1 (Drink 1)'}}, '5LP~5LK', 'normal', BIT1) == 'Bitter Strikes (requires 1+ drink)'
    assert MF.common_name({}, '5LP', 'normal', '5LP (1+ drink)') == '5LP (1+ drink)'
    assert inp('ATK_88HK', 'j.HK (neutral)') == '8HK' and inp('ATK_8HK', 'j.HK') == 'j.HK'
    sonic = {'aliases': {'Sonic Blade': '214?P'}}
    assert inp('SPA_SONICCROSS', 'Sonic Cross (Sonic Blade~6P)', 'special', sonic) == '214P > 6P'
    assert CC.label_input('Hun Dun (5LP~LP)') == '5LP~5LP' and CC.label_input('Follow-up (214LP~6P) (L)') == '214LP > 6P'


# 2. Follow-ups and parts

def test_a_follow_up_is_one_route_step(tmp_path):
    names = {902: 'SPA_Hayagake', 910: 'SPA_Hayagake_MK'}
    r = run(tmp_path, capture('Kimberly', names, [(IDLE, 40), (902, 18, LK), (910, 30), (IDLE, 40)], hits=(68,)))
    assert r['hits'][0]['route'].split(' > ')[-1] == 'Shadow Slide (Sprint~MK)' and r['hits'][0]['route'].count(' > ') <= 1


def test_follow_up_names():
    assert MV.split_follow('Shadow Slide (Sprint~MK) (OD)') == ('Shadow Slide (OD)', 'Sprint', 'MK')
    assert MV.ref_label('Shadow Slide (Sprint~MK)') == 'Sprint > Shadow Slide'
    for lab in ('Fire Kick (2MK~HK)', 'Yoso Kick (j.2MK~MK)', BIT1, '5LP', 'Focus Force (214K) (OD)'):
        assert MV.split_follow(lab) is None and not MV.is_follow_up(lab), lab
    assert MV.is_follow_up('Tracer Combination (214P~6PP) (L)') and MV.is_follow_up('Hooligan > Reverse Edge')
    assert not PU.is_starter('Shadow Slide (Sprint~MK)') and not PU.is_starter('Tracer Combination (214P~6PP) (L)') and PU.is_starter('5HP')


def test_a_name_shows_its_strength_once():
    """'Dimachaerus follow-up (214LP~6P) (L)' and 'Dégagé (LK) (L)' said it in the input and again after it, for every character."""
    twice = re.compile(r'\((?:[\[\]\d]+|j\.)?[LMH][PK](?:~[^()]*)?(?:, [^()]*)?\) \([LMH]\)|\(\d+(?:PP|KK)(?:~[^()]*)?\) \(OD\)')
    for char, rows in MV.ROWS.items():
        for raw, _ in rows:
            for st in ('', '_L', '_M', '_H', '_OD'): assert not twice.search(A.pretty(raw + st, char)), (char, raw + st)
    assert [A.pretty('SPA_DIMACH2_' + s, 'Marisa') for s in ('L', 'OD')] == ['Dimachaerus follow-up (214P~6P) (L)', 'Dimachaerus follow-up (214P~6P) (OD)']
    assert A.pretty('SPA_SHAKKA2_H', 'Akuma') == 'Adamant Flame follow-up (214P~6P) (H)'
    assert [A.pretty(n, 'Manon') for n in ('SPA_02_LOW', 'SPA_02_LOW_L', 'SPA_02_MIDDLE_M', 'SPA_02_HIGH', 'SPA_02_HIGH_OD')] == \
        ['Dégagé (L)', 'Dégagé (L)', 'Dégagé (M)', 'Dégagé (HK, overhead)', 'Dégagé (HK, overhead) (OD)']
    # the frame data still finds each strength: the input is read with it
    assert [MV.input_of(f'X (214P~6P) ({s})') for s in ('L', 'M', 'H', 'OD')] == ['214LP~6P', '214MP~6P', '214HP~6P', '214PP~6P']
    assert MV.input_of('X (5LP~LP)') == '5LP~LP' and MV.input_of('X (214K) (H)') == '214HK' and MV.input_of('X (Sprint~K) (L)') is None


def test_a_later_part_is_no_press_no_use_and_no_step(tmp_path):
    # Terry's 5HP goes on into 0607 / 0608, both ATK_5HP_... in the list: one button, one use, one step
    names = {606: 'ATK_5HP', 607: 'ATK_5HP_HIT', 608: 'ATK_5HP_END', 900: 'SPA_SP1_L'}
    r = run(tmp_path, capture('Terry', names, [(IDLE, 40), (606, 9), (607, 12), (608, 6), (IDLE, 60)], hits=(50,)))
    assert r['hits'][0]['route'] == '5HP'
    assert {k: v for k, v in r['usage'].items() if 'HP' in k} == {'5HP': 1}
    assert A._same_move('ATK_5HP', 'ATK_5HP_PART') and A.move_family('ATK_5HP_PART') == 'ATK_5HP'
    # a part met with nothing before it is still its move
    assert A.pretty('ATK_5HP_PART', 'Terry') == '5HP'


def test_no_raw_name_is_left():
    left = [(c, lab) for c, rows in MV.ROWS.items() for _, lab in rows if re.search(r'_|(^|\W)(TC|NGA|DRK)\d?\b', lab)]
    assert left == []


# 3. Names by id

def test_two_moves_with_one_raw_name():
    nm = {'0606': 'ATK_5MP', '0604': 'ATK_5MP'}
    MV.rename('Alex', nm)
    assert A.pretty(nm['0606'], 'Alex') == 'Palm Strikes (5MP~HP)' and A.pretty(nm['0604'], 'Alex') == '5MP'
    again = dict(nm); MV.rename('Alex', again); assert again == nm


OLD_KEN = {'0930': 'SPA_JINRAI_L', '0931': 'SPA_JINRAI_M', '0932': 'SPA_JINRAI_H'}


def test_ids_a_patch_moved():
    before, after = dict(OLD_KEN), dict(OLD_KEN)
    MV.rename('Ken', before, '20261013'); MV.rename('Ken', after, '20261217')
    name = lambda nm, i: A.pretty(nm.get('%04d' % i, ''), 'Ken')
    assert [name(before, i) for i in (930, 931, 932)] == [name(after, i) for i in (931, 932, 933)]
    assert '0930' not in after                                                       # the patch's own new action: no name known
    assert MV.move_id('Ken', 931, '20261217', '20261013') == 930 and MV.move_id('Ken', 930, '20261013', '20261217') == 931
    assert MV.move_id('Ryu', 931, '20261217', '20261013') == 931
    # a list exported after the patch already has the new numbers
    fresh = {'0930': 'SPA_JINRAI_NEW', '0931': 'SPA_JINRAI_L'}
    assert not MV.stale('Ken', fresh)


def test_the_id_map_follows_a_moved_id(tmp_path, monkeypatch):
    p = tmp_path / 'action_ids.json'
    p.write_text(json.dumps({'patches': {'20261013': {'Yasmine': {'0980': dict(name='SPA_623K_START', status='pure', strength='L', n=50)}}, '20261217': {'Yasmine': {}}}}))
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p))
    assert ID.strength('Yasmine', 984, '20261217') == 'L' and ID.strength('Yasmine', 980, '20261217') is None
    assert ID.strength('Yasmine', 980, '20261013') == 'L'


def _map(tmp_path, monkeypatch, char, e):
    p = tmp_path / 'action_ids.json'
    p.write_text(json.dumps({'patches': {'20261013': {char: {'%04d' % k: dict(name=n, status=st, strength=s, n=c) for k, (n, st, s, c) in e.items()}}}}))
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p))
    ID._CACHE.clear()   # two maps written within one clock tick look the same to it


def test_settled_votes_beat_a_stray_press(tmp_path, monkeypatch):
    # HP was pressed on the frame, the id has been the light version 200 times; with 5 votes the press still decides
    names = {910: 'SPA_HADO', 911: 'SPA_HADO', 912: 'SPA_HADO'}
    for votes, want in ((200, '(L)'), (5, '(H)')):
        _map(tmp_path, monkeypatch, 'Ryu', {910: ('SPA_HADO', 'pure', 'L', votes), 911: ('SPA_HADO', 'pure', 'M', 50), 912: ('SPA_HADO', 'pure', 'H', 50)})
        assert labels(capture('Ryu', names, [(IDLE, 12), (910, 20, 0x40), (IDLE, 15)]))[12].endswith(want), votes
    assert ID.settled('Ryu', 911, None) == 'M'


def test_an_od_does_not_make_the_next_special_od():
    # SPA_SP1_ and SPA_SP2_ both read as 'SP': the second special inherited (OD) from the first
    assert A.special_base('SPA_SP1_START', letters=True) != A.special_base('SPA_SP2_START', letters=True)


# 4. Lily and Luke

def test_mexican_typhoon_is_no_throw_and_ddt_no_drive_reversal(tmp_path):
    lily = {715: 'NGS', 721: 'NGA_6', 1002: 'NGS_MexicanTyphoon', 1003: 'NGA_MexicanTyphoon_M', 1012: 'NGS_MexicanTyphoon'}
    nm = {'%04d' % k: v for k, v in lily.items()}; MV.rename('Lily', nm)
    assert [A.pretty(nm[k], 'Lily') for k in ('0715', '0721')] == ['Throw attempt', 'Throw']
    assert [A.pretty(nm[k], 'Lily') for k in ('1002', '1003', '1012')] == ['Mexican Typhoon (M)', 'Mexican Typhoon (M)', 'Mexican Typhoon (OD)']
    r = run(tmp_path, capture('Lily', lily, [(IDLE, 40), (1002, 25), (IDLE, 40), (715, 25), (IDLE, 40)]))
    assert r['usage'].get('Mexican Typhoon (M)', r['usage'].get('Mexican Typhoon')) == 1
    assert sum(v for k, v in r['usage'].items() if k.startswith('Throw')) == 1
    luke = {'0850': 'ATK_CTA_4', '0936': 'ATK_CTA_4_DDT'}; MV.rename('Luke', luke)
    assert A.pretty(luke['0850'], 'Luke') == 'Drive Reversal' and A.pretty(luke['0936'], 'Luke') == 'DDT (Flash Knuckle~PP)'


# 5. A projectile that lands while the player walks

def test_route_of_a_projectile_that_hits_behind_the_walk(tmp_path):
    names = {900: 'SPA_HADO_L'}
    obj = lambda f, **kw: dict(slot=0, frame=f, fields=dict(dict(mActionId=5, mActUniqueId=7, mMasterActId=900, pl_no=0, routine_0=1, attack_cnt=0, hit_st=0), **kw))
    script = [(IDLE, 40), (900, 40, LP), (9, 60), (IDLE, 40)]
    log = [obj(55), obj(121, routine_0=2, attack_cnt=1), obj(122, routine_0=3, attack_cnt=1)]
    with_log = run(tmp_path, capture('Ryu', names, script, hits=(120,), projectiles=log))
    assert with_log['hits'][0]['route'].startswith('Hadoken')
    without = run(tmp_path, capture('Ryu', names, script, hits=(120,)))
    assert not without['hits'][0]['route']


def test_the_renamed_one_bar_follow_up_still_counts_as_drive_spent_on_a_special():
    """C.Viper's Tracer shared the Thunder Knuckle feint's raw name; its new one must stay in the 1-bar list"""
    nm = {'0912': 'SPA_THN_L_AD'}
    MV.rename('C.Viper', nm)
    assert nm['0912'].startswith('SPA_TRACER') and A.ONE_BAR.match(nm['0912'])
    assert A.pretty(nm['0912'], 'C.Viper').startswith('Tracer Combination (214P~6PP)')


def test_a_neutral_jump_button_keeps_its_base_damage(monkeypatch):
    """'j.HK (neutral)' reads the wiki's one j.HK row: without it no counter hit was spotted on Ken's neutral j.HK"""
    monkeypatch.setitem(A._BD_NORM, 'testchar', {'j.HK': 800, '5HP': 700})
    assert A.base_damage('Testchar', 'j.HK (neutral)') == A.base_damage('Testchar', 'j.HK') == 800
    assert A.base_damage('Testchar', 'Bushin Prism Strikes (5LP~MP)') is None and A.base_damage('Testchar', None) is None


def test_a_neutral_jump_button_reads_the_jump_row_unless_it_has_its_own(folder):
    mf = {'characters': {'Ken': {'20261217': [_val(655, 'j.HK', 'j.HK', 50, startup=10)]}}}
    ask = lambda lab, fd: FD.lookup('Ken', lab, 'startup', mf=mf, cc_dir=str(folder / 'capcom'), fd=fd)
    assert ask('j.HK (neutral)', {}) == ask('j.HK', {}) == (10, 'measured')
    assert ask('j.HP (neutral)', {}) == (None, None)


def test_a_diagonal_jump_button_is_the_plain_one_for_every_character():
    """ATK_9HK was left as '9HK' for Chun-Li and Rashid, whose jump HK has two ids like Juri's and Ken's"""
    for char, diag, neutral in (('Juri', 660, 662), ('Ken', 655, 656), ('Chun-Li', 622, 621), ('Rashid', 659, 678)):
        nm = {f'{diag:04d}': 'ATK_9HK', f'{neutral:04d}': 'ATK_8HK'}
        MV.rename(char, nm)
        assert (A.pretty(nm[f'{diag:04d}'], char), A.pretty(nm[f'{neutral:04d}'], char)) == ('j.HK', 'j.HK (neutral)'), char


def test_lipad_ng_agila_od_keeps_its_strength_to_the_hit():
    nm = {f'{i:04d}': 'SPA_623K_START' for i in (989, 990)}; nm['0991'] = 'SPA_623K_HIT'; nm['0992'] = 'SPA_623K_END'
    MV.rename('Yasmine', nm)
    assert [A.pretty(nm[f'{i:04d}'], 'Yasmine') for i in (989, 990, 991)] == ['Lipad ng Agila (OD)'] * 3 and MV.is_part(nm['0992'])


def test_an_od_that_starts_in_another_strengths_id_is_one_od_use(tmp_path, monkeypatch):
    """The second button came a frame later: 0903 (H) for one frame, then the OD id. The settled votes on 0903 named the use H."""
    _map(tmp_path, monkeypatch, 'Ken', {901: ('SPA_TEST_L', 'pure', 'L', 90), 903: ('SPA_TEST_H', 'pure', 'H', 90), 904: ('SPA_TEST_OD', 'od', None, 20), 922: ('SPA_OTHER_OD', 'od', None, 20)})
    names = {901: 'SPA_TEST_L', 903: 'SPA_TEST_H', 904: 'SPA_TEST_OD', 922: 'SPA_OTHER_OD', 909: 'SPA_TEST_END'}
    at = lambda script, drive: labels(capture('Ken', names, script, drive=drive))
    od = at([(IDLE, 12), (903, 1, 0x40), (904, 8, 0x60), (909, 6), (IDLE, 12)], {14: 40000})
    assert [x for x in od if 'Test' in x or 'TEST' in x] and not any('_H' in x for x in od)
    assert not any('_H' in x for x in at([(IDLE, 12), (903, 1, 0x40), (922, 8, 0x60), (IDLE, 12)], {14: 40000}))   # another special's id first
    plain = at([(IDLE, 12), (903, 14, 0x40), (904, 8, 0x60), (IDLE, 12)], {27: 40000})                                    # the H move, then an OD one
    assert any('_H' in x for x in plain), set(plain)
    free = at([(IDLE, 12), (903, 1, 0x40), (904, 8, 0x40), (IDLE, 12)], {})                    # an id with an OD name that cost no Drive
    assert any('_H' in x for x in free), set(free)


def test_a_capture_without_a_patch_reads_the_oldest_votes(tmp_path, monkeypatch):
    """No sidecar means recorded before them (2026-12-10): the newest patch's votes on an id it moved are another move's."""
    from shotokan import actionids as AI
    p = str(tmp_path / 'two.json')
    json.dump(dict(patches={'20261013': {'Yasmine': {'0974': dict(name='A', status='od', n=1)}}, '20261217': {'Yasmine': {'0974': dict(name='B', status='pure', strength='H', n=40)}}}), open(p, 'w'))
    assert AI.entry('Yasmine', 974, A.OLD_PATCH, p)['status'] == 'od' and AI.entry('Yasmine', 974, None, p)['status'] == 'pure'


def test_a_plain_special_right_after_an_od_one_is_plain(tmp_path, monkeypatch):
    """Ryu's light fireball straight after the OD one read as OD too (one name for all of them), and paid for no Drive."""
    _map(tmp_path, monkeypatch, 'Ryu', {900: ('SPA_HADO', 'pure', 'L', 200), 902: ('SPA_HADO', 'pure', 'M', 200), 906: ('SPA_HADO', 'od', None, 30), 909: ('SPA_HADO', 'part', None, 0)})
    names = {900: 'SPA_HADO', 902: 'SPA_HADO', 906: 'SPA_HADO', 909: 'SPA_HADO'}
    got = labels(capture('Ryu', names, [(IDLE, 12), (906, 20, 0x30), (909, 20), (900, 20, 0x10), (IDLE, 12)], drive={14: 40000}))
    assert [got[k] for k in (13, 35, 55)] == ['Hadoken (OD)', 'Hadoken (OD)', 'Hadoken (L)']


def test_a_held_buttons_parts_are_one_press():
    """Marisa's charged 5HP runs through three ids; the last two share a name, and the third read as a press of its own that ended the
    string, so the presses after it were lost."""
    import shared_core_turns as T
    script = [(IDLE, 12), (607, 14, HP), (609, 10, HP), (610, 3), (612, 20, HP), (IDLE, 12)]
    cap = capture('Marisa', {607: 'ATK_5HP', 609: 'ATK_5HP', 610: 'ATK_5HP', 612: 'ATK_5HP_HP'}, script)
    A.label_capture(cap)
    mname = lambda n, s, aid: (n.get(s) or {}).get('%04d' % aid) or str(aid)
    fr = cap['frames']
    side = 'p1' if cap['info']['p1_char'] == 'Marisa' else 'p2'
    got = T._presses(fr, side, 1, len(fr), cap['move_names'], mname, A._same_move)
    assert [A.pretty(mname(cap['move_names'], side, fr[k][side]['action_id']), 'Marisa') for k in got] == ['5[HP] (charged)', 'Heavy Two Hitter (5HP~HP)']


def test_an_od_paid_with_the_last_drive_is_od(tmp_path, monkeypatch):
    """Under 2 bars an OD takes what is left (burnout); an id the map knows as OD reads OD then too. Another id going empty doesn't."""
    for status, want in (('od', True), ('shared', False)):
        _map(tmp_path, monkeypatch, 'Ken', {903: ('SPA_TEST_H', status, None, 50), 901: ('SPA_TEST_L', 'pure', 'L', 50)})
        cap = capture('Ken', {903: 'SPA_TEST_H', 901: 'SPA_TEST_L'}, [(IDLE, 12), (903, 20, 0x40), (IDLE, 12)])
        for i, f in enumerate(cap['frames']): f['p1']['drive'] = 12000 if i < 13 else 0
        assert labels(cap)[20].endswith('OD') is want, status
