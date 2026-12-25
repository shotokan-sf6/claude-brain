r"""Guard type per move from frame data (T-173, shog 2026-12-22; grill Q1-Q7 in the ticket's last note).

How a move must be blocked: low (crouching), mid (either way), overhead (standing), throw (can't be blocked), none (not an
attack: stances, movement, parries) and unblockable (no SF6 move carries it in the source yet). The source is the FAT app's
`atkLvl` per move (github.com/D4RKONION/FAT, src/js/constants/framedata/SF6FrameData.json; the downloaded file stays outside
the repos in work\fat-framedata-2026-12-16\), which writes the Japanese attack levels: H = jodan "high" (blocks standing or
crouching: a mid), M = chudan "middle" (an overhead), L = gedan (a low), T = throw, no value = not an attack. A multi-hit
code (`L*H`, `M*H`, `LH`, ...) keeps every hit in `hits`; the move's guard is its first hit's (grill Q2).

`frame_data\<char>.json` gets an internal key (like `invuln_moves`, never shipped: framedata.PUBLIC leaves it out, T-118):

  guard       {"<FAT input>": {"guard": "low", "hits": "L*H", "name": "<move name>", "jump": true?}}  every move FAT lists;
              jump = the move is done in the air (input j. / 7 / 8 / 9 / "(air)"), so jump-ins can be left out of the
              ground-overhead counts; the same input twice (Jamie's drink levels) keeps the first unless the guard differs
  guard_note  the source line

  build(fat_path, dry=False, frame_dir=None)  -> {char: summary}; writes `guard` / `guard_note` into each frame_data file
  lookup(char, label)          -> {"guard", "hits", "name", "jump", "input"} for an analyzer label or input, or None
  guard_of(char, label)        -> 'low' / 'mid' / 'overhead' / 'throw' / 'none' / 'unblockable' / None (unknown)
  is_jump(char, label)         -> True / False / None
  starter_guards(con, set_key) -> fills hits.starter_guard for a set (None: every set); NULL when unmatched
  store / fill_all / backfill  -> starter_guard + the gd_* counters in set_stats / game_stats (low- and ground-overhead-
                                  started combos: gd_low_n / gd_low_dmg / gd_oh_n / gd_oh_dmg, gd_known the coverage base)
  coverage(con)                -> matched / unmatched starters, top unmatched labels per character

Labels: hits.starter holds inputs for normals ('2MK', 'j.HK', '82HP', '9HK'), 'Throw', 'Drive Impact', 'Drive Reversal' and
labels for specials and supers ('Cannon Spike (OD)', "Hooligan > Razor's Edge Slicer", 'SA1 Spin Drive Smasher'). lookup
tries, in order: the generic labels (GENERIC), the input itself, a jump label against the FAT jump inputs, the character's
`aliases` (strength / OD as invuln.lookup), super levels by the wiki's cmnName, then the move name (invuln._norm, follow-ups by
their last part after ' > '). When several FAT rows match and their guards differ (a label without the strength that decides
it: JP Torbalan M = overhead, H = low), the answer is None: unknown, never a guess.

Capcom first (T-186 Q4, shog 2026-12-22): when frame_data\capcom\<char>.json exists (Capcom's official Properties
column, shotokan/capcom.py: "High" = mid, "Mid" = overhead, "Low", "Throw"), lookup runs the same matching on Capcom's rows
first and falls back to the FAT rows when Capcom has no answer; the row says which (`source` 'capcom' / 'fat'). Our measured
guard (T-174: a hit on a standing blocker is a low, on a crouching blocker an overhead) isn't built yet; when it is, it is
the cross-check. `cross_check(char)` lists the moves where Capcom and FAT disagree; `capcom_effect(con)` counts the hits
rows whose starter_guard would change (read-only; `cli.py framedata capcom-guard`).

  py tools\cli.py guard build FAT_JSON [--dry] | show CHAR | backfill [--set KEY] [--dry] | coverage
"""
import collections as C
import functools, json, os, re

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME_DATA = os.path.join(TOOLS, 'frame_data')
SOURCE = ('FAT atkLvl (github.com/D4RKONION/FAT, src/js/constants/framedata/SF6FrameData.json; H = jodan, a mid; M = chudan, an '
          'overhead; L = low; T = throw; none = not an attack), file dated {date}, pulled {pulled}; built by shotokan/guard.py (T-173)')
NOTE = ('. guard: per FAT input, guard = the first hit\'s (low / mid / overhead / throw / none / unblockable), hits = the raw '
        'atkLvl code (one letter per hit, * between hits), name = the FAT move name, jump = done in the air (left out of the '
        'ground-overhead counts). Internal: never shipped (T-118).')

GUARDS = ('low', 'mid', 'overhead', 'throw', 'none', 'unblockable')
CODE = {'H': 'mid', 'L': 'low', 'M': 'overhead', 'T': 'throw', 'U': 'unblockable'}
# analyzer labels that name a system move, not a character's -> the FAT input
GENERIC = {'Throw': 'LPLK', 'Back Throw': '4LPLK', 'Air Throw': 'LPLK (air)', 'Drive Impact': 'HPHK', 'Drive Reversal': '6HPHK',
           'Drive Parry': 'MPMK', 'Drive Rush': 'MPMK / 66 (cancel)'}
# analyzer label (no strength, parentheses dropped) -> the FAT move name, where the names don't match by invuln._norm; keyed by
# (character slug, invuln._norm of the label) so 'Scissor Kicks (M/H)' and 'M Bison' / 'M.Bison' meet the same entry
NAME_ALIASES = {
    ('elena', 'spinningscythe'): 'Spin Scythe',
    ('mbison', 'scissorkicks'): 'Double Knee Press',   # the same 236K (SF6's in-game name)
}
_JUMP_INPUT = re.compile(r'^(?:j\.|[789](?:\s|[LMH]|[0-9]|$)|7 or|8 or)|\((?:stock \+ )?air\)|\d\(air\)', re.I)
_JUMP_LABEL = re.compile(r'^(?:j\.|[789][0-9]?(?:[LMH][PK]|PP|KK))')
_NORMAL = re.compile(r'^[1-9][LMH][PK]$')
_STRENGTH = re.compile(r'(.*?) \((L|M|H|OD)\)$')
_SUPER = re.compile(r'^(?:(SA[123])\b|Critical Art\b|CA\b)')


def _slug(char):
    return re.sub(r'[^a-z]', '', (char or '').lower())


def guard_of_code(code):
    """FAT atkLvl -> the first hit's guard: H mid, L low, M overhead, T throw (U unblockable if it ever appears); no code
    -> 'none'; an unknown letter -> None. 'LH' (no separator) is the wiki's own code for a mid that FAT left untranslated
    (Lily's Condor Wind attack and taunt; the wiki writes LH = blockable low or high), not a low then a mid."""
    if code is None or str(code).strip() == '': return 'none'
    if str(code).strip().upper() == 'LH': return 'mid'
    return CODE.get(str(code).strip()[0].upper())


def is_jump_input(inp):
    return bool(_JUMP_INPUT.search(inp or ''))


def build(fat_path, dry=False, pulled=None, file_date=None, frame_dir=None):
    """Write `guard` / `guard_note` into every frame_data file FAT has a character for. Returns {char: summary}."""
    import datetime as dt
    fd_dir = frame_dir or FRAME_DATA
    fat = json.load(open(fat_path, encoding='utf-8'))
    pulled = pulled or dt.date.today().isoformat()
    file_date = file_date or dt.date.fromtimestamp(os.path.getmtime(fat_path)).isoformat()
    summary = {}
    for char, blk in fat.items():
        path = os.path.join(fd_dir, _slug(char) + '.json')
        if not os.path.exists(path):
            summary[char] = 'no frame_data file'; continue
        moves, odd = {}, []
        for sec in blk.get('moves', {}).values():
            for name, m in sec.items():
                inp = (m.get('numCmd') or name).strip()
                code = m.get('atkLvl')
                g = guard_of_code(code)
                if g is None: odd.append(f'{inp} {code!r}')
                e = dict(guard=g, hits=code, name=m.get('moveName') or name)
                if m.get('cmnName'): e['cmn'] = m['cmnName']
                if is_jump_input(inp): e['jump'] = True
                key = inp
                if key in moves:
                    if moves[key]['guard'] == g: continue      # the same move again (Jamie's drink levels)
                    key = f'{inp} [{name}]'
                moves[key] = e
        fd = json.load(open(path, encoding='utf-8'))
        new = dict(fd, guard=moves, guard_note=SOURCE.format(date=file_date, pulled=pulled) + NOTE)
        summary[char] = dict(moves=len(moves), by_guard=dict(C.Counter(e['guard'] for e in moves.values())), unknown_codes=odd)
        if not dry and new != fd:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(new, f, ensure_ascii=False, indent=1)
    clear_cache()
    return summary


SOURCES = ('capcom', 'fat')   # T-186 Q4: Capcom's Properties first, then FAT's atkLvl


def clear_cache():
    lookup.cache_clear(); _lookup.cache_clear(); _moves.cache_clear()
    from . import capcom as CC
    CC.clear_cache()


@functools.lru_cache(maxsize=None)
def _moves(char, source='fat'):
    """(guard rows, aliases, alternatives) for a character from one source ('fat': frame_data's `guard` key; 'capcom':
    frame_data\\capcom\\<char>.json through capcom.guard_rows), or None without that data. alternatives: the single inputs
    a FAT 'X or Y' input stands for ('4 or 6MP' -> 4MP and 6MP, '7 or 9HK' -> 7HK and 9HK, '1 or 2 or 3LK (air)' -> 2LK
    (air)), each -> [(FAT input, row)]."""
    p = os.path.join(FRAME_DATA, _slug(char) + '.json')
    fd = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
    if source == 'capcom':
        from . import capcom as CC
        cc = CC.load(char, os.path.join(FRAME_DATA, CC.CAPCOM_DIR))
        if not cc: return None
        moves = CC.guard_rows(cc)
    else:
        if 'guard' not in fd: return None
        moves = fd.get('guard') or {}
    alts = C.defaultdict(list)
    for k, e in moves.items():
        m = _ALT.match(k)
        if not m: continue
        for d in re.findall(r'\d', m.group(1)):
            alt = d + m.group(2)
            if alt not in moves: alts[alt].append((k, e))
    return moves, fd.get('aliases') or {}, dict(alts)


_ALT = re.compile(r'^((?:\d or )+\d)\+?([^ ].*)$')


def _entry(key, e, jump=None):
    out = dict(e, input=key.split(' [')[0])
    out['jump'] = bool(e.get('jump')) if jump is None else jump
    return out


def _agree(cands):
    """One answer from candidate (key, row) pairs: the first when they all have the same guard and jump flag, else None."""
    if not cands: return None
    if len({(e['guard'], bool(e.get('jump'))) for _, e in cands}) != 1: return None
    return cands[0]


def _norm(s):
    from .invuln import _norm as n
    return n((s or '').replace("'s ", ' '))


def _last(name):
    return _norm((name or '').split(' > ')[-1])


def _strength_of(key, e):
    n, c = e.get('name') or '', key
    if re.match(r'^(OD|EX) ', n) or re.search(r'(PP|KK)\b', c): return 'OD'
    mm = re.match(r'^([LMH])[PK] ', n) or re.match(r'^(Light|Medium|Heavy) ', n) or re.search(r'\d([LMH])[PK]\b', c)
    return {'Light': 'L', 'Medium': 'M', 'Heavy': 'H'}.get(mm.group(1), mm.group(1)) if mm else None


def _split_strength(label):
    """'Cannon Spike (OD)' -> ('Cannon Spike', 'OD'); 'Arrow Kick (L) (OD)' -> OD; 'Dégagé (HK, overhead)' and
    'Sun Flare (H, 1 stock)' -> H; else (label, None)."""
    m = _STRENGTH.match(label)
    base, st = (m.group(1), m.group(2)) if m else (label, None)
    m2 = _STRENGTH.match(base)
    if m2: base, st = m2.group(1), 'OD' if st == 'OD' else (st or m2.group(2))
    if not st:
        m3 = re.search(r'\((?:([LMH])[PK]?|(OD))(?:,[^)]*)?\)', base)
        if m3: st = m3.group(1) or 'OD'
    return base, st


def _jump_lookup(moves, alts, label):
    """'j.HK', '9HK', '79HK', '82HP', '88HP', 'j.2K (drill)' -> the FAT jump row(s) with that button (and direction)."""
    lab = re.sub(r'\s*\(.*\)$', '', label)
    m = re.match(r'^(?:j\.|([789]))([0-9]?)((?:[LMH][PK])|PP|KK|[PK])$', lab)
    if not m: return None
    dirn, sub, btn = m.group(1), m.group(2), m.group(3)
    if dirn and sub in ('7', '9'): dirn, sub = sub, ''   # 79HK: a diagonal jump's HK
    rows = [(k, e) for k, e in moves.items() if e.get('jump')] + [(a, e) for a, kes in alts.items() for _, e in kes if e.get('jump')]
    b = btn if btn[0] in 'LMH' else f'[LMH]?{btn}'
    if sub:   # a jumping command normal: 82HP / j.2HP -> '9 > 2HP', '7 or 8 or 9 > 2HP', '2HP (air)'; 88HP -> '8 > 8HP'
        rx = re.compile(rf'(?:> {sub}{b}$|^{sub}{b} \(air\)$)')
        return _agree([(k, e) for k, e in rows if rx.search(k)])
    rx = re.compile(rf'^(?:{dirn or "[789]"}|j\.){b}$') if dirn in ('7', '9') else re.compile(rf'^(?:8|j\.){b}$')
    hit = _agree([(k, e) for k, e in rows if rx.match(k)])
    return hit or _agree([(k, e) for k, e in rows if re.match(rf'^(?:[789]|j\.){b}$', k)])


@functools.lru_cache(maxsize=None)
def lookup(char, label, sources=SOURCES):
    """The guard row for an analyzer label or input (module doc), with 'input', 'jump' and 'source' (the first source in
    `sources` that answers: Capcom, then FAT); None when no source has a guard for it or the matching rows disagree."""
    for src in sources:
        e = _lookup(char, label, src)
        if not e or e.get('guard') is None: continue   # Capcom unknown: ask FAT
        if src == 'capcom' and e['guard'] == 'none' and ('>' in str(label) or '~' in str(label)) and '>' not in str(e.get('input') or ''):
            continue   # 'Quick Dash > Forward Step Kick' found only its non-hitting first part: ask FAT
        return dict(_own_hit(label, e), source=src)
    return None


def _own_hit(label, e):
    """A target combo's row lists the hits of every press ('L*M', Guile's 2MK~6MP); the label names its last press, so that hit's
    guard is the move's: 'Drake Fang (2MK~6MP)' is the overhead, not the low 2MK before it (T-219)."""
    from . import movelabels as MV
    steps = (MV.input_of(str(label)) or '').split('~')
    hits = str(e.get('hits') or '').split('*')
    if len(steps) < 2 or not _NORMAL.match(steps[0].replace('j.', '5')) or len(hits) != len(steps) or len((e.get('input') or '').split(' > ')) != len(steps): return e
    return dict(e, guard=guard_of_code(hits[-1]))


@functools.lru_cache(maxsize=None)
def _lookup(char, label, source='fat'):
    mv = _moves(char, source)
    if mv is None or not label: return None
    moves, aliases, alts = mv
    from . import movelabels as MV
    inp = MV.input_of(label.strip())
    label = MV.ref_label(label.strip())   # T-219: 'Shadow Slide (Sprint~MK)' -> 'Sprint > Shadow Slide', no drink mark
    jump_label = bool(_JUMP_LABEL.match(label))
    # 1. system moves and plain inputs
    if label in GENERIC or label == 'Throw attempt':
        t = GENERIC.get(label, 'LPLK')
        if t in moves: return _entry(t, moves[t])
        if t.endswith('LPLK'):   # a character whose throw is listed by direction (5LPLK)
            hit = _agree([(k, e) for k, e in moves.items() if re.match(rf'^[1-9]?{t[:-4]}LPLK$', k) and e['guard'] == 'throw'][:1])
            return _entry(*hit) if hit else None
        return None
    if label in moves: return _entry(label, moves[label], True if jump_label else None)
    if '[' in (inp or '') and inp in moves: return _entry(inp, moves[inp], True if jump_label else None)   # '5[HP] (charged)' (T-219)
    if '~' in (inp or '') and _NORMAL.match(inp.split('~')[0].replace('j.', '5')):   # a target combo by its inputs, before its name (its steps share one)
        from .capcom import label_input
        for k in (inp.replace('~', ' > '), (label_input(label) or '').replace('~', ' > ')):
            if k in moves: return _entry(k, moves[k])
    if label in alts:
        hit = _agree(alts[label])
        if hit: return _entry(hit[0], hit[1], True if jump_label else None)
    m = re.match(r'^Target combo \(([1-9]?[LMH][PK])', label, re.I) or re.match(r'^([1-9][LMH][PK]) ?[>~].*target combo$', label, re.I)
    if m and m.group(1) in moves: return _entry(m.group(1), moves[m.group(1)])
    if jump_label:
        hit = _jump_lookup(moves, alts, label)
        return _entry(*hit, jump=True) if hit else None
    if _NORMAL.match(label): return None   # a ground normal FAT doesn't list under that input
    base, st = _split_strength(label)
    # 2. the character's aliases (label -> input, '?' takes the strength, OD doubles the button, '~' is a follow-up)
    a = aliases.get(label) or aliases.get(base) or aliases.get(MV.alias_label(label))
    if a:
        a = a.replace('~', ' > ')
        if '?' in a and st:
            a = re.sub(r'\?([PK])', lambda x: x.group(1) * 2, a) if st == 'OD' else a.replace('?', st)
        for k in (a, a.replace('j.', '') + ' (air)'):
            if k in moves: return _entry(k, moves[k])
        rx = re.compile('^' + re.escape(a).replace(r'\?', '[LMH]').replace(r'j\.', '') + r'(?: \((?:air|[^)]*stock[^)]*)\))?$')
        hit = _agree([(k, e) for k, e in moves.items() if rx.match(k)])   # every strength / stock row, when they agree
        if hit: return _entry(*hit)
    # 3. supers by level: 'SA1 Spin Drive Smasher', 'Critical Art (Delta Red Assault)'
    m = _SUPER.match(base)
    if m:
        from .invuln import level_of
        lvl = m.group(1) or 'CA'
        for k, e in moves.items():
            if level_of(e.get('cmn')) == lvl: return _entry(k, e)
        return None
    # 4. the move name
    nb = _norm(base)
    nb = _norm(NAME_ALIASES.get((_slug(char), nb)) or _inv_alias(char, base))
    if not nb: return None
    names = {k: _norm(e.get('name')) for k, e in moves.items()}
    cands = [(k, e) for k, e in moves.items() if names[k] == nb]
    if not cands:   # a follow-up: 'Hooligan > Reverse Edge', 'Quick Dash > Thunder Kick', 'Entrapment (Sinister Slide grab)'
        last = _last(base)
        cands = [(k, e) for k, e in moves.items() if last and (_last(e.get('name')) == last or names[k] == last)]
        if ' > ' in base and len(cands) > 1:   # the starter's name too, when it tells them apart
            first = _norm(base.split(' > ')[0])
            narrowed = [(k, e) for k, e in cands if first and first in names[k]]
            cands = narrowed or cands
    if not cands:   # one name inside the other ("Vertical Rolling" / "Vertical Rolling Attack")
        cands = [(k, e) for k, e in moves.items() if len(nb) >= 5 and names[k] and (nb in names[k] or names[k] in nb)
                 and ' > ' not in (e.get('name') or '')]
    if not jump_label and any(not e.get('jump') for _, e in cands):   # a ground label: the air versions aren't it
        cands = [(k, e) for k, e in cands if not e.get('jump')]
    if st:
        hit = [(k, e) for k, e in cands if _strength_of(k, e) == st]
        if hit: cands = hit
        elif st == 'OD' and not (' > ' in base and len(cands) == 1): return None   # (a follow-up listed once stands for every version, T-219); an OD label with no OD row: unknown rather than the meterless version
    hit = _agree(cands)
    return _entry(*hit) if hit else None


def _inv_alias(char, base):
    from .invuln import NAME_ALIASES as IA
    return IA.get((char, base), base)


def guard_of(char, label):
    e = lookup(char, label)
    return e['guard'] if e else None


def is_jump(char, label):
    e = lookup(char, label)
    return e['jump'] if e else None


# ---------------------------------------------------------------- hits.starter_guard and the counters

KEYS = ('gd_low_n', 'gd_low_dmg', 'gd_oh_n', 'gd_oh_dmg', 'gd_known')


def starter_guards(con, set_key=None):
    """Fill hits.starter_guard (NULL when the starter isn't matched) for one set or every set. Returns (rows, matched)."""
    q = 'SELECT hit_id, attacker_char, starter FROM hits' + (' WHERE set_key = ?' if set_key else '')
    rows = con.execute(q, (set_key,) if set_key else ()).fetchall()
    upd = [(guard_of(ch, st), hid) for hid, ch, st in rows]
    con.executemany('UPDATE hits SET starter_guard = ? WHERE hit_id = ?', upd)
    return len(upd), sum(1 for g, _ in upd if g)


def _counts(rows):
    """rows: (replay_id, attacker_id, attacker_char, starter, starter_guard, damage) -> {(replay_id|None, player): counters}."""
    out = C.defaultdict(lambda: dict.fromkeys(KEYS, 0))
    for rid, att, ch, st, g, dmg in rows:
        if att is None: continue
        for key in ((None, att), (rid, att)):
            d = out[key]
            if g: d['gd_known'] += 1
            if g == 'low':
                d['gd_low_n'] += 1; d['gd_low_dmg'] += dmg or 0
            elif g == 'overhead' and not is_jump(ch, st):
                d['gd_oh_n'] += 1; d['gd_oh_dmg'] += dmg or 0
    return out


def _write(con, games, counts):
    """games: [(set_key, replay_id, p1, p2, c1, c2)]; every player of every game gets every key (0 when none)."""
    srow, grow = {}, []
    for sk, rid, p1, p2, c1, c2 in games:
        for p, ch in ((p1, c1), (p2, c2)):
            if p is None: continue
            d = counts.get((rid, p)) or dict.fromkeys(KEYS, 0)
            s = srow.setdefault((sk, p), dict.fromkeys(KEYS, 0))
            for k in KEYS:
                s[k] += d[k]; grow.append((sk, rid, p, ch, k, d[k]))
    con.executemany('INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)',
                    [(sk, p, k, v) for (sk, p), d in srow.items() for k, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)', grow)
    return {p: d for (sk, p), d in srow.items()}


_GAMES = 'SELECT set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games'
_HITS = 'SELECT replay_id, attacker_id, attacker_char, starter, starter_guard, damage FROM hits'


def store(con, set_key):
    """The ingest step `guard`: hits.starter_guard for the set, then the gd_* counters. Returns {player_id: counters}."""
    starter_guards(con, set_key)
    games = con.execute(_GAMES + ' WHERE set_key = ?', (set_key,)).fetchall()
    return _write(con, games, _counts(con.execute(_HITS + ' WHERE set_key = ?', (set_key,))))


def fill_all(con, only=None):
    """Every set (or the sets whose key starts with `only`): starter_guard and the counters in one pass. Returns coverage()."""
    if only:
        keys = [r[0] for r in con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (only + '%',))]
        from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
        for k in keys:
            store(con, k); _chunk(con)
    else:
        starter_guards(con)
        games = con.execute(_GAMES + ' WHERE set_key IS NOT NULL').fetchall()
        _write(con, games, _counts(con.execute(_HITS)))
    return coverage(con, only)


def backfill(db, only=None, dry=False):
    """`cli.py guard backfill`: fill_all on the database (backed up first, under the writer lock), or with dry=True on a
    VACUUM INTO copy in a temp folder that is deleted afterwards (the live database untouched). Returns coverage()."""
    import shutil, sqlite3, tempfile
    from . import store as STORE
    if not dry:
        print('backup:', STORE.backup_recent(db, 'guard-backfill'))
        con = STORE.connect(db)
        try:
            cov = fill_all(con, only); con.commit()
        finally:
            con.close()
        return cov
    tmp = tempfile.mkdtemp(prefix='guard-dry-')
    try:
        copy = os.path.join(tmp, 'sf6.db')
        ro = sqlite3.connect(f'file:{db}?mode=ro', uri=True); ro.execute('VACUUM INTO ?', (copy,)); ro.close()
        con = STORE.connect(copy)   # ensure() on the copy adds the column (and runs migration 0034 when it is pending)
        try:
            cov = fill_all(con, only); con.commit()
        finally:
            con.close()
        return cov
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def coverage(con, only=None, top=8):
    """{'hits', 'matched', 'unmatched', 'by_guard', 'chars': {char: {'hits', 'unmatched', 'top': [(label, n)]}}} from the stored
    hits.starter_guard; a character without guard data in frame_data is listed with 'no_data'."""
    w, a = (' WHERE set_key LIKE ?', (only + '%',)) if only else ('', ())
    tot, by, chars = 0, C.Counter(), {}
    for ch, st, g, n in con.execute(f'SELECT attacker_char, starter, starter_guard, COUNT(*) FROM hits{w} GROUP BY 1, 2, 3', a):
        tot += n; by[g or 'unmatched'] += n
        c = chars.setdefault(ch, dict(hits=0, unmatched=0, top=C.Counter(), no_data=all(_moves(ch, s_) is None for s_ in SOURCES)))
        c['hits'] += n
        if not g: c['unmatched'] += n; c['top'][st] += n
    for c in chars.values(): c['top'] = c['top'].most_common(top)
    return dict(hits=tot, matched=tot - by['unmatched'], unmatched=by['unmatched'], by_guard=dict(by), chars=chars)


def coverage_text(cov):
    t = cov['hits'] or 1
    L = [f"starters matched: {cov['matched']:,} of {cov['hits']:,} hits rows ({100 * cov['matched'] / t:.1f}%); unmatched {cov['unmatched']:,}",
         'by guard: ' + ', '.join(f'{g} {n:,}' for g, n in sorted(cov['by_guard'].items(), key=lambda x: -x[1]))]
    for ch, c in sorted(cov['chars'].items(), key=lambda x: -x[1]['unmatched']):
        if not c['unmatched']: continue
        tops = ', '.join(f'{lab} {n}' for lab, n in c['top'])
        L.append(f"  {ch}: {c['unmatched']:,} of {c['hits']:,} unmatched{' (no guard data in frame_data)' if c['no_data'] else ''}: {tops}")
    return '\n'.join(L)


def show(char):
    L = []
    for src, title in (('capcom', 'Capcom Properties'), ('fat', 'FAT atkLvl')):
        mv = _moves(char, src)
        if mv is None: continue
        moves = mv[0]   # (rows, aliases, alternatives); T-186: unpacking two of three raised
        by = C.defaultdict(list)
        for k, e in moves.items(): by[e['guard']].append(f"{k}{' (jump)' if e.get('jump') else ''}{'' if (e.get('hits') or '') in ('H', 'L', 'M', 'T', '') else ' [' + e['hits'] + ']'}")
        L += [f'{char}: guard per input ({title}, first hit)'] + [f'  {g}: {", ".join(v)}' for g in GUARDS + (None,) for v in [by.get(g)] if v]
    return '\n'.join(L) or f'{char}: no guard data in frame_data (run cli.py guard build FAT_JSON, or framedata capcom-build)'


# ---------------------------------------------------------------- Capcom vs FAT (T-186)

def cross_check(char):
    """[(capcom input, capcom name, capcom guard, fat guard)] for the Capcom rows whose FAT answer (the same lookup on the
    input, then the name) differs; rows FAT has no answer for are left out."""
    mv = _moves(char, 'capcom')
    if mv is None or _moves(char, 'fat') is None: return []
    out = []
    for k, e in mv[0].items():
        if e.get('guard') is None: continue
        inp = k.split(' [')[0]
        f = _lookup(char, inp, 'fat') or _lookup(char, e.get('name') or '', 'fat')
        if f and (f['guard'], bool(f.get('jump'))) != (e['guard'], bool(e.get('jump'))) and f['guard'] != e['guard']:
            out.append((inp, e.get('name'), e['guard'], f['guard']))
    return out


def capcom_effect(con, top=15):
    """What Capcom first changes in hits.starter_guard, read-only: {'rows', 'changed', 'newly_known', 'now_unknown',
    'by_change': Counter((old, new) -> rows), 'top': [(char, starter, old, new, rows)]}. old = FAT only (what is stored
    now), new = Capcom then FAT."""
    res = dict(rows=0, changed=0, newly_known=0, now_unknown=0, by_change=C.Counter(), top=[])
    lst = []
    for ch, st, n in con.execute('SELECT attacker_char, starter, COUNT(*) FROM hits GROUP BY 1, 2'):
        res['rows'] += n
        old = lookup(ch, st, ('fat',)); new = lookup(ch, st)
        og, ng = old and old['guard'], new and new['guard']
        if og == ng: continue
        res['changed'] += n; res['by_change'][(og, ng)] += n
        if og is None: res['newly_known'] += n
        if ng is None: res['now_unknown'] += n
        lst.append((ch, st, og, ng, n))
    res['top'] = sorted(lst, key=lambda r: -r[4])[:top]
    return res


def capcom_effect_text(res):
    L = [f"hits rows: {res['rows']:,}; starter_guard would change on {res['changed']:,} "
         f"(newly known {res['newly_known']:,}, now unknown {res['now_unknown']:,})",
         'by change (FAT only -> Capcom first): ' + ', '.join(f'{a or "unknown"} -> {b or "unknown"} {n:,}' for (a, b), n in res['by_change'].most_common())]
    L += [f'  {ch} {st}: {og or "unknown"} -> {ng or "unknown"} ({n:,} rows)' for ch, st, og, ng, n in res['top']]
    return '\n'.join(L)
