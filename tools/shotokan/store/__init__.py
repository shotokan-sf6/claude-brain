"""The store layer: the one place that owns sf6.db's schema.

  connect(db=None, readonly=False)  open sf6.db (paths.DB by default). Writable connections run ensure() first.
  ensure(con)                       bring any database up to date: create missing tables / indexes / views from schema.sql,
                                    add missing columns, run pending migrations (backing up the file first), and refresh
                                    the meta tables (schema_tables, metric_defs). Safe to call on every connect.
  check(con)                        list differences between a database and schema.sql + layers.py (no changes).
  backup(db, label)                 copy sf6.db to sf6.db.bak-<date>-<label> next to it; returns the path.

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
    stamp = datetime.date.today().isoformat()
    dst = f'{db}.bak-{stamp}-{label}'
    n = 1
    while os.path.exists(dst):
        n += 1; dst = f'{db}.bak-{stamp}-{label}{n}'
    shutil.copy2(db, dst)
    return dst


def backup_recent(db, label, max_age_h=2):
    """Back up db unless a backup of it is under max_age_h hours old (sf6.db is ~800 MB and a queue ingests many sets;
    Rule 8, 2026-12-13). Returns the backup path used."""
    import glob, time
    have = sorted(glob.glob(f'{db}.bak-*'), key=os.path.getmtime)
    if have and time.time() - os.path.getmtime(have[-1]) < max_age_h * 3600:
        return have[-1]
    return backup(db, label)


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
    con = sqlite3.connect(db)
    con.execute('PRAGMA foreign_keys = ON')
    ensure(con, db)
    return con


def _columns(con, table):
    return [(r[1], r[2]) for r in con.execute(f'PRAGMA table_info("{table}")')]


def _reference():
    ref = sqlite3.connect(':memory:'); ref.executescript(schema_sql())
    return ref


def ensure(con, db=None, quiet=True):
    """Create what's missing, add missing columns, run pending migrations, refresh meta tables. Returns a list of changes."""
    changes = []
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
