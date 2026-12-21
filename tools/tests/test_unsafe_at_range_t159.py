"""T-159 (2026-12-20, safe by spacing): the attacker's side of the block punish windows. Of a player's blocked moves at -5
or worse within close or mid range, the share that ended at range (range 'mid', the line the mid punish windows use, one
classification for both sides) and how often those got punished. Internal metrics (not on the site, not in report group
tables), written by the ingest's set_stats, by punish.recount and by the migration's backfill.

Each test would have failed on the old code: punish.attacker_counts / write_attacker, the set_stats counters, the registry
metrics and the INTERNAL entries did not exist. Synthetic players only.
"""
import importlib.util
import json

import pytest

import shared_core_db as D
from shotokan import metrics as M
from shotokan import punish as P
from shotokan import store


def _w(att=1, rg='mid', res='held / walked', note='ok', reach='no'):
    return dict(attacker_id=att, defender_id=3 - att, range=rg, result=res, check_note=note, reach_still=reach, reach_moving=reach)


def test_attacker_counts_use_the_mid_line_and_keep_out_of_reach_windows():
    ws = [_w(rg='close', res='punished'), _w(rg='close'),
          _w(rg='mid', res='punished'), _w(rg='mid'), _w(rg='mid', reach='no'),   # out of reach still counts: the spacing worked
          _w(rg='far'),                                                           # not a block punish at all
          _w(rg='mid', note='wiki disagrees (wiki -2)'),                          # measurement doubt: out, as window_counts
          _w(att=2, rg='mid')]                                                    # the other player's move
    assert P.attacker_counts(ws, 1) == dict(unsafe_blocked=5, unsafe_at_range=3, unsafe_at_range_punished=1)
    assert P.attacker_counts(ws, 2) == dict(unsafe_blocked=1, unsafe_at_range=1, unsafe_at_range_punished=0)
    assert P.attacker_counts([], 1) == dict(unsafe_blocked=0, unsafe_at_range=0, unsafe_at_range_punished=0)


def test_attacker_counts_read_the_analyzer_shape():
    ws = [_w(rg='close'), _w(rg='mid', res='punished'), _w(rg='mid', note='wiki disagrees (wiki -1)')]
    rows = [dict(attacker='A', defender='B', range=w['range'], result=w['result'], check=w['check_note']) for w in ws]
    assert P.attacker_counts(rows, 'A') == P.attacker_counts(ws, 1) == dict(unsafe_blocked=2, unsafe_at_range=1, unsafe_at_range_punished=1)


def test_ingest_set_stats_carry_the_attacker_counters():
    """shared_core_db.set_stats (the ingest's 'set' step) writes them per player, from the analyzer's windows."""
    pw = [dict(game_id='R1', defender='Def-Test', attacker='Att-Test', range='mid', result='punished', check='ok', adv=-10,
               wiki_adv=None, reach_dist=[2.0] * 30, defender_char='Ryu', attacker_char='Cammy'),
          dict(game_id='R1', defender='Def-Test', attacker='Att-Test', range='close', result='punished', check='ok', adv=-10,
               wiki_adv=None, reach_dist=[1.0] * 30, defender_char='Ryu', attacker_char='Cammy')]
    m = D.set_stats([], [], [], [{'round_winners': 'Att-Test, Def-Test', 'game_id': 'R1'}], {'Att-Test': 1, 'Def-Test': 2}, pwin=pw)
    assert (m[1]['unsafe_blocked'], m[1]['unsafe_at_range'], m[1]['unsafe_at_range_punished']) == (2, 1, 1)
    assert (m[2]['unsafe_blocked'], m[2]['punish_windows_close']) == (0, 1)


def _filled(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'Att-Test'), (2, '900000002', 'Def-Test')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S1'), ('S2')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES "
                "('S1', 'R1', 1, 1, 2, 'Cammy', 'Ryu'), ('S1', 'R2', 2, 1, 2, 'Cammy', 'Ryu'), ('S2', 'R3', 1, 1, 2, 'Cammy', 'Ryu')")
    for rid, rg, res in (('R1', 'mid', 'punished'), ('R1', 'mid', 'held / walked'), ('R1', 'close', 'punished'), ('R2', 'mid', 'jumped'),
                         ('R2', 'far', 'held / walked'), ('R3', 'mid', 'held / walked')):
        con.execute("INSERT INTO punish_windows (set_key, replay_id, defender_id, attacker_id, range, result, check_note, adv, reach_dist) "
                    "VALUES (?, ?, 2, 1, ?, ?, 'ok', -12, ?)", ('S2' if rid == 'R3' else 'S1', rid, rg, res, json.dumps([1.0] * 30)))
    for p in (1, 2):   # S1 counted its windows (punish_windows_close rows); S2 did not (no counters, so none are added)
        con.execute("INSERT INTO set_stats VALUES ('S1', ?, 'punish_windows_close', 0)", (p,))
        for rid in ('R1', 'R2'):
            con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('S1', ?, ?, 'X', 'punish_windows_close', 0)", (rid, p))


def _stats(con, table='set_stats', where="set_key = 'S1'"):
    return {(r[0], r[1]): r[2] for r in con.execute(f"SELECT player_id, metric, value FROM {table} WHERE {where} AND metric LIKE 'unsafe%'")}


def test_write_attacker_beside_the_counted_windows(tiny_db):
    con, _ = tiny_db
    _filled(con)
    tot = P.write_attacker(con)
    s = _stats(con)
    assert (s[(1, 'unsafe_blocked')], s[(1, 'unsafe_at_range')], s[(1, 'unsafe_at_range_punished')]) == (4, 3, 1)
    assert s[(2, 'unsafe_blocked')] == 0
    assert _stats(con, where="set_key = 'S2'") == {}                      # no punish_windows_close row: left alone
    g1, g2 = _stats(con, 'game_stats', "replay_id = 'R1'"), _stats(con, 'game_stats', "replay_id = 'R2'")
    assert (g1[(1, 'unsafe_blocked')], g1[(1, 'unsafe_at_range')], g2[(1, 'unsafe_at_range')], g2[(1, 'unsafe_blocked')]) == (3, 2, 1, 1)
    assert tot == dict(unsafe_blocked=4, unsafe_at_range=3, unsafe_at_range_punished=1)
    assert P.write_attacker(con, 'S1') == tot and _stats(con) == s       # one set, again: same values (INSERT OR REPLACE)


def test_recount_rewrites_the_attacker_side(tiny_db):
    con, _ = tiny_db
    _filled(con)
    for k in P.PW_KEYS:
        con.execute("INSERT OR REPLACE INTO set_stats VALUES ('S1', 2, ?, 0)", (k,))
    P.recount(con, 'S1')
    assert _stats(con)[(1, 'unsafe_at_range')] == 3
    con.execute("UPDATE punish_windows SET range = 'close' WHERE replay_id = 'R2'")   # a backfill rebuilt the rows
    P.recount(con, 'S1')
    assert _stats(con)[(1, 'unsafe_at_range')] == 2


def test_migration_backfills(tiny_db):
    con, _ = tiny_db
    _filled(con)
    p = next(x for v, n, x in store.migrations() if 'unsafe_range_lights' in n)
    spec = importlib.util.spec_from_file_location('m', p); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    mod.up(con)
    assert _stats(con)[(1, 'unsafe_blocked')] == 4
    assert con.execute("SELECT COUNT(*) FROM set_stats WHERE metric = 'lights_thrown'").fetchone()[0] == 4   # 2 players x 2 sets


def test_registry_metrics_pooled_and_internal():
    a, b = M.get('unsafe_at_range_pct'), M.get('unsafe_at_range_punished_pct')
    assert (a.kind, a.num, a.den, a.group, a.better) == ('rate', 'unsafe_at_range', 'unsafe_blocked', 'Offense', None)
    assert (b.kind, b.num, b.den, b.better) == ('rate', 'unsafe_at_range_punished', 'unsafe_at_range', 'lower')
    # pooled, not a mean of set rates: 1 of 2 and 3 of 6 -> 4 of 8 = 50%
    t = M.pooled([dict(unsafe_at_range=1, unsafe_blocked=2), dict(unsafe_at_range=3, unsafe_blocked=6)])
    assert M.compute(a, t) == 50.0
    assert {'unsafe_blocked', 'unsafe_at_range', 'unsafe_at_range_pct', 'unsafe_at_range_punished_pct'} <= M.INTERNAL
    assert all('Internal (T-159' in M.get(k).meaning for k in ('unsafe_blocked', 'unsafe_at_range', 'unsafe_at_range_pct', 'unsafe_at_range_punished_pct'))
    assert not any('shog' in s for k in M.INTERNAL for s in (M.get(k).label, M.get(k).meaning))   # the publish leak check


def test_group_tables_leave_them_out(monkeypatch):
    """Report metric tables by group skip INTERNAL metrics (sections.metric_table, T-158's rule)."""
    from shotokan.reports import sections as S
    monkeypatch.setattr(S, 'group_rows', lambda ctx, c: [])
    monkeypatch.setattr(S, 'label', lambda ctx, c: c)
    text = repr(S.metric_table({}, group='Offense', columns=('player',)))
    assert 'Own unsafe moves left at range' not in text
    assert 'Lights thrown' not in repr(S.metric_table({}, group='Defense', columns=('player',)))
