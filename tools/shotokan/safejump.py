"""Safe jumps on oki (shog approved 2026-12-16 via Discord; spec in work\\proposals\\concept-ideas.md, "Safe-jump check on oki",
with its update bullets and the final numbers).

One `knockdowns` row per knockdown (facts, from the capture): the knockdown advantage, the attacker's first oki choice, the
oki jump's frames and class, the defender's parry (perfect vs regular), the jump's contact and what the attacker did next.
The defender's wake-up option, reversal and the 3 s net stay in `wake_ups` (same replay_id, wake_frame = wake_ups.frame):
this table only adds what wake_ups doesn't hold, and the counters join the two.

  knockdown       a run of the defender's DOWN / GETUP states. wake_frame = the defender's first frame out of GETUP (their
                  first actionable frame, W; the same frame index as wake_ups.frame). A run the round cut before the
                  wake-up with the defender alive is choice 'round ended'; a knockdown that killed is no oki and gets no row.
  kd_adv          W - the attacker's first free frame after the knockdown hit (the analyzer's rule for hits.kd_adv: a
                  movement state, or a new non-recovery action), frames, without the screen freeze of the attacker's own Drive
                  Rush or super in between (T-248: a Drive Rush before the wake-up read 10 frames too many, 27 for 17).
  sj_need         the jumping character's standard safe-jump knockdown advantage (shog, 2026-12-16; suggested by satorha):
                  Chun-Li +46, Zangief +43, A.K.I. +44, everyone else +42; Dhalsim has none (his oki jumps are 'setup').
                  The standard numbers assume a 5-frame reversal (a light DP).
  sj_magic        the number against this defender at this wake-up (T-164, the coaching rule of 2026-12-21):
                  sj_need - (the defender's fastest usable reversal startup - 5), from shotokan/wakerev.py's table (frame
                  data: invincible and anti-air reversals; a super needs its bars, an OD move 2+ Drive bars and no
                  burnout, Lily's enhanced Tomahawk Buster a Condor Wind stock; otherwise the fastest free one). Ed (10f)
                  gives a +42 jumper +37, Lily with a stock (4f) +43. No usable reversal: sj_need (wakerev.NO_REVERSAL).
  rev_move, rev_startup   that reversal ('<Char> <move>') and its startup; NULL when none was usable. Lily's enhanced
                  Tomahawk Buster resting on the counted stock alone reads '... (likely: stock counted from her actions)'
                  (until stocks carrying between rounds is checked in training mode); shown so by safejump show.
  def_drive_w, def_super_w, def_burnout_w, def_stock_w   the defender's Drive (0-60,000), super (0-30,000), burnout (0 / 1)
                  and Lily's counted Condor Wind stocks (wakerev.lily_stocks; NULL for other characters) on W.
  in_range        the distance check: the attacker at their free frame is within the character's oki-jump reach of where
                  the defender wakes up (reach = the 90th percentile of jump-start distances of that character's meaty oki
                  jumps that connected, safejump_calibration.json; pooled under 10), after walking forward for the spare
                  frames (kd_adv - sj_magic) at the character's median forward walk speed; 1 when the oki jump's attack
                  connected, 0 when it was active on W and whiffed against a defender who stayed put (blocked, teched or
                  pressed a normal: too far, or crossed over). sj_available = kd_adv >= sj_magic and in range, or the
                  attacker safe-jumped; 0 when the defender could use an armored reversal (see exception).
  choice          the attacker's first oki choice, what met the wake-up: safe jump, meaty jump (a meaty air attack that
                  isn't safe), late jump, empty jump, setup jump (Dhalsim), jump (class unknown), ground meaty, throw,
                  frame kill (a whiffed button and nothing after), walk back, shimmy (walked back from throw range),
                  wait (stayed within 3 squares, no press), round ended, nothing (far away or never free).
                  frame_kill names what killed frames first ('<Char> <move>', a forward dash, a Drive Rush, an early jump).
  jump_class      for the oki jump (one that starts before W, or within LATE_JUMP frames after, and lands no more than
                  EMPTY_EARLY frames before W):
                    safe     the air attack is active on W (it connected within MEATY_TOL frames of W, or the measured active
                             window covers W) and the jump started at least sj_magic frames before W (d = W - jump start),
                             so the attacker lands in time to block the defender's fastest usable reversal
                    meaty    active on W but d < sj_magic: lands too late to block that reversal; or the defender could
                             use an armored reversal (exception 'safe jump beaten by armor')
                    late     the air attack is active only after W (or the jump started after W, or an empty jump landed
                             more than EMPTY_LATE frames after W): the defender was free first
                    empty    no air attack, or one that was over before W, landing no later than EMPTY_LATE frames after W
                    setup    Dhalsim (no safe-jump number): knockdown, setup and outcome recorded, not judged
                    unknown  an air attack with no contact and no measured active window
  contact         the oki jump's first contact: block, hit, parry, perfect parry (the capture's ParryJust stat within
                  2 frames), anti-aired, traded; else (from the frames after landing) attacker blocked, attacker hit,
                  attacker thrown, whiff.
  parry           the defender's Drive Parry in the 30 frames from W: perfect (ParryJust) / regular / NULL. On an empty
                  jump a parry with no contact is a baited parry.
  land_adv        after a blocked or parried oki jump: the defender's first frame out of blockstun - the attacker's first
                  actionable frame after landing (the attacker's frame advantage).
  def_drive       the defender's Drive change (bars) from the contact to the end of blockstun (negative = lost).
  next_*          the attacker's first ground press within 60 frames of landing: kind throw / strike / drive rush, the move,
                  and its result: hit, punish counter, throw, teched, blocked, whiff, got hit.
  exception       'safe jump beaten by armor (<Char> <move>)' (T-164, grill Q4): the defender could use an armored reversal
                  (E. Honda OD Sumo Headbutt; wakerev.py kind armor) on a knockdown where a safe jump would otherwise have
                  been available or the jump was safe; such a jump is 'meaty', not safe. (Until T-164 it held the
                  exceptions list's Lily Tomahawk Buster with a Condor Wind stock; the stock is now in sj_magic.)

Counters per player and game (game_stats / set_stats; registry groups Offense / Defense): sj_* as the attacker, sjd_* as
the defender (see KEYS). Rates are pooled.

  facts_from_capture(path)      one game's knockdowns + air-attack timing samples (side names), no database
  classify(row, cal)            jump_class / choice / in_range / sj_available from the stored measures and the calibration
  store(con, set_key)           the ingest step 'safejump': knockdowns rows + counters for the set
  calibrate(samples, rows)      air-attack active windows and oki-jump reach -> safejump_calibration.json
  backfill(db, only, workers)   every set from its captures, calibrating first (cli.py safejump backfill; backs up first)
  rescore(con)                  reclassify stored rows with the current calibration (no captures)
  show(con, set_key, player) / table(con, ...)

  py tools\\cli.py safejump backfill [--set KEY] [--workers N] | rescore | show SET_KEY [--player NAME] | table [--char C] [--player CFN|NAME]
"""
import collections as C
import json, os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from . import gamestate as G
from . import wakerev as WR
from . import wakeup as WU

CALIB_FILE = os.path.join(TOOLS, 'safejump_calibration.json')

# ---- shog's numbers (2026-12-16, final; suggested by satorha). Character names as the captures spell them.
SJ_DEFAULT = 42
SJ_NEED = {'Chun-Li': 46, 'Zangief': 43, 'AKI': 44}
SETUP_JUMPERS = {'Dhalsim'}        # no number: his oki jumps are 'setup jump'
# The defender's reversal (T-164): the number against each wake-up is sj_need - (fastest usable reversal startup - 5) from
# shotokan/wakerev.py's table; Lily's stocked Tomahawk Buster (the exceptions list until T-164) is a table row now.
ARMOR_NOTE = 'safe jump beaten by armor'

LIVE = 4
GROUND_Y = 0.05
OKI_AFTER = 30       # a ground press up to 30 frames after W still answers the wake-up (shared_core_turns AFTER)
LATE_JUMP = 12       # a jump starting up to 12 frames after W is an oki jump (class late)
EMPTY_EARLY = 12     # a jump landing more than 12 frames before W is a reposition (frame_kill 'jump'), not the oki jump
EMPTY_LATE = 10      # an empty jump landing more than 10 frames after W is too late (the defender was up and free)
MEATY_TOL = 1        # contact on W or the frame after counts as active on W
SHIMMY_RANGE = 1.3   # units (0.65 squares): about throw range (wake_ups distance p90 for oki throws is 1.12)
WALK_AWAY = 0.15     # units moved away that make a walk back (shared_core_turns _follow)
FAR = 6.0            # units (3 squares): reversal.FAR, farther than this with no oki press is 'nothing'
NEXT_WINDOW = 60     # frames after landing for the attacker's next press
PARRY_WINDOW = 30    # frames after W for the defender's parry
REACH_MIN = 10       # meaty connecting oki jumps a character needs for its own reach
ACTIVE_MIN = 8       # contacts an air attack needs for its own active window

KD_ST = {'DOWN', 'GETUP'}
HIT_ST = {'DAMAGE', 'HOLD'}   # hit or held (T-163: NOKI left out, it is the back dash BAS_DASH_B, never hitstun; as wakeup.py)
ACT = ('ATCK', 'SPECIAL', 'SUPER', 'THROW', 'CATCH')
MOVE = {'FOOTWORK', 'WALK', 'DASH', 'KDASH', 'DUCK_WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN'}
REV_OPTIONS = ('invrev', 'armrev', 'nonrev', 'unkrev', 'drev')   # wake_ups.def_option values that are reversals

CHOICES = (('safe jump', 'safe'), ('meaty jump', 'meaty'), ('late jump', 'late'), ('empty jump', 'empty'), ('setup jump', 'setup'),
           ('jump', 'jump'), ('ground meaty', 'gmeaty'), ('throw', 'throw'), ('frame kill', 'fkill'), ('walk back', 'walkback'),
           ('shimmy', 'shimmy'), ('wait', 'wait'), ('round ended', 'ended'), ('nothing', 'nothing'))
CHOICE_CODE = dict(CHOICES)
JUMP_CHOICE = {'safe': 'safe jump', 'meaty': 'meaty jump', 'late': 'late jump', 'empty': 'empty jump', 'setup': 'setup jump', 'unknown': 'jump'}
SAFE_RES = ('blocked', 'hit', 'pparry', 'parry', 'revblocked', 'beaten', 'other')

COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'kd_frame', 'wake_frame', 'attacker_id', 'defender_id', 'attacker_char',
        'defender_char', 'kd_move', 'kd_kind', 'kd_adv', 'sj_need', 'def_cornered', 'dist_free', 'in_range', 'sj_available',
        'choice', 'frame_kill', 'press_move', 'press_rel',
        'jump_class', 'jump_dir', 'jump_rel', 'land_rel', 'dist_jump', 'air_move', 'air_rel', 'air_active', 'contact', 'contact_rel',
        'parry', 'land_adv', 'def_drive', 'next_kind', 'next_move', 'next_result', 'exception',
        'def_drive_w', 'def_super_w', 'def_burnout_w', 'def_stock_w', 'rev_move', 'rev_startup', 'sj_magic',   # T-164
        'kd_busy')   # T-266
KEYS = (('sj_kd', 'sj_avail', 'sj_avail_safe', 'sj_avail_jump') + tuple(f'sj_kd_{c}' for _, c in CHOICES) +
        tuple(f'sj_safe_{r}' for r in SAFE_RES) +
        ('sj_safe_adv_n', 'sj_safe_adv', 'sj_safe_drive', 'sj_safe_net_n', 'sj_safe_net',
         'sj_meaty_beaten', 'sj_empty_baited', 'sj_empty_bait_paid', 'sj_empty_throw', 'sj_empty_net_n', 'sj_empty_net',
         'sjd_safe', 'sjd_safe_pparry', 'sjd_safe_parry', 'sjd_safe_block', 'sjd_safe_hit', 'sjd_safe_rev', 'sjd_safe_beat',
         'sjd_empty', 'sjd_empty_parried', 'sjd_empty_punished'))


def need_for(char):
    """The jumping character's safe-jump knockdown advantage, or None (Dhalsim)."""
    if char in SETUP_JUMPERS: return None
    return SJ_NEED.get(char, SJ_DEFAULT)


def reversal_for(r, wk=None):
    """The defender's fastest usable reversal at this knockdown's wake-up (wakerev.usable) from the row's stored resources
    (def_*_w) and the wake-up move (wk: wake_ups fields; a Wind Tomahawk Buster there means Lily held a stock)."""
    return WR.usable(r.get('defender_char'), r.get('def_drive_w'), r.get('def_burnout_w'), r.get('def_super_w'),
                     r.get('def_stock_w'), (wk or {}).get('def_move'))


# ---------------------------------------------------------------- capture pass (one game)

def _fam(n):   # shared_core_analyze's move family: a special's _LAND / _END recovery isn't a new action
    return re.sub(r'_(START|END|LAND|LAND_EX|Loop|HIT|MISS|AIR|\d+)$', '', n or '')


def _dir(n):
    for d, k in (('forward', 'JUMP_F'), ('neutral', 'JUMP_N'), ('back', 'JUMP_B')):
        if k in n: return d
    return None


def facts_from_capture(path, loaded=None):
    """One game's capture -> (rows, samples). rows: a dict per knockdown (sides 'p1' / 'p2', raw measures; classify() turns
    them into classes). samples: {'air': [(char, air move label, contact frame - press frame)] for every jump attack that
    made contact (both players, any situation), the input of the air-attack active windows; 'walk': [(char, median forward
    walk speed in units per frame)] per side with 30+ walking frames}."""
    import shared_core_analyze as A
    import shared_core_turns as T
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr = d['frames']
    if not fr: return [], []
    other = G.OTHER
    n_ = len(fr)
    raw = lambda s, k: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    lab = lambda s, k: A.pretty(raw(s, k), char[s]) if raw(s, k) else ''
    st = lambda s, k: fr[k][s].get('act_st_name')
    airborne = lambda s, k: (fr[k][s].get('posY') or 0) > GROUND_Y
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    hits_on = C.defaultdict(list)          # victim side -> [(frame index, hit)]
    for h in d.get('hits') or []:
        k = fidx.get(h.get('frame'))
        if k is not None: hits_on[h['victim']].append((k, h))
    for v in hits_on.values(): v.sort(key=lambda x: x[0])
    hit_at = {s: {k: h for k, h in v} for s, v in hits_on.items()}
    pj = C.defaultdict(list)               # side -> frame indexes of a perfect parry (ParryJust stat rising)
    prev = {}
    for s_ in d.get('stats') or []:
        p, v = s_['player'], (s_.get('changed') or {}).get('ParryJust')
        if v is None: continue
        if prev.get(p) is not None and v > prev[p]:
            k = fidx.get(s_['frame'])
            if k is not None: pj[p].append(k)
        prev[p] = v
    pj_set = {p: set(x for q in v for x in (q - 1, q, q + 1)) for p, v in pj.items()}
    maxhp = G.max_hp(fr)
    same = lambda k, rnd: 0 <= k < n_ and fr[k]['round'] == rnd

    def contact(a, o, k0, k1):
        """First contact in [k0, k1): ('hit' | 'block' | 'parry' | 'perfect parry' | 'held', frame) by a on o, or
        ('anti-aired' | 'traded', frame) when a was hit; (None, None)."""
        rnd = fr[k0]['round'] if 0 <= k0 < n_ else None
        for x in range(max(1, k0), min(n_, k1)):
            if fr[x]['round'] != rnd: break
            jh = x in hit_at.get(a, {}) or (st(a, x) == 'DAMAGE' and st(a, x - 1) != 'DAMAGE')
            dh = x in hit_at.get(o, {}) or (st(o, x) == 'DAMAGE' and st(o, x - 1) != 'DAMAGE')
            if jh and dh: return 'traded', x
            if jh: return 'anti-aired', x
            if dh: return 'hit', x
            if st(o, x) == 'HOLD' and st(o, x - 1) != 'HOLD': return 'held', x
            if x in pj_set.get(o, ()): return 'perfect parry', x   # a perfect parry freezes the attacker without blockstun
            if (fr[x][o].get('blockstun') or 0) > (fr[x - 1][o].get('blockstun') or 0):
                if st(o, x) == 'PARRY' or st(o, x - 1) == 'PARRY':
                    return ('perfect parry' if any(x - 2 <= q <= x + 2 for q in pj.get(o, ())) else 'parry'), x
                return 'block', x
        return None, None

    def press_result(a, o, p, k1):
        """What the attacker's press at p did up to k1: hit / punish counter / throw / teched / blocked / whiff / got hit."""
        rnd = fr[p]['round']
        for x in range(p, min(n_, k1)):
            if fr[x]['round'] != rnd: break
            h = hit_at.get(o, {}).get(x)
            if h is not None and h.get('attacker') == a:
                if st(o, x) == 'HOLD' or st(o, x - 1) == 'HOLD': return 'throw'
                return 'punish counter' if (h.get('victim_counter') or {}).get('fw') else 'hit'
            if x in hit_at.get(a, {}): return 'got hit'
            if st(o, x) == 'HOLD' and st(o, x - 1) != 'HOLD':
                # by how the hold ends (UKEMI: teched), not by the raw hit log, which misses about 1 landed throw in 7 (T-254)
                return 'teched' if WU.held_teched(fr, o, x) else 'throw'
            if (fr[x][o].get('blockstun') or 0) > (fr[x - 1][o].get('blockstun') or 0) and st(o, x) != 'DAMAGE': return 'blocked'
        return 'whiff'

    def jump_span(s, k):
        """(direction, first airborne frame, landing frame) for a jump whose _START action begins at k, or None."""
        up = next((x for x in range(k, min(n_, k + 20)) if airborne(s, x)), None)
        if up is None: return None
        rnd = fr[k]['round']
        land = next((x for x in range(up, min(n_, up + 200)) if not airborne(s, x) or fr[x]['round'] != rnd), None)
        return _dir(raw(s, k)), up, land

    def jump_starts(s, k0, k1):
        return [k for k in range(max(1, k0), min(n_, k1)) if 'JUMP_' in raw(s, k) and raw(s, k).endswith('_START')
                and raw(s, k - 1) != raw(s, k) and not airborne(s, k)]

    # ---- forward walk speed (units per frame, this game's median per side): the walk allowance of the distance check
    walk = []
    for s in ('p1', 'p2'):
        o = other[s]; sp = []
        for k in range(1, n_):
            if st(s, k) == 'WALK' and st(s, k - 1) == 'WALK' and fr[k]['round'] == fr[k - 1]['round']:
                x0, x1, ox = fr[k - 1][s].get('posX') or 0, fr[k][s].get('posX') or 0, fr[k][o].get('posX') or 0
                dx = (x1 - x0) if ox > x0 else (x0 - x1)
                if 0 < dx < 0.2: sp.append(dx)
        if len(sp) >= 30: walk.append((char[s], sorted(sp)[len(sp) // 2]))
    # ---- air-attack timing samples: every jump with an air press that made contact (any situation)
    samples = []
    for s in ('p1', 'p2'):
        o = other[s]
        for k in jump_starts(s, 1, n_):
            if fr[k].get('fight_st') != LIVE: continue
            sp = jump_span(s, k)
            if not sp or sp[2] is None: continue
            _, up, land = sp
            ps = [p for p in T._presses(fr, s, up, land, mn, A.mname, A._same_move) if airborne(s, p)]
            if not ps: continue
            c, x = contact(s, o, ps[0], land + 2)
            if c in ('hit', 'block', 'parry', 'perfect parry'):
                p = max(q for q in ps if q <= x) if any(q <= x for q in ps) else ps[0]   # the press active at contact (a hold move's release)
                samples.append((char[s], lab(s, p), x - p))
    samples = dict(air=samples, walk=walk)

    # Lily's counted Condor Wind stocks (T-164; the capture has no stock counter)
    stocks = {s: WR.lily_stocks(fr, s, lambda k, s=s: raw(s, k)) for s in ('p1', 'p2') if char[s] == 'Lily'}
    rows = []
    for o in ('p1', 'p2'):
        a = other[o]
        k = 1
        while k < n_:
            if not (st(o, k) in KD_ST and st(o, k - 1) not in KD_ST) or fr[k].get('fight_st') != LIVE:
                k += 1; continue
            r0 = k; rnd = fr[k]['round']
            e = k
            while e < n_ and fr[e]['round'] == rnd and st(o, e) in KD_ST: e += 1
            k = e
            woke = e < n_ and fr[e]['round'] == rnd and st(o, e - 1) == 'GETUP' and fr[e].get('fight_st') == LIVE
            if not woke:
                # the round ended first: an oki situation only when the defender was alive (a killing knockdown isn't oki)
                if (fr[min(e, n_) - 1][o].get('hp') or 0) <= 0 or (fr[r0][o].get('hp') or 0) <= 0: continue
            W = e if woke else None
            # ---- the knockdown hit and the attacker's first free frame (shared_core_analyze's kd_adv rule)
            q0 = r0
            while q0 > 1 and fr[q0 - 1]['round'] == rnd and st(o, q0 - 1) in HIT_ST: q0 -= 1
            lim = W if W is not None else e
            kh_list = [x for x, h in hits_on.get(o, []) if q0 - 2 <= x < lim and h.get('attacker') == a]
            kh = kh_list[-1] if kh_list else None
            if kh is None and q0 < r0: kh = q0
            kd_move = None
            if kh is not None and kh in hit_at.get(o, {}):
                aid = hit_at[o][kh].get('attacker_action_id')
                rn = (mn.get(a) or {}).get('%04d' % aid, '') if aid is not None else ''
                kd_move = f'{char[a]} {A.pretty(rn, char[a])}' if rn else None
            # the analyzer's own rule (shared_core_analyze.attacker_free, 2026-12-16): not free in the move's own recovery
            # part or in a move cancelled from the knockdown hit (Ryu 2HP > a whiffed Hashogeki read +73, was +19)
            ka = A.attacker_free(fr, a, kh, lambda j: raw(a, j), char=char[a]) if kh is not None else None
            frozen = A.flash_frames(fr, a, ka, W, lambda j: raw(a, j)) if W is not None and ka is not None else 0   # T-248
            kind = 'knockdown'
            for j in range(kh if kh is not None else r0, e):
                nn = raw(o, j)
                if 'TECH_BR' in nn: kind = 'back recovery'; break
                if 'TECH_FN' in nn: kind = 'normal recovery'; break
                if 'DN_STD' in nn: kind = 'hard knockdown'
            base = dict(side_att=a, side_def=o, round=rnd + 1, round_timer=fr[kh if kh is not None else r0].get('round_timer'),
                        kd_frame=fr[kh if kh is not None else r0].get('i'), wake_frame=W, kd_move=kd_move, kd_kind=kind,
                        kd_adv=(W - ka - frozen) if W is not None and ka is not None and not A.hit_before_free(fr, a, kh, ka) else None, kd_busy=None,
                        choice=None, frame_kill=None, press_move=None, press_rel=None, jump_class=None, jump_dir=None,
                        jump_rel=None, land_rel=None, dist_jump=None, air_move=None, air_rel=None, contact=None, contact_rel=None,
                        parry=None, land_adv=None, def_drive=None, next_kind=None, next_move=None, next_result=None,
                        def_cornered=None, dist_free=None, def_drive_w=None, def_super_w=None, def_burnout_w=None, def_stock_w=None)
            if base['kd_adv'] is not None: base['kd_busy'] = int(A.kept_busy(fr, a, kh, ka, lambda j: raw(a, j), char[a]))
            if W is None:
                base['choice'] = 'round ended'; rows.append(base); continue
            gs = G.state_at(fr, W, maxhp)
            xo = gs[o]['x']
            base['def_cornered'] = gs[o]['cornered']
            # the defender's resources on W: which reversals they could use (T-164)
            base.update(def_drive_w=gs[o]['drive'], def_super_w=gs[o]['super'], def_burnout_w=gs[o]['burnout'],
                        def_stock_w=stocks[o][W] if o in stocks else None)
            if ka is not None:
                base['dist_free'] = round(abs((fr[ka][a].get('posX') or 0) - xo), 3)
            # ---- the defender's parry in the 30 frames from W: perfect (ParryJust) / regular
            if any(W - 2 <= q <= W + PARRY_WINDOW for q in pj.get(o, ())): base['parry'] = 'perfect'
            elif any(st(o, x) == 'PARRY' for x in range(W, min(n_, W + PARRY_WINDOW + 1)) if same(x, rnd)): base['parry'] = 'regular'
            start, stop = A.first_choice(fr, a, kh, ka, lambda j: raw(a, j), char[a]) if kh is not None else None, W + OKI_AFTER
            if start is None or ka is None and start > stop:
                base['choice'] = 'nothing'; rows.append(base); continue
            # ---- the attacker's first oki choice: events from the free frame (or a follow-up before it, T-266) to W + OKI_AFTER, in order
            jumps = [j for j in jump_starts(a, start, min(stop, W + LATE_JUMP)) if same(j, rnd)]
            spans = {j: jump_span(a, j) for j in jumps}
            in_air = set()
            for j, sp in spans.items():
                if sp: in_air.update(range(j, (sp[2] if sp[2] is not None else sp[1] + 200) + 1))
            presses = [p for p in T._presses(fr, a, start, stop + 1, mn, A.mname, A._same_move) if p not in in_air and same(p, rnd)]
            moves = []   # forward dashes / Drive Rushes (approaches) and backdashes
            for j in range(max(1, start), min(n_, stop + 1)):
                if not same(j, rnd) or fr[j][a].get('action_id') == fr[j - 1][a].get('action_id'): continue
                nn = raw(a, j)
                if nn.startswith('BAS_DASH_F') or 'RUSH' in nn or 'CTA_DASH' in nn: moves.append((j, 'approach', 'Drive Rush' if ('RUSH' in nn or 'CTA_DASH' in nn) else 'forward dash'))
                elif nn.startswith('BAS_DASH_B'): moves.append((j, 'back', 'backdash'))
            events = sorted([(j, 'jump', None) for j in jumps] + [(p, 'press', None) for p in presses] + moves)
            fk = []
            backed = fk_button = False
            for idx, (k0, what, det) in enumerate(events):
                nxt = events[idx + 1][0] if idx + 1 < len(events) else None
                if what == 'approach':
                    if not fk or fk[-1] != det: fk.append(det)
                    continue
                if what == 'back':
                    backed = True; break
                if what == 'jump':
                    sp = spans.get(k0)
                    if not sp: continue
                    dirn, up, land = sp
                    if dirn == 'back': backed = True; break
                    if land is not None and land < W - EMPTY_EARLY:
                        fk.append('jump'); continue
                    # ---- the oki jump
                    end_air = land if land is not None else min(n_, up + 200)
                    ps = [p for p in T._presses(fr, a, up, end_air, mn, A.mname, A._same_move) if airborne(a, p)]
                    c, cx = contact(a, o, up, end_air + 3)
                    if c == 'held': c = 'hit'
                    # the air attack: the press active at contact, else the last one before landing (a hold move's release)
                    P = (max(q for q in ps if q <= cx) if cx is not None and any(q <= cx for q in ps) else ps[-1]) if ps else None
                    base.update(choice='jump', jump_dir=dirn, jump_rel=k0 - W, land_rel=(land - W) if land is not None else None,
                                dist_jump=round(abs((fr[k0][a].get('posX') or 0) - xo), 3),
                                air_move=f'{char[a]} {lab(a, P)}' if P is not None else None, air_rel=(P - W) if P is not None else None,
                                contact=c, contact_rel=(cx - W) if cx is not None else None)
                    if c in ('anti-aired', 'traded') and P is None: base['air_move'] = None
                    after0 = max(land if land is not None else W, cx if cx is not None else 0)
                    if c is None:
                        # no contact in the air: what happened around the landing (the defender's answer)
                        for x in range(max(W, land or W), min(n_, (land or W) + 60)):
                            if not same(x, rnd): break
                            if x in hit_at.get(a, {}) or (st(a, x) == 'DAMAGE' and st(a, x - 1) != 'DAMAGE'): base['contact'] = 'attacker hit'; break
                            if st(a, x) == 'HOLD' and st(a, x - 1) != 'HOLD': base['contact'] = 'attacker thrown'; break
                            if (fr[x][a].get('blockstun') or 0) > (fr[x - 1][a].get('blockstun') or 0): base['contact'] = 'attacker blocked'; break
                            if st(a, x) in ACT and x > (land or W) + 1: break
                        base['contact'] = base['contact'] or 'whiff'
                    if c in ('block', 'parry', 'perfect parry'):
                        # the defender's free frame: the first frame after the contact's hitstop + the blockstun left then
                        # (a follow-up that keeps them blocking doesn't hide it)
                        hx = next((x for x in range(cx, min(n_, cx + 40)) if not (fr[x][o].get('hitstop') or 0)), None)
                        bend = (hx + (fr[hx][o].get('blockstun') or 0)) if hx is not None else None
                        afree = None
                        for x in range(max(cx, land or cx), min(n_, (land or cx) + 60)):
                            if st(a, x) in MOVE or st(a, x) == 'DEF': afree = x; break
                            if x > (land or cx) and fr[x][a].get('action_id') != fr[x - 1][a].get('action_id') and st(a, x) in ACT \
                                    and not airborne(a, x): afree = x; break
                        if bend is not None and afree is not None: base['land_adv'] = bend - afree
                        d1 = fr[hx if hx is not None else min(n_ - 1, cx + 20)][o].get('drive') or 0
                        base['def_drive'] = round((d1 - (fr[cx - 1][o].get('drive') or 0)) / 10000, 2)
                    # the attacker's next ground press after landing
                    if land is not None:
                        nxp = [p for p in T._presses(fr, a, land, land + NEXT_WINDOW, mn, A.mname, A._same_move) if not airborne(a, p) and same(p, rnd)]
                        if nxp:
                            p = nxp[0]; nl = lab(a, p); nr = raw(a, p)
                            base['next_move'] = f'{char[a]} {nl}'
                            base['next_result'] = press_result(a, o, p, nxp[1] if len(nxp) > 1 else p + 60)
                            base['next_kind'] = ('throw' if nl.startswith('Throw') or base['next_result'] in ('throw', 'teched') else
                                                 'drive rush' if ('RUSH' in nr or 'CTA_DASH' in nr) else 'strike')
                    break
                # ---- a ground press
                p = k0
                if p > W + OKI_AFTER: break
                pl = lab(a, p)
                res = press_result(a, o, p, nxt if nxt is not None and nxt > p else p + 90)
                if res == 'whiff' and p < W and nxt is not None and nxt - p < 60:
                    fk.append(f'{char[a]} {pl}'); fk_button = True; continue
                base.update(choice='throw' if (pl.startswith('Throw') or res in ('throw', 'teched')) else 'ground meaty',
                            press_move=f'{char[a]} {pl}', press_rel=p - W)
                break
            base['frame_kill'] = ', '.join(fk) if fk else None
            if base['choice'] is None:
                if fk_button and not backed:   # a whiffed button and nothing after (a dash or an early jump alone isn't one)
                    base['choice'] = 'frame kill'
                else:
                    lo = max(start, W - 20)
                    xs = [(fr[x][a].get('posX') or 0) for x in range(lo, min(n_, W + OKI_AFTER)) if same(x, rnd)]
                    toward = (xo - (fr[lo][a].get('posX') or 0)) > 0
                    away = (max(0.0, (xs[0] - min(xs)) if toward else (max(xs) - xs[0]))) if xs else 0
                    walked_back = backed or away > WALK_AWAY or any('BACKWARD' in raw(a, x) for x in range(lo, min(n_, W + 15)) if same(x, rnd))
                    close = min((abs((fr[x][a].get('posX') or 0) - xo) for x in range(start, W + 1) if same(x, rnd)), default=99)
                    if walked_back:
                        base['choice'] = 'shimmy' if close <= SHIMMY_RANGE else 'walk back'
                    elif gs['dist'] <= FAR:
                        base['choice'] = 'wait'
                    else:
                        base['choice'] = 'nothing'
            rows.append(base)
    return rows, samples


# ---------------------------------------------------------------- classification (from stored measures + calibration)

def load_calibration(path=None):
    p = path or CALIB_FILE
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, max(0, int(round(q * (len(xs) - 1)))))] if xs else None


def calibrate(samples, rows):
    """samples: {'air': [(char, label, rel)], 'walk': [(char, speed)]}; rows: knockdown dicts with attacker_char, contact,
    contact_rel, dist_jump. -> {'air_active': {char: {label: [lo, hi, n]}}, 'reach': {char: [p90, n]}, 'reach_pooled': p90,
    'walk': {char: [median units per frame, games]}}."""
    by = C.defaultdict(list)
    for ch, lb, rel in samples.get('air', ()):
        if lb and rel is not None and rel >= 0: by[(ch, lb)].append(rel)
    act = C.defaultdict(dict)
    for (ch, lb), xs in by.items():
        if len(xs) >= ACTIVE_MIN: act[ch][lb] = [_pct(xs, 0.02), _pct(xs, 0.99), len(xs)]
    wk = C.defaultdict(list)
    for ch, v in samples.get('walk', ()): wk[ch].append(v)
    reach = C.defaultdict(list); pooled = []
    for r in rows:
        if r.get('contact') in ('block', 'hit', 'parry', 'perfect parry') and r.get('contact_rel') is not None \
                and r['contact_rel'] <= MEATY_TOL and r.get('dist_jump') is not None:
            reach[r['attacker_char']].append(r['dist_jump']); pooled.append(r['dist_jump'])
    return dict(note='Safe-jump check calibration (shotokan/safejump.py calibrate, from the captures): air_active[char][move] = '
                     '[2nd, 99th percentile of contact frame - press frame, contacts] over every jump attack that made contact; '
                     'reach[char] = [90th percentile of the jump-start distance (units) of meaty oki jumps that connected, n]; '
                     f'characters with fewer than {REACH_MIN} use reach_pooled; walk[char] = [median forward walk speed, units per frame, '
                     'games] (the distance check credits walking forward in the spare frames kd_adv - sj_magic).',
                air_active={ch: dict(sorted(v.items())) for ch, v in sorted(act.items())},
                reach={ch: [round(_pct(xs, 0.9), 3), len(xs)] for ch, xs in sorted(reach.items())},
                reach_pooled=round(_pct(pooled, 0.9), 3) if pooled else None,
                walk={ch: [round(_pct(xs, 0.5), 4), len(xs)] for ch, xs in sorted(wk.items())})


def reach_of(cal, char):
    r = (cal.get('reach') or {}).get(char)
    if r and r[1] >= REACH_MIN: return r[0]
    return cal.get('reach_pooled')


AVOID = REV_OPTIONS + ('backdash', 'dash', 'fjump', 'njump', 'bjump', 'iair', 'dair', 'di', 'parry')   # wake-up options that avoid or go through a jump attack


def classify(r, cal, wk=None):
    """Fill jump_class, choice (for jump rows), sj_need, sj_magic, rev_move / rev_startup, in_range, sj_available,
    air_active and exception on a row dict (stored measures). wk: the wake_ups fields for this wake-up (def_option,
    def_move), for the distance check of an oki jump whose attack whiffed and for Lily's stock."""
    ch = r['attacker_char']
    need = need_for(ch)
    r['sj_need'] = need
    rv = reversal_for(r, wk)
    r['rev_move'], r['rev_startup'] = rv['move'], rv['startup']
    magic = WR.magic(need, rv['startup'])
    r['sj_magic'] = magic
    armor = rv['armor'] if need is not None else None
    r['exception'] = None
    reach = reach_of(cal, ch)
    # walking forward in the spare frames (kd_adv - sj_magic) closes distance before the jump
    spare = max(0, (r.get('kd_adv') or 0) - (magic or SJ_DEFAULT))
    walk = ((cal.get('walk') or {}).get(ch) or [0])[0]
    r['in_range'] = None if (reach is None or r.get('dist_free') is None) else int(r['dist_free'] - spare * walk <= reach)
    if r.get('contact') in ('block', 'hit', 'parry', 'perfect parry'): r['in_range'] = 1   # the oki jump's attack did connect
    r['sj_available'] = None if magic is None or r.get('kd_adv') is None or r['in_range'] is None else \
        int(r['kd_adv'] >= magic and r['in_range'] == 1)
    if armor and r['sj_available'] == 1:   # an armored reversal goes through a safe jump: not available (T-164 Q4)
        r['sj_available'] = 0; r['exception'] = f'{ARMOR_NOTE} ({armor})'
    if r.get('jump_rel') is None:
        r['jump_class'] = None; r['air_active'] = None
        if r.get('choice') in JUMP_CHOICE.values(): r['choice'] = 'jump'
        return r
    d = -r['jump_rel']
    active = None
    c, cr = r.get('contact'), r.get('contact_rel')
    if r.get('air_rel') is None:
        active = None
    elif r['air_rel'] >= 0:
        active = 0          # pressed on or after W: can't be active on W
    elif c in ('block', 'hit', 'parry', 'perfect parry') and cr is not None:
        active = 1 if cr <= MEATY_TOL else 0
    else:
        lb = r['air_move'][len(ch) + 1:] if (r.get('air_move') or '').startswith(ch + ' ') else r.get('air_move')
        win = ((cal.get('air_active') or {}).get(ch) or {}).get(lb)
        if win:
            lo, hi = r['air_rel'] + win[0], r['air_rel'] + win[1]   # relative to W
            landed = r.get('land_rel')
            # landed before W (posY reads ground a frame early on some landings, so 2 frames of slack): over before W
            if hi < 0 or (landed is not None and landed < -2): active = 'early'
            elif lo > MEATY_TOL: active = 0
            else: active = 1
    if ch in SETUP_JUMPERS: cls = 'setup'
    elif r['jump_rel'] >= 0: cls = 'late'
    elif r.get('air_rel') is None or active == 'early':
        cls = 'late' if (r.get('land_rel') is not None and r['land_rel'] > EMPTY_LATE) else 'empty'
    elif active is None: cls = 'unknown'
    elif active == 1:
        cls = 'safe' if d >= magic else 'meaty'
        if cls == 'safe' and armor:   # T-164 Q4: the armored reversal beats it, so it isn't safe
            cls = 'meaty'; r['exception'] = f'{ARMOR_NOTE} ({armor})'
    else: cls = 'late'
    r['jump_class'] = cls
    r['air_active'] = None if active is None else (0 if active == 'early' else active)
    # distance check on the jump itself: an air attack active on W that never touched a defender who stayed put (blocked,
    # teched, pressed a normal) missed at that spacing (too far, or crossed over / under)
    if active == 1 and c in ('whiff', 'attacker blocked', 'attacker hit', 'attacker thrown') and wk is not None             and wk.get('def_option') not in AVOID:
        r['in_range'] = 0
    r['choice'] = JUMP_CHOICE[cls]
    if cls == 'safe': r['sj_available'] = 1   # it happened, so it was available (a dash-in isn't credited by the walk allowance)
    return r


def safe_result(r, wk):
    """The outcome of a safe (or any oki) jump from the attacker's side: SAFE_RES code."""
    c = r.get('contact')
    opt = (wk or {}).get('def_option')
    if c == 'perfect parry': return 'pparry'
    if c == 'parry': return 'parry'
    if c == 'block': return 'blocked'
    if c == 'hit': return 'hit'
    if c in ('anti-aired', 'traded', 'attacker hit', 'attacker thrown'): return 'beaten'
    if c == 'attacker blocked' and opt in REV_OPTIONS: return 'revblocked'
    return 'other'


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no',
                       (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def _wakes(con, set_key):
    """{(replay_id, wake frame index): wake_ups fields} for the set (written by the 'reversal' step, which runs first)."""
    out = {}
    for rid, f, opt, mv, rev, rres, dealt, taken in con.execute(
            'SELECT replay_id, frame, def_option, def_move, reversal, rev_result, ev_dealt, ev_taken FROM wake_ups WHERE set_key = ?', (set_key,)):
        out[(rid, f)] = dict(def_option=opt, def_move=mv, reversal=rev, rev_result=rres, ev_dealt=dealt, ev_taken=taken)
    return out


def build_rows(set_key, rid, pid, chs, facts, cal, wakes):
    rows = []
    for b in facts:
        a, o = b['side_att'], b['side_def']
        r = {c: b.get(c) for c in COLS}
        r.update(set_key=set_key, replay_id=rid, attacker_id=pid[a], defender_id=pid[o], attacker_char=chs[a], defender_char=chs[o])
        wk = wakes.get((rid, r['wake_frame'])) if r['wake_frame'] is not None else None
        classify(r, cal, wk)
        rows.append(r)
    return rows


def counters(rows, wakes):
    """{(replay_id, player_id): {KEYS counter: value}} for attackers (sj_*) and defenders (sjd_*)."""
    out = {}
    z = lambda key: out.setdefault(key, dict.fromkeys(KEYS, 0))
    for r in rows:
        m, md = z((r['replay_id'], r['attacker_id'])), z((r['replay_id'], r['defender_id']))
        wk = wakes.get((r['replay_id'], r['wake_frame'])) if r['wake_frame'] is not None else None
        net = None if not wk or wk.get('ev_taken') is None else (wk['ev_taken'] or 0) - (wk['ev_dealt'] or 0)
        m['sj_kd'] += 1
        m[f"sj_kd_{CHOICE_CODE[r['choice']]}"] += 1
        if r['sj_available'] == 1:
            m['sj_avail'] += 1
            m['sj_avail_safe'] += r['choice'] == 'safe jump'
            m['sj_avail_jump'] += r['jump_class'] is not None
        if r['choice'] == 'safe jump':
            res = safe_result(r, wk)
            m[f'sj_safe_{res}'] += 1
            if r['contact'] in ('block', 'parry', 'perfect parry') and r['land_adv'] is not None:
                m['sj_safe_adv_n'] += 1; m['sj_safe_adv'] += r['land_adv']
            if r['contact'] == 'block' and r['def_drive'] is not None:
                m['sj_safe_drive'] += -r['def_drive']
            if net is not None:
                m['sj_safe_net_n'] += 1; m['sj_safe_net'] += net
            md['sjd_safe'] += 1
            md['sjd_safe_pparry'] += res == 'pparry'; md['sjd_safe_parry'] += res == 'parry'
            md['sjd_safe_block'] += res == 'blocked'; md['sjd_safe_hit'] += res == 'hit'
            md['sjd_safe_rev'] += bool(wk and wk.get('def_option') in REV_OPTIONS)
            md['sjd_safe_beat'] += res == 'beaten'
        elif r['choice'] == 'meaty jump':
            m['sj_meaty_beaten'] += safe_result(r, wk) == 'beaten'
        elif r['choice'] == 'empty jump':
            baited = r['parry'] is not None
            paid = baited and r['next_result'] in ('hit', 'punish counter', 'throw')
            m['sj_empty_baited'] += baited; m['sj_empty_bait_paid'] += paid
            m['sj_empty_throw'] += r['next_kind'] == 'throw'
            if net is not None:
                m['sj_empty_net_n'] += 1; m['sj_empty_net'] += net
            md['sjd_empty'] += 1; md['sjd_empty_parried'] += baited; md['sjd_empty_punished'] += paid
    return out


def _write(con, set_key, rows, charof, wakes):
    con.execute('DELETE FROM knockdowns WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO knockdowns ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r.get(c) for c in COLS) for r in rows])
    per_game = counters(rows, wakes)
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


def store(con, set_key, extra_dirs=(), facts=None, cal=None):
    """The ingest step: read the set's captures, write knockdowns + counters. Returns the rows. Needs wake_ups (step 'reversal')."""
    cal = load_calibration() if cal is None else cal
    wakes = _wakes(con, set_key)
    rows, charof = [], {}
    for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, set_key):
        charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        if facts is not None and rid in facts:
            f = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: continue
            f = facts_from_capture(path)[0]
        rows += build_rows(set_key, rid, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2}, f, cal, wakes)
    _write(con, set_key, rows, charof, wakes)
    return rows


def _stored(con, set_key):
    return [dict(zip(COLS, r)) for r in con.execute(f"SELECT {','.join(COLS)} FROM knockdowns WHERE set_key = ? ORDER BY replay_id, kd_frame", (set_key,))]


def rescore(con, set_keys=None, cal=None):
    """Reclassify stored knockdowns with the current calibration and rewrite the counters (no captures)."""
    cal = load_calibration() if cal is None else cal
    keys = set_keys or [r[0] for r in con.execute('SELECT DISTINCT set_key FROM knockdowns')]
    n = 0
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for sk in keys:
        rows = _stored(con, sk)
        wakes = _wakes(con, sk)
        charof = {}
        for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, sk):
            charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        for r in rows:
            wk = wakes.get((r['replay_id'], r['wake_frame'])) if r['wake_frame'] is not None else None
            classify(r, cal, wk)
        _write(con, sk, rows, charof, wakes); n += 1
        if n % 200 == 0: con.commit()
        _chunk(con)
    con.commit()
    return n


# ---------------------------------------------------------------- backfill (every set, from the captures)

def _job(args):
    rid, path = args
    try:
        rows, samples = facts_from_capture(path)
        return rid, rows, samples, None
    except Exception as e:
        return rid, None, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False, recalibrate=True):
    """Fill knockdowns and the sj_* / sjd_* counters for every set (or one) from the captures, without a re-analysis.
    With recalibrate (all sets only), the air-attack windows and reach are measured from the same pass and written to
    safejump_calibration.json before the rows are classified. Back up first."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    q = 'SELECT set_key, replay_id, capture_file, p1_char, p2_char FROM games' + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no'
    jobs, sets_of, miss, chars = [], C.defaultdict(list), 0, {}
    for sk, rid, cap, c1, c2 in con.execute(q, (only,) if only else ()):
        p = _capture_path(rid, cap)
        if p: jobs.append((rid, p)); sets_of[sk].append(rid); chars[rid] = {'p1': c1, 'p2': c2}
        else: miss += 1
    facts, samples = {}, dict(air=[], walk=[])
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, f, smp, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            _chunk(con)
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            facts[rid] = f; samples['air'] += smp['air']; samples['walk'] += smp['walk']
            if not quiet and i % 500 == 0: print(f'{i}/{len(jobs)} captures read', flush=True)
    cal = load_calibration()
    if recalibrate and not only:
        flat = [dict(r, attacker_char=chars[rid][r['side_att']]) for rid, rs in facts.items() for r in rs]
        cal = calibrate(samples, flat)
        json.dump(cal, open(CALIB_FILE, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    n = rows = 0
    for sk, rids in sets_of.items():
        if not any(r in facts for r in rids): continue
        rows += len(store(con, sk, facts={r: facts[r] for r in rids if r in facts}, cal=cal)); n += 1
        if n % 200 == 0: con.commit()
        _chunk(con)
    con.commit(); con.close()
    return dict(sets=n, games=len(facts), knockdowns=rows, skipped=miss, air_samples=len(samples['air']))


# ---------------------------------------------------------------- reading it back

def show(con, set_key, player=None):
    """Text: one set's knockdowns, game by game, from the attacker's side (player = a name or CFN for theirs only)."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    wakes = _wakes(con, sk)
    rows = sorted((r for r in _stored(con, sk) if pid is None or r['attacker_id'] == pid), key=lambda r: (gno.get(r['replay_id']) or 0, r['kd_frame'] or 0))
    if not rows: return f'{sk}: no knockdowns'
    L = [f'{sk}: {len(rows)} knockdowns']
    for r in rows:
        wk = wakes.get((r['replay_id'], r['wake_frame'])) or {}
        need = f"/{r['sj_magic']}" if r['sj_magic'] else ''
        if r['sj_magic'] and r['rev_move']: need += f" vs {r['rev_move']} {r['rev_startup']}f"
        where = 'corner' if r['def_cornered'] else 'midscreen'
        s = (f"  G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {names.get(r['attacker_id'])} ({r['attacker_char']}) "
             f"knocked down {names.get(r['defender_id'])} ({r['kd_move'] or '?'}, {r['kd_kind']}), {where}: "
             f"+{r['kd_adv'] if r['kd_adv'] is not None else '?'}{need}"
             f"{' (safe jump available)' if r['sj_available'] else ''} -> {r['choice']}")
        if r['frame_kill']: s += f" after {r['frame_kill']}"
        if r['press_move']: s += f" ({r['press_move']} at {r['press_rel']:+d}f)"
        if r['jump_rel'] is not None:
            pressed = '' if r['air_rel'] is None else ' pressed %+df' % r['air_rel']
            at = '' if r['contact_rel'] is None else ' at %+df' % r['contact_rel']
            landed = '?' if r['land_rel'] is None else '%+df' % r['land_rel']
            s += (f" ({r['jump_dir']} jump {-r['jump_rel']}f before the wake-up, landed {landed}, "
                  f"{r['air_move'] or 'no air attack'}{pressed}; {r['contact']}{at}")
            if r['land_adv'] is not None: s += f", {r['land_adv']:+d} on landing"
            if r['def_drive'] is not None: s += f", defender Drive {r['def_drive']:+.2f}"
            if r['next_move']: s += f"; then {r['next_move']} -> {r['next_result']}"
            s += ')'
        if wk.get('def_option'): s += f"; defender: {wk['def_option']}{' (' + wk['def_move'] + ')' if wk.get('def_move') else ''}"
        if r['parry']: s += f", {r['parry']} parry"
        if r['exception']: s += f"; {r['exception']}"
        L.append(s)
    return '\n'.join(L)


def table(con, where='', args=()):
    """Text: knockdowns by oki choice and jump class, safe jumps when available, the safe-jump outcome mix and empty-jump
    baits (non-excluded sets; where filters knockdowns k)."""
    base = f"FROM knockdowns k JOIN sets s USING (set_key) LEFT JOIN wake_ups w ON w.set_key = k.set_key AND w.replay_id = k.replay_id AND w.frame = k.wake_frame " \
           f"WHERE (s.excluded IS NULL OR s.excluded = '') {where}"
    n = con.execute(f'SELECT COUNT(*) {base}', args).fetchone()[0]
    if not n: return 'no knockdowns'
    L = [f'{n:,} knockdowns']
    for ch, c in con.execute(f'SELECT k.choice, COUNT(*) {base} GROUP BY 1 ORDER BY 2 DESC', args):
        L.append(f'  {ch:<14}{c:>8,}{100 * c / n:>7.1f}%')
    av, avs = con.execute(f"SELECT COUNT(*), SUM(k.choice = 'safe jump') {base} AND k.sj_available = 1", args).fetchone()
    L.append(f'safe jump available (knockdown >= the number, in range): {av:,}; safe-jumped {avs or 0:,} ({100 * (avs or 0) / max(1, av):.1f}%)')
    rows = con.execute(f"SELECT k.contact, w.def_option {base} AND k.choice = 'safe jump'", args).fetchall()
    if rows:
        mix = C.Counter(safe_result({'contact': c}, {'def_option': o}) for c, o in rows)
        L.append(f'safe jumps {len(rows):,}: ' + ', '.join(f'{k} {mix[k]} ({100 * mix[k] / len(rows):.1f}%)' for k in SAFE_RES if mix[k]))
    e, eb = con.execute(f"SELECT COUNT(*), SUM(k.parry IS NOT NULL) {base} AND k.choice = 'empty jump'", args).fetchone()
    if e: L.append(f'empty jumps {e:,}: defender parried (baited) {eb or 0:,} ({100 * (eb or 0) / e:.1f}%)')
    return '\n'.join(L)
