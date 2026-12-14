"""The capture queue: replays wanted for capture, so a list isn't forgotten before it expires (2026-12-11).

Replays stay playable by ID only until the next game patch, and Buckler lists only a player's last 100, so the IDs files
in tools\\batch\\ are the only record of what is still to record. Not every IDs file is meant to be recorded in full,
so only the lists added here are queued.

  add(file, priority=5)      queue every ID in an IDs file (pull-buckler-replays format: "ID  # date type: P1 (char) vs P2 (char)")
  sync()                     mark recorded (capture in replays\\ or sf6.db), failed / expired (batch_record.log)
  status()                   what's waiting, by list
  next(n, out)               the next N wanted IDs -> an IDs file for batch_record.py --file
  drop(lists or ids)         stop wanting them (kept as 'dropped')

Statuses: wanted, recorded, failed (recorder failed for the replay; retried by next() up to MAX_ATTEMPTS), expired (the
game said the replay doesn't exist), dropped. A failure caused by the game being on the wrong screen (start menu,
timeouts) leaves the replay wanted: it says nothing about the replay. batch_record.py calls sync() when a run ends.
Comments copied from IDs files hold players and characters only, never results (they are read before predictions).
"""
import collections as C, datetime as T, os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402

BATCH = os.path.join(TOOLS, 'batch')
LOG = os.path.join(BATCH, 'batch_record.log')
MAX_ATTEMPTS = 3
LINE = re.compile(r'\s*([A-Z0-9]{9})\b\s*(?:#\s*(.*))?$')
COMMENT = re.compile(r'(\d{4}-\d\d-\d\d \d\d:\d\d)\s+(\w+):\s*(.*)')
FAILED = re.compile(r'^\S+ ([A-Z0-9]{9}): FAILED \((.*?)\)(?: - retrying)?\s*$')
SCREEN = ("don't know how to reach", 'timed out', 'No status from')   # the game's state, not the replay's
GONE = ('No such replays', 'not found')
now = lambda: T.datetime.now().isoformat(timespec='seconds')


def _con():
    from shotokan import store
    con = store.connect()
    store.ensure(con)
    return con


def _have(con):
    """Replay IDs captured: files in replays\\ (any machine's captures end up there) plus sf6.db captures and games."""
    have = {r for r, in con.execute('SELECT replay_id FROM captures')} | {r for r, in con.execute('SELECT replay_id FROM games')}
    for f in os.listdir(paths.REPLAYS):
        m = re.match(r'([A-Z0-9]{9})\.json(\.gz)?$', f)
        if m:
            have.add(m.group(1))
    return have


def parse(path):
    """Rows (replay_id, pos, uploaded_at, battle_type, note) from an IDs file, and the list's player (the name in most comments)."""
    rows, names = [], C.Counter()
    for line in open(path, encoding='utf-8-sig', errors='replace'):
        m = LINE.match(line)
        if not m:
            continue
        rid, com = m.group(1), (m.group(2) or '').strip()
        c = COMMENT.match(com)
        up, bt, who = (c.group(1), c.group(2), c.group(3)) if c else (None, None, com)
        for n in re.findall(r'([^:()]+?) \([^)]*\)', who):
            names[re.sub(r'^\s*vs\s+', '', n).strip()] += 1
        rows.append((rid, len(rows) + 1, up, bt, com or None))
    return rows, (names.most_common(1)[0][0] if names else None)


def add(path, priority=5, con=None):
    con = con or _con()
    rows, player = parse(path)
    lst, t = os.path.basename(path), now()
    new = 0
    for rid, pos, up, bt, note in rows:
        cur = con.execute('INSERT OR IGNORE INTO capture_queue (replay_id, list, pos, player, uploaded_at, battle_type, note, priority, '
                          "status, attempts, added_at, updated_at) VALUES (?,?,?,?,?,?,?,?,'wanted',0,?,?)",
                          (rid, lst, pos, player, up, bt, note, priority, t, t))
        new += cur.rowcount
    con.commit()
    res = sync(con)
    print(f'{lst}: {len(rows)} IDs ({player or "player unknown"}), {new} new in the queue, {len(rows) - new} already there; '
          f'{res["recorded"]} marked recorded')
    return new


def sync(con=None, log=LOG):
    """Recorded from the replays folder / sf6.db; failed / expired from batch_record.log (the last error per replay)."""
    con = con or _con()
    have, t = _have(con), now()
    out = C.Counter()
    open_ids = {r: s for r, s in con.execute("SELECT replay_id, status FROM capture_queue WHERE status IN ('wanted', 'failed')")}
    for rid in open_ids:
        if rid in have:
            con.execute("UPDATE capture_queue SET status='recorded', last_error=NULL, updated_at=? WHERE replay_id=?", (t, rid)); out['recorded'] += 1
    fails = C.defaultdict(list)
    if os.path.exists(log):
        for line in open(log, encoding='utf-8', errors='replace'):
            m = FAILED.match(line.rstrip('\n'))
            if m and m.group(1) in open_ids and m.group(1) not in have:
                fails[m.group(1)].append(m.group(2))
    nf = os.path.join(os.path.dirname(log), 'not_found.txt')   # batch_record.py (2026-12-14): IDs CFN said don't exist
    if os.path.exists(nf):
        for line in open(nf, encoding='utf-8', errors='replace'):
            rid = line.split('#')[0].strip().upper()
            if rid in open_ids and rid not in have:
                fails[rid].append('No such replays found (not_found.txt)')
    for rid, errs in fails.items():
        real = [e for e in errs if not any(s in e for s in SCREEN)]
        last = errs[-1]
        if any(g in e for e in real for g in GONE):
            st = 'expired'
        elif real:
            st = 'failed'
        else:
            st = 'wanted'   # only wrong-screen failures: nothing wrong with the replay
        con.execute('UPDATE capture_queue SET status=?, attempts=?, last_error=?, updated_at=? WHERE replay_id=?', (st, len(real), last[:200], t, rid))
        out[st] += 1
    con.commit()
    return out


def status(con=None):
    con = con or _con()
    sync(con)
    rows = con.execute("""SELECT list, player, MIN(priority), COUNT(*), SUM(status='wanted'), SUM(status='recorded'), SUM(status='failed'),
                                 SUM(status='expired'), SUM(status='dropped'), MIN(CASE WHEN status IN ('wanted','failed') THEN uploaded_at END)
                          FROM capture_queue GROUP BY list ORDER BY MIN(priority), list""").fetchall()
    if not rows:
        print('capture queue is empty: py tools\\cli.py wanted add <IDs file>'); return rows
    print(f"{'list':<44} {'player':<18} pri  total wanted recorded failed expired dropped  oldest wanted")
    for l, p, pr, n, w, r, f, e, d, old in rows:
        print(f'{l[:44]:<44} {(p or "")[:18]:<18} {pr:>3} {n:>6} {w:>6} {r:>8} {f:>6} {e:>7} {d:>7}  {old or ""}')
    tot = con.execute("SELECT SUM(status='wanted'), SUM(status='failed') FROM capture_queue").fetchone()
    print(f'{tot[0] or 0} wanted, {tot[1] or 0} failed (retried by next until {MAX_ATTEMPTS} attempts)')
    return rows


def next_ids(n, out=None, lst=None, con=None):
    """The next N to record: priority, then list, then position in the list (the order the list was pulled)."""
    con = con or _con()
    sync(con)
    q = f"SELECT replay_id, note, list FROM capture_queue WHERE (status='wanted' OR (status='failed' AND attempts<{MAX_ATTEMPTS}))"
    args = []
    if lst:
        q += ' AND list LIKE ?'; args.append(f'%{lst}%')
    rows = con.execute(q + ' ORDER BY priority, list, pos LIMIT ?', args + [n]).fetchall()
    out = out or os.path.join(BATCH, f'ids_next_{T.date.today().isoformat()}.txt')
    with open(out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(f'# capture queue, next {len(rows)} ({now()}); py batch_record.py --file {os.path.basename(out)}\n')
        for rid, note, l in rows:
            f.write(f'{rid}  # {note or ""}  [{l}]\n')
    print(f'{len(rows)} IDs -> {out}')
    return out


def drop(keys, con=None):
    """Stop wanting a list (file name, or part of it) or replay IDs; they stay in the table as 'dropped'."""
    con = con or _con()
    n = 0
    for k in keys:
        if re.fullmatch(r'[A-Z0-9]{9}', k):
            n += con.execute("UPDATE capture_queue SET status='dropped', updated_at=? WHERE replay_id=? AND status IN ('wanted','failed')", (now(), k)).rowcount
        else:
            n += con.execute("UPDATE capture_queue SET status='dropped', updated_at=? WHERE list LIKE ? AND status IN ('wanted','failed')", (now(), f'%{k}%')).rowcount
    con.commit()
    print(f'{n} dropped')
    return n
