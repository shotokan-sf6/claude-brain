r"""beh_cache.json, the behaviour-count cache (T-86, shog 2026-12-17; the T-72 audit's F19).

behavior.counts() per replay: {replay_id: {player: counts, ..., '_v': behavior.VERSION}}. The spectra read it (spectra.BEH),
and so does the uncancelled-2MK step; spectra_backfill fills it (ensure_behavior per set, refresh_behavior for every stale
game). It is a runtime cache, so it lives in history\ (paths.BEH_CACHE, env SHOTOKAN_BEH_CACHE), never in tools\ (code that
lands by approval; tools\ keeps only the reference tables that ship with the repo). Every read and write goes through here.

  path()                       where the cache is (paths.BEH_CACHE)
  load(p=None)                 the cache as a dict ({} when there is none). Never sees a half-written file: every write is
                               atomic. It reads under the cache lock too (about 0.1 s), because Windows refuses to replace
                               a file another process has open; a writer stuck past WAIT_S is read past (the file is whole).
                               A file that still can't be read (left by a crash of the pre-T-86 in-place writer)
                               is retried, then reported on stderr and read as empty (the steps recount what they need)
                               instead of failing the import of spectra.
  update(entries, p=None, base=None)
                               add or replace entries: under the cache's own file lock (<cache>.lock), re-read the file,
                               merge, write a temp file next to it and os.replace() it over the cache. Returns the merged
                               dict. Writers that overlap (an ingest, a queue run's children, a refresh from a read-only
                               script) never drop each other's entries. `base` is used when the file on disk can't be read
                               (the unreadable file is kept as <cache>.unreadable-<stamp>).
  migrate(p=None, old=None)    once: the pre-T-86 tools\beh_cache.json into history\ (merged when both exist: an entry is
                               taken when the new file lacks it or has an older '_v'), the old file kept as
                               history\beh_cache.from-tools-<stamp>.json. load() and update() call it; a no-op once moved.

The lock is a dedicated file lock, not the sf6.db writer lock (store\lock.py): the sf6.db lock is shared by every process of
a session (queue run children, `reanalyze` under SHOTOKAN_SESSION), so it would not keep them apart, and the cache is also
written by callers that never write sf6.db. The cache lock is held only for the read-merge-write (about a second for the
6 MB file) and nothing is waited for while it is held, so a process holding the sf6.db lock can wait for it without a
deadlock. Worker processes (refresh_behavior's pool, reanalyze's analyzer workers) never write the cache; the parent does.
A lock left by a dead process (or older than STALE_S) is taken over.
"""
import contextlib, datetime, json, os, shutil, socket, sys, threading, time

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths
from shotokan.store.lock import Locked, pid_alive

WAIT_S = 120        # how long a writer waits for the cache lock before giving up (Locked)
STALE_S = 600       # a lock this old is abandoned (a write takes about a second)
REPLACE_TRIES = 50  # os.replace retries (Windows refuses while a reader has the file open for its ~0.1 s json.load)
_mu = threading.Lock()


class CacheUnreadable(ValueError):
    pass


def path():
    return paths.BEH_CACHE


def _stamp():
    return datetime.datetime.now().strftime('%Y%m%d-%H%M%S')


def _owner():
    a = [os.path.basename(sys.argv[0])] + sys.argv[1:3] if sys.argv and sys.argv[0] else ['python']
    return ' '.join(a)[:120]


def _read(p, tries=3):
    """The JSON at p; {} when missing. After `tries` failed attempts: CacheUnreadable when the content is not JSON (a torn
    file), else the OSError (the file can't be opened right now; nothing is wrong with its content)."""
    err = None
    for i in range(tries):
        try:
            with open(p, encoding='utf-8') as f:
                return json.load(f)
        except FileNotFoundError:
            return {}
        except (ValueError, OSError) as e:   # half-written by an old in-place writer, or mid-replace on Windows
            err = e
            time.sleep(0.2 * (i + 1))
    if isinstance(err, ValueError):
        raise CacheUnreadable(f'{p} can not be read ({type(err).__name__}: {err})')
    raise err


def _write(p, data):
    """Atomic: a temp file next to p, flushed to disk, then os.replace (retried while a reader has p open)."""
    os.makedirs(os.path.dirname(p) or '.', exist_ok=True)
    tmp = f'{p}.tmp-{os.getpid()}'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
        f.flush(); os.fsync(f.fileno())
    for i in range(REPLACE_TRIES):
        try:
            os.replace(tmp, p)
            return
        except PermissionError:
            if i == REPLACE_TRIES - 1:
                try: os.remove(tmp)
                except OSError: pass
                raise
            time.sleep(0.2)


def _lock_info(lp):
    try:
        with open(lp, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return None
    except (ValueError, OSError):
        return {}   # being written right now


def _stale(lp):
    info = _lock_info(lp)
    if info is None:
        return False   # gone already: just retry
    try:
        age = time.time() - os.path.getmtime(lp)
    except OSError:
        return False
    if not info:
        return age > 5   # unreadable: a writer mid-write, unless it has been like that for a while
    if age > STALE_S:
        return True
    return info.get('host') == socket.gethostname() and not pid_alive(info.get('pid'))


@contextlib.contextmanager
def locked(p=None, owner=None, wait=WAIT_S):
    """The cache's file lock (<cache>.lock, O_CREAT | O_EXCL) for a block; raises Locked after `wait` seconds."""
    p = p or path()
    lp = p + '.lock'
    os.makedirs(os.path.dirname(lp) or '.', exist_ok=True)
    info = dict(owner=owner or _owner(), pid=os.getpid(), host=socket.gethostname(),
                started=datetime.datetime.now().isoformat(timespec='milliseconds'))
    deadline, next_check = time.time() + wait, 0.0
    with _mu:
        while True:
            try:
                fd = os.open(lp, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except (FileExistsError, PermissionError):   # PermissionError: Windows, the file is being deleted right now
                now = time.time()
                if now >= next_check:   # read the holder's file about once a second, not on every poll
                    next_check = now + 1.0
                    if _stale(lp):
                        try: os.replace(lp, lp + '.stale')
                        except OSError: pass
                        continue
                if now > deadline:
                    cur = _lock_info(lp) or {}
                    raise Locked(f"beh_cache lock {lp} still held after {wait} s, by {cur.get('owner', '?')} "
                                 f"(pid {cur.get('pid')}, since {cur.get('started')})")
                time.sleep(0.05)
                continue
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(info, f)
            break
        try:
            yield info
        finally:   # remove it only while it is still ours; Windows refuses while a waiter is reading it, so retry
            for _ in range(100):
                cur = _lock_info(lp)
                if not cur or cur.get('pid') != info['pid'] or cur.get('started') != info['started']:
                    break
                try:
                    os.remove(lp); break
                except FileNotFoundError:
                    break
                except OSError:
                    time.sleep(0.02)


def migrate(p=None, old=None):
    """Move the pre-T-86 cache out of tools\\ (see the module doc). Returns the kept copy's path, or None."""
    p = p or path()
    old = old or paths.BEH_CACHE_OLD
    if not os.path.exists(old) or os.path.normcase(os.path.abspath(old)) == os.path.normcase(os.path.abspath(p)):
        return None
    with locked(p, 'beh_cache migrate'):
        if not os.path.exists(old):
            return None   # another process moved it while this one waited
        legacy = _read(old)
        try:
            cur = _read(p)
        except CacheUnreadable:
            bad = f'{p}.unreadable-{_stamp()}'
            os.replace(p, bad); cur = {}
            print(f'beh_cache: {p} could not be read; kept as {bad}', file=sys.stderr)
        n = 0
        for rid, e in legacy.items():
            mine = cur.get(rid)
            if mine is None or ((e or {}).get('_v') or 0) > ((mine or {}).get('_v') or 0):
                cur[rid] = e; n += 1
        _write(p, cur)
        keep = os.path.join(os.path.dirname(p), f'beh_cache.from-tools-{_stamp()}.json')
        try:
            shutil.move(old, keep)
        except OSError as e:   # an old process still has it open: merged anyway; the next run moves it
            print(f'beh_cache: merged {old} into {p} ({n} entries) but could not move it yet ({e})', file=sys.stderr)
            return None
    print(f'beh_cache: moved {old} -> {p} ({n} of {len(legacy)} entries taken; the old file kept as {keep})', file=sys.stderr)
    return keep


def load(p=None):
    """The cache as a dict (see the module doc)."""
    p = src = p or path()
    try:
        migrate(p)
    except (Locked, OSError, ValueError) as e:
        print(f'beh_cache: not moved out of tools yet ({e})', file=sys.stderr)
        if not os.path.exists(p) and os.path.exists(paths.BEH_CACHE_OLD):
            src = paths.BEH_CACHE_OLD   # read the old one for now; a later run moves it
    try:
        try:
            with locked(p, 'beh_cache read'):   # Windows can't replace a file another process has open: read between writes
                return _read(src, tries=5)
        except (Locked, OSError) as e:   # a writer stuck past WAIT_S, or history\ not writable: read anyway (the file is whole)
            print(f'beh_cache: {e}; reading without the lock', file=sys.stderr)
            return _read(src, tries=5)
    except (CacheUnreadable, OSError) as e:
        print(f'beh_cache: {e}; read as empty (the spectra steps recount what they need)', file=sys.stderr)
        return {}


def update(entries, p=None, base=None):
    """Merge entries into the cache on disk under its lock, atomically; returns the merged dict."""
    p = p or path()
    migrate(p)
    with locked(p):
        try:
            cur = _read(p)
        except CacheUnreadable as e:
            bad = f'{p}.unreadable-{_stamp()}'
            try: os.replace(p, bad)
            except OSError: pass
            print(f'beh_cache: {e}; kept as {bad}, rebuilt from this process\'s copy', file=sys.stderr)
            cur = dict(base or {})
        cur.update(entries)
        _write(p, cur)
    return cur
