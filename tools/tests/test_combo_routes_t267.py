"""Combo routes: a move used twice is two steps, a later part or hit of one use is not (T-267); Ed's Kill Switch Break and
Chaser, with the frame and the height of the Kill Rush before them (T-265); the recount of stored routes (`routes backfill`).
Made-up captures only (ADR 0006)."""
import json, os, pickle, sqlite3, sys, zlib

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures'))
import synthetic_capture as SC
import shared_core_analyze as A
import shared_core_db as D
from shotokan import comboroutes as CR, framedata as FD, movelabels as MV, routesfill as RF, store
from shotokan.store import lock

NAMES = {
    'Ryu': {'0001': 'BAS_STD_Loop', '0013': 'BAS_WALK_F', '0100': 'ATK_5MP', '0110': 'ATK_2LP', '0111': 'ATK_2LP_B', '0120': 'ATK_5HP', '0130': 'SPA_SYORYU_START_H',
            '0131': 'SPA_SYORYU_END_H', '0140': 'SPA_TATSUMAKI_H', '0141': 'SPA_TATSUMAKI_H', '0150': 'DRIVE_RUSH'},
    'Ed': {'0001': 'BAS_STD_Loop', '0100': 'ATK_5MP', '0632': 'ATK_2HK_TC', '0986': 'KILLSTEP_F', '0989': 'KILLSTEP_P_L', '0990': 'KILLSTEP_P_L', '0991': 'KILLSTEP_P_R',
           '0999': 'SPA_PsychoCombination_H'}}
STATE = {1: 'FOOTWORK', 13: 'WALK'}


def capture(script, char='Ryu', fields=True, height=lambda k: 0.0, rid='TESTCAP01'):
    """One combo of p1. script: (action id, frames[, hit frames within it[, margin_frame, end_frame]]); every entry starts at action
    frame 0. fields=False: a capture without action frames. height(k): the victim's posY."""
    fr, hits, hp, last = [], [], 10000, max(i for i, x in enumerate(script) if len(x) > 2 and x[2])
    for _ in range(30): fr.append(dict(p1=dict(SC.SIDE_KEYS, posX=-1.0), p2=dict(SC.SIDE_KEYS, posX=1.0)))
    for n, (aid, m, *more) in enumerate(script + [(1, 60)]):
        at = more[0] if more else (); mf, ef = (more + [None, None, None])[1:3]
        for j in range(m):
            k = len(fr); p1 = dict(SC.SIDE_KEYS, posX=-1.0, act_st_name=STATE.get(aid, 'SPECIAL' if aid >= 130 else 'ATCK'), action_id=aid, action_frame=j)
            if mf is not None: p1.update(margin_frame=mf, end_frame=ef)
            if not fields: p1['action_frame'] = None
            if j in at:
                hp -= 500
                hits.append(dict(attacker='p1', attacker_action_frame=j, attacker_action_id=aid, attacker_combo_count=len(hits) + 1, attacker_combo_damage=500 * (len(hits) + 1),
                                 frame=k + 1, round=0, stage_timer=k + 1, victim='p2', victim_action_id=1, victim_counter=dict(dm=False, fw=False, trg=0),
                                 victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=20),
                                 victim_hit=dict(ComboAdd=1, DmgKind=0, DmgType=3, DmgValue=500, HitStun=20), victim_hp=hp, victim_posY=height(k)))
            hurt = bool(hits) and n <= last
            fr.append(dict(p1=p1, p2=dict(SC.SIDE_KEYS, posX=1.0, posY=height(k), hp=hp, hp_recoverable_cap=hp, **(dict(act_st_name='DAMAGE', action_id=400, hitstun=20) if hurt else {}))))
    for k, f in enumerate(fr): f.update(fight_st=4, i=k + 1, round=0, round_timer=99 - k // 60, stage_timer=k + 1)
    d = SC.build(); d.update(frames=fr, hits=hits, move_names=dict(p1=dict(NAMES[char]), p2={'0001': 'BAS_STD_Loop', '0400': 'BAS_DMG_STD'}))
    d['info'].update(p1_char=char, p2_char='Ken', replay_id=rid)
    return d


def analyzed(tmp_path, *a, **k):
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(capture(*a, **k)), encoding='utf-8')
    rows = A.analyze(str(p), 1, None)['rows']
    assert len(rows) == 1
    return rows[0]


DP = [(130, 20, (4,), 29, 30), (131, 30, (), 29, 30)]                         # Shoryuken: the rise, then its landing id (no input: no strength in the name)
CASES = [
    # a second use
    ([(100, 20, (8,), 20, 30), (100, 20, (8,), 20, 30)], '5MP > 5MP'),        # the same id starts over
    ([(110, 13, (4,), 18, 30), (110, 13, (4,), 18, 30), (120, 20, (8,))], '2LP > 2LP > 5HP'),   # a light chained before its let-go
    ([(110, 13, (4,), 18, 30), (111, 13, (4,), 18, 30)], '2LP > 2LP'),        # the chained light under its own id
    (DP + DP, 'Shoryuken > Shoryuken'),                               # back to the first id once the landing has let go
    ([(140, 20, (4,), 40, 50), (13, 3), (141, 20, (4,), 40, 50)], 'Tatsumaki > Tatsumaki'),   # walked in between
    ([(100, 20, (8,)), (150, 12), (100, 20, (8,)), (100, 20, (8,))], '5MP > DRC > 5MP > 5MP'),
    # one use
    ([(100, 30, (8, 14, 20))], '5MP'),                                        # three hits
    (DP, 'Shoryuken'),                                                    # its landing
    ([(130, 20, (4,), 29, 30), (131, 30, (6,), 29, 30)], 'Shoryuken'),    # a hit of its second part
    ([(140, 10, (4,), 40, 50), (141, 10, (4,), 40, 50), (140, 10, (4,), 40, 50)], 'Tatsumaki'),   # two ids taking turns before the let-go
    ([(100, 20, (), 20, 30), (100, 20, (8,), 20, 30)], '5MP'),                # the first one whiffed
]


@pytest.mark.parametrize('script, want', CASES)
def test_a_repeat_is_a_step_only_when_it_is_a_new_use(tmp_path, script, want):
    assert analyzed(tmp_path, script)['route'] == want


def test_an_older_capture_without_action_frames_stays_folded(tmp_path):
    assert analyzed(tmp_path, [(100, 20, (8,)), (100, 20, (8,))], fields=False)['route'] == '5MP'


@pytest.mark.parametrize('swing, frames, label', [(989, 11, 'Break'), (990, 12, 'Break'), (991, 13, 'Chaser'), (991, 17, 'Chaser')])
def test_kill_switch_has_two_names_and_keeps_the_rush_frame(tmp_path, swing, frames, label):
    script = [(632, 20, (9,)), (986, frames), (swing, 20, (10,)), (999, 20, (9,))]
    r = analyzed(tmp_path, script, 'Ed')
    assert r['route'].split(' > ')[-2:] == [f'Kill Switch {label} (Kill Rush~6P)', 'Psycho Blitz']
    assert (r['kill_rush_frame'], r['kill_rush_height']) == (frames, 0.0)
    hop = lambda k: 0.7 if 34 <= k <= 40 else 1.4 if k > 40 else 0.0          # the opponent was in the air at the hit before the rush
    assert analyzed(tmp_path, script, 'Ed', height=hop)['kill_rush_height'] == 0.7
    assert analyzed(tmp_path, script[1:], 'Ed')['kill_rush_height'] is None    # the rush opened the combo
    assert analyzed(tmp_path, script[:1], 'Ed')['kill_rush_frame'] is None


def test_a_whiffed_kill_switch_does_not_count_for_the_next_combo(tmp_path):
    whiffed = [(986, 11), (989, 20)]
    r = analyzed(tmp_path, whiffed + [(100, 20, (3,))], 'Ed')                  # 5MP hits 3 frames after the swing ended
    assert (r['route'], r['kill_rush_frame'], r['kill_rush_height']) == ('5MP', None, None)
    d = capture(whiffed + [(100, 20, (3,))], 'Ed'); k = d['hits'][0]['frame'] - 1
    d['frames'][k]['p1'].update(act_st_name='DAMAGE', action_id=400, action_frame=0)   # a trade: hit on the same frame
    assert CR.kill_rush(d['frames'], 'p1', 'p2', [k]) == (None, None)
    d = capture([(986, 11), (989, 20), (1, 9)] + [(999, 20, (9,))], 'Ed')
    assert CR.kill_rush(d['frames'], 'p1', 'p2', [30 + 11 + 20 + 1]) == (11, None)      # logged just after the swing, nothing else running


def test_the_two_kill_switches_read_their_own_frame_data():
    b, c = ('Kill Switch Break (Kill Rush~6P)', 'Kill Switch Chaser (Kill Rush~6P)')
    assert (MV.ref_label(b), MV.ref_label(c)) == ('Kill Rush > Kill Switch Break', 'Kill Rush > Kill Switch Chaser')
    assert (FD.lookup('Ed', b, 'block_adv', mf={})[0], FD.lookup('Ed', c, 'block_adv', mf={})[0]) == (-4, -6)


def test_folded():
    assert CR.folded('2LP > 2LP > 5HP > 2LP') == '2LP > 5HP > 2LP' and CR.folded(None) == ''


@pytest.fixture
def db(tmp_path):
    """A temp sf6.db with one made-up set of one game, its capture beside it and the route as it was stored before T-267."""
    script = CASES[1][0]
    cap = tmp_path / 'TESTCAP01.json'; cap.write_text(json.dumps(capture(script)), encoding='utf-8')
    p = str(tmp_path / 'sf6.db'); con = store.connect(p)
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char) VALUES ('T267SET', '2026-12-27', 1, 2, 'Ryu', 'Ken')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char) VALUES ('T267SET', 'TESTCAP01', 1, ?, 1, 2, 'Ryu', 'Ken')", (str(cap),))
    r = A.analyze(str(cap), 1, None)['rows'][0]
    con.execute("INSERT INTO hits (hit_id, set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, victim_char, damage, starter, hit_kind) "
                "VALUES (7, 'T267SET', 'TESTCAP01', ?, ?, 1, 2, 'Ryu', 'Ken', ?, ?, ?)", (r['round'], r['round_timer'], r['damage'], r['starter'], r['hit_kind']))
    con.execute(CR.INSERT, CR.row(7, 'T267SET', 'TESTCAP01', 1, 'Ryu', dict(r, route='2LP > 5HP')))
    con.commit(); con.close(); lock.release(p, force=True)
    yield p
    if lock.status(p): lock.release(p, force=True)


def route(db):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try: return con.execute('SELECT route FROM combo_routes').fetchall()
    finally: con.close()


def quiet(*a): pass


def test_backfill_puts_the_repeat_back_and_resumes(db, tmp_path, monkeypatch):
    c = str(tmp_path / 'cache.db')
    assert RF.read(db, None, 1, c, quiet) == dict(sets=1, games=1, missing=0, failed=0)
    assert route(db) == [('2LP > 5HP',)]                                       # reading writes nothing to sf6.db
    monkeypatch.setattr(RF, 'read_game', lambda *a: pytest.fail('read a capture again'))
    ran = []; steps = RF.TF._steps
    monkeypatch.setattr(RF.TF, '_steps', lambda *a: (ran.append(a[4]), steps(*a)))
    r = RF.write(db, None, 1, c, say=quiet)
    assert (r['sets'], r['changed'], r['routes'], r['other'], r['failed']) == (1, 1, 1, 0, []) and ran == [('lethal',)]
    assert route(db) == [('2LP > 2LP > 5HP',)]
    assert RF.write(db, None, 1, c, say=quiet)['written_before'] == 1
    r = RF.write(db, None, 1, c, again=True, say=quiet)
    assert (r['sets'], r['routes']) == (1, 0) and len(ran) == 1                # nothing changed: no step runs again


def test_backfill_leaves_any_other_difference_alone(db, tmp_path):
    con = sqlite3.connect(db); con.execute("UPDATE combo_routes SET route = '2MP > 5HP'"); con.commit(); con.close()
    r = RF.write(db, None, 1, str(tmp_path / 'cache.db'), say=quiet)
    assert (r['routes'], r['other'], r['other_sets']) == (0, 1, ['T267SET']) and route(db) == [('2MP > 5HP',)]


def test_backfill_leaves_a_set_without_its_capture(db, tmp_path):
    os.remove(tmp_path / 'TESTCAP01.json')
    assert RF.write(db, None, 1, str(tmp_path / 'cache.db'), say=quiet)['skipped'] == ['T267SET'] and route(db) == [('2LP > 5HP',)]


def test_the_review_folder_gets_the_new_text(tmp_path):
    (tmp_path / 'review').mkdir(); p = tmp_path / 'review' / 'hits.json'
    p.write_text(json.dumps([dict(game_id='G1', route='5MP'), dict(game_id='G2', route='2LP > 5HP')]), encoding='utf-8')
    assert RF.refresh_folder(str(tmp_path), {'G2': [(0, '2LP > 5HP', '2LP > 2LP > 5HP')], 'G1': [(0, 'other', 'x')]}) == 1
    assert [x['route'] for x in json.loads(p.read_text(encoding='utf-8'))] == ['5MP', '2LP > 2LP > 5HP']


def test_a_reading_of_hits_backfill_serves_both(db, tmp_path, monkeypatch):
    TF = RF.TF; other = str(tmp_path / 'hits.db'); o = TF.open_cache(other); cap = str(tmp_path / 'TESTCAP01.json')
    row = dict(zip(('round', 'round_timer', 'attacker', 'damage', 'route'), RF.read_game(cap)[0]), kd_adv=3)
    put = lambda sig: (o.execute('INSERT OR REPLACE INTO games VALUES (?, ?, ?)', ('TESTCAP01', sig, zlib.compress(pickle.dumps(dict(rows=[row], resources=[]), 4)))), o.commit())
    con = store.connect(db, readonly=True); sets = TF.plan(con); con.close()
    c = TF.open_cache(str(tmp_path / 'cache.db'))
    put('another code|1|1'); assert RF._borrow(sets, c, other) == 0
    put(TF.game_sig(TF.code_sig(), cap)); assert RF._borrow(sets, c, other) == 1
    monkeypatch.setattr(RF, 'read_game', lambda *a: pytest.fail('read a capture again'))
    c.close(); o.close()
    assert RF.write(db, None, 1, str(tmp_path / 'cache.db'), say=quiet)['routes'] == 1 and route(db) == [('2LP > 2LP > 5HP',)]


def test_pairs_by_value_when_the_rows_do_not_line_up():
    s = [(1, 1, 90, 'p1', 500, 'a'), (2, 1, 80, 'p2', 700, 'b')]
    assert RF.pair(s, [(1, 85, 'p1', 100, 'x'), (1, 80, 'p2', 700, 'c'), (1, 90, 'p1', 500, 'd')]) == [(s[0], (1, 90, 'p1', 500, 'd')), (s[1], (1, 80, 'p2', 700, 'c'))]
