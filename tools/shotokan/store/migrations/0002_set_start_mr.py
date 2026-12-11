"""0002 (2026-12-10): refill sets.opp_mr_start (and a missing focus_mr_start) from game 1's MR.

Until 2026-12-10 ingest set opp_mr_start only for ranked sets (shared_core_db.mr_changes), so the 2026-12-09 re-ingest of
every set erased it on custom-room and casual sets (1,663 of 1,861 empty). The MR bands (mr_band_gaps.py, the report
`bands` section) read it, and the <=1600 band shrank to 23 players. games.p1_mr / p2_mr of the set's first game agree
with every value that survived (1,384 of 1,384). mr_changes now fills it for every set on ingest.
"""


def up(con):
    rows = con.execute("""SELECT s.set_key, s.focus_player_id, s.opp_player_id, g.p1_player_id, g.p1_mr, g.p2_mr
                          FROM sets s JOIN games g ON g.set_key = s.set_key
                          AND g.game_no = (SELECT MIN(game_no) FROM games WHERE set_key = s.set_key)""").fetchall()
    for k, f, o, p1, m1, m2 in rows:
        mf, mo = (m1, m2) if p1 == f else (m2, m1)
        con.execute('UPDATE sets SET opp_mr_start = ?, focus_mr_start = COALESCE(NULLIF(focus_mr_start, 0), ?) WHERE set_key = ?',
                    (mo if mo and mo > 0 else None, mf if mf and mf > 0 else None, k))
