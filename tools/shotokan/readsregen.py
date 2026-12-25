"""Re-write the generated Quick reads of stored sets (T-154, shog 2026-12-19): `py tools\\cli.py reads regen [--sets K,...] [--dry]`.

A change to quick_review_reads (T-153: 'Counter hits in pressure', the anti-air story row, ...) reaches the sets already in
sf6.db only when their reads and habits are written again. `reanalyze --live` does that, but re-analyses every capture;
this re-writes only the generated reads, from the stored rows, the way reanalyze and `queue run` do after an ingest.

Which sets: those reanalyze.generated_reads picks, a Quick set (not Full or Tournament) whose reads and habits rows all
carry the source 'generated from capture stats ...' (quick_review_reads --write-reads). A set with any hand-written read or
habit, a Full or Tournament set and a set with no reads are never touched; --sets K,... limits the run to those keys and
lists the ones it leaves alone. Per set: reanalyze.regen_reads (quick_review_reads.main for that set, in this process; the
stored source label put back, it names the batch the rows were made in). quick_review_reads also re-stores the set's
spectra rows with the current cut points, as every --write-reads does. review_docs is not written: hand-written review
text stays as stored.

Safety (T-150): a long job. It takes the writer lock as a session (`reads-regen-<pid>`, waits in the wait list behind short
jobs and a running batch, never forces; started with SHOTOKAN_SESSION naming the live session that holds sf6.db, it runs
inside it and neither takes nor releases it), one backup for the lock window (store.backup_recent 'reads-regen'), and
store.chunk after each set, so a waiting short job gets the lock every 25 sets or 10 minutes. A failing set is listed and
skipped; the run stops when sf6.db is still locked after a failed set (its connection is collected first) or past
2% failed sets (at least 3, at most 30). quick_review_reads is imported once at the start, so the run uses one version of it.

--dry runs the same loop on a VACUUM INTO copy of sf6.db in a temp folder (publishing.snapshot_copy; no lock, no backup)
and prints the same counts; sf6.db is not written.

Output: per habit (counts in the name read as N, so 'Anti-airs 2 vs 9' and 'Anti-airs 3 vs 5' are one habit), the rows changed, added
and removed, and the same for the reads rows (one per player).
"""
import collections as C, gc, math, os, re, shutil, sqlite3, tempfile, time

from . import reanalyze as RA

HABIT_COLS = ('kind', 'area', 'habit', 'seen', 'times', 'fix', 'confidence', 'source')
READ_COLS = ('character', 'archetype', 'lean', 'confidence', 'evidence', 'counter_note', 'risk_tolerance', 'temperament', 'source')


def _ro(db):
    return sqlite3.connect(f'file:{db}?mode=ro', uri=True)


def plan(con):
    """Set keys whose reads and habits were all generated (reanalyze.generated_reads, in SQL), in played order."""
    gen = RA.GEN_SRC + '%'
    not_gen = lambda t: f"SELECT 1 FROM {t} x WHERE x.set_key = s.set_key AND (x.source IS NULL OR x.source NOT LIKE ?)"
    sql = (f"SELECT s.set_key FROM sets s WHERE COALESCE(s.review, '') NOT IN ('Full', 'Tournament') "
           f"AND (EXISTS (SELECT 1 FROM reads r WHERE r.set_key = s.set_key) OR EXISTS (SELECT 1 FROM habits h WHERE h.set_key = s.set_key)) "
           f"AND NOT EXISTS ({not_gen('reads')}) AND NOT EXISTS ({not_gen('habits')}) ORDER BY s.played_date, s.set_key")
    return [r[0] for r in con.execute(sql, (gen, gen))]


def snap(con, key):
    """What reanalyze.generated_reads and regen_reads need: the set's review, its reads and habits rows."""
    s = RA._rows(con, 'SELECT review FROM sets WHERE set_key = ?', (key,))
    return dict(set=s[0] if s else None, reads=RA._rows(con, 'SELECT * FROM reads WHERE set_key = ?', (key,)),
                habits=RA._rows(con, 'SELECT * FROM habits WHERE set_key = ? ORDER BY habit_row', (key,)))


def writable(db, timeout=2):
    """True when a write transaction can start on db now (nothing else, in this process or another, holds its write lock)."""
    try:
        con = sqlite3.connect(db, timeout=timeout)
        try:
            con.execute('BEGIN IMMEDIATE'); con.rollback()
        finally:
            con.close()
        return True
    except sqlite3.OperationalError:
        return False


def why_not(sn):
    """Why a set given with --sets is left alone (None when it is a generated set)."""
    if sn['set'] is None:
        return 'not in sf6.db'
    if sn['set'].get('review') in ('Full', 'Tournament'):
        return f"{sn['set']['review']} review"
    if not sn['reads'] and not sn['habits']:
        return 'no reads or habits'
    if not RA.generated_reads(sn):
        return 'hand-written reads or habits'
    return None


def habit_name(h):
    """The habit's name with its numbers read as N (a count in the name is the same habit); a number that is part of a
    move name (2MK, 236P) stays."""
    return re.sub(r'(?<!\w)\d[\d,.]*(?![\w.])', 'N', h.get('habit') or '')


def diff(old, new, key, cols):
    """{name: Counter(changed=, added=, removed=, same=)} between two lists of rows, matched by key(row) in order."""
    out = C.defaultdict(C.Counter)
    a, b = C.defaultdict(list), C.defaultdict(list)
    for r in old:
        a[key(r)].append(r)
    for r in new:
        b[key(r)].append(r)
    for k in set(a) | set(b):
        name = k[-1]
        xs, ys = a.get(k, []), b.get(k, [])
        for x, y in zip(xs, ys):
            out[name]['same' if all(x.get(c) == y.get(c) for c in cols) else 'changed'] += 1
        if len(xs) > len(ys):
            out[name]['removed'] += len(xs) - len(ys)
        elif len(ys) > len(xs):
            out[name]['added'] += len(ys) - len(xs)
    return out


def set_diff(before, after):
    """(habits by name, reads by 'reads') for one set."""
    h = diff(before['habits'], after['habits'], lambda r: (r.get('player_id'), r.get('kind'), habit_name(r)), HABIT_COLS)
    r = diff(before['reads'], after['reads'], lambda r: (r.get('player_id'), 'reads'), READ_COLS)
    return h, r


def _merge(tot, part):
    for k, c in part.items():
        tot[k].update(c)


def _say(msg):
    print(msg, flush=True)   # progress shows at once when the output goes to a log file


def run(db, sets=None, say=_say, regen=None, tmp=None, max_errors=None):
    """The loop on db (no lock, no backup: run() / dry() around it). Returns the summary dict."""
    regen = regen or RA.regen_reads
    con = _ro(db)
    try:
        if sets:
            keys, skipped = [], {}
            for k in sets:
                why = why_not(snap(con, k))
                if why:
                    skipped[k] = why
                else:
                    keys.append(k)
        else:
            keys, skipped = plan(con), {}
    finally:
        con.close()
    for k, why in skipped.items():
        say(f'skip {k}: {why}')
    say(f'{len(keys)} sets with generated reads' + (f', {len(skipped)} left alone' if skipped else ''))
    own_tmp = tmp is None
    tmp = tmp or tempfile.mkdtemp(prefix='shotokan-reads-')
    habits, reads = C.defaultdict(C.Counter), C.defaultdict(C.Counter)
    failed, done, t0, stopped = {}, 0, time.time(), None
    thr = max_errors if max_errors is not None else max(3, min(30, math.ceil(0.02 * len(keys))))
    from . import store
    try:
        for i, k in enumerate(keys, 1):
            try:
                con = _ro(db)
                try:
                    before = snap(con, k)
                finally:
                    con.close()
                if not RA.generated_reads(before):   # changed since the plan (a review written meanwhile): leave it
                    skipped[k] = why_not(before) or 'changed since the plan'
                    continue
                regen(db, k, tmp, before)
                con = _ro(db)
                try:
                    after = snap(con, k)
                finally:
                    con.close()
                h, r = set_diff(before, after)
                _merge(habits, h); _merge(reads, r)
                done += 1
            except (Exception, SystemExit) as e:   # quick_review_reads stops with SystemExit on a set it can't build
                failed[k] = f'{type(e).__name__}: {e}'[:300]
                say(f'failed {k}: {failed[k]}')
            if k in failed:   # outside the except block, so the traceback (and the frames it holds) is gone
                gc.collect()   # a failed set's connection, left in a reference cycle, still holds its write lock until collected
                why = None if writable(db) else 'sf6.db still locked after a failed set'
                if why is None and len(failed) > thr:
                    why = f'{len(failed)} failed sets, past the limit of {thr}'
                if why:
                    stopped = why
                    say(f'stopping: {why}')
                    break
            store.chunk(db=db, say=say)   # T-150: a clean point between sets (a waiting short job gets the lock)
            if i % 100 == 0:
                el = time.time() - t0
                say(f'[{i}/{len(keys)}] {el / 60:.1f} min, about {el / i * (len(keys) - i) / 60:.0f} min left')
    finally:
        if own_tmp:
            shutil.rmtree(tmp, ignore_errors=True)
    return dict(sets=len(keys), done=done, failed=failed, skipped=skipped, stopped=stopped, secs=round(time.time() - t0, 1),
                habits={k: dict(v) for k, v in habits.items()}, reads=dict(reads.get('reads', C.Counter())))


def main(sets=None, dry=False, db=None, say=_say, regen=None):
    """`cli.py reads regen`: the lock, the window's backup and the loop on sf6.db; --dry on a copy (module doc)."""
    import paths
    from . import store
    from .store import lock
    db = db or paths.DB
    if not os.path.exists(db):
        raise SystemExit(f'no database at {db}')
    import quick_review_reads   # noqa: F401  imported once, before the first set (module doc)
    if dry:
        from .publishing import snapshot_copy
        say(f'dry run: a copy of {db} (nothing written to it)')
        with snapshot_copy(db) as copy:
            res = run(copy, sets, say, regen)
        res['dry'] = True
        return res
    inside = RA.inside_session(db)
    label = inside or f'reads-regen-{os.getpid()}'
    if inside:
        say(f'lock: inside session {inside} (SHOTOKAN_SESSION); left held')
    else:
        lock.acquire(label, db, kind='session', hours=lock.SESSION_HOURS, session=label, bind_pid=True, wait=True, say=say)
        os.environ[lock.SESSION_ENV] = label
        say(f'lock: session {label} taken')
    try:
        b = store.backup_recent(db, 'reads-regen'); say(f'backup: {b}')   # T-150: once per lock window
        res = run(db, sets, say, regen)
        res['backup'] = b
        return res
    finally:
        if not inside:
            RA.drop_lock(db, label)


def report(res):
    """The summary as lines: totals, then each habit with rows changed, added or removed (most first), then the reads rows."""
    out = [f"{'dry run: ' if res.get('dry') else ''}{res['done']} of {res['sets']} sets re-written in {res['secs']:.0f} s"
           + (f", {len(res['failed'])} failed" if res['failed'] else '') + (f", {len(res['skipped'])} left alone" if res['skipped'] else '')
           + (f"; STOPPED: {res['stopped']}" if res.get('stopped') else '')]
    rows = sorted(res['habits'].items(), key=lambda kv: (-(kv[1].get('changed', 0) + kv[1].get('added', 0) + kv[1].get('removed', 0)), kv[0]))
    tot = C.Counter()
    for _, c in rows:
        tot.update(c)
    out.append(f"habits: {tot['changed']} changed, {tot['added']} added, {tot['removed']} removed, {tot['same']} unchanged")
    moved = [(k, c) for k, c in rows if c.get('changed', 0) + c.get('added', 0) + c.get('removed', 0)]
    w = max([len(k) for k, _ in moved] + [5])
    if moved:
        out.append(f"  {'habit':<{w}}  changed  added  removed  same")
    for k, c in moved:
        out.append(f"  {k:<{w}}  {c.get('changed', 0):>7}  {c.get('added', 0):>5}  {c.get('removed', 0):>7}  {c.get('same', 0):>4}")
    if len(rows) > len(moved):
        out.append(f'  ({len(rows) - len(moved)} other habits unchanged)')
    r = res['reads']
    out.append(f"reads: {r.get('changed', 0)} changed, {r.get('added', 0)} added, {r.get('removed', 0)} removed, {r.get('same', 0)} unchanged")
    for k, e in res['failed'].items():
        out.append(f'WARNING failed {k}: {e}')   # T-223: code finish lists WARNING lines again at its end
    return out
