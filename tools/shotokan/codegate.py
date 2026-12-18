r"""Code approval: stage, land, approve (T-80 / T-83, shog 2026-12-17, grilling G1-G5).

Running jobs (the hourly `publish auto`, `store.ensure()` in every writer, the per-set analyzer subprocesses) import
tools\ from disk, so code sitting in tools\ is code that runs. On 2026-12-17 an engineer's unapproved code in tools\ was
picked up by a running reanalyze (migration 0017 ran on the live sf6.db). The fix:

  Stage     engineers never write tools\. They write work\<ticket>\stage\ with the same layout as tools\ (for example
            work\t80-t83\stage\shotokan\codegate.py) and keep each original they change in work\<ticket>\orig\ (same layout).
  Land      `cli.py code land T-NN [--dry]` (coordinator only) copies the stage into tools\. It refuses when a live file
            changed since staging (live != orig\ copy), when a staged file is new but a live one appeared (or the reverse),
            when a staged .py doesn't compile, when the tests fail (`run_tests`: tools\tests on tools\ with the stage
            laid over it, shotokan\testing.py, T-89), or when tools\ has unapproved changes outside the stage. Then it
            records the approval and runs `code sync`.
  Approve   landing is the approval: it records the code fingerprint in history\code-approved.json (hash, time, ticket,
            file list; history\, not tools\). `cli.py code approve [--note T]` records the current fingerprint by hand
            (the coordinator's one-line fixes, G5; the first run). `cli.py code status` says whether tools\ matches it.
  Gates     `publish auto` defers ("code not approved: <files>"); `store.ensure()` refuses pending migrations on the live
            sf6.db; a manual `cli.py publish` warns and needs --force. No approval ever recorded = not approved.

The fingerprint covers code only (G3). The rule is `is_code()` below, the one place it is written.

  Per set   (T-84, 2026-12-17) the ingest writes `version()` into sets.code_version: the approved fingerprint, or
            'unapproved:<fingerprint>'; `cli.py db code-versions [VERSION]` lists sets by it (`versions_text`). Long runs
            (reanalyze, queue run) run from a frozen copy of the code (shotokan\\freeze.py), so one run has one version.
"""
import datetime, hashlib, importlib.util, json, os, re, shutil

import paths

TOOLS = paths.TOOLS
WORK = os.path.join(paths.HOME, 'work')
APPROVED = os.path.join(paths.HOME, 'history', 'code-approved.json')
HISTORY_KEEP = 100

# ---- what the fingerprint covers (G3): code only. The one place this rule is written. -----------------------------------
# In:  every *.py under tools\ (metrics.py, the package, the analyzer and review scripts, batch\, viewer\), and every *.sql
#      under tools\shotokan\ (store\schema.sql, store\migrations\*.sql, the ticket tracker's schema and migrations).
# Out: data and things runs rebuild or rewrite: combos\*.json, frame_data\, the calibration files and caches
#      (drc_breakeven.json, reversal_calibration.json, safejump_calibration.json, beh_cache.json, base_damage.json: not
#      .py / .sql, so out by type), __pycache__, old copies (backup\, folders starting with "_" such as
#      _pre-player-config-1124), and backup files (*.bak*, _bak_*).
SKIP_DIRS = {'__pycache__', 'backup', 'combos', 'frame_data', '.git', '.pytest_cache'}
SKIP_FILE = re.compile(r'\.bak|^_bak', re.I)


def _skip_dir(name):
    return name in SKIP_DIRS or name.startswith('_')


def is_code(rel):
    """True when the path (relative to tools\\, either slash) is part of the approved code."""
    parts = rel.replace('\\', '/').split('/')
    if any(_skip_dir(p) for p in parts[:-1]):
        return False
    name = parts[-1]
    if SKIP_FILE.search(name):
        return False
    if name.endswith('.py'):
        return True
    return name.endswith('.sql') and parts[0] == 'shotokan'


def _hash_file(p):
    """Content hash with line endings ignored (a copy that only changed CRLF / LF is the same code)."""
    with open(p, 'rb') as f:
        return hashlib.blake2b(f.read().replace(b'\r\n', b'\n'), digest_size=16).hexdigest()


def code_files(root=None):
    """{rel path with '/': content hash} of every code file under root (tools\\ by default)."""
    root = root or TOOLS
    out = {}
    for d, dirs, files in os.walk(root):
        rel_d = os.path.relpath(d, root)
        dirs[:] = sorted(x for x in dirs if not _skip_dir(x))
        for f in files:
            rel = (f if rel_d == '.' else os.path.join(rel_d, f)).replace('\\', '/')
            if is_code(rel):
                out[rel] = _hash_file(os.path.join(d, f))
    return dict(sorted(out.items()))


def fingerprint(files):
    h = hashlib.blake2b(digest_size=16)
    for rel, fh in sorted(files.items()):
        h.update(f'{rel}|{fh}\n'.encode())
    return h.hexdigest()


# ---- the approval record ------------------------------------------------------------------------------------------------

def load_approved(path=None):
    try:
        return json.load(open(path or APPROVED, encoding='utf-8'))
    except (OSError, ValueError):
        return None


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def record(how, ticket=None, note=None, landed=None, root=None, path=None):
    """Write the current code fingerprint as approved. Returns the record."""
    path = path or APPROVED
    files = code_files(root)
    old = load_approved(path) or {}
    entry = dict(fingerprint=fingerprint(files), at=_now(), how=how, ticket=ticket, note=note, landed=landed or [],
                 changed=_diff(old.get('files'), files) if old else None)
    hist = (old.get('history') or []) + [entry]
    rec = dict(entry, files=files, history=hist[-HISTORY_KEEP:])
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(rec, f, indent=1)
    os.replace(tmp, path)
    return rec


def _diff(a, b):
    """{'changed': [...], 'new': [...], 'gone': [...]} between two {rel: hash} maps (a = approved, b = now)."""
    a, b = a or {}, b or {}
    return dict(changed=sorted(k for k in a.keys() & b.keys() if a[k] != b[k]),
                new=sorted(b.keys() - a.keys()), gone=sorted(a.keys() - b.keys()))


def status(root=None, path=None):
    """{'approved': bool, 'first_run': bool, 'record': approval or None, 'diff': {...}, 'files': [differing rel paths]}."""
    now = code_files(root)
    rec = load_approved(path)
    if not rec:
        return dict(approved=False, first_run=True, record=None, diff=dict(changed=[], new=[], gone=[]), files=[],
                    fingerprint=fingerprint(now))
    d = _diff(rec.get('files'), now)
    files = d['changed'] + d['new'] + d['gone']
    return dict(approved=not files and rec.get('fingerprint') == fingerprint(now), first_run=False, record=rec, diff=d,
                files=sorted(files), fingerprint=fingerprint(now))


def _show(rel):
    return rel.replace('/', os.sep)


def short(st, n=6):
    """'code not approved: a.py, b.py (+3 more)' / 'no code approval recorded yet' / '' when approved (log lines)."""
    if st['approved']:
        return ''
    if st['first_run']:
        return 'code not approved: no approval recorded yet (run cli.py code approve)'
    fs = [_show(f) for f in st['files']]
    return 'code not approved: ' + ', '.join(fs[:n]) + (f' (+{len(fs) - n} more)' if len(fs) > n else '')


def describe(st):
    """Several lines for `code status`."""
    if st['first_run']:
        return (f'no code approval recorded yet ({APPROVED}): tools\\ counts as unapproved until '
                '`py tools\\cli.py code approve --note TEXT` records it')
    r = st['record']
    who = f"{r.get('how')} {r.get('at')}" + (f" {r['ticket']}" if r.get('ticket') else '') + (f" ({r['note']})" if r.get('note') else '')
    if st['approved']:
        return f'code approved: tools\\ matches the fingerprint recorded by {who}'
    lines = [f'code NOT approved: tools\\ differs from the fingerprint recorded by {who}']
    for k, label in (('changed', 'changed'), ('new', 'new    '), ('gone', 'gone   ')):
        lines += [f'  {label} {_show(f)}' for f in st['diff'][k]]
    lines.append('land the staged change (code land T-NN) or, for a coordinator fix, run code approve [--note T]')
    return '\n'.join(lines)


# ---- the code version per set (T-84 H1, shog 2026-12-17) ----------------------------------------------------------------

_VERSION = {}


def version(root=None, path=None):
    """What the ingest writes into sets.code_version: the approved fingerprint when the code under root (tools\\ by default,
    which in a frozen run is the run's copy, shotokan\\freeze.py) matches history\\code-approved.json, else
    'unapproved:<fingerprint>' (also with no approval recorded). Once per process and root: the code a process has
    loaded doesn't change under it, and a frozen copy doesn't change at all."""
    k = (os.path.normcase(os.path.abspath(root or TOOLS)), path)
    if k not in _VERSION:
        st = status(root, path)
        _VERSION[k] = st['fingerprint'] if st['approved'] else f"unapproved:{st['fingerprint']}"
    return _VERSION[k]


def approvals(path=None):
    """{fingerprint: the first approval entry that recorded it} from history\\code-approved.json (its history list)."""
    rec = load_approved(path) or {}
    out = {}
    for e in (rec.get('history') or []) + ([rec] if rec.get('fingerprint') else []):
        out.setdefault(e.get('fingerprint'), e)
    return out


def _who(e):
    return f"{e.get('how')} {e.get('at')}" + (f" {e['ticket']}" if e.get('ticket') else '')


def versions_text(con, which=None, limit=50, path=None):
    """`cli.py db code-versions [VERSION]`: sets per code version (which=None), or the sets of one version (a fingerprint
    prefix, 'unapproved' for every unapproved one, 'none' for sets ingested before T-84). Read-only."""
    ap = approvals(path)

    def label(v):
        if v is None:
            return 'not recorded (ingested before T-84)'
        fp = v.split(':', 1)[1] if v.startswith('unapproved:') else v
        e = ap.get(fp)
        if v.startswith('unapproved:'):
            return f'not approved when ingested; approved later by {_who(e)}' if e else 'not approved'
        return f'approved by {_who(e)}' if e else 'approved (record no longer in the history)'
    if which is None:
        rows = con.execute('SELECT code_version, COUNT(*), MIN(ingested_at), MAX(ingested_at) FROM sets GROUP BY code_version '
                           'ORDER BY MAX(ingested_at) DESC').fetchall()
        lines = [f"{'code version':45} {'sets':>6}  {'first ingested':19}  {'last ingested':19}  approval"]
        lines += [f"{v or '(none)':45} {n:>6}  {(a or '')[:19]:19}  {(b or '')[:19]:19}  {label(v)}" for v, n, a, b in rows]
        return '\n'.join(lines)
    if which == 'none':
        where, args = 'code_version IS NULL', ()
    elif which == 'unapproved':
        where, args = "code_version LIKE 'unapproved:%'", ()
    else:
        where, args = '(code_version LIKE ? OR code_version LIKE ?)', (which + '%', 'unapproved:' + which + '%')
    n = con.execute(f'SELECT COUNT(*) FROM sets WHERE {where}', args).fetchone()[0]
    rows = con.execute(f'SELECT set_key, played_date, review, ingested_at, code_version FROM sets WHERE {where} '
                       f'ORDER BY ingested_at DESC LIMIT ?', (*args, limit)).fetchall()
    lines = [f'{n} sets' + (f' (newest {limit} shown; --limit N)' if n > limit else '')]
    lines += [f"{(i or '')[:19]:19}  {d or '':10}  {r or '':10}  {k}  {v or '(none)'}" for k, d, r, i, v in rows]
    return '\n'.join(lines)


class CodeNotApproved(RuntimeError):
    """A gate refused to run on code that differs from the approved fingerprint."""


def is_live_db(db):
    """The gates protect the configured sf6.db (paths.DB); a copy or a test database is not gated."""
    try:
        return os.path.normcase(os.path.abspath(db)) == os.path.normcase(os.path.abspath(paths.DB))
    except (TypeError, ValueError):
        return False


def require_for_migrations(pending, db):
    """store.ensure(): raise CodeNotApproved before pending migrations run on the live sf6.db with unapproved code."""
    if not pending or not db or not is_live_db(db):
        return
    st = status()
    if st['approved']:
        return
    names = ', '.join(n for _, n, _ in pending)
    raise CodeNotApproved(
        f'refused: {len(pending)} pending migration(s) ({names}) would run on {db}, and the code is not approved '
        f'({short(st)[len("code not approved: "):]}). Migrations run only on approved code: land the change '
        f'(py tools\\cli.py code land T-NN) or approve it (py tools\\cli.py code approve --note TEXT), then py tools\\cli.py db migrate. '
        f'Reading, and ingesting with no pending migration, still work.')


# ---- stage and land -----------------------------------------------------------------------------------------------------

def find_stage(ticket):
    """work\\<folder>\\stage for a ticket: the folder whose name has the ticket as a token (T-80 -> t80, t80-t83, t-80-x)."""
    m = re.search(r'(\d+)', ticket or '')
    if not m:
        raise SystemExit(f'not a ticket: {ticket} (T-NN or a folder)')
    rx = re.compile(rf'(^|[-_]){"t-?0*" + str(int(m.group(1)))}($|[-_])', re.I)
    found = [os.path.join(WORK, d, 'stage') for d in sorted(os.listdir(WORK)) if rx.search(d) and os.path.isdir(os.path.join(WORK, d, 'stage'))] \
        if os.path.isdir(WORK) else []
    if not found:
        raise SystemExit(f'no stage for {ticket}: expected work\\<folder named for the ticket>\\stage (or pass --stage DIR)')
    if len(found) > 1:
        raise SystemExit(f'more than one stage for {ticket}: ' + ', '.join(found) + ' (pass --stage DIR)')
    return found[0]


def stage_files(stage):
    out = []
    for d, dirs, files in os.walk(stage):
        dirs[:] = sorted(x for x in dirs if x != '__pycache__')
        for f in sorted(files):
            if not f.endswith('.pyc'):
                out.append(os.path.relpath(os.path.join(d, f), stage).replace('\\', '/'))
    return out


def run_tests(stage, root=None):
    """The test gate (T-89 D2, shog 2026-12-17): (ok, text) from shotokan\\testing.py gate(root, stage), which runs the
    suite (tools\\tests) on a temp copy of tools\\ with the stage laid over it; a failing suite refuses the land. The
    stage's testing.py is used when the stage has one (a change to the gate is tested by the new gate, and T-89's own
    land runs its suite), else tools\\'; loaded by path (testing.py is stdlib only). With neither, nothing runs."""
    root = root or TOOLS
    src = next((p for p in (os.path.join(stage, 'shotokan', 'testing.py'), os.path.join(root, 'shotokan', 'testing.py'))
                if os.path.exists(p)), None)
    if src is None:
        return True, 'tests: no suite (shotokan\\testing.py missing)'
    spec = importlib.util.spec_from_file_location('_shotokan_testing_gate', src)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.gate(root, stage)


def plan(stage, root=None, path=None):
    """What landing would do: {'copy': [(rel, kind)], 'same': [...], 'refuse': [reasons], 'notes': [...]}."""
    root = root or TOOLS
    orig = os.path.join(os.path.dirname(stage), 'orig')
    copy, same, refuse, notes = [], [], [], []
    files = stage_files(stage)
    if not files:
        refuse.append(f'the stage is empty: {stage}')
    for rel in files:
        src, live, o = (os.path.join(b, *rel.split('/')) for b in (stage, root, orig))
        if os.path.exists(live):
            if _hash_file(live) == _hash_file(src):
                same.append(rel); continue
            if not os.path.exists(o):
                refuse.append(f'{_show(rel)}: no original in {os.path.relpath(orig, paths.HOME)} (copy the live file there when staging)')
            elif _hash_file(o) != _hash_file(live):
                refuse.append(f'{_show(rel)}: the live file changed since staging (tools\\ differs from orig\\); re-stage on top of it')
            else:
                copy.append((rel, 'update'))
        else:
            if os.path.exists(o):
                refuse.append(f'{_show(rel)}: the live file was deleted since staging (orig\\ has it, tools\\ does not)')
            else:
                copy.append((rel, 'new'))
    for rel, _ in copy:   # every staged .py must compile (in memory: no __pycache__ written)
        if rel.endswith('.py'):
            p = os.path.join(stage, *rel.split('/'))
            try:
                compile(open(p, 'rb').read(), p, 'exec', dont_inherit=True)
            except (SyntaxError, ValueError) as e:
                refuse.append(f'{_show(rel)}: does not compile ({type(e).__name__}: {e})')
    ok, text = run_tests(stage, root)
    (notes if ok else refuse).append(text)
    st = status(root, path)   # landing approves tools\ as a whole: nothing unapproved may ride along outside the stage
    if st['first_run']:
        refuse.append('no code approval recorded yet: once tools\\ is known good, run code approve --note TEXT, then land')
    else:
        staged = set(files)
        drift = [f for f in st['files'] if f not in staged]
        if drift:
            refuse.append('tools\\ has unapproved changes outside this stage: ' + ', '.join(_show(f) for f in drift)
                          + ' (approve them with code approve, or stage them, first)')
    return dict(stage=stage, copy=copy, same=same, refuse=refuse, notes=notes)


def land(ticket, stage=None, dry=False, note=None, root=None, path=None, sync=True):
    """`cli.py code land T-NN [--dry]`. Returns the exit code."""
    root = root or TOOLS
    stage = os.path.abspath(stage) if stage else find_stage(ticket)
    p = plan(stage, root, path)
    tk = ticket if ticket and re.match(r'^[Tt]-?\d+$', ticket) else None
    print(f'stage {stage}')
    for rel, kind in p['copy']:
        print(f"  {'would copy' if dry else 'copy'} {kind:6} tools\\{_show(rel)}")
    for rel in p['same']:
        print(f'  same          tools\\{_show(rel)} (already landed)')
    for n in p['notes']:
        print('  ' + n)
    if p['refuse']:
        print('refused:\n  ' + '\n  '.join(p['refuse']))
        return 1
    if dry:
        print(f"dry run: {len(p['copy'])} files would be copied, then the fingerprint recorded as approved ({tk or 'no ticket'}) and code sync run")
        return 0
    for rel, _ in p['copy']:
        src, dst = os.path.join(stage, *rel.split('/')), os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        tmp = dst + '.landing'
        shutil.copy2(src, tmp); os.replace(tmp, dst)   # a job importing right now sees the old file or the new one, never half
    rec = record('land', ticket=tk, note=note, landed=[r for r, _ in p['copy']], root=root, path=path)
    print(f"landed {len(p['copy'])} files; approved fingerprint {rec['fingerprint']} ({tk or 'no ticket'}) in {path or APPROVED}")
    if sync:
        from shotokan import codesync as CS
        CS.sync()
    return 0
