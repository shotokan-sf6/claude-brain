"""Rekka chains (T-110, shog 2026-12-17, K1-K10; T-125 K1-K3): stages, branch, per-stage result and advantage, the
defender's real choice, what came of it, the counters and the table. Synthetic captures only (ADR 0006).

A made-up Jamie (p1) vs Ryu (p2) round, HP 10000 each, eight chains (F = the defender's first free frame):

  chain 1 @  10  900 L hit 1 > 901 punch 2 > 902 punch 3, each blocked with a gap; the defender waits; Jamie free at
                 70, the defender at 68 -> stage 3 measured -2
  chain 2 @ 100  904 M hit 1 blocked (F 118); the defender presses 5LP at 120 and 921 (kick 2) hits it at 128 for 900 ->
                 stage 1 'pressed' (not 'hit by next stage', T-125), out 'next stage hit'; stage 2 hit (+4)
  chain 3 @ 200  900 hit 1 blocked (F 218); the defender walks forward; 901 started at 214 (4 before F) hits at 222 for 1000
  chain 4 @ 300  904 hit 1 blocked (F 318), Jamie stops; the defender walks back; nothing happens
  chain 5 @ 400  908 H hit 1 blocked (F 418), Jamie stops; 5LP at 420 hits Jamie at 425 for 800 -> press won
  chain 6 @ 500  900 hit 1 blocked (F 518), Jamie stops; 5LP at 518 is blocked by Jamie at 524; the defender hits Jamie at
                 560 (42 frames after F: later neutral, a win only in the old 90-frame window)
  chain 7 @ 600  912 OD hit 1 blocked, 913 punch 2 blocked at 620 before the defender was free -> stage 1 'no gap',
                 out 'next stage blocked'; stage 2 the last, the defender waits
  chain 8 @ 700  900 hit 1 blocked (F 718); 5LP at 718 hits Jamie at 722 before 901 (started 716) makes contact ->
                 'pressed', won, out 'beat next stage' (500)
"""
import collections as C
import copy

import shared_core_analyze as A
from shotokan import rekka as RK
from shotokan.review import ingest as I

N = 800
NAMES = {'p1': {'0001': 'BAS_STD_Loop', '0400': 'BAS_DMG_STD', '0900': 'SPA2_P', '0901': 'SPA2_P_P', '0902': 'SPA2_P_P_P',
                '0904': 'SPA2_P', '0908': 'SPA2_P', '0912': 'SPA2_P', '0913': 'SPA2_P_P', '0921': 'SPA2_P_K',
                '0934': 'SPA2_EX_P'},   # as in the real move list: an _EX name marks SPA2 as a special that comes in versions
         'p2': {'0001': 'BAS_STD_Loop', '0002': 'BAS_FORWARD_WALK', '0003': 'BAS_BACKWARD_WALK', '0100': 'ATK_5LP', '0400': 'BAS_DMG_STD'}}
LP, MP, HP = 0x10, 0x20, 0x40


def _capture():
    fr = [dict(fight_st=4, i=k, round=0, round_timer=99 - k // 60,
               p1=dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=-0.8, hp=10000),
               p2=dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=0.8, hp=10000))
          for k in range(N)]
    hits = []

    def p(side, a, b, **kw):
        for k in range(a, b): fr[k][side].update(kw)

    def blocked(contact, n=12, side='p2'):   # blockstun n .. 1 from the contact frame, free after
        for j in range(n): fr[contact + j][side].update(act_st_name='DEF', blockstun=n - j)

    def hit(att, frame, dmg, stun=18, aid=0):   # a hit row, the victim in DAMAGE with hitstun, HP down from the hit on
        vic = 'p2' if att == 'p1' else 'p1'
        hits.append(dict(attacker=att, victim=vic, frame=frame, round=0, attacker_action_id=aid, attacker_combo_count=1, attacker_combo_damage=dmg))
        for k in range(frame, frame + stun): fr[k][vic].update(act_st_name='DAMAGE', action_id=400, hitstun=frame + stun - k)
        for k in range(frame, N): fr[k][vic]['hp'] -= dmg

    def start(frame, bit): fr[frame]['p1']['input'] = bit

    # chain 1: three blocked stages, the defender waits
    p('p1', 10, 30, act_st_name='SPECIAL', action_id=900); start(10, LP)
    p('p1', 30, 50, act_st_name='SPECIAL', action_id=901)
    p('p1', 50, 70, act_st_name='SPECIAL', action_id=902)
    for c in (16, 36, 56): blocked(c)
    # chain 2: a press beaten by kick 2
    p('p1', 100, 122, act_st_name='SPECIAL', action_id=904); start(100, MP)
    p('p1', 122, 142, act_st_name='SPECIAL', action_id=921)
    blocked(106)
    p('p2', 120, 128, act_st_name='ATCK', action_id=100)
    hit('p1', 128, 900, stun=18, aid=921)
    # chain 3: a forward walk into punch 2
    p('p1', 200, 214, act_st_name='SPECIAL', action_id=900); start(200, LP)
    p('p1', 214, 236, act_st_name='SPECIAL', action_id=901)
    blocked(206)
    p('p2', 218, 222, action_id=2)
    hit('p1', 222, 1000, aid=901)
    # chain 4: Jamie stops, the defender walks back
    p('p1', 300, 330, act_st_name='SPECIAL', action_id=904); start(300, MP)
    blocked(306)
    p('p2', 318, 340, action_id=3)
    # chain 5: Jamie stops, the press hits first
    p('p1', 400, 424, act_st_name='SPECIAL', action_id=908); start(400, HP)
    blocked(406)
    p('p2', 420, 428, act_st_name='ATCK', action_id=100)
    hit('p2', 425, 800, stun=16, aid=100)
    # chain 6: Jamie stops, the press is blocked; a hit 42 frames after F
    p('p1', 500, 520, act_st_name='SPECIAL', action_id=900); start(500, LP)
    blocked(506)
    p('p2', 518, 526, act_st_name='ATCK', action_id=100)
    blocked(524, 10, side='p1')
    p('p2', 556, 562, act_st_name='ATCK', action_id=100)
    hit('p2', 560, 300, stun=10, aid=100)
    # chain 7: OD, punch 2 blocked before the defender is free (no gap); then the defender waits
    p('p1', 600, 615, act_st_name='SPECIAL', action_id=912); start(600, LP | MP)
    p('p1', 615, 640, act_st_name='SPECIAL', action_id=913)
    blocked(606, 14); blocked(620)
    # chain 8: the press beats punch 2
    p('p1', 700, 716, act_st_name='SPECIAL', action_id=900); start(700, LP)
    p('p1', 716, 722, act_st_name='SPECIAL', action_id=901)
    blocked(706)
    p('p2', 718, 726, act_st_name='ATCK', action_id=100)
    hit('p2', 722, 500, aid=100)
    return dict(info=dict(p1_char='Jamie', p2_char='Ryu', replay_id='TESTRK01'), frames=fr, hits=hits, move_names=copy.deepcopy(NAMES))


def _facts(d=None):
    d = d or _capture()
    char, mn = A.label_capture(d)
    return RK.facts_from_capture(None, (d, char, mn))


def _rows():
    return RK.build_rows('K1', 'TESTRK01', {'p1': 1, 'p2': 2}, {'p1': 'Jamie', 'p2': 'Ryu'}, _facts())


def test_definition_jamie():
    st = RK.REKKAS['Jamie']['stages']
    assert st[900] == (1, None, 'L') and st[912] == (1, None, 'OD') and st[941] == (1, None, 'OD')
    assert st[905] == (2, 'punch', 'M') and st[914] == (3, 'punch', 'OD')
    assert st[925] == (2, 'kick', 'H') and st[926] == st[927] == (3, 'kick', 'H')
    assert st[938] == (2, 'punch', None) and st[943] == (3, 'punch', 'OD')
    assert RK.REKKAS['Jamie']['branched'] and RK.REKKAS['Jamie']['enhanced'] == 'name' and RK.REKKAS['Jamie']['kind'] == 'rekka'
    assert not RK.is_rekka_char('Ryu')


def test_chain_one_punch_branch_blocked_with_gaps():
    c1 = _facts()[0]
    assert (c1['side'], c1['frame'], c1['round']) == ('p1', 10, 1)
    assert (c1['kind'], c1['move'], c1['strength'], c1['enhanced'], c1['branch'], c1['last_stage'], c1['last_blocked']) == \
           ('rekka', 'Freeflow Strikes (L)', 'L', 0, 'punch', 3, 3)
    assert [c1[f's{n}_result'] for n in (1, 2, 3)] == ['blocked'] * 3
    assert [c1[f's{n}_def'] for n in (1, 2, 3)] == ['waited'] * 3
    assert [c1[f's{n}_out'] for n in (1, 2, 3)] == ['next stage blocked', 'next stage blocked', 'nothing']
    assert (c1['s1_adv'], c1['s2_adv'], c1['s3_adv']) == (None, None, -2)   # only the last stage: defender free 68, Jamie 70
    assert c1['distance'] == 1.6


def test_press_kept_when_the_next_stage_hits():
    # T-125: before, s1_def was overwritten with 'hit by next stage'; the press is the choice, the hit its outcome
    c2 = _facts()[1]
    assert (c2['move'], c2['strength'], c2['branch'], c2['last_stage']) == ('Freeflow Strikes (M)', 'M', 'kick', 2)
    assert (c2['s1_result'], c2['s1_def'], c2['s1_def_move'], c2['s1_def_wait'], c2['s1_def_won']) == ('blocked', 'pressed', '5LP', 2, 0)
    assert (c2['s1_out'], c2['s1_out_dmg'], c2['s1_next_lead']) == ('next stage hit', 900, 118 - 122)
    assert (c2['s2_result'], c2['s2_adv'], c2['s2_def']) == ('hit', 4, None)
    assert c2.get('s3_result') is None
    assert all(c.get(f's{n}_def') != 'hit by next stage' for c in _facts() for n in (1, 2, 3))


def test_walked_forward_into_the_next_stage():
    c3 = _facts()[2]
    assert (c3['s1_def'], c3['s1_def_wait'], c3['s1_def_move']) == ('walked forward', None, None)
    assert (c3['s1_out'], c3['s1_out_dmg'], c3['s1_next_lead'], c3['last_stage']) == ('next stage hit', 1000, 4, 2)


def test_walked_back_when_the_rekka_stopped():
    c4 = _facts()[3]
    assert (c4['last_stage'], c4['branch'], c4['s1_def'], c4['s1_out'], c4['s1_out_dmg'], c4['s1_next_lead']) == \
           (1, 'none', 'walked back', 'nothing', None, None)


def test_press_hits_first_when_the_rekka_stopped():
    c5 = _facts()[4]
    assert (c5['strength'], c5['last_stage'], c5['s1_adv']) == ('H', 1, -6)
    assert (c5['s1_def'], c5['s1_def_move'], c5['s1_def_wait'], c5['s1_def_won']) == ('pressed', '5LP', 2, 1)
    assert (c5['s1_out'], c5['s1_out_dmg']) == ('defender hit first', 800)


def test_press_won_window_is_30_frames():
    # the defender's hit 42 frames after F was a win in the old 90-frame window; the press itself was blocked
    c6 = _facts()[5]
    assert RK.WON_WINDOW == 30
    assert (c6['s1_def'], c6['s1_def_wait'], c6['s1_def_won'], c6['s1_out'], c6['s1_out_dmg']) == ('pressed', 0, 0, 'attacker blocked', None)


def test_no_gap_and_beat_next_stage():
    c7, c8 = _facts()[6:8]
    assert (c7['strength'], c7['s1_def'], c7['s1_out'], c7['s1_def_wait'], c7['s1_next_lead']) == ('OD', 'no gap', 'next stage blocked', None, None)
    assert (c7['s2_result'], c7['s2_def'], c7['s2_out']) == ('blocked', 'waited', 'nothing')
    assert (c8['s1_def'], c8['s1_def_won'], c8['s1_next_lead'], c8['s2_result']) == ('pressed', 1, 2, 'interrupted')
    assert (c8['s1_out'], c8['s1_out_dmg']) == ('beat next stage', 500)


def test_counters_every_press_and_the_split():
    m = RK.counters(_rows())
    att, dfn = m[('TESTRK01', 1)], m[('TESTRK01', 2)]
    assert (att['rk_n'], att['rk_stop1'], att['rk_stop2'], att['rk_stop3']) == (8, 3, 4, 1)
    s1 = {k[len('rkd_s1_'):]: v for k, v in dfn.items() if k.startswith('rkd_s1_')}
    assert s1 == dict(n=7, cont=4, stop=3, press=4, press_cont=2, press_stop=2, press_won=2, wait=3, walkf=1, walkb=1,
                      stop_wait=1, hit=2)
    assert (dfn['rkd_s2_n'], dfn['rkd_s2_cont'], dfn['rkd_s2_stop'], dfn['rkd_s2_wait'], dfn['rkd_s2_stop_wait']) == (2, 1, 1, 2, 1)
    assert (dfn['rkd_s3_n'], dfn['rkd_s3_stop'], dfn['rkd_s3_wait']) == (1, 1, 1)
    assert 'rkd_s3_cont' not in dfn and 'rkd_s3_hit' not in dfn
    assert dfn['rk_n'] == 0 and att['rkd_s1_n'] == 0
    assert not any(k.startswith(('rkl_', 'rkld_')) for k in list(att) + list(dfn))   # Jamie's chains: only the rekka family


def test_write_table_and_metrics(tiny_db):
    from shotokan import metrics as M
    con, _ = tiny_db
    con.execute("INSERT INTO sets (set_key) VALUES ('K1')")
    RK._write(con, 'K1', _rows(), {('TESTRK01', 1): 'Jamie', ('TESTRK01', 2): 'Ryu'})
    assert con.execute('SELECT COUNT(*), SUM(s1_result = "blocked"), SUM(s1_out = "next stage hit"), MAX(s1_out_dmg) '
                       'FROM rekka_chains WHERE set_key = "K1"').fetchone() == (8, 8, 2, 1000)
    st = {(p, k): v for p, k, v in con.execute("SELECT player_id, metric, value FROM set_stats WHERE set_key = 'K1'")}
    tot1 = M.pooled([{k: v for (p, k), v in st.items() if p == 1}]); tot2 = M.pooled([{k: v for (p, k), v in st.items() if p == 2}])
    assert M.compute('rekka_stop_s3_pct', tot1) == 12.5
    assert M.compute('rekka_def_s1_press_pct', tot2) == 100 * 4 / 7
    assert M.compute('rekka_def_s1_press_cont_pct', tot2) == 50.0 and M.compute('rekka_def_s1_press_stop_pct', tot2) == 100 * 2 / 3
    assert M.compute('rekka_def_s1_press_won_pct', tot2) == 50.0 and M.compute('rekka_def_s1_hit_pct', tot2) == 100 * 2 / 7
    assert M.compute('rekka_def_s1_walkf_pct', tot2) == 100 / 7 and M.compute('rekka_def_s1_stop_wait_pct', tot2) == 100 / 3
    t = RK.table(con, 'Jamie')
    assert 'after a blocked stage 1: 8 (no gap 1)' in t
    assert 'attacker continued (5):' in t and 'attacker stopped (3):' in t
    assert 'pressed            2  next stage hit 1 (900), beat next stage 1 (500)' in t
    assert 'walked forward     1  next stage hit 1 (1000)' in t
    assert 'pressed            2  defender hit first 1 (800), attacker blocked 1' in t
    assert 'pressed when continued 50% (2/4)' in t
    RK._write(con, 'K1', [], {})   # a set without a rekka character: rows and counters gone
    assert con.execute("SELECT COUNT(*) FROM rekka_chains WHERE set_key = 'K1'").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM set_stats WHERE set_key = 'K1' AND metric LIKE 'rk%'").fetchone()[0] == 0


def test_ingest_step_and_registry():
    names = [s[0] for s in I.STEPS]
    assert 'rekka' in names and names.index('rekka') < names.index('commit')   # inside the set's transaction, own savepoint (T-85)
    from shotokan import metrics as M
    stored = {k for m in M.ALL for k in m.stored()}
    assert set(RK.KEYS) <= stored
    labels = ' '.join(m.label + ' ' + m.meaning for m in M.ALL if any(k in RK.KEYS for k in m.stored()) and m.key.startswith('rekka_def'))
    assert 'Jamie' not in labels   # defender metrics read the same for every rekka character


# ---------------------------------------------------------------- Yasmine (T-125 K2 / K3)

YNAMES = {'p1': {'0001': 'BAS_STD_Loop', '0928': 'ATK_SPA_236P_01_L', '0929': 'ATK_SPA_236P_02', '0930': 'ATK_SPA_236P_03_L',
                 '0940': 'ATK_SPA_236P_01_L', '0941': 'ATK_SPA_236P_02', '0942': 'SPA_236P_HIT_02_OD',
                 '0964': 'ATK_SPA_236P_01_L', '0965': 'ATK_SPA_236P_02', '0966': 'ATK_SPA_236P_03_L'},
          'p2': {'0001': 'BAS_STD_Loop', '0400': 'BAS_DMG_STD'}}


def _yasmine():
    """Yasmine (p1) vs Ryu: chain A @10 L Daloy ng Tubig > Alon > Alon 2, each blocked with a gap, the defender waits;
    chain B @100 the SA2 id set's Daloy ng Tubig, whiffed; chain C @200 OD Daloy ng Tubig > OD Alon into its hit animation
    (still stage 2), hit at 240."""
    n = 300
    fr = [dict(fight_st=4, i=k, round=0, round_timer=99,
               p1=dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=-0.8, hp=10000),
               p2=dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=0.8, hp=10000))
          for k in range(n)]

    def p(side, a, b, **kw):
        for k in range(a, b): fr[k][side].update(kw)

    def blocked(contact, m=12):
        for j in range(m): fr[contact + j]['p2'].update(act_st_name='DEF', blockstun=m - j)

    p('p1', 10, 26, act_st_name='SPECIAL', action_id=928); fr[10]['p1']['input'] = LP
    p('p1', 26, 46, act_st_name='SPECIAL', action_id=929); fr[24]['p1']['input'] = LP | 0x8
    p('p1', 46, 70, act_st_name='SPECIAL', action_id=930); fr[44]['p1']['input'] = LP | 0x8
    for c in (16, 36, 56): blocked(c)
    p('p1', 100, 120, act_st_name='SPECIAL', action_id=964); fr[100]['p1']['input'] = LP
    p('p1', 200, 220, act_st_name='SPECIAL', action_id=940); fr[200]['p1']['input'] = LP | MP
    p('p1', 201, n, drive=40000)   # the OD drain (2 bars)
    p('p1', 220, 236, act_st_name='SPECIAL', action_id=941)
    p('p1', 236, 260, act_st_name='SPECIAL', action_id=942)
    for k in range(240, 258): fr[k]['p2'].update(act_st_name='DAMAGE', action_id=400, hitstun=258 - k)
    for k in range(240, n): fr[k]['p2']['hp'] -= 1200
    hits = [dict(attacker='p1', victim='p2', frame=240, round=0, attacker_action_id=942, attacker_combo_count=1, attacker_combo_damage=1200)]
    return dict(info=dict(p1_char='Yasmine', p2_char='Ryu', replay_id='TESTRK02'), frames=fr, hits=hits, move_names=copy.deepcopy(YNAMES))   # label_capture renames in place


def test_definition_yasmine():
    R = RK.REKKAS['Yasmine']
    st = R['stages']
    assert RK.is_rekka_char('Yasmine') and R['move'] == 'Daloy ng Tubig' and not R['branched'] and R['kind'] == 'rekka-like'
    assert st[928] == (1, None, 'L') and st[929] == (2, None, 'L') and st[930] == (3, None, 'L')
    assert st[954] == (1, None, 'H') and st[956] == st[957] == (3, None, 'H')
    assert st[940] == (1, None, 'OD') and st[942] == st[943] == (2, None, 'OD')   # OD Alon's hit animation: stage 2, no Alon 2
    assert not any(v[0] == 3 and v[2] == 'OD' for v in st.values())
    assert 964 in R['enhanced'] and 974 in R['enhanced'] and 928 not in R['enhanced'] and 946 not in R['enhanced']


def test_yasmine_chain():
    a, b, c = _facts(_yasmine())
    assert (a['kind'], a['move'], a['strength'], a['enhanced'], a['branch'], a['last_stage'], a['last_blocked']) == \
           ('rekka-like', 'Daloy ng Tubig (L)', 'L', 0, None, 3, 3)
    assert [a[f's{n}_result'] for n in (1, 2, 3)] == ['blocked'] * 3
    assert [a[f's{n}_def'] for n in (1, 2, 3)] == ['waited'] * 3
    assert [a[f's{n}_out'] for n in (1, 2, 3)] == ['next stage blocked', 'next stage blocked', 'nothing']
    assert (b['enhanced'], b['last_stage'], b['s1_result'], b['branch']) == (1, 1, 'whiffed', None)
    assert (c['strength'], c['last_stage'], c['s2_result'], c.get('s3_result')) == ('OD', 2, 'hit', None)


def test_yasmine_stage_labels():
    # K2: the second follow-up has its own label (it read 'Alon' like the first, which merged stages 2 and 3)
    d = _yasmine()
    chars, mn = A.label_capture(d)
    fr = d['frames']
    lab = lambda k: A.pretty(mn['p1']['%04d' % fr[k]['p1']['action_id']], chars['p1'])
    assert (lab(10), lab(30), lab(50)) == ('Daloy ng Tubig (L)', 'Alon (L)', 'Alon 2 (L)')
    assert C.Counter(r['char'] for r in RK.build_rows('K2', 'TESTRK02', {'p1': 1, 'p2': 2}, {'p1': 'Yasmine', 'p2': 'Ryu'}, _facts(d)))['Yasmine'] == 3


def test_rekka_like_never_pools_with_rekka(tiny_db):
    # shog 2026-12-17 (T-125): only Jamie's is a true rekka; Yasmine's rekka-like chains get their own counters and metrics
    from shotokan import metrics as M
    con, _ = tiny_db
    con.execute("INSERT INTO sets (set_key) VALUES ('K3')")
    jam = RK.build_rows('K3', 'TESTRK01', {'p1': 1, 'p2': 2}, {'p1': 'Jamie', 'p2': 'Ryu'}, _facts())
    yas = RK.build_rows('K3', 'TESTRK02', {'p1': 3, 'p2': 2}, {'p1': 'Yasmine', 'p2': 'Ryu'}, _facts(_yasmine()))
    RK._write(con, 'K3', jam + yas, {('TESTRK01', 1): 'Jamie', ('TESTRK01', 2): 'Ryu', ('TESTRK02', 3): 'Yasmine', ('TESTRK02', 2): 'Ryu'})
    assert dict(con.execute("SELECT kind, COUNT(*) FROM rekka_chains WHERE set_key = 'K3' GROUP BY kind")) == {'rekka': 8, 'rekka-like': 3}
    g = {(r, p, k): v for r, p, k, v in con.execute("SELECT replay_id, player_id, metric, value FROM game_stats WHERE set_key = 'K3'")}
    assert ('TESTRK01', 2, 'rkld_s1_n') not in g and ('TESTRK02', 2, 'rkd_s1_n') not in g   # each game: its own kind's family
    st = {k: v for p, k, v in con.execute("SELECT player_id, metric, value FROM set_stats WHERE set_key = 'K3'") if p == 2}
    tot = M.pooled([st])
    assert (st['rkd_s1_n'], st['rkld_s1_n'], st['rkld_s2_n'], st['rkld_s3_n']) == (7, 1, 1, 1)
    assert M.compute('rekka_def_s1_press_pct', tot) == 100 * 4 / 7          # Jamie's alone
    assert M.compute('rekkalike_def_s1_wait_pct', tot) == 100.0             # Yasmine's alone
    t = RK.table(con)
    assert '8 rekka chains (Jamie)' in t and '3 rekka-like chains (Yasmine)' in t
    assert RK.table(con, kind='rekka-like').startswith('3 rekka-like chains')
