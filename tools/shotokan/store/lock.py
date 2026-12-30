"""The sf6.db writer lock (shog, 2026-12-15): one writer at a time, across sessions and processes.

A lock file next to the database (<db>.lock, e.g. history\\sf6.db.lock) holds JSON: kind, owner (what is writing), pid,
session (a label), host, started, and for a session lock its expiry. Two kinds:
  process  taken automatically by every writer in the package: store.connect() (writable) and store.ensure() hold it until
           the process exits (ingest, review ingest, queue run, migrate, the backfills), and character_combos.rebuild takes it
           (its __main__, and `publish auto --combos` in-process, T-119). Re-entrant within one process only: a child
           process is refused, so a writer that holds it calls other writers in-process (or passes a session). A lock whose pid is no longer running is stale and is taken over.
  session  `py tools\\cli.py db lock acquire LABEL [--hours H]`: a claim for a whole piece of work (a bundle review, a
           backfill run by hand) that outlives single commands. Released by `db lock release`, or stale after its expiry
           (default 6 h). While it is held, only processes started with the environment variable SHOTOKAN_SESSION=LABEL
           may write (they write under it and leave no file of their own); everything else is refused.
Creating the file is atomic (O_CREAT | O_EXCL), so two writers can't both take it. A refused writer gets Locked (a
RuntimeError, so callers that never fail over bookkeeping, e.g. batch_record's queue sync, catch it like any error).

Chunked locks, the wait list and short holds (T-150, shog 2026-12-19):
  short    `db lock acquire LABEL --short --wait`: a session lock for a short job (store a prediction, one single-set
           ingest, a re-store), capped at SHORT_MINUTES (10) from the grant: it expires then (stale, taken over by the next
           waiter) and can't be renewed. `db lock status` shows the minutes left, or the overrun. A short hold that is over
           (released, expired, handed on) is recorded in <db>.lock.ended; its writers (SHOTOKAN_SESSION=LABEL) are refused
           at store.connect / ensure, at the ingest's commit and at chunk points (assert_held). Reclaiming an expired one
           prints a WARNING line to stderr and to <db>.lock.log.
  waiters  the lock file's "waiters" list. A writer that asks to wait (wait=True: `--short --wait`, the queue run and
           reanalyze) joins it and polls until it is granted. Each change to an existing lock file happens under a small
           OS lock (byte 0 of <db>.lock.mu: msvcrt.locking / flock, dropped by the OS when a process dies), so joining,
           hand-over, renew and release never race.
  hand-over  a release (or a stale holder: dead pid, expired session) never just deletes the file while someone waits:
           it rewrites it with the next waiter as the holder. Order: short waiters first (first come, first served), then the
           long job that yielded to them ("resume"), then waiting long jobs. So a second long job waits for the running
           batch to end, and a short job never waits for a whole batch.
  chunks   a long job calls chunk(con) at a clean point in its loop (between sets, nothing half-written): every CHUNK_SETS
           (25) calls or CHUNK_SECONDS (10 min) it commits and, when a short job waits, hands the lock to it (yield_to_short)
           and waits to get it back (the resume entry). The window's backup record (below) comes back with it. With no
           short waiter it keeps the lock: releasing to nobody would only let another long job in.
  window   one lock hold = one window. The window's full backup (store.backup_recent) is recorded in the lock file
           ("backup"), so later steps in the same window, chunk boundaries and child processes in the session skip it; a
           short window ("short": true) takes none (T-150 Q4).
  queue by themselves (T-151, shog 2026-12-19)  a single-set writer (review ingest, review full's re-store, the prediction
           store, `shared_core_db.py ingest / predict`) runs inside short_job(): when sf6.db is free it takes the process
           lock as before (held to the end of the process); when another job holds it, it joins the wait list as a short
           job, prints a waiting line, waits up to SHORT_WAIT_MINUTES (15; SHOTOKAN_LOCK_WAIT=MIN overrides) and then writes
           inside a short hold (SHOTOKAN_SESSION set to it for the block) that is released at the block's end. Inside a
           session (SHOTOKAN_SESSION already set: a queue run, reanalyze, a coordinator's claim) or under a lock this
           process already holds it never re-queues: it writes as before (or is refused, as before).
  kept alive (T-303, 2026-12-29)  a session lock expires by the clock, also under a job that is still writing. renewing() is
           a block in the lock's own process that pushes the expiry out while the block runs: checked every RENEW_TICK s,
           renewed to RENEW_HOURS (2) ahead once under RENEW_LEFT (1 h) is left, never past cap_hours (12) after the block
           began. Used by `code finish` around each step. A process that dies stops renewing, so its lock runs out as before;
           a hung one loses it after the cap.
  lent by a child (T-303)  a step of `code finish` is a child of the lock's owner. With SHOTOKAN_SESSION_YIELD=<owner's pid>|<session>|
           <lock file> (lender_env; set by codefinish for its lock steps: this process tree is the only writer in the session), chunk()
           in the child may hand the lock to a waiting short job on the owner's behalf. The resume entry carries the owner's
           pid, so the lock comes back to the owner whatever happens to the child, and to nobody when the owner is gone. The
           child stops with Locked when the owner is dead (at its next clean point, which also frees the lock, or at once while
           the lock is lent), and at its next clean point when the session no longer holds the lock. A database of its own
           (another lock file) is none of this. release() by the owner while the lock is lent takes the resume entry away.
The hourly `publish auto` builds from a VACUUM INTO copy and needs no lock for the build (T-150 Q6); it takes the process
lock only for its own writes (notables, metric_defs) and skips them while someone else holds the lock.

  status(db)                      the live lock (dict) or None; a stale one is reported as stale, not removed
  acquire(owner, db, kind, hours) take it (process: for this process; session: until released / expired); wait=True
                                  joins the wait list and blocks until granted (or timeout s)
  hold(owner, db)                 process lock for the rest of the process (released at exit)
  writer(owner, db)               context manager: process lock for a block
  release(db, force=False)        drop this process's lock, or a session lock (force: any lock); hands over to a waiter
  renew(session, hours, db)       push this process's session lock's expiry out (a long run such as cli.py reanalyze)
  renewing(session, db, cap)      context manager: keep this process's session lock from running out while the block runs
  chunk(con, db)                  a clean point in a long job's loop (above)
  short_job(what, db, timeout)    context manager for a single-set writer: queue as a short job when sf6.db is held (T-151)
  window(db) / note_backup(db, p) the lock this process writes under / record the window's backup in it

The lock file's path is the database's real path, case-folded (T-97, the T-72 audit's F21: os.path.normcase(realpath)), so
`d:\\...` and `D:/...`, a subst drive or a symlinked SHOTOKAN_DB all name one lock. A lock file that can't be read (caught
between its creation and its JSON being written) is read again UNREADABLE_TRIES times, UNREADABLE_WAIT s apart, before
the writer is refused; one that stays unreadable is refused as live (`db lock release --force` once nobody is writing).
"""
import atexit, contextlib, datetime, json, os, re, socket, sys, threading, time

SESSION_ENV = 'SHOTOKAN_SESSION'
YIELD_ENV = 'SHOTOKAN_SESSION_YIELD'   # T-303: the session whose lock this process may lend to a short job at a clean point
SESSION_HOURS = 6
SHORT_MINUTES = 10       # T-150 Q2: a short hold's cap
SHORT_WAIT_MINUTES = 15  # T-151: how long a single-set writer waits in the wait list (SHOTOKAN_LOCK_WAIT=MIN overrides)
WAIT_ENV = 'SHOTOKAN_LOCK_WAIT'
CHUNK_SETS = 25          # T-150 Q1: a long job's clean points: every 25 sets ...
CHUNK_SECONDS = 600      # ... or 10 minutes, whichever comes first
RENEW_TICK = 60          # T-303: seconds between renewing()'s looks at the lock
RENEW_LEFT = 3600        # it renews once less than this many seconds are left ...
RENEW_HOURS = 2          # ... to this far ahead ...
RENEW_CAP_HOURS = 12     # ... and never past this long after the block began (a hung job still loses the lock)
POLL = 0.5               # seconds between a waiter's reads of the lock file
MUTEX_WAIT = 30          # seconds a lock-file change waits for the mutex before giving up (it is held for milliseconds)
WAIT_ROLES = ('short', 'resume', 'long')   # hand-over order
UNREADABLE_TRIES = 5     # T-97 (F21): reads of a lock file caught mid-write before it counts as live
UNREADABLE_WAIT = 0.1    # seconds between them
_held = {}   # lock path -> [count, info] for locks this process wrote
_chunks = {}   # lock path -> [calls since the last clean point, monotonic time of it]
_mu = threading.RLock()


class Locked(RuntimeError):
    pass


def path(db=None):
    if db is None:
        from . import default_db
        db = default_db()
    return os.path.normcase(os.path.realpath(db)) + '.lock'   # T-97 (F21): one lock per database, however its path is spelled


def _now():
    return datetime.datetime.now().replace(microsecond=0)


def pid_alive(pid):
    if not pid:
        return False
    if os.name == 'nt':
        import ctypes
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        h = k.OpenProcess(0x1000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return ctypes.get_last_error() == 5   # access denied: it exists
        try:
            code = ctypes.c_ulong()
            return bool(k.GetExitCodeProcess(h, ctypes.byref(code))) and code.value == 259   # STILL_ACTIVE
        finally:
            k.CloseHandle(h)
    try:
        os.kill(int(pid), 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _read(p):
    try:
        return json.load(open(p, encoding='utf-8'))
    except FileNotFoundError:
        return None
    except (ValueError, OSError):
        return {'kind': 'unreadable'}


def _read_settled(p):
    """_read, but a lock file that can't be read yet (another writer between O_CREAT and its JSON) is read again a few
    times before it counts (T-97, F21)."""
    info = _read(p)
    for _ in range(UNREADABLE_TRIES - 1):
        if not info or info.get('kind') != 'unreadable':
            break
        time.sleep(UNREADABLE_WAIT)
        info = _read(p)
    return info


def is_live(info):
    if not info:
        return False
    if info.get('kind') == 'session':
        if info.get('bind_pid') and info.get('host') == socket.gethostname() and not pid_alive(info['bind_pid']):
            return False   # a session tied to a process (queue run) whose process has died
        try:
            return _now() < datetime.datetime.fromisoformat(info['expires'])
        except (KeyError, ValueError):
            return False
    if info.get('kind') == 'process':
        if info.get('host') and info['host'] != socket.gethostname():
            return True   # another machine's process: can't check it, treat as live
        return pid_alive(info.get('pid'))
    return True   # unreadable (still, after _read_settled's retries): treat as live


def _waiter_live(w):
    if w.get('host') and w['host'] != socket.gethostname():
        return True   # another machine's: can't check it
    return pid_alive(w.get('pid'))


def waiters(info):
    """The lock file's wait list, live entries only (a waiter whose process died is dropped at the next hand-over)."""
    return [w for w in (info or {}).get('waiters') or [] if _waiter_live(w)]


def status(db=None):
    """The lock file's content plus 'live' (bool) and 'path', or None when there is no lock file."""
    p = path(db)
    info = _read(p)
    if info is None:
        return None
    return dict(info, live=is_live(info), path=p)


def describe(info):
    if not info:
        return 'sf6.db is not locked'
    who = f"{info.get('owner', '?')} (pid {info.get('pid')}, session {info.get('session') or '-'}, since {info.get('started')}"
    who += f", until {info['expires']})" if info.get('kind') == 'session' else ')'
    state = '' if info.get('live', True) else ' [stale]'
    kind = 'short' if info.get('short') else info.get('kind', '?')
    out = f"sf6.db {kind} lock: {who}{state}"
    if info.get('short') and info.get('expires'):   # T-150 Q2: the 10-minute cap
        try:
            left = (datetime.datetime.fromisoformat(info['expires']) - _now()).total_seconds() / 60
            out += f'; {left:.0f} min left of the {SHORT_MINUTES}-min short cap' if left > 0 else \
                f'; WARNING: over the {SHORT_MINUTES}-min short cap by {-left:.0f} min (expired: the next waiter takes over)'
        except ValueError:
            pass
    if info.get('backup'):
        out += f"; window backup {os.path.basename(info['backup'])}"
    ws = (info.get('waiters') or [])
    if ws:
        out += '\nwaiting: ' + '; '.join(f"{i}. {w.get('label')} ({w.get('role')}, pid {w.get('pid')}, since {w.get('since')})"
                                         + ('' if _waiter_live(w) else ' [gone]') for i, w in enumerate(_ordered(ws), 1))
    return out


def _ordered(ws):
    return sorted(ws, key=lambda w: (WAIT_ROLES.index(w.get('role')) if w.get('role') in WAIT_ROLES else 9, w.get('since') or ''))


def _retry_busy(fn, what):
    """Windows refuses to create, replace or delete a file another process has open (a reader of the lock file) or is
    deleting: retry PermissionError a few times, as _write_replace does, then raise Locked (T-150, checker)."""
    for i in range(10):
        try:
            return fn()
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    raise Locked(f'{what} (busy: another process has it open)')


def _remove(p):
    """Delete the lock file (missing is fine), retrying while another process has it open."""
    def rm():
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
    _retry_busy(rm, f'could not remove {p}')


def _write_new(p, info):
    fd = _retry_busy(lambda: os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY), f'could not create {p}')
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(info, f)


def _write_replace(p, info):
    tmp = p + f'.{os.getpid()}.{threading.get_ident()}.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(info, f)
    for i in range(10):   # Windows refuses to replace a file another process is reading at that moment
        try:
            os.replace(tmp, p); return
        except PermissionError:
            time.sleep(0.05 * (i + 1))
    os.remove(tmp)
    raise Locked(f'could not rewrite {p} (busy)')


_mu_depth = threading.local()


@contextlib.contextmanager
def _mutex(p):
    """The lock file's own mutex (T-150): an OS lock on byte 0 of <lock>.mu (msvcrt.locking on Windows, flock elsewhere).
    Every read-modify-write of an existing lock file runs inside it, for milliseconds. The OS drops it when the process
    dies, so there is nothing stale to reclaim (a .mu file left behind is simply reused); re-entrant within a thread."""
    m = p + '.mu'
    depth = getattr(_mu_depth, 'n', None)
    if depth is None:
        depth = _mu_depth.n = {}
    with _mu:
        if depth.get(m):
            depth[m] += 1
            try:
                yield
            finally:
                depth[m] -= 1
            return
        t0 = time.time()
        while True:
            try:
                f = open(m, 'a+b')
                break
            except PermissionError:   # Windows: the file is being created / deleted by another process this instant
                if time.time() - t0 > MUTEX_WAIT:
                    raise Locked(f'{m} could not be opened for {MUTEX_WAIT} s')
                time.sleep(0.01)
        try:
            while True:
                try:
                    if os.name == 'nt':
                        import msvcrt
                        f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl
                        fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:   # held by another process
                    if time.time() - t0 > MUTEX_WAIT:
                        raise Locked(f'{m} stayed locked for {MUTEX_WAIT} s')
                    time.sleep(0.01)
            depth[m] = 1
            try:
                yield
            finally:
                depth[m] = 0
                if os.name == 'nt':
                    import msvcrt
                    f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    import fcntl
                    fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        finally:
            f.close()


def _grant(w, rest):
    """The lock file for waiter w, now the holder; rest stays waiting."""
    now = _now()
    if w.get('role') == 'resume':   # the long job that yielded gets its own lock back (same pid / started: release works)
        info = dict(w['holder'])
        if info.get('expires'):   # not born stale after a long yield: at least SHORT_MINUTES ahead
            try:
                info['expires'] = max(datetime.datetime.fromisoformat(info['expires']),
                                      now + datetime.timedelta(minutes=SHORT_MINUTES)).isoformat()
            except ValueError:
                info['expires'] = (now + datetime.timedelta(minutes=SHORT_MINUTES)).isoformat()
    elif w.get('role') == 'short':
        info = dict(kind='session', owner=w['label'], pid=w.get('pid'), session=w['label'], host=w.get('host'), started=now.isoformat(),
                    expires=(now + datetime.timedelta(minutes=SHORT_MINUTES)).isoformat(), short=True)
    else:   # long
        info = dict(kind='session', owner=w.get('owner') or w['label'], pid=w.get('pid'), session=w['label'], host=w.get('host'),
                    started=now.isoformat(), expires=(now + datetime.timedelta(hours=w.get('hours') or SESSION_HOURS)).isoformat())
        if w.get('bind_pid'):
            info['bind_pid'] = w.get('pid')
    info['granted'] = now.isoformat()
    if rest:
        info['waiters'] = rest
    else:
        info.pop('waiters', None)
    return info


def _hand_over(p, roles=WAIT_ROLES, extra=()):
    """Inside _mutex: give the lock to the next live waiter whose role is in roles (WAIT_ROLES order, first come first
    served within a role). extra: entries to add to the wait list first (a yielding job's resume entry). Returns the new
    holder's info, or None when nobody eligible waits (with roles = all: the file is removed)."""
    cur = _read(p)
    ws = waiters(cur) + list(extra)
    nxt = None
    for w in _ordered(ws):
        if w.get('role') in roles:
            nxt = _grant(w, [x for x in ws if x is not w])
            break
    ending = nxt is not None or (tuple(roles) == WAIT_ROLES and not extra)
    if ending and cur and cur.get('short'):
        _short_ended(p, cur, nxt)
    if nxt is not None:
        if nxt.get('short'):
            _forget_ended(p, nxt.get('session'))
        _write_replace(p, nxt)
        return nxt
    if ending:
        _remove(p)
    return None


def _ended_file(p):
    return p + '.ended'


def _ended(p):
    """{label: {at, why, started}}: short holds that are over (released, expired, handed on); their writers are refused."""
    try:
        return json.load(open(_ended_file(p), encoding='utf-8'))
    except (FileNotFoundError, ValueError, OSError):
        return {}


def _forget_ended(p, label):
    e = _ended(p)
    if label in e:
        e.pop(label); _write_replace(_ended_file(p), e)


def _short_ended(p, cur, nxt):
    """Inside _mutex: the short hold cur is over. Record it (its writers are refused from now on), and when it ran past its
    cap say so loudly: stderr and <lock>.log (T-150)."""
    label = cur.get('session')
    expired = not is_live(cur)
    e = _ended(p)
    e[label] = dict(at=_now().isoformat(), why='expired' if expired else 'released', started=cur.get('started'))
    e = dict(sorted(e.items(), key=lambda kv: kv[1].get('at') or '')[-50:])
    _write_replace(_ended_file(p), e)
    if expired:
        msg = (f"{_now().isoformat()} WARNING sf6.db lock: short hold {label} (pid {cur.get('pid')}, since {cur.get('started')}) "
               f"ran past its {SHORT_MINUTES}-min cap and was reclaimed; handed to "
               f"{(nxt or {}).get('owner') or 'nobody (lock freed)'}; writers in {label} are refused from now on")
        print(msg, file=sys.stderr)
        try:
            with open(p + '.log', 'a', encoding='utf-8') as f:
                f.write(msg + '\n')
        except OSError:
            pass


def _mine(p, cur):
    """True when cur (the lock file) is a lock this process holds: its process lock, or a session it created (queue run,
    reanalyze: pid or bind_pid is this process)."""
    if not cur or cur.get('host') not in (None, socket.gethostname()):
        return False
    if cur.get('kind') == 'process':
        h = _held.get(p)
        return bool(h) and cur.get('pid') == h[1].get('pid') and cur.get('started') == h[1].get('started')
    if cur.get('kind') == 'session':
        return os.getpid() in (cur.get('pid'), cur.get('bind_pid'))
    return False


def _is_holder(cur, label):
    """cur is the lock granted to this process's wait entry `label`."""
    return bool(cur) and cur.get('kind') == 'session' and cur.get('session') == label and cur.get('pid') == os.getpid()


def acquire(owner, db=None, kind='process', hours=None, session=None, bind_pid=False, short=False, wait=False, timeout=None,
            say=None):
    """Take the lock or raise Locked. Returns the lock info this call works under.
    T-150: short=True makes a session lock capped at SHORT_MINUTES. wait=True (session locks only) joins the wait list when
    the lock is held and blocks until it is handed over (role 'short' with short=True, else 'long'); timeout (s): give up,
    leave the list and raise Locked. say(msg): told once when the wait starts."""
    p = path(db)
    sess = session or os.environ.get(SESSION_ENV) or None
    if wait and kind != 'session':
        raise ValueError('wait=True is for session locks (db lock acquire LABEL --short --wait, a queue run, reanalyze)')
    label = (session or owner) if kind == 'session' else None
    t0, joined, said = time.time(), False, False
    with _mu:
        if kind == 'process' and p in _held:
            _held[p][0] += 1
            return _held[p][1]
    while True:
        with _mutex(p):
            for _ in range(5):
                cur = _read_settled(p)
                if kind == 'process' and sess and cur is None:
                    _refuse_if_ended(p, sess, None)   # an ended short hold's writer takes no fresh lock either
                if cur is None:
                    info = dict(kind=kind, owner=owner, pid=os.getpid(), session=label if kind == 'session' else sess,
                                host=socket.gethostname(), started=_now().isoformat())
                    if kind == 'session':
                        info['expires'] = (_now() + (datetime.timedelta(minutes=SHORT_MINUTES) if short
                                                     else datetime.timedelta(hours=hours or SESSION_HOURS))).isoformat()
                        if short:
                            info['short'] = True
                        elif bind_pid:
                            info['bind_pid'] = os.getpid()   # the lock dies with this process too, not only at expiry
                    try:
                        _write_new(p, info)
                    except FileExistsError:
                        continue   # someone else just took it: read it again
                    if short:
                        _forget_ended(p, label)
                    if kind == 'process':
                        _held[p] = [1, info]
                    return info
                if joined and _is_holder(cur, label):
                    return cur   # handed over to this process's wait entry
                if not is_live(cur):   # stale: a dead pid or an expired session
                    if waiters(cur):
                        _hand_over(p)   # the next waiter gets it (maybe this one: read again)
                    else:
                        if cur.get('short'):
                            _short_ended(p, cur, None)
                        try:
                            os.replace(p, p + '.stale')
                        except OSError:
                            pass
                    continue
                if kind == 'process' and sess:
                    _refuse_if_ended(p, sess, cur)   # after the reclaim above: an ended short hold's writers are refused
                break
            else:
                raise Locked(f'could not take {p} (contended)')
            if cur.get('kind') == 'session' and sess and cur.get('session') == sess and kind == 'process':
                return cur   # this process is part of the session that holds the lock
            if kind == 'session' and cur.get('kind') == 'session' and cur.get('session') == label and not joined:
                raise Locked(f'already held: {describe(dict(cur, live=True))}')
            if not wait:
                hint = (f"if the session is yours, set {SESSION_ENV}={cur.get('session')}" if cur.get('kind') == 'session'
                        else f'{p} could not be read after {UNREADABLE_TRIES} tries; if no writer is running, '
                             f'`py tools\\cli.py db lock release --force`' if cur.get('kind') == 'unreadable'
                        else 'wait for that process to finish (a lock left by a dead process is taken over)')
                raise Locked(f"{describe(dict(cur, live=True))}; one writer at a time (ARCHITECTURE.md): {hint}; a short job "
                             f"(prediction store, one ingest, a re-store) can queue with `py tools\\cli.py db lock acquire LABEL "
                             f"--short --wait`; `py tools\\cli.py db lock status` shows it")
            mine = [w for w in cur.get('waiters') or [] if w.get('label') == label and w.get('pid') == os.getpid()]
            if not mine:
                w = dict(label=label, owner=owner, role='short' if short else 'long', pid=os.getpid(), host=socket.gethostname(),
                         since=datetime.datetime.now().isoformat(timespec='milliseconds'))
                if not short:
                    w['hours'] = hours or SESSION_HOURS
                    if bind_pid:
                        w['bind_pid'] = True
                _write_replace(p, dict(cur, waiters=(cur.get('waiters') or []) + [w]))
                joined = True
        if not said and say:
            say(f'waiting for the sf6.db lock: {describe(dict(cur, live=True))}'); said = True
        if timeout is not None and time.time() - t0 > timeout:
            _leave(p, label)
            raise Locked(f'gave up after {timeout / 60:.0f} min waiting: {describe(status(db))}')
        time.sleep(POLL)


def _refuse_if_ended(p, sess, cur):
    """T-150: a writer in short hold `sess` that is over (expired, released or handed on) is refused, so an expired short
    job can't write on after the next holder got sf6.db (nor take a fresh process lock once the file is gone)."""
    if cur and cur.get('kind') == 'session' and cur.get('session') == sess and is_live(cur):
        return
    if cur and cur.get('kind') == 'session' and cur.get('session') == sess and cur.get('short'):
        why = 'expired'   # still in the file but past its cap (the next writer or waiter reclaims it)
    elif sess in _ended(p):
        why = _ended(p)[sess].get('why')
    else:
        return
    raise Locked(f'short hold {sess} is over ({why}; short holds are capped at {SHORT_MINUTES} min, T-150): its writers are '
                 f'refused; queue again with `py tools\\cli.py db lock acquire LABEL --short --wait`')


def assert_held(db=None):
    """For a short job's commit points (T-150): raise Locked when this process works under a short hold (SHOTOKAN_SESSION)
    that is over. No-op otherwise (a process lock, a long session, no session)."""
    sess = os.environ.get(SESSION_ENV)
    if not sess:
        return
    p = path(db)
    _refuse_if_ended(p, sess, _read(p))


def _leave(p, label):
    """Take this process's wait entry `label` off the list (a waiter that gives up)."""
    with _mutex(p):
        cur = _read(p)
        if _is_holder(cur, label):   # granted just now: hand it straight on
            _hand_over(p); return
        if cur and cur.get('waiters'):
            ws = [w for w in cur['waiters'] if not (w.get('label') == label and w.get('pid') == os.getpid())]
            info = dict(cur, waiters=ws)
            if not ws: info.pop('waiters')
            _write_replace(p, info)


def release(db=None, force=False, session=None):
    """Drop this process's lock (when its count reaches 0), or the session lock named `session` (or any lock with force).
    A waiter, if any, is handed the lock (T-150); else the file goes. Returns what was released (info) or None."""
    p = path(db)
    with _mu:
        if p in _held and not force and session is None:
            _held[p][0] -= 1
            if _held[p][0] > 0:
                return None
            info = _held.pop(p)[1]
            with _mutex(p):
                cur = _read(p)
                if cur and cur.get('pid') == info['pid'] and cur.get('started') == info['started']:
                    _hand_over(p)
            return info
        with _mutex(p):
            cur = _read(p)
            if cur is None:
                return None
            if session and not force and _lent(cur, session):   # T-303: a short job has it now; it must not come back
                ws = [w for w in cur['waiters'] if not _resume_of(w, session)]
                info = {k: v for k, v in cur.items() if k != 'waiters'}
                _write_replace(p, dict(info, waiters=ws) if ws else info)
                return next(w['holder'] for w in cur['waiters'] if _resume_of(w, session))
            if force or (cur.get('kind') == 'session' and session and cur.get('session') == session):
                if cur.get('kind') == 'unreadable':
                    _remove(p)
                else:
                    _hand_over(p)
                _held.pop(p, None)
                return cur
        raise Locked(f'not released: {describe(dict(cur, live=is_live(cur)))} (pass the session label, or --force)')


def renew(session, hours, db=None):
    """Push a session lock's expiry to now + hours (2026-12-16, for `cli.py reanalyze`, which runs for hours under one
    session). Only the session's own lock, written by this process; raises Locked otherwise, and for a short hold (T-150:
    capped at SHORT_MINUTES). Returns the new info."""
    p = path(db)
    with _mutex(p):
        cur = _read(p)
        if not cur or cur.get('kind') != 'session' or cur.get('session') != session or os.getpid() not in (cur.get('pid'), cur.get('bind_pid')):
            raise Locked(f'not renewed: {describe(dict(cur, live=is_live(cur)) if cur else None)}')
        if cur.get('short'):
            raise Locked(f'not renewed: a short hold is capped at {SHORT_MINUTES} min (T-150); release it and queue again')
        cur['expires'] = (_now() + datetime.timedelta(hours=hours)).isoformat()
        _write_replace(p, cur)
        return cur


def _resume_of(w, session):
    return w.get('role') == 'resume' and (w.get('holder') or {}).get('session') == session


def _lent(cur, session):
    """The session's lock is with a short job now and comes back to it (its resume entry waits)."""
    return bool(cur) and cur.get('session') != session and any(_resume_of(w, session) for w in cur.get('waiters') or [])


def _renew_if_due(session, db, until):
    """One look of renewing(): 'held' (time enough), 'renewed', 'lent' (with a short job), 'capped' (due, but `until` is
    reached) or 'lost' (no longer this process's lock)."""
    p = path(db)
    with _mutex(p):
        cur = _read_settled(p)
        if _lent(cur, session):
            return 'lent'
        if (not cur or cur.get('kind') != 'session' or cur.get('session') != session or cur.get('short')
                or not _mine(p, cur)):
            return 'lost'
        now, ends = _now(), datetime.datetime.fromisoformat(cur['expires'])
        if (ends - now).total_seconds() > RENEW_LEFT:
            return 'held'
        new = min(now + datetime.timedelta(hours=RENEW_HOURS), until)
        if new <= ends:
            return 'capped'
        _write_replace(p, dict(cur, expires=new.isoformat()))
        return 'renewed'


@contextlib.contextmanager
def renewing(session, db=None, cap_hours=RENEW_CAP_HOURS, say=None):
    """Keep this process's session lock from running out while the block runs (T-303, `code finish`; module doc). A thread
    does it, because the block may wait silently for a child for hours. It ends with the block or the process; past the cap
    or when the lock is gone it says so once and stops."""
    until = _now() + datetime.timedelta(hours=cap_hours)
    stop = threading.Event()
    say = say or (lambda m: print(m, file=sys.stderr, flush=True))

    def run():
        while not stop.wait(RENEW_TICK):
            try:
                st = _renew_if_due(session, db, until)
            except (Locked, OSError, ValueError, KeyError):   # the file is busy: look again next time
                continue
            if st == 'capped':
                say(f'WARNING sf6.db lock {session}: held {cap_hours:g} h by one step, not renewed any more; it runs out '
                    f"{(status(db) or {}).get('expires')}")
                return
            if st == 'lost':
                say(f'WARNING sf6.db lock {session} is no longer held by this run ({describe(status(db))})')
                return
    t = threading.Thread(target=run, name=f'renew {session}', daemon=True)
    t.start()
    try:
        yield
    finally:
        stop.set(); t.join(timeout=5)


def window(db=None, take=True):
    """The lock this process writes under (T-150 Q4: one lock hold = one backup window): its own process lock, a session it
    created, or the session named by SHOTOKAN_SESSION. take=True: with none, take the process lock (a writer is about to
    write). Returns the lock info, or None (take=False and none held)."""
    p = path(db)
    cur = _read(p)
    if cur and is_live(cur):
        if _mine(p, cur):
            return cur
        if cur.get('kind') == 'session' and os.environ.get(SESSION_ENV) and cur.get('session') == os.environ.get(SESSION_ENV):
            return cur
    if not take:
        return None
    from . import _owner
    return hold(_owner(), db)


def note_backup(db, backup):
    """Record the window's full backup in the lock file (T-150 Q4), so the window's later steps, its child processes and its
    chunk boundaries skip theirs. No-op when this process writes under no lock."""
    p = path(db)
    with _mutex(p):
        cur = _read(p)
        if not cur or not is_live(cur):
            return False
        ok = _mine(p, cur) or (cur.get('kind') == 'session' and cur.get('session') == os.environ.get(SESSION_ENV))
        if not ok:
            return False
        cur['backup'] = backup
        _write_replace(p, cur)
        if p in _held and cur.get('kind') == 'process':
            _held[p][1]['backup'] = backup
        return True


def lender_env(session, db=None):
    """The environment of a child that may lend this process's session lock on db (T-303): this pid, so a child left over
    from a crashed run never takes the next run's lock (same label) for its own, the session and the lock file."""
    return {YIELD_ENV: f'{os.getpid()}|{session}|{path(db)}'}


def _lender(p):
    """(session, owner pid) whose lock p this process may lend, from SHOTOKAN_SESSION_YIELD; None outside that session and
    for any other lock file."""
    pid, _, rest = (os.environ.get(YIELD_ENV) or '').partition('|')
    label, _, lockfile = rest.partition('|')
    return (label, int(pid)) if pid.isdigit() and label and label == os.environ.get(SESSION_ENV) and lockfile == p else None


def _is_lenders(cur, lend):
    """The lock file holds the session lock of _lender()'s owner."""
    return (bool(cur) and cur.get('kind') == 'session' and not cur.get('short') and cur.get('host') == socket.gethostname()
            and (cur.get('session'), cur.get('pid')) == lend)


def _gone(label, why):
    return Locked(f'the sf6.db lock {label} is gone ({why}); this step stops at a clean point, nothing half-written')


def yield_to_short(db=None, say=None):
    """At a long job's clean point (T-150 Q1): when a short job waits, hand it the lock and block until it comes back (this
    job's resume entry outranks waiting long jobs). Returns True when it yielded. The lock's owner yields (its process
    lock, or a session it created), and a step of `code finish` for its live owner (T-303, _lender; Locked when the lock
    doesn't come back because the owner died or it was released); a writer inside someone else's session never does."""
    p = path(db)
    with _mutex(p):
        cur = _read_settled(p)
        lend = None if _mine(p, cur) else _lender(p)
        if not (_is_lenders(cur, lend) and pid_alive(lend[1]) if lend else _mine(p, cur)):
            return False
        if not any(w.get('role') == 'short' for w in waiters(cur)):
            return False
        holder = {k: v for k, v in cur.items() if k not in ('waiters', 'granted')}
        resume = dict(label=holder.get('session') or holder.get('owner'), role='resume', pid=lend[1] if lend else os.getpid(),
                      host=socket.gethostname(), since=datetime.datetime.now().isoformat(timespec='milliseconds'), holder=holder)
        nxt = _hand_over(p, roles=('short',), extra=[resume])
    if say:
        say(f"lock: handed to {nxt.get('owner')} (short job) at a chunk boundary; waiting to resume")
    while True:
        time.sleep(POLL)
        with _mutex(p):
            cur = _read_settled(p)
            if lend and not pid_alive(lend[1]):   # T-303: nobody would release it after this step
                if _is_lenders(cur, lend):   # it had just come back: pass it on, or it would stay until it expires
                    _hand_over(p)
                raise _gone(lend[0], f'its owner, pid {lend[1]}, ended')
            if cur and all(cur.get(k) == holder.get(k) for k in ('kind', 'pid', 'started', 'session', 'owner', 'short')):
                if say: say('lock: resumed')
                return True
            if lend and not _lent(cur, lend[0]):   # no file at all, too: never taken back
                raise _gone(lend[0], 'released while a short job had it')
            if cur is None:   # removed by hand (release --force) with the wait list: take it back
                try:
                    _write_new(p, holder)
                    return True
                except FileExistsError:
                    continue
            if not is_live(cur):
                _hand_over(p)   # the short hold ran out (or its process died): the next short waiter, else this job


def chunk(con=None, db=None, sets=1, say=None):
    """A clean point in a long job's loop (T-150 Q1): count `sets`; every CHUNK_SETS or CHUNK_SECONDS commit con and let a
    waiting short job in (yield_to_short). Cheap otherwise (no file read). Returns True when it yielded. In a step of
    `code finish` (T-303) it raises Locked when the run's lock is gone or the run itself ended."""
    if db is None:
        db = con.execute('PRAGMA database_list').fetchone()[2] if con is not None else None
        if not db:
            return False   # :memory:
    p = path(db)
    st = _chunks.setdefault(p, [0, time.monotonic()])
    st[0] += sets
    if st[0] < CHUNK_SETS and time.monotonic() - st[1] < CHUNK_SECONDS:
        return False
    _chunks[p] = [0, time.monotonic()]
    assert_held(db)   # a job inside a short hold that ran out stops here, before it commits
    lend = _lender(p)
    if lend:   # T-303: a step of `code finish`; the same for its session lock
        with _mutex(p):
            cur = _read_settled(p)
        if not _is_lenders(cur, lend):
            raise _gone(lend[0], describe(dict(cur, live=is_live(cur))) if cur else 'no lock file')
        if not pid_alive(lend[1]):   # nobody renews or releases it any more: keep what is done, free it and stop
            if con is not None:
                con.commit()
            with _mutex(p):
                if _is_lenders(_read_settled(p), lend):
                    _hand_over(p)
            raise _gone(lend[0], f'its owner, pid {lend[1]}, ended')
        say = say or (lambda m: print(m, flush=True))
    if con is not None:
        con.commit()
    return yield_to_short(db, say=say)


def _wait_minutes(timeout):
    if timeout is not None:
        return timeout / 60
    try:
        return float(os.environ.get(WAIT_ENV) or SHORT_WAIT_MINUTES)
    except ValueError:
        return SHORT_WAIT_MINUTES


@contextlib.contextmanager
def short_job(what, db=None, timeout=None, say=None):
    """A single-set writer's block (T-151, shog 2026-12-19: review ingest, review full's re-store, the prediction store,
    `shared_core_db.py ingest / predict`). Yields the short hold's label, or None when the block writes as before:
      - inside a session (SHOTOKAN_SESSION set) or under a lock this process holds: nothing changes, never re-queued (the
        writer works under that lock, or is refused as before);
      - sf6.db free: the process lock is taken here (held to the end of the process, as store.connect always did);
      - held by another job: joins the wait list as a short job (a waiting line via say, default stderr), waits up to
        timeout s (default SHORT_WAIT_MINUTES, SHOTOKAN_LOCK_WAIT=MIN overrides; then Locked, off the list), and runs the
        block in the short hold it is handed (a batch hands it over at its next chunk boundary), with SHOTOKAN_SESSION set
        to it so store.connect / ensure write under it; released (handed back) when the block ends, whatever happens."""
    p = path(db)
    if os.environ.get(SESSION_ENV) or p in _held or _mine(p, _read_settled(p)):
        yield None
        return
    from . import _owner
    try:
        acquire(_owner(), db)   # free (or stale): the process lock, as before T-151
        queued = False
    except Locked:
        cur = _read_settled(p)
        if not cur or cur.get('kind') not in ('process', 'session') or not is_live(cur):
            raise   # unreadable or contended, not "someone holds it": refused as before
        queued = True
    if not queued:
        yield None
        return
    mins = _wait_minutes(timeout)
    say = say or (lambda m: print(m, file=sys.stderr, flush=True))
    label = f"{re.sub(r'[^A-Za-z0-9_.-]+', '-', what).strip('-') or 'short-job'}-{os.getpid()}"
    say(f'{what}: sf6.db is held by another job; queued as short job {label} (waits up to {mins:g} min, then writes in a '
        f'{SHORT_MINUTES}-min short hold; `py tools\\cli.py db lock status` shows the wait list)')
    acquire(label, db, kind='session', session=label, short=True, wait=True, timeout=mins * 60, say=say)
    say(f'{what}: short hold {label} granted; writing')
    os.environ[SESSION_ENV] = label
    try:
        yield label
    finally:
        if os.environ.get(SESSION_ENV) == label:
            os.environ.pop(SESSION_ENV)
        try:
            release(db, session=label)   # hands the lock back (the batch's resume entry) or frees it
        except Locked:
            pass   # already over (expired and handed on): nothing of ours to release


def _release_all():
    for p in list(_held):
        _held[p][0] = 1
        try:
            release(p[:-len('.lock')])
        except Exception:
            pass


atexit.register(_release_all)


def hold(owner, db=None):
    """Process lock until this process exits (re-entrant)."""
    return acquire(owner, db)


@contextlib.contextmanager
def writer(owner, db=None):
    info = acquire(owner, db)
    try:
        yield info
    finally:
        if info.get('kind') == 'process' and info.get('pid') == os.getpid():
            release(db)
