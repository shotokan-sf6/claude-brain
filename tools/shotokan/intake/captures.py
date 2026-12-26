"""Capture intake from more than one machine (2026-12-10).

Every capture travels with a sidecar, <ID>.meta.json, next to <ID>.json(.gz) in the replays folder:

  {"sidecar": 1, "replay_id": "ABC123XYZ", "machine": "CAPTURE-PC", "recorded_at": "2026-12-10T17:03:11",
   "uploaded_at": "2026-12-10 16:58", "battle_type": "ranked", "source": "ids_<cfn>.txt", "queue_pos": 4,
   "video": "ABC123XYZ.mp4", "capture_sha256": "...", "capture_bytes": 1234567, "capture_version": "3.3"}

  - recorded_at: when the batch recorder (or capture_replay.lua) wrote the capture on that machine.
  - uploaded_at / battle_type: from the Buckler battle log (IDs file comment or <cfn>_replays.json); uploaded_at is the
    played order. No results ever go in a sidecar: it is read before the blind prediction.
  - queue_pos: position in the IDs file (the recorder plays newest first).

On the capture PC:  py -m shotokan bundle export --since 2026-12-10 --out D:\\transfer\\   (zip of captures + sidecars, optional videos)
On the main PC:     py -m shotokan inbox import D:\\transfer\\bundle-CAPTURE-PC-20261210-1803.zip
Import checks each file's hash, gzips captures (verified), files them in the replays folder and records each one in
sf6.db's `captures` table (machine, times, bundle), so a set's played order and origin survive the move.
Over the network instead (T-244): `cli.py inbox pull` (intake/pull.py). Both check, name and register a capture with the same
functions here: verified(), filled(), put() / rename_new() (never over an existing capture), write_json(), register(), after_import().
"""
import datetime, glob, gzip, hashlib, json, os, shutil, socket, sys, zipfile, zlib

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402

SIDECAR_VERSION = 1
FIELDS = ('replay_id', 'machine', 'recorded_at', 'uploaded_at', 'battle_type', 'source', 'queue_pos', 'video',
          'capture_sha256', 'capture_bytes', 'capture_version')
BATTLE_TYPES = {1: 'ranked', 2: 'casual', 3: 'battle_hub', 4: 'custom_room'}


def machine():
    return os.environ.get('SHOTOKAN_MACHINE') or socket.gethostname()


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def raw_bytes(path):
    """A capture's JSON bytes, whether the file is .json or .json.gz (hashes are of these, so gzipping keeps them)."""
    with (gzip.open(path, 'rb') if path.endswith('.gz') else open(path, 'rb')) as f:
        return f.read()


class BadCapture(RuntimeError):
    """a capture that can't be taken: it doesn't unpack, or it isn't what its sidecar says"""


def verified(path, sc=None):
    """(bytes, hash) of a capture that unpacks and has the size and hash its sidecar names (where it names them), else
    BadCapture. Reads nothing inside the capture: this runs before the blind prediction (T-244)."""
    try:
        raw = raw_bytes(path)
    except (EOFError, zlib.error, gzip.BadGzipFile) as e:
        raise BadCapture(f'does not unpack ({type(e).__name__}): cut off or damaged on the way')
    h = hashlib.sha256(raw).hexdigest(); sc = sc or {}
    if sc.get('capture_sha256') and sc['capture_sha256'] != h:
        raise BadCapture('does not match its sidecar hash (damaged on the way?)')
    if sc.get('capture_bytes') and sc['capture_bytes'] != len(raw):
        raise BadCapture('does not have the size its sidecar says')
    return raw, h


def rename_new(src, dst):
    """Rename src to dst, never over an existing file (FileExistsError)."""
    if os.path.exists(dst):
        raise FileExistsError(dst)
    os.rename(src, dst)   # on Windows it refuses an existing dst by itself too


def put(rid, src, keep_json=False):
    """A checked capture -> replays\\<ID>.json.gz, through a temporary name: a copy that is cut off never looks like a
    capture, and an existing capture is never overwritten. Returns its path."""
    gz = src.endswith('.gz')
    dst = os.path.join(paths.REPLAYS, rid + ('.json.gz' if gz or not keep_json else '.json'))
    part = tmp = os.path.join(paths.REPLAYS, f'{rid}.json.part')
    try:
        shutil.copy2(src, part)
        if not gz and not keep_json:
            tmp = gzip_verified(part)
        rename_new(tmp, dst)
    finally:
        for f in (part, part + '.gz'):
            if os.path.exists(f):
                os.remove(f)
    return dst


def write_json(path, d):
    """Written whole or not at all."""
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(path + '.tmp', path)


def filled(rid, sc, size, h, times, bundle_id=None, **default):
    """The sidecar a capture is filed with: its own, the checked hash and size, and where it has none the Buckler time and
    battle type this PC knows (times: battle_log_times()) and the defaults given."""
    sc = dict(sc or {}, replay_id=rid, capture_sha256=h, capture_bytes=size)
    if bundle_id:
        sc['bundle_id'] = bundle_id
    ut, bt = times.get(rid, (None, None))
    for k, v in dict(default, uploaded_at=ut, battle_type=bt).items():
        if v and not sc.get(k):
            sc[k] = v
    return sc


def after_import(con, ids, say=print):
    """What follows an import and never fails it: the capture queue synced (another PC's captures are recorded now, not at the
    next publish; 2026-12-15) and the patch check (T-65: Buckler time vs recording time across a go-live). Returns the IDs flagged."""
    try:
        from . import wanted
        say(f"capture queue synced: {dict(wanted.sync(con)) or 'no changes'}")
    except Exception as e:   # bookkeeping, as in batch_record.py
        say(f'capture queue not synced ({e})')
    try:
        from .. import patches
        res = patches.check(con, ids)
        say('patch check: ' + (patches.format_check(res) if res['flags'] else f"{len(ids)} captures, no flags"
                               + (f"; within the go-live window: {res['near']}" if res['near'] else '')))
        return sorted({f['replay_id'] for f in res['flags']})
    except Exception as e:
        say(f'patch check not run ({e})')
    return []


def sidecar_path(rid, folder=None):
    return os.path.join(folder or paths.REPLAYS, f'{rid}.meta.json')


def read_sidecar(rid, folder=None):
    p = sidecar_path(rid, folder)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else None


def write_sidecar(rid, folder=None, **fields):
    """Create or update <ID>.meta.json; fields already there are kept unless given again."""
    folder = folder or paths.REPLAYS
    sc = read_sidecar(rid, folder) or {'sidecar': SIDECAR_VERSION, 'replay_id': rid}
    sc.update({k: v for k, v in fields.items() if v is not None})
    cap = paths.find_capture(rid, extra=[folder])
    if cap and 'capture_sha256' not in sc:
        raw = raw_bytes(cap)
        sc['capture_sha256'] = hashlib.sha256(raw).hexdigest(); sc['capture_bytes'] = len(raw)
        try:
            sc.setdefault('capture_version', json.loads(raw).get('info', {}).get('version'))
        except Exception:
            pass
    sc.setdefault('machine', machine())
    json.dump(sc, open(sidecar_path(rid, folder), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return sc


def gzip_verified(path):
    """<file>.json -> <file>.json.gz, checked to decompress to the same bytes, then the .json is removed. The .gz keeps the
    .json's date: without a sidecar it is all that says when, and so on which patch, a replay was recorded (T-192)."""
    if path.endswith('.gz'):
        return path
    raw = open(path, 'rb').read()
    with gzip.open(path + '.gz', 'wb') as f:
        f.write(raw)
    if gzip.open(path + '.gz', 'rb').read() != raw:
        os.remove(path + '.gz')
        raise RuntimeError(f'gzip check failed: {path}')
    st = os.stat(path); os.utime(path + '.gz', (st.st_atime, st.st_mtime))
    os.remove(path)
    return path + '.gz'


def battle_log_times(extra_files=(), root=None):
    """{replay_id: (uploaded_at, battle_type)} from every Buckler battle log the tools have pulled (*.json) and every IDs
    file comment (ids_*.txt) in tools\\batch and its subfolders (T-176, 2026-12-22: a list in tools\\batch\\scratch_1750\\
    was missed; Q11: the per-CFN battle logs there too; __pycache__ skipped), and the IDs files in extra_files, wherever
    they are (`queue plan --ids-file` passes the list it was given; read before the other IDs files). root: the batch
    folder (tests). Times and types only: results are never read here."""
    root = root or os.path.join(TOOLS, 'batch')
    out = {}
    found = lambda pat: sorted(f for f in glob.glob(os.path.join(root, '**', pat), recursive=True) if '__pycache__' not in f)
    for f in found('*.json'):
        try:
            for r in json.load(open(f, encoding='utf-8')):
                if isinstance(r, dict) and r.get('replay_id') and r.get('uploaded_at'):
                    out.setdefault(r['replay_id'], (r['uploaded_at'][:16].replace('T', ' '), r.get('battle_type')))
        except Exception:
            pass
    for f in [x for x in extra_files if x] + found('ids_*.txt'):
        try:
            lines = open(f, encoding='utf-8-sig').readlines()
        except OSError:
            continue
        for line in lines:
            rid, _, c = line.partition('#')
            rid, c = rid.strip().upper(), c.strip()
            if rid and len(c) >= 16 and c[4] == '-':
                out.setdefault(rid, (c[:16], c[17:].split(':')[0].strip() or None))
    return out


def register(con, rid, path, sc=None, bundle_id=None, note=None):
    """Upsert one row of sf6.db's captures table from the capture file and its sidecar."""
    sc = sc or read_sidecar(rid) or {}
    con.execute("""INSERT INTO captures (replay_id, path, sha256, bytes, machine, recorded_at, uploaded_at, battle_type, source,
                   bundle_id, capture_version, video, imported_at, note) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(replay_id) DO UPDATE SET path=excluded.path, sha256=coalesce(excluded.sha256, sha256),
                   bytes=coalesce(excluded.bytes, bytes), machine=coalesce(excluded.machine, machine),
                   recorded_at=coalesce(excluded.recorded_at, recorded_at), uploaded_at=coalesce(excluded.uploaded_at, uploaded_at),
                   battle_type=coalesce(excluded.battle_type, battle_type), source=coalesce(excluded.source, source),
                   bundle_id=coalesce(excluded.bundle_id, bundle_id), capture_version=coalesce(excluded.capture_version, capture_version),
                   video=coalesce(excluded.video, video), note=coalesce(excluded.note, note)""",
                (rid, os.path.basename(path), sc.get('capture_sha256'), sc.get('capture_bytes'), sc.get('machine'), sc.get('recorded_at'),
                 sc.get('uploaded_at'), _bt(sc.get('battle_type')), sc.get('source'), bundle_id or sc.get('bundle_id'), sc.get('capture_version'),
                 sc.get('video'), datetime.datetime.now().isoformat(timespec='seconds'), note))


def _bt(v):
    if v is None or isinstance(v, int):
        return v
    inv = {b: a for a, b in BATTLE_TYPES.items()}
    return inv.get(str(v).lower(), None)


# ---- bundles: capture PC -> main PC ----------------------------------------------------------------------------------

def bundle_export(out_dir, ids=None, since=None, videos=False, folder=None):
    """Zip captures + sidecars (and videos when asked) for another machine. ids: replay IDs; else every capture in the
    replays folder whose sidecar recorded_at (or file time) is on or after `since` (YYYY-MM-DD). Returns the zip path.
    folder (T-230): where the captures are when that isn't this command's replays folder (the recorder reads
    tools\\batch\\.env, the command line only tools\\.env). Nothing found is an error, not an empty zip."""
    folder = os.path.abspath(folder or paths.REPLAYS)
    hint = "pass --folder DIR: the recorder's replays folder (SHOTOKAN_REPLAYS in tools\\batch\\.env)"
    print(f'captures from {folder}')
    if not os.path.isdir(folder):
        raise SystemExit(f'no folder {folder}; {hint}')
    if ids is None:
        ids = []
        for p in sorted(glob.glob(os.path.join(folder, '*.json')) + glob.glob(os.path.join(folder, '*.json.gz'))):
            name = os.path.basename(p)
            if name.endswith('.meta.json'):
                continue
            rid = name.split('.')[0]
            sc = read_sidecar(rid, folder) or {}
            when = sc.get('recorded_at') or datetime.datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec='seconds')
            if not since or when[:10] >= since:
                ids.append(rid)
    caps = {rid: paths.find_capture(rid, extra=[folder]) for rid in ids}
    if not any(caps.values()):
        raise SystemExit(f"0 captures in {folder}{f' since {since}' if since else ''}: no zip written. If they are somewhere else, {hint}")
    times = battle_log_times()
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M')
    bid = f'bundle-{machine()}-{stamp}'
    os.makedirs(out_dir, exist_ok=True)
    zp = os.path.join(out_dir, bid + '.zip')
    entries = []
    with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
        for rid in ids:
            cap = caps[rid]
            if not cap:
                print(f'{rid}: no capture, skipped'); continue
            ut, bt = times.get(rid, (None, None))
            if not read_sidecar(rid, folder):   # captures recorded before sidecars existed: build one from what is known
                write_sidecar(rid, folder, recorded_at=datetime.datetime.fromtimestamp(os.path.getmtime(cap)).isoformat(timespec='seconds'),
                              uploaded_at=ut, battle_type=bt, source='bundle export (no sidecar at recording)')
            sc = write_sidecar(rid, folder, uploaded_at=ut, battle_type=bt, bundle_id=bid)
            z.write(cap, os.path.basename(cap), compress_type=zipfile.ZIP_STORED if cap.endswith('.gz') else zipfile.ZIP_DEFLATED)
            z.write(sidecar_path(rid, folder), f'{rid}.meta.json')
            vid = os.path.join(folder, f'{rid}.mp4')
            if videos and os.path.exists(vid):
                z.write(vid, f'{rid}.mp4', compress_type=zipfile.ZIP_STORED)
            entries.append({k: sc.get(k) for k in ('replay_id', 'capture_sha256', 'recorded_at', 'uploaded_at')})
        z.writestr('bundle.json', json.dumps({'bundle_id': bid, 'machine': machine(), 'created_at': datetime.datetime.now().isoformat(timespec='seconds'),
                                              'sidecar_version': SIDECAR_VERSION, 'captures': entries}, indent=1))
    print(f'{zp}: {len(entries)} captures' + (' + videos' if videos else ''))
    return zp


def inbox_import(src, db=None, keep_json=False):
    """Import a bundle zip, or a folder / zip of loose captures (with or without sidecars), into the replays folder and
    sf6.db's captures table. Existing identical captures are skipped; a different capture under the same ID is left where it
    is, and so is one that doesn't unpack or match its sidecar ('bad'; since T-244 it no longer stops the others)."""
    from .. import store
    tmp = None
    if zipfile.is_zipfile(src):
        tmp = os.path.join(paths.REPLAYS, '_inbox', os.path.splitext(os.path.basename(src))[0])
        os.makedirs(tmp, exist_ok=True)
        with zipfile.ZipFile(src) as z:
            for m in z.infolist():   # flat names only: never extract outside the inbox folder
                name = os.path.basename(m.filename)
                if name and not m.is_dir():
                    with z.open(m) as a, open(os.path.join(tmp, name), 'wb') as b:
                        shutil.copyfileobj(a, b)
                    zt = datetime.datetime(*m.date_time).isoformat(timespec='seconds')
                    os.utime(os.path.join(tmp, name), (datetime.datetime.fromisoformat(zt).timestamp(),) * 2)
        folder = tmp
    else:
        folder = src
    bundle = {}
    if os.path.exists(os.path.join(folder, 'bundle.json')):
        bundle = json.load(open(os.path.join(folder, 'bundle.json'), encoding='utf-8'))
    bid = bundle.get('bundle_id') or f"import-{os.path.basename(os.path.normpath(src))}"
    times = battle_log_times()
    db = db or store.default_db()
    store.backup(db, 'inbox')
    con = store.connect(db)
    n = dict(imported=0, same=0, conflict=0, bad=0)
    for p in sorted(glob.glob(os.path.join(folder, '*.json')) + glob.glob(os.path.join(folder, '*.json.gz'))):
        name = os.path.basename(p)
        if name.endswith('.meta.json') or name == 'bundle.json':
            continue
        rid = name.split('.')[0]
        sc = read_sidecar(rid, folder) or {}
        try:
            raw, h = verified(p, sc)
        except BadCapture as e:
            n['bad'] += 1; print(f'{rid}: {e}; left in {folder}'); continue
        have = paths.find_capture(rid)
        if have:
            if hashlib.sha256(raw_bytes(have)).hexdigest() == h:
                n['same'] += 1
            else:
                n['conflict'] += 1; print(f'{rid}: a different capture is already in replays ({have}); left in {folder}')
                continue
        else:
            put(rid, p, keep_json)
            n['imported'] += 1
            for ext in ('.mp4',):
                v = os.path.join(folder, rid + ext)
                if os.path.exists(v) and not os.path.exists(os.path.join(paths.REPLAYS, rid + ext)):
                    shutil.copy2(v, os.path.join(paths.REPLAYS, rid + ext))
        sc = filled(rid, sc, len(raw), h, times, bid, machine=bundle.get('machine'), source=os.path.basename(src),
                    recorded_at=datetime.datetime.fromtimestamp(os.path.getmtime(p)).isoformat(timespec='seconds'))
        write_json(sidecar_path(rid), sc)
        register(con, rid, paths.find_capture(rid), sc, bid)
    con.commit()
    after_import(con, [os.path.basename(p).split('.')[0] for p in glob.glob(os.path.join(folder, '*.json*'))
                       if not p.endswith('.meta.json') and os.path.basename(p) != 'bundle.json'])
    con.close()
    if tmp and not n['conflict'] and not n['bad']:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"{bid}: {n['imported']} imported, {n['same']} already here, {n['conflict']} conflicts" + (f", {n['bad']} BAD" if n['bad'] else ''))
    return n


def backfill(db=None):
    """captures rows for every capture already in the replays folder (one-off, 2026-12-10). No sidecar files are written
    for them: their file times are mostly gzip times, not recording times, so recorded_at stays empty; machine is this PC
    and uploaded_at / battle_type come from the Buckler battle logs where one covers the replay."""
    from .. import store
    db = db or store.default_db()
    times = battle_log_times()
    store.backup(db, 'captures-backfill')
    con = store.connect(db)
    k = 0
    for p in glob.glob(os.path.join(paths.REPLAYS, '*.json')) + glob.glob(os.path.join(paths.REPLAYS, '*.json.gz')):
        name = os.path.basename(p)
        if name.endswith('.meta.json'):
            continue
        rid = name.split('.')[0]
        ut, bt = times.get(rid, (None, None))
        sc = read_sidecar(rid) or dict(machine=machine(), uploaded_at=ut, battle_type=bt,
                                       video=f'{rid}.mp4' if os.path.exists(os.path.join(paths.REPLAYS, rid + '.mp4')) else None)
        register(con, rid, p, sc, note=None if read_sidecar(rid) else 'backfill 2026-12-10: recorded before sidecars')
        k += 1
    con.commit(); con.close()
    return k


def played_order(ids, times=None):
    """The replay IDs sorted into played order: Buckler uploaded_at (sidecar or battle log) where every game has one,
    else recorded_at descending (the batch recorder plays newest first), else the order given (callers pass zips newest
    entry first for the same reason). times: a battle_log_times() result already read (queue plan passes one that
    includes its IDs file, T-176)."""
    times = battle_log_times() if times is None else times
    key = {}
    for r in ids:
        sc = read_sidecar(r) or {}
        key[r] = (sc.get('uploaded_at') or times.get(r, (None,))[0], sc.get('recorded_at'))
    if all(key[r][0] for r in ids):
        return sorted(ids, key=lambda r: key[r][0])
    if all(key[r][1] for r in ids):
        return sorted(ids, key=lambda r: key[r][1], reverse=True)
    return list(ids)
