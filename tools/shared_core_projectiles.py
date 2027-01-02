"""Projectiles and other objects a player puts on screen (shog, 2026-12-13), read from the capture's `projectiles` log.

The log (capture_replay.lua since v3.1) holds the game's work slots (gBattle.Work.Global_work; up to v3.9 only the
first 16, so a round with more objects than that lost the later ones; every slot since v4.0, 2026-12-23): each slot's
number / true-false fields, written only when one of them changes. Read from 3,611 objects in 274 games on 2026-12-13:
- mMasterActId is the owner's action ID on the frame the object appears (every one of the 3,611): the move that threw it.
  pl_no is the owner (0 = p1), pl_type the owner's character ID, mActUniqueId changes with each new object in a slot.
- routine_0: 1 flying, 2 contact, 3 gone. attack_cnt goes 0 -> 1 on the contact frame, and hit_st is set on that frame.
- hit_st on contact, read against the defender's state on that frame:
  0x02000000 clash with another projectile; 0x00200000 parried, 0x00400000 perfect parried; 0x00060000 absorbed by armor
  (Drive Impact, armored specials); 0x00040000 blocked; otherwise hit, with 0x00800000 a counter hit and 0x01000000 a punish
  counter. Checked 2026-12-14 against the battle stats and the hit log: on 600 random captures every parried contact with
  0x00400000 ticked the defender's ParryJust counter (309 of 309) and none of the 944 with 0x00200000 did (852 ticked Parry);
  on the first 26 v3.7 captures 0x00800000 hits carried the hit log's counter-hit flag (dm, 10 of 11) and 0x01000000 the
  punish-counter flag (fw, 3 of 3). Clash and armor are still likely, not checked. A perfect parry stays outcome 'parried'
  with its own flag, perfect_parry (shog, 2026-12-14).
- No positions: they are nested values the field dump skips. Capture v3.7 adds `projectile_pos` ([frame, slot, x, y, vx] for
  each live slot, every frame). Older captures get their flight from frame_data/projectile_speeds.json, fitted by
  projectile_speeds.py: distance from the thrower (where it stood when the object appeared) to the defender at contact
  = offset + speed x frames since the object appeared, per character and action ID. On 61 Guile captures the fit was within
  about 0.1 squares for most Sonic Boom versions.

The log also holds objects that aren't fireballs: hit objects of normal-looking moves (Luke's Flash Knuckle, A.K.I.'s
Serpent Lash), placed objects (Blanka-chan dolls, JP's Departure portal) and super projectiles. The fit sorts them:
`kind` = fireball (moves across the screen), object (contact time doesn't grow with distance: placed or attached),
super (thrown by a super), unknown (too few contacts to fit). The fireball metrics count kind 'fireball' thrown while the
defender was free ('neutral'); every object gets a row.

One row per object: who threw it and with what move, the situation (the defender's state when it appeared), distance,
how it ended (outcome), what the defender did about it and how early, what the thrower did next, who was hit first in the
next 2 s and the net damage (reward) for the thrower, and whether a parry was a perfect parry (perfect_parry: 1, 0 for any
other contact, None without contact). Distances are capture units (squares = units / 2).

The throw behind a fireball (T-329, 2027-01-01, `throws()`): the frame its move started, the frame the thrower was free again as the
capture shows it (held versions differ in length, so no listed total is used), and for a blocked one the frame the defender left
blockstun. Two columns come from it: block_adv = that frame minus the thrower's free frame (measured: listed advantage plus the time in
the air; NULL in burnout, where a block lasts 4 frames longer, when something else was blocked before it ended, or when the thrower
parried meanwhile or time stood still on the way, `_froze`: a super, a Drive Rush), and next_delay = frames from being free to the thrower's next fireball, at most NEXT_MAX.
A row also says trap_left (not stored, only counted): with block_adv, the frames the thrower would have left if the same fireball were thrown again at
once and the defender jumped on the first frame they could: block_adv + JUMP_ARRIVES - this throw's own length. 1 or more = the trap is open,
8 or more = there is time for a whole DP input once free. Not for A.K.I. (NO_TRAP), whose fireballs linger.
"""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
SPEEDS_FILE = os.path.join(HERE, 'frame_data', 'projectile_speeds.json')
WINDOW = 120        # frames: first hit and reward are measured over 2 s from the object appearing
REACT_MAX = 90      # frames: the defender's response is looked for until contact / the end, at most this long after it appeared
LEAD = 60           # frames: the defender's response may start on the throwing move's startup, up to this long before the object
MAX_FIT_SD = 0.4    # units: flight estimates (react_gap, jumped) only from fits at least this close
JUMP = {'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'WJUMP', 'WSJUMP', 'TJUMP', 'FALL', 'JDEF'}
COMBO = {'DAMAGE', 'HOLD'}
OKI = {'DOWN', 'GETUP', 'NOKI', 'SLEEP', 'UKEMI'}
FIREBALL_JUMPS = ('jump forward', 'jump neutral')
OLD_TOP_SLOT = 16   # the last work slot capture_replay.lua read up to v3.9
_SPEEDS = None


def load_speeds():
    """{character: {action_id (str): {speed, offset, sd, n, kind, ...}}} from projectile_speeds.json ({} if missing)."""
    global _SPEEDS
    if _SPEEDS is None:
        try:
            _SPEEDS = json.load(open(SPEEDS_FILE, encoding='utf-8')).get('moves', {})
        except (OSError, ValueError):
            _SPEEDS = {}
    return _SPEEDS


def contact_kind(code, st):
    """How a contact ended, from hit_st and the defender's state on the contact frame."""
    code = code or 0
    if code & 0x02000000: return 'clashed'
    if st == 'PARRY' or code & 0x00600000: return 'parried'
    if code & 0x00060000 == 0x00060000: return 'absorbed'
    if st == 'DEF': return 'blocked'
    if st == 'DAMAGE': return 'hit'
    if code & 0x00040000: return 'blocked'
    return 'hit'


PERFECT_PARRY = 0x00400000


def perfect_parry(outcome, code):
    """1 for a perfect parry (a parried contact with hit_st 0x00400000), 0 for any other contact."""
    return 1 if outcome == 'parried' and (code or 0) & PERFECT_PARRY else 0


def _near(idx, f):
    """Frame index for capture frame f (or the next one logged)."""
    if f is None: return None
    for d in (0, 1, -1, 2, 3):
        k = idx.get(f + d)
        if k is not None: return k
    return None


def instances(proj, idx, pos=None):
    """Objects in the log: dicts with slot, side (owner), master (action ID that threw it), k0 (frame index it appeared), kc
    (contact) and code (hit_st there), ke (gone), and track [(k, x, y)] when the capture logged positions (v3.7)."""
    by = {}
    for q in proj or []:
        by.setdefault(q.get('slot'), []).append(q)
    out = []
    for slot, L in by.items():
        L.sort(key=lambda q: q['frame'])
        cur = None
        for q in L:
            f = q.get('fields') or {}
            aid, r0 = f.get('mActionId', -1), f.get('routine_0')
            if aid is None or aid == -1:
                if cur: out.append(cur)
                cur = None; continue
            if cur is None or f.get('mActUniqueId') != cur['uid'] or f.get('mMasterActId') != cur['master'] or (r0 == 1 and cur['r0'] != 1):
                if cur: out.append(cur)
                cur = dict(slot=slot, side='p%d' % ((f.get('pl_no') or 0) + 1), master=f.get('mMasterActId'), uid=f.get('mActUniqueId'),
                           f0=q['frame'], fc=None, code=None, fe=None, r0=r0)
            if cur['fe'] is not None: continue          # gone: the slot waits for its next object
            if cur['fc'] is None and (f.get('attack_cnt') or 0) >= 1:
                cur['fc'], cur['code'] = q['frame'], f.get('hit_st')
            if r0 == 3: cur['fe'] = q['frame']
            cur['r0'] = r0
        if cur: out.append(cur)
    tracks = {}
    for p in pos or []:
        tracks.setdefault(p[1], []).append(p)
    res = []
    for x in out:
        x['k0'], x['kc'], x['ke'] = _near(idx, x['f0']), _near(idx, x['fc']), _near(idx, x['fe'])
        if x['k0'] is None: continue
        if x['slot'] in tracks:
            hi = x['fe'] if x['fe'] is not None else x['f0'] + 600
            x['track'] = [(idx[p[0]], p[2], p[3]) for p in tracks[x['slot']] if x['f0'] <= p[0] <= hi and p[0] in idx]
        res.append(x)
    res.sort(key=lambda x: x['k0'])
    return res


def measured_speed(x):
    """Median per-frame travel of a tracked object while it moves before contact (units / frame); 0.0 for an object that never
    moves (placed or attached); None with too little track. Still frames are left out (2026-12-14, first v3.7 captures): an
    object freezes where it made contact until it's removed, and some stop and linger without contact (Luke's light Sand Blast
    travels 5 frames, then stands for 20), so a median over every frame read 0 for a moving fireball."""
    tr = [p for p in x.get('track') or [] if x['kc'] is None or p[0] <= x['kc']]
    steps = [abs(b[1] - a[1]) for a, b in zip(tr, tr[1:]) if b[0] == a[0] + 1]
    moving = sorted(v for v in steps if v > 0.001)
    if len(moving) >= 3: return moving[len(moving) // 2]
    return 0.0 if len(steps) >= 3 and not moving else None


JUMP_ARRIVES = 38   # a jump's usual contact, frames after it started (shared_core_antiair.ARRIVES, which has it by character)
NO_TRAP = ('AKI',)  # no trap is claimed for these characters' fireballs (T-329)
NEXT_MAX = 60       # frames after the thrower is free in which the next fireball is still counted as following (next_delay)
ATTACKS = ('ATCK', 'SPECIAL', 'SUPER', 'THROW', 'CATCH')


def _free_frame(fr, s, k0, end):
    """First frame on which side s is out of the move they were in on k0, as seen; its let-go frame (margin_frame) when a hit, a
    super or another move cut it short or the round ended first. None when neither can be read."""
    f = fr[k0][s]; due = k0 + f['margin_frame'] - (f.get('action_frame') or 0) if f.get('margin_frame') else None
    for k in range(k0 + 1, end + 1):
        p, q = fr[k][s], fr[k - 1][s]; st = p.get('act_st_name')
        if st in ATTACKS and st == q.get('act_st_name') and (p.get('action_frame') or 0) >= (q.get('action_frame') or 0): continue   # still it, maybe under a second id (T-263)
        if st in ('DAMAGE', 'HOLD') or st in ATTACKS and (due is None or k < due): return due
        return k
    return due


def _block_end(fr, o, kc, end):
    """First frame on which side o is out of the blockstun of the contact on kc; None when something else was blocked before that, or the round ended."""
    for k in range(kc + 1, end + 1):
        a, b = fr[k][o].get('blockstun') or 0, fr[k - 1][o].get('blockstun') or 0
        if a > b and k > kc + 1: return None
        if not a > 0: return k if b > 0 else None
    return None


def throws(fr, side_char, inst, speeds=None):
    """{side: [throw]} of the fireballs (kind 'fireball') each side threw from the ground, by start. A throw: ks (its move's first frame), k0 (the
    object appears), end (the last frame it is on screen), kc / outcome (its contact, or None), due (the thrower free again), kb (the defender out of its
    blockstun; only for a blocked one) and objs (the log's objects: a move can put out more than one)."""
    sp = load_speeds() if speeds is None else speeds; ends = _round_ends(fr); out = {'p1': [], 'p2': []}
    for x in inst:
        s, k0 = x['side'], x['k0']
        if s not in out or (sp.get(side_char[s], {}).get(str(x['master'])) or {}).get('kind') != 'fireball' or (fr[k0][s].get('posY') or 0) > 0.05: continue
        o, e, ks = 'p2' if s == 'p1' else 'p1', ends[k0], k0
        while ks > 0 and k0 - ks < REACT_MAX and fr[ks - 1].get('round') == fr[k0].get('round'):
            p, q = fr[ks - 1][s], fr[ks][s]; a, b = p.get('action_frame') or 0, q.get('action_frame') or 0
            if p.get('act_st_name') not in ATTACKS or not (a <= b if p.get('action_id') == q.get('action_id') else a + 1 == b): break
            ks -= 1
        kc = x['kc'] if x['kc'] is not None and k0 <= x['kc'] <= e else None; end = min(x['ke'] if x['ke'] is not None and x['ke'] >= k0 else e, e)
        t = dict(side=s, ks=ks, k0=k0, kc=kc, end=kc if kc is not None else end, due=_free_frame(fr, s, k0, e), objs=[x],
                 outcome=None if kc is None else contact_kind(x['code'], fr[kc][o].get('act_st_name')))
        t['kb'] = _block_end(fr, o, kc, e) if t['outcome'] == 'blocked' else None
        L = out[s]
        if L and L[-1]['ks'] == ks:   # the same throw's next object
            w = L[-1]; w['objs'].append(x); w['end'] = max(w['end'], t['end'])
            if kc is not None and (w['kc'] is None or t['outcome'] == 'blocked'): w.update(kc=kc, outcome=t['outcome'], kb=t['kb'])
        else: L.append(t)
    return out


FROZEN = 8   # frames the defender's clock stands still outside hitstop from which a freeze is read: a Drive Rush stops them 10, a super far longer; hits nearby up to 7

def _froze(fr, t, o):
    """Whether time stood still for side o between the throw's object appearing and the end of the blockstun (a super's or a Drive Rush's freeze): neither their move nor
    their blockstun went on, outside hitstop. The frames counted through it are no advantage of the fireball's."""
    n = 0
    for k in range(t['k0'] + 1, t['kb']):
        a, b = fr[k][o], fr[k - 1][o]
        if (a.get('hitstop') or 0) > 0 or (fr[k][t['side']].get('hitstop') or 0) > 0: continue
        bs, was = a.get('blockstun') or 0, b.get('blockstun') or 0
        n += bs == was if bs else (a.get('action_id'), a.get('action_frame')) == (b.get('action_id'), b.get('action_frame'))
    return n > FROZEN


def _after_throw(fr, T):
    """{id(object): dict(block_adv, next_delay, trap_left)} for the throws of one side (module docstring)."""
    out = {}
    for i, t in enumerate(T):
        o = 'p2' if t['side'] == 'p1' else 'p1'; adv = nxt = None
        if t['kb'] is not None and t['due'] is not None and not fr[t['kc']][o].get('burnout') and not any(fr[k][t['side']].get('act_st_name') == 'PARRY' for k in range(t['kc'], t['kb'])) and not _froze(fr, t, o):
            adv = t['kb'] - t['due']
        n = T[i + 1] if i + 1 < len(T) else None
        if n and t['due'] is not None and fr[n['ks']].get('round') == fr[t['ks']].get('round') and 0 <= n['ks'] - t['due'] <= NEXT_MAX: nxt = n['ks'] - t['due']
        for x in t['objs']:
            own = adv if x['kc'] == t['kc'] else None
            out[id(x)] = dict(block_adv=own, next_delay=nxt, trap_left=None if own is None else own + JUMP_ARRIVES - (t['due'] - t['ks']))
    return out


def _round_ends(fr):
    """For each frame index, the last index of its round."""
    ends = [0] * len(fr); last = len(fr) - 1
    for k in range(len(fr) - 1, -1, -1):
        if k < len(fr) - 1 and fr[k].get('round') != fr[k + 1].get('round'): last = k
        ends[k] = last
    return ends


def _toward(fr, k, side, opp):
    """+1 if the opponent is to the right of side at frame k, else -1."""
    return 1 if (fr[k][opp].get('posX') or 0) >= (fr[k][side].get('posX') or 0) else -1


def _moved(fr, k0, k1, side, sign):
    """Distance side moved toward sign (+1 right / -1 left) between frames k0 and k1."""
    return ((fr[k1][side].get('posX') or 0) - (fr[k0][side].get('posX') or 0)) * sign


def _act(fr, k, side, opp, names, mname):
    """What side started at frame k, or None (walking, standing, stun)."""
    p = fr[k][side]; st = p.get('act_st_name') or ''
    n = mname(names, side, p.get('action_id'))
    if n.startswith(('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'DRIVE_RUSH')): return 'drive rush'
    if n.startswith('ATK_CTA'): return 'drive impact'
    if st == 'PARRY': return 'parry'
    if st in JUMP:
        d = _moved(fr, k, min(len(fr) - 1, k + 10), side, _toward(fr, k, side, opp))
        return 'jump forward' if d > 0.1 else 'jump back' if d < -0.1 else 'jump neutral'
    if st == 'SUPER': return 'super'
    if st == 'SPECIAL': return 'special'
    if st in ('ATCK', 'ATCK_LAND'): return 'button'
    if st in ('THROW', 'CATCH'): return 'throw'
    if st in ('DASH', 'KDASH'):
        return 'dash forward' if _moved(fr, k, min(len(fr) - 1, k + 8), side, _toward(fr, k, side, opp)) > 0 else 'dash back'
    return None


def _started(fr, k, side):
    p, q = fr[k][side], fr[k - 1][side]
    return p.get('action_id') != q.get('action_id') or p.get('act_st_name') != q.get('act_st_name') or bool(p.get('use_start'))   # T-214


def _response(fr, o, s, ks, kend, names, mname, own_starts):
    """The defender's first action from the throwing move's start ks to kend: (label, frame index), or a movement label
    (walk forward / walk back / stayed) with no frame."""
    for k in range(max(1, ks), kend + 1):
        if not _started(fr, k, o): continue
        if fr[k - 1][o].get('act_st_name') in JUMP and fr[k][o].get('act_st_name') in JUMP: continue   # still the same jump
        a = _act(fr, k, o, s, names, mname)
        if a is None: continue
        if a == 'special' and any(k <= j <= k + 40 for j in own_starts): a = 'projectile'
        return a, k
    d = _moved(fr, ks, kend, o, _toward(fr, ks, o, s))
    return ('walk forward' if d > 0.15 else 'walk back' if d < -0.15 else 'stayed'), None


def _owner_next(fr, s, o, k0, lim, names, mname, same_move, own_starts):
    """The thrower's first new action after the throwing move, until lim."""
    cur = fr[k0][s].get('action_id')
    for j in range(k0 + 1, lim + 1):
        p = fr[j][s]; st = p.get('act_st_name')
        if st in COMBO: return 'got hit'
        aid = p.get('action_id'); again = p.get('use_start')   # the same move done again (T-214)
        if aid == cur and not again: continue
        if not again and same_move and same_move(mname(names, s, cur), mname(names, s, aid)): cur = aid; continue
        a = _act(fr, j, s, o, names, mname)
        if a == 'special' and any(j <= i <= j + 40 for i in own_starts): a = 'projectile'
        if a: return a
        if st == 'WALK':
            return 'walk forward' if _moved(fr, j, min(lim, j + 8), s, _toward(fr, j, s, o)) > 0 else 'walk back'
        cur = aid
    return 'stayed'


def _exchange(fr, k0, k1, s, o):
    """Over frames k0..k1: who lost health first outside blockstun ('owner' = the thrower hit the defender, 'opponent'),
    and the thrower's net damage (dealt minus taken, chip included)."""
    hp_o, hp_s = fr[k0][o].get('hp') or 0, fr[k0][s].get('hp') or 0
    first, dealt, taken = None, 0, 0
    for k in range(k0 + 1, k1 + 1):
        g, p = fr[k], fr[k - 1]
        if first is None:
            if (g[o].get('hp') or 0) < (p[o].get('hp') or 0) and not (g[o].get('blockstun') or 0): first = 'owner'
            elif (g[s].get('hp') or 0) < (p[s].get('hp') or 0) and not (g[s].get('blockstun') or 0): first = 'opponent'
        dealt = max(dealt, hp_o - (g[o].get('hp') or 0)); taken = max(taken, hp_s - (g[s].get('hp') or 0))
    return first, dealt - taken


def projectiles(fr, names, side_name, side_char, other, mname, pretty, rid, proj, same_move=None, pos=None, speeds=None):
    """One row per object (see the module docstring), or None when the capture has no projectile log (the option was off,
    or the capture predates it): then nothing is known, not zero."""
    if not proj: return None
    from shotokan.gamestate import fight_over, fight_stop
    sp = load_speeds() if speeds is None else speeds
    idx = {f.get('i'): k for k, f in enumerate(fr)}
    inst = instances(proj, idx, pos)
    ends = _round_ends(fr)
    starts = {'p1': [], 'p2': []}
    for x in inst: starts.setdefault(x['side'], []).append(x['k0'])
    rows = []; after = {}
    for T in throws(fr, side_char, inst, sp).values(): after.update(_after_throw(fr, T))
    for x in inst:
        s = x['side']
        if s not in other: continue
        o, k0 = other[s], x['k0']
        rnd, kr_end = fr[k0].get('round'), ends[k0]
        kc = x['kc'] if x['kc'] is not None and k0 <= x['kc'] <= kr_end else None
        ke = x['ke'] if x['ke'] is not None and k0 <= x['ke'] <= kr_end else min(kr_end, k0 + 600)
        own_aid = fr[k0][s].get('action_id')
        raw = mname(names, s, own_aid)
        label = pretty(raw, side_char[s]) if raw and not raw.startswith('_') else str(x['master'])
        ent = sp.get(side_char[s], {}).get(str(x['master']))
        kind = ent['kind'] if ent else ('super' if raw.startswith(('SAA', 'CAA')) else 'unknown')
        flight = ent if ent and ent.get('kind') == 'fireball' and ent.get('sd') is not None and ent['sd'] <= MAX_FIT_SD else None
        x_s0 = fr[k0][s].get('posX') or 0
        dist = abs((fr[k0][o].get('posX') or 0) - x_s0)
        st0 = fr[k0][o].get('act_st_name') or ''
        situation = 'combo' if st0 in COMBO else 'blockstring' if st0 == 'DEF' else 'oki' if st0 in OKI else 'neutral'
        # how it ended
        contact_d = None
        if kc is not None:
            outcome = contact_kind(x['code'], fr[kc][o].get('act_st_name'))
            frames = kc - k0
            if outcome != 'clashed': contact_d = abs((fr[kc][o].get('posX') or 0) - x_s0)
        else:
            frames = fight_stop(fr, k0, ke) - k0   # the round's end stops the count (T-195)
            if flight:   # airborne when the estimated flight reached the defender
                cross = next((k for k in range(k0, ke + 1) if flight['offset'] + flight['speed'] * (k - k0) >= abs((fr[k][o].get('posX') or 0) - x_s0)), None)
                air = cross is not None and (fr[cross][o].get('act_st_name') in JUMP or (fr[cross][o].get('posY') or 0) > 0.05)
            else:
                air = any(fr[k][o].get('act_st_name') in JUMP for k in range(k0, ke + 1))
            outcome = 'jumped' if air else 'whiffed'
        # the defender's response: from the throwing move's start (the startup can be read) to contact / the end
        ks = k0
        while ks > 0 and k0 - ks < LEAD and fr[ks - 1][s].get('action_id') == own_aid and fr[ks - 1].get('round') == rnd: ks -= 1
        kend = min(kc if kc is not None else ke, k0 + REACT_MAX, kr_end)
        resp, kr = _response(fr, o, s, ks, kend, names, mname, starts.get(o, []))
        if kr is None and situation != 'neutral': resp = 'none'   # in hitstun / blockstun / knocked down: movement is pushback, not a choice
        gap = None
        if flight and kr is not None:
            t = max(0, kr - k0)
            gap = round(abs((fr[kr][o].get('posX') or 0) - x_s0) - (flight['offset'] + flight['speed'] * t), 3)
        late = kr is not None and fight_over(fr[kr])   # an action that only came after the round's end has no reaction time (T-195)
        nxt = _owner_next(fr, s, o, k0, min(kc if kc is not None else ke, k0 + 60, kr_end), names, mname, same_move, [j for j in starts.get(s, []) if j > k0])
        first, reward = _exchange(fr, k0, min(kr_end, k0 + WINDOW), s, o)
        ms = measured_speed(x)
        speed = ms if ms is not None else (ent.get('speed') if ent else None)
        rows.append(dict(game_id=rid, round=(rnd or 0) + 1, round_timer=fr[k0].get('round_timer'), owner=side_name[s], opponent=side_name[o],
                         move=label, action_id=x['master'], kind=kind, situation=situation, spawn_distance=round(dist, 3), frames=frames,
                         outcome=outcome, contact_code=x['code'] if kc is not None else None,
                         contact_distance=round(contact_d, 3) if contact_d is not None else None,
                         defender_action=resp, react_frames=(kr - k0) if kr is not None and not late else None, react_gap=None if late else gap, owner_next=nxt,
                         first_hit=first, reward=reward, speed=round(speed, 4) if speed is not None else None,
                         flight='measured' if ms is not None else ('estimated' if flight else None),
                         perfect_parry=perfect_parry(outcome, x['code']) if kc is not None else None,
                         **after.get(id(x), dict(block_adv=None, next_delay=None, trap_left=None))))
        if side_char[s] in NO_TRAP: rows[-1]['trap_left'] = None
    return rows


def short_rounds(d):
    """Rounds of this capture that ran out of projectile slots (T-197): their fireball counts are "at least". Up to
    capture_replay v3.9 only slots 1-16 were read, and the game uses each once a round, so a round that used slot 16 may have
    lost objects. None in a capture from v4.0 on (every slot is read; info.capture.top_slot)."""
    if 'top_slot' in ((d.get('info') or {}).get('capture') or {}): return 0
    at = {f.get('i'): f.get('round') for f in d.get('frames') or []}
    return len({at.get(q['frame']) for q in d.get('projectiles') or [] if q.get('slot') == OLD_TOP_SLOT
                and (q.get('fields') or {}).get('mActionId') not in (None, -1)} - {None})


def _fireballs(rows):
    return [r for r in rows if r['kind'] == 'fireball' and r['situation'] == 'neutral']


def metrics(rows, name, short=0):
    """set_stats / game_stats totals for one player: their fireballs (moving, not supers, thrown while the opponent was free)
    and the ones they faced. Pass only rows from games that had a projectile log. short: those games' short_rounds()."""
    fb = _fireballs(rows)
    mine = [r for r in fb if r['owner'] == name]
    faced = [r for r in fb if r['opponent'] == name]
    trap = [r['trap_left'] for r in mine if r.get('trap_left') is not None]
    return {'fireball_rounds_short': short,
            'fireball_trap_n': len(trap), 'fireball_trap_open': sum(v >= 1 for v in trap), 'fireball_trap_full': sum(v >= 8 for v in trap),
            'fireballs': len(mine),
            'fireball_hits': sum(r['outcome'] == 'hit' for r in mine),
            'fireball_blocked': sum(r['outcome'] == 'blocked' for r in mine),
            'fireball_parried': sum(r['outcome'] == 'parried' for r in mine),
            'fireball_perfect_parried': sum(bool(r.get('perfect_parry')) for r in mine),
            'fireball_jumped': sum(r['defender_action'] in FIREBALL_JUMPS for r in mine),
            'fireball_got_hit': sum(r['first_hit'] == 'opponent' for r in mine),
            'fireball_reward': sum(r['reward'] or 0 for r in mine),
            'fireballs_faced': len(faced),
            'fireballs_faced_hit': sum(r['outcome'] == 'hit' for r in faced),
            'fireballs_faced_jumped': sum(r['defender_action'] in FIREBALL_JUMPS for r in faced),
            'fireballs_faced_punished': sum(r['first_hit'] == 'opponent' for r in faced),
            'fireballs_faced_parried': sum(r['outcome'] == 'parried' for r in faced),
            'fireballs_faced_perfect_parried': sum(bool(r.get('perfect_parry')) for r in faced),
            'fireballs_faced_di': sum(r['defender_action'] == 'drive impact' for r in faced),
            'fireballs_faced_reward': -sum(r['reward'] or 0 for r in faced)}


KEYS = tuple(metrics([], None))


def db_row(k, x, pid):
    """The projectiles table row for analyzer row x in set k; pid maps the owner / opponent names to player IDs."""
    return (k, x['game_id'], x['round'], x['round_timer'], pid(x['owner']), pid(x['opponent']), x['move'], x['action_id'], x['kind'],
            x['situation'], x['spawn_distance'], x['frames'], x['outcome'], x['contact_code'], x['contact_distance'], x['defender_action'],
            x['react_frames'], x['react_gap'], x['owner_next'], x['first_hit'], x['reward'], x['speed'], x['flight'], x.get('perfect_parry'), x.get('block_adv'), x.get('next_delay'))


COLUMNS = 26
