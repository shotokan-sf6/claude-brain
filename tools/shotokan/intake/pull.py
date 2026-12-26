r"""Captures from another PC's shared folder, by themselves (T-244, 2026-12-26): `py tools\cli.py inbox pull`.

Task Scheduler runs it every 10 minutes (tools\batch\pc2_import.ps1). One round:

  1. nothing at all when the stop switch is on, another pull runs, tools\ isn't the approved code, or the disk is nearly full;
  2. is the other PC there? port 445, 2 seconds. Off or asleep is normal: one log line when that changes, exit 0;
  3. new = a capture on the share with its sidecar, and no file in replays\ and no game in sf6.db for its ID;
  4. finished = the sidecar is SETTLED seconds old and names the capture's hash and size (the recorder writes it last);
  5. copied to replays\_inbox\pull\<ID>.part, unpacked, compared with the sidecar, gzipped, checked again, and only then named
     <ID>.json.gz. A bad copy is deleted here and tried again, after BAD_TRIES it is listed until the file over there changes;
  6. filed as one short job (waits for sf6.db like the others, no full backup): sidecar, capture, `captures` row, capture queue,
     patch check. Not granted: the checked files stay in the holding folder for the next round;
  7. Quick reviews of the approved lists that are complete (review_lists.check; nothing without a stored approval).

It only ever reads over there: nothing is written, renamed or deleted, and files are opened so that the other PC can still
rename or delete them. An existing capture here is never replaced. When both PCs have a different capture of a replay, it is
listed (--differs); one that was recorded later over there is also copied once to replays\_inbox\pull-again\, ready for
`captures replace`, which stays a decision by hand. Every read from the share has a time limit (STUCK seconds without an answer:
the share counts as gone), so a sleeping PC can't hang a round.

Blind rule: the import reads names, sizes, hashes and sidecars, never a capture's info or frames.
No password here: Windows uses the sign-in saved for the user. When Windows says it is wrong, no try for SIGNIN_HOURS (an
account can lock).

shotokan.json: "capture_shares": ["\\\\<pc>\\<share>"]. Beside sf6.db: pc2-import.log (a line when something happened),
pc2-import.json (state), pc2-import.off / pc2-import.reviews-off (the switches).
"""
import argparse, datetime as T, json, os, queue, re, shutil, socket, sqlite3, sys, threading, time

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402
from . import captures as K, review_lists as RL  # noqa: E402

SETTLED = 120              # seconds a sidecar has to be old (or seen unchanged) before its capture counts as finished
BAD_TRIES = 3
STUCK = 60                 # seconds without an answer from the share before it counts as gone
SIGNIN_HOURS = 6
MIN_FREE = 20 * 10 ** 9
THREADS = 8                # for the small sidecar files only
CHUNK = 1 << 20
SIGNIN = {5, 86, 1219, 1312, 1326, 1327, 1328, 1330, 1331, 1907, 1909}   # Windows: the sign-in, not the network
NAME = re.compile(r'([A-Z0-9]{9})\.(json|json\.gz|meta\.json|mp4)$')
now, iso = RL.now, RL.iso


class ShareLost(Exception):
    """the other PC stopped answering"""


class SignIn(Exception):
    """Windows refused the saved sign-in"""


class Gone(Exception):
    """one file can't be read right now (renamed, deleted, still being written): next round"""


# ---- files beside sf6.db: switches, state, log ------------------------------------------------------------------------

def _beside(name):
    return os.path.join(os.path.dirname(os.path.abspath(paths.DB)), name)


def switched_off():
    return os.path.exists(_beside('pc2-import.off'))


def reviews_off():
    return os.path.exists(_beside('pc2-import.reviews-off'))


def _switch(name, on):
    p = _beside(name)
    if on:
        open(p, 'w', encoding='utf-8').write(iso(now()) + '\n')
    elif os.path.exists(p):
        os.remove(p)


def load_state():
    try:
        st = json.load(open(_beside('pc2-import.json'), encoding='utf-8'))
    except (OSError, ValueError):
        st = {}
    for k in ('seen', 'differ', 'bad', 'fresh', 'told'):
        st.setdefault(k, {})
    return st


def _log(msg):
    p = _beside('pc2-import.log')
    with open(p, 'a', encoding='utf-8') as f:
        f.write(f"{now():%Y-%m-%d %H:%M:%S}  {msg}\n")
    if os.path.getsize(p) > 2_000_000:
        lines = open(p, encoding='utf-8').read().splitlines()[-5000:]
        open(p, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')


class Teller:
    """Says everything on the console; the log gets a line only when it is news (the same thing about the same key once)."""
    def __init__(self, st, dry=False):
        self.st, self.dry = st, dry

    def __call__(self, key, msg):
        if msg:
            print(msg, flush=True)
        if self.dry or self.st['told'].get(key) == msg:
            return
        if msg:
            self.st['told'][key] = msg; _log(msg)
        else:
            self.st['told'].pop(key, None)

    def over(self, key, msg):
        """what key was about is over: say so once"""
        if self.st['told'].pop(key, None) and not self.dry:
            print(msg, flush=True); _log(msg)


# ---- reading the share ---------------------------------------------------------------------------------------------------

def shares():
    v = paths.CONFIG.get('capture_shares') or []
    return [v] if isinstance(v, str) else list(v)


def host(share):
    m = re.match(r'[\\/]{2}([^\\/]+)[\\/]', share)
    return m.group(1) if m else None


def answers(share):
    """Is the other PC there? Its file sharing port within 2 seconds (a plain folder: does it exist)."""
    h = host(share)
    if not h:
        return os.path.isdir(share)
    try:
        socket.create_connection((h, 445), 2).close()
        return True
    except OSError:
        return False


def open_shared(path):
    """Open for reading without keeping anyone from renaming or deleting the file (FILE_SHARE_DELETE; Python's own open()
    doesn't allow it, and the other PC's gzip step would fail while we read)."""
    if os.name != 'nt':
        return open(path, 'rb')
    import ctypes, msvcrt
    from ctypes import wintypes as w
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = w.HANDLE
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    h = k.CreateFileW(path, 0x80000000, 1 | 2 | 4, None, 3, 0x80, None)   # GENERIC_READ; share all; OPEN_EXISTING; normal file
    if h == w.HANDLE(-1).value:
        e = ctypes.get_last_error()
        raise OSError(None, ctypes.FormatError(e).strip(), path, e)
    return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | os.O_BINARY), 'rb')


def limited(fn, items, threads=1):
    """(item, fn(item, beat) or the exception it raised) for every item, from threads that can be left behind: no result and
    no beat() for STUCK seconds raises ShareLost. (An SMB call to a PC that went to sleep can block for minutes.)"""
    todo, done, stop = queue.Queue(), queue.Queue(), threading.Event()
    items = list(items)
    for i in items:
        todo.put(i)

    def work():
        while not stop.is_set():
            try:
                i = todo.get_nowait()
            except queue.Empty:
                return
            try:
                r = fn(i, lambda: done.put(None))
            except BaseException as e:
                r = e
            done.put((i, r))
    for _ in range(min(threads, len(items))):
        threading.Thread(target=work, daemon=True).start()
    left = len(items)
    try:
        while left:
            try:
                got = done.get(timeout=STUCK)
            except queue.Empty:
                raise ShareLost(f'no answer for {STUCK} s')
            if got is not None:
                left -= 1; yield got
    finally:
        stop.set()


def once(fn):
    for _, r in limited(lambda _, beat: fn(beat), [None]):
        if isinstance(r, BaseException):
            raise r
        return r


def trouble(e, share):
    """What an OSError on the share means: raises SignIn, ShareLost or Gone."""
    if getattr(e, 'winerror', None) in SIGNIN - {5}:
        raise SignIn(str(e))
    try:
        there = answers(share) and once(lambda _: os.path.isdir(share))
    except ShareLost:
        there = False
    if not there:
        raise ShareLost(type(e).__name__)
    raise Gone(type(e).__name__)


def scan(share):
    """{replay ID: {'json' | 'json.gz' | 'meta.json' | 'mp4': (size, mtime)}}; anything else in the folder is ignored."""
    def go(beat):
        out = {}
        with os.scandir(share) as it:
            for n, e in enumerate(it):
                m = NAME.fullmatch(e.name)
                if m:
                    s = e.stat(); out.setdefault(m[1], {})[m[2]] = (s.st_size, s.st_mtime)
                if n % 500 == 0:
                    beat()
        return out
    try:
        return once(go)
    except OSError as e:
        if getattr(e, 'winerror', None) in SIGNIN:
            raise SignIn(str(e))
        raise ShareLost(str(e))


def sidecars(share, ids):
    """{ID: its sidecar, or None when it can't be read or isn't complete yet}"""
    def go(rid, beat):
        with open_shared(os.path.join(share, rid + '.meta.json')) as f:
            return json.loads(f.read().decode('utf-8'))
    out = {}
    for rid, r in limited(go, ids, THREADS):
        out[rid] = r if isinstance(r, dict) else None
        if isinstance(r, OSError) and getattr(r, 'winerror', None) in SIGNIN - {5}:
            raise SignIn(str(r))
    return out


# ---- what is there ---------------------------------------------------------------------------------------------------------

def holding():
    return os.path.join(paths.REPLAYS, '_inbox', 'pull')


def again():
    return os.path.join(paths.REPLAYS, '_inbox', 'pull-again')


def held():
    """IDs that are copied and checked, waiting to be filed"""
    d = holding(); names = set(os.listdir(d)) if os.path.isdir(d) else set()
    return sorted(n[:9] for n in names if n.endswith('.json.gz') and n[:9] + '.meta.json' in names)


def _local():
    out = set()
    for d in paths.CAPTURE_DIRS:
        for n in os.listdir(d) if os.path.isdir(d) else []:
            if NAME.fullmatch(n) and n.endswith(('.json', '.json.gz')) and not n.endswith('.meta.json'):
                out.add(n[:9])
    return out


def _hash(path):
    """The hash of a capture of ours, None when it can't be read."""
    try:
        return K.verified(path)[1]
    except (K.BadCapture, OSError):
        return None


def _sidecar(rid, folder=None):
    """A sidecar on this PC, None when there is none or it can't be read (a power cut can leave zeros)."""
    try:
        s = K.read_sidecar(rid, folder)
        return s if isinstance(s, dict) else None
    except (OSError, ValueError):
        return None


def _known():
    """(IDs that are games in sf6.db, {ID: (hash, recording time)} of the captures table)"""
    if not os.path.exists(paths.DB):
        return set(), {}
    con = RL._ro()
    try:
        return ({r for r, in con.execute('SELECT replay_id FROM games')},
                {r: (h, t) for r, h, t in con.execute('SELECT replay_id, sha256, recorded_at FROM captures')})
    finally:
        con.close()


def compare(share, st, at=None):
    """Look at the share. {'new': {ID: (kind, size, sidecar)}, 'unfinished': {ID: why}, 'unrowed': [IDs here with a file, the
    same hash and no captures row], 'found': n captures there}; st gets what is known of the ones both PCs have."""
    at = (at or now()).timestamp()
    es = scan(share); mine = _local(); games, rows = _known(); waiting = set(held())
    new, unfinished, both, unrowed = [], {}, [], []
    kind = lambda e: 'json' if 'json' in e else 'json.gz' if 'json.gz' in e else None   # both: its gzip is still running
    sig = lambda e: '%.3f/%d' % (e['meta.json'][1], e['meta.json'][0])
    for r, e in es.items():
        if not kind(e):
            continue
        if r in mine:
            if 'meta.json' in e and not (st['seen'].get(r) == sig(e) and r in rows):
                both.append(r)
        elif r not in games and r not in waiting:
            if 'meta.json' not in e:
                unfinished[r] = 'no sidecar'
            elif at - e['meta.json'][1] < SETTLED:   # just written, or that PC's clock is ahead: unchanged for as long counts too
                was = st['fresh'].get(r)
                if was and was[0] == sig(e) and at - was[1] >= SETTLED:
                    new.append(r)
                else:
                    unfinished[r] = 'just written'
                    if not was or was[0] != sig(e):
                        st['fresh'][r] = [sig(e), at]
            else:
                new.append(r)
    st['fresh'] = {r: v for r, v in st['fresh'].items() if unfinished.get(r) == 'just written'}
    sc = sidecars(share, new + both) if new or both else {}
    out = {}
    for r in new:
        s = sc.get(r)
        if not s:
            unfinished[r] = 'its sidecar is not readable yet'
        elif not (s.get('capture_sha256') and s.get('capture_bytes')):
            unfinished[r] = 'its sidecar has no hash (an old recorder): bring it over as a bundle'
        else:
            out[r] = (kind(es[r]), es[r][kind(es[r])][0], s, '%s %s' % (sig(es[r]), es[r][kind(es[r])]))
    for r in both:
        s = sc.get(r)
        if not s or not s.get('capture_sha256'):
            continue
        h, t = rows.get(r, (None, None))
        h = h or _hash(paths.find_capture(r))
        if h == s['capture_sha256']:
            st['differ'].pop(r, None)
            if r not in rows:
                unrowed.append(r); continue
        else:
            t = t or (_sidecar(r) or {}).get('recorded_at')
            theirs = s.get('recorded_at')
            old = st['differ'].get(r) or {}
            st['differ'][r] = dict(hash=s['capture_sha256'], there=theirs, here=t, newer='unknown' if not (t and theirs) else 'there' if theirs > t else 'here',
                                   kind=kind(es[r]), copied=old.get('copied') if old.get('hash') == s['capture_sha256'] else None)
        st['seen'][r] = sig(es[r])
    st['seen'] = {r: v for r, v in st['seen'].items() if r in es}
    for r in list(st['differ']):   # swapped in since (captures replace), or gone over there
        if r not in es or (r in rows and rows[r][0] == st['differ'][r]['hash']):
            st['differ'].pop(r)
    return dict(new=out, unfinished=unfinished, unrowed=unrowed, found=sum(bool(kind(e)) for e in es.values()))


# ---- copying -----------------------------------------------------------------------------------------------------------------

def fetch(share, rid, kind, sc, folder):
    """Copy one capture into folder, check it, and give it its name and sidecar. Raises K.BadCapture (this copy isn't what the
    sidecar says), Gone, ShareLost or SignIn; whatever happens, no half file keeps a capture's name."""
    os.makedirs(folder, exist_ok=True)
    src = os.path.join(share, f'{rid}.{kind}'); part = os.path.join(folder, rid + '.part'); mine = part
    local = []

    def go(beat):
        with open_shared(src) as f, open(part, 'wb') as out:
            t = os.fstat(f.fileno()).st_mtime
            while True:
                b = f.read(CHUNK)
                if not b:
                    return t
                try:
                    out.write(b)
                except OSError as e:
                    local.append(e); raise
                beat()
    try:
        try:
            t = once(go)
        except OSError as e:
            if local:
                raise RuntimeError(f'cannot write {part}: {e}')   # this PC's disk: ends the round
            trouble(e, share)
        os.utime(part, (t, t))
        if kind == 'json.gz':
            mine = part + '.gz'; os.replace(part, mine)
        K.verified(mine, sc)
        if kind == 'json':
            mine = K.gzip_verified(part)   # keeps the recording's date
        with open(mine, 'r+b') as f:
            os.fsync(f.fileno())
        K.write_json(os.path.join(folder, rid + '.meta.json'), sc)
        with open(os.path.join(folder, rid + '.meta.json'), 'r+b') as f:
            os.fsync(f.fileno())
        os.replace(mine, os.path.join(folder, rid + '.json.gz'))
    finally:
        for p in (part, part + '.gz'):
            try:
                if os.path.exists(p):
                    os.remove(p)
            except OSError:
                pass   # a thread left behind still has it open: removed next round


def _tidy():
    """Half files a round left behind when it was ended."""
    for d in (holding(), again()):
        for n in os.listdir(d) if os.path.isdir(d) else []:
            if n.endswith(('.part', '.part.gz', '.tmp')):
                try:
                    os.remove(os.path.join(d, n))
                except OSError:
                    pass


def free():
    return shutil.disk_usage(paths.REPLAYS).free


def copy_new(share, found, st, tell):
    """The new captures into the holding folder. Returns the IDs copied; the state gets the bad ones."""
    got = []
    st['bad'] = {r: v for r, v in st['bad'].items() if r in found['new']}
    for r in sorted(found['new'], key=lambda r: str(found['new'][r][2].get('recorded_at') or '')):
        kind, size, sc, sig = found['new'][r]
        bad = st['bad'].get(r)
        if bad and bad['file'] == sig and bad['tries'] >= BAD_TRIES:
            continue
        if switched_off():
            print('stopped by the switch'); break
        if free() < MIN_FREE:
            tell('disk', f'stopped: under {MIN_FREE / 1e9:.0f} GB free'); break
        try:
            fetch(share, r, kind, sc, holding())
            got.append(r); st['bad'].pop(r, None); st['last_new'] = iso(now())
        except K.BadCapture as e:
            n = bad['tries'] + 1 if bad and bad['file'] == sig else 1
            st['bad'][r] = dict(tries=n, why=str(e), file=sig)
            if n >= BAD_TRIES:
                tell(f'bad:{r}', f'{r}: {e}; tried {n} times, not again until the file changes')
        except Gone as e:
            print(f'{r}: not readable right now ({e}), next round')
    return got


def copy_again(share, st, tell):
    """Captures the other PC recorded later than ours: one copy each into the pull-again folder, never into replays."""
    todo = [r for r, d in st['differ'].items() if d['newer'] == 'there' and d.get('copied') != d['hash'] and not (st['bad'].get(r) or {}).get('tries', 0) >= BAD_TRIES]
    got = []
    sc = sidecars(share, todo) if todo else {}
    for r in todo:
        if switched_off() or free() < MIN_FREE:
            break
        try:
            if not sc.get(r) or sc[r].get('capture_sha256') != st['differ'][r]['hash']:
                continue
            fetch(share, r, st['differ'][r]['kind'], sc[r], again())
            st['differ'][r]['copied'] = st['differ'][r]['hash']; got.append(r)
        except (K.BadCapture, Gone) as e:
            print(f'{r} (recorded again): {e}, next round')
    if got:
        tell('again', f'{len(got)} replays were recorded again later over there: copies in {again()}, nothing replaced. To swap them in: py tools\\cli.py captures replace "{again()}"')
    return got


# ---- filing ------------------------------------------------------------------------------------------------------------------

def _aside(rid):
    """A sidecar in replays that has lost its capture, or can't be read: kept as <ID>.meta.json.old-<time>.bak, never overwritten."""
    p = K.sidecar_path(rid)
    if os.path.exists(p):
        to = f'{p}.old-{now():%Y%m%d-%H%M%S}.bak'
        K.rename_new(p, to); print(f'{rid}: a sidecar without this capture was here, kept as {os.path.basename(to)}')


def file_held(unrowed, name, checked, tell):
    """Everything in the holding folder into replays\\ and the captures table, as one short job. Returns the IDs filed."""
    from .. import store
    from ..store import lock as L
    ready = {}
    for r in held():
        sc = _sidecar(r, holding())
        if r not in checked:   # copied by an earlier round: look again, a power cut can leave a file of zeros
            try:
                if not (sc and sc.get('capture_sha256') and sc.get('capture_bytes')):
                    raise K.BadCapture('its sidecar here is damaged')
                K.verified(os.path.join(holding(), r + '.json.gz'), sc)
            except K.BadCapture as e:
                print(f'{r}: {e}; copied again next round')
                for x in ('.json.gz', '.meta.json'):
                    os.remove(os.path.join(holding(), r + x))
                continue
        ready[r] = sc
    if not ready and not unrowed:
        return []
    times = K.battle_log_times()
    bid = f'pull-{name}-{now():%Y%m%d-%H%M}'
    filed, there = [], []
    try:
        with RL.short_hold('inbox-pull'):
            con = store.connect(paths.DB)
            try:
                try:
                    listed = {r: (u, b) for r, u, b in con.execute('SELECT replay_id, uploaded_at, battle_type FROM review_list_ids WHERE uploaded_at IS NOT NULL')}
                except sqlite3.OperationalError:
                    listed = {}
                times = dict(times, **{r: v for r, v in listed.items() if r not in times})
                for n, (r, sc) in enumerate(list(ready.items()) + [(r, None) for r in unrowed], 1):
                    have = paths.find_capture(r)
                    if have:   # ours, whatever it is: never replaced
                        mine = _sidecar(r); h = _hash(have) if sc else None
                        if sc and h != sc['capture_sha256']:
                            there.append(r); print(f'{r}: another capture came into replays meanwhile, that one stays')
                        elif not con.execute('SELECT 1 FROM captures WHERE replay_id=?', (r,)).fetchone():
                            raw, h = K.verified(have)
                            sc2 = K.filled(r, mine or sc, len(raw), h, times)
                            if not mine:
                                _aside(r); K.write_json(K.sidecar_path(r), sc2)
                            K.register(con, r, have, sc2); filed.append(r)
                        for x in ('.json.gz', '.meta.json') if sc else ():
                            os.remove(os.path.join(holding(), r + x))
                    else:
                        sc = K.filled(r, sc, sc['capture_bytes'], sc['capture_sha256'], times, bid)
                        dst = os.path.join(paths.REPLAYS, r + '.json.gz')
                        if (_sidecar(r) or {}).get('capture_sha256') != sc['capture_sha256']:   # equal: ours, from a round that was cut off here
                            _aside(r)
                        K.write_json(K.sidecar_path(r), sc)   # first: a capture in replays always has its sidecar
                        K.rename_new(os.path.join(holding(), r + '.json.gz'), dst)
                        os.remove(os.path.join(holding(), r + '.meta.json'))
                        K.register(con, r, dst, sc, bid); filed.append(r)
                    if n % 100 == 0:
                        L.assert_held(paths.DB); con.commit()
                L.assert_held(paths.DB); con.commit()
                flagged = K.after_import(con, filed) if filed else []
            finally:
                con.close()
    except L.Locked as e:
        print(f'sf6.db: {e}')
        tell('db', 'captures are copied and wait for sf6.db: filed in a later round')
        return filed
    tell('db', None)
    if filed:
        msg = f'{len(filed)} captures from {name} filed' + (f'; the patch check flags {len(flagged)}, their sets are not reviewed by themselves: {" ".join(flagged)}' if flagged else '')
        print(msg); _log(msg)
    return filed


# ---- a round -----------------------------------------------------------------------------------------------------------------

def _code():
    """'' when tools\\ is the approved code, else why not."""
    from .. import codegate
    return codegate.short(codegate.status())


def from_share(share, st, tell):
    """Look, and copy what is new. Returns (IDs copied, IDs that only lack their row)."""
    name = host(share) or os.path.basename(os.path.normpath(share)); key = f'share:{share}'
    until = st.get('signin_until')
    if until and iso(now()) < until:
        print(f'{name}: the sign-in was refused, next try after {until} (inbox pull --on tries at once)'); return [], []
    try:
        if not answers(share):
            raise ShareLost('off, asleep or not on the network')
        found = compare(share, st)
        st['last_look'], st['found'], st['unfinished'] = iso(now()), found['found'], found['unfinished']
        st.pop('signin_until', None)
        if [w for w in found['unfinished'].values() if w == 'just written']:
            st['last_new'] = iso(now())   # it is recording
        tell.over(key, f'{name}: there again')
        done = []
        try:
            done = copy_new(share, found, st, tell)
            copy_again(share, st, tell)
        except ShareLost as e:
            tell(key, f'{name}: lost while copying ({e}); the rest next time')
        return done, found['unrowed']
    except ShareLost as e:
        tell(key, f'{name}: not there ({str(e)[:120]}); tried again in the next round')
    except SignIn:
        st['signin_until'] = iso(now() + T.timedelta(hours=SIGNIN_HOURS))
        tell(key, f'{name}: Windows refused the saved sign-in: sign in to that PC again, then `inbox pull --on`. No try for {SIGNIN_HOURS} hours, so the account can\'t lock.')
    return [], []


def pull(use=None):
    """One round. Returns the exit code: 0 also when there was nothing to do or the other PC is off."""
    from ..publishing import _Lock
    if switched_off():
        print('inbox pull is switched off (inbox pull --on)'); return 0
    lk = _Lock(_beside('pc2-import.lock'))
    if not lk.acquire():
        print('another inbox pull is running: nothing done'); return 0
    st = load_state(); tell = Teller(st)
    try:
        why = _code()
        if why:
            tell('code', f'nothing done: {why}'); return 0
        tell('code', None)
        os.makedirs(paths.REPLAYS, exist_ok=True)
        if free() < MIN_FREE:
            tell('disk', f'nothing done: under {MIN_FREE / 1e9:.0f} GB free'); return 0
        tell('disk', None)
        use = [use] if use else shares()
        if not use:
            print('no share to look at: "capture_shares" in shotokan.json'); return 0
        _tidy()
        for s in use:
            got, unrowed = from_share(s, st, tell)
            if switched_off():
                return 0
            file_held(unrowed, host(s) or os.path.basename(os.path.normpath(s)), set(got), tell)
        _save(st)
        if reviews_off():
            print('automatic reviews are switched off (inbox pull --reviews-on)')
        else:
            RL.check(st.get('last_new'), tell=tell, stopped=lambda: switched_off() or reviews_off())
        tell('error', None)
        return 0
    except Exception as e:
        tell('error', f'stopped by an error: {type(e).__name__}: {str(e)[:200]}')
        raise
    finally:
        _save(st); lk.release()


def _save(st):
    os.makedirs(os.path.dirname(_beside('x')), exist_ok=True)
    K.write_json(_beside('pc2-import.json'), st)


# ---- looking without touching ------------------------------------------------------------------------------------------------

def dry(share):
    """What a round would copy: reads the share's names, sidecars and hashes, writes nothing at all."""
    import collections as C
    if not answers(share):
        print(f'{host(share) or share}: not there'); return 0
    st = load_state(); st['seen'], t = {}, time.time()
    f = compare(share, st)
    src = C.defaultdict(lambda: [0, 0, C.Counter()])
    for r, (kind, size, sc, _) in f['new'].items():
        x = src[str(sc.get('source') or 'no list')]; x[0] += 1; x[1] += size; x[2][kind] += 1
    print(f"{f['found']} captures there, looked at in {time.time() - t:.1f} s; {len(f['new'])} finished ones to copy, {len(f['unfinished'])} not finished, "
          f"{len(f['unrowed'])} here without a captures row, {len(held())} already waiting here")
    for k, (n, b, kinds) in sorted(src.items()):
        print(f"  {n} from {k}: {', '.join(f'{v} .{x}' for x, v in kinds.items())}, {b / 1e9:.2f} GB")
    for w, n in C.Counter(f['unfinished'].values()).items():
        print(f'  {n} left alone: {w}')
    print(differs(st))
    print('dry: nothing copied, nothing written')
    return 0


def differs(st, full=False):
    n = {k: sorted(r for r, d in st['differ'].items() if d['newer'] == k) for k in ('there', 'here', 'unknown')}
    out = f"{len(st['differ'])} replays have another capture here, none is replaced: recorded later there {len(n['there'])}, here {len(n['here'])}, unknown {len(n['unknown'])}"
    if full:
        for k in ('there', 'unknown', 'here'):
            out += ''.join(f"\n  {r}  there {st['differ'][r]['there'] or '?'}  here {st['differ'][r]['here'] or '?'}" + ('  later there' if k == 'there' else '') for r in n[k])
    return out


def status():
    st = load_state()
    print(f"import {'OFF (inbox pull --on)' if switched_off() else 'on'}, automatic reviews {'OFF (inbox pull --reviews-on)' if reviews_off() else 'on'}; "
          f"last look {st.get('last_look') or 'never'}, last new capture {st.get('last_new') or 'never'}")
    if st.get('signin_until'):
        print(f"sign-in refused: no try before {st['signin_until']}")
    for k, v in st['told'].items():
        if k.split(':')[0] in ('share', 'db', 'code', 'disk', 'error'):
            print('  ' + v)
    n = len(held())
    if n:
        print(f'  {n} copied, waiting for sf6.db')
    import collections as C
    for w, k in C.Counter((st.get('unfinished') or {}).values()).items():
        print(f'  {k} left alone there: {w}')
    for r, b in st['bad'].items():
        print(f"  {r}: {b['why']} ({b['tries']} tries)")
    print('  ' + differs(st))
    copied = [r for r, d in st['differ'].items() if d.get('copied')]
    if copied:
        print(f'  {len(copied)} of them copied to look at: py tools\\cli.py captures replace "{again()}"')
    print('lists:')
    if os.path.exists(paths.DB):
        RL.status(st.get('last_new'))
    return 0


def videos(share, ids):
    """Single videos by hand: copied to a temporary name, compared in size, never over one that is here."""
    bad = 0
    for r in ids:
        dst = os.path.join(paths.REPLAYS, r + '.mp4'); part = dst + '.part'
        if os.path.exists(dst):
            print(f'{r}: its video is here already'); continue

        def go(beat):
            with open_shared(os.path.join(share, r + '.mp4')) as f, open(part, 'wb') as out:
                size = os.fstat(f.fileno()).st_size
                for b in iter(lambda: f.read(CHUNK), b''):
                    out.write(b); beat()
            return size
        try:
            if once(go) != os.path.getsize(part):
                raise OSError('not all of it came over')
            K.rename_new(part, dst); print(f'{r}: video copied')
        except (OSError, ShareLost) as e:
            bad += 1; print(f'{r}: no video ({e})')
        finally:
            if os.path.exists(part):
                os.remove(part)
    return 1 if bad else 0


def main(argv):
    ap = argparse.ArgumentParser(prog='cli.py inbox pull', description='Finished captures from the other PC, then the Quick reviews of approved lists (T-244).')
    ap.add_argument('--share', help='look here instead of shotokan.json capture_shares'); ap.add_argument('--videos', help='only copy these videos: ID,ID')
    for x in ('--dry', '--status', '--differs', '--on', '--off', '--reviews-on', '--reviews-off'):
        ap.add_argument(x, action='store_true')
    a = ap.parse_args(argv)
    if a.on or a.off:
        _switch('pc2-import.off', a.off)
        if a.on:
            st = load_state()
            if st.pop('signin_until', None):
                _save(st)
        _log(f"switched {'off' if a.off else 'on'} by hand"); print(f"import {'off: a copy that runs stops before the next file, a review that runs goes on to its end' if a.off else 'on'}")
    if a.reviews_on or a.reviews_off:
        _switch('pc2-import.reviews-off', a.reviews_off); _log(f"automatic reviews {'off' if a.reviews_off else 'on'} by hand"); print(f"automatic reviews {'off' if a.reviews_off else 'on'}")
    if a.on or a.off or a.reviews_on or a.reviews_off:
        return 0
    if a.status:
        return status()
    if a.differs:
        print(differs(load_state(), full=True)); return 0
    use = [a.share] if a.share else shares()
    if (a.dry or a.videos) and not use:
        print('no share to look at: "capture_shares" in shotokan.json'); return 1
    if a.dry:
        return max(dry(s) for s in use)
    if a.videos:
        return videos(use[0], [x.strip().upper() for x in a.videos.split(',') if x.strip()])
    return pull(a.share)
