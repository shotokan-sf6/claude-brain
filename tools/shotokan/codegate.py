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

  Merge     (T-138 A3, shog 2026-12-18) when a live file changed since staging (live != orig\) in lines the stage didn't
            touch, land merges the three (orig\ the base, live and the stage the two sides: merge3) instead of refusing;
            changes that overlap or touch refuse as before ("re-stage on top of it"). The merged file is what the compile
            check and the tests see (prepare(): a temp copy of the stage with the merges and the numbering applied).
  Numbering (T-138 A4) a staged migration named for its ticket (shotokan\store\migrations\NNNN_tNNN_name.py or .sql)
            gets the next free number at land (number_migrations): two tickets that both staged 0028 land as 0028 and
            0029, in land order, and a migration already landed under the same name keeps its number. References to the
            old number inside the migration (any whole 4-digit token) and, in the stage's other text files, "migration
            NNNN" and the file's stem are rewritten. A staged migration without a ticket in its name that takes a live
            migration's number is refused.
  Try       (T-138 A1) `code try T-NN` builds work\<ticket>\try\tools as landing would leave tools\ (codetry.py);
            a successful land deletes it.

  Per set   (T-84, 2026-12-17) the ingest writes `version()` into sets.code_version: the approved fingerprint, or
            'unapproved:<fingerprint>'; `cli.py db code-versions [VERSION]` lists sets by it (`versions_text`). Long runs
            (reanalyze, queue run) run from a frozen copy of the code (shotokan\\freeze.py), so one run has one version.
"""
import datetime, difflib, hashlib, importlib.util, json, os, re, shutil, tempfile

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


def _text(p):
    """(text with LF line endings, style) where style is 'crlf', 'lf' or 'mixed'; None when it is not UTF-8 text."""
    try:
        raw = open(p, 'rb').read()
        s = raw.decode('utf-8')
    except (OSError, UnicodeDecodeError):
        return None
    crlf = s.count('\r\n')
    lf = s.count('\n') - crlf
    return s.replace('\r\n', '\n'), ('mixed' if crlf and lf else 'crlf' if crlf else 'lf')


def _changes(a, b):
    """[(i1, i2, lines)]: the hunks that turn line list a into b, as replacements of a[i1:i2]."""
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    return [(i1, i2, b[j1:j2]) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal']


def merge3(base, ours, theirs):
    """Three-way merge of texts (T-138 A3): base = orig\\, ours = live, theirs = the stage. Returns (merged text, conflicts):
    merged is None and conflicts > 0 when a hunk of one side overlaps or touches a hunk of the other (the same hunk on
    both sides is not a conflict), or when both sides insert the same lines at different places (the merge would carry
    them twice). Conservative on purpose: changes on adjacent lines count as a conflict, as in git."""
    a, b, c = base.splitlines(True), ours.splitlines(True), theirs.splitlines(True)
    x, y = _changes(a, b), _changes(a, c)
    conflicts, hunks = 0, list(x)
    for h in y:
        if h in x:
            continue   # both sides made the same change
        if any(h[0] <= g[1] and g[0] <= h[1] for g in x):
            conflicts += 1
        elif h[0] == h[1] and any(g[0] == g[1] and g[2] == h[2] for g in x):
            conflicts += 1   # the same insertion on both sides, at different places
        else:
            hunks.append(h)
    if conflicts:
        return None, conflicts
    out = list(a)
    for i1, i2, lines in sorted(hunks, key=lambda h: (h[0], h[1]), reverse=True):
        out[i1:i2] = lines
    return ''.join(out), 0


# ---- migrations named by ticket (T-138 A4) -------------------------------------------------------------------------------
MIGR_DIR = 'shotokan/store/migrations/'
MIGR_RX = re.compile(r'^(\d{4})_(.+)\.(py|sql)$')
TICKET_MIGR_RX = re.compile(r'^(\d{4})_(t\d+_.+)\.(py|sql)$', re.I)
TEXT_EXT = ('.py', '.sql', '.md', '.txt', '.json', '.ini')


def _live_migrations(root):
    d = os.path.join(root, *MIGR_DIR.strip('/').split('/'))
    out = {}
    for f in (os.listdir(d) if os.path.isdir(d) else []):
        m = MIGR_RX.match(f)
        if m:
            out[f] = int(m.group(1))
    return out


def number_migrations(files, root):
    """{staged rel: rel it lands as} for the staged migrations named for a ticket (NNNN_tNNN_name.py / .sql) whose number
    changes: one already in tools\\ under the same name keeps its number; the rest take the next free numbers, in the
    order of their staged numbers. Also returns refusals: an untagged staged migration on a number tools\\ already uses."""
    live = _live_migrations(root)
    by_tail = {f[5:]: n for f, n in live.items()}
    nxt = max(live.values(), default=0) + 1
    out, refuse = {}, []
    staged = sorted((r for r in files if r.startswith(MIGR_DIR) and '/' not in r[len(MIGR_DIR):]), key=lambda r: r[len(MIGR_DIR):])
    for rel in staged:
        base = rel[len(MIGR_DIR):]
        m = TICKET_MIGR_RX.match(base)
        if not m:
            mm = MIGR_RX.match(base)
            if mm and base not in live and int(mm.group(1)) in live.values():
                other = next(f for f, n in live.items() if n == int(mm.group(1)))
                refuse.append(f'{_show(rel)}: takes the number of tools\\{_show(MIGR_DIR + other)}; name it NNNN_tNNN_name'
                              f'{os.path.splitext(base)[1]} (the ticket in the name) and land gives it the next free number')
            continue
        tail = base[5:]
        if tail in by_tail:
            n = by_tail[tail]
        else:
            n, nxt = nxt, nxt + 1
        new = f'{n:04d}_{tail}'
        if new != base:
            out[rel] = MIGR_DIR + new
    return out, refuse


def _stem(rel):
    return os.path.splitext(rel.rsplit('/', 1)[1])[0]


def _rewrite(text, renames, own=None):
    """References to renumbered migrations in a staged text. Everywhere: the old stems of the renamed (ticket-tagged)
    migrations, as whole names. In a migration's own file only (own: its staged rel): every whole 4-digit token equal to
    its own old number ("0028 (T-146)", "migration 0028"); other numbers are never touched."""
    stems = {_stem(o): _stem(n) for o, n in renames.items()}
    if stems:
        rx = '(?<![A-Za-z0-9_])(' + '|'.join(re.escape(s) for s in sorted(stems, key=len, reverse=True)) + ')(?![A-Za-z0-9_])'
        text = re.sub(rx, lambda m: stems[m.group(1)], text)
    if own in renames:
        old, new = _stem(own)[:4], _stem(renames[own])[:4]
        text = re.sub(rf'(?<![\d.]){old}(?![\d])', new, text)
    return text


def _ends(text, style):
    return text.replace('\n', '\r\n') if style == 'crlf' else text


def prepare(stage, root=None, orig=None, path=None):
    """The stage as landing would copy it (T-138 A3 / A4): {'dir': folder to land and test from, 'temp': True when it is a
    temp copy (remove with cleanup()), 'renames': {staged rel: landed rel}, 'merged': [rel], 'why': {rel: why a live
    change since staging can't be merged}, 'conflicts': {rel: hunks}, 'live': {merged rel: live hash it was merged on},
    'refuse': [...], 'rewritten': [rel]}. With nothing to merge or renumber, dir is the stage itself (pre-T-138 behaviour).
    A live change is merged only when it is approved: the live file's hash equals the approval record's (path: the record,
    history\\code-approved.json by default); a file outside the fingerprint (not is_code, e.g. docs\\) needs no approval.
    Otherwise landing would approve an edit nobody approved."""
    root = root or TOOLS
    orig = orig or os.path.join(os.path.dirname(stage), 'orig')
    files = stage_files(stage)
    renames, refuse = number_migrations(files, root)
    approved = (load_approved(path) or {}).get('files') or {}
    merged, conflicts, why, live_h, texts = [], {}, {}, {}, {}
    for rel in files:
        if rel in renames:
            continue
        src, live, o = (os.path.join(b, *rel.split('/')) for b in (stage, root, orig))
        if not (os.path.exists(live) and os.path.exists(o)):
            continue
        hl = _hash_file(live)
        if hl == _hash_file(src) or hl == _hash_file(o):
            continue
        if is_code(rel) and approved.get(rel) != hl:
            why[rel] = 'live change not approved: run code approve first (or re-stage on top of it)'
            continue
        t = [_text(p) for p in (o, live, src)]
        if any(v is None for v in t):
            why[rel] = 'the file is not text, so it cannot be merged; re-stage on top of it'
            continue
        if t[1][1] == 'mixed':
            why[rel] = 'the live file mixes CRLF and LF line endings, so it is not merged; re-stage on top of it'
            continue
        out, n = merge3(t[0][0], t[1][0], t[2][0])
        if out is None:
            conflicts[rel] = n
            why[rel] = f'in the same lines as the stage ({n} overlapping hunk{"s" if n != 1 else ""}); re-stage on top of it'
            continue
        if renames and _rewrite(out, renames) != out:
            why[rel] = 'merged with a live change and names a renumbered migration; re-stage on top of it'
            continue
        texts[rel] = _ends(out, t[1][1])   # the live file's line endings
        merged.append(rel); live_h[rel] = hl
    if renames:
        for rel in files:
            if rel.endswith(TEXT_EXT) and rel not in texts and rel not in why:
                t = _text(os.path.join(stage, *rel.split('/')))
                if t is None:
                    continue
                new = _rewrite(t[0], renames, rel)
                if new != t[0]:
                    if t[1] == 'mixed':
                        refuse.append(f'{_show(rel)}: names a renumbered migration but mixes CRLF and LF; use one line ending')
                        continue
                    texts[rel] = _ends(new, t[1])
    base = dict(renames=renames, merged=merged, conflicts=conflicts, why=why, live=live_h, refuse=refuse)
    if not (renames or texts):
        return dict(base, dir=stage, temp=False, rewritten=[])
    tmp = tempfile.mkdtemp(prefix='shotokan-land-')
    dest = os.path.join(tmp, 'stage')
    for rel in files:
        to = renames.get(rel, rel)
        dst = os.path.join(dest, *to.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if rel in texts:
            with open(dst, 'w', encoding='utf-8', newline='') as f:
                f.write(texts[rel])
            shutil.copystat(os.path.join(stage, *rel.split('/')), dst)
        else:
            shutil.copy2(os.path.join(stage, *rel.split('/')), dst)
    rewritten = sorted(renames.get(r, r) for r in texts if r not in merged)
    return dict(base, dir=dest, temp=True, rewritten=rewritten)


def cleanup(prep):
    if prep and prep.get('temp'):
        shutil.rmtree(os.path.dirname(prep['dir']), ignore_errors=True)


def plan(stage, root=None, path=None, prep=None):
    """What landing would do: {'copy': [(rel, kind)], 'same': [...], 'refuse': [reasons], 'notes': [...], 'prep': ...}.
    kind: 'new', 'update' (live = orig\\), 'merge' (live changed since staging in other lines, T-138 A3). The checks, the
    compile and the tests run on prepare()'s folder: the stage merged and renumbered as it would land."""
    root = root or TOOLS
    orig = os.path.join(os.path.dirname(stage), 'orig')
    prep = prep or prepare(stage, root, orig, path)
    src_dir = prep['dir']
    back = {v: k for k, v in prep['renames'].items()}
    copy, same, refuse, notes = [], [], list(prep['refuse']), []
    files = stage_files(src_dir)
    if not files:
        refuse.append(f'the stage is empty: {stage}')
    for rel in files:
        src, live = os.path.join(src_dir, *rel.split('/')), os.path.join(root, *rel.split('/'))
        o = os.path.join(orig, *back.get(rel, rel).split('/'))
        if os.path.exists(live):
            if _hash_file(live) == _hash_file(src):
                same.append(rel); continue
            if rel in prep['merged']:
                copy.append((rel, 'merge')); continue
            if not os.path.exists(o):
                refuse.append(f'{_show(rel)}: no original in {os.path.relpath(orig, paths.HOME)} (copy the live file there when staging)')
            elif _hash_file(o) != _hash_file(live):
                why = prep['why'].get(back.get(rel, rel), 'and cannot be merged; re-stage on top of it')
                refuse.append(f'{_show(rel)}: the live file changed since staging (tools\\ differs from orig\\) {why}')
            else:
                copy.append((rel, 'update'))
        else:
            if os.path.exists(o):
                refuse.append(f'{_show(rel)}: the live file was deleted since staging (orig\\ has it, tools\\ does not)')
            else:
                copy.append((rel, 'new'))
    for old, new in sorted(prep['renames'].items()):
        notes.append(f'migration numbered: {_show(old)} lands as {_show(new)}')
    for rel in prep.get('rewritten', []):
        notes.append(f'migration references rewritten in {_show(rel)}')
    for rel, _ in copy:   # every staged .py must compile (in memory: no __pycache__ written)
        if rel.endswith('.py'):
            p = os.path.join(src_dir, *rel.split('/'))
            try:
                compile(open(p, 'rb').read(), p, 'exec', dont_inherit=True)
            except (SyntaxError, ValueError) as e:
                refuse.append(f'{_show(rel)}: does not compile ({type(e).__name__}: {e})')
    ok, text = run_tests(src_dir, root)
    if prep['temp']:   # the temp folder is gone after the land: point at the stage and the try tree instead
        text = text.replace(src_dir, stage) + ('' if ok else '; merged / numbered as landing would: py tools\\cli.py code try T-NN --test')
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
    return dict(stage=stage, copy=copy, same=same, refuse=refuse, notes=notes, prep=prep)


def land(ticket, stage=None, dry=False, note=None, root=None, path=None, sync=True):
    """`cli.py code land T-NN [--dry]`. Returns the exit code."""
    root = root or TOOLS
    stage = os.path.abspath(stage) if stage else find_stage(ticket)
    p = plan(stage, root, path)
    prep = p['prep']
    try:
        tk = ticket if ticket and re.match(r'^[Tt]-?\d+$', ticket) else None
        print(f'stage {stage}')
        for rel, kind in p['copy']:
            print(f"  {'would copy' if dry else 'copy'} {kind:6} tools\\{_show(rel)}"
                  + (' (live changed since staging in other lines: merged)' if kind == 'merge' else ''))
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
        moved = [r for r, k in p['copy'] if k == 'merge' and _hash_file(os.path.join(root, *r.split('/'))) != prep['live'].get(r)]
        if moved:
            print('refused: the live file changed again while landing: ' + ', '.join(_show(r) for r in moved) + '; run code land again')
            return 1
        for rel, _ in p['copy']:
            src, dst = os.path.join(prep['dir'], *rel.split('/')), os.path.join(root, *rel.split('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            tmp = dst + '.landing'
            shutil.copy2(src, tmp); os.replace(tmp, dst)   # a job importing right now sees the old file or the new one, never half
        rec = record('land', ticket=tk, note=note, landed=[r for r, _ in p['copy']], root=root, path=path)
        print(f"landed {len(p['copy'])} files; approved fingerprint {rec['fingerprint']} ({tk or 'no ticket'}) in {path or APPROVED}")
        try:   # T-138 A1: the ticket's try tree (code try) is done with
            from shotokan import codetry as CT
            if CT.remove_try(stage):
                print(f'removed the try tree {CT.try_dir(stage)}')
        except Exception as e:   # never fail a land over a temp folder
            print(f'try tree not removed: {e}')
        if sync:
            from shotokan import codesync as CS
            CS.sync()
        return 0
    finally:
        cleanup(prep)
