"""Ingest one reviewed set into sf6.db: the analyzer output + meta.json, then every derived step, in a fixed order.

  ingest(outdir, meta, db=None, skip=(), quiet=False, facts=None, backup=True, report=None)   -> set_key

A single-set ingest queues by itself while a batch holds sf6.db (T-151; store/lock.py short_job).

facts (2026-12-16, `cli.py reanalyze`; `queue run` since T-245; capturefacts.py): {'reversal' | 'burnout' | 'timeline' | 'driveimpact' | 'safejump' | 'install' | 'rekka' | 'moveframes' | 'confirm' |
'extras': {replay_id: capture facts}}, read from the captures beforehand (in worker processes) so those steps don't read each capture again; a replay missing from it
is read as usual. A single-set ingest is a short job (T-150 Q4, shog 2026-12-19): it takes no full backup (its review
export, the `export` step, is its restore path; a batch backs up once per lock window). backup=False says so outright (a
caller that took its own, e.g. reanalyze, the queue run). report: a list
that gets (step, message, ok) per step, so a caller sees an optional step that was skipped.

STEPS is the whole pipeline. Each step names the table(s) it writes (see store/layers.py); a failing optional step is
reported and skipped, a failing required step stops the ingest. `shared_core_db.py ingest` and `cli.py ingest` both
run this, so there is one ingest path.

All or nothing per step (T-85, shog 2026-12-17). The ingest keeps one connection (ctx['con']) for the whole set and runs
every step that writes through it inside its own SAVEPOINT. Before the `commit` step the steps share one transaction (an
explicit BEGIN at the start); after it each step's savepoint is its own transaction (its RELEASE commits). A step that
raises is rolled back to its savepoint, so it leaves no rows behind:
  optional  rolled back, logged (stderr and <db folder>\\ingest-failures.log: time, set, step, code version, error),
            reported as (step, message, False); the set goes on with the next step.
  required  (set, mr, prediction, commit) the whole set is rolled back and the error raised, as before.
While a step runs, the connection refuses BEGIN / COMMIT / ROLLBACK (an sqlite3 authorizer), so a step that commits by
itself (or calls store.ensure(), whose executescript commits) fails loudly instead of committing half a set: steps leave
the transaction to the ingest (`commit=False` on the helpers that also run on their own: shared_core_db.ingest_set /
link_prediction, lethal_check.check; corner_time.store no longer calls ensure()). The steps in OWN_CONNECTION open their own
connection by path and commit once at their end (spectra, baseline, extras, combos, archetypes; export reads only), so
they are atomic per set the same way; they run after `commit`, when ctx['con'] holds no transaction.

A batch (`queue run`, T-245) passes skip=globalsteps.GLOBAL_STEPS (baseline, combos, archetypes: whole-database rebuilds) and
runs those once after its last set; a single ingest runs them itself, and catches up a stopped batch's (globalsteps.py).

The set's code version (T-84): the `set` step writes codegate.version() into sets.code_version (the approved code
fingerprint, or 'unapproved:<fingerprint>'; in a frozen run, the run's copy).
"""
import datetime, json, os, sqlite3, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def _set(ctx):
    import shared_core_db as D
    ctx['key'] = D.ingest_set(ctx['con'], ctx['outdir'], ctx['meta'], commit=False)
    ctx['con'].execute('UPDATE sets SET code_version = ? WHERE set_key = ?', (ctx['code_version'], ctx['key']))   # T-84
    return f"ingested {ctx['key']} (code {ctx['code_version']})"


def _mr(ctx):
    import shared_core_db as D
    w = D.mr_changes(ctx['con'], ctx['key'])
    return '; '.join('MR check: ' + x for x in w) or 'MR changes ok'


def _prediction(ctx):
    import shared_core_db as D
    D.link_prediction(ctx['con'], ctx['key'], ctx['meta'], commit=False)
    return 'prediction linked'


def _patch(ctx):
    from .. import patches
    m = patches.store(ctx['con'], ctx['key'])
    by = {}
    for p, src in m.values(): by[(p, src)] = by.get((p, src), 0) + 1
    return 'patch: ' + (', '.join(f"{n} games on {p or 'no patch'}" + (f' (from {src})' if src else '') for (p, src), n in by.items()) or 'no games')


def _lethal(ctx):
    import lethal_check
    n = lethal_check.check(ctx['con'], [ctx['key']], commit=False)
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


def _driveimpact(ctx):
    from .. import driveimpact
    loc = ctx['meta'].get('captures_local')
    rows = driveimpact.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('driveimpact'))
    by = {}
    for r in rows: by[r['context']] = by.get(r['context'], 0) + 1
    return f"Drive Impacts: {len(rows)}" + (f" ({', '.join(f'{c} {n}' for c, n in by.items())})" if rows else '')


def _safejump(ctx):
    from .. import safejump
    loc = ctx['meta'].get('captures_local')
    rows = safejump.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('safejump'))
    by = {}
    for r in rows: by[r['choice']] = by.get(r['choice'], 0) + 1
    return (f"safe jumps: {len(rows)} knockdowns, {by.get('safe jump', 0)} safe jumps, {by.get('empty jump', 0)} empty, "
            f"{sum(by.get(c, 0) for c in ('meaty jump', 'late jump', 'setup jump', 'jump'))} other oki jumps")


def _rekka(ctx):
    from .. import rekka
    loc = ctx['meta'].get('captures_local')
    rows = rekka.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('rekka'))
    return f"rekka chains: {len(rows)}" + (f" ({sum(r['s1_result'] == 'blocked' for r in rows)} with stage 1 blocked)" if rows else '')


def _moveframes(ctx):
    from .. import moveframes
    loc = ctx['meta'].get('captures_local')
    rows = moveframes.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('moveframes'))
    return f"move observations: {len(rows)} moves ({sum(r['starts'] for r in rows)} starts)"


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


def _guard(ctx):
    from .. import guard
    m = guard.store(ctx['con'], ctx['key'])
    return 'starter guard: ' + ', '.join(f"{int(d['gd_low_n'])} low / {int(d['gd_oh_n'])} ground overhead starts of {int(d['gd_known'])} known" for d in m.values())


def _confirm(ctx):
    from .. import confirm
    loc = ctx['meta'].get('captures_local')
    m = confirm.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('confirm'))
    return 'hit confirms: ' + (', '.join(f"{d['hc_cancel_hit_n'] + d['hc_light_hit_n'] + d['hc_link_hit_n']} hits / {d['hc_cancel_blk_n'] + d['hc_light_blk_n'] + d['hc_link_blk_n']} blocks judged"
                                         for d in m.values()) or 'no capture with every punish counter marked')


def _carry(ctx):
    from .. import carry
    m = carry.store(ctx['con'], ctx['key'])
    return 'corner carry flags: ' + (', '.join(str(n) for n in m.values()) if m else 'no checked character')


def _phasemr(ctx):
    from .. import phasemr
    players, n = phasemr.queue_set(ctx['con'], ctx['key'])   # queue rows only: the Buckler calls run after the ingest (T-190)
    return f'phase MR: {n} player-phase pulls queued for {players} players'


def _commit(ctx):
    from ..store import lock
    lock.assert_held(ctx['db'])   # T-150: a short hold that ran out (or was handed on) doesn't commit; the set's rows roll back
    ctx['con'].commit()   # the connection stays open: the later steps write through it, one savepoint (= transaction) each
    return None


def _spectra(ctx):
    import spectra_backfill
    spectra_backfill.backfill(ctx['db'], [ctx['key']], local=ctx['meta'].get('captures_local'))
    return 'spectra'


def _uncancelled(ctx):
    from .. import uncancelled
    m = uncancelled.store(ctx['con'], ctx['key'], ctx['meta'].get('captures_local'))
    return 'uncancelled 2MK: ' + ', '.join(f"{int(d['uncancelled_2mk'])}/{int(d['neutral_2mk'])}" for d in m.values())


def _baseline(ctx):
    import player_baseline
    player_baseline.update(ctx['db'])
    return 'player baseline'


def _extras(ctx):
    import capture_extras
    n, sk, _ = capture_extras.process(ctx['db'], [ctx['key']], quiet=True, facts=ctx['facts'].get('extras'))
    return f'capture extras: {n} games, {sk} skipped'


def _roundstart(ctx):
    from .. import roundstart
    m = roundstart.store(ctx['con'], ctx['key'])
    return 'round starts: ' + ', '.join(f"{d['rs_first']} first hits" for d in m.values())


def _install(ctx):
    from .. import install
    loc = ctx['meta'].get('captures_local')
    rows = install.store(ctx['con'], ctx['key'], extra_dirs=[loc] if isinstance(loc, str) else (), facts=ctx['facts'].get('install'))
    return f"install tracking: {len(rows)} activations" + (f" ({', '.join(sorted({r['install'] for r in rows}))})" if rows else '')


def _drc(ctx):
    from .. import drc
    m = drc.store(ctx['con'], ctx['key'])
    return '2MK Drive Rush cancels: ' + ', '.join(f"{int(d['drc_combo'])}/{int(d['drc_n'])} combos" for d in m.values())


def _slides(ctx):
    from .. import slides
    m = slides.store(ctx['con'], ctx['key'])
    return 'slides: ' + ', '.join(f"{d['sl_n']} slides ({d['sl_hit']} hit, {d['sl_punished']} punished)" for d in m.values())


def _lightsthrown(ctx):
    from .. import lightsthrown
    m = lightsthrown.store(ctx['con'], ctx['key'])
    return 'lights thrown on wake-up / after blocking: ' + ', '.join(str(n) for n in m.values())


def _activity(ctx):
    from .. import activity
    m = activity.store(ctx['con'], ctx['key'])
    return 'active on wake-up / under pressure: ' + ', '.join(f"{d['act_wk_on']}/{d['act_wk_n']} and {d['act_pr_on']}/{d['act_pr_n']}" for d in m.values())


def _economy(ctx):
    from .. import economy
    m = economy.store(ctx['con'], ctx['key'])
    return 'economy counters: Drive bars spent ' + ', '.join(f'{v:g}' for v in m.values() if v is not None)


def _combos(ctx):
    import character_combos
    con = sqlite3.connect(ctx['db'])   # own connection: build() runs store.ensure() and commits once at its end
    try:
        chars = sorted({c for r in con.execute('SELECT p1_char, p2_char FROM games WHERE set_key = ?', (ctx['key'],)) for c in r if c})
        out = character_combos.build(con, chars, quiet=True)
    finally:
        con.close()
    return f"combo sheets: {', '.join(d['char'] for d in out) or 'none'}"


def _archetypes(ctx):
    import player_archetype
    player_archetype.update(ctx['db'])
    return 'player archetypes'


def _export(ctx):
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
    ('driveimpact', _driveimpact, False, "drive_impact_events, set_stats / game_stats dix_* / dinf_* / dic_* (every Drive Impact: context, game-state flags, the opponent's action and frames into it, outcome, net damage; near-free chances; chances per class of the opponent's action; T-162, 2026-12-21)"),
    ('safejump', _safejump, False, "knockdowns, set_stats / game_stats sj_* / sjd_* (knockdown advantage, first oki choice, safe / meaty / late / empty / setup jumps frame by frame, perfect vs regular parry, landing advantage, Drive taken, empty-jump baits; needs wake_ups; 2026-12-16)"),
    ('rekka', _rekka, False, "rekka_chains, set_stats / game_stats rk_* / rkd_* (rekka attempts: stage and branch reached, per stage result and advantage, the defender's choice after each blocked stage; Jamie, rekka.REKKAS; T-110, 2026-12-17)"),
    ('moveframes', _moveframes, False, "move_obs (per player and move id: starts, the input vote, total frames, contacts, advantage by state, damage, gauges, hitstop, projectile spawn, chain parts, cancels, knockdown advantage from knockdowns; the move property reference, rolled up by cli.py frames build; T-114, 2026-12-17)"),
    ('tickthrow', _tickthrow, False, 'set_stats tt_* (tick-throw economy: plant and harvest; 2026-12-15), ts_* (throw share of turns; 2026-12-16)'),
    ('punish', _punish, False, 'punish_windows verdict columns, set_stats pst_* (punish starter chosen vs best available; 2026-12-16)'),
    ('spots', _spots, False, 'set_stats glp_* / kr_* / mlt_* (coaching spots: gapped light pairs, keypoint reversal cover, minus-light throws taken; needs wake_ups; 2026-12-16)'),
    ('sweeps', _sweeps, False, 'set_stats / game_stats wp_* (whiff-punish hits and the ones started with a sweep from frame_data `sweep`; 2026-12-16)'),
    ('guard', _guard, False, "hits.starter_guard (low / mid / overhead / throw / none from frame_data `guard`, FAT atkLvl, the starter's first hit; NULL when unmatched), set_stats / game_stats gd_* (combos started by a low or a ground overhead, jump-ins left out, and their damage; T-173, 2026-12-22)"),
    ('confirm', _confirm, False, "confirm_obs, confirm_chances, set_stats / game_stats hc_* (hit confirms: what the player did after a first contact and after 2+ lights, on hit and on block; cancels, light strings, links and Drive Rush cancels kept apart; needs hits, the counter flags and frame_data confirm_windows.json; T-313, 2026-12-31)"),
    ('carry', _carry, False, "set_stats / game_stats carry_flags / carry_rounds (the corner carry check: combos that took the damage route when a route from the same starter reaching the corner (side switches measured from stage positions) was worth 300+ more; checked characters only, carry.CHARS = Cammy; routes pooled over every stored combo of the character; T-157, 2026-12-21)"),
    ('economy', _economy, False, "set_stats / game_stats econ_* and set_decision_presses (Drive / OD / super bars spent, Drive lost and gained on block, rounds lost and the ones lost holding 3 super bars from the game's round results, damage dealt by situation, both players' decision presses; from resources, games, hits and set_stats; T-181, 2026-12-22)"),
    ('phasemr', _phasemr, False, "phase_mr_pulls (the set's players queued for Buckler's recent and highest MR, current and previous phase, unless already pulled and still current; no network call: `review ingest` / `queue run` start the pull afterwards, shotokan/phasemr.py; T-190, 2026-12-23)"),
    ('commit', _commit, True, None),
    ('spectra', _spectra, False, 'spectra, spectra_raw, style_labels'),
    ('uncancelled', _uncancelled, False, 'set_stats / game_stats neutral_2mk, uncancelled_2mk (a cancellable 2MK pressed in neutral and not cancelled, from the behaviour counts; shog, 2026-12-17)'),
    ('baseline', _baseline, False, 'player_baseline'),
    ('extras', _extras, False, 'press_outcomes, fireball_rushes'),
    ('roundstart', _roundstart, False, 'set_stats rs_* (round starts: first hit, opening exchange, carry, opener repeats; needs press_outcomes; 2026-12-15)'),
    ('install', _install, False, "install_activations, the install flag on pressure_strings / oki_strings / pokes / press_outcomes, set_stats / game_stats inst_* (Juri, Guile, Blanka, C.Viper, Jamie, Yasmine installs; needs press_outcomes; 2026-12-16)"),
    ('drc', _drc, False, "set_stats / game_stats drc_* (2MK Drive Rush cancels: combo / pressure / whiff, combo and pressure values, plain blocked 2MKs, as shotokan/drc.py's break-even model; needs press_outcomes; T-47, 2026-12-16)"),
    ('slides', _slides, False, "set_stats / game_stats sl_* (slides from frame_data `slide`: uses, hit / blocked / parried / whiffed / stuffed, whiff- and block-punished, in neutral; from press_outcomes and punish_windows; needs press_outcomes; T-37, 2026-12-16)"),
    ('lightsthrown', _lightsthrown, False, "set_stats / game_stats lights_thrown (5LP / 2LP / 5LK / 2LK pressed on wake-up or after blocking that got thrown, likely Drive Rush / Drive Parry grabs left out; needs press_outcomes; T-160, 2026-12-20)"),
    ('activity', _activity, False, "set_stats / game_stats act_* (active on wake-up and under pressure by kind of choice, own turns after blocking; from wake_ups, oki_strings, after_block, round_states and press_outcomes, so after extras; T-250, 2026-12-26)"),
    ('combos', _combos, False, 'character_combos (the characters in the set)'),
    ('archetypes', _archetypes, False, 'player_archetypes'),
    ('export', _export, False, r'history\review-export\sets (file copy of the review layer for this set)'),
]


# steps that open their own connection by path and commit once at their end (module doc); no savepoint on ctx['con']
OWN_CONNECTION = {'spectra', 'baseline', 'extras', 'combos', 'archetypes', 'export'}
# steps for sets coming in, which a re-ingest of every stored set (cli.py reanalyze) skips: phasemr would queue every player in
# sf6.db for a Buckler pull (T-190; approved: new opponents and notables)
NEW_SET_ONLY = {'phasemr'}
FAILURE_LOG = 'ingest-failures.log'   # next to the database (history\ingest-failures.log for sf6.db)
NOT_AUTHORIZED_HINT = (' (the step tried to BEGIN / COMMIT / ROLLBACK inside its savepoint, or called store.ensure(): steps '
                       'leave the transaction to the ingest; pass commit=False)')


def _no_transaction_change(action, *_):
    """sqlite3 authorizer while a step runs: BEGIN / COMMIT / ROLLBACK refused (savepoints inside the step are fine)."""
    return sqlite3.SQLITE_DENY if action == sqlite3.SQLITE_TRANSACTION else sqlite3.SQLITE_OK


def _in_savepoint(con, name, fn, ctx):
    """fn(ctx) inside SAVEPOINT; on any exception rolled back to it (its rows gone) and re-raised."""
    sp = f'"ingest_step_{name}"'
    con.execute(f'SAVEPOINT {sp}')
    con.set_authorizer(_no_transaction_change)
    ok = False
    try:
        msg = fn(ctx); ok = True
        return msg
    finally:
        con.set_authorizer(None)
        if not ok:
            con.execute(f'ROLLBACK TO {sp}')
        con.execute(f'RELEASE {sp}')   # outside a transaction (after `commit`) this commits the step


def _log_failure(ctx, name, ex, required):
    """One line per failed step: stderr and <db folder>\\ingest-failures.log (T-85)."""
    err = f'{type(ex).__name__}: {ex}'.replace('\r', ' ').replace('\n', ' | ')
    line = (f"{datetime.datetime.now().isoformat(timespec='seconds')} set={ctx.get('key') or ctx['meta'].get('set_key') or '?'} "
            f"step={name} {'required' if required else 'optional'} code={ctx.get('code_version')} {err[:1500]}")
    print(f'ingest step failed: {line}', file=sys.stderr, flush=True)
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(ctx['db'])), FAILURE_LOG), 'a', encoding='utf-8') as fh:
            fh.write(line + '\n')
    except OSError:
        pass


def ingest(outdir, meta, db=None, skip=(), quiet=False, facts=None, backup=True, report=None):
    """One set through STEPS (module doc). T-151: a single-set ingest (review ingest, review full's re-store,
    shared_core_db.py ingest) queues as a short job when another job holds sf6.db (lock.short_job: waits up to 15 min,
    writes in a short hold released at the end); inside a session (a queue run, reanalyze) it writes as before."""
    from .. import store
    from ..store import lock
    db = db or store.default_db()
    with lock.short_job('ingest', db):
        return _ingest(outdir, meta, db, skip, quiet, facts, backup, report)


def _ingest(outdir, meta, db, skip, quiet, facts, backup, report):
    from .. import store, codegate, globalsteps
    done = set()   # the steps that ran
    if isinstance(meta, str):
        meta = json.load(open(meta, encoding='utf-8'))
    if backup:
        store.backup_recent(db, 'ingest', short=True)   # T-150 Q4: a short job, no full backup (was Rule 8's 2-hour backup)
    ctx = dict(db=db, outdir=outdir, meta=meta, con=store.connect(db), facts=facts or {}, code_version=codegate.version())
    con = ctx['con']
    if not con.in_transaction:
        con.execute('BEGIN')   # the steps before `commit` share one transaction; each one is a savepoint inside it
    for name, fn, required, _ in STEPS:
        if name in skip:
            continue
        ok = True
        try:
            msg = fn(ctx) if name == 'commit' or name in OWN_CONNECTION else _in_savepoint(con, name, fn, ctx)
        except Exception as ex:
            _log_failure(ctx, name, ex, required)
            if required:
                con.rollback(); con.close(); ctx['con'] = None   # nothing of the set is kept, as before T-85
                raise
            ok, msg = False, f'{name} skipped (rolled back): {type(ex).__name__}: {ex}' + (NOT_AUTHORIZED_HINT if 'not authorized' in str(ex) else '')
        if ok:
            done.add(name)
        if report is not None:
            report.append((name, msg, ok))
        if msg and not quiet:
            print(msg)
    if ctx.get('con'):
        from ..store import lock
        try:
            lock.assert_held(db)   # T-150: the later steps' writes too, when the short hold ran out meanwhile
        except lock.Locked:
            ctx['con'].rollback(); ctx['con'].close(); raise
        ctx['con'].commit(); ctx['con'].close()
    if not any(s in skip for s in globalsteps.GLOBAL_STEPS):   # T-245: a stopped batch's rebuild, if one is due (a batch skips these steps)
        try:
            globalsteps.settle(db, done, say=print)
        except Exception as ex:   # the set is in: a catch-up that fails stays due, it doesn't fail the ingest
            _log_failure(ctx, 'catch-up', ex, False)
    if os.path.exists(db + '-journal'):
        raise RuntimeError(f'{db}-journal left behind')
    return ctx.get('key')
