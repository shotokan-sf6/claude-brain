"""Whiff-punish windows for shared_core_analyze.py: every ground normal or throw that whiffed (throws tagged throw_kind tech / throw, 2026-12-12), how long its user was stuck
in recovery, how far apart the players were, and whether the other player punished it.

A move whiffed when the other player never went into hitstun, blockstun, a Drive Parry or guard while it was out, and it
ran to the end of its committed frames (margin_frame), or was cut short by getting hit. Its recovery window starts after
its last active frame (startup + active: measured > Capcom > wiki, framedata.lookup, T-188; the moves looked at are
the ones the wiki's frame_data/<char>.json "frames" list) and lasts until margin_frame.
Only the whiffer's own moves count (2026-12-15, shog): while a player is being thrown (act_st HOLD, or DAMAGE inside the
throw) the game runs the thrower's animation IDs on them, which their move table misnames (often NGS, the throw), so a held
player read as "whiffed a throw tech (104f)" punished by the throw that was holding them. A segment whose first frame has
the whiffer in HOLD or DAMAGE is skipped (THROWN). A throw-button press during the hold is a tech in the game's break
window (a real break shows as NGE / NGF UKEMI and the game's ThrowTech event) or a buffered wake-up tech, never a whiff.

Each window is classed for the player who could punish it:
  punished      they hit the whiffer during the window (any window, any range). A punish of a window of MIN_WINDOW+
                frames while they were free is a chance whatever the reach estimate says (T-137 W1, shog 2026-12-18: the
                hit proves the reach); a punish of a short window, or while busy, keeps its `why` and stays out of the chances
  missed        a chance they didn't take: window >= MIN_WINDOW frames, they were free (walking, standing, crouching,
                dashing) when recovery started, and one of their ground normals reaches that far with startup no longer
                than the window, but no hit came
  pressed       the same kind of chance, they pressed something, and it didn't connect
  free          the punisher's state when recovery starts is in FREE, or (T-137, shog 2026-12-18) the action already out
                then is the one that hit, pressed after the whiff started from a free state (pressed_into: a button
                pressed into the whiff's active frames that lands in the recovery; a wake-up reversal stays 'busy')
  no chance     with a reason: 'short window' (under MIN_WINDOW: lights and fast mediums can't be whiff punished on
                reaction; a punish there comes from a spacing trap), 'edge of reach' (in reach only with a short step
                forward, EDGE), 'out of reach', 'busy' (in their own move, hit, jumping, getting up), 'no reach data'
A move whose action ID changes part-way (Sagat 2MP: 627 for action frames 0-9, then 629 from frame 10, same move name)
is one move (T-137, 2026-12-18): a frame continues the move when the action ID is the same, or the move name is the same and
the action frame counts on by one. Before, the second ID read as a new whiff starting at frame 10, its window measured from
there (the punisher's own button already out: 'busy').
How long the recovery lasts is the whiff's own length (T-264, 2026-12-26): a second ID the move goes on under carries the
real let-go (Sagat 2MP: the first ID says 26, which is the length on hit and block, the whiff's second says 28), so the
window runs to the last ID's margin_frame (let_go), never the first's plus extra frames. One the game doesn't name counts too
(shared_core_turns.goes_on). A whiff hit before its second ID started keeps the first ID's length (1-4 frames short).
Reach (2026-12-05): when both characters have a box library (frame_data/<char>_boxes.json, box_library.py from the
training-mode box_probe.lua), a button reaches when its hitbox front (from where it started, forward travel included when the probe shows it)
plus the whiffer's hurtbox front on the frame the hit would arrive covers the distance between them, checked for every
press time inside the window from REACT frames after the whiffed move started. The whiffer's hurtbox comes from their action ID + action frame, so a limb still out early
in recovery counts and a retracted one doesn't. Height is not checked (ground normals against a grounded whiffer).
Whiffer without a box (T-137 W2, shog 2026-12-18): when the punisher has a library but the whiffer's doesn't cover the
move (no library, or Marisa / E. Honda's idle-and-crouch dummy captures), the whiffer's hurtbox front during that move's
recovery comes from frame_data/whiff_front.json (shotokan/whiffs.py, `cli.py whiffs learn`): per character and move, a low
percentile (PCT) of distance at the window start minus the box reach of the punisher's button, over the whiffs of that move
punished by a ground normal of a character with a library (MIN_N+). The same per-frame box test runs with that front for
every frame. A punisher without a library keeps contact reach: contact reach is centre to centre against a live opponent,
not a hitbox, and contact minus box reach spreads from -1.0 to +0.8 units over the 9 full libraries' buttons, so the
whiffer's library can't be added to it.
Otherwise reach is frame_data "reach_vs_move" (whiff_reach.py): the 90th percentile contact distance, centre to centre,
against an opponent who was attacking; "reach" (all contacts) when that has under 5 hits; approximate ("likely").
"""
import json, os, re

_BOX = {}
# ATK_5MK_MK, ATK_5LK_TC_2, ATK_5MPTC_P: the later hits of a target combo carry the first button's input in their name (T-298).
# ATK_2HP_H, ATK_2HK_GRD are parts of the button itself and stay.
FOLLOW_UP = re.compile(r'ATK_[1-9][LMH][PK](_?TC|_[LMH]?[PK](?![A-Z]))')


def box_lib(char):
    """frame_data/<char>_boxes.json, or None when the character hasn't been probed."""
    c = re.sub(r'[^a-z0-9]', '', (char or '').lower()); c = {'char33': 'yasmine'}.get(c, c)
    if c not in _BOX:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data', c + '_boxes.json')
        try:
            lib = json.load(open(p, encoding='utf-8'))
            lib['_by_input'] = {}
            from shared_core_analyze import pretty
            for m in lib['moves'].values():
                if FOLLOW_UP.match(m['name'] or ''): continue   # a target combo's later hit: its reach isn't the button's
                k = move_key(m['name'], pretty(m['name'], lib.get('character')))   # by the label, as the frame data's inputs are (T-306: A.K.I.'s 6HK sat under 4HK)
                r = m.get('reach_start', m.get('reach')) if k != 'LPLK' else m.get('throw_reach')
                if k and r is not None: lib['_by_input'][k] = max(r, lib['_by_input'].get(k, r))
            _BOX[c] = lib
        except (OSError, ValueError): _BOX[c] = None
    return _BOX[c]


_LEARNED = {}


def learned_front(char, move):
    """The learned hurtbox front of a whiffer without a box for this move (frame_data/whiff_front.json, T-137), or None."""
    if 'fronts' not in _LEARNED:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data', 'whiff_front.json')
        try: _LEARNED['fronts'] = json.load(open(p, encoding='utf-8')).get('fronts') or {}
        except (OSError, ValueError): _LEARNED['fronts'] = {}
    c = re.sub(r'[^a-z0-9]', '', (char or '').lower()); c = {'char33': 'yasmine'}.get(c, c)
    v = (_LEARNED['fronts'].get(c) or {}).get(move)
    return v[0] if v else None


def box_id(lib, char, aid, patch):
    """The id a capture's action has in the box library: the 12.17 patch moved C.Viper's, Ken's and Yasmine's ids, so a capture from
    the other side of it says another number for the same move (T-306). None when the library's patch has no such move."""
    from shotokan import movelabels as MV
    if aid is None or char not in MV.MOVED: return aid
    return MV.move_id(char, aid, patch or '0', lib.get('patch') or MV.NEW)   # no patch: a capture without a sidecar, from before the patch


def front_fn(libw, learned=None, char=None, patch=None):
    """frame -> the whiffer's hurtbox front: from the box library when it has the action, else the learned front of the
    whiffed move (constant over the window), else None. char, patch: whose ids the frames carry, and from which patch."""
    def f(x):
        h = hurt_front(libw, box_id(libw, char, x.get('action_id'), patch), x.get('action_frame')) if libw else None
        return learned if h is None else h
    return f


def hurt_front(lib, aid, af):
    """Furthest-forward hurtbox edge (units from the centre) for an action ID + action frame; the nearest earlier logged
    frame when that one wasn't logged; None when the action isn't in the library."""
    m = lib['moves'].get(str(aid))
    if not m: return None
    pf = m['per_frame']; f = int(af or 0)
    while f >= 0 and str(f) not in pf: f -= 1
    if f < 0: f = min(int(k) for k in pf)
    h = pf[str(f)]['hurt']
    return max(b[1] for b in h) if h else None

EDGE = 0.3            # about 6 frames of walking forward (Mai walks 0.05 a frame)
REACT = 15            # frames from the whiffed move's start before a reaction press can come out (box test; Structure note #2)
MIN_WINDOW = 15       # frames: a whiffed button recovering faster than this is not a reaction whiff punish (shog, 2026-11-27)
FREE = {'FOOTWORK', 'WALK', 'DASH', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN', 'DUCK_WALK'}
CONTACT = ('DAMAGE', 'DEF', 'GUARD', 'PARRY', 'HOLD')
ACT = ('ATCK', 'SPECIAL', 'SUPER', 'THROW', 'CATCH')
THROWN = ('HOLD', 'DAMAGE')   # the whiffer is being thrown / hit: the action ID is the thrower's animation, not a move (2026-12-15)


def move_key(name, label=None):
    """Wiki input for a capture move name: ATK_2MK -> 2MK, ATK_5HP_... -> 5HP, NGS_* (a throw) -> LPLK; else None.
    label: the analyzer's label for it (pretty()); when that is a bare input it wins, since the game's motion name doesn't
    always follow the input (A.K.I.'s ATK_4HK is 6HK, T-148: before, her 6HK and 6HP whiffs never made a window, the wiki
    frames have no 4HK / 6MP)."""
    if not name: return None
    m = re.match(r'ATK_([1-9][LMH][PK])', name)
    if m: return label if label and re.fullmatch(r'[1-9][LMH][PK]', label) else m.group(1)
    return 'LPLK' if name.startswith('NGS') else None


def reach_of(fd, b):
    """A button's whiff-punish reach: reach_vs_move p90 (5+ hits), else all-contacts p90 (3+), else None."""
    vm, al = (fd.get('reach_vs_move') or {}).get(b), (fd.get('reach') or {}).get(b)
    return vm[0] if vm and vm[2] >= 5 else al[0] if al and al[2] >= 3 else None


def startup_of(fd, b):
    """A button's startup: measured > Capcom > wiki (framedata.lookup, T-188; the wiki's `frames` alone before), or None."""
    from shotokan import framedata as FD
    return FD.fd_value(fd, b, 'startup')


def buttons(fd):
    """The punisher's ground normals with a startup, [(startup, input)] fastest first: the buttons the wiki's `frames` list
    (throws left out), each startup through startup_of (T-188)."""
    out = []
    for b in (fd.get('frames') or {}):
        st = startup_of(fd, b) if b != 'LPLK' else None
        if st is not None: out.append((st, b))
    return sorted(out)


def best_button(fd, dx, window, edge=False):
    """The fastest of the punisher's ground normals that reaches dx and starts within the window: (input, startup) or None.
    edge=True allows a short step forward (EDGE)."""
    ok = [(st, b) for st, b in buttons(fd) if reach_of(fd, b) is not None and reach_of(fd, b) + (EDGE if edge else 0) >= dx and st <= window]
    return (min(ok)[1], min(ok)[0]) if ok else None


def box_reaches(libp, front, b, fr, w, p, ws, last, startup, edge=0.0):
    """Box test: can the punisher's button b, pressed on any frame from ws (the earliest reaction press), hit the whiffer by
    frame `last`? (A light into a limb still out in the first frames of recovery doesn't count: nobody reacts that fast.)
    front: frame -> the whiffer's hurtbox front (front_fn). True / False, or None when the box data doesn't cover it
    (caller falls back to contact reach)."""
    r = libp['_by_input'].get(b)
    if r is None: return None
    known = False
    for k in range(ws + startup - 1, min(last, len(fr) - 1) + 1):
        x = fr[k]; h = front(x[w])
        if h is None: continue
        known = True
        if r + edge + h >= abs((x[w].get('posX') or 0) - (x[p].get('posX') or 0)): return True
    return False if known else None


def best_button_box(fdp, libp, front, fr, w, p, ws, win, edge=False, press0=None):
    """best_button with the box test: the fastest ground normal that starts within the window and reaches. None when no
    button reaches; 'unknown' when the box data doesn't cover this whiff."""
    seen = False
    for st, b in buttons(fdp):
        if st > win: break
        ok = box_reaches(libp, front, b, fr, w, p, max(ws, press0 or ws), ws + win - 1, st, EDGE if edge else 0.0)
        if ok is None: continue
        seen = True
        if ok: return (b, st)
    return None if seen else 'unknown'


def continues(a, b, w, names, mname):
    """Frame b carries on frame a's move for side w: same round and the same action ID, or the same move name with the
    action frame counting on by one (a move that changes action ID part-way, T-137), or a later part the move list names
    otherwise or not at all (shared_core_turns.goes_on, T-264: Lily's 4HP whiffs on an id without a name)."""
    from shared_core_turns import goes_on
    if a['round'] != b['round']: return False
    x, y = a[w].get('action_id'), b[w].get('action_id')
    if x == y: return True
    return (mname(names, w, x) == mname(names, w, y) and b[w].get('action_frame') is not None
            and b[w].get('action_frame') == (a[w].get('action_frame') or 0) + 1) or not a[w].get('tap_start') and goes_on(names, w, mname, b[w], a[w])   # tap_start: startup with a clock of its own (T-196)


def let_go(fr, w, i, j):
    """The action frame at which the whiff over frames i..j lets go. Many normals whiff on a second action ID with a later
    let-go frame than the first one's, which is the length on hit or block (T-264: Sagat 2MP 28 against 25), so it is taken
    from the last ID the action frame counted on into. None when the capture has no let-go frame."""
    m = fr[i][w].get('margin_frame')
    for k in range(i + 1, j + 1):
        a, b = fr[k - 1][w], fr[k][w]
        if (b.get('action_frame') or 0) < (a.get('action_frame') or 0): break   # the button again: a press of its own
        if b.get('action_id') != a.get('action_id'): m = b.get('margin_frame') or m
    return m


def pressed_into(fr, p, i, ws, hx, names, mname):
    """T-137 (shog, 2026-12-18): the punisher's action already out at the window start is the one that hit (it runs on
    to the hit frame hx), it started after the whiff started (frame i), and the punisher was free on the frame before
    pressing it: a button pressed into the whiff, not 'busy'. A wake-up reversal (GETUP before it) stays busy."""
    s = ws
    while s > 0 and continues(fr[s - 1], fr[s], p, names, mname): s -= 1
    if s <= i or fr[s - 1][p].get('act_st_name') not in FREE: return False
    e = ws
    while e < hx and continues(fr[e], fr[e + 1], p, names, mname): e += 1
    return e >= hx - 1


def whiff_windows(fr, names, side_name, side_char, other, frame_data, mname, pretty, rid):
    from shotokan import actionids, framedata as FD
    import shared_core_analyze as A
    out = []; patch = actionids.patch_of_replay(rid)
    for w in ('p1', 'p2'):
        p = other[w]; fdw, fdp = frame_data(side_char[w]), frame_data(side_char[p])
        frames = fdw.get('frames') or {}   # the moves looked at: the wiki's list (ground normals, LPLK); values via startup_of (T-188)
        i = 0
        while i < len(fr):
            f = fr[i]
            if f.get('fight_st') != 4: i += 1; continue
            aid = f[w].get('action_id'); raw = mname(names, w, aid); key = move_key(raw, pretty(raw, side_char[w]) if raw.startswith('ATK_') else None)
            if key not in frames or (i and continues(fr[i - 1], f, w, names, mname)) or f[w].get('act_st_name') in THROWN:
                i += 1; continue
            # T-196, Ed's 5HP: the tap's first part (tap_start) is startup, not a whiff of its own (cut off there, it never came
            # out), and a hold has no fixed timing (HOLD_VARIES: it can still be charging), so neither makes a row
            # T-219: a charged button (held) has its own timing, not the plain one's, so it makes none either
            if f[w].get('tap_start') or f[w].get('held') or (raw.startswith('ATK_') and (side_char[w], pretty(raw, side_char[w])) in A.HOLD_VARIES):
                i += 1; continue
            began = i                             # the frame of the press
            while began and fr[began - 1][w].get('tap_start') and fr[began - 1]['round'] == f['round']: began -= 1
            j = i
            while j + 1 < len(fr) and continues(fr[j], fr[j + 1], w, names, mname): j += 1
            S, Ac = startup_of(fdw, key), FD.fd_value(fdw, key, 'active')   # measured > Capcom > wiki (T-188)
            if S is None or not Ac or Ac <= 0:   # an active of 0 is no value (as shared_core_turns.active_frames)
                i = j + 1; continue
            if began < i: S -= fr[began][w]['tap_start']    # T-196 / T-219: this action starts that many frames into the move, so its own startup is that much less
            margin = let_go(fr, w, i, j) or (j - i + 1)
            rec0 = S + Ac - 1                     # action frame where recovery starts (0-based)
            win = margin - rec0
            seg = fr[i:j + 1]
            contact = any((x[p].get('hitstun') or 0) > 0 or (x[p].get('blockstun') or 0) > 0 or x[p].get('act_st_name') in CONTACT for x in seg)
            cut_by_hit = j + 1 < len(fr) and fr[j + 1][w].get('act_st_name') == 'DAMAGE'
            ws = i + rec0
            if contact or win <= 0 or ws >= len(fr) or not ((j - i + 1) >= margin - 1 or cut_by_hit):
                i = j + 1; continue
            x0 = fr[ws]; dx = abs((x0[w].get('posX') or 0) - (x0[p].get('posX') or 0))
            pst = x0[p].get('act_st_name'); free = pst in FREE
            hit = tried = hx = None
            for x in range(ws, min(len(fr), i + margin + 2)):
                if fr[x][w].get('act_st_name') == 'DAMAGE' and fr[x - 1][w].get('act_st_name') != 'DAMAGE':
                    hit = mname(names, p, fr[x][p].get('action_id')) or mname(names, p, fr[x - 1][p].get('action_id')); hx = x; break
                if tried is None and fr[x][p].get('act_st_name') in ACT: tried = mname(names, p, fr[x][p].get('action_id'))
            if hit and not free and pressed_into(fr, p, i, ws, hx, names, mname): free = True   # T-137: the punish itself was out
            libp, libw = box_lib(side_char[p]), box_lib(side_char[w])
            # the whiffer's front: their box library, else the learned front of this move (T-137 W2); the punisher needs a library
            front = front_fn(libw, learned_front(side_char[w], key), side_char[w], patch) if libp else None
            src = 'contact'
            best = best_button_box(fdp, libp, front, fr, w, p, ws, win, press0=began + REACT) if front else 'unknown'
            if best == 'unknown': best = best_button(fdp, dx, win)
            else: src = 'boxes'
            # in reach of any of the punisher's ground normals, whatever the window (for short-window whiffs, 2026-11-28)
            if src == 'boxes':
                in_reach = any(box_reaches(libp, front, b, fr, w, p, max(ws, began + REACT), ws + max(win, 1) - 1 + (st - 1), 1)
                               for st, b in buttons(fdp))
            else:
                in_reach = any(reach_of(fdp, b) is not None and reach_of(fdp, b) >= dx for _, b in buttons(fdp))
            # T-137 W1: a landed punish proves the reach; the 15-frame rule and 'busy' still apply
            chance = win >= MIN_WINDOW and free and (best is not None or bool(hit))
            throw_kind = None
            if key == 'LPLK':   # a throw pressed while defending (blockstun in the last 25 frames, or getting up) is a throw tech attempt (2026-12-12);
                                # the throw came out (the whiffer's own ATCK, never a held player: THROWN above, 2026-12-15) and missed
                back = fr[max(0, i - 30):i]
                tech = any((x[w].get('blockstun') or 0) > 0 for x in back[-25:]) or any(x[w].get('act_st_name') == 'GETUP' for x in back)
                throw_kind = 'tech' if tech else 'throw'
            if hit: res = 'punished'
            elif chance: res = 'pressed' if tried else 'missed'
            else:
                res = 'no chance'
            why = None
            if not chance:   # also for punished whiffs: a punish outside a chance came from spacing or a step in
                why = ('short window' if win < MIN_WINDOW else 'busy' if not free else
                       'no reach data' if src == 'contact' and not fdp.get('reach') else
                       'edge of reach' if (best_button_box(fdp, libp, front, fr, w, p, ws, win, edge=True, press0=began + REACT) if src == 'boxes' else best_button(fdp, dx, win, edge=True)) not in (None, 'unknown') else 'out of reach')
                if why == 'edge of reach': best = best_button_box(fdp, libp, front, fr, w, p, ws, win, edge=True, press0=began + REACT) if src == 'boxes' else best_button(fdp, dx, win, edge=True)
            out.append(dict(game_id=rid, round=f['round'] + 1, round_timer=f['round_timer'], whiffer=side_name[w], punisher=side_name[p],
                            move=key, window=win, distance=round(dx, 2), punisher_state=pst, result=res, why=why,
                            punish=pretty(hit, side_char[p]) if hit else None, pressed=pretty(tried, side_char[p]) if (tried and not hit) else None,
                            best=best[0] if best else None, best_startup=best[1] if best else None, chance=bool(chance), in_reach=bool(in_reach),
                            throw_kind=throw_kind))
            i = j + 1
    return out
