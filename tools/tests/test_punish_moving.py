"""Punish windows after moving first (T-106, shog approved 2026-12-18; shotokan/punish.py, shotokan/approach.py) on synthetic
frame data, a synthetic movement table and a hand-built capture: a window counts 'with movement' when the movement time +
the starter's startup still fits inside the window and the reach then covers the gap; the stand-still counters stay as they
are; a raw Drive Rush needs a Drive bar; the movement table is measured from frames (walk, forward dash, raw Drive Rush)."""
import pytest

import shared_core_analyze as A
from shotokan import approach as AP
from shotokan import punish as P

CHAR = 'TestChar'           # not a real character: frame data and movement exist only in this test
P90, MAX = 1.2, 1.6         # 5MP reach_vs_move: confirmed 1.2, 'no' past (1.2 + 1.6) / 2 + 0.3 = 1.7
MOVE = {'walk': [0.05, 10], 'dash': [18, 1.3, 20],
        'rush': {'lead': 3, 'first': 18, 'travel': [0.0] * 12 + [0.1 * i for i in range(1, 21)], 'n': 20}}


@pytest.fixture
def char(monkeypatch):
    monkeypatch.setitem(A._FD, A._norm(CHAR), {'reach_vs_move': {'5MP': [P90, MAX, 6]}, 'frames': {'5MP': [5]}})
    monkeypatch.setattr(AP, '_table', {CHAR: MOVE})
    monkeypatch.setattr(P, '_lib', lambda c: [{'starter': '5MP', 'route': '5MP > Special', 'max_dist': None}] if c == CHAR else [])
    return CHAR


def test_options_walk_dash_rush(char):
    o = dict(AP.options(CHAR, 40))
    assert o[0] == 0 and o[10] == pytest.approx(0.5)                 # walking: 0.05 a frame; frame 0 is standing still
    assert o[18] == pytest.approx(1.3) and o[20] == pytest.approx(1.4)   # the dash ends on frame 18, then walk
    assert dict(AP.options(CHAR, 40, rush=True))[21] == o[21]         # 3 + 18 = 21: the rush's 0.7 is less than dash + walk 1.45
    assert dict(AP.options('Nobody', 5)) == {p: 0 for p in range(6)}  # no movement data: standing still only


def test_options_rush_only(char, monkeypatch):
    monkeypatch.setattr(AP, '_table', {CHAR: {'rush': MOVE['rush']}})
    assert dict(AP.options(CHAR, 40)) == {p: 0 for p in range(41)}    # no bar: standing still only
    r = dict(AP.options(CHAR, 40, rush=True))
    assert r[20] == 0                                                  # before lead 3 + first 18
    assert r[21] == pytest.approx(0.7) and r[34] == pytest.approx(2.0)  # travel[18], travel[31] (the last measured frame)
    assert r[40] == 0                                                  # past the measured travel: no rush option


@pytest.mark.parametrize('drive, ok', [(None, False), (0, False), (9999, False), (10000, True), (60000, True)])
def test_rush_needs_a_bar(drive, ok):
    assert AP.drive_ok(drive) is ok


def test_reaches_moving_fits_or_not(char):
    conf, far = P.reach(CHAR, '5MP', [])
    flat = [2.4] * 40                                                 # attacker parked 2.4 units away (1.2 squares)
    assert P.reaches(flat, 5, 30, conf, far) == 'no'                  # stand-still: out of reach
    opts = AP.options(CHAR, 30)
    # -30: press by frame 25 (hit on 29): dash 18f + walk 7f = 1.65 units: 2.4 - 1.65 = 0.75 <= 1.3 -> yes
    assert P.reaches_moving(flat, 5, 30, conf, far, opts) == 'yes'
    # -10: 5 walk frames at most before a 5f starter (hit on frame 9): 2.4 - 0.25 = 2.15 > 1.7 -> still no
    assert P.reaches_moving(flat, 5, 10, conf, far, AP.options(CHAR, 10)) == 'no'
    # standing still is one of the options: never stricter than reaches()
    for d in (0.5, 1.25, 1.5, 1.8, 3.0):
        still = P.reaches([d] * 12, 5, 12, conf, far)
        mv = P.reaches_moving([d] * 12, 5, 12, conf, far, AP.options(CHAR, 12))
        assert ['no', 'unknown', 'yes'].index(mv) >= ['no', 'unknown', 'yes'].index(still)


def _w(adv, dist, drive=None, result='walked', range_='mid', pid=1):
    return dict(defender_id=pid, range=range_, result=result, check_note='ok', adv=adv, wiki_adv=None, defender_char=CHAR,
                reach_dist=[dist] * 40, defender_drive=drive)


def test_window_reach_rush_only_with_a_bar(char, monkeypatch):
    monkeypatch.setattr(AP, '_table', {CHAR: {'rush': MOVE['rush']}})    # no walk or dash: only the rush closes distance
    w = _w(-30, 2.2)
    assert P.window_reach(w) == 'no' and P.window_reach(w, moving=True) == 'no'   # no Drive known: no rush
    w['defender_drive'] = 10000
    # rush: press on frame 3 + 22 = 25 (travel 1.1), 5MP hits on frame 29 <= 29: 2.2 - 1.1 = 1.1 <= 1.3 -> yes
    assert P.window_reach(w, moving=True) == 'yes' and P.window_reach(w) == 'no'
    w['defender_drive'] = 0                                            # burnt out
    assert P.window_reach(w, moving=True) == 'no'


def test_window_counts_keep_stand_still_and_add_mv(char):
    ws = [_w(-30, 2.4),                                    # unpunished, only reachable after moving: counted with movement only
          _w(-6, 2.4),                                     # unpunished, out of reach either way: counted in neither
          _w(-8, 1.0),                                     # unpunished, in reach standing: counted in both
          dict(_w(-12, 2.6), result='punished'),           # punished: always counted
          dict(_w(-30, 1.0), check_note='wiki disagrees (wiki -2)'),
          _w(-30, 2.4, pid=2)]
    m = P.window_counts(ws, 1)
    assert (m['punish_windows_mid'], m['punishes_landed_mid']) == (2, 1)          # stand-still: as before T-106
    assert (m['punish_windows_mid_mv'], m['punishes_landed_mid_mv']) == (3, 1)
    assert m['punish_windows_close'] == m['punish_windows_close_mv'] == 0
    # the analyzer's window shape (shared_core_db.set_stats): defender name, 'check'
    rows = [dict({k: v for k, v in x.items() if k not in ('defender_id', 'check_note')}, defender='A' if x['defender_id'] == 1 else 'B',
                 check=x['check_note']) for x in ws]
    assert P.window_counts(rows, 'A') == m


def test_recount_writes_mv_twins(char, tiny_db):
    import json
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'Move-Test-A'), (2, '900000002', 'Move-Test-B')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S1')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES ('S1', 'R1', 1, 1, 2, ?, ?)", (CHAR, CHAR))
    for adv, d, res in ((-30, 2.4, 'held / walked'), (-8, 1.0, 'held / walked'), (-12, 1.0, 'punished')):
        con.execute("INSERT INTO punish_windows (set_key, replay_id, defender_id, attacker_id, range, result, check_note, adv, reach_dist, defender_char) "
                    "VALUES ('S1', 'R1', 1, 2, 'mid', ?, 'ok', ?, ?, ?)", (res, adv, json.dumps([d] * 40), CHAR))
    for k in P.PW_KEYS:
        con.execute("INSERT INTO set_stats VALUES ('S1', 1, ?, 0)", (k,))
        con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('S1', 'R1', 1, ?, ?, 0)", (CHAR, k))
    tot = P.recount(con, 'S1')
    ss = dict(con.execute("SELECT metric, value FROM set_stats WHERE set_key = 'S1' AND player_id = 1"))
    assert ss['punish_windows_mid'] == 2 and ss['punish_windows_mid_mv'] == 3 and ss['punishes_landed_mid_mv'] == 1
    gs = dict(con.execute("SELECT metric, value FROM game_stats WHERE replay_id = 'R1' AND player_id = 1"))
    assert gs['punish_windows_mid_mv'] == 3 and gs['punishes_landed_mid'] == 1
    assert tot['punish_windows_mid_mv'] == (0, 3)
    # rescore passes stored=True: the reach columns store() just wrote are used, NULL ones worked out
    con.execute("UPDATE punish_windows SET reach_still = 'no', reach_moving = 'no' WHERE adv = -30")
    assert P.recount(con, 'S1', stored=True)['punish_windows_mid_mv'] == (3, 2)
    assert P.recount(con, 'S1')['punish_windows_mid_mv'] == (2, 3)   # default: worked out again


def test_registry_has_both():
    from shotokan.metrics import ALL
    by = {m.key: m for m in ALL}
    assert by['mid_punish_pct'].den == 'punish_windows_mid' and 'stand-still' in by['mid_punish_pct'].label
    assert by['mid_punish_mv_pct'].num == 'punishes_landed_mid_mv' and by['mid_punish_mv_pct'].den == 'punish_windows_mid_mv'
    assert by['close_punish_mv_pct'].den == 'punish_windows_close_mv' and 'with movement' in by['close_punish_mv_pct'].label


# ---- measuring the table from frames ----------------------------------------------------------------------------------------

NAMES = {'0001': 'BAS_STD', '0002': 'BAS_FORWARD', '0003': 'BAS_DASH_F', '0004': 'DPA_STD_START', '0005': 'ATK_CTA_DASH',
         '0006': 'ATK_5MP'}
ST = {1: 'STAND', 2: 'WALK', 3: 'DASH', 4: 'PARRY', 5: 'SPECIAL', 6: 'ATCK'}


def _capture():
    """p1 walks 40 frames at 0.04, stands, dashes 16 frames for 1.2 units, stands, parries 4 frames, Drive Rushes 20 frames
    (still for 10, then 0.1 a frame) into 5MP. p2 stands far away at x = 20."""
    seq = [(2, 0.04)] * 40 + [(1, 0)] * 5 + [(3, 1.2 / 16)] * 16 + [(1, 0)] * 5 + [(4, 0)] * 4 + [(5, 0)] * 10 + [(5, 0.1)] * 10 + [(6, 0)] * 6
    fr, x, prev, af = [], 0.0, None, 0
    for i, (aid, dx) in enumerate(seq):
        af = af + 1 if aid == prev else 0
        prev = aid
        x += dx
        p1 = dict(action_id=aid, act_st_name=ST[aid], action_frame=af, posX=round(x, 4), posY=0, hitstun=0, blockstun=0, drive=60000)
        p2 = dict(action_id=1, act_st_name='STAND', action_frame=i, posX=20.0, posY=0, hitstun=0, blockstun=0, drive=60000)
        fr.append(dict(i=i, fight_st=4, round=0, round_timer=99, p1=p1, p2=p2))
    return {'frames': fr}


def test_samples_and_calibrate():
    d = _capture()
    smp = AP.samples(d, {'p1': CHAR, 'p2': 'Other'}, {'p1': NAMES, 'p2': NAMES})
    assert smp['walk'] == [(CHAR, pytest.approx(0.04))]
    assert smp['dash'] == [(CHAR, 16, pytest.approx(1.2 - 1.2 / 16, abs=1e-3))]   # first to last dash frame
    (ch, lead, first, travel), = smp['rush']
    assert (ch, lead, first) == (CHAR, 4, 20) and travel[9] == 0 and travel[19] == pytest.approx(1.0)
    cal = AP.calibrate({k: v * AP.MIN_N for k, v in smp.items()})
    assert cal[CHAR]['dash'][:2] == [16, pytest.approx(1.125, abs=1e-3)]
    assert cal[CHAR]['rush']['lead'] == 4 and cal[CHAR]['rush']['first'] == 20 and len(cal[CHAR]['rush']['travel']) == 20
    assert 'dash' not in AP.calibrate(smp).get(CHAR, {})              # one dash: under MIN_N
    short = dict(smp, dash=smp['dash'] * AP.MIN_N + [(CHAR, 5, 0.3)] * 20)   # 5-frame runs under the dash's name
    assert AP.calibrate(short)[CHAR]['dash'] == [16, pytest.approx(1.125, abs=1e-3), AP.MIN_N]
