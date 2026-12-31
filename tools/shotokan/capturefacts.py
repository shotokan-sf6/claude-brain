r"""One set's captures read once, in a worker process (T-245 stage 2, shog 2026-12-26; the worker was reanalyze._work).

The ingest steps that look at the captures (reversal, burnout, timeline, safejump, install, rekka, moveframes, confirm, driveimpact,
the extras, the spectra's behaviour counts) take what a worker read beforehand, instead of each unpacking and labelling
every capture again. Used by `cli.py queue run --workers N` (quick_set) and `cli.py reanalyze` (of_set).

  of_set(ids, caps, extras=, behavior=, strict=)   -> (infos, facts)
       infos  {replay_id: the capture's info block}     -> meta['capture_infos'] of the ingest
       facts  {kind: {replay_id: facts}}                -> ingest(facts=): KINDS, 'extras' (capture_extras.process) and
              'behavior' (behavior.counts, for spectra_backfill.keep; not an ingest fact)
       extras / behavior: True, or the replay IDs that need them. strict=False: facts that raise are left out, so the step
       reads that capture itself and fails (or not) exactly as in a one-at-a-time run; strict=True raises for STRICT.
  quick_set(job)   the worker of `queue run`: the analyzer into <folder>\review\, then of_set. It never writes sf6.db, and it
                   refuses a set whose blind prediction isn't stored in sf6.db yet (the blind rule is checked here too, not
                   only by the order in queue.py).
  start_worker()   pool initializer: a worker ends when the process that started it is gone
"""
import copy, os, sys, time

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

KINDS = ('reversal', 'burnout', 'timeline', 'safejump', 'install', 'rekka', 'moveframes', 'confirm', 'driveimpact')
STRICT = KINDS[:-1]   # reanalyze: an error here fails the set before its re-ingest; Drive Impacts only warn, as their step does


def _want(which, rid):
    return which is True or bool(which) and rid in which


def _readers(info, char):
    """{kind: function(path, loaded)} for one game; install and rekka only for the characters that have them."""
    from . import reversal as RV, burnout as BO, safejump as SJ, install as IN, timeline as TL, rekka as RK, moveframes as MF, driveimpact as DI, confirm as CO
    r = dict(reversal=lambda p, ld: RV.facts_from_capture(p, ld)[:2], burnout=BO.facts_from_capture, timeline=TL.facts_from_capture,
             safejump=lambda p, ld: SJ.facts_from_capture(p, ld)[0])
    if {info.get('p1_char'), info.get('p2_char')} & set(IN.INSTALLS):
        r['install'] = IN.facts_from_capture
    if any(RK.is_rekka_char(c) for c in char.values()):   # T-110: rekka chains (Jamie)
        r['rekka'] = RK.facts_from_capture
    r['moveframes'] = MF.facts_from_capture    # T-114: the move property observations
    r['confirm'] = CO.facts_from_capture       # T-313: every contact of a ground button
    r['driveimpact'] = DI.facts_from_capture   # T-162
    return r


def of_set(ids, caps, extras=True, behavior=True, strict=False, first=None):
    """The set's infos and facts (module doc). first: the first capture, when the caller has loaded it."""
    import shared_core_analyze as A
    infos, facts = {}, {k: {} for k in KINDS + ('extras', 'behavior')}

    def take(kind, rid, fn):
        try:
            facts[kind][rid] = fn()
        except Exception:
            if strict and kind in STRICT: raise
    for n, (rid, cap) in enumerate(zip(ids, caps), 1):
        d = first if n == 1 and first is not None else A.load_capture(cap)
        first = None
        infos[rid] = copy.deepcopy(d['info'])
        char, mn = A.label_capture(d)
        ld = (d, char, mn)
        for kind, fn in _readers(infos[rid], char).items():
            take(kind, rid, lambda: fn(cap, ld))
        d = ld = None
        if _want(extras, rid):   # an error here is never the set's: capture_extras.process skips such a game
            import capture_extras as CE
            take('extras', rid, lambda: CE.facts_from_capture(cap, n, infos[rid]))
        if _want(behavior, rid):
            import behavior as B
            take('behavior', rid, lambda: dict(B.counts(cap), _v=B.VERSION))
    return infos, facts


def quick_set(j):
    """j: folder, focus, fmt, ids, db. -> {ok, infos, facts, secs} or {ok: False, err}."""
    t0 = time.time()
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        from .review import folder as FD
        try:
            pred = FD.stored_prediction(j['ids'], j['db'])
        except SystemExit as e:   # already ingested: the result is known
            return dict(ok=False, err=str(e))
        if not pred:
            return dict(ok=False, err=f"refused: no blind prediction stored in sf6.db for {', '.join(j['ids'])}")
        FD.analyze(j['folder'], j['focus'], j['fmt'], j['ids'])
        infos, facts = of_set(j['ids'], [FD.capture_path(i) for i in j['ids']])
        return dict(ok=True, infos=infos, facts=facts, secs=time.time() - t0)
    except Exception as e:
        import traceback
        return dict(ok=False, err=f'{type(e).__name__}: {e}\n' + traceback.format_exc()[-1200:])


def start_worker():
    import multiprocessing, threading
    p = multiprocessing.parent_process()
    if p is not None:
        def watch():
            p.join(); os._exit(1)   # a killed queue run must not leave workers waiting for ever
        threading.Thread(target=watch, daemon=True).start()
