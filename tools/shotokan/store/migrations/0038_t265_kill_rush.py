r"""0038 (2026-12-27, T-265 / T-267): combo_routes.kill_rush_frame and kill_rush_height.

`ensure()` adds the two columns from schema.sql before this runs; they stay NULL until the games are analyzed again:
`py tools\cli.py reanalyze` for Ed's sets (his Kill Switch also has two names now). Safe to run again.
"""


def up(con):
    n = con.execute("SELECT COUNT(*) FROM combo_routes WHERE route LIKE '%Kill Switch (Kill Rush~6P)%'").fetchone()[0]
    print(f"  T-265: {n} routes still carry the old Kill Switch name (reanalyze Ed's sets)")
