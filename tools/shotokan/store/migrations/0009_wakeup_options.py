r"""0009 (2026-12-16): wake-up options and their EV, backdash, instant air options (shog approved, relayed by shotokan-discord;
shotokan/wakeup.py, shotokan/invuln.py).

New columns (schema.sql; `ensure()` adds them): timings recovery / throw_inv / air_delay, after_block recovery / throw_inv,
wake_ups def_option, def_move, def_frames, air_delay, air_result, def_recovery, def_throw_inv, ev_dealt, ev_taken, ev_drive,
ev_super, ev_burnout, ev_cost, ev_net; index ix_wake_ups_def. New set_stats counters wev_* (sparse), wake_up_backdash,
after_block_backdash, wake_up_air.

Everything needs the capture frames, so this migration only reports: `py tools\cli.py wakeup backfill --workers 8` reads
every capture once (no re-analysis), rebuilds wake_ups with the option columns, updates the timings / after_block rows whose
first action is a backdash or an air option, and recounts their counters. Sets ingested from now on get it all from the
analyzer and the ingest step 'reversal'. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM wake_ups WHERE def_option IS NULL').fetchone()[0]
    if n:
        print(rf'  0009: {n} wake_ups rows have no wake-up option yet; fill them with py tools\cli.py wakeup backfill --workers 8 (reads every capture)')
