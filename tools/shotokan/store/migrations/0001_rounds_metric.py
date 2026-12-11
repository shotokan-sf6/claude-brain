"""0001 (2026-12-10): adopt the store layer.

- Add the stored counter `rounds` (rounds played) to set_stats and game_stats for every set, from games.round_winners.
  It is the one denominator for per-round metrics (shotokan/metrics.py); ingest writes it from now on.
- reviewed_at: sets from before the column existed take their ingest date (was done on every connect in shared_core_db).
"""


def _rounds(rw):
    return len([w for w in (rw or '').split(',') if w.strip()])


def up(con):
    con.execute("UPDATE sets SET reviewed_at = COALESCE(ingested_at, '2026-11-26') WHERE reviewed_at IS NULL")
    games = con.execute('SELECT g.set_key, g.replay_id, g.round_winners FROM games g').fetchall()
    per_set = {}
    for k, rid, rw in games:
        per_set[k] = per_set.get(k, 0) + _rounds(rw)
    pairs = con.execute('SELECT DISTINCT set_key, player_id FROM set_stats').fetchall()
    con.executemany("INSERT OR REPLACE INTO set_stats VALUES (?,?,'rounds',?)", [(k, p, per_set.get(k, 0)) for k, p in pairs])
    by_game = {rid: _rounds(rw) for _, rid, rw in games}
    gp = con.execute('SELECT DISTINCT set_key, replay_id, player_id, character FROM game_stats').fetchall()
    con.executemany("INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,'rounds',?)", [(k, rid, p, ch, by_game.get(rid, 0)) for k, rid, p, ch in gp])
