"""0003 (2026-12-10): Drive Impact counters for every set and game.

drive_impacts (pressed: usage, else Drive spent on Drive Impact in resources), drive_impact_hits / drive_impact_damage
(Drive Impacts that started a combo), drive_impact_reactions (those that beat the opponent's Drive Impact),
drive_impact_beaten / drive_impact_beaten_damage (hit while in a Drive Impact) and drive_impact_net_damage. Ingest writes
them from now on with the same functions (shared_core_db.drive_impact_stats and drive_impact_counts); the metrics are in
shotokan/metrics.py (group Drive). Safe to run again: it replaces the rows.
"""
import collections


def up(con):
    import shared_core_db as D
    rows = collections.defaultdict(list)
    for k, rid, rnd, t, a, v, st, vm, dmg in con.execute("""SELECT set_key, replay_id, round, round_timer, attacker_id, victim_id, starter,
                                                            victim_move, damage FROM hits WHERE starter = 'Drive Impact' OR victim_move = 'Drive Impact'"""):
        h = dict(game_id=rid, round=rnd, round_timer=t, starter=st, victim_move=vm, damage=dmg or 0)
        rows[(k, rid, 'by', a)].append(h); rows[(k, rid, 'on', v)].append(h)
    sets = con.execute('SELECT DISTINCT set_key, player_id FROM set_stats').fetchall()
    games = con.execute('SELECT DISTINCT set_key, replay_id, player_id, character FROM game_stats').fetchall()
    per_set = collections.defaultdict(list)
    for k, rid, p, ch in games:
        mine, took = rows.get((k, rid, 'by', p), []), rows.get((k, rid, 'on', p), [])
        per_set[(k, p, 'by')] += mine; per_set[(k, p, 'on')] += took
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)',
                        [(k, rid, p, ch, a, b) for a, b in D.drive_impact_stats(mine, took).items()])
    for k, p in sets:
        con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)',
                        [(k, p, a, b) for a, b in D.drive_impact_stats(per_set[(k, p, 'by')], per_set[(k, p, 'on')]).items()])
    for (k,) in con.execute('SELECT set_key FROM sets').fetchall():
        D.drive_impact_counts(con, k)
