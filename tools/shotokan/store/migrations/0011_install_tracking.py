r"""0011 (2026-12-16): install tracking (shog approved via Discord, asked for by Cheez; spec in work\proposals\concept-ideas.md,
"Juri Level 2 install tracking" and its two "Widened" bullets; shotokan/install.py).

New table install_activations (schema.sql; `ensure()` creates it) with indexes ix_install_activations_set / _player; new column
`install` on pressure_strings, oki_strings, pokes and press_outcomes; new set_stats / game_stats counters inst_* for the six
install characters (Juri SA2 Feng Shui Engine, Guile SA2 Solid Puncher, Blanka SA2 Lightning Beast, C.Viper SA1 Limit
Decoupler, Jamie SA2 The Devil's Song, Yasmine SA2 Nakatagong Lakas).

This migration does the part that needs no capture: the analyzer named three of those supers only "SA1" / "SA2"
(shared_core_analyze CHAR_SUPERS, fixed the same day), so install.relabel() renames Blanka's SA2, C.Viper's SA1 and Jamie's SA2
in every facts table, only in rows where the move is that character's (usage merged on its key). Then it reports:
`py tools\cli.py install backfill --workers 8` reads the captures of those characters once (no re-analysis) and fills the
table, the flags and the counters; sets ingested from now on get them from the ingest step 'install'. Safe to run again.
"""


def up(con):
    import os, sys
    tools = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from shotokan import install
    done = install.relabel(con)
    print('  0011: install super labels named: ' + (', '.join(f'{k} {v}' for k, v in sorted(done.items())) or 'nothing to rename'))
    n = con.execute('SELECT COUNT(*) FROM games').fetchone()[0]
    have = con.execute('SELECT COUNT(DISTINCT replay_id) FROM install_activations').fetchone()[0]
    if n:
        print(rf'  0011: install_activations covers {have} games; fill it with py tools\cli.py install backfill --workers 8 (reads the install characters\' captures)')
