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
"""
import re
import shared_core_projectiles as PJ
from shotokan import movelabels as MV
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


def jump_ins(fr, names, side_name, side_char, other, mname, pretty, rid, perfect):
    """perfect: perfect_parries(d) of the same capture."""
    out = []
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
            if res in ANSWERED: free = True   # they answered it, so they could (pressing the anti-air itself isn't 'busy')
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
            out.append(dict(game_id=rid, round=rnd + 1, round_timer=fr[s0]['round_timer'], frame=s0, jumper=side_name[j], defender=side_name[d],
                            direction=dirn, jump_attack=pretty(jmove, side_char[j]) if jmove else None, result=res,
                            defender_free=free, pressed=pretty(pressed, side_char[d]) if pressed else None,
                            anti_air_with=pretty(aa_by, side_char[d]) if aa_by else None, opened=opened,
                            distance=round(abs((fr[s0][j].get('posX') or 0) - (fr[s0][d].get('posX') or 0)), 2), land_distance=round(dx, 2),
                            context=ctx, context_gap=gap, context_side=cside,
                            jump_type=jtype, cancel_from=cancel_from))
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
                jump_ins_busy=len(xs) - len(f_), jump_ins_busy_hit=sum(x['result'] == 'hit' for x in xs if not x['defender_free']),
                jump_ins_busy_blocked=sum(x['result'] == 'blocked' for x in xs if not x['defender_free']),
                jump_ins_blocked_opened=sum(bool(x['opened']) for x in xs if x['result'] == 'blocked'), **context_counts(xs, 'jump_ins'))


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
