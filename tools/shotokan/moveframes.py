r"""Our own move property / frame data reference, measured from the captures (T-114 Phase 1, shog 2026-12-17; T-117 folded in).

Every value is keyed by the game's action id (F1 / Q1: shared_core_analyze.label_capture stamps raw_action_id before its
OD / strength passes remap the ids), never by the analyzer's label, so the label bugs (T-109 / T-112 / T-117) can't reach
it. One move = one root id (the id the player started with a button) plus the parts that follow it by themselves (the chain).

Per capture (facts_from_capture), each side's move instances:
  instance   a root id starts (an attack the player chose: shared_core_analyze.is_move, not a Drive Rush / dash, not while
             held or hit) and runs through its parts until the next action is not a part
  part       (the chain, Q4) the next id starts with no new attack button pressed since the root started, the side not hit
             or held, and either the move hasn't let go yet (action_frame < margin_frame) or the names are the same move
             (shared_core_analyze._same_move / move_family / the same label; a throw attempt NGS into its throw NGA). A press
             in between makes the next id a new move (a cancel, a chain, a target combo, a follow-up)
  rel        action frames from the root's first frame to a frame of the instance, across parts (action_frame stops during
             hitstop, so rel is hitstop-free)
  total      rel at the let-go point: the first frame where a part with its own let-go (margin_frame < end_frame) reaches
             action_frame == margin_frame (study: margin_frame = startup + active + recovery - 1, 94% equal to the wiki);
             when the instance ends first (cancelled, hit), the part's declared margin when it has its own let-go, else unknown
  contacts   the defender's blockstun rising (block; 'parry' while in PARRY), a hit row by this side (hit), the defender
             grabbed (HOLD rising: grab). A projectile's contact (shared_core_projectiles.instances, kc +-1) is never the
             owner's move's contact. startup = rel + 1 at the first contact
  advantage  (the study's formula, F8) stun - (total - rel) at the instance's last contact (multi-hit moves: the last hit
             decides), normalised to the first active frame: adv0 = adv - (rel_first - startup_rel). On block the blockstun at
             its rising frame; on hit victim_hit HitStun (or the victim's own hitstun when larger: the Drive Rush +4), only for a combo's first hit on a grounded opponent that stays
             grounded and isn't knocked down, in captures with the counter flags (v3.6+: clean / counter hit / punish counter)
  state      (Q5) 'dr' when the root started straight out of a Drive Rush (+4 on hit and block), 'burnout' when the defender
             was burnt out at a block (+4 blockstun), both, else 'normal'. Only 'normal' is the move's value; the others are
             their own measured cases. Values in the normal state whose stun differs from the mode have no known cause and
             only lower the agreement (never published as a range)
  start      the Classic input vote (actionids.vote_tag), the motion vote (directions before the start, Classic), the 2-bar
             Drive drain (specials), the control type; Modern starts never vote (T-117)
  other      Drive damage / gain and super gain on block (gauge deltas at the contacts) and on hit (FocusTgt / FocusOwn /
             SuperOwn / SuperTgt of the first hit), hitstop (attacker on block, HitStopTarget on hit), damage (the whole move's
             DmgValue sum as a combo's first move; its first hit apart), the next hit's damage after it (starter scaling), the projectile spawn
             frame (Q6: startup of a projectile move), the cancel the player used after a contact, the chain parts
  knockdown  from the knockdowns table (safejump step: kd_adv per kd_kind) joined on the knockdown hit's frame, at store
  T-128 (shog 2026-12-18) adds four kinds: run (total of a whiff / contact that reached its let-go, not cancelled first:
             the whiff value of X(Y)), sp (specials and supers: outcome|state|adv|rel_first|stun|meaty|distance at the start,
             units; meaty = the defender was still down after the move started), air (air normals: outcome|state|adv|
             rel_first, the advantage from the landing: contact + hitstop + stun minus the landing's let-go) and fx (a fresh
             first hit on a standing opponent: clean / ch / pc | crumple, wall splat, spin, launch, knockdown or ground, from
             the victim's reaction animation ids, REACTION)

The normal value (T-128): block_adv / hit_adv come only from clean samples on the first active frame (first contact rel ==
startup - 1) in the normal state; meaty (later active frame), counter hit, punish counter, Drive Rush and burnt-out samples
never stand in for it, and under 3 such samples the field is 'few samples' (value None when there are none). Other states
by formula (state_value: counter hit +2 / punish counter +4 on hit, Drive Rush +4 on block and hit, added up; + (k - 1) on
active frame k); the measured ch / pc / Drive Rush values and the hit effects stay internal (INTERNAL_FIELDS) as the
formula's check (formula_report -> history\frames-formula.txt). Air normals: a range, varies 'height'. Specials whose clean,
same-stun samples spread over more than 2 frames: the median and the best case, varies 'spacing', with a fit against the
distance (internal). Active frames from the meaty spread (active_field: the contact offsets that keep the normal value),
recovery = total - startup - active + 1 on contact and on whiff; the best meaty (normal + active - 1) is stored, never
published (shog, M1). Damage (T-130): only the normal damage is published; counter hit and punish counter damage come by
the damage formula (damage_state_value: the move's first hit x 1.2, DAMAGE_FORMULA_NOTE), the measured damage_ch /
damage_pc and the punish counter's Drive damage stay internal, and formula_report lists the moves that break it.

Per set: table move_obs, one row per (set, player, character, root id) with the counts as JSON (`store`, the ingest step
'moveframes' after 'rekka', inside its savepoint; `backfill` from the captures, like rekka.py). Per patch: `build` rolls
move_obs up per (patch, character, root id) into table move_frames (one row per field) and writes
tools\frame_data\move_frames.json (ours; ships) and tools\frame_data\action_ids.json (the id map; the analyzer reads it).

Thresholds (F3): a constant is 'few samples' with n < 3 or under 80% agreement; a distance with n < 30. Carry-forward (F4):
a field the patch has under 3 agreeing samples for keeps the older patch's value, marked carried (from that patch); a move the
patch notes changed (frame_data\patch_moves_<patch>.json, hand-checked, Q9) is marked changed until re-measured. Publish gate
(P4): `check` compares each field with the wiki values in the local frame_data and FAT (internal, F9) and a field with a
cross-check exports only when 85%+ of the compared moves agree; the report goes to history\frames-check.txt.

  facts_from_capture(path, loaded=None)   one game -> {'p1' / 'p2': {char, control, moves: {root: {name, obs}}, hit_roots}}
  store(con, set_key, extra_dirs, facts)  the ingest step 'moveframes' -> move_obs rows
  backfill(db, only, workers)             every set from the captures (cli.py frames backfill)
  build(con, ...)                         move_frames + move_frames.json + action_ids.json (cli.py frames build)
  check(export, fat=None)                 the wiki / FAT agreement report (cli.py frames check)
  show(export, char)                      a character's rows as text (cli.py frames show)
"""
import collections as C
import json, os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

OTHER = {'p1': 'p2', 'p2': 'p1'}
VERSION = 1
FRAME_DATA = os.path.join(TOOLS, 'frame_data')
EXPORT = 'move_frames.json'
ID_MAP = 'action_ids.json'
PATCH_MOVES = 'patch_moves_{patch}.json'

MIN_N = 3            # F3: constants with fewer samples are 'few samples'
MIN_AGREE = 0.8      # F3: constants under this agreement are 'few samples'
MIN_N_DIST = 30      # F3: distances with fewer contacts are 'few samples'
SPREAD = 2           # T-128: a special whose clean, same-stun samples spread over more frames varies with spacing
SPACING_R2 = 0.4     # T-128: ... and only when advantage rises with the distance at least this cleanly (least squares r2)
ACTIVE_COVER = 3     # T-128: active frames need this many samples on every later active frame ...
ACTIVE_LATE = 10     # ... and this many on later frames in all, else 'few samples'
CARRY_N = 3          # F4: agreeing samples a new patch needs before its own value replaces the carried one
PUBLISH_AGREE = 0.85  # P4: a field with a cross-check exports when this share of compared moves agrees
REFERENCE_PATCH = '20261013'   # the patch the local wiki / FAT copies describe (pulled 2026-11 / FAT file 2026-10-22): the check compares it

HIT_ST = {'DAMAGE', 'HOLD'}
DOWN_ST = {'DOWN', 'NOKI', 'GETUP', 'UKEMI', 'SLEEP'}
MOVEMENT = re.compile(r'^(ATK_CTA_RUSH|DRIVE_RUSH|ATK_CTA_DASH|BAS_|DPA)')
DRIVE_RUSH = re.compile(r'CTA_RUSH|DRIVE_RUSH')
PRESS_BITS = 0x3F0
GROUND_Y = 0.01
VOTE_PREFIX = ('SPA', 'SP_', 'ATK_SPA', 'SA', 'CAA')
MOTION_WINDOW = 40
DIR_UP, DIR_DOWN, DIR_LEFT, DIR_RIGHT = 0x1, 0x2, 0x4, 0x8

# fields of a move_frames row, in the order they are shown; kind: const (a game constant: F3 n / agreement), dist (a
# distance: F3 n < 30), text (a list such as the cancels seen)
FIELDS = (
    ('startup', 'const'), ('active', 'range'), ('total', 'const'), ('total_whiff', 'const'), ('total_block', 'const'), ('total_hit', 'const'),
    ('recovery', 'const'), ('recovery_whiff', 'const'),
    ('block_adv', 'const'), ('block_adv_dr', 'const'), ('block_adv_burnout', 'const'),
    ('hit_adv', 'const'), ('hit_adv_dr', 'const'), ('ch_adv', 'const'), ('pc_adv', 'const'), ('on_hit', 'text'),
    ('meaty_block_adv', 'range'), ('meaty_hit_adv', 'range'), ('effect_hit', 'text'), ('effect_ch', 'text'), ('effect_pc', 'text'),
    ('damage', 'const'), ('damage_ch', 'const'), ('damage_pc', 'const'), ('damage_first', 'const'), ('starter_scaling', 'const'),
    ('drive_damage_block', 'const'), ('drive_gain_block', 'const'), ('drive_gain_hit', 'const'), ('drive_damage_hit', 'const'),
    ('drive_damage_pc', 'const'),
    ('super_gain_block', 'const'), ('super_gain_hit', 'const'), ('super_gain_opp_block', 'const'), ('super_gain_opp_hit', 'const'),
    ('hitstop_block', 'const'), ('hitstop_hit', 'const'),
    ('kd_adv', 'const'), ('kd_adv_normal', 'const'), ('kd_adv_back', 'const'), ('kd_adv_hard', 'const'),
    ('reach', 'dist'), ('reach_vs_move', 'dist'),
    ('cancels', 'text'),
)
FIELD_KIND = dict(FIELDS)
# T-128: active frames come from the meaty spread where the samples cover every active frame, recovery from them; the rest
# waits for the box probe / frame-meter probe (T-124)
NOT_MEASURED = ('active and recovery (strikes) where the samples miss an active frame', 'invincibility', 'armor', 'hit / hurt boxes')
KD_FIELD = {'normal recovery': 'kd_adv_normal', 'back recovery': 'kd_adv_back', 'hard knockdown': 'kd_adv_hard', 'knockdown': 'kd_adv'}


# ---------------------------------------------------------------- per capture

def _k(*parts):
    return '|'.join('' if p is None else str(p) for p in parts)


def _motion(fr, s, k, window=MOTION_WINDOW):
    """The motion typed before a start at frame index k (Classic directions, relative to facing): '236', '623', '214',
    '41236', '63214', '236236', '214214', '22', '[4]6', '[2]8' or None. Directions: input bits 1 up, 2 down, 4 left,
    8 right; input_side 1 mirrors left and right."""
    seq = []
    for j in range(max(1, k - window), k + 1):
        x = fr[j].get(s) or {}
        v = x.get('input')
        if v is None:
            return None
        mir = x.get('input_side') == 1
        up, dn = v & DIR_UP, v & DIR_DOWN
        fw = v & (DIR_LEFT if mir else DIR_RIGHT)
        bk = v & (DIR_RIGHT if mir else DIR_LEFT)
        n = 5 + (3 if up else -3 if dn else 0) + (1 if fw else -1 if bk else 0)
        seq.append(n)
    if not seq:
        return None
    comp = [seq[0]]
    for n in seq[1:]:
        if n != comp[-1]: comp.append(n)
    t = ''.join(map(str, comp))
    for pat, name in (('236236', '236236'), ('214214', '214214'), ('2323', '236236'), ('41236', '41236'), ('63214', '63214'),
                      ('623', '623'), ('6323', '623'), ('236', '236'), ('214', '214')):
        if pat in t[-14:]:
            return name
    if re.search(r'2[^2]{0,2}2[56]?$', t[-6:]) and '3' not in t[-4:] and '1' not in t[-4:]:
        return '22'
    held = lambda d: sum(1 for n in seq[:-6] if n in d)
    if held((1, 4, 7)) >= 30 and seq[-1] in (6, 3, 9):
        return '[4]6'
    if held((1, 2, 3)) >= 30 and seq[-1] in (7, 8, 9):
        return '[2]8'
    return None


def _related(a, b, A, char):
    """True when raw names a -> b are one move's parts by name: a landing / recovery part, the same family or label, a throw
    attempt into its throw."""
    if not a or not b:
        return False
    if a.startswith('NGS') and b.startswith('NGA'):
        return True
    if A._same_move(a, b) or A.move_family(a) == A.move_family(b):
        return True
    la, lb = A.pretty(a, char), A.pretty(b, char)
    strip = lambda x: re.sub(r' \((L|M|H|OD)\)$', '', x or '')
    return bool(la) and la != a and strip(la) == strip(lb)


def _cancel_class(n, A, char):
    if not n:
        return None
    if DRIVE_RUSH.search(n): return 'drive rush'
    if n.startswith('ATK_CTA_4'): return 'drive reversal'
    if n.startswith('ATK_CTA'): return 'drive impact'
    if n.startswith(('SA', 'CAA')): return 'super'
    if n.startswith('BAS_JUMP') or n.startswith('BAS_Hi_JUMP'): return 'jump'
    if n.startswith('BAS_'): return None
    lab = A.pretty(n, char) or ''
    if '~' in lab or 'Target combo' in lab: return 'target combo'
    if A.special_split(n)[0] or n.startswith('SP'): return 'special'
    if n.startswith('NG'): return 'throw'
    if n.startswith('ATK_'): return 'normal'
    return 'special' if A.is_move(n, char) else None


def _air_adv(fr, s, kc, def_free, part_ids, name, af, rnd, window=90):
    """An air normal's advantage (T-128): the defender's first free frame (contact + hitstop + stun) minus the attacker's
    first free frame after landing (the landing's let-go: action_frame reaches margin_frame; or the next ground action
    starts). None when the attacker was hit, the round ended, the move was cancelled in the air or no landing was seen."""
    for j in range(kc + 1, min(len(fr), kc + window)):
        if fr[j]['round'] != rnd:
            return None
        a = fr[j].get(s) or {}
        if a.get('act_st_name') in HIT_ST | DOWN_ST:
            return None
        if a.get('raw_action_id', a.get('action_id')) in part_ids:
            continue
        if (a.get('posY') or 0) > GROUND_Y:
            return None            # an air special, a double jump: not this move's landing
        if 'LAND' in (name(j) or '').upper():
            m, e = a.get('margin_frame'), a.get('end_frame')
            if m is not None and e is not None and m < e and (af(j) or 0) >= m:
                return def_free - j
            continue
        return def_free - j        # the next action started: the attacker was free
    return None


# T-128: the victim's reaction animations that name a hit effect (the game's nBattle.ACT_ID, the same ids for every
# character: mods repo data/sf6_moves/enums.json). Anything airborne is a launch (BUTT_* blow-aways, BOUND_* bounces);
# down animations and getting up are a knockdown. DMG_*_UPPER / DMG_*_DOWN are standing reactions (checked: never airborne).
REACTION = {276: 'crumple', 356: 'crumple',                                         # KUZURE, KUZURE_DIE
            279: 'spin', 280: 'spin', 281: 'spin', 282: 'spin',                     # DMG_H_SPIN_* / DMG_V_SPIN_*
            284: 'wall splat', 285: 'wall splat', 286: 'wall splat', 287: 'wall splat',   # WALL_HIT_* / WALL_DOWN_*
            291: 'wall splat', 293: 'wall splat', 294: 'wall splat'}                # WALL_GROUND_FR, WALL_PIYO_*
KD_IDS = {258, 273, 274, 277} | set(range(330, 348))   # KNOCK_DOWN_BK, ASHIBARAI(_BACK), FLOP_DOWN, HARDDOWN .. AIR_RECOVERY
KD_ST = {'GETUP', 'UKEMI'}
EFFECTS = ('crumple', 'wall splat', 'spin', 'launch', 'knockdown', 'ground')   # the first one seen in this order wins


def _effect(fr, o, k1, kl, kn, rnd, window=150):
    """What a hit did to the victim (T-128): crumple / wall splat / spin / launch / knockdown, else 'ground' (stayed on
    their feet), from the first hit (k1) until the attacker's next hit (kn) or the victim is free after the last (kl)."""
    seen = set()
    for q in range(k1, min(len(fr), kn, kl + window)):
        if fr[q]['round'] != rnd:
            break
        V = fr[q].get(o) or {}
        r = V.get('raw_action_id', V.get('action_id'))
        if r in REACTION: seen.add(REACTION[r])
        if (V.get('posY') or 0) > 0.05: seen.add('launch')
        if r in KD_IDS or V.get('act_st_name') in KD_ST: seen.add('knockdown')
        if (q > kl + 3 and not V.get('hitstun') and not V.get('hitstop') and V.get('act_st_name') not in HIT_ST | KD_ST
                and r not in KD_IDS and r not in REACTION and (V.get('posY') or 0) <= GROUND_Y):
            break
    return next((e for e in EFFECTS if e in seen), 'ground')


def facts_from_capture(path, loaded=None):
    """One game's capture -> {'p1' / 'p2': {'char', 'control', 'moves': {root id: {'name', 'obs': {kind: Counter}}},
    'hit_roots': {hit frame (capture 'i'): root id}}, 'counter_flags': bool}. loaded: (d, char, names) when labelled."""
    import shared_core_analyze as A
    import shared_core_projectiles as SP
    from . import actionids as AID
    if loaded:
        d, char, _ = loaded
    else:
        d = A.load_capture(path)
        char, _ = A.label_capture(d)
    fr = d['frames']
    N = len(fr)
    info = d.get('info') or {}
    rawn = d.get('raw_move_names') or d.get('move_names') or {}
    out = {'counter_flags': any('victim_counter' in h for h in d.get('hits') or [])}
    if N < 3:
        return out
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}

    def rid(k, s):
        a = fr[k].get(s) or {}
        v = a.get('raw_action_id')
        if v is None:
            v = a.get('action_id')
            if v is not None and v >= 900000: v %= 100000   # OD later phase / strength id from an older label_capture
        return v

    hits_at = C.defaultdict(list)
    for h in d.get('hits') or []:
        k = fidx.get(h.get('frame'))
        if k is not None: hits_at[(h.get('attacker'), k)].append(h)
    hit_ks = {sd: sorted(k for (a, k) in hits_at if a == sd) for sd in ('p1', 'p2')}
    proj = SP.instances(d.get('projectiles') or [], fidx)
    pcontact = C.defaultdict(set)
    spawns = C.defaultdict(list)    # side -> [(frame index, master raw id)]
    for x in proj:
        if x.get('kc') is not None:
            pcontact[x['side']].update((x['kc'] - 1, x['kc'], x['kc'] + 1))
        spawns[x['side']].append((x['k0'], x.get('master')))

    for s in ('p1', 'p2'):
        o = OTHER[s]
        ch = char.get(s)
        nm = rawn.get(s) or {}
        name = lambda k: nm.get('%04d' % rid(k, s), '') if rid(k, s) is not None else ''
        modern = info.get(f'{s}_control') == 1
        moves = {}
        hit_roots = {}

        def obs(root, kind, *key, n=1):
            m = moves.setdefault(root, {'name': nm.get('%04d' % root, ''), 'obs': {}})
            m['obs'].setdefault(kind, C.Counter())[_k(*key)] += n

        def af(k):
            v = (fr[k].get(s) or {}).get('action_frame')
            return int(v) if v is not None else None

        k = 1
        while k < N:
            if rid(k, s) == rid(k - 1, s) and fr[k]['round'] == fr[k - 1]['round']:
                k += 1; continue
            n0 = name(k)
            a0 = fr[k].get(s) or {}
            if (not A.is_move(n0, ch) or MOVEMENT.match(n0) or a0.get('act_st_name') in HIT_ST | DOWN_ST
                    or af(k) is None or af(k) > 1):
                k += 1; continue
            # ---- one instance from root k0
            k0, root, rnd = k, rid(k, s), fr[k]['round']
            prev = name(k0 - 1) if fr[k0 - 1]['round'] == rnd else ''
            dr = bool(DRIVE_RUSH.search(prev or ''))
            parts = []          # [part id, f0, margin, end, k_start]
            cum = 0             # action frames in finished parts
            total = None
            pressed = False
            contacts = []       # dict(kind, k, rel, part, ...)

            def open_part(kk):
                a = fr[kk][s]
                parts.append([rid(kk, s), af(kk) or 0, a.get('margin_frame'), a.get('end_frame'), kk])

            open_part(k0)
            ran = False        # the let-go was reached while the instance ran (not cancelled first: whiff totals, T-128)
            air0 = ((a0.get('posY') or 0) > GROUND_Y and n0.startswith('ATK_') and not n0.startswith('ATK_CTA')
                    and not A.special_split(n0)[0] and not n0.startswith(VOTE_PREFIX))   # an air normal (T-128: varies with height)
            dist0 = round(abs((a0.get('posX') or 0) - ((fr[k0].get(o) or {}).get('posX') or 0)), 1)   # units at the start
            # a super's flash freezes the opponent while the super's own action_frame runs on: those frames are left out
            # of rel and total (frame data counts a super's startup after the freeze); frozen = the opponent's action and
            # action_frame unchanged with no hitstop and no change in hit / blockstun
            is_super = n0.startswith(('SA', 'CAA'))
            freeze = 0
            j = k0
            end_reason, next_name = None, None
            while j < N:
                if j > k0:
                    a, b = fr[j][s], fr[j - 1][s]
                    if fr[j]['round'] != rnd:
                        end_reason = 'round'; break
                    if (a.get('input') or 0) & ~(b.get('input') or 0) & PRESS_BITS:
                        pressed = True
                    if rid(j, s) != rid(j - 1, s):
                        nj, pj = name(j), name(j - 1)
                        p = parts[-1]
                        # the part lets go on the frame its action_frame reaches margin_frame, so a new action starting
                        # on that frame (af(j - 1) == margin - 1) is a link, not a part or a cancel (attacker_free's rule)
                        letgo_open = total is None and p[2] is not None and p[3] is not None and ((af(j - 1) or 0) < p[2] - 1 or p[2] >= p[3])
                        free_ok = not MOVEMENT.match(nj) and a.get('act_st_name') not in HIT_ST | DOWN_ST
                        rel_ = _related(pj, nj, A, ch)
                        if free_ok and ((not pressed and (A.is_move(nj, ch) or rel_) and (letgo_open or rel_))
                                        or A._same_move(pj, nj)                      # a landing / recovery part, buttons mashed or not
                                        or (pressed and letgo_open and rel_ and not pj.startswith(('ATK_', 'NG')))):   # a special's or super's own next part
                            cum += (af(j - 1) or 0) - p[1] + 1
                            open_part(j)
                        else:
                            end_reason, next_name = ('hit' if a.get('act_st_name') in HIT_ST else 'next'), nj
                            break
                if is_super and j > k0 and not contacts:
                    V, PV = fr[j][o], fr[j - 1][o]
                    if (V.get('action_id') == PV.get('action_id') and V.get('action_frame') == PV.get('action_frame') and not V.get('hitstop')
                            and V.get('hitstun') == PV.get('hitstun') and V.get('blockstun') == PV.get('blockstun')):
                        freeze += 1
                p = parts[-1]
                x = af(j) or 0
                rel = cum + x - p[1] - freeze
                if total is None and p[2] is not None and p[3] is not None and p[2] < p[3] and x >= p[2]:
                    total = cum + p[2] - p[1] - freeze
                    ran = True
                # contacts at j
                if j > 0 and j not in pcontact[s]:
                    V, PV = fr[j][o], fr[j - 1][o]
                    for h in hits_at.get((s, j), ()):
                        if h.get('attacker_raw_action_id', h.get('attacker_action_id')) not in {q[0] for q in parts}:
                            continue
                        hr = cum + (h.get('attacker_action_frame') if h.get('attacker_action_frame') is not None else x) - p[1] - freeze
                        contacts.append(dict(kind='hit', k=j, rel=hr, h=h))
                        hit_roots[h.get('frame')] = root
                    if (V.get('act_st_name') == 'HOLD' and PV.get('act_st_name') != 'HOLD'):
                        contacts.append(dict(kind='grab', k=j, rel=rel))
                    elif (V.get('blockstun') or 0) > (PV.get('blockstun') or 0) and V.get('act_st_name') not in HIT_ST:
                        parry = V.get('act_st_name') == 'PARRY' or PV.get('act_st_name') == 'PARRY'
                        contacts.append(dict(kind='parry' if parry else 'block', k=j, rel=rel, stun=V.get('blockstun'),
                                             burnout=bool(PV.get('burnout'))))
                j += 1
            kend = j
            p = parts[-1]
            if total is None and p[2] is not None and p[3] is not None and p[2] < p[3]:
                total = cum + p[2] - p[1] - freeze   # ended before its let-go (cancelled, hit): the part's declared margin
            # ---- record
            obs(root, 'start', 'modern' if modern else 'classic')
            special = n0.startswith(VOTE_PREFIX) or bool(A.special_split(n0)[0])
            tag = AID.vote_tag(fr, s, k0)
            obs(root, 'vote_m' if modern else 'vote', tag)
            if not modern and special:
                mo = _motion(fr, s, k0)
                if mo: obs(root, 'motion', mo)
            if special:
                pv = (fr[k0 - 1].get(s) or {}).get('drive')
                lo = min(((fr[q].get(s) or {}).get('drive') or 0) for q in range(k0, min(N, k0 + 12)))
                obs(root, 'od', int(pv is not None and pv - lo >= 15000))
            for q in parts[1:]:
                obs(root, 'chain', q[0], len([r for r in parts[:parts.index(q) + 1]]) - 1)
            kinds = [c['kind'] for c in contacts]
            outcome = 'whiff' if not contacts else ('hit' if 'hit' in kinds else 'grab' if 'grab' in kinds else kinds[0])
            if total is not None:
                obs(root, 'total', outcome, total)
                if ran:
                    obs(root, 'run', outcome, total)   # T-128: let-go reached, not cancelled (the whiff total in X(Y))
            for sk, master in spawns[s]:
                if k0 <= sk < kend and master in {q[0] for q in parts}:
                    pp = next((q for q in reversed(parts) if q[4] <= sk), parts[0])
                    cb = sum(((af(parts[i + 1][4] - 1) or 0) - parts[i][1] + 1) for i in range(parts.index(pp)))
                    obs(root, 'spawn', None, cb + (af(sk) or 0) - pp[1]); break
            if contacts:
                first = contacts[0]
                obs(root, 'contact', first['kind'], first['rel'])
                state = 'dr' if dr else 'normal'
                # T-128: a meaty = the defender was still down (waking up) after the move started; spacing samples of
                # specials carry it with the stun and the distance at the start
                meaty = int(any((fr[q].get(o) or {}).get('act_st_name') in DOWN_ST for q in range(k0, first['k'])))
                blocks = [c for c in contacts if c['kind'] == 'block']
                if blocks and len(blocks) == len(contacts):
                    last = blocks[-1]
                    bstate = ('dr+burnout' if dr else 'burnout') if last['burnout'] else state
                    if total is not None and last['stun']:
                        adv_b = last['stun'] - (total - last['rel'])
                        obs(root, 'block', bstate, adv_b, first['rel'])
                        if special:
                            obs(root, 'sp', 'block', bstate, adv_b, first['rel'], last['stun'], meaty, dist0)
                    if air0 and last['stun']:
                        ja = _air_adv(fr, s, last['k'], last['k'] + (fr[last['k']][s].get('hitstop') or 0) + last['stun'],
                                      {q[0] for q in parts}, name, af, rnd)
                        if ja is not None:
                            obs(root, 'air', 'block', bstate, ja, first['rel'])
                    b1 = first['k']
                    dd = sum(((fr[c['k'] - 1][o].get('drive') or 0) - (fr[c['k']][o].get('drive') or 0)) for c in blocks)
                    dg = sum(((fr[c['k']][s].get('drive') or 0) - (fr[c['k'] - 1][s].get('drive') or 0)) for c in blocks)
                    so = sum(((fr[c['k']][s].get('super') or 0) - (fr[c['k'] - 1][s].get('super') or 0)) for c in blocks)
                    st = sum(((fr[c['k']][o].get('super') or 0) - (fr[c['k'] - 1][o].get('super') or 0)) for c in blocks)
                    if not last['burnout'] and not first['burnout']:
                        obs(root, 'drv', 'block_dmg', dd); obs(root, 'drv', 'block_gain', dg)
                    obs(root, 'sup', 'block_own', so); obs(root, 'sup', 'block_tgt', st)
                    obs(root, 'hitstop', 'block', (fr[b1][s].get('hitstop') or 0))
                hits = [c for c in contacts if c['kind'] == 'hit']
                grab = 'grab' in kinds or n0.startswith('NG')
                if hits:
                    h1 = hits[0]['h']; vh = h1.get('victim_hit') or {}; vc = h1.get('victim_counter') or {}
                    hk = 'pc' if vc.get('fw') else 'ch' if vc.get('dm') else 'hit'
                    fresh = h1.get('attacker_combo_count') == 1
                    if fresh and vh.get('DmgValue') is not None and (out['counter_flags'] or grab):
                        # damage and gauges of the whole move (every hit of the instance, as frame data gives them: a
                        # two-hit normal's 400 + 400 = 800, a throw's pieces), and the first hit's damage apart
                        tot = lambda key: sum((c['h'].get('victim_hit') or {}).get(key) or 0 for c in hits)
                        obs(root, 'dmg', hk, vh['DmgValue'])
                        obs(root, 'dmg_total', hk, tot('DmgValue'))
                        if hk == 'hit' or grab:
                            obs(root, 'drv', 'hit_gain', tot('FocusOwn'))
                            obs(root, 'sup', 'hit_own', tot('SuperOwn')); obs(root, 'sup', 'hit_tgt', tot('SuperTgt'))
                        obs(root, 'drv', f'{hk}_dmg', tot('FocusTgt'))
                        obs(root, 'hitstop', 'hit', vh.get('HitStopTarget'))
                        # the next hit's damage after this move (starter scaling), when it is another move's
                        nxt = [h for (sd, kk), hs in hits_at.items() if sd == s for h in hs
                               if h.get('frame', 0) > hits[-1]['h'].get('frame', 0) and h.get('attacker_combo_count') == len(hits) + 1]
                        if nxt:
                            n1 = min(nxt, key=lambda h: h['frame'])
                            v1 = (n1.get('victim_hit') or {}).get('DmgValue')
                            if v1 is not None and len(hits) == 1:
                                obs(root, 'scale2', n1.get('attacker_raw_action_id', n1.get('attacker_action_id')), v1)
                    if fresh and not grab and out['counter_flags'] and (h1.get('victim_posY') or 0) <= GROUND_Y:
                        # T-128: what the hit did to the opponent (clean / counter hit / punish counter), read from the
                        # victim's reaction animation (the game's ACT_ID: KUZURE, WALL_HIT, *_SPIN_*) until the attacker's
                        # next hit or the victim is free
                        kn = next((kk for kk in hit_ks[s] if kk > hits[-1]['k']), N)
                        obs(root, 'fx', hk, _effect(fr, o, hits[0]['k'], hits[-1]['k'], kn, rnd))
                    if fresh and not grab and out['counter_flags'] and (total is not None or air0) and len(hits) == len(contacts):
                        lh = hits[-1]['h']; lv = lh.get('victim_hit') or {}
                        kl = hits[-1]['k']
                        after = 'ground'
                        if (h1.get('victim_posY') or 0) > GROUND_Y:
                            after = 'air'
                        else:
                            for q in range(kl + 1, min(N, kl + (lv.get('HitStun') or 0) + 30)):
                                if fr[q]['round'] != rnd: break
                                V = fr[q][o]
                                if V.get('act_st_name') in DOWN_ST: after = 'kd'; break
                                if (V.get('posY') or 0) > 0.05: after = 'air'; break
                                if (V.get('hitstun') or 0) == 0 and (V.get('hitstop') or 0) == 0 and V.get('act_st_name') not in HIT_ST:
                                    break
                        if total is not None:
                            obs(root, 'onhit', after)
                        if after == 'ground' and lv.get('HitStun') is not None:
                            # the hit row's HitStun leaves out the Drive Rush +4 the victim's own hitstun shows (checked on
                            # 60 captures: 16 of 16 hits out of a Drive Rush +4, 508 of 528 other ground hits equal): the
                            # larger of the two
                            seen = max(((fr[q][o].get('hitstun') or 0) for q in range(kl, min(N, kl + (lv.get('HitStopTarget') or 0) + 3))), default=0)
                            stun = seen if seen >= lv['HitStun'] else lv['HitStun']
                            if total is not None:
                                adv_h = stun - (total - hits[-1]['rel'])
                                obs(root, hk, state, adv_h, hits[0]['rel'])
                                if special:
                                    obs(root, 'sp', hk, state, adv_h, hits[0]['rel'], stun, meaty, dist0)
                            if air0:
                                hs = (fr[kl][o].get('hitstop') or lv.get('HitStopTarget') or 0)
                                ja = _air_adv(fr, s, kl, kl + hs + stun, {q[0] for q in parts}, name, af, rnd)
                                if ja is not None:
                                    obs(root, 'air', hk, state, ja, hits[0]['rel'])
                # the player's cancel after a contact, before the let-go
                if end_reason == 'next' and next_name and total is not None:
                    p = parts[-1]
                    if (p[2] is not None and (af(kend - 1) or 0) < p[2] - 1) or (p[2] is not None and p[3] is not None and p[2] >= p[3]):
                        cc = _cancel_class(next_name, A, ch)
                        if cc: obs(root, 'cancel', cc)
            k = max(kend, k0 + 1)
        out[s] = {'char': ch, 'control': 'modern' if modern else 'classic', 'moves': moves, 'hit_roots': hit_roots}
    return out


# ---------------------------------------------------------------- database side (one set)

COLS = ('set_key', 'player_id', 'char', 'move_id', 'name', 'starts', 'modern_starts', 'obs')


def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? '
                       'ORDER BY game_no', (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def _enc(obs):
    return json.dumps({k: dict(v) for k, v in sorted(obs.items())}, separators=(',', ':'), sort_keys=True)


def build_rows(con, set_key, per_game):
    """per_game: [(replay_id, {'p1': player_id, 'p2': ...}, {'p1': char, ...}, facts)] -> move_obs rows (dicts), with the
    knockdowns table's kd_adv joined in on the knockdown hit's frame."""
    agg = {}
    roots = {}
    for rid, pid, chs, f in per_game:
        for s in ('p1', 'p2'):
            side = (f or {}).get(s)
            if not side: continue
            for mv, m in side['moves'].items():
                key = (pid[s], chs[s] or side.get('char'), int(mv))
                a = agg.setdefault(key, {'name': m.get('name'), 'obs': {}})
                for kind, cnt in m['obs'].items():
                    a['obs'].setdefault(kind, C.Counter()).update(cnt)
            for fi, root in (side.get('hit_roots') or {}).items():
                roots[(rid, pid[s], int(fi))] = (chs[s] or side.get('char'), int(root))
    try:
        kd = con.execute('SELECT replay_id, kd_frame, attacker_id, kd_kind, kd_adv FROM knockdowns WHERE set_key = ? AND kd_adv IS NOT NULL',
                         (set_key,)).fetchall()
    except Exception:
        kd = []
    for rid, kf, att, kind, adv in kd:
        r = roots.get((rid, att, kf))
        if not r: continue
        a = agg.setdefault((att, r[0], r[1]), {'name': None, 'obs': {}})
        a['obs'].setdefault('kd', C.Counter())[_k(kind, adv)] += 1
    rows = []
    for (p, ch, mv), a in agg.items():
        st = a['obs'].get('start', C.Counter())
        rows.append(dict(set_key=set_key, player_id=p, char=ch, move_id=mv, name=a['name'], starts=sum(st.values()),
                         modern_starts=st.get('modern', 0), obs=_enc(a['obs'])))
    return rows


def _write(con, set_key, rows):
    con.execute('DELETE FROM move_obs WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO move_obs ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r[c] for c in COLS) for r in rows])


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: the set's games -> move_obs (one row per player, character and root id). Returns the rows."""
    per_game = []
    for rid, cap, p1, p2, c1, c2 in _set_games(con, set_key):
        if facts is not None and rid in facts:
            f = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: continue
            f = facts_from_capture(path)
        per_game.append((rid, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2}, f))
    rows = build_rows(con, set_key, per_game)
    _write(con, set_key, rows)
    return rows


# ---------------------------------------------------------------- backfill

def _job(args):
    rid, path = args
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        return rid, facts_from_capture(path), None
    except Exception as e:
        return rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill move_obs for every set (or one) from the captures, without a re-analysis. Back up first."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    q = 'SELECT set_key, replay_id, capture_file FROM games' + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no'
    jobs, sets_of, miss = [], C.defaultdict(list), 0
    for sk, rid, cap in con.execute(q, (only,) if only else ()):
        p = _capture_path(rid, cap)
        if p: jobs.append((rid, p)); sets_of[sk].append(rid)
        else: miss += 1
    facts = {}
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, f, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            facts[rid] = f
            if not quiet and i % 500 == 0: print(f'  {i} of {len(jobs)} captures read', flush=True)
    n = rows = 0
    for sk, rids in sets_of.items():
        rows += len(store(con, sk, facts={r: facts[r] for r in rids if r in facts})); n += 1
        if n % 100 == 0: con.commit()
    con.commit(); con.close()
    return dict(sets=n, games=len(facts), rows=rows, skipped=miss)


# ---------------------------------------------------------------- roll-up (per patch, character, root id)

def _dec(s):
    out = {}
    for kind, cnt in json.loads(s or '{}').items():
        out[kind] = C.Counter({k: v for k, v in cnt.items()})
    return out


def _parse(key):
    t = key.split('|')
    return [None if x == '' else (int(x) if re.fullmatch(r'-?\d+', x) else x) for x in t]


def _mode(cnt):
    """(value, n at the mode, total n) of a Counter of values; ties go to the smaller value."""
    if not cnt: return None, 0, 0
    tot = sum(cnt.values())
    v = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0] if isinstance(kv[0], (int, float)) else 0))[0]
    return v[0], v[1], tot


def _field(value, nmode, n, kind='const', lo=None, hi=None, **kw):
    """kind: const (n and agreement), dist (n < 30), range (a value that varies by design, T-128: n only, no agreement),
    text."""
    agree = round(nmode / n, 3) if n and kind != 'range' else None
    few = (n < MIN_N_DIST) if kind == 'dist' else (n < MIN_N or (agree is not None and agree < MIN_AGREE)) if kind == 'const' else n < MIN_N
    d = dict(value=value, n=n, agree=agree, few=bool(few))
    if lo is not None: d['lo'] = lo
    if hi is not None: d['hi'] = hi
    d.update(kw)
    return d


def _vals(obs, kind, tag=None, idx=1):
    """Counter of the idx-th key part of obs[kind] (optionally only keys whose tag == tag)."""
    out = C.Counter()
    for key, n in (obs.get(kind) or {}).items():
        p = _parse(key)
        if tag is not None and p[0] != tag: continue
        if len(p) > idx and p[idx] is not None: out[p[idx]] += n
    return out


def startup_of(obs):
    """(startup frame, n contacts at it, n contacts): the smallest contact rel seen at least twice (any when under 3
    contacts), + 1."""
    rels = C.Counter()
    for key, n in (obs.get('contact') or {}).items():
        p = _parse(key)
        if p[1] is not None and p[1] >= 2: rels[p[1]] += n   # contact on the root's first frames: a part read as a root, not a startup
    if not rels: return None, 0, 0
    tot = sum(rels.values())
    cand = sorted(r for r, n in rels.items() if n >= 2) if tot >= MIN_N else sorted(rels)
    if not cand: cand = sorted(rels)
    r = cand[0]
    return r + 1, sum(n for q, n in rels.items() if q >= r), tot


def adv_field(obs, kind, states, s_rel):
    """The normal value (T-128, shog 2026-12-18): the advantage from obs[kind] (keys state|adv|rel_first) in the given
    states, only from samples whose first contact was on the move's first active frame (rel_first == s_rel = startup - 1):
    a contact on a later active frame is a meaty (or a late hit) and never stands in for it. Mode and agreement; under
    MIN_N such samples the field is 'few samples' (value None when there are none, `later` = the samples left out)."""
    if s_rel is None:
        return None
    first, later = C.Counter(), 0
    for key, n in (obs.get(kind) or {}).items():
        st, adv, rf = _parse(key)[:3]
        if st not in states or adv is None or rf is None: continue
        if rf == s_rel: first[adv] += n
        else: later += n
    if not first:
        return _field(None, 0, 0, later=later) if later else None
    v, nm, n = _mode(first)
    d = _field(v, nm, n)
    if later: d['later'] = later
    return d


def _median(vals):
    """The median of a list of ints (the lower middle one for an even count: a frame value, never a half frame)."""
    s = sorted(vals)
    return s[(len(s) - 1) // 2] if s else None


def _pct(vals, p):
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, int(round(p * (len(s) - 1)))))] if s else None


def _fit(points):
    """Least squares adv = a + b * squares over [(squares, adv)]: dict(n, a, b, r2) or None (under 5 points, no spread)."""
    n = len(points)
    if n < 5: return None
    mx = sum(x for x, _ in points) / n; my = sum(y for _, y in points) / n
    sxx = sum((x - mx) ** 2 for x, _ in points); syy = sum((y - my) ** 2 for _, y in points)
    if not sxx: return None
    b = sum((x - mx) * (y - my) for x, y in points) / sxx
    a = my - b * mx
    r2 = (b * b * sxx / syy) if syy else 1.0
    return dict(n=n, a=round(a, 2), b=round(b, 2), r2=round(r2, 3), x_lo=round(min(x for x, _ in points), 2), x_hi=round(max(x for x, _ in points), 2))


def spacing_field(obs, outcome, mark='spacing'):
    """A special whose advantage varies with spacing (T-128, shog 2026-12-18): its 'sp' samples (outcome|state|adv|
    rel_first|stun|meaty|dist) in the normal state, not meaty, with the most common stun; when they spread over more than
    SPREAD frames (values seen at least twice once there are 10+ samples, so one misread sample can't flag a move): the
    typical value (median) and the best case (max), marked varies='spacing', with the fit of advantage against the distance
    at the start in squares (internal, `fit`). Only when the fit shows the advantage rising with the distance (slope > 0,
    r2 >= SPACING_R2): a spread that isn't spacing (a DP's later active frames, a multi-hit move) keeps the first-frame
    rule (2026-12-18: Cammy's Cannon Spikes spread 3-4 frames with a flat or falling fit). None when there are no such
    samples, they don't spread, or the spread doesn't follow the distance. mark='height': a special started in the air
    (a dive kick), whose spread is its height, not the distance: no fit needed, shown as a range like an air normal."""
    by_stun = C.defaultdict(list)
    for key, n in (obs.get('sp') or {}).items():
        p = _parse(key)
        if len(p) < 7 or p[0] != outcome or p[1] != 'normal' or p[2] is None or p[5] == 1: continue
        try: dist = float(p[6]) if p[6] is not None else None
        except (TypeError, ValueError): dist = None
        by_stun[p[4]].extend([(p[2], dist)] * n)
    if not by_stun: return None
    stun, pts = max(by_stun.items(), key=lambda kv: len(kv[1]))
    advs = [a for a, _ in pts]
    cnt = C.Counter(advs)
    core = [a for a in advs if cnt[a] >= 2] if len(advs) >= 10 else advs
    if len(advs) < MIN_N or not core or max(core) - min(core) <= SPREAD:
        return None
    fit = _fit([(d / 2.0, a) for a, d in pts if d is not None])
    if mark == 'height':
        return _field(_median(advs), cnt[_median(advs)], len(advs), kind='range', lo=min(core), hi=max(core),
                      varies='height', stun=stun, fit=fit)
    if not fit or fit['b'] <= 0 or fit['r2'] < SPACING_R2:
        return None
    return _field(_median(advs), cnt[_median(advs)], len(advs), kind='range', lo=min(core), hi=max(core), best=max(core),
                  varies='spacing', stun=stun, fit=fit)


def height_field(obs, outcome):
    """An air normal's advantage (T-128): the 'air' samples (outcome|state|adv|rel_first, landing-based) in the normal
    state: the typical value (median) and the range (5th to 95th percentile once there are 20+ samples, else min to max),
    marked varies='height'."""
    vals = []
    for key, n in (obs.get('air') or {}).items():
        p = _parse(key)
        if len(p) < 3 or p[0] != outcome or p[1] != 'normal' or p[2] is None: continue
        vals.extend([p[2]] * n)
    if not vals: return None
    lo, hi = (_pct(vals, 0.05), _pct(vals, 0.95)) if len(vals) >= 20 else (min(vals), max(vals))
    m = _median(vals)
    return _field(m, vals.count(m), len(vals), kind='range', lo=lo, hi=hi, varies='height')


# ---------------------------------------------------------------- the state formula (T-128, shog 2026-12-18)

STATE_BONUS = {'ch': 2, 'pc': 4, 'dr': 4}                                    # frames added to the normal value
STATE_ON = {'ch': ('hit',), 'pc': ('hit',), 'dr': ('block', 'hit')}         # a blocked move can't counter hit
STATE_NAMES = {'ch': 'counter hit', 'pc': 'punish counter', 'dr': 'out of a Drive Rush'}
FORMULA_NOTE = ("Other states come from the normal value by formula: counter hit +2 and punish counter +4, on hit only (a "
                "blocked move can't counter hit); out of a Drive Rush +4, on block and on hit; they add up (a punish counter "
                "out of a Drive Rush is +8). The formula holds while the hit leaves the opponent standing: a counter hit or "
                "punish counter that knocks down, crumples, launches, spins or wall splats is its own result.")
# measured state values kept as the formula's internal check (sf6.db move_frames; never exported): field -> (normal field, states, on)
FORMULA_CHECKS = (('ch_adv', 'hit_adv', ('ch',), 'hit'), ('pc_adv', 'hit_adv', ('pc',), 'hit'),
                  ('block_adv_dr', 'block_adv', ('dr',), 'block'), ('hit_adv_dr', 'hit_adv', ('dr',), 'hit'))
# measured but not exported (T-128): the formula's check values, the hit effects (for the exceptions report) and the best
# meaty values (shog 2026-12-18, M1: stored for back-end analysis, never on the moves page or in the public MCP)
INTERNAL_FIELDS = ('ch_adv', 'pc_adv', 'block_adv_dr', 'hit_adv_dr', 'block_adv_burnout', 'effect_hit', 'effect_ch', 'effect_pc',
                   'meaty_block_adv', 'meaty_hit_adv',
                   # T-130 (shog 2026-12-18): the per-state damage (counter hit, punish counter; the punish counter's Drive
                   # damage), like the per-state advantage: stored in sf6.db, the damage formula stands in publicly
                   'damage_ch', 'damage_pc', 'drive_damage_pc')
INTERNAL_KEYS = ('fit', 'stun', 'later', 'counts', 'first', 'late', 'beyond')
MEATY_NOTE = ("A meaty (the move connecting on its active frame k) adds k - 1 on block and on hit, so the best meaty is the normal "
              "value + (active - 1); counter hit, punish counter and Drive Rush add on top.")


# the damage bonus (T-130, shog 2026-12-18): measured on patch 20261013 over every move with damage and damage_ch /
# damage_pc measured (n >= 3, not few / carried): x 1.2 on 610 of 612 counter hits and 519 of 521 punish counters
# (multi-hit moves: the first hit alone on 21 / 17, every hit on 8 / 4); the exceptions go to the formula report, never
# published
DAMAGE_BONUS = {'ch': 1.2, 'pc': 1.2}
DAMAGE_CHECKS = (('damage_ch', 'ch'), ('damage_pc', 'pc'))
DAMAGE_FORMULA_NOTE = ("Counter hit and punish counter damage come from the normal damage by formula: 1.2 times, on a counter "
                       "hit and on a punish counter alike (Cammy 2HP: 700, 840 on both). On most multi-hit moves only the "
                       "first hit is raised. A counter hit or punish counter that launches into extra hits is its own result.")


def damage_state_value(damage, state, first=None):
    """The damage on a counter hit ('ch') or punish counter ('pc') by formula (T-130): the move's first hit (`first`,
    the whole move when None) x DAMAGE_BONUS, rounded down, plus the rest of the move unchanged. None when the damage is
    unknown."""
    if damage is None:
        return None
    first = damage if first is None else first
    return int(first * DAMAGE_BONUS[state] + 1e-9) + (damage - first)


def state_value(normal, on, states=(), frame=1):
    """The advantage in a state by formula: normal + 2 (counter hit) / + 4 (punish counter) / + 4 (Drive Rush), added up,
    and + (frame - 1) when the move connects on its active frame `frame` (a meaty; shog 2026-12-18: the states add on top
    of the meaty value). on: 'block' or 'hit'. None when the normal value is unknown or a state doesn't apply (a counter
    hit on block)."""
    if normal is None:
        return None
    normal += max(0, (frame or 1) - 1)
    for st in states:
        if on not in STATE_ON[st]:
            return None
        normal += STATE_BONUS[st]
    return normal


def public_fields(fields):
    """Drop what stays internal (T-128) from one move's fields, in place: INTERNAL_FIELDS and each field's INTERNAL_KEYS."""
    for fk in INTERNAL_FIELDS:
        fields.pop(fk, None)
    for fv in fields.values():
        for k in INTERNAL_KEYS:
            fv.pop(k, None)
    return fields


def formula_report(chars, patch=None):
    """The state formula's internal check (T-128, for shog; never published): per character (on REFERENCE_PATCH, else
    its newest), each move whose measured counter-hit / punish-counter / Drive Rush value breaks the formula, and each
    move whose counter hit or punish counter has another hit effect than a clean hit (the formula can't hold there), with
    the capture-read effects on clean / counter hit / punish counter; the damage bonus (T-130: the counter-hit /
    punish-counter damage against damage_state_value, the first-hit multipliers seen, the moves off it, kind 'damage');
    then the spacing moves with their fits. Returns dict(rows, spacing, checked, lines, damage)."""
    rows, spacing, checked = [], [], C.Counter()
    damage_ratio, damage_kind = C.defaultdict(C.Counter), C.defaultdict(C.Counter)
    eff = lambda f, hk: (f.get(f'effect_{hk}') or {})
    for ch, by in sorted(chars.items()):
        pt = patch if patch in by else (REFERENCE_PATCH if REFERENCE_PATCH in by else (sorted(by)[-1] if by else None))
        for mv in by.get(pt, []):
            if mv.get('variant_of'): continue
            f = mv['fields']
            effects = {hk: eff(f, hk).get('counts') or ({eff(f, hk)['value']: eff(f, hk)['n']} if eff(f, hk) else {}) for hk in ('hit', 'ch', 'pc')}
            base = dict(char=ch, id=mv['id'], input=mv.get('input'), label=mv.get('label'), effects=effects)
            for fk, bk, states, on in FORMULA_CHECKS:
                m, b = f.get(fk) or {}, f.get(bk) or {}
                if (m.get('value') is None or b.get('value') is None or m.get('few') or b.get('few') or m.get('varies')
                        or b.get('varies') or m.get('carried') or b.get('carried')):
                    continue
                checked[fk] += 1
                want = state_value(b['value'], on, states)
                if m['value'] != want:
                    rows.append(dict(base, kind='value', field=fk, measured=m['value'], n=m['n'], formula=want, normal=b['value']))
            # the damage bonus (T-130): the measured counter-hit / punish-counter damage against the first hit x 1.2
            d = f.get('damage') or {}
            for fk, st in DAMAGE_CHECKS:
                m = f.get(fk) or {}
                if (not d.get('value') or m.get('value') is None or d.get('few') or m.get('few') or d.get('carried')
                        or m.get('carried') or d.get('n', 0) < MIN_N or m.get('n', 0) < MIN_N):
                    continue
                checked[fk] += 1
                first = (f.get('damage_first') or {}).get('value')
                first = d['value'] if first is None else first
                if m['value'] == damage_state_value(d['value'], st):
                    damage_kind[fk]['whole' if first == d['value'] else 'every hit'] += 1
                    damage_ratio[fk][round(m['value'] / d['value'], 2)] += 1
                elif m['value'] == damage_state_value(d['value'], st, first):
                    damage_kind[fk]['first hit'] += 1
                    damage_ratio[fk][round((m['value'] - (d['value'] - first)) / first, 2)] += 1
                else:
                    if first:   # the bonus the data shows on the first hit
                        damage_ratio[fk][round((m['value'] - (d['value'] - first)) / first, 2)] += 1
                    rows.append(dict(base, kind='damage', field=fk, measured=m['value'], n=m['n'],
                                     formula=damage_state_value(d['value'], st, first), normal=d['value'], first=first))
            eh = eff(f, 'hit')
            for hk in ('ch', 'pc'):
                e = eff(f, hk)
                if e.get('n', 0) >= MIN_N and eh.get('n', 0) >= MIN_N:
                    checked[f'effect_{hk}'] += 1
                    if e['value'] != eh['value']:
                        rows.append(dict(base, kind='effect', field=f'effect_{hk}', measured=e['value'], n=e['n'], formula=eh['value']))
            for fk in ('block_adv', 'hit_adv'):
                x = f.get(fk) or {}
                if x.get('varies') == 'spacing':
                    spacing.append(dict(base, field=fk, typical=x['value'], best=x.get('best'), lo=x.get('lo'), n=x['n'],
                                        first=x.get('first'), stun=x.get('stun'), fit=x.get('fit')))
    sg = lambda v: '-' if v is None else (f'{v:+d}' if isinstance(v, int) else str(v))
    fx = lambda e: '; '.join(f"{hk if hk != 'hit' else 'clean'}: " + (', '.join(f'{k} {n}' for k, n in c.items()) or '-') for hk, c in e.items())
    L = ['frames formula check (T-128, internal: never published)', FORMULA_NOTE, '',
         'Checked (moves with both values measured, n >= 3, not few / varying / carried): '
         + ', '.join(f'{k} {n}' for k, n in sorted(checked.items())), '',
         f"Moves that break the formula ({sum(1 for r in rows if r['kind'] == 'value')} values, "
         f"{sum(1 for r in rows if r['kind'] == 'effect')} hit effects):"]
    for r in rows:
        if r['kind'] == 'damage': continue
        what = (f"{r['field']}: measured {sg(r['measured'])} (n {r['n']}) vs formula {sg(r['formula'])} (normal {sg(r['normal'])})"
                if r['kind'] == 'value' else f"{r['field']}: {r['measured']} (n {r['n']}) where a clean hit is {r['formula']}")
        L.append(f"  {r['char']} {r['input'] or '-'} ({r['label']}, id {r['id']}) {what} | effects {fx(r['effects'])}")
    # the damage bonus (T-130): what the data shows, then the moves off it
    L += ['', 'Damage bonus (T-130): ' + DAMAGE_FORMULA_NOTE]
    for fk, _st in DAMAGE_CHECKS:
        n = checked.get(fk, 0)
        top = ', '.join(f'x{k:.2f} {v}' for k, v in damage_ratio[fk].most_common(5))
        L.append(f"  {fk}: {n} moves checked; x1.2 on a one-hit move {damage_kind[fk]['whole']}, on every hit of a multi-hit "
                 f"move {damage_kind[fk]['every hit']}, on its first hit only {damage_kind[fk]['first hit']}, off the formula {sum(1 for r in rows if r['kind'] == 'damage' and r['field'] == fk)}; "
                 f"multiplier seen (the hit it raised): {top or '-'}")
    dmg = [r for r in rows if r['kind'] == 'damage']
    L.append(f'Moves whose damage breaks the damage formula ({len(dmg)}):')
    for r in dmg:
        L.append(f"  {r['char']} {r['input'] or '-'} ({r['label']}, id {r['id']}) {r['field']}: measured {r['measured']} (n {r['n']}) "
                 f"vs formula {r['formula']} (damage {r['normal']}, first hit {r['first']}) | effects {fx(r['effects'])}")
    L += ['', f'Specials that vary with spacing ({len(spacing)}): typical (median) / best, first-active-frame value, fit adv = a + b x squares at the start:']
    for x in spacing:
        ft = x['fit']
        fit = (f"fit n {ft['n']}: adv = {ft['a']:+.1f} {ft['b']:+.2f} x sq (r2 {ft['r2']:.2f}, {ft['x_lo']}-{ft['x_hi']} sq)" if ft else 'no fit (under 5 samples with a distance)')
        prop = ' -> clean linear pattern: proposed formula, not applied' if ft and ft['r2'] >= 0.8 and ft['n'] >= 10 else ''
        L.append(f"  {x['char']} {x['input'] or '-'} ({x['label']}, id {x['id']}) {x['field']}: {sg(x['typical'])} / best {sg(x['best'])} "
                 f"(low {sg(x['lo'])}, n {x['n']}, stun {x['stun']}, first frame {sg(x['first'])}); {fit}{prop}")
    return dict(rows=rows, spacing=spacing, checked=dict(checked), lines=L,
                damage={fk: dict(kinds=dict(damage_kind[fk]), ratios=dict(damage_ratio[fk])) for fk, _st in DAMAGE_CHECKS})


def xy(contact, whiff):
    """The X(Y) notation (T-128): the value on contact with the whiff value in brackets when it differs ('23(26)'),
    '23' when they're the same or the whiff is unknown, '(26)' when only the whiff is known."""
    if contact is None and whiff is None: return None
    if contact is None: return f'({whiff})'
    if whiff is None or whiff == contact: return str(contact)
    return f'{contact}({whiff})'


def active_field(obs, f, s_rel):
    """Active frames from meaty samples (T-128, shog 2026-12-18): a contact on active frame k adds k - 1 to the normal
    value, so among the samples of a kind and state whose advantage minus (rel_first - s_rel) equals that state's normal
    value (the same stun), the contact offsets 0, 1, 2 ... show which active frames connected. active = 1 + the longest run
    of offsets from 0 with a sample on every frame; None when no later frame was seen (nothing is known past the first).
    `cover` = the fewest samples on one of the later frames, `late` = the samples on later frames; the value is 'few
    samples' unless cover >= ACTIVE_COVER and late >= ACTIVE_LATE (checked 2026-12-18 on patch 20261013: 123 of 132 such
    moves equal the wiki / FAT active frames, the other 9 lower, none higher: a frame no sample reached can't show, so
    the value is a lower bound). `beyond` = samples past a gap, left out."""
    if s_rel is None:
        return None
    offs = C.Counter()
    for kind, field, states in (('block', 'block_adv', ('normal',)), ('block', 'block_adv_dr', ('dr',)),
                                ('block', 'block_adv_burnout', ('burnout',)), ('hit', 'hit_adv', ('normal',)),
                                ('hit', 'hit_adv_dr', ('dr',)), ('ch', 'ch_adv', ('normal',)), ('pc', 'pc_adv', ('normal',))):
        v0 = (f.get(field) or {}).get('value')
        if v0 is None or (f.get(field) or {}).get('varies'): continue
        for key, n in (obs.get(kind) or {}).items():
            st, adv, rf = _parse(key)[:3]
            if st not in states or adv is None or rf is None or rf < s_rel: continue
            if adv - (rf - s_rel) == v0: offs[rf - s_rel] += n
    if not offs.get(0) or not offs.get(1):
        return None
    m = 0
    while offs.get(m + 1): m += 1
    run = [offs[k] for k in range(m + 1)]
    beyond = sum(n for k, n in offs.items() if k > m)
    late = sum(run[1:])
    d = _field(m + 1, min(run[1:]), sum(run), kind='range', cover=min(run[1:]), late=late)
    d['few'] = bool(min(run[1:]) < ACTIVE_COVER or late < ACTIVE_LATE)
    if beyond: d['beyond'] = beyond
    return d


def measure(obs, char=None, scale_raw=None, air=None, special=None, kind=None, aerial=False):
    """Fields from one move's merged obs (one patch). scale_raw: {move id: clean damage} of the character, for the
    starter scaling. air: an air normal (advantage varies with height, T-128); special: a special or super (advantage may
    vary with spacing). Both default to what the obs show ('air' / 'sp' samples). kind: moveframes.kind_of (active frames,
    recovery and the best meaty only for ground normals: on 2026-12-18 recovery from the meaty spread agreed with the wiki /
    FAT on 117 of 128 normals but 27 of 66 other moves, whose multi-hit and travelling active windows the rule doesn't
    model). aerial: a special started in the air (input 'j.'), whose spread varies with height. Returns {field: {value, n, agree, few, lo?, hi?, varies?, ...}}."""
    f = {}
    mkind = kind   # (the loops below reuse the name `kind`)
    air = bool(obs.get('air')) if air is None else air
    special = bool(obs.get('sp')) if special is None else special
    starts = sum((obs.get('start') or {}).values())
    spawn = _vals(obs, 'spawn', idx=1)
    is_proj = starts and sum(spawn.values()) / starts >= 0.5
    if is_proj:
        v, nm, n = _mode(spawn)
        f['startup'] = _field(v + 1, nm, n, source_kind='projectile spawn')
    else:
        su, nm, n = startup_of(obs)
        if su is not None: f['startup'] = _field(su, nm, n)
    if is_proj:
        # projectiles unchanged (T-128 point 7): total on whiff or block, else on hit
        tot = _vals(obs, 'total', 'whiff') + _vals(obs, 'total', 'block') + _vals(obs, 'total', 'parry')
        if not tot:
            tot = _vals(obs, 'total', 'hit') + _vals(obs, 'total', 'grab')
        v, nm, n = _mode(tot)
        if v is not None:
            f['total'] = _field(v, nm, n)
            for oc in ('whiff', 'block', 'hit'):
                vo, no, n2 = _mode(_vals(obs, 'total', oc) + (_vals(obs, 'total', 'grab') if oc == 'hit' else C.Counter()))
                if vo is not None and vo != v: f[f'total_{oc}'] = _field(vo, no, n2)
    else:
        # T-128: total on contact (block or parry, else hit: a hit can run into a longer action, a cinematic), and the whiff
        # total in brackets when it differs: X(Y). The whiff value counts only whiffs that ran to their let-go ('run'; a
        # whiff cancelled first never got the whiff recovery), from the plain totals in older move_obs rows.
        # with no block, the whiff total is the move's (a throw's or command grab's hit runs into its cinematic); a move
        # that mostly grabs takes its whiff total first too
        contact = _vals(obs, 'total', 'block') + _vals(obs, 'total', 'parry')
        grabs = sum(_vals(obs, 'contact', 'grab').values())
        if mkind == 'throw' or grabs > sum(_vals(obs, 'contact', 'block').values()) + sum(_vals(obs, 'contact', 'parry').values()):
            contact = C.Counter()
        whiff = _vals(obs, 'run', 'whiff') if 'run' in obs else _vals(obs, 'total', 'whiff')
        whiff = C.Counter({k: n for k, n in whiff.items() if isinstance(k, int) and k > 0})   # a super's freeze can read below 0
        v, nm, n = _mode(contact)
        vw, nw, n2 = _mode(whiff)
        if v is not None:
            f['total'] = _field(v, nm, n)
            if vw is not None and vw != v: f['total_whiff'] = _field(vw, nw, n2)
        elif vw is not None:
            f['total'] = _field(vw, nw, n2, whiff_only=True)
        else:
            v, nm, n = _mode(_vals(obs, 'total', 'hit') + _vals(obs, 'total', 'grab'))
            if v is not None: f['total'] = _field(v, nm, n)
        if v is not None:
            for oc in ('block', 'hit'):
                vo, no, n3 = _mode(_vals(obs, 'total', oc) + (_vals(obs, 'total', 'grab') if oc == 'hit' else C.Counter()))
                if vo is not None and vo != v: f[f'total_{oc}'] = _field(vo, no, n3)
    if is_proj and 'startup' in f and 'total' in f:
        f['recovery'] = _field(f['total']['value'] - f['startup']['value'], min(f['total']['agree'] * f['total']['n'], f['startup']['agree'] * f['startup']['n']),
                               min(f['total']['n'], f['startup']['n']), note='frames after the projectile appears until the owner can act (total - startup)')
    s_rel = f['startup']['value'] - 1 if 'startup' in f and not is_proj else None
    if not is_proj:
        if air:
            # an air normal: the landing-based advantage, a range that varies with height (T-128); the ground formula's
            # values (the air part's own let-go, not the landing) are never used
            for name, oc in (('block_adv', 'block'), ('hit_adv', 'hit'), ('ch_adv', 'ch'), ('pc_adv', 'pc')):
                x = height_field(obs, oc)
                if x: f[name] = x
        else:
            for name, kind, states in (('block_adv', 'block', ('normal',)), ('block_adv_dr', 'block', ('dr',)),
                                       ('block_adv_burnout', 'block', ('burnout',)), ('hit_adv', 'hit', ('normal',)),
                                       ('hit_adv_dr', 'hit', ('dr',)), ('ch_adv', 'ch', ('normal',)), ('pc_adv', 'pc', ('normal',))):
                x = adv_field(obs, kind, states, s_rel)
                if x: f[name] = x
            if special:
                for name, oc in (('block_adv', 'block'), ('hit_adv', 'hit')):
                    x = spacing_field(obs, oc, 'height' if aerial else 'spacing')
                    if x:
                        if (f.get(name) or {}).get('value') is not None: x['first'] = f[name]['value']
                        f[name] = x
            # active frames from the meaty spread, recovery from them (T-128): total = startup + active + recovery - 1
            # (the convention margin_frame follows), so recovery = total - startup - active + 1, on contact and on whiff
            act = active_field(obs, f, s_rel) if mkind in (None, 'normal') and not special else None
            if act:
                f['active'] = act
                if not act['few'] and 'total' in f and 'startup' in f and not f['total'].get('whiff_only'):
                    rec = f['total']['value'] - f['startup']['value'] - act['value'] + 1
                    n_r = min(f['total']['n'], act['n'])
                    f['recovery'] = _field(rec, n_r, n_r, kind='range', note='total - startup - active + 1 (on contact)')
                    if 'total_whiff' in f:
                        f['recovery_whiff'] = _field(f['total_whiff']['value'] - f['startup']['value'] - act['value'] + 1,
                                                     f['total_whiff']['n'], f['total_whiff']['n'], kind='range', note='total on whiff - startup - active + 1')
                # the best meaty: the move's last active frame, k - 1 = active - 1 frames on top of the normal value
                # (internal until shog decides on showing 'meaty up to +X')
                for name, base in (('meaty_block_adv', 'block_adv'), ('meaty_hit_adv', 'hit_adv')):
                    b = f.get(base) or {}
                    if b.get('value') is not None and not b.get('varies') and not b.get('few'):
                        f[name] = _field(state_value(b['value'], 'block' if base == 'block_adv' else 'hit', (), frame=act['value']),
                                         act['n'], act['n'], kind='range', few=act['few'], active=act['value'])
        fx = {hk: _vals(obs, 'fx', hk, idx=1) for hk in ('hit', 'ch', 'pc')}
        for hk, cnt in fx.items():
            if cnt:
                v, nm, n = _mode(cnt)
                f[f'effect_{hk}'] = _field(v, nm, n, kind='text', counts=dict(cnt.most_common()))
        if fx['hit']:
            v, nm, n = _mode(fx['hit'])
            if v != 'ground':
                f['on_hit'] = _field(v, nm, n, kind='text')
        else:
            oh = _vals(obs, 'onhit', idx=0)
            if oh:
                v, nm, n = _mode(oh)
                if v in ('kd', 'air'):
                    f['on_hit'] = _field({'kd': 'knockdown', 'air': 'launch'}[v], nm, n, kind='text')
    # damage: the whole move's (dmg_total, every hit of the instance); damage_first: its first hit, when that differs
    for name, tag in (('damage', 'hit'), ('damage_ch', 'ch'), ('damage_pc', 'pc')):
        v, nm, n = _mode(_vals(obs, 'dmg_total', tag) or _vals(obs, 'dmg', tag))
        if v is not None: f[name] = _field(v, nm, n)
    v, nm, n = _mode(_vals(obs, 'dmg', 'hit'))
    if v is not None and v != (f.get('damage') or {}).get('value'): f['damage_first'] = _field(v, nm, n)
    if scale_raw:
        rat = C.Counter()
        for key, n in (obs.get('scale2') or {}).items():
            nid, val = _parse(key)[:2]
            raw = scale_raw.get(nid)
            if raw and val is not None:
                rat[int(round(100 * val / raw / 5.0) * 5)] += n
        v, nm, n = _mode(rat)
        if v is not None: f['starter_scaling'] = _field(v, nm, n, note="the next hit's damage after this move as a combo's first hit, % of its own damage")
    for name, kind, tag in (('drive_damage_block', 'drv', 'block_dmg'), ('drive_gain_block', 'drv', 'block_gain'),
                            ('drive_gain_hit', 'drv', 'hit_gain'), ('drive_damage_hit', 'drv', 'hit_dmg'), ('drive_damage_pc', 'drv', 'pc_dmg'),
                            ('super_gain_block', 'sup', 'block_own'), ('super_gain_hit', 'sup', 'hit_own'),
                            ('super_gain_opp_block', 'sup', 'block_tgt'), ('super_gain_opp_hit', 'sup', 'hit_tgt'),
                            ('hitstop_block', 'hitstop', 'block'), ('hitstop_hit', 'hitstop', 'hit')):
        v, nm, n = _mode(_vals(obs, kind, tag))
        if v is None: continue
        if name in ('drive_damage_hit', 'drive_damage_pc'):
            if v == 0: continue
            v = -v   # FocusTgt is the victim's Drive change (negative): shown as damage
        f[name] = _field(v, nm, n)
    for kind, field in KD_FIELD.items():
        vals = _vals(obs, 'kd', kind)
        v, nm, n = _mode(vals)
        if v is not None:
            f[field] = _field(v, nm, n, lo=min(vals), hi=max(vals))
    cc = _vals(obs, 'cancel', idx=0)
    if cc:
        f['cancels'] = _field(', '.join(f'{k} {n}' for k, n in cc.most_common()), sum(cc.values()), sum(cc.values()), kind='text')
    return f


# ---------------------------------------------------------------- input notation and labels

def _label(name, char, A):
    return A.pretty(name, char) if name else None


def base_label(label):
    return re.sub(r' \((L|M|H|OD)\)$', '', label or '')


def notation(char, name, label, strength, od, button, motion, parts_names=(), aliases=None):
    """Input notation (P3: 5MP, 236LK, 623KK, LPLK) for a root id, or None. Ours: the normal's own name, the label's input
    in parentheses (target combos), the throw's direction, the character's aliases (frame_data, ours) with the strength
    from the id map, else the motion and button voted from the captures."""
    lab = label or ''
    if re.fullmatch(r'(j\.)?[1-9]?[LMH][PK]', lab):
        return lab
    m = re.search(r'\(([1-9j][^()]*~[^()]*)\)', lab)
    if m:
        return m.group(1)
    if name and name.startswith('NG'):
        names = [name] + list(parts_names)
        if any(n.startswith('NGA_4') for n in names): return '4LPLK'
        if any(n.startswith(('NGA_8', 'NGS_AIR')) for n in names): return 'j.LPLK'
        return 'LPLK'
    if name and name.startswith('ATK_CTA_4'): return '6HPHK'
    if name and re.fullmatch(r'ATK_CTA(_\w+)?', name) and not DRIVE_RUSH.search(name): return 'HPHK'
    al = (aliases or {}).get(base_label(lab)) or (aliases or {}).get(lab)
    btn = button if button in ('P', 'K') else None
    if not al and motion and btn:
        al = f'{motion}?{btn}'
    if not al:
        return None
    if '?' in al:
        if od:
            return re.sub(r'\?([PK])', lambda x: x.group(1) * 2, al)
        if strength in ('L', 'M', 'H'):
            return al.replace('?', strength)
        return al.replace('?', '')
    return al


def kind_of(name, A, char):
    if not name: return 'other'
    if name.startswith('NG'): return 'throw'
    if name.startswith(('SA', 'CAA')): return 'super'
    if name.startswith('ATK_CTA'): return 'drive'
    if A.special_split(name)[0] or name.startswith('SP'): return 'special'
    if name.startswith('ATK_'): return 'normal'
    return 'unique'


# ---------------------------------------------------------------- build

def _patch_moves(patch, folder=FRAME_DATA):
    """{(char, move id)} the hand-checked patch-notes file names as changed in `patch` (Q9), and the file's entries."""
    p = os.path.join(folder, PATCH_MOVES.format(patch=patch))
    if not os.path.exists(p): return set(), []
    d = json.load(open(p, encoding='utf-8'))
    out = set()
    for e in d.get('moves') or []:
        if e.get('marks', True) is False: continue
        for i in e.get('ids') or []:
            out.add((e['char'], int(i)))
    return out, d.get('moves') or []


def _load_obs(con, patches=None):
    """{(patch, char, move id): {'name': Counter, 'obs': {kind: Counter}}} from move_obs joined with sets.patch (sets on one
    patch only; 'mixed' and untagged sets are left out)."""
    q = ('SELECT s.patch, o.char, o.move_id, o.name, o.obs FROM move_obs o JOIN sets s ON s.set_key = o.set_key '
         "WHERE s.patch IS NOT NULL AND s.patch != 'mixed'")
    out = {}
    for patch, ch, mv, name, ob in con.execute(q):
        if patches and patch not in patches: continue
        a = out.setdefault((patch, ch, mv), {'name': C.Counter(), 'obs': {}})
        if name: a['name'][name] += 1
        for kind, cnt in _dec(ob).items():
            a['obs'].setdefault(kind, C.Counter()).update(cnt)
    return out


def id_map(per, chain_of):
    """The per-patch move id map (actionids.json body) from the merged obs: {patch: {char: {'%04d' id: entry}}}."""
    from . import actionids as AID
    out = {}
    for (patch, ch, mv), a in sorted(per.items()):
        ob = a['obs']
        votes = {k: n for k, n in (ob.get('vote') or {}).items()}
        st = ob.get('start') or {}
        starts = sum(st.values())
        odc = ob.get('od') or {}
        od_starts = odc.get('1', 0)
        od_n = sum(odc.values())
        dec = AID.decide(votes, od_n if od_n else starts, od_starts)
        e = dict(name=a['name'].most_common(1)[0][0] if a['name'] else None, starts=starts, modern_starts=st.get('modern', 0),
                 votes=dict(sorted(votes.items(), key=lambda kv: -kv[1])), **dec, root=None)
        out.setdefault(patch, {}).setdefault(ch, {})['%04d' % mv] = e
    for (patch, ch), parts in chain_of.items():
        for root, pids in parts.items():
            for pid in pids:
                k = '%04d' % pid
                cur = out.setdefault(patch, {}).setdefault(ch, {}).get(k)
                if cur is None or cur['starts'] * 3 < pids[pid]:
                    out[patch][ch][k] = dict(name=(cur or {}).get('name'), starts=(cur or {}).get('starts', 0), status='part',
                                            strength=None, od=False, button=None, n=0, share=0.0, od_share=0.0, votes={},
                                            root='%04d' % root, modern_starts=0)
    return out


def chains(per):
    """{(patch, char): {root id: {part id: times seen}}} from the 'chain' obs (Q4)."""
    out = {}
    for (patch, ch, mv), a in per.items():
        c = C.Counter()
        for key, n in (a['obs'].get('chain') or {}).items():
            pid = _parse(key)[0]
            if pid is not None: c[pid] += n
        if c:
            out.setdefault((patch, ch), {})[mv] = dict(c)
    return out


def build(con=None, patches=None, folder=FRAME_DATA, write_files=True, write_table=True, fat=None, quiet=False):
    """Roll move_obs up per (patch, character, root id): move_frames rows, the export and the id map. Returns the export."""
    import shared_core_analyze as A
    import datetime as dt
    per = _load_obs(con, patches)
    chain_of = chains(per)
    ids = id_map(per, chain_of)
    order = sorted({p for p, _, _ in per})
    part_ids = {(p, ch): {pid for r in roots.values() for pid in r} for (p, ch), roots in chain_of.items()}
    # rows per patch, with carry-forward
    chars = {}
    prev = {}   # (char, id) -> the last patch's move dict
    for patch in order:
        changed, _ = _patch_moves(patch, folder)
        raw_dmg = C.defaultdict(dict)
        for (p, ch, mv), a in per.items():
            if p != patch: continue
            v, _, _ = _mode(_vals(a['obs'], 'dmg', 'hit'))
            if v: raw_dmg[ch][mv] = v
        here = {}
        for (p, ch, mv), a in per.items():
            if p != patch: continue
            ob = a['obs']
            starts = sum((ob.get('start') or {}).values())
            in_parts = sum(r.get(mv, 0) for r in chain_of.get((p, ch), {}).values())
            if starts == 0 or (in_parts and in_parts > 3 * starts):
                continue   # a part of another move (the chain table), not a move of its own
            name = a['name'].most_common(1)[0][0] if a['name'] else None
            e = (ids.get(patch, {}).get(ch) or {}).get('%04d' % mv) or {}
            st = e.get('strength'); od = bool(e.get('od'))
            label = _label(name, ch, A)
            if label:
                label = base_label(label) + (' (OD)' if od else f' ({st})' if st and kind_of(name, A, ch) == 'special' else '')
            pnames = [ (ids.get(patch, {}).get(ch, {}).get('%04d' % q) or {}).get('name') or '' for q in (chain_of.get((p, ch), {}).get(mv) or {})]
            motion = _mode(_vals(ob, 'motion', idx=0))
            mot = motion[0] if motion[0] and motion[2] >= MIN_N and motion[1] / motion[2] >= 0.6 else None
            fd = A.frame_data(ch) or {}
            inp = notation(ch, name, label, st, od, e.get('button'), mot, pnames, fd.get('aliases'))
            knd = kind_of(name, A, ch)
            fields = measure(ob, ch, raw_dmg.get(ch), air=bool(name and name.startswith('ATK_8')) or bool(ob.get('air')),
                             special=knd in ('special', 'super'), kind=knd, aerial=bool(inp and str(inp).startswith('j.')))
            for fk in ('reach', 'reach_vs_move'):
                r = (fd.get(fk) or {}).get(inp) if inp else None
                if r and isinstance(r, list) and len(r) >= 3:
                    fields[fk] = _field(r[0], r[2], r[2], kind='dist', hi=r[1], note='p90 / max contact distance (units; 2 units = 1 square), all patches (whiff_reach.py)')
            modern = (ob.get('start') or {}).get('modern', 0)
            here[(ch, mv)] = dict(id=mv, name=name, label=label, input=inp, kind=knd, strength=st, od=od,
                                  id_status=e.get('status'), starts=starts, modern_share=round(modern / starts, 3) if starts else 0,
                                  parts=sorted((chain_of.get((p, ch), {}).get(mv) or {}), key=lambda q: -chain_of[(p, ch)][mv][q])[:8],
                                  fields=fields, patch=patch)
        # carry-forward (F4) and the patch-notes marks (Q9)
        for key, old in prev.items():
            cur = here.get(key)
            if cur is None:
                cur = dict(old, fields={}, starts=0, patch=patch)
                here[key] = cur
            for fk, fv in old['fields'].items():
                if FIELD_KIND.get(fk) == 'dist': continue
                mine = cur['fields'].get(fk)
                agreeing = round((mine['agree'] or 0) * mine['n']) if mine else 0
                if mine and agreeing >= CARRY_N:
                    if key in changed and fv.get('value') != mine.get('value'):
                        mine['was'] = fv.get('value')
                    continue
                cv = dict(fv)
                cv['carried'] = fv.get('carried') or old['patch']
                if key in changed: cv['changed'] = patch
                if mine: cv['new'] = {k: mine[k] for k in ('value', 'n') if k in mine}
                cur['fields'][fk] = cv
        for key, mv in here.items():
            if key in changed:
                mv['changed_in'] = patch
        prev = {k: dict(v) for k, v in here.items()}
        for (ch, mvid), mv in here.items():
            chars.setdefault(ch, {}).setdefault(patch, []).append(mv)
    # variants: two ids with one input -> the one with fewer starts is a variant of the other
    for ch, by in chars.items():
        for patch, mvs in by.items():
            seen = {}
            for mv in sorted(mvs, key=lambda m: -m['starts']):
                if mv['input'] and mv['input'] in seen:
                    mv['variant_of'] = seen[mv['input']]
                elif mv['input']:
                    seen.setdefault(mv['input'], mv['id'])
            mvs.sort(key=lambda m: (('normal', 'throw', 'drive', 'unique', 'special', 'super', 'other').index(m['kind']), m['input'] or '~', m['id']))
    export = dict(version=VERSION, built=dt.date.today().isoformat(), patches=order,
                  source='SHOTOKAN: measured from replay captures (T-114). Keyed by the game action id; values per patch.',
                  thresholds=dict(min_n=MIN_N, min_agree=MIN_AGREE, min_n_dist=MIN_N_DIST, carry_n=CARRY_N, publish_agree=PUBLISH_AGREE),
                  fields={k: v for k, v in FIELDS if k not in INTERNAL_FIELDS}, not_measured=list(NOT_MEASURED),
                  formula=FORMULA_NOTE, damage_formula=DAMAGE_FORMULA_NOTE, characters=chars)
    rep = check(export, fat=fat, folder=folder)
    if write_table and con is not None:
        _write_table(con, chars)   # the table is internal (sf6.db): it keeps the withheld fields; the export drops them
    gate = {fk: (r['agree'] >= PUBLISH_AGREE if r['n'] else None) for fk, r in rep['fields'].items()}
    export['gate'] = {fk: ('publish' if g else 'withheld' if g is False else 'no cross-check') for fk, g in gate.items()}
    # withheld from the export (Q5 / P4: publish nothing whose cause is unknown): a field under the 85% gate, and a move's
    # value that disagrees with its wiki / FAT reference (the same value on any patch); the table keeps both
    bad = rep.get('bad') or {}
    # the state formula's internal check (T-128): before the internal fields leave the export
    formula = formula_report(chars)
    for ch, by in chars.items():
        for mvs in by.values():
            for mv in mvs:
                mv['withheld'] = sorted(fk for fk, fv in mv['fields'].items() if export['gate'].get(fk) == 'withheld'
                                        or (ch, mv['id'], fk) in bad and bad[(ch, mv['id'], fk)] == fv.get('value'))
                for fk in mv['withheld']:
                    mv['fields'].pop(fk, None)
                public_fields(mv['fields'])
                mv['withheld'] = [fk for fk in mv['withheld'] if fk not in INTERNAL_FIELDS]   # T-130: not even the names
    export['gate'] = {fk: g for fk, g in export['gate'].items() if fk not in INTERNAL_FIELDS}
    if write_files:
        os.makedirs(folder, exist_ok=True)
        _write_json(os.path.join(folder, EXPORT), export)
        _write_json(os.path.join(folder, ID_MAP), dict(version=VERSION, built=export['built'], rules=dict(
            min_votes=__import__('shotokan.actionids', fromlist=['x']).MIN_VOTES, min_share=MIN_AGREE, od_share=0.5),
            note='Per patch and character: the game action id -> strength (Classic input vote), OD (2-bar drain), button, '
                 'status (pure / shared / od / unknown / part) and the counts. Built by cli.py frames build (T-114 / T-117).',
            patches=ids))
    export['_check'] = rep
    export['_formula'] = formula
    return export


def _write_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write('\n')
    os.replace(tmp, path)


TABLE_COLS = ('patch', 'char', 'move_id', 'input', 'label', 'kind', 'strength', 'field', 'value', 'n', 'agree', 'lo', 'hi',
              'few', 'carried_from', 'changed_in', 'varies')


def _write_table(con, chars):
    con.execute('DELETE FROM move_frames')
    rows = []
    for ch, by in chars.items():
        for patch, mvs in by.items():
            for mv in mvs:
                st = 'OD' if mv['od'] else mv['strength']
                for fk, fv in mv['fields'].items():
                    val = fv.get('value')
                    rows.append((patch, ch, mv['id'], mv['input'], mv['label'], mv['kind'], st, fk,
                                 val if not isinstance(val, (dict, list)) else json.dumps(val), fv.get('n'), fv.get('agree'),
                                 fv.get('lo'), fv.get('hi'), int(bool(fv.get('few'))), fv.get('carried'), fv.get('changed'),
                                 fv.get('varies')))
    con.executemany(f"INSERT INTO move_frames ({','.join(TABLE_COLS)}) VALUES ({','.join('?' * len(TABLE_COLS))})", rows)
    return len(rows)


# ---------------------------------------------------------------- the cross-check (P4, internal: F9)

CHECK_FIELDS = {
    # our field: (wiki source in frame_data, FAT key)
    'startup': ('frames:0', 'startup'), 'total': ('frames:total', 'total'), 'block_adv': ('block_adv', 'onBlock'),
    'active': ('frames:1', 'active'), 'recovery': ('frames:2', 'recovery'),   # T-128: from the meaty spread
    'hit_adv': ('hit:1', 'onHit'), 'pc_adv': (None, 'onPC'),
    # out of a Drive Rush: the normal value + 4 (the game's rule; FAT's DRoB / DRoH are a Drive Rush cancel's advantage,
    # another thing, never compared)
    'block_adv_dr': ('block_adv+4', 'onBlock+4'), 'hit_adv_dr': ('hit:1+4', 'onHit+4'),
    'damage': (None, 'dmg'), 'drive_damage_block': (None, 'DDoB'), 'drive_gain_hit': (None, 'DGain'),
    'super_gain_hit': (None, 'SelfSoH'), 'super_gain_block': (None, 'SelfSoB'), 'super_gain_opp_hit': (None, 'OppSoH'),
    'super_gain_opp_block': (None, 'OppSoB'), 'hitstop_block': (None, 'hitstop'), 'hitstop_hit': (None, 'hitstop'),
}
FAT_NAMES = {'A.K.I.': 'aki', 'C.Viper': 'cviper', 'Chun-Li': 'chunli', 'Dee Jay': 'deejay', 'E.Honda': 'ehonda', 'M.Bison': 'mbison'}


def default_fat():
    """The newest local FAT frame data copy (work\\fat-framedata-*\\SF6FrameData.json; internal cross-check only), or None."""
    import glob
    import paths
    c = sorted(glob.glob(os.path.join(paths.HOME, 'work', 'fat-framedata-*', 'SF6FrameData.json')))
    return c[-1] if c else None


def _num(v):
    if isinstance(v, bool) or v is None: return None
    if isinstance(v, (int, float)): return int(v)
    m = re.match(r'\s*([+-]?\d+)', str(v))
    return int(m.group(1)) if m else None


def _ref(char, inp, field, fat_by):
    """Reference values for (char, input, field): list of (source, value)."""
    import shared_core_analyze as A
    out = []
    w, fk = CHECK_FIELDS.get(field, (None, None))
    fd = A.frame_data(char) or {}
    plus = 0
    if w and '+' in w:
        w, p_ = w.split('+'); plus = int(p_)
    if fk and '+' in fk:
        fk, p_ = fk.split('+'); plus = int(p_)
    if w:
        src, _, idx = w.partition(':')
        v = (fd.get(src) or {}).get(inp)
        if v is not None:
            if idx == 'total' and isinstance(v, list) and len(v) >= 3 and all(isinstance(x, int) for x in v[:3]):
                out.append(('wiki', v[0] + v[1] + v[2] - 1))
            elif idx and isinstance(v, list) and len(v) > int(idx if idx.isdigit() else 0) and idx.isdigit():
                n = _num(v[int(idx)])
                if n is not None: out.append(('wiki', n))
            elif not idx:
                n = _num(v)
                if n is not None: out.append(('wiki', n))
    if fk and fat_by:
        mv = (fat_by.get(A._norm(char)) or {}).get(inp)
        if mv and mv.get(fk) is not None:
            n = _num(mv[fk])
            if n is not None and not (field == 'drive_gain_hit' and n < 0):   # an OD move's / Drive Impact's cost, not a gain
                out.append(('FAT', n))
    return [(s_, v + plus) for s_, v in out]


def check(export, fat=None, folder=FRAME_DATA):
    """Agreement of our measured values with the wiki (local frame_data) and FAT, per field and per character. Internal
    (F9): the report names the disagreements; nothing of it is exported. Returns {'fields': {field: {agree, n}},
    'chars': {char: {field: (agree, n)}}, 'lines': [text]}."""
    fat_by = {}
    fp = fat if fat else None
    if fp and os.path.exists(fp):
        try:
            raw = json.load(open(fp, encoding='utf-8'))
            import shared_core_analyze as A
            for c, d in raw.items():
                mv = {}
                for grp in (d.get('moves') or {}).values():
                    for m in grp.values():
                        if m.get('numCmd'): mv.setdefault(m['numCmd'], m)
                fat_by[A._norm(FAT_NAMES.get(c, c))] = mv
        except (OSError, ValueError):
            fat_by = {}
    per_field = C.defaultdict(lambda: [0, 0]); per_char = C.defaultdict(lambda: C.defaultdict(lambda: [0, 0]))
    diffs, bad = [], {}
    for ch, by in sorted(export.get('characters', {}).items()):
        # compared on the patch the references describe (REFERENCE_PATCH), else the character's newest
        pt = REFERENCE_PATCH if REFERENCE_PATCH in by else (sorted(by)[-1] if by else None)
        for mv in by.get(pt, []):
            if not mv.get('input') or mv.get('variant_of'): continue
            for fk in CHECK_FIELDS:
                fv = mv['fields'].get(fk)
                if not fv or fv.get('carried') or fv.get('few') or fv.get('varies'): continue   # T-128: a range has no one value to compare
                if fk == 'recovery' and (mv['fields'].get('startup') or {}).get('source_kind'): continue   # a projectile's own convention (unchanged, T-128 point 7)
                refs = _ref(ch, mv['input'], fk, fat_by)
                if not refs: continue
                # total / recovery: ours on contact with the whiff value apart (T-128); the references give one number with
                # either convention, so a match on either counts
                alt = (mv['fields'].get(fk + '_whiff') or {}).get('value') if fk in ('total', 'recovery') else None
                ok = any(v == fv['value'] or (alt is not None and v == alt) for _, v in refs)
                per_field[fk][0] += ok; per_field[fk][1] += 1
                per_char[ch][fk][0] += ok; per_char[ch][fk][1] += 1
                if not ok:
                    bad[(ch, mv['id'], fk)] = fv['value']
                    diffs.append(f"  {ch} {mv['input']} ({mv['label']}, id {mv['id']}) {fk}: ours {fv['value']} (n {fv['n']}, "
                                 f"agree {fv['agree']}) vs " + ', '.join(f'{s} {v}' for s, v in refs))
    fields = {fk: dict(agree=round(a / n, 3) if n else 0.0, n=n) for fk, (a, n) in per_field.items()}
    for fk in FIELD_KIND:
        fields.setdefault(fk, dict(agree=0.0, n=0))
    L = [f"frames check (T-114 P4, internal: never published, F9) built {export.get('built')}; FAT: {fp or 'not given'}",
         f'A field with a cross-check publishes at {int(PUBLISH_AGREE * 100)}%+ agreement (compared: measured values with '
         f'n >= {MIN_N} and {int(MIN_AGREE * 100)}%+ agreement, not carried, on patch {REFERENCE_PATCH}).', '',
         'Per field (agree / compared):']
    for fk, _ in FIELDS:
        r = fields[fk]
        L.append(f"  {fk:<24} {('%5.1f%%' % (100 * r['agree'])) if r['n'] else '    - '}  {r['n']:>5}   "
                 f"{'publish' if r['n'] and r['agree'] >= PUBLISH_AGREE else 'WITHHELD' if r['n'] else 'no cross-check'}")
    L += ['', 'Per character (field agree/compared):']
    for ch in sorted(per_char):
        L.append(f'  {ch}: ' + ', '.join(f"{fk} {a}/{n}" for fk, (a, n) in sorted(per_char[ch].items())))
    L += ['', f'Disagreements ({len(diffs)}):'] + diffs
    return dict(fields=fields, chars={c: {f: tuple(v) for f, v in d.items()} for c, d in per_char.items()}, lines=L, bad=bad)


# ---------------------------------------------------------------- reading it back

def load_export(folder=FRAME_DATA):
    p = os.path.join(folder, EXPORT)
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def fmt_adv(v):
    """One advantage field as the page shows it (T-128): '+3', 'few samples', '-3 (best 0, varies with spacing)',
    '+2 to +6 (varies with height)'. None for no field."""
    if not v: return None
    sg = lambda x: f'{x:+d}' if isinstance(x, int) else str(x)
    if v.get('varies') == 'height':
        rng = sg(v['lo']) if v['lo'] == v['hi'] else f"{sg(v['lo'])} to {sg(v['hi'])}"
        return f"{rng} (varies with height)" + (' few samples' if v.get('few') else '')
    if v.get('varies') == 'spacing':
        return f"{sg(v['value'])} (best {sg(v.get('best'))}, varies with spacing)" + (' few samples' if v.get('few') else '')
    if v.get('few') or v.get('value') is None:
        return 'few samples'
    return sg(v['value'])


def show(export, char, patch=None):
    by = (export.get('characters') or {}).get(char)
    if not by: return f'no measured moves for {char}'
    patch = patch or sorted(by)[-1]
    L = [f'{char}, patch {patch}: {len(by[patch])} moves (measured from captures; X(Y) = on contact (on whiff); * few samples, '
         f'~ carried, ! changed in patch)']

    def num(f, k):
        v = f.get(k)
        if not v or v.get('value') is None: return None
        return v['value']

    def mark(f, *ks):
        vs = [f.get(k) or {} for k in ks]
        return ('*' if any(v.get('few') for v in vs if v) else '') + ('~' if any(v.get('carried') for v in vs) else '') + ('!' if any(v.get('changed') for v in vs) else '')

    L.append(f"  {'input':<10} {'label':<30} {'id':>5} {'start':>6} {'active':>6} {'recovery':>9} {'total':>9} {'block':>26} {'hit':>26} {'dmg':>6} {'n':>5}")
    for mv in by[patch]:
        f = mv['fields']
        tot = f.get('total') or {}
        total = (f"({tot['value']})" if tot.get('whiff_only') else xy(num(f, 'total'), num(f, 'total_whiff'))) if tot else None
        rec = xy(num(f, 'recovery'), num(f, 'recovery_whiff'))
        L.append(f"  {(mv['input'] or '-'):<10} {(mv['label'] or mv['name'] or '')[:30]:<30} {mv['id']:>5} "
                 f"{(str(num(f, 'startup') or '-') + mark(f, 'startup')):>6} {(str(num(f, 'active') or '-') + mark(f, 'active')):>6} "
                 f"{((rec or '-') + mark(f, 'recovery')):>9} {((total or '-') + mark(f, 'total')):>9} "
                 f"{(fmt_adv(f.get('block_adv')) or '-'):>26} {(fmt_adv(f.get('hit_adv')) or '-'):>26} {str(num(f, 'damage') or '-'):>6} {mv['starts']:>5}"
                 + (f"  (variant of {mv['variant_of']})" if mv.get('variant_of') else ''))
    return '\n'.join(L)


# ---------------------------------------------------------------- patch notes -> move ids (Q9: a draft for a hand check)

ARROWS = {'↓': '2', '↙': '1', '←': '4', '↖': '7', '↑': '8', '↗': '9', '→': '6', '↘': '3'}
BUTTONS = (('2 Punches', 'PP'), ('2 Kicks', 'KK'), ('Light Punch', 'LP'), ('Medium Punch', 'MP'), ('Heavy Punch', 'HP'),
           ('Light Kick', 'LK'), ('Medium Kick', 'MK'), ('Heavy Kick', 'HK'), ('Punch', 'P'), ('Kick', 'K'), ('P', 'P'), ('K', 'K'))
STRENGTH_WORDS = (('Normal/Overdrive', 'LMHO'), ('Light or Overdrive', 'LO'), ('Medium/Overdrive', 'MO'), ('Normal', 'LMH'),
                  ('Overdrive', 'O'), ('Light', 'L'), ('Medium', 'M'), ('Heavy', 'H'))
STANCE = (('Standing ', '5'), ('Crouching ', '2'), ('Jumping ', 'j.'))
UNSURE = re.compile(r'Modern Controls|Assisted Combo|SP/|Drink level|during|Hold|Boosted|Denjin|Cancel|2nd Attack|3rd Attack|>|Critical Art', re.I)


def _char_key(name, chars):
    import shared_core_analyze as A
    n = A._norm(name).replace('edmond', 'e')
    for c in chars:
        if A._norm(c) == n: return c
    return None


def _title_inputs(title):
    """(move name, [candidate inputs], strengths string, note) from a Buckler patch-notes title."""
    t = re.sub(r'<br>', ' || ', title)
    name, _, cmd = t.partition(' || ')
    name = name.strip(); cmd = cmd.strip().strip('()')
    sts = ''
    core = name
    for w, code in STRENGTH_WORDS:
        if core.startswith(w + ' '):
            sts = code; core = core[len(w) + 1:]; break
    for w, d in STANCE:
        if core.startswith(w):
            btn = next((b for word, b in BUTTONS[2:8] if core[len(w):].startswith(word)), None)
            if btn: return core, [d + btn], sts, None
    if not cmd:
        if core.startswith('Drive Reversal'): return core, ['6HPHK'], sts, None
        if core.startswith('Drive Impact'): return core, ['HPHK'], sts, None
        return core, [], sts, 'no input in the title'
    m = re.match(r'Charge (\S), then (\S)\+(.+)$', cmd)
    if m:
        mot = f'[{ARROWS.get(m.group(1), "?")}]{ARROWS.get(m.group(2), "?")}'; rest = m.group(3)
    else:
        mot = ''.join(ARROWS.get(ch, '') for ch in cmd.split('+')[0]) if '+' in cmd else ''
        rest = cmd.split('+', 1)[1] if '+' in cmd else cmd
    rest = rest.split(' during')[0].split(' >')[0].strip()
    btns = []
    for part in re.split(r' or | and ', rest):
        part = part.strip().replace('Hold ', '')
        b = next((code for word, code in BUTTONS if part == word or part.startswith(word + ' ') or part == word), None)
        if b: btns.append(b)
    if not btns and '>' in cmd:   # a target combo: Heavy Punch > Heavy Kick
        seq = [next((code for word, code in BUTTONS[2:8] if p.strip().startswith(word)), None) for p in cmd.split('>')]
        if all(seq):
            return core, ['~'.join(seq)], sts, 'target combo'
    out = []
    for b in btns:
        if b in ('PP', 'KK'):
            out.append(mot + b)
        elif b in ('P', 'K'):
            for s_ in (sts.replace('O', '') or 'LMH'):
                out.append(mot + s_ + b)
            if 'O' in sts: out.append(mot + b * 2)
        else:
            out.append(mot + b)
    if 'O' in sts and not any(x.endswith(('PP', 'KK')) for x in out) and btns:
        out.append(mot + btns[0][-1] * 2)
    if sts == 'O':
        out = [x for x in out if x.endswith(('PP', 'KK'))] or out
    return core, out, sts, None


def draft_patch_moves(notes_path, patch, export):
    """A draft of frame_data\\patch_moves_<patch>.json from a saved Buckler battle_change JSON: each move named in the
    patch notes, matched to the move ids of the patch before by input notation (and super / Drive moves by name), with
    `uncertain` set where the match needs a look (Modern-control entries, follow-ups, holds, drink levels, no input or no
    id found, several ids where one was expected). shog checks it by hand (Q9); `marks: false` keeps an entry from marking
    its moves changed (bug fixes on Modern inputs)."""
    notes = json.load(open(notes_path, encoding='utf-8'))
    chars = export.get('characters') or {}
    out = []
    for f in notes.get('fighter') or []:
        ch = _char_key(f.get('fighter_id', ''), chars)
        by = chars.get(ch) or {}
        before = [p for p in sorted(by) if p < str(patch)]
        mvs = by.get(before[-1] if before else (sorted(by)[-1] if by else None), [])
        for e in f.get('detail') or []:
            title = re.sub(r'\s*<br>\s*', ' ', e.get('title') or '').strip()
            cats = {b.get('category') for b in e.get('body') or []}
            kind = 'fix' if cats == {'不具合修正'} else 'adjust+fix' if '調整・不具合修正' in cats else 'adjust'
            core, inputs, sts, note = _title_inputs(e.get('title') or '')
            ids = []
            if inputs:
                ids = [mv['id'] for mv in mvs if mv.get('input') in inputs or (note == 'target combo' and mv.get('input') and mv['input'].endswith(inputs[0].split('~', 1)[1]) and inputs[0].split('~')[0] in mv['input'])]
            sa = re.match(r'Super Art (\d)', core)
            if not ids and sa:
                ids = [mv['id'] for mv in mvs if (mv.get('label') or '').startswith(f'SA{sa.group(1)} ') and not mv.get('variant_of')]
            if not ids:   # by name: the title's move name in our label
                key = re.sub(r'\s*\(.*?\)', '', core).strip().lower()
                ids = [mv['id'] for mv in mvs if key and key in base_label(mv.get('label') or '').lower()]
                if ids: note = (note + '; ' if note else '') + 'matched by name only'
            unsure = bool(UNSURE.search(title)) or not ids or bool(note)
            exp = len(inputs) if inputs else 1
            if ids and len(ids) > exp + sum(1 for mv in mvs if mv['id'] in ids and mv.get('variant_of')):
                unsure = True; note = (note + '; ' if note else '') + 'more ids than inputs'
            out.append(dict(char=ch or f.get('fighter_id'), title=title, kind=kind, inputs=inputs, ids=sorted(ids),
                            labels=sorted({mv.get('label') or '' for mv in mvs if mv['id'] in ids}),
                            uncertain=unsure, note=note, marks=not (kind == 'fix' and re.search(r'Modern Controls', title))))
    return dict(patch=str(patch), source=os.path.basename(notes_path), checked=False,
                note=('Draft (cli.py frames patchmap): each patch-notes move matched to move ids by input notation from our '
                      'move_frames, uncertain ones marked. Check by hand, fix ids, then set checked to true. marks: false = the '
                      "entry doesn't mark its moves changed (e.g. a Modern-input bug fix)."),
                moves=out)


# ---------------------------------------------------------------- the T-117 check

def verify_labels(limit=300, seed=17, files=None):
    """Special strengths on a sample of captures: the rule before T-117 (input on every side; SF6_STRENGTH_LEGACY) against
    the new one (Classic: the input, unchanged; Modern: the id map, then the name), per start, Classic and Modern sides apart, and both
    against the id map's own strength for ids it pins. Read-only. Returns text."""
    import glob, random
    import paths
    import shared_core_analyze as A
    from . import actionids as AID
    files = list(files) if files else sorted(glob.glob(os.path.join(paths.REPLAYS, '*.json.gz')))
    random.Random(seed).shuffle(files)
    files = files[:limit]
    tally = {c: C.Counter() for c in ('classic', 'modern')}
    changed = C.Counter()

    def labels(path, legacy):
        old = os.environ.pop('SF6_STRENGTH_LEGACY', None)
        if legacy: os.environ['SF6_STRENGTH_LEGACY'] = '1'
        try:
            d = A.load_capture(path); ch, mn = A.label_capture(d)
        finally:
            os.environ.pop('SF6_STRENGTH_LEGACY', None)
            if old is not None: os.environ['SF6_STRENGTH_LEGACY'] = old
        fr, info = d['frames'], d.get('info') or {}
        out = {}
        for s in ('p1', 'p2'):
            for k in range(1, len(fr)):
                a, b = fr[k].get(s) or {}, fr[k - 1].get(s) or {}
                if a.get('raw_action_id') == b.get('raw_action_id'): continue
                raw = (d.get('raw_move_names') or {}).get(s, {}).get('%04d' % (a.get('raw_action_id') or 0), '')
                if not A.special_split(raw)[0]: continue
                lab = A.pretty((mn.get(s) or {}).get('%04d' % a['action_id'], ''), ch[s]) or ''
                m = re.search(r'\((L|M|H|OD)\)$', lab)
                out[(s, k)] = (ch[s], a.get('raw_action_id'), m.group(1) if m else None, info.get(f'{s}_control') == 1, lab)
        return out, info

    for p in files:
        try:
            new, info = labels(p, False)
            old, _ = labels(p, True)
        except Exception:
            continue
        rp = AID.patch_of_replay(info.get('replay_id'))
        for key, (ch, rid, st_new, modern, lab) in new.items():
            st_old = (old.get(key) or (None, None, None))[2]
            t = tally['modern' if modern else 'classic']
            t['starts'] += 1
            t['same' if st_old == st_new else 'changed'] += 1
            if st_old != st_new and not modern: changed[(ch, base_label(lab), st_old, st_new)] += 1
            ms = AID.strength(ch, rid, rp)
            if ms and (st_new or st_old):   # ids whose label carries a strength (the map pins normals and strengthless specials too)
                t['pinned'] += 1
                t['old_agrees'] += st_old == ms
                t['new_agrees'] += st_new == ms
    L = [f'T-117 label check on {len(files)} captures (seed {seed}): special starts, the rule before (input everywhere) vs now (Classic: input; Modern: id map > name)']
    for c in ('classic', 'modern'):
        t = tally[c]
        pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
        L.append(f"  {c}: {t['starts']} starts; same label {t['same']} ({pct(t['same'], t['starts'])}), changed {t['changed']}; "
                 f"on ids the map pins ({t['pinned']}): before {pct(t['old_agrees'], t['pinned'])} agreed with the id, now {pct(t['new_agrees'], t['pinned'])}")
    if changed:
        L.append('  Classic labels that changed (character, move, before -> now: starts):')
        for (ch, mv, a, b), n in changed.most_common(25):
            L.append(f'    {ch} {mv}: {a} -> {b}: {n}')
    return '\n'.join(L)
