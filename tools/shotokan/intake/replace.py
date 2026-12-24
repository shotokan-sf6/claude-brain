r"""Replace captures of replays that were recorded again (T-197, 2026-12-23): `py tools\cli.py captures replace <zip or folder>`.

`inbox import` leaves a second capture of a replay alone. This puts it in place of the old one, after checking that it is the same
fight. Dry run without --apply. It prints problems and counts only, never a winner, a health value or a score.

A new capture is refused, and the others go on, when
  - it or its sidecar (new or old) can't be read, it has no sidecar (--without-sidecar allows that), it doesn't match the
    sidecar's hash (damaged on the way), or it fails tools\batch\capture_check.py (frames missing, drift);
  - it is no better than the old one: from capture_replay older than v4.0 (no info.capture.top_slot), without a projectile
    log, or with fewer projectile objects than the old one;
  - it is another match (players, characters or round results), or its fight isn't the old one's: a fight frame of the old
    capture is missing, or a value (FIELDS) differs on more than MAX_DIFFERENT of them.
What --apply does:
  1. <replays>\_inbox\replaced-<date>-<time>.txt: the re-analysis command for every set of the bundle, before the first swap;
  2. history\beh_cache.json: the behaviour counts from the new files (the spectra keep using cached counts otherwise);
  3. under the sf6.db lock, replay by replay: its captures row (imported_at = the swap), and its capture_extras_done row removed (press_outcomes and
     fireball_rushes are only made again for games without one), committed; then its files. The old capture and sidecar are
     kept as <ID>.replaced-<date>.json.gz.bak / .meta.json.bak, never deleted; the new sidecar keeps the Buckler time, battle
     type, source, queue position and video. Queued behind a short job it works in short holds of up to CHUNK_SECONDS.
It refuses to start while a long job (a re-analysis, a queue run) holds sf6.db or waits for it: that job could read an old and
a new capture of one set. Then the sets have to be analyzed again (`reanalyze --live --sets ...`). A run that was cut off can be
started again: it does the rest, and names every set of the bundle that wasn't analyzed again since its swap."""
import datetime, glob, gzip, hashlib, json, os, shutil, sys, tempfile, time, zipfile, zlib

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402
from . import captures as K  # noqa: E402

FIELDS = ('hp', 'drive', 'super', 'action_id', 'posX')
MAX_DIFFERENT = 0.002          # of the fight frames both captures have
KEEP = ('uploaded_at', 'battle_type', 'source', 'queue_pos', 'video')
NEW = ('machine', 'recorded_at', 'capture_version', 'capture_mode', 'playback_speed', 'bundle_id')
CHUNK_SECONDS = 300            # of swaps in one short hold (it is capped at 10 minutes)
UNREADABLE = (OSError, EOFError, zlib.error, ValueError, zipfile.BadZipFile)   # what a damaged .gz, .json or zip member raises
FACTS = ('p1_cfn_id', 'p2_cfn_id', 'p1_char', 'p2_char')


def checker():
    """tools\\batch\\capture_check.py: in tools\\batch, or in batch\\ next to tools\\ (the tools repo)"""
    for d in (os.path.join(TOOLS, 'batch'), os.path.join(os.path.dirname(TOOLS), 'batch')):
        if os.path.exists(os.path.join(d, 'capture_check.py')):
            if d not in sys.path:
                sys.path.append(d)
            import capture_check
            return capture_check
    raise SystemExit('capture_check.py not found in tools\\batch: nothing can be checked, nothing was changed')


def fight(d):
    """{(round, stage timer): frame} of the fight"""
    return {(f['round'], f['stage_timer']): f for f in d['frames'] if f.get('fight_st') == 4}


def compare(old, new):
    """why the new capture isn't the old one's fight: a list, empty when it is the same. Names fields and rounds, no values."""
    out, a, b = [], old.get('info') or {}, new.get('info') or {}
    if any(a.get(k) != b.get(k) for k in FACTS if a.get(k) is not None and b.get(k) is not None):
        return ['other players or characters']
    rounds = lambda i: [(r.get('win_player'), r.get('finish_type')) for r in i.get('round_results') or [] if r.get('finish_type')]
    if rounds(a) and rounds(b) and rounds(a) != rounds(b):
        return ["the match's rounds are not the same"]
    A, B = fight(old), fight(new)
    if not A:
        return ['the old capture has no fight frames']
    lost = [k for k in A if k not in B]
    if lost:
        out.append(f'{len(lost)} fight frames of the old capture are missing, first in round {min(lost)[0] + 1}')
    both = [k for k in A if k in B]
    for f in FIELDS:
        bad = [k for k in both for s in ('p1', 'p2') if f in A[k][s] and f in B[k][s] and not _same(A[k][s][f], B[k][s][f])]
        if len(set(bad)) > MAX_DIFFERENT * max(1, len(both)):
            out.append(f'{f} differs on {len(set(bad))} of {len(both)} fight frames, first in round {min(bad)[0] + 1}')
    return out


def _same(x, y):
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return abs(x - y) < 1e-3
    return x == y


def objects(d):
    """how many projectile objects a capture's log holds"""
    from shared_core_projectiles import instances
    return len(instances(d.get('projectiles') or [], {f['i']: n for n, f in enumerate(d['frames'])}))


def no_better(old, new):
    """why the new capture isn't worth putting in: its projectile log is what this is for. [] when it is."""
    if ((new.get('info') or {}).get('capture') or {}).get('top_slot') is None:
        return ['it is from capture_replay older than v4.0 (projectile slots can be missing)']
    if not new.get('projectiles'):
        return ['it has no projectile log']
    a, b = objects(old), objects(new)
    return [f'it has fewer projectile objects than the old capture ({b}, was {a})'] if b < a else []


def look(rid, path, sidecar):
    """(new capture's bytes, None) when it can replace the one in replays, else (None, why). `why` 'same', 'new' and 'half'
    (swapped, but the run was cut off before the old .json was removed) are no errors."""
    try:
        raw = K.raw_bytes(path); json.loads(raw)
    except UNREADABLE as e:
        return None, f'the capture cannot be read ({type(e).__name__})'
    h = hashlib.sha256(raw).hexdigest()
    if sidecar.get('capture_sha256') and sidecar['capture_sha256'] != h:
        return None, 'does not match its sidecar (damaged on the way?)'
    old = [p for p in (os.path.join(paths.REPLAYS, rid + x) for x in ('.json', '.json.gz')) if os.path.exists(p)]
    if not old:
        return None, 'new'
    try:
        if len(old) > 1:
            return None, 'half' if _cut_after_the_swap(rid, h) else 'the old capture is in replays twice (.json and .json.gz)'
        was = K.raw_bytes(old[0]); before = json.loads(was)
    except UNREADABLE as e:
        return None, f'the old capture cannot be read ({type(e).__name__})'
    if hashlib.sha256(was).hexdigest() == h:
        return None, 'same'
    try:
        d = json.loads(raw)
        whole = ((d.get('info') or {}).get('capture') or {}).get('mode') == 'battle_frame'
        problems, _ = checker().check(d, want_battle_frames=whole)
        if (d.get('info') or {}).get('replay_id') not in (None, rid):
            problems.append('it is the capture of another replay')
        problems = problems or no_better(before, d) or compare(before, d)
    except (ValueError, KeyError, TypeError, AttributeError) as e:
        problems = [f'it could not be checked ({type(e).__name__})']
    return (None, '; '.join(problems)) if problems else (raw, None)


def _cut_after_the_swap(rid, h):
    """.json.gz is the new capture (hash h) already, and the .json beside it is kept as a .bak"""
    if hashlib.sha256(K.raw_bytes(os.path.join(paths.REPLAYS, rid + '.json.gz'))).hexdigest() != h:
        return False
    old = K.raw_bytes(os.path.join(paths.REPLAYS, rid + '.json'))
    return any(open(b, 'rb').read() == old for b in glob.glob(os.path.join(paths.REPLAYS, rid + '.replaced-*.json.bak')) if '.meta.json' not in b)


def merged_sidecar(rid, raw, new, bundle_id):
    """the old sidecar with the new recording's facts"""
    old = K.read_sidecar(rid) or {'sidecar': K.SIDECAR_VERSION, 'replay_id': rid}
    sc = {k: v for k, v in old.items() if k not in NEW}
    sc.update({k: new[k] for k in NEW if new.get(k) is not None})
    sc.update({k: new[k] for k in KEEP if sc.get(k) is None and new.get(k) is not None})
    if bundle_id and not new.get('bundle_id'):
        sc['bundle_id'] = bundle_id
    how = (json.loads(raw).get('info') or {}).get('capture') or {}      # the capture itself knows best (capture_replay.lua v4.0 on)
    if how.get('version'):
        sc['capture_version'] = how['version']
    sc.update(capture_sha256=hashlib.sha256(raw).hexdigest(), capture_bytes=len(raw))
    return sc


def _keep(p, stamp):
    """a second name for file p, <ID>.replaced-<date>.<ext>.bak (numbered when taken); p itself stays"""
    d, name = os.path.split(p); rid, ext = name.split('.', 1); n = 1
    while os.path.exists(q := os.path.join(d, f"{rid}.replaced-{stamp}{f'-{n}' if n > 1 else ''}.{ext}.bak")):
        n += 1
    try:
        os.link(p, q)
    except OSError:              # no hard links on this drive
        shutil.copy2(p, q)
    return q


def _swap(rid, raw, sc, stamp):
    """The files of one replay. Everything new is complete on disk before the old names point to it, and the capture goes last:
    after a cut the next run finds the old capture and does this replay again."""
    old = next(p for p in (os.path.join(paths.REPLAYS, rid + x) for x in ('.json', '.json.gz')) if os.path.exists(p))
    dst, side = os.path.join(paths.REPLAYS, rid + '.json.gz'), K.sidecar_path(rid)
    with gzip.open(dst + '.tmp', 'wb') as f:
        f.write(raw)
    with gzip.open(dst + '.tmp', 'rb') as f:
        if f.read() != raw:
            raise RuntimeError(f'{rid}: the new file is not whole on disk; the old one stays')
    with open(side + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(sc, f, ensure_ascii=False, indent=1)
    if os.path.exists(side):
        _keep(side, stamp)
    os.replace(side + '.tmp', side)
    _keep(old, stamp)
    os.replace(dst + '.tmp', dst)
    if old != dst:
        os.remove(old)           # .json: kept as .bak above


def _unpack(src, tmp, refused):
    """the bundle's .json files into tmp; a member that can't be read is refused by its ID"""
    with zipfile.ZipFile(src) as z:
        for m in z.infolist():     # flat names only: nothing is written outside the temp folder
            name = os.path.basename(m.filename.replace('\\', '/'))
            if m.is_dir() or not name.endswith(('.json', '.json.gz')):
                continue
            try:
                data = z.read(m)
            except UNREADABLE + (RuntimeError, NotImplementedError) as e:
                refused[name.split('.')[0]] = f"{'the sidecar' if name.endswith('.meta.json') else 'the capture'} cannot be read ({type(e).__name__})"
                continue
            with open(os.path.join(tmp, name), 'wb') as f:
                f.write(data)


def to_analyze(con, ready, there):
    """{replay ID: [set keys]} for the replays to swap now (ready), and for those already swapped (there) whose set wasn't
    ingested since: sets.ingested_at against captures.imported_at, which the swap sets."""
    out = {}
    for rid, key, done, swapped in con.execute('SELECT g.replay_id, g.set_key, s.ingested_at, c.imported_at FROM games g LEFT JOIN sets s '
                                               'ON s.set_key = g.set_key LEFT JOIN captures c ON c.replay_id = g.replay_id').fetchall():
        if rid in ready or rid in there and glob.glob(os.path.join(paths.REPLAYS, rid + '.replaced-*.bak')) \
                and (not done or not swapped or done <= swapped):
            out.setdefault(rid, []).append(key)
    return out


def replace(src, apply=False, db=None, say=print, without_sidecar=False):
    """see the module doc. Returns {'replaced': [ids], 'refused': {id: why}, 'same': [...], 'new': [...], 'sets': [set keys]}"""
    from .. import store
    from ..store import lock
    checker()
    db = db or store.default_db(); tmp = None; now = datetime.datetime.now(); stamp = now.strftime('%Y%m%d')
    if apply:
        _refuse_beside_a_long_job(db, lock)      # before minutes of checking
    res = dict(replaced=[], refused={}, same=[], new=[], sets=[]); ready, half = {}, []
    if os.path.isfile(src) and zipfile.is_zipfile(src):
        tmp = tempfile.mkdtemp(prefix='shotokan-replace-')
    elif not os.path.isdir(src):
        raise SystemExit(f'{src} is neither a zip nor a folder')
    folder = tmp or src
    if os.path.normcase(os.path.abspath(folder)) == os.path.normcase(os.path.abspath(paths.REPLAYS)):
        raise SystemExit('that is the replays folder itself: name the folder with the new captures')
    try:
        if tmp: _unpack(src, tmp, res['refused'])
        bundle = {}
        try:
            if os.path.exists(os.path.join(folder, 'bundle.json')):
                bundle = json.load(open(os.path.join(folder, 'bundle.json'), encoding='utf-8'))
        except UNREADABLE:
            say('bundle.json cannot be read: going on without the bundle ID')
        found = [p for p in sorted(glob.glob(os.path.join(folder, '*.json')) + glob.glob(os.path.join(folder, '*.json.gz')))
                 if not p.endswith('.meta.json') and os.path.basename(p) != 'bundle.json']
        for n, p in enumerate(found, 1):
            rid = os.path.basename(p).split('.')[0]
            if rid in res['refused']: continue
            raw, why = _judge(rid, p, folder, without_sidecar, bundle, ready)
            if raw is not None: pass
            elif why in ('same', 'new'): res[why].append(rid)
            elif why == 'half': res['same'].append(rid); half.append(rid)
            else: res['refused'][rid] = why
            if n % 25 == 0 and n < len(found): say(f'{n} of {len(found)} checked')
        for rid, why in sorted(res['refused'].items()): say(f'{rid}: REFUSED, {why}')
        con = store.connect(db, readonly=True)
        sets = to_analyze(con, ready, res['same']); in_a_set = {r for r, in con.execute('SELECT replay_id FROM games')}; con.close()
        res['sets'] = sorted({k for ks in sets.values() for k in ks}); res['replaced'] = sorted(ready)
        if apply and res['sets']:                # before the first swap: a run that is cut off leaves the whole list
            os.makedirs(os.path.join(paths.REPLAYS, '_inbox'), exist_ok=True)
            f = os.path.join(paths.REPLAYS, '_inbox', f'replaced-{now:%Y%m%d-%H%M%S}.txt')
            with open(f, 'w', encoding='utf-8') as o: o.write(_command(res['sets']) + '\n')
            say(f'the re-analysis command for the {len(res["sets"])} sets is in {f}')
        if apply:
            _apply(ready, half, db, stamp, say, store, lock, res)
        elif half: say(f"already in, but an old .json is still there (a run was cut off): {' '.join(half)}")
        total = len({os.path.basename(p).split('.')[0] for p in found} | set(res['refused']))
        say(f"{total} captures: "
            f"{len(res['replaced'])} {'replaced' if apply else 'can be replaced'}, {len(res['refused'])} refused, {len(res['same'])} the same file already, "
            f"{len(res['new'])} not in replays yet" + (f" (use `inbox import` for: {' '.join(res['new'])})" if res['new'] else ''))
        free = [r for r in res['replaced'] if r not in in_a_set]
        if free: say(f"in no set yet, nothing to analyze again: {' '.join(free)}")
        if res['sets']:
            say(f"sets to analyze again ({len(res['sets'])}):"); [say('  ' + k) for k in res['sets']]; say(_command(res['sets']))
        if not apply: say('dry run: nothing was changed (--apply does it)')
        return res
    finally:
        if tmp: shutil.rmtree(tmp, ignore_errors=True)


def _command(sets):
    return f"py tools\\cli.py reanalyze --live --sets {','.join(sets)}"


def _judge(rid, p, folder, without_sidecar, bundle, ready):
    """look() with the sidecars read around it; an accepted capture goes into ready"""
    try:
        sc = K.read_sidecar(rid, folder)
        if sc is not None and not isinstance(sc, dict): raise ValueError
    except UNREADABLE as e:
        return None, f'its sidecar cannot be read ({type(e).__name__})'
    if sc is None and not without_sidecar:
        return None, 'it has no sidecar, so a damaged file would not show (--without-sidecar takes it)'
    raw, why = look(rid, p, sc or {})
    if raw is not None:
        try:
            ready[rid] = (p, merged_sidecar(rid, raw, sc or {}, bundle.get('bundle_id')))
        except UNREADABLE + (AttributeError,) as e:
            return None, f'the old sidecar cannot be read ({type(e).__name__})'
    return raw, why


def _refuse_beside_a_long_job(db, lock, again=False):
    """--apply never runs beside a re-analysis or another long job: running (it lets short jobs in between two sets) or
    waiting. again: a later chunk; under our own lock it goes on, since a job that waits for that lock has read nothing yet."""
    st = lock.status(db)
    if not st or not st['live']:
        return
    ours = st.get('session') and st.get('session') == os.environ.get(lock.SESSION_ENV) or st.get('pid') == os.getpid()
    if again and ours:
        return
    if any(w.get('role') != 'short' for w in lock.waiters(st)) or not ours and not st.get('short'):
        raise SystemExit('refused: another job works on sf6.db or waits for it, and it could read an old and a new capture of one set. '
                         f'Start --apply again when it is done.\n{lock.describe(st)}')


def _apply(ready, half, db, stamp, say, store, lock, res):
    import behavior
    from .. import behcache
    counts, todo, done = {}, list(ready), []
    for n, rid in enumerate(todo, 1):
        counts[rid] = dict(behavior.counts(ready[rid][0]), _v=behavior.VERSION)
        if n % 25 == 0: say(f'{n} of {len(todo)} counted')
    if counts: behcache.update(counts)           # first: the same fight, so right with the old file too
    try:
        while todo or half:
            _refuse_beside_a_long_job(db, lock, again=bool(done))
            with lock.short_job('captures-replace', db):
                if any(w.get('role') == 'resume' for w in lock.waiters(lock.status(db))):
                    raise SystemExit('refused: a long job let this in between two sets. Start --apply again when it is done.')
                con, t0 = store.connect(db), time.monotonic()
                while half:
                    rid = half.pop(); os.remove(os.path.join(paths.REPLAYS, rid + '.json'))
                    say(f'{rid}: the old .json that a run which was cut off left there is gone (it is kept as .bak)')
                try:
                    while todo:
                        rid = todo[0]; p, sc = ready[rid]; raw = K.raw_bytes(p)
                        if hashlib.sha256(raw).hexdigest() != sc['capture_sha256']:
                            raise SystemExit(f'{rid}: the new file changed while this ran')
                        K.register(con, rid, os.path.join(paths.REPLAYS, rid + '.json.gz'), sc)
                        con.execute('DELETE FROM capture_extras_done WHERE replay_id = ?', (rid,))
                        con.execute('UPDATE captures SET imported_at = ? WHERE replay_id = ?',       # register keeps the old time; to_analyze needs the swap's
                                    (datetime.datetime.now().isoformat(timespec='seconds'), rid))
                        lock.assert_held(db); con.commit()       # a cut from here to the end of _swap: the next run does this replay again
                        _swap(rid, raw, sc, stamp)
                        done.append(todo.pop(0))
                        if len(done) % 25 == 0: say(f'{len(done)} of {len(ready)} replaced')
                        if time.monotonic() - t0 > CHUNK_SECONDS: break
                finally:
                    con.close()
    finally:
        res['replaced'] = sorted(done)
        if todo: say(f'stopped: {len(done)} of {len(ready)} replaced, {len(todo)} left. Start it again; it names all their sets again.')
