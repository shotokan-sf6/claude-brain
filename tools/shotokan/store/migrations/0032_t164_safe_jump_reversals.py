r"""0032 (2026-12-21, T-163 / T-164): defender-aware safe-jump numbers, and the back dash out of the hit states.

New knockdowns columns (schema.sql; `ensure()` adds them): def_drive_w, def_super_w, def_burnout_w, def_stock_w (the
defender's resources on the wake-up frame, Lily's counted Condor Wind stocks), rev_move / rev_startup (the fastest reversal
the defender could use against a jump-in, shotokan/wakerev.py) and sj_magic (the jumper's number against it:
sj_need - (rev_startup - 5)). The resources need the capture frames, and T-163 changes the knockdown hit search
(safejump.py) and the exchanges / neutral resets of round_states (timeline.py: the back dash, capture state NOKI, is no
longer a hit state), so this migration only reports: run `py tools\cli.py timeline backfill --workers 8` and
`py tools\cli.py safejump backfill --workers 8` (every capture; the safe-jump one also remeasures
safejump_calibration.json and rewrites the sj_* / sjd_* counters). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM knockdowns WHERE sj_magic IS NULL AND sj_need IS NOT NULL').fetchone()[0]
    if n:
        print(rf'  0032: {n} knockdowns have no defender-aware number yet; run py tools\cli.py timeline backfill --workers 8 '
              r'and py tools\cli.py safejump backfill --workers 8')
