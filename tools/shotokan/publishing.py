r"""Publishing the site from the command line (2026-12-15).

  prepare()        what `cli.py publish` runs before the web repo's publish.py builds a snapshot: metric_defs current,
                   sf6.db backup retention, local build retention, the capture queue sync, the manual (a leak stops it)
  prune_builds()   local build retention in the web checkout's publish\out (shog, 2026-12-15): the newest 3 builds, plus the
                   newest build of each of the last 7 days; stray .db.gz / .part files over 2 hours old. Only top-level
                   shotokan_web-* files; nothing else in the folder is touched. `cli.py publish prune [--dry]`
  fingerprint()    a content fingerprint of everything a snapshot is built from: the sf6.db tables publish.py copies (its
                   SOURCE / SOURCE_ONLY, read from its source, only the columns it keeps), the folders publish.json points
                   at (observations, reports, frame data, combo libraries, the manual store), the manual's sources and the
                   CHANGELOGs, publish.json, the publisher's code, metrics.py and the schema / layer files
  auto()           `cli.py publish auto`: the hourly data-only publish (Task Scheduler runs tools\batch\publish_auto.ps1).
                   Publishes only when the fingerprint changed since the last upload; no findings recount (that stays with
                   manual publishes). Never prompts, commits, pushes or rebuilds the server container. Defers, logging
                   "code not approved: <files>", while tools\ differs from the approved code (codegate.py, T-83), and
                   "publish hold: ..." while a `code finish` run hasn't ended well (publishhold.py, T-223).
                   A queue run that stopped before its once-per-batch steps (globalsteps.py, T-245): they run here first.

State: tools\batch\publish_auto.json (the fingerprint of the last upload, auto or manual through `cli.py publish`, and of
recent builds). Log: tools\batch\publish_auto.log, one line per run; the full output of the latest run in
publish_auto_last.log, and of every failing run in publish_auto_failures.log (rotated at 2 MB, 3 kept). The upload target and the admin SSH alias for the health check come from
publish.json (`upload_target`, `admin_host`), not from this file.
"""
import ast, contextlib, datetime, glob, hashlib, io, json, os, pathlib, re, subprocess, sys, time, traceback

import paths

TOOLS = paths.TOOLS
WEB = paths.WEB
PUBLISH_DIR = os.path.join(WEB, 'publish')
PUBLISH_PY = os.path.join(PUBLISH_DIR, 'publish.py')
CONFIG = os.path.join(PUBLISH_DIR, 'publish.json')
OUT = os.path.join(PUBLISH_DIR, 'out')
BATCH = os.path.join(TOOLS, 'batch')
STATE = os.path.join(BATCH, 'publish_auto.json')
LOG = os.path.join(BATCH, 'publish_auto.log')
FAIL_LOG = os.path.join(BATCH, 'publish_auto_failures.log')
LAST_LOG = os.path.join(BATCH, 'publish_auto_last.log')   # the whole output of the latest run (overwritten each run)
LOCK = os.path.join(BATCH, 'publish_auto.lock')

QUIET_S = 600              # a build in publish\out this recent defers the run (T-150: sf6.db writes no longer do)
BUILD_TIMEOUT = 1800       # publish.py --dry-run (about 1-2 minutes today)
UPLOAD_TIMEOUT = 2400      # publish.py --upload: gzip + scp + swap (publish.py's own ssh / scp time out sooner)
SSH_OPTS = ['-o', 'BatchMode=yes', '-o', 'ConnectTimeout=20']   # a locked ssh-agent fails at once instead of waiting
BUILD_RX = re.compile(r'^shotokan_web-(\d{8})-(\d{6})\.db$')
STRAY_RX = re.compile(r'^shotokan_web-.*\.(db\.gz|part)$')


# ---- small helpers -----------------------------------------------------------------------------------------------------

def _uri(db):
    """db as a file: URI (T-150, checker): pathlib escapes '#', '%', '?' and spaces that a raw f'file:{db}' would misread."""
    return pathlib.Path(db).resolve().as_uri()


def _cfg():
    return json.load(open(CONFIG, encoding='utf-8'))


def _env():
    """Environment for publish.py and ssh: UTF-8 output, and on Windows the system OpenSSH first on PATH (Git Bash's scp
    can't reach the Windows ssh-agent, 2026-11-25)."""
    env = dict(os.environ, PYTHONUTF8='1', PYTHONIOENCODING='utf-8')
    if os.name == 'nt':
        ossh = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH')
        if os.path.isdir(ossh):
            env['PATH'] = ossh + os.pathsep + env.get('PATH', '')
    return env


def _ssh():
    if os.name == 'nt':
        p = os.path.join(os.environ.get('SystemRoot', r'C:\Windows'), 'System32', 'OpenSSH', 'ssh.exe')
        if os.path.isfile(p):
            return p
    return 'ssh'


def _run(cmd, timeout):
    """(exit code, combined output). A timeout is exit code -9 with a note."""
    try:
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, env=_env(),
                           timeout=timeout, encoding='utf-8', errors='replace')
        return r.returncode, r.stdout or ''
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or '')
        return -9, out + f'\n(timed out after {timeout} s)'


def _load_state():
    try:
        return json.load(open(STATE, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _save_state(st):
    os.makedirs(BATCH, exist_ok=True)
    tmp = STATE + '.tmp'
    json.dump(st, open(tmp, 'w', encoding='utf-8'), indent=1)
    os.replace(tmp, STATE)


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


class _Tee(io.TextIOBase):
    """stdout to the console and a buffer (the failure log gets the whole run)."""
    def __init__(self, real, buf):
        self.real, self.buf = real, buf

    def write(self, s):
        self.buf.append(s)
        try:
            self.real.write(s)
        except Exception:
            pass
        return len(s)

    def flush(self):
        try:
            self.real.flush()
        except Exception:
            pass


# ---- local build retention ---------------------------------------------------------------------------------------------

def prune_builds(apply=False, keep_newest=3, daily_days=7, today=None, protect=(), out=OUT, stray_age_h=2):
    """Builds in publish\\out to keep and to delete: the newest keep_newest, plus the newest build of each of the last
    daily_days days (today included), plus any name in protect; stray shotokan_web-*.db.gz / *.part files older than
    stray_age_h hours (an upload that died; publish.py removes its .gz itself). Dates come from the file name. Returns
    (keep, drop) lists of paths; deletes the drop list only with apply=True. Nothing but top-level shotokan_web-* files is
    looked at."""
    today = today or datetime.date.today()
    if not os.path.isdir(out):
        return [], []
    names = os.listdir(out)
    builds = sorted((n for n in names if BUILD_RX.match(n)), key=lambda n: BUILD_RX.match(n).groups(), reverse=True)
    keep = set(builds[:keep_newest]) | {os.path.basename(p) for p in protect}
    for back in range(daily_days):
        day = (today - datetime.timedelta(days=back)).strftime('%Y%m%d')
        same = [n for n in builds if BUILD_RX.match(n).group(1) == day]
        if same:
            keep.add(same[0])
    drop = [n for n in builds if n not in keep]
    now = time.time()
    drop += [n for n in names if STRAY_RX.match(n) and now - os.path.getmtime(os.path.join(out, n)) > stray_age_h * 3600]
    keep_p = [os.path.join(out, n) for n in builds if n in keep]
    drop_p = [os.path.join(out, n) for n in drop]
    if apply:
        for p in drop_p:
            try:
                os.remove(p)
            except OSError as e:
                print(f'prune: could not delete {os.path.basename(p)} ({e})')
    return keep_p, drop_p


def _size(fs):
    return sum(os.path.getsize(f) for f in fs if os.path.exists(f))


def prune_report(apply):
    keep, drop = prune_builds(apply=False)
    gb_drop = _size(drop) / 1e9
    lines = [f"builds: keep {len(keep)} ({_size(keep) / 1e9:.1f} GB); {'deleting' if apply else 'would delete'} {len(drop)} ({gb_drop:.1f} GB)"]
    if apply:
        prune_builds(apply=True)
    return keep, drop, lines


# ---- what `cli.py publish` runs before publish.py ----------------------------------------------------------------------

def prune_backups_step(db=None):
    """The publish's sf6.db backup prune (T-150 Q5): applied only once shog has run the first `db prune-backups --apply`
    (store.prune_applied, the <db>.prune-applied flag); a dry run until then. Returns (applied, keep, drop)."""
    from shotokan import store
    db = db or paths.DB
    applied = store.prune_applied(db)
    keep, drop = store.prune_backups(db, apply=applied)
    return applied, keep, drop


def prepare(protect=()):
    """metric_defs current, sf6.db backup retention, local build retention, capture queue sync, the manual (raises
    manual.Leak). Prints what it did.
    T-150: the sf6.db writes (metric_defs, the capture queue sync) need the writer lock; while someone else holds it they
    are skipped (the build reads a VACUUM INTO copy, snapshot_copy, so it needs no lock). The backup prune runs only once
    shog has applied the first prune by hand (store.prune_applied); until then it reports what it would delete."""
    from shotokan import store
    from shotokan.store import lock as DBL
    try:
        con = store.connect(paths.DB); ch = store.ensure(con, paths.DB); con.close()   # metric_defs current before the snapshot copies it
        if ch: print('store:', '; '.join(ch))
        can_write = True
    except DBL.Locked as e:
        print(f'store: writes skipped while the writer lock is held ({str(e).splitlines()[0][:200]})'); can_write = False
    applied, k, d = prune_backups_step(paths.DB)   # retention (T-150 Q5); automatic only after shog's first --apply
    if d and applied:
        print(f'backups: deleted {len(d)} outside the retention rule, {len(k)} kept')
    elif d:
        print(f'backups: {len(d)} outside the retention rule, not deleted: the first prune is shog\'s call '
              f'(py tools\\cli.py db prune-backups, then --apply)')
    keep, drop = prune_builds(apply=True, protect=protect)   # local builds (2026-12-15): newest 3 + newest per day for 7 days
    if drop: print(f'builds: deleted {len(drop)} in publish\\out outside the retention rule, {len(keep)} kept')
    try:   # capture queue (2026-12-15): replays now in replays\ or sf6.db (e.g. another PC's, via inbox import) -> recorded
        from shotokan.intake import wanted as W
        con = store.connect(paths.DB, readonly=True)
        n_open = con.execute("SELECT COUNT(*) FROM capture_queue WHERE status IN ('wanted', 'failed')").fetchone()[0]; con.close()
        if n_open and can_write:   # Rule 8: sync writes, so a backup first (once per lock window, T-150)
            print('backup:', store.backup_recent(paths.DB, 'publish-queue'))
            print('capture queue:', dict(W.sync()) or 'no changes')
    except Exception as e:   # bookkeeping, as in batch_record.py: never stop a publish over it (publish.py marks live replays anyway)
        print(f'capture queue not synced ({e})')
    from shotokan import manual as MN   # the site manual (2026-12-15): today's version; a leak stops the publish
    MN.build()


PRIVATE_COLUMNS = {'after_block': ('next_contact', 'gap')}   # gap can rest on Capcom's or the wiki's startup, which the site never carries


def strip_private(path):
    """Take what stays internal out of the publish copy (T-250; T-313): the act_* and hc_* counters only internal metrics use (the site's set
    page and the MCP's get_set hand out every stored counter), and the values of PRIVATE_COLUMNS. A counter a public metric uses is never
    dropped: of the hit confirms only hc_cancel_hit_late and hc_drc_blk_low go. -> rows deleted."""
    import sqlite3
    from shotokan import metrics as M
    public = {k for m in M.ALL if m.key not in M.INTERNAL for k in m.stored()}
    if os.path.exists(paths.DB) and os.path.samefile(path, paths.DB): raise ValueError(f'refused: {path} is sf6.db, not a publish copy')
    keys = sorted({k for m in M.ALL if m.key in M.INTERNAL for k in m.stored() if k.startswith(('act_', 'hc_'))} - public)
    con = sqlite3.connect(path); n = 0
    try:
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        for t in ('set_stats', 'game_stats'):
            if t in have and keys: n += con.execute(f"DELETE FROM {t} WHERE metric IN ({','.join('?' * len(keys))})", keys).rowcount
        for t, cols in PRIVATE_COLUMNS.items():
            for c in {r[1] for r in con.execute(f'PRAGMA table_info({t})')} & set(cols):   # emptied, not dropped: DROP COLUMN stumbles over schema.sql's comments
                con.execute(f'UPDATE {t} SET {c} = NULL WHERE {c} IS NOT NULL')
        con.commit()
    finally:
        con.close()
    return n


@contextlib.contextmanager
def snapshot_copy(db=None):
    """T-150 Q6 (shog 2026-12-19): a frozen copy of sf6.db for the publish build. VACUUM INTO from a read-only connection
    (consistent while writers carry on, no writer lock needed) into a new folder under the system temp directory (outside
    the repos), named sf6.db so the snapshot's source_name stays the same; the folder is deleted afterwards. What must not reach
    the site is taken out of the copy first (strip_private)."""
    import shutil, sqlite3, tempfile
    db = db or paths.DB
    d = tempfile.mkdtemp(prefix='shotokan-publish-')
    out = os.path.join(d, os.path.basename(db))
    try:
        con = sqlite3.connect(f'{_uri(db)}?mode=ro', uri=True)
        try:
            con.execute('VACUUM INTO ?', (out,))
        finally:
            con.close()
        strip_private(out)
        yield out
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---- fingerprint -------------------------------------------------------------------------------------------------------

def _publish_tables():
    """{table: (columns kept or None = all minus drop, drop list)} and KEEP_SETTINGS, read from publish.py's source (no
    import: it pulls in the derive modules)."""
    tree = ast.parse(open(PUBLISH_PY, encoding='utf-8').read())
    vals = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) \
                and node.targets[0].id in ('SOURCE', 'SOURCE_ONLY', 'KEEP_SETTINGS'):
            vals[node.targets[0].id] = ast.literal_eval(node.value)
    tables = {t: (None, drop or []) for t, drop in vals.get('SOURCE', {}).items()}
    tables.update({t: (cols, []) for t, cols in vals.get('SOURCE_ONLY', {}).items()})
    return tables, tuple(vals.get('KEEP_SETTINGS', ()))


def _input_files(cfg):
    """{group: [files]} the snapshot is built from, besides sf6.db."""
    base = os.path.dirname(CONFIG)
    d = lambda k: os.path.join(base, cfg[k]) if cfg.get(k) else None
    g = {}
    for key, pat in (('observations_dir', '*.md'), ('reports_dir', '*.html'), ('frame_data_dir', '*.json'),
                     ('combo_library_dir', '*.json')):
        if d(key):
            g[key.replace('_dir', '')] = sorted(glob.glob(os.path.join(d(key), pat)))
    if d('manual_dir'):
        g['manual store'] = [os.path.join(d('manual_dir'), f) for f in ('versions.json', 'timeline.json')]
    try:
        from shotokan import manual as MN
        g['manual sources'] = sorted({MN._src(o, r) for _, _, o, r, _ in MN.sources()} | {p for _, p in MN.CHANGELOGS})
    except Exception:
        pass
    g['publish.json'] = [CONFIG]
    g['publisher code'] = [PUBLISH_PY, os.path.join(PUBLISH_DIR, 'common.py'), os.path.join(PUBLISH_DIR, 'schema.sql')] \
        + sorted(glob.glob(os.path.join(PUBLISH_DIR, 'derive', '*.py')))
    g['registry'] = [os.path.join(TOOLS, 'shotokan', 'metrics.py'), os.path.join(TOOLS, 'shotokan', 'store', 'schema.sql'),
                     os.path.join(TOOLS, 'shotokan', 'store', 'layers.py')]
    return g


def _db_files(db):
    return [db, db + '-wal']


def quick_stat(cfg=None, db=None):
    """A digest of (path, mtime, size) for sf6.db, its WAL and every input file: equal means nothing can have changed."""
    cfg = cfg or _cfg(); db = db or paths.DB
    h = hashlib.blake2b(digest_size=16)
    for p in _db_files(db) + [f for fs in _input_files(cfg).values() for f in fs]:
        try:
            s = os.stat(p); h.update(f'{p}|{s.st_mtime_ns}|{s.st_size}\n'.encode())
        except OSError:
            h.update(f'{p}|missing\n'.encode())
    return h.hexdigest()


def fingerprint(cfg=None, db=None):
    """{'content': {part: digest}, 'sets': [count, newest ingested_at, newest played_date], 'stat': quick_stat}.
    Reads sf6.db read-only (never touches its WAL)."""
    import sqlite3
    cfg = cfg or _cfg(); db = db or paths.DB
    stat = quick_stat(cfg, db)
    con = sqlite3.connect(f'{_uri(db)}?mode=ro', uri=True)
    tables, keep_settings = _publish_tables()
    content = {}
    for t in sorted(tables):
        cols_have = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]
        if not cols_have:
            continue
        only, drop = tables[t]
        cols = [c for c in cols_have if (c in only if only is not None else c not in drop)]
        sql = f'SELECT {", ".join(chr(34) + c + chr(34) for c in cols)} FROM "{t}"'
        if t == 'settings' and keep_settings and 'key' in cols:
            sql += ' WHERE key IN (%s)' % ','.join('?' * len(keep_settings))
        h = hashlib.blake2b(digest_size=16)
        cur = con.execute(sql, keep_settings if 'WHERE' in sql else ())
        while True:
            rows = cur.fetchmany(50000)
            if not rows:
                break
            h.update(repr(rows).encode())
        content['db:' + t] = h.hexdigest()
    sets = list(con.execute('SELECT COUNT(*), MAX(ingested_at), MAX(played_date) FROM sets').fetchone())
    con.close()
    for group, fs in _input_files(cfg).items():
        h = hashlib.blake2b(digest_size=16)
        for p in fs:
            try:
                h.update(p.encode() + b'|' + hashlib.blake2b(open(p, 'rb').read(), digest_size=16).digest())
            except OSError:
                h.update(p.encode() + b'|missing')
        content['files:' + group] = h.hexdigest()
    return dict(content=content, sets=sets, stat=stat)


def diff(a, b):
    """Parts whose digest differs between two fingerprints' content."""
    a, b = a or {}, b or {}
    return sorted(k.split(':', 1)[1] for k in set(a) | set(b) if a.get(k) != b.get(k))


# ---- manual publishes keep the state too -------------------------------------------------------------------------------

def record_build(snap, fp):
    """`cli.py publish` (a manual dry-run build): remember what the build was made from (last 5 builds)."""
    st = _load_state(); b = st.setdefault('builds', {})
    b[os.path.splitext(os.path.basename(snap))[0]] = dict(content=fp['content'], sets=fp['sets'], stat=fp['stat'], built=_now())
    for k in sorted(b)[:-5]:
        del b[k]
    _save_state(st)


def record_upload(snap, how='manual'):
    """`cli.py publish --upload SNAP --target ...` succeeded: that build's fingerprint is now what the site has, so the
    hourly run doesn't upload the same data again."""
    st = _load_state(); sid = os.path.splitext(os.path.basename(snap))[0]
    if sid.endswith('.db'):
        sid = sid[:-3]
    b = (st.get('builds') or {}).get(sid)
    if not b:
        return False
    st['published'] = dict(snapshot=sid, at=_now(), how=how, content=b['content'], sets=b['sets'], stat=b['stat'])
    if (st.get('pending') or {}).get('snapshot') == sid:
        st.pop('pending', None)
    _save_state(st)
    return True


# ---- the findings marker -----------------------------------------------------------------------------------------------

def findings_since(cfg=None, db=None):
    """'N sets since obs-NNNN (date)': sets ingested after the newest observation (the last findings recount). The
    observation's front-matter date, made precise by the file's time when that is the same day."""
    import sqlite3
    cfg = cfg or _cfg(); db = db or paths.DB
    d = cfg.get('observations_dir')
    if not d:
        return 'no observations dir'
    d = os.path.join(os.path.dirname(CONFIG), d)
    obs = sorted(glob.glob(os.path.join(d, 'obs-*.md')))
    if not obs:
        return 'no observations'
    p = obs[-1]
    m = re.search(r'^date:\s*(\d{4}-\d\d-\d\d)', open(p, encoding='utf-8').read(2000), re.M)
    day = m.group(1) if m else None
    mt = datetime.datetime.fromtimestamp(os.path.getmtime(p))
    marker = mt.strftime('%Y-%m-%dT%H:%M:%S') if (not day or mt.strftime('%Y-%m-%d') == day) else day + 'T99'
    con = sqlite3.connect(f'{_uri(db)}?mode=ro', uri=True)
    n = con.execute('SELECT COUNT(*) FROM sets WHERE ingested_at > ?', (marker,)).fetchone()[0]; con.close()
    return f"{n} sets since {os.path.splitext(os.path.basename(p))[0]} ({marker[:16].replace('T', ' ') if 'T99' not in marker else day})"


# ---- the hourly run ----------------------------------------------------------------------------------------------------

def busy(db=None, known=()):
    """Why the hourly run should skip, or None: a long job holding the sf6.db writer lock, or a build / upload in
    publish\\out under QUIET_S seconds old (a manual publish).
    T-150 Q6 (shog 2026-12-19): the build reads a VACUUM INTO copy (snapshot_copy), consistent while writers carry on, so a
    recent write to sf6.db no longer defers it. E2 (shog 2026-12-19): it still skips while a long job holds the lock (a
    queue run, reanalyze, a backfill, a session claimed by hand: any live lock that isn't a short hold and isn't this
    process's own), so it doesn't upload a half-done batch every hour; a short hold (db lock acquire --short) doesn't
    block it. Only `publish auto` asks: a manual `cli.py publish` never waits."""
    from .store import lock as DBL
    st = DBL.status(db or paths.DB)
    if st and st['live'] and not st.get('short') and not (st.get('kind') == 'process' and st.get('pid') == os.getpid()):
        return 'a long job holds sf6.db: ' + DBL.describe(st).splitlines()[0]
    now = time.time()
    if os.path.isdir(OUT):
        for n in os.listdir(OUT):
            if n.split('.')[0] in known:   # finished builds this state knows (the last upload, a pending or recorded build)
                continue
            if (BUILD_RX.match(n) or STRAY_RX.match(n)) and now - os.path.getmtime(os.path.join(OUT, n)) < QUIET_S:
                return f'publish\\out\\{n} is {int((now - os.path.getmtime(os.path.join(OUT, n))) / 60)} min old (a manual publish?)'
    return None


class _Lock:
    """One run at a time: an OS lock on tools\\batch\\publish_auto.lock, released when the process ends (even on a crash)."""
    def __init__(self, path=LOCK):
        self.path, self.f = path, None

    def acquire(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        self.f = open(self.path, 'a+')
        try:
            if os.name == 'nt':
                import msvcrt
                self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.f.close(); self.f = None
            return False
        return True

    def release(self):
        if not self.f:
            return
        try:
            if os.name == 'nt':
                import msvcrt
                self.f.seek(0); msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        self.f.close(); self.f = None


def _log_line(text):
    os.makedirs(BATCH, exist_ok=True)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(f'{_now()}  {text}\n')
    try:   # keep the last 5000 runs
        lines = open(LOG, encoding='utf-8').read().splitlines()
        if len(lines) > 5500:
            open(LOG, 'w', encoding='utf-8').write('\n'.join(lines[-5000:]) + '\n')
    except OSError:
        pass


def _fail_log(text, max_bytes=2_000_000, keep=3):
    if os.path.exists(FAIL_LOG) and os.path.getsize(FAIL_LOG) > max_bytes:
        for i in range(keep - 1, 0, -1):
            a, b = f'{FAIL_LOG}.{i}', f'{FAIL_LOG}.{i + 1}'
            if os.path.exists(a):
                os.replace(a, b)
        os.replace(FAIL_LOG, FAIL_LOG + '.1')
    with open(FAIL_LOG, 'a', encoding='utf-8') as f:
        f.write(f'===== {_now()} =====\n{text.rstrip()}\n\n')


def health(admin_host, snapshot_id, tries=3):
    """(ok, detail): the site's /healthz through the admin SSH alias shows ok and the uploaded snapshot."""
    detail = ''
    for i in range(tries):
        code, out = _run([_ssh(), *SSH_OPTS, admin_host, 'curl -s --max-time 10 127.0.0.1:8100/healthz'], timeout=60)
        if code == 0:
            try:
                j = json.loads(out.strip().splitlines()[-1])
                live = (j.get('snapshot') or {}).get('id')
                if j.get('ok') and live == snapshot_id:
                    return True, f'healthz ok, {live}'
                detail = f'healthz ok={j.get("ok")} snapshot {live}'
            except (ValueError, IndexError):
                detail = 'healthz: ' + out.strip()[-200:]
        else:
            detail = f'ssh exit {code}: ' + out.strip()[-200:]
        time.sleep(5)
    return False, detail


def server_code_note(admin_host):
    """'' when the server checkout is at origin/main, else a short note (server code updates stay manual)."""
    cmd = 'sudo -u shotokan git -C /srv/shotokan/src fetch -q && sudo -u shotokan git -C /srv/shotokan/src rev-parse HEAD origin/main'
    code, out = _run([_ssh(), *SSH_OPTS, admin_host, cmd], timeout=90)
    revs = re.findall(r'^[0-9a-f]{40}$', out, re.M)
    if code != 0 or len(revs) != 2:
        return 'server code not checked'
    return '' if revs[0] == revs[1] else f'server code {revs[0][:7]} behind origin/main {revs[1][:7]} (rebuild by hand)'


def _built_path(out):
    m = re.search(r'^built (.+?\.db) ', out, re.M)
    return m.group(1) if m else None


def _snapshot_sets(snap):
    import sqlite3
    con = sqlite3.connect(f'{_uri(snap)}?mode=ro', uri=True)
    try:
        return con.execute('SELECT COUNT(*), MAX(played_date) FROM sets').fetchone()
    finally:
        con.close()


def _due_rebuild(check=False):
    """T-245 (globalsteps.py): None when no batch owes its once-per-batch steps. A batch still running defers the hour; one
    that stopped gets its rebuild here, under the writer lock, before anything is built. (result, exit code) to stop with."""
    from shotokan import globalsteps as GS, store
    from shotokan.store import lock as DBL
    d = GS.read(paths.DB)
    if not d:
        return None
    line = GS.text(paths.DB)
    if check:
        print(line); return None
    if GS.live(d):
        return f'deferred ({line})', 0
    try:
        DBL.hold('publish auto', paths.DB)
    except DBL.Locked as e:
        return f'deferred ({line}; {str(e).splitlines()[0][:200]})', 0
    print(line); print('backup:', store.backup_recent(paths.DB, 'publish-auto'))
    bad = GS.run(paths.DB)
    return (f"failed once-per-batch steps ({'; '.join(f'{s}: {m}' for s, m in bad)[:200]})", 1) if bad else None


def _auto(force=False, combos=False, check=False):
    """(result text, exit code). check: say what the fingerprint sees and stop."""
    cfg = _cfg()
    target, admin = cfg.get('upload_target'), cfg.get('admin_host')
    if not target or not admin:
        return 'failed config: publish.json needs upload_target and admin_host', 2
    from shotokan import codegate   # the code gate (T-83): never build or upload from unapproved code (--force doesn't skip it)
    gate = codegate.short(codegate.status())
    if gate and not check:
        return f'deferred ({gate})', 0
    if gate:
        print(gate)
    from shotokan import publishhold   # T-223: sf6.db is half updated by a run that hasn't finished (--force doesn't skip it either)
    held = publishhold.text(paths.DB)
    if held and not check:
        return f'deferred (publish hold: {held})', 0
    if held:
        print('publish hold: ' + held)
    st = _load_state(); pub = st.get('published') or {}
    known = {pub.get('snapshot'), (st.get('pending') or {}).get('snapshot'), *(st.get('builds') or {})} - {None}
    why = busy(known=known)
    if why and not check:
        return f'deferred ({why})', 0
    due = _due_rebuild(check)   # T-245: never the tables of a batch that hasn't done its once-per-batch steps
    if due:
        return due
    if not force and pub.get('stat') and pub['stat'] == quick_stat(cfg) and not check:
        return 'no changes', 0
    t = time.time(); fp = fingerprint(cfg)
    changed = diff(pub.get('content'), fp['content']) if pub else ['(no earlier upload recorded)']
    print(f'fingerprint ({time.time() - t:.0f} s): ' + (', '.join(changed) if changed else 'no content changes')
          + f'; sets {fp["sets"][0]} (newest ingest {fp["sets"][1]})' + (f'; last upload {pub.get("snapshot")} {pub.get("at")}' if pub else ''))
    if check:
        return ('would publish: ' + ', '.join(changed)) if changed else 'no changes', 0
    if not changed and not force:
        pub['stat'] = fp['stat']; st['published'] = pub; _save_state(st)   # same content: the next run takes the quick path
        return 'no changes', 0
    from shotokan import store
    from shotokan.store import lock as DBL
    try:   # this run writes sf6.db (backup, notables, metric_defs): hold the writer lock for the rest of the run
        DBL.hold('publish auto', paths.DB); can_write = True
    except DBL.Locked as e:   # T-150 Q6: the build needs no lock; only this run's own writes wait for the next run
        can_write = False; print(f'writes skipped (notables, combos, metric_defs, capture queue): {str(e).splitlines()[0][:200]}')
    sets_added = not pub or pub.get('sets') != fp['sets']
    if sets_added and can_write:   # Stage 1 of the publish skill: notables from the Buckler rankings (backs up first, Rule 8)
        print('backup:', store.backup_recent(paths.DB, 'publish-auto'))
        try:
            sys.path.insert(0, TOOLS); import flag_ranked_notables
            flag_ranked_notables.update(paths.DB)
        except Exception as e:   # a missing rankings file never stops the publish
            print(f'notables not flagged ({e})')
        if combos:   # full combo-sheet rebuild only on request: the ingest's combos step already rebuilt the set's characters
            try:   # in-process (T-119): a child process can't share this run's writer lock and was refused (Locked)
                import character_combos
                print(f'character_combos: wrote {len(character_combos.rebuild(paths.DB, recent=True))} characters')
            except Exception as e:
                traceback.print_exc(file=sys.stdout)
                return f'failed character_combos ({type(e).__name__}: {str(e)[:160]})', 1
    from shotokan import manual as MN
    try:
        prepare(protect=[p for p in [(st.get('pending') or {}).get('path')] if p])
    except MN.Leak as e:
        print(e); return 'failed manual leak check', 1
    fp2 = fingerprint(cfg)
    pend = st.get('pending') or {}
    if pend.get('content') == fp2['content'] and os.path.exists(pend.get('path', '')):
        snap = pend['path']; print('reusing the unuploaded build', snap)
    else:
        with snapshot_copy(paths.DB) as src:   # T-150 Q6: build from a frozen copy, no lock
            held = publishhold.text(paths.DB)   # T-223: a run that began since the check above may be in the copy
            if held:
                return f'deferred (publish hold: {held})', 0
            from shotokan import globalsteps
            if globalsteps.read(paths.DB):   # T-245: a batch began since the check above
                return f'deferred ({globalsteps.text(paths.DB)})', 0
            code, out = _run([sys.executable, PUBLISH_PY, '--source', src, '--config', CONFIG, '--dry-run'], BUILD_TIMEOUT); print(out)
        if 'VALIDATION FAILED' in out:
            return 'failed validation', 1
        snap = _built_path(out)
        if code != 0 or not snap or 'validated' not in out:
            return f'failed build exit {code}', 1
        st = _load_state(); st['pending'] = dict(path=snap, snapshot=os.path.splitext(os.path.basename(snap))[0], content=fp2['content'],
                                               sets=fp2['sets'], stat=fp2['stat'], built=_now()); _save_state(st)
    sid = os.path.splitext(os.path.basename(snap))[0]
    code, out = _run([sys.executable, PUBLISH_PY, '--upload', snap, '--config', CONFIG, '--target', target], UPLOAD_TIMEOUT); print(out)
    if code != 0 or 'live: ' not in out:
        last = next((ln for ln in reversed(out.strip().splitlines()) if ln.strip()), '')
        return f'failed upload exit {code}: {last[:160]}', 1
    st = _load_state()
    st['published'] = dict(snapshot=sid, at=_now(), how='auto', content=fp2['content'], sets=fp2['sets'], stat=fp2['stat'])
    st.pop('pending', None); _save_state(st)
    ok, detail = health(admin, sid); print(detail)
    n, newest = _snapshot_sets(snap)
    keep, drop = prune_builds(apply=True, protect=[snap])
    print(f'builds: deleted {len(drop)}, kept {len(keep)}')
    note = server_code_note(admin)
    res = f'published {sid} sets {n} newest {newest} ({", ".join(changed)[:200]})'
    if not ok:
        return f'{res}; HEALTH CHECK FAILED: {detail}', 1
    res += '; healthz ok'
    return res + (f'; {note}' if note else ''), 0


def auto(force=False, combos=False, check=False):
    """`cli.py publish auto`: one hourly run. Returns the exit code; logs one line to publish_auto.log."""
    t0 = time.time()
    lock = _Lock()
    if not lock.acquire():
        _log_line('skipped (another run holds the lock)'); print('another publish auto is running'); return 0
    buf = []
    try:
        with contextlib.redirect_stdout(_Tee(sys.stdout, buf)):
            try:
                result, code = _auto(force, combos, check)
            except Exception as e:
                traceback.print_exc(file=sys.stdout)
                result, code = f'failed {type(e).__name__}: {str(e)[:160]}', 1
        try:
            since = findings_since()
        except Exception as e:
            since = f'findings marker unknown ({e})'
        line = f'{"check: " if check else ""}{result} | {time.time() - t0:.0f} s | {since}'
        print(line)
        if not check:
            _log_line(line)
            try:
                open(LAST_LOG, 'w', encoding='utf-8').write(_now() + '\n' + ''.join(buf) + '\n' + line + '\n')
            except OSError:
                pass
            if code:
                _fail_log(''.join(buf) + '\n' + line)
        return code
    finally:
        lock.release()
