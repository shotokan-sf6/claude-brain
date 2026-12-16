r"""0008 (2026-12-16): punish starter chosen vs best available (shog via Discord, 2026-12-16; shotokan/punish.py).

New punish_windows columns (schema.sql; `ensure()` adds them): the characters (attacker_char, defender_char, so every move
shown can say whose it is: "Ryu 3HP (-18)"), adv_src and a measured adv on punished windows (margin_frame), reach_dist, the
frame-exact punish link (punish_hit_id, punish_starter, punish_damage) and the verdict columns of the ingest step 'punish'
(adv_used, adv_band, best_*, used_damage, damage_gap, starter_verdict, verdict_note). New set_stats counters pst_*.

This migration fills the characters from games (database only). The advantage, reach profile and link need the capture
frames: `py tools\cli.py punish backfill --workers 8` rebuilds punish_windows from every capture, writes
frame_data\startup_measured.json and scores every set (`punish rescore` redoes the scoring from the database alone).
Sets ingested from now on get everything from the analyzer and the ingest step. Safe to run again.
"""


def up(con):
    for col, side in (('attacker_char', 'attacker_id'), ('defender_char', 'defender_id')):
        con.execute(f'''UPDATE punish_windows SET {col} = (SELECT CASE WHEN g.p1_player_id = punish_windows.{side} THEN g.p1_char
                                                                     WHEN g.p2_player_id = punish_windows.{side} THEN g.p2_char END
                                                              FROM games g WHERE g.replay_id = punish_windows.replay_id)
                        WHERE {col} IS NULL''')
    n = con.execute("SELECT COUNT(*) FROM punish_windows WHERE result = 'punished' AND punish_hit_id IS NULL").fetchone()[0]
    if n:
        print(rf'  0008: {n} punished windows have no punish link yet; fill them with py tools\cli.py punish backfill --workers 8 (reads every capture)')
