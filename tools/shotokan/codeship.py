r"""Ship landed work to the repos: `code ship` (T-138 A6, shog 2026-12-18). Push stays manual.

Each ticket's engineer writes work\<ticket>\changelog.md with up to three sections, one bullet per change:
  ## tools           -> the tools repo's CHANGELOG.md      (repos\tools)
  ## claude-brain    -> the plugin's CHANGELOG.md          (repos\claude-brain; bumps .claude-plugin\plugin.json)
  ## web             -> the web repo's CHANGELOG.md        (Docker\web, paths.WEB)
Other headings (a "# T-146 changelog lines" title) are ignored, as are bullets that say there is nothing ("No change ...",
"None", "Nothing ..."). A bullet's indented lines (sub-bullets) stay with it.

`code ship [--title T] [--commit] [--trailer-file F]` gathers the pending entries: the changelog.md of every work folder
whose ticket has landed (a land or a ticketed approve in history\code-approved.json) and that has not shipped yet
(history\code-ship.json records, per folder, the hash of its shipped text and each repo it shipped to, saved right after
each repo's commit, so a run that stops halfway ships only the rest next time; for a folder it has no record of, a repo section whose
ticket already appears in that repo's CHANGELOG.md counts as shipped, so the first run doesn't repeat what was committed by
hand). Bullets are anonymized like the code copies (codesync.anon) and get "(T-NN)" when they don't name their ticket.
Then the checks, all of which must pass before anything is written:
  - code copies clean and in step (codesync.check, codesync.changed: run `code sync` first)
  - skills in step, agents in step (skills.check, agents.check)
  - the leak scan (skills.leaks) over the new entries, the commit title and trailer, and every changed file in the three
    repos (git status); a changed file that isn't text (TEXT_EXT) refuses, since `git add -A` would commit it unread
Without --commit it only prints the plan (dry run). With --commit it writes the CHANGELOG sections (tools and web:
"## <date> (<title>)"; claude-brain: "## <new version> (<date>, <title>)"), bumps the plugin's patch version when
claude-brain gets a commit (entries, or bundled tools changed: a dirty tree; then a line names the tickets), and commits
each repo with changes (`git add -A`, message: the title, then the trailer). The trailer comes from --trailer-file, else
"trailer" in history\code-ship.json (`code ship --set-trailer-file F` stores it); none: refused. Nothing is pushed: it
prints the push commands for when shog says go.
"""
import datetime, hashlib, json, os, re, subprocess

import paths
from . import codegate as CG
from . import codetry as CT

STATE = os.path.join(paths.HOME, 'history', 'code-ship.json')
SECTIONS = ('tools', 'claude-brain', 'web')
NOTHING = re.compile(r'^\(?\s*(no change|no changes|none|nothing|n/a)\b', re.I)   # also "(none; ...)"
# the text types the three repos hold (2026-12-20: git ls-files); anything else (.png, .woff2, a .db) refuses code ship
TEXT_EXT = ('.py', '.md', '.sql', '.json', '.txt', '.ini', '.js', '.ts', '.tsx', '.svelte', '.html', '.css', '.svg', '.yml',
            '.yaml', '.toml', '.sh', '.lua', '.example', '.service', '.gitignore', '.gitattributes', '.dockerignore',
            '.Dockerfile', 'Dockerfile', 'LICENSE')


def default_repos():
    return {'tools': os.path.join(paths.HOME, 'repos', 'tools'), 'claude-brain': os.path.join(paths.HOME, 'repos', 'claude-brain'),
            'web': paths.WEB}


def _section(head):
    h = head.strip().lower()
    if 'claude-brain' in h or h.startswith(('brain', 'plugin')):
        return 'claude-brain'
    if h.startswith('tools'):
        return 'tools'
    if h.startswith('web'):
        return 'web'
    return None


def parse(text):
    """{'tools': [bullet], 'claude-brain': [...], 'web': [...]} from a changelog.md (bullets without the leading '- ')."""
    out, cur = {k: [] for k in SECTIONS}, None
    for line in text.replace('\r\n', '\n').split('\n'):
        m = re.match(r'^(#{1,6})\s+(.*)$', line)
        if m:
            cur = _section(m.group(2)) if len(m.group(1)) == 2 else None
            continue
        if cur is None or not line.strip():
            continue
        b = re.match(r'^[-*]\s+(.*)$', line)
        if b:
            out[cur].append(b.group(1).rstrip())
        elif line[:1].isspace() and out[cur]:
            out[cur][-1] += '\n' + line.rstrip()
        else:
            out[cur].append(line.strip())
    return {k: [x for x in v if not NOTHING.match(x)] for k, v in out.items()}


def load_state(path=None):
    try:
        return json.load(open(path or STATE, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def save_state(st, path=None):
    path = path or STATE
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(st, f, indent=1)
    os.replace(path + '.tmp', path)


def _hash(sections):
    return hashlib.blake2b(json.dumps(sections, sort_keys=True).encode(), digest_size=12).hexdigest()


def _changelog(repo):
    p = os.path.join(repo, 'CHANGELOG.md')
    return open(p, encoding='utf-8').read() if os.path.exists(p) else ''


def _done(rec, h):
    """The repos a folder's changelog.md (hash h) already shipped to: none when the text changed since."""
    return set((rec or {}).get('repos') or {}) if rec and rec.get('hash') == h else set()


def pending(work=None, path=None, state=None, repos=None):
    """[{'folder', 'name', 'tickets': ['T-146'], 'sections': {repo: [bullets]}, 'hash'}] of landed changelog.md files
    with something not shipped yet. Shipped is per repo (history\\code-ship.json: shipped[folder] = {hash, repos: {repo:
    {sha, at}}}), so a run that stopped after one repo's commit ships only the rest the next time."""
    work, repos = work or CG.WORK, repos or default_repos()
    st = state if state is not None else load_state()
    shipped = st.get('shipped') or {}
    ls = CT.lands(path)
    logs = {k: _changelog(r) for k, r in repos.items()}
    out = []
    for name in sorted(os.listdir(work)) if os.path.isdir(work) else []:
        p = os.path.join(work, name, 'changelog.md')
        nums = CT.folder_tickets(name)
        if not os.path.exists(p) or not any(n in ls for n in nums):
            continue
        secs = parse(open(p, encoding='utf-8').read())
        h = _hash(secs)
        rec = shipped.get(name)
        done = _done(rec, h)
        if rec and rec.get('hash') == h and all(k in done for k in SECTIONS):
            continue
        tks = [f'T-{n}' for n in nums]
        keep = {}
        for k, bullets in secs.items():
            if not bullets or k in done:
                continue
            if rec is None and any(re.search(rf'\b{t}\b', logs.get(k, '')) for t in tks):
                continue   # no record: the ticket is already in that repo's CHANGELOG (committed before code ship)
            new = [b for b in bullets if b not in logs.get(k, '')]
            if new:
                keep[k] = new
        out.append(dict(folder=os.path.join(work, name), name=name, tickets=tks, sections=keep, hash=h))
    return out


def entries(items):
    """{repo: [bullet text]} with each bullet anonymized and naming its ticket."""
    from . import codesync as CS
    out = {k: [] for k in SECTIONS}
    for it in items:
        for k, bullets in it['sections'].items():
            for b in bullets:
                b = CS.anon(b)
                if not any(re.search(rf'\b{t}\b', b) for t in it['tickets']) and it['tickets']:
                    first, _, more = b.partition('\n')
                    b = first + f" ({it['tickets'][0]})" + ('\n' + more if more else '')
                out[k].append(b)
    return out


def _git(repo, *args, check=True):
    r = subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} in {repo}: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout


def dirty(repo):
    """[paths] git status lists in repo (relative)."""
    out = _git(repo, 'status', '--porcelain', '-uall')
    return [ln[3:].strip().strip('"').split(' -> ')[-1] for ln in out.splitlines() if ln.strip()]


def leak_scan(repos, texts):
    """['<where>: <line>'] for private strings in the new entries and the repos' changed text files."""
    from .skills import leaks
    rx, out = leaks(), []
    for k, lines in texts.items():
        for b in lines:
            if rx.search(b):
                out.append(f'{k} CHANGELOG entry: {b[:90]}')
    for k, repo in repos.items():
        if not os.path.exists(os.path.join(repo, '.git')):
            continue
        for rel in dirty(repo):
            p = os.path.join(repo, rel)
            if not (os.path.isfile(p) and p.endswith(TEXT_EXT)):
                continue
            try:
                for i, line in enumerate(open(p, encoding='utf-8'), 1):
                    if rx.search(line):
                        out.append(f'{k}: {rel}:{i}: {line.strip()[:90]}')
            except (OSError, UnicodeDecodeError):
                pass
    return out


def default_checks():
    """[(name, fn() -> [problems])]: the copies, skills and agents checks."""
    from . import codesync as CS, skills as SK, agents as AG
    return [('code copies: private strings', CS.check), ('code copies behind tools\\ (run code sync)', CS.changed),
            ('skills in step', lambda: SK.check(verbose=False)), ('agents in step', lambda: AG.check(verbose=False))]


def bump(version):
    parts = (version or '0.0.0').split('.')
    parts += ['0'] * (3 - len(parts))
    parts[2] = str(int(re.sub(r'\D', '', parts[2]) or 0) + 1)
    return '.'.join(parts[:3])


def _insert(text, block):
    """The new section block before the first '## ' heading (after the header paragraph), or at the end."""
    m = re.search(r'^## ', text, re.M)
    if not m:
        return text.rstrip('\n') + '\n\n' + block + '\n'
    return text[:m.start()] + block + '\n\n' + text[m.start():]


def _mark(st, items, repo_key, sha, state_path, only=None):
    """Record repo_key as shipped for the items (all, or the names in only) and save the state at once."""
    shipped = st.setdefault('shipped', {})
    now = datetime.datetime.now().isoformat(timespec='seconds')
    for it in items:
        if only is not None and it['name'] not in only:
            continue
        rec = shipped.get(it['name'])
        if not rec or rec.get('hash') != it['hash']:
            rec = shipped[it['name']] = dict(hash=it['hash'], repos={})
        rec['at'] = now
        rec.setdefault('repos', {})[repo_key] = dict(sha=sha, at=now)
    save_state(st, state_path)


def ship(commit=False, title=None, trailer_file=None, repos=None, work=None, path=None, state_path=None, checks=None,
         today=None, say=print):
    """`code ship`. Returns the exit code (0: dry run printed or committed)."""
    repos = repos or default_repos()
    st = load_state(state_path)
    items = pending(work, path, st, repos)
    ents = entries(items)
    with_entries = [it for it in items if it['sections']]
    tickets = sorted({t for it in with_entries for t in it['tickets']}, key=lambda t: int(t[2:]))
    title = title or ('Landed: ' + ', '.join(tickets) if tickets else 'Bundled tools sync')
    today = today or datetime.date.today().isoformat()
    trailer = open(trailer_file, encoding='utf-8').read().strip() if trailer_file else (st.get('trailer') or '').strip()
    say(f"pending: {len(with_entries)} changelog files ({', '.join(it['name'] for it in with_entries) or 'none'})"
        + (f"; {len(items) - len(with_entries)} with nothing left to ship" if len(items) > len(with_entries) else ''))
    problems = []
    for name, fn in (checks if checks is not None else default_checks()):
        got = fn() or []
        say(f"  check {name}: {'ok' if not got else str(len(got)) + ' problem(s)'}")
        problems += [f'{name}: {g}' for g in got]
    leaks_found = leak_scan(repos, dict(ents, message=[title, trailer]))   # the commit message too
    say(f"  check leak scan: {'ok' if not leaks_found else str(len(leaks_found)) + ' problem(s)'}")
    problems += [f'leak: {x}' for x in leaks_found]
    plan = {}
    for k in SECTIONS:
        repo = repos.get(k)
        if not repo or not os.path.exists(os.path.join(repo, '.git')):
            if ents.get(k):
                problems.append(f'{k}: {repo} is not a git repo, but has {len(ents[k])} entries')
            continue
        d = dirty(repo)
        odd = [f for f in d if not f.endswith(TEXT_EXT)]
        if odd:   # git add -A would commit them unread
            problems.append(f"{k}: changed files that aren't text the leak scan reads: {', '.join(odd[:8])}"
                            + (f' (+{len(odd) - 8})' if len(odd) > 8 else '') + '; commit or remove them by hand first')
        if ents.get(k) or d:
            plan[k] = dict(repo=repo, entries=list(ents.get(k) or []), dirty=d)
    if 'claude-brain' in plan:
        pj = os.path.join(plan['claude-brain']['repo'], '.claude-plugin', 'plugin.json')
        try:
            ver = json.load(open(pj, encoding='utf-8')).get('version')
            plan['claude-brain']['version'] = (ver, bump(ver))
        except (OSError, ValueError) as e:
            problems.append(f'claude-brain: cannot read {pj}: {e}')
        if not plan['claude-brain']['entries']:
            plan['claude-brain']['entries'] = [f"Bundled tools synced with {', '.join(tickets)}." if tickets else 'Bundled tools synced.']
    for k, p in plan.items():
        v = p.get('version')
        say(f"{k}: {p['repo']}" + (f"  version {v[0]} -> {v[1]}" if v else '') + f"  ({len(p['dirty'])} changed files)")
        for e in p['entries']:
            say('  - ' + e.replace('\n', '\n    '))
    if problems:
        say('refused:\n  ' + '\n  '.join(problems)); return 1
    if not plan:
        if commit and items:   # nothing left anywhere: recorded, so they are not looked at again
            for k in SECTIONS:
                _mark(st, items, k, None, state_path)
        say('nothing to ship'); return 0
    if not commit:
        say('dry run: add --commit to write the CHANGELOG entries, bump the plugin version and commit (no push)')
        return 0
    if not trailer:
        say('refused: no commit trailer (--trailer-file F, or code ship --set-trailer-file F once)'); return 1
    done = []
    for k, p in plan.items():
        repo = p['repo']
        touched = {}   # file -> its text before, restored when the commit fails (a rerun must not bump twice)

        def write(fp, text):
            if fp not in touched:
                touched[fp] = open(fp, encoding='utf-8', newline='').read() if os.path.exists(fp) else None
            with open(fp, 'w', encoding='utf-8', newline='\n') as f:
                f.write(text)
        if k == 'claude-brain':
            pj = os.path.join(repo, '.claude-plugin', 'plugin.json')
            raw = open(pj, encoding='utf-8').read()
            write(pj, re.sub(r'("version"\s*:\s*")[^"]*(")', lambda m: m.group(1) + p['version'][1] + m.group(2), raw, count=1))
            head = f"## {p['version'][1]} ({today}, {title})"
        else:
            head = f'## {today} ({title})'
        if p['entries']:
            block = head + '\n' + '\n'.join('- ' + e for e in p['entries'])
            write(os.path.join(repo, 'CHANGELOG.md'), _insert(_changelog(repo).replace('\r\n', '\n'), block))
        _git(repo, 'add', '-A')
        msg = title + '\n\n' + trailer + '\n'
        r = subprocess.run(['git', '-C', repo, 'commit', '-q', '-F', '-'], input=msg, capture_output=True, text=True, encoding='utf-8')
        if r.returncode != 0:
            _git(repo, 'reset', '-q', check=False)
            for fp, old in touched.items():
                if old is None:
                    os.remove(fp)
                else:
                    with open(fp, 'w', encoding='utf-8', newline='') as f:
                        f.write(old)
            say(f'{k}: commit failed, its CHANGELOG / version edits undone: {r.stderr.strip() or r.stdout.strip()}')
            if done:
                say('shipped so far (recorded; a rerun ships only the rest): ' + ', '.join(f'{d[0]} {d[2]}' for d in done))
            return 1
        sha = _git(repo, 'rev-parse', '--short', 'HEAD').strip()
        done.append((k, repo, sha))
        _mark(st, items, k, sha, state_path)   # at once: a later failure must not ship this repo again
        say(f'{k}: committed {sha}')
    for k in SECTIONS:   # repos with nothing for these folders: nothing left to ship there
        if k not in plan:
            _mark(st, items, k, None, state_path)
    say('not pushed. When shog says go:\n' + '\n'.join(f'  git -C "{repo}" push' for _, repo, _ in done))
    return 0


def set_trailer(file, state_path=None):
    st = load_state(state_path)
    st['trailer'] = open(file, encoding='utf-8').read().strip()
    save_state(st, state_path)
    return st['trailer']
