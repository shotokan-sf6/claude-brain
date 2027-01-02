r"""Approved lists: which replay lists `inbox pull` may Quick-review by itself (T-244, 2026-12-26).

  py tools\cli.py review-lists approve FILE --note "who said yes, when, ticket" --focus CFN,CFN | --focus-char CHAR
  py tools\cli.py review-lists status | hold LIST | release LIST | cancel LIST

An approval is a row in `review_lists`, entered by the coordinator after a yes, with the list's games in `review_list_ids`
(order, Buckler time, players; never results). Nothing is reviewed without one. Every pull calls check(): an approved list
is started with the normal `queue plan` and `queue run` (blind prediction first, frozen code, sf6.db lock, one backup) in
work\queue-<date>-auto-<list>\ when

  - every game of it is here, or
  - games are missing and nothing new came for QUIET_HOURS: then only the sets that are complete according to the list
    (queue.group() on the list's own players and times). A set with a missing game would look like an unfinished one, so it
    waits for the game, or for `release`.

Left to a person, never started here: the configured player's own games (left_out 'own'; their lost sets get a Full review
with a blind prediction of its own), a game none of the focus players is in ('nofocus'), a set the run left out ('hand': it
needs splitting), a set the patch check flags, a set whose games are in two lists (a request cut into batches: put the files
together and approve that one), and every Full review. A game without a Buckler time holds its whole list back:
the played order is unknown. A run that stops with an error or is cut off puts its list on 'held' and is not tried again until
`release`.

Results: `queue run` prints them, so its output is filtered (safe_line) before run.log gets it, and nothing here reads or says one.
"""
import argparse, collections as C, contextlib, datetime as T, json, os, re, sqlite3, subprocess, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402
from . import captures as K, wanted as W  # noqa: E402

QUIET_HOURS = 2
PLAYERS = re.compile(r'(.+?) \(([^()]+)\) vs (.+) \(([^()]+)\)$')
WHY = dict(own="your own games: review them by hand", nofocus='no focus player in them', hand='left out by the run (a set to split by hand, or see run.log)')
now = lambda: T.datetime.now().replace(microsecond=0)
iso = lambda t: t.isoformat(timespec='seconds')


@contextlib.contextmanager
def short_hold(what, minutes=None):
    """sf6.db for a quick write, like the other short jobs (T-150 / T-151): waits in the list (15 minutes, SHOTOKAN_LOCK_WAIT), a
    running batch lets it in at its next boundary; no full backup. Unlike lock.short_job the lock is always given back at the
    end of the block, also when sf6.db was free: the review started afterwards is another process and needs it."""
    from ..store import lock as L
    if os.environ.get(L.SESSION_ENV):   # inside someone's session: write under it
        yield
        return
    if minutes is None:
        minutes = float(os.environ.get(L.WAIT_ENV) or L.SHORT_WAIT_MINUTES)
    label = f'{what}-{os.getpid()}'
    L.acquire(label, paths.DB, kind='session', session=label, short=True, wait=True, timeout=minutes * 60, say=lambda m: print(m, flush=True))
    os.environ[L.SESSION_ENV] = label
    try:
        yield
    finally:
        os.environ.pop(L.SESSION_ENV, None)
        try:
            L.release(paths.DB, session=label)
        except L.Locked:
            pass   # over its 10 minutes and handed on


def _ro():
    return sqlite3.connect(f'file:{paths.DB}?mode=ro', uri=True)


def _write(sql, rows, what='review-lists'):
    """Run (sql, args) rows in one short hold."""
    from .. import store
    from ..store import lock as L
    with short_hold(what):
        con = store.connect(paths.DB)
        try:
            for q, a in ([(sql, rows)] if isinstance(sql, str) else sql):
                con.execute(q, a)
            L.assert_held(paths.DB); con.commit()
        finally:
            con.close()


def lists(con, status=None):
    """The approved lists as dicts, oldest approval first ([] on a database without the tables)."""
    try:
        cur = con.execute('SELECT * FROM review_lists' + (' WHERE status = ?' if status else '') + ' ORDER BY approved_at, list', (status,) if status else ())
    except sqlite3.OperationalError:
        return []
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def find(con, name):
    """One list by its name, or a part of it that fits only one."""
    ls = lists(con); hit = [x for x in ls if x['list'] == name] or [x for x in ls if name.lower() in x['list'].lower()]
    if len(hit) != 1:
        raise SystemExit(f'{len(hit)} lists fit "{name}"' + (': ' + ', '.join(x['list'] for x in hit) if hit else '; review-lists status names them'))
    return hit[0]


AFTER = re.compile(r'(?:\s*\(src \w+\)|(?<=[)\]])\s*\[[^\[\]]*\])\s*$')   # what a list's maker may put after the second character: (src CFN), [a label]


def players(note):
    """((name, character), (name, character)) from an IDs file comment, or None. Labels after the second character are ignored (T-330)."""
    m = W.COMMENT.match(note or '')
    who = m.group(3).strip() if m else ''
    while AFTER.search(who):
        who = AFTER.sub('', who)
    m = PLAYERS.match(who)
    return ((m[1].strip(), m[2]), (m[3].strip(), m[4])) if m else None


# ---- the coordinator's commands --------------------------------------------------------------------------------------

def approve(path, note, focus=None, focus_char=None, unnamed=False):
    rows, _ = W.parse(path)
    name = os.path.basename(path)
    if not rows:
        raise SystemExit(f'no replay IDs in {path}')
    if not (note or '').strip():
        raise SystemExit('refused: --note says who approved the list and when (whose yes, the date, the ticket)')
    focus = [x.strip() for x in (focus or '').split(',') if x.strip()]
    if bool(focus) == bool(focus_char):
        src = C.Counter(m for r in rows for m in re.findall(r'\(src (\d+)\)', r[4] or ''))
        raise SystemExit('refused: say whose sets these are, --focus CFN,CFN or --focus-char CHARACTER'
                         + (f". The list's games came from these players: --focus {','.join(src)}" if src else ''))
    if [x for x in focus if not x.isdigit()]:
        raise SystemExit('refused: --focus takes CFN IDs (players rename)')
    if paths.PLAYER_CFN and str(paths.PLAYER_CFN) in focus:
        raise SystemExit("refused: your own sets aren't reviewed by themselves (T-244)")
    odd = [r for r in rows if (m := W.COMMENT.match(r[4] or '')) and m.group(3).strip() and not players(r[4])]   # names nobody we can read; no names at all is a plain list
    if 2 * len(odd) > len(rows) and not unnamed:
        raise SystemExit(f"refused: the players can't be read in {len(odd)} of {len(rows)} comments, so sets would be held or cut in two (T-330). First one: "
                         f'{odd[0][0]}  # {odd[0][4]}\nA comment reads: 2026-01-05 10:00 ranked: NAME (Character) vs NAME (Character). Correct the file, or add --unnamed')
    times = K.battle_log_times(extra_files=[path]); t = iso(now())
    con = _ro(); old = {x['list'] for x in lists(con)}; con.close()
    todo = [('INSERT INTO review_lists (list, note, focus, focus_char, status, approved_at, updated_at) VALUES (?,?,?,?,?,?,?) ON CONFLICT(list) DO UPDATE SET '
             "note=excluded.note, focus=excluded.focus, focus_char=excluded.focus_char, status='approved', why=NULL, released=0, run_started=NULL, "
             'approved_at=excluded.approved_at, updated_at=excluded.updated_at', (name, note.strip(), ','.join(focus) or None, focus_char, 'approved', t, t)),
            ('DELETE FROM review_list_ids WHERE list = ?', (name,))]
    untimed = 0
    for rid, pos, up, bt, com in rows:
        up2, bt2 = times.get(rid, (None, None)); up = up or up2; untimed += not up
        todo.append(('INSERT OR IGNORE INTO review_list_ids (list, replay_id, pos, uploaded_at, battle_type, note) VALUES (?,?,?,?,?,?)',
                     (name, rid, pos, up, bt or (K.BATTLE_TYPES.get(bt2, bt2) if bt2 else None), com)))
    _write(todo, None)
    print(f"{name}: {len({r[0] for r in rows})} games approved{' again' if name in old else ''} for automatic Quick reviews"
          + (f'; {untimed} without a Buckler time: the list waits until they have one (put them in the file and approve it again)' if untimed else '')
          + (f"; the players can't be read in {len(odd)} comments: each of those games counts as a set of its own" if odd else ''))
    return name


def set_status(name, action):
    con = _ro(); x = find(con, name); con.close(); t, lst = iso(now()), x['list']
    if action == 'release' and x['status'] == 'held':
        q, a, say = "UPDATE review_lists SET status='approved', why=NULL, run_started=NULL, updated_at=? WHERE list=?", (t, lst), 'approved again: the next inbox pull goes on with it'
    elif action == 'release' and x['status'] == 'approved':
        q, a, say = 'UPDATE review_lists SET released=1, updated_at=? WHERE list=?', (t, lst), 'released: reviewed without its missing games'
    elif action == 'release':
        raise SystemExit(f"{lst} is {x['status']}: approve it again instead")
    else:
        st = dict(hold='held', cancel='cancelled')[action]
        q, a, say = 'UPDATE review_lists SET status=?, why=?, updated_at=? WHERE list=?', (st, 'by hand' if st == 'held' else None, t, lst), st
    _write(q, a)
    print(f'{lst}: {say}')


# ---- what a list is waiting for --------------------------------------------------------------------------------------

def here(rid):
    """Its capture is in replays and finished: with a sidecar (written last), or 2 minutes old (from before sidecars)."""
    for x in ('.json.gz', '.json'):
        p = os.path.join(paths.REPLAYS, rid + x)
        if os.path.exists(p):
            return os.path.exists(K.sidecar_path(rid)) or T.datetime.now().timestamp() - os.path.getmtime(p) > 120
    return False


def look(con, x, quiet_since=None, at=None):
    """Where a list stands (reads names of files and rows, no capture): total, here, reviewed, left_out {why: n}, missing,
    ready [replay IDs a review can start with], wait (why nothing starts, or None), held [(why, [IDs])]. quiet_since: when the
    last new capture came (an ISO time)."""
    from ..review import queue as Q
    from .. import patches
    at = at or now()
    rows = con.execute('SELECT replay_id, uploaded_at, battle_type, note, left_out FROM review_list_ids WHERE list=? ORDER BY pos', (x['list'],)).fetchall()
    games = {r for r, in con.execute('SELECT g.replay_id FROM games g JOIN review_list_ids i ON i.replay_id = g.replay_id AND i.list=?', (x['list'],))}
    is_here = {r[0]: here(r[0]) for r in rows}
    out = dict(list=x['list'], total=len(rows), here=sum(is_here[r[0]] or r[0] in games for r in rows), reviewed=len(games),
               left_out=dict(C.Counter(r[4] for r in rows if r[4] and r[0] not in games)), missing=0, ready=[], wait=None, held=[])
    todo = [r for r in rows if r[0] not in games and not r[4]]
    missing = {r[0] for r in todo if not is_here[r[0]]}; out['missing'] = len(missing)
    if not todo:
        return out
    untimed = sum(not r[1] for r in todo)
    if untimed:
        out['wait'] = f'{untimed} games without a Buckler time: the played order is unknown'
        return out
    whole = not missing or x['released']
    if not whole:
        since = max(t for t in (quiet_since, x['approved_at']) if t)
        left = QUIET_HOURS * 60 - (at - T.datetime.fromisoformat(since)).total_seconds() / 60
        if left > 0:
            out['wait'] = f'{len(missing)} games still to come (the complete sets start after {QUIET_HOURS} quiet hours, {left:.0f} min left)'
            return out
        if [r for r in todo if r[0] in missing and not players(r[3])]:
            out['wait'] = f"{len(missing)} games missing and the list doesn't name their players, so the complete sets aren't known; `review-lists release` reviews what is here"
            return out
    own = {r[0] for r in rows}   # every list, whatever its state: a set cut in two by the lists is still one set
    others = {r[0]: r for r in con.execute('SELECT replay_id, uploaded_at, battle_type, note, list FROM review_list_ids WHERE list<>? AND uploaded_at IS NOT NULL', (x['list'],)) if r[0] not in own}
    flagged = {f['replay_id'] for f in patches.check(con, [r[0] for r in todo if is_here[r[0]]])['flags']} if len(todo) > len(missing) else set()
    def bad(ids):
        far = [others[i] for i in ids if i in others]; near = not far and any(_near(nameless[i], o[1]) for i in ids if i in nameless for o in others.values())
        return (f'other games of it are in {far[0][4]}' if far else 'the list does not name its players and another list has games close by' if near else 'a game is missing' if not whole and missing & set(ids)
                else 'the patch check flags a game' if flagged & set(ids) else None)
    nameless = {r[0]: r[1] for r in todo if not players(r[3])}   # whose set it is can't be told: any game of another list close by counts
    for ids in _sets(Q, todo + [o for o in others.values() if players(o[3])]):
        got = [i for i in ids if is_here.get(i)]
        why = bad(ids) if got else None
        if why and got:
            out['held'].append((why, got))
        elif got:
            out['ready'] += got
    if not out['ready'] and (out['held'] or not whole):   # nothing held in a released list: finished without its missing games
        out['wait'] = f'only sets that are held back: {len(out["held"])}'
    return out


def _near(a, b, minutes=30):
    """Within the longest gap a set can have (a custom room's)."""
    return abs((T.datetime.fromisoformat(a[:16]) - T.datetime.fromisoformat(b[:16])).total_seconds()) <= minutes * 60


def _sets(Q, todo):
    """The list's games as sets, by the planner's own rule on what the list says (Q.group, a player's name standing in for
    the CFN ID). A game without players in its comment is a set of its own."""
    games, times, alone = [], {}, []
    for rid, up, bt, note, _ in todo:
        who = players(note); times[rid] = up
        if not who:
            alone.append([rid]); continue
        (n1, c1), (n2, c2) = who
        games.append((rid, dict(battle_type=K._bt(bt) or 0, p1_cfn_id=n1, p1_name=n1, p1_char=c1, p2_cfn_id=n2, p2_name=n2, p2_char=c2)))
    games.sort(key=lambda g: times[g[0]])
    return [s['ids'] for s in Q.group(games, set(), times, None)] + alone


# ---- starting and closing a run --------------------------------------------------------------------------------------

def safe_line(line):
    """What run.log may keep of a `queue run` output line, or None. Only these: a line this doesn't know is dropped, because
    the run prints results."""
    m = re.match(r'##### set \d+', line)
    if m:
        return m.group(0)   # sets.json says who
    if re.match(r'\s*(code[: ]|lock: |waiting for |backup: |NOTE: )', line):   # NOTE: queue._note, no results (T-245)
        return line.rstrip()
    if 'SPLIT NEEDED' in line:
        return '  needs splitting by hand, skipped'
    return '  ingested' if line.lstrip().startswith('INGESTED') else None


def queue_run(sets_file, out):
    """`queue run` in a process of its own; its exit code. run.log gets the lines without results, run.err what it wrote to stderr."""
    with open(os.path.join(out, 'run.log'), 'a', encoding='utf-8') as log, open(os.path.join(out, 'run.err'), 'a', encoding='utf-8') as err:
        p = subprocess.Popen([sys.executable, os.path.join(TOOLS, 'cli.py'), 'queue', 'run', sets_file], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=err, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONUTF8='1'))
        for line in p.stdout:
            keep = safe_line(line)
            if keep:
                log.write(keep + '\n'); log.flush()
        return p.wait()


def plan(x, ids, out):
    """The normal `queue plan` for these games into <out>\\sets.json. Several focus players: one plan each, then one file in
    played order, so there is one run and one backup."""
    from ..review import queue as Q
    con = _ro()
    rows = {r[0]: r[1:] for r in con.execute('SELECT replay_id, uploaded_at, battle_type, note FROM review_list_ids WHERE list=?', (x['list'],))}
    con.close()
    f = os.path.join(out, 'ids.txt')
    with open(f, 'w', encoding='utf-8', newline='\n') as fh:   # the list's times go to the planner this way
        fh.writelines(f'{r}  # {rows[r][2] if W.COMMENT.match(rows[r][2] or "") else f"{rows[r][0]} {rows[r][1] or None}:"}\n' for r in ids)
    if x['focus_char']:
        Q.plan(ids, out, focus_char=x['focus_char'], ids_file=f)
    else:
        info = {r: _cfns(Q, r) for r in ids}; left = list(ids); sets = []
        for cfn in x['focus'].split(','):
            mine = [r for r in left if cfn in info[r]]; left = [r for r in left if r not in mine]
            if mine:
                sets += Q.plan(mine, os.path.join(out, f'plan-{cfn}'), focus=cfn, ids_file=f)
        sets.sort(key=lambda s: (s['times'] or [s['before']])[0])
        K.write_json(os.path.join(out, 'sets.json'), sets)
    sets = json.load(open(os.path.join(out, 'sets.json'), encoding='utf-8'))
    if paths.PLAYER_CFN and any(str(paths.PLAYER_CFN) in (s['focus_cfn'], s['opp_cfn']) for s in sets):
        raise RuntimeError("the plan holds the configured player's own sets")   # start() took them out: never go on if one is left
    return sets


def _cfns(Q, rid):
    i = Q._info(rid)
    return {str(i['p1_cfn_id']), str(i['p2_cfn_id'])}


def start(x, ready, say, tell, stopped=lambda: False):
    """Review a list's ready games: leave out the ones for a person, plan, run, close(). True when a run was made. The list's
    row is claimed only while it is still 'approved', right before the run: a cancel or hold given meanwhile counts."""
    from ..review import queue as Q
    lst = x['list']
    if not paths.PLAYER_CFN:
        tell(f'review:{lst}', f'{lst}: not reviewed: shotokan.json has no cfn_id, so your own games could not be left out'); return False
    out = None
    try:
        left = {}
        for r in ready:
            i = Q._info(r); cf = {str(i['p1_cfn_id']), str(i['p2_cfn_id'])}
            if str(paths.PLAYER_CFN) in cf:
                left[r] = 'own'
            elif not (cf & set((x['focus'] or '').split(',')) if x['focus'] else x['focus_char'] in (i['p1_char'], i['p2_char'])):
                left[r] = 'nofocus'
        if left:
            _write([('UPDATE review_list_ids SET left_out=? WHERE list=? AND replay_id=?', (w, lst, r)) for r, w in left.items()], None)
            say(f"{lst}: " + '; '.join(f'{n} left out ({WHY[w]})' for w, n in C.Counter(left.values()).items()))
        ids = [r for r in ready if r not in left]
        if not ids:
            return False
        base = os.path.join(paths.HOME, 'work', f"queue-{T.date.today().isoformat()}-auto-{re.sub(r'[^A-Za-z0-9_-]+', '-', os.path.splitext(lst)[0])}")
        n = 1
        while os.path.exists(base + (f'-{n}' if n > 1 else '')):
            n += 1
        out = base + (f'-{n}' if n > 1 else ''); os.makedirs(out)
        sets = plan(x, ids, out)
        if not sets:
            return False   # every one of them is in sf6.db by now
        _write("UPDATE review_lists SET run_dir=?, run_started=?, updated_at=? WHERE list=? AND status='approved'", (out, iso(now()), iso(now()), lst))
        con = _ro(); mine = con.execute("SELECT 1 FROM review_lists WHERE list=? AND status='approved' AND run_dir=?", (lst, out)).fetchone(); con.close()
        if not mine or stopped():
            _write('UPDATE review_lists SET run_started=NULL WHERE list=?', (lst,))
            say(f'{lst}: not started, it was stopped meanwhile'); return False
    except (Exception, SystemExit) as e:
        from ..store import lock as L
        if isinstance(e, L.Locked):
            say(f'{lst}: sf6.db is busy, the review waits'); return False
        _write("UPDATE review_lists SET status='held', why=?, updated_at=? WHERE list=? AND status='approved'", (f'the plan failed: {type(e).__name__}: {str(e)[:150]}', iso(now()), lst))
        tell(f'review:{lst}', f'{lst}: held, the plan failed ({type(e).__name__})'); return False
    tell(f'review:{lst}', f'{lst}: Quick reviews started, {len(sets)} sets, {len(ids)} games ({out})')
    rc = queue_run(os.path.join(out, 'sets.json'), out)
    K.write_json(os.path.join(out, 'exit.json'), dict(exit=rc, at=iso(now())))
    close(dict(x, run_dir=out), tell)
    return True


def close(x, tell):
    """After a run: 'held' when it stopped with an error or was cut off (no exit.json), else the sets it left out are a
    person's; 'done' when nothing is left. Also closes a run whose pull was ended before it could."""
    from .. import globalsteps as GS
    lst, out = x['list'], x['run_dir']
    due = GS.read(paths.DB)   # queue run clears it itself, also after an error; one that was killed can't (T-245)
    tell('rebuild', f'{lst}: the once-per-batch steps are still due: the next queue run does them, or `cli.py queue finish`' if due and not GS.live(due) else None)
    try:
        rc = json.load(open(os.path.join(out, 'exit.json'), encoding='utf-8'))['exit']
    except (OSError, ValueError, KeyError, TypeError):
        rc = None
    if rc:
        why = f'queue run stopped with exit code {rc}: see {os.path.join(out, "run.err")}'
    elif rc is None:
        why = f'the run in {out} was cut off'
    if rc != 0:
        _write("UPDATE review_lists SET status=CASE status WHEN 'approved' THEN 'held' ELSE status END, why=?, run_started=NULL, updated_at=? WHERE list=?", (why, iso(now()), lst))   # cancelled stays cancelled
        tell(f'review:{lst}', f'{lst}: stopped, {why}; a held list goes on with `review-lists release`'); return
    sets = json.load(open(os.path.join(out, 'sets.json'), encoding='utf-8'))
    con = _ro(); games = {r for r, in con.execute('SELECT replay_id FROM games')}; con.close()
    over = [s for s in sets if not set(s['ids']) <= games]
    todo = [('UPDATE review_list_ids SET left_out=? WHERE list=? AND replay_id=?', ('hand', lst, r)) for s in over for r in s['ids'] if r not in games]
    _write(todo + [('UPDATE review_lists SET run_started=NULL, updated_at=? WHERE list=?', (iso(now()), lst))], None)
    tell(f'review:{lst}', f'{lst}: Quick reviews finished, {len(sets) - len(over)} of {len(sets)} sets in sf6.db'
         + (f'; left for you to split: {", ".join(s["ids"][0] for s in over)} (first game of each)' if over else ''))


def check(quiet_since=None, say=print, tell=lambda k, m: print(m), stopped=lambda: False):
    """Every approved list once: close what was cut off, mark what is finished, start what is ready. One run at most: a run takes
    a while, and after it the next round looks at the share and reads the lists again (a cancel, a hold, a list still recording)."""
    from ..store import lock as L
    con = _ro(); todo = lists(con, 'approved'); con.close()
    for x in todo:
        if stopped():
            say('stopped: no more reviews'); return
        try:
            if x['run_started']:
                close(x, tell); continue   # the pull that started it was ended
            con = _ro()
            try:
                s = look(con, x, quiet_since)
            finally:
                con.close()
            if not s['ready'] and not s['wait'] and (x['released'] or not s['missing']):
                _write("UPDATE review_lists SET status='done', updated_at=? WHERE list=? AND status='approved'", (iso(now()), x['list']))
                tell(f"review:{x['list']}", describe(s) + ': done'); continue
            if s['held'] or s['wait']:
                say(describe(s))
            for why in sorted({w for w, _ in s['held']}):
                n = [i for w, i in s['held'] if w == why]
                tell(f"held:{x['list']}:{why}", f"{x['list']}: {len(n)} sets wait, {why}: {', '.join(i[0] for i in n)} (first game here)")
            if s['ready']:
                busy = L.status(paths.DB)
                if busy and busy['live'] and busy.get('session') != (os.environ.get(L.SESSION_ENV) or 0):
                    say(f"{x['list']}: ready, but sf6.db is held by {busy.get('owner')}; next round"); return
                if start(x, s['ready'], say, tell, stopped):
                    return
        except L.Locked as e:
            say(f"{x['list']}: sf6.db is busy ({str(e)[:80]}); next round"); return


def describe(s):
    left = sum(s['left_out'].values())
    return (f"{s['list']}: {s['here']} of {s['total']} games here, {s['reviewed']} reviewed"
            + (f', {left} left for you' if left else '') + (f"; waits: {s['wait']}" if s['wait'] else f"; {len(s['ready'])} ready" if s['ready'] else ''))


def status(quiet_since=None, say=print):
    """Every list and what it waits for, and the captures that came over the network and are in no approved list."""
    con = _ro()
    try:
        ls = lists(con)
        for x in ls:
            s = look(con, x, quiet_since)
            say(f"  [{x['status']}] " + describe(s if x['status'] == 'approved' else dict(s, wait=x['why'], ready=[])) + (' (released)' if x['released'] else ''))
            for why, ids in s['held'] if x['status'] == 'approved' else []:
                say(f"      held, {why}: {' '.join(ids)}")
            for w, n in s['left_out'].items():
                say(f'      {n} left for you: {WHY[w]}')
        if not ls:
            say('  no approved lists: nothing is reviewed by itself')
        try:
            q = ("SELECT c.source, COUNT(*) FROM captures c WHERE c.bundle_id LIKE 'pull-%' AND NOT EXISTS (SELECT 1 FROM games g WHERE g.replay_id = c.replay_id) "
                 "AND NOT EXISTS (SELECT 1 FROM review_list_ids i WHERE i.replay_id = c.replay_id) GROUP BY c.source")
            for src, n in con.execute(q).fetchall():
                say(f'  {n} imported from {src or "no list"}: waiting, no approved list')
        except sqlite3.OperationalError:
            pass
    finally:
        con.close()


def main(argv):
    ap = argparse.ArgumentParser(prog='cli.py review-lists'); sub = ap.add_subparsers(dest='do', required=True)
    a = sub.add_parser('approve'); a.add_argument('file'); a.add_argument('--note', default=''); a.add_argument('--focus'); a.add_argument('--focus-char')
    a.add_argument('--unnamed', action='store_true', help="approve a list whose comments don't name the players")
    sub.add_parser('status')
    for k in ('hold', 'release', 'cancel'):
        sub.add_parser(k).add_argument('list')
    a = ap.parse_args(argv)
    if a.do == 'approve':
        approve(a.file, a.note, a.focus, a.focus_char, a.unnamed)
    elif a.do == 'status':
        from . import pull
        status(pull.load_state().get('last_new'))
    else:
        set_status(a.list, a.do)
    return 0
