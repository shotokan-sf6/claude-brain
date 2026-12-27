r"""0039 (2026-12-27, T-266): hits.kd_busy and knockdowns.kd_busy.

`ensure()` adds the two columns from schema.sql before this runs; they stay NULL, which counts as "not busy", until
`py tools\cli.py hits backfill` has read the captures. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM knockdowns WHERE kd_busy IS NOT NULL').fetchone()[0]
    print(f'  T-266: {n} knockdowns marked; the rest at the next `hits backfill`')
