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
The hourly `publish auto` defers while a live lock is held (publishing.busy) and takes the process lock itself before it
writes sf6.db (notables, metric_defs).

  status(db)                      the live lock (dict) or None; a stale one is reported as stale, not removed
  acquire(owner, db, kind, hours) take it (process: for this process; session: until released / expired)
  hold(owner, db)                 process lock for the rest of the process (released at exit)
  writer(owner, db)               context manager: process lock for a block
  release(db, force=False)        drop this process's lock, or a session lock (force: any lock)
  renew(session, hours, db)       push this process's session lock's expiry out (a long run such as cli.py reanalyze)

The lock file's path is the database's real path, case-folded (T-97, the T-72 audit's F21: os.path.normcase(realpath)), so
`d:\\...` and `D:/...`, a subst drive or a symlinked SHOTOKAN_DB all name one lock. A lock file that can't be read (caught
between its creation and its JSON being written) is read again UNREADABLE_TRIES times, UNREADABLE_WAIT s apart, before
the writer is refused; one that stays unreadable is refused as live (`db lock release --force` once nobody is writing).
"""
import atexit, contextlib, datetime, json, os, socket, threading, time

SESSION_ENV = 'SHOTOKAN_SESSION'
SESSION_HOURS = 6
UNREADABLE_TRIES = 5     # T-97 (F21): reads of a lock file caught mid-write before it counts as live
UNREADABLE_WAIT = 0.1    # seconds between them
_held = {}   # lock path -> [count, info] for locks this process wrote
_mu = threading.Lock()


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
    return f"sf6.db {info.get('kind', '?')} lock: {who}{state}"


def _write_new(p, info):
    fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(info, f)


def acquire(owner, db=None, kind='process', hours=None, session=None, bind_pid=False):
    """Take the lock or raise Locked. Returns the lock info this call works under."""
    p = path(db)
    sess = session or os.environ.get(SESSION_ENV) or None
    with _mu:
        if kind == 'process' and p in _held:
            _held[p][0] += 1
            return _held[p][1]
        for _ in range(5):
            cur = _read_settled(p)
            if cur is not None:
                if not is_live(cur):   # stale: a dead pid or an expired session; move it aside and retry
                    try:
                        os.replace(p, p + '.stale')
                    except OSError:
                        pass
                    continue
                if cur.get('kind') == 'session' and sess and cur.get('session') == sess and kind == 'process':
                    return cur   # this process is part of the session that holds the lock
                if kind == 'session' and cur.get('kind') == 'session' and cur.get('session') == (session or owner):
                    raise Locked(f'already held: {describe(dict(cur, live=True))}')
                hint = (f"if the session is yours, set {SESSION_ENV}={cur.get('session')}" if cur.get('kind') == 'session'
                        else f'{p} could not be read after {UNREADABLE_TRIES} tries; if no writer is running, '
                             f'`py tools\\cli.py db lock release --force`' if cur.get('kind') == 'unreadable'
                        else 'wait for that process to finish (a lock left by a dead process is taken over)')
                raise Locked(f"{describe(dict(cur, live=True))}; one writer at a time (ARCHITECTURE.md): {hint}; "
                             f"`py tools\\cli.py db lock status` shows it")
            info = dict(kind=kind, owner=owner, pid=os.getpid(), session=(session or owner) if kind == 'session' else sess,
                        host=socket.gethostname(), started=_now().isoformat())
            if kind == 'session':
                info['expires'] = (_now() + datetime.timedelta(hours=hours or SESSION_HOURS)).isoformat()
                if bind_pid:
                    info['bind_pid'] = os.getpid()   # the lock dies with this process too, not only at expiry
            try:
                _write_new(p, info)
            except FileExistsError:
                continue   # someone else just took it: read it again
            if kind == 'process':
                _held[p] = [1, info]
            return info
        raise Locked(f'could not take {p} (contended)')


def release(db=None, force=False, session=None):
    """Drop this process's lock (when its count reaches 0), or the session lock named `session` (or any lock with force).
    Returns what was released (info) or None."""
    p = path(db)
    with _mu:
        if p in _held and not force and session is None:
            _held[p][0] -= 1
            if _held[p][0] > 0:
                return None
            info = _held.pop(p)[1]
            cur = _read(p)
            if cur and cur.get('pid') == info['pid'] and cur.get('started') == info['started']:
                os.remove(p)
            return info
        cur = _read(p)
        if cur is None:
            return None
        if force or (cur.get('kind') == 'session' and session and cur.get('session') == session):
            os.remove(p); _held.pop(p, None)
            return cur
        raise Locked(f'not released: {describe(dict(cur, live=is_live(cur)))} (pass the session label, or --force)')


def renew(session, hours, db=None):
    """Push a session lock's expiry to now + hours (2026-12-16, for `cli.py reanalyze`, which runs for hours under one
    session). Only the session's own lock, written by this process; raises Locked otherwise. Returns the new info."""
    p = path(db)
    with _mu:
        cur = _read(p)
        if not cur or cur.get('kind') != 'session' or cur.get('session') != session or cur.get('pid') != os.getpid():
            raise Locked(f'not renewed: {describe(dict(cur, live=is_live(cur)) if cur else None)}')
        cur['expires'] = (_now() + datetime.timedelta(hours=hours)).isoformat()
        tmp = p + f'.renew-{os.getpid()}'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(cur, f)
        os.replace(tmp, p)
        return cur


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
