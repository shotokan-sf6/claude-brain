r"""0010 (2026-12-16): burnout events (shog, via Discord; spec in work\proposals\concept-ideas.md, "Burnout events and a
game-state timeline", part 1; shotokan/burnout.py, shotokan/gamestate.py).

New table burnout_events (schema.sql; `ensure()` creates it) with indexes ix_burnout_events_set / _player, and new
set_stats / game_stats counters bo_* (burnouts by cause, rounds lost after a burnout with a health lead, damage, chip,
Drive Impact stuns, seconds).

Everything needs the capture frames, so this migration only reports: `py tools\cli.py burnout backfill --workers 8` reads
every capture once (no re-analysis) and fills the table and the counters. Sets ingested from now on get them from the
ingest step 'burnout'. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM games').fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT replay_id) FROM burnout_events').fetchone()[0]
    if n:
        print(rf'  0010: burnout_events covers {have} of {n} games; fill it with py tools\cli.py burnout backfill --workers 8 (reads every capture)')
