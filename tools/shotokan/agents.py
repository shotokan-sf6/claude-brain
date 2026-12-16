r"""Agent sync (2026-12-15): the SHOTOKAN agents exported to the claude-brain plugin, anonymized, and a drift / leak check.

Local agents live in .claude\agents\<name>.md (frontmatter + body; they name the player, the CFN ID, the coaching folder
and real opponents). The public copy is the claude-brain plugin's agents\ folder (repos\claude-brain\agents), which Claude
Code scans by default: a plugin agent `shotokan-reviewer` is invoked as `shotokan:shotokan-reviewer`. Plugin agents ignore
the frontmatter keys permissionMode, hooks, mcpServers and initialPrompt, so the export drops them. Every local agent must be
in SHARED or LOCAL_PREFIX; `check` flags anything unlisted, missing, behind, stale or leaked. Never copy an agent by hand.

    py tools\cli.py agents check            # exit 1 when anything is off
    py tools\cli.py agents export [--dry]   # write the plugin's copies (then commit claude-brain when asked)

Sanitizing, in order: the per-agent OVERRIDES (exact text -> hand wording, for lines a rule can't word well); dated personal
tags "(<real name>, YYYY-MM-DD)" dropped; "(e.g. obs-NNNN: ...)" examples dropped; skill-refs\<skill>\<file> -> "the <skill>
reference <file>"; LOCAL skills (skills.LOCAL, *-exdojo) dropped with their parenthetical or replaced by "a local skill";
the CFN ID -> <player CFN ID>, the in-game name -> <player>; then skills.anonymize(..., 'plugin') (real name -> "the player",
coaching folder -> %SHOTOKAN_HOME%, Windows user; pronouns left as written).
"""
import os, re, glob

import paths
from . import skills as SK

HOME = paths.HOME
SRC = os.path.join(HOME, '.claude', 'agents')
REPO = os.path.join(HOME, 'repos', 'claude-brain', 'agents')

SHARED = ['shotokan-recorder', 'shotokan-reviewer', 'shotokan-analyst', 'shotokan-engineer', 'shotokan-checker',
          'shotokan-researcher']
LOCAL_PREFIX = {'impeccable-': 'Impeccable design agents, not SHOTOKAN'}

# Frontmatter keys a plugin agent honours (Claude Code plugin docs, 2026-12-15); others are dropped from the export.
FRONTMATTER = ('name', 'description', 'model', 'effort', 'maxTurns', 'autoCompactWindow', 'tools', 'disallowedTools', 'skills',
               'memory', 'background', 'omitClaudeMd', 'isolation', 'color')

# Every sf6.db player name is a leak pattern. Names to flag that aren't in sf6.db go in shotokan.json export.private_names
# (kept out of this file: it is synced to the public repos).
# sf6.db player names that are also ordinary words in the agent text (not a leak when they appear).
NAME_OK = {'cookie'}
SERVER = r'hogberg|\bEC2\b|amazonaws|\bssh\b|\bnginx\b'

# Hand wording per agent: (exact local text, exported text). `check` flags an entry whose text is gone from the source.
OVERRIDES = {
    'shotokan-analyst': [
        ('4. Draft the matching edits to `repos\\meta-docs\\sf6-meta-description.md` (definitions and expected profile, not only '
         'numbers) and a `repos\\meta-docs\\CHANGELOG.md` entry. Copy new notes into `repos\\meta-docs\\observations\\`. '
         "Don't commit or push.",
         '4. If the workspace keeps a findings repo (a clone under `repos\\`), draft the matching edits to its description '
         'file (definitions and expected profile, not only numbers) and a CHANGELOG entry, and copy new notes into it. '
         "Don't commit or push."),
    ],
    'shotokan-engineer': [
        ('- Web code: no local Node; verify with `docker build` of the web image.',
         '- Web code (when the workspace runs the site): verify with a `docker build` of the web image.'),
        ('never touch the server.', 'never touch a server.'),
    ],
    # the player's TODO file is named after them (built from shotokan.json export.real_name, no name in this file)
    'shotokan-researcher': [(f', `TODO-{SK._who()[0].lower()}.md` and', ', the workspace TODO notes and')] if SK._who()[0] else [],
}


def _local_skills():
    """Names of every local-only skill: skills.LOCAL plus each *-exdojo skill present in .claude\\skills."""
    names = set(SK.LOCAL)
    if os.path.isdir(SK.SRC):
        names |= {x for x in os.listdir(SK.SRC) if x.endswith(SK.LOCAL_SUFFIX)}
    return sorted(names, key=len, reverse=True)


def _split(text):
    """(frontmatter lines, body) of an agent file; ([], text) without frontmatter."""
    if text.startswith('---\n'):
        end = text.find('\n---\n', 4)
        if end > 0:
            return text[4:end].split('\n'), text[end + 5:]
    return [], text


def sanitize(text, agent, used=None):
    """The exported text of one agent. `used` (a set) collects the override keys that matched."""
    real, cfn, cid, user, home = SK._who()
    s = text.replace('\r\n', '\n')
    for old, new in OVERRIDES.get(agent, []):
        if old in s:
            s = s.replace(old, new)
            if used is not None: used.add(old)
    if real:
        s = re.sub(rf' ?\({re.escape(real)}, \d{{4}}-\d\d-\d\d\)', '', s)
    s = re.sub(r' ?\(e\.g\.[^()]*\bobs-\d{4}\b[^()]*\)', '', s)
    s = re.sub(r'`skill-refs\\([\w-]+)\\([^`]+)`', r'the `\1` reference `\2`', s)
    for sk in _local_skills():
        s = re.sub(rf' ?\([^()]*\b{re.escape(sk)}\b[^()]*\)', '', s)
        s = re.sub(rf'`?\b{re.escape(sk)}\b`?', 'a local skill', s)
    if cid: s = s.replace(cid, '<player CFN ID>')
    if cfn: s = re.sub(rf'(?<![\w-]){re.escape(cfn)}\b', '<player>', s)
    s = SK.anonymize(s, 'plugin', pronouns=False)
    fm, body = _split(s)
    if fm:
        keep = [l for l in fm if l.split(':', 1)[0].strip() in FRONTMATTER]
        s = '---\n' + '\n'.join(keep) + '\n---\n' + body
    return s


def plan():
    """{agent: exported text} for every shared agent, and the override keys that matched per agent."""
    out, used = {}, {}
    for a in SHARED:
        u = used[a] = set()
        out[a] = sanitize(open(os.path.join(SRC, a + '.md'), encoding='utf-8').read(), a, u)
    return out, used


def _player_names():
    """Every player name in sf6.db (players + player_names), read-only; [] without a database."""
    try:
        from shotokan import store
        con = store.connect(readonly=True)
        rows = con.execute('SELECT name FROM players UNION SELECT name FROM player_names').fetchall()
        con.close()
    except Exception:
        return []
    own = {n.lower() for n in paths.PLAYER_NAMES}
    return [r[0] for r in rows if r[0] and len(r[0].strip()) >= 4 and r[0].lower() not in own]


def leak_patterns():
    """[(label, compiled regex)] of everything that must never reach the public copies."""
    real = SK._who()[0]
    pats = [('private string', SK.leaks()),
            ('CFN-like number', re.compile(r'(?<!\d)\d{9,10}(?!\d)')),
            ('drive path', re.compile(r'\b[A-Za-z]:[\\/]')),
            ('replay ID / set key', re.compile(r'(?<![A-Za-z0-9])(?:(?=[A-Z0-9]{0,8}\d)(?=[A-Z0-9]{0,8}[A-Z])[A-Z0-9]{9}|[A-Z0-9]{9}(?:_[A-Z0-9]{9})+)(?![A-Za-z0-9])')),
            ('review folder', re.compile(r'\b\d{4}-\d\d-\d\d_[a-z]+_\w+')),
            ('server', re.compile(SERVER, re.I)),
            ('local skill', re.compile('|'.join(rf'\b{re.escape(x)}\b' for x in _local_skills()) + rf'|[\w-]+{SK.LOCAL_SUFFIX}\b'))]
    if real:
        pats.append(('real name', re.compile(rf'\b{re.escape(real)}\b', re.I)))
    extra = list((paths.CONFIG.get('export') or {}).get('private_names') or [])
    names = sorted({n for n in extra + _player_names() if n not in NAME_OK}, key=len, reverse=True)
    if names:
        pats.append(('player name', re.compile('|'.join(rf'(?<!\w){re.escape(n)}(?!\w)' for n in names))))
    return pats


def _read(p):
    return open(p, encoding='utf-8').read().replace('\r\n', '\n') if os.path.exists(p) else None


def check(verbose=True):
    problems = []
    local = sorted(os.path.splitext(x)[0] for x in os.listdir(SRC) if x.endswith('.md'))
    for a in local:
        if a not in SHARED and not a.startswith(tuple(LOCAL_PREFIX)):
            problems.append(f'unlisted: {a} (add it to SHARED or LOCAL_PREFIX in shotokan/agents.py)')
    for a in SHARED:
        if a not in local: problems.append(f'listed but no local agent: {a}')
    want, used = plan()
    for a, olds in OVERRIDES.items():
        for old in olds:
            if a in used and old[0] not in used[a]: problems.append(f'stale override in {a}: {old[0][:70]}')
    have = sorted(os.path.splitext(x)[0] for x in os.listdir(REPO) if x.endswith('.md')) if os.path.isdir(REPO) else []
    for a in have:
        if a not in SHARED: problems.append(f'plugin: {a} in the repo but not in SHARED')
    for a, text in want.items():
        cur = _read(os.path.join(REPO, a + '.md'))
        if cur is None: problems.append(f'plugin: agents/{a}.md missing')
        elif cur != text: problems.append(f'plugin: agents/{a}.md behind the local copy')
    pats = leak_patterns()
    for p in sorted(glob.glob(os.path.join(REPO, '*.md'))):
        text = _read(p)
        fm, _ = _split(text)
        for l in fm:
            k = l.split(':', 1)[0].strip()
            if k and not l.startswith(' ') and k not in FRONTMATTER: problems.append(f'plugin: {os.path.basename(p)} frontmatter {k} (ignored by plugins)')
        for i, line in enumerate(text.split('\n'), 1):
            for label, rx in pats:
                m = rx.search(line)
                if m: problems.append(f'plugin: leak ({label}: {m.group(0)}) agents/{os.path.basename(p)}:{i}: {line.strip()[:90]}')
    if verbose: print('\n'.join(problems) or 'agents in step')
    return problems


def export(dry=False):
    n = 0
    want, _ = plan()
    for a, text in want.items():
        p = os.path.join(REPO, a + '.md')
        if _read(p) == text: continue
        n += 1; print(('would write ' if dry else 'wrote ') + os.path.relpath(p, HOME))
        if not dry:
            os.makedirs(REPO, exist_ok=True); open(p, 'w', encoding='utf-8', newline='\n').write(text)
    print(f'{n} agents {"to write" if dry else "written"}')
    return n
