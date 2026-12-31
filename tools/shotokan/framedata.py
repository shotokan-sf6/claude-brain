r"""Frame data: what is ours and what stays internal (T-118, shog 2026-12-17).

tools\frame_data\<char>.json holds two kinds of values. The analyzer needs both, so the local files keep everything; only
our own values leave this PC (the tools repo, claude-brain, the site snapshot, the MCP). SuperCombo shows no content
licence and the FAT app's data is GPL-3.0; frame data isn't protected content, but we respect people's work (shog).

  ours (PUBLIC)       character, aliases (analyzer label -> input: our name mapping), reach / reach_vs_move (contact
                      distances measured from the captures, whiff_reach.py), cancel (measured from combo routes,
                      cancel_measure.py), poke_class (hand marks), sweep / slide (hand lists; the sweep entries' `knockdown`
                      flag is read from the wiki and is left out), and their *_note texts
  internal            source / note (they quote the wiki), block_adv, frames, hit, stand (SuperCombo wiki), invuln /
                      invuln_moves (the wiki's invincibility notes via FAT), their *_note texts, and any key not listed
                      as ours (a new field stays internal until it is added to PUBLIC)

Capcom's official frame data (T-186, shog 2026-12-22) is a third, internal source: frame_data\capcom\<char>.json, built by
shotokan/capcom.py from a Chrome scrape of streetfighter.com. Nothing under frame_data\capcom\ ships (ships() refuses
it; codesync lists only the top level of frame_data\). Values derived from it may ship, as with the wiki's (Q1).
frame_data\fat\walk_speeds.json (T-189, 2026-12-26: FAT's forward and back walk speeds, read by drill.py) stays in the
same way.

The other files in frame_data\ are ours and ship whole: <char>_boxes.json (box_probe.lua in training mode),
projectile_speeds.json (fitted from the captures), startup_measured.json (punish calibration), movement_measured.json
(walk, dash and raw Drive Rush per character: the punish check's movement table, T-106), whiff_front.json (learned
hurtbox fronts of whiffed moves without a box, the whiff-punish reach check, T-137), confirm_windows.json (hit confirm windows
from our own measurements, T-313), README.md.

  public(fd)              -> the character file with only our fields (a new dict; source / note say what was left out)
  public_text(rel, text)  -> the text to ship for frame_data\<rel>, or None when the file doesn't ship (not .json / .md)
  ships(name)             -> whether frame_data\<name> ships at all
  is_character_file(name) -> a <char>.json (filtered), not one of our whole files
  internal_keys(fd)       -> the keys of a character file that must not ship (what `code check` flags in a repo copy)
  lookup(char, move, field, fd=None) -> (value, source) for startup / block_adv / hit_adv / active / recovery / damage,
                             in the order set in T-186 Q3: our measured move_frames.json ('measured': a number, not few
                             samples, not varies), then Capcom's Classic rows ('capcom'; the Modern-only rows are never
                             searched), then the wiki ('wiki': fd when given, the analyzer's cached character file, else
                             the file; tried by the move, our measured input and the character's aliases); (None, None)
                             when none has it. Internal: a value from 'capcom' or 'wiki' never goes into anything that ships.
  fd_value(fd, move, field) -> lookup's value for a character file the analyzer already holds (its 'character' names the
                             character; without one only fd's wiki values are read)
  wiki_key(fd, label)       -> the wiki's key for an analyzer label: the label itself, else through the aliases ("Shoryuken
                             (OD)" with "623?P" -> 623PP)

The analyzer reads every frame value through lookup (T-188, 2026-12-23): block advantage (shared_core_analyze.block_adv:
the block-punish check, strings, after-block), startup and active frames (shared_core_turns: gap, frame traps, oki first-press
timing, pokes; shared_core_whiffs: whiff windows and the punisher's buttons), the poke rule's block advantage, the punish
starters' startup (punish.startup, before startup_measured.json), the minus-light throw check's jab (spots.jab_startup), the
first link of a combo route (combo_efficiency.link_frames: hit advantage and startup, for a cancel active and recovery too) and the whiff-front report. The
wiki's lists still decide which moves are looked at (frames: whiff windows; hit: link_frames' ground normals); invincibility (FAT / the
wiki's notes), the wiki's stand notes and the sweeps' knockdown mark stay as they were (Capcom has no such columns and none is
measured yet). SHOTOKAN_FRAME_REF moves the measured and Capcom files' folder (tests point it at an empty temp folder, so
an older test sees the wiki values it injects).

codesync.py copies frame_data\ through public_text (`code sync`, `code changed`, `code check`); the web repo's
publish\derive\reference.py reads only the same own fields into the snapshot. Measured block advantage and frame counts
are T-114: until then the public copies have no block_adv / frames / hit, and the analyzer's punish and frame-trap
checks are thinner there (it doesn't crash; tests\test_framedata_public.py).
"""
import functools, json, os, re

PUBLIC = ('character', 'aliases', 'reach', 'reach_note', 'reach_vs_move', 'cancel', 'cancel_note',
          'poke_class', 'poke_class_note', 'sweep', 'sweep_note', 'slide', 'slide_note')
WIKI_SWEEP_KEYS = ('knockdown',)   # inside each sweep entry: the wiki's knockdown column (sweeps.py mark)
# our own files, shipped as they are (not character files): box libraries, projectile speeds, measured startups, and the
# move property reference (T-114, 2026-12-17): move_frames.json, the move id map action_ids.json, the hand-checked
# patch-notes -> move ids files patch_moves_<patch>.json; the approach movement table movement_measured.json (T-106);
# the learned whiff fronts whiff_front.json (T-137)
OWN_FILES = re.compile(r'(_boxes\.json|^projectile_speeds\.json|^startup_measured\.json|^movement_measured\.json|^whiff_front\.json|^move_frames\.json|^confirm_windows\.json|^action_ids\.json'
                       r'|^patch_moves_\d+\.json|\.md)$', re.I)

SOURCE = ('SHOTOKAN: measured from replay captures (reach, reach_vs_move, cancel) and marked by hand (poke_class, sweep, '
          'slide). Wiki and FAT values (block advantage, startup / active / recovery, hit advantage, stand notes, '
          'invincibility) are not shipped: see README.md in this folder.')
NOTE = ('aliases: analyzer label -> input; "?" takes the strength from the label (L/M/H), OD doubles the button. '
        'Distances are capture units (2 units = 1 training-room square).')


def public(fd):
    """The character file with our own fields only. Unknown keys are dropped (internal by default)."""
    out = {'character': fd.get('character'), 'source': SOURCE, 'note': NOTE}
    for k in PUBLIC:
        if k in fd and k != 'character':
            out[k] = fd[k]
    if isinstance(out.get('sweep'), dict):
        out['sweep'] = {mv: ({a: b for a, b in e.items() if a not in WIKI_SWEEP_KEYS} if isinstance(e, dict) else e)
                        for mv, e in out['sweep'].items()}
    if out['character'] is None:
        del out['character']
    return out


def internal_keys(fd):
    """Keys of a character file that must not ship: anything not in PUBLIC, except our own source / note texts."""
    bad = [k for k in fd if k not in PUBLIC and not (k == 'source' and fd[k] == SOURCE) and not (k == 'note' and fd[k] == NOTE)]
    for mv, e in (fd.get('sweep') or {}).items():
        if isinstance(e, dict) and any(a in e for a in WIKI_SWEEP_KEYS):
            bad.append(f'sweep.{mv}.knockdown')
    return bad


def is_character_file(name):
    return name.lower().endswith('.json') and not OWN_FILES.search(name)


CAPCOM_DIR = 'capcom'   # frame_data\capcom\<char>.json: Capcom's official values (T-186), internal, never shipped
INTERNAL_DIRS = (CAPCOM_DIR, 'fat')   # fat\walk_speeds.json: FAT's walk speeds (T-189), internal too


def ships(name):
    """True when frame_data\\<name> goes to the repo copies at all (.json and .md; backups such as x.json.bak-<date> never;
    nothing under capcom\\ or fat\\, T-186 / T-189)."""
    parts = re.split(r'[\\/]', name)
    if len(parts) > 1 and (parts[-2].lower() in INTERNAL_DIRS or parts[0].lower() in INTERNAL_DIRS): return False
    return name.lower().endswith(('.json', '.md'))


def public_text(rel, text):
    """What frame_data\\<rel> ships as: a character file filtered by public(), our other files as they are, None for the
    rest (backups, other types). rel: the path inside frame_data\\ (a bare file name)."""
    if not ships(rel):
        return None
    name = os.path.basename(rel)
    if OWN_FILES.search(name):
        return text
    return json.dumps(public(json.loads(text)), ensure_ascii=False, indent=1) + '\n'


# ---------------------------------------------------------------- lookup order (T-186 Q3; the analyzer's since T-188)

LOOKUP_FIELDS = ('startup', 'block_adv', 'hit_adv', 'active', 'recovery', 'damage')
SOURCES = ('measured', 'capcom', 'wiki')
NO_ANSWER = 'versions differ'   # _ours' source for a label whose versions differ in our values and in Capcom's (T-192)
STARTED = 'measured, started ids'   # and for one answered without its ids not started in the newest patch (by_started)
NO_HITBOX = 'no hitbox'   # _ours' source for a stance, run or feint (moveframes.no_hitbox, T-192): no source is asked further
FRAME_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frame_data')
REF_ENV = 'SHOTOKAN_FRAME_REF'   # the folder with move_frames.json and capcom\ (tests: an empty temp folder)


def ref_dir():
    """Where lookup finds our measured move_frames.json and capcom\\ by default: SHOTOKAN_FRAME_REF, else tools\\frame_data."""
    return os.environ.get(REF_ENV) or FRAME_DATA


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _slug(char):
    return re.sub(r'[^a-z]', '', (char or '').lower())


def _wiki_file(frame_dir, slug):
    p = os.path.join(frame_dir, slug + '.json')
    try:
        return _wiki_load(p, os.path.getmtime(p))
    except OSError:
        return {}


@functools.lru_cache(maxsize=None)
def _wiki_load(p, mtime):   # cached per file version (a rewritten file is read again)
    try:
        return json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def wiki_key(fd, label):
    """The wiki's key for an analyzer label: the label when the wiki lists it (normals by input), else through the
    character's aliases ("Shoryuken": "623?P", so "Shoryuken (OD)" -> 623PP; "?" takes the label's strength). None
    when neither gives one. (shared_core_analyze.block_adv and shared_core_turns.frames_of did this each, until T-188.)"""
    if not label: return None
    al = (fd or {}).get('aliases') or {}
    m = re.match(r'(.*?) \((L|M|H|OD)\)$', label)
    base, st = (m.group(1), m.group(2)) if m else (label, None)
    from . import movelabels as MV
    t = al.get(label) or al.get(base) or al.get(MV.alias_label(label))   # T-219: keyed by 'Name (Parent~K)', without the drink mark
    if not t: return None
    if '?' in t:
        if not st: return None
        t = re.sub(r'\?([PK])', lambda x: x.group(1) * 2, t) if st == 'OD' else t.replace('?', st)
    return 'D.' + t if MV.charged(label) else t   # T-242: the wiki lists the Denjin versions as D.214HP


def _wiki_field(fd, key, field):
    """One field of the wiki's tables for a key (block_adv; frames [startup, active, recovery]; hit [startup, hit adv, ...])."""
    if not fd or not key: return None
    if field == 'block_adv':
        return _num((fd.get('block_adv') or {}).get(key))
    if field in ('startup', 'active', 'recovery'):
        fr = (fd.get('frames') or {}).get(key)
        if isinstance(fr, (list, tuple)) and len(fr) > ('startup', 'active', 'recovery').index(field):
            v = _num(fr[('startup', 'active', 'recovery').index(field)])
            if v is not None: return v
    h = (fd.get('hit') or {}).get(key)
    if isinstance(h, (list, tuple)) and h:
        if field == 'startup': return _num(h[0])
        if field == 'hit_adv' and len(h) > 1: return _num(h[1])
    return None


def _wiki_value(char, move, field, frame_dir=None):
    return _wiki_field(_wiki_file(frame_dir or FRAME_DATA, _slug(char)), move, field)


def _ours(char, move, field, mf, cc_dir, sources):
    """(value, source, measured inputs) from our measured values and Capcom's Classic rows. capcom.find searches only
    the file's `moves` (the Classic view); `modern_only` rows never answer, and a row's `modern` part is never read.
    One label can name several of the game's moves (T-192: the analyzer writes 'Lynx Song > Mallet Smash' for the plain and
    the boosted one, 'Double Rolling Sobat' for the MK and the HK one). When their measured values differ, none of them
    answers. Counted: every value that could answer alone, a carried one too; not one marked few or varies, nor a
    no_hitbox move (it has no value). Then Capcom's rows for the versions the label covers (capcom.version_rows) answer
    when they agree on the field; else the measured value the ids started in the newest patch agree on (STARTED: Rashid's
    9HK, one of whose ids wasn't); else, when Capcom's rows differ, nobody (NO_ANSWER)."""
    from . import capcom as CC
    by_inp, by_lab = CC.measured_moves(char, mf)
    e = CC.measured_entry(char, move, mf) or {}
    if (by_lab.get(move) or {}).get('no_hitbox'): return None, NO_HITBOX, ()
    def usable(e):
        f = (e.get('fields') or {}).get(field) or {}
        return None if f.get('few') or f.get('varies') else _num(f.get('value'))

    same = CC.label_entries(char, move, mf) if move in by_lab else []
    contested = len({usable(x) for x in same} - {None}) > 1
    if 'measured' in sources and not contested:
        v = usable(e)
        if v is not None: return v, 'measured', (e.get('input'),)
    if contested:
        rows = CC.version_rows(char, move, same, cc_dir, mf) if 'capcom' in sources else []
        got = {_num(m.get(field)) for m in rows} - {None}
        if len(got) == 1: return got.pop(), 'capcom', ()
        live = {usable(x) for x in same if x.get('starts')} - {None}
        if 'measured' in sources and len(live) == 1: return live.pop(), STARTED, ()
        if got: return None, NO_ANSWER, ()
        return None, None, tuple(dict.fromkeys(x.get('input') for x in same))
    if 'capcom' in sources:
        m = CC.find(char, move, cc_dir, mf)
        v = _num((m or {}).get(field))
        if v is not None:
            return v, 'capcom', (e.get('input'),)
    return None, None, (e.get('input'),)


@functools.lru_cache(maxsize=None)
def _ours_cached(slug, move, field, sources, ref):
    """_ours with the default files (ref: ref_dir()); cached, since the analyzer asks for the same moves all through a run."""
    from . import capcom as CC
    return _ours(slug, move, field, CC._mf(os.path.join(ref, 'move_frames.json')), os.path.join(ref, CC.CAPCOM_DIR), sources)


def clear_cache():
    _wiki_load.cache_clear(); _ours_cached.cache_clear()
    from . import capcom as CC
    CC.clear_cache()


def lookup(char, move, field, mf=None, cc_dir=None, frame_dir=None, sources=SOURCES, fd=None):
    """(value, source) for a move (an analyzer label or our input) of a character: measured, then Capcom, then the wiki
    (T-186 Q3). Measured counts when the field has a number that isn't few samples or varies (a carried value counts).
    fd: the wiki character file to read (the analyzer passes the one it holds); else frame_dir's (tools\\frame_data).
    A label whose ids hold different measured values is answered by Capcom, then the ids started in the newest patch when
    they agree, then the wiki, and by nobody when the versions differ in Capcom's table too (T-192, _ours). A move our table marks no_hitbox (T-192) gives none: another row on its input would
    answer (JP's Departure: Shadow took Departure's). mf / cc_dir: the measured table and the capcom folder (default: ref_dir()'s, cached). Internal."""
    if field not in LOOKUP_FIELDS: raise ValueError(f'lookup: unknown field {field!r}')
    if not move: return None, None
    ours = tuple(s for s in ('measured', 'capcom') if s in sources)
    inps = ()
    if ours and _slug(char):
        if mf is None and cc_dir is None:
            v, src, inps = _ours_cached(_slug(char), move, field, ours, ref_dir())
        else:
            v, src, inps = _ours(char, move, field, mf, cc_dir, ours)
        if v is not None: return v, 'measured' if src == STARTED else src
        if src in (NO_HITBOX, NO_ANSWER): return None, None
    if 'wiki' in sources:
        from . import movelabels as MV
        if MV.charged(move): inps = ()   # T-242: its input is the plain version's too
        w = fd if fd is not None else _wiki_file(frame_dir or FRAME_DATA, _slug(char))
        for keys in ((move,), inps, (wiki_key(w, move),)):   # the wiki is keyed by input
            got = {_wiki_field(w, k, field) for k in keys if k} - {None}
            if len(got) > 1: return None, None   # the label's versions differ here too
            if got: return got.pop(), 'wiki'
    if move.endswith(' (neutral)'):   # one j. row for both jumps in most tables: the neutral jump's button falls back to it (T-219)
        return lookup(char, move[:-len(' (neutral)')], field, mf, cc_dir, frame_dir, sources, fd)
    return None, None


def by_started(char, move, field):
    """Whether lookup's measured answer leaves out ids of the label that weren't started in the newest patch and hold another
    value (T-192: Alex's Prowler throw, 5 against 21). A reader that knows the press's own move id asks that id first then."""
    return bool(move and _slug(char)) and _ours_cached(_slug(char), move, field, ('measured', 'capcom'), ref_dir())[1] == STARTED


def no_hitbox(char, move, mf=None):
    """Whether our measured table knows the label as a move without a hitbox of its own (T-192: a stance, run or feint;
    moveframes.no_hitbox): every entry with the label says so. For a reader with a startup source of its own."""
    from . import capcom as CC
    hits = [e for e in CC.measured_list(char, mf if mf is not None else CC._mf(os.path.join(ref_dir(), 'move_frames.json'))) if e.get('label') == move]
    return bool(hits) and all(e.get('no_hitbox') for e in hits)


def fd_value(fd, move, field):
    """lookup's value for a character file the analyzer holds (A.frame_data(char)): its 'character' names the character
    for the measured and Capcom values; fd's own wiki values come last. Without a 'character', only fd is read."""
    return lookup((fd or {}).get('character'), move, field, fd=fd or {})[0]
