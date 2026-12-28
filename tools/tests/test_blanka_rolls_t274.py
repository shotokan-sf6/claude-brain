"""Blanka's rolls by move id (T-274), a held player's borrowed animation and Sagat's 5MK~HK (T-275), `focus --json` (T-276); 2026-12-27.

Blanka Ball, Backstep Rolling and Vertical Rolling play later parts with the same names (SPA_ROLLING_GUARD, SPA_ROLLING_B_Loop, ...). The
landing of a blocked Vertical Rolling read as a Blanka Ball and the bounce of a Blanka Ball as a Vertical Rolling: the punish went to the
wrong move, both moves were counted more than once a use, and a blocked roll had no block punish window (the name changed in blockstun).
Synthetic captures and made-up values only (ADR 0006).
"""
import collections as C, json, os, subprocess, sys

import pytest

import shared_core_analyze as A
import shared_core_turns as T
from shotokan import focus as FO, movelabels as MV, moveframes as MF
from test_move_names_t219 import HP, IDLE, capture, labels, run, side

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LP, LK, HK = 0x10, 0x80, 0x200
# the game's own names of his roll ids: three moves, one set of names
BALL = {859: 'SPA_ROLLING_START', 862: 'SPA_ROLLING_GUARD', 863: 'SPA_ROLLING_GUARD_LAND', 864: 'SPA_ROLLING_B_Loop', 865: 'SPA_ROLLING_END',
        873: 'SPA_ROLLING_START', 874: 'SPA_ROLLING_F_Loop', 875: 'SPA_ROLLING_LAND', 876: 'SPA_ROLLING_B_Loop', 877: 'SPA_ROLLING_END',
        885: 'SPA_ROLLING_START', 890: 'SPA_ROLLING_B_Loop', 891: 'SPA_ROLLING_END'}
BACK = {962: 'SPA_BST_ROLLING_START', 963: 'SPA_ROLLING_F_Loop_CR', 966: 'SPA_BST_ROLLING_START', 967: 'SPA_ROLLING_F_Loop_CR'}
VERT = {971: 'SPA_ROLLING_8_M_START', 972: 'SPA_ROLLING_B_Loop_CR', 977: 'SPA_ROLLING_B_Loop_CR', 978: 'SPA_ROLLING_END', 979: 'SPA_ROLLING_GUARD',
        980: 'SPA_ROLLING_GUARD_LAND', 990: 'SPA_ROLLING_8_M_START', 991: 'SPA_ROLLING_B_Loop_CR', 996: 'SPA_ROLLING_GUARD', 997: 'SPA_ROLLING_GUARD_LAND'}
HUNT = {1023: 'SPA_ROLLING_LAND', 1024: 'SPA_WILDHUNT_AIR', 1025: 'SPA_WILDHUNT_LAND'}
NAMES = {**BALL, **BACK, **VERT, **HUNT, 926: 'SPA_THUNDER_START'}
OD_AT = {21: 40000}   # two Drive bars gone on the second frame of the move, which starts on frame 20


def roll(start, *parts, button=HP, drive=(), then=()):
    return capture('Blanka', NAMES, [(IDLE, 20), (start, 12, button), *[(p, 12) for p in parts], *then, (IDLE, 60)], drive=drive)


def uses(r):
    return {k: v for k, v in r['usage'].items() if 'Roll' in k or 'Ball' in k or 'Wild' in k}


@pytest.mark.parametrize('start, parts, button, drive, want', [
    (971, (972, 977, 978), LK, (), 'Vertical Rolling (L)'),              # whiffed: the landing is shared by every strength
    (971, (972, 979, 980), LK, (), 'Vertical Rolling (L)'),              # blocked
    (990, (991, 996, 997), LK | 0x100, OD_AT, 'Vertical Rolling (OD)'),  # blocked OD: read as Blanka Ball (OD)
    (990, (991, 977, 978), LK | 0x100, OD_AT, 'Vertical Rolling (OD)'),
    (873, (876, 877), HP, (), 'Blanka Ball (H)'),                        # hit or blocked: the bounce read as Vertical Rolling
    (859, (864, 865), LP, (), 'Blanka Ball (L)'), (859, (862, 863), LP, (), 'Blanka Ball (L)'),
    (885, (890, 891), HP | LP, OD_AT, 'Blanka Ball (OD)'),
    (962, (963,), HK, (), 'Backstep Rolling (H)'),                       # its start's id says the strength
    (966, (967,), HK | LK, OD_AT, 'Backstep Rolling (OD)'),
    (1023, (1024, 1025), HK, (), 'Wild Hunt (command grab) (H)')])       # its start plays SPA_ROLLING_LAND
def test_every_part_is_named_after_its_own_roll(tmp_path, start, parts, button, drive, want):
    n = 20 + 12 * (1 + len(parts))
    got = labels(roll(start, *parts, button=button, drive=dict(drive)))
    assert set(got[21:n]) == {want}                                      # the OD's Drive shows on its second frame
    assert uses(run(tmp_path, roll(start, *parts, button=button, drive=dict(drive)))) == {want: 1}


def test_the_ids_that_start_a_roll_keep_the_names_of_the_2026_12_09_fix():
    """'Backstep Rolling' for the upward roll was that day's fix: SPA_BST_ROLLING is the backstep, SPA_ROLLING_8 the vertical one."""
    assert [A.pretty(NAMES[i], 'Blanka').split(' (')[0] for i in (962, 971, 873)] == ['Backstep Rolling', 'Vertical Rolling', 'Blanka Ball']
    for i, n in {**BALL, **BACK, **VERT}.items():
        assert MV.is_part(MV.IDS['Blanka'].get(i, n)) is ('START' not in n), i   # a start is a press, everything after it isn't


def punished(cap, first, stun=8, react=True):
    """The other player blocks the roll from frame `first` for `stun` frames and hits its landing with a 5HP."""
    fr, k = cap['frames'], first + stun + 6
    cap['move_names']['p2'].update({'0170': 'DRD_CM', '0604': 'ATK_5HP'})
    for j in range(first, first + stun): fr[j]['p2'].update(act_st_name='DEF', action_id=170, action_frame=j - first, blockstun=stun - (j - first))
    if not react: return cap
    for j in range(first + stun, k + 10): fr[j]['p2'].update(act_st_name='ATCK', action_id=604, action_frame=j - first - stun)
    for j in range(k, len(fr)): fr[j]['p1'].update(hp=9000, hp_recoverable_cap=9000)
    for j in range(k, k + 20): fr[j]['p1'].update(act_st_name='DAMAGE', action_id=253, action_frame=j - k, hitstun=20 - (j - k))
    cap['hits'] = [dict(attacker='p2', victim='p1', frame=k + 1, round=0, stage_timer=k, attacker_action_id=604, victim_action_id=fr[k - 1]['p1']['action_id'],
                        attacker_action_frame=6, attacker_combo_count=1, attacker_combo_damage=1000, victim_counter=dict(dm=False, fw=False, trg=0),
                        victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=20),
                        victim_hit=dict(ComboAdd=1, DmgKind=0, DmgType=3, DmgValue=1000, HitStun=20), victim_hp=9000, victim_posY=0.0)]
    return cap


def windows(tmp_path, cap):
    p = tmp_path / 'w.json'; p.write_text(json.dumps(cap), encoding='utf-8')
    return [(w['move'], w['result']) for w in A.analyze(str(p), 1, 'P1-Test')['punish_windows']]


def test_the_punished_landing_of_a_blocked_vertical_rolling(tmp_path):
    """The reported case: blocked OD Vertical Rolling, its landing hit by a 5HP, stored as a punished Blanka Ball (OD)."""
    make = lambda: punished(roll(990, 991, 996, 997, 997, button=LK | 0x100, drive=OD_AT), first=42)   # blocked at the end of 991; free in 996
    r = run(tmp_path, make())
    assert [(h['starter'], h['victim_move']) for h in r['hits']] == [('5HP', 'Vertical Rolling (OD)')]
    assert windows(tmp_path, make()) == [('Vertical Rolling (OD)', 'punished')]   # none before: the part's name changed in blockstun


def test_a_blocked_ball_has_its_window_and_a_new_move_still_ends_it(tmp_path):
    ball = lambda **kw: punished(roll(873, 876, 877, **kw), first=30, react=False)
    assert [w[0] for w in windows(tmp_path, ball())] == ['Blanka Ball (H)']
    again = capture('Blanka', NAMES, [(IDLE, 20), (873, 12, HP), (926, 36, HP), (IDLE, 60)])   # Electric Thunder in the blockstun
    assert windows(tmp_path, punished(again, first=30, react=False)) == []


def test_an_od_backstep_rolling_hit_in_its_loop_stays_od(tmp_path):
    """The hit log keeps the game's id, which has no OD: the hit is named from the roll's start (roll_origin)."""
    cap = capture('Blanka', NAMES, [(IDLE, 20), (966, 12, HK | LK), (967, 30), (IDLE, 60)], hits=(40,), drive=OD_AT)
    assert [(h['starter'], h['route']) for h in run(tmp_path, cap)['hits']] == [('Backstep Rolling (OD)', 'Backstep Rolling (OD)')]


def test_a_roll_straight_out_of_the_one_before_is_a_new_use(tmp_path):
    """A start says START, a word that reads as a later part, so a roll pressed on the first free frame of another's landing was no use of
    its own; the next strength was read as the one before it."""
    def of(*rolls):
        script = [(IDLE, 20)]
        for start, parts, button in rolls: script += [(start, 12, button), *[(p, 12) for p in parts]]
        return capture('Blanka', NAMES, script + [(IDLE, 60)])
    ball, light, vert = (873, (876, 877), HP), (859, (864, 865), LP), (971, (972, 977, 978), LK)
    H, L, V = 'Blanka Ball (H)', 'Blanka Ball (L)', 'Vertical Rolling (L)'
    for rolls, want in (((ball,), {H: 1}), ((ball, ball), {H: 2}), ((ball, light), {H: 1, L: 1}), ((light, ball, ball), {L: 1, H: 2}),
                        ((vert, vert), {V: 2}), ((vert, ball), {V: 1, H: 1}), ((ball, vert, vert), {H: 1, V: 2})):
        cap = of(*rolls)
        assert uses(run(tmp_path, of(*rolls))) == want
        _, nm = A.label_capture(cap)
        got = [A.pretty(A.mname(nm, 'p1', cap['frames'][k]['p1']['action_id']), 'Blanka')
               for k in T._presses(cap['frames'], 'p1', 1, len(cap['frames']), nm, A.mname, A._same_move)]
        assert C.Counter(got) == want   # what the oki and pressure strings and the pokes are built from


def test_od_rolls_back_to_back(tmp_path):
    """Two OD rolls in a row are two; an OD whose second button came a frame late starts in the plain version's id and is one OD roll."""
    od = lambda *more, drive: capture('Blanka', NAMES, [(IDLE, 20), (885, 12, HP | LP), (890, 12), (891, 12), *more, (IDLE, 60)], drive={21: 40000, **drive})
    assert uses(run(tmp_path, od((885, 12, HP | LP), (890, 12), (891, 12), drive={57: 20000}))) == {'Blanka Ball (OD)': 2}
    assert uses(run(tmp_path, od((873, 2, HP), (885, 12, LP), (890, 12), (891, 12), drive={59: 20000}))) == {'Blanka Ball (OD)': 2}
    late = od((IDLE, 14), (873, 12, HP), (876, 12), (877, 12), (873, 2, HP), (885, 12, LP), (890, 12), (891, 12), drive={109: 20000})
    assert uses(run(tmp_path, late)) == {'Blanka Ball (H)': 1, 'Blanka Ball (OD)': 2}


def test_a_combo_with_the_same_roll_twice_names_both(tmp_path):
    cap = capture('Blanka', NAMES, [(IDLE, 20), (971, 12, LK), (972, 12), (977, 6), (978, 6), (971, 12, LK), (972, 12), (977, 12), (IDLE, 60)], hits=(30, 42, 48, 62))
    assert [h['route'] for h in run(tmp_path, cap)['hits']] == ['Vertical Rolling (L) > Vertical Rolling (L)']


def test_the_roll_after_sa2_is_its_own_move_in_the_frame_table():
    """With the ball's bounce named a Blanka Ball, the follow-up roll after SA2 (SPA_ROLLING_F_Loop_WTM, pressed with a new button) counted
    as one more part of it: the blocked ball's advantage was read after the whole string (+7 for the M version, -23 in fact)."""
    names = {**NAMES, 867: 'SPA_ROLLING_START', 881: 'SPA_ROLLING_B_Loop', 1082: 'SPA_ROLLING_F_Loop_WTM', 1102: 'SPA_ROLLING_F_Loop_WTM'}
    cap = capture('Blanka', names, [(IDLE, 20), (867, 12, 0x20), (881, 12), (1082, 12, 0x20), (1102, 12), (IDLE, 60)])
    for f in cap['frames']: f['p1'].update(margin_frame=30, end_frame=30)   # no part lets go before the next one starts
    got = MF.facts_from_capture(None, (cap, *A.label_capture(cap)))['p1']['moves']
    assert set(got[867]['obs']['chain']) == {'881|1'} and set(got[1082]['obs']['chain']) == {'1102|1'}


# T-275 --------------------------------------------------------------------------------------------------------------------------

def test_a_player_held_by_a_super_did_not_use_the_animation_they_are_held_in(tmp_path):
    """A grabbed player runs the thrower's animation ids, which their own move list calls something else (Akuma held by a super: his
    CAD2_SYUNGOKUSATU_HIT). Neither the hit, nor the usage, nor the whiffs may name that move."""
    cap = capture('Ryu', {1200: 'SAA_HADOUKEN'}, [(IDLE, 40), (1200, 60, 0, 'SUPER'), (IDLE, 40)], hits=(90,))
    cap['info']['p2_char'] = 'Akuma'; cap['move_names']['p2'].update({'1233': 'CAD2_SYUNGOKUSATU_HIT', '0009': 'BAS_FORWARD_START'})
    for j, f in enumerate(cap['frames']):
        if 30 <= j < 50: f['p2'].update(act_st_name='WALK', action_id=9, action_frame=j - 30)
        if 50 <= j < 90: f['p2'].update(act_st_name='HOLD', action_id=1233, action_frame=j - 50)
    p = tmp_path / 'c.json'; p.write_text(json.dumps(cap), encoding='utf-8'); r = A.analyze(str(p), 1, 'P1-Test')
    assert [h['victim_move'] for h in r['rows']] == ['walking forward']
    assert dict(r['usage']['P2-Test']) == {} and not any('Goku' in str(w) for w in r['whiffs'])


def test_sagats_5mk_target_combo_ends_in_hk():
    assert labels(capture('Sagat', {611: 'ATK_5MK', 615: 'ATK_5MK_MK'}, [(IDLE, 20), (611, 12, 0x100), (615, 20, HK), (IDLE, 20)]))[40] == 'Middle Step Kick (5MK~HK)'
    assert not any('5MK~MK' in lab for _, lab in A.CHAR_NORMALS['Sagat'])


# T-276 --------------------------------------------------------------------------------------------------------------------------

def _seed(tmp_path, con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Té~st'), (2, '900000002', 'P2-Test')")
    for i, (k, d, n) in enumerate((('S1', '2026-12-01', 2), ('S2', '2026-12-02', 1), ('S3', '2026-12-03', 3))):
        con.execute("INSERT INTO sets (set_key, played_date, ranked, focus_player_id, opp_player_id, focus_char, opp_char) VALUES (?,?,1,1,2,'Ryu','Ken')", (k, d))
        con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,1,?,?)', [(k, 'rounds', 4), (k, 'made', n), (k, 'tried', 4)])
    con.commit()
    p = tmp_path / 'focus.json'
    p.write_text(json.dumps(dict(player='900000001', char='Ryu', items=[
        dict(key='conv', col='Conv', label='made of tried', kind='ratio', num='made', den='tried', better='higher', target=60)])), encoding='utf-8')
    return str(p)


def test_focus_json_is_data(tiny_db, tmp_path):
    """`focus --json` printed the text table: only --set read the flag."""
    con, db = tiny_db; f = _seed(tmp_path, con)
    def cli(*a):
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'cli.py'), 'focus', '--file', f, *a], capture_output=True, text=True, encoding='utf-8',
                           env=dict(os.environ, SHOTOKAN_DB=db, PYTHONUTF8='1'))
        assert r.returncode == 0, r.stderr
        return r.stdout
    d = json.loads(cli('--last', '2', '--json'))
    assert (d['player'], d['char'], [s['set_key'] for s in d['sets']]) == ('P1-Té~st', 'Ryu', ['S2', 'S3'])
    assert d['items'][0] | dict(target_note=None) == dict(key='conv', col='Conv', label='made of tried', target=60, better='higher', show='pct', target_text='>=60%', target_note=None)
    assert d['sets'][1]['values']['conv'] == dict(num=3, den=4, value=75, text='3/4 75%')
    assert (d['these']['sets'], d['these']['rounds'], d['these']['values']['conv']['text']) == (2, 8, '4/8 50%')   # pooled, not averaged
    assert (d['earlier']['sets'], d['earlier']['values']['conv']['num']) == (1, 2)
    assert json.loads(cli('--since', '2030-01-01', '--json'))['sets'] == []
    p = json.loads(cli('--peers', '--json'))
    assert p['player_values']['conv']['text'] == '6/12 50%' and p['items'][0]['key'] == 'conv'
    assert cli('--last', '2').startswith('Focus tracker: P1-Té~st on Ryu, 2 sets')   # the text stays without the flag


def test_the_focus_table_is_the_data_as_text(tiny_db, tmp_path):
    con, _ = tiny_db; f = _seed(tmp_path, con)
    lines = [' '.join(x.split()) for x in FO.table(con, last=2, path=f).splitlines()]
    assert '2026-12-03 P2-Test ranked 4 3/4 75%' in lines and 'These sets 2 sets 8 4/8 50%' in lines
    assert 'All earlier 1 sets 2/4 50%' in lines and 'Target >=60%' in lines
    assert FO.table(con, since='2030-01-01', path=f) == 'focus: no sets for player 1 on Ryu'
