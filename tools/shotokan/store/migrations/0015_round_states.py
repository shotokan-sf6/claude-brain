r"""0015 (2026-12-16): the game-state timeline (T-36, shog approved 2026-12-16; design in
work\proposals\game-state-timeline.md; shotokan/timeline.py, shotokan/gamestate.py).

New table round_states (schema.sql; `ensure()` creates it) with index ix_round_states_set: one row per event (round start /
end, combo end, knockdown, wake-up, burnout start / end, super, Drive Impact, Drive spend, neutral reset) plus a tick every
60 live frames while the round timer is under 40, with both players' state (gamestate.state_at).

Everything needs the capture frames, so this migration only reports: `py tools\cli.py timeline backfill --workers 8` reads
every capture once (no re-analysis) and fills the table; `cli.py reanalyze` fills it too (ingest step 'timeline'). Sets
ingested from now on get it from the ingest step. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM games').fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT replay_id) FROM round_states').fetchone()[0]
    if n:
        print(rf'  0015: round_states covers {have} of {n} games; fill it with py tools\cli.py timeline backfill --workers 8 (reads every capture)')
