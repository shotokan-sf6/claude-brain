r"""0024 (2026-12-18): frame data, one normal value per move (T-128, shog approved after a full grill 2026-12-18;
shotokan/moveframes.py).

New column move_frames.varies (schema.sql; `ensure()` adds it): 'height' for an air normal (its advantage is a range),
'spacing' for a special whose clean samples spread over more than 2 frames (the typical value and the best case). The
meaning of block_adv / hit_adv changes: the normal value is a clean hit on the move's first active frame (meaty, counter
hit, punish counter, Drive Rush and burnt-out samples never stand in for it; under 3 such samples it is 'few samples').
New fields active (from the meaty spread), recovery / recovery_whiff, total_whiff (whiffs that ran to their let-go), and
internal ones (the best meaty, the hit effects); new move_obs kinds run / sp / air / fx.

Stored rows change only by re-reading the captures, so this migration only reports: run
`py tools\cli.py frames backfill --workers 6`, then `py tools\cli.py frames build`. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(DISTINCT set_key) FROM move_obs').fetchone()[0]
    old = con.execute("SELECT COUNT(*) FROM move_obs WHERE obs NOT LIKE '%\"run\"%'").fetchone()[0]
    if n:
        print(rf'  0024: {old} move_obs rows predate T-128 (no run / sp / air / fx samples) over {n} sets; run '
              r'py tools\cli.py frames backfill --workers 6, then py tools\cli.py frames build')
