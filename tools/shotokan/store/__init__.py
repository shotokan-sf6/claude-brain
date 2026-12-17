"""The store layer: the one place that owns sf6.db's schema.

  connect(db=None, readonly=False)  open sf6.db (paths.DB by default). Writable connections run ensure() first.
  ensure(con)                       bring any database up to date: create missing tables / indexes / views from schema.sql,
                                    add missing columns, run pending migrations (backing up the file first), and refresh
                                    the meta tables (schema_tables, metric_defs). Safe to call on every connect.
                                    On the live sf6.db, pending migrations need approved code (codegate.py, T-83): else it
                                    raises codegate.CodeNotApproved before changing anything.
  check(con)                        list differences between a database and schema.sql + layers.py (no changes).
  backup(db, label)                 copy sf6.db to sf6.db.bak-<date>-<label> next to it; returns the path.
  restore_backup(db, src)           put a backup back as sf6.db (T-86: under the writer lock, this process alone; refused
                                    while another writer holds it or another process has the database open).
  lock                              the writer lock (store/lock.py, 2026-12-15): connect() (writable) and ensure() take it
                                    for the rest of the process; `cli.py db lock` for a session-long claim.

Rules (docs/data-model.md):
  - New table or column: add it to schema.sql (and the table to layers.py). ensure() creates it everywhere.
  - Renames, drops, data fixes: a numbered migration in migrations/ (NNNN_name.py with up(con), or NNNN_name.sql).
    The database's PRAGMA user_version is the last migration applied.
  - Scripts never CREATE or ALTER tables themselves; they call store.connect() or store.ensure(con).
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


def backup(db, label):
    """A consistent copy of db (VACUUM INTO, safe while another connection has it open in WAL mode), gzipped:
    <db>.bak-<date>-<label>.gz, about a fifth of the database (2026-12-14; older backups are plain copies).
    Restore with `py tools/cli.py db restore-backup FILE`."""
    import gzip
    stamp = datetime.date.today().isoformat()
    dst = f'{db}.bak-{stamp}-{label}'
    n = 1
    while os.path.exists(dst) or os.path.exists(dst + '.gz'):
        n += 1; dst = f'{db}.bak-{stamp}-{label}{n}'
    tmp = dst + '.tmp'
    if os.path.exists(tmp): os.remove(tmp)
    con = sqlite3.connect(db)
    try:
        con.execute('VACUUM INTO ?', (tmp,))
    finally:
        con.close()
    with open(tmp, 'rb') as src, gzip.open(dst + '.gz', 'wb', compresslevel=3) as out:
        shutil.copyfileobj(src, out, 1 << 22)
    os.remove(tmp)
    return dst + '.gz'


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


def backup_recent(db, label, max_age_h=2):
    """Back up db unless a backup of it is under max_age_h hours old (sf6.db is ~800 MB and a queue ingests many sets;
    Rule 8, 2026-12-13). Returns the backup path used."""
    import glob, time
    have = sorted(glob.glob(f'{db}.bak-*'), key=os.path.getmtime)
    if have and time.time() - os.path.getmtime(have[-1]) < max_age_h * 3600:
        return have[-1]
    return backup(db, label)


def prune_backups(db, keep_days=3, daily_days=7, apply=False, today=None):
    """Retention for sf6.db backups (shog, 2026-12-14): every backup from the last keep_days days, the last one of each day
    for the daily_days days before that, then the last one of each ISO week. Dates come from the file name
    (<db>.bak-<YYYY-MM-DD>-<label>). Returns (keep, drop) lists; deletes the drop list only with apply=True."""
    import glob
    today = today or datetime.date.today()
    fs = sorted(glob.glob(f'{db}.bak-*'), key=os.path.getmtime)
    keep, last_of = [], {}
    for f in fs:
        m = re.search(r'\.bak-(\d{4}-\d\d-\d\d)', f)
        if not m:
            keep.append(f); continue   # not a dated backup: leave it alone
        d = datetime.date.fromisoformat(m.group(1)); age = (today - d).days
        if age < keep_days:
            keep.append(f)
        else:
            k = ('day', d) if age < keep_days + daily_days else ('week',) + tuple(d.isocalendar()[:2])
            last_of[k] = f   # files are in time order: the last one wins
    keep += list(last_of.values())
    drop = [f for f in fs if f not in set(keep)]
    if apply:
        for f in drop:
            os.remove(f)
    return keep, drop


def delete_set(con, set_key, db=None):
    """Remove a set from every table that has a set_key (e.g. a set grouped wrong, to be re-ingested with other games;
    2026-12-14). Backs up first. Its blind prediction is kept but unlinked (set_key and grade cleared): predictions are
    the review layer. Returns {table: rows removed}."""
    path = db or con.execute('PRAGMA database_list').fetchone()[2]
    if path and os.path.exists(path):
        backup_recent(path, 'delete-set')
    out = {}
    tabs = [t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")
            if 'set_key' in [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]]
    for t in tabs:
        if t == 'predictions':
            n = con.execute('UPDATE predictions SET set_key=NULL, grade=NULL, graded_at=NULL WHERE set_key=?', (set_key,)).rowcount
        else:
            n = con.execute(f'DELETE FROM "{t}" WHERE set_key=?', (set_key,)).rowcount
        if n: out[t] = n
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
    con.executemany('INSERT INTO metric_defs (key,label,grp,kind,num,den,per,better,meaning,since,aliases) VALUES (?,?,?,?,?,?,?,?,?,?,?)', rows_m)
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
