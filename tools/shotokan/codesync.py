"""Tool code to the repo copies (2026-12-12): the tools repo and claude-brain keep a copy of tools\\ under tools/, with the
player's details replaced. `py tools\\cli.py code changed` lists files whose content differs from the tools repo copy
(line endings ignored, after anonymizing); `code sync [FILES...]` writes the anonymized copies to both repos (all changed
files when none are named). Skills go through `skills export` instead. Commit only when asked.

Anonymizing (the same rules the earlier hand syncs used): "(<real name>, DATE)" -> "(DATE)", "<real name> DATE" -> "the player
DATE", other mentions of the real name -> "the player", the player's CFN name -> <player>, the CFN ID -> {{PLAYER_CFN_ID}},
the Windows user -> <user>. Run `code check` before committing: it greps the repo copies for any private string left.
"""
import os, re
import paths
from .skills import _who, leaks

HOME = paths.HOME
SRC = os.path.join(HOME, 'tools')
REPOS = [os.path.join(HOME, 'repos', 'tools', 'tools'), os.path.join(HOME, 'repos', 'claude-brain', 'tools')]
EXT = ('.py', '.md', '.sql', '.json', '.txt')
SKIP_DIRS = ('__pycache__', 'batch', 'frame_data')   # batch: own README / env; frame_data: synced separately when re-pulled


def anon(s):
    real, cfn, cid, user, home = _who()
    s = s.replace('\r\n', '\n')
    if real:
        s = re.sub(rf' ?\({real}, (\d{{4}}-\d\d-\d\d)\)', r' (\1)', s)
        s = re.sub(rf'{real}, (\d{{4}}-\d\d-\d\d)', r'\1', s)
        s = re.sub(rf'\b{real} (\d{{4}}-\d\d-\d\d)', r'the player \1', s)
        s = s.replace(f"{real}'s", "the player's").replace(real, 'the player')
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


def changed():
    """Files present in the tools repo copy (or new in the package) whose anonymized content differs."""
    out = []
    for rel in _files():
        dst = os.path.join(REPOS[0], rel)
        new = rel.startswith('shotokan' + os.sep) or rel.startswith(('shared_core_', 'quick_review_', 'full_review_'))
        if not os.path.exists(dst):
            if new: out.append(rel)
            continue
        a = anon(open(os.path.join(SRC, rel), encoding='utf-8').read())
        b = open(dst, encoding='utf-8').read().replace('\r\n', '\n')
        if a != b: out.append(rel)
    return sorted(out)


def sync(files=None):
    files = files or changed()
    for rel in files:
        out = anon(open(os.path.join(SRC, rel), encoding='utf-8').read())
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
    print('code copies clean' if not bad else 'private strings in:\n  ' + '\n  '.join(bad))
    return bad
