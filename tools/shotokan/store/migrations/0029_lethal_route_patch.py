r"""0029 (2026-12-20): combo route libraries per patch and the lethal check on each game's patch (T-105, shog approved
2026-12-18, grill P1-P4; combo_library.py, lethal_check.py, shotokan/punish.py).

New lethal_chances columns (schema.sql; `ensure()` adds them): route_patch (the patch the suggested route's numbers come
from) and route_stale (1 = the route was last seen before the game's patch: might have changed). They need the route
libraries rebuilt with their per-patch fields (tools\combos\<char>.json is a data file, rewritten only by its own command),
so this migration only reports: run `py combo_library.py DB --all`, then `py lethal_check.py DB --all` and
`py tools\cli.py punish rescore` (the steps are in work\t105\after.md). Rows from before stay NULL until then. Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM lethal_chances WHERE lethal_route IS NOT NULL AND route_patch IS NULL').fetchone()[0]
    if n:
        print(f'  0029: {n} missed lethals have no route_patch yet; rebuild the combo libraries (combo_library.py DB --all), '
              'then rerun the lethal check (lethal_check.py DB --all) and punish rescore')
