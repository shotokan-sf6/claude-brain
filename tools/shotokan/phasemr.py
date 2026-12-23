r"""Recent and highest MR per ranked phase and character, from Buckler (T-190, 2026-12-23).

For a CFN ID and a phase (Buckler's season id: Phase 14 = 14) Buckler's profile page answers two POST routes
(tools\batch\buckler_phase_mr.py makes the calls, with the rankings pull's cookie, pacing and backoff):
  recent   leagueinfo                    per character: LP, league, MR and MR ranking at the END of that phase (now, for the
                                         current phase)
  highest  highest/master_rating_info    per character: the highest MR in that phase, its ranking and league
merge() joins them into one row per character the player was ranked with that phase; store() upserts the rows into
player_phase_mr (primary key cfn_id, phase, character) and records the pull in phase_mr_pulls.

phase_mr_pulls is both the record of every pull (so a player with no ranked character isn't pulled again and again) and the
queue. Who gets pulled:
  - every player of a newly ingested set: the ingest step `phasemr` (review\ingest.py, after `economy`; skipped by `cli.py
    reanalyze`, ingest.NEW_SET_ONLY) queues the set's players for the current and previous phase. It only writes queue rows: no network call inside an ingest, so a slow or
    down Buckler never slows or breaks one. A pair already pulled is queued again only when its rows can have changed:
    the current phase after REFRESH_DAYS (7) days, a past phase pulled on or before its last day (not final yet), a failed
    pull under MAX_TRIES (3) tries.
  - `cli.py review ingest` and `cli.py queue run` then call after_ingest(), which starts one background pull
    (`cli.py buckler phase-mr pull --queued --limit 40`, detached, log history\phase-mr.log) when players are queued. Never
    before the first pull by hand has succeeded (a 'done' row): the coordinator runs the first live pull. One pull at a
    time (history\phase-mr.pid); SHOTOKAN_PHASE_MR_AUTO=0 turns the background pull off.
  - by hand: `cli.py buckler phase-mr pull CFN ... [--phase N ...]`, `pull --notable` (queue every player flagged notable,
    then pull the queue), `queue CFN ... | --notable | --all`.
The pull makes its Buckler calls with no lock held and writes every CHUNK (10) players in a short job (store\lock.py
short_job: queues behind a batch, waits for its next chunk boundary), then gives the lock back. A fatal Buckler error (403
cookie, 503 maintenance, a second 405, a transient error past the retries) stops the run; what was pulled is written, the
rest stays queued. A pair that fails on its own (HTTP 404, an answer without a character list) is marked failed.

Phases: phase_of(day) / phase_window(n) from the web repo's publish.json `phases` ("Phase 14", start, end; hand-set), else
3-month phases counted from Phase 14 = 2026-11-01 (ANCHOR). default_phases() = the current and previous phase.

Blind predictions (Rule 6): a pull made after a set was played can carry the MR the set left, so a prediction reads
for_prediction(con, cfn, played_at): rows pulled before the set was played, and final rows of phases that ended before it.

Reference data, not a stat: no registry metric reads it (Rule 3 covers numbers shown as stats; these are Buckler's own).
"""
import calendar, datetime, json, os, re, sqlite3, subprocess, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

REFRESH_DAYS = 7        # the current phase is pulled again after this many days, when the player shows up again
MAX_TRIES = 3           # a failed pair is queued again until it has failed this many times
CHUNK = 10              # players per write
AUTO_LIMIT = 40         # players per background pull (about 10 minutes at 4 requests a player)
AUTO_ENV = 'SHOTOKAN_PHASE_MR_AUTO'
ANCHOR = (14, datetime.date(2026, 11, 1))   # Phase 14's start (publish.json); phases run 3 months
LOG_NAME, PID_NAME = 'phase-mr.log', 'phase-mr.pid'   # next to the database
FATAL = ('403', '405', '429', '503', '502', '504', 'HTTP 5', 'Connection', 'timed out', 'URLError')   # BucklerError texts that stop a run (any 5xx: Buckler is down, not this player)

# Buckler character_tool_name -> the character name sf6.db uses (games.p1_char / p2_char, from the captures)
CHAR_NAMES = {
    'ryu': 'Ryu', 'luke': 'Luke', 'jamie': 'Jamie', 'chunli': 'Chun-Li', 'guile': 'Guile', 'kimberly': 'Kimberly', 'juri': 'Juri',
    'ken': 'Ken', 'blanka': 'Blanka', 'dhalsim': 'Dhalsim', 'honda': 'E Honda', 'ehonda': 'E Honda', 'deejay': 'Dee Jay',
    'manon': 'Manon', 'marisa': 'Marisa', 'jp': 'JP', 'zangief': 'Zangief', 'lily': 'Lily', 'cammy': 'Cammy', 'rashid': 'Rashid',
    'aki': 'AKI', 'ed': 'Ed', 'gouki': 'Akuma', 'vega': 'M Bison', 'mbison': 'M Bison', 'terry': 'Terry', 'mai': 'Mai',
    'elena': 'Elena', 'sagat': 'Sagat', 'cviper': 'C.Viper', 'alex': 'Alex', 'ingrid': 'Ingrid', 'arjun': 'Arjun',
    'yasmine': 'Yasmine'}

COLUMNS = ('cfn_id', 'phase', 'character', 'player_id', 'buckler_char', 'recent_mr', 'recent_lp', 'recent_league_rank',
           'recent_ranking', 'master_league', 'highest_mr', 'highest_ranking', 'highest_master_league', 'fetched_at')


# ----- phases

def _add_months(d, n):
    m = d.month - 1 + n
    y, m = d.year + m // 12, m % 12 + 1
    return datetime.date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def _publish_phases():
    """{phase: (start, end)} from the web repo's publish.json `phases` (names 'Phase N'); {} when it can't be read."""
    try:
        import paths
        cfg = json.load(open(os.path.join(paths.WEB, 'publish', 'publish.json'), encoding='utf-8'))
    except (OSError, ValueError, ImportError):
        return {}
    out = {}
    for p in cfg.get('phases') or []:
        m = re.search(r'(\d+)', str(p.get('name') or ''))
        try:
            out[int(m.group(1))] = (datetime.date.fromisoformat(p['start']), datetime.date.fromisoformat(p['end']))
        except (AttributeError, KeyError, TypeError, ValueError):
            continue
    return out


def phase_window(n, listed=None):
    """(start, end) dates of phase n: publish.json when listed there, else 3-month phases from ANCHOR."""
    listed = _publish_phases() if listed is None else listed
    if n in listed:
        return listed[n]
    start = _add_months(ANCHOR[1], 3 * (n - ANCHOR[0]))
    return start, _add_months(start, 3)


def phase_of(day, listed=None):
    """The phase a date (date or 'YYYY-MM-DD...') falls in."""
    if isinstance(day, str):
        day = datetime.date.fromisoformat(day[:10])
    elif isinstance(day, datetime.datetime):
        day = day.date()
    listed = _publish_phases() if listed is None else listed
    for n, (s, e) in listed.items():
        if s <= day < e:
            return n
    months = (day.year - ANCHOR[1].year) * 12 + day.month - ANCHOR[1].month
    return ANCHOR[0] + months // 3


def current_phase(today=None):
    return phase_of(today or datetime.date.today())


def default_phases(today=None):
    c = current_phase(today)
    return [c, c - 1] if c > 0 else [c]


# ----- Buckler answers -> rows

def _char_list(body):
    """The per-character list in an answer: under a key with 'league_info' in its name (response.character_league_infos), or the
    first list of dicts that carry league_info. ValueError when there is none (an error page, a changed shape)."""
    stack = [body]
    while stack:
        x = stack.pop(0)
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, list) and ('league_info' in k or (v and all(isinstance(r, dict) and 'league_info' in r for r in v))):
                    return v
            stack.extend(v for v in x.values() if isinstance(v, (dict, list)))
        elif isinstance(x, list):
            stack.extend(v for v in x if isinstance(v, (dict, list)))
    raise ValueError('no character list in the answer')


def parse(body):
    """{buckler character id: dict(character, buckler_char, lp, league_rank, master_league, mr, ranking)} from one answer."""
    out = {}
    for r in _char_list(body):
        li = r.get('league_info') or {}
        tool = r.get('character_tool_name') or str(r.get('character_id') or '')
        if not tool:
            continue
        out[tool] = dict(character=CHAR_NAMES.get(tool) or r.get('character_name') or tool, buckler_char=tool,
                         lp=li.get('league_point'), league_rank=li.get('league_rank'), master_league=li.get('master_league'),
                         mr=li.get('master_rating'), ranking=li.get('master_rating_ranking'))
    return out


def _pos(v):
    return v if isinstance(v, (int, float)) and v > 0 else None


def merge(recent, highest):
    """One row per character ranked that phase: recent LP 0+ (Buckler sends -1 and league 39 for a character not ranked that
    phase), a recent MR, or a highest MR. MR, ranking and master league only where an MR was given (0 = below Master)."""
    rows = []
    for tool in sorted(set(recent) | set(highest)):
        r, h = recent.get(tool) or {}, highest.get(tool) or {}
        ranked = isinstance(r.get('lp'), (int, float)) and r['lp'] >= 0
        if not (ranked or _pos(r.get('mr')) or _pos(h.get('mr'))):
            continue
        rows.append(dict(character=r.get('character') or h.get('character'), buckler_char=tool,
                         recent_mr=_pos(r.get('mr')), recent_lp=r.get('lp') if ranked else None,
                         recent_league_rank=r.get('league_rank') if ranked or _pos(r.get('mr')) else None,
                         recent_ranking=_pos(r.get('ranking')) if _pos(r.get('mr')) else None,
                         master_league=r.get('master_league') if _pos(r.get('mr')) else None,
                         highest_mr=_pos(h.get('mr')), highest_ranking=_pos(h.get('ranking')) if _pos(h.get('mr')) else None,
                         highest_master_league=h.get('master_league') if _pos(h.get('mr')) else None))
    rows.sort(key=lambda x: -(x['highest_mr'] or x['recent_mr'] or 0))
    return rows


def _fatal(e):
    return type(e).__name__ == 'BucklerError' and any(k in str(e) for k in FATAL)


def pull(plan, fetch, raw=None):
    """plan {cfn: [phases]} -> yields (cfn, phase, rows, error) per pair, recent then highest. fetch(cfn, phase, kind) is
    buckler_phase_mr.fetcher() live, recorded() from a saved file, or a test's fake. A fatal Buckler error is raised (the run
    stops); any other error is yielded for that pair. raw: a list that gets every answer (the --json / --from format)."""
    for cfn, phases in plan.items():
        for phase in phases:
            try:
                ans = {}
                for kind in ('recent', 'highest'):
                    ans[kind] = fetch(str(cfn), int(phase), kind)
                    if raw is not None:
                        raw.append(dict(cfn=str(cfn), phase=int(phase), kind=kind, body=ans[kind]))
                rows = merge(parse(ans['recent']), parse(ans['highest']))
            except Exception as e:
                if _fatal(e):
                    raise
                yield str(cfn), int(phase), None, f'{type(e).__name__}: {e}'
                continue
            yield str(cfn), int(phase), rows, None


def recorded(path):
    """A fetch that answers from a saved file ({"responses": [{cfn, phase, kind, body}]}: buckler_phase_mr.py --json,
    `phase-mr pull --json`); a pair it doesn't hold raises KeyError (that pair fails, the run goes on)."""
    data = json.load(open(path, encoding='utf-8-sig'))   # -sig: a file saved by PowerShell starts with a BOM
    got ={(str(r['cfn']), int(r['phase']), r['kind']): r['body'] for r in data.get('responses') or []}

    def fetch(cfn, phase, kind):
        return got[(str(cfn), int(phase), kind)]
    fetch.summary = lambda: f'{len(got)} recorded answers from {path}'
    fetch.plan = {}
    for c, p, _ in got:
        fetch.plan.setdefault(c, [])
        if p not in fetch.plan[c]:
            fetch.plan[c].append(p)
    return fetch


# ----- sf6.db

def _now():
    return datetime.datetime.now().replace(microsecond=0)


def _iso(t):
    return t.isoformat(timespec='seconds')


def _parse_time(s):
    return datetime.datetime.fromisoformat(str(s).replace(' ', 'T')[:19])


def stale(phase, fetched_at, now=None, cur=None, listed=None):
    """Whether a done pull of (phase) made at fetched_at can have changed since: the current phase after REFRESH_DAYS days,
    a past phase pulled on or before its last day."""
    if not fetched_at:
        return True
    now = now or _now()
    cur = current_phase(now.date()) if cur is None else cur
    if phase < cur:
        return _parse_time(fetched_at).date() <= phase_window(phase, listed)[1]
    return now - _parse_time(fetched_at) > datetime.timedelta(days=REFRESH_DAYS)


def queue(con, cfns, phases, by, now=None):
    """Queue (cfn, phase) pairs not pulled yet, or pulled but stale, or failed under MAX_TRIES tries. Writes through con, no
    commit (the ingest step's savepoint, or the caller's). Returns how many pairs were queued."""
    now = now or _now()
    listed = _publish_phases()
    cur = phase_of(now.date(), listed)
    n = 0
    for cfn in dict.fromkeys(str(c) for c in cfns if c):
        for ph in phases:
            row = con.execute('SELECT status, fetched_at, tries FROM phase_mr_pulls WHERE cfn_id = ? AND phase = ?', (cfn, ph)).fetchone()
            if row is None:
                con.execute("INSERT INTO phase_mr_pulls (cfn_id, phase, status, queued_at, queued_by, tries) VALUES (?, ?, 'queued', ?, ?, 0)",
                            (cfn, ph, _iso(now), by))
                n += 1
            elif (row[0] == 'done' and stale(ph, row[1], now, cur, listed)) or (row[0] == 'failed' and (row[2] or 0) < MAX_TRIES):
                con.execute("UPDATE phase_mr_pulls SET status = 'queued', queued_at = ?, queued_by = ? WHERE cfn_id = ? AND phase = ?",
                            (_iso(now), by, cfn, ph))
                n += 1
    return n


def queue_set(con, set_key, now=None):
    """The ingest step: the set's players (games p1 / p2, by CFN ID) queued for the current and previous phase."""
    cfns = [r[0] for r in con.execute(
        'SELECT DISTINCT p.cfn_id FROM games g JOIN players p ON p.player_id IN (g.p1_player_id, g.p2_player_id) '
        'WHERE g.set_key = ? AND p.cfn_id IS NOT NULL AND p.cfn_id != ""', (set_key,))]
    now = now or _now()
    return len(cfns), queue(con, cfns, default_phases(now.date()), set_key, now)


def store(con, cfn, phase, rows, fetched_at):
    """Upsert one pair's rows and mark the pull done (no commit)."""
    cfn = str(cfn)
    pid = con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (cfn,)).fetchone()
    pid = pid[0] if pid else None
    cols = COLUMNS
    upd = ', '.join(f'{c} = excluded.{c}' for c in cols if c not in ('cfn_id', 'phase', 'character'))
    for r in rows:
        v = dict(r, cfn_id=cfn, phase=int(phase), player_id=pid, fetched_at=fetched_at)
        con.execute(f"INSERT INTO player_phase_mr ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))}) "
                    f"ON CONFLICT (cfn_id, phase, character) DO UPDATE SET {upd}", [v.get(c) for c in cols])
    con.execute("INSERT INTO phase_mr_pulls (cfn_id, phase, status, fetched_at, characters, tries, error) VALUES (?, ?, 'done', ?, ?, 1, NULL) "
                "ON CONFLICT (cfn_id, phase) DO UPDATE SET status = 'done', fetched_at = excluded.fetched_at, "
                "characters = excluded.characters, tries = COALESCE(phase_mr_pulls.tries, 0) + 1, error = NULL",
                (cfn, int(phase), fetched_at, len(rows)))


def fail(con, cfn, phase, error, at):
    con.execute("INSERT INTO phase_mr_pulls (cfn_id, phase, status, fetched_at, tries, error) VALUES (?, ?, 'failed', ?, 1, ?) "
                "ON CONFLICT (cfn_id, phase) DO UPDATE SET status = 'failed', tries = COALESCE(phase_mr_pulls.tries, 0) + 1, "
                "error = excluded.error", (str(cfn), int(phase), at, str(error)[:500]))


def for_prediction(con, cfn_id, played_at):
    """Rows a blind prediction of a set played at played_at ('YYYY-MM-DD[ HH:MM]') may read (Rule 6): pulled before the set
    was played, or final rows (pulled after their phase's last day) of a phase that ended before it. Dicts, newest phase first."""
    played = str(played_at).replace('T', ' ')
    day = played[:10]
    listed = _publish_phases()
    cur = con.execute(f"SELECT {', '.join(COLUMNS)} FROM player_phase_mr WHERE cfn_id = ? "
                      "ORDER BY phase DESC, COALESCE(highest_mr, recent_mr, 0) DESC", (str(cfn_id),))
    out = []
    for row in cur:
        r = dict(zip(COLUMNS, row))
        at = str(r['fetched_at'] or '').replace('T', ' ')
        end = phase_window(r['phase'], listed)[1].isoformat()
        if (at and at <= played) or (end < day and at[:10] > end):
            out.append(r)
    return out


def queued(db, exclude=(), limit=None):
    """{cfn: [phases]} waiting in the queue, oldest first (read-only)."""
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try:
        rows = con.execute("SELECT cfn_id, phase FROM phase_mr_pulls WHERE status = 'queued' ORDER BY queued_at, cfn_id, phase DESC").fetchall()
    finally:
        con.close()
    plan = {}
    for cfn, ph in rows:
        if cfn in exclude:
            continue
        if cfn not in plan and limit is not None and len(plan) >= limit:
            continue
        plan.setdefault(cfn, []).append(ph)
    return plan


def _write(db, results, say=print):
    """Write pulled results [(cfn, phase, rows, error, at)] in one short job (store\\lock.py), then give the lock back."""
    from . import store as S
    from .store import lock
    p = lock.path(db)
    held = p in lock._held
    with lock.short_job('phase-mr', db, say=say):
        con = S.connect(db)
        try:
            for cfn, ph, rows, err, at in results:
                if err:
                    fail(con, cfn, ph, err, at)
                else:
                    store(con, cfn, ph, rows, at)
            con.commit()
        finally:
            con.close()
    while not held and p in lock._held:   # the process lock short_job / connect took: released now, not at exit
        lock.release(db)


def run(db, fetch, plan=None, from_queue=False, limit=None, chunk=CHUNK, say=print, raw=None, dry=False):
    """Pull plan {cfn: [phases]} (or the queue, from_queue) and write every chunk players. Returns a summary dict. A fatal
    Buckler error stops the run after what was pulled is written (summary 'stopped')."""
    from .store import lock
    buf, tried, out = [], set(), dict(players=0, pairs=0, characters=0, failed=0, unwritten=0, stopped=None)

    def flush(final=False):
        if not buf or dry:
            buf.clear(); return
        try:
            _write(db, list(buf), say)
            buf.clear()
        except lock.Locked as e:
            say(f'  sf6.db busy, {len(buf)} results kept for the next write: {e}')
            if final:
                out['unwritten'] = len(buf)

    def pairs():
        if not from_queue:
            yield from (plan or {}).items()
            return
        while True:
            left = None if limit is None else limit - out['players']
            if left is not None and left <= 0:
                return
            q = queued(db, exclude=tried, limit=left)
            if not q:
                return
            yield from q.items()

    try:
        for cfn, phases in pairs():
            if limit is not None and out['players'] >= limit:
                break
            tried.add(cfn)
            for c, ph, rows, err in pull({cfn: phases}, fetch, raw=raw):
                buf.append((c, ph, rows, err, _iso(_now())))
                out['pairs'] += 1
                if err:
                    out['failed'] += 1
                    say(f'  {c} phase {ph}: failed ({err})')
                else:
                    out['characters'] += len(rows)
                    best = ', '.join(f"{r['character']} {r['highest_mr'] or r['recent_mr'] or 'LP ' + str(r['recent_lp'])}" for r in rows[:3])
                    say(f'  {c} phase {ph}: {len(rows)} characters' + (f' ({best})' if best else ''))
            out['players'] += 1
            if out['players'] % chunk == 0:
                flush()
    except Exception as e:
        if not _fatal(e):
            raise
        out['stopped'] = str(e)
        say(f'stopped: {e} (what was pulled is written; the rest stays queued)')
    finally:
        flush(final=True)
    if out['unwritten']:
        say(f"  {out['unwritten']} results not written (sf6.db stayed busy); those players stay queued")
    return out


# ----- background pull after an ingest

def _pid_path(db):
    return os.path.join(os.path.dirname(os.path.abspath(db)), PID_NAME)


def running(db):
    """The pid of a live pull (history\\phase-mr.pid), else None."""
    from .store import lock
    try:
        pid = int(open(_pid_path(db), encoding='utf-8').read().strip() or 0)
    except (OSError, ValueError):
        return None
    return pid if pid and lock.pid_alive(pid) else None


def claim(db):
    """Take the one-pull-at-a-time marker; False when another live pull holds it. Released by release_claim()."""
    p = _pid_path(db)
    for _ in range(2):
        try:
            fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if running(db):
                return False
            try:
                os.remove(p)   # a dead pull's marker
            except OSError:
                return False
            continue
        os.write(fd, str(os.getpid()).encode()); os.close(fd)
        return True
    return False


def release_claim(db):
    try:
        if int(open(_pid_path(db), encoding='utf-8').read().strip() or 0) == os.getpid():
            os.remove(_pid_path(db))
    except (OSError, ValueError):
        pass


def _spawn(cmd, log):
    env = {k: v for k, v in os.environ.items() if k != 'SHOTOKAN_SESSION'}   # its own short jobs, not the caller's session
    out = open(log, 'a', encoding='utf-8')
    kw = dict(stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, env=dict(env, PYTHONUTF8='1'),
              close_fds=True)
    if os.name == 'nt':
        kw['creationflags'] = getattr(subprocess, 'DETACHED_PROCESS', 0x8) | getattr(subprocess, 'CREATE_NEW_PROCESS_GROUP', 0x200)
    else:
        kw['start_new_session'] = True
    try:
        return subprocess.Popen(cmd, **kw)
    finally:
        out.close()   # the child keeps its own handle


def after_ingest(db=None, spawn=None, say=print):
    """After `review ingest` / `queue run`: start one background pull of the queued players, when the background pull is on
    (SHOTOKAN_PHASE_MR_AUTO not 0), the first pull by hand has succeeded, players are queued and no pull is running.
    Never raises; returns the number of queued players it started a pull for, else None."""
    try:
        if str(os.environ.get(AUTO_ENV, '1')).lower() in ('0', 'off', 'no', 'false'):
            return None
        if db is None:
            import paths
            db = paths.DB
        if not os.path.exists(db):
            return None
        con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        try:
            if not con.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'phase_mr_pulls'").fetchone():
                return None
            if not con.execute("SELECT 1 FROM phase_mr_pulls WHERE status = 'done' LIMIT 1").fetchone():
                return None   # the first live pull is run by hand (T-190)
            n = con.execute("SELECT COUNT(DISTINCT cfn_id) FROM phase_mr_pulls WHERE status = 'queued'").fetchone()[0]
        finally:
            con.close()
        if not n or running(db):
            return None
        log = os.path.join(os.path.dirname(os.path.abspath(db)), LOG_NAME)
        cmd = [sys.executable, os.path.join(TOOLS, 'cli.py'), 'buckler', 'phase-mr', 'pull', '--queued', '--limit', str(AUTO_LIMIT),
               '--db', os.path.abspath(db), '--quiet-if-busy']
        (spawn or _spawn)(cmd, log)
        say(f'phase MR: pulling {min(n, AUTO_LIMIT)} of {n} queued players from Buckler in the background (log {log})')
        return n
    except Exception as e:   # a hook: never breaks the ingest that called it
        say(f'phase MR: background pull not started ({type(e).__name__}: {e})')
        return None


# ----- cli.py buckler phase-mr

USAGE = r"""cli.py buckler phase-mr pull [CFN ...] [--phase N ...] [--queued] [--notable] [--limit N] [--dry] [--json RAW] [--from RAW]
                              [--delay S] [--cookie-file F] [--db PATH]
       cli.py buckler phase-mr queue (CFN ... | --notable | --all) [--phase N ...] [--db PATH]
       cli.py buckler phase-mr show CFN [--db PATH]  |  status [--db PATH]"""


def _live_fetch(a, say):
    try:
        sys.path.insert(0, os.path.join(TOOLS, 'batch'))
        import buckler_phase_mr as B
    except ImportError as e:
        raise SystemExit(f'phase MR: tools\\batch\\buckler_phase_mr.py not found ({e})')
    try:
        return B.fetcher(a.cookie_file, a.delay, False, say)
    except SystemExit as e:   # load_cookie: no cookie set
        raise SystemExit(f'phase MR: {e}')


def _notables(db):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try:
        return [r[0] for r in con.execute("SELECT DISTINCT p.cfn_id FROM player_flags f JOIN players p ON p.player_id = f.player_id "
                                          "WHERE f.flag = 'notable' AND p.cfn_id IS NOT NULL AND p.cfn_id != '' ORDER BY p.cfn_id")]
    finally:
        con.close()


def _queue_write(db, cfns, phases, by, say=print):
    from . import store as S
    from .store import lock
    p = lock.path(db)
    held = p in lock._held
    with lock.short_job('phase-mr-queue', db, say=say):
        con = S.connect(db)
        try:
            n = queue(con, cfns, phases, by); con.commit()
        finally:
            con.close()
    while not held and p in lock._held:
        lock.release(db)
    return n


def main(argv):
    import argparse
    sub = argv[0] if argv else None
    rest = argv[1:]
    ap = argparse.ArgumentParser(prog=f'cli.py buckler phase-mr {sub or ""}'.strip(), usage=USAGE)
    ap.add_argument('cfn', nargs='*')
    ap.add_argument('--phase', type=int, action='append')
    ap.add_argument('--db')
    if sub == 'pull':
        for f in ('--queued', '--notable', '--dry', '--quiet-if-busy'):
            ap.add_argument(f, action='store_true')
        ap.add_argument('--limit', type=int)
        ap.add_argument('--json'); ap.add_argument('--from', dest='from_file')
        ap.add_argument('--delay', type=float, default=2.5); ap.add_argument('--cookie-file')
    elif sub == 'queue':
        ap.add_argument('--notable', action='store_true'); ap.add_argument('--all', action='store_true')
    elif sub not in ('show', 'status'):
        print(USAGE); return 2
    a = ap.parse_args(rest)
    import paths
    db = a.db or paths.DB
    if not os.path.exists(db):
        raise SystemExit(f'phase MR: no database at {db}')
    say = lambda m: print(m, flush=True)
    phases = a.phase or default_phases()
    try:
        if sub == 'status':
            con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
            st = con.execute('SELECT status, COUNT(*), COUNT(DISTINCT cfn_id) FROM phase_mr_pulls GROUP BY status ORDER BY status').fetchall()
            n = con.execute('SELECT COUNT(*), COUNT(DISTINCT cfn_id), MAX(fetched_at) FROM player_phase_mr').fetchone()
            con.close()
            print('pulls: ' + (', '.join(f'{s} {k} pairs ({p} players)' for s, k, p in st) or 'none'))
            print(f'player_phase_mr: {n[0]} rows, {n[1]} players, newest {n[2] or "-"}; current phase {current_phase()}'
                  + (f'; a pull is running (pid {running(db)})' if running(db) else ''))
            return 0
        if sub == 'show':
            if not a.cfn:
                print(USAGE); return 2
            con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
            for cfn in a.cfn:
                rows = con.execute('SELECT phase, character, recent_mr, recent_lp, recent_league_rank, highest_mr, highest_ranking, fetched_at '
                                   'FROM player_phase_mr WHERE cfn_id = ? ORDER BY phase DESC, COALESCE(highest_mr, recent_mr, 0) DESC', (cfn,)).fetchall()
                print(f'{cfn}: {len(rows)} rows')
                for ph, ch, rm, lp, lr, hm, hr, at in rows:
                    print(f'  phase {ph:<3} {ch:<10} recent {rm or "-":<5} (league {lr}, LP {lp})  highest {hm or "-":<5} (#{hr or "-"})  {at}')
            con.close()
            return 0
        if sub == 'queue':
            cfns = list(a.cfn)
            if a.notable:
                cfns += _notables(db)
            if a.all:
                con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
                cfns += [r[0] for r in con.execute("SELECT cfn_id FROM players WHERE cfn_id IS NOT NULL AND cfn_id != ''")]
                con.close()
            if not cfns:
                print(USAGE); return 2
            n = _queue_write(db, cfns, phases, 'notable' if a.notable else ('all' if a.all else 'cli'), say)
            print(f'queued {n} pairs ({len(set(cfns))} players, phases {", ".join(map(str, phases))})')
            return 0
        # pull
        if not (a.cfn or a.queued or a.notable or a.from_file):
            print(USAGE); return 2
        if a.from_file and (a.queued or a.notable):
            print('--from stores the pairs the file holds; it does not combine with --queued / --notable'); return 2
        if a.notable and not a.dry:
            n = _queue_write(db, _notables(db), phases, 'notable', say)
            say(f'queued {n} notable pairs')
        if not claim(db):
            if a.quiet_if_busy:
                return 0
            print(f'phase MR: another pull is running (pid {running(db)}); try again when it ends'); return 1
        try:
            fetch = recorded(a.from_file) if a.from_file else _live_fetch(a, say)
            raw = [] if a.json else None
            if a.from_file:   # only the pairs the file holds (a pair it lacks would be marked failed)
                plan = {c: p for c, p in fetch.plan.items() if not a.cfn or c in a.cfn}
                plan = {c: [x for x in p if not a.phase or x in a.phase] for c, p in plan.items()}
                plan, from_queue = {c: p for c, p in plan.items() if p}, False
            elif a.cfn or (a.notable and a.dry):   # a dry --notable run pulls the notables without queueing them
                plan, from_queue = {c: phases for c in (a.cfn or _notables(db))}, False
            else:
                plan, from_queue = None, True
            say(f"phase MR pull{' (dry run: nothing written)' if a.dry else ''}: "
                + ('the queue' if from_queue else f'{len(plan)} players') + (f', at most {a.limit} players' if a.limit else ''))
            out = run(db, fetch, plan=plan, from_queue=from_queue, limit=a.limit, say=say, raw=raw, dry=a.dry)
            say(f"done: {out['players']} players, {out['pairs']} phase pulls, {out['characters']} character rows, {out['failed']} failed"
                + (f"; stopped: {out['stopped']}" if out['stopped'] else '') + f'; pacing: {fetch.summary()}')
            if a.json:
                with open(a.json, 'w', encoding='utf-8') as fh:
                    json.dump(dict(pulled_at=_iso(_now()), responses=raw), fh, ensure_ascii=False, indent=1)
                say(f'raw answers -> {a.json}')
            return 1 if out['stopped'] else 0
        finally:
            release_claim(db)
    except sqlite3.OperationalError as e:
        if 'phase_mr' in str(e):
            raise SystemExit(f'no phase MR tables yet ({e}): py tools{os.sep}cli.py db migrate (after the T-190 code has landed)')
        raise
