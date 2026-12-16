r"""0012 (2026-12-16): the safe-jump check on oki (shog approved via Discord; spec in work\proposals\concept-ideas.md, "Safe-jump
check on oki", its update bullets and the final numbers; shotokan/safejump.py).

New table knockdowns (schema.sql; `ensure()` creates it) with indexes ix_knockdowns_set / _att / _def / _wake, and new
set_stats / game_stats counters sj_* (the attacker: oki choices, safe jumps when available, the safe-jump outcome mix,
landing advantage, Drive taken, empty-jump baits) and sjd_* (the defender: safe jumps faced, perfect parries, empty jumps
parried).

Everything needs the capture frames, so this migration only reports: `py tools\cli.py safejump backfill --workers 8` reads
every capture once (no re-analysis), measures the air-attack active windows, oki-jump reach and walk speeds into
tools\safejump_calibration.json, and fills the table and the counters. Sets ingested from now on get them from the ingest
step 'safejump' (after 'reversal', which writes wake_ups). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM games').fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT replay_id) FROM knockdowns').fetchone()[0]
    if n:
        print(rf'  0012: knockdowns covers {have} of {n} games; fill it with py tools\cli.py safejump backfill --workers 8 (reads every capture)')
