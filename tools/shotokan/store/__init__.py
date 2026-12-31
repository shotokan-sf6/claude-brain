"""The store layer: the one place that owns sf6.db's schema.

  connect(db=None, readonly=False)  open sf6.db (paths.DB by default). Writable connections run ensure() first.
  ensure(con)                       bring any database up to date: create missing tables / indexes / views from schema.sql,
                                    add missing columns, run pending migrations (backing up the file first), and refresh
                                    the meta tables (schema_tables, metric_defs). Safe to call on every connect.
                                    On the live sf6.db, pending migrations need approved code (codegate.py, T-83): else it
                                    raises codegate.CodeNotApproved before changing anything.
  check(con)                        list differences between a database and schema.sql + layers.py (no changes).
  backup(db, label)                 copy sf6.db to sf6.db.bak-<date>-<label>.gz next to it; returns the path. Atomic (T-97):
                                    written as .tmp / .gz.part and renamed when whole; its content marker goes into
                                    sf6.db.backups.json.
  backup_recent(db, label)          reuse a finished backup under 2 hours old whose content marker equals the database's
                                    now (marker()), else backup(). T-150: one full backup per lock window (the window's
                                    backup is recorded in the lock file); none for a short job / short hold.
  prune_backups(db, apply)          backup retention (T-150 Q5: retention()); dry run unless apply.
  chunk(con)                        a clean point in a long job's loop (T-150: every 25 sets / 10 min a waiting short job
                                    gets the lock).
  restore_backup(db, src)           put a backup back as sf6.db (T-86: under the writer lock, this process alone; refused
                                    while another writer holds it or another process has the database open).
  lock                              the writer lock (store/lock.py, 2026-12-15): connect() (writable) and ensure() take it
                                    for the rest of the process; `cli.py db lock` for a session-long claim.

Rules (docs/data-model.md):
  - New table or column: add it to schema.sql (and the table to layers.py). ensure() creates it everywhere.
  - Renames, drops, data fixes: a numbered migration in migrations/ (NNNN_name.py with up(con), or NNNN_name.sql).
    The database's PRAGMA user_version is the last migration applied.
  - Scripts never CREATE or ALTER tables themselves; they call store.connect() or store.ensure(con).
  - Every writer opens sf6.db through store.connect() (writer lock + ensure; T-97), or calls store.ensure(con) / lock.hold()
    on its connection before writing; readers open readonly (mode=ro). tests/test_sqlite_writers.py checks tools\\.
"""
import datetime, glob, hashlib, importlib.util, json, os, re, shutil, sqlite3, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
SCHEMA_FILE = os.path.join(HERE, 'schema.sql')
MIGRATIONS = os.path.join(HERE, 'migrations')


def schema_sql():
    return open(SCHEMA_FILE, encoding='utf-8').read()


def default_db():
    import paths
    return paths.DB


def migrations():
    """[(version, name, path)] sorted by version."""
    out = []
    for p in glob.glob(os.path.join(MIGRATIONS, '[0-9][0-9][0-9][0-9]_*.*')):
        if p.endswith(('.py', '.sql')):
            b = os.path.basename(p)
            out.append((int(b[:4]), os.path.splitext(b)[0], p))
    return sorted(out)


def latest_version():
    m = migrations()
    return m[-1][0] if m else 0


TEMP_SUFFIXES = ('.tmp', '.part')   # a backup still being written (or left by a crash): never a finished backup


def backup(db, label):
    """A consistent copy of db (VACUUM INTO, safe while another connection has it open in WAL mode), gzipped:
    <db>.bak-<date>-<label>.gz, about a fifth of the database (2026-12-14; older backups are plain copies).
    Restore with `py tools/cli.py db restore-backup FILE`.
    Atomic (T-97, the T-72 audit's F20): the name is claimed by creating <name>.gz.part (O_EXCL, so two backups never share
    one), the copy goes to <name>.tmp, the gzip to the .part, which is renamed to <name>.gz only once complete. So a
    <name>.gz is always a whole backup; a crash leaves only .tmp / .part files, which backup_recent never counts. The copy's
    content marker (marker(), taken from the .tmp itself, so it describes exactly what the backup holds) goes into
    <db>.backups.json for backup_recent."""
    import gzip
    stamp = datetime.date.today().isoformat()
    n = 1
    while True:
        dst = f'{db}.bak-{stamp}-{label}' + (str(n) if n > 1 else '')
        if not (os.path.exists(dst) or os.path.exists(dst + '.gz')):
            try:
                os.close(os.open(dst + '.gz.part', os.O_CREAT | os.O_EXCL | os.O_WRONLY))
                break
            except FileExistsError:
                pass   # another backup (or a crashed one) holds this name
        n += 1
    tmp, part = dst + '.tmp', dst + '.gz.part'
    try:
        if os.path.exists(tmp): os.remove(tmp)
        con = sqlite3.connect(db)
        try:
            con.execute('VACUUM INTO ?', (tmp,))
        finally:
            con.close()
        mark = marker(tmp, snapshot=True)
        with open(tmp, 'rb') as src, gzip.open(part, 'wb', compresslevel=3) as out:
            shutil.copyfileobj(src, out, 1 << 22)
        os.replace(part, dst + '.gz')
    except BaseException:
        for f in (tmp, part):
            try:
                os.remove(f)
            except OSError:
                pass
        raise
    os.remove(tmp)
    _record_backup(db, dst + '.gz', mark)
    return dst + '.gz'


_STAMP_COLS = ('ingested_at', 'reviewed_at', 'updated', 'stored_at', 'graded_at', 'added')   # when-written columns


def marker(db, snapshot=False):
    """A content marker for sf6.db (T-97, F20): sha1 over every table's row count and max(rowid), the newest value of each
    when-written column (sets.ingested_at, review_docs.updated, predictions.stored_at / graded_at, player_flags.added, ...)
    and the whole settings table. It changes with every ingest, delete-set, insert or delete in any table, review doc,
    grade, flag and calibration; an UPDATE in place that keeps a table's counts (a rescore) does not change it, which is
    why backup_recent still caps reuse at 2 hours. About 0.3 s on the 800 MB database (count(*) of every table).
    snapshot=True: db is a backup copy nobody writes (opened immutable)."""
    con = sqlite3.connect(f'file:{db}?mode=ro' + ('&immutable=1' if snapshot else ''), uri=True)
    try:
        out = {}
        for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"):
            row = [con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]]
            try:
                row.append(con.execute(f'SELECT MAX(rowid) FROM "{t}"').fetchone()[0])
            except sqlite3.OperationalError:   # WITHOUT ROWID
                row.append(None)
            cols = {r[1] for r in con.execute(f'PRAGMA table_info("{t}")')}
            row += [con.execute(f'SELECT MAX("{c}") FROM "{t}"').fetchone()[0] for c in _STAMP_COLS if c in cols]
            if t == 'settings':
                row.append(sorted(con.execute('SELECT * FROM settings').fetchall()))
            out[t] = row
        out['user_version'] = con.execute('PRAGMA user_version').fetchone()[0]
    finally:
        con.close()
    return hashlib.sha1(json.dumps(out, sort_keys=True, default=str).encode()).hexdigest()


def _registry(db):
    """<db>.backups.json: {backup file name: {'marker', 'at'}} for the finished backups (written by backup())."""
    return db + '.backups.json'


def _load_registry(db):
    try:
        return json.load(open(_registry(db), encoding='utf-8'))
    except (FileNotFoundError, ValueError, OSError):
        return {}


def _save_registry(db, reg):
    p = _registry(db); tmp = f'{p}.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(reg, f, indent=1, sort_keys=True)
    for i in range(5):   # Windows refuses to replace a file another process is reading at that moment
        try:
            os.replace(tmp, p); return True
        except PermissionError:
            import time; time.sleep(0.1 * (i + 1))
    os.remove(tmp)
    return False


def _record_backup(db, path, mark):
    reg = _load_registry(db)
    reg = {k: v for k, v in reg.items() if os.path.exists(os.path.join(os.path.dirname(path), k))}   # pruned ones out
    reg[os.path.basename(path)] = dict(marker=mark, at=datetime.datetime.now().isoformat(timespec='seconds'))
    if not _save_registry(db, reg):   # only costs a fresh backup next time instead of a reuse
        print(f'backup marker not recorded ({_registry(db)} busy)', file=sys.stderr)


def finished_backups(db):
    """sf6.db's finished backups, oldest first: <db>.bak-* without a temp suffix (.tmp / .part: being written or left by a
    crash; T-97, F20)."""
    return sorted((f for f in glob.glob(f'{db}.bak-*') if not f.endswith(TEMP_SUFFIXES)), key=os.path.getmtime)


def _wal_quiet(db):
    """Checkpoint db's WAL to empty (PRAGMA wal_checkpoint(TRUNCATE)); False when another connection is reading it."""
    if not os.path.exists(db):
        return True
    c = sqlite3.connect(db, timeout=5)
    try:
        busy = c.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]
    except sqlite3.OperationalError:   # locked by another connection's write
        busy = 1
    finally:
        c.close()
    return not busy


def restore_backup(db, src):
    """Put a backup (plain or .gz) back as db, after backing up the current db. Returns the safety backup's path.
    T-86 (the T-72 audit's F14): under the writer lock (store/lock.py), held by this process alone. Refused (lock.Locked)
    while another writer holds sf6.db (a session lock too, even this process's own session: release it first), and while
    another connection still has the database open: the WAL must checkpoint to empty and the -wal / -shm files and the
    database must be free to delete and replace, so no process loses WAL pages or writes to the old file. A reader seen at
    the start is refused before anything is written; one only caught at the swap (an idle connection, which the checkpoint
    can't see; Windows refuses the delete) is refused with the database untouched and the safety backup left behind."""
    import gzip
    from . import lock
    busy_msg = (f'{db} is open in another process (a reader: the publish build, a report, a local MCP server, a script); '
                'close it and retry; nothing restored')
    with lock.writer('db restore-backup', db) as info:
        if info.get('kind') != 'process' or info.get('pid') != os.getpid():
            raise lock.Locked(f'{lock.describe(dict(info, live=True))}; restore-backup replaces sf6.db, so it needs the '
                              f'database to itself: release the session first (py tools\\cli.py db lock release LABEL)')
        if not _wal_quiet(db):
            raise lock.Locked(busy_msg)
        safety = backup(db, 'before-restore') if os.path.exists(db) else None
        tmp = db + '.restore'
        opener = gzip.open if src.endswith('.gz') else open
        with opener(src, 'rb') as f, open(tmp, 'wb') as out:
            shutil.copyfileobj(f, out, 1 << 22)
        c = sqlite3.connect(tmp)
        try:
            ok = c.execute('PRAGMA integrity_check').fetchone()[0]
        finally:
            c.close()
        if ok != 'ok':
            os.remove(tmp); raise SystemExit(f'{src} fails the integrity check ({ok}); nothing restored')
        try:
            if not _wal_quiet(db):   # again: someone may have opened it during the copy
                raise PermissionError('its WAL could not be checkpointed to empty')
            for ext in ('-wal', '-shm'):   # empty after the checkpoint; Windows refuses while another process has them open
                if os.path.exists(db + ext): os.remove(db + ext)
            os.replace(tmp, db)
        except PermissionError as e:
            os.remove(tmp)
            raise lock.Locked(f'{busy_msg} ({e}); safety backup {safety}')
    return safety


def backup_recent(db, label, max_age_h=2, short=False):
    """Back up db unless a finished backup of it is under max_age_h hours old AND holds the database as it is now (sf6.db
    is ~800 MB; Rule 8, 2026-12-13). Returns the backup path used, or None when no full backup is due (below).
    T-97 (the T-72 audit's F20): only finished backups count (no .tmp / .part left by a crash), and one is reused only when
    its recorded content marker (backup(), <db>.backups.json) equals marker(db) now, so a backfill never leans on a backup
    that predates sets ingested since; a backup without a recorded marker (older than T-97) is never reused. A queue run
    takes one backup before its first set and ingests with backup=False, as reanalyze does.
    T-150 Q4 (shog 2026-12-19): one full backup per lock window. The window is the lock this process writes under
    (lock.window: its process lock, a session it created, or the SHOTOKAN_SESSION it runs in); the first backup in it is
    recorded in the lock file, and every later call in the same window (later steps of a chain, child processes in the
    session, a batch after a chunk boundary) returns that one without copying. No full backup at all for a short job
    (short=True: a single-set ingest, whose review export is its restore path) or inside a short hold (db lock acquire
    --short). Outside any window (a command that backs up before its first write takes the lock) T-97's rule alone applies."""
    import time
    from . import lock
    w = lock.window(db, take=False)
    if short or (w and w.get('short')):
        return None
    if w and w.get('backup') and os.path.exists(w['backup']):
        return w['backup']
    have = [f for f in finished_backups(db) if f.endswith('.gz')]
    b = None
    if have and time.time() - os.path.getmtime(have[-1]) < max_age_h * 3600:
        rec = _load_registry(db).get(os.path.basename(have[-1]))
        if rec and rec.get('marker') == marker(db):
            b = have[-1]
    b = b or backup(db, label)
    if w:
        lock.note_backup(db, b)
    return b


def chunk(con=None, db=None, sets=1, say=None):
    """A clean point in a long job's loop (T-150 Q1; store/lock.py chunk): every 25 sets or 10 minutes, commit and let a
    waiting short job in. Backfills call it once per set (and per capture read)."""
    from . import lock
    return lock.chunk(con, db, sets=sets, say=say)


# Retention (T-150 Q5, shog 2026-12-19): every backup from today; the last RET_LAST_PER_DAY of each of the previous
# RET_RECENT_DAYS days; the last one of each day up to RET_DAILY_DAYS days back; the first of each month forever; then a
# RET_BUDGET_BYTES budget, deleting the oldest kept first, never the newest RET_NEWEST.
RET_RECENT_DAYS = 3
RET_LAST_PER_DAY = 3
RET_DAILY_DAYS = 14
RET_BUDGET_BYTES = 30 * 10 ** 9
RET_NEWEST = 3
PRUNE_FLAG_SUFFIX = '.prune-applied'   # <db>.prune-applied: written by the first `db prune-backups --apply` (shog's call)


def retention(entries, today, budget=RET_BUDGET_BYTES):
    """The retention rule on [(name, date, order, size)] (order: a sort key within the day, e.g. mtime). Returns
    (keep, drop) lists of names, keep oldest first. Pure: tests run it on fake names (T-150)."""
    es = sorted(entries, key=lambda e: (e[1], e[2]))
    keep = set()
    by_day, first_of_month = {}, {}
    for e in es:
        by_day.setdefault(e[1], []).append(e)
        first_of_month.setdefault((e[1].year, e[1].month), e)
    for d, day in by_day.items():
        age = (today - d).days
        if age <= 0:
            keep.update(x[0] for x in day)
        elif age <= RET_RECENT_DAYS:
            keep.update(x[0] for x in day[-RET_LAST_PER_DAY:])
        elif age <= RET_DAILY_DAYS:
            keep.add(day[-1][0])
    keep.update(e[0] for e in first_of_month.values())
    newest = {e[0] for e in es[-RET_NEWEST:]}
    keep |= newest   # the newest RET_NEWEST always stay, whatever their age (e.g. nothing backed up for two weeks)
    kept = [e for e in es if e[0] in keep]
    total = sum(e[3] for e in kept)
    for e in list(kept):   # oldest first
        if total <= budget:
            break
        if e[0] in newest:
            continue
        kept.remove(e); total -= e[3]
    names = [e[0] for e in kept]
    return names, [e[0] for e in es if e[0] not in set(names)]


def prune_backups(db, apply=False, today=None, budget=RET_BUDGET_BYTES):
    """Retention for sf6.db backups (T-150 Q5; was 2026-12-14): retention() over the finished, dated backups (dates from the
    file name <db>.bak-<YYYY-MM-DD>-<label>, order within a day by file time). Returns (keep, drop) lists of paths; deletes
    the drop list only with apply=True, and the first apply writes <db>.prune-applied (the publish's automatic prune waits
    for it: the first deletion is shog's call). A backup without a date in its name is left alone (kept, outside the budget).
    T-97: only finished backups are ranked; a .tmp / .part (a backup being written) is left alone, unless it is over a day
    old (left by a crashed backup), then it is dropped."""
    import time
    today = today or datetime.date.today()
    fs = finished_backups(db)
    stale_tmp = [f for f in glob.glob(f'{db}.bak-*') if f.endswith(TEMP_SUFFIXES) and time.time() - os.path.getmtime(f) > 86400]
    undated, entries = [], []
    for f in fs:
        m = re.search(r'\.bak-(\d{4}-\d\d-\d\d)', f)
        if not m:
            undated.append(f); continue   # not a dated backup: leave it alone
        entries.append((f, datetime.date.fromisoformat(m.group(1)), os.path.getmtime(f), os.path.getsize(f)))
    keep, drop = retention(entries, today, budget)
    keep = undated + keep
    drop = drop + stale_tmp
    if apply:
        for f in drop:
            os.remove(f)
        open(db + PRUNE_FLAG_SUFFIX, 'w', encoding='utf-8').write(datetime.datetime.now().isoformat(timespec='seconds') + '\n')
    return keep, drop


def prune_applied(db):
    """True once `db prune-backups --apply` has run (T-150 Q5): the publish prunes automatically only after that."""
    return os.path.exists(db + PRUNE_FLAG_SUFFIX)


def sets_with(con, chars, without=()):
    """The set keys with one of these characters in it and none of `without`, sorted (T-306: which sets a change to some characters
    concerns). A name no game has is refused, so a typing error never passes for "nothing to do"."""
    chars, without = ([c.strip() for c in x if c.strip()] for x in (chars, without))
    known = {c for r in con.execute('SELECT DISTINCT p1_char, p2_char FROM games') for c in r}
    bad = [c for c in chars + without if c not in known]
    if bad: raise SystemExit(f"no game with {', '.join(bad)}; the characters: {', '.join(sorted(c for c in known if c))}")
    q = 'SELECT set_key FROM games WHERE p1_char IN (%s) OR p2_char IN (%s)'
    one = lambda cs: {k for k, in con.execute(q % ((','.join('?' * len(cs)),) * 2), cs * 2)}
    return sorted(one(chars) - one(without))


def delete_set(con, set_key, db=None):
    """Remove a set from every table that has a set_key (e.g. a set grouped wrong, to be re-ingested with other games;
    2026-12-14). Backs up first. Its blind prediction is kept but unlinked (set_key and grade cleared): predictions are
    the review layer. Returns {table: rows removed}.
    T-175 (2026-12-22): also the set's games' capture_extras_done rows (keyed by replay_id, not set_key). The extras step
    skips a game listed there, so a set re-ingested with other games (queue regroup) got no press_outcomes /
    fireball_rushes rows back for its old games."""
    path = db or con.execute('PRAGMA database_list').fetchone()[2]
    if path and os.path.exists(path):
        backup_recent(path, 'delete-set')
    out = {}
    rids = [r for (r,) in con.execute('SELECT replay_id FROM games WHERE set_key=?', (set_key,))]
    tabs = [t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            if 'set_key' in [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]]
    for t in tabs:
        if t == 'predictions':
            n = con.execute('UPDATE predictions SET set_key=NULL, grade=NULL, graded_at=NULL WHERE set_key=?', (set_key,)).rowcount
        else:
            n = con.execute(f'DELETE FROM "{t}" WHERE set_key=?', (set_key,)).rowcount
        if n: out[t] = n
    if rids and con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='capture_extras_done'").fetchone():
        n = con.execute(f"DELETE FROM capture_extras_done WHERE replay_id IN ({','.join('?' * len(rids))})", rids).rowcount
        if n: out['capture_extras_done'] = n
    con.commit()
    return out


def backup_cli(argv, label):
    """For a script's __main__: back up the first .db argument before it writes, unless --dry / --dry-run / --no-backup."""
    if any(x in argv for x in ('--dry', '--dry-run', '--no-backup')):
        return None
    db = next((x for x in argv[1:] if x.endswith('.db') and os.path.isfile(x)), None)
    if db:
        p = backup_recent(db, label); print(f'backup: {p}', file=sys.stderr); return p
    return None


def connect(db=None, readonly=False):
    db = db or default_db()
    if readonly:
        con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
        return con
    from . import lock
    lock.hold(_owner(), db)   # the writer lock (2026-12-15): one writer at a time; released when the process exits
    con = sqlite3.connect(db)
    con.execute('PRAGMA foreign_keys = ON')
    ensure(con, db)
    return con


def _owner():
    """What is writing, for the lock file: the command line, shortened."""
    a = [os.path.basename(sys.argv[0])] + sys.argv[1:4] if sys.argv and sys.argv[0] else ['python']
    return ' '.join(a)[:120]


def _columns(con, table):
    return [(r[1], r[2]) for r in con.execute(f'PRAGMA table_info("{table}")')]


def _reference():
    ref = sqlite3.connect(':memory:'); ref.executescript(schema_sql())
    return ref


def ensure(con, db=None, quiet=True):
    """Create what's missing, add missing columns, run pending migrations, refresh meta tables. Returns a list of changes."""
    changes = []
    path = db or con.execute('PRAGMA database_list').fetchone()[2]
    if path:   # a writer: take the writer lock for this process (no-op when it already holds it; not for :memory:)
        from . import lock
        lock.hold(_owner(), path)
    # The code gate (T-83, shog 2026-12-17): pending migrations run on the live sf6.db only when tools\ matches the approved
    # fingerprint (codegate.py); refused before anything changes. Copies and test databases are not gated.
    v0 = con.execute('PRAGMA user_version').fetchone()[0]
    from .. import codegate
    codegate.require_for_migrations([m for m in migrations() if m[0] > v0], path)
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    con.executescript(schema_sql())
    now = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    changes += [f'created table {t}' for t in sorted(now - have)]
    ref = _reference()
    for (t,) in ref.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        mine = {c for c, _ in _columns(con, t)}
        for c, typ in _columns(ref, t):
            if c not in mine:
                con.execute(f'ALTER TABLE "{t}" ADD COLUMN "{c}" {typ}'); changes.append(f'added column {t}.{c}')
    v = con.execute('PRAGMA user_version').fetchone()[0]
    pending = [m for m in migrations() if m[0] > v]
    if pending:
        con.commit()
        path = db or con.execute('PRAGMA database_list').fetchone()[2]
        if path and os.path.exists(path):
            changes.append('backup ' + backup(path, f'migrate-{pending[-1][0]:04d}'))
        for ver, name, p in pending:
            if p.endswith('.sql'):
                con.executescript(open(p, encoding='utf-8').read())
            else:
                spec = importlib.util.spec_from_file_location(name, p); mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod); mod.up(con)
            con.execute(f'PRAGMA user_version = {ver}'); con.commit(); changes.append(f'migration {name}')
    changes += refresh_meta(con)
    con.commit()
    if changes and not quiet:
        print('\n'.join('  ' + c for c in changes))
    return changes


def _meta_hash():
    from . import layers
    from .. import metrics
    return hashlib.sha1(json.dumps([[(n, *v) for n, v in layers.TABLES.items()], [m.row() for m in metrics.ALL]]).encode()).hexdigest()


def refresh_meta(con):
    """Rewrite schema_tables and metric_defs when layers.py / metrics.py changed (hash kept in settings)."""
    from . import layers
    from .. import metrics
    rows_t = [(n, *v) for n, v in layers.TABLES.items()]
    rows_m = [m.row() for m in metrics.ALL]
    h = _meta_hash()
    old = con.execute("SELECT value FROM settings WHERE key='meta_hash'").fetchone()
    if old and old[0] == h:
        return []
    con.execute('DELETE FROM schema_tables'); con.executemany('INSERT INTO schema_tables VALUES (?,?,?,?,?)', rows_t)
    con.execute('DELETE FROM metric_defs')
    con.executemany('INSERT INTO metric_defs (key,label,grp,kind,num,den,per,better,meaning,since,aliases,internal,num2,den2,min_n) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', rows_m)
    con.execute("INSERT OR REPLACE INTO settings VALUES ('meta_hash', ?)", (h,))
    return [f'meta: {len(rows_t)} tables, {len(rows_m)} metrics']


def check(con):
    """Differences between this database and schema.sql / layers.py, as a list of strings (empty = in step)."""
    from . import layers
    out = []
    ref = _reference()
    ref_t = {r[0] for r in ref.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    db_t = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    out += [f'missing table {t}' for t in sorted(ref_t - db_t)]
    out += [f'table not in schema.sql: {t}' for t in sorted(db_t - ref_t)]
    out += [f'table not in layers.py: {t}' for t in sorted(ref_t - set(layers.TABLES))]
    out += [f'layers.py lists a table schema.sql lacks: {t}' for t in sorted(set(layers.TABLES) - ref_t)]
    for t in sorted(ref_t & db_t):
        mine = {c for c, _ in _columns(con, t)}; want = {c for c, _ in _columns(ref, t)}
        out += [f'missing column {t}.{c}' for c in sorted(want - mine)]
        out += [f'column not in schema.sql: {t}.{c}' for c in sorted(mine - want)]
    for kind in ('index', 'view'):
        rs = {r[0] for r in ref.execute(f"SELECT name FROM sqlite_master WHERE type='{kind}' AND sql IS NOT NULL")}
        ds = {r[0] for r in con.execute(f"SELECT name FROM sqlite_master WHERE type='{kind}' AND sql IS NOT NULL")}
        out += [f'missing {kind} {x}' for x in sorted(rs - ds)] + [f'{kind} not in schema.sql: {x}' for x in sorted(ds - rs)]
    v = con.execute('PRAGMA user_version').fetchone()[0]
    if v < latest_version():
        out.append(f'migrations pending: database at {v}, latest {latest_version()}')
    if _meta_hash() != (con.execute("SELECT value FROM settings WHERE key='meta_hash'").fetchone() or [None])[0]:
        out.append('metric_defs / schema_tables older than metrics.py / layers.py: run db migrate')   # 2026-12-13 audit
    return out


def layer_of(table):
    from . import layers
    return layers.TABLES.get(table, (None,))[0]
