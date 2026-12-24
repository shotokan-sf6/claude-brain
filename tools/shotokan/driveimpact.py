"""Drive Impact context and outcome, one row per Drive Impact (T-162; grilled and approved 2026-12-21, Q1-Q6).

Every Drive Impact a player starts gets one `drive_impact_events` row (facts, from the capture frames): why it was thrown
(context), the game state around it (flags kept apart from the context), what the opponent was doing and how long they had
been doing it (read or likely reaction), what came of it (outcome) and the net damage. The same pass counts the chances the
reads are scored against (poker-style: rate and net per chance against how often the opponent showed the action) and the
near-free chances (Q6). Distances stay in capture units (squares = units / 2), as everywhere in sf6.db. The patch is the
game's: join `games.patch` on replay_id.

  start        the first frame of the player's Drive Impact action (burnout._is_di: ATK_CTA, not the Drive Rush / Drive
               Reversal forms), live play.
  context      (Q1, the 'why'; first match wins)
                 combo                   the opponent in hitstun, held or stunned (hitstun, HOLD, the stun flag), or in a hit
                                         state while the player's combo counter runs (a juggle), on the start frame or the
                                         one before
                 answer to Drive Impact  the opponent already in their own Drive Impact
                 wake-up                 the opponent falling into a knockdown (a hit state, the combo over), knocked down or
                                         getting up (DOWN / GETUP) on the start frame or in the WAKE_GAP frames before
                 vs committed move       the opponent in the startup, active or recovery frames of a move (normal, special,
                                         super, throw), in the air (a jump), in a Drive Rush, a dash or a Drive Parry
                 cold read               none of these: the opponent standing, crouching, walking or blocking. `opp_action`
                                         'blocking' marks the ones thrown in the player's own pressure; the rest are the
                                         cold neutral Drive Impacts (the 'stop raw Drive Impact' target, Q4)
  state flags  (Q1: separate from the context) opp_burnout, opp_cornered (with opp_burnout = 0: the opponent cornered with
               Drive), own_cornered (own back to the corner; corner_time.cornered), own_drive / opp_drive (0-60,000; 10,000
               a bar), own_burnout, distance (units), all at the start frame (gamestate.state_at).
  read         (Q3) opp_action: the opponent's move (its label) or state (standing, crouching, walking forward / back,
               blocking, jump, dash, back dash, Drive Rush, Drive Parry, Drive Impact, getting up, in hitstun) on the start
               frame; opp_frames_in: frames since that action began (a move's later parts, _START > _END, count as the same
               action; a back dash is the capture state NOKI, BAS_DASH_B, T-162b). read_kind: 'combo' (context combo),
               'answer to Drive Impact', 'likely reaction' (vs a committed move, REACTION_FRAMES+ frames into it), else
               'read'. Never certain: a likely reaction is only the timing.
  outcome      (Q2; the first contact decides)
                 hit                     the Drive Impact hit, no stun
                 crumple                 it hit and stunned the opponent away from the wall: the hit's damage reaction
                                         is a crumple (victim_damage_info.actID in CRUMPLE_ACT), its punish-counter flag
                                         or the capture's stun flag; only when the capture logged no hit for it (a KO
                                         frame) STUN_MIN+ frames in hitstun (T-162b: a plain hit's actID 200 followed by
                                         a combo no longer reads as a crumple)
                 wall stun               it stunned the opponent within WALL_STUN units of the wall behind them, or the
                                         opponent shows a wall-splat reaction (WALL_ACT) before the player's next hit: a
                                         crumple at the wall, a plain hit that splats, or
                                         blocked and splatted (a blocked Drive Impact at the wall, or on a burnt-out
                                         opponent: the hit state while the Drive Impact still runs; the wall checked up
                                         to the frame the splat begins, after the block's pushback)
                 broke their armor       it hit the opponent through their own armor (their Drive Impact or an armored move)
                 armor broken            the player lost the armor exchange: hit (a multi-hit move, the opponent's Drive
                                         Impact, an invincible reversal) or thrown during the Drive Impact's startup and
                                         active frames (its own frame ARMOR_END or less; the frame before when the hit shows
                                         on the first frame out of it), or hit after the opponent's armor absorbed it
                 blocked and plus        blocked, the player free first (block_adv >= 0; e.g. a burnt-out opponent)
                 blocked                 blocked, the player minus, not punished
                 blocked and punished    blocked, then the opponent hit or threw the player before the player could act
                                         (up to PUNISH_GRACE frames after the player is free)
                 perfect parried         the opponent's perfect parry (the capture's ParryJust stat)
                 whiffed                 no contact (out of range, jumped, back dashed), punished or not (see net)
               block_adv: the opponent's first frame out of blockstun minus the player's first frame out of the Drive
               Impact (positive: the player is plus); contact_frames: frames from the start to the contact.
  net damage   permanent life lost (hp_recoverable_cap; white health counts only once cashed), the opponent's minus the
               player's, from the frame before the start:
                 net_di  to the Drive Impact's resolution: the first frame both players are free again (timeline.FREE_ST, no
                         hit- or blockstun, on the ground) after the contact, or after the Drive Impact ends when it whiffed.
                         A combo after a hit or a crumple is inside it.
                 net     net_di plus the next exchange (refinement 2, used for every outcome, so a blocked-and-plus or a
                         wall-stun Drive Impact gets the value of what followed): from the resolution until the next
                         neutral reset after a new exchange (a hit, blockstun, a hold or a knockdown, then both players free
                         on the ground NEUTRAL_DIST+ units apart for NEUTRAL_HOLD frames: timeline.py's reset) or
                         FOLLOW_SECS (3 s) after the resolution, whichever comes first; a combo or hold still running then is
                         followed to its end. dmg_dealt / dmg_taken are its two parts.
  near-free    (Q6, refinement 4) a chance per opponent burnout and per spell of the opponent cornered with 1 bar or less (not
               burnt out), while the player holds a bar and isn't burnt out; counted once each, left out when the window
               (frames of that state with the player holding a bar) is shorter than DI_STARTUP or the player was in hit- or
               blockstun for all of it. Taken: the player started a Drive Impact in it. near_free on a row names the
               chance it was taken in ('burnout' / 'cornered').
  poker chances (Q4) per class of the opponent's action, a chance is one run of it (one Drive Impact, Drive Rush, jump,
               attack string or knockdown) during which the player could have started a Drive Impact on at least one frame
               (live, 1+ bar, not burnt out, free on the ground); taken when the player started one during it (a knockdown:
               up to WAKE_GAP frames after it). Classes: drive_impact (answers), drive_rush, jump, move (normals, specials,
               supers, throws on the ground), wakeup. No range cut: a chance is the opponent showing the action, as in
               poker, not a sure punish. opp_shown on a row: how many chances of the row's class the player had faced in
               the set before it (earlier games included), so a read can be judged against how often the opponent had
               shown the action.

Counters per player and game (game_stats / set_stats; registry group Drive, public): dix_n, per context dix_<ctx>_n /
_hit (hit, crumple, wall stun, broke their armor) / _net, dix_cold_neutral_*, dix_read_* / dix_reaction_* (read_kind),
dix_opp_burnout, dinf_chances / dinf_taken (and _bo_ / _cn_ by kind), dic_<class>_chances / _taken / _net.

  facts_from_capture(path, loaded=None)   one game's {'dis': [...], 'chances': [...]} (sides 'p1' / 'p2'), no database
  store(con, set_key, extra_dirs, facts)  the ingest step 'driveimpact': rows + counters for the set
  backfill(db, only, workers)             every set from its captures (cli.py driveimpact backfill; backs up first)
  show(con, set_key)                      one set's Drive Impacts, for a review
  table(con, where, args)                 counts by context and outcome (non-excluded sets)

  py tools\\cli.py driveimpact backfill [--set KEY] [--workers N] | show SET_KEY | table [--player CFN|NAME] [--char C]
"""
import collections as C
import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from . import gamestate as G

BAR = 10000             # one Drive bar
DI_STARTUP = 26         # Drive Impact startup (every character); armor from frame 1
ARMOR_END = DI_STARTUP + 2   # the Drive Impact's own frame (capture action_frame, hitstop not counted) up to which a hit on the player broke
#                             the armor; a later hit (recovery) means it had missed, unless the hit was the opponent's Drive Impact
REACTION_FRAMES = 15    # Q3: 15+ frames into a committed move = likely reaction
WAKE_GAP = 8            # frames after the opponent's DOWN / GETUP that still count as their wake-up
STUN_MIN = 60           # frames in hitstun after a Drive Impact hit that read as a stun when the capture has no flag for it
STUN_WINDOW = 100       # frames after the contact within which a stun begins (burnout.DI_STUN_WINDOW)
WALL_STUN = 0.6         # units from the wall behind the opponent in the stun: a wall stun, else a crumple (burnout.WALL_SPLAT)
PUNISH_GRACE = 3        # frames after the player is free that a punish of a blocked Drive Impact may still land
CONTACT_MAX = 400       # capture frames after the start to look for the contact (freezes: a Drive Impact flash or armor hitstop can hold it 100+)
FOLLOW_SECS = 3
FOLLOW = 60 * FOLLOW_SECS   # refinement 2: the next exchange's window after the resolution
RUN_ON = 400            # a combo or hold still running at the window's end is followed this far
RESOLVE_MAX = 600       # frames after the contact to wait for both players to be free
NEUTRAL_DIST = 2.0      # timeline.NEUTRAL_DIST
NEUTRAL_HOLD = 15       # timeline.NEUTRAL_HOLD
GROUND_Y = 0.05

CONTEXTS = ('combo', 'answer to Drive Impact', 'wake-up', 'vs committed move', 'cold read')
CTX_KEY = {'combo': 'combo', 'answer to Drive Impact': 'answer', 'wake-up': 'wakeup', 'vs committed move': 'committed', 'cold read': 'cold'}
OUTCOMES = ('hit', 'crumple', 'wall stun', 'broke their armor', 'armor broken', 'blocked and plus', 'blocked',
            'blocked and punished', 'perfect parried', 'whiffed')
LANDED = frozenset({'hit', 'crumple', 'wall stun', 'broke their armor'})
READ_KINDS = ('combo', 'answer to Drive Impact', 'likely reaction', 'read')
CLASSES = ('drive_impact', 'drive_rush', 'jump', 'move', 'wakeup')
NEAR_FREE = ('burnout', 'cornered')

HELD_ST = {'DAMAGE', 'HOLD'}   # hit or held (T-162b: NOKI left out, it is the back dash, not a hit state)
BACKDASH_ST = 'NOKI'           # the back dash (BAS_DASH_B; wakeup.py, shared_core_turns)
CRUMPLE_ACT = frozenset({276, 280})   # victim_damage_info.actID of a Drive Impact hit that crumples (T-162b: 276 on punish
#                                       counters and armored hits, 280 only seen on armored hits; a plain hit is 200)
WALL_ACT = frozenset({284, 285, 286, 287, 291, 293, 294})   # the victim's wall-splat reactions (moveframes.REACTION: WALL_HIT_*,
#                                       WALL_DOWN_*, WALL_GROUND_FR, WALL_PIYO_*; the game's nBattle.ACT_ID)
DOWN_ST = {'DOWN', 'GETUP'}
FREE_ST = {'STD', 'STAND', 'SIT', 'SITD', 'WALK', 'DUCK_WALK', 'FOOTWORK', 'DASH', 'KDASH', 'DEF', 'STAND_TURN', 'SIT_TURN'}  # timeline.FREE_ST
MOVE_ST = {'ATCK', 'SPECIAL', 'SUPER', 'THROW', 'CATCH', 'ATCK_LAND'}
JUMP_ST = {'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'WJUMP', 'WSJUMP', 'TJUMP', 'FALL', 'JDEF'}   # shared_core_analyze.JUMP_STATES
RUSH_RAW = ('DRIVE_RUSH', 'ATK_CTA_RUSH', 'ATK_CTA_DASH')

COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'frame', 'player_id', 'opp_id', 'char', 'opp_char',
        'context', 'opp_action', 'opp_action_class', 'opp_frames_in', 'read_kind', 'opp_shown',
        'opp_burnout', 'opp_cornered', 'own_cornered', 'own_drive', 'opp_drive', 'own_burnout', 'distance', 'near_free',
        'outcome', 'contact_frames', 'block_adv', 'net_di', 'dmg_dealt', 'dmg_taken', 'net')
FACT_COLS = tuple(c for c in COLS if c not in ('set_key', 'replay_id', 'player_id', 'opp_id', 'char', 'opp_char', 'opp_shown'))

KEYS = (('dix_n', 'dix_opp_burnout') +
        tuple(f'dix_{k}_{x}' for k in list(CTX_KEY.values()) + ['cold_neutral', 'read', 'reaction'] for x in ('n', 'hit', 'net')) +
        ('dinf_chances', 'dinf_taken', 'dinf_bo_chances', 'dinf_bo_taken', 'dinf_cn_chances', 'dinf_cn_taken') +
        tuple(f'dic_{c}_{x}' for c in CLASSES for x in ('chances', 'taken', 'net')))


def _is_di(raw):
    return bool(raw) and raw.startswith('ATK_CTA') and not raw.startswith(('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'ATK_CTA_4'))


def _armored(char, label):
    """True when frame data gives the move armor from frame 1 (invuln.reversal_class 'armor'); None when unknown."""
    try:
        from . import invuln
        return invuln.reversal_class(char, label) == 'armor'
    except Exception:
        return None


def facts_from_capture(path, loaded=None):
    """One game's capture -> {'dis': [dict], 'chances': [dict]} (sides 'p1' / 'p2'). loaded: (d, char, names) when labelled."""
    import shared_core_analyze as A
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr = d['frames']
    if not fr: return {'dis': [], 'chances': []}
    n_ = len(fr)
    other = G.OTHER
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    raw = lambda s, k: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    lab = lambda s, k: A.pretty(raw(s, k), char[s]) if raw(s, k) else ''
    st = lambda s, k: fr[k][s].get('act_st_name')
    live = lambda k: fr[k].get('fight_st') == G.LIVE
    same_round = lambda a, b: fr[a].get('round') == fr[b].get('round')
    maxhp = G.max_hp(fr)

    # hits by attacker side: frame index -> the first hit logged there, armor absorbs flagged. A Drive Impact's count-0 hit
    # (2 frames before its count-1 hit) is kept: it is the contact frame (capture_combos skips it only to keep combos apart)
    hits = sorted((h for h in d.get('hits') or [] if fidx.get(h.get('frame')) is not None), key=lambda h: h['frame'])
    hit_at = {'p1': {}, 'p2': {}}
    for h in hits:
        if h.get('attacker') not in hit_at: continue
        k = fidx[h['frame']]
        hit_at[h['attacker']].setdefault(k, dict(h, _armor=A.is_armor_absorb(fr, fidx, h)))
    # perfect parries: the ParryJust stat going up (capture stats), by the parrying side
    perfect = {'p1': set(), 'p2': set()}
    prev = {'p1': {}, 'p2': {}}
    for s_ in d.get('stats') or []:
        p = s_.get('player')
        if p not in prev: continue
        for key, v in (s_.get('changed') or {}).items():
            old = prev[p].get(key)
            if key == 'ParryJust' and old is not None and v is not None and v > old and s_.get('frame') in fidx:
                perfect[p].add(fidx[s_['frame']])
            prev[p][key] = v

    def hit_raw(s, h):
        aid = h.get('attacker_action_id')
        return (mn.get(s) or {}).get('%04d' % aid, '') if aid is not None else ''

    def in_hit(s, k):
        p = fr[k][s]
        return (p.get('hitstun') or 0) > 0 or st(s, k) in HELD_ST

    def busy(s, k):
        p = fr[k][s]
        return in_hit(s, k) or (p.get('blockstun') or 0) > 0 or st(s, k) in DOWN_ST

    def free(s, k):
        p = fr[k][s]
        return st(s, k) in FREE_ST and not (p.get('hitstun') or 0) and not (p.get('blockstun') or 0) and (p.get('posY') or 0) <= GROUND_Y

    def airborne(s, k):
        return st(s, k) in JUMP_ST or ((fr[k][s].get('posY') or 0) > GROUND_Y and not in_hit(s, k) and st(s, k) not in DOWN_ST)

    def cls_at(s, k):
        """The poker class of side s's action at k (None: no class)."""
        r = raw(s, k)
        if in_hit(s, k): return None
        if _is_di(r): return 'drive_impact'
        if r.startswith(RUSH_RAW): return 'drive_rush'
        if st(s, k) in DOWN_ST: return 'wakeup'
        if st(s, k) == BACKDASH_ST: return None
        if airborne(s, k): return 'jump'
        if st(s, k) in MOVE_ST: return 'move'
        return None

    def action_word(s, k):
        """The opponent's action on frame k, in words (a move's label, else the state)."""
        r, sn = raw(s, k), st(s, k)
        if in_hit(s, k): return 'in hitstun'
        if _is_di(r): return 'Drive Impact'
        if r.startswith(RUSH_RAW): return 'Drive Rush'
        if sn == 'PARRY' or r.startswith('DPA'): return 'Drive Parry'
        if sn in DOWN_ST: return 'getting up'
        if (fr[k][s].get('blockstun') or 0) > 0 or sn == 'DEF': return 'blocking'
        if sn == BACKDASH_ST: return 'back dash'
        if sn in MOVE_ST: return lab(s, k) or 'move'
        if airborne(s, k): return 'jump'
        if sn in ('DASH', 'KDASH'): return 'back dash' if 'DASH_B' in r or 'BACK' in r else 'dash'
        if sn in ('WALK', 'DUCK_WALK'): return 'walking back' if 'BACKWARD' in r else 'walking forward'
        if sn in ('SIT', 'SITD', 'SIT_TURN'): return 'crouching'
        return 'standing'

    def action_class(s, k):
        """The opponent's action class at k for the row: a poker class, else parry / dash / walk / still / blocking / hitstun."""
        c = cls_at(s, k)
        if c: return c
        w = action_word(s, k)
        return {'Drive Parry': 'parry', 'dash': 'dash', 'back dash': 'dash', 'walking forward': 'walk', 'walking back': 'walk',
                'blocking': 'blocking', 'in hitstun': 'hitstun', 'getting up': 'wakeup'}.get(w, 'still')

    def action_start(s, k):
        """First frame of side s's current action (a move's later parts and a held state count as one action)."""
        c0, w0, r0 = cls_at(s, k), action_word(s, k), raw(s, k)
        j = k
        while j > 0 and same_round(j - 1, k) and live(j - 1):
            c1, w1, r1 = cls_at(s, j - 1), action_word(s, j - 1), raw(s, j - 1)
            if c0 == 'move':
                if fr[j][s].get('use_start'): break   # the same move done again starts here (T-214)
                if c1 != 'move' or not (r1 == r0 or A.move_family(r1) == A.move_family(r0) or A._same_move(r1, r0)): break
            elif c0 in ('drive_impact', 'drive_rush', 'jump', 'wakeup'):
                if c1 != c0: break
            elif w1 != w0:
                break
            r0 = r1
            j -= 1
        return j

    def cap(s, k):
        p = fr[k][s]
        hp = p.get('hp') or 0
        c = p.get('hp_recoverable_cap')
        return max(hp, c) if c is not None else hp

    def round_end(k):
        e = k
        while e + 1 < n_ and same_round(e + 1, k): e += 1
        return e

    def resolve(k0, rend):
        """First frame at or after k0 when both players are free (the Drive Impact's exchange is over)."""
        for f in range(k0, min(rend, k0 + RESOLVE_MAX) + 1):
            if free('p1', f) and free('p2', f): return f
        return min(rend, k0 + RESOLVE_MAX)

    def follow_end(r, rend):
        """End of the next exchange after the resolution r: the next neutral reset after a new exchange, or FOLLOW frames,
        then run on while a combo or hold is still going."""
        exchange, calm, end = False, 0, min(rend, r + FOLLOW)
        for f in range(r, min(rend, r + FOLLOW) + 1):
            if busy('p1', f) or busy('p2', f): exchange, calm = True, 0; continue
            apart = abs((fr[f]['p1'].get('posX') or 0) - (fr[f]['p2'].get('posX') or 0)) >= NEUTRAL_DIST
            if exchange and free('p1', f) and free('p2', f) and apart:
                calm += 1
                if calm >= NEUTRAL_HOLD: end = f; break
            else:
                calm = 0
        lim = min(rend, end + RUN_ON)
        while end < lim and (in_hit('p1', end + 1) or in_hit('p2', end + 1)):
            end += 1
        return end

    def stunned(o, c, blocked, until):
        """The opponent stunned by the Drive Impact that made contact at c (crumple / wall splat)."""
        win = [x for x in range(c, min(n_, c + STUN_WINDOW)) if same_round(x, c)]
        if 'dizzy' in fr[c][o] and any(fr[x][o].get('dizzy') and not fr[x - 1][o].get('dizzy') for x in win if x > 0):
            return True
        if blocked:   # older captures: a guard crush (blockstun, then a hit state while the Drive Impact still runs)
            return any(in_hit(o, x) for x in win if x <= until)
        h = hit_at[G.OTHER[o]].get(c)
        if h and ((h.get('victim_counter') or {}).get('fw')):
            return True
        act = (h.get('victim_damage_info') or {}).get('actID') if h else None
        if act in CRUMPLE_ACT:
            return True
        run = 0
        for x in win:
            if st(o, x) in DOWN_ST: return False
            if not in_hit(o, x): break
            run += 1
        if act is not None:   # the capture says how the hit landed and it isn't a crumple: a stun only as a wall splat (a
            return splat(o, c) or (run >= STUN_MIN and stun_kind(o, c) == 'wall stun')   # plain hit + a combo stays a hit, T-162b)
        return run >= STUN_MIN

    def splat(o, c):
        """The victim's wall-splat reaction (WALL_ACT, in a hit state) after the contact at c, before the player's next hit
        that isn't the Drive Impact's own (T-162b: a hit that carries them into the wall later than 30 frames read as a crumple)."""
        for x in range(c, min(n_, c + STUN_WINDOW)):
            if not same_round(x, c): break
            h = hit_at[other[o]].get(x)
            if x > c and h and not _is_di(hit_raw(other[o], h)): break
            V = fr[x][o]
            if st(o, x) in HELD_ST and V.get('raw_action_id', V.get('action_id')) in WALL_ACT: return True
        return False

    def stun_kind(o, c, blocked=False):
        hi = c + 30
        if blocked:   # a blocked Drive Impact pushes the opponent back first: up to the frame the splat begins (T-162b)
            hi = max(hi, next((x for x in range(c, min(n_, c + STUN_WINDOW)) if in_hit(o, x)), c) + 1)
        near = min(G.back_wall(fr[x][o], fr[x][other[o]]) for x in range(c, min(n_, hi)) if same_round(x, c))
        return 'wall stun' if near <= WALL_STUN or splat(o, c) else 'crumple'

    def able(s, k):
        p = fr[k][s]
        return (live(k) and (p.get('drive') or 0) >= BAR and not p.get('burnout') and free(s, k))

    # ---- Drive Impact starts
    starts = {'p1': [], 'p2': []}
    for s in ('p1', 'p2'):
        for k in range(1, n_):
            if live(k) and _is_di(raw(s, k)) and not (_is_di(raw(s, k - 1)) and same_round(k - 1, k)):
                starts[s].append(k)

    dis = []
    for s in ('p1', 'p2'):
        o = other[s]
        for k in starts[s]:
            rend = round_end(k)
            gs = G.state_at(fr, k, maxhp)
            me, op = gs[s], gs[o]
            # context
            ocls = cls_at(o, k)
            # in a combo: hitstun, held or stunned, or in a hit state while the player's combo counter still runs (a juggle:
            # the capture shows DAMAGE with hitstun 0 in the air)
            stun_now = any((fr[j][o].get('hitstun') or 0) > 0 or st(o, j) == 'HOLD' or fr[j][o].get('dizzy') or
                           (st(o, j) in HELD_ST and (fr[j][s].get('combo_count') or 0) > 0) for j in (k - 1, k))
            falling = st(o, k) in HELD_ST and not stun_now   # a hit state with the combo over: falling into a knockdown
            if stun_now:
                ctx = 'combo'
            elif ocls == 'drive_impact':
                ctx = 'answer to Drive Impact'
            elif falling or any(st(o, j) in DOWN_ST for j in range(max(0, k - WAKE_GAP), k + 1) if same_round(j, k)):
                ctx = 'wake-up'
            elif ocls in ('drive_rush', 'jump', 'move') or st(o, k) in ('PARRY', 'DASH', 'KDASH', BACKDASH_ST) or raw(o, k).startswith('DPA'):
                ctx = 'vs committed move'
            else:
                ctx = 'cold read'
            word = action_word(o, k)
            acls = action_class(o, k) if ctx != 'wake-up' else 'wakeup'
            frames_in = k - action_start(o, k)
            if ctx == 'combo': rk = 'combo'
            elif ctx == 'answer to Drive Impact': rk = 'answer to Drive Impact'
            elif ctx == 'vs committed move' and frames_in >= REACTION_FRAMES: rk = 'likely reaction'
            else: rk = 'read'
            # outcome: the first contact
            outcome, contact, adv, last, absorbed, af_last = 'whiffed', None, None, k, False, 0

            def di_frame(j):   # the Drive Impact's own frame: action_frame (frozen in hitstop), else frames since the start
                af = fr[j][s].get('action_frame')
                return af if af is not None and _is_di(raw(s, j)) else j - k
            for j in range(k + 1, min(rend, k + CONTACT_MAX) + 1):
                last = j
                in_di = _is_di(raw(s, j))
                if in_di: af_last = di_frame(j)
                if j in perfect[o] or (j - 1) in perfect[o]:
                    outcome, contact = 'perfect parried', j; break
                ho = hit_at[o].get(j)
                if (ho and not ho['_armor']) or st(s, j) == 'HOLD':
                    by_di = bool(ho) and _is_di(hit_raw(o, ho))
                    # the Drive Impact's own frame when it was hit: the hit or the hold can show on the first frame out of it
                    af_hit = di_frame(j) if in_di else af_last + 1
                    outcome, contact = ('armor broken' if by_di or absorbed or af_hit <= ARMOR_END else 'whiffed'), j; break
                hs = hit_at[s].get(j)
                if hs and hs['_armor'] and _is_di(hit_raw(s, hs)):
                    absorbed = True   # the opponent's armor took the Drive Impact; what follows decides
                # the Drive Impact's hit, or (no hit logged, e.g. on a KO frame) the opponent newly put in hitstun once it is active
                landed = (hs and not hs['_armor'] and _is_di(hit_raw(s, hs))) or (
                    not hs and in_di and di_frame(j) >= DI_STARTUP - 4 and in_hit(o, j) and not in_hit(o, j - 1))
                if landed:
                    contact = j
                    jj = j - 1   # the opponent's own action before the hit put them in hitstun
                    while jj > k and in_hit(o, jj): jj -= 1
                    if _is_di(raw(o, jj)) or _is_di(raw(o, j)) or (st(o, jj) in MOVE_ST and _armored(char[o], lab(o, jj))):
                        outcome = 'broke their armor'
                    elif stunned(o, j, False, j):
                        outcome = stun_kind(o, j)
                    else:
                        outcome = 'hit'
                    break
                if (di_frame(j) >= DI_STARTUP - 4 and (fr[j][o].get('blockstun') or 0) > (fr[j - 1][o].get('blockstun') or 0)
                        and st(o, j) != 'DAMAGE'):   # new blockstun from the Drive Impact (not the player's earlier string)
                    contact = j
                    pf = next((f for f in range(j, min(rend, j + RESOLVE_MAX) + 1) if not _is_di(raw(s, f))), rend)
                    if stunned(o, j, True, pf):
                        outcome = stun_kind(o, j, blocked=True); break
                    of = next((f for f in range(j, min(rend, j + RESOLVE_MAX) + 1) if not (fr[f][o].get('blockstun') or 0)), rend)
                    adv = of - pf
                    punished = any((hit_at[o].get(f) and not hit_at[o][f]['_armor']) or st(s, f) == 'HOLD'
                                   for f in range(j + 1, min(rend, pf + PUNISH_GRACE) + 1))
                    outcome = 'blocked and punished' if punished else ('blocked and plus' if adv >= 0 else 'blocked')
                    break
                if not in_di:
                    break
            # net damage
            k0 = max(0, k - 1)
            r = resolve(contact if contact is not None else last, rend)
            e = follow_end(r, rend)
            net_di = (cap(o, k0) - cap(o, r)) - (cap(s, k0) - cap(s, r))
            dealt, taken = cap(o, k0) - cap(o, e), cap(s, k0) - cap(s, e)
            dis.append(dict(side=s, frame_idx=k, round=gs['round'], round_timer=gs['timer'], frame=gs['frame'],
                            context=ctx, opp_action=word, opp_action_class=acls, opp_frames_in=frames_in, read_kind=rk,
                            opp_burnout=op['burnout'], opp_cornered=op['cornered'], own_cornered=me['cornered'],
                            own_drive=me['drive'], opp_drive=op['drive'], own_burnout=me['burnout'], distance=gs['dist'],
                            near_free=None, outcome=outcome, contact_frames=(contact - k) if contact is not None else None,
                            block_adv=adv, net_di=net_di, dmg_dealt=max(0, dealt), dmg_taken=max(0, taken), net=dealt - taken))
    by_start = {(x['side'], x['frame_idx']): x for x in dis}

    # ---- chances: poker classes and near-free states
    chances = []
    for s in ('p1', 'p2'):
        o = other[s]
        mine = set(starts[s])
        # poker: runs of the opponent's action class
        k = 0
        while k < n_:
            c = cls_at(o, k) if live(k) else None
            if not c:
                k += 1; continue
            j = k
            while j + 1 < n_ and same_round(j + 1, k) and live(j + 1) and cls_at(o, j + 1) == c: j += 1
            hi, lo = j + (WAKE_GAP if c == 'wakeup' else 0), k
            if c == 'wakeup':   # the fall into the knockdown belongs to it (a Drive Impact started then is a wake-up one)
                while lo > 0 and same_round(lo - 1, k) and st(o, lo - 1) in HELD_ST and not (fr[lo - 1][o].get('hitstun') or 0): lo -= 1
            span = [x for x in range(lo, min(n_ - 1, hi) + 1) if same_round(x, k)]
            took = [x for x in span if x in mine]
            if took or any(able(s, x) for x in span):
                net = sum(by_start[(s, x)]['net'] for x in took)
                chances.append(dict(side=s, cls=c, frame_idx=k, end_idx=span[-1], frame=fr[k].get('i', k), taken=int(bool(took)), net=net))
            k = j + 1
        # near-free (Q6): opponent burnt out, or cornered at 1 bar or less (not burnt out); the player holding a bar
        def nf_state(x):
            if not live(x): return None
            p = fr[x][o]
            if p.get('burnout'): return 'burnout'
            if (p.get('drive') or 0) <= BAR and G.cornered(p, fr[x][s]): return 'cornered'
            return None
        k = 0
        while k < n_:
            v = nf_state(k)
            if not v:
                k += 1; continue
            j = k
            while j + 1 < n_ and same_round(j + 1, k) and nf_state(j + 1) == v: j += 1
            window = [x for x in range(k, j + 1) if (fr[x][s].get('drive') or 0) >= BAR and not fr[x][s].get('burnout')]
            took = [x for x in range(k, j + 1) if x in mine]
            ok = len(window) >= DI_STARTUP and any(not (fr[x][s].get('hitstun') or 0) and not (fr[x][s].get('blockstun') or 0) for x in window)
            if ok or took:
                chances.append(dict(side=s, cls='nf_' + v, frame_idx=k, end_idx=j, frame=fr[k].get('i', k), taken=int(bool(took)),
                                    net=sum(by_start[(s, x)]['net'] for x in took)))
                for x in took:
                    by_start[(s, x)]['near_free'] = v
            k = j + 1
    for x in dis:
        x['chance_cls'] = x['opp_action_class'] if x['opp_action_class'] in CLASSES and x['context'] != 'combo' else None
    return {'dis': sorted(dis, key=lambda x: x['frame_idx']), 'chances': sorted(chances, key=lambda x: x['frame_idx'])}


# ---------------------------------------------------------------- counters

def counters(rows, chances):
    """{(replay_id, player_id): {KEYS counter: value}} from the rows and the chances (dicts with replay_id / player_id)."""
    out = {}
    get = lambda r: out.setdefault((r['replay_id'], r['player_id']), dict.fromkeys(KEYS, 0))
    for r in rows:
        m = get(r)
        landed = int(r['outcome'] in LANDED)
        m['dix_n'] += 1
        m['dix_opp_burnout'] += r['opp_burnout'] or 0
        groups = [CTX_KEY[r['context']]]
        if r['context'] == 'cold read' and r['opp_action'] != 'blocking': groups.append('cold_neutral')
        if r['read_kind'] == 'read': groups.append('read')
        if r['read_kind'] == 'likely reaction': groups.append('reaction')
        for g in groups:
            m[f'dix_{g}_n'] += 1; m[f'dix_{g}_hit'] += landed; m[f'dix_{g}_net'] += r['net'] or 0
    for c in chances:
        m = get(c)
        if c['cls'].startswith('nf_'):
            kind = 'bo' if c['cls'] == 'nf_burnout' else 'cn'
            m['dinf_chances'] += 1; m['dinf_taken'] += c['taken']
            m[f'dinf_{kind}_chances'] += 1; m[f'dinf_{kind}_taken'] += c['taken']
        else:
            m[f"dic_{c['cls']}_chances"] += 1; m[f"dic_{c['cls']}_taken"] += c['taken']; m[f"dic_{c['cls']}_net"] += c['net']
    return out


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games '
                       'WHERE set_key = ? ORDER BY game_no', (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def build_rows(set_key, games):
    """games: [(replay_id, {'p1': pid, 'p2': pid}, {'p1': char, 'p2': char}, facts)] in game order ->
    (rows, chances) with ids; opp_shown counts the chances of the row's class the player faced earlier in the set."""
    rows, chances = [], []
    seen = C.Counter()   # (player_id, class) -> chances so far in the set
    for rid, pid, chs, f in games:
        f = f or {'dis': [], 'chances': []}
        # a chance counts as shown before a Drive Impact once it is over (its last frame before the Drive Impact's first), so
        # the chance the Drive Impact was taken in is not part of its own evidence
        evs = [('c', x.get('end_idx', x['frame_idx']), x) for x in f['chances'] if not x['cls'].startswith('nf_')] +               [('d', x['frame_idx'], x) for x in f['dis']]
        for kind, _, x in sorted(evs, key=lambda e: (e[1], e[0] == 'c')):
            s = x['side']
            if kind == 'c':
                seen[(pid[s], x['cls'])] += 1
                continue
            r = {c: x.get(c) for c in FACT_COLS}
            r.update(set_key=set_key, replay_id=rid, player_id=pid[s], opp_id=pid[G.OTHER[s]], char=chs[s], opp_char=chs[G.OTHER[s]],
                     opp_shown=seen[(pid[s], x['chance_cls'])] if x.get('chance_cls') else None)
            rows.append(r)
        for x in f['chances']:
            chances.append(dict(x, replay_id=rid, player_id=pid[x['side']]))
    return rows, chances


def _write(con, set_key, rows, chances, charof):
    con.execute('DELETE FROM drive_impact_events WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO drive_impact_events ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r.get(c) for c in COLS) for r in rows])
    per_game = counters(rows, chances)
    for key in charof:
        per_game.setdefault(key, dict.fromkeys(KEYS, 0))
    tot = C.defaultdict(lambda: C.defaultdict(float))
    q = ','.join('?' * len(KEYS))
    for (rid, p), m in per_game.items():
        con.execute(f'DELETE FROM game_stats WHERE replay_id = ? AND player_id = ? AND metric IN ({q})', (rid, p, *KEYS))
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, charof.get((rid, p)), k, v) for k, v in m.items()])
        for k, v in m.items(): tot[p][k] += v
    for p in {p for (_, p) in charof}:
        con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({q})', (set_key, p, *KEYS))
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, round(tot[p].get(k, 0), 3)) for k in KEYS])


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: read the set's captures, write drive_impact_events + counters. Returns the rows."""
    games, charof = [], {}
    for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, set_key):
        charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        if facts is not None and rid in facts:
            f = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: continue
            f = facts_from_capture(path)
        games.append((rid, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2}, f))
    rows, chances = build_rows(set_key, games)
    _write(con, set_key, rows, chances, charof)
    return rows


# ---------------------------------------------------------------- backfill (every set, from the captures)

def _job(args):
    rid, path = args
    try:
        return rid, facts_from_capture(path), None
    except Exception as e:
        return rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False, limit=None):
    """Fill drive_impact_events and the dix_* / dinf_* / dic_* counters for every set (or one) from the captures, without a
    re-ingest. Back up first. Sets are written as their games come back (jobs in set order), one set in memory."""
    import sqlite3, time
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    t0 = time.time()
    con = sqlite3.connect(db); con.execute('PRAGMA foreign_keys = ON'); STORE.ensure(con, db)
    q = 'SELECT set_key, replay_id, capture_file FROM games' + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no'
    jobs, sets_of, miss = [], C.OrderedDict(), 0
    for sk, rid, cap in con.execute(q, (only,) if only else ()).fetchall():
        if limit and len(sets_of) >= limit and sk not in sets_of: break
        p = _capture_path(rid, cap)
        sets_of.setdefault(sk, [])
        if p: jobs.append((rid, p)); sets_of[sk].append(rid)
        else: miss += 1
    order = [sk for sk, rids in sets_of.items() if rids]
    need = {sk: set(rids) for sk, rids in sets_of.items() if rids}
    buf, n_sets, rows, done = {}, 0, 0, 0
    nxt = 0
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for rid, f, err in ex.map(_job, jobs, chunksize=4):
            done += 1
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; f = None
            buf[rid] = f
            while nxt < len(order) and need[order[nxt]] <= set(buf):
                sk = order[nxt]
                rows += len(store(con, sk, facts={r: buf.pop(r) for r in need[sk] if buf.get(r) is not None} or {}))
                for r in need[sk]: buf.pop(r, None)
                n_sets += 1; nxt += 1
                if n_sets % 200 == 0: con.commit()
                _chunk(con)
            if not quiet and done % 500 == 0: print(f'{done}/{len(jobs)} captures read', flush=True)
    con.commit(); con.close()
    return dict(sets=n_sets, games=done, rows=rows, skipped=miss, secs=round(time.time() - t0, 1))


# ---------------------------------------------------------------- reading it back

def _row_dicts(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join('e.' + c for c in COLS)} FROM drive_impact_events e {where}", args)
    return [dict(zip(COLS, r)) for r in cur]


def show(con, set_key):
    """Text: one set's Drive Impacts in played order, distances in squares."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    rows = sorted(_row_dicts(con, 'WHERE e.set_key = ?', (sk,)), key=lambda r: (gno.get(r['replay_id']) or 0, r['frame']))
    if not rows: return f'{sk}: no Drive Impacts'
    L = [f'{sk}: {len(rows)} Drive Impacts']
    for r in rows:
        flags = [f for f, on in (('opponent burnt out', r['opp_burnout']), ('opponent cornered', r['opp_cornered']),
                                 ('own back to the corner', r['own_cornered'])) if on]
        adv = '' if r['block_adv'] is None else f" ({r['block_adv']:+d})"
        shown = '' if r['opp_shown'] is None else f", shown {r['opp_shown']}x before"
        L.append(f"  G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {names.get(r['player_id'])}: {r['context']} "
                 f"({r['read_kind']}; opponent {r['opp_action']}, {r['opp_frames_in']}f in{shown}) -> {r['outcome']}{adv}, "
                 f"net {r['net']:+d} (Drive Impact {r['net_di']:+d}); "
                 f"Drive {r['own_drive'] / BAR:.1f} vs {r['opp_drive'] / BAR:.1f}, {r['distance'] / 2:.1f} sq"
                 + (f"; {', '.join(flags)}" if flags else '') + (f"; near-free ({r['near_free']})" if r['near_free'] else ''))
    return '\n'.join(L)


def table(con, where='', args=()):
    """Text: Drive Impacts by context and outcome, with the hit rate and net per Drive Impact (non-excluded sets)."""
    rows = con.execute(f"""SELECT e.context, e.outcome, COUNT(*), SUM(e.net) FROM drive_impact_events e JOIN sets s USING (set_key)
                           WHERE (s.excluded IS NULL OR s.excluded = '') {where} GROUP BY 1, 2""", args).fetchall()
    by = C.defaultdict(dict)
    for ctx, out, n, net in rows: by[ctx][out] = (n, net or 0)
    tot = sum(n for d in by.values() for n, _ in d.values()) or 1
    L = [f"Drive Impacts by context ({tot:,}): n, share, landed % (hit, crumple, wall stun, broke their armor), net per Drive Impact",
         f"  {'context':<24}{'n':>7}{'share':>8}{'landed':>8}{'net':>7}  outcomes"]
    for ctx in CONTEXTS:
        d = by.get(ctx, {})
        n = sum(v[0] for v in d.values())
        if not n: continue
        landed = sum(v[0] for o, v in d.items() if o in LANDED)
        net = sum(v[1] for v in d.values())
        outs = ', '.join(f'{o} {d[o][0]}' for o in OUTCOMES if o in d)
        L.append(f"  {ctx:<24}{n:>7,}{100 * n / tot:>7.1f}%{100 * landed / n:>7.1f}%{net / n:>+7.0f}  {outs}")
    return '\n'.join(L)
