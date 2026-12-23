"""T-181 (2026-12-22, grill Q5 / Q6): the economy counters (ingest step 'economy', shotokan/economy.py) behind the registry
metrics the MR bands page used to compute by itself, and metric_defs.internal.

Each test would have failed on the old code: shotokan.economy, the 'economy' step, the counter-backed metrics (they were kind
'value' with no num / den) and the metric_defs.internal column did not exist. Synthetic players only.
"""
import pytest

from shotokan import economy as E
from shotokan import metrics as M
from shotokan.review import ingest


def _db(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO player_names (player_id, name) VALUES (1, 'P1-Old')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S1')")
    # game 1: P1-Test wins R1, the old name wins R2 (Rule 7: matched by past name), P2-Test wins R3; game 2: P2-Test wins both
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char, round_winners) VALUES "
                "('S1', 'R1', 1, 1, 2, 'Cammy', 'Ryu', 'P1-Test, P1-Old, P2-Test'), ('S1', 'R2', 2, 2, 1, 'Ryu', 'Cammy', 'P2-Test, P2-Test')")
    res = ("INSERT INTO resources (set_key, replay_id, round, player_id, drive_total, od_specials, super_bars, loss_block, gain_block, super_end) "
           "VALUES ('S1', ?, ?, ?, ?, ?, ?, ?, ?, ?)")
    for row in (('R1', 1, 1, 2.0, 1.0, 1.0, 0.5, 0.25, 0.0), ('R1', 1, 2, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0),
                ('R1', 2, 1, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0), ('R1', 2, 2, 3.0, 2.0, 0.0, 1.0, 0.0, 3.0),    # P2 lost holding 3 bars
                ('R1', 3, 1, 0.0, 0.0, 0.0, 0.0, 0.0, 3.0), ('R1', 3, 2, 0.0, 0.0, 2.0, 0.0, 0.0, 0.0),    # P1 lost holding 3 bars
                ('R2', 1, 1, 1.0, 1.0, 0.0, 0.0, 0.0, 1.0),                                                # P1 lost with 1 bar
                ('R2', 2, 2, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0)):                                               # P1 has no row: unknown
        con.execute(res, row)
    hit = "INSERT INTO hits (set_key, replay_id, round, attacker_id, victim_id, situation, damage) VALUES ('S1', ?, 1, ?, ?, ?, ?)"
    for row in (('R1', 1, 2, 'neutral', 1000), ('R1', 1, 2, 'oki', 2000), ('R2', 1, 2, 'pressure', 500), ('R2', 1, 2, 'defense', 500),
                ('R1', 2, 1, 'punish', 3000)):
        con.execute(hit, row)
    gs = "INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('S1', ?, ?, ?, 'decision_presses', ?)"
    for row in (('R1', 1, 'Cammy', 30), ('R1', 2, 'Ryu', 10), ('R2', 1, 'Cammy', 20), ('R2', 2, 'Ryu', 20)):
        con.execute(gs, row)
    con.executemany("INSERT INTO set_stats (set_key, player_id, metric, value) VALUES ('S1', ?, 'decision_presses', ?)", [(1, 50), (2, 30)])


def _ss(con, pid):
    return {m: v for m, v in con.execute("SELECT metric, value FROM set_stats WHERE set_key = 'S1' AND player_id = ?", (pid,))}


def test_store_writes_the_counters(tiny_db):
    con, _ = tiny_db
    _db(con)
    E.store(con, 'S1')
    p1, p2 = _ss(con, 1), _ss(con, 2)
    assert p1['econ_drive_spent'] == 4.0 and p1['econ_od_bars'] == 2.0 and p1['econ_super_spent'] == 1.0
    assert p1['econ_drive_lost_block'] == 0.5 and p1['econ_drive_gain_block'] == 0.25
    # rounds lost from the round results (not the last hit): P1 lost G1 R3 (3 bars) and G2 R1 (1 bar); G2 R2 has no P1 row
    assert (p1['econ_rounds_lost'], p1['econ_lost_full_super']) == (2, 1)
    assert (p2['econ_rounds_lost'], p2['econ_lost_full_super']) == (2, 1)   # G1 R1 (1 bar) and G1 R2 (3 bars)
    assert p1['set_decision_presses'] == 80 and p2['set_decision_presses'] == 80
    assert p1['econ_dealt_all'] == 4000 and p1['econ_dealt: neutral'] == 1000 and p1['econ_dealt: oki'] == 2000
    assert p1['econ_dealt: pressure'] == 500 and p1['econ_dealt: punish'] == 0
    g = dict(con.execute("SELECT metric, value FROM game_stats WHERE replay_id = 'R2' AND player_id = 1 AND metric LIKE 'econ%'"))
    assert g['econ_drive_spent'] == 1.0 and g['econ_rounds_lost'] == 1
    E.store(con, 'S1')   # idempotent
    assert _ss(con, 1) == p1


def test_registry_pools_the_counters(tiny_db):
    con, _ = tiny_db
    _db(con)
    E.store(con, 'S1')
    t = M.pooled([_ss(con, 1)])
    t['rounds'] = 5
    assert M.compute('press_share', t) == pytest.approx(100 * 50 / 80)
    assert M.compute('drive_spent_pr', t) == pytest.approx(0.8)
    assert M.compute('lost_round_full_super', t) == pytest.approx(50.0)
    assert M.compute('dealt_oki', t) == pytest.approx(50.0)
    assert M.get('press_share_pct').key == 'press_share' and M.get('drive_bars_spent').key == 'drive_spent_pr'
    for k in ('press_share', 'drive_spent_pr', 'od_pr', 'drive_lost_block_pr', 'drive_gain_block_pr', 'super_pr', 'lost_round_full_super',
              'dealt_neutral', 'dealt_pressure', 'dealt_oki', 'dealt_punish'):
        assert M.get(k).kind in ('count', 'rate') and M.get(k).num, k   # were 'value' metrics with no counters (Rule 3)


def test_economy_is_an_ingest_step():
    names = [s[0] for s in ingest.STEPS]
    assert 'economy' in names and names.index('economy') < names.index('commit')
    assert 'economy' not in ingest.OWN_CONNECTION


def test_metric_defs_internal_flag(tiny_db):
    con, _ = tiny_db
    flags = dict(con.execute('SELECT key, internal FROM metric_defs'))
    assert flags and {k for k, v in flags.items() if v} == set(M.INTERNAL)
    assert flags['throws'] == 0
