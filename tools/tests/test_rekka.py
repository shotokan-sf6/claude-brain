"""Rekka chains (T-110, shog 2026-12-17, K1-K10): stages, branch, per-stage result and advantage, the defender's choice, the
counters and the table. Synthetic capture only (ADR 0006): a made-up Jamie (p1) vs Ryu (p2) round with two chains:

  chain 1 @ frame  10  900 L hit 1 > 901 punch 2 > 902 punch 3, each blocked with a gap; the defender waits; Jamie free at
                       70, the defender at 68 -> stage 3 measured -2
  chain 2 @ frame 100  904 M hit 1 blocked; the defender presses 5LP in the gap and 921 (kick 2) hits it -> stage 1
                       'hit by next stage', stage 2 hit (+4: the defender free at 146, Jamie at 142)
"""
import shared_core_analyze as A
from shotokan import rekka as RK
from shotokan.review import ingest as I

N = 160
NAMES = {'p1': {'0001': 'BAS_STD_Loop', '0900': 'SPA2_P', '0901': 'SPA2_P_P', '0902': 'SPA2_P_P_P', '0904': 'SPA2_P', '0921': 'SPA2_P_K',
                '0934': 'SPA2_EX_P'},   # as in the real move list: an _EX name marks SPA2 as a special that comes in versions
         'p2': {'0001': 'BAS_STD_Loop', '0100': 'ATK_5LP', '0400': 'BAS_DMG_STD'}}


def _capture():
    fr = [dict(fight_st=4, i=k, round=0, round_timer=99 - k // 60,
               p1=dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=-0.8),
               p2=dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=0.8))
          for k in range(N)]

    def p(side, a, b, **kw):
        for k in range(a, b): fr[k][side].update(kw)

    def blocked(contact, n=12):   # the defender in blockstun n .. 1 from the contact frame, free after
        for j in range(n): fr[contact + j]['p2'].update(act_st_name='DEF', blockstun=n - j)

    # chain 1
    p('p1', 10, 30, act_st_name='SPECIAL', action_id=900); fr[10]['p1']['input'] = 0x10   # LP
    p('p1', 30, 50, act_st_name='SPECIAL', action_id=901)
    p('p1', 50, 70, act_st_name='SPECIAL', action_id=902)
    for c in (16, 36, 56): blocked(c)
    # chain 2
    p('p1', 100, 122, act_st_name='SPECIAL', action_id=904); fr[100]['p1']['input'] = 0x20   # MP
    p('p1', 122, 142, act_st_name='SPECIAL', action_id=921)
    blocked(106)
    p('p2', 120, 128, act_st_name='ATCK', action_id=100)
    for k in range(128, 146): fr[k]['p2'].update(act_st_name='DAMAGE', action_id=400, hitstun=146 - k)
    hits = [dict(attacker='p1', victim='p2', frame=128, round=0, attacker_action_id=921, attacker_combo_count=1, attacker_combo_damage=900)]
    return dict(info=dict(p1_char='Jamie', p2_char='Ryu', replay_id='TESTRK01'), frames=fr, hits=hits, move_names=NAMES)


def _facts():
    d = _capture()
    char, mn = A.label_capture(d)
    return RK.facts_from_capture(None, (d, char, mn))


def test_definition_jamie():
    st = RK.REKKAS['Jamie']['stages']
    assert st[900] == (1, None, 'L') and st[912] == (1, None, 'OD') and st[941] == (1, None, 'OD')
    assert st[905] == (2, 'punch', 'M') and st[914] == (3, 'punch', 'OD')
    assert st[925] == (2, 'kick', 'H') and st[926] == st[927] == (3, 'kick', 'H')
    assert st[938] == (2, 'punch', None) and st[943] == (3, 'punch', 'OD')
    assert not RK.is_rekka_char('Ryu')


def test_chain_one_punch_branch_blocked_with_gaps():
    c1 = _facts()[0]
    assert (c1['side'], c1['frame'], c1['round']) == ('p1', 10, 1)
    assert (c1['move'], c1['strength'], c1['enhanced'], c1['branch'], c1['last_stage'], c1['last_blocked']) == \
           ('Freeflow Strikes (L)', 'L', 0, 'punch', 3, 3)
    assert [c1[f's{n}_result'] for n in (1, 2, 3)] == ['blocked'] * 3
    assert [c1[f's{n}_def'] for n in (1, 2, 3)] == ['waited'] * 3
    assert (c1['s1_adv'], c1['s2_adv'], c1['s3_adv']) == (None, None, -2)   # only the last stage: defender free 68, Jamie 70
    assert c1['distance'] == 1.6


def test_chain_two_press_beaten_by_kick_two():
    c2 = _facts()[1]
    assert (c2['move'], c2['strength'], c2['branch'], c2['last_stage']) == ('Freeflow Strikes (M)', 'M', 'kick', 2)
    assert (c2['s1_result'], c2['s1_def'], c2['s1_def_move'], c2['s1_def_won']) == ('blocked', 'hit by next stage', '5LP', 0)
    assert (c2['s2_result'], c2['s2_adv'], c2['s2_def']) == ('hit', 4, None)
    assert c2.get('s3_result') is None


def test_counters():
    rows = RK.build_rows('K1', 'TESTRK01', {'p1': 1, 'p2': 2}, {'p1': 'Jamie', 'p2': 'Ryu'}, _facts())
    m = RK.counters(rows)
    att, dfn = m[('TESTRK01', 1)], m[('TESTRK01', 2)]
    assert (att['rk_n'], att['rk_stop1'], att['rk_stop2'], att['rk_stop3']) == (2, 0, 1, 1)
    assert (dfn['rkd_s1_n'], dfn['rkd_s1_press'], dfn['rkd_s1_wait'], dfn['rkd_s1_hit']) == (2, 0, 1, 1)
    assert (dfn['rkd_s2_n'], dfn['rkd_s2_wait'], dfn['rkd_s3_n'], dfn['rkd_s3_wait']) == (1, 1, 1, 1)
    assert dfn['rk_n'] == 0 and att['rkd_s1_n'] == 0


def test_write_table_and_metrics(tiny_db):
    from shotokan import metrics as M
    con, _ = tiny_db
    con.execute("INSERT INTO sets (set_key) VALUES ('K1')")
    rows = RK.build_rows('K1', 'TESTRK01', {'p1': 1, 'p2': 2}, {'p1': 'Jamie', 'p2': 'Ryu'}, _facts())
    RK._write(con, 'K1', rows, {('TESTRK01', 1): 'Jamie', ('TESTRK01', 2): 'Ryu'})
    assert con.execute('SELECT COUNT(*), SUM(s1_result = "blocked") FROM rekka_chains WHERE set_key = "K1"').fetchone() == (2, 2)
    st = {(p, k): v for p, k, v in con.execute("SELECT player_id, metric, value FROM set_stats WHERE set_key = 'K1'")}
    tot1 = M.pooled([{k: v for (p, k), v in st.items() if p == 1}]); tot2 = M.pooled([{k: v for (p, k), v in st.items() if p == 2}])
    assert M.compute('rekka_stop_s3_pct', tot1) == 50.0
    assert M.compute('rekka_def_s1_hit_pct', tot2) == 50.0 and M.compute('rekka_def_s1_wait_pct', tot2) == 50.0
    RK._write(con, 'K1', [], {})   # a set without a rekka character: rows and counters gone
    assert con.execute("SELECT COUNT(*) FROM rekka_chains WHERE set_key = 'K1'").fetchone()[0] == 0
    assert con.execute("SELECT COUNT(*) FROM set_stats WHERE set_key = 'K1' AND metric LIKE 'rk%'").fetchone()[0] == 0


def test_ingest_step_and_registry():
    names = [s[0] for s in I.STEPS]
    assert 'rekka' in names and names.index('rekka') < names.index('commit')   # inside the set's transaction, own savepoint (T-85)
    from shotokan import metrics as M
    stored = {k for m in M.ALL for k in m.stored()}
    assert set(RK.KEYS) <= stored
