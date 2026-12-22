r"""0031 (2026-12-21, T-162): Drive Impact context and outcome, one row per Drive Impact (shotokan/driveimpact.py).

New table drive_impact_events (schema.sql; `ensure()` creates it) with index ix_drive_impact_events_set, and the set_stats /
game_stats counters dix_* (per context: count, landed, net damage; cold neutral, reads, likely reactions; Drive Impacts on a
burnt-out opponent), dinf_* (near-free chances and the ones taken) and dic_* (poker chances per class of the opponent's
action: shown, taken, net) behind the registry's group Drive metrics.

Everything needs the capture frames, so this migration only reports: `py tools\cli.py driveimpact backfill --workers 8`
reads every capture once (no re-analysis) and fills the table and the counters. Sets ingested from now on get them from
the ingest step 'driveimpact'. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM games').fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT replay_id) FROM drive_impact_events').fetchone()[0]
    if n:
        print(rf'  T-162: drive_impact_events has rows from {have} of {n} games (games without a Drive Impact have none); fill it with py tools\cli.py driveimpact backfill --workers 8 (reads every capture)')
