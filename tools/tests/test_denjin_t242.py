"""T-242: Ryu's moves done with a Denjin Charge are moves of their own.

Pinned here:
  - the charge (denjin_charge.timeline): there from the 50th frame of Denjin Charge, kept through a hit and the L / M / SA3 moves,
    used up by the charged versions, gone next round;
  - the names, by id, and that nothing else changed: not the plain moves, not another character's same id;
  - frame values: the charged version's own (Capcom's [Denjin Charge] row, the wiki's D. key), never the plain one's;
  - the routes: combo_routes.stocks_before, combo_library's stocks, and the lethal check in both directions;
  - the measured table's own row, the combo sheet's own section, `punish rescore --sets`.
Before T-242 1061 and 1039 were both 'Hashogeki (H)'. Synthetic captures and made-up values only."""
import json, os

import pytest

import denjin_charge as D
import shared_core_analyze as A
import combo_library as CL
import lethal_check as LC
from shotokan import actionids as ID, capcom as CC, framedata as FD, movelabels as MV, carry as CA, punish as PU

IDLE, HP5, DMG = 1, 100, 400
NAMES = {'%04d' % IDLE: 'BAS_STD_Loop', '%04d' % HP5: 'ATK_5HP', '0900': 'SPA_HADO', '0904': 'SPA_HADO', '0906': 'SPA_HADO', '1036': 'SPA_HADOSHO_L',
         '1039': 'SPA_HADOSHO_L', '1040': 'SPA_HADOSHO', '1049': 'SPA_KIAITAME', '1051': 'SPA_KIAITAME', '1052': 'SPA_HADO', '1053': 'SPA_HADO',
         '1061': 'SPA_HADOSHO_L', '1062': 'SPA_HADOSHO_L', '1066': 'SPA_HADOSHO_L', '1200': 'SAA_HADOUKEN', '1201': 'SAA_HADOUKEN',
         '1212': 'SAA_HADOSHO_START', '1214': 'SAA_HADOSHO_START', '1216': 'SAA_HADOSHO_END', '1220': 'SAA_HADOSHO_END'}
OPP = {'%04d' % IDLE: 'BAS_STD_Loop', '%04d' % DMG: 'BAS_DMG_STD'}
SIDE = dict(act_st_name='FOOTWORK', action_frame=0, action_id=IDLE, blockstun=0, burnout=False, drive=60000, hitstun=0,
            hp=10000, hp_recoverable_cap=10000, posX=0.0, posY=0.0, super=0, input=0, end_frame=60, margin_frame=0)
CHARGE, REST = (1051, 52, 'SPECIAL'), (IDLE, 5, 'FOOTWORK')


def frames_of(script, round2=None):
    """Ryu's (p1) frames from [(action id, frames, state)] played back to back; round2: the frame index the next round starts at."""
    out = []
    for aid, n, st in script:
        for j in range(n):
            k = len(out)
            out.append(dict(i=k + 1, round=int(round2 is not None and k >= round2), round_timer=90, stage_timer=k + 1, fight_st=4,
                            p1=dict(SIDE, act_st_name=st, action_id=aid, action_frame=j, posX=-1.0), p2=dict(SIDE, posX=1.0)))
    return out


# ---------------------------------------------------------------- the charge
def test_gained_at_the_50th_frame_and_once():
    t = D.timeline(frames_of([REST, CHARGE, REST, CHARGE, REST]), 'p1')
    assert t[5 + 48] == 0 and t[5 + 49] == 1 and t[-1] == 1   # a second one adds nothing


def test_a_charge_hit_before_its_50th_frame_gives_none():
    fr = frames_of([(1051, 49, 'SPECIAL'), (DMG, 20, 'DAMAGE'), REST])
    assert set(D.timeline(fr, 'p1')) == {0}


@pytest.mark.parametrize('aid', [900, 1036, 1233])
def test_kept_through_a_hit_and_by_the_moves_without_a_charged_version(aid):
    assert D.timeline(frames_of([CHARGE, (DMG, 20, 'DAMAGE'), (aid, 40, 'SPECIAL'), REST]), 'p1')[-1] == 1


@pytest.mark.parametrize('aid,st', [(1052, 'SPECIAL'), (1053, 'SPECIAL'), (1061, 'SPECIAL'), (1066, 'SPECIAL'), (1201, 'SUPER'), (1214, 'SUPER')])
def test_used_up_by_every_charged_version(aid, st):
    fr = frames_of([CHARGE, REST, (aid, 30, st), REST])
    t = D.timeline(fr, 'p1')
    assert t[56] == 1 and t[57] == 0 and D.audit(fr, 'p1') == []


def test_gone_next_round():
    assert D.timeline(frames_of([CHARGE, REST, REST], round2=57), 'p1')[56:58] == [1, 0]


def test_audit_finds_a_charged_move_without_a_charge_once():
    assert [x['k'] for x in D.audit(frames_of([REST, (1061, 20, 'SPECIAL'), (1062, 20, 'SPECIAL'), REST]), 'p1')] == [5]
    # the OD's second button a frame later: one fireball
    assert D.audit(frames_of([CHARGE, (1052, 1, 'SPECIAL'), (1053, 30, 'SPECIAL')]), 'p1') == []


def test_a_ryu_held_by_a_grab_uses_nothing():
    assert D.timeline(frames_of([CHARGE, (1061, 30, 'HOLD'), REST]), 'p1')[-1] == 1


# ---------------------------------------------------------------- the names
def labels(char, aids):
    fr = frames_of([x for a, st in aids for x in (REST, (a, 20, st))])
    d = dict(info=dict(p1_char=char, p2_char='Guile', replay_id='TESTDENJ1', p1_control=0, p2_control=0), frames=fr, hits=[],
             move_names={'p1': dict(NAMES), 'p2': dict(OPP)})
    _, names = A.label_capture(d)
    return [A.pretty(A.mname(names, 'p1', fr[25 * n + 10]['p1']['action_id']), char) for n in range(len(aids))]


def test_charged_versions_have_their_own_name():
    S = 'SPECIAL'
    assert labels('Ryu', [(1052, S), (1053, S), (1061, S), (1062, S), (1066, S), (1201, 'SUPER'), (1214, 'SUPER'), (1220, 'SUPER')]) == [
        'Hadoken (Denjin) (H)', 'Hadoken (Denjin) (OD)', 'Hashogeki (Denjin) (H)', 'Hashogeki (Denjin) (H)', 'Hashogeki (Denjin) (OD)',
        'SA1 Shinku Hadoken (Denjin)', 'SA2 Shin Hashogeki (Denjin)', 'SA2 Shin Hashogeki (Denjin)']


def test_the_plain_moves_never_get_it():
    S = 'SPECIAL'
    got = labels('Ryu', [(900, S), (904, S), (906, S), (1036, S), (1039, S), (1040, S), (1051, S), (1200, 'SUPER'), (1212, 'SUPER'), (1216, 'SUPER')])
    assert not any('(Denjin)' in x for x in got)
    assert got[0].startswith('Hadoken') and got[4].startswith('Hashogeki') and got[6] == 'Denjin Charge'
    assert got[7:] == ['SA1 Shinku Hadoken', 'SA2 Shin Hashogeki', 'SA2 Shin Hashogeki']


@pytest.mark.parametrize('charged,plain,want', [(1061, 1037, 'Hashogeki (M)'), (1061, 1036, 'Hashogeki (L)'), (1052, 900, 'Hadoken (L)'),
                                               (1053, 904, 'Hadoken (H)'), (1066, 1036, 'Hashogeki (L)')])
def test_a_plain_one_right_after_a_charged_one_keeps_its_own_strength(charged, plain, want, tmp_path, monkeypatch):
    """No neutral frame between them: the plain one is a new move, not a later part of the charged (H) or (OD) one."""
    ids = {900: ('SPA_HADO', 'L'), 904: ('SPA_HADO', 'H'), 1036: ('SPA_HADOSHO_L', 'L'), 1037: ('SPA_HADOSHO', 'M'), 1039: ('SPA_HADOSHO_L', 'H'),
           1052: ('SPA_HADO', 'H'), 1061: ('SPA_HADOSHO_L', 'H')}
    p = tmp_path / 'action_ids.json'
    p.write_text(json.dumps({'patches': {'20261013': {'Ryu': {'%04d' % k: dict(name=n, status='pure', strength=s, n=100) for k, (n, s) in ids.items()}}}}))
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p)); ID._CACHE.clear()
    fr = frames_of([REST, (charged, 40, 'SPECIAL'), (plain, 40, 'SPECIAL'), REST])
    d = dict(info=dict(p1_char='Ryu', p2_char='Guile', replay_id='TESTDENJ3', p1_control=0, p2_control=0), frames=fr, hits=[],
             move_names={'p1': dict(NAMES, **{'1037': 'SPA_HADOSHO'}), 'p2': dict(OPP)})
    _, names = A.label_capture(d)
    got = [A.pretty(A.mname(names, 'p1', fr[k]['p1']['action_id']), 'Ryu') for k in (20, 60)]
    assert '(Denjin)' in got[0] and got[1] == want


def test_no_other_character_has_one():
    assert not any('Denjin' in x for x in labels('Ken', [(1052, 'SPECIAL'), (1061, 'SPECIAL')]))
    assert [c for c, ids in MV.IDS.items() if any('DENJIN' in n for n in ids.values())] == ['Ryu']
    assert [c for c, rows in MV.ROWS.items() if any('Denjin' in lab for _, lab in rows)] == ['Ryu']


def test_its_input_is_the_plain_ones():
    assert MV.alias_label('Hashogeki (Denjin) (H)') == 'Hashogeki' and MV.uncharged('Hadoken (Denjin) (OD)') == 'Hadoken (OD)'
    assert not MV.charged('Hashogeki (H)') and not MV.charged('Denjin Charge') and not MV.charged(None)


# ---------------------------------------------------------------- frame values
FILE = dict(character='Ryu', aliases={'Hashogeki': '214?P', 'Hadoken': '236?P'}, block_adv={'214HP': 1, 'D.214HP': 6, '236PP': -4, 'D.236PP': 7, '236HP': -8})


def row(name, inp, st=None, od=False, **kw):
    return dict(dict(section='Special Moves', name=name, input=inp, strength=st, od=od, startup=None, active=None, recovery=None, hit_adv=None, hit_kd=False,
                     block_adv=None, block_kd=False, damage=None, guard='mid', guard_hits='mid', projectile=False, jump=False, raw={'input_raw': inp}), **kw)


@pytest.fixture
def capcom(tmp_path):
    d = tmp_path / 'capcom'; d.mkdir()
    (d / 'ryu.json').write_text(json.dumps(dict(character='Ryu', slug='ryu', moves=[
        row('H Hashogeki', '214HP', 'H', startup=33, block_adv=1), row('[Denjin Charge]Hashogeki', '214HP', 'H', startup=22, block_adv=6),
        row('H Hadoken', '236HP', 'H', startup=13), row('SA2 Shin Hashogeki（Lv1）', '214214P', startup=15),
        row('[Denjin Charge]SA2 Shin Hashogeki（Lv1）', '214214P', startup=16), row('[Denjin Charge]SA2 Shin Hashogeki（Lv2）', '214214P', startup=24)])), encoding='utf-8')
    CC.clear_cache()
    yield str(d)
    CC.clear_cache()


def test_wiki_key():
    assert FD.wiki_key(FILE, 'Hashogeki (Denjin) (H)') == 'D.214HP' and FD.wiki_key(FILE, 'Hadoken (Denjin) (OD)') == 'D.236PP'
    assert FD.wiki_key(FILE, 'Hashogeki (H)') == '214HP'


def test_each_version_reads_its_own_values(capcom):
    look = lambda lab, f, **kw: FD.lookup('Ryu', lab, f, mf=kw.get('mf', {}), cc_dir=capcom, fd=FILE)
    assert look('Hashogeki (Denjin) (H)', 'startup') == (22, 'capcom') and look('Hashogeki (H)', 'startup') == (33, 'capcom')
    assert look('SA2 Shin Hashogeki (Denjin)', 'startup') == (16, 'capcom')
    assert look('Hadoken (Denjin) (OD)', 'block_adv') == (7, 'wiki') and look('Hadoken (OD)', 'block_adv') == (-4, 'wiki')


def test_never_the_plain_value(capcom):
    """No charged row anywhere: no answer, also when our measured row has the plain version's input."""
    mf = dict(characters={'Ryu': {'20261217': [dict(id=1052, label='Hadoken (Denjin) (H)', input='236HP', kind='special', starts=9, fields={})]}})
    for m in ({}, mf):
        assert FD.lookup('Ryu', 'Hadoken (Denjin) (H)', 'startup', mf=m, cc_dir=capcom, fd=FILE) == (None, None)
        assert FD.lookup('Ryu', 'Hadoken (Denjin) (H)', 'block_adv', mf=m, cc_dir=capcom, fd=FILE) == (None, None)


def test_the_measured_table_keeps_both(tiny_db, tmp_path):
    from shotokan import moveframes as MF
    con, _ = tiny_db
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S-A', '20261217')")
    for aid, n, su in ((1039, 40, 30), (1061, 20, 20)):
        ob = {'start': {'classic': n}, 'vote': {'HP': n}, 'motion': {'214': n}, 'contact': {f'block|{su}': n}, 'whiff_contact': {str(su): n}}
        con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                    ('S-A', 1, 'Ryu', aid, 'SPA_HADOSHO_L', n, 0, json.dumps(ob)))
    folder = str(tmp_path / 'fd'); os.makedirs(folder)
    m = {x['id']: x for x in MF.build(con, folder=folder, fat=None)['characters']['Ryu']['20261217']}
    assert (m[1061]['label'], m[1061]['input']) == ('Hashogeki (Denjin) (H)', '214HP') and 'variant_of' not in m[1061]
    assert m[1039]['label'] == 'Hashogeki (H)' and 'variant_of' not in m[1039]


# ---------------------------------------------------------------- the routes
def test_charges_a_route_needs():
    assert CL.route_stocks('5HP > Hashogeki (Denjin) (H) > DR > 2HP') == 1 and CL.route_stocks('5HP > Hashogeki (H)') == 0
    assert CL.route_stocks('Hadoken (OD) > Denjin Charge > Hashogeki (Denjin) (H)') == 0   # it charges itself
    assert CL.route_stocks('Hadoken (Denjin) (OD) > Denjin Charge > Hashogeki (Denjin) (H)') == 1
    assert CL.route_stocks('2MP > Ryuuenbu (H) (Homura)') == 1 and CL.route_stocks('Spray can (H) > 5MP') == 1


@pytest.mark.parametrize('route,none,held', [
    ('5HP > Hashogeki (Denjin) (H)', False, True), ('5HP > Hashogeki (H)', True, False), ('5HP > Hashogeki (OD) > 2HP', True, False),
    ('5HP > Hashogeki (L)', True, True), ('5HP > Hadoken (M)', True, True), ('2HP > Shoryuken (H) > SA3 Shin Shoryuken', True, True),
    ('2HP > Shoryuken (H) > SA1 Shinku Hadoken', True, False), ('5HP > Hashogeki (Denjin) (H) > SA1 Shinku Hadoken', False, True),   # used up, so the plain super
    ('Hadoken (Denjin) (OD) > Hashogeki (H)', False, True), ('Hadoken (OD) > Denjin Charge > Hashogeki (H)', False, False)])
def test_the_lethal_check_offers_what_ryu_can_do(route, none, held):
    r = dict(route=route, super=0, drive=0, stocks=CL.route_stocks(route))
    assert (LC.affordable(r, 6, 3, 0), LC.affordable(r, 6, 3, 1)) == (none, held)
    assert LC.affordable(r, 6, 3, None) == none


def test_other_characters_stocks_change_nothing():
    for route in ('5MP > Hadoken (H)', '2MP > Gou Hadoken (H)', '2MP > Ryuuenbu (H)'):
        assert LC.affordable(dict(route=route, super=0, drive=0, stocks=0), 6, 0, None)
    assert LC.affordable(dict(route='2MP > Ryuuenbu (H)', super=0, drive=0, stocks=0), 6, 0, 3)   # Mai with stocks can still do the plain one


@pytest.mark.parametrize('route,none,held', [('5HP > Hashogeki (H)', True, False), ('5HP > Hashogeki (Denjin) (H)', False, True), ('5HP > Hashogeki (L)', True, True)])
def test_the_carry_check_offers_what_ryu_can_do(route, none, held):
    rt = dict(route=route, max_dist=None, drive=0, super=0, stocks=CL.route_stocks(route))
    use = lambda s: dict(dist_start=1.0, drive_before=6, super_before=0, stocks_before=s)
    assert [CA._fits(rt, use(s)) for s in (None, 0, 1)] == [none, none, held]


def test_a_window_that_was_not_punished_gets_no_route(monkeypatch):
    """Its row has no combo, so no charge: the starter check must not look a route up for it."""
    monkeypatch.setattr(PU, 'starter_values', lambda *a, **k: pytest.fail('looked up a route'))
    for result in ('held / walked', 'pressed, no hit', 'jumped'):
        v = PU.judge(dict(adv=-20, wiki_adv=-20, result=result, defender_char='Ryu', stocks_before=None))
        assert v['adv_used'] == -20 and not any(v[k] for k in ('best_starter', 'best_route', 'best_meterless_starter', 'starter_verdict'))


def test_a_composed_route_counts_the_supers_charge():
    use = lambda dmg: ('2MP', 'clean hit', dmg, 0, 1.0, None, None, True, None)
    g = {('2MP > Shoryuken (H)', 'midscreen'): [use(2000)] * 5, ('2MP > Shoryuken (H) > SA1 Shinku Hadoken (Denjin)', 'midscreen'): [use(3500)] * 5,
         ('5HP > Hashogeki (Denjin) (H) > Shoryuken (H)', 'midscreen'): [use(2500)] * 5}
    base = lambda rt: dict(route=rt, starter=rt.split(' > ')[0], position='midscreen', drive=0, super=0, stocks=CL.route_stocks(rt), damage={'clean hit': dict(n=5, best=2000, median=2000)},
                           flagged={}, best=2000, max_dist=1.0)
    out = CL.compose(g, [base('2MP > Shoryuken (L)'), base('5MP > Shoryuken (H)'), base('5HP > Hashogeki (Denjin) (H) > Shoryuken (H)')])
    assert [(r['route'], r['stocks']) for r in out] == [('5MP > Shoryuken (H) > SA1 Shinku Hadoken (Denjin)', 1)]   # a second charged move: no such route


def combo(charge, second):
    """Ryu (p1) 5HP at 60 (a Denjin Charge before it, or none) cancelled into `second`; both hit."""
    fr = frames_of([CHARGE if charge else (IDLE, 52, 'FOOTWORK'), (IDLE, 8, 'FOOTWORK'), (HP5, 14, 'ATCK'), (second, 40, 'SPECIAL'), (IDLE, 60, 'FOOTWORK')])
    hits = []
    for n, (k, aid) in enumerate(((68, HP5), (94, second)), 1):
        for j in range(k, min(k + 26, len(fr))): fr[j]['p2'].update(act_st_name='DAMAGE', action_id=DMG, action_frame=j - k, hitstun=k + 26 - j)
        for j in range(k, len(fr)): fr[j]['p2'].update(hp=10000 - 800 * n, hp_recoverable_cap=10000 - 800 * n)
        hits.append(dict(attacker='p1', attacker_action_frame=8, attacker_action_id=aid, attacker_combo_count=n, attacker_combo_damage=800 * n, frame=k + 1, round=0,
                         stage_timer=k + 1, victim='p2', victim_action_id=DMG, victim_counter=dict(dm=False, fw=False, trg=0), victim_damage_info=dict(time=26),
                         victim_hit=dict(ComboAdd=1, DmgValue=800, HitStun=26), victim_hp=10000 - 800 * n, victim_posY=0.0))
    info = dict(battle_type=0, note='synthetic test capture (T-242)', p1_cfn_id=None, p1_char='Ryu', p1_char_id=1, p1_control=0, p1_lp=None, p1_mr=None,
                p1_name='P1-Test', p2_cfn_id=None, p2_char='Guile', p2_char_id=5, p2_control=0, p2_lp=None, p2_mr=None, p2_name='P2-Test', player_fields=[],
                replay_id='TESTDENJ2', round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=fr, hits=hits, info=info, move_names={'p1': dict(NAMES), 'p2': dict(OPP)}, projectiles=[], stats=[])


@pytest.mark.parametrize('charge,second,route,stocks', [(True, 1061, '5HP > Hashogeki (Denjin) (H)', 1), (False, 1039, '5HP > Hashogeki (H)', 0),
                                                        (True, 1036, '5HP > Hashogeki (L)', 1)])
def test_a_combo_stores_the_route_and_the_charge_before_it(tmp_path, charge, second, route, stocks):
    d = combo(charge, second)
    if second in (1036, 1039):   # the plain ids' strength comes from the button
        for f in d['frames'][74:76]: f['p1']['input'] = 0x10 if second == 1036 else 0x40
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(d), encoding='utf-8')
    (r,) = [x for x in A.analyze(str(p), 1, 'P1-Test')['rows'] if x['attacker'] == 'P1-Test']
    assert (r['route'], r['stocks_before']) == (route, stocks)


@pytest.mark.parametrize('starter,name,route,stocks', [(1036, 'SPA_HADOSHO_L', 'Hashogeki (L)', 1), (920, 'SPA_SYORYU_H', 'Shoryuken (H)', 1),
                                                       (1061, 'SPA_HADOSHO_L', 'Hashogeki (Denjin) (H)', 1)])
def test_a_starter_right_out_of_the_charge_has_it(tmp_path, starter, name, route, stocks):
    """No free frame between Denjin Charge and the special that hits: the charge is there."""
    d = combo(True, 1061)
    d['frames'] = fr = frames_of([(IDLE, 10, 'FOOTWORK'), CHARGE, (starter, 40, 'SPECIAL'), (IDLE, 60, 'FOOTWORK')])
    for f in fr[62:64]: f['p1']['input'] = 0x10 if starter == 1036 else 0x40
    k = 82
    for j in range(k, k + 26): fr[j]['p2'].update(act_st_name='DAMAGE', action_id=DMG, action_frame=j - k, hitstun=k + 26 - j)
    for j in range(k, len(fr)): fr[j]['p2'].update(hp=9200, hp_recoverable_cap=9200)
    d['hits'] = [dict(d['hits'][0], attacker_action_id=starter, attacker_action_frame=20, frame=k + 1, stage_timer=k + 1)]
    d['move_names']['p1']['%04d' % starter] = name
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(d), encoding='utf-8')
    (r,) = [x for x in A.analyze(str(p), 1, 'P1-Test')['rows'] if x['attacker'] == 'P1-Test']
    assert ((r['route'] or r['starter']), r['stocks_before']) == (route, stocks)


def test_a_fireball_shows_the_charge_it_had():
    """Its hit lands after Ryu has charged again, or after the charge is spent: what was thrown says it."""
    assert D.before('Hadoken (Denjin) (H)', 0) == 1 and D.before('Hadoken (OD) > Denjin Charge', 1) == 0
    assert D.before('5HP > Hashogeki (H)', 1) == 1 and D.before('Hadoken (L)', 1) == 1 and D.before(None, 0) == 0


# ---------------------------------------------------------------- the readers
def test_the_combo_sheet_has_its_own_section():
    import character_combos as S
    mk = lambda route, dmg: dict(char='Ryu', starter=route.split(' > ')[0], route=route, kind='clean hit', cond='natural', position='midscreen', damage=dmg, killed=False,
                                 kd_adv=30, install=False, stun=False, victim_state='WALK', jump=False)
    rows = [mk('5HP > Hashogeki (Denjin) (H) > 2HP > Shoryuken (H)', 3000)] * 12 + [mk('5HP > Hashogeki (OD) > 2HP > Shoryuken (H)', 2800)] * 12
    d = S.build_char('Ryu', rows, [dict(char='Ryu', starter='5HP', route=rows[0]['route'], position='own corner', cond='natural', net=1, n=12, side_switch=0, requires='natural',
                                        cost=0, super=0, drive=0, damage=3000, carry=0, kd_adv=30, oki=0, kd=None)], [])
    assert d['stocks']['label'] == 'Denjin routes' and 'Homura' not in json.dumps(d)
    of = lambda common: {r['route'] for cat in common['midscreen'].values() for st in cat for r in st['routes']}
    assert of(d['stocks']['common']) == {rows[0]['route']} and of(d['common']) == {rows[-1]['route']}


def test_punish_rescore_takes_a_list_of_sets(tiny_db, monkeypatch):
    from shotokan import punish as PU
    con, p = tiny_db
    con.executemany('INSERT INTO sets (set_key) VALUES (?)', [('A_1',), ('B_1',), ('C_1',)]); con.commit()
    done = []
    monkeypatch.setattr(PU, 'store', lambda con, k: done.append(k)); monkeypatch.setattr(PU, 'recount', lambda *a, **k: {})
    monkeypatch.setattr(PU, 'audit', lambda: dict(suspect_routes=0, no_startup=0, file=None))
    PU.rescore(p, sets=['A_1', 'C_1']); PU.rescore(p, 'B')
    assert done == ['A_1', 'C_1', 'B_1']
