"""Modular reports (2026-12-10): a report = a template (ordered sections) + a spec (subject + hand-written text).

  py cli.py report build SPEC.json       -> reports\\<out>.html (published by shotokan-publish to the Reports page)
  py cli.py report sections               lists the data sections

Spec (JSON):
  {"template": "player", "player": "<name or CFN ID>", "char": "Elena", "out": "name-elena-report-2026-12-10.html",
   "date": "2026-12-10", "title": "...", "heading": "...", "byline": "...", "players": "...", "summary": "...",
   "intro": [blocks], "sections": {"<section title>": [blocks]}}

Each template section has default data blocks (["section", key, {args}] filled from sf6.db through the metrics registry);
the spec's blocks for that title follow them. A spec title not in the template is added before the last section.
Titles may use {char} and {player}. Blocks are documented in render.py, data sections in sections.py.
"""
import json, os, sqlite3

from . import render, sections

TEMPLATES = {
    'player': [
        ('Top 3 things to practice', []),
        ('These sets', [['section', 'subject'], ['section', 'sets']]),
        ('{char} at a glance', [['section', 'glance']]),
        ('Neutral and footsies', [['section', 'metrics', {'group': 'Neutral'}]]),
        ('Anti-airs and jump-ins', [['section', 'metrics', {'keys': ['anti_air_pct', 'jumps_in']}]]),
        ('Offense and oki', [['section', 'metrics', {'group': 'Offense'}]]),
        ('Defense', [['section', 'metrics', {'group': 'Defense'}]]),
        ('Economy of buttons', [['section', 'metrics', {'group': 'Button economy'}]]),
        ('Damage, Drive and lethals', [['section', 'metrics', {'group': 'Drive'}]]),
        ('Practice plan', []),
    ],
    'free': [],   # no default sections: the spec's sections in its own order
}


def _player(con, who):
    r = con.execute('select player_id, name from players where cfn_id=? or lower(name)=lower(?) order by player_id limit 1', (who, who)).fetchone()
    if not r:
        r = con.execute('select p.player_id, p.name from player_names n join players p using (player_id) where lower(n.name)=lower(?) limit 1', (who,)).fetchone()
    if not r:
        raise SystemExit(f'no player {who!r}')
    return r


def build(spec, db=None, out_dir=None):
    import paths
    if isinstance(spec, str):
        spec = json.load(open(spec, encoding='utf-8'))
    con = sqlite3.connect(f"file:{db or paths.DB}?mode=ro", uri=True)
    pid, name = _player(con, spec['player']) if spec.get('player') else (None, None)
    ctx = dict(con=con, player_id=pid, name=name, char=spec.get('char'))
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
    return out, len(doc)
