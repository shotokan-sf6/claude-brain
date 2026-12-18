r"""0021 (2026-12-17): rekka chains (T-109 / T-110, shog approved K1-K10 and Y1-Y4; shotokan/rekka.py).

New table rekka_chains (schema.sql; `ensure()` creates it) with indexes ix_rekka_chains_set / _player / _opp, and new
set_stats / game_stats counters rk_* (the rekka player's chains and where they stopped) and rkd_s<n>_* (the defender after
each blocked stage: pressed / waited / hit by the next stage).

The same change fixes the analyzer's special labels (shared_core_analyze.special_split: the OD and strength passes now
read every special name style): Jamie's Freeflow Strikes stages, enhanced vs OD and every Jamie special's strength, and
the OD starts of Yasmine's Daloy ng Tubig, Terry's Rising Tackle / Crack Shoot and Ed's Psycho Flicker. Stored labels only
change through a re-analysis, so this migration only reports: re-analyze the Jamie, Yasmine, Terry and Ed sets
(`py tools\cli.py reanalyze --live --sets ...`, keys in work\t109-t110\sets-all.txt), which also fills rekka_chains
through the ingest step 'rekka'. `py tools\cli.py rekka backfill` fills rekka_chains alone from the captures. Safe to
run again.
"""


def up(con):
    n = con.execute("SELECT COUNT(DISTINCT set_key) FROM games WHERE p1_char = 'Jamie' OR p2_char = 'Jamie'").fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT set_key) FROM rekka_chains').fetchone()[0]
    if n:
        print(rf'  0021: rekka_chains covers {have} of {n} sets with Jamie; re-analyze them (py tools\cli.py reanalyze --live --sets ...) '
              r'or fill the table alone with py tools\cli.py rekka backfill')
