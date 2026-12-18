r"""0022 (2026-12-17): our own move property / frame data reference (T-114 Phase 1, shog approved and grilled 2026-12-17;
shotokan/moveframes.py, shotokan/actionids.py).

New tables move_obs (facts: per set, player, character and move id, what the captures showed of the move; the ingest step
'moveframes') and move_frames (aggregates: per patch, character and move id, one row per field; cli.py frames build). Both
come from schema.sql (`ensure()` creates them); this migration only reports. Fill them with
`py tools\cli.py frames backfill --workers N` (every capture, no re-analysis), then `py tools\cli.py frames build`
(move_frames, tools\frame_data\move_frames.json and the id map tools\frame_data\action_ids.json). The same change takes a
special's strength from the id map (T-117: Modern-control sides); stored labels change only through a re-analysis of the
sets with a Modern side (`py tools\cli.py frames modern-sets` lists them). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM sets').fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT set_key) FROM move_obs').fetchone()[0]
    if n:
        print(rf'  0022: move_obs covers {have} of {n} sets; fill it with py tools\cli.py frames backfill --workers 6, '
              r'then py tools\cli.py frames build')
