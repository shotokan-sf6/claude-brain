"""tickets.db: schema upkeep and every read and write of the ticket tracker (2026-12-16).

Stdlib only, and no import of `paths` or the rest of the package at import time: the ticket app's container mounts this
folder alone (Docker\\shotokan-tickets) and calls these functions with the database path from SHOTOKAN_TICKETS.

  connect(db)            open tickets.db (WAL, busy timeout, foreign keys) and ensure() it
  ensure(con, db)        create missing tables / indexes from schema.sql, add missing columns, run pending migrations
                         (tickets\\migrations\\NNNN_name.py with up(con) or NNNN_name.sql; PRAGMA user_version), backup first
  backup(db, label)      tickets.db.bak-<date>-<label> next to it (VACUUM INTO: consistent while others have it open;
                         written as .tmp and renamed when whole, T-119)
  add / get / listing / act / note / decided   the operations; every change writes a ticket_events row in the same
                         transaction (append-only log: who, action, from / to status, option, note)

Times are UTC ISO 8601 strings ('2026-12-16T21:05:03Z'), so they sort and compare as text.
"""
import datetime, glob, importlib.util, json, os, re, sqlite3, uuid

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_FILE = os.path.join(HERE, 'schema.sql')
MIGRATIONS = os.path.join(HERE, 'migrations')

KINDS = ('question', 'todo', 'suggestion', 'proposal', 'bug', 'decision-needed')
STATUSES = ('open', 'approved', 'rejected', 'deferred', 'in-progress', 'done')
OWNERS = ('shog', 'R&D', 'coaching')
PRIORITIES = {'high': 1, 'normal': 2, 'low': 3}
PRIORITY_NAME = {v: k for k, v in PRIORITIES.items()}
DEFAULT_VIEW = ('open', 'deferred')            # what the list shows when no status is given
DECISIONS = ('approve', 'reject', 'defer')     # set decided_at
# action -> (statuses it may start from, status it leaves)
ACTIONS = {
    'approve': (('open', 'deferred', 'approved', 'rejected'), 'approved'),
    'reject':  (('open', 'deferred', 'approved', 'rejected'), 'rejected'),
    'defer':   (('open', 'deferred', 'approved', 'rejected'), 'deferred'),
    'start':   (('open', 'approved', 'deferred'), 'in-progress'),
    'done':    (('open', 'approved', 'deferred', 'in-progress'), 'done'),
    'reopen':  (('approved', 'rejected', 'deferred', 'in-progress', 'done'), 'open'),
}


class TicketError(Exception):
    """A refused operation (unknown ticket, bad value, a transition that isn't allowed). The message is for people."""


# ---------------------------------------------------------------- schema

def default_db():
    """SHOTOKAN_TICKETS, else paths.TICKETS (history\\tickets.db). paths is imported only here (not in the container)."""
    if os.environ.get('SHOTOKAN_TICKETS'):
        return os.environ['SHOTOKAN_TICKETS']
    import paths
    return paths.TICKETS


def id_file(db):
    return db + '.id'


def instance_id(db):
    """The database's identity, from the sidecar <db>.id (written by ensure()). A plain file read, never a SQLite open:
    the CLI uses it to tell whether the running app serves this file without touching the database."""
    try:
        return open(id_file(db), encoding='utf-8').read().strip() or None
    except OSError:
        return None


def migrations():
    out = []
    for p in glob.glob(os.path.join(MIGRATIONS, '[0-9][0-9][0-9][0-9]_*.*')):
        if p.endswith(('.py', '.sql')):
            b = os.path.basename(p)
            out.append((int(b[:4]), os.path.splitext(b)[0], p))
    return sorted(out)


def backup(db, label):
    """<db>.bak-<date>-<label>[N]. Atomic (T-119): VACUUM INTO <name>.tmp beside it, then os.replace to the final name, so
    a backup under the final name is always whole; a failed one leaves nothing (the .tmp is removed)."""
    stamp = datetime.date.today().isoformat()
    dst = f'{db}.bak-{stamp}-{label}'
    n = 1
    while os.path.exists(dst) or os.path.exists(dst + '.tmp'):
        n += 1; dst = f'{db}.bak-{stamp}-{label}{n}'
    tmp = dst + '.tmp'
    try:
        con = sqlite3.connect(db)
        try:
            con.execute('VACUUM INTO ?', (tmp,))
        finally:
            con.close()
        os.replace(tmp, dst)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    return dst


def connect(db=None):
    db = db or default_db()
    d = os.path.dirname(os.path.abspath(db))
    os.makedirs(d, exist_ok=True)
    con = sqlite3.connect(db, timeout=15, isolation_level=None)   # autocommit; writes use _tx (BEGIN IMMEDIATE)
    con.row_factory = sqlite3.Row
    con.execute('PRAGMA busy_timeout = 15000')
    con.execute('PRAGMA journal_mode = WAL')
    con.execute('PRAGMA synchronous = NORMAL')
    con.execute('PRAGMA foreign_keys = ON')
    ensure(con, db)
    return con


def _columns(con, table):
    return [(r[1], r[2]) for r in con.execute(f'PRAGMA table_info("{table}")')]


def ensure(con, db=None):
    """Bring tickets.db up to schema.sql and the migrations. Returns a list of changes."""
    changes = []
    con.executescript(open(SCHEMA_FILE, encoding='utf-8').read())
    ref = sqlite3.connect(':memory:'); ref.executescript(open(SCHEMA_FILE, encoding='utf-8').read())
    for (t,) in ref.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"):
        mine = {c for c, _ in _columns(con, t)}
        for c, typ in _columns(ref, t):
            if c not in mine:
                con.execute(f'ALTER TABLE "{t}" ADD COLUMN "{c}" {typ}'); changes.append(f'added column {t}.{c}')
    v = con.execute('PRAGMA user_version').fetchone()[0]
    pending = [m for m in migrations() if m[0] > v]
    if pending:
        if db and os.path.exists(db):
            changes.append('backup ' + backup(db, f'migrate-{pending[-1][0]:04d}'))
        for ver, name, p in pending:
            if p.endswith('.sql'):
                con.executescript(open(p, encoding='utf-8').read())
            else:
                spec = importlib.util.spec_from_file_location(name, p); mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod); mod.up(con)
            con.execute(f'PRAGMA user_version = {ver}'); changes.append(f'migration {name}')
    if db and not instance_id(db):
        with open(id_file(db), 'w', encoding='utf-8') as f:
            f.write(uuid.uuid4().hex + '\n')
        changes.append('wrote ' + id_file(db))
    return changes


class _tx:
    """BEGIN IMMEDIATE ... COMMIT (ROLLBACK on error): takes the write lock up front, so two writers queue on the busy
    timeout instead of failing on a read-to-write upgrade."""
    def __init__(self, con): self.con = con
    def __enter__(self): self.con.execute('BEGIN IMMEDIATE'); return self.con
    def __exit__(self, et, ev, tb):
        self.con.execute('ROLLBACK' if et else 'COMMIT'); return False


# ---------------------------------------------------------------- values

def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def tid(n):
    return f'T-{n}'


def parse_tid(s):
    m = re.fullmatch(r'\s*[Tt]?-?\s*(\d+)\s*', str(s))
    if not m:
        raise TicketError(f'not a ticket number: {s!r} (use 12 or T-12)')
    return int(m.group(1))


def parse_since(s):
    """'24h', '7d', '90m', an ISO date ('2026-12-16') or date-time; naive times are local time. Returns UTC ISO 'Z'."""
    s = (s or '').strip()
    m = re.fullmatch(r'(\d+)\s*([mhd])', s)
    if m:
        delta = datetime.timedelta(**{dict(m='minutes', h='hours', d='days')[m.group(2)]: int(m.group(1))})
        return (datetime.datetime.now(datetime.timezone.utc) - delta).strftime('%Y-%m-%dT%H:%M:%SZ')
    try:
        t = datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
    except ValueError:
        raise TicketError(f'--since: not a time: {s!r} (use 24h, 7d, 2026-12-16 or 2026-12-16T09:00)')
    if t.tzinfo is None:
        t = t.astimezone()   # local
    return t.astimezone(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def priority_of(p):
    if p is None or p == '':
        return 2
    if isinstance(p, int) or str(p).isdigit():
        v = int(p)
        if v in PRIORITY_NAME: return v
    elif str(p).lower() in PRIORITIES:
        return PRIORITIES[str(p).lower()]
    raise TicketError(f'priority must be high / normal / low (or 1 / 2 / 3), not {p!r}')


def _choice(name, v, allowed):
    if v not in allowed:
        raise TicketError(f'{name} must be one of {", ".join(allowed)}, not {v!r}')
    return v


def norm_tags(tags):
    if tags is None: return []
    if isinstance(tags, str):
        tags = json.loads(tags) if tags.strip().startswith('[') else tags.split(',')
    out = []
    for t in tags:
        t = str(t).strip().lower()
        if t and t not in out: out.append(t)
    return out


def norm_options(opts):
    """[{key, label, detail, recommended}] from a list or a JSON string; keys unique, at most one recommended."""
    if opts in (None, '', []):
        return None
    if isinstance(opts, str):
        try:
            opts = json.loads(opts)
        except ValueError as e:
            raise TicketError(f'options: not valid JSON ({e})')
    if not isinstance(opts, list):
        raise TicketError('options must be a JSON list of {key, label, detail, recommended}')
    out, seen = [], set()
    for i, o in enumerate(opts):
        if not isinstance(o, dict) or not str(o.get('key', '')).strip() or not str(o.get('label', '')).strip():
            raise TicketError(f'option {i + 1}: needs a key and a label')
        k = str(o['key']).strip()
        if k in seen:
            raise TicketError(f'option key {k!r} used twice')
        seen.add(k)
        out.append(dict(key=k, label=str(o['label']).strip(), detail=str(o.get('detail') or '').strip(),
                        recommended=bool(o.get('recommended'))))
    if sum(o['recommended'] for o in out) > 1:
        raise TicketError('options: at most one can be recommended')
    return out


def _row(r, full=True):
    d = dict(r)
    d['tid'] = tid(d['id'])
    d['options'] = json.loads(d['options']) if d.get('options') else []
    d['tags'] = json.loads(d['tags']) if d.get('tags') else []
    d['priority_name'] = PRIORITY_NAME.get(d.get('priority'), str(d.get('priority')))
    if not full:
        d.pop('body', None)
    return d


def _event(con, n, who, action, frm=None, to=None, option=None, note=None, at=None):
    con.execute('INSERT INTO ticket_events (ticket_id, at, who, action, from_status, to_status, option, note) VALUES (?,?,?,?,?,?,?,?)',
                (n, at or now(), who or 'cli', action, frm, to, option, note))


def _who(who):
    who = str(who or '').strip()
    if not who:
        raise TicketError('who did it is required (app / cli / a session name)')
    return who[:80]


# ---------------------------------------------------------------- operations

def add(con, title, kind, body='', options=None, owner='shog', source=None, key=None, tags=None, priority=None, who='cli'):
    """Add a ticket. A dedupe key that already exists returns that ticket instead (created False)."""
    title = str(title or '').strip()
    if not title:
        raise TicketError('a ticket needs a title')
    kind = _choice('kind', kind, KINDS); owner = _choice('owner', owner, OWNERS)
    opts = norm_options(options); pr = priority_of(priority); tg = norm_tags(tags); who = _who(who)
    key = (str(key).strip() or None) if key is not None else None
    with _tx(con):
        if key:
            r = con.execute('SELECT * FROM tickets WHERE dedupe_key = ?', (key,)).fetchone()
            if r:
                return _row(r), False
        t = now()
        cur = con.execute("""INSERT INTO tickets (title, kind, body, options, status, priority, owner, source, dedupe_key, tags,
                                                  created_at, updated_at) VALUES (?,?,?,?, 'open', ?,?,?,?,?,?,?)""",
                          (title, kind, body or '', json.dumps(opts) if opts else None, pr, owner, source, key, json.dumps(tg), t, t))
        n = cur.lastrowid
        _event(con, n, who, 'created', None, 'open', at=t)
    return get(con, n), True


def get(con, n, events=True):
    n = parse_tid(n)
    r = con.execute('SELECT * FROM tickets WHERE id = ?', (n,)).fetchone()
    if not r:
        raise TicketError(f'no ticket {tid(n)}')
    d = _row(r)
    if events:
        d['events'] = [dict(e) for e in con.execute('SELECT * FROM ticket_events WHERE ticket_id = ? ORDER BY event_id', (n,))]
    return d


def listing(con, status=None, kind=None, owner=None, tag=None, q=None, limit=None, source=None):
    """Tickets matching every filter given. status: a list, 'all', or None (= open + deferred). q: words, each must
    appear in the title, body, source, tags or T-number (case-insensitive). source: text the ticket's source must
    contain (case-insensitive), e.g. 'discord' for the app's From Discord tab (2026-12-21)."""
    where, args = [], []
    st = DEFAULT_VIEW if status in (None, '', []) else status
    if isinstance(st, str):
        st = [x.strip() for x in st.split(',') if x.strip()]
    if 'all' not in st:
        for s in st: _choice('status', s, STATUSES)
        where.append(f"status IN ({','.join('?' * len(st))})"); args += list(st)
    for col, v, allowed in (('kind', kind, KINDS), ('owner', owner, OWNERS)):
        if v:
            vs = [x.strip() for x in (v.split(',') if isinstance(v, str) else v) if x.strip()]
            for x in vs: _choice(col, x, allowed)
            where.append(f"{col} IN ({','.join('?' * len(vs))})"); args += vs
    if source:
        where.append("LOWER(IFNULL(source,'')) LIKE ?"); args.append(f'%{str(source).strip().lower()}%')
    if tag:
        where.append('EXISTS (SELECT 1 FROM json_each(tickets.tags) WHERE value = ?)'); args.append(str(tag).strip().lower())
    for w in (q or '').split():
        m = re.fullmatch(r'[Tt]-?(\d+)', w)
        if m:
            where.append('id = ?'); args.append(int(m.group(1))); continue
        where.append("(title LIKE ? OR body LIKE ? OR IFNULL(source,'') LIKE ? OR tags LIKE ?)"); args += [f'%{w}%'] * 4
    sql = 'SELECT * FROM tickets' + (' WHERE ' + ' AND '.join(where) if where else '') + ' ORDER BY priority, id'
    if limit:
        sql += f' LIMIT {int(limit)}'
    return [_row(r, full=False) for r in con.execute(sql, args)]


def act(con, n, action, option=None, note=None, who='cli'):
    """approve / reject / defer / start / done / reopen. Approve needs --option when the ticket has options (unless
    it has exactly one); the others take none. Writes the event; decisions set decided_at and the decision fields."""
    if action not in ACTIONS:
        raise TicketError(f'action must be one of {", ".join(ACTIONS)}, not {action!r}')
    who = _who(who); n = parse_tid(n)
    note = (str(note).strip() or None) if note is not None else None
    option = (str(option).strip() or None) if option is not None else None
    with _tx(con):
        r = con.execute('SELECT * FROM tickets WHERE id = ?', (n,)).fetchone()
        if not r:
            raise TicketError(f'no ticket {tid(n)}')
        cur = _row(r)
        frm, to = ACTIONS[action]
        if cur['status'] not in frm:
            raise TicketError(f"{tid(n)} is {cur['status']}: can't {action} it (allowed from {', '.join(frm)})"
                              + ('; reopen it first' if action != 'reopen' else ''))
        opts = cur['options']
        if action == 'approve':
            keys = [o['key'] for o in opts]
            if opts and option is None:
                if len(opts) == 1:
                    option = keys[0]
                else:
                    rec = next((o['key'] for o in opts if o['recommended']), None)
                    raise TicketError(f"{tid(n)} has options {', '.join(keys)}" + (f' (recommended: {rec})' if rec else '')
                                      + ': say which one (--option KEY)')
            if option is not None and option not in keys:
                raise TicketError(f"{tid(n)}: no option {option!r}" + (f" (have {', '.join(keys)})" if keys else ' (it has no options)'))
        elif option is not None:
            raise TicketError(f'only approve takes an option')
        t = now()
        sets, args = ['status = ?', 'updated_at = ?'], [to, t]
        if action in DECISIONS:
            sets += ['decided_at = ?', 'decision_option = ?', 'decision_note = ?']
            args += [t, option if action == 'approve' else None, note]
        con.execute(f"UPDATE tickets SET {', '.join(sets)} WHERE id = ?", args + [n])
        _event(con, n, who, action, cur['status'], to, option, note, at=t)
    return get(con, n)


def note(con, n, text, who='cli'):
    who = _who(who); n = parse_tid(n)
    text = str(text or '').strip()
    if not text:
        raise TicketError('a note needs text')
    with _tx(con):
        r = con.execute('SELECT status FROM tickets WHERE id = ?', (n,)).fetchone()
        if not r:
            raise TicketError(f'no ticket {tid(n)}')
        t = now()
        con.execute('UPDATE tickets SET updated_at = ? WHERE id = ?', (t, n))
        _event(con, n, who, 'note', r['status'], r['status'], None, text, at=t)
    return get(con, n)


def decided(con, since=None):
    """Tickets decided (approved / rejected / deferred) at or after `since` (any parse_since form), newest first.
    Without since: the approved tickets nobody has started yet (waiting to be acted on)."""
    if since:
        s = parse_since(since)
        rows = con.execute('SELECT * FROM tickets WHERE decided_at >= ? ORDER BY decided_at DESC, id', (s,))
    else:
        rows = con.execute("SELECT * FROM tickets WHERE status = 'approved' ORDER BY decided_at DESC, id")
    return [_row(r) for r in rows]


def counts(con):
    return {r[0]: r[1] for r in con.execute('SELECT status, count(*) FROM tickets GROUP BY status')}
