r"""0016 (2026-12-16): SF6 patches and each game's patch (T-65, shog approved 2026-12-16; shotokan/patches.py).

New table patches and columns games.patch / games.patch_source / sets.patch (schema.sql; `ensure()` adds them). This
migration seeds the table with the 23 versions of Buckler's battle_change page (patches.SEED; 20261217 went live
2026-12-16 19:52 MST, the older go-lives are approximate: the version date at 02:00 UTC) and tags every game from its
Buckler time (else the played time, the recording time or the played date; games.patch_source says which). Sets
ingested from now on get it from the ingest step 'patch'; `cli.py patches set VERSION --live ISO` corrects a go-live and
retags. No capture needed. Safe to run again.
"""


def up(con):
    import os, sys
    tools = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    if tools not in sys.path:
        sys.path.insert(0, tools)
    from shotokan import patches
    added = patches.seed(con)
    n = patches.tag(con)
    by = {}
    for (p, src), k in n.items():
        by.setdefault(p, {})[src] = k
    print(f'  0016: {added} patches seeded; games tagged: ' + '; '.join(
        f"{p or 'none'} {sum(d.values())} (" + ', '.join(f'{s}: {k}' for s, k in sorted(d.items(), key=lambda x: str(x[0]))) + ')'
        for p, d in sorted(by.items(), key=lambda x: str(x[0]))))
