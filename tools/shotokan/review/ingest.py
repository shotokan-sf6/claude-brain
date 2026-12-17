"""Ingest one reviewed set into sf6.db: the analyzer output + meta.json, then every derived step, in a fixed order.

  ingest(outdir, meta, db=None, skip=(), quiet=False, facts=None, backup=True, report=None)   -> set_key

facts (2026-12-16, `cli.py reanalyze`): {'reversal' | 'burnout' | 'timeline' | 'safejump' | 'install': {replay_id: capture facts}}, read
from the captures beforehand (in worker processes) so those steps don't read each capture again; a replay missing from it
is read as usual. backup=False skips the 2-hour ingest backup (a caller that took its own, e.g. reanalyze). report: a list
that gets (step, message, ok) per step, so a caller sees an optional step that was skipped.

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


def _patch(ctx):
    from .. import patches
    m = patches.store(ctx['con'], ctx['key'])
    by = {}
    for p, src in m.values(): by[(p, src)] = by.get((p, src), 0) + 1
    return 'patch: ' + (', '.join(f"{n} games on {p or 'no patch'}" + (f' (from {src})' if src else '') for (p, src), n in by.items()) or 'no games')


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
    rows = reversal.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('reversal'))
    return f"reversal economy: {len(rows)} wake-ups, {sum(r['scored'] for r in rows)} scored"


def _burnout(ctx):
    from .. import burnout
    loc = ctx['meta'].get('captures_local')
    rows = burnout.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('burnout'))
    return f"burnout events: {len(rows)} burnouts, {sum(r['lethal'] for r in rows)} lethal"


def _timeline(ctx):
    from .. import timeline
    loc = ctx['meta'].get('captures_local')
    n = timeline.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('timeline'))
    return f'game-state timeline: {n} rows'


def _safejump(ctx):
    from .. import safejump
    loc = ctx['meta'].get('captures_local')
    rows = safejump.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('safejump'))
    by = {}
    for r in rows: by[r['choice']] = by.get(r['choice'], 0) + 1
    return (f"safe jumps: {len(rows)} knockdowns, {by.get('safe jump', 0)} safe jumps, {by.get('empty jump', 0)} empty, "
            f"{sum(by.get(c, 0) for c in ('meaty jump', 'late jump', 'setup jump', 'jump'))} other oki jumps")


def _tickthrow(ctx):
    from .. import tickthrow
    m = tickthrow.store(ctx['con'], ctx['key'])
    return (f"tick-throw economy: {sum(d.get('tt_n', 0) for d in m.values())} tick throws; "
            f"throw share of turns: {sum(d.get('ts_throw_turns', 0) for d in m.values())} of {sum(d.get('ts_turns', 0) for d in m.values())} turns")


def _punish(ctx):
    from .. import punish
    m = punish.store(ctx['con'], ctx['key'])
    return 'punish starters: ' + ', '.join(f"{d['pst_opt']}/{d['pst_n']} optimal" for d in m.values())


def _spots(ctx):
    from .. import spots
    m = spots.store(ctx['con'], ctx['key'])
    return 'coaching spots: ' + ', '.join(f"gapped {d['glp_gapped']}/{d['glp_n']}, keypoint covered {d['kr_covered']}/{d['kr_n']}, "
                                          f"minus-light throws taken {d['mlt_taken']}/{d['mlt_throws']}" for d in m.values())


def _sweeps(ctx):
    from .. import sweeps
    m = sweeps.store(ctx['con'], ctx['key'])
    return 'sweeps: ' + ', '.join(f"{d['wp_sweep']}/{d['wp_hits']} whiff punishes with a sweep" for d in m.values())


def _commit(ctx):
    ctx['con'].commit(); ctx['con'].close(); ctx['con'] = None
    return None


def _spectra(ctx):
    import spectra_backfill
    spectra_backfill.backfill(ctx['db'], [ctx['key']], local=ctx['meta'].get('captures_local'))
    return 'spectra'


def _uncancelled(ctx):
    import sqlite3
    from .. import uncancelled
    con = sqlite3.connect(ctx['db'])
    try:
        m = uncancelled.store(con, ctx['key'], ctx['meta'].get('captures_local')); con.commit()
    finally:
        con.close()
    return 'uncancelled 2MK: ' + ', '.join(f"{int(d['uncancelled_2mk'])}/{int(d['neutral_2mk'])}" for d in m.values())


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


def _install(ctx):
    import sqlite3
    from .. import install
    loc = ctx['meta'].get('captures_local')
    con = sqlite3.connect(ctx['db'])
    try:
        rows = install.store(con, ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('install')); con.commit()
    finally:
        con.close()
    return f"install tracking: {len(rows)} activations" + (f" ({', '.join(sorted({r['install'] for r in rows}))})" if rows else '')


def _drc(ctx):
    import sqlite3
    from .. import drc
    con = sqlite3.connect(ctx['db'])
    try:
        m = drc.store(con, ctx['key']); con.commit()
    finally:
        con.close()
    return '2MK Drive Rush cancels: ' + ', '.join(f"{int(d['drc_combo'])}/{int(d['drc_n'])} combos" for d in m.values())


def _slides(ctx):
    import sqlite3
    from .. import slides
    con = sqlite3.connect(ctx['db'])
    try:
        m = slides.store(con, ctx['key']); con.commit()
    finally:
        con.close()
    return 'slides: ' + ', '.join(f"{d['sl_n']} slides ({d['sl_hit']} hit, {d['sl_punished']} punished)" for d in m.values())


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
    ('patch', _patch, False, 'games.patch / patch_source, sets.patch (the SF6 patch from the Buckler time, else the played or recording time; patches table; T-65, 2026-12-16)'),
    ('lethal', _lethal, False, 'lethal_chances, set_stats lethal_*; set_stats / game_stats lcf_* (light confirms: counter-hit, punish-counter and clean ground lights converted when the library had a combo, counter-hit-only routes taken; T-66, 2026-12-16)'),
    ('structure', _structure, False, 'set_stats sc_* (structure and conditioning: early vs late strings)'),
    ('reversal', _reversal, False, 'wake_ups, set_stats / game_stats rev_* (reversal economy) and burnout exposure (2026-12-15)'),
    ('burnout', _burnout, False, "burnout_events, set_stats / game_stats bo_* (burnouts by cause, round loss after a burnout with a health lead, damage, chip, Drive Impact stuns; 2026-12-16)"),
    ('timeline', _timeline, False, "round_states (the game-state timeline: events and ticks under 40 on the round timer, both players' state from gamestate.state_at; T-36, 2026-12-16)"),
    ('safejump', _safejump, False, "knockdowns, set_stats / game_stats sj_* / sjd_* (knockdown advantage, first oki choice, safe / meaty / late / empty / setup jumps frame by frame, perfect vs regular parry, landing advantage, Drive taken, empty-jump baits; needs wake_ups; 2026-12-16)"),
    ('tickthrow', _tickthrow, False, 'set_stats tt_* (tick-throw economy: plant and harvest; 2026-12-15), ts_* (throw share of turns; 2026-12-16)'),
    ('punish', _punish, False, 'punish_windows verdict columns, set_stats pst_* (punish starter chosen vs best available; 2026-12-16)'),
    ('spots', _spots, False, 'set_stats glp_* / kr_* / mlt_* (coaching spots: gapped light pairs, keypoint reversal cover, minus-light throws taken; needs wake_ups; 2026-12-16)'),
    ('sweeps', _sweeps, False, 'set_stats / game_stats wp_* (whiff-punish hits and the ones started with a sweep from frame_data `sweep`; 2026-12-16)'),
    ('commit', _commit, True, None),
    ('spectra', _spectra, False, 'spectra, spectra_raw, style_labels'),
    ('uncancelled', _uncancelled, False, 'set_stats / game_stats neutral_2mk, uncancelled_2mk (a cancellable 2MK pressed in neutral and not cancelled, from the behaviour counts; shog, 2026-12-17)'),
    ('baseline', _baseline, False, 'player_baseline'),
    ('extras', _extras, False, 'press_outcomes, fireball_rushes'),
    ('roundstart', _roundstart, False, 'set_stats rs_* (round starts: first hit, opening exchange, carry, opener repeats; needs press_outcomes; 2026-12-15)'),
    ('install', _install, False, "install_activations, the install flag on pressure_strings / oki_strings / pokes / press_outcomes, set_stats / game_stats inst_* (Juri, Guile, Blanka, C.Viper, Jamie, Yasmine installs; needs press_outcomes; 2026-12-16)"),
    ('drc', _drc, False, "set_stats / game_stats drc_* (2MK Drive Rush cancels: combo / pressure / whiff, combo and pressure values, plain blocked 2MKs, as shotokan/drc.py's break-even model; needs press_outcomes; T-47, 2026-12-16)"),
    ('slides', _slides, False, "set_stats / game_stats sl_* (slides from frame_data `slide`: uses, hit / blocked / parried / whiffed / stuffed, whiff- and block-punished, in neutral; from press_outcomes and punish_windows; needs press_outcomes; T-37, 2026-12-16)"),
    ('combos', _combos, False, 'character_combos (the characters in the set)'),
    ('archetypes', _archetypes, False, 'player_archetypes'),
    ('export', _export, False, r'history\review-export\sets (file copy of the review layer for this set)'),
]


def ingest(outdir, meta, db=None, skip=(), quiet=False, facts=None, backup=True, report=None):
    from .. import store
    db = db or store.default_db()
    if isinstance(meta, str):
        meta = json.load(open(meta, encoding='utf-8'))
    if backup:
        store.backup_recent(db, 'ingest')   # Rule 8 (2026-12-13): one backup per 2 hours, so a queue doesn't copy 800 MB per set
    ctx = dict(db=db, outdir=outdir, meta=meta, con=store.connect(db), facts=facts or {})
    for name, fn, required, _ in STEPS:
        if name in skip:
            continue
        ok = True
        try:
            msg = fn(ctx)
        except Exception as ex:
            if required:
                raise
            ok, msg = False, f'{name} skipped: {type(ex).__name__}: {ex}'
        if report is not None:
            report.append((name, msg, ok))
        if msg and not quiet:
            print(msg)
    if ctx.get('con'):
        ctx['con'].commit(); ctx['con'].close()
    if os.path.exists(db + '-journal'):
        raise RuntimeError(f'{db}-journal left behind')
    return ctx.get('key')
