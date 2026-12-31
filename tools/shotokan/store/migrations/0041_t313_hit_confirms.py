r"""T-313 (2026-12-31): hit confirm windows and the hit confirm numbers.

New tables confirm_obs, confirm_chances and confirm_windows (schema.sql; `ensure()` creates them with their indexes) and new
metric_defs columns num2, den2 and min_n (the kind 'gap'). They need the captures, so the migration only says what is left:
`py tools\cli.py confirm backfill --read --workers 8` (no lock), then `confirm backfill`, `confirm build`, `confirm rescore`
(work\t313\after.json). Safe to run again.
"""


def up(con):
    have = con.execute('SELECT COUNT(DISTINCT set_key) FROM confirm_obs').fetchone()[0]
    n = con.execute('SELECT COUNT(*) FROM sets').fetchone()[0]
    if have < n:
        print(rf'  T-313: hit confirms are read for {have} of {n} sets; fill them with py tools\cli.py confirm backfill (work\t313\after.json)')
