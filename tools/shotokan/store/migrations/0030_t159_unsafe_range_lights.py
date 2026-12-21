r"""0030 (2026-12-20, T-159 / T-160): two internal counter families filled from rows already in sf6.db. No schema change.

T-159 (safe by spacing): set_stats / game_stats unsafe_blocked, unsafe_at_range, unsafe_at_range_punished, the attacker's
side of the stored punish_windows rows (shotokan/punish.attacker_counts), beside every punish_windows_close row. Sets
ingested from now on get them from the ingest (shared_core_db.set_stats); `cli.py punish rescore` rewrites them too.

T-160: set_stats / game_stats lights_thrown from the stored press_outcomes (shotokan/lightsthrown.fill_all), for every
player of every game. Sets ingested from now on get it from the ingest step `lightsthrown`. The Quick reads habit for it reaches
sets already stored only through `py tools\cli.py reads regen`.

Both work from sf6.db alone, no captures (one pass over punish_windows, press_outcomes, events and parries; about 3 s on the
2026-12-20 database). Safe to run again.
"""


def up(con):
    from shotokan import punish, lightsthrown
    t = punish.write_attacker(con)
    n_sets, n_lights = lightsthrown.fill_all(con)
    print(f"  0030: unsafe_blocked {int(t.get('unsafe_blocked', 0))}, at range {int(t.get('unsafe_at_range', 0))}, "
          f"punished {int(t.get('unsafe_at_range_punished', 0))}; lights_thrown {n_lights} in {n_sets} sets")
