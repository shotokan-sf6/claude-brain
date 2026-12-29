r"""Wake-up options and their EV (shog approved 2026-12-16, relayed by the shotokan-discord session).

Three parts, one pass over each wake-up the reversal step already finds (reversal.facts_from_capture):

1. **Backdash.** A backdash is the capture state NOKI with action BAS_DASH_B (never DASH, so timings and after_block missed
   it before 2026-12-16). Logged as a wake-up and after-block action (timings 'dash: BAS_DASH_B', after_block 'backdash'),
   with its recovery (`margin_frame`: the first frame it can act, 23 for most characters, the wiki's back dash total) and the
   throw-invulnerable frames the capture shows (`throw_invuln` > 0 from the backdash's first frame). The capture's counter
   only carries over from the state before (1 frame after a wake-up, 2 after blockstun or hitstun, 0 from neutral) and a
   backdash is never airborne in the capture (posY 0), so `throw_inv` is that carried protection, not the move's own.
2. **Instant air options** (exactly these four, shog: "anything else please confirm with me"): Juri Shiku-sen (dive kick;
   'j.MP > ' when the jump MP came first), Chun-Li Hundred Lightning Kicks in the air (Lightning Legs), Cammy Cannon Strike
   (dive kick), C. Viper Burn Kick in the air. Recorded as 'air: <Character> <move>' when the wake-up jump (its airborne arc
   starts from BAS_JUMP_*: not Hooligan, not a ground Burn Kick hop) leads into one before landing, with `air_delay` = frames
   from the first airborne frame to the air special: instant when <= INSTANT (10: the earliest is 6 for all four, Cammy's
   cluster runs 6-10 and the next starts at 14), else delayed (Juri's j.MP > Shiku-sen: instant when the MP comes within
   INSTANT; air_delay still counts to the dive kick); and its result (hit, traded, blocked, anti-aired, whiffed).
3. **EV.** The defender's option on every wake-up (first action within OPT_WINDOW frames of waking up) x the attacker's oki
   choice (wake_ups.choice) -> net damage over EV_WINDOW (3 s) from the wake-up, defender's view: damage dealt - damage taken
   (per-frame life drops, so recoverable-health regen doesn't hide damage) - the cost of the option (Drive bars x the
   defender character's Drive bar value + super bars x the super bar value + the burnout cost when the spend burnt them out,
   reversal_calibration.json, the reversal economy's values). Invincibility comes from frame data (shotokan/invuln.py), never
   from move names: a special or super is 'invincible reversal' only when frame data says fully / strike invincible from
   frame 1; armor or a counter from frame 1 is its own option; non-invincible ones (most SA1 projectiles, Cammy SA2, OD
   fireballs) are 'special / super (not invincible)'; moves frame data doesn't have are 'reversal (invincibility unknown)'.

Options (wake_ups.def_option): block, tech (throw tech), invrev (invincible reversal), armrev (armor / counter), nonrev
(special or super, not invincible), unkrev (invincibility unknown), drev (Drive Reversal), parry (Drive Parry), di (Drive
Impact), backdash, dash (forward dash), fjump / njump / bjump, iair / dair (instant / delayed air option), normal (wake-up
normal), other. `block` means blocked, hit or thrown before acting, or no action in the window.
  T-254 (2026-12-26), what read `block` before: a throw tech of a throw that was already on the player (the game goes straight
  into the hold, no throw animation: it's a tech when the hold breaks into UKEMI, not DAMAGE; def_frames is then the frame the
  throw connected); an action after a few frames of standing guard (state DEF without blockstun); a parry that catches the meaty
  on the first frame; and a press that was counter-hit on its first frame, named from the input bits (a throw tech, else a
  normal with def_move empty; captures with the counter flags, Classic controls). A button that turns into a throw tech or a
  special within KARA frames is that option (it read `normal`).

Stored per set and defender (set_stats, set-level only, sparse: a missing counter is 0), over wake-ups whose choice isn't
'far': wev_n / wev_net, wev_<opt>_n / _net, wev_<opt>_<choice>_n / _net (choice meaty, throw, jump, bait, block, walkback,
held) and wev_<opt>_cov_n / _net (covered = bait + block + walk back + held). Registry (group Defense): wakeup_opt_<opt>_pct
(how often), wakeup_ev_<opt> (net per wake-up), wakeup_ev_<opt>_vs_meaty / _vs_throw / _vs_cov.

  py tools\cli.py wakeup backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME] | table [--player CFN|NAME] [--char C]
"""
import collections as C
import re

OPT_WINDOW = 12     # frames after waking up within which the first action is the wake-up option (~ reaction time, REACT)
KARA = 3            # frames within which a button's start still turns into the throw or special it was pressed for
INSTANT = 10        # an air special at most this many frames after leaving the ground is instant
EV_WINDOW = 180     # frames (3 s) of net damage after the wake-up
AIR_LOOK = 90       # frames after the jump start to look for the air special
AIR_OPTIONS = {     # shog 2026-12-16: exactly these four; any other character's air option needs his OK first
    'Juri': re.compile(r'SHIKKUSEN(?!.*LAND)'),
    'Chun-Li': re.compile(r'HYAKURETSU_SKY'),
    'Cammy': re.compile(r'CANNONSTRIKE(?!.*LAND)'),
    'C.Viper': re.compile(r'Burning.*Air(?!.*Land)'),
}
JUMP_ST = {'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'WJUMP', 'WSJUMP', 'TJUMP', 'FALL', 'JDEF'}
ATTACK_ST = {'ATCK', 'SPECIAL', 'SUPER', 'CATCH', 'THROW', 'ATCK_LAND'}
from .metrics import WAKEUP_OPTIONS   # (code, label, what) per option: one list for the registry and this module
OPTIONS = tuple(o for o, _, _ in WAKEUP_OPTIONS)
OPTION_LABEL = {o: lab for o, lab, _ in WAKEUP_OPTIONS}
CHOICES = {'meaty': 'meaty', 'throw': 'throw', 'jump': 'jump', 'bait': 'bait', 'block': 'block', 'walk back': 'walkback', 'held': 'held'}
COVER = ('bait', 'block', 'walk back', 'held')


# ---------------------------------------------------------------- capture side

def backdash_info(fr, side, k):
    """(recovery, throw_inv) for a backdash starting at frame k: the first frame it can act (margin_frame) and the frames
    from its start with the capture's throw_invuln counter above 0."""
    rec = fr[k][side].get('margin_frame')
    ti = 0
    for j in range(k, min(len(fr), k + 40)):
        if (fr[j][side].get('throw_invuln') or 0) > 0: ti += 1
        else: break
    return rec, ti


def is_backdash(st, name):
    return st == 'NOKI' and (name or '').startswith('BAS_DASH_B')


def jump_dir(name):
    """fjump / njump / bjump from the jump's start name (BAS_JUMP_F_START, 'BAS_JUMP_B _START', BAS_Hi_JUMP_N_START)."""
    m = re.search(r'JUMP_?\s*([FNB])', name or '')
    return {'F': 'fjump', 'N': 'njump', 'B': 'bjump'}[m.group(1)] if m else 'fjump'


def air_option(fr, side, k0, nm, char, pretty, raw_hits=None, other=None):
    """The wake-up jump starting at frame k0 led into one of AIR_OPTIONS before landing -> dict(move, delay, instant, result,
    frame, drive) or None. nm(side, k) -> the analyzer's raw name; pretty(name, char) -> its label."""
    rx = AIR_OPTIONS.get(char)
    if rx is None: return None
    rnd = fr[k0]['round']
    up = next((j for j in range(k0, min(len(fr), k0 + 12)) if fr[j]['round'] == rnd and (fr[j][side].get('posY') or 0) > 0), None)
    if up is None: return None
    pre, ks = [], None
    for j in range(up, min(len(fr), k0 + AIR_LOOK)):
        f = fr[j][side]
        if fr[j]['round'] != rnd or (f.get('posY') or 0) <= 0 or f.get('act_st_name') in ('DAMAGE', 'HOLD'): break
        n = nm(side, j)
        if f.get('act_st_name') == 'SPECIAL' and rx.search(n):
            ks = j; break
        if n.startswith('ATK_') and (not pre or pre[-1] != n): pre.append((n, j))
    if ks is None: return None
    lab = pretty(nm(side, ks), char)
    first = ks
    if pre and char == 'Juri':   # Juri's option is jump MP cancelled into the dive kick: instant is judged on the MP
        p = pretty(pre[-1][0], char)
        lab = (p if p.startswith('j.') else 'j.' + re.sub(r'^\d', '', p)) + ' > ' + lab
        first = pre[0][1]
    delay = ks - up
    land = next((j for j in range(ks, min(len(fr), ks + 90)) if fr[j]['round'] != rnd or (fr[j][side].get('posY') or 0) <= 0), min(len(fr) - 1, ks + 90))
    res = 'whiffed'
    if raw_hits is not None and other is not None:
        o = other[side]
        mine = next((k for k, _ in raw_hits.get(side, []) if ks <= k <= land + 6), None)
        theirs = next((k for k, _ in raw_hits.get(o, []) if k0 <= k <= land + 6), None)
        blocked = any((fr[j][o].get('blockstun') or 0) > 0 for j in range(ks, min(len(fr), land + 6)))
        if mine is not None and theirs is not None and abs(mine - theirs) <= 2: res = 'traded'
        elif theirs is not None and (mine is None or theirs < mine): res = 'anti-aired'
        elif mine is not None: res = 'hit'
        elif blocked: res = 'blocked'
    win = range(ks, min(len(fr), ks + 12))
    d0 = fr[ks - 1][side].get('drive') or 0
    drive = 0.0 if fr[ks - 1][side].get('burnout') else max(0, d0 - min((fr[j][side].get('drive') or 0) for j in win)) / 10000
    return dict(move=f'{char} {lab}', delay=delay, instant=int(first - up <= INSTANT), result=res, frame=ks,
                drive=round(drive, 2) if drive >= 1.5 else 0.0)


def ev_window(fr, o, a, w):
    """(dealt, taken) by the defender o over EV_WINDOW frames from the wake-up frame w (per-frame life drops, same round)."""
    rnd = fr[w]['round']; dealt = taken = 0
    for j in range(max(1, w), min(len(fr), w + EV_WINDOW)):
        if fr[j]['round'] != rnd: break
        taken += max(0, (fr[j - 1][o].get('hp') or 0) - (fr[j][o].get('hp') or 0))
        dealt += max(0, (fr[j - 1][a].get('hp') or 0) - (fr[j][a].get('hp') or 0))
    return dealt, taken


def held_teched(fr, o, k):
    """The defender o is held (HOLD) from frame index k: True when they teched. A tech breaks the hold into UKEMI; a throw that
    lands goes on into DAMAGE. Not read from the hit log: it misses about 1 landed throw in 7 (T-254, 326 of 2,204 in 500 games)."""
    e = k
    while e < len(fr) and fr[e]['round'] == fr[k]['round'] and fr[e][o].get('act_st_name') == 'HOLD': e += 1
    return e < len(fr) and fr[e]['round'] == fr[k]['round'] and fr[e][o].get('act_st_name') == 'UKEMI'


def pressed_into(fr, o, k):
    """What the defender pressed into a counter hit at frame index k, from the input bits (0x10 LP ... 0x200 HK): 'tech' for
    LP + LK within 2 frames of each other, 'normal' for another button, None when nothing new was pressed in the 7 frames before.
    A move beaten on its first frame never shows its animation."""
    new = lambda j: (fr[j][o].get('input') or 0) & ~(fr[j - 1][o].get('input') or 0) & 0x3F0
    j = next((j for j in range(k, max(0, k - 8), -1) if new(j)), None)
    if j is None: return None
    b = 0
    for i in range(max(1, j - 2), j + 1): b |= new(i)
    return 'tech' if b & 0x90 == 0x90 else 'normal'


def turned_special(fr, o, k, last):
    """The normal showing at frame k is only the start of a special or super: that one follows it directly, within KARA frames
    (the fastest normal is active on its 4th frame, so none can have hit) and by frame `last`. The reversal step's test (T-289);
    defender_option's own also takes a throw."""
    for j in range(k + 1, min(k + KARA, last) + 1):
        st = fr[j][o].get('act_st_name')
        if fr[j].get('round') != fr[k].get('round') or st not in ('ATCK', 'SPECIAL', 'SUPER'): return False
        if st != 'ATCK': return True
    return False


def defender_option(fr, o, a, w, nm, char, pretty, wk, raw_hits, other, countered=()):
    """The defender's wake-up option (first action within OPT_WINDOW frames). wk: the reversal step's wake dict (its
    reversal, rev_level, rev_drive / rev_super, burnout_after), so a reversal it found is classified the same way.
    countered: frame indexes of the counter hits the defender took.
    Returns the def_* / air_* / ev_* fields for wake_ups."""
    from . import invuln
    rnd = fr[w]['round']
    out = dict(def_option='block', def_move=None, def_frames=None, air_delay=None, air_result=None, def_recovery=None,
               def_throw_inv=None, ev_drive=0.0, ev_super=0.0, ev_burnout=0)
    for k in range(w, min(len(fr), w + OPT_WINDOW + 1)):
        if fr[k]['round'] != rnd: break
        f = fr[k][o]; st = f.get('act_st_name'); n = nm(o, k)
        if st == 'DAMAGE':   # hit before acting, or counter-hit out of a press that never showed (T-254)
            opt = next((pressed_into(fr, o, x) for x in (k, k - 1) if x in countered), None)
            if opt: out.update(def_option=opt, def_move=f'{char} Throw attempt' if opt == 'tech' else None, def_frames=k - w)
            break
        if (f.get('blockstun') or 0) > 0 and st != 'PARRY': break   # blocked (a parry that catches the meaty shows blockstun too)
        if st == 'HOLD':   # grabbed: thrown, or a throw tech (T-254)
            if held_teched(fr, o, k): out.update(def_option='tech', def_move=f'{char} Throw attempt', def_frames=k - w)
            break
        if st == 'FOOTWORK' and n.startswith('BAS_TECH'): continue                  # the wake-up animation running on
        if st == 'ATCK' and k + KARA <= min(len(fr) - 1, w + OPT_WINDOW) and any(
                fr[j][o].get('act_st_name') in ATTACK_ST and nm(o, j) != n for j in range(k + 1, k + KARA + 1)):
            continue   # a button that turned into a throw or special right away (LK, then LP a frame later): that is the option
        opt = None
        if st == 'PARRY':
            opt = 'parry'
            end = next((j for j in range(k, min(len(fr), k + 120)) if fr[j][o].get('act_st_name') != 'PARRY'), k)
            d0 = fr[w - 1][o].get('drive') or 0
            if not fr[w - 1][o].get('burnout'):
                out['ev_drive'] = round(max(0, d0 - (fr[end][o].get('drive') or 0)) / 10000, 2)
        elif is_backdash(st, n):
            opt = 'backdash'; out['def_recovery'], out['def_throw_inv'] = backdash_info(fr, o, k)
        elif st in ('DASH', 'KDASH'):
            opt = 'dash'
        elif st in JUMP_ST or n.startswith(('BAS_JUMP', 'BAS_Hi_JUMP')):
            opt = jump_dir(n)
            ao = air_option(fr, o, k, nm, char, pretty, raw_hits, other)
            if ao:
                opt = 'iair' if ao['instant'] else 'dair'
                out.update(def_move=ao['move'], air_delay=ao['delay'], air_result=ao['result'], ev_drive=ao['drive'])
        elif st in ATTACK_ST:
            lab = pretty(n, char) if n else ''
            kind = wk.get('reversal')
            if kind == 'drive reversal' or n.startswith('ATK_CTA_4'):
                opt = 'drev'
            elif lab.startswith('Throw'):
                opt = 'tech'
            elif lab.startswith('Drive Impact'):
                opt = 'di'
            elif st in ('SPECIAL', 'SUPER') or kind in ('od', 'super', 'special'):
                level = wk.get('rev_level') if kind == 'super' else None
                if not level:
                    m = re.match(r'(SA[123]|CA)\b', lab)
                    level = m.group(1) if m else None
                look = lab
                if kind == 'od' or (kind is None and _od_drain(fr, o, w, k) >= 1.5):
                    look = re.sub(r'( \((?:L|M|H|OD)\))+$', '', lab) + ' (OD)'
                    out['ev_drive'] = wk.get('rev_drive') or round(_od_drain(fr, o, w, k), 2)
                if kind == 'super':
                    out['ev_super'] = wk.get('rev_super') or 0.0
                    out['ev_drive'] = wk.get('rev_drive') or 0.0
                elif st == 'SUPER' and kind is None:
                    out['ev_super'] = round(_super_drain(fr, o, w, k), 2)
                cls = invuln.reversal_class(char, None if level and (kind == 'super' or st == 'SUPER') else look,
                                            level if (kind == 'super' or st == 'SUPER') else None)
                opt = {'invincible': 'invrev', 'armor': 'armrev', 'none': 'nonrev'}.get(cls, 'unkrev')
                lab = look if look != lab else lab
            else:
                opt = 'normal'
            out['def_move'] = f'{char} {lab}' if lab else None
            if kind == 'drive reversal':
                out['ev_drive'] = wk.get('rev_drive') or 0.0
            out['ev_burnout'] = int(bool(wk.get('burnout_after')))
        else:
            continue   # standing, walking, crouching, guarding with nothing to block yet (DEF): keep looking
        out['def_option'] = opt; out['def_frames'] = k - w
        break
    out['ev_dealt'], out['ev_taken'] = ev_window(fr, o, a, w)
    return out


def _od_drain(fr, o, w, k):
    if fr[w - 1][o].get('burnout'): return 0.0
    d0 = fr[w - 1][o].get('drive') or 0
    return max(0, d0 - min((fr[j][o].get('drive') or 0) for j in range(w - 1, min(len(fr), k + 13)))) / 10000


def _super_drain(fr, o, w, k):
    s0 = fr[w - 1][o].get('super') or 0
    return max(0, s0 - min((fr[j][o].get('super') or 0) for j in range(w - 1, min(len(fr), k + 13)))) / 10000


# ---------------------------------------------------------------- scoring and counters (database rows)

def score(r, cal, val):
    """Fill ev_cost / ev_net on a wake_ups row dict in place. val = reversal._val."""
    if r.get('def_option') is None or r.get('ev_dealt') is None:
        r['ev_cost'] = r['ev_net'] = None; return r
    ch = r['defender_char']
    cost = (r.get('ev_drive') or 0) * val(cal, 'drive_bar', ch) + (r.get('ev_super') or 0) * val(cal, 'super_bar', ch)
    if r.get('ev_burnout'): cost += val(cal, 'burnout', ch, 'cost')
    r['ev_cost'] = round(cost)
    r['ev_net'] = round((r['ev_dealt'] or 0) - (r['ev_taken'] or 0) - cost)
    return r


def counters(rows):
    """{defender_id: {wev_* counter: value}} over rows with an option and a choice that isn't 'far' (sparse)."""
    out = C.defaultdict(lambda: C.defaultdict(float))
    for r in rows:
        if r.get('def_option') is None or r.get('ev_net') is None or r.get('choice') in (None, 'far'): continue
        m = out[r['defender_id']]; o = r['def_option']; net = r['ev_net']
        c = CHOICES.get(r['choice'])
        for key in ('wev', f'wev_{o}') + ((f'wev_{o}_{c}',) if c else ()) + ((f'wev_{o}_cov',) if r['choice'] in COVER else ()):
            m[key + '_n'] += 1; m[key + '_net'] += net
    return out


def write_counters(con, set_key, rows):
    """Replace the set's wev_* counters (set_stats, set-level, sparse; wev_n written for both players even when 0)."""
    con.execute("DELETE FROM set_stats WHERE set_key = ? AND metric LIKE 'wev%'", (set_key,))
    players = {p for (p,) in con.execute('SELECT p1_player_id FROM games WHERE set_key = ? UNION SELECT p2_player_id FROM games WHERE set_key = ?',
                                         (set_key, set_key))}
    cnt = counters(rows)
    for p in players:
        m = dict(cnt.get(p) or {})
        m.setdefault('wev_n', 0); m.setdefault('wev_net', 0)
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, round(v, 3)) for k, v in m.items() if v or k in ('wev_n', 'wev_net')])


# ---------------------------------------------------------------- timings / after_block fixes for sets already stored

def timing_counters(timings):
    """The timings counters set_stats / game_stats keep per player and event (shared_core_db.set_stats), from rows with
    'event', 'action', 'frames_until'."""
    m = {}
    for ev in ('after block', 'wake-up'):
        ts = [t for t in timings if t['event'] == ev]
        k = ev.replace(' ', '_').replace('-', '_')
        kind = lambda t: (t['action'] or '').split(':')[0]
        m[f'{k}_n'] = len(ts)
        m[f'{k}_attack'] = sum(kind(t) in ('atck', 'special', 'super') for t in ts)
        m[f'{k}_attack_f0'] = sum(kind(t) in ('atck', 'special', 'super') and (t['frames_until'] or 0) <= 1 for t in ts)
        m[f'{k}_hold'] = sum((t['action'] or '').startswith('nothing') for t in ts)
        m[f'{k}_jump'] = sum((t['action'] or '').startswith('jump') for t in ts)
        m[f'{k}_parry'] = sum((t['action'] or '').startswith('parry') for t in ts)
        m[f'{k}_backdash'] = sum((t['action'] or '').startswith('dash: BAS_DASH_B') for t in ts)
        if ev == 'wake-up': m['wake_up_air'] = sum((t['action'] or '').startswith('air:') for t in ts)   # air options: wake-up only
    return m


TIMING_KEYS = tuple(f'{e}_{x}' for e in ('after_block', 'wake_up') for x in ('n', 'attack', 'attack_f0', 'hold', 'jump', 'parry', 'backdash')) + ('wake_up_air',)


def capture_fixes(d, char, mn):
    """From a labelled capture: the timings events (A.capture_timings, the analyzer's own loop) and the after-block exits
    whose defender action is a backdash (shared_core_turns.after_block_exits). Returns (timings, exits) with side names."""
    import shared_core_analyze as A, shared_core_turns as T
    fr = d['frames']
    side_name = {'p1': 'p1', 'p2': 'p2'}
    tim = A.capture_timings(fr, mn, char, side_name, d['info'].get('replay_id'))
    other = {'p1': 'p2', 'p2': 'p1'}
    exits = T.after_block_exits(fr, mn, char, other, A.mname, A.pretty)
    return tim, exits


# ---------------------------------------------------------------- show / table (text for reviews and the report)

def _pool(rows):
    t = C.defaultdict(lambda: [0, 0])
    for r in rows:
        if r['def_option'] is None or r['ev_net'] is None or r['choice'] in (None, 'far'): continue
        for c in (r['choice'], 'all') + (('covered',) if r['choice'] in COVER else ()):
            x = t[(r['def_option'], c)]; x[0] += 1; x[1] += r['ev_net']
    return t


def table(con, where='', args=(), min_n=1):
    """Text table: defender option x attacker oki choice -> wake-ups and net per wake-up (defender's view)."""
    q = f"""SELECT w.def_option, w.choice, w.ev_net FROM wake_ups w JOIN sets s USING (set_key)
            WHERE COALESCE(s.excluded,'') = '' {where}"""
    rows = [dict(def_option=a, choice=b, ev_net=c) for a, b, c in con.execute(q, args)]
    t = _pool(rows)
    cols = ('all', 'meaty', 'throw', 'covered', 'bait', 'block', 'walk back', 'held', 'jump')
    n_all = sum(v[0] for (o, c), v in t.items() if c == 'all') or 1
    L = [f"{'option':<34}{'share':>7}" + ''.join(f'{c:>16}' for c in cols)]
    for o in OPTIONS:
        if (o, 'all') not in t or t[(o, 'all')][0] < min_n: continue
        cells = []
        for c in cols:
            n, s = t.get((o, c), (0, 0))
            cells.append(f'{s / n:+7.0f} (n={n:<5})' if n else f"{'':>16}")
        L.append(f'{OPTION_LABEL[o]:<34}{100 * t[(o, "all")][0] / n_all:6.1f}%' + ''.join(f'{x:>16}' for x in cells))
    return '\n'.join(L)


# ---------------------------------------------------------------- backfill (every set, from the captures, no re-analysis)

def _job(args):
    rid, path = args
    try:
        import shared_core_analyze as A
        from . import reversal as R
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
        tim, ex = capture_fixes(d, char, mn)
        wakes, exp, _ = R.facts_from_capture(path, loaded=(d, char, mn))
        return rid, (wakes, exp), tim, ex, None
    except Exception as e:
        return rid, None, None, None, f'{type(e).__name__}: {e}'


def _align(stored, new, key_s, key_n):
    """Pair stored rows with recomputed ones: in order when both lists have the same length and keys, else by a key that is
    unique on both sides. -> [(stored, new)], unmatched count."""
    if len(stored) == len(new) and all(key_s(a) == key_n(b) for a, b in zip(stored, new)):
        return list(zip(stored, new)), 0
    cs, cn = C.Counter(map(key_s, stored)), C.Counter(map(key_n, new))
    bn = {key_n(b): b for b in new if cn[key_n(b)] == 1}
    pairs = [(a, bn[key_s(a)]) for a in stored if cs[key_s(a)] == 1 and key_s(a) in bn]
    return pairs, len(new) - len(pairs)


def apply_fixes(con, rid, pid, tim, ex):
    """Update one game's timings / after_block rows whose first action is a backdash or an air option (recomputed from the
    capture by the analyzer's own code). Only those rows change. -> counts."""
    n = C.Counter()
    side_of = {v: k for k, v in pid.items()}
    for s in ('p1', 'p2'):
        st = con.execute('SELECT timing_id, event, round, round_timer, action FROM timings WHERE replay_id = ? AND player_id = ? ORDER BY timing_id',
                         (rid, pid[s])).fetchall()
        nw = [t for t in tim if t['player'] == s]
        pairs, miss = _align(st, nw, lambda a: (a[1], a[2], a[3]), lambda b: (b['event'], b['round'], b['round_timer']))
        n['timings_unmatched'] += miss
        for a, b in pairs:
            # 2026-12-16: also a super jump (C. Viper's High Jump read 'special: BAS_Hi_JUMP_...' before shared_core_analyze.mark_super_jumps)
            if b['action'].startswith(('dash: BAS_DASH_B', 'air:', 'jump: BAS_Hi_JUMP')):
                con.execute('UPDATE timings SET action = ?, frames_until = ?, recovery = ?, throw_inv = ?, air_delay = ? WHERE timing_id = ?',
                            (b['action'], b['frames_until'], b.get('recovery'), b.get('throw_inv'), b.get('air_delay'), a[0]))
                n['timings_' + ('backdash' if b['action'].startswith('dash') else 'air' if b['action'].startswith('air') else 'superjump') + '_' + b['event'].replace(' ', '_').replace('-', '_')] += 1
                if a[4] != b['action']: n['timings_changed'] += 1
    st = con.execute('SELECT rowid, defender_id, round, round_timer, action FROM after_block WHERE replay_id = ? ORDER BY rowid', (rid,)).fetchall()
    pairs, miss = _align(st, ex, lambda a: (side_of.get(a[1]), a[2], a[3]), lambda b: (b[0], b[1], b[2]))
    n['after_block_unmatched'] += miss
    for a, b in pairs:
        if b[3] == 'backdash':
            con.execute('UPDATE after_block SET action = ?, action_move = ?, frames_until = ?, recovery = ?, throw_inv = ? WHERE rowid = ?',
                        (b[3], b[4], b[5], b[6], b[7], a[0]))
            n['after_block_backdash'] += 1
            n['after_block_was_' + (a[4] or 'none').replace(' ', '_')] += 1
    return n


def recount(con, set_key, charof):
    """The timings counters (TIMING_KEYS) and the after-block counters (shared_core_turns.AB_KEYS) of a set, from its stored
    rows, into game_stats and set_stats."""
    import shared_core_turns as T
    per = C.defaultdict(list)
    for rid, p, ev, act, fu in con.execute('SELECT replay_id, player_id, event, action, frames_until FROM timings WHERE set_key = ?', (set_key,)):
        per[(rid, p)].append(dict(event=ev, action=act, frames_until=fu))
    ab = C.defaultdict(list)
    for rid, p, sign, act, res in con.execute('SELECT replay_id, defender_id, adv_sign, action, result FROM after_block WHERE set_key = ?', (set_key,)):
        ab[(rid, p)].append(dict(adv_sign=sign, action=act, result=res))
    tot = C.defaultdict(lambda: C.Counter())
    has_ab = bool(ab)
    for (rid, p) in charof:
        m = timing_counters(per.get((rid, p), [])) if per else {}
        if has_ab: m.update(T.ab_counters(ab.get((rid, p), [])))
        if not m: continue
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, charof[(rid, p)], k, v) for k, v in m.items()])
        tot[p].update(m)
    for p, m in tot.items():
        ks = (TIMING_KEYS if per else ()) + (T.AB_KEYS if has_ab else ())
        con.execute(f"DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({','.join('?' * len(ks))})", (set_key, p, *ks))
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, m.get(k, 0)) for k in ks])


def backfill(db, only=None, workers=None, quiet=False):
    """Every set (or one) from its captures, without a re-analysis: wake_ups rebuilt by the reversal step's code (now with the
    option and EV columns, and the rev_* / wev_* counters), the timings / after_block rows whose first action is a backdash
    or an air option updated in place, and their counters recounted. Back up first (the CLI does)."""
    import sqlite3, os
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE, reversal as R
    con = sqlite3.connect(db); STORE.ensure(con, db)
    q = ('SELECT set_key, replay_id, capture_file, p1_player_id, p2_player_id, p1_char, p2_char FROM games'
         + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no')
    jobs, meta, sets_of, miss = [], {}, C.defaultdict(list), 0
    for sk, rid, cap, p1, p2, c1, c2 in con.execute(q, (only,) if only else ()):
        p = R._capture_path(rid, cap)
        meta[rid] = (sk, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2})
        if p: jobs.append((rid, p)); sets_of[sk].append(rid)
        else: miss += 1
    facts, counts, errors = {}, C.Counter(), []
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, fx, tim, exits, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            _chunk(con)
            if err:
                errors.append((rid, err)); miss += 1; continue
            facts[rid] = fx
            counts.update(apply_fixes(con, rid, meta[rid][1], tim, exits))
            if not quiet and i % 500 == 0: print(f'{i}/{len(jobs)} captures read', flush=True); con.commit()
    cal = R.load_calibration(); n = 0
    for sk, rids in sets_of.items():
        if not any(r in facts for r in rids): continue
        R.store(con, sk, cal=cal, facts={r: facts[r] for r in rids if r in facts})
        charof = {}
        for rid in rids:
            _, pid, chs = meta[rid]
            for s in ('p1', 'p2'): charof[(rid, pid[s])] = chs[s]
        recount(con, sk, charof)
        n += 1
        if n % 200 == 0: con.commit()
        _chunk(con)
    con.commit(); con.close()
    if not quiet:
        for rid, e in errors[:20]: print('skip', rid, e)
    return dict(sets=n, games=len(facts), skipped=miss, **counts)


def show(con, set_key, player=None):
    """Text: one set's wake-ups from the defender's side: option, attacker choice, net, details."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    rows = con.execute("""SELECT replay_id, round, round_timer, frame, defender_id, choice, def_option, def_move, def_frames, air_delay,
                                 air_result, def_recovery, def_throw_inv, ev_dealt, ev_taken, ev_cost, ev_net FROM wake_ups WHERE set_key = ?""", (sk,)).fetchall()
    rows = sorted((r for r in rows if pid is None or r[4] == pid), key=lambda r: (gno.get(r[0]) or 0, r[3]))
    L = []
    for d in sorted({r[4] for r in rows}):
        mine = [r for r in rows if r[4] == d]
        sc = [r for r in mine if r[16] is not None and r[5] != 'far']
        tot = sum(r[16] for r in sc)
        L.append(f"{names.get(d)} waking up: {len(mine)} wake-ups, {len(sc)} with an oki choice, net {tot / len(sc):+.0f} per wake-up" if sc else f"{names.get(d)}: no wake-ups")
        for r in mine:
            det = r[7] or ''
            if r[6] == 'backdash': det = f'recovery {r[11]}f, throw-invulnerable {r[12]}f in the capture'
            if r[6] in ('iair', 'dair'): det += f' ({r[9]}f after leaving the ground, {r[10]})'
            L.append(f"   G{gno.get(r[0])} R{r[1]} @{r[2]}  vs {r[5]:<9} {OPTION_LABEL.get(r[6], r[6]):<34} {det}  "
                     f"dealt {r[13]} taken {r[14]} cost {r[15]} -> {r[16]:+}" if r[16] is not None else f"   G{gno.get(r[0])} R{r[1]} @{r[2]}  {r[6]}")
    return '\n'.join(L)
