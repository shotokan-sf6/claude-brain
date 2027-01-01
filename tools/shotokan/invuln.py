r"""Move invincibility from frame data (2026-12-16, shog: "take invincibility from frame data, not from move names").

`frame_data\<char>.json` gets two keys from the SuperCombo wiki's invincibility notes, as the FAT app carries them
(github.com/D4RKONION/FAT, src/js/constants/framedata/SF6FrameData.json, `extraInfo` per move; the wiki itself blocks
fetches). The downloaded file stays outside the repos (work\fat-framedata-2026-12-16\); only the frame ranges are kept.

  invuln        {"SA1": true, "SA2": false, "SA3": true, "CA": true}: the super can beat a meaty from frame 1 (the format
                reversal.py has read since 2026-12-15 for super eligibility and burnout insurance)
  invuln_moves  {"<wiki input>": {"name", "cmn", "startup", "full": [a, b], "strike": [a, b], "throw": [a, b],
                "air": [a, b], "projectile": [a, b], "armor": [1, b], "counter": [1, b], "reversal": bool}} for every special and super (no range = the wiki
                notes no invincibility: not a reversal) and every other move with an invincibility note
  move_names    {"<FAT input>": "<move name>"} for every normal (target combos and command normals included: "6HK": its
                name), T-132: the name the frame data tab shows on hover (moveframes.common_name); names only, no values

A move is a **reversal** (beats a meaty strike from frame 1) when its notes say fully, strike-and-throw or strike invincible
starting at frame 1 (whole body). Anti-air-only ("invincible to airborne attacks"), projectile-only, partial-body ("lower
body is strike invincible") and conditional notes ("the version canceled from ... remains fully invincible", "only
invincible on frames 1-9 if you charge") don't make a reversal. Drive Reversal's "(blockstun) / frames 1-20 (reversal)"
keeps the reversal range.

  build(fat_path, dry=False)        -> {char: summary}; writes the keys into each frame_data file
  lookup(char, label, level=None)   -> the move's entry (with 'reversal') or None when frame data doesn't have the move
  is_reversal(char, label, level)   -> True / False / None (unknown)
  reversal_class(char, label, level) -> 'invincible' / 'armor' (armor or counter from frame 1) / 'none' / None (unknown)
  anti_air(char, label)             -> True for an anti-air special or super by its invincibility (T-321)
  anti_air_motions(char)            -> {(motion, 'P' / 'K')} of the anti-air specials: {('623', 'K')} for Cammy

  py tools\cli.py invuln build FAT_JSON [--dry] | show CHAR
"""
import functools, json, os, re

from . import movelabels as MV

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME_DATA = os.path.join(TOOLS, 'frame_data')
SOURCE = ('SuperCombo wiki invincibility notes via FAT (github.com/D4RKONION/FAT, src/js/constants/framedata/SF6FrameData.json, '
          'extraInfo), file dated {date}, pulled {pulled}; built by shotokan/invuln.py')

_RANGE = r'(?:on |during )?frames? (\d+)\s*[-~]\s*(\d+)'
_KINDS = (
    (re.compile(r'^Fully invincible ' + _RANGE, re.I), ('full',)),
    (re.compile(r'^Strike (?:and|/) Throw(?: / Projectile)? invincible ' + _RANGE, re.I), ('strike', 'throw')),
    (re.compile(r'^Strike invincible ' + _RANGE, re.I), ('strike',)),
    (re.compile(r'^Throw invincible ' + _RANGE, re.I), ('throw',)),
    (re.compile(r'^Projectile invincible ' + _RANGE, re.I), ('projectile',)),
    (re.compile(r'^Invincible (?:only )?(?:to|against) airborne (?:attacks|strikes) ' + _RANGE, re.I), ('air',)),
)
_NONE = re.compile(r'^No (?:form of )?invincibility', re.I)
# not invincibility, but it beats a meaty strike from frame 1: armor ("2 hits of armor on frame 1 and onward") and counters
# ("Counters Strikes and Ground Throws (but not projectiles) frames 1-20"); kept apart so they never count as invincible
_ARMOR = re.compile(r'^(\d+) hits? of armor on frames? 1(?![0-9])(?:\s*[-~]\s*(\d+))?', re.I)
_COUNTER = re.compile(r'^Counters (?:Strikes|Ground Throws|all)[^.]*?frames? 1\s*[-~]\s*(\d+)', re.I)
_REV_RANGE = re.compile(r'frames (\d+)\s*-\s*(\d+) \(reversal\)', re.I)
_LEVEL = re.compile(r'^(?:Super (?:Art )?Level ([123])(?: \((?!air|stock \+ air)[^)]*\))?|(Critical Art))$', re.I)


def level_of(cmn):
    """The wiki's cmnName -> SA1 / SA2 / SA3 / CA ('Super Art Level 1', 'Super Level 1', 'Super Art Level 1 (0 stock)',
    'Super Art Level 2 (bad)'); None for air versions and follow-ups ('Super Art Level 2 > HP', '... (air)')."""
    m = _LEVEL.match((cmn or '').strip())
    if not m: return None
    return 'CA' if m.group(2) else 'SA' + m.group(1)


def _slug(char):
    return re.sub(r'[^a-z]', '', (char or '').lower())


def parse(extra):
    """extraInfo strings -> {'full': [a, b], ...} (first range of each kind), {'none': True}, or {}."""
    out = {}
    for item in extra or []:
        for seg in str(item).split(' | '):
            seg = seg.strip()
            if _NONE.match(seg): out.setdefault('none', True); continue
            m = _ARMOR.match(seg)
            if m: out.setdefault('armor', [1, int(m.group(2)) if m.group(2) else None]); continue
            m = _COUNTER.match(seg)
            if m: out.setdefault('counter', [1, int(m.group(1))]); continue
            for rx, kinds in _KINDS:
                m = rx.match(seg)
                if not m: continue
                a, b = int(m.group(1)), int(m.group(2))
                r = _REV_RANGE.search(seg)
                if r: a, b = int(r.group(1)), int(r.group(2))
                for k in kinds: out.setdefault(k, [a, b])
                break
    if len(out) > 1: out.pop('none', None)
    return out


def reversal_of(entry):
    """Beats a meaty strike from frame 1: fully or strike invincible starting at frame 1."""
    return any((entry.get(k) or [0])[0] == 1 for k in ('full', 'strike'))


def build(fat_path, dry=False, pulled=None, file_date=None):
    import datetime as dt
    fat = json.load(open(fat_path, encoding='utf-8'))
    pulled = pulled or dt.date.today().isoformat()
    file_date = file_date or dt.date.fromtimestamp(os.path.getmtime(fat_path)).isoformat()
    summary = {}
    for char, blk in fat.items():
        path = os.path.join(FRAME_DATA, _slug(char) + '.json')
        if not os.path.exists(path):
            summary[char] = 'no frame_data file'; continue
        moves, levels, names = {}, {}, {}
        for sec in blk.get('moves', {}).values():
            for name, m in sec.items():
                if m.get('moveType') == 'normal' and m.get('numCmd'):
                    names.setdefault(m['numCmd'], m.get('moveName') or name)   # T-132
                inv = parse(m.get('extraInfo'))
                cmn = m.get('cmnName') or ''
                lvl = level_of(cmn)
                if not inv and not lvl and m.get('moveType') not in ('special', 'super'): continue
                e = dict(name=m.get('moveName') or name, cmn=cmn or None, startup=m.get('startup'), **inv)
                e['reversal'] = reversal_of(e)
                key = m.get('numCmd') or name
                if key in moves: key = f'{key} [{name}]'
                moves[key] = e
                if lvl and lvl not in levels:   # the first (plain) version of each level: not the air / charged / stock rows
                    levels[lvl] = e['reversal']
        fd = json.load(open(path, encoding='utf-8'))
        fd['invuln'] = levels
        fd['invuln_moves'] = moves
        fd['move_names'] = names
        fd['invuln_note'] = SOURCE.format(date=file_date, pulled=pulled) + (
            '. invuln: per super level, true when the super beats a meaty from frame 1 (fully or strike invincible from frame 1); '
            'invuln_moves: every move with an invincibility note, ranges in frames from the move start; reversal = fully or strike '
            'invincible from frame 1 (anti-air-only, projectile-only, partial-body and conditional notes are not). '
            'move_names: every normal name by input (T-132: the hover names on the frame data tab).')
        summary[char] = dict(levels=levels, moves=len(moves), reversals=sorted(v['name'] for v in moves.values() if v['reversal']))
        if not dry:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(fd, f, ensure_ascii=False, indent=1)
    for f in (lookup, _moves, _anti_airs, anti_air, anti_air_motions): f.cache_clear()
    return summary


@functools.lru_cache(maxsize=None)
def _moves(char):
    p = os.path.join(FRAME_DATA, _slug(char) + '.json')
    if not os.path.exists(p): return None
    fd = json.load(open(p, encoding='utf-8'))
    if 'invuln_moves' not in fd: return None
    return fd.get('invuln_moves') or {}, fd.get('invuln') or {}, fd.get('aliases') or {}


def _norm(s):
    s = re.sub(r'\([^)]*\)', ' ', s or '')
    s = re.sub(r'^(?:OD|EX|Light|Medium|Heavy|[LMH][PK]|[LMH]) ', '', s.strip())
    return re.sub(r'[^a-z0-9]', '', s.lower())


# analyzer label (base, no strength) -> the wiki's name, where neither contains the other
NAME_ALIASES = {
    ('Guile', 'Flash Kick'): 'Somersault Kick', ('Chun-Li', 'Tensho Kicks'): 'Tenshokyaku', ('C.Viper', 'Burn Kick'): 'Burning Kick',
    ('Blanka', 'Blanka Ball'): 'Rolling Attack', ('Juri', 'Tensenrin'): 'Tenserin',
    ('Terry', 'Burning Knuckle (Quick Burn)'): 'Quick Burn',   # T-140: 214LP's label (the parentheses would read Burning Knuckle)
}


@functools.lru_cache(maxsize=None)
def lookup(char, label, level=None):
    """The frame-data entry for an analyzer move label (or a super level), or None when the move isn't in frame data.
    Specials: the character's aliases first ("Cannon Spike": "623?K", so "Cannon Spike (OD)" -> 623KK), then the move's name
    without strength / descriptor parentheses against the wiki name, the OD / L / M / H version when the label has one."""
    mv = _moves(char)
    if mv is None: return None
    moves, levels, aliases = mv
    if level:
        for e in moves.values():
            if level_of(e.get('cmn')) == level: return e
        return None
    if not label: return None
    full, label = label, MV.ref_label(label)   # T-219: a follow-up as 'Parent > Name', no drink mark
    m = re.match(r'(.*?) \((L|M|H|OD)\)$', label)
    base, st = (m.group(1), m.group(2)) if m else (label, None)
    m2 = re.match(r'(.*?) \((L|M|H|OD)\)$', base)   # "Arrow Kick (L) (OD)"
    if m2: base, st = m2.group(1), 'OD' if st == 'OD' else (st or m2.group(2))
    t = aliases.get(label) or aliases.get(base) or aliases.get(MV.alias_label(full))
    if t:
        if '?' in t and st:
            t = re.sub(r'\?([PK])', lambda x: x.group(1) * 2, t) if st == 'OD' else t.replace('?', st)
        if t in moves: return moves[t]
    nb = _norm(NAME_ALIASES.get((char, base), base))
    if not nb: return None
    cands = [(k, e) for k, e in moves.items() if _norm(e['name']) == nb]
    if not cands:   # one name inside the other ("Vertical Rolling" / "Vertical Rolling Attack", "Ryuuenjin" / "Hishou Ryuuenjin")
        cands = [(k, e) for k, e in moves.items() if len(nb) >= 5 and (nb in _norm(e['name']) or _norm(e['name']) in nb) and _norm(e['name'])]
        if len({_norm(e['name']) for _, e in cands}) != 1: return None
    def strength(k, e):
        n, c = e['name'], k
        if re.match(r'^(OD|EX) ', n) or re.search(r'(PP|KK)\b', c): return 'OD'
        mm = re.match(r'^([LMH])[PK] ', n) or re.match(r'^(Light|Medium|Heavy) ', n) or re.search(r'\d([LMH])[PK]\b', c)
        return {'Light': 'L', 'Medium': 'M', 'Heavy': 'H'}.get(mm.group(1), mm.group(1)) if mm else None
    if st:
        hit = [e for k, e in cands if strength(k, e) == st]
        if hit: return hit[0]
        if st == 'OD': return None   # an OD label with no OD row: unknown rather than the meterless version
    plain = [e for k, e in cands if strength(k, e) != 'OD']
    if plain and len({e['reversal'] for e in plain}) == 1: return plain[0]
    return None


def is_reversal(char, label, level=None):
    e = lookup(char, label, level)
    return None if e is None else bool(e.get('reversal'))


def reversal_class(char, label, level=None):
    """'invincible' (fully / strike invincible from frame 1), 'armor' (armor or a counter from frame 1: beats a meaty strike
    without invincibility), 'none' (frame data has the move, neither), None (frame data doesn't have the move)."""
    e = lookup(char, label, level)
    if e is None: return None
    if e.get('reversal'): return 'invincible'
    if e.get('armor') or e.get('counter'): return 'armor'
    return 'none'


# ---- anti-air specials (T-321, 2026-12-31): which specials and supers are meant for a jump, from the same notes
_AA_LABELS = {('C.Viper', 'Thunder Knuckle (H)'): '214HP', ('Zangief', 'Double Lariat'): 'PP'}   # the analyzer's name, or the input, isn't one lookup() finds
_INPUT = re.compile(r'^(\d*)([LMH]?)(PPP|KKK|PP|KK|P|K)(?![A-Z])')
AA_VERSIONS = 2   # this many versions of a special invincible to airborne attacks make the whole special one


@functools.lru_cache(maxsize=None)
def _anti_airs(char):
    """{wiki input: entry} of the character's anti-air specials and supers. A version counts when it is invincible to airborne attacks,
    or fully / strike invincible from frame 1 and hits (a counter stance, a teleport or a grab can't stop a jump). The other versions of
    a special join when AA_VERSIONS of them count or its OD one is invincible from frame 1 (Guile's Flash Kick; Juri's light
    Tensenrin): pressing the wrong strength is still going for the anti-air. One version alone counts by itself (A.K.I.'s heavy Serpent
    Lash, C. Viper's heavy Thunder Knuckle, Ingrid's light Sun Rise)."""
    mv = _moves(char)
    if mv is None: return {}
    guard = json.load(open(os.path.join(FRAME_DATA, _slug(char) + '.json'), encoding='utf-8')).get('guard') or {}
    fam, out = {}, {}
    for k, e in mv[0].items():
        if e['name'].startswith('Drive Reversal') or '(air' in k: continue   # a guard cancel: never an answer from a free state
        hits = (guard.get(k.split(' [')[0]) or {}).get('guard') not in ('none', 'throw')
        first = hits and reversal_of(e)
        fam.setdefault(_norm(e['name']), []).append((k, e, bool(e.get('air')) or first, first))
    for vs in fam.values():
        n = len({k.split(' ')[0] for k, _, ok, _ in vs if ok})
        whole = n >= AA_VERSIONS or any(first and re.search('PP|KK', k) for k, _, _, first in vs)
        out.update({k: e for k, e, ok, _ in vs if ok or whole})
    return out


@functools.lru_cache(maxsize=None)
def anti_air(char, label):
    """True when the analyzer's move label is an anti-air special or super of `char` (_anti_airs)."""
    if not label: return False
    aa = _anti_airs(char); k = _AA_LABELS.get((char, label))
    if k: return k in aa
    m = re.match(r'(?:SA([123])|(Critical Art))\b', label)
    e = lookup(char, None, 'CA' if m.group(2) else 'SA' + m.group(1)) if m else lookup(char, label)
    if e is None and re.search(r' \([^)]*\)', label):   # "Tomahawk Buster (wind) (L)", "Ryuuenjin (DP) (L)": the descriptor isn't in the wiki's name
        st = re.search(r' \((L|M|H|OD)\)$', label)
        e = lookup(char, re.sub(r' \([^)]*\)', '', label) + (st.group(0) if st else ''))
    return e is not None and e in aa.values()   # by value: the caches can be rebuilt one by one


@functools.lru_cache(maxsize=None)
def anti_air_motions(char):
    """{(motion digits, 'P' / 'K')} the character's anti-air specials are done with; supers left out. Empty digits = buttons only (Zangief)."""
    out = set()
    for k, e in _anti_airs(char).items():
        if level_of(e.get('cmn')) or re.match(r'(236236|214214|4646|42684268|4268|22P{3})', k): continue
        m = _INPUT.match(k)
        if m and (m.group(2) or not m.group(1)): out.add((m.group(1), m.group(3)[0]))   # only the OD version answers a jump: its motion says nothing (Manon 236KK)
    return frozenset(out)


def show(char):
    mv = _moves(char)
    if mv is None: return f'{char}: no invuln data in frame_data (run cli.py invuln build)'
    moves, levels, _ = mv
    L = [f"{char}: supers " + ', '.join(f'{k} {"invincible" if v else "not invincible"}' for k, v in sorted(levels.items()))]
    for k, e in moves.items():
        if e.get('none') or not any(e.get(x) for x in ('full', 'strike', 'throw', 'air', 'projectile', 'armor', 'counter')): continue
        rng = ', '.join(f'{x} {e[x][0]}-{e[x][1] or "on"}' for x in ('full', 'strike', 'throw', 'air', 'projectile', 'armor', 'counter') if e.get(x))
        L.append(f"  {char} {e['name']} ({k}): {rng}{'  REVERSAL' if e['reversal'] else ''}")
    return '\n'.join(L)
