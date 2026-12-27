"""Oki strings and after-block decisions (2026-12-13, shog): two passes over a capture's frames.

oki_strings: the attacker's whole string on the defender's wake-up, press by press.
  - Start: the defender comes out of GETUP (wake-up frame w, the defender's first free frame); the string is the attacker's
    presses from the first one that starts within 40 frames before w to 30 frames after it (a meaty is pressed before the
    defender is up). A press that whiffs while the defender is still down, with another press right after, is a 'frame kill'
    (whiffed to time the first press) and doesn't end the string.
  - The first real press (not an approach or frame kill) is kind 'first press' (T-167, shog 2026-12-21; 'meaty' until then,
    though it marked the first press whatever its timing). Its timing against the wake-up: wake_active = its first active
    frame - w, first active = the press's first frame + startup - 1 (as `gap`; startup and active frames by label through
    framedata.lookup, measured > Capcom > wiki (T-188), else the measured value of the press's own move id, press_frames);
    meaty = 1 when it is active on or before w and still active on w (first active + active frames - 1 >= w; without an
    active count, active on or before w), else 0; NULL for throws (meaty is a strike's timing) and unknown startup. Only a first press active within
    OKI_WINDOW (12) frames after w is oki (shog's addition, T-167): a later first press drops the whole string from
    oki_strings, the wake-up keeps no string (wakes string_no None) and its presses stay free for pressure strings and
    pokes. A first press with unknown startup can't be timed and is kept.
  - A press: the attacker enters an attack / special / super / throw state, or starts a new move while still in one (a chain
    or cancel; a move's own landing / recovery part isn't a new press, nor is the second action id a normal goes on
    under when it whiffs: goes_on, T-263).
  - The turn is over (shog, 2026-12-13, provisional until the oki sequence is defined further) when a blocked press is not
    plus on block (reference Block Adv <= 0: measured > Capcom > wiki, T-188; measured advantage when none has a value or the press was an oki first press), or on the third light (lights chain,
    so up to three keep the turn), unless the next press came before the defender left blockstun (a chain, cancel or Drive
    Rush cancel keeps the turn, 2026-12-13), or when the press didn't end up blocked (it hit, threw, whiffed, was parried, or the
    defender hit first). The press that ends the turn is tracked too, and so is what the attacker did right after it (`follow`).
  - Each press is judged against the press before it: `gap` = (this press's first active frame) - (the frame a 4-frame
    button pressed on the defender's first free frame would be active). gap <= 0 beats or trades with a 4f button: a frame
    trap (shog's rule: follow-up startup <= 4 + block advantage). Pressed before the defender left blockstun = a blockstring.
    Startup: by label, measured > Capcom > wiki (framedata.lookup, T-188), else the press's own move id's (press_frames;
    every startup and reference block advantage here since T-192); unknown startup leaves gap empty.
  - follow (what came after this press, for every press): 'blockstring', 'frame trap', 'gapped', 'throw', 'shimmy' (walked
    back), 'walk forward', 'jump', 'drive rush', 'block / nothing'; 'end' when the round moved on (hit, knockdown, a teched throw).
  - result: 'blocked', 'hit' (a strike landed), 'throw' (a throw or command grab landed: the attacker's throw hit while the
    defender was held), 'teched' (the defender was held but teched the throw: no throw hit; 2026-12-15, before then these
    were 'throw' too), 'got hit', 'whiff', 'approach'.
Kimberly's spray cans in strings (T-136, shog 2026-12-18, K3): a can lands about 105 frames after the throw, while she is
  doing something else, and the game credits its hit to that action. With `cans` (kimberly_stocks.capture_throws per side):
  - a can thrown in the string is a press whose result is the can's own (hit / blocked / parried / whiff, whenever it lands;
    absorbed reads blocked, clashed whiff); it doesn't end the turn while another press follows within CAN_NEXT frames;
  - a can that lands during the string (from the string's start, or from 40 frames before the wake-up for oki) but was
    thrown before it gets a row of its own there, kind 'can';
  - a can's contact is never a press's result (its hit or block is skipped, also for pokes); a blocked can is the block
    the next press is judged against (blockstring / frame trap / gapped), so "can blocked, then 2LP" reads as a frame trap;
  - a can that hits ends the string: the can's row carries the damage, and the last row ends with end_reason 'can hit'
    (or the can's own row, end_reason 'hit', when it is the last).
after_block: every time a player leaves blockstun (Structure note #4, frame-aware defense): the move just blocked, its
  block advantage (measured from the capture: frames between the attacker being free and the defender being free; the
  reference value alongside: measured > Capcom > wiki, T-188), and what the defender did in the next 30 frames and how it ended.
  - measured adv > 0 = the attacker was free first (plus). Only measured when the move simply recovered; when the attacker
    chained, cancelled or Drive Rushed before the defender was free, `attacker_continued` = 1 and adv_sign = 'plus'. Otherwise
    adv_sign comes from the measured value, else the reference value (wiki_adv, T-188).
  - action: 'press' (with the move and frames waited), 'throw tech', 'jump', 'parry', 'drive rush', 'backdash' (2026-12-16, with
    recovery and throw_inv), 'held'.
  - result (next 45 frames): 'hit first' (the defender's hit landed), 'got hit' / 'got counter hit' / 'got punish counter',
    'blocked again', 'thrown' (the attacker's throw landed), 'teched' (the defender teched it; 2026-12-15, 'thrown' before), 'nothing'.
  - next_contact / gap (T-250): how soon the attacker touched the defender again, and how many frames the defender was free
    before the next strike (next_attack).
"""
import re
from shotokan import movelabels as MV

ACT = ('ATCK', 'SPECIAL', 'SUPER', 'THROW')
JUMP = {'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'WJUMP', 'WSJUMP', 'TJUMP', 'FALL', 'JDEF'}
MOVE = {'FOOTWORK', 'WALK', 'DASH', 'KDASH', 'DUCK_WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN'}
FREE = MOVE | JUMP | {'PARRY', 'DEF'}
APPROACH = re.compile(r'^(Drive Rush|Quick Dash|Forward Dash|Dash|Run|Sprint|SJC|Arc Step)\b')   # moves that close in for the next press (2026-12-13)
# C. Viper's super jump cancel (High Jump out of a normal or special; 2026-12-16): a cancel step in the string, row move 'SJC',
# kind / result 'approach' like a Drive Rush cancel (no +4). A super jump from neutral isn't a press, like any jump.
SUPER_JUMP = 'BAS_Hi_JUMP'


def _sjc_start(names, side, mname, a, b):
    """True on the first frame of a super jump cancelled out of an attack (a in SJUMP, the frame before in an attack state)."""
    return a.get('act_st_name') == 'SJUMP' and b.get('act_st_name') in ACT and (mname(names, side, a.get('action_id')) or '').startswith(SUPER_JUMP)
LIGHT = re.compile(r'^[25]?L[PK]( \(1\+ drink\))?$')   # Jamie's 5LP (1+ drink) too (T-219)
BEFORE, AFTER, NEXT = 40, 30, 30
FIRST_PRESS = 'first press'   # oki_strings kind of a string's first real press (T-167; 'meaty' until 2026-12-21)
OKI_WINDOW = 12   # frames: an oki first press must be active by w + OKI_WINDOW, later is not oki (T-167, shog 2026-12-21)
SHIMMY_WAIT = 45   # frames after the walk-back window in which the attacker's hit counts as the shimmy's (2026-12-14)
HOLD_SLACK = 10    # frames after the defender's hold ends in which the attacker's throw hit still counts as the throw's (2026-12-15)
CAN_NEXT = 120     # frames: a press this soon after a can throw keeps the string going (the can lands ~105 frames after it; T-136)
CAN_RESULT = {'hit': 'hit', 'blocked': 'blocked', 'absorbed': 'blocked', 'parried': 'parried', 'clashed': 'whiff', 'whiffed': 'whiff'}
_CAN_ORDER = ('hit', 'blocked', 'absorbed', 'parried', 'clashed', 'whiffed')   # a double throw: the better of its two cans


def can_index(cans, side):
    """`side`'s cans (T-136): ({throw's first frame index: dict(k, outcome, kcs = [contact frame indexes])}, the frames whose
    hits and blocks are a can's, not a press's). cans: {side: kimberly_stocks.capture_throws rows}; ({}, set()) without."""
    by = {}
    for t in (cans or {}).get(side) or []:
        e = by.setdefault(t['k'], dict(k=t['k'], outcome='whiffed', kcs=[]))
        if t.get('kc') is not None and t['outcome'] in CAN_RESULT and t['outcome'] not in ('clashed', 'whiffed'): e['kcs'].append(t['kc'])
        if _CAN_ORDER.index(t['outcome']) < _CAN_ORDER.index(e['outcome']): e['outcome'] = t['outcome']
    skip = {kc + d for e in by.values() for kc in e['kcs'] for d in range(3)}   # the contact frame and the 2 after (blockstun shows a frame late)
    return by, skip


def frames_of(fd, label):
    """Wiki [startup, active, recovery] for a move label (normals by input; specials through the frame-data aliases), or None.
    The wiki's row only: startup() / active_frames() read through framedata.lookup (T-188)."""
    from shotokan import framedata as FD
    fr_ = (fd or {}).get('frames') or {}
    if not label: return None
    v = fr_.get(label)
    if v is None:
        t = FD.wiki_key(fd, label)
        v = fr_.get(t) if t else None
    return v if isinstance(v, (list, tuple)) and v else None


def hold_varies(char, label):
    """True for a held move with no fixed timing (shared_core_analyze.HOLD_VARIES, T-196)."""
    import shared_core_analyze as A
    return (char, label) in A.HOLD_VARIES


def startup(fd, label):
    """Startup for a move label, or None: our measured value (move_frames.json), else Capcom's, else the wiki's `frames`
    (normals by input; specials through the frame-data aliases) or `hit` (T-188: framedata.lookup, measured > Capcom > wiki;
    the wiki's alone before). fd: the character's frame_data file (its 'character' names the character). Throws: 5.
    None for a held move whose startup depends on the hold (T-196: Ed's 5[HP])."""
    if not label or hold_varies((fd or {}).get('character'), label): return None
    if label.startswith('Throw'): return 5
    from shotokan import framedata as FD
    return FD.fd_value(fd, label, 'startup')


def active_frames(fd, label):
    """Active frames for a move label (measured > Capcom > wiki, T-188), or None (throws: None; never assumed)."""
    if not label or label.startswith('Throw'): return None
    from shotokan import framedata as FD
    v = FD.fd_value(fd, label, 'active')
    return v if v is not None and v > 0 else None


_MF = {}


def _by_id(path=None):
    """{(char, id): {patch: fields}} of our measured move property reference (frame_data/move_frames.json, or
    SHOTOKAN_FRAME_REF's), read once per path; without the moves that have no hitbox (no_hitbox, T-192)."""
    import json, os
    from shotokan import framedata as FD
    path = path or os.path.join(FD.ref_dir(), 'move_frames.json')
    if path not in _MF:
        by, bare = {}, set()
        try:
            d = json.load(open(path, encoding='utf-8'))
        except (OSError, ValueError):
            d = {}
        for ch, pts in (d.get('characters') or {}).items():
            for pt, moves in pts.items():
                for m in moves:
                    by.setdefault((ch, m.get('id')), {})[pt] = m.get('fields') or {}
                    if m.get('no_hitbox'): bare.add((ch, m.get('id')))
        _MF[path] = {k: v for k, v in by.items() if k not in bare}
    return _MF[path]


def _game_id(aid):
    """The game's move id of a frame's action id, or None: label_capture's OD-chain (900000 + id) and strength (7x00000 + id)
    ids give it back (as moveframes)."""
    try:
        aid = int(aid)
    except (TypeError, ValueError):
        return None
    return aid % 100000 if aid >= 900000 else aid


MIN_CONTACTS = 3   # blocked or landed contacts on a patch before none of them on the startup's frame says anything


def _own(x):
    """What the patch measured itself of a field: a value carried from an older patch keeps this one's samples in `new`."""
    return (x.get('new') or {}) if x.get('carried') else x


def unsupported(fields):
    """Whether a patch's own contacts speak against the startup it holds for a move id (T-192). The table takes the earliest
    contact seen twice as the startup, so two stray contacts are enough (Ingrid's 964: 2 of 149 at frame 4, 130 at 43). Its
    normal advantages count only contacts on that very frame: an advantage without any (n 0, or a spacing range without its
    `first`) while MIN_CONTACTS or more were blocked or landed says the move doesn't connect there. False when no advantage
    was measured on the patch, and for an air move (its range is by height, not by frame)."""
    late = False
    for k, stop in (('block_adv', 'hitstop_block'), ('hit_adv', 'hitstop_hit')):
        raw = fields.get(k) or {}; x = _own(raw)
        if (raw.get('varies') or x.get('varies')) == 'height': return False
        if not x: continue
        if x.get('first') is not None if x.get('varies') == 'spacing' else x.get('n'): return False
        late = late or (_own(fields.get(stop) or {}).get('n') or 0) >= MIN_CONTACTS
    return late


def _measured(char, aid, field, patch=None, path=None):
    """(value, fields it came from) of a move id's measured field on `patch` (None: the newest in the table), or (None, {}).
    Firm values only (not few, not varies). A patch can give an id another move or timing (Yasmine's 955: 13 frames of
    startup, then 21), so another patch's value stands in only when nothing measured on this one says otherwise: neither the
    field itself (few samples count here) nor the id's startup differs. A startup its own patch's contacts speak against
    (unsupported) is no measurement, unless another patch measured the same one by itself."""
    rows = _by_id(path).get((char, _game_id(aid)))
    if not rows: return None, {}
    order = sorted(rows)
    here = max((p for p in order if patch and p <= str(patch)), default=order[0] if patch else order[-1])
    def get(p, f, bad=()): return {} if f == 'startup' and p in bad else rows.get(p, {}).get(f) or {}
    seen = lambda p, f, bad=(): _own(get(p, f, bad)).get('value')   # measured on p itself
    bad = {p for p in order if unsupported(rows[p]) and not any(q != p and seen(q, 'startup') == seen(p, 'startup') for q in order)}
    firm = lambda x: isinstance(x.get('value'), int) and not x.get('few') and not x.get('varies')
    x = get(here, field, bad)
    if firm(x) and not x.get('carried'): return x['value'], rows[here]
    # the value build carried here from an older patch, then the older patches' own (nearest first), then the newer ones'
    others = [(x['carried'], x, rows[here])] if x.get('carried') and not (field == 'startup' and x['carried'] in bad) else []
    others += [(p, get(p, field, bad), rows[p]) for p in [p for p in order if p < here][::-1] + [p for p in order if p > here] if not get(p, field, bad).get('carried')]
    p, x, src = next((o for o in others if firm(o[1])), (None, None, None))
    if x is None: return None, {}
    pairs = ((seen(here, field, bad), x['value']), (seen(here, 'startup', bad), seen(p, 'startup', bad)))
    return (x['value'], src) if all(a is None or b is None or a == b for a, b in pairs) else (None, {})


def measured_frames(char, aid, path=None, patch=None):
    """(startup, active) of the character's move id from our measured move property reference (frame_data/move_frames.json,
    T-114 / T-128, built from the captures by cli.py frames build) on the replay's patch (_measured); (None, None) without one."""
    su, f = _measured(char, aid, 'startup', patch, path)
    ac = (f.get('active') or {}).get('value')
    return su, ac if su is not None and isinstance(ac, int) and ac > 0 else None


def measured_block(char, aid, path=None, patch=None):
    """Block advantage of the character's move id from the same reference (_measured), or None."""
    return _measured(char, aid, 'block_adv', patch, path)[0]


def replay_patch(rid):
    """The patch a replay was played on: its sidecar's date (actionids.patch_of_replay), else the capture file's date (captures
    from before 2026-12-09 have no sidecar, about half of them all; a replay is recorded before the next patch, which breaks
    it), or None without a file."""
    from shotokan import actionids
    out = actionids.patch_of_replay(rid)
    if out is None and rid:
        import datetime as dt, os, paths
        p = paths.find_capture(rid)
        if p: out = actionids.patch_when(dt.datetime.fromtimestamp(os.path.getmtime(p), dt.timezone.utc))
    return out


def _on(patch):
    return {'patch': patch} if patch else {}


def press_frames(fd, label, char, aid, patch=None, early=None):
    """(startup, active) for timing a press (T-167): startup() / active_frames() (by label: measured > Capcom > wiki, T-188;
    throws 5) when one has the move, else the measured reference by the press's own move id (measured_frames): a label can
    cover versions with different values, so it answers nothing (T-192: Dee Jay's Double Rolling Sobat), but the id names
    one; so it does when the label's answer left this id's version out (framedata.by_started). patch: the replay's.
    early: early(startup) says whether this press connected before that startup (connected_early); the id's value then
    can't be this press's and isn't used. (None, None) when none has a startup, and for a held move whose startup depends
    on the hold."""
    if hold_varies(char, label): return None, None   # not the measured reference either: the id's row is the tap's
    from shotokan import framedata as FD
    su = startup(fd, label)
    if label and label.startswith('Throw'): return su, None
    own = measured_frames(char, aid, **_on(patch)) if su is None or FD.by_started(char, label, 'startup') else (None, None)
    if own[0] is not None and early and early(own[0]): return None, None
    return own if su is None or own[0] is not None else (su, active_frames(fd, label))


def connected_early(fr, side, o, k, su):
    """True when the press started at frame index k connected (a new block or hit on o) before its first active frame with
    startup su (k + su - 1), while the attacker was still in the same move id: that startup isn't this press's (T-192).
    A move's own contact stops the attacker too (hitstop, 4,255 of 4,265 normals); with the defender alone stopped, an
    earlier projectile landed (Sun Shot under Ingrid's Vanishing Sun), which says nothing about this press."""
    aid = fr[k][side].get('action_id')
    for j in range(k + 1, min(len(fr), k + su - 1)):
        if fr[j]['round'] != fr[k]['round'] or fr[j][side].get('action_id') != aid: return False
        if any((fr[j][o].get(s) or 0) > (fr[j - 1][o].get(s) or 0) for s in ('blockstun', 'hitstun')) and fr[j][side].get('hitstop') != 0: return True
    return False


PUNISHABLE = -5   # block advantage from which a blocked move counts as a punish window (shared_core_analyze.block_punish_windows)


def contradicts(ref, seen, turn=True):
    """Whether the block advantage the capture shows (seen) contradicts a move id's usual one (ref), T-192. One rule for
    strings, after-block and block-punish windows: they fall on different sides of a line the analyzer decides on, i.e. the
    id says safe and the capture shows -5 or worse, or (turn: who has the turn; not asked of a punish window) one says plus
    and the other doesn't. The capture is what happened: the id's value is then left out, as if there were none."""
    if ref is None or seen is None: return False
    return ref > PUNISHABLE >= seen or (turn and (ref > 0) != (seen > 0))


def ref_block(block_adv, char, label, aid, patch=None, seen=None, turn=True):
    """The reference block advantage of a blocked move: block_adv(char, label) (measured > Capcom > wiki, T-188), else, like
    press_frames, the measured value of its own move id on the replay's patch, unless the advantage this capture shows (seen)
    contradicts it (contradicts); None for a held move whose advantage depends on the hold."""
    from shotokan import framedata as FD
    v = block_adv(char, label)
    if hold_varies(char, label): return v
    own = measured_block(char, aid, **_on(patch)) if v is None or FD.by_started(char, label, 'block_adv') else None
    return v if own is None else None if contradicts(own, seen, turn) else own


def wake_timing(p, w, su, act=None, throw=False):
    """(wake_active, meaty) for an oki first press that starts on frame p, against the defender's first free frame w
    (T-167). wake_active = first active frame - w, first active = p + su - 1 (p is the press's first frame, as `gap`);
    None without a startup. meaty = 1 when active on or before w and still active on w (act: active frames, measured > Capcom > wiki; without
    them, active on or before w), else 0; None for a throw (meaty is a strike's timing) or without a startup."""
    if su is None or p is None or w is None: return None, None
    wa = int(p + su - 1 - w)
    if throw: return wa, None
    return wa, int(wa <= 0 and (act is None or wa + act - 1 >= 0))


def _part_of(names, side, mname, same_move, prev_id, aid, st):
    """True when action aid continues the move prev_id rather than starting a new one: its landing / recovery part, or a
    special's next state under the same name (Cammy's dive kick switches to a second SPA_CANNONSTRIKE_H_START id near the
    ground, Cannon Spike runs through 2-3 SPA_CANNONSPIKE_H ids; before 2026-12-13 each switch counted as a new press)."""
    a, b = mname(names, side, prev_id), mname(names, side, aid)
    return same_move(a, b) or (a == b and st in ('SPECIAL', 'SUPER'))


UNNAMED = re.compile(r'_?\d*$')                      # shared_core_analyze.mname's stand-in for an id the move list doesn't name
LANDING = re.compile(r'BAS_\w*LAND')                 # a landing the game still runs in the attack's state (Ingrid's air Solar Burst)
# a normal's own second id that starts over at 0 under the same name: Zangief's j.2HP, Ed's 5[HP] (T-264)
RESTARTS = {('ATK_82HP', 692, 693), ('ATK_5HP_MAX', 608, 613)}
LATER = {'HIT', 'LAND', 'REV', 'F', 'END'}            # name endings of a move's own next part (Sagat's ATK_6HK -> ATK_6HK_HIT)


def goes_on(names, side, mname, a, b):
    """True when the attack in frame side a goes on with the press the frame before (b) was in, under another action id (T-263,
    2026-12-26). The game gives many normals a second id part-way: after the active frames when nothing was touched (Sagat's 2MP
    627 -> 629: 2 to 5 frames more recovery than on hit or block), and for some on block or hit too (627 -> 628). It carries
    action_frame on (9 -> 10); a pressed button always plays its action from frame 0, a repeat of the same one included
    (light chains 600 -> 601, a rapid light out of a whiffed one, a target combo). Counted on 4,803 captures: no second id of
    a normal that starts later than frame 1 was ever the first frame of an attack. Before, one whiffed 2MP was a 'whiff'
    and a second 2MP. What starts over at 0 and still belongs to the press: the tap after a hold-or-tap start (Ed's 5HP,
    tap_start), a normal's part that adds only its own ending to the name (LATER) and the pairs in RESTARTS. Specials whose
    parts start over under another name are still a press each: a repeat of the same special looks alike (T-264)."""
    if a.get('use_start'): return False   # the label pass saw a new use (T-214)
    af = a.get('action_frame') or 0
    x, y = mname(names, side, b.get('action_id')) or '', mname(names, side, a.get('action_id')) or ''
    if b.get('tap_start') and not a.get('tap_start') and x == y: return True
    if af > 1 or af == (b.get('action_frame') or 0) + 1:
        if UNNAMED.match(x) or UNNAMED.match(y) or LANDING.match(y): return True
        tx, ty = x.split('_'), y.split('_')
        return tx[:2] == ty[:2] and ('OD' in tx) == ('OD' in ty)   # the same move; not the OD version a second button turned it into
    if x == y and (x, b.get('action_id'), a.get('action_id')) in RESTARTS: return True
    if a.get('act_st_name') != 'ATCK' or not y.startswith(x + '_') or UNNAMED.match(x): return False   # normals only
    more = set(y[len(x) + 1:].split('_'))
    return bool(more & LATER) and more <= LATER | {'MAX'}


def _presses(fr, side, k0, k1, names, mname, same_move):
    """Frames in [k0, k1) where `side` starts a press (new attack state, or a new move while attacking). A press that goes on
    under another action id is one press (goes_on, T-263)."""
    out = []
    for k in range(max(1, k0), min(len(fr), k1)):
        a, b = fr[k][side], fr[k - 1][side]
        st, pst = a.get('act_st_name'), b.get('act_st_name')
        if fr[k]['round'] != fr[k - 1]['round']: continue
        if st not in ACT:
            if _sjc_start(names, side, mname, a, b): out.append(k)   # a super jump cancel is a step of the string (2026-12-16)
            continue
        if pst not in ACT: out.append(k); continue
        ai, bi = a.get('action_id'), b.get('action_id')
        if ai != bi and (a.get('use_start') or not (_part_of(names, side, mname, same_move, bi, ai, st) or goes_on(names, side, mname, a, b))): out.append(k)   # use_start: the label pass saw a new use (T-214)
        elif ai == bi and (a.get('action_frame') or 0) < (b.get('action_frame') or 0): out.append(k)   # the same button again
    return out


def _hits_by_frame(rows):
    by = {}
    for r in rows: by.setdefault(r['frame'], []).append(r)
    return by


def _held(fr, side, o, j, hits, side_name):
    """The defender is held (HOLD) from frame j: a throw or command grab connected, but the defender is held during a throw
    tech too (2026-12-15, shog: about a quarter of the old 'throw' results were teched). ('hit', row) when the attacker's hit
    lands while the defender is held or within HOLD_SLACK frames after (a throw's damage registers late, about 68 frames
    into an 87-frame hold for a normal throw); ('teched', None) otherwise (the hold breaks after a few frames, then UKEMI)."""
    e = j
    while e < len(fr) and fr[e]['round'] == fr[j]['round'] and fr[e][o].get('act_st_name') == 'HOLD': e += 1
    for x in range(j, min(len(fr), e + HOLD_SLACK)):
        if fr[x]['round'] != fr[j]['round']: break
        for r in hits.get(fr[x]['i'], []):
            if r['attacker'] == side_name[side]: return ('hit', r)
    return ('teched', None)


def _outcome(fr, side, o, k, k_end, hits, side_name, skip=()):
    """What happened to a press started at k, up to k_end: ('hit', row) / ('got hit', row) / ('teched', None) / ('blocked', s0) /
    ('whiff', None). A landed throw comes back as ('hit', row) with hit_kind 'throw' (the walk calls it result 'throw').
    skip: frame indexes where the attacker's spray can landed (can_index): its hit or block there isn't the press's (T-136)."""
    for j in range(k, min(len(fr), k_end)):
        if fr[j]['round'] != fr[k]['round']: break
        if j in skip: continue
        for r in hits.get(fr[j]['i'], []):
            if r['attacker'] == side_name[side]: return ('hit', r)
            if r['attacker'] == side_name[o]: return ('got hit', r)
        if fr[j][o].get('act_st_name') == 'HOLD': return _held(fr, side, o, j, hits, side_name)
        b, pb = fr[j][o].get('blockstun') or 0, (fr[j - 1][o].get('blockstun') or 0) if j > 0 else 0
        if b > pb and fr[j][o].get('act_st_name') != 'DAMAGE': return ('blocked', j)   # a new block (blockstun started or refreshed)
        if fr[j][o].get('act_st_name') == 'PARRY' and (fr[j][o].get('blockstun') or 0) == 0 and j > k + 2: pass
    return ('whiff', None)


def _block_end(fr, o, s0):
    """First frame the defender is out of blockstun (not into DAMAGE) after blockstun started at s0, or None."""
    for j in range(s0 + 1, min(len(fr), s0 + 120)):
        if (fr[j][o].get('blockstun') or 0) == 0:
            return None if fr[j][o].get('act_st_name') == 'DAMAGE' else j
    return None


def _att_free(fr, side, s0, start_k, names, mname, same_move):
    """(frame, how) for the attacker after blockstun began at s0: how = 'free' (a free state, the move simply recovered),
    'press' (a new move: a chain, cancel or the next button) or 'rush' (a Drive Rush cancel); (None, None) if neither in 120 frames."""
    cur = fr[start_k][side].get('action_id')
    for j in range(s0, min(len(fr), s0 + 120)):
        y = fr[j][side]; st = y.get('act_st_name'); aid = y.get('action_id')
        n = mname(names, side, aid)
        if aid != cur and ('RUSH' in n or 'CTA_DASH' in n): return j, 'rush'
        if aid != cur and n.startswith(SUPER_JUMP) and st == 'SJUMP': return j, 'press'   # a super jump cancel continues the string (2026-12-16)
        if st in FREE: return j, 'free'
        again = j > s0 and y.get('use_start')   # the label pass saw a new use, whatever its id and name (T-214)
        if aid != cur or again:
            if st in ACT and not again and (_part_of(names, side, mname, same_move, cur, aid, st) or (j > 0 and goes_on(names, side, mname, y, fr[j - 1][side]))): cur = aid; continue
            return j, 'press'
    return None, None


def _over(fr, *ks):
    """True when the round was decided before the last of these frame indexes: the player who got free then did so because the
    round ended, so the difference is no block advantage (T-195, gamestate.fight_over)."""
    from shotokan.gamestate import fight_over
    return fight_over(fr[max(ks)])


def _sign(meas, wiki, continued):
    if continued: return 'plus'
    v = meas if meas is not None else wiki
    return None if v is None else ('plus' if v > 0 else 'minus' if v < 0 else 'even')


def _follow(fr, side, o, k_free, k_next, names, mname, label_of):
    """What the attacker did after the defender got free at k_free, when the next press (if any) starts at k_next."""
    if k_next is not None:
        lab = label_of(k_next)
        if lab.startswith('Throw'): return 'throw'
        return None   # decided by the gap
    x0 = fr[k_free][side].get('posX') or 0; ox = fr[k_free][o].get('posX') or 0
    for j in range(k_free, min(len(fr), k_free + NEXT)):
        y = fr[j][side]; st = y.get('act_st_name')
        if st in JUMP: return 'jump'
        n = mname(names, side, y.get('action_id'))
        if 'RUSH' in n or 'CTA_DASH' in n: return 'drive rush'
    x1 = fr[min(len(fr) - 1, k_free + NEXT - 1)][side].get('posX') or 0
    toward = (ox - x0) > 0
    moved = (x1 - x0) if toward else (x0 - x1)
    if moved < -0.15: return 'shimmy'
    if moved > 0.15: return 'walk forward'
    return 'block / nothing'


def _timing(fr, side, o, k, fd, label, char, patch):
    """press_frames for the press at frame index k, its own contact checked (connected_early)."""
    return press_frames(fd, label, char, fr[k][side].get('action_id'), patch, lambda su: connected_early(fr, side, o, k, su))


def _walk(fr, side, o, ps, w, sid, first_kind, rid, side_name, side_char, fd, label_of, hits, block_adv, names, mname, same_move,
          cans=None, k_from=None):
    """One attacker string from the presses ps (wake-up oki or pressure): one row per press, ends on a blocked press that
    isn't plus, the third light, or a press that isn't blocked. A Drive Rush / dash into the next press is an approach.
    Oki (first_kind FIRST_PRESS): the first press row carries wake_active / meaty against w (wake_timing, T-167).
    cans: can_index() of the attacker (Kimberly's spray cans, T-136, see the module notes); cans landing from k_from on
    are part of the string. Returns (rows, presses used)."""
    out, used = [], []
    idx = 0; lights = 0; prev_free = None; prev_start = None; after_approach = False
    can_by, skip = cans or ({}, set())
    can_row = {}    # throw frame -> its row, for cans thrown in this string
    pending = sorted((kc, e['k']) for e in can_by.values() for kc in e['kcs'] if kc >= (k_from if k_from is not None else (ps[0] if ps else 0)))

    patch = replay_patch(rid)
    timing = lambda k, lab: _timing(fr, side, o, k, fd, lab, side_char[side], patch)   # (startup, active), T-192
    adv_of = lambda k, lab, seen=None: ref_block(block_adv, side_char[side], lab, fr[k][side].get('action_id'), patch, seen)

    def can_rec(k, kc, kind):
        e = can_by[k]; res = CAN_RESULT[e['outcome']]
        r_ = next((x for x in hits.get(fr[kc]['i'], []) if x['attacker'] == side_name[side]), None) if kc is not None and res == 'hit' else None
        return dict(game_id=rid, round=fr[k]['round'] + 1, round_timer=fr[w]['round_timer'], attacker=side_name[side], defender=side_name[o],
                    string_no=sid, idx=0, move=label_of(k), startup=timing(k, label_of(k))[0], wiki_adv=None, measured_adv=None, kind=kind,
                    gap=None, result=res, hit_kind=r_['hit_kind'] if r_ else None, damage=(r_['damage'] or 0) if r_ else 0,
                    ends_turn=0, end_reason=None, follow='next press')

    def landed(until):
        """Cans landing before frame index `until`: a row for a can thrown before the string, the next press judged against a
        blocked can; True when one hit (the string is over)."""
        nonlocal idx, prev_free
        while pending and pending[0][0] < until:
            kc, k = pending.pop(0)
            if fr[kc]['round'] != fr[ps[0]]['round']: continue
            if k not in can_row:   # thrown before the string: its own row where it lands
                idx += 1; r_ = can_rec(k, kc, 'can'); r_['idx'] = idx; out.append(r_); can_row[k] = r_
            r_ = can_row[k]
            if r_['result'] == 'blocked':
                kf_ = _block_end(fr, o, kc)
                if kf_ is not None: prev_free = kf_
            elif r_['result'] == 'hit':
                last = out[-1]
                last.update(ends_turn=1, follow='end', end_reason='hit' if last is r_ else 'can hit')
                return True
        return False

    for n_, p in enumerate(ps):
        if prev_start is not None and p <= prev_start: continue
        if landed(p): return out, used
        lab = label_of(p); idx += 1
        if lab.startswith(SUPER_JUMP): lab = 'SJC'   # only cancels are presses (_presses)
        su, act = timing(p, lab); wiki = adv_of(p, lab)
        # judge against the press before
        gap, kind = None, None
        rush_bonus = 0
        if after_approach:   # a button after Drive Rush gets +4 on block and hit
            rush_bonus = 4 if after_approach == 'rush' else 0; after_approach = False
            if wiki is not None: wiki += rush_bonus
            if prev_free is None: kind = first_kind   # the approach opened the string: this button is the first press / opener
        if kind is None and idx > 1:   # judged against the last blocked press (also through a Drive Rush cancel)
            if prev_free is None: kind = 'blockstring'
            elif p < prev_free: kind = 'blockstring'
            elif su is not None:
                gap = (p + su - 1) - (prev_free + 3); kind = 'frame trap' if gap <= 0 else 'gapped'
            else: kind = 'unknown startup'
            if lab.startswith('Throw'): kind = 'throw'
        nxt = ps[n_ + 1] if n_ + 1 < len(ps) else None
        res = _outcome(fr, side, o, p, (nxt if nxt else p + 90), hits, side_name, skip)
        rec = dict(game_id=rid, round=fr[p]['round'] + 1, round_timer=fr[w]['round_timer'], attacker=side_name[side],
                   defender=side_name[o], string_no=sid, idx=idx, move=lab, startup=su, wiki_adv=wiki, measured_adv=None,
                   kind=kind or first_kind, gap=gap, result=res[0], hit_kind=None, damage=0, ends_turn=1, end_reason=None, follow=None)
        if first_kind == FIRST_PRESS:   # T-167: timing against the wake-up, on the first press only
            rec['wake_active'], rec['meaty'] = (wake_timing(p, w, su, act, lab.startswith('Throw')) if rec['kind'] == FIRST_PRESS else (None, None))
        ck = next((k for k in (p, p + 1, p - 1) if k in can_by), None)   # a spray can thrown in the string (T-136)
        if ck is not None and res[0] != 'got hit':
            c_ = can_rec(ck, (can_by[ck]['kcs'] or [None])[0], kind or first_kind); c_.update(idx=idx, gap=gap)
            if 'wake_active' in rec: c_.update(wake_active=rec['wake_active'], meaty=rec['meaty'])
            can_row[ck] = c_; out.append(c_); used.append(p); prev_start = p
            if nxt is not None and nxt - p < CAN_NEXT: continue
            if landed(p + CAN_NEXT): return out, used   # it hit with nothing pressed after it
            c_.update(ends_turn=1, follow=None, end_reason=c_['result']); return out, used
        if res[0] == 'whiff' and APPROACH.match(MV.ref_label(lab)) and nxt is not None and nxt - p < 60:
            rec.update(kind='approach', result='approach', ends_turn=0, follow='next press'); out.append(rec); used.append(p)
            if 'wake_active' in rec: rec.update(wake_active=None, meaty=None)
            after_approach = 'rush' if lab.startswith('Drive Rush') else 'sjc' if lab == 'SJC' else 'dash'; prev_start = p; continue
        # oki: a button that whiffs because it came out while the defender was still down, with another press right after,
        # is a frame kill (whiffed to time the meaty, shog 2026-12-13); the string goes on (2026-12-13: 14,116 oki strings had stopped there)
        if res[0] == 'whiff' and first_kind == FIRST_PRESS and p < w and nxt is not None and nxt - p < 60:
            rec.update(kind='frame kill', ends_turn=0, follow='next press', wake_active=None, meaty=None); out.append(rec); used.append(p)
            after_approach = 'frame kill'; prev_start = p; continue   # the next press is the real first press
        if res[0] in ('hit', 'got hit'):
            rec['hit_kind'] = res[1]['hit_kind']; rec['damage'] = res[1]['damage'] * (1 if res[0] == 'hit' else -1)
            if res[0] == 'hit' and rec['hit_kind'] == 'throw': rec['result'] = 'throw'   # one label for a landed throw (2026-12-13)
            rec['end_reason'] = rec['result']; rec['follow'] = 'end'; out.append(rec); used.append(p); return out, used
        if res[0] != 'blocked':
            rec['end_reason'] = res[0]; rec['follow'] = 'end' if res[0] == 'teched' else None   # a teched throw resets to neutral
            if res[0] == 'whiff':
                rec['follow'] = _follow(fr, side, o, min(len(fr) - 1, p + 20), nxt if nxt and nxt - p < 60 else None, names, mname, label_of) or ('next press' if nxt else None)
            out.append(rec); used.append(p); return out, used
        s0 = res[1]; kf = _block_end(fr, o, s0)
        af, how = _att_free(fr, side, s0, p, names, mname, same_move)
        if kf is not None and af is not None and (how == 'free' or af >= kf) and not _over(fr, kf, af): rec['measured_adv'] = kf - af
        if wiki is not None and rec['measured_adv'] is not None and adv_of(p, lab, rec['measured_adv'] - rush_bonus) is None:
            wiki = rec['wiki_adv'] = None   # the move id's value, and the capture contradicts it (contradicts)
        # an oki first press can hit on a later active frame (a meaty), so it can be more plus than the wiki's value: there the
        # measured advantage wins (2026-12-13)
        if rec['kind'] == FIRST_PRESS and rec['measured_adv'] is not None: plus = rec['measured_adv'] > 0
        else: plus = (wiki > 0) if wiki is not None else (rec['measured_adv'] is not None and rec['measured_adv'] > 0)
        if LIGHT.match(lab): lights += 1
        in_reach = nxt is not None and kf is not None and nxt < kf + NEXT
        # a spray can blocked (or hitting) after this press and before the next one, with the next press in reach of the can's
        # block, keeps the turn: the next press is judged against the can (T-136)
        cb = next((kc for kc, k_ in pending if kf is not None and nxt is not None and kf <= kc < nxt
                   and CAN_RESULT[can_by[k_]['outcome']] in ('blocked', 'hit') and nxt < (_block_end(fr, o, kc) or kc) + NEXT), None)
        in_reach = in_reach or cb is not None
        # a chain, cancel or Drive Rush cancel (next press before the defender is out of blockstun) keeps the turn whatever
        # this button's block advantage (2026-12-13: 21,215 pressure and 7,154 oki strings had been cut there as 'not plus')
        rec['follow'] = (_follow(fr, side, o, kf, nxt if in_reach else None, names, mname, label_of) if kf is not None else None)
        if rec['follow'] is None and in_reach:
            nl = label_of(nxt); ns = timing(nxt, nl)[0]
            if nxt < kf: rec['follow'] = 'blockstring'
            elif nl.startswith('Throw'): rec['follow'] = 'throw'
            elif ns is not None: g = (nxt + ns - 1) - (kf + 3); rec['follow'] = 'frame trap' if g <= 0 else 'gapped'
            else: rec['follow'] = 'next press'
        if cb is not None and nxt >= kf + NEXT: rec['follow'] = 'can'   # the can landing is what came next (T-136)
        # a follow-up that frame traps (beats a 4f button) keeps the turn even after an even or minus button, e.g. an H dive kick
        # that was 0 on block at that height (2026-12-13: about 520 strings had been cut there)
        keeps = plus or (LIGHT.match(lab) and lights < 3) or (in_reach and nxt < kf) or (in_reach and rec['follow'] == 'frame trap') or cb is not None
        if not keeps or not in_reach or kf is None:
            rec['end_reason'] = 'not plus' if not plus and not (LIGHT.match(lab) and lights < 3) else ('3 lights' if LIGHT.match(lab) and lights >= 3 else 'no follow-up')
            if rec['follow'] == 'shimmy' and kf is not None:   # the string ended walking back: did the shimmy catch a press? (shog, 2026-12-14)
                for j in range(kf, min(len(fr), kf + NEXT + SHIMMY_WAIT)):
                    if fr[j]['round'] != fr[kf]['round']: break
                    r_ = next(iter(hits.get(fr[j]['i'], [])), None)
                    if r_ is None: continue
                    if r_['attacker'] == side_name[side]:
                        rec.update(end_reason='shimmy hit', hit_kind=r_['hit_kind'], damage=r_['damage'] or 0)
                    break
            out.append(rec); used.append(p); return out, used
        rec['ends_turn'] = 0; out.append(rec); used.append(p)
        prev_free, prev_start = kf, p
    return out, used


def in_oki_window(rows, window=None):
    """False when the string's first press (kind FIRST_PRESS) became active more than `window` (OKI_WINDOW) frames after the
    defender's first free frame: not oki (T-167). True with no first press or an untimed one (unknown startup)."""
    window = OKI_WINDOW if window is None else window
    first = next((r for r in rows if r.get('kind') == FIRST_PRESS), None)
    return first is None or first.get('wake_active') is None or first['wake_active'] <= window


def oki_strings(fr, names, side_name, side_char, other, mname, pretty, rid, rows, fd_of, same_move, block_adv, taken=None, wakes=None, cans=None):
    """taken: {side: set of press frames} filled with the presses used, so pressure_strings skips them.
    wakes: a list filled with every wake-up in order, pressed on or not (game_id, round, round_timer, attacker, defender,
    string_no or None; 2026-12-14, for the after-a-reversal counts)."""
    hits = _hits_by_frame(rows)
    out = []; sid = 0; taken = {} if taken is None else taken
    for o in ('p1', 'p2'):
        side = other[o]; fd = fd_of(side_char[side])
        label_of = lambda k, s=side: pretty(mname(names, s, fr[k][s].get('action_id')), side_char[s])
        k = 1
        while k < len(fr):
            was, now = fr[k - 1][o].get('act_st_name'), fr[k][o].get('act_st_name')
            if not (was == 'GETUP' and now != 'GETUP'): k += 1; continue
            w = k; k += 1
            ps = [p for p in _presses(fr, side, w - BEFORE, w + 400, names, mname, same_move) if p >= w - BEFORE]
            wk = dict(game_id=rid, round=fr[w]['round'] + 1, round_timer=fr[w]['round_timer'], attacker=side_name[side], defender=side_name[o], string_no=None, frame=w)
            if wakes is not None: wakes.append(wk)
            if not ps or ps[0] > w + AFTER: continue
            # the attacker mustn't be in a combo / their own wake-up: the first press must start after the knockdown began
            rows_, used_ = _walk(fr, side, o, ps, w, sid + 1, FIRST_PRESS, rid, side_name, side_char, fd, label_of, hits, block_adv, names, mname, same_move,
                                 can_index(cans, side), w - BEFORE)
            if not in_oki_window(rows_): continue   # T-167: the first press came too late to be oki
            sid += 1; wk['string_no'] = sid
            out += rows_; taken.setdefault(side, set()).update(used_)
    return out


NOT_FREE = {'DAMAGE', 'GETUP', 'DOWN', 'HOLD', 'NOKI'}   # defender states that aren't neutral (hit, knocked down, thrown)
MEDIUM_REACH_DEFAULT = 2.8   # capture units (1.4 squares) when a character has no measured medium reach


def medium_reach(fd):
    """The attacker's longest medium (5MP, 2MP, 5MK, 2MK) reach in capture units, centre to centre, from frame_data reach
    (whiff_reach.py: p90 of contact distances). Pressure needs a medium follow-up to reach after the opener (shog, 2026-12-13)."""
    import shared_core_whiffs as W
    r = [W.reach_of(fd or {}, b) for b in ('5MP', '2MP', '5MK', '2MK')]
    r = [x for x in r if x]
    return max(r) if r else MEDIUM_REACH_DEFAULT


def pressure_strings(fr, names, side_name, side_char, other, mname, pretty, rid, rows, fd_of, same_move, block_adv, taken=None, cans=None):
    """Pressure: the same press-by-press strings as oki (2026-12-13), but starting from a button the defender blocks while
    free (not in blockstun, not on wake-up or in hitstun), or from the Drive Rush / dash right before it, and only when the
    attacker's longest medium would reach when the defender leaves blockstun (otherwise it's a blocked neutral poke).
    Presses already in an oki string (taken) are skipped."""
    hits = _hits_by_frame(rows)
    out = []; sid = 0; taken = {} if taken is None else taken
    for o in ('p1', 'p2'):
        side = other[o]; fd = fd_of(side_char[side]); reach = medium_reach(fd); ci = can_index(cans, side)
        label_of = lambda k, s=side: pretty(mname(names, s, fr[k][s].get('action_id')), side_char[s])
        allp = _presses(fr, side, 1, len(fr), names, mname, same_move)
        used = set(taken.get(side, ()))
        for i, p in enumerate(allp):
            if p in used: continue
            d = fr[p][o]
            if (d.get('blockstun') or 0) > 0 or d.get('act_st_name') in NOT_FREE: continue
            nxt = allp[i + 1] if i + 1 < len(allp) else None
            res = _outcome(fr, side, o, p, (nxt if nxt else p + 90), hits, side_name, ci[1])
            if res[0] != 'blocked': continue
            # a blocked poke is pressure only if a medium follow-up would reach when the defender gets out of blockstun;
            # otherwise it stays a neutral poke (shog, 2026-12-13)
            kf = _block_end(fr, o, res[1]); kk = kf if kf is not None else min(len(fr) - 1, p + 30)
            dx = abs((fr[kk][side].get('posX') or 0) - (fr[kk][o].get('posX') or 0))
            if dx > reach: continue
            start = p
            if i > 0 and allp[i - 1] not in used and p - allp[i - 1] < 60 and APPROACH.match(MV.ref_label(label_of(allp[i - 1])) or '')                     and fr[allp[i - 1]]['round'] == fr[p]['round']:
                start = allp[i - 1]
            ps = [q for q in allp if start <= q < start + 400 and q not in used and fr[q]['round'] == fr[start]['round']]
            sid += 1
            rows_, used_ = _walk(fr, side, o, ps, start, sid, 'opener', rid, side_name, side_char, fd, label_of, hits, block_adv, names, mname, same_move,
                                 ci, start)
            out += rows_; used.update(used_)
        taken[side] = used   # so pokes() skips presses already in an oki or pressure string
    return out


UNSAFE_POKE = -10   # block advantage (measured > Capcom > wiki, T-188) at which an uncancellable medium / heavy is too unsafe to be a poke, even spaced
CANCEL_MIN, CANCEL_SHARE = 10, 0.05   # cancel_measure.py counts: a button is cancellable with 10+ cancels making 5%+ of its follow-ups


def cancellable(fd, b):
    """True when the button was cancelled (Drive Rush cancel, special, super) often enough in combo routes (frame_data 'cancel')."""
    f, k = ((fd or {}).get('cancel') or {}).get(b, (0, 0))
    return k >= CANCEL_MIN and f and k / f >= CANCEL_SHARE


def poke_class(fd, lab):
    """light (any light normal), cancellable (a medium or heavy that cancels) or poke (a medium or heavy that doesn't): shog, 2026-12-13.
    other: a sweep (2HK), or an uncancellable medium / heavy at UNSAFE_POKE or worse on block (measured > Capcom > wiki,
    T-188; the wiki's alone before), or set by hand.
    frame_data 'poke_class' overrides per button (e.g. Cammy 2HP other: safe enough, but it's an oki / pressure button, not a poke)."""
    from shotokan import framedata as FD
    b = MV.button(lab)   # the plain button, also for a held or a named normal (T-219)
    hand = ((fd or {}).get('poke_class') or {}).get(b)   # frame_data 'poke_class', set by hand per character: wins over the rule
    if hand: return hand
    if b[1] == 'L': return 'light'
    if cancellable(fd, b): return 'cancellable'
    # a poke has to be safe on block, at least when spaced (shog, 2026-12-13): sweeps and anything at UNSAFE_POKE or worse aren't pokes
    ba = FD.fd_value(fd, b, 'block_adv')
    if b == '2HK' or (isinstance(ba, (int, float)) and ba <= UNSAFE_POKE): return 'other'
    return 'poke'


POKE_REWARD = 120   # frames after a poke whose damage counts as its reward (2 s: the combo or the opponent's answer)


def pokes(fr, names, side_name, side_char, other, mname, pretty, rid, rows, fd_of, same_move, taken=None, cans=None):
    """Pokes (shog, 2026-12-13): ground normals pressed in neutral, while the defender is free and the press isn't part of an
    oki or pressure string (a blocked button in medium reach is a pressure opener, not a poke). One row per poke: result,
    distance (capture units), the net damage in the next 2 s (reward: dealt minus taken), and what the attacker did next."""
    hits = _hits_by_frame(rows); patch = replay_patch(rid)
    out = []; taken = {} if taken is None else taken
    for o in ('p1', 'p2'):
        side = other[o]; fd = fd_of(side_char[side])
        label_of = lambda k, s=side: pretty(mname(names, s, fr[k][s].get('action_id')), side_char[s])
        allp = _presses(fr, side, 1, len(fr), names, mname, same_move)
        used = taken.get(side, set())
        for i, p in enumerate(allp):
            if p in used or fr[p][side].get('act_st_name') != 'ATCK': continue
            d = fr[p][o]
            if (d.get('blockstun') or 0) > 0 or d.get('act_st_name') in NOT_FREE: continue
            lab = label_of(p)
            if not re.match(r'^[1-9]', MV.button(lab) or ''): continue   # ground normals only (no jump attacks, throws, target combos)
            nxt = allp[i + 1] if i + 1 < len(allp) else None
            res = _outcome(fr, side, o, p, (nxt if nxt else p + 90), hits, side_name, can_index(cans, side)[1])   # a can's hit isn't the poke's (T-136)
            kind = res[0]; hk = res[1].get('hit_kind') if kind in ('hit', 'got hit') else None
            if kind == 'hit' and hk in ('counter hit', 'punish counter'): kind = hk
            if kind == 'got hit' and hk in ('counter hit', 'punish counter'): kind = 'got ' + hk
            reward = 0
            for j in range(p, min(len(fr), p + POKE_REWARD)):
                if fr[j]['round'] != fr[p]['round']: break
                for r in hits.get(fr[j]['i'], []):
                    reward += (r['damage'] or 0) * (1 if r['attacker'] == side_name[side] else -1)
            # what the attacker did once free again (only when the poke didn't start a combo or get hit)
            follow, nmove = None, None
            if res[0] in ('blocked', 'whiff', 'parried'):
                kf = next((j for j in range(p + 1, min(len(fr), p + 90)) if fr[j][side].get('act_st_name') in FREE), None)
                if kf is not None:
                    if nxt is not None and nxt < kf + NEXT:
                        nmove = label_of(nxt)
                        if nmove.startswith(SUPER_JUMP): nmove = 'SJC'   # C. Viper's super jump cancel (2026-12-16)
                        follow = ('throw' if nmove.startswith('Throw') else 'special' if fr[nxt][side].get('act_st_name') == 'SPECIAL' or nmove == 'SJC'
                                  else 'button')
                    else:
                        follow = _follow(fr, side, o, kf, None, names, mname, label_of)
                        follow = {'shimmy': 'walk back'}.get(follow, follow)
            dx = abs((fr[p][side].get('posX') or 0) - (fr[p][o].get('posX') or 0))
            out.append(dict(game_id=rid, round=fr[p]['round'] + 1, round_timer=fr[p]['round_timer'], attacker=side_name[side], defender=side_name[o],
                            move=lab, startup=_timing(fr, side, o, p, fd, lab, side_char[side], patch)[0], distance=round(dx, 2), result=kind, reward=reward, follow=follow, next_move=nmove,
                            cls=poke_class(fd, lab)))
    return out


def _exits(fr, names, side_char, other, mname, pretty):
    """Every exit from blockstun after_block times: (defender, attacker, k = first frame out, s0 = the blocked move's frame,
    move label), in the order after_block writes its rows (defender p1 then p2, frame order)."""
    for o in ('p1', 'p2'):   # o = the defender
        side = other[o]; s0 = None
        for k in range(1, len(fr)):
            if fr[k]['round'] != fr[k - 1]['round']: s0 = None; continue
            b0, b1 = fr[k - 1][o].get('blockstun') or 0, fr[k][o].get('blockstun') or 0
            if b1 > b0: s0 = k   # blockstun started or refreshed by the next blocked hit: time the last blocked move
            if not (b0 > 0 and b1 == 0) or s0 is None or fr[k][o].get('act_st_name') == 'DAMAGE': continue
            move = pretty(mname(names, side, fr[s0][side].get('action_id')), side_char[side])
            if fr[s0][side].get('act_st_name') not in ACT: s0 = None; continue   # projectiles, etc.: no attacker move to time
            yield o, side, k, s0, move
            s0 = None


def _defender_action(fr, o, k, names, side_char, mname, pretty):
    """The defender's first action after leaving blockstun at k: (action, action_move, frames_until, recovery, throw_inv).
    2026-12-16 (shog): a backdash (state NOKI, BAS_DASH_B) is 'backdash' with its recovery (margin_frame) and the
    throw-invulnerable frames the capture shows; before, it fell through to 'held' (or to an action after it)."""
    from shotokan import wakeup as W
    for j in range(k, min(len(fr), k + 30)):
        y = fr[j][o]; st = y.get('act_st_name')
        if (y.get('blockstun') or 0) > 0 or st == 'DAMAGE' or st == 'HOLD': break
        n = mname(names, o, y.get('action_id'))
        if st in ACT:
            mv = pretty(n, side_char[o])
            return ('throw tech' if mv.startswith('Throw') else 'press'), mv, j - k, None, None
        if W.is_backdash(st, n):
            rec, ti = W.backdash_info(fr, o, j)
            return 'backdash', 'Backdash', j - k, rec, ti
        if st in JUMP: return 'jump', None, j - k, None, None
        if st == 'PARRY': return 'parry', None, j - k, None, None
        if 'RUSH' in n: return 'drive rush', None, j - k, None, None
    return 'held', None, None, None, None


GAP_SPAN = 45      # frames after the exit in which the attacker's next attack is looked for (as after_block's result)
GAP_SEEN = 12      # a strike that touched the defender within these frames is the gap as it was; else it's worked out from the press


def next_attack(fr, side, o, k, s0, names, side_char, mname, pretty, patch):
    """(next_contact, gap) for the defender o free at frame index k after blocking the attacker's move at s0 (T-250).
    next_contact: frames until the attacker touches them again (blockstun, DAMAGE or HOLD), within GAP_SPAN; None: no contact.
    gap: free frames before the next STRIKE. As seen when one connected within GAP_SEEN; else the first active frame of the
    attacker's next press (its startup, _timing), so a gap the defender acted through (a reversal the strike whiffed on) is
    measured too. At 1 or 2 a 4-frame button can't come out; an invincible reversal can. None: a throw, no press or no known
    startup. (Of 4,413 exits without an action, 95% give the same number both ways.)"""
    import shared_core_analyze as A
    rnd = fr[k]['round']; contact = strike = None
    for j in range(k, min(len(fr), k + GAP_SPAN + 1)):
        if fr[j]['round'] != rnd: break
        y = fr[j][o]; st = y.get('act_st_name')
        if (y.get('blockstun') or 0) > 0 or st in ('DAMAGE', 'HOLD'):
            contact, strike = j - k, st != 'HOLD'; break
    if contact is not None and contact <= GAP_SEEN: return contact, contact if strike else None
    af, _ = _att_free(fr, side, s0, s0, names, mname, A._same_move)
    char = side_char[side]
    for p in _presses(fr, side, max(s0 + 1, (af if af is not None else k) - 1), k + GAP_SPAN, names, mname, A._same_move):
        if fr[p]['round'] != rnd: break
        lab = pretty(mname(names, side, fr[p][side].get('action_id')), char)
        if APPROACH.match(lab): continue
        if lab.startswith('Throw'): return contact, None
        su = _timing(fr, side, o, p, A.frame_data(char), lab, char, patch)[0]
        gap = None if su is None else p - k + su - 1
        return contact, gap if gap is not None and gap >= 1 else None
    return contact, None


def after_block_exits(fr, names, side_char, other, mname, pretty):
    """For the wake-up backfill (shotokan/wakeup.py): [(defender side, round, round_timer, action, action_move, frames_until,
    recovery, throw_inv)] per exit, in after_block's row order, without the hits the result needs."""
    out = []
    for o, side, k, s0, move in _exits(fr, names, side_char, other, mname, pretty):
        act, mv, wait, rec, ti = _defender_action(fr, o, k, names, side_char, mname, pretty)
        out.append((o, fr[k]['round'] + 1, fr[k]['round_timer'], act, mv, wait, rec, ti))
    return out


def after_block(fr, names, side_name, side_char, other, mname, pretty, rid, rows, same_move, block_adv):
    hits = _hits_by_frame(rows); patch = replay_patch(rid)
    out = []
    for o, side, k, s0, move in _exits(fr, names, side_char, other, mname, pretty):
        af, how = _att_free(fr, side, s0, s0, names, mname, same_move)
        adv = (k - af) if af is not None and (how == 'free' or af >= k) and not _over(fr, k, af) else None   # a press on the first free frame times the recovery too
        cont = how in ('press', 'rush') and af < k
        wiki = ref_block(block_adv, side_char[side], move, fr[s0][side].get('action_id'), patch, adv)
        act, mv, wait, rec, ti = _defender_action(fr, o, k, names, side_char, mname, pretty)
        contact, gap = next_attack(fr, side, o, k, s0, names, side_char, mname, pretty, patch)
        res = 'nothing'
        for j in range(k, min(len(fr), k + 45)):
            if fr[j]['round'] != fr[k]['round']: break
            hit = None
            for r in hits.get(fr[j]['i'], []):
                if r['attacker'] == side_name[o]: res = 'hit first'; hit = r; break
                if r['attacker'] == side_name[side]:
                    hk = r['hit_kind']; res = 'thrown' if hk == 'throw' else ('got ' + hk if hk in ('counter hit', 'punish counter') else 'got hit'); hit = r; break
            if hit: break
            if fr[j][o].get('act_st_name') == 'HOLD':   # held: thrown only when the throw's hit lands, else teched (2026-12-15)
                h = _held(fr, side, o, j, hits, side_name)
                if h[0] == 'teched': res = 'teched'
                else:
                    hk = h[1]['hit_kind']; res = 'thrown' if hk == 'throw' else ('got ' + hk if hk in ('counter hit', 'punish counter') else 'got hit')
                break
            if j > k and (fr[j][o].get('blockstun') or 0) > 0 and (fr[j - 1][o].get('blockstun') or 0) == 0: res = 'blocked again'; break
        out.append(dict(game_id=rid, round=fr[k]['round'] + 1, round_timer=fr[k]['round_timer'], defender=side_name[o], attacker=side_name[side],
                        move=move, wiki_adv=wiki, measured_adv=adv, attacker_continued=int(cont), adv_sign=_sign(adv, wiki, cont), action=act, action_move=mv, frames_until=wait, result=res,
                        recovery=rec, throw_inv=ti, next_contact=contact, gap=gap))
    return out


def _string_counts(rows, name, pre):
    """Per-attacker string totals. 2026-12-14 (shog): which press landed (first press, a later strike, a throw, a hit after the
    string's shimmy), presses beaten by a reversal counted apart from other got-hits, and damage dealt and taken beside the net."""
    m = {}
    mine = [r for r in rows if r['attacker'] == name]
    m[pre + '_strings'] = len({(r['game_id'], r['string_no']) for r in mine})
    m[pre + '_string_presses'] = sum(r['kind'] not in ('approach', 'frame kill') for r in mine)
    fol = [r for r in mine if r['idx'] > 1 and r['kind'] not in ('approach', 'frame kill', FIRST_PRESS, 'opener')]   # judged against a blocked press
    m[pre + '_followups'] = len(fol)
    m[pre + '_frame_traps'] = sum(r['kind'] in ('frame trap', 'blockstring') for r in fol)
    m[pre + '_gapped'] = sum(r['kind'] == 'gapped' for r in fol)
    m[pre + '_followup_throws'] = sum(r['kind'] == 'throw' for r in fol)
    m[pre + '_frame_trap_hits'] = sum(r['kind'] in ('frame trap', 'blockstring') and r['result'] == 'hit' for r in fol)
    m[pre + '_string_damage'] = sum(r['damage'] or 0 for r in mine)
    m[pre + '_damage_dealt'] = sum(r['damage'] for r in mine if (r['damage'] or 0) > 0)
    m[pre + '_damage_taken'] = -sum(r['damage'] for r in mine if (r['damage'] or 0) < 0)
    first = {}
    for r in mine:
        if r['kind'] in ('approach', 'frame kill'): continue
        k = (r['game_id'], r['string_no'])
        if k not in first or r['idx'] < first[k]: first[k] = r['idx']
    m[pre + '_landed_first'] = m[pre + '_landed_followup'] = m[pre + '_landed_throw'] = m[pre + '_landed_shimmy'] = 0
    m[pre + '_reversal_beaten'] = m[pre + '_got_hit'] = 0
    for r in mine:
        if r['result'] == 'throw': m[pre + '_landed_throw'] += 1
        elif r['result'] == 'hit':
            m[pre + ('_landed_first' if r['idx'] == first.get((r['game_id'], r['string_no'])) else '_landed_followup')] += 1
        elif r['result'] == 'got hit':
            m[pre + ('_reversal_beaten' if r['hit_kind'] == 'reversal' else '_got_hit')] += 1
        elif r.get('end_reason') == 'shimmy hit': m[pre + '_landed_shimmy'] += 1
    m[pre + '_landed'] = sum(m[pre + s] for s in ('_landed_first', '_landed_followup', '_landed_throw', '_landed_shimmy'))
    return m


def _after_reversal(oki, wakes, name):
    """Respecting a reversal (concept scan, shog approved 2026-12-14): the oki right after the player's oki string was beaten by
    an invincible reversal, on the same opponent in the same game. held = no press in the oki window; baited = the first real
    press whiffed (a bait, safe-jump or frame kill) or the player walked back / blocked after it; beaten again = the reversal
    beat this string too; pressed again = anything else. Also every wake-up, for the held baseline."""
    m = {k: 0 for k in ('oki_wakeups', 'oki_held', 'oki_after_reversal', 'oki_after_reversal_held', 'oki_after_reversal_baited',
                        'oki_after_reversal_beaten_again', 'oki_after_reversal_pressed')}
    if wakes is None: return {}
    by = {}
    for r in oki:
        if r['attacker'] == name: by.setdefault((r['game_id'], r['string_no']), []).append(r)
    rev = lambda xs: any(x['result'] == 'got hit' and x['hit_kind'] == 'reversal' for x in xs)
    prev = {}
    for w in sorted((w for w in wakes if w['attacker'] == name), key=lambda w: (w['game_id'], w.get('frame', 0))):
        m['oki_wakeups'] += 1
        xs = sorted(by.get((w['game_id'], w['string_no']), []), key=lambda x: x['idx']) if w['string_no'] else []
        if not xs: m['oki_held'] += 1
        if prev.get(w['game_id']):
            m['oki_after_reversal'] += 1
            real = [x for x in xs if x['kind'] not in ('approach', 'frame kill')]
            if not xs: m['oki_after_reversal_held'] += 1
            elif rev(xs): m['oki_after_reversal_beaten_again'] += 1
            elif real and (real[0]['result'] == 'whiff' or (real[0]['result'] == 'blocked' and real[0]['follow'] in ('shimmy', 'block / nothing'))):
                m['oki_after_reversal_baited'] += 1
            else: m['oki_after_reversal_pressed'] += 1
        prev[w['game_id']] = bool(xs) and rev(xs)
    m['oki_after_reversal_respect'] = m['oki_after_reversal_held'] + m['oki_after_reversal_baited']
    return m


AB_KEYS = ('blocks_vs_plus', 'presses_into_plus', 'presses_into_plus_hit', 'blocks_vs_minus', 'presses_after_minus', 'presses_after_minus_won')


def ab_counters(mine_ab):
    """One defender's after-block counters from their after_block rows (dicts with adv_sign, action, result); split out
    2026-12-16 so the wake-up backfill recomputes them from the database after backdash rows change."""
    plus = [r for r in mine_ab if r['adv_sign'] == 'plus']
    minus = [r for r in mine_ab if r['adv_sign'] == 'minus']
    return dict(blocks_vs_plus=len(plus),
                presses_into_plus=sum(r['action'] == 'press' for r in plus),
                presses_into_plus_hit=sum(r['action'] == 'press' and (r['result'] or '').startswith('got') for r in plus),
                blocks_vs_minus=len(minus),
                presses_after_minus=sum(r['action'] == 'press' for r in minus),
                presses_after_minus_won=sum(r['action'] == 'press' and r['result'] == 'hit first' for r in minus))


def legacy_kinds(rows):
    """Analyzer output written before T-167 (an oki_strings.json in a review folder) calls the first press 'meaty': rename
    it in place, so a re-store without a new analysis stores and counts it as FIRST_PRESS. Returns rows."""
    for r in rows:
        if r.get('kind') == 'meaty': r['kind'] = FIRST_PRESS
    return rows


def meaty_counts(oki, name):
    """T-167: the player's oki first presses with a meaty verdict (strikes with a known startup) and the meaty ones."""
    f = [r for r in oki if r['attacker'] == name and r.get('kind') == FIRST_PRESS and r.get('meaty') is not None]
    return {'oki_first_timed': len(f), 'oki_meaty': sum(r['meaty'] for r in f)}


def metrics(oki, ab, name, pressure=(), pokes=(), wakes=None):
    """Per-player totals for set_stats / game_stats."""
    m = {}
    m.update(_after_reversal(oki, wakes, name))
    m.update(_string_counts(pressure, name, 'pressure'))
    for cls, c, pre in (('poke', 'pokes', 'poke'), ('light', 'neutral_lights', 'neutral_light'), ('cancellable', 'neutral_cancellables', 'neutral_cancellable')):
        pk = [r for r in pokes if r['attacker'] == name and r.get('cls', 'poke') == cls]
        m[c] = len(pk)
        m[pre + '_hits'] = sum(r['result'] in ('hit', 'counter hit', 'punish counter') for r in pk)
        m[pre + '_blocked'] = sum(r['result'] == 'blocked' for r in pk)
        m[pre + '_whiffs'] = sum(r['result'] == 'whiff' for r in pk)
        m[pre + '_got_hit'] = sum(r['result'].startswith('got') for r in pk)
        m[pre + '_reward'] = sum(r['reward'] or 0 for r in pk)
    m.update(_string_counts(oki, name, 'oki'))
    m.update(meaty_counts(oki, name))
    m.update(ab_counters([r for r in ab if r['defender'] == name]))
    return m


KEYS = ('oki_strings', 'oki_string_presses', 'oki_followups', 'oki_frame_traps', 'oki_gapped', 'oki_followup_throws', 'oki_frame_trap_hits',
        'oki_string_damage', 'blocks_vs_plus', 'presses_into_plus', 'presses_into_plus_hit', 'blocks_vs_minus', 'presses_after_minus', 'presses_after_minus_won',
        'pressure_strings', 'pressure_string_presses', 'pressure_followups', 'pressure_frame_traps', 'pressure_gapped', 'pressure_followup_throws',
        'pressure_frame_trap_hits', 'pressure_string_damage', 'pokes', 'poke_hits', 'poke_blocked', 'poke_whiffs', 'poke_got_hit', 'poke_reward')
KEYS += tuple(f'{p}_{s}' for p in ('oki', 'pressure') for s in ('damage_dealt', 'damage_taken', 'landed', 'landed_first', 'landed_followup',
                                                               'landed_throw', 'landed_shimmy', 'reversal_beaten', 'got_hit'))
KEYS += ('oki_first_timed', 'oki_meaty')   # T-167
KEYS += ('oki_wakeups', 'oki_held', 'oki_after_reversal', 'oki_after_reversal_held', 'oki_after_reversal_baited', 'oki_after_reversal_beaten_again',
         'oki_after_reversal_pressed', 'oki_after_reversal_respect')
KEYS += tuple(f'{p}{s}' for p in ('neutral_light', 'neutral_cancellable') for s in ('_hits', '_blocked', '_whiffs', '_got_hit', '_reward')) + ('neutral_lights', 'neutral_cancellables')
