r"""Try trees and the stage list (T-138 A1 / A8, shog 2026-12-18; the agent workflow audit).

Try trees (A1). Engineers test a stage on a copy of tools\ with the stage laid over it. Built by hand, each copy was a
full ~50 MB tree (12 of them, ~560 MB, on 2026-12-20). `code try T-NN` builds it once, the way landing would leave tools\:
  work\_try-base\tools    one shared copy of tools\ (code and data; not __pycache__, backup\, _-prefixed folders, *.bak*,
                          *.log, .env: testing.py's overlay rule). Refreshed from tools\ at every `code try`: files whose
                          size or time differ are rewritten in place (so every try tree linked to them sees the new
                          content), files gone from tools\ are removed.
  work\<ticket>\try\tools  hardlinks to the base for every unchanged file; real copies only for the stage's files, after
                          codegate.prepare() (merged with live changes, migrations numbered: A3 / A4). A file system that
                          can't hardlink gets copies. Marked by try\.shotokan-try.json.
Live tools\ is never hardlinked: a writer that rewrites a data file in place (combo_library.py writes combos\*.json with
open('w')) and runs from a try tree changes the shared base, never tools\; the next `code try` puts the base right again.
Running such a writer from a try tree still changes the other tickets' try trees until then: run writers on a scratch copy.
`code try T-NN --test [-k EXPR]` runs the suite in the try tree. A successful `code land` deletes the ticket's try tree
(only one `code try` built). `code clean [--days N] [--dry]` removes the marked try trees of landed stages last used N
days ago or more (default 3; last use = the marker's time, rewritten by every `code try`), never an open or drifted
stage's and never a folder without the marker (hand-built copies are listed, for deleting by hand), and the base once no try tree is left.

The stage list (A8). `code stages [--archive] [--days N]` lists every work\<folder>\stage:
  landed    the approval record (history\code-approved.json) has a land for the folder's ticket and no staged file changed
            after it, or every staged file equals tools\
  open      not landed; tools\ still matches orig\ for every staged file
  drifted   not landed; a live file changed since staging: "mergeable" when code land would merge it (A3), else "conflict"
--archive moves stage\ and orig\ of stages landed over N days ago (default 7) into work\<folder>\stage-archive.zip.

  try_dir(stage) / build(ticket, ...) / remove_try(stage) / clean(...) / stages(...) / archive(...)
"""
import datetime, json, os, re, shutil, stat, time, zipfile

import paths
from . import codegate as CG

WORK = CG.WORK
BASE = '_try-base'
MARK = '.shotokan-try.json'
CLEAN_DAYS = 3
ARCHIVE_DAYS = 7
SKIP_DIRS = {'__pycache__', 'backup', '.git', '.pytest_cache'}
SKIP_FILE = re.compile(r'\.bak|^_bak|\.log$|^\.env$|\.pyc$', re.I)   # testing.py's overlay rule


def try_dir(stage):
    return os.path.join(os.path.dirname(os.path.abspath(stage)), 'try')


def _walk(root):
    """{rel with '/': full path} of the files a try tree carries (testing.py's overlay rule)."""
    out = {}
    for d, dirs, files in os.walk(root):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith('_'))
        for f in files:
            if not SKIP_FILE.search(f):
                p = os.path.join(d, f)
                out[os.path.relpath(p, root).replace('\\', '/')] = p
    return out


def _onerror(fn, p, exc):
    try:
        os.chmod(p, stat.S_IWRITE)
        fn(p)
    except OSError:
        pass


def _rmtree(p):
    if os.path.isdir(p):
        shutil.rmtree(p, onerror=_onerror)


def _write_in_place(src, dst):
    """Copy src over dst keeping dst's file (its hardlinks see the new content)."""
    with open(src, 'rb') as a, open(dst, 'r+b' if os.path.exists(dst) else 'wb') as b:
        shutil.copyfileobj(a, b, 1 << 20)
        b.truncate()
    st = os.stat(src)
    os.utime(dst, (st.st_atime, st.st_mtime))


def refresh_base(root=None, work=None):
    """work\\_try-base\\tools brought up to date with tools\\. Returns (base, {'copied': n, 'removed': n, 'kept': n})."""
    root, work = root or CG.TOOLS, work or WORK
    base = os.path.join(work, BASE, 'tools')
    src, have = _walk(root), _walk(base) if os.path.isdir(base) else {}
    n = dict(copied=0, removed=0, kept=0)
    for rel, p in src.items():
        dst = os.path.join(base, *rel.split('/'))
        s = os.stat(p)
        if rel in have:
            d = os.stat(dst)
            if d.st_size == s.st_size and int(d.st_mtime) == int(s.st_mtime):
                n['kept'] += 1; continue
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            _write_in_place(p, dst)
        except PermissionError:   # open in a running test: replace it (that tree keeps the old file until its next try)
            tmp = dst + '.try-new'
            shutil.copy2(p, tmp); os.replace(tmp, dst)
        n['copied'] += 1
    for rel in set(have) - set(src):
        try:
            os.remove(os.path.join(base, *rel.split('/'))); n['removed'] += 1
        except OSError:
            pass
    return base, n


def _same(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _link(src, dst):
    """Hardlink dst to src (a copy where the file system can't). True when linked."""
    if os.path.lexists(dst):
        os.chmod(dst, stat.S_IWRITE); os.remove(dst)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
        return True
    except OSError:
        shutil.copy2(src, dst)
        return False


def build(ticket=None, stage=None, root=None, work=None, path=None):
    """`code try T-NN`: build or refresh the ticket's try tree. Returns a summary dict (dir, linked, copied, staged, ...)."""
    root, work = root or CG.TOOLS, work or WORK
    stage = os.path.abspath(stage) if stage else CG.find_stage(ticket)
    base, nb = refresh_base(root, work)
    prep = CG.prepare(stage, root, path=path)
    try:
        dest = os.path.join(try_dir(stage), 'tools')
        if os.path.isdir(dest) and not os.path.exists(os.path.join(try_dir(stage), MARK)):
            _rmtree(try_dir(stage))   # a hand-built try tree: replaced
        staged = {rel: os.path.join(prep['dir'], *rel.split('/')) for rel in CG.stage_files(prep['dir'])}
        want = _walk(base)
        have = _walk(dest) if os.path.isdir(dest) else {}
        linked = copied = fallback = 0
        for rel, p in want.items():
            if rel in staged:
                continue
            dst = os.path.join(dest, *rel.split('/'))
            if rel in have and _same(p, dst):
                linked += 1; continue
            if _link(p, dst):
                linked += 1
            else:
                fallback += 1
        for rel, p in staged.items():
            dst = os.path.join(dest, *rel.split('/'))
            if os.path.lexists(dst):
                os.chmod(dst, stat.S_IWRITE); os.remove(dst)   # never write a stage file through a link to the base
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(p, dst); copied += 1
        gone = 0
        for rel in set(have) - set(want) - set(staged):
            os.remove(os.path.join(dest, *rel.split('/'))); gone += 1
        own = sum(os.path.getsize(os.path.join(dest, *r.split('/'))) for r in staged)
        info = dict(ticket=ticket, stage=stage, built=datetime.datetime.now().isoformat(timespec='seconds'),
                    renames=prep['renames'], merged=prep['merged'], why=prep['why'])
        with open(os.path.join(try_dir(stage), MARK), 'w', encoding='utf-8') as f:
            json.dump(info, f, indent=1)
        return dict(info, dir=dest, base=base, base_refresh=nb, linked=linked, copied=copied, link_fallback=fallback,
                    removed=gone, own_bytes=own)
    finally:
        CG.cleanup(prep)


def describe_build(r):
    lines = [f"try tree {r['dir']}",
             f"  {r['linked']} files hardlinked to the shared base {r['base']} (refreshed: {r['base_refresh']['copied']} copied,"
             f" {r['base_refresh']['removed']} removed), {r['copied']} stage files copied ({r['own_bytes'] / 1e6:.1f} MB of its own)"]
    if r['link_fallback']:
        lines.append(f"  {r['link_fallback']} files copied: the file system refused a hardlink")
    for o, n in sorted(r['renames'].items()):
        lines.append(f'  migration numbered: {CG._show(o)} -> {CG._show(n)}')
    for rel in r['merged']:
        lines.append(f'  merged with a live change: {CG._show(rel)}')
    for rel, why in sorted(r['why'].items()):
        lines.append(f'  NOT MERGED: {CG._show(rel)} changed live since staging, {why}; the stage file is used as is and '
                     f'code land will refuse it')
    lines.append('  test it: py tools\\cli.py code try T-NN --test   (code land deletes this tree; code clean removes old ones)')
    return '\n'.join(lines)


def remove_try(stage):
    """Delete the stage's try tree if `code try` built it (the marker). True when removed."""
    d = try_dir(stage)
    if os.path.exists(os.path.join(d, MARK)):
        _rmtree(d)
        return True
    return False


def _size(d):
    """(bytes of files with no other hardlink, bytes in all) under d."""
    own = total = 0
    for dd, _, files in os.walk(d):
        for f in files:
            try:
                s = os.stat(os.path.join(dd, f))
            except OSError:
                continue
            total += s.st_size
            if s.st_nlink <= 1:
                own += s.st_size
    return own, total


def last_use_days(d, now=None):
    """Days since the try tree's last use: its marker's time (every `code try`, with or without --test, rewrites it)."""
    return ((now or time.time()) - os.path.getmtime(os.path.join(d, MARK))) / 86400


def clean(days=CLEAN_DAYS, dry=False, work=None, path=None, root=None):
    """`code clean`: remove try trees that `code try` built (the marker) whose stage has landed (or was archived) and that
    were last used `days` or more ago. Never an open or drifted stage's tree, never a folder without the marker (a
    hand-built copy: listed, deleted by hand). The shared base goes once no marked tree is left.
    Returns (removed [(dir, why, own bytes)], untouched [(dir, why, own bytes)])."""
    work = work or WORK
    status = {os.path.basename(s['folder']): s['status'] for s in stages(work=work, path=path, root=root)}
    out, untouched = [], []
    for name in sorted(os.listdir(work)) if os.path.isdir(work) else []:
        d = os.path.join(work, name, 'try')
        if name == BASE or not os.path.isdir(d):
            continue
        if not os.path.exists(os.path.join(d, MARK)):
            untouched.append((d, 'no code try marker (hand-built): not touched, delete it by hand', _size(d)[0])); continue
        st = status.get(name) or ('landed' if os.path.exists(os.path.join(work, name, 'stage-archive.zip')) else 'no stage')
        age = last_use_days(d)
        if st != 'landed':
            untouched.append((d, f'stage {st}: kept', _size(d)[0])); continue
        if age < days:
            untouched.append((d, f'stage landed, last used {age:.1f} days ago: kept until {days} days', _size(d)[0])); continue
        out.append((d, f'stage landed, last used {age:.0f} days ago', _size(d)[0]))
        if not dry:
            _rmtree(d)
    base = os.path.join(work, BASE)
    gone = {o[0] for o in out}
    left = [n for n in os.listdir(work) if n != BASE and os.path.exists(os.path.join(work, n, 'try', MARK))
            and os.path.join(work, n, 'try') not in gone] if os.path.isdir(work) else []
    if os.path.isdir(base) and not left:
        out.append((base, 'no try tree left', _size(base)[0]))
        if not dry:
            _rmtree(base)
    return out, untouched


# ---- the stage list (A8) ---------------------------------------------------------------------------------------------------

def folder_tickets(name):
    """Ticket numbers named by a work folder: t80-t83 -> [80, 83], t-80-x -> [80], t66-ch-confirm -> [66]."""
    return [int(m) for m in re.findall(r'(?:^|[-_])t-?0*(\d+)(?=$|[-_])', name, re.I)]


def ticket_dir(ticket, work=None):
    """work\\<folder> named for the ticket (with or without a stage). One match, else SystemExit."""
    work = work or WORK
    m = re.search(r'(\d+)', ticket or '')
    if not m:
        raise SystemExit(f'not a ticket: {ticket} (T-NN)')
    n = int(m.group(1))
    found = [os.path.join(work, d) for d in sorted(os.listdir(work)) if os.path.isdir(os.path.join(work, d)) and n in folder_tickets(d)] \
        if os.path.isdir(work) else []
    if len(found) != 1:
        raise SystemExit(f'{"no" if not found else "more than one"} work folder for {ticket}' + (': ' + ', '.join(found) if found else ''))
    return found[0]


def lands(path=None):
    """{ticket number: newest land / approve time (datetime)} from the approval record's history."""
    rec = CG.load_approved(path) or {}
    out = {}
    for e in (rec.get('history') or []):
        m = re.match(r'^[Tt]-?(\d+)$', e.get('ticket') or '')
        if m and e.get('how') in ('land', 'approve'):   # a coordinator approve for a ticket counts as its landing
            t = datetime.datetime.strptime(e['at'], '%Y-%m-%d %H:%M:%S')
            n = int(m.group(1))
            out[n] = max(out.get(n, t), t)
    return out


def _classify(stage, root, landed_at, path=None):
    files = CG.stage_files(stage)
    orig = os.path.join(os.path.dirname(stage), 'orig')
    if not files:
        return 'empty', '', None
    eq = [os.path.exists(os.path.join(root, *r.split('/'))) and CG._hash_file(os.path.join(root, *r.split('/'))) == CG._hash_file(os.path.join(stage, *r.split('/')))
          for r in files]
    newest = max(os.path.getmtime(os.path.join(stage, *r.split('/'))) for r in files)
    if landed_at and newest <= landed_at.timestamp() + 60:
        return 'landed', f'landed {landed_at:%Y-%m-%d %H:%M}', landed_at
    if all(eq):
        return 'landed', 'every staged file equals tools\\' + (f' (last land {landed_at:%Y-%m-%d %H:%M})' if landed_at else ''), landed_at
    drift = []
    for r, same in zip(files, eq):
        live, o = os.path.join(root, *r.split('/')), os.path.join(orig, *r.split('/'))
        if same:
            continue
        if os.path.exists(live) != os.path.exists(o) or (os.path.exists(o) and CG._hash_file(o) != CG._hash_file(live)):
            drift.append(r)
    if not drift:
        note = f'{len(files)} files' + (f'; staged again after the land of {landed_at:%Y-%m-%d %H:%M}' if landed_at else '')
        return 'open', note, None
    prep = CG.prepare(stage, root, orig, path)
    try:
        bad = [r for r in drift if r not in prep['merged']]
    finally:
        CG.cleanup(prep)
    kind = 'conflict' if bad else 'mergeable'
    return 'drifted', f"{kind}: {', '.join(CG._show(r) for r in (bad or drift)[:4])}" + (f' (+{len(bad or drift) - 4})' if len(bad or drift) > 4 else ''), None


def stages(work=None, path=None, root=None):
    """[{'folder', 'stage', 'status', 'note', 'landed_at'}] for every work\\<folder>\\stage, sorted by folder."""
    work, root = work or WORK, root or CG.TOOLS
    ls = lands(path)
    out = []
    for name in sorted(os.listdir(work)) if os.path.isdir(work) else []:
        st = os.path.join(work, name, 'stage')
        if not os.path.isdir(st):
            continue
        at = max((ls[n] for n in folder_tickets(name) if n in ls), default=None)
        status, note, landed_at = _classify(st, root, at, path)
        out.append(dict(folder=os.path.join(work, name), stage=st, status=status, note=note, landed_at=landed_at))
    return out


def archive(rows, days=ARCHIVE_DAYS, dry=False, now=None):
    """Move stage\\ and orig\\ of stages landed over `days` ago into <folder>\\stage-archive.zip. Returns the folders."""
    now = now or datetime.datetime.now()
    done = []
    for r in rows:
        if r['status'] != 'landed' or not r['landed_at'] or (now - r['landed_at']).days < days:
            continue
        done.append(r['folder'])
        if dry:
            continue
        z = os.path.join(r['folder'], 'stage-archive.zip')
        with zipfile.ZipFile(z, 'a', zipfile.ZIP_DEFLATED) as zf:
            for sub in ('stage', 'orig'):
                d = os.path.join(r['folder'], sub)
                for dd, dirs, files in os.walk(d):
                    dirs[:] = [x for x in dirs if x != '__pycache__']
                    for f in files:
                        p = os.path.join(dd, f)
                        zf.write(p, os.path.relpath(p, r['folder']))
        for sub in ('stage', 'orig'):
            _rmtree(os.path.join(r['folder'], sub))
    return done


def describe_stages(rows):
    lines = [f"{'folder':24} {'status':8}  note"]
    lines += [f"{os.path.basename(r['folder']):24} {r['status']:8}  {r['note']}" for r in rows]
    n = {k: sum(1 for r in rows if r['status'] == k) for k in ('landed', 'open', 'drifted')}
    lines.append(f"{len(rows)} stages: {n['landed']} landed, {n['open']} open, {n['drifted']} drifted")
    return '\n'.join(lines)
