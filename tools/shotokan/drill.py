"""Training drills from real players' habits, for the third-party SF6 Drill Share mod (T-178, 2026-12-23; v2 T-178b).

`cli.py drill wakeup --player CFN [--vs CHAR]` turns one player's wake-up options against one character (`wake_ups.def_option`
/ `def_move` / `def_frames`, read-only) into a drill file for the REFramework mod sf6_training_share: the dummy's 10
reversal entries split between the options by how often the player chose each, every option played either natively (a
special with a known skill index) or from a recording slot built from the move's input (not replayed from the capture).
The mod loads every *.json in its drills folder (`reframework\\data\\sf6_training_share\\drills`, `paths.DRILLS`) and also
lists them in that folder's manifest.json; the long notes go to a sidecar `<drill>.txt` beside it, which the mod's scan
(`*.json` only) ignores. Drill files hold real players' habits: they stay local, never in a repo; the mod itself is
third-party and stays out too.

The drill format (schema version 1), decoded from drills the mod saved (2026-12-22 / 23):
- `action_record.slots[8]`: `raw_inputs` one UInt16 per frame at 60 fps, `frame_count` = its length, `slot_index` 1-8,
  `is_active`. Buttons use the capture layout (LP 0x10, MP 0x20, HP 0x40, LK 0x80, MK 0x100, HK 0x200; the mod's own
  button table is wrong); directions are relative to the way the dummy faces: 0x1 up, 0x2 down, 0x4 back, 0x8 forward.
  Moves are written in numpad notation relative to facing too, so no left / right swap is needed.
- `action_record.reversal_slots.down / guard / damage`: 10 entries each, the three triggers (wake-up, on block, on hit).
  An active entry (IsActive true) is one of: {Type 4, SkillIndex N-1} play recording slot N; {Type 2, SkillIndex S,
  Level L} the character's special number S at strength L (Ryu Shoryuken = 1 confirmed; Level 2 Heavy and 3 OD
  confirmed, 0 Light and 1 Medium likely; frame-perfect, no recording). Unused entries are Type -1 / SkillIndex -1.
  Unknown types seen as stale entries (probe later; perhaps normals and supers): Type 0 SkillIndex 9, Type 5 SkillIndex 5
  and 6. Count is a trigger setting, not a weight (the player, 2026-12-23): on block the dummy acts after the Count-th
  blocked hit (the game's default 3); wake-up and on hit use 1.
- Mixing (the player's in-game tests, 2026-12-23): the game picks one of the active entries with equal odds (3 entries:
  9 / 6 / 5 of 20; 7 / 2 / 1 repeated entries: 16 / 3 / 1 of 20) and ignores the slots' `weight` (a single entry played
  only its own slot, 20 of 20). So the weighting is repeated entries: the options' shares turned into the 10 entries by
  largest remainder, each kept option at least one.

Rules (grill Q1-Q5, 2026-12-22): options under 5% of the wake-ups are dropped; at least 15 wake-ups; one player against one
character (default: shotokan.json main_character); Classic inputs, no charge moves; options it can't build are listed in
the notes. The dummy's guard is None (`dummy_guard` 0): it blocks only through the block recording.

`cli.py drill neutral (--player CFN [--vs CHAR] | --char CHAR) [--button B] [--button2 B] [--extras LIST] [--on LIST]`
(T-189, 2026-12-23, grill Q1-Q8; layout v2 T-189c) makes a neutral / whiff-punish drill: plain looping recording playback
(record_type 1 as the game saved it; no reversal entries; the game picks the next slot by its `weight`, which plain
playback honours, and the playback overrides the guard). Fixed slots 1-4, always on: walk forward 21f, walk back 21f,
crouch block (down-back 10f), weight 4 each, and the whiffed button practised (weight 2: `--button`, else the dummy's
most-whiffed neutral poke from `pokes`, one player's against --vs or every player's on --char; pressed, then neutral
through its recovery). Slots 5-8: `--extras`, up to 4 in slot order from button2 (a second whiffed button, weight 2,
`--button2` or the next most whiffed), jump (a forward jump-in, `jump_ins`), dr (raw Drive Rush into a button,
`pressure_strings` approach rows), skip (`NEUTRAL_SKIPS`, unconfirmed until the player checks), di (Drive Impact), weight 1
each; default button2,jump,dr,skip (di for skip when no skip is listed); recorded but off unless `--on` names them. The
description names the button, the extras on and the distance to hold in squares (centre to centre) from the practised
button only: outside its reach, inside the player's whiff punish (the most-used real whiff-punish button of the player's
character from `whiff_windows` whose reach clears), from the box libraries or the measured contact reach
(`hold_distance`), "not measured" instead of a guess.

Every drill's recorded slots carry a name (`slots[i].name`, at most NAME_MAX = 32 characters: the mod's slot_names.lua,
mod-side only, dropped on empty slots).
"""
import datetime, functools, json, math, os, re, statistics, uuid

MIN_WAKEUPS = 15
MIN_SHARE = 0.05
MAX_SLOTS = 8          # recording slots
REVERSAL_ENTRIES = 10  # entries per trigger list: the options share these
NAME_MAX = 32          # slots[i].name: the mod's slot_names.MAX_LEN (UTF-8 codepoints), T-189

# raw_inputs bits (facing-relative directions)
UP, DOWN, BACK, FWD = 0x1, 0x2, 0x4, 0x8
BTN = {'LP': 0x10, 'MP': 0x20, 'HP': 0x40, 'LK': 0x80, 'MK': 0x100, 'HK': 0x200}
NUMPAD = {'1': DOWN | BACK, '2': DOWN, '3': DOWN | FWD, '4': BACK, '5': 0, '6': FWD, '7': UP | BACK, '8': UP, '9': UP | FWD}
DB = NUMPAD['1']

# frame counts of the built inputs
PRESS = 3          # a button (or the last direction of a motion with its button) held this long
JUMP_HOLD = 3      # the jump direction held
PARRY_HOLD = 20    # Drive Parry held
BLOCK_FRAMES = 45  # the block option: down-back held this long
TAIL = 20          # down-back held after every action, so the slot ends blocking

# the mod's character ids and display names, by our character name. From the mod's constants.lua: Cammy (9), Ed (19) and Ryu (1)
# are confirmed by drills saved or loaded in game (Ryu: T-178 test drills, ryu-dp-test); every other id is unverified until a
# drill on that dummy loads
MOD_CHARS = {
    'Ryu': (1, 'Ryu'), 'Luke': (2, 'Luke'), 'Kimberly': (3, 'Kimberly'), 'Chun-Li': (4, 'Chun-Li'), 'Manon': (5, 'Manon'),
    'Zangief': (6, 'Zangief'), 'JP': (7, 'JP'), 'Dhalsim': (8, 'Dhalsim'), 'Cammy': (9, 'Cammy'), 'Ken': (10, 'Ken'),
    'Dee Jay': (11, 'Dee Jay'), 'Lily': (12, 'Lily'), 'AKI': (13, 'A.K.I.'), 'Rashid': (14, 'Rashid'), 'Blanka': (15, 'Blanka'),
    'Juri': (16, 'Juri'), 'Marisa': (17, 'Marisa'), 'Guile': (18, 'Guile'), 'Ed': (19, 'Ed'), 'E Honda': (20, 'E. Honda'),
    'Jamie': (21, 'Jamie'), 'Akuma': (22, 'Akuma'), 'Sagat': (25, 'Sagat'), 'M Bison': (26, 'M. Bison'), 'Terry': (27, 'Terry'),
    'Mai': (28, 'Mai'), 'Elena': (29, 'Elena'), 'C.Viper': (30, 'C.Viper'), 'Alex': (31, 'Alex'), 'Ingrid': (32, 'Ingrid'),
    'Yasmine': (33, 'Yasmin'), 'Arjun': (34, 'Arjun'),
}

OPTION_NAMES = {
    'block': 'Block', 'tech': 'Throw tech', 'invrev': 'Invincible reversal', 'armrev': 'Armored reversal',
    'nonrev': 'Special / super (not invincible)', 'unkrev': 'Special / super (not in frame data)', 'drev': 'Drive Reversal',
    'parry': 'Drive Parry', 'di': 'Drive Impact', 'backdash': 'Backdash', 'dash': 'Forward dash', 'fjump': 'Forward jump',
    'njump': 'Neutral jump', 'bjump': 'Back jump', 'iair': 'Instant air option', 'dair': 'Delayed air option',
    'normal': 'Button', 'other': 'Other',
}
NO_MOVE = ('block', 'parry', 'backdash', 'dash', 'fjump', 'njump', 'bjump', 'tech', 'di', 'drev')   # grouped by option alone

TRIGGERS = ('down', 'guard', 'damage')            # the reversal lists: wake-up, on block, on hit
TRIGGER_NAMES = {'down': 'wake-up', 'guard': 'on block', 'damage': 'on hit'}
DEFAULT_COUNT = {'down': 1, 'guard': 3, 'damage': 1}   # Count: on block, the blocked hit the dummy acts after
PLAYBACK_MODE = 0
REC, SPECIAL = 4, 2                               # reversal entry types: play a recording slot / a native special
LEVELS = {'L': 0, 'M': 1, 'H': 2, 'OD': 3}       # Level of a native special (H and OD confirmed, L and M likely)
UNKNOWN_TYPES = {0: 'seen with SkillIndex 9', 5: 'seen with SkillIndex 5 and 6'}   # probe later (normals? supers?)
# Native specials: (character, the analyzer's move name without strength) -> (SkillIndex, confirmed in game). Probe more:
# set the dummy's wake-up reversal to the special in game, save a drill with the mod, read down[0] (Type 2, SkillIndex).
NATIVE_SPECIALS = {
    ('Ryu', 'Shoryuken'): (1, True),   # the player's ryu-dp-test drill, 2026-12-23 (OD = Level 3, H = Level 2)
}

TITLE_GUID = dict(mData1=231974219, mData2=56247, mData3=18493, mData4_0=138, mData4_1=211, mData4_2=88, mData4_3=121,
                  mData4_4=158, mData4_5=17, mData4_6=216, mData4_7=197)   # the game's default recording title (the mod's too)
EMPTY_GUID = {k: 0 for k in TITLE_GUID}
GLOBAL_SETTINGS = dict(info_type=2, loop_type=1, play_type=0, record_countdown=0, record_start_type=1, record_type=0)
TRAINING_SETTINGS = dict(   # as the mod saved them in the reference drills, but guard None (0; 3 = Auto stand-blocked)
    block_count=0, block_type=0, drive_reversal=0, drive_reversal_count=0, drive_reversal_delay=0, dummy_counter=0,
    dummy_counter_nc=0, dummy_counter_pc=0, dummy_drive_gauge=60000, dummy_guard=0, dummy_recovery=1, dummy_stance=0,
    dummy_super_gauge=30000, player_drive_gauge=60000, player_super_gauge=30000, stage_position='Center',
    switch_block_active=True, throw_escape=0)


class DrillError(Exception):
    """The drill can't be made (too few wake-ups, unknown player or character, no output folder)."""


class Unbuildable(Exception):
    """v1 can't build this option's input; the message is the reason (listed in the drill's description)."""


def _slug(s):
    return re.sub(r'[^a-z]', '', (s or '').lower())


def char_name(given):
    """Our character name for a typed one ('e. honda' -> 'E Honda'), or None."""
    return next((c for c in MOD_CHARS if _slug(c) == _slug(given)), None)


# ---------------------------------------------------------------- inputs

def buttons(spec):
    """'LP' / 'HPHK' / 'PP' (OD: LP+MP) / 'PPP' / 'P' (any punch: LP) -> the button bits."""
    if re.fullmatch(r'(?:[LMH][PK])+', spec):
        out = 0
        for b in re.findall(r'[LMH][PK]', spec): out |= BTN[b]
        return out
    if not re.fullmatch(r'P{1,3}|K{1,3}', spec): raise Unbuildable(f'unknown buttons {spec}')
    out = 0
    for b in (['LP', 'MP', 'HP'] if spec[0] == 'P' else ['LK', 'MK', 'HK'])[:len(spec)]: out |= BTN[b]
    return out


def special_key(char, label):
    """The frame-data input (numpad, Classic) of a special or super label ('Shoryuken (OD)' -> '623PP',
    'SA1 ...' -> the SA1 row), through invuln.lookup; raises Unbuildable."""
    from . import invuln
    m = re.match(r'(SA[123]|CA)\b', label or '')
    e = invuln.lookup(char, None, m.group(1)) if m else invuln.lookup(char, label)
    if e is None: raise Unbuildable('not in frame data')
    mv = invuln._moves(char)
    key = next((k for k, v in (mv[0] if mv else {}).items() if v is e), None)
    if key is None: raise Unbuildable('not in frame data')
    return key.split(' [')[0]


def motion_frames(key):
    """'623PP' -> (frames, index of the frame the move comes out on); raises Unbuildable for charge, held, follow-up or
    state-dependent inputs (v1: Classic, non-charge)."""
    if ' > ' in key: raise Unbuildable('follow-up input')
    k = re.sub(r' \(CA\)$', '', key)
    m = re.fullmatch(r'([1-9]*)((?:[LMH][PK])+|P{1,3}|K{1,3})', k)
    if not m: raise Unbuildable(f'input {key} needs a state, hold or air')
    motion, btn = m.group(1), buttons(m.group(2))
    if motion.startswith(('46', '28')): raise Unbuildable('charge input')
    motion = motion or '5'
    return [NUMPAD[d] for d in motion[:-1]] + [NUMPAD[motion[-1]] | btn] * PRESS, len(motion) - 1


def action_frames(option, label, char):
    """(frames, out index) for one wake-up option, before the timing prefix and the down-back tail; raises Unbuildable."""
    if option == 'block':
        return [DB] * BLOCK_FRAMES, 0
    if option == 'tech':
        return [BTN['LP'] | BTN['LK']] * PRESS, 0
    if option == 'parry':
        return [BTN['MP'] | BTN['MK']] * PARRY_HOLD, 0
    if option == 'di':
        return [BTN['HP'] | BTN['HK']] * PRESS, 0
    if option in ('backdash', 'dash'):   # tap, release, tap (the second tap starts the dash)
        d = BACK if option == 'backdash' else FWD
        return [d, 0, d, d], 2
    if option in ('fjump', 'njump', 'bjump'):
        return [{'fjump': UP | FWD, 'njump': UP, 'bjump': UP | BACK}[option]] * JUMP_HOLD, 0
    if option == 'normal':
        m = re.fullmatch(r'([1-9])([LMH][PK])', label or '')
        if not m: raise Unbuildable(f'button {label} needs a state or hold')
        return [NUMPAD[m.group(1)] | BTN[m.group(2)]] * PRESS, 0
    if option in ('invrev', 'armrev', 'nonrev'):
        return motion_frames(special_key(char, label))
    if option == 'drev':
        raise Unbuildable('timed off blockstun')
    if option in ('iair', 'dair'):
        raise Unbuildable('air option (v1 builds ground options only)')
    if option == 'unkrev':
        raise Unbuildable('not in frame data')
    raise Unbuildable('unknown option')


def slot_inputs(option, label, char, at):
    """The slot's raw_inputs: down-back until the input starts, the action timed so the move comes out on frame `at`
    from the start of the playback (the wake-up frame), then down-back. Returns (raw_inputs, late): late = frames the
    move comes out after `at` because its input is longer than `at` (a frame-0 DP comes out a frame or two late)."""
    frames, out = action_frames(option, label, char)
    if option == 'block':
        return frames, 0
    at = max(0, int(at or 0))
    start = max(0, at - out)
    prefix = [DB] * start
    if prefix and option in ('backdash', 'dash'):
        prefix[-1] = 0   # a neutral frame before the first tap, so down-back -> back reads as a fresh tap
    return prefix + frames + [DB] * TAIL, start + out - at


# ---------------------------------------------------------------- the sample

def find_player(con, player):
    """players row (player_id, cfn_id, name) by CFN ID (players rename); a name only when exactly one player has it."""
    r = con.execute('SELECT player_id, cfn_id, name FROM players WHERE cfn_id = ?', (str(player),)).fetchone()
    if r: return r
    rows = con.execute('SELECT player_id, cfn_id, name FROM players WHERE name = ?', (player,)).fetchall()
    if len(rows) > 1:
        raise DrillError(f'{len(rows)} players are named {player}: use the CFN ID')
    return rows[0] if rows else None


def sample(con, player, vs):
    """The player's wake-ups against `vs` (any attacker on that character; excluded sets left out), on the character the
    player woke up with most often. Returns dict(pid, cfn, name, char, vs, rows=[(option, label, frames)], sets, first,
    last, other_chars)."""
    p = find_player(con, player)
    if not p: raise DrillError(f'no player {player}')
    pid, cfn, name = p
    base = ("FROM wake_ups w JOIN sets s ON s.set_key = w.set_key WHERE w.defender_id = ? AND w.attacker_char = ? "
            "AND w.def_option IS NOT NULL AND (s.excluded IS NULL OR s.excluded = '')")
    chars = con.execute(f'SELECT w.defender_char, COUNT(*) {base} GROUP BY 1 ORDER BY 2 DESC, 1', (pid, vs)).fetchall()
    if not chars: raise DrillError(f'{name}: no wake-ups against {vs}')
    char = chars[0][0]
    rows, sets, dates = [], set(), []
    for opt, move, fr, sk, day in con.execute(
            f'SELECT w.def_option, w.def_move, w.def_frames, w.set_key, s.played_date {base} AND w.defender_char = ?',
            (pid, vs, char)):
        label = move[len(char) + 1:] if move and move.startswith(char + ' ') else move
        rows.append((opt, label, fr)); sets.add(sk)
        if day: dates.append(day)
    return dict(pid=pid, cfn=cfn, name=name, char=char, vs=vs, rows=rows, sets=len(sets),
                first=min(dates) if dates else None, last=max(dates) if dates else None,
                other_chars=[c for c, _ in chars[1:]])


def native_special(char, option, label):
    """(SkillIndex, Level) for a special the game can play natively, or None (no mapping, or no strength in the label)."""
    if option not in ('invrev', 'armrev', 'nonrev') or not label: return None
    m = re.match(r'(.*?) \((L|M|H|OD)\)$', label)
    if not m: return None
    base, st = m.group(1), m.group(2)
    m2 = re.match(r'(.*?) \((L|M|H|OD)\)$', base)   # "Move (L) (OD)"
    if m2: base, st = m2.group(1), 'OD' if st == 'OD' else st
    hit = NATIVE_SPECIALS.get((char, base))
    return (hit[0], LEVELS[st]) if hit else None


def allocate(counts, total=REVERSAL_ENTRIES):
    """Largest remainder: `total` entries split by the counts, every option at least one (len(counts) <= total)."""
    n = sum(counts)
    q = [total * c / n for c in counts]
    alloc = [max(1, int(x)) for x in q]
    while sum(alloc) < total:
        i = max(range(len(q)), key=lambda k: (q[k] - alloc[k], counts[k], -k)); alloc[i] += 1
    while sum(alloc) > total:
        i = min((k for k in range(len(q)) if alloc[k] > 1), key=lambda k: (q[k] - alloc[k], counts[k], k)); alloc[i] -= 1
    return alloc


def plan(rows, char):
    """Group the wake-ups by (option, move) and decide each group: 'native' (a special the game plays from its skill
    index), 'recording' (a slot built from its input, timed at the group's median frame), 'unbuilt' (v1 can't build it:
    the reason), 'dropped' (under 5%) or 'over' (past 10 options or 8 recordings); then the 10 entries split between the
    kept ones (`entries`). Raises DrillError under 15 wake-ups or with nothing to build."""
    total = len(rows)
    if total < MIN_WAKEUPS: raise DrillError(f'{total} wake-ups (at least {MIN_WAKEUPS} needed)')
    groups = {}
    for opt, label, fr in rows:
        groups.setdefault((opt, None if opt in NO_MOVE else label), []).append(fr)
    out = []
    for (opt, label), frs in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0][0], kv[0][1] or '')):
        known = [f for f in frs if f is not None]
        at = int(statistics.median(known)) if known else 0
        g = dict(option=opt, label=label, n=len(frs), share=len(frs) / total, at=at, status=None, reason=None,
                 raw_inputs=None, late=0, native=None, entries=0, slot=None)
        if g['share'] < MIN_SHARE:
            g['status'] = 'dropped'
        elif native_special(char, opt, label):
            g['status'], g['native'] = 'native', native_special(char, opt, label)
        else:
            try:
                g['raw_inputs'], g['late'] = slot_inputs(opt, label, char, at)
                g['status'] = 'recording'
            except Unbuildable as e:
                g['status'], g['reason'] = 'unbuilt', str(e)
        out.append(g)
    kept, recs = [], 0
    for g in out:
        if g['status'] not in ('native', 'recording'): continue
        if len(kept) >= REVERSAL_ENTRIES or (g['status'] == 'recording' and recs >= MAX_SLOTS):
            g['status'] = 'over'; continue
        if g['status'] == 'recording':
            g['slot'] = recs; recs += 1
        kept.append(g)
    if not kept: raise DrillError('no option v1 can build')
    for g, k in zip(kept, allocate([g['n'] for g in kept])): g['entries'] = k
    return out


def kept(groups):
    return [g for g in groups if g['status'] in ('native', 'recording')]


def option_text(g):
    name = OPTION_NAMES.get(g['option'], g['option'])
    return f"{name}: {g['label']}" if g['label'] else name


def short_text(g):
    """The option as the short description names it: the move for buttons and specials, else the option."""
    return g['label'] if g['label'] else OPTION_NAMES.get(g['option'], g['option'])


# ---------------------------------------------------------------- the drill file

def _entry(t=-1, skill=-1, active=False, valid=False, count=1, level=0):
    return dict(Count=count, Delay=0, Frame=0, IsActive=active, IsFrame=False, IsValid=valid, Level=level, SkillIndex=skill, Type=t)


def reversal_slots(groups, trigger, count=None):
    """The three reversal lists: the trigger's list holds the 10 entries split between the kept options (a native
    special entry, or play its recording slot), each with Count = the trigger setting (`count`, default DEFAULT_COUNT);
    every other entry unused, which also clears what the game had set."""
    c = DEFAULT_COUNT[trigger] if count is None else int(count)
    out = {t: [_entry() for _ in range(REVERSAL_ENTRIES)] for t in TRIGGERS}
    i = 0
    for g in kept(groups):
        for _ in range(g['entries']):
            if g['native']:
                out[trigger][i] = _entry(SPECIAL, g['native'][0], True, True, c, g['native'][1])
            else:
                out[trigger][i] = _entry(REC, g['slot'], True, True, c)
            i += 1
    return out


def clip_name(text):
    """A slot name as the mod keeps it (slot_names.lua, T-189): control characters out, spaces collapsed and trimmed, at
    most NAME_MAX characters (the mod counts UTF-8 codepoints, as Python's len does); None when nothing is left."""
    s = re.sub(r'[\x00-\x1f\x7f]', '', re.sub(r'\s+', ' ', str(text or ''))).strip()   # tabs / newlines -> one space
    s = s[:NAME_MAX].rstrip()
    return s or None


def slot(i, raw=None, name=None, weight=1, active=None):
    """One recording slot (slot_index i + 1). active None: on when it holds a recording. name: the mod's optional
    slots[i].name (T-189), written only on a recorded slot (the mod drops names on empty slots)."""
    valid = bool(raw)
    out = dict(cmd_type=0, frame_count=len(raw or []), is_active=valid if active is None else bool(valid and active),
               is_loop=False, is_valid=valid, negative_edge=False, raw_inputs=list(raw or []), slot_index=i + 1,
               state=1 if valid else 0, title=dict(TITLE_GUID if valid else EMPTY_GUID), weight=int(weight))
    if valid and clip_name(name):
        out['name'] = clip_name(name)
    return out


def wakeup_slot_name(g):
    """The wake-up drill's name for an option's recording slot: 'Block (wake-up)', 'Backdash', 'Throw tech @6f'."""
    if g['option'] == 'block':
        return 'Block (wake-up)'
    return short_text(g) + (f" @{g['at']}f" if g.get('at') else '')


def split_text(groups):
    return ', '.join(f"{short_text(g)} {g['entries'] * 100 // REVERSAL_ENTRIES}%" for g in kept(groups))


def description(info, groups, trigger, count):
    """2-3 short sentences (the mod's panel is small): who, the sample, the split."""
    s = info
    trig = '' if trigger == 'down' else f" Plays {TRIGGER_NAMES[trigger]}" + (f' after blocked hit {count}.' if trigger == 'guard' else '.')
    return (f"{s['name']} ({s['char']}) wake-up options vs {s['vs']}, from {len(s['rows'])} wake-ups in {s['sets']} sets. "
            f"Mix: {split_text(groups)}.{trig}")


def notes(info, groups, trigger, count, title):
    """The long notes (stdout and the sidecar <drill>.txt): the sample, each kept option, what was left out and why."""
    s = info
    span = f", {s['first']} to {s['last']}" if s['first'] else ''
    L = [title, f"{s['name']} (CFN {s['cfn']}, {s['char']}) wake-up options against {s['vs']}: {len(s['rows'])} wake-ups in "
                f"{s['sets']} sets{span} (SHOTOKAN sf6.db, T-178).",
         f"Trigger: {TRIGGER_NAMES[trigger]} (Count {count}). Dummy guard None; set the dummy to Classic controls."]
    if s.get('other_chars'):
        L.append(f"Also played {', '.join(s['other_chars'])} against {s['vs']} (not in this drill).")
    L.append(f'Entries ({REVERSAL_ENTRIES}, picked with equal odds):')
    for g in kept(groups):
        if g['native']:
            how = f"native special (Type 2, SkillIndex {g['native'][0]}, Level {g['native'][1]}), frame-perfect"
        elif g['option'] == 'block':
            how = f"recording slot {g['slot'] + 1}"
        else:
            how = f"recording slot {g['slot'] + 1} @{g['at']}f" + (f", comes out {g['late']}f late" if g['late'] else '')
        L.append(f"  {g['entries']}x {option_text(g)}: chosen {g['share']:.0%}, {how}")
    left = sum(g['share'] for g in groups if g['status'] in ('dropped', 'over', 'unbuilt'))
    if left:
        L.append(f"Entry split covers the kept options only: the options below ({left:.0%} of real wake-ups) are not "
                 "counted, so the kept ones play more often than in real play.")
    for st, head in (('unbuilt', 'Not built (v1)'), ('over', 'Past 10 options / 8 recordings'), ('dropped', 'Under 5%, dropped')):
        xs = [g for g in groups if g['status'] == st]
        if xs:
            L.append(head + ': ' + '; '.join(f"{option_text(g)} {g['share']:.0%}" + (f" ({g['reason']})" if g['reason'] else '')
                                             for g in xs))
    for g in kept(groups):
        if g['raw_inputs']:
            L.append(f"  slot {g['slot'] + 1} '{clip_name(wakeup_slot_name(g))}' ({len(g['raw_inputs'])}f): {runs(g['raw_inputs'])}")
    return '\n'.join(L)


def build(info, groups, trigger='down', title=None, count=None, now=None, drill_id=None):
    """The drill dict (schema version 1, keys as the mod writes them)."""
    if trigger not in TRIGGERS: raise DrillError(f'trigger {trigger}: one of {", ".join(TRIGGERS)}')
    for c in (info['char'], info['vs']):
        if c not in MOD_CHARS: raise DrillError(f'no mod character id for {c}')
    count = DEFAULT_COUNT[trigger] if count is None else int(count)
    if count < 1: raise DrillError('count must be 1 or more')
    recs = [g for g in kept(groups) if g['status'] == 'recording']
    slots = [slot(g['slot'], g['raw_inputs'], wakeup_slot_name(g)) for g in recs]
    slots += [slot(i) for i in range(len(slots), MAX_SLOTS)]
    now = now or datetime.datetime.now(datetime.timezone.utc)
    dummy_id, dummy_name = MOD_CHARS[info['char']]
    return dict(
        action_record=dict(global_settings=dict(GLOBAL_SETTINGS), playback_mode=PLAYBACK_MODE,
                           reversal_slots=reversal_slots(groups, trigger, count), slots=slots),
        compatibility=dict(dummy_character_id=dummy_id, dummy_character_name=dummy_name, player_character_id=MOD_CHARS[info['vs']][0]),
        metadata=dict(author='SHOTOKAN', created_at=now.strftime('%Y-%m-%dT%H:%M:%SZ'),
                      description=description(info, groups, trigger, count), id=drill_id or str(uuid.uuid4()),
                      tags=['shotokan', 'wake-up options', TRIGGER_NAMES[trigger]],
                      title=title or f"{info['name']} {info['char']} wake-up vs {info['vs']}"),
        training_settings=dict(TRAINING_SETTINGS), version=1)


def file_name(drill):
    """As the mod names a saved drill: the title cleaned and lower-cased (60 characters), '_', the id's first 8."""
    clean = re.sub(r'\s+', '_', re.sub(r'[^\w\s\-]', '', drill['metadata']['title'], flags=re.ASCII)).lower()[:60] or 'drill'
    return f"{clean}_{drill['metadata']['id'][:8]}.json"


def _write_json(path, data):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, sort_keys=True, ensure_ascii=False)
    os.replace(tmp, path)


def write(drill, folder, text=None):
    """Write the drill into the mod's drills folder, the notes beside it as <drill>.txt (the mod's scan reads *.json
    only), and add the drill to manifest.json there (the mod's fallback list beside its folder scan; the mod rewrites it
    on every library refresh). Returns the drill's path."""
    if not folder: raise DrillError('no drills folder: pass --out, or set SHOTOKAN_DRILLS / REFRAMEWORK_DATA / shotokan.json drills_dir')
    if not os.path.isdir(folder): raise DrillError(f'no folder {folder}')
    name = file_name(drill)
    path = os.path.join(folder, name)
    _write_json(path, drill)
    if text is not None:
        with open(path[:-len('.json')] + '.txt', 'w', encoding='utf-8') as f:
            f.write(text + '\n')
    mp = os.path.join(folder, 'manifest.json')
    man = {'files': []}
    if os.path.exists(mp):
        try:
            d = json.load(open(mp, encoding='utf-8'))
            if isinstance(d, dict) and isinstance(d.get('files'), list): man = d
        except ValueError:
            pass
    if name not in man['files']:
        man['files'].append(name)
        _write_json(mp, man)
    return path


def runs(raw):
    """Run-length text of raw_inputs: '0x6x5 0x8 0x2 0x3a' (value, then xN when held N frames)."""
    out, i = [], 0
    while i < len(raw):
        j = i
        while j < len(raw) and raw[j] == raw[i]: j += 1
        out.append(f'{raw[i]:#x}' + (f'x{j - i}' if j - i > 1 else '')); i = j
    return ' '.join(out)


def wakeup(con, player, vs=None, trigger='down', out=None, title=None, count=None, dry=False):
    """`cli.py drill wakeup`: sample, plan, build and (unless dry) write the drill + its notes. Read-only on sf6.db.
    Returns (text, path or None): text = the short description, then the notes."""
    import paths
    vs_given = vs or paths.CONFIG.get('main_character')
    if not vs_given: raise DrillError('no character: pass --vs (or set main_character in shotokan.json)')
    vs = char_name(vs_given)
    if not vs: raise DrillError(f'unknown character {vs_given}')
    info = sample(con, player, vs)
    groups = plan(info['rows'], info['char'])
    drill = build(info, groups, trigger, title, count)
    count = DEFAULT_COUNT[trigger] if count is None else int(count)
    text = notes(info, groups, trigger, count, drill['metadata']['title'])
    path = None if dry else write(drill, out or paths.DRILLS, text)
    text = 'Description: ' + drill['metadata']['description'] + '\n' + text
    return text + (f'\nwrote {path} (+ .txt notes)' if path else '\n(dry run: nothing written)'), path


# ================================================================ the neutral / whiff-punish drill (T-189, 2026-12-23)
# Plain looping recording playback (no reversal entries): the game picks the next slot by its weight (the player's test,
# 2026-12-23: slot weights work in plain playback) and the looping playback overrides the dummy's guard setting.

PLAYBACK_GLOBAL = dict(info_type=2, loop_type=1, play_type=0, record_countdown=0, record_start_type=1, record_type=1)  # as
# the game saved a plain weighted playback drill (the player's ed-test-playback, 2026-12-23)
# Layout v2 (the player, 2026-12-23): fixed slots 1-4 always on (walk forward, walk back, crouch block, the whiffed button
# practised); slots 5-8 hold the chosen extras in order, recorded but off unless --on names them
FIXED_WEIGHTS = (4, 4, 4, 2)
EXTRAS = ('button2', 'jump', 'dr', 'skip', 'di')
EXTRA_WEIGHT = {'button2': 2, 'jump': 1, 'dr': 1, 'skip': 1, 'di': 1}
EXTRA_NAMES = {'button2': 'second button', 'jump': 'jump-in', 'dr': 'Drive Rush', 'skip': 'neutral skip', 'di': 'Drive Impact'}
DEFAULT_EXTRAS = ('button2', 'jump', 'dr', 'skip')   # di in place of skip when the character has no neutral skip listed
MAX_EXTRAS = 4
CROUCH_FRAMES = 10   # crouch block: down-back held
WALK_FRAMES = 21
JUMP_PRESS = 33      # the air button's frame, counted from the jump input, low enough to hit a standing opponent. From the
JUMP_TOTAL = 72      # player's in-game reference recordings (Cammy, 2026-12-23): j.HP on frame 33, j.LK on 34; frame 24
                     # came out too high. Air time isn't measured per character; the slot covers the landing
SLOT_END = 2         # neutral frames after a move's total frames, so the next slot starts once it has recovered
DEFAULT_AFTER = 45   # neutral frames after a move whose total isn't in frame data
MIN_BUTTON_WHIFFS = 3  # a button needs this many whiffs to be one of the two
MIN_OWN = 3          # the player's own jump-ins / Drive Rush buttons needed before the character's are used
TOP_PUNISH = 5       # punish buttons tried for the hold distance, most used first
MARGIN_SQ = 0.05     # hold this far outside the dummy's reach (squares), rounded up to 0.1 square
GROUND_NORMAL = re.compile(r'[1-9][LMH][PK]')
AIR_NORMAL = re.compile(r'j\.([LMH][PK])')

# Neutral skips per character (grill Q6): (input from frame data, name, why it is listed, confirmed by the player).
# Classic motion inputs only, no charge moves (Honda headbutt, Blanka ball, Dee Jay Jackknife are left out). Every entry
# stays unconfirmed until the player checks it in game; a character without an entry gets an empty slot 7.
NEUTRAL_SKIPS = {
    'Ken': ('623HK', 'HK Dragonlash Kick', 'listed as a neutral skip in the coaching notes', False),
    'Cammy': ('214HP', 'HP Quick Spin Knuckle', 'named in the T-189 grill', False),
    'M Bison': ('236HK', 'HK Double Knee Press', "Bison's scissors, listed in the coaching notes (a motion input in SF6)", False),
    'Chun-Li': ('214HK', 'HK Hazanshu', 'a travelling flip kick, safe on block in frame data', False),
    'Terry': ('214HK', 'HK Crack Shoot', 'a travelling flip kick, safe on block in frame data', False),
    'Marisa': ('236HP', 'HP Gladius', 'an armored dashing punch, near safe on block in frame data', False),
    'Sagat': ('236HK', 'HK Tiger Knee Crush', 'a travelling knee, near safe on block in frame data', False),
}

_OK_SET = "(s.excluded IS NULL OR s.excluded = '')"


def _own(col):
    return f"(CASE WHEN g.p1_player_id = {col} THEN g.p1_char ELSE g.p2_char END)"


def _other(col):
    return f"(CASE WHEN g.p1_player_id = {col} THEN g.p2_char ELSE g.p1_char END)"


def display(char):
    return MOD_CHARS[char][1] if char in MOD_CHARS else char


def sq(units):
    """Capture units -> training-room squares (units / 2)."""
    return None if units is None else units / 2


# ---------------------------------------------------------------- the reference data (tests replace these)

def _box_lib(char):
    """frame_data/<char>_boxes.json (box_probe.lua), or None."""
    import shared_core_whiffs as W
    return W.box_lib(char)


def _learned_front(char, move):
    """The learned hurtbox front of a whiffed move (frame_data/whiff_front.json, T-137), or None."""
    import shared_core_whiffs as W
    return W.learned_front(char, move)


def _contact(char):
    """(reach, reach_vs_move) of frame_data/<char>.json: {input: [p90, max, contacts]} (whiff_reach.py), or ({}, {})."""
    from . import framedata as F
    p = os.path.join(F.FRAME_DATA, re.sub(r'[^a-z0-9]', '', char.lower()) + '.json')
    try:
        d = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        return {}, {}
    return d.get('reach') or {}, d.get('reach_vs_move') or {}


def _frames(char, key):
    """(startup, active, recovery) of a move by input from frame data (measured > Capcom > wiki), any of them None."""
    from . import framedata as F
    return tuple(F.lookup(char, key, f)[0] for f in ('startup', 'active', 'recovery'))


def _rush(char):
    """(lead, first) of the character's raw Drive Rush (movement_measured.json, T-106): the fewest Drive Parry frames
    before the rush and the fewest rush frames before an attack; None when not measured."""
    from . import framedata as F
    try:
        m = json.load(open(os.path.join(F.FRAME_DATA, 'movement_measured.json'), encoding='utf-8'))['movement']
    except (OSError, ValueError, KeyError):
        return None
    r = (m.get(char) or m.get(re.sub(r'[^A-Za-z]', '', char)) or {}).get('rush') or {}
    return (int(r['lead']), int(r['first'])) if r.get('lead') is not None and r.get('first') is not None else None


@functools.lru_cache(maxsize=None)
def _whiff_total(char, key, ref):
    """A move's measured total frames when it whiffs (move_frames len_whiff, else total_whiff), or None: many normals
    recover later on a whiff than on hit or block (T-264). ref: framedata.ref_dir()."""
    from . import capcom as CC
    f = (CC.measured_entry(char, key, CC._mf(os.path.join(ref, 'move_frames.json'))) or {}).get('fields') or {}
    v = f.get('len_whiff') or f.get('total_whiff') or {}
    return None if v.get('few') else v.get('value')


def total_frames(char, key, whiff=False):
    """A move's total frames (startup + active + recovery - 1) from frame data, or None. whiff: its length when it whiffs."""
    from . import framedata as FD
    w = _whiff_total(char, key, FD.ref_dir()) if whiff else None
    if w is not None: return int(w)
    s, a, r = _frames(char, key)
    return int(s + a + r - 1) if None not in (s, a, r) else None


# ---------------------------------------------------------------- reach (units, centre to centre)

def _move_key(m):
    import shared_core_whiffs as W
    return W.move_key(m.get('name'), m.get('label'))


def box_actions(lib, move):
    """The box library's actions for a ground normal by input: the one with active frames first, then its continuations."""
    acts = [m for m in ((lib or {}).get('moves') or {}).values() if _move_key(m) == move]
    return sorted(acts, key=lambda m: (not m.get('active'), min((int(k) for k in m.get('per_frame') or {}), default=0)))


def box_reach(lib, move):
    """The hitbox front of a ground normal from where it started (reach_start, else reach), units; None when not probed."""
    rs = [m.get('reach_start', m.get('reach')) for m in box_actions(lib, move) if m.get('active')]
    rs = [r for r in rs if r is not None]
    return max(rs) if rs else None


def box_front(lib, move, frame):
    """The whiffer's furthest-forward hurtbox edge on `frame` of its move: (front, state) with state 'box' (the library
    logged that frame), 'recovered' (the move's frames are over: the standing front) or (None, None) (no frames for it)."""
    acts = box_actions(lib, move)
    if not acts: return None, None
    for m in acts:
        h = ((m.get('per_frame') or {}).get(str(frame)) or {}).get('hurt')
        if h: return max(b[1] for b in h), 'box'
    last = max((int(k) for m in acts for k in (m.get('per_frame') or {})), default=-1)
    if frame > last and ((lib or {}).get('idle') or {}).get('stand') is not None:
        return lib['idle']['stand'], 'recovered'
    return None, None


def button_reach(att, move, dfn):
    """How far `att`'s ground normal reaches a standing `dfn`, centre to centre in units: (value, how). Both box
    libraries: the hitbox front plus the defender's standing hurtbox front. Else the contact reach (whiff_reach.py: 90th
    percentile of the move's contacts, centre to centre). Else (None, 'not measured')."""
    la, ld = _box_lib(att), _box_lib(dfn)
    r = box_reach(la, move)
    stand = ((ld or {}).get('idle') or {}).get('stand')
    if r is not None and stand is not None:
        return r + stand, 'box libraries'
    reach, _ = _contact(att)
    if reach.get(move):
        return reach[move][0], f'contact reach (p90 of {reach[move][2]} contacts)'
    return None, 'not measured'


def punish_reach(pun, button, whf, wmove):
    """How far `pun`'s ground normal reaches `whf` while `wmove` recovers from a whiff, centre to centre in units:
    (value, how, recovered). Box (the punisher probed): the button's hitbox front plus the whiffer's hurtbox front on the
    frame a reaction punish lands (REACT frames after the whiffed move started, plus the button's startup; the whiffer's
    box library, else the learned whiff front) plus the whiffed move's forward travel. Else the contact reach against an
    attacking opponent (reach_vs_move; reach under 5 hits). recovered: True when the whiffed move's total frames are
    over by then (no reaction punish), False when not, None when unknown."""
    import shared_core_whiffs as W
    st = _frames(pun, button)[0]
    tot = total_frames(whf, wmove, whiff=True)
    arrive = W.REACT + int(st) - 1 if st is not None else None
    recovered = None if arrive is None or tot is None else arrive > tot
    lp, lw = _box_lib(pun), _box_lib(whf)
    r = box_reach(lp, button)
    if r is not None and arrive is not None:
        front, how = box_front(lw, wmove, arrive)
        if front is None:
            front, how = _learned_front(whf, wmove), 'learned whiff front'
        if front is not None:
            acts = [m for m in box_actions(lw, wmove) if m.get('active')]
            travel = (acts[0].get('travel') or 0) if acts else 0
            return (r + front + travel, f'box libraries ({how}' + (f', travel {travel:.2f}u' if travel else '') + ')',
                    recovered)
    reach, vs_move = _contact(pun)
    if vs_move.get(button) and vs_move[button][2] >= 5:
        return vs_move[button][0], f'contact reach vs an attacking opponent (p90 of {vs_move[button][2]} hits)', recovered
    if reach.get(button):
        return reach[button][0], f'contact reach (p90 of {reach[button][2]} contacts)', recovered
    return None, 'not measured', recovered


def hold_distance(dummy, buttons, player, punishers):
    """The distance to hold (grill Q5): outside every whiffed button's reach against the player standing, inside the
    player's whiff-punish reach. Tries the punish buttons most used first (at most TOP_PUNISH) and keeps the first whose
    reach clears the dummy's; else the first with a measured reach. Returns a dict: per {button: (units, how)}, lo
    (units, the farthest; None when any is unmeasured), punish, hi (units), hi_how, hold (squares), status ('ok', 'step
    in', 'no punish reach', 'no punish button', 'no reach'), recovered (whiffed buttons over before a reaction punish
    lands), tried [(button, hi)]."""
    per = {b: button_reach(dummy, b, player) for b in buttons}
    known = [v for v, _ in per.values() if v is not None]
    lo = max(known) if per and len(known) == len(per) else None
    out = dict(per=per, lo=lo, punish=None, hi=None, hi_how=None, hold=None, status=None, recovered=[], tried=[])
    first = None
    for p in punishers[:TOP_PUNISH]:
        rs = {b: punish_reach(player, p, dummy, b) for b in buttons}
        his = [v for v, _, _ in rs.values() if v is not None]
        hi = min(his) if rs and len(his) == len(rs) else None
        how = '; '.join(f'vs {b}: {h}' for b, (_, h, _) in rs.items())
        rec = [b for b, (_, _, r) in rs.items() if r]
        out['tried'].append((p, hi))
        if hi is not None and first is None:
            first = (p, hi, how, rec)
        if hi is not None and lo is not None and hi > lo:
            out.update(punish=p, hi=hi, hi_how=how, recovered=rec, status='ok')
            break
    if out['status'] != 'ok':
        if first:
            out.update(punish=first[0], hi=first[1], hi_how=first[2], recovered=first[3])
        elif punishers:
            out['punish'] = punishers[0]
    if lo is None:
        out['status'] = 'no reach'
        return out
    hold = math.ceil(round((sq(lo) + MARGIN_SQ) * 10, 6)) / 10
    if out['status'] == 'ok' and hold > sq(out['hi']):
        hold = round((sq(lo) + sq(out['hi'])) / 2, 2)
    out['hold'] = hold
    if out['status'] != 'ok':
        out['status'] = 'no punish button' if not punishers else ('no punish reach' if out['hi'] is None else 'step in')
    return out


def hold_text(h, dummy, buttons):
    """The description's distance sentence. Every distance names its reference: centre to centre (the characters'
    origins), not the gap between bodies (the checker, 2026-12-23)."""
    btns = ' / '.join(f'{display(dummy)} {b}' for b in buttons)
    pun = h['punish'] or 'a long button'
    if h['status'] == 'ok':
        return f"Hold about {h['hold']:.1f} squares apart (centre to centre) and whiff punish with {pun}."
    if h['status'] == 'step in':
        return (f"Hold about {h['hold']:.1f} squares apart (centre to centre), just outside {btns}, and step in to whiff "
                f"punish with {pun}.")
    if h['status'] in ('no punish reach', 'no punish button'):
        return (f"Hold about {h['hold']:.1f} squares apart (centre to centre), just outside {btns}, and whiff punish with "
                f"{pun} (reach not measured).")
    return f"Hold just outside {btns} (reach not measured) and whiff punish with {pun}."


# ---------------------------------------------------------------- the buttons (sf6.db, read-only)

def whiffed_buttons(con, char, pid=None, vs=None):
    """Neutral pokes that whiffed (pokes: result whiff, class poke or cancellable = mediums and heavies; excluded sets
    left out), pressed on `char`, by one player (`pid`) against `vs`, or by everyone. Returns ([dict(move, n, dist)] most
    whiffed first, dist = the median distance pressed from in units; (whiffs, sets, players, first day, last day))."""
    q = (f"SELECT p.move, p.distance, p.set_key, p.attacker_id, s.played_date FROM pokes p "
         f"JOIN games g ON g.replay_id = p.replay_id JOIN sets s ON s.set_key = p.set_key "
         f"WHERE p.result = 'whiff' AND p.class IN ('poke', 'cancellable') AND {_OK_SET} AND {_own('p.attacker_id')} = ?")
    args = [char]
    if pid is not None:
        q += ' AND p.attacker_id = ?'; args.append(pid)
    if vs is not None:
        q += f" AND {_other('p.attacker_id')} = ?"; args.append(vs)
    by, sets, players, days = {}, set(), set(), []
    for move, dist, sk, aid, day in con.execute(q, args):
        if not move or not GROUND_NORMAL.fullmatch(move): continue
        by.setdefault(move, []).append(dist)
        sets.add(sk); players.add(aid)
        if day: days.append(day)
    out = []
    for m, ds in by.items():
        known = [d for d in ds if d is not None]
        out.append(dict(move=m, n=len(ds), dist=statistics.median(known) if known else None))
    out.sort(key=lambda x: (-x['n'], x['move']))
    return out, (sum(x['n'] for x in out), len(sets), len(players), min(days) if days else None, max(days) if days else None)


def _ranked(con, q, args, pattern):
    by = {}
    for move, n in con.execute(q, args):
        if move and pattern.fullmatch(move): by[move] = by.get(move, 0) + n
    return sorted(by.items(), key=lambda kv: (-kv[1], kv[0]))


def jump_buttons(con, char, pid=None):
    """Forward jump-in air buttons (jump_ins: direction forward, a plain jump, a j.<button> attack) on `char`, by one
    player or by everyone: [(move, n)] most used first."""
    q = (f"SELECT j.jump_attack, COUNT(*) FROM jump_ins j JOIN games g ON g.replay_id = j.replay_id "
         f"JOIN sets s ON s.set_key = j.set_key WHERE j.direction = 'forward' AND j.jump_type = 'jump' AND {_OK_SET} "
         f"AND {_own('j.jumper_id')} = ?" + (' AND j.jumper_id = ?' if pid is not None else '') + ' GROUP BY 1')
    return _ranked(con, q, [char] + ([pid] if pid is not None else []), AIR_NORMAL)


def rush_buttons(con, char, pid=None):
    """The ground normal pressed out of a raw Drive Rush (pressure_strings: the press after an 'approach' Drive Rush row
    of the same string) on `char`, by one player or by everyone: [(move, n)] most used first."""
    q = (f"SELECT b.move, COUNT(*) FROM pressure_strings a JOIN pressure_strings b ON b.set_key = a.set_key "
         f"AND b.replay_id = a.replay_id AND b.attacker_id = a.attacker_id AND b.string_no = a.string_no AND b.idx = a.idx + 1 "
         f"JOIN games g ON g.replay_id = a.replay_id JOIN sets s ON s.set_key = a.set_key "
         f"WHERE a.move = 'Drive Rush' AND a.kind = 'approach' AND {_OK_SET} AND {_own('a.attacker_id')} = ?"
         + (' AND a.attacker_id = ?' if pid is not None else '') + ' GROUP BY 1')
    return _ranked(con, q, [char] + ([pid] if pid is not None else []), GROUND_NORMAL)


def punish_buttons(con, char):
    """The ground normals players on `char` whiff punish with (whiff_windows: punished, a real chance), most used first."""
    q = (f"SELECT w.punish, COUNT(*) FROM whiff_windows w JOIN games g ON g.replay_id = w.replay_id "
         f"JOIN sets s ON s.set_key = w.set_key WHERE w.result = 'punished' AND w.chance = 1 AND {_OK_SET} "
         f"AND {_own('w.punisher_id')} = ? GROUP BY 1")
    return [m for m, _ in _ranked(con, q, [char], GROUND_NORMAL)]


def _pick(own, everyone, min_own=MIN_OWN):
    """(move, n, 'player' / 'character') from the player's own list when they have enough, else everyone's; or None."""
    if own and own[0][1] >= min_own:
        return own[0][0], own[0][1], 'player'
    if everyone:
        return everyone[0][0], everyone[0][1], 'character'
    return None


# ---------------------------------------------------------------- the slots' inputs

def after(char, key, pressed=PRESS):
    """Neutral frames after the input's last frame so the move has recovered: (frames, how)."""
    t = total_frames(char, key, whiff=True)   # nothing is there to hit in the dummy's slots
    if t is None:
        return DEFAULT_AFTER, f'total frames not in frame data: {DEFAULT_AFTER}f neutral'
    return max(0, t - pressed) + SLOT_END, f'{t}f total (frame data)'


def button_slot(char, move):
    """A whiffed button: pressed PRESS frames, then neutral through its recovery. (raw, how)."""
    if not GROUND_NORMAL.fullmatch(move or ''): raise Unbuildable(f'button {move} needs a state or hold')
    n, how = after(char, move)
    return [NUMPAD[move[0]] | BTN[move[1:]]] * PRESS + [0] * n, how


def jump_slot(move):
    """A forward jump-in: up-forward held JUMP_HOLD frames, the air button at JUMP_PRESS, neutral to JUMP_TOTAL."""
    m = AIR_NORMAL.fullmatch(move or '')
    if not m: raise Unbuildable(f'air button {move} needs a direction or state')
    return ([UP | FWD] * JUMP_HOLD + [0] * (JUMP_PRESS - JUMP_HOLD) + [BTN[m.group(1)]] * PRESS
            + [0] * (JUMP_TOTAL - JUMP_PRESS - PRESS)), f'button on jump frame {JUMP_PRESS} (Cammy reference timing)'


def rush_slot(char, move):
    """A raw Drive Rush into a button: Drive Parry (MP+MK) held `lead` frames, forward-neutral-forward with the parry
    still held, neutral through the rush until rush frame `first`, the button, neutral through its recovery."""
    r = _rush(char)
    if not r: raise Unbuildable(f'no measured Drive Rush timing for {char}')
    if not GROUND_NORMAL.fullmatch(move or ''): raise Unbuildable(f'button {move} needs a state or hold')
    lead, first = r
    pp = BTN['MP'] | BTN['MK']
    n, how = after(char, move)
    return ([pp] * max(1, lead) + [pp | FWD, pp, pp | FWD] + [0] * max(0, first - 1)
            + [NUMPAD[move[0]] | BTN[move[1:]]] * PRESS + [0] * n), f'parry {lead}f, 66, button on rush frame {first}; {how}'


def skip_slot(char):
    """The character's neutral skip from NEUTRAL_SKIPS: its motion input, then neutral through its recovery."""
    e = NEUTRAL_SKIPS.get(char)
    if not e: raise Unbuildable(f'no neutral skip listed for {char}')
    frames, _ = motion_frames(e[0])
    n, how = after(char, e[0])
    return frames + [0] * n, f"{e[0]}, {'confirmed' if e[3] else 'unconfirmed'}; {how}"


def di_slot(char):
    n, how = after(char, 'HPHK')
    return [BTN['HP'] | BTN['HK']] * PRESS + [0] * n, how


def _fail(reason):
    def f():
        raise Unbuildable(reason)
    return f


def walk_slot(d):
    return [d] * WALK_FRAMES, f"{'forward' if d == FWD else 'back'} {WALK_FRAMES}f"


def crouch_slot():
    """Crouch block: down-back held CROUCH_FRAMES frames (T-189 v2)."""
    return [DB] * CROUCH_FRAMES, f'down-back {CROUCH_FRAMES}f'


def default_extras(dummy):
    """`button2,jump,dr,skip`, with `di` in place of `skip` when the character has no neutral skip listed."""
    return [x if x != 'skip' or dummy in NEUTRAL_SKIPS else 'di' for x in DEFAULT_EXTRAS]


def parse_extras(text, dummy):
    """--extras 'jump,dr' -> ['jump', 'dr'] (slot order 5-8): at most 4, each once, from EXTRAS; None -> the default."""
    if text is None:
        return default_extras(dummy)
    xs = [x.strip().lower() for x in str(text).split(',') if x.strip()]
    bad = [x for x in xs if x not in EXTRAS]
    if bad: raise DrillError(f"--extras: unknown {', '.join(bad)} (choose from {', '.join(EXTRAS)})")
    if len(set(xs)) != len(xs): raise DrillError('--extras: each extra once')
    if len(xs) > MAX_EXTRAS: raise DrillError(f'--extras: at most {MAX_EXTRAS} (slots 5-8)')
    return xs


def parse_on(text, extras):
    """--on 'dr,skip' -> {'dr', 'skip'}: extras switched on; each must be in --extras. None -> none on."""
    xs = {x.strip().lower() for x in str(text or '').split(',') if x.strip()}
    bad = sorted(x for x in xs if x not in extras)
    if bad: raise DrillError(f"--on: {', '.join(bad)} not in the extras ({', '.join(extras) or 'none'})")
    return xs


def neutral_slots(dummy, button, extras, button2=None, jump=None, rush=None):
    """The 8 slots (T-189 v2): fixed 1-4 (walk forward, walk back, crouch block, the whiffed button) and the extras in
    slot order 5-8, the rest empty. [dict(kind, name, weight, raw, how, reason)]; raw None with the reason when a slot
    can't be built or holds nothing."""
    todo = [('walk_fwd', 'Walk fwd 21f', lambda: walk_slot(FWD)),
            ('walk_back', 'Walk back 21f', lambda: walk_slot(BACK)),
            ('crouch_block', f'Crouch block {CROUCH_FRAMES}f', crouch_slot),
            # no distance in the name: the mod would show a press distance beside the hold distance (the checker, 2026-12-23)
            ('button', f"{display(dummy)} {button['move']}", lambda: button_slot(dummy, button['move']))]
    for x in extras:
        if x == 'button2':
            todo.append(('button2', f"{display(dummy)} {button2['move']}", lambda: button_slot(dummy, button2['move']))
                        if button2 else ('button2', None, _fail('no second whiffed button')))
        elif x == 'jump':
            todo.append(('jump', f'Jump-in {jump[0]}', lambda: jump_slot(jump[0])) if jump
                        else ('jump', None, _fail('no forward jump-in button')))
        elif x == 'dr':
            todo.append(('dr', f'DR {rush[0]}', lambda: rush_slot(dummy, rush[0])) if rush
                        else ('dr', None, _fail('no Drive Rush button')))
        elif x == 'skip':
            todo.append(('skip', NEUTRAL_SKIPS[dummy][1] if dummy in NEUTRAL_SKIPS else None, lambda: skip_slot(dummy)))
        elif x == 'di':
            todo.append(('di', 'Drive Impact', lambda: di_slot(dummy)))
    while len(todo) < MAX_SLOTS:
        todo.append(('empty', None, _fail('not in --extras')))
    out = []
    for i, (kind, name, fn) in enumerate(todo):
        s = dict(kind=kind, name=clip_name(name), weight=FIXED_WEIGHTS[i] if i < 4 else EXTRA_WEIGHT.get(kind, 1),
                 raw=None, how=None, reason=None)
        try:
            s['raw'], s['how'] = fn()
        except Unbuildable as e:
            s['reason'] = str(e)
        out.append(s)
    return out


def slot_on(s, i, on):
    """Fixed slots 1-4 are on; an extra is on when --on names it."""
    return bool(s['raw']) and (i < 4 or s['kind'] in on)


# ---------------------------------------------------------------- the drill

def _choose(ranked, given, avoid=None):
    """The button dict: `given` (a plain ground normal; its whiff stats when it is in the list, else n 0) or the first in
    `ranked` that isn't `avoid`; None when there is none."""
    if given:
        g = given.strip().upper()
        if not GROUND_NORMAL.fullmatch(g): raise DrillError(f'button {given}: a plain ground normal like 5MK')
        if avoid and g == avoid: raise DrillError(f'--button2 {given} must differ from the practised button')
        return next((b for b in ranked if b['move'] == g), dict(move=g, n=0, dist=None))
    return next((b for b in ranked if b['move'] != avoid), None)


def neutral_info(con, player=None, char=None, vs=None, button=None, button2=None, want2=True):
    """Who the dummy plays: one player's whiffed pokes against `vs` on the character they poked with most against it, or
    the character's whiffed pokes across every player. The practised button: `button`, else the most whiffed (3+ whiffs);
    the second (only when `want2`): `button2`, else the next most whiffed (a player short of one: every player's on the
    character). Returns dict(mode, dummy, vs, pid, cfn, name, button, button2, sample, jump, rush, punishers, button_note,
    other_chars)."""
    if bool(player) == bool(char):
        raise DrillError('pass --player CFN or --char CHAR (one of them)')
    info = dict(vs=vs, pid=None, cfn=None, name=None, button_note=None, other_chars=[], button2=None)
    pid = None
    if player:
        p = find_player(con, player)
        if not p: raise DrillError(f'no player {player}')
        pid = p[0]
        info.update(mode='player', pid=p[0], cfn=p[1], name=p[2])
        chars = con.execute(
            f"SELECT {_own('p.attacker_id')}, COUNT(*) FROM pokes p JOIN games g ON g.replay_id = p.replay_id "
            f"JOIN sets s ON s.set_key = p.set_key WHERE p.attacker_id = ? AND {_other('p.attacker_id')} = ? AND {_OK_SET} "
            f"GROUP BY 1 ORDER BY 2 DESC, 1", (p[0], vs)).fetchall()
        if not chars: raise DrillError(f'{p[2]}: no neutral pokes against {vs}')
        info['dummy'] = chars[0][0]
        info['other_chars'] = [c for c, _ in chars[1:]]
        own, info['sample'] = whiffed_buttons(con, info['dummy'], p[0], vs)
        ranked = [b for b in own if b['n'] >= MIN_BUTTON_WHIFFS]
        if not ranked and not button:
            raise DrillError(f'{p[2]}: under {MIN_BUTTON_WHIFFS} whiffs of any neutral poke against {vs}')
    else:
        c = char_name(char)
        if not c: raise DrillError(f'unknown character {char}')
        info.update(mode='character', dummy=c)
        own, info['sample'] = whiffed_buttons(con, c)
        ranked = [b for b in own if b['n'] >= MIN_BUTTON_WHIFFS]
        if not ranked and not button: raise DrillError(f'no whiffed neutral pokes for {c} in sf6.db')
    info['button'] = _choose(ranked, button)
    if want2:
        b2 = _choose(ranked, button2, info['button']['move'])
        if b2 is None and info['mode'] == 'player':
            more, _ = whiffed_buttons(con, info['dummy'])
            b2 = _choose([b for b in more if b['n'] >= MIN_BUTTON_WHIFFS], None, info['button']['move'])
            if b2:
                info['button_note'] = (f"second button ({b2['move']}) from every {info['dummy']} player: the player has "
                                       f"under {MIN_BUTTON_WHIFFS} whiffs of any other poke")
        info['button2'] = b2
    d = info['dummy']
    info['jump'] = _pick(jump_buttons(con, d, pid) if pid else [], jump_buttons(con, d))
    info['rush'] = _pick(rush_buttons(con, d, pid) if pid else [], rush_buttons(con, d))
    info['punishers'] = punish_buttons(con, vs)
    return info


def extras_on_text(slots, on):
    names = [EXTRA_NAMES[s['kind']] for i, s in enumerate(slots) if i >= 4 and slot_on(s, i, on)]
    return 'Extras on: ' + ', '.join(names) + '.' if names else 'No extras on.'


def neutral_description(info, slots, on, hold):
    """2-3 short sentences (the mod's panel is small): who and the button practised, which extras are on, the distance
    to hold with the punish button."""
    who = (f"{info['name']} ({display(info['dummy'])})" if info['mode'] == 'player'
           else f"{display(info['dummy'])} (common pokes)")
    return (f"Vs {who} as {display(info['vs'])}: practise whiff punishing {info['button']['move']}. {extras_on_text(slots, on)} "
            + hold_text(hold, info['dummy'], [info['button']['move']]))


def _button_line(b):
    if not b['n']:
        return f"{b['move']} (picked by hand: no whiffs in the sample)"
    return f"{b['move']} {b['n']} whiffs" + (f" from {sq(b['dist']):.2f} sq" if b.get('dist') is not None else '')


def neutral_notes(info, slots, on, hold, title):
    """The long notes (stdout and the sidecar <drill>.txt)."""
    d, vs = info['dummy'], info['vs']
    n, sets, players, first, last = info['sample']
    span = f', {first} to {last}' if first else ''
    if info['mode'] == 'player':
        L = [title, f"{info['name']} (CFN {info['cfn']}, {d}) neutral against {vs}: {n} whiffed neutral pokes (mediums and "
                    f"heavies) in {sets} sets{span} (SHOTOKAN sf6.db, T-189)."]
        if info.get('other_chars'):
            L.append(f"Also played {', '.join(info['other_chars'])} against {vs} (not in this drill).")
    else:
        L = [title, f"{d} neutral, every player: {n} whiffed neutral pokes (mediums and heavies) by {players} players in "
                    f"{sets} sets{span} (SHOTOKAN sf6.db, T-189). The player plays {vs}."]
    L.append('Plain looping recording playback: start playback in training mode; the game picks each next slot by its '
             'weight (walks and crouch block 4, buttons 2, the rest 1). No reversal entries; the looping playback overrides '
             'the dummy guard. Set the dummy to Classic controls.')
    L.append('Slots 1-4 always on; extras (slots 5-8) on only when --on names them: switch more on in the mod to make it '
             'harder. ' + extras_on_text(slots, on))
    L.append('Button practised (median distance pressed from, centre to centre): ' + _button_line(info['button']))
    if info.get('button2'):
        L.append('Second button: ' + _button_line(info['button2']))
    if info.get('button_note'):
        L.append('  ' + info['button_note'])
    for key, label in (('jump', 'Jump-in button'), ('rush', 'Drive Rush button')):
        v = info.get(key)
        if v:
            L.append(f"{label}: {v[0]} ({v[1]} times, " + ("the player's own" if v[2] == 'player' else f'every {d} player') + ')')
    L.append("Distance to hold (from the practised button only): every number here is origin to origin (the characters' "
             'centre lines), not the gap between their bodies; squares = units / 2:')
    for b, (v, how) in hold['per'].items():
        L.append(f'  {d} {b} reaches the player standing at ' + (f'{sq(v):.2f} sq ({how})' if v is not None else 'not measured'))
    if hold['punish']:
        L.append(f"  whiff punish with {vs} {hold['punish']} (the {vs} button most used on real whiff-punish chances "
                 f"whose reach clears the dummy's): "
                 + (f"{sq(hold['hi']):.2f} sq ({hold['hi_how']})" if hold['hi'] is not None else 'reach not measured'))
        tried = [f'{p} ' + (f'{sq(h):.2f} sq' if h is not None else 'not measured') for p, h in hold['tried'] if p != hold['punish']]
        if tried:
            L.append('  punish buttons tried before it: ' + '; '.join(tried))
    else:
        L.append(f'  no {vs} whiff-punish button in sf6.db')
    if hold['recovered']:
        L.append(f"  {', '.join(hold['recovered'])} is over before a reaction punish lands: punish it from spacing (press "
                 'into the whiff), not on reaction')
    L.append('  ' + {'ok': f"hold about {hold['hold']:.1f} sq: outside the dummy's button, inside the punish" if hold['hold'] else '',
                     'step in': "the punish doesn't reach past the dummy's button from a standstill: hold just outside and step in",
                     'no punish reach': "hold just outside the dummy's button; the punish button's reach isn't measured",
                     'no punish button': "hold just outside the dummy's button",
                     'no reach': "the dummy button's reach isn't measured: no distance given"}[hold['status']])
    L.append('Slots:')
    for i, s in enumerate(slots):
        if s['raw']:
            L.append(f"  {i + 1} '{s['name']}' weight {s['weight']}, {'on' if slot_on(s, i, on) else 'off'}, "
                     f"{len(s['raw'])}f ({s['how']}): {runs(s['raw'])}")
        else:
            L.append(f"  {i + 1} empty ({s['kind']}): {s['reason']}")
    e = NEUTRAL_SKIPS.get(d)
    if e and any(s['kind'] == 'skip' for s in slots):
        L.append(f'Neutral skip: {e[1]} ({e[0]}): {e[2]}; ' + ('confirmed by the player.' if e[3] else 'unconfirmed: check it in game.'))
    L.append("The button slots don't walk back: a button that travels moves the dummy in, and the walks (forward and back, "
             "same weight) even it out over time; keeping the distance is the player's job."
             + (f' The jump-in\'s button timing (jump frame {JUMP_PRESS}) comes from a Cammy reference recording; other '
                'characters may jump faster or slower.' if any(s['kind'] == 'jump' for s in slots) else ''))
    return '\n'.join(L)


def build_neutral(info, slots, on, hold, title=None, now=None, drill_id=None):
    """The neutral drill dict (schema version 1): plain playback settings, the 8 slots with names and weights, slots 1-4
    on and the extras named by `on`, every reversal entry unused."""
    for c in (info['dummy'], info['vs']):
        if c not in MOD_CHARS: raise DrillError(f'no mod character id for {c}')
    rec = [slot(i, s['raw'], s['name'], s['weight'], slot_on(s, i, on)) for i, s in enumerate(slots)]
    now = now or datetime.datetime.now(datetime.timezone.utc)
    dummy_id, dummy_name = MOD_CHARS[info['dummy']]
    who = f"{info['name']} {info['dummy']}" if info['mode'] == 'player' else info['dummy']
    return dict(
        action_record=dict(global_settings=dict(PLAYBACK_GLOBAL), playback_mode=PLAYBACK_MODE,
                           reversal_slots={t: [_entry() for _ in range(REVERSAL_ENTRIES)] for t in TRIGGERS}, slots=rec),
        compatibility=dict(dummy_character_id=dummy_id, dummy_character_name=dummy_name,
                           player_character_id=MOD_CHARS[info['vs']][0]),
        metadata=dict(author='SHOTOKAN', created_at=now.strftime('%Y-%m-%dT%H:%M:%SZ'),
                      description=neutral_description(info, slots, on, hold), id=drill_id or str(uuid.uuid4()),
                      tags=['shotokan', 'neutral', 'whiff punish'],
                      title=title or f"{who} neutral vs {info['vs']}"),
        training_settings=dict(TRAINING_SETTINGS), version=1)


def neutral(con, player=None, char=None, vs=None, button=None, button2=None, extras=None, on=None, out=None, title=None,
            dry=False, drill_id=None):
    """`cli.py drill neutral`: the buttons, the 8 slots, the distance, the drill and (unless dry) the files. Read-only on
    sf6.db. extras / on: the comma lists of --extras / --on. Returns (text, path or None): the short description, then
    the notes."""
    import paths
    vs_given = vs or paths.CONFIG.get('main_character')
    if not vs_given: raise DrillError('no character for the player: pass --vs (or set main_character in shotokan.json)')
    vs_c = char_name(vs_given)
    if not vs_c: raise DrillError(f'unknown character {vs_given}')
    if extras is not None:
        parse_extras(extras, None)   # refuse a bad list before reading sf6.db
    if button2 and extras is not None and 'button2' not in parse_extras(extras, None):
        raise DrillError('--button2 needs button2 in --extras')
    want2 = extras is None or 'button2' in parse_extras(extras, None)
    info = neutral_info(con, player, char, vs_c, button, button2, want2)
    xs = parse_extras(extras, info['dummy'])
    on_set = parse_on(on, xs)
    slots = neutral_slots(info['dummy'], info['button'], xs, info['button2'], info['jump'], info['rush'])
    hold = hold_distance(info['dummy'], [info['button']['move']], vs_c, info['punishers'])
    drill = build_neutral(info, slots, on_set, hold, title, drill_id=drill_id)
    text = neutral_notes(info, slots, on_set, hold, drill['metadata']['title'])
    path = None if dry else write(drill, out or paths.DRILLS, text)
    text = 'Description: ' + drill['metadata']['description'] + '\n' + text
    return text + (f'\nwrote {path} (+ .txt notes)' if path else '\n(dry run: nothing written)'), path
