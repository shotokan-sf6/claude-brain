"""Modular reports (2026-12-10): a report = a template (ordered sections) + a spec (subject + hand-written text).

  py cli.py report build SPEC.json [--force]  -> reports\\<out>.html (published by shotokan-publish to the Reports page)
  py cli.py report rebuild [NAME]        rebuilds reports from reports\\specs\\*.json (every build saves its spec there);
                                         frozen specs are skipped and listed
  py cli.py report sections               lists the data sections and formats

Spec (JSON):
  {"template": "player", "player": "<name or CFN ID>", "char": "Elena", "out": "name-elena-report-2026-12-10.html",
   "date": "2026-12-10", "title": "...", "heading": "...", "byline": "...", "players": "...", "summary": "...",
   "intro": [blocks], "sections": {"<section title>": [blocks]},
   optional: "columns": [groups] (the comparison columns of every data table; see sections.py), "date_from" / "date_to"
   (limits the sets table; "self_before" compares with the player's sets before date_from), "opponent" (head-to-head),
   "frozen": true (T-145)}

Frozen specs (T-145, 2026-12-20): a report whose text was written against the data of its day (e.g. a progress report that a
later one follows up) gets "frozen": true in its spec. `report rebuild` (and `reanalyze --post`, both through rebuild()) skips
it and lists it as skipped; `report build` refuses it, and refuses any spec whose saved spec in reports\\specs\\ is frozen
(the same out name would overwrite the frozen page), unless --force.

Templates (formats): player, mr-band, character, head-to-head, progress, session, matchups, free. Hand-written sections
with no blocks in the spec are dropped. How to write each format: the shotokan-report skill.

Each template section has default data blocks (["section", key, {args}] filled from sf6.db through the metrics registry);
the spec's blocks for that title follow them. A spec title not in the template is added before the last section.
Titles may use {char} and {player}. Blocks are documented in render.py, data sections in sections.py.
"""
import json, os, sqlite3

from . import render, sections

# Report formats (2026-12-10). Each is described for writers in the shotokan-report skill (skill-refs\shotokan-report\formats.md):
# what it answers, which sections are hand-written and the checks. Data sections take the spec's "columns" (comparison groups).
_GROUPS = [('Neutral and footsies', 'Neutral'), ('Offense and oki', 'Offense'), ('Defense', 'Defense'), ('Economy of buttons', 'Button economy'),
           ('Damage, Drive and lethals', 'Drive')]
TEMPLATES = {
    # one player on one character, against comparison groups (default: notable / 1,900+ peers and all notables)
    'player': [
        ('Top 3 things to practice', []),
        ('These sets', [['section', 'subject'], ['section', 'sets']]),
        ('Profile', [['section', 'profile']]),   # 2026-12-17 (T-75): as on the player page
        ('{char} at a glance', [['section', 'glance']]),
        ('Neutral and footsies', [['section', 'metrics', {'group': 'Neutral'}]]),
        ('Anti-airs and jump-ins', [['section', 'metrics', {'keys': ['anti_air_pct', 'jumps_in']}]]),
        ('Offense and oki', [['section', 'metrics', {'group': 'Offense'}]]),
        ('Defense', [['section', 'metrics', {'group': 'Defense'}]]),
        ('Economy of buttons', [['section', 'metrics', {'group': 'Button economy'}]]),
        ('Damage, Drive and lethals', [['section', 'metrics', {'group': 'Drive'}]]),
        ("What's working: keep it", []),
        ('Practice plan', []),
    ],
    # a player against the MR bands (sf6-mr-band-coaching): what takes them to the next band
    'mr-band': [
        ('Top 3 things for a higher MR', []),
        ('These sets', [['section', 'subject'], ['section', 'sets']]),
        ('What separates the MR bands', [['section', 'bands']]),
        ('The same, on {char} only', [['section', 'bands', {'same_char': True}]]),
    ] + [(t, [['section', 'metrics', {'group': g}]]) for t, g in _GROUPS] + [("What's working: keep it", []), ('Practice plan', [])],
    # the players of one character (no subject): who they are, how they compare, what they share
    'character': [
        ('At a glance', [['section', 'roster']]),
        ('How they compare', [['section', 'glance']]),
        ('What they share', []),
        ('What a {char} player can take from each', []),
    ],
    # two players: their sets against each other and side by side
    'head-to-head': [
        ('The short version', []),
        ('Results', [['section', 'h2h']]),
        ('Side by side', [['section', 'glance']]),
    ] + [(t, [['section', 'metrics', {'group': g}]]) for t, g in _GROUPS] + [('Practice plan', [])],
    # the same player over time: columns are date windows ({"player": "@", "date_from": ...})
    'progress': [
        ('This stretch', [['section', 'subject'], ['section', 'sets']]),
        ("The last report's feedback, point by point", []),
        ('At a glance', [['section', 'glance']]),
    ] + [(t, [['section', 'metrics', {'group': g}]]) for t, g in _GROUPS] + [("What's working: keep it", []), ('Practice plan', [])],
    # one session or day of sets against the player's own baseline (columns: the session vs self_before)
    'session': [
        ('The short version', []),
        ('These sets', [['section', 'sets']]),
        ('Against the usual', [['section', 'glance']]),
        ('What cost the most', []),
        ('What worked', []),
        ('Next session', []),
    ],
    # a player's matchups on one character
    'matchups': [
        ('Across all matchups', [['section', 'matchups']]),
        ('Patterns', []),
    ],
    'free': [],   # a topic study: no default sections, the spec's sections in its own order
}


def _player(con, who):
    r = con.execute('select player_id, name from players where cfn_id=? or lower(name)=lower(?) order by player_id limit 1', (who, who)).fetchone()
    if not r:
        r = con.execute('select p.player_id, p.name from player_names n join players p using (player_id) where lower(n.name)=lower(?) limit 1', (who,)).fetchone()
    if not r:
        raise SystemExit(f'no player {who!r}')
    return r


class Frozen(Exception):
    """A frozen spec (T-145): build() refuses it unless force=True; rebuild() skips it."""


def _spec_dir():
    import paths
    return os.path.join(paths.HOME, 'reports', 'specs')


def _load(spec):
    if isinstance(spec, str):
        with open(spec, encoding='utf-8') as f:
            return json.load(f)
    return spec


def frozen(spec, out_dir=None):
    """Why building this spec would touch a frozen report, else None: the spec says "frozen": true, or (building into
    reports\\) the saved spec with the same out name does."""
    spec = _load(spec)
    name = spec['out'].rsplit('.', 1)[0]
    if spec.get('frozen'):
        return f'report {name} is frozen ("frozen": true in its spec)'
    if not out_dir:
        saved = os.path.join(_spec_dir(), name + '.json')
        try:
            if os.path.isfile(saved) and _load(saved).get('frozen'):
                return f'report {name} is frozen ("frozen": true in {saved}) and this build would overwrite it'
        except (OSError, ValueError):
            pass
    return None


def build(spec, db=None, out_dir=None, keep_spec=True, force=False):
    import paths
    spec = _load(spec)
    why = None if force else frozen(spec, out_dir)
    if why:
        raise Frozen(why + ': not built (report build SPEC --force builds it anyway)')
    con = sqlite3.connect(f"file:{db or paths.DB}?mode=ro", uri=True)
    pid, name = _player(con, spec['player']) if spec.get('player') else (None, None)
    cols = spec.get('columns')
    if cols:   # "@" in a group's player means the report's player
        cols = [dict(c, player=pid if c.get('player') == '@' else c.get('player')) if isinstance(c, dict) else c for c in cols]
    ctx = dict(con=con, player_id=pid, name=name, char=spec.get('char'), columns=cols, date_from=spec.get('date_from'), date_to=spec.get('date_to'), opponent=spec.get('opponent'), exclude=set(spec.get('exclude') or []))
    fill = lambda s: s.format(char=sections.CHAR_NAME.get(ctx['char'] or '', ctx['char'] or ''), player=name or '')
    tmpl = [(fill(a), list(b)) for a, b in TEMPLATES[spec.get('template', 'player')]]
    extra = dict(spec.get('sections') or {})
    secs = []
    for title, bs in tmpl:
        secs.append((title, bs + extra.pop(title, [])))
    tail = secs.pop() if secs and extra else None
    secs += list(extra.items())
    if tail:
        secs.append(tail)
    secs = [(a, b) for a, b in secs if b]
    doc = render.page(spec, spec.get('intro') or [], secs, ctx)
    con.close()
    out = os.path.join(out_dir or os.path.join(paths.HOME, 'reports'), spec['out'])
    open(out, 'w', encoding='utf-8', newline='\n').write(doc)
    if keep_spec and not out_dir:   # reports\specs\<name>.json so `report rebuild` can redo it after a data fix (publish reads only *.html)
        sd = os.path.join(paths.HOME, 'reports', 'specs'); os.makedirs(sd, exist_ok=True)
        with open(os.path.join(sd, spec['out'].rsplit('.', 1)[0] + '.json'), 'w', encoding='utf-8') as f:
            json.dump(spec, f, ensure_ascii=False, indent=1)
    return out, len(doc)


def rebuild(names=(), db=None, out_dir=None):
    """Rebuild the saved specs in reports\\specs\\ (all, or those whose path contains one of `names`), never forcing:
    ([(out, bytes)] built, [spec path] skipped as frozen). `report rebuild` and `reanalyze --post` both use it (T-145)."""
    import glob
    built, skipped = [], []
    for sp in sorted(glob.glob(os.path.join(_spec_dir(), '*.json'))):
        if names and not any(n in sp for n in names):
            continue
        if _load(sp).get('frozen'):
            skipped.append(sp)
            continue
        built.append(build(sp, db=db, out_dir=out_dir, keep_spec=False))
    return built, skipped


def _text(blocks):
    """Report blocks as plain text (tables as aligned columns), for `report evidence`."""
    out = []
    for b in blocks:
        if b[0] == 'table':
            rows = [b[1]] + [[str(x) for x in r] for r in b[2]]
            w = [max(len(str(r[i])) for r in rows if i < len(r)) for i in range(len(b[1]))]
            out += ['  '.join(str(c).ljust(w[i]) for i, c in enumerate(r)) for r in rows] + ['']
        elif b[0] in ('p', 'note', 'h3'):
            out += [str(b[1]), '']
    return '\n'.join(out)


def evidence(player, char, date_from=None, date_to=None, ranked=None, vs=(), what=('neutral', 'oki', 'hardest_matchups'), db=None):
    """Print the coaching evidence for a player (the mr-band report format): neutral, oki, hardest matchups, and each `vs` matchup."""
    import paths
    con = sqlite3.connect(f"file:{db or paths.DB}?mode=ro", uri=True)
    pid, name = _player(con, player)
    subj = {'label': name, 'player': pid, 'char': char}
    for k, v in (('date_from', date_from), ('date_to', date_to), ('ranked', ranked)):
        if v is not None: subj[k] = v
    ctx = dict(con=con, player_id=pid, name=name, char=char, columns=[subj], date_from=date_from, date_to=date_to)
    parts = []
    for w in what:
        parts.append(f'## {w}\n' + _text(sections.run(w, ctx)))
    for v in vs:
        parts.append(f'## matchup: {v}\n' + _text(sections.run('matchup', ctx, vs=v) + sections.run('matchup_buttons', ctx, vs=v)))
    con.close()
    return '\n'.join(parts)
