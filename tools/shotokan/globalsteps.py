r"""The whole-database steps of the ingest, once per batch (T-245, shog 2026-12-26).

Three ingest steps rebuild tables from every stored set: `baseline` (player_baseline), `combos` (character_combos for the
set's characters) and `archetypes` (player_archetypes). They took about 50 of a Quick set's 60 seconds and only the last
rebuild counts, so `cli.py queue run` skips them per set (ingest(skip=GLOBAL_STEPS)) and runs them once after its last set.
A single `review ingest` still runs them itself.

  history\sf6.db.global-pending    the marker, written before a batch's first ingest and removed when all three steps ran:
                                   {label, pid, host, since, touched, sets: [set_key], chars: [...], steps: [...], error}

While the file is there, sf6.db holds sets the three tables don't know yet. It is live while the batch that wrote it runs
(its pid, and touched in the last STALE_H hours); otherwise the rebuild is due: a batch was killed, its rebuild failed, or
the PC restarted. Then the first of these does it:
  queue run            takes the marker over and rebuilds at its end, also when every set was already in sf6.db
  review ingest        its own three steps cover the due sets' characters too, then the marker goes (settle())
  publish auto         rebuilds before it builds the site; it never publishes while the file is there
  cli.py queue finish  by hand
A manual `cli.py publish` refuses while it is there, unless --force.

  read(db) / live(d) / text(db)     the marker, whether its batch still runs, one line about it (None without one)
  begin(sets, chars, db, label)     before each batch ingest: add the set and its characters
  run(db, say)                      the steps still to do; [(step, message)] of the failed ones (the marker keeps those)
  settle(db, done)                  after a single ingest: the steps in `done` ran on the whole database
"""
import contextlib, datetime, io, json, os, socket, sys, time

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402

GLOBAL_STEPS = ('baseline', 'combos', 'archetypes')
TABLES = dict(baseline='player_baseline', combos='character_combos', archetypes='player_archetypes')
STALE_H = 2          # a batch touches the marker before every set; no batch spends this long on one
UNREADABLE = '(unreadable)'


def path(db=None):
    return os.path.abspath(db or paths.DB) + '.global-pending'


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def read(db=None):
    """The marker, or None. A file that can't be read counts as due, for every character."""
    p = path(db)
    try:
        with open(p, encoding='utf-8') as f:
            d = json.load(f)
        if not isinstance(d, dict) or not isinstance(d.get('sets'), list) or not isinstance(d.get('chars'), list):
            raise ValueError('not a marker')
        return d
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        return dict(label=UNREADABLE, sets=[], chars=None, steps=list(GLOBAL_STEPS), error=f'{p} could not be read ({type(e).__name__})')


def _write(d, db):
    p = path(db)
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False); f.flush(); os.fsync(f.fileno())   # a power cut must not lose it
    for wait in (0.05, 0.1, 0.2, 0.5, 1, None):   # Windows: fails for a moment while another process reads the marker
        try:
            return os.replace(p + '.tmp', p)
        except PermissionError:
            if wait is None: raise
            time.sleep(wait)


def _clear(db):
    with contextlib.suppress(FileNotFoundError):
        os.remove(path(db))


def live(d):
    """True while the batch that wrote the marker still runs."""
    from .store import lock
    if not d or not d.get('pid') or d.get('host') != socket.gethostname():
        return False
    try:
        age = datetime.datetime.now() - datetime.datetime.fromisoformat(d['touched'])
    except (KeyError, TypeError, ValueError):
        return False
    return age < datetime.timedelta(hours=STALE_H) and lock.pid_alive(d['pid'])


def text(db=None):
    """One line, or None without a marker."""
    d = read(db)
    if not d:
        return None
    tabs = ', '.join(TABLES[s] for s in _steps(d))
    if live(d):
        return f"{d.get('label')} is ingesting ({len(d['sets'])} sets since {d.get('since')}); {tabs} are rebuilt after its last set"
    return (f"{tabs} are out of date: {d.get('label')} added {len(d['sets'])} sets since {d.get('since') or '?'} and didn't finish the rebuild"
            + (f" ({d['error']})" if d.get('error') else '') + '; run: py tools\\cli.py queue finish')


def _steps(d):
    return [s for s in GLOBAL_STEPS if s in (d.get('steps') or GLOBAL_STEPS)]


def begin(sets=(), chars=(), db=None, label=None):
    """Before a batch's ingest: these sets (set keys) and characters need the rebuild. Takes over what an earlier batch left."""
    d = read(db) or {}
    known = d.get('chars', [])
    d = dict(label=label or f'pid {os.getpid()}', pid=os.getpid(), host=socket.gethostname(), since=d.get('since') or _now(), touched=_now(),
             sets=list(dict.fromkeys(d.get('sets', []) + list(sets))),
             chars=sorted({*known, *(c for c in chars if c)}) if known is not None else [],
             steps=list(GLOBAL_STEPS), all_chars=bool(d.get('all_chars') or known is None))
    _write(d, db)
    return d


def _chars(con, d):
    """The characters to rebuild: the marker's and those of its sets' games (a player can switch inside a set); None = all."""
    if d.get('chars') is None or d.get('all_chars'):
        return None
    out = set(d['chars']); want = set(d['sets'])
    for k, a, b in con.execute('SELECT set_key, p1_char, p2_char FROM games'):
        if k in want: out |= {a, b}
    return sorted(c for c in out if c)


def _baseline(db, d):
    import player_baseline
    player_baseline.update(db)


def _combos(db, d):
    import character_combos
    from . import store
    con = store.connect(db)   # own connection: build() commits once at its end
    try:
        ch = _chars(con, d)
        if ch is None or ch:
            character_combos.build(con, ch, quiet=True)
    finally:
        con.close()


def _archetypes(db, d):
    import player_archetype
    player_archetype.update(db)


RUN = dict(baseline=_baseline, combos=_combos, archetypes=_archetypes)


def run(db=None, say=print):
    """The marker's steps, once, for all its sets. The caller holds the sf6.db writer lock. Each step commits by itself; the
    marker goes when all ran, else it keeps the ones that failed. Returns [(step, message)] of the failed ones."""
    db = db or paths.DB
    d = read(db)
    if not d:
        return []
    from .review import ingest as I
    left, bad = _steps(d), []
    say(f"once per batch: {', '.join(TABLES[s] for s in left)} for {len(d['sets'])} sets")
    for s in list(left):
        t0 = datetime.datetime.now()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                RUN[s](db, d)
        except Exception as ex:
            I._log_failure(dict(db=db, key=None, meta=dict(set_key=f"(batch, {len(d['sets'])} sets)")), s, ex, False)
            bad.append((s, f'{type(ex).__name__}: {str(ex)[:300]}'))
            say(f'  {TABLES[s]} FAILED: {bad[-1][1]}')
            continue
        left.remove(s)
        say(f"  {TABLES[s]}: {(datetime.datetime.now() - t0).total_seconds():.0f} s")
        if left:
            _write(dict(d, steps=left), db)   # a stop here only leaves the rest
    if left:
        _write(dict(d, steps=left, pid=None, error='; '.join(f'{s}: {m}' for s, m in bad)), db)   # no pid: due, not live
        say('WARNING: ' + text(db))
    else:
        _clear(db)
    return bad


def settle(db, done, say=print):
    """After a single-set ingest whose steps `done` ran for the whole database (its `combos` step only did the set's own
    characters, so that one runs again for the due sets). Nothing without a marker, or while its batch still runs."""
    d = read(db)
    if not d or live(d):
        return
    left = [s for s in _steps(d) if s == 'combos' or s not in done]
    _write(dict(d, steps=left or ['combos'], pid=None), db)
    say(f"catching up: {d.get('label')} left {len(d['sets'])} sets without their rebuild")
    run(db, say)
