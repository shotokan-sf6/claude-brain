r"""Capcom's official frame data as an internal source (T-186, shog 2026-12-22; grill Q1-Q5 in the ticket).

Capcom publishes a frame table per character at streetfighter.com/6/en-us/character/<slug>/frame (a Classic and a Modern
view). The site answers automated fetches with 403, so the table is read through a logged-in browser (a scrape script kept
outside the package, one page every few seconds) into raw files: a JSON list, META first, then the rows
(tab-separated, joined by newlines) cut into 990-character pieces (the tool's caps). `build` turns them into
tools\frame_data\capcom\<char>.json: per move the parsed fields and the raw strings, with the scrape date and the patch.

Internal, like the wiki and FAT values (T-118, Q1): the files stay on this PC. framedata.ships() refuses anything under
frame_data\capcom\, codesync lists only frame_data's top-level files, the web repo's reference.py reads only the top level
and our own fields, and publish copies tables, never frame_data files. Values derived from them (counts, verdicts) may ship.

Re-run per patch (Q2): scrape again, then `py tools\cli.py framedata capcom-build RAW_DIR`.

Capcom's Properties column uses the Japanese attack levels in English: "High" (jodan) blocks standing or crouching, a
**mid** to us; "Mid" (chudan) must be blocked standing, an **overhead**; "Low" a low; "Throw"; "Unblockable". A multi-hit
move lists one per hit; the move's guard is the first hit's (the T-173 rule).

  parse_raw(entries)              -> {'meta': {...}, 'rows': [classic row dicts], 'modern': [modern row dicts]}
  parse_input(text, section, ...) -> our input notation ('5LP', '2MK', 'j.HK', '236LP', '236PP', '4MP~4HK', '236P > 2K',
                                     'LPLK', '4LPLK', 'HPHK', '6HPHK', '236236P'), or None when the cell can't be read
  move_record(row)                -> one move of the capcom file (parsed fields + raw strings)
  build(raw_dir, out_dir, patch)  -> {slug: summary}; writes frame_data\capcom\<slug>.json
  load(char)                      -> the capcom file for a character (any spelling), or None
  find(char, label, mf=None)      -> the capcom move for an analyzer label or input (through move_frames.json), or None
  match_report(mf, cc_dir)        -> per character: capcom rows matched to our measured moves, and the other way
  diff(mf, cc_dir)                -> moves where Capcom and our measured startup / block advantage differ
  guard_rows(cc)                  -> {input: {guard, hits, name, jump, cmn}} in guard.py's row shape (T-174 seam)
"""
import collections as C
import datetime as dt
import functools, glob, json, os, re

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME_DATA = os.path.join(TOOLS, 'frame_data')
CAPCOM_DIR = 'capcom'
COLUMNS = ('name', 'input_raw', 'startup', 'active', 'recovery', 'hit', 'block', 'cancel', 'damage', 'scaling',
           'drive_gain_hit', 'drive_loss_block', 'drive_loss_pc', 'sa_gain', 'properties', 'misc')
# Capcom's page slug -> our frame_data slug, where they differ
SLUG = {'gouki_akuma': 'akuma', 'vega_mbison': 'mbison'}
SOURCE = ('Capcom official frame data ({url}), Classic view (Modern inputs and differing values under `modern`), read '
          'through Chrome {scraped}; built by shotokan/capcom.py (T-186). Internal: never shipped (T-118).')
NOTE = ('Per move: section, name, input (our notation), strength, od, startup, active (count from the first to the last '
        'active frame, gaps included), recovery (null when Capcom gives a total or a landing recovery: total / landing), '
        'hit_adv / block_adv (null on a knockdown: hit_kd / block_kd true), damage, guard (the first hit: low / mid / '
        'overhead / throw / unblockable / none; Capcom "High" = mid, "Mid" = overhead), guard_hits (one letter per hit, '
        'H / M / L / T / U as FAT writes them), projectile, and `raw` (every cell as scraped).')
GUARD_WORD = {'high': ('mid', 'H'), 'mid': ('overhead', 'M'), 'low': ('low', 'L'), 'throw': ('throw', 'T'),
              'unblockable': ('unblockable', 'U')}
DIR = {'kd': '2', 'kdr': '3', 'kr': '6', 'kur': '9', 'ku': '8', 'kul': '7', 'kl': '4', 'kdl': '1', 'knutral': '5'}
BTN = {'punch_l': 'LP', 'punch_m': 'MP', 'punch_h': 'HP', 'kick_l': 'LK', 'kick_m': 'MK', 'kick_h': 'HK',
       'punch': 'P', 'kick': 'K'}


def _slug(char):
    return re.sub(r'[^a-z]', '', (char or '').lower())


def our_slug(capcom_slug):
    return SLUG.get(capcom_slug, _slug(capcom_slug))


# ---------------------------------------------------------------- the raw scrape

def parse_raw(entries):
    """A raw file's list -> meta, Classic rows and Modern rows. Rows: dicts on COLUMNS plus 'section'. Modern rows: the
    full row ('M' lines) or {'name', 'input_raw', 'section', 'diff': {column: value}} ('~' lines: same as Classic but
    the input and the listed fields)."""
    meta_f = entries[0].split('\t')
    if meta_f[0] != 'META':
        raise ValueError('not a T-186 raw scrape (no META)')
    info = {m.split(' ', 1)[0]: m.split(' ', 1)[1] for m in meta_f[5:] if ' ' in m}
    meta = dict(slug=meta_f[1], url=meta_f[2], scraped=meta_f[3], vitality=_int(meta_f[4]),
                classic=_int(info.get('classic')), modern=_int(info.get('modern')), fnv=info.get('fnv'),
                len=_int(info.get('len')))
    body = ''.join(entries[1:])
    if meta['len'] is not None and len(body.encode('utf-16-le')) // 2 != meta['len']:
        raise ValueError(f"{meta['slug']}: the rows are {len(body)} characters, META says {meta['len']} (a bad copy)")
    rows, modern, sec, in_modern = [], [], '', False
    for line in body.split('\n'):
        if line == '#MODERN':
            in_modern, sec = True, ''; continue
        if line.startswith('#'):
            sec = line[1:]; continue
        f = line.split('\t')
        if in_modern and f[0] == '~':
            d = dict(section=sec, name=f[1], input_raw=f[2], diff={})
            for x in f[3:]:
                i, _, v = x.partition(':')
                if i.isdigit() and int(i) < len(COLUMNS): d['diff'][COLUMNS[int(i)]] = v
            modern.append(d); continue
        if in_modern and f[0] == 'M':
            f = f[1:]
        r = dict(zip(COLUMNS, f + [''] * (len(COLUMNS) - len(f))), section=sec)
        (modern if in_modern else rows).append(r)
    return dict(meta=meta, rows=rows, modern=modern)


def _int(s):
    m = re.search(r'-?\d+', str(s or '').replace(',', ''))
    return int(m.group()) if m else None


# ---------------------------------------------------------------- fields

def _first(s):
    """The value before a ' | ' breakdown or a '/' alternative."""
    return (s or '').split(' | ')[0].split(' / ')[0].strip()


def parse_frames(row):
    """startup / active / recovery / total / landing from the three frame cells."""
    out = {}
    out['startup'] = _int(_first(row.get('startup')))
    a = _first(row.get('active'))
    m = re.match(r'^(?:\[[^\]]*\]\s*)?(\d+)\s*-\s*(\d+)', a.strip())   # '[*2] 1-12': a footnote mark first
    if m:
        out['active'] = int(m.group(2)) - int(m.group(1)) + 1
    elif re.fullmatch(r'\d+', a):
        out['active'] = 1
    else:
        out['active'] = None
    rec = _first(row.get('recovery'))
    out['recovery'] = out['total'] = out['landing'] = None
    if re.search(r'total', rec, re.I):
        out['total'] = _int(rec)
    elif re.search(r'landing', rec, re.I):
        nums = [int(x) for x in re.findall(r'\d+', rec)]
        out['landing'] = sum(nums) if nums else None
    else:
        out['recovery'] = _int(rec)
    return out


def parse_adv(cell):
    """(advantage, knockdown) from a Hit / Block cell: '4' -> (4, False), '-12' -> (-12, False), 'D' -> (None, True),
    '' -> (None, False). A cell with two values ('3 | -1', '+2(+4)') keeps the first."""
    s = _first(cell)
    if not s: return None, False
    if re.match(r'^D\b', s): return None, True
    m = re.match(r'^[+]?(-?\d+)', s.replace('±', '').replace('+-', '-'))
    return (int(m.group(1)), False) if m else (None, False)


def parse_guard(props):
    """(guard, hits, projectile) from the Properties cell. 'High' -> ('mid', 'H'); 'Low - Projectile' -> low, projectile;
    'High | Mid | Low | Mid' or 'HighMidLowMid' (a multi-hit super) -> the first hit's guard, hits 'H*M*L*M'; 'Throw';
    '' -> ('none', None): not an attack. An unknown word -> (None, raw)."""
    p = (props or '').strip()
    if not p: return 'none', None, False
    proj = bool(re.search(r'projectile', p, re.I))
    p = re.sub(r'mid-air', ' ', p.split(' / ')[0], flags=re.I)   # 'High - Projectile / High - Mid-air Projectile': ground first
    words = re.findall(r'unblockable|throw|high|mid|low', p, re.I)
    if not words: return None, p, proj
    codes = [GUARD_WORD[w.lower()][1] for w in words]
    return GUARD_WORD[words[0].lower()][0], '*'.join(codes) if len(codes) > 1 else codes[0], proj


# ---------------------------------------------------------------- inputs

_TOK = re.compile(r'\[([a-z0-9_-]+)\]|([^\[]+)')


def _tokens(cell):
    """The Classic input cell ('classic:[kd][kdr][kr] [kplus] [punch_l]L') -> [(kind, value)] with kind dir / btn / sep
    (arrow_3) / or / text. The strength letter printed after a button image is dropped."""
    s = cell or ''
    for part in s.split(' || '):
        if part.startswith('classic:'):
            s = part[len('classic:'):]; break
    else:
        s = s.split(':', 1)[1] if re.match(r'^[a-z]+:', s) else s
    out, last_btn = [], False
    for img, text in _TOK.findall(s):
        if img:
            if img in DIR: out.append(('dir', DIR[img])); last_btn = False
            elif img.endswith('c') and img[:-1] in DIR: out.append(('dir', f'[{DIR[img[:-1]]}]')); last_btn = False   # a charge
            elif img == 'kcircle': out.append(('dir', '360')); last_btn = False
            elif img in BTN: out.append(('btn', BTN[img])); last_btn = True
            elif img == 'arrow_3': out.append(('sep', '>')); last_btn = False
            elif img == 'kor': out.append(('or', 'or')); last_btn = False
            elif img == 'kplus': pass
            else: out.append(('img', img)); last_btn = False
        else:
            t = text
            if last_btn: t = re.sub(r'^\s*[LMH](?=\s|$|\W)', '', t)
            t = t.replace('|', ' ').strip()
            if t: out.append(('text', t))
            last_btn = False
    return out


def _buttons(btns):
    """['LP', 'LK'] -> 'LPLK'; ['LP', 'MP'] -> 'PP' (OD); ['P', 'P'] -> 'PP'; ['HP'] -> 'HP'."""
    if not btns: return ''
    if len(btns) == 1: return btns[0]
    kinds = [b[-1] for b in btns]
    if len(set(kinds)) == 1 and len(btns) == 2: return kinds[0] * 2
    if len(btns) == 2 and kinds == ['P', 'K'] and btns[0][0] == btns[1][0]: return btns[0] + btns[1]
    if len(set(kinds)) == 1 and all(len(b) == 1 for b in btns): return ''.join(btns)   # PPP
    return ''.join(btns)


def parse_input(cell, section='', name=''):
    """Our input notation for a Capcom input cell (module doc), or None when it has no button and no direction.
    Text conditions ('(During a jump)', '(hold)', '(When near opponent)') are read for the jump prefix and holds only."""
    toks = _tokens(cell)
    if not toks: return None
    text = ' '.join(v for k, v in toks if k == 'text')
    jump = bool(re.search(r'during (?:a |an )?[a-z ]*jump\b|in the air|mid-?air|while airborne', text, re.I))
    hold = bool(re.search(r'\bhold\b', text, re.I))
    parts, cur = [], []
    for k, v in toks:
        if k == 'sep': parts.append(cur); cur = []
        else: cur.append((k, v))
    parts.append(cur)
    normal_sec = re.search(r'normal|unique', section, re.I)
    outs = []
    for i, p in enumerate(parts):
        dirs, btns, skip = [], [], False
        for k, v in p:
            if k == 'or':
                if btns: break                 # 'PPP or 4 + KKK': the first alternative only
                skip = True; continue          # '5 or 6 + LPLK': keep the first direction
            if k == 'dir' and not skip: dirs.append(v)
            elif k == 'dir': skip = False
            elif k == 'btn': btns.append(v); skip = False
        d = ''.join(dirs)
        if d == '5' and btns: d = ''
        b = _buttons(btns)
        if hold and b and i == 0 and len(b) == 2 and b[0] in 'LMH': b = f'[{b}]'
        if not d and not b: continue
        outs.append((d, b))
    if not outs: return None
    d0, b0 = outs[0]
    throwish = b0 in ('LPLK', 'HPHK', 'MPMK')
    if jump and not d0: first = f'j.{b0}'
    elif jump: first = f'j.{d0}{b0}'
    elif normal_sec and b0 and not d0 and not throwish and len(outs) >= 1 and re.fullmatch(r'\[?[LMH][PK]\]?', b0): first = f'5{b0}'
    else: first = f'{d0}{b0}'
    if len(outs) == 1: return first
    if normal_sec:   # a target combo: each part with its direction (T-132's 4MP~4HK, 5HP~5HK)
        dd = d0 or '5'
        return '~'.join([first] + [f'{d or dd}{b}' for d, b in outs[1:]])
    return ' > '.join([first] + [f'{d}{b}' for d, b in outs[1:]])


def strength_of(name, inp):
    """'L' / 'M' / 'H' / 'OD' / None from the Capcom name's prefix, else the input's button."""
    m = re.match(r'^(?:\[[^\]]*\]\s*)?(OD|L|M|H) ', name or '')
    if m: return m.group(1)
    if re.search(r'[\d\]](PP|KK)\b', inp or '') and not re.search(r'LPLK|HPHK|MPMK', inp or ''): return 'OD'   # not a bare KK (a run)
    m = re.search(r'\d\[?([LMH])[PK]\]?$', inp or '')
    return m.group(1) if m else None


# ---------------------------------------------------------------- the capcom file

def move_record(row, modern=None):
    rec = dict(section=row['section'], name=row['name'])
    inp = parse_input(row.get('input_raw'), row['section'], row['name'])
    rec['input'] = inp
    st = strength_of(row['name'], inp)
    rec['strength'] = st if st != 'OD' else None
    rec['od'] = st == 'OD'
    rec.update(parse_frames(row))
    rec['hit_adv'], rec['hit_kd'] = parse_adv(row.get('hit'))
    rec['block_adv'], rec['block_kd'] = parse_adv(row.get('block'))
    rec['damage'] = _int(_first(row.get('damage')))
    rec['guard'], rec['guard_hits'], rec['projectile'] = parse_guard(row.get('properties'))
    if rec['guard'] == 'none' and (rec['damage'] or 0) > 0:   # Properties left empty on a move that deals damage (Juri's
        rec['guard'] = None                                    # throws): unknown, not 'none'
    rec['jump'] = bool(inp and inp.startswith('j.'))
    rec['raw'] = {k: row.get(k, '') for k in COLUMNS if k != 'name'}
    if modern:
        rec['modern'] = modern
    return rec


def build(raw_dir, out_dir=None, patch=None, dry=False):
    """Every <slug>.json in raw_dir -> out_dir\\<our slug>.json (default tools\\frame_data\\capcom). Returns
    {slug: summary or an error string}."""
    out_dir = out_dir or os.path.join(FRAME_DATA, CAPCOM_DIR)
    patch = patch or _newest_patch()
    summary = {}
    for p in sorted(glob.glob(os.path.join(raw_dir, '*.json'))):
        cslug = os.path.splitext(os.path.basename(p))[0]
        try:
            raw = parse_raw(json.load(open(p, encoding='utf-8')))
        except Exception as e:
            summary[cslug] = f'not read: {e}'; continue
        mod = {}
        for m in raw['modern']:
            mod.setdefault((m['section'], m['name']), []).append(m)
        moves = []
        for r in raw['rows']:
            ms = mod.get((r['section'], r['name'])) or []
            modern = None
            if ms:
                m = ms[0]
                modern = dict(input_raw=m['input_raw'])
                if 'diff' in m and m['diff']: modern['diff'] = m['diff']
            moves.append(move_record(r, modern))
        _follow_ups(moves)
        classic_names = {(r['section'], r['name']) for r in raw['rows']}
        modern_only = [dict(section=m['section'], name=m['name'], input_raw=m['input_raw'],
                            raw={k: m.get(k, '') for k in COLUMNS if k not in ('name', 'input_raw')})
                       for m in raw['modern'] if 'diff' not in m and (m['section'], m['name']) not in classic_names]
        slug = our_slug(cslug)
        scraped = raw['meta']['scraped']
        doc = dict(character=_display(slug), slug=slug, capcom_slug=cslug, url=raw['meta']['url'], scraped=scraped,
                   scrape_date=scraped[:10], patch=patch, vitality=raw['meta']['vitality'],
                   source=SOURCE.format(url=raw['meta']['url'], scraped=scraped[:10]), note=NOTE, moves=moves,
                   modern_only=modern_only)
        unread = [m['name'] for m in moves if m['input'] is None]
        summary[cslug] = dict(slug=slug, moves=len(moves), modern=len(raw['modern']), modern_only=len(modern_only),
                              no_input=unread, guards=dict(C.Counter(m['guard'] for m in moves)))
        if not dry:
            os.makedirs(out_dir, exist_ok=True)
            with open(os.path.join(out_dir, slug + '.json'), 'w', encoding='utf-8') as f:
                json.dump(doc, f, ensure_ascii=False, indent=1)
    clear_cache()
    return summary


_DURING = re.compile(r'\((?:During|While|After)(?: an?| the)? ([^)]+?)(?: is active)?\)', re.I)


def _follow_ups(moves):
    """A move done out of another ('(During Hooligan Combination)[kd] [kplus] [kick]') gets the starter's input in front, as
    our notation writes follow-ups: '236P > 2K' (the starter's strength-less input)."""
    starters = {}
    for m in moves:
        if m.get('input') and not m.get('od') and not _DURING.search(m['raw'].get('input_raw', '')):
            starters.setdefault(_norm_name(m['name']), _strip_strength(m['input']))
    for m in moves:
        mm = _DURING.search(m['raw'].get('input_raw', ''))
        if not mm or not m.get('input') or m['input'].startswith('j.'): continue
        st = starters.get(_norm_name(mm.group(1)))
        if st and st != m['input']:
            m['input'] = f"{st} > {m['input']}"
            m['follow_up_of'] = mm.group(1)


def _display(slug):
    p = os.path.join(FRAME_DATA, slug + '.json')
    if os.path.exists(p):
        try: return json.load(open(p, encoding='utf-8')).get('character') or slug
        except Exception: pass
    return slug.title()


def _newest_patch():
    p = os.path.join(FRAME_DATA, 'move_frames.json')
    try: return (json.load(open(p, encoding='utf-8')).get('patches') or [None])[-1]
    except Exception: return None


def clear_cache():
    load.cache_clear(); _index.cache_clear(); _mf.cache_clear()


@functools.lru_cache(maxsize=None)
def load(char, cc_dir=None):
    p = os.path.join(cc_dir or os.path.join(FRAME_DATA, CAPCOM_DIR), _slug(char) + '.json')
    if not os.path.exists(p): return None
    return json.load(open(p, encoding='utf-8'))


# ---------------------------------------------------------------- matching to our moves

def loose(inp):
    """An input with the later parts' directions dropped and the separators unified: '4MP~4HK' and '4MP > HK' -> '4MP>HK';
    '5HP~5HK' -> '5HP>HK'; holds unbracketed."""
    if not inp: return inp
    s = inp.replace('[', '').replace(']', '').replace(' ', '')
    parts = re.split(r'[~>]', s)
    return '>'.join([parts[0]] + [re.sub(r'^[1-9]+(?=[LMH]?[PK])', '', x) for x in parts[1:]])


def _norm_name(s):
    """A move name for matching: no super level, strength or brackets; a charged / held version keeps 'charged'."""
    from .invuln import _norm
    state = ''
    if ' (Denjin)' in (s or ''): s = '[Denjin Charge]' + s.replace(' (Denjin)', '')   # T-242: ours as Capcom writes it
    if ' (wind)' in (s or ''): s = '[Windclad]' + s.replace(' (wind)', '')   # T-251: Lily's, the same
    if ' (Quick Dash)' in (s or ''): s = '[Quick Dash]' + s.replace(' (Quick Dash)', '')   # T-294: Ken's Dragonlash Kick, the same
    m = re.match(r'^\[([^\]]+)\]\s*(.*)$', s or '')   # '[Lightning Beast] L Rolling Attack': a state version, kept apart
    if m: state, s = '@' + _norm(m.group(1)), m.group(2)
    s = re.sub(r'^(SA[123]|CA|Critical Art)\b', '', s or '').strip()
    s = re.sub(r'\s*\((?:charged|hold|held)\)', ' charged', s, flags=re.I)
    return _norm(s) + state


def _strip_strength(inp):
    """'j.214LK' -> 'j.214K', '236HP' -> '236P'; an OD or two-button input stays as it is."""
    return re.sub(r'(?<=[\d\]])\[?([LMH])([PK])\]?(?=$| )', r'\2', inp or '')


@functools.lru_cache(maxsize=None)
def _mf(path=None):
    p = path or os.path.join(FRAME_DATA, 'move_frames.json')
    if not os.path.exists(p): return {}
    return json.load(open(p, encoding='utf-8'))


KINDS = ('normal', 'special', 'super', 'throw', 'drive')   # our measured move kinds that Capcom's table lists


def measured_moves(char, mf=None):
    """Our measured moves for a character, newest patch: {input: entry with the most starts}, plus {label: entry}."""
    mf = mf if mf is not None else _mf()
    chars = (mf or {}).get('characters') or {}
    key = next((k for k in chars if _slug(k) == _slug(char)), None)
    if not key: return {}, {}
    pats = chars[key]
    newest = sorted(pats)[-1]
    by_inp, by_lab = {}, {}
    for e in pats[newest]:
        for d, k in ((by_inp, e.get('input')), (by_lab, e.get('label'))):
            if k and (k not in d or (e.get('starts') or 0) > (d[k].get('starts') or 0)): d[k] = e
    return by_inp, by_lab


def label_input(label):
    """The input written in an analyzer label, as move_frames writes it (T-219): 'Hun Dun (5LP~LP)' -> '5LP~5LP', 'Elbow Drop
    (j.2MP)' -> 'j.2MP', 'j.HK (neutral)' -> '8HK', 'Adamant Flame follow-up (214P~6P) (L)' -> '214LP > 6P'. None without one, and
    for '5LP (1+ drink)', which isn't the plain 5LP."""
    from . import movelabels as MV, moveframes as MF
    lab = MV.plain(label or '')
    m = re.fullmatch(r'j\.([LMH][PK]) \(neutral\)', lab)
    if m: return '8' + m.group(1)
    inp = MV.input_of(lab)
    if not inp or MV.drink_mark(lab): return None
    if '~' not in inp: return inp
    return MF.tc_notation(inp) if re.match(r'(j\.)?[1-9]{0,2}[LMH][PK]', inp) else inp.replace('~', ' > ')


def measured_entry(char, label, mf=None):
    """The measured move an analyzer label or an input names, or None: by the label, the input, then the input the label stands for
    (move_frames shows a target combo under its name alone, so 'Hun Dun (5LP~LP)' is found as 5LP~5LP; T-219)."""
    by_inp, by_lab = measured_moves(char, mf)
    return by_lab.get(label) or by_inp.get(label) or by_inp.get(label_input(label))


def label_entries(char, label, mf=None):
    """Every measured move of a character's newest patch the label names (one label can cover several ids), most starts first."""
    chars = ((mf if mf is not None else _mf()) or {}).get('characters') or {}
    pats = next((chars[k] for k in chars if _slug(k) == _slug(char)), None)
    if not pats: return []
    return sorted((e for e in pats[sorted(pats)[-1]] if e.get('label') == label), key=lambda e: -(e.get('starts') or 0))


def measured_list(char, mf=None):
    """Our measured moves of the kinds Capcom lists, one per (label, input) (the id with the most starts)."""
    mf = mf if mf is not None else _mf()
    chars = (mf or {}).get('characters') or {}
    key = next((k for k in chars if _slug(k) == _slug(char)), None)
    if not key: return []
    pats = chars[key]
    best = {}
    for e in pats[sorted(pats)[-1]]:
        if e.get('kind') not in KINDS or not e.get('label'): continue
        k = (e['label'], e.get('input'))
        if k not in best or (e.get('starts') or 0) > (best[k].get('starts') or 0): best[k] = e
    return list(best.values())


@functools.lru_cache(maxsize=None)
def _index(char, cc_dir=None):
    cc = load(char, cc_dir)
    if not cc: return None
    by_inp, by_loose, by_name = {}, C.defaultdict(list), C.defaultdict(list)
    # a move done out of another without a starter found ('(During Sinister Slide)' LPLK) doesn't claim the plain input
    order = sorted(range(len(cc['moves'])), key=lambda i: (bool(_DURING.search(cc['moves'][i]['raw'].get('input_raw', '')))
                                                          and ' > ' not in (cc['moves'][i].get('input') or ''), i))
    for i in order:
        m = cc['moves'][i]
        if m.get('input'):
            by_inp.setdefault(m['input'], i)
            by_loose[loose(m['input'])].append(i)
        by_name[(_norm_name(m['name']), m.get('strength'), m.get('od'), _super_level(m['name']))].append(i)
    return cc, by_inp, dict(by_loose), dict(by_name)


def _super_level(name):
    name = re.sub(r'^\[[^\]]*\]\s*', '', name or '')
    m = re.match(r'^(SA[123]|CA)\b', name) or re.match(r'^(Critical Art)\b', name)
    return ('CA' if m.group(1) == 'Critical Art' else m.group(1)) if m else None


def _label_key(label):
    """An analyzer / move_frames label -> (normalised base name, strength, od, super level)."""
    st, od = None, False
    from . import movelabels as MV
    label = MV.ref_label(label)   # T-219: a follow-up as 'Parent > Name', no drink mark
    m = re.search(r'\((L|M|H|OD)\)\s*$', label or '')
    if m:
        st = m.group(1); od = st == 'OD'
        if od: st = None
    lvl = _super_level(label)
    base = re.sub(r'^Critical Art \((.*)\)$', r'\1', label or '')
    return _norm_name(base), st, od, lvl


# T-251: the way our label gives a move that Capcom lists by button (LP forward, MP diagonal, HP up)
WAY_STRENGTH = {('arjun', 'breathingshockwave', w): s for w, s in (('forward', 'L'), ('diagonal', 'M'), ('up', 'H'))}


def match_move(char, entry, cc_dir=None):
    """The capcom move (index) for one of our measured moves (a move_frames entry, or {'input', 'label'}), with how:
    (i, 'input' / 'loose' / 'name'), or (None, None)."""
    ix = _index(char, cc_dir)
    if not ix: return None, None
    cc, by_inp, by_loose, by_name = ix
    from . import movelabels as MV
    inp, lab = entry.get('input'), MV.ref_label(entry.get('label'))   # T-219
    if not inp: inp = MV.input_of(entry.get('label'))   # the input the label gives ('Drake Fang (2MK~6MP)')
    if not inp and lab in by_inp: inp = lab   # a label that is an input ('3HK' with no input filled)

    if MV.charged(lab):   # T-242: the plain version has the same input, so only a [Denjin Charge] row answers (SA2: its first, Lv1)
        n, st, od, lvl = _label_key(lab)
        name, state = n.split('@')
        hits = [i for i, m in enumerate(cc['moves']) for x, _, y in [_norm_name(m['name']).partition('@')]
                if y == state and x.startswith(name) and m.get('strength') == st and bool(m.get('od')) == od and _super_level(m['name']) == lvl]
        return (hits[0], 'name') if hits else (None, None)

    air = bool(re.match(r'^j\.', inp or '') or re.search(r'\b(air|aerial|jump)', lab or '', re.I))

    def ok(i):   # a ground move never takes an air row by name
        return air or not cc['moves'][i].get('jump')

    def by_label():
        if not lab: return None
        keys = [_label_key(lab)]
        if ' > ' in lab:   # a follow-up: 'Hooligan > Reverse Edge' -> Capcom's 'Reverse Edge'
            n, st, od, lvl = keys[0]
            keys.append((_norm_name(lab.split(' > ')[-1]), st, od, lvl))
        for key in keys:
            hits = [i for i in by_name.get(key) or [] if ok(i)]
            if len(hits) == 1: return hits[0]
            if not hits and key[2] and ' > ' in lab:   # an OD follow-up Capcom lists once for every version ('236K > P' Demon Guillotine; T-219)
                cands = [i for i in by_name.get((key[0], None, False, key[3])) or [] if ok(i)]
                if len(cands) == 1: return cands[0]
            if not hits and key[1] is None and not key[2]:   # strength-less: the one strength Capcom lists, if only one
                cands = [i for (nn, s, o, l), v in by_name.items() if nn == key[0] and not o and l == key[3] for i in v if ok(i)]
                if len(cands) == 1: return cands[0]
            if not hits and key[1] is not None:   # ours has a strength, Capcom one strength-less row
                cands = [i for i in by_name.get((key[0], None, False, key[3])) or [] if ok(i)]
                if len(cands) == 1: return cands[0]
        n, st, od, lvl = keys[-1]
        if len(n) >= 5:   # one name inside the other ('Backstep Rolling' / 'Backstep Rolling Attack'), when only one fits
            cands = [i for (nn, s_, o, l), v in by_name.items() if nn and '@' not in nn and (n in nn or nn in n) and s_ == st and o == od
                     and l == lvl for i in v if ok(i)]
            if len(cands) == 1: return cands[0]
        if ' > ' in lab and not st:   # a follow-up thrown in L / M / H (or in two OD versions) with one set of numbers: Guile's Sonic Cross (T-219)
            cands = [i for (nn, s_, o, l), v in by_name.items() if re.fullmatch(re.escape(n) + r'\d?', nn) and o == od and l == lvl
                     for i in v if ok(i) and not cc['moves'][i]['name'].startswith('(')]
            if cands and len({tuple(cc['moves'][i].get(k) for k in ('startup', 'hit_adv', 'block_adv', 'guard')) for i in cands}) == 1: return cands[0]
        return None

    def by_exact():
        """The row named as the label, version and all, when the input's row is another move (T-251): ours writes the input's
        buttons only, so an air move, a follow-up or an OD version of another button shares the input of the plain ground move
        (Akuma's air fireball 236PP, Ken's OD Kazekama 236KK, Sagat's low OD Tiger Shot 236PP)."""
        if not lab: return None
        k0 = _label_key(lab)
        keys = [k0]
        if ' > ' in lab: keys.append((_norm_name(lab.split(' > ')[-1]),) + k0[1:])
        want = k0[1] or next(iter(re.findall(r'\(([LMH]),', lab)), None) if not k0[2] else None   # 'Solar Burst (H, 1 stock)'
        own = [(_norm_name(x),) + k0[1:] for x in re.findall(r'\(([^()]{5,})\)', lab)]   # 'Burning Knuckle (Quick Burn)': a move of its own
        keys = keys if '@' in k0[0] and by_name.get(k0) else [k for k in own if by_name.get(k)] or keys   # T-294: '[Quick Dash] Dragonlash Kick', not Quick Dash's own row
        same = lambda i: _norm_name(cc['moves'][i]['name']) in {k[0] for k in keys}
        if inp in by_inp and same(by_inp[inp]): return None
        plain = lambda x: _norm_name(re.sub(r'\([^()]*\)|\bfollow-up\b', '', x))
        named = lambda k: [i for i in by_name.get(k) or [] if '(projectile)' not in cc['moves'][i]['name']]
        hits = (next((named(k) for k in keys if named(k)), None)
                or (not k0[2] and next((x for x in (named((k[0], None, False, k[3])) for k in keys) if x), None))   # one row for L / M / H
                or [i for i, m in enumerate(cc['moves']) if '~' not in lab and '(projectile)' not in m['name'] and '@' not in _norm_name(m['name'])
                    and plain(m['name']) == plain(lab) and bool(m.get('od')) == k0[2] and want in (None, m.get('strength') or want)])   # 'Solar Burst(Lv1)', '(Lv2)'
        if not k0[1] and not k0[2] and not re.search(r'\([LMH],', lab):   # no version in the label: not the row of another button (236HK for our 236MK)
            press = lambda x: (re.findall(r'([LMH])[PK]\b', x or '') or [None])[-1]
            hits = [i for i in hits if None in (press(inp), press(cc['moves'][i].get('input'))) or press(inp) == press(cc['moves'][i]['input'])]
        vals = lambda i: tuple(cc['moves'][i].get(k) for k in ('startup', 'hit_adv', 'block_adv'))
        part = '(2)' if 'follow-up' in lab else '(1)'
        if k0[2] and any(cc['moves'][i]['name'].startswith('OD ') for i in hits):   # M + H of a super's motion reads as OD: Ingrid's 'Solar Burst(Lv1)'
            hits = [i for i in hits if cc['moves'][i]['name'].startswith('OD ')]
        first = [i for i in hits if cc['moves'][i]['name'].endswith(part)]   # 'L Alon(1)' and '(2)': the first press
        if len(first) == 1: return first[0]
        return hits[0] if hits and len({vals(i) for i in hits}) == 1 else None

    way = re.search(r'\((back|forward|up|diagonal)\)', lab or '')   # T-251: a way the move goes is a row of its own (Ashura Senku(Forward) / (Backward))
    if way:
        n, st, od, lvl = _label_key(lab.replace(way.group(0), ''))
        rows = [i for i, m in enumerate(cc['moves']) if _norm_name(re.sub(r'\([^()]*\)', '', m['name'])) == n and bool(m.get('od')) == od and '(projectile)' not in m['name']]
        said = [i for i in rows if re.search(r'\((?:back|for|up)ward\)', cc['moves'][i]['name'], re.I)]
        hit = ([i for i in said if '(' + way.group(1) in cc['moves'][i]['name'].lower()] if said else
               [i for i in rows if cc['moves'][i].get('strength') == WAY_STRENGTH.get((_slug(char), n, way.group(1)), 0)])
        if hit: return hit[0], 'name'
        if said: return None, None

    if re.match(r'Air \w', lab or ''):   # T-251: ours 'Air Tatsumaki', Capcom's 'Aerial Tatsumaki Senpu-kyaku'
        n, st, od, lvl = _label_key('Aerial ' + lab[4:])
        hit = [i for (nn, s, o, l), v in by_name.items() if nn.startswith(n) and s in (None, st) and o == od and nn.endswith('charged') == n.endswith('charged') for i in v]
        if len(hit) == 1: return hit[0], 'name'

    if lab and _super_level(lab):   # supers share an input (SA3 and the Critical Art): the level and name decide
        i = by_label()
        if i is not None: return i, 'name'
    i = by_exact()
    if i is not None: return i, 'name'
    if inp and inp in by_inp: return by_inp[inp], 'input'
    if inp and len(by_loose.get(loose(inp), [])) == 1: return by_loose[loose(inp)][0], 'loose'
    if inp and _strip_strength(inp) != inp and _strip_strength(inp) in by_inp:   # Capcom lists one strength-less row
        return by_inp[_strip_strength(inp)], 'input'
    i = by_label()
    return (i, 'name') if i is not None else (None, None)


def find(char, label, cc_dir=None, mf=None):
    """The capcom move for an analyzer label or input ('2MK', 'Spiral Arrow (L)', 'SA3 Delta Red Assault'), or None."""
    if not label: return None
    ix = _index(char, cc_dir)
    if not ix: return None
    by_inp, by_lab = measured_moves(char, mf)
    e = by_lab.get(label) or by_inp.get(label) or by_inp.get(label_input(label)) or {'input': label, 'label': label}
    i, _ = match_move(char, e, cc_dir)
    if i is None and e.get('input') != label:
        i, _ = match_move(char, {'input': label, 'label': label}, cc_dir)
    if i is None and label_input(label):   # the input the label carries: '5[HP] (charged)', 'Power Stomps (22MK)' (T-219)
        i, _ = match_move(char, {'input': label_input(label)}, cc_dir)
    if i is None and _label_key(label)[0].endswith('charged'):   # a held version by the character's own alias (T-214: Ed's 236[LK])
        from . import framedata as FD
        i = ix[1].get(FD.wiki_key(FD._wiki_file(FD.FRAME_DATA, _slug(char)), label))
    return ix[0]['moves'][i] if i is not None else None


def no_attack(char, label, inp=None, cc_dir=None):
    """Whether Capcom lists the move as one without a hitbox (T-192, 2026-12-23: a stance, dash or install, A.K.I.'s
    Sinister Slide, Kimberly's Sprint): True (its row has no startup, active frames, advantage or damage), False (its row
    is an attack) or None (no row of its own, or no capcom\\ folder). label / inp: the move's, with its strength. By name
    first (a follow-up only that way: Sprint > LK is not Sprint), then by input; the common moves (dashes) never answer."""
    ix = _index(char, cc_dir)
    from . import movelabels as MV
    label = MV.ref_label(label)   # T-219
    if not ix or not label: return None
    rows, by_inp, by_loose, by_name = ix
    bare = lambda i: all(rows['moves'][i].get(k) is None for k in ('startup', 'active', 'block_adv', 'hit_adv')) and not rows['moves'][i].get('damage')
    own = lambda ids: [i for i in ids if rows['moves'][i].get('section') != 'Common Moves']

    n, st, od, lvl = _label_key(label.split(' > ')[-1] if ' > ' in label else label)
    hits = own(by_name.get((n, st, od, lvl)) or [])
    if not hits and st: hits = own(by_name.get((n, None, False, lvl)) or [])
    if not hits and not st and not od:   # strength-less: every version of the name has to agree
        hits = own([i for (nn, s, o, l), v in by_name.items() if nn == n and not o and l == lvl for i in v])
    got = {bare(i) for i in hits}
    if len(got) == 1: return got.pop()
    if ' > ' in label or not inp or ' > ' in inp or '~' in inp: return None
    i = next((by_inp[k] for k in (inp, _strip_strength(inp)) if k in by_inp), None)
    if i is None and len(by_loose.get(loose(inp)) or []) == 1: i = by_loose[loose(inp)][0]
    return bare(i) if i is not None and own([i]) else None


def version_rows(char, label, entries, cc_dir=None, mf=None):
    """Capcom's rows that can answer for a label whose measured moves (entries: label_entries) hold different values (T-192).
    With its strength the label names one version: find's row. Without one it covers several: the row each measured move
    matches, or, when none fits alone, every plain row of the label's name (Ken's Kasai Thrust Kick has three). Left out: a
    move read as a variant of another move's input (its starter's), the starter's own row for a follow-up (Sprint's for
    Sprint > HK), and a row named like another of our labels (Yasmine's Alon (L) shares 236LP with Daloy ng Tubig)."""
    ix = _index(char, cc_dir)
    if not ix: return []
    rows, by_name = ix[0]['moves'], ix[3]
    from . import movelabels as MV
    bases = lambda lab: (lambda lab: {_label_key(lab)[0], _norm_name(re.sub(r'\s*\((L|M|H|OD)\)\s*$', '', lab.split(' > ')[-1]))})(MV.ref_label(lab))
    mine = bases(label)
    others = {_label_key(lab)[0] for lab in measured_moves(char, mf)[1]} - mine

    def own(row):
        if ' > ' in MV.ref_label(label) and ' > ' not in (row.get('input') or '') and _norm_name(row['name']) not in mine: return False
        return _norm_name(row['name']) not in others

    if re.search(r'\((L|M|H|OD)\)\s*$', label):
        row = find(char, label, cc_dir, mf)
        if row is None or own(row): return [row] if row else []
        return [rows[i] for i in by_name.get(_label_key(label)) or []]
    chosen = {e.get('id') for e in entries}
    out = set()
    for e in entries:
        if e.get('no_hitbox') or e.get('variant_of') is not None and e['variant_of'] not in chosen: continue
        i, _ = match_move(char, e, cc_dir)
        if i is not None and not own(rows[i]): continue
        out.update([i] if i is not None else by_name.get(_label_key(label)) or [])
    return [rows[i] for i in sorted(out)]


def match_report(mf=None, cc_dir=None):
    """{char slug: {'capcom': rows, 'capcom_matched': n, 'ours': measured inputs, 'ours_matched': n, 'how': Counter,
    'unmatched_capcom': [names], 'unmatched_ours': [labels]}} over every capcom file."""
    d = cc_dir or os.path.join(FRAME_DATA, CAPCOM_DIR)
    out = {}
    for p in sorted(glob.glob(os.path.join(d, '*.json'))):
        slug = os.path.splitext(os.path.basename(p))[0]
        cc = load(slug, cc_dir)
        mine = measured_list(slug, mf)
        hit, how, um_ours = set(), C.Counter(), []
        for e in mine:
            i, h = match_move(slug, e, cc_dir)
            if i is None: um_ours.append(e.get('label')); continue
            hit.add(i); how[h] += 1
        ours = len(mine)
        attacks = [i for i, m in enumerate(cc['moves']) if m['section'] != 'Common Moves' or m.get('guard') not in ('none',)]
        out[slug] = dict(capcom=len(cc['moves']), capcom_attacks=len(attacks), capcom_matched=len(hit),
                         ours=ours, ours_matched=ours - len(um_ours), how=dict(how),
                         unmatched_capcom=[cc['moves'][i]['name'] for i in attacks if i not in hit],
                         unmatched_ours=sorted(um_ours), measured=bool(mine))
    return out


def diff(mf=None, cc_dir=None, fields=('startup', 'block_adv')):
    """[(char, label, input, field, measured, capcom, n)] where both have a value (measured: not few samples) and they
    differ; sorted by the size of the difference."""
    d = cc_dir or os.path.join(FRAME_DATA, CAPCOM_DIR)
    rows = []
    for p in sorted(glob.glob(os.path.join(d, '*.json'))):
        slug = os.path.splitext(os.path.basename(p))[0]
        cc = load(slug, cc_dir)
        for e in measured_list(slug, mf):
            lab, inp = e['label'], e.get('input')
            i, _h = match_move(slug, e, cc_dir)
            if i is None: continue
            m = cc['moves'][i]
            for f in fields:
                fv = (e.get('fields') or {}).get(f) or {}
                mv, cv = fv.get('value'), m.get(f)
                if fv.get('few') or fv.get('varies') or mv is None or cv is None or not isinstance(mv, (int, float)): continue
                if mv != cv:
                    rows.append((cc.get('character') or slug, lab, inp, f, mv, cv, fv.get('n'), _convention(lab, m, f)))
    rows.sort(key=lambda r: (bool(r[7]), -abs(r[4] - r[5]), r[0], r[1]))
    return rows


def _convention(label, m, field):
    """Why a startup difference may be a convention, not an error: our measured startup is the first contact, so a super
    counts its freeze and cinematic, a projectile or a timed move its flight (Capcom: the first active frame)."""
    if field != 'startup': return ''
    if _super_level(label) or _super_level(m.get('name')): return 'super (freeze / cinematic)'
    if m.get('projectile'): return 'projectile (flight)'
    return ''


def diff_text(rows, top=None):
    conv = sum(1 for r in rows if r[7])
    L = [f'Capcom vs our measured values (T-186, internal): {len(rows)} disagreements on startup / block advantage, '
         f'{len(rows) - conv} without a known convention difference first, then {conv} supers / projectiles (our startup is '
         'the first contact)', 'character | move | input | field | measured (n) | capcom | difference | note']
    for ch, lab, inp, f, mv, cv, n, why in rows[:top] if top else rows:
        L.append(f'{ch} | {lab} | {inp} | {f} | {mv} ({n}) | {cv} | {mv - cv:+d} | {why}')
    return '\n'.join(L)


def match_text(rep):
    L = ['Capcom moves matched to our measured moves (T-186): per character, Capcom rows matched / Capcom attack rows, '
         'our measured moves matched / ours']
    tc = tm = to = tom = 0
    for slug, r in rep.items():
        tc += r['capcom_attacks']; tm += r['capcom_matched']; to += r['ours']; tom += r['ours_matched']
        pc = 100 * r['capcom_matched'] / (r['capcom_attacks'] or 1)
        po = 100 * r['ours_matched'] / (r['ours'] or 1)
        how = ', '.join(f'{k} {v}' for k, v in sorted(r['how'].items()))
        L.append(f"  {slug}: capcom {r['capcom_matched']}/{r['capcom_attacks']} ({pc:.0f}%), ours {r['ours_matched']}/{r['ours']} ({po:.0f}%)"
                 + (f'; by {how}' if how else '') + ('' if r['measured'] else ' (no measured moves)'))
    L.insert(1, f'  all: capcom {tm}/{tc} ({100 * tm / (tc or 1):.0f}%), ours {tom}/{to} ({100 * tom / (to or 1):.0f}%)')
    return '\n'.join(L)


# ---------------------------------------------------------------- guard rows (T-174 seam)

def guard_rows(cc):
    """The capcom moves as guard.py rows: {input: {'guard', 'hits', 'name', 'jump', 'cmn'?}}, keyed like FAT's numCmd
    so guard.lookup's matching runs on them unchanged. Moves without an input are left out, and so are rows for a later
    part (a target combo or sequence in the normal / unique sections unless its starter doesn't hit, a name ending '(2)',
    '(3rd hit ...)'); a row with an
    unknown guard (None) is kept so its input isn't answered by another strength's row (guard.lookup then asks FAT). The
    same input twice keeps the first unless the guard differs (then 'input [name]')."""
    out = {}
    moves = (cc or {}).get('moves') or []
    starter_guard = {_norm_name(m['name']): m.get('guard') for m in moves}
    for m in moves:
        inp, g = m.get('input'), m.get('guard')
        if not inp: continue
        # a target combo's or a sequence's row describes its later part, not the first hit: FAT answers for those; a move
        # done out of a stance or a run that doesn't hit ('(During Quick Dash)' HK) is the first hit and stays
        if re.search(r'normal|unique', m.get('section', ''), re.I) and ('~' in inp or ' > ' in inp):
            if starter_guard.get(_norm_name(m.get('follow_up_of') or '')) != 'none': continue
        if re.search(r'\((?:[2-9]|\d+(?:st|nd|rd|th)[^)]*)\)\s*$', m['name']): continue
        name = re.sub(r'^(SA[123]|CA) ', '', m['name'])
        e = dict(guard=g, hits=m.get('guard_hits'), name=name, source='capcom')
        lvl = _super_level(m['name'])
        if lvl: e['cmn'] = 'Critical Art' if lvl == 'CA' else f'Super Art Level {lvl[-1]}'
        if m.get('jump'): e['jump'] = True
        key = inp.replace('~', ' > ') if re.search(r'normal|unique', m.get('section', ''), re.I) else inp
        if key in out:
            if out[key]['guard'] == g: continue
            key = f'{key} [{m["name"]}]'
        out[key] = e
    return out
