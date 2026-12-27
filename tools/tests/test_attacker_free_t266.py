"""T-266 (2026-12-27): when the attacker is free after their hit (shared_core_analyze.attacker_free), and `hits backfill`.

Before, a new action counted only when its raw name began with one of a few prefixes, so a hit followed by Ed's Kill Rush, Ken's run, an
E. Honda or Ingrid special or the same special again read as free only when THAT move ended; and a later part of the hitting move with
another name read as free. For one hit the advantage has to be the same whatever comes next. Made-up frames and players only; the cases
that pin what stays the same are marked."""
import json, os, sqlite3, sys

import pytest

import shared_core_analyze as A

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures'))
import synthetic_capture as SC
from shotokan import hitsfill as HF, store
from shotokan.store import lock

IDLE = ('BAS_STD', 1, 30, 0, 0)


def frames(*segs):
    """[(raw name, action id, frames shown, let-go frame, end frame[, use_start])] -> (frames, raw): the attacker p1 through these actions."""
    fr, names = [], []
    for name, aid, n, mf, ef, *use in segs:
        for j in range(n):
            fr.append(dict(round=0, p1=dict(act_st_name='FOOTWORK' if name == 'BAS_STD' else 'SPECIAL', action_id=aid, action_frame=j,
                                            margin_frame=mf, end_frame=ef, use_start=bool(use) and j == 0)))
            names.append(name)
    return fr, lambda j: names[j]


def free(char, *segs):
    fr, raw = frames(*segs)
    return A.attacker_free(fr, 'p1', 5, raw, char=char)


@pytest.mark.parametrize('char, ender, special', [
    ('Ed', 'SPA_SP4_H', 'KILLSTEP_F'), ('Ed', 'NGA_4', 'SP_01_PsychoFlicker_L'), ('Ken', 'SPA_SYORYU_L', 'KK_LK_FUNJIN'),
    ('E Honda', 'ATK_2HK', 'S_Headbutt_H_START'), ('Ingrid', 'SPA_236P_M', '214P_L_First'), ('Jamie', 'ATK_2HK', 'SPA1_L_START'),
    ('M Bison', 'ATK_2HK', 'HEADPRESS_START'), ('Chun-Li', 'ATK_2HK', 'DRIVE_RUSH')])
def test_the_same_after_any_special_as_after_standing(char, ender, special):
    assert free(char, (ender, 10, 40, 40, 60), IDLE) == 40
    assert free(char, (ender, 10, 40, 40, 60), (special, 11, 31, 31, 80), IDLE) == 40


def test_the_same_special_again_right_after_its_let_go():
    assert free('Kimberly', ('SPA_ROLLING_M_START', 10, 40, 40, 60), ('SPA_ROLLING_M_START', 11, 30, 30, 50), IDLE) == 40


def test_the_same_action_id_again_after_its_let_go():
    assert free('JP', ('ATK_2MK', 10, 32, 32, 45), ('ATK_2MK', 10, 32, 32, 45), IDLE) == 32


@pytest.mark.parametrize('char, ender, later', [
    ('Blanka', 'SPA_ROLLING_H_START', 'SPA_ROLLING_B_H_Loop'),      # the bounce off the opponent
    ('Cammy', 'SPA_CANNONSPIKE_EX', 'SPA_CANNONSPIKE_LAND_OD'), ('Akuma', 'SPA_GOHADO_L', 'SPA_GOHADO_Half_L'),
    ('M Bison', 'SPA_X_HIT', 'SPA_HEAD_END')])
def test_a_later_part_under_another_name_is_not_free(char, ender, later):
    """The first part has no let-go point of its own (margin_frame == end_frame), the later part has."""
    assert free(char, (ender, 10, 20, 30, 30), (later, 11, 37, 37, 60), IDLE) == 57


def test_a_named_part_after_a_let_go_is_not_free():
    assert free('C.Viper', ('SPA_BURNING_OD', 10, 22, 22, 40), ('SPA_Burning_Air_Landing', 11, 13, 13, 30), IDLE) == 35


def test_a_follow_up_keeps_the_attacker_busy_but_is_their_choice():
    segs = ('ATK_TC_5HP_5HK', 10, 20, 45, 60), ('SPA_FC_H_START', 11, 25, 60, 60), ('SPA_RAZEREDGE', 12, 48, 48, 70), IDLE
    assert free('Cammy', *segs) == 93
    fr, raw = frames(*segs)
    assert A.first_choice(fr, 'p1', 5, 93, raw, 'Cammy') == 45      # the first oki choice (safejump) still starts at the Slicer
    assert A.first_choice(fr, 'p1', 5, None, raw, 'Cammy') == 45    # also when it ends the round and Cammy is never free
    fr, raw = frames(('SPA_ROLLING_H_START', 10, 20, 30, 30), ('SPA_ROLLING_B_H_Loop', 11, 37, 37, 60), IDLE)
    assert A.first_choice(fr, 'p1', 5, 57, raw, 'Blanka') == 57     # a later part is no choice


def test_a_start_named_like_a_landing_belongs_to_the_next_move():   # Blanka's Wild Hunt
    assert free('Blanka', ('SPA_ROLLING_END_OD', 10, 7, 7, 57), ('SPA_ROLLING_H_LAND', 11, 18, 19, 19), ('SPA_WILDHUNT_AIR', 12, 26, 26, 26), IDLE) == 7


# ---- as before -------------------------------------------------------------------------------------------------------------

def test_a_cancel_still_locks_until_the_new_move_lets_go():
    assert free('Ed', ('ATK_2HP', 10, 15, 40, 60), ('KILLSTEP_F', 11, 31, 31, 80), IDLE) == 46
    assert free('Ryu', ('ATK_2HP', 10, 15, 40, 60), ('SPA_HASHO_H', 11, 40, 40, 60), IDLE) == 55


def test_a_cancel_into_movement_is_free():
    assert free('Ryu', ('ATK_2MK', 10, 15, 30, 45), ('ATK_CTA_RUSH', 11, 20, 30, 30), IDLE) == 15
    assert free('Chun-Li', ('ATK_2MK', 10, 15, 30, 45), ('DRIVE_RUSH', 11, 20, 30, 30), IDLE) == 15


def test_a_use_start_is_a_new_use():   # T-214
    f = lambda *u: free('Ed', ('SP_01_PsychoFlicker_L', 10, 30, 30, 60), ('SP_01_PsychoFlicker_L', 11, 30, 30, 60, *u), IDLE)
    assert f(True) == 30


def test_unknown_names_and_states_are_no_choice():
    assert not A.chosen_action('START_HIT', 'Ed') and not A.chosen_action('BAS_STD_Loop', 'Ed') and not A.chosen_action('_620', 'Alex')
    assert not A.chosen_action('ATK_5HP_MAX_PART', 'Zangief') and A.chosen_action('KILLSTEP_F', 'Ed') and A.chosen_action('ATK_5HP', 'Ed')


# ---- the recount -------------------------------------------------------------------------------------------------------------

RID, KEY = 'TESTCAP01', 'T266SET'


@pytest.fixture
def db(tmp_path):
    """A temp sf6.db with one made-up set as the ingest stores it, its numbers then spoiled."""
    cap = tmp_path / f'{RID}.json'; cap.write_text(json.dumps(SC.build()), encoding='utf-8')
    p = str(tmp_path / 'sf6.db'); con = store.connect(p)
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char) VALUES (?, '2026-12-27', 1, 2, 'Ryu', 'Ken')", (KEY,))
    con.execute("INSERT INTO games (set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?, ?, 1, ?, 1, 2, 'Ryu', 'Ken')",
                (KEY, RID, str(cap)))
    g = HF.read_game(str(cap)); assert len(g['rows']) >= 2
    pid = {'p1': 1, 'p2': 2}
    for x in g['rows']:
        h = con.execute(f"INSERT INTO hits (set_key, replay_id, attacker_id, victim_id, starter, note, kd_adv, {', '.join(HF.KEY)}) VALUES (?, ?, ?, ?, 'kept', 'by hand', 99, ?, ?, ?, ?)",
                        (KEY, RID, pid[x['attacker']], pid[x['victim']], *(x[k] for k in HF.KEY))).lastrowid
        con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, route, carry) VALUES (?, ?, ?, 'kept route', 99)", (h, KEY, RID))
    con.execute('INSERT INTO resources (set_key, replay_id, round, player_id, drive_total, loss_hit_punish_counter) VALUES (?, ?, 1, 1, 7.5, 99)', (KEY, RID))
    con.commit(); con.close(); lock.release(p, force=True)
    yield p, g, str(tmp_path / 'cache.db')
    if lock.status(p): lock.release(p, force=True)


def q(db, sql):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try: return con.execute(sql).fetchall()
    finally: con.close()


def quiet(*a): pass


def test_the_recount_changes_its_columns_only_and_resumes(db, monkeypatch):
    p, g, c = db
    assert HF.read(p, None, 1, c, quiet) == dict(sets=1, games=1, missing=0, failed=0)
    assert q(p, 'SELECT DISTINCT kd_adv FROM hits') == [(99,)]                    # reading writes nothing
    ids = q(p, 'SELECT hit_id FROM hits ORDER BY hit_id')
    monkeypatch.setattr(HF, 'read_game', lambda *a: pytest.fail('read a capture again'))
    r = HF.write(p, None, 1, c, say=quiet)
    assert (r['sets'], r['hits'], r['skipped'], r['unmatched'], r['failed']) == (1, len(g['rows']), [], [], [])
    assert q(p, 'SELECT hit_id FROM hits ORDER BY hit_id') == ids
    assert q(p, 'SELECT kd_adv, drive_spent, victim_drive_after FROM hits ORDER BY hit_id') == [(x['kd_adv'], x['drive_spent'], x['victim_drive_after']) for x in g['rows']]
    assert q(p, 'SELECT carry, side_switch FROM combo_routes ORDER BY hit_id') == [(x['carry'], x['side_switch']) for x in g['rows']]
    assert q(p, 'SELECT DISTINCT starter, note, route FROM hits JOIN combo_routes USING (hit_id)') == [('kept', 'by hand', 'kept route')]
    assert q(p, 'SELECT drive_total, loss_hit_punish_counter FROM resources') != [(7.5, 99)] and q(p, 'SELECT drive_total FROM resources') == [(7.5,)]
    assert HF.write(p, None, 1, c, say=quiet)['written_before'] == 1


def test_a_set_stored_by_another_analyzer_is_left_alone(db):
    p, g, c = db
    con = sqlite3.connect(p); con.execute('UPDATE hits SET damage = damage + 1 WHERE hit_id = 2'); con.commit(); con.close()
    r = HF.write(p, None, 1, c, say=quiet)
    assert r['unmatched'] == [KEY] and r['sets'] == 0 and q(p, 'SELECT DISTINCT kd_adv FROM hits') == [(99,)]


def test_the_review_folder_gets_the_same_numbers(db, tmp_path):
    p, g, c = db
    d = tmp_path / 'review'; d.mkdir()
    rows = [dict({k: x[k] for k in HF.KEY}, game_id=RID, frame=x['frame'], kd_adv=99, story='kept') for x in g['rows']]
    (d / 'hits.json').write_text(json.dumps(rows), encoding='utf-8')
    assert HF.refresh_folder(str(tmp_path), [(RID,)], {RID: g}) == 1
    new = json.loads((d / 'hits.json').read_text(encoding='utf-8'))
    assert [x['kd_adv'] for x in new] == [x['kd_adv'] for x in g['rows']] and {x['story'] for x in new} == {'kept'}
    rows[0]['frame'] += 1; (d / 'hits.json').write_text(json.dumps(rows), encoding='utf-8')
    assert HF.refresh_folder(str(tmp_path), [(RID,)], {RID: g}) == 0        # not the same rows: untouched


def test_the_steps_are_ingest_steps_in_pipeline_order():
    from shotokan.review.ingest import STEPS
    assert [s[0] for s in STEPS if s[0] in HF.STEPS] == list(HF.STEPS)


# ---- cancelled out of the hit: the number stays on the row, and out of the move's and the route's own value ---------------------------

def busy(char, *segs):
    fr, raw = frames(*segs)
    return A.kept_busy(fr, 'p1', 5, A.attacker_free(fr, 'p1', 5, raw, char=char), raw, char)


@pytest.mark.parametrize('want, char, segs', [
    (True, 'Ryu', [('ATK_5LK', 10, 12, 30, 30), ('SPA_HADOKEN_L', 11, 40, 40, 60), IDLE]),      # a cancel
    (True, 'Ed', [('ATK_5LK', 10, 12, 30, 30), ('SPA_SP4_H', 11, 40, 40, 60), IDLE]),
    (False, 'Ed', [('SPA_SP4_H', 10, 40, 40, 60), ('KILLSTEP_F', 11, 31, 31, 80), IDLE]),       # free first, then the next move
    (False, 'Ed', [('SPA_SP4_H', 10, 40, 40, 60), IDLE]),
    (False, 'Blanka', [('SPA_ROLLING_H_START', 10, 20, 30, 30), ('SPA_ROLLING_B_H_Loop', 11, 37, 37, 60), IDLE])])   # its own later part
def test_kept_busy_is_another_move_before_the_free_frame(want, char, segs):
    assert busy(char, *segs) is want


def test_an_attacker_hit_before_they_were_free_has_no_advantage():
    fr, raw = frames(('ATK_2HK', 10, 40, 40, 60), IDLE)
    assert not A.hit_before_free(fr, 'p1', 5, 40)
    fr[6]['p1']['act_st_name'] = 'DAMAGE'
    fr[7]['p1']['act_st_name'] = 'DAMAGE'
    assert not A.hit_before_free(fr, 'p1', 5, 40)   # a trade: they went down with their own hit
    fr[30]['p1']['act_st_name'] = 'DAMAGE'
    assert A.hit_before_free(fr, 'p1', 5, 40) and not A.hit_before_free(fr, 'p1', 5, 30)


def _set(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char) VALUES (?, '2026-12-27', 1, 2, 'Cammy', 'Ken')", (KEY,))
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?, ?, 1, 1, 2, 'Cammy', 'Ken')", (KEY, RID))


def _routes(con, uses):
    """uses: [(route, kd_adv, kd_busy)] by a made-up player's Cammy, midscreen."""
    _set(con)
    for i, (route, adv, b) in enumerate(uses):
        h = con.execute("INSERT INTO hits (set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, starter, hit_kind, situation, damage, knockdown, kd_adv, kd_busy) "
                        "VALUES (?, ?, 1, ?, 1, 2, 'Cammy', '5HP', 'punish counter', 'neutral', 1500, 'NOKI', ?, ?)", (KEY, RID, 90 - i, adv, b)).lastrowid
        con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, attacker_char, route, killed, carry, back_dist_start, back_dist_end, corner_dist_start, dist_start) "
                    "VALUES (?, ?, ?, 'Cammy', ?, 0, 1.0, 8, 7, 8, 1.5)", (h, KEY, RID, route))
    con.commit()


USES = [('2MP > 2MP > 5HP~HK', 11, 0), ('2MP > 2MP > 5HP~HK', 11, 0), ('2MP > 2MP > 5HP~HK', -28, 1), ('2MP > 2MP > 5HP~HK', -36, 1), ('2MP > 2MP > 5HP~HK', -30, 1),
        ('2MK > 2MP > 5HP~HK', -28, 1), ('2MK > 2MP > 5HP~HK', -29, 1), ('2MK > 2MP > 5HP~HK', -30, 1)]


def test_the_combo_library_leaves_cancelled_uses_out_of_the_advantage(tiny_db, tmp_path):
    import combo_library as CL
    con, _ = tiny_db
    _routes(con, USES)
    seen = {r['route']: r for r in json.load(open(CL.build(con, 'Cammy', 2, str(tmp_path)), encoding='utf-8'))['seen']}
    assert (seen['2MP > 2MP > 5HP~HK']['oki']['adv'], seen['2MP > 2MP > 5HP~HK']['oki']['n'], seen['2MP > 2MP > 5HP~HK']['seen']) == (11, 2, 5)
    assert seen['2MK > 2MP > 5HP~HK']['oki'] is None and seen['2MK > 2MP > 5HP~HK']['seen'] == 3   # only cancelled: nothing rather than -29


def test_the_route_table_leaves_cancelled_uses_out_of_the_advantage(tiny_db, monkeypatch):
    import combo_efficiency as E
    con, _ = tiny_db
    _routes(con, USES)
    monkeypatch.setattr(E, 'calibrate', lambda con: ({('KD', 10): 500, ('KD', -10): -100, ('KD', 0): 200}, {k: 0 for k in (None, 0, 1, 2, 3, 4)}, 1, 1, {}))
    _, rows, table = E.build(con)
    t = {x['route']: x for x in table}
    assert t['2MP > 2MP > 5HP~HK']['kd_adv'] == 11 and t['2MK > 2MP > 5HP~HK']['kd_adv'] is None
    assert {x['oki'] for x in rows if x['route'] == '2MP > 2MP > 5HP~HK'} == {500}   # every use valued at the route's own advantage


def test_the_value_of_an_advantage_is_not_learned_from_cancelled_uses(tiny_db):
    import combo_efficiency as E
    con, _ = tiny_db
    _routes(con, USES * 10)   # a value needs 20 combos; 60 cancelled ones at -28 or so
    con.execute('UPDATE hits SET drive_spent = hit_id % 3, super_spent = hit_id % 2')
    assert set(E.calibrate(con)[0]) == {('KD', 10)}


def test_the_move_table_leaves_cancelled_uses_out_and_the_row_stays(tiny_db):
    from shotokan import moveframes as MF
    con, _ = tiny_db
    _set(con)
    for kf, adv, b in ((100, 11, 0), (200, -28, 1), (300, 12, None)):
        con.execute("INSERT INTO knockdowns (set_key, replay_id, round, attacker_id, defender_id, kd_frame, kd_kind, kd_adv, kd_busy) VALUES (?, ?, 1, 1, 2, ?, 'soft', ?, ?)", (KEY, RID, kf, adv, b))
    side = dict(moves={}, hit_roots={100: 7, 200: 7, 300: 7}, char='Cammy')
    rows = MF.build_rows(con, KEY, [(RID, {'p1': 1, 'p2': 2}, {'p1': 'Cammy', 'p2': 'Ken'}, {'p1': side})])
    kd = json.loads(rows[0]['obs'])['kd']
    assert sum(kd.values()) == 2 and not any('-28' in k for k in kd)
    assert con.execute('SELECT kd_adv FROM knockdowns WHERE kd_frame = 200').fetchone() == (-28,)


def test_the_mark_is_stored_by_every_writer(db):
    p, g, c = db
    assert all('kd_busy' in x for x in g['rows'])
    HF.read(p, None, 1, c, quiet); HF.write(p, None, 1, c, say=quiet)
    assert q(p, 'SELECT kd_busy FROM hits ORDER BY hit_id') == [(x['kd_busy'],) for x in g['rows']]
    assert q(p, 'SELECT COUNT(*) FROM knockdowns WHERE (kd_adv IS NULL) != (kd_busy IS NULL)') == [(0,)]
