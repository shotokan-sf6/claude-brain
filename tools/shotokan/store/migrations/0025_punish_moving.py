r"""0025 (2026-12-18): punish windows after moving first (T-106, shog approved 2026-12-18; shotokan/punish.py, approach.py).

New punish_windows columns (schema.sql; `ensure()` adds them): defender_drive (the defender's Drive on the first free frame,
from the capture: a raw Drive Rush in needs a bar), reach_still / reach_moving (the punish step's reach check from where the
defender stood and after walking, dashing or Drive Rushing in). New set_stats / game_stats counters punish_windows_close_mv,
punish_windows_mid_mv, punishes_landed_close_mv, punishes_landed_mid_mv beside the stand-still ones (registry
close_punish_mv_pct, mid_punish_mv_pct).

defender_drive needs the capture frames and the movement table is measured from the captures, so this migration only
reports: run `py tools\cli.py punish backfill --workers 8` (rebuilds punish_windows, writes frame_data\startup_measured.json
and frame_data\movement_measured.json, then rescores every set and writes the counters). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM punish_windows WHERE defender_drive IS NULL').fetchone()[0]
    if n:
        print(rf'  0025: {n} punish windows have no defender_drive yet (the with-movement check leaves the Drive Rush in out); run '
              r'py tools\cli.py punish backfill --workers 8')
