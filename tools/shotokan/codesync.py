"""Tool code to the repo copies (2026-12-12): the tools repo and claude-brain keep a copy of tools\\ under tools/, with the
player's details replaced. `py tools\\cli.py code changed` lists files whose content differs from the tools repo copy
(line endings ignored, after anonymizing); `code sync [FILES...]` writes the anonymized copies to both repos (all changed
files when none are named). Skills go through `skills export` instead. Commit only when asked.

Anonymizing: the real name -> "shog" (2026-12-12), the player's CFN name -> <player>, the CFN ID -> {{PLAYER_CFN_ID}},
the Windows user -> <user>. Run `code check` before committing: it greps the repo copies for any private string left.

Frame data (T-118, shog 2026-12-17): frame_data\\ goes out through shotokan\\framedata.py. Character files ship with our
own fields only (measured reach and cancel, hand marks, aliases); the wiki's and FAT's values (block_adv, frames, hit,
stand, invuln, invuln_moves) stay in the local copy the analyzer reads. Boxes, projectile speeds, the measured startup and
README.md ship whole. `code check` also flags a repo frame_data file that still holds an internal field.

Local only (T-207, 2026-12-24): a file with LOCAL_MARK in its first lines is a private add-on. `code sync` never writes it, and
`code check` looks for it in every file of every repo folder (repos\\*, Docker\\*), .lua included.
Imports (T-302, 2026-12-29): a new script directly in tools\\ ships by itself when a file that ships imports it (denjin_charge.py was left out
for three days, and the analyzer couldn't start in the public copies). `code check` names every import of our own a repo copy can't find.
Copied by hand: `code sync` carries neither tools\\batch\\ nor the game scripts (.lua), so `code check` compares those copies with ours.
"""
import ast, json, os, re
import paths
from .skills import _who, leaks
from . import framedata as FD

HOME = paths.HOME
SRC = os.path.join(HOME, 'tools')
REPOS = [os.path.join(HOME, 'repos', 'tools', 'tools'), os.path.join(HOME, 'repos', 'claude-brain', 'tools')]
EXT = ('.py', '.md', '.sql', '.json', '.txt', '.ini')   # .ini: tests\pytest.ini (T-89)
SKIP_DIRS = ('__pycache__', 'batch', 'frame_data')   # batch: own README / env; frame_data: its own walk, filtered (T-118)
FRAME_DATA = 'frame_data'
LOCAL_MARK = 'SHOTOKAN-' + 'LOCAL-ONLY'             # in two parts, so this file doesn't carry it
SKIP_REPO_DIRS = ('.git', 'node_modules', '__pycache__', '.venv')


def anon(s):
    real, cfn, cid, user, home = _who()
    s = s.replace('\r\n', '\n')
    if real:   # the real name becomes "shog" in the public copies (shog, 2026-12-12)
        s = re.sub(rf'\b{real}\b', 'shog', s)
    if cfn:
        s = s.replace(f'coach {cfn}', 'coach <player>').replace(cfn, '<player>')
    if cid: s = s.replace(cid, '{{PLAYER_CFN_ID}}')
    if user: s = s.replace(user, '<user>')
    return s


def _files():
    for root, dirs, files in os.walk(SRC):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.endswith(EXT): yield os.path.relpath(os.path.join(root, f), SRC)
    yield from _frame_data_files()


def _frame_data_files():
    """frame_data\\ files that ship (framedata.public_text decides by name: .json and .md; backups never)."""
    d = os.path.join(SRC, FRAME_DATA)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if os.path.isfile(os.path.join(d, f)) and FD.ships(f):
                yield os.path.join(FRAME_DATA, f)


def _is_frame_data(rel):
    return rel.replace('\\', '/').split('/')[0] == FRAME_DATA


def render(rel):
    """The text tools\\<rel> ships as in the repo copies: anonymized, and for frame_data\\ our own fields only (T-118).
    None when the file doesn't ship (a frame_data backup or another type)."""
    text = open(os.path.join(SRC, rel), encoding='utf-8').read()
    if _is_frame_data(rel):
        text = FD.public_text(os.path.relpath(rel, FRAME_DATA), text)   # the path inside frame_data\ (capcom\ never ships, T-186)
        if text is None: return None
    return None if LOCAL_MARK in text[:1000] else anon(text)


def _imports(path):
    """The top-level module names a .py file imports, wherever in the file; nothing for a file that can't be read as Python."""
    try: tree = ast.parse(open(path, encoding='utf-8').read())
    except (OSError, SyntaxError, ValueError): return set()
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import): out |= {a.name.split('.')[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and not n.level and n.module: out.add(n.module.split('.')[0])
    return out


def _ours():
    """{module name: file} of the scripts directly in tools\\."""
    return {f[:-3]: f for f in os.listdir(SRC) if f.endswith('.py') and os.path.isfile(os.path.join(SRC, f))}


def _needed(shipped):
    """The scripts directly in tools\\ that the shipped files import, also through one another."""
    ours, need, todo = _ours(), set(), [r for r in shipped if r.endswith('.py')]
    while todo:
        for m in _imports(os.path.join(SRC, todo.pop())):
            f = ours.get(m)
            if f and f not in need: need.add(f); todo.append(f)
    return need


def missing_modules(repos=None):
    """['<file>: imports <module>.py, which isn't there'] for the repo copies: our own scripts only, a private add-on's too (it can't ship)."""
    ours, out = _ours(), []
    for repo in repos or REPOS:
        for root, dirs, files in os.walk(repo):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in sorted(files):
                if not f.endswith('.py'): continue
                p = os.path.join(root, f)
                out += [f"{p}: imports {m}.py, which isn't there" for m in sorted(_imports(p))
                        if m in ours and not os.path.exists(os.path.join(repo, ours[m])) and not os.path.exists(os.path.join(root, ours[m]))]
    return out


def changed():
    """Files present in the tools repo copy (or new in the package) whose anonymized content differs."""
    out, left = [], []
    for rel in _files():
        dst = os.path.join(REPOS[0], rel)
        # new files that sync without being named: the package, the docs (2026-12-15: docs\agents.md), the test suite
        # (T-89, 2026-12-17: tests\, synthetic fixtures only), the review scripts and frame_data\ (T-118: filtered)
        new = rel.startswith(('shotokan' + os.sep, 'docs' + os.sep, 'tests' + os.sep, FRAME_DATA + os.sep)) \
            or rel.startswith(('shared_core_', 'quick_review_', 'full_review_'))
        if not os.path.exists(dst):
            if not new: left.append(rel)
            elif render(rel) is not None: out.append(rel)
            continue
        a = render(rel)
        if a is None: continue                        # a private add-on's file (LOCAL_MARK): check() lists the copy
        b = open(dst, encoding='utf-8').read().replace('\r\n', '\n')
        if a != b: out.append(rel)
    # a new script directly in tools\ that something shipped imports (T-302)
    need = _needed([r for r in _files() if r in out or os.path.exists(os.path.join(REPOS[0], r))]) if left else set()
    return sorted(out + [r for r in left if r in need and render(r) is not None])


def sync(files=None):
    files = files or changed()
    for rel in list(files):
        out = render(rel)
        if out is None:
            print(f'not synced: {rel} (frame_data ships .json and .md only, nothing under capcom\\; a private add-on never ships)'); files = [f for f in files if f != rel]; continue
        for repo in REPOS:
            dst = os.path.join(repo, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, 'w', encoding='utf-8', newline='\n').write(out)
    print(f'{len(files)} files synced to {len(REPOS)} repos')
    return files


def private_strings():
    """Files of the repo copies' tools/ with a private string (the same leak list as skills check)."""
    rx, bad = leaks(), []
    for repo in REPOS:
        for root, dirs, files in os.walk(repo):
            dirs[:] = [d for d in dirs if d != '__pycache__']
            for f in files:
                if not f.endswith(EXT): continue
                p = os.path.join(root, f)
                try: t = open(p, encoding='utf-8').read()
                except (OSError, UnicodeDecodeError): continue
                if rx.search(t): bad.append(p)
    return bad


CHECKS = (                                            # heading, what finds the problems; `code ship` lists them the same way
    ('private strings in the code copies', lambda: private_strings()),
    ('wiki / FAT frame data in the repo copies (code sync strips it, T-118)', lambda: frame_data_leaks()),
    ('imports a script the repo copy doesn\'t have (run code sync, T-302)', lambda: missing_modules()),
    ('files of a private add-on in a repo folder (delete them there, they never ship, T-207)', lambda: local_only()),
    ('copied by hand and different from ours (look which one is newer, then copy that one, T-207)', lambda: hand_copies()[0]))


def check():
    """Everything CHECKS finds, printed by heading; notes don't count."""
    out = []
    for name, find in CHECKS:
        bad = find(); out += bad
        if bad: print(f'{name}:\n  ' + '\n  '.join(bad))
    if not out: print('code copies clean')
    notes = hand_copies()[1]
    if notes: print('notes on the copies made by hand:\n  ' + '\n  '.join(notes))
    return out


def clones(home=None):
    """Every checkout beside the workspace: repos\\* and Docker\\*."""
    out = []
    for d in ('repos', 'Docker'):
        d = os.path.join(home or HOME, d)
        out += [os.path.join(d, n) for n in sorted(os.listdir(d)) if os.path.isdir(os.path.join(d, n))] if os.path.isdir(d) else []
    return out


def local_only(roots=None):
    """Files of any kind in the repo folders whose first lines carry LOCAL_MARK."""
    out, mark = [], LOCAL_MARK.encode()
    for repo in clones() if roots is None else roots:
        for root, dirs, files in os.walk(repo):
            dirs[:] = [d for d in dirs if d not in SKIP_REPO_DIRS]
            for f in files:
                p = os.path.join(root, f)
                try:
                    with open(p, 'rb') as h: head = h.read(1000)
                except OSError: continue
                if mark in head: out.append(p)
    return out


def hand_copies(repos=None, src=None):
    """(different, notes): the copies `code sync` doesn't carry, compared with ours without line endings, as they are or anonymized.
    The scripts in <repo>\\batch\\ or <repo>\\tools\\batch\\ and in <repo>\\autorun\\ or <repo>\\mods\\autorun\\. Only notes: a README (the plugin's says
    less) and a batch script the repo doesn't have."""
    src, different, notes = src or SRC, [], []
    read = lambda p: open(p, encoding='utf-8').read().replace('\r\n', '\n')
    for repo in clones() if repos is None else repos:
        for sub, live, ext in (('batch', ('batch',), ('.py', '.md')), ('tools/batch', ('batch',), ('.py', '.md')),
                               ('autorun', ('', 'batch'), ('.lua',)), ('mods/autorun', ('', 'batch'), ('.lua',))):
            d = os.path.join(repo, *sub.split('/'))
            if not os.path.isdir(d): continue
            there = sorted(f for f in os.listdir(d) if f.endswith(ext))
            for f in there:
                ours = next((p for p in (os.path.join(src, x, f) for x in live) if os.path.isfile(p)), None)
                if ours is None: continue
                a, b = read(ours), read(os.path.join(d, f))
                if b in (a, anon(a)): continue
                if f.endswith('.md'): notes.append(f'{os.path.join(d, f)}: different, may be on purpose')
                else: different.append(os.path.join(d, f))
            if 'batch' in sub and any(f.endswith('.py') for f in there):
                notes += [f'{d}: has no {f}' for f in sorted(os.listdir(os.path.join(src, 'batch'))) if f.endswith('.py') and f not in there]
    return different, notes


def frame_data_leaks(repos=None):
    """['<file>: <keys>'] for repo copies of frame_data character files that still hold internal fields (T-118)."""
    out = []
    for repo in repos or REPOS:
        d = os.path.join(repo, FRAME_DATA)
        if not os.path.isdir(d): continue
        for f in sorted(os.listdir(d)):
            if not FD.is_character_file(f): continue
            p = os.path.join(d, f)
            try: bad = FD.internal_keys(json.load(open(p, encoding='utf-8')))
            except (OSError, ValueError): bad = ['unreadable']
            if bad: out.append(f"{p}: {', '.join(bad)}")
    return out
