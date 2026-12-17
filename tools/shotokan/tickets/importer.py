r"""`ticket import todo` (2026-12-16): open items from the planning files into tickets, with stable dedupe keys, so a
re-run adds only what is new. What it can't read is reported, never guessed.

TODO-sean.md (the player's to-do list; `## ` sections of `- [ ]` / `- [x]` items):
  - every unchecked item outside a code block is one ticket; lines indented under an item (not items themselves) are
    part of its text
  - an unchecked item with nested items: one ticket, the nested items listed in its body as a checklist
  - a checked item with unchecked nested items: each unchecked nested item is a ticket, titled "<parent>: <item>"
  - owner: a leading "Claude:" (bold or not) -> R&D; anything else stays with shog (it is his list)
  - title: a leading bold phrase ending in ":" (when it isn't a "shog:" / "Claude:" / "Later (...):" label), else
    the first sentence, without markdown, cut at 100 characters
  - kind: question when the title asks one ("?"), suggestion in a section whose heading says "idea", else todo
  - dedupe key: todo-sean:<slug of the title's first 10 words> (+ the section's slug when two items share it)
  Reported: lines that look like a checkbox but aren't one ("- [-]", "-[ ]"), unchecked items with no text.

work\proposals\concept-ideas.md (`## <date>: <title> (...)` sections with "Status:" lines):
  - the section's status is its last status marker: a "Status: <word> ..." anywhere in a line, or a "**Built ...**" /
    "**Done ...**" line or bullet
  - built / done -> skipped (resolved); queued / approved -> a todo for R&D; proposed / proposal / open -> a proposal
    for shog; a "(1) ... (2) ..." status is open while any part isn't built / done
  - the ticket body is the whole section; title: the heading without its date and trailing parenthetical
  - dedupe key: concept-ideas:<date>:<slug of the title's first 10 words>
  Reported: sections with no status marker (the daily-scan batches, whose bullets carry their own words), and status
  words it doesn't know.
"""
import datetime, os, re

STATUS_RX = re.compile(r'\bStatus:\s*(.+)')
BUILT_RX = re.compile(r'^\s*(?:-\s+)?\*\*\s*(Built|Done)\b', re.I)
ITEM_RX = re.compile(r'^(\s*)[-*] \[([ xX])\] ?(.*)$')
NEAR_ITEM_RX = re.compile(r'^\s*[-*]\s*\[.?.?\]')
OWNER_LABEL_RX = re.compile(r'^(?:\*\*)?\s*(shog \+ Claude|shog|Claude|Later(?: \([^)]*\))?)\s*:\s*(?:\*\*)?\s*', re.I)
BOLD_LEAD_RX = re.compile(r'^\*\*([^*]{2,120}?):\*\*\s*|^\*\*([^*]{2,120}?)\*\*:\s*')


def slug(s, words=10):
    w = re.findall(r'[a-z0-9]+', s.lower())
    return '-'.join(w[:words]) or 'untitled'


def anchor(heading):
    """GitHub-style anchor of a markdown heading (for source refs)."""
    a = re.sub(r'[^\w\- ]', '', heading.strip().lower()).replace(' ', '-')
    return a


def plain(s):
    s = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', s)   # links -> text
    s = s.replace('**', '').replace('__', '')
    s = re.sub(r'(?<!\w)\*(?!\s)([^*]+)\*(?!\w)', r'\1', s)
    return re.sub(r'\s+', ' ', s).strip()


def first_sentence(s, cap=100):
    s = plain(s)
    m = re.search(r'(?<=[.?!])\s+(?=[A-Z(*"`])', s)
    if m and m.start() <= cap:
        s = s[:m.start()]
    if len(s) > cap:
        s = s[:cap].rsplit(' ', 1)[0].rstrip(',;:') + '...'
    return s.rstrip()


# ---------------------------------------------------------------- TODO-sean.md

def _todo_items(lines):
    """[{line, indent, checked, text, cont: [lines], section, intro, children: []}] as a tree, plus problems."""
    section, intro, in_intro, fence = None, {}, False, False
    items, problems, stack = [], [], []   # stack: open items by indent
    last = None
    for i, raw in enumerate(lines, 1):
        line = raw.rstrip('\n')
        if line.strip().startswith('```'):
            fence = not fence
            if last is not None: last['cont'].append(line)
            continue
        if fence:
            if last is not None: last['cont'].append(line)
            continue
        if line.startswith('#'):
            if line.startswith('## '):
                section = line[3:].strip(); intro[section] = []; in_intro = True
            stack, last = [], None
            continue
        m = ITEM_RX.match(line)
        if m:
            in_intro = False
            indent = len(m.group(1).expandtabs(4))
            it = dict(line=i, indent=indent, checked=m.group(2) != ' ', text=m.group(3).strip(), cont=[], section=section, children=[])
            while stack and stack[-1]['indent'] >= indent:
                stack.pop()
            if stack:
                it['parent'] = stack[-1]; stack[-1]['children'].append(it)
            else:
                it['parent'] = None; items.append(it)
            stack.append(it); last = it
            if not it['checked'] and not it['text']:
                problems.append(f'TODO-sean.md:{i}: unchecked item with no text')
            continue
        if NEAR_ITEM_RX.match(line):
            problems.append(f'TODO-sean.md:{i}: looks like a checkbox but isn\'t one: {line.strip()[:80]!r}')
            continue
        if not line.strip():
            continue
        if last is not None and (line[:1].isspace() and len(line) - len(line.lstrip()) > last['indent']):
            last['cont'].append(line.strip()); continue
        if in_intro and section:
            intro[section].append(line.strip()); continue
        last = None; stack = []   # a plain paragraph ends the list
    return items, intro, problems


def _owner_title(text):
    owner = 'shog'
    m = OWNER_LABEL_RX.match(text)
    rest = text
    if m:
        if m.group(1).lower() == 'claude':
            owner = 'R&D'
        rest = text[m.end():]
    b = BOLD_LEAD_RX.match(rest)
    title = (plain(b.group(1) or b.group(2)) if b else first_sentence(rest)) or first_sentence(text)
    if title.endswith('.') and not title.endswith('...'):
        title = title[:-1]
    return owner, title[:1].upper() + title[1:]


def _kind(title, section):
    if '?' in re.sub(r'`[^`]*`', '', title):   # a question mark inside code isn't a question
        return 'question'
    if section and re.search(r'\bideas?\b', section, re.I):
        return 'suggestion'
    return 'todo'


def _item_md(it):
    return '\n'.join([it['text']] + it['cont'])


def _checklist(children, depth=0):
    out = []
    for c in children:
        out.append('  ' * depth + f"- [{'x' if c['checked'] else ' '}] {c['text']}")
        out += ['  ' * (depth + 1) + x for x in c['cont']]
        out += _checklist(c['children'], depth + 1)
    return out


def parse_todo(path):
    lines = open(path, encoding='utf-8').read().splitlines()
    items, intro, problems = _todo_items(lines)
    today = datetime.date.today().isoformat()
    name = os.path.basename(path)
    found, stats = [], dict(unchecked=0, checked=0, nested_in_body=0)

    def walk(its):
        for it in its:
            yield it
            yield from walk(it['children'])
    for it in walk(items):
        stats['checked' if it['checked'] else 'unchecked'] += 1

    def ticket(it, parent=None):
        owner, title = _owner_title(it['text'])
        if parent is not None:
            _, ptitle = _owner_title(parent['text'])
            title = f'{first_sentence(ptitle, 60)}: {title}'
        sec = it['section'] or '(no section)'
        body = [f"**From {name}**, section \"{sec}\" (line {it['line']}; imported {today}).", '']
        if parent is not None:
            body += ['Parent item:', '', '> ' + _item_md(parent).replace('\n', '\n> '), '']
        body += [_item_md(it)]
        if it['children']:
            body += ['', 'Nested items:', ''] + _checklist(it['children'])
            stats['nested_in_body'] += len(it['children'])
        if intro.get(it['section']):
            body += ['', f'Section note: {" ".join(intro[it["section"]])}']
        return dict(title=title, kind=_kind(title, it['section']), owner=owner, body='\n'.join(body),
                    source=f"{name}#{anchor(sec)}", tags=['todo-sean'], key_base='todo-sean:' + slug(title),
                    section=sec, line=it['line'])

    for it in walk(items):
        if it['checked']:
            continue
        p = it['parent']
        if p is not None and not p['checked']:
            continue   # inside an unchecked parent's ticket
        found.append(ticket(it, parent=p if p is not None else None))
    return found, problems, stats


# ---------------------------------------------------------------- concept-ideas.md

def _status_class(text):
    t = plain(text).lower().lstrip('*').strip()
    parts = re.findall(r'\(\d+\)\s*([a-z]+)', t) if t.startswith('(1)') else [re.match(r'[a-z]*', t).group(0)]
    words = []
    for w in parts:
        if w in ('built', 'done', 'applied', 'shipped'): words.append('resolved')
        elif w in ('queued', 'approved'): words.append('queued')
        elif w in ('proposed', 'proposal', 'open', 'suggestion'): words.append('proposed')
        else: words.append(None)
    if None in words:
        return None, t
    open_ = [w for w in words if w != 'resolved']
    return (open_[0] if open_ else 'resolved'), t


def parse_concepts(path):
    text = open(path, encoding='utf-8').read().splitlines()
    name = 'work\\proposals\\' + os.path.basename(path)
    today = datetime.date.today().isoformat()
    sections, cur = [], None
    for i, line in enumerate(text, 1):
        if line.startswith('## '):
            cur = dict(heading=line[3:].strip(), line=i, lines=[]); sections.append(cur)
        elif cur is not None:
            cur['lines'].append((i, line))
    found, problems, stats = [], [], dict(sections=len(sections), resolved=0, no_status=0)
    for s in sections:
        markers = []
        for i, line in s['lines']:
            m = STATUS_RX.search(line)
            if m: markers.append((i, m.group(1)))
            elif BUILT_RX.match(line): markers.append((i, BUILT_RX.match(line).group(1)))
        if not markers:
            stats['no_status'] += 1
            problems.append(f"{name}:{s['line']}: no Status line, skipped: {s['heading'][:90]}")
            continue
        ln, mtext = markers[-1]
        cls, t = _status_class(mtext)
        if cls is None:
            problems.append(f"{name}:{ln}: status word not known, skipped: {s['heading'][:70]} -> {t[:60]!r}")
            continue
        if cls == 'resolved':
            stats['resolved'] += 1; continue
        m = re.match(r'(\d{4}-\d\d-\d\d)\s*:?\s*(.*)$', s['heading'])
        date, rest = (m.group(1), m.group(2)) if m else ('', s['heading'])
        title = re.sub(r'\s*\([^()]*\)\s*$', '', rest).strip() or rest
        body = '\n'.join(l for _, l in s['lines']).strip()
        found.append(dict(
            title=title, kind='todo' if cls == 'queued' else 'proposal', owner='R&D' if cls == 'queued' else 'shog',
            body=f"**From {name}**, section \"{s['heading']}\" (line {s['line']}; status line {ln}: {plain(mtext)[:160]}; imported {today}).\n\n{body}",
            source=f"{name}#{anchor(s['heading'])}", tags=['concept-ideas', cls],
            key_base=f'concept-ideas:{date}:{slug(title)}', section=s['heading'], line=s['line'], status=cls))
    return found, problems, stats


# ---------------------------------------------------------------- both

def collect(todo_path, concepts_path):
    """(tickets with unique dedupe keys, problems, per-file stats)."""
    out, problems, stats = [], [], {}
    for label, path, fn in (('TODO-sean.md', todo_path, parse_todo), ('concept-ideas.md', concepts_path, parse_concepts)):
        if not os.path.exists(path):
            problems.append(f'{label}: not found at {path}'); continue
        f, p, st = fn(path)
        out += f; problems += p; stats[label] = dict(st, tickets=len(f))
    seen = {}
    for t in out:
        k = t['key_base']
        if k in seen:
            k2 = f"{k}:{slug(t['section'], 6)}"
            problems.append(f"dedupe key {k} used twice (lines {seen[k]} and {t['line']}): the second gets {k2}")
            k = k2
        seen[k] = t['line']; t['key'] = k
    return out, problems, stats
