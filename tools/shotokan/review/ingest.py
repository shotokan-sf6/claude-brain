"""Ingest one reviewed set into sf6.db: the analyzer output + meta.json, then every derived step, in a fixed order.

  ingest(outdir, meta, db=None, skip=())   -> set_key

STEPS is the whole pipeline. Each step names the table(s) it writes (see store/layers.py); a failing optional step is
reported and skipped, a failing required step stops the ingest. `shared_core_db.py ingest` and `cli.py ingest` both
run this, so there is one ingest path.
"""
import json, os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def _set(ctx):
    import shared_core_db as D
    ctx['key'] = D.ingest_set(ctx['con'], ctx['outdir'], ctx['meta'])
    return f"ingested {ctx['key']}"


def _mr(ctx):
    import shared_core_db as D
    w = D.mr_changes(ctx['con'], ctx['key'])
    return '; '.join('MR check: ' + x for x in w) or 'MR changes ok'


def _prediction(ctx):
    import shared_core_db as D
    D.link_prediction(ctx['con'], ctx['key'], ctx['meta'])
    return 'prediction linked'


def _lethal(ctx):
    import lethal_check
    n = lethal_check.check(ctx['con'], [ctx['key']])
    return f"lethal check: {n['chances']} chances, {n['converted']} converted"


def _structure(ctx):
    import shared_core_structure
    n = shared_core_structure.store(ctx['con'], ctx['key'])
    return f'structure and conditioning: {n} players'


def _reversal(ctx):
    from .. import reversal
    loc = ctx['meta'].get('captures_local')
    rows = reversal.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else ())
    return f"reversal economy: {len(rows)} wake-ups, {sum(r['scored'] for r in rows)} scored"


def _tickthrow(ctx):
    from .. import tickthrow
    m = tickthrow.store(ctx['con'], ctx['key'])
    return f"tick-throw economy: {sum(d['tt_n'] for d in m.values())} tick throws"


def _commit(ctx):
    ctx['con'].commit(); ctx['con'].close(); ctx['con'] = None
    return None


def _spectra(ctx):
    import spectra_backfill
    spectra_backfill.backfill(ctx['db'], [ctx['key']], local=ctx['meta'].get('captures_local'))
    return 'spectra'


def _baseline(ctx):
    import player_baseline
    player_baseline.update(ctx['db'])
    return 'player baseline'


def _extras(ctx):
    import capture_extras
    n, sk, _ = capture_extras.process(ctx['db'], [ctx['key']], quiet=True)
    return f'capture extras: {n} games, {sk} skipped'


def _roundstart(ctx):
    import sqlite3
    from .. import roundstart
    con = sqlite3.connect(ctx['db'])
    try:
        m = roundstart.store(con, ctx['key']); con.commit()
    finally:
        con.close()
    return 'round starts: ' + ', '.join(f"{d['rs_first']} first hits" for d in m.values())


def _combos(ctx):
    import sqlite3, character_combos
    con = sqlite3.connect(ctx['db'])
    chars = sorted({c for r in con.execute('SELECT p1_char, p2_char FROM games WHERE set_key = ?', (ctx['key'],)) for c in r if c})
    out = character_combos.build(con, chars, quiet=True); con.close()
    return f"combo sheets: {', '.join(d['char'] for d in out) or 'none'}"


def _archetypes(ctx):
    import player_archetype
    player_archetype.update(ctx['db'])
    return 'player archetypes'


def _export(ctx):
    import sqlite3
    from ..store import export as E
    con = sqlite3.connect(f"file:{ctx['db']}?mode=ro", uri=True)
    p = E.export_set(con, ctx['key'], E.default_out(ctx['db'])); con.close()
    return f'review backup: {p}'


# (name, function, required, writes)
STEPS = [
    ('set', _set, True, 'sets, games, players, facts tables, set_stats, game_stats, reads, habits, review_docs'),
    ('mr', _mr, True, 'games MR changes'),
    ('prediction', _prediction, True, 'predictions.set_key / grade'),
    ('lethal', _lethal, False, 'lethal_chances'),
    ('structure', _structure, False, 'set_stats sc_* (structure and conditioning: early vs late strings)'),
    ('reversal', _reversal, False, 'wake_ups, set_stats / game_stats rev_* (reversal economy) and burnout exposure (2026-12-15)'),
    ('tickthrow', _tickthrow, False, 'set_stats tt_* (tick-throw economy: plant and harvest; 2026-12-15)'),
    ('commit', _commit, True, None),
    ('spectra', _spectra, False, 'spectra, spectra_raw'),
    ('baseline', _baseline, False, 'player_baseline'),
    ('extras', _extras, False, 'press_outcomes, fireball_rushes'),
    ('roundstart', _roundstart, False, 'set_stats rs_* (round starts: first hit, opening exchange, carry, opener repeats; needs press_outcomes; 2026-12-15)'),
    ('combos', _combos, False, 'character_combos (the characters in the set)'),
    ('archetypes', _archetypes, False, 'player_archetypes'),
    ('export', _export, False, r'history\review-export\sets (file copy of the review layer for this set)'),
]


def ingest(outdir, meta, db=None, skip=(), quiet=False):
    from .. import store
    db = db or store.default_db()
    if isinstance(meta, str):
        meta = json.load(open(meta, encoding='utf-8'))
    store.backup_recent(db, 'ingest')   # Rule 8 (2026-12-13): one backup per 2 hours, so a queue doesn't copy 800 MB per set
    ctx = dict(db=db, outdir=outdir, meta=meta, con=store.connect(db))
    for name, fn, required, _ in STEPS:
        if name in skip:
            continue
        try:
            msg = fn(ctx)
        except Exception as ex:
            if required:
                raise
            msg = f'{name} skipped: {ex}'
        if msg and not quiet:
            print(msg)
    if ctx.get('con'):
        ctx['con'].commit(); ctx['con'].close()
    if os.path.exists(db + '-journal'):
        raise RuntimeError(f'{db}-journal left behind')
    return ctx.get('key')
