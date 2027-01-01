r"""The SHOTOKAN manual (2026-12-15): the site's /manual pages, collected at publish, anonymized, leak-checked and versioned.

The manual is the docs the site and the tools already keep, put together for readers of the site:
  overview       the web repo's docs/overview.md (hand-written: how the pieces connect)
  pages          the web repo's docs/pages/*.md (one per site page)
  metrics        metrics.json, from the registry (metrics.py); the live /manual/metrics page reads the snapshot's metric_defs
  data model     the web repo's docs/data-model.md (snapshot) + the tools' docs/data-model.md (sf6.db, generated)
  architecture   the web repo's architecture.md, analysis-methods.md, situations.md + the tools' ARCHITECTURE.md (with its
                 "Feedback loop" section as a page of its own), architecture-diagram.md (Mermaid) and agents.md
  what changed   timeline.json: the dated entries of the web, tools and claude-brain CHANGELOG.md files (rebuilt every time)

Every text passes `sanitize` (the skills / agents anonymizer: real name and in-game name -> "the site owner", CFN ID, the
coaching folder, the site host; sf6.db player names -> "[player]"; local-only skills) and then `leak_check` (the agents
leak patterns: private strings, CFN-like numbers, drive paths, replay IDs / set keys, review folders, the site host, local
skills, real name, sf6.db player names). A leak stops `build`, and `cli.py publish` with it.

History: a content-addressed store in paths.MANUAL (default <coaching folder>\manual, outside every repo):
  versions.json   [{date, note, milestone, files: {path: sha256}, changed: {added, modified, removed}, updated_at}]
  blobs\<sha256>.gz   each file body once (gzip, UTF-8); files that didn't change are shared between versions
  timeline.json   the CHANGELOG entries, sanitized (not versioned: the CHANGELOGs keep their own history)
A new version is stored only when a file's content changed, at most one per day (local date): later changes the same
day roll into that day's version, and a day that ends back where the day before was drops its version. Blobs no
version uses any more are deleted. The publisher (publish.json `manual_dir`) copies the whole store into each
snapshot (tables manual_versions / manual_blobs / manual_timeline), so the site can show any version and a diff,
and every uploaded snapshot is also a full copy of the history (`manual restore SNAPSHOT` reads one back).

    py tools\cli.py manual check                       collect + leak check + what a build would change (writes nothing)
    py tools\cli.py manual build [--note T] [--milestone T] [--dry]   record today's version (cli.py publish runs it)
    py tools\cli.py manual status                      versions, store size, growth
    py tools\cli.py manual tag DATE TEXT               set a version's milestone tag
    py tools\cli.py manual restore SNAPSHOT.db         add versions / blobs missing from the store from a snapshot
"""
import datetime, glob, gzip, hashlib, json, os, re, sqlite3

import paths
from . import skills as SK

STORE = paths.MANUAL
WEB = paths.WEB
TOOLS_DOCS = os.path.join(paths.TOOLS, 'docs')
CHANGELOGS = [('web', os.path.join(WEB, 'CHANGELOG.md')), ('tools', os.path.join(paths.HOME, 'repos', 'tools', 'CHANGELOG.md')),
              ('claude-brain', os.path.join(paths.HOME, 'repos', 'claude-brain', 'CHANGELOG.md'))]

SECTIONS = [('overview', 'Overview'), ('pages', 'Pages'), ('metrics', 'Metrics'), ('data-model', 'Data model'),
            ('architecture', 'Architecture'), ('changes', 'What changed')]
OWNER = 'the site owner'
# sf6.db player names that are ordinary words in the docs (not a leak where they appear); add here when `manual check`
# lists a word it redacted that isn't a player reference.
NAME_OK = {'cookie', 'gain', 'log.', 'mark', 'stars', 'zero', 'Rookie', 'Solid', 'Storm', 'Psycho',
           # words that start a sentence or name a spectrum or label here
           'Cancel', 'Copy', 'Early', 'Element', 'Four', 'Loose', 'Mirror', 'Over', 'Space', '+2 on block',
           # characters and moves
           'Alex', 'Sagat', 'Devil', 'Hooligan', 'Omega', 'Power', 'Pursuit', 'Silent', 'Snake',
           # Mermaid keywords: a player named like one would break the diagrams
           'flowchart', 'graph', 'subgraph', 'direction', 'classDef', 'class', 'style', 'linkStyle', 'click', 'sequenceDiagram'}
# Hand wording for lines a rule can't word well: (exact source text, manual text). `check` flags an entry whose text is gone.
OVERRIDES = [('No hard-coded `D:' + chr(92) + '` in package code.', 'No hard-coded drive letters in package code.')]
# The manual describes the site's own stack (nginx, a server reached over SSH): only the host is private here.
SERVER = r'hogberg|amazonaws'


class Leak(RuntimeError):
    pass


# ---- sources -----------------------------------------------------------------------------------------------------------

def _src(origin, rel):
    root = WEB if origin == 'web' else paths.TOOLS
    return os.path.join(root, *rel.split('/'))


def _read(p):
    return open(p, encoding='utf-8').read().replace('\r\n', '\n')


def sources():
    """[(manual path, section, origin, source relative path, extract)] in manual order. extract = a heading prefix whose
    section becomes the page, or None for the whole file."""
    out = [('overview.md', 'overview', 'web', 'docs/overview.md', None),
           ('pages/index.md', 'pages', 'web', 'docs/pages/README.md', None)]
    for p in sorted(glob.glob(os.path.join(WEB, 'docs', 'pages', '*.md'))):
        b = os.path.basename(p)
        if b != 'README.md':
            out.append((f'pages/{b}', 'pages', 'web', f'docs/pages/{b}', None))
    out += [('data-model/snapshot.md', 'data-model', 'web', 'docs/data-model.md', None),
            ('data-model/sf6db.md', 'data-model', 'tools', 'docs/data-model.md', None),
            ('architecture/site.md', 'architecture', 'web', 'docs/architecture.md', None),
            ('architecture/pipeline.md', 'architecture', 'tools', 'docs/ARCHITECTURE.md', None),
            ('architecture/diagrams.md', 'architecture', 'tools', 'docs/architecture-diagram.md', None),
            ('architecture/analysis-methods.md', 'architecture', 'web', 'docs/analysis-methods.md', None),
            ('architecture/situations.md', 'architecture', 'web', 'docs/situations.md', None),
            ('architecture/agents.md', 'architecture', 'tools', 'docs/agents.md', None),
            ('architecture/feedback-loop.md', 'architecture', 'tools', 'docs/ARCHITECTURE.md', '## Feedback loop')]
    return out


def _extract(text, prefix):
    """The '## Heading' section starting with prefix, as its own page ('# Heading' + body)."""
    lines, keep, out = text.split('\n'), False, []
    for l in lines:
        if l.startswith('## '):
            if keep: break
            if l.startswith(prefix):
                keep = True; out.append('# ' + re.sub(r'\s*\(\d{4}-\d\d-\d\d\)\s*$', '', l[3:])); continue
        if keep: out.append(l)
    if not out:
        raise Leak(f'manual: no "{prefix}" section to extract')
    return '\n'.join(out).strip() + '\n'


def _title(text, path):
    m = re.search(r'^# (.+)$', text, re.M)
    return m.group(1).replace('`', '').strip() if m else os.path.splitext(os.path.basename(path))[0].replace('-', ' ').capitalize()


def _link_map():
    """Source file (origin, relative path) -> manual path, so links between docs point at manual pages."""
    m = {}
    for path, _sec, origin, rel, extract in sources():
        if not extract: m[(origin, rel)] = path
    m[('tools', 'docs/situations.md')] = 'architecture/situations.md'   # the tools copy: the manual shows the web repo's
    m[('tools', 'docs/metrics.md')] = 'metrics.json'
    return m


LINK = re.compile(r'\[([^\]\n]+)\]\(([^)\s]+)\)')


def _relink(text, origin, rel, links):
    """[x](other.md#a) -> [x](manual:path#a) when other.md is a manual page; other relative links keep their text only."""
    base = os.path.dirname(rel)

    def sub(m):
        label, target = m.group(1), m.group(2)
        if re.match(r'(?:https?:|mailto:)', target):
            return m.group(0)
        if target.startswith('#'):
            return m.group(0)
        file, _, anchor = target.partition('#')
        norm = os.path.normpath(os.path.join(base, file)).replace('\\', '/')
        if file.endswith('/') or file in ('.', ''):
            norm = norm.rstrip('/') + '/README.md'
        hit = links.get((origin, norm))
        if hit:
            return f'[{label}](manual:{hit}' + (f'#{anchor}' if anchor else '') + ')'
        return label if label != file else f'`{label}`'
    return LINK.sub(sub, text)


# ---- sanitizing and the leak check -------------------------------------------------------------------------------------

def _player_names():
    """sf6.db player names (players + player_names, 4+ characters), read-only, minus the player's own names; [] without a database."""
    try:
        con = sqlite3.connect(f'file:{paths.DB}?mode=ro', uri=True)
        rows = con.execute('SELECT name FROM players UNION SELECT name FROM player_names').fetchall()
        con.close()
    except Exception:
        return []
    own = {n.lower() for n in paths.PLAYER_NAMES}
    extra = list((paths.CONFIG.get('export') or {}).get('private_names') or [])
    names = {r[0].strip() for r in rows if r[0] and len(r[0].strip()) >= 4 and r[0].strip().lower() not in own} | set(extra)
    return sorted((n for n in names if n not in NAME_OK), key=len, reverse=True)


_NAMES = None


def _names_rx():
    global _NAMES
    if _NAMES is None:
        names = _player_names()
        _NAMES = re.compile('|'.join(rf'(?<!\w){re.escape(n)}(?!\w)' for n in names)) if names else False
    return _NAMES


def _local_skills():
    names = set(SK.LOCAL)
    if os.path.isdir(SK.SRC):
        names |= {x for x in os.listdir(SK.SRC) if x.endswith(SK.LOCAL_SUFFIX)}
    return sorted(names, key=len, reverse=True)


def attribution(s):
    """Dated personal tags "(Name, 2026-12-14)" / "Name, 2026-12-14" -> the date. The same rule the site's API applies to the
    snapshot's metric meanings (api/app/queries/manual.py), so the live metrics page and the check agree."""
    s = re.sub(r' ?\(([A-Z][a-z]+), (\d{4}-\d\d-\d\d)\)', r' (\2)', s or '')
    return re.sub(r'\b[A-Z][a-z]+, (\d{4}-\d\d-\d\d)\b', r'\1', s)


CODE = re.compile(r'```.*?(?:```|\Z)|`[^`\n]+`', re.S)


def _by_code(s, prose, code):
    """Apply prose() to the text outside code fences / inline code and code() inside them."""
    out, i = [], 0
    for m in CODE.finditer(s):
        out.append(prose(s[i:m.start()])); out.append(code(m.group(0))); i = m.end()
    out.append(prose(s[i:]))
    return ''.join(out)


def sanitize(text, redacted=None):
    """The public text of one manual file. `redacted` (a set) collects the player names replaced."""
    real, cfn, cid, user, home = SK._who()
    s = text.replace('\r\n', '\n')
    for old, new in OVERRIDES:
        s = s.replace(old, new)
    if real:
        s = re.sub(rf'\b{re.escape(real.upper())}\b', 'OWNER', s)   # a diagram node id
        s = re.sub(rf' ?\({re.escape(real)},(\d{{4}}-\d\d-\d\d)\)', r' (\1)', s)
        s = re.sub(rf'\b{re.escape(real)}, (\d{{4}}-\d\d-\d\d)', r'\1', s)
        s = re.sub(rf"\b{re.escape(real)}'s\b", f"{OWNER}'s", s)
        s = re.sub(rf'\b{re.escape(real)}\b', OWNER, s)
    if cid: s = s.replace(cid, '<CFN ID>')
    if cfn:   # the in-game name: "the site owner" in prose, <player> in code (a command's argument)
        rx = re.compile(rf"(?<![\w-]){re.escape(cfn)}('s)?\b")
        s = _by_code(s, lambda t: rx.sub(lambda m: OWNER + (m.group(1) or ''), t), lambda t: rx.sub(lambda m: '<player>' + (m.group(1) or ''), t))
    s = re.sub(r'\bshotokan\.hogberg\.dev\b', 'the site', s)
    s = re.sub(r'\b\w+hogberg/', "the owner's account/", s)   # the GitHub account the repos moved from
    for sk in _local_skills():
        s = re.sub(rf' ?\([^()\n]*\b{re.escape(sk)}\b[^()\n]*\)', '', s)
        s = re.sub(rf'`?\b{re.escape(sk)}\b`?', 'a local skill', s)
    s = SK.anonymize(s, 'plugin', pronouns=False)
    rx = _names_rx()
    if rx:
        def red(m):
            if redacted is not None: redacted.add(m.group(0))
            return '[player]'
        s = rx.sub(red, s)
    # sentence-initial "the site owner"
    s = re.sub(r'(^|\n\s*(?:[-*>|] |\d+\. )?(?:\*\*)?|(?<!e\.g)(?<!i\.e)[.!?] (?:\*\*)?|\| )the site owner',lambda m: m.group(1) + 'The site owner', s)
    return s


def leak_patterns():
    """[(label, regex)] of everything that must never reach the site's manual (the agents check's patterns, with the
    site's own stack words allowed: only the host is private)."""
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
    rx = _names_rx()
    if rx:
        pats.append(('player name', rx))
    return pats


def leak_check(texts):
    """{name: text} -> ['leak (label: match) name:line: text']."""
    pats, problems = leak_patterns(), []
    for name, text in texts.items():
        for i, line in enumerate(text.split('\n'), 1):
            for label, rx in pats:
                m = rx.search(line)
                if m: problems.append(f'leak ({label}: {m.group(0)}) {name}:{i}: {line.strip()[:100]}')
    return problems


# ---- collecting ----------------------------------------------------------------------------------------------------------

def _metrics_json(redacted):
    """The registry as the manual's versioned metrics file (the live page reads the snapshot's metric_defs)."""
    from . import metrics as M
    rows = []
    for m in M.ALL:
        rows.append(dict(key=m.key, label=m.label, group=m.group, kind=m.kind, num=m.num, den=m.den, per=m.per, better=m.better,
                         meaning=sanitize(attribution(m.meaning), redacted), since=m.since, aliases=list(m.aliases)))
    return json.dumps({'groups': list(M.GROUPS), 'metrics': rows}, indent=1, ensure_ascii=False) + '\n'


def collect():
    """-> (files {manual path: text}, timeline [entries], redacted names). Raises Leak on a missing source."""
    redacted, files, index, links = set(), {}, [], _link_map()
    for path, sec, origin, rel, extract in sources():
        p = _src(origin, rel)
        if not os.path.exists(p):
            raise Leak(f'manual: source missing: {origin} {rel}')
        text = _read(p)
        if extract: text = _extract(text, extract)
        text = sanitize(_relink(text, origin, rel, links), redacted)
        files[path] = text
        index.append(dict(path=path, section=sec, doc=os.path.splitext(os.path.basename(path))[0], title=_title(text, path),
                          source=f'{origin}: {rel}' + (f' ({extract[3:]})' if extract else '')))
    files['metrics.json'] = _metrics_json(redacted)
    index.append(dict(path='metrics.json', section='metrics', doc='metrics', title='Metrics', source='tools: shotokan/metrics.py'))
    files['index.json'] = json.dumps({'sections': [dict(id=k, title=t) for k, t in SECTIONS], 'files': index},
                                     indent=1, ensure_ascii=False) + '\n'
    return files, timeline(redacted), redacted


HEAD = re.compile(r'^## (?:(?P<ver>\d+\.\d+(?:\.\d+)?) \((?P<d1>\d{4}-\d\d-\d\d),? ?(?P<t1>[^)]*)\)|(?P<d2>\d{4}-\d\d-\d\d)(?: \((?P<t2>[^)]*)\))?)\s*$')


def timeline(redacted=None):
    """The dated entries of every CHANGELOG.md, newest first: {date, repo, version, title, body} (body sanitized markdown)."""
    out = []
    for repo, p in CHANGELOGS:
        if not os.path.exists(p):
            continue
        cur = None
        for line in _read(p).split('\n'):
            m = HEAD.match(line)
            if m:
                cur = dict(date=m.group('d1') or m.group('d2'), repo=repo, version=m.group('ver'),
                           title=(m.group('t1') or m.group('t2') or '').strip(), body=[])
                out.append(cur)
            elif line.startswith('## '):
                cur = None
            elif cur is not None:
                cur['body'].append(line)
    for e in out:
        e['body'] = sanitize('\n'.join(e['body']).strip(), redacted)
        e['title'] = sanitize(e['title'], redacted)
    out.sort(key=lambda e: (e['date'], e['repo']), reverse=True)
    return out


# ---- the store -----------------------------------------------------------------------------------------------------------

def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def gz(text):
    return gzip.compress(text.encode('utf-8'), compresslevel=9, mtime=0)


def load(store=None):
    p = os.path.join(store or STORE, 'versions.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {'format': 1, 'versions': []}


def _save(st, store):
    os.makedirs(store, exist_ok=True)
    tmp = os.path.join(store, 'versions.json.new')
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(st, f, indent=1, ensure_ascii=False)
    os.replace(tmp, os.path.join(store, 'versions.json'))


def blob_path(h, store=None):
    return os.path.join(store or STORE, 'blobs', h + '.gz')


def read_blob(h, store=None):
    return gzip.decompress(open(blob_path(h, store), 'rb').read()).decode('utf-8')


def _changed(old, new):
    return dict(added=sorted(set(new) - set(old)), removed=sorted(set(old) - set(new)),
                modified=sorted(p for p in new if p in old and old[p] != new[p]))


def plan(files, today, st):
    """What recording `files` on `today` does: (action, version or None, new blob hashes)."""
    hashes = {p: sha(t) for p, t in files.items()}
    vs = st['versions']
    if vs and vs[-1]['date'] > today:
        raise Leak(f'manual: the newest version ({vs[-1]["date"]}) is after today ({today})')
    same = vs[-1] if vs and vs[-1]['date'] == today else None
    before = [v for v in vs if v['date'] < today]
    base = before[-1]['files'] if before else {}
    have = {h for v in vs for h in v['files'].values()}
    if hashes == base:
        return ('drop' if same else 'unchanged'), None, set()
    if same and same['files'] == hashes:
        return 'unchanged', same, set()
    v = dict(date=today, note=(same or {}).get('note'), milestone=(same or {}).get('milestone'), files=hashes,
             changed=_changed(base, hashes))
    return ('update' if same else 'new'), v, {h for h in hashes.values() if h not in have}


def record(files, today=None, note=None, milestone=None, store=None):
    """Store `files` as today's version (see the module doc). -> summary dict."""
    store = store or STORE
    today = today or datetime.date.today().isoformat()
    st = load(store)
    action, v, new = plan(files, today, st)
    by_hash = {sha(t): t for t in files.values()}
    added_bytes = 0
    if action in ('new', 'update'):
        os.makedirs(os.path.join(store, 'blobs'), exist_ok=True)
        for h in new:
            p = blob_path(h, store)
            if not os.path.exists(p):
                b = gz(by_hash[h]); open(p, 'wb').write(b); added_bytes += len(b)
        if note: v['note'] = note
        if milestone: v['milestone'] = milestone
        v['updated_at'] = datetime.datetime.now().isoformat(timespec='seconds')
        if action == 'update': st['versions'][-1] = v
        else: st['versions'].append(v)
    elif action == 'drop':
        st['versions'].pop()
    elif action == 'unchanged' and v is not None and (note or milestone):
        if note: v['note'] = note
        if milestone: v['milestone'] = milestone
    if action != 'unchanged' or note or milestone:
        _save(st, store)
    removed = gc(store, st)
    return dict(action=action, date=today, changed=(v or {}).get('changed'), new_blobs=len(new), added_bytes=added_bytes,
                removed_blobs=removed, versions=len(st['versions']))


def gc(store, st):
    """Delete blobs no version uses (intermediate same-day contents)."""
    used = {h for v in st['versions'] for h in v['files'].values()}
    n = 0
    for p in glob.glob(os.path.join(store, 'blobs', '*.gz')):
        if os.path.basename(p)[:-3] not in used:
            os.remove(p); n += 1
    return n


def write_timeline(entries, store=None):
    store = store or STORE
    os.makedirs(store, exist_ok=True)
    p = os.path.join(store, 'timeline.json')
    text = json.dumps(entries, indent=1, ensure_ascii=False) + '\n'
    if not os.path.exists(p) or _read(p) != text:
        open(p, 'w', encoding='utf-8', newline='\n').write(text)
    return p


def _timeline_texts(entries):
    return {f'timeline {e["repo"]} {e["date"]} {e.get("version") or ""}'.strip(): e['title'] + '\n' + e['body'] for e in entries}


def _metric_meanings():
    """The live metrics page's text: the registry meanings with the API's attribution rule, as metric_defs ships them."""
    from . import metrics as M
    return {f'metric_defs {m.key}': f'{m.label}\n{attribution(m.meaning)}' for m in M.ALL}


def stale_overrides():
    """OVERRIDES entries whose source text is gone (fix the override in the same piece of work)."""
    raw = ''.join(_read(_src(o, r)) for _p, _s, o, r, _e in sources() if os.path.exists(_src(o, r)))
    return [f'stale override: {old[:70]}' for old, _ in OVERRIDES if old not in raw]


def check_all(files, entries):
    texts = dict(files); texts.update(_timeline_texts(entries)); texts.update(_metric_meanings())
    return leak_check(texts)


def build(dry=False, note=None, milestone=None, today=None, store=None, verbose=True):
    """Collect, leak-check (raises Leak), record today's version and write timeline.json."""
    files, entries, redacted = collect()
    problems = check_all(files, entries)
    say = print if verbose else (lambda *a: None)
    if redacted:
        say(f'manual: redacted {len(redacted)} player name(s): ' + ', '.join(sorted(redacted)[:30]) + (' ...' if len(redacted) > 30 else ''))
    if problems:
        raise Leak('manual: leak check failed:\n  ' + '\n  '.join(problems[:60]) + (f'\n  ... {len(problems) - 60} more' if len(problems) > 60 else ''))
    if dry:
        action, v, new = plan(files, today or datetime.date.today().isoformat(), load(store))
        say(f'manual: {len(files)} files, {len(entries)} timeline entries; a build would {VERB[action]}' + (f' ({_fmt_changed(v["changed"])})' if v and action != 'unchanged' else ''))
        return dict(action=action, dry=True)
    r = record(files, today, note, milestone, store)
    write_timeline(entries, store)
    say(f'manual: {len(files)} files, {len(entries)} timeline entries; version {r["date"]} {r["action"]}'
        + (f' ({_fmt_changed(r["changed"])}; {r["new_blobs"]} new blobs, {r["added_bytes"] / 1024:.1f} KB)' if r['changed'] else '')
        + f'; {r["versions"]} versions, store {store_size(store) / 1024:.0f} KB')
    return r


VERB = {'new': 'store a new version', 'update': "update today's version", 'drop': "drop today's version (back to the day before)",
        'unchanged': 'change nothing'}


def _fmt_changed(c):
    return ', '.join(f'{len(c[k])} {k}' for k in ('added', 'modified', 'removed') if c.get(k)) or 'no file changes'


def store_size(store=None):
    store = store or STORE
    return sum(os.path.getsize(p) for p in glob.glob(os.path.join(store, '**', '*'), recursive=True) if os.path.isfile(p))


def status(store=None):
    store = store or STORE
    st = load(store)
    blobs = glob.glob(os.path.join(store, 'blobs', '*.gz'))
    raw = sum(len(read_blob(os.path.basename(p)[:-3], store).encode('utf-8')) for p in blobs)
    gzb = sum(os.path.getsize(p) for p in blobs)
    out = [f'manual store: {store}', f'{len(st["versions"])} versions, {len(blobs)} blobs ({raw / 1024:.0f} KB text, {gzb / 1024:.0f} KB gzipped); '
           f'store {store_size(store) / 1024:.0f} KB']
    seen = set()
    for v in st['versions']:
        new = [h for h in v['files'].values() if h not in seen]
        added = sum(os.path.getsize(blob_path(h, store)) for h in set(new) if os.path.exists(blob_path(h, store)))
        seen |= set(v['files'].values())
        out.append(f'  {v["date"]}  {len(v["files"])} files, {_fmt_changed(v["changed"])}, +{added / 1024:.1f} KB'
                   + (f'  [{v["milestone"]}]' if v.get('milestone') else '') + (f'  {v["note"]}' if v.get('note') else ''))
    if len(st['versions']) > 1:
        first = st['versions'][0]
        base = sum(os.path.getsize(blob_path(h, store)) for h in set(first['files'].values()))
        per = (gzb - base) / (len(st['versions']) - 1)
        out.append(f'growth: {per / 1024:.1f} KB per version after the first (x 365 = {per * 365 / 1e6:.1f} MB a year at most)')
    return '\n'.join(out)


def tag(date, text, store=None):
    store = store or STORE
    st = load(store)
    for v in st['versions']:
        if v['date'] == date:
            v['milestone'] = text or None; _save(st, store); return v
    raise Leak(f'manual: no version {date}')


def restore(snapshot, store=None):
    """Add versions and blobs a snapshot has and the store lacks (the store was lost or is behind). -> (versions, blobs) added."""
    store = store or STORE
    con = sqlite3.connect(f'file:{snapshot}?mode=ro', uri=True)
    st = load(store); have = {v['date'] for v in st['versions']}
    nv = nb = 0
    os.makedirs(os.path.join(store, 'blobs'), exist_ok=True)
    for h, body in con.execute('select sha, body from manual_blobs'):
        p = blob_path(h, store)
        if not os.path.exists(p):
            if hashlib.sha256(gzip.decompress(body)).hexdigest() != h:
                raise Leak(f'manual: blob {h} in {snapshot} does not match its hash')
            open(p, 'wb').write(body); nb += 1
    for date, note, ms, files, changed, upd in con.execute('select date, note, milestone, files_json, changed_json, updated_at from manual_versions order by date'):
        if date not in have:
            st['versions'].append(dict(date=date, note=note, milestone=ms, files=json.loads(files), changed=json.loads(changed), updated_at=upd)); nv += 1
    con.close()
    st['versions'].sort(key=lambda v: v['date'])
    _save(st, store)
    return nv, nb


def check(verbose=True):
    """collect + leak check + what a build would change; -> problems (empty = fine). Writes nothing."""
    try:
        files, entries, redacted = collect()
    except Leak as e:
        print(e); return [str(e)]
    problems = check_all(files, entries) + stale_overrides()
    if verbose:
        if redacted: print(f'redacted {len(redacted)} player name(s): ' + ', '.join(sorted(redacted)))
        print('\n'.join(problems) or 'manual: no leaks')
        if not problems:
            action, v, new = plan(files, datetime.date.today().isoformat(), load())
            print(f'{len(files)} files, {len(entries)} timeline entries; a build would {VERB[action]}'
                  + (f' ({_fmt_changed(v["changed"])}, {len(new)} new blobs)' if v and action != 'unchanged' else ''))
    return problems
