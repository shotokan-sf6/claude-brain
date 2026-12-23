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
"""
import json, os, re
import paths
from .skills import _who, leaks
from . import framedata as FD

HOME = paths.HOME
SRC = os.path.join(HOME, 'tools')
REPOS = [os.path.join(HOME, 'repos', 'tools', 'tools'), os.path.join(HOME, 'repos', 'claude-brain', 'tools')]
EXT = ('.py', '.md', '.sql', '.json', '.txt', '.ini')   # .ini: tests\pytest.ini (T-89)
SKIP_DIRS = ('__pycache__', 'batch', 'frame_data')   # batch: own README / env; frame_data: its own walk, filtered (T-118)
FRAME_DATA = 'frame_data'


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
    return anon(text)


def changed():
    """Files present in the tools repo copy (or new in the package) whose anonymized content differs."""
    out = []
    for rel in _files():
        dst = os.path.join(REPOS[0], rel)
        # new files that sync without being named: the package, the docs (2026-12-15: docs\agents.md), the test suite
        # (T-89, 2026-12-17: tests\, synthetic fixtures only), the review scripts and frame_data\ (T-118: filtered)
        new = rel.startswith(('shotokan' + os.sep, 'docs' + os.sep, 'tests' + os.sep, FRAME_DATA + os.sep)) \
            or rel.startswith(('shared_core_', 'quick_review_', 'full_review_'))
        if not os.path.exists(dst):
            if new: out.append(rel)
            continue
        a = render(rel)
        b = open(dst, encoding='utf-8').read().replace('\r\n', '\n')
        if a != b: out.append(rel)
    return sorted(out)


def sync(files=None):
    files = files or changed()
    for rel in list(files):
        out = render(rel)
        if out is None:
            print(f'not synced: {rel} (frame_data ships .json and .md only, nothing under capcom\\)'); files = [f for f in files if f != rel]; continue
        for repo in REPOS:
            dst = os.path.join(repo, rel); os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, 'w', encoding='utf-8', newline='\n').write(out)
    print(f'{len(files)} files synced to {len(REPOS)} repos')
    return files


def check():
    """Private strings left in the repo copies' tools/ (the same leak list as skills check)."""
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
    wiki = frame_data_leaks()
    print('code copies clean' if not bad else 'private strings in:\n  ' + '\n  '.join(bad))
    if wiki:
        print('wiki / FAT frame data in the repo copies (code sync strips it, T-118):\n  ' + '\n  '.join(wiki))
    return bad + wiki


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
