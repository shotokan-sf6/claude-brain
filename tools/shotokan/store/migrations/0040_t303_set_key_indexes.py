r"""0040 (2026-12-29, T-303): an index on set_key for the 13 tables that were read whole for every set.

`ensure()` builds them from schema.sql before this runs (about 15 s, +0.7 GB on 13 million game_stats rows). Until now a
per-set `WHERE set_key = ?` and the delete cascade from `sets` scanned these tables. The migration only says what is there;
its number makes the new indexes wait for approved code on the live database. Safe to run again.
"""


TABLES = ('games', 'combo_routes', 'events', 'jump_ins', 'parries', 'press_outcomes', 'punish_windows', 'resources', 'timings',
          'usage', 'whiff_windows', 'game_stats', 'habits')


def up(con):
    have = {n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type = 'index'")}
    n = sum(f'ix_{t}_set' in have for t in TABLES)
    print(f'  T-303: {n} of {len(TABLES)} new set_key indexes in place')
