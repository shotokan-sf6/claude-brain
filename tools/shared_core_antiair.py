"""Jump-ins and anti-airs for shared_core_analyze.py: every jump toward the opponent, what it led to, and whether the
defender was free to anti-air it.

A jump starts on a BAS_JUMP_<F|N|B>_START action and ends when the jumper is back on the ground (posY ~ 0). Back jumps
are left out. A forward or neutral jump counts as a jump-in when something happened (contact either way) or it landed
within IN_RANGE of the defender (centre to centre; round start is 3.0 apart). Results, by the first thing that happened:
  anti-air      the jumper was hit in the air by a grounded defender
  air-to-air    the jumper was hit in the air by an airborne defender (counts as answered)
  trade         both were hit on the same frame
  parried       the defender Drive Parried the jump-in attack: a regular parry (blockstun)
  perfect parried  a perfect parry of it. That leaves no blockstun, so it is read from the capture's ParryJust stat (T-292;
                before, the jump read empty, or landing punished when the punish hit). A strike, or a projectile thrown in
                this jump: a fireball thrown before it and perfect parried under it isn't the jump's result, and the jump's
                own contact after it still decides
  hit           the jump-in attack hit the defender
  blocked       the defender blocked it (the jumper lands plus and starts offense); `opened` = the defender was hit within
                OPEN_FRAMES after that block
  landing punished  the jump whiffed and the jumper was hit right after landing (in range, no attack or a whiffed one)
  fireball      the first thing that happened was the defender's fireball hitting the jumper, in the air or on landing (T-329, 2027-01-01, `hit_by_fireball`):
                a group of its own, not an anti-air. No anti-air was needed, so these jumps are not among the free ones either, and not among
                the busy ones
  empty         landed in range with no contact either way (an empty jump into a throw or low, or nothing)
Whether the defender could anti-air it:
  free          at some point from REACT frames after the jump started to AA_LEAD frames before the jumper's attack
                connected (or landed), the defender was walking, standing, crouching or turning, so an anti-air was possible
  busy          never free in that window: in their own attack or its recovery, blockstun, hitstun, a knockdown, or jumping.
                A hit or block taken while busy isn't a failure to anti-air.
Anti-air rate = anti-air + air-to-air + trade over the jump-ins the defender was free for (an answered jump always counts
as free: pressing the anti-air isn't being busy). Stopped rate adds parried, perfect parried and landing punished (the jump got nothing).
Jumps hit during their pre-jump frames never leave the ground and aren't counted. A jump whose first attack is a neutral
skip (an air Yoga Teleport) isn't a jump-in either (2026-12-01).
jump_type: 'jump', 'super jump' (C. Viper's High Jump, 2026-12-16) or 'arc special' (T-56, 2026-12-16: the first air attack is
one of ARC_SPECIALS, e.g. E. Honda Sumo Smash, M. Bison Shadow Rise > Devil Reverse, C. Viper Burn Kick). The default
jump-in and anti-air counters (summary, jumps_in) leave arc specials out (`default`); arc_counts() counts them apart.
`pressed` notes an attack the defender started after reacting (an anti-air attempt that didn't land, or that traded).
Context (2026-12-15, shog via Discord): what came right before the jump, from the frames (`jump_context`). Every jump-in
gets one of
  out_of_pressure  the jumper left blockstun (from the defender's button) at most CTX_WINDOW frames before the jump started
  own_pressure     the defender left blockstun (from the jumper's button) at most CTX_WINDOW frames before the jump started,
                   or was still in it (the jumper was plus); `context_gap` < 0 then
  knockdown        the defender was still knocked down at the jump start (an oki jump), or one of the two got up (left
                   GETUP) at most CTX_WINDOW frames before it (side 'defender': on their wake-up; 'jumper': a wake-up jump)
  throw            the same after a landed throw's knockdown (HOLD before the getup) or a throw tech (both in UKEMI, side 'both')
  neutral          none of these
`context_gap` = jump start frame - the first frame out of that state (blockstun, GETUP, UKEMI); negative = still in it.
A defender still in blockstun or knocked down at the jump start decides it; otherwise the most recent release wins.
CTX_WINDOW = REACT: a jump started that soon after the release was decided before the jumper could react to anything
after it (in 2,500 sampled games the jumps right after a release stand above the steady rate up to about 10 frames).
Answer (T-321, 2026-12-31): what the defender did about a jump they were free for, from their inputs and what came out (`answer_of`;
None for a busy defender). The first that fits:
  stopped        a move that came out from REACT on, and the jump got nothing (anti-air, air-to-air, trade, landing punished; a parry is its own)
  stopped early  the same by a move that was already out at REACT: they were ready for it or the jump ran into it, the frames can't say
  parried        a Drive Parry that met the jump, or was still held when an empty jump landed
  anti-air lost  an anti-air special or super (shotokan.invuln.anti_air, from the invincibility notes) came out and didn't stop the jump
  misinput       the anti-air special's motion with its button, and another move came out, or nothing did (`went_for`)
  throw          a throw attempt came out first (LP+LK: a throw and a throw tech are the same input; T-326)
  other button   another move came out, or a parry that neither met the jump nor was still held at the landing (`answer_move` Drive Parry)
  late           it would be `no move` or `none`, but the jump hit them, and the anti-air special's motion was finished with its button 1 to
                 LATE_BY frames after that (`late_press`, T-326). Not ready in time rather than not ready
  no move        a button, but no move (still in their own move, or too close to the contact)
  moved          no button; they jumped or dashed, or walked under a jump that touched nothing (`walked_under`)
  none           none of these: they stood, crouched, blocked or walked back (half of them walk back for 8 frames or more, and that is the same
                 input as blocking; walking toward a jump that is blocked counts here too, as it is how a cross-up is blocked). In a quarter of them a button pressed before they could react was still out at REACT; it isn't an answer
`answer_move` = the move that came out. `aa_special` = they went for the anti-air special: 1 (it came out, or misinput), 0, None when
it can't be read: Modern controls, characters without a motion in MOTIONS, and a quarter circle with the button of a 623 that gave another special:
a fireball or Spiral Arrow that was meant and a 623 gone wrong look the same (as does any special when the jumper crossed over during the motion). A late one is 0:
aa_special stays what it was, the attempts in time. The data says what came out, never why.
Presses count from REACT - BUFFER frames after the jump started to the contact or the landing, moves from REACT on.
Before the jump (T-321): `after_whiff` splits context neutral: 'defender' / 'jumper' = that player's ground normal touched nothing and
was still out, or had ended at most WHIFF_WINDOW frames before the jump started (the later one when both did); None = neither.
Time for an anti-air (T-326, 2027-01-01): `frames_left` (`frames_left()`) = frames from the defender being free of their own ground normal or
throw, when that was out as the jump started, to the jump's usual arrival; ZONES are shog's no time (0 or fewer) / 1-6 / 7-14 / 15+. `dp_input` (`dp_input()`) =
how long the DP they answered with took to input (so never a late one's). `dp_time()` puts the two together.
Time after a fireball (T-329, 2027-01-01): `fireball_situation`, `fireball_move`, `fireball_left` and `fireball_hit` when the jump started with a fireball of the
defender's on its way, thrown from the ground (`fireball_before`). Kept apart from `frames_left`, which is for normals and throws.
  neutral        one fireball on its own: no other one of theirs in the FB_APART frames before it, and the jumper not stunned or knocked down when its throw began
  trap           the jumper had blocked a fireball, the next one was started at most TRAP_GAP frames after that block ended, and the jump came after the block
  other          any other order: thrown less than REACT frames into the jump (before they could have seen it), soon after another one that wasn't blocked,
                 in a blockstring or on a wake-up; and a trap of A.K.I.'s (NO_TRAP), whose fireballs linger, so the timing isn't a trap's
`fireball_left` = frames from being free of the throw (shared_core_projectiles.throws: as seen, not a listed total) to the jump's usual arrival. FB_ZONES, the
boundaries of dp_time: no time (0 or fewer: an answer would take inhuman reaction time, never a missed anti-air) / 1-7 / 8 or more.
`late_read` (in the analyzer's rows, not stored) = a late press could be read for this defender: Classic controls and a motion in LATE_MOTIONS.
"""
import re
import shared_core_projectiles as PJ
from shotokan import invuln as INV, movelabels as MV
# Neutral skips (shog, 2026-12-01): specials that cover the distance in one move and skip footsies, so they aren't
# anti-air chances (a jump that turns into an air teleport isn't a jump-in). shared_core_analyze.py gives hits they set up
# the lens 'Neutral skip' and lists every use in report.md. Matched against the analyzer's move labels; edit to add moves.
NEUTRAL_SKIP = re.compile(r'^(Yoga Teleport|YOGATELEPORT|Dragonlash Kick|SA1 Dragonlash|Quick Spin Knuckle|Hooligan|'
                          r'Demon Raid|Somersault Skull Diver|Kill Rush)', re.I)


def is_neutral_skip(label):
    return bool(label and NEUTRAL_SKIP.match(MV.ref_label(label)))   # a follow-up counts with its starter: 'Silent Step (Hooligan~P)' (T-219)


REACT = 12          # frames: about the time to see a jump start (Structure note #2: 12-15 visual)
AA_LEAD = 5         # frames before the jump-in connects by which an anti-air must have started (fast anti-air normals)
IN_RANGE = 1.8      # posX distance at landing for a contact-less jump to count as a jump-in (about a crouching 2MK away)
OPEN_FRAMES = 120   # a blocked jump-in "opened" the defender when they were hit within 2 seconds of leaving blockstun
FREE = {'FOOTWORK', 'WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN', 'DUCK_WALK'}
ATTACKS = ('ATCK', 'SPECIAL', 'SUPER', 'THROW', 'CATCH')
GROUND_Y = 0.05
ANTI_AIRED = ('anti-air', 'air-to-air', 'trade')
ANSWERED = ANTI_AIRED + ('parried', 'perfect parried', 'landing punished')   # stopped: the jump-in got nothing
BY_FIREBALL = 'fireball'   # the defender's fireball hit the jumper: not an anti-air, and not a jump they had to answer (T-329)
SUPER_JUMP = 'BAS_Hi_JUMP'   # C. Viper's High Jump (shared_core_analyze.SUPER_JUMP)


# Arc specials (T-56, shog 2026-12-16, option C: "we'll count this like other 'jump arc' changing specials (bison devil reverse,
# burn kick etc)"): a jump whose first air attack is one of these gets jump_type 'arc special'. Two kinds: specials that start
# from a jump input and leave the ground (charge down-up and similar: the jump reader saw BAS_JUMP_*_START, but it is not a
# jump arc at all), and air specials that throw the jumper off the normal arc. Matched against the analyzer's move label
# (the label starts with the name: "Burn Kick (OD)"), per character (file-stem form: ehonda, mbison, cviper). The default jump-in and
# anti-air counters leave them out; their own counters (arc_faced_* / arc_own_*) and the *_all counters include them.
# shog's rule (2026-12-16): a move that changes a jump's arc is an arc special (dive kicks, air fireballs, Yoga Float, air
# tatsus); rising DP-like specials (Flash Kick, Spinning Bird Kick, Vertical Rolling, Ryuuenjin, Sun Rise) and Blanka Aerial
# Rolling (blocked and punished) are not. Kimberly Nue Twister (air command grab) stays an ordinary jump.
ARC = 'arc special'
ARC_SPECIALS = {
    'ehonda': r'Sumo Smash',                                  # shog, 2026-12-16 (T-56)
    'mbison': r'Shadow Rise|Devil Reverse|Head Press',        # shog: Devil Reverse (Shadow Rise is its start)
    'cviper': r'Burn Kick',                                   # ATK_Aerial_J was here (T-56) until T-219 read it as her neutral-jump HK
    'blanka': r'Rainbow Rolling|Aerial Rolling Attack',       # one move under its old and new label (T-219)
                                          # shog 2026-12-16: Rainbow yes; Vertical (DP-like) and Aerial Rolling (block and punish) no
    'deejay': r'Jackknife Maximum',
    'chunli': r'Hundred Lightning Kicks',                     # air HLK (label has no "Aerial"); shog 2026-12-16: Spinning Bird Kick no
    'zangief': r'Borscht Dynamite',                           # jumping command grab
    'rashid': r'Arabian Skyhigh',
    'ingrid': r'Solar Burst',                                 # shog 2026-12-16: Sun Rise is DP-like (punished on landing), not an arc special
    'ken': r'(Air )?Tatsumaki',                               # air tatsus change the arc like Burn Kick
    'ryu': r'(Air )?Tatsumaki',
    'akuma': r'(Aerial )?Tatsumaki|Zanku Hadoken|Tenmaku Blade Kick',            # air fireball: shog 2026-12-16, counted apart from normal jump-ins
    'kimberly': r'(Aerial )?Bushin Senpukyaku',
    'luke': r'Air Flash Knuckle',
    'dhalsim': r'Yoga Float|Yoga Comet|j\.2[KP] \(drill\)',                      # shog 2026-12-16: float and air fireball counted apart
    'juri': r'Shiku-sen',                                     # dive kicks: shog 2026-12-16
    'jamie': r'Luminous Dive Kick',
    'lily': r'Condor Dive',
    'mai': r'8PP|Musasabi no Mai',                                            # Musasabi no Mai (air dive; capture label 8PP, frame data 214P air): shog 2026-12-16, rare outside combos
    'cammy': r'Cannon Strike',                                # shog 2026-12-16: the dive kick counts
}
_ARC_RE = {k: re.compile(rf'^(?:{v})', re.I) for k, v in ARC_SPECIALS.items()}   # the label starts with the name


def _cstem(char):
    return re.sub(r'[^a-z0-9]', '', (char or '').lower())


def is_arc_special(label, char):
    """True when `label` (the analyzer's move label of a jump's first air attack) is an arc special of `char`."""
    r = _ARC_RE.get(_cstem(char))
    return bool(r and label and r.match(label.strip()))


def counted(x):
    """A jump-in the counters use: every jump except a super jump cancel (cancel_from set: a combo or blockstring extension,
    not a jump at the defender from neutral; 2026-12-16). Rows without the field (older analyzer output) all count."""
    return not x.get('cancel_from')


def default(x):
    """A jump-in the default jump-in / anti-air counters use (T-56, 2026-12-16): counted() and not an arc special."""
    return counted(x) and x.get('jump_type') != ARC


def arc_counts(rows, name):
    """Arc specials (jump_type 'arc special') faced and thrown by one player: arc_faced (all faced), arc_faced_free, arc_faced_aa
    (anti-aired / air-to-air / trade over the free ones), arc_faced_stopped, arc_faced_hit, arc_faced_blocked; arc_own,
    arc_own_aa (own ones that got anti-aired). Same rules as summary()."""
    xs = [x for x in rows if x.get('jump_type') == ARC and counted(x)]
    fa = [x for x in xs if x['defender'] == name]; f_ = [x for x in fa if x['defender_free']]
    own = [x for x in xs if x['jumper'] == name]
    return dict(arc_faced=len(fa), arc_faced_free=len(f_), arc_faced_aa=sum(x['result'] in ANTI_AIRED for x in f_),
                arc_faced_stopped=sum(x['result'] in ANSWERED for x in f_), arc_faced_hit=sum(x['result'] == 'hit' for x in f_),
                arc_faced_blocked=sum(x['result'] == 'blocked' for x in f_),
                arc_own=len(own), arc_own_aa=sum(x['result'] in ANTI_AIRED for x in own))


def _dir(name):
    for d, k in (('forward', 'JUMP_F'), ('neutral', 'JUMP_N'), ('back', 'JUMP_B')):
        if k in name: return d
    return None


def perfect_parries(d):
    """{side: {k: since}} of the perfect parries in a loaded capture, by the parrying side: k = the frame index the ParryJust stat
    goes up on, since = the frame index from which a jump that is still in the air can have caused it.
    A strike: k itself. A projectile: the frame it appeared on (its log says it was perfect parried on k), so a jump started
    after that isn't what was parried; -1 (no jump) when its owner was in no move then: a later part of an object set up
    before, as Arjun's Divine Pillar. A strike stops the defender for 1 frame and a projectile for 10 (2026-12-29: 1,104 and
    143 parries under a jump, no other value), so a parried projectile the log doesn't show (mostly the late hits of one that hits
    more than once: the log keeps the first contact) reads -1 too."""
    fr = d['frames']; fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    thrown = {}
    for o in PJ.instances(d.get('projectiles'), fidx, d.get('projectile_pos')):
        if (o['code'] or 0) & PJ.PERFECT_PARRY: thrown.setdefault((o['side'], o['kc']), []).append(o['k0'] if fr[o['k0']][o['side']].get('act_st_name') in ATTACKS else -1)
    out, prev = {'p1': {}, 'p2': {}}, {}
    for s in d.get('stats') or []:
        p, v = s.get('player'), (s.get('changed') or {}).get('ParryJust')
        if v is None or p not in out: continue
        if prev.get(p) is not None and v > prev[p] and s.get('frame') in fidx:
            k = fidx[s['frame']]; own = thrown.get(('p2' if p == 'p1' else 'p1', k))
            out[p][k] = max(own) if own else k if (fr[k][p].get('hitstop') or 0) <= 1 else -1
        prev[p] = v
    return out


# ---- what the defender did about the jump (T-321, 2026-12-31): see the module docstring
BUFFER = 4          # the game keeps a press this many frames, so one this much before REACT can still come out after it
OUT_BY = 8          # a move that comes out this many frames after a press is that press's
PRESS_BITS = 0x3F0  # the six attack buttons in the capture's input bits; 1 up, 2 down, 4 left, 8 right
PUNCH, KICK = 0x70, 0x380
MOTION_FRAMES = 12  # a motion is done in this many frames up to the press
AIM = range(24, 41) # frames from the jump's start to the press in which anti-air specials are pressed (the jump arrives at about 40)
# The motions whose near misses can be read. Checked on every stored game (16,935, 2027-01-01) against the same stick and the same button with no
# jump on screen, which is how often a walk or a poke gives them. Counts here are presses in AIM; 'by accident' = per press: for each character and
# move that came out, the share of its presses with that stick when no jump is on screen, times its presses in AIM (players press more under a jump, so
# a rate per frame would be too low). 236: Rashid 20, 2.3 by accident; Ingrid 16, 1.4; A.K.I. 8, 4.3; C. Viper's 214 15, 4.9; 22 5, 0.1; [2]8 38, 4.2.
# Not readable: [4]6, the other 214s (Marisa 13, 19.5) and Zangief's two punches (no motion).
MOTIONS = {'623': None, '236': None, '22': None, '28': None, '214': ('C.Viper',)}   # None = every character whose anti-air special has it
# What the game takes as a 623: these three directions in this order, others between them or not (95% of the 7,976 DPs pressed in AIM, with
# DP_SPAN and DP_LATE). Two of them alone hardly ever give it (1-3%). The same stick with another move out: 149, 3.9 by accident. A whole
# quarter circle is not among them: it gives a special of its own, and which one was meant can't be read.
DP_SHAPES = tuple(tuple(map(int, s)) for s in ('636', '323', '623', '639', '626', '613', '313'))
DP_SPAN = 10        # a DP's first direction was left at most this long before the press (96%)
DP_LATE = 5         # the last direction was entered at most this long before the press (99%)
DP_TAP = 5          # a DP's 6 before the 3 (or 3 before the 6) is held this long at most (97%); 4 in 5 walk-ups into a 2MK / 2MP hold it longer


def _dirs(fr, d, k, n):
    """The stick over the n + 1 frames up to k as runs [(numpad direction, frames)], oldest first, by the side the game reads the input
    for on each frame (input_side), so a motion done while the jumper crosses over reads the way the game took it."""
    runs = []
    for x in range(max(0, k - n), k + 1):
        v, mir = fr[x][d].get('input') or 0, fr[x][d].get('input_side') == 1
        f, b = v & (4 if mir else 8), v & (8 if mir else 4)
        q = 5 + (3 if v & 1 else -3 if v & 2 else 0) + (1 if f else -1 if b else 0)
        if runs and runs[-1][0] == q: runs[-1][1] += 1
        else: runs.append([q, 1])
    return runs


def _then(runs, first, *rest):
    """True when a direction of `first` is entered inside the runs (not already held on the oldest frame) and each of `rest` follows in order."""
    for i, (q, _) in enumerate(runs):
        if q not in first or not i: continue
        left = list(rest)
        for p, _ in runs[i + 1:]:
            if left and p in left[0]: left.pop(0)
        if not left: return True
    return False


def _ages(runs):
    """[(direction, frames held, frames from entering it to the press, frames from leaving it to the press)] of _dirs runs."""
    out, after = [], 0
    for q, n in reversed(runs): out.append((q, n, after + n - 1, after)); after += n
    return out[::-1]


def dp_shape(fr, d, k):
    """True when the stick before the press on frame k is one the game takes as a 623 (DP_SHAPES)."""
    r = _ages(_dirs(fr, d, k, 2 * MOTION_FRAMES))
    return any((r[i][0], r[m][0], r[n][0]) == s and r[i][3] <= DP_SPAN and r[n][2] <= DP_LATE
               for s in DP_SHAPES for n in range(2, len(r)) for m in range(1, n) for i in range(m))


def dp_cut_short(fr, d, k, label):
    """True for a 623 with a direction missing: a tap of 6 then 3 (or of 3 then 6), and the light or medium normal of that stick came out (2LK, 5LK).
    Against a jump, 178 of them in AIM, 6.6 by accident (see MOTIONS). 7 in 10 of the crouching ones bring the 6 within 4 frames after the
    button; a walk up into a poke does in 1 of 50, and it holds the 6 longer. A heavy button doesn't count
    (2HP 31, 19 by accident: an anti-air of its own)."""
    m = re.fullmatch('([25])[LM][PK]', label or '')
    if not m: return False
    a, b = (6, 3) if m[1] == '2' else (3, 6); r = _ages(_dirs(fr, d, k, MOTION_FRAMES))[1:]   # the oldest run is cut off
    last = next((i for i in range(len(r) - 1, 0, -1) if r[i][0] == b), 0)
    tap = next((x[1] for x in reversed(r[:last]) if x[0] == a), None)
    return tap is not None and tap <= DP_TAP and r[last][2] <= DP_LATE


def quarter_circle(fr, d, k): return _then(_dirs(fr, d, k, MOTION_FRAMES), (2,), (3,), (5, 6, 9))


def dp_start(fr, d, k):
    """The run of the stick (_ages) a 623 pressed on frame k began with, or None when the stick gives none (DP_SHAPES). The earliest start that fits, each
    direction taken as late as it can be: 6 5 6 3 2 3 began at the second 6, 6 3 2 3 6 at the first."""
    r = _ages(_dirs(fr, d, k, 2 * MOTION_FRAMES)); best = None
    for a, b, c in DP_SHAPES:
        for n in range(2, len(r)):
            if r[n][0] != c or r[n][2] > DP_LATE: continue
            for m in range(1, n):
                i = next((i for i in range(m - 1, -1, -1) if r[i][0] == a), None) if r[m][0] == b else None
                if i is not None and r[i][3] <= DP_SPAN and (best is None or i < best): best = i
    return None if best is None else r[best]


# ---- an anti-air special that came just too late (T-326, 2027-01-01)
LATE_BY = 3         # frames after the hit in which its button still counts
# Motions it is read for, checked like MOTIONS on every stored game (2027-01-01): finished motions 1-3 frames after a jump hit a defender who would be
# 'none' or 'no move', against the share of no-jump presses of that button with the motion. 623: 184, 5.7 by accident (102 / 52 / 30 by frame, then 15
# and 3); Ingrid's 236: 11, 0.5; 22: 6, 0.1; [2]8: 3, 0.2. Left out: Rashid's and A.K.I.'s 236 and C. Viper's 214 (1, 0 and 1, with 0.3, 1.3 and 0.4 by accident).
# Only after a hit: on a blocked jump 6 where 15 come by accident, after an empty one's landing 4 where 12 do. The stick can't block and give a 623.
LATE_MOTIONS = {'623': None, '236': ('Ingrid',), '22': None, '28': None}   # None = every character whose anti-air special has it


def late_motions(char, motions):
    """The (motion, button bits) of `motions` (motions_of) a late press can be read from; empty on Modern controls and for the characters left out."""
    return {(m, b) for m, b in motions or () if m in LATE_MOTIONS and (LATE_MOTIONS[m] is None or char in LATE_MOTIONS[m])}


def late_press(fr, d, ref, char, motions):
    """True when the anti-air special's finished motion, begun before the jump hit on frame ref, had its button 1 to LATE_BY frames after it."""
    motions = late_motions(char, motions)
    for k in range(ref + 1, min(ref + LATE_BY, len(fr) - 2) + 1) if motions else ():
        v = fr[k][d].get('input') or 0; new = v & ~(fr[k - 1][d].get('input') or 0) & PRESS_BITS; v |= fr[k + 1][d].get('input') or 0
        if not new or v & PUNCH and v & KICK: continue   # a throw, Drive Impact or parry
        for m, bits in motions:
            if not new & bits: continue
            if m != '623':
                if went_for(fr, d, k, m, AIM.start, None) and any(q <= 3 for q, _ in _dirs(fr, d, ref, MOTION_FRAMES)): return True   # these begin with a down
                continue
            s = dp_start(fr, d, k)
            if s and s[2] >= k - ref: return True
    return False


# ---- time for an anti-air (T-326, 2027-01-01)
# When a jump-in makes contact, frames after the jump started: the median of the jumper character's hit and blocked jumps, forward and neutral (every stored
# game, 2027-01-01; half of them are within 2 frames of it). Recheck after a patch or a new character.
ARRIVES = PJ.JUMP_ARRIVES
ARRIVES_OTHER = {
    'forward': {'Dee Jay': 36, 'Juri': 36, 'AKI': 37, 'Blanka': 37, 'Guile': 37, 'Luke': 37, 'Rashid': 37, 'Sagat': 37, 'Alex': 39, 'Ed': 39, 'Zangief': 39, 'Lily': 40, 'Chun-Li': 42, 'Dhalsim': 43},
    'neutral': {'Luke': 36, 'Rashid': 36, 'AKI': 37, 'Akuma': 37, 'Blanka': 37, 'Guile': 37, 'Ryu': 37, 'Sagat': 37, 'Terry': 37, 'Dee Jay': 39, 'Ed': 39, 'JP': 39, 'Zangief': 39,
                'E Honda': 40, 'Lily': 40, 'Chun-Li': 41, 'Dhalsim': 48}}
# shog, 2027-01-01. No time: still in their own move when the jump arrives, so an answer would take inhuman reaction time; not a missed anti-air
ZONES = (('nt', 'no time', None, 0), ('f1', '1-6 frames', 1, 6), ('f7', '7-14 frames', 7, 14), ('f15', '15 frames or more', 15, None))
NOT_A_BUTTON = re.compile(r'j\.|Drive |DPA_|.*(~|\(hold\)|Prowler)')   # a jump attack on its landing frame; Drive Rush, Drive Impact, Drive Reversal; follow-ups and held buttons, whose let-go frame is another move's
WHIFF_RUN = 8       # a whiff runs on up to this many frames past the move's let-go frame (Cammy 5HK 2)
DP_HOLD = 7         # a 623's first direction held longer was a walk or a crouch: the holds fall off to here (573 of 5 frames, 281 of 6, 116 of 7) and stay level from 8 on (about 60)
DP_FRAMES = 8       # a DP takes about this many frames to input (shog, 2027-01-01: top players about 5, 3 at best, others 10-12)
DP_AHEAD = 1        # a DP that is out this many frames before the usual arrival stops the jump (82-94% of 4,242 out 1 to 8 frames before it; out on the arrival itself 45% of 223)


def arrives(char, direction):
    """Frames from the start of `char`'s jump to its usual contact."""
    return ARRIVES_OTHER.get(direction, {}).get(char, ARRIVES)


def frames_left(fr, d, s0, ref, arrival, label):
    """Frames the defender has between being free of their own ground normal or throw and the jump's arrival (`arrival` frames after s0), when that
    move was out as the jump started on s0; negative when they are still in it then. Free = the frame they were seen out of it, or the move's own let-go
    frame (margin_frame) when the jump or another move cut it short. None: not in one, a follow-up or held button, another move started in
    the first REACT frames (that one was committed to before the jump could be seen), or the move itself met the jump."""
    f = fr[s0][d]; lab = label(s0)
    if f.get('act_st_name') != 'ATCK' or (f.get('posY') or 0) > GROUND_Y or not lab or NOT_A_BUTTON.match(lab) or not f.get('margin_frame'): return None
    due = s0 + f['margin_frame'] - (f.get('action_frame') or 0)
    for k in range(s0 + 1, len(fr)):
        st = fr[k][d].get('act_st_name')
        if st in ATTACKS and (fr[k][d].get('action_frame') or 0) >= (fr[k - 1][d].get('action_frame') or 0):   # a second id that takes the count over is the same move (T-263)
            if (fr[k][d].get('hitstop') or 0) > 0 and k <= ref + 1: return None
            if k > due + WHIFF_RUN: break
            continue
        if st in ATTACKS and k < s0 + REACT: return None
        if st not in ('DAMAGE', 'HOLD') and (st not in ATTACKS or k >= due): due = k
        break
    return s0 + arrival - due


def zone(left):
    """The ZONES code of a frames_left value; None for None."""
    return None if left is None else next(c for c, _, lo, hi in ZONES if (lo is None or left >= lo) and (hi is None or left <= hi))


def dp_input(fr, d, s0, ref, char, label, motions):
    """Frames the DP that answered the jump took to input, from the first direction to the button, both counted (3 at best). None when no 623 special came out
    as an answer (a late one's didn't come out in time and is left out), or its first direction was held past DP_HOLD: a walk forward or a crouch, in which the start of the motion can't be seen."""
    bits = [b for m, b in motions or () if m == '623']
    for k in range(s0 + REACT - BUFFER, ref + 1) if bits else ():
        if not (fr[k][d].get('input') or 0) & ~(fr[k - 1][d].get('input') or 0) & PRESS_BITS & bits[0]: continue
        o = _came_out(fr, d, max(k, s0 + REACT), min(k + OUT_BY, ref), label)
        if not o or fr[o[0]][d].get('act_st_name') != 'SPECIAL' or not INV.anti_air(char, o[1]): continue
        s = dp_start(fr, d, k)
        return s[2] + 1 if s and s[1] <= DP_HOLD else None
    return None


def dp_time(left, frames=DP_FRAMES):
    """What a frames_left value leaves for a DP that takes `frames` to input (first direction to button, both counted): 'none' (0 or fewer: still in their
    own move when the jump arrives), 'early' (only when the motion begins during the recovery of that move) or 'after' (there is time for the whole input
    once free). None for None. Free on the first free frame f, which is `left` before the arrival, the button falls on f + frames - 1 at the earliest and the
    DP comes out with it (95% of 8,097); out DP_AHEAD before the arrival it stops the jump, so 'after' starts at left = frames: 1-7 and 8 or more at 8."""
    if left is None: return None
    return 'none' if left < DP_AHEAD else 'after' if left - (frames - 1) >= DP_AHEAD else 'early'


# ---- jumps at a fireball (T-329, 2027-01-01)
TRAP_GAP = 12       # frames after the first block ended in which the next throw still belongs to the trap
FB_APART = 60       # frames between a fireball's end (or its block's) and the next throw from which the next one stands on its own
NO_TRAP = PJ.NO_TRAP  # A.K.I.: their fireballs are their own case, no trap is claimed
FB_ZONES = (('nt', 'no time', None, 0), ('f1', '1-7 frames', 1, DP_FRAMES - 1), ('f8', '8 frames or more', DP_FRAMES, None))   # as dp_time
FB_KINDS = (('n', 'neutral', 'one fireball'), ('t', 'trap', 'fireball trap'))   # (code, fireball_situation, words); 'other' has no counters


def fireballs(d, side_char):
    """What jump_ins needs about a loaded capture's fireballs: {side: (throws from the ground, every fireball object, air ones too, the contact frames of the other objects)}."""
    fr = d['frames']; sp = PJ.load_speeds(); fb = {'p1': [], 'p2': []}; rest = {'p1': set(), 'p2': set()}
    inst = PJ.instances(d.get('projectiles'), {f['i']: k for k, f in enumerate(fr) if 'i' in f}, d.get('projectile_pos'))
    for o in inst:
        if o['side'] in fb and (sp.get(side_char[o['side']], {}).get(str(o['master'])) or {}).get('kind') == 'fireball': fb[o['side']].append(o)
        elif o['side'] in rest and o['kc'] is not None: rest[o['side']].add(o['kc'])
    th = PJ.throws(fr, side_char, inst, sp)
    return {s: (th[s], fb[s], rest[s]) for s in fb}


def hit_by_fireball(fr, d, at, objs, rest=()):
    """True when the jumper, hit on frame at, was hit by a fireball of side d and by nothing else of theirs. The log has its contact on that frame, or the fireball
    touched something before and is still there (the log keeps the first contact only), unless another object of theirs touched on that frame (`rest`).
    A strike of d's on that frame says no: a strike stops its owner on the frame it lands (16,559 of 17,032 other anti-airs, 2027-01-01), a fireball doesn't
    (1,375 of 1,384). In a trade the stop is no sign, as d is hit too (by the jumper's attack) and stops for that: there only a contact on that very frame counts,
    so a button or DP that traded while a fireball was on screen stays a trade."""
    def hurt(k): return fr[k][d].get('act_st_name') == 'DAMAGE' and fr[k - 1][d].get('act_st_name') != 'DAMAGE'
    def stopped(k): return k < len(fr) and (fr[k][d].get('hitstop') or 0) > (fr[k - 1][d].get('hitstop') or 0) and not hurt(k)
    if stopped(at) or stopped(at + 1): return False
    live = [o for o in objs if o['kc'] is not None and not (o['code'] or 0) & 0x02000000]
    if hurt(at): return at not in rest and any(o['kc'] == at for o in live)
    return any(abs(o['kc'] - at) <= 1 or at not in rest and o['kc'] < at and o['ke'] is not None and at <= o['ke'] for o in live)


def fireball_before(fr, j, T, s0, arrival, char):
    """(situation, throw, frames left) of side d's throws T for the jump of side j that started on s0, or None: the last fireball still on its way then, or thrown
    before they could have seen the jump."""
    i = next((i for i in range(len(T) - 1, -1, -1) if T[i]['ks'] < s0 + REACT and fr[T[i]['ks']]['round'] == fr[s0]['round']), None)
    if i is None or s0 >= T[i]['end'] or T[i]['due'] is None: return None
    t = T[i]; p = T[i - 1] if i and fr[T[i - 1]['ks']]['round'] == fr[s0]['round'] else None; sit = 'other'
    if t['ks'] <= s0:
        if p and p['outcome'] == 'blocked' and p['kb'] is not None and s0 >= p['kb'] and t['ks'] <= p['kb'] + TRAP_GAP: sit = 'other' if char in NO_TRAP else 'trap'
        elif not (p and t['ks'] - (p['kb'] or p['end']) < FB_APART) and not _bs(fr[t['ks']], j) and _st(fr[t['ks']], j) not in KD_RUN + ('DEF', 'UKEMI'): sit = 'neutral'
    return sit, t, s0 + arrival - t['due']


def fb_zone(left):
    """The FB_ZONES code of a fireball_left value; None for None."""
    return None if left is None else next(c for c, _, lo, hi in FB_ZONES if (lo is None or left >= lo) and (hi is None or left <= hi))


def went_for(fr, d, k, motion, since, out, label=None):
    """True when the press on frame k is the anti-air special's `motion`, done or close enough to tell, `since` frames after the jump started.
    out: what came out ('special', 'other' or None), label = its move label."""
    if since not in AIM or (label or '').startswith('j.'): return False   # a jump attack was meant
    if motion == '623' and out == 'special' and len({fr[x][d].get('input_side') for x in range(max(0, k - DP_SPAN), k + 1)}) > 1:
        return False   # the jumper crossed over inside it: half a 623 from one side is half a fireball from the other
    if motion == '623': return dp_shape(fr, d, k) or dp_cut_short(fr, d, k, label)
    near = _dirs(fr, d, k, MOTION_FRAMES)
    if out == 'special': return False   # the same motion with another button is a move of its own
    if motion == '236': return _then(near, (2,), (3, 6))
    if motion == '214': return _then(near, (2,), (1, 4))
    if motion == '22': return _then(near, (2,), (4, 5, 6), (1, 2, 3))
    if motion == '28':   # nothing came out: the button fell in the start of a jump. A jump attack could be meant
        runs = _dirs(fr, d, k, 40); up = down = 0
        while runs and runs[-1][0] >= 7: up += runs.pop()[1]
        if runs and runs[-1][0] in (4, 5, 6) and runs[-1][1] <= 3: runs.pop()
        while runs and runs[-1][0] <= 3: down += runs.pop()[1]
        return out is None and 1 <= up <= 4 and down >= 15
    return False


def motions_of(char, modern):
    """{(motion, button bits)} of the character's readable anti-air specials; None when there is none or the controls are Modern / unknown."""
    if modern is None or modern: return None
    ms = {(m, PUNCH if b == 'P' else KICK) for m, b in INV.anti_air_motions(char) if m in MOTIONS and (MOTIONS[m] is None or char in MOTIONS[m])}
    return ms or None


def _came_out(fr, d, k, end, label):
    """The attack that started on a frame from k to end: (frame, label), or None. In an attack already, only another move counts."""
    for x in range(k, min(end, len(fr) - 1) + 1):
        if fr[x][d].get('act_st_name') not in ATTACKS or not label(x): continue
        if fr[x - 1][d].get('act_st_name') not in ATTACKS or label(x - 1) != label(x):
            late = x + 1 if x < end and fr[min(x + 1, len(fr) - 1)][d].get('act_st_name') in ATTACKS else x   # the second button of an OD version comes a frame later
            return x, label(late) or label(x)
    return None


def answer_of(fr, d, s0, ref, res, char, label, motions, by):
    """(answer, answer_move, aa_special) of a defender who was free for the jump that started on s0 and ended on ref with the result res.
    label(frame) = the defender's move label there (None for a state that isn't a move of theirs); by = the label of the move that stopped it."""
    w0 = s0 + REACT
    aa = lambda lab: bool(lab) and INV.anti_air(char, lab); circle = False
    known = lambda v: None if motions is None or circle and not v else int(v)
    miss = None; pressed = False
    moves = []
    k = w0
    while k <= ref:   # every move they started
        o = _came_out(fr, d, k, ref, label)
        if not o: break
        moves.append(o); k = o[0] + 1
    if res in ANTI_AIRED + ('landing punished',): return ('stopped', by, known(aa(by))) if moves else ('stopped early', by, known(False))
    lost = next((lab for _, lab in moves if aa(lab)), None)
    if lost and 'parried' not in res: return 'anti-air lost', lost, known(True)
    for k in range(w0 - BUFFER, ref + 1):
        new = (fr[k][d].get('input') or 0) & ~(fr[k - 1][d].get('input') or 0) & PRESS_BITS
        if not new or (fr[k][d].get('blockstun') or 0) > 0 or _st(fr[k], d) == 'DAMAGE': continue
        if k < w0 and _came_out(fr, d, k, w0 - 1, label): continue   # came out before they could have reacted
        pressed = True
        o = _came_out(fr, d, max(k, w0), min(k + OUT_BY, ref), label)
        if o is None and _st(fr[k], d) in ATTACKS + ('PARRY',): continue   # still in their own move: nothing could come out
        if o and fr[o[0]][d].get('act_st_name') == 'SUPER': continue
        kind = None if o is None else 'special' if fr[o[0]][d].get('act_st_name') == 'SPECIAL' else 'other'
        if kind == 'special' and k - s0 in AIM and any(m == '623' and new & bits for m, bits in motions or ()) and (quarter_circle(fr, d, k) or dp_shape(fr, d, k)): circle = True
        if any((fr[x][d].get('input') or 0) & PUNCH and (fr[x][d].get('input') or 0) & KICK for x in (k, min(k + 1, ref))): continue   # a throw, Drive Impact or parry
        if miss is None and _st(fr[k - 1], d) != 'JUMP_NORM' and any(new & bits and went_for(fr, d, k, m, k - s0, kind, o and o[1]) for m, bits in motions or ()): miss = (o[1] if o else None,)
    if 'parried' in res: return 'parried', None, known(False)
    if miss: return 'misinput', miss[0], 1
    parry = next((x for x in range(w0, ref + 1) if _st(fr[x], d) == 'PARRY'), None)
    if parry is not None:
        if res == 'empty' and _st(fr[ref], d) == 'PARRY' and not (moves and moves[0][0] < parry): return 'parried', None, known(False)
        moves = sorted(moves + [(parry, 'Drive Parry')])   # it neither met the jump nor was held at the landing
    if moves: return 'throw' if moves[0][1] == THROW else 'other button', moves[0][1], known(False)
    went = not pressed and any(_st(fr[x], d) in MOVED and _st(fr[x - 1], d) not in MOVED for x in range(w0, ref + 1))
    if went or not pressed and res == 'empty' and walked_under(fr, d, s0, ref): return 'moved', None, known(False)
    return ('late' if res == 'hit' and late_press(fr, d, ref, char, motions) else 'no move' if pressed else 'none'), None, known(False)


THROW = 'Throw attempt'   # the analyzer's label of a normal throw that is pressed (LP+LK), whatever came of it
MOVED = ('JUMP', 'JUMP_NORM', 'DASH', 'NOKI')   # NOKI: a back dash
WALK_UNDER = 6   # frames of walking


def walked_under(fr, d, s0, ref):
    """They held toward the jumper from REACT or later to the landing on ref, walked for it and ended up on the other side."""
    held = (fr[ref][d].get('input') or 0) & 12; side = fr[s0][d].get('input_side')
    if fr[ref][d].get('input_side') == side or held != (4 if side == 1 else 8): return False
    k = ref
    while k > s0 and (fr[k][d].get('input') or 0) & 12 == held: k -= 1
    return k + 1 >= s0 + REACT and sum(_st(fr[x], d) in ('WALK', 'DUCK_WALK') for x in range(k + 1, ref + 1)) >= WALK_UNDER


# ---- a whiffed ground normal just before the jump (T-321)
WHIFF_WINDOW = 30   # frames after a whiffed normal ended in which a jump still goes with it: on every stored game, forward jumps from neutral
                    # start 1.2 to 1.6 times as often from 3 to 32 frames after the other player's whiff, and at the usual rate from 33 on. After
                    # the jumper's own whiff the rate hardly moves, so that side uses the same window.
NORMAL = re.compile(r'ATK_[1-9][LMH][PK]')


def whiffed_normals(fr, names, s, o, mname):
    """[(start, end)] of side s's ground normals that touched nothing, frame indexes, end = the first frame out of them (a chain is one).
    Not a whiff: the other player was hit, held, in blockstun or parried while it was out, the game stopped for it (a hit, a block,
    armor), or it was cut short by a hit."""
    out, k = [], 1
    while k < len(fr):
        if _st(fr[k], s) != 'ATCK' or _st(fr[k - 1], s) == 'ATCK' or not NORMAL.match(mname(names, s, fr[k][s].get('action_id')) or ''):
            k += 1; continue
        e = k
        while e < len(fr) and _st(fr[e], s) == 'ATCK' and fr[e]['round'] == fr[k]['round']: e += 1
        seen = range(k, min(e + 1, len(fr)))
        if not (any(_st(fr[x], o) in ('DAMAGE', 'HOLD', 'PARRY') or _bs(fr[x], o) or (fr[x][s].get('hitstop') or 0) > 0 or (fr[x][s].get('posY') or 0) > GROUND_Y for x in seen)
                or _st(fr[min(e, len(fr) - 1)], s) in ('DAMAGE', 'HOLD')):
            out.append((k, e))
        k = e
    return out


def after_whiff(fr, whiffs, j, d, s0):
    """'defender' / 'jumper' / None for a jump from neutral (see the module docstring). whiffs: {side: whiffed_normals}."""
    best = None
    for side, s in (('defender', d), ('jumper', j)):
        w = next((w for w in reversed(whiffs[s]) if w[0] < s0), None)
        if w and fr[w[0]]['round'] == fr[s0]['round'] and s0 - w[1] <= WHIFF_WINDOW and (best is None or w[1] > best[0]): best = (w[1], side)
    return best[1] if best else None


def modern_sides(info):
    """{side: on Modern controls} from a capture's info block; None for a side whose control type it doesn't say."""
    return {s: None if info.get(f'{s}_control') is None else info.get(f'{s}_control') == 1 for s in ('p1', 'p2')}


def jump_ins(fr, names, side_name, side_char, other, mname, pretty, rid, perfect, modern=None, fbs=None):
    """perfect: perfect_parries(d) of the same capture. modern: modern_sides(info); without it no motion is read (aa_special None).
    fbs: fireballs(d, side_char); without it no fireball is read (a jumper one hit counts as anti-aired, and the rows have no fireball_* fields)."""
    out = []; whiffs = {s: whiffed_normals(fr, names, s, other[s], mname) for s in ('p1', 'p2')}
    motions = {s: motions_of(side_char[s], (modern or {}).get(s)) for s in ('p1', 'p2')}

    def label_at(d):
        def f(x):
            n = mname(names, d, fr[x][d].get('action_id')) or ''
            return pretty(n, side_char[d]) if n and 'DMG' not in n and not n.isdigit() else None
        return f
    for j in ('p1', 'p2'):
        d = other[j]; k = 1
        while k < len(fr):
            nm = mname(names, j, fr[k][j].get('action_id')) or ''
            pn = mname(names, j, fr[k - 1][j].get('action_id')) or ''
            if fr[k].get('fight_st') != 4 or not ('JUMP_' in nm and nm.endswith('_START')) or pn == nm:
                k += 1; continue
            dirn = _dir(nm); s0 = k; rnd = fr[k]['round']
            # super jump (C. Viper's High Jump, 2026-12-16): its own jump type; a super jump cancel (SJC) when it came straight out
            # of a normal or special (the frame before was in an attack state), else a super jump from neutral
            sj = nm.startswith(SUPER_JUMP)
            cancel_from = (pretty(pn, side_char[j]) if sj and pn and fr[k - 1][j].get('act_st_name') in ATTACKS else None)
            # airborne span: first frame off the ground, then back on it
            up = next((x for x in range(s0, min(len(fr), s0 + 20)) if (fr[x][j].get('posY') or 0) > GROUND_Y), None)
            if up is None: k += 1; continue
            land = next((x for x in range(up, min(len(fr), up + 150)) if (fr[x][j].get('posY') or 0) <= GROUND_Y or fr[x]['round'] != rnd), None)
            if land is None: k = up + 1; continue
            if dirn == 'back': k = land; continue
            res = None; at = None; jmove = None; trade = False
            for x in range(up, min(len(fr), land + 3)):
                J, D, pJ, pD = fr[x][j], fr[x][d], fr[x - 1][j], fr[x - 1][d]
                n_j = mname(names, j, J.get('action_id')) or ''
                if J.get('act_st_name') in ATTACKS and jmove is None and x <= land: jmove = n_j
                jh = J.get('act_st_name') == 'DAMAGE' and pJ.get('act_st_name') != 'DAMAGE'
                dh = D.get('act_st_name') == 'DAMAGE' and pD.get('act_st_name') != 'DAMAGE'
                db = (D.get('blockstun') or 0) > 0 and not (pD.get('blockstun') or 0) > 0
                if jh and dh: res, trade = 'trade', True
                elif jh and x < land: res = 'air-to-air' if (D.get('posY') or 0) > GROUND_Y else 'anti-air'
                elif jh: res = 'landing punished'
                elif dh: res = 'hit'
                elif perfect[d].get(x, -1) >= s0: res = 'perfect parried'   # no blockstun (T-292)
                elif db: res = 'parried' if D.get('act_st_name') == 'PARRY' else 'blocked'
                if res: at = x; break
            stopped = res   # was / was_free: how the rows stored before the fireball group (T-329) read
            if fbs and res in ANTI_AIRED + ('landing punished',) and hit_by_fireball(fr, d, at, *fbs[d][1:]): res = BY_FIREBALL
            if jmove and is_neutral_skip(pretty(jmove, side_char[j])):   # e.g. a jump into an air Yoga Teleport: a neutral skip, not a jump-in
                k = land; continue
            jtype = 'super jump' if sj else (ARC if jmove and is_arc_special(pretty(jmove, side_char[j]), side_char[j]) else 'jump')
            dx = abs((fr[land][j].get('posX') or 0) - (fr[land][d].get('posX') or 0))
            if res is None:
                if dx > IN_RANGE or dirn is None: k = land; continue
                res = 'empty'
            ref = at if at is not None else land
            w0, w1 = s0 + REACT, ref - AA_LEAD
            free = any(fr[x][d].get('act_st_name') in FREE for x in range(w0, max(w0, w1) + 1))
            was_free = free or stopped in ANSWERED   # they answered it, so they could (pressing the anti-air itself isn't 'busy')
            free = was_free and res != BY_FIREBALL   # hit by their fireball: nothing left to answer
            pressed = None
            for x in range(w0, ref + 1):
                if fr[x][d].get('act_st_name') in ATTACKS and fr[x - 1][d].get('act_st_name') not in ATTACKS:
                    pressed = mname(names, d, fr[x][d].get('action_id')); break
            opened = None
            if res == 'blocked':
                e = next((x for x in range(at, min(len(fr), at + 60)) if not (fr[x][d].get('blockstun') or 0) > 0), at)
                opened = any(fr[x][d].get('act_st_name') == 'DAMAGE' for x in range(e, min(len(fr), e + OPEN_FRAMES)) if fr[x]['round'] == rnd)
            aa_by = None
            if res in ('anti-air', 'air-to-air', 'trade'):
                for x in range(at, max(s0, at - 30), -1):   # the defender's attack that connected (on a trade they're already in a damage state)
                    st_ = fr[x][d].get('act_st_name')
                    if st_ in ATTACKS: aa_by = mname(names, d, fr[x][d].get('action_id')); break
            ctx, gap, cside = jump_context(fr, j, d, s0)
            fb = fireball_before(fr, j, fbs[d][0], s0, arrives(side_char[j], dirn), side_char[d]) if fbs and jtype == 'jump' else None
            fb_cols = {} if fbs is None else dict(was=stopped or 'empty', was_free=was_free, fireball_situation=fb and fb[0], fireball_move=label_at(d)(fb[1]['k0']) if fb else None, fireball_left=fb and fb[2],
                                                  fireball_hit=1 if res == BY_FIREBALL else 0 if fb else None)
            ans, ans_move, aa_sp = answer_of(fr, d, s0, ref, res, side_char[d], label_at(d), motions[d], pretty(aa_by or pressed, side_char[d]) if aa_by or pressed else None) if free else (None,) * 3
            out.append(dict(game_id=rid, round=rnd + 1, round_timer=fr[s0]['round_timer'], frame=s0, jumper=side_name[j], defender=side_name[d],
                            direction=dirn, jump_attack=pretty(jmove, side_char[j]) if jmove else None, result=res,
                            defender_free=free, pressed=pretty(pressed, side_char[d]) if pressed else None,
                            anti_air_with=pretty(aa_by, side_char[d]) if aa_by else None, opened=opened,
                            distance=round(abs((fr[s0][j].get('posX') or 0) - (fr[s0][d].get('posX') or 0)), 2), land_distance=round(dx, 2),
                            context=ctx, context_gap=gap, context_side=cside,
                            jump_type=jtype, cancel_from=cancel_from,
                            answer=ans, answer_move=ans_move, aa_special=aa_sp, after_whiff=after_whiff(fr, whiffs, j, d, s0) if ctx == 'neutral' else None,
                            frames_left=frames_left(fr, d, s0, ref, arrives(side_char[j], dirn), label_at(d)) if jtype == 'jump' else None,
                            dp_input=dp_input(fr, d, s0, ref, side_char[d], label_at(d), motions[d]) if aa_sp and ans != 'misinput' else None,
                            late_read=bool(late_motions(side_char[d], motions[d])), **fb_cols))
            k = land
    return out


# ---- jump-in context (2026-12-15): see the module docstring
CTX = ('out_of_pressure', 'own_pressure', 'knockdown', 'throw', 'neutral')
CTX_WINDOW = REACT   # frames after a release in which a jump still belongs to it
CTX_LOOK = 150       # frames looked back for a release
KD_RUN = ('DAMAGE', 'HOLD', 'DOWN', 'NOKI', 'GETUP')   # hit, held, down, getting up: the run that ends in a wake-up


def _bs(x, p): return (x[p].get('blockstun') or 0) > 0
def _st(x, p): return x[p].get('act_st_name')


def _kd_kind(fr, p, end, lo):
    """'throw' when the knockdown run ending at frame `end` (inclusive) started with the player held, else 'knockdown'."""
    r0 = end
    while r0 > lo and _st(fr[r0 - 1], p) in KD_RUN: r0 -= 1
    return 'throw' if any(_st(fr[y], p) == 'HOLD' for y in range(r0, end + 1)) else 'knockdown'


def jump_context(fr, j, d, s0, window=CTX_WINDOW):
    """(context, gap, side) for a jump by side j at side d starting on frame s0 (see the module docstring)."""
    rnd = fr[s0]['round']; lo = max(1, s0 - CTX_LOOK)
    same = lambda x: fr[x]['round'] == rnd
    # the defender is still in blockstun or knocked down at the jump start: that decides it
    if _bs(fr[s0], d):
        e = next((x for x in range(s0, min(len(fr), s0 + 120)) if not _bs(fr[x], d) or not same(x)), s0)
        return 'own_pressure', s0 - e, 'defender'
    if _st(fr[s0], d) in KD_RUN:
        e = s0
        while e < len(fr) and e < s0 + 300 and same(e) and _st(fr[e], d) in KD_RUN: e += 1
        if e > s0 and _st(fr[e - 1], d) == 'GETUP':
            return _kd_kind(fr, d, e - 1, lo), s0 - e, 'defender'
    cand = []   # (gap, order, context, side) for releases at most `window` frames before the jump
    def last(pred):
        for x in range(s0 - 1, lo - 1, -1):
            if not same(x): return None
            if pred(x): return x
        return None
    for order, (p, ctx) in enumerate(((j, 'out_of_pressure'), (d, 'own_pressure'))):
        x = last(lambda y, p=p: _bs(fr[y], p))
        if x is not None: cand.append((s0 - x - 1, order, ctx, 'jumper' if p == j else 'defender'))
    for p in (j, d):
        x = last(lambda y, p=p: _st(fr[y], p) == 'GETUP')
        if x is not None:
            k = _kd_kind(fr, p, x, lo)
            cand.append((s0 - x - 1, 2 if k == 'throw' else 3, k, 'jumper' if p == j else 'defender'))
    x = last(lambda y: _st(fr[y], j) == 'UKEMI' or _st(fr[y], d) == 'UKEMI')
    if x is not None: cand.append((s0 - x - 1, 2, 'throw', 'both'))
    cand = [c for c in cand if c[0] <= window]
    if not cand: return 'neutral', None, None
    g, _, ctx, side = min(cand)
    return ctx, g, side


SKIP_WINDOW = 90    # frames after a neutral skip starts in which its outcome is read


def neutral_skips(fr, names, side_name, side_char, other, mname, pretty, rid):
    """Every neutral skip (NEUTRAL_SKIP) either player started, and what came of it within SKIP_WINDOW frames:
    hit (the opponent was hit), blocked (the opponent blocked or parried), punished (the user was hit), nothing."""
    out = []
    for j in ('p1', 'p2'):
        d = other[j]; prev_skip = False
        for k in range(1, len(fr)):
            if fr[k].get('fight_st') != 4: prev_skip = False; continue
            lab = pretty(mname(names, j, fr[k][j].get('action_id')) or '', side_char[j])
            sk = is_neutral_skip(lab)
            if sk and not prev_skip:
                res = 'nothing'; rnd = fr[k]['round']
                for x in range(k + 1, min(len(fr), k + SKIP_WINDOW)):
                    if fr[x]['round'] != rnd: break
                    D, J = fr[x][d], fr[x][j]
                    if D.get('act_st_name') in ('DAMAGE', 'HOLD') and fr[x - 1][d].get('act_st_name') not in ('DAMAGE', 'HOLD'): res = 'hit'; break
                    if J.get('act_st_name') == 'DAMAGE' and fr[x - 1][j].get('act_st_name') != 'DAMAGE': res = 'punished'; break
                    if ((D.get('blockstun') or 0) > 0 and not (fr[x - 1][d].get('blockstun') or 0) > 0) or D.get('act_st_name') == 'PARRY':
                        res = 'blocked'; break
                out.append(dict(game_id=rid, round=rnd + 1, round_timer=fr[k]['round_timer'], user=side_name[j], against=side_name[d],
                                move=lab, result=res,
                                distance=round(abs((fr[k][j].get('posX') or 0) - (fr[k][d].get('posX') or 0)), 2)))
            prev_skip = sk
    return out


def summary(rows, name):
    """Per defender: jump-ins faced, how each ended, and the anti-air / stopped rates' parts over the free ones."""
    xs = [x for x in rows if x['defender'] == name]
    f_ = [x for x in xs if x['defender_free']]
    return dict(jump_ins=len(xs), jump_ins_free=len(f_),
                jump_ins_anti_aired=sum(x['result'] in ANTI_AIRED for x in f_), jump_ins_stopped=sum(x['result'] in ANSWERED for x in f_),
                jump_ins_hit=sum(x['result'] == 'hit' for x in f_), jump_ins_blocked=sum(x['result'] == 'blocked' for x in f_),
                jump_ins_empty=sum(x['result'] == 'empty' for x in f_),
                jump_ins_by_fireball=sum(x['result'] == BY_FIREBALL for x in xs),
                jump_ins_busy=sum(not x['defender_free'] and x['result'] != BY_FIREBALL for x in xs), jump_ins_busy_hit=sum(x['result'] == 'hit' for x in xs if not x['defender_free']),
                jump_ins_busy_blocked=sum(x['result'] == 'blocked' for x in xs if not x['defender_free']),
                jump_ins_blocked_opened=sum(bool(x['opened']) for x in xs if x['result'] == 'blocked'), **context_counts(xs, 'jump_ins'), **answer_counts(f_), **zone_counts(xs), **fireball_counts(xs))


# the situations a jump comes from (T-321): the contexts, neutral split by a whiffed button just before. (code, words for the report)
SITUATIONS = (('outpress', 'out of their own pressure'), ('inpress', "in the jumper's pressure"), ('kd', 'knockdown'), ('throw', 'throw / tech'),
              ('whiffd', 'after their own whiff'), ('whiffj', "after the jumper's whiff"), ('plain', 'neutral'))


def situation(x):
    """The SITUATIONS code of a jump-in row."""
    return CTX_CODE[x['context']] if x['context'] != 'neutral' else {'defender': 'whiffd', 'jumper': 'whiffj'}.get(x.get('after_whiff'), 'plain')


def answer_counts(free):
    """What the defender did about the jump-ins they were free for (T-321): jump_ins_ans_n (the ones with an answer), _ready (all but 'none'), _parry, _went (an attack or a button from the reaction time to the jump's arrival: not none, late, moved, parried or stopped early), _went_stopped,
    _aa_special (went for the anti-air special in time, where that can be read), _misinput, _late, _late_n (the ones of defenders a late one can be read for: the base of the late share; left out when a row doesn't say), _threw (a throw input, throw or tech; jump_ins_throw is the context), per situation and per zone of frames left `_<code>_ans` / `_<code>_none`, and the DP input
    times: _dp_in_n of them, _dp_in_f frames in all.
    {} when a row has no answer (stored before 2026-12-31: unknown, not zero)."""
    if any(x.get('answer') is None or x.get('context') is None for x in free): return {}
    n = lambda *a: sum(x['answer'] in a for x in free)
    m = dict(jump_ins_ans_n=len(free), jump_ins_ready=len(free) - n('none'), jump_ins_parry=n('parried'), jump_ins_went=len(free) - n('none', 'late', 'moved', 'parried', 'stopped early'),
             jump_ins_went_stopped=n('stopped'), jump_ins_aa_special=sum(x.get('aa_special') == 1 for x in free), jump_ins_misinput=n('misinput'), jump_ins_late=n('late'), jump_ins_threw=n('throw'))
    if all('late_read' in x for x in free): m['jump_ins_late_n'] = sum(x['late_read'] for x in free)
    t = [x['dp_input'] for x in free if x.get('dp_input') is not None]; m.update(jump_ins_dp_in_n=len(t), jump_ins_dp_in_f=sum(t))
    for c, f in [(c, situation) for c, _ in SITUATIONS] + [(z[0], lambda x: zone(x.get('frames_left'))) for z in ZONES]:
        xs = [x for x in free if f(x) == c]
        m[f'jump_ins_{c}_ans'], m[f'jump_ins_{c}_none'] = len(xs), sum(x['answer'] == 'none' for x in xs)
    return m


def zone_counts(xs):
    """Jumps faced during the defender's own button or throw, by frames left (ZONES), free or not; {} when a free row has no answer (stored before T-321)."""
    if any(x['defender_free'] and x.get('answer') is None for x in xs): return {}
    return {f'jump_ins_{z[0]}': sum(zone(x.get('frames_left')) == z[0] for x in xs) for z in ZONES}


def fireball_counts(xs):
    """Jumps at the defender's own fireball that it didn't hit, per FB_KINDS code: jump_ins_fb<code> (all), _nt / _f1 / _f8 (FB_ZONES), _time (1 frame or more) and
    _aa (the anti-aired ones among those with time). Free or not: a jump that arrives during the throw is no failure, and the zone says so.
    {} when a row doesn't say (analyzer output from before T-329)."""
    if any('fireball_situation' not in x for x in xs): return {}
    m = {}
    for c, sit, _ in FB_KINDS:
        ys = [x for x in xs if x['fireball_situation'] == sit and x['result'] != BY_FIREBALL]; z = [fb_zone(x['fireball_left']) for x in ys]
        m[f'jump_ins_fb{c}'] = len(ys); m.update({f'jump_ins_fb{c}_{k[0]}': z.count(k[0]) for k in FB_ZONES})
        m[f'jump_ins_fb{c}_time'] = len(ys) - z.count('nt'); m[f'jump_ins_fb{c}_aa'] = sum(x['result'] in ANTI_AIRED for x, w in zip(ys, z) if w != 'nt')
    return m


CTX_CODE = dict(out_of_pressure='outpress', own_pressure='inpress', knockdown='kd', throw='throw', neutral='neutral')


def context_counts(xs, pre):
    """Per context: jumps, the ones the defender was free for, and the anti-aired ones among those (`pre`_<code>, _free, _aa),
    plus `pre`_ctx_n, the jumps with a context (the share denominator).
    {} when the rows carry no context (analyzer output from before 2026-12-15: unknown, not zero)."""
    if not xs or any(x.get('context') is None for x in xs): return {}
    m = {f'{pre}_ctx_n': len(xs)}
    for ctx, c in CTX_CODE.items():
        ys = [x for x in xs if x['context'] == ctx]; f_ = [x for x in ys if x['defender_free']]
        m[f'{pre}_{c}'] = len(ys); m[f'{pre}_{c}_free'] = len(f_); m[f'{pre}_{c}_aa'] = sum(x['result'] in ANTI_AIRED for x in f_)
    return m
