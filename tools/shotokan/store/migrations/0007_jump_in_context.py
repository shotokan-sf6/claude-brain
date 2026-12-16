"""0007 (2026-12-15): jump-in context (shog via Discord, 2026-12-15).

New columns `jump_ins.context`, `context_gap`, `context_side` (schema.sql; `ensure()` adds them): what came right before
each jump, decided frame by frame from the capture by `shared_core_antiair.jump_context` (out_of_pressure, own_pressure,
knockdown, throw, neutral; see its module docstring for the windows). New counters per player in set_stats / game_stats:
`jump_ins_<code>`, `_free`, `_aa` (jumps faced) and `jumps_in_<code>`, `_free`, `_aa` (own jumps), code = outpress,
inpress, kd, throw, neutral; registry metrics `jump_faced_*_pct`, `anti_air_*_pct`, `own_jump_*_pct`, `own_jump_*_aa_pct`.

The context needs the capture frames, so the existing rows can't be filled from the database. This migration only says
how to fill them: `py tools\\defense_backfill.py history\\sf6.db --jumps --workers 8` rebuilds jump_ins and the jump-in
counters from every capture (whiff_windows untouched). Sets ingested from now on get the context from the analyzer; a set
re-ingested from analyzer output written before 2026-12-15 has NULL context and no context counters (unknown, not zero)
until the backfill runs for it (`--set KEY`). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM jump_ins WHERE context IS NULL').fetchone()[0]
    if n:
        print(f'  0007: {n} jump_ins rows have no context yet; fill them with '
              'py tools\\defense_backfill.py history\\sf6.db --jumps --workers 8 (reads every capture)')
