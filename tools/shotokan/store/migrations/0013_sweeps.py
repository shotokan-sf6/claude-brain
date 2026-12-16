r"""0013 (2026-12-16): sweeps (shog approved via Discord; list from satorha; spec in work\proposals\concept-ideas.md, "Sweep
marker in frame_data"; shotokan/sweeps.py).

No schema change. New set_stats / game_stats counters wp_hits (whiff-punish hits: hits with the lens 'Whiff punished'),
wp_sweep (of those, started with one of the attacker character's sweeps) and wp_slide, for the registry rate
whiff_punish_sweep_pct. The sweeps are marked in tools\frame_data\<char>.json `sweep` by `py tools\cli.py sweeps mark`
(without the marks the approved list in sweeps.EXTRA is used). This migration fills every set from the database (no
capture needed); sets ingested from now on get them from the ingest step 'sweeps'. Safe to run again.
"""


def up(con):
    import os, sys
    tools = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from shotokan import sweeps
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets')]
    n = s = 0
    for k in keys:
        for d in sweeps.store(con, k).values():
            n += d['wp_hits']; s += d['wp_sweep']
    print(f'  0013: wp_* counters for {len(keys)} sets: {s} of {n} whiff-punish hits started with a sweep')
