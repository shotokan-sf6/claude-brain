"""Behaviour spectra for player reads.

Each axis is a 1-5 scale between two opposite ends (3 = in between). Scores are computed from the
capture data of one set, for one player, and compared with every player-set reviewed so far
(the built-in cut points below are the 20/40/60/80th percentiles of the 33 player-sets in sf6.db on 2026-11-18;
spectra_calibrate.py recalibrates them from every player-set except the configured player's, stored in sf6.db and
loaded with load_cuts()).

Axes
- Temperament (defense): Impulsive (1) <-> Mindful (5). Share of after-block / wake-up situations where
  the player's first action was an attack, special, super, throw, jump or Drive Parry within 2 frames
  (reversal timing). Blocked-again situations (no choice made) are left out. Offense isn't measured here.
- Adaptability: Inelastic (1) <-> Elastic (5). For moves (not jabs) that got the player counter-hit, punished
  or checked in earlier games, how often they kept using them in later games (per round), weighted by how often each
  was punished. Needs 2+ games and at least one punished move that was used again or dropped. Only counted when the
  plan was losing (lost that game or behind in the set) or the move kept getting punished (2+ times or 2,000+ damage,
  weighted 1.5x; in a won game only 3,500+ damage from that move counts); keeping a punished move in a winning plan is neutral ("Kept a winning plan", 3/5).
- Temperament (offense): Impulsive (1) <-> Mindful (5). After the opponent blocks one of their attacks, how often the
  player presses again (attack, jump, Drive Rush) within 3 frames of being free, instead of delaying, walking or waiting.
- Initiative: Reactive (1) <-> Proactive (5). Share of neutral exchanges (after 20+ quiet frames) the player starts.
  (Until 2026-12-04 it was averaged with the forward share of neutral movement; that is the Direction spectrum now.)
- Composure: Steady (1) <-> Tilts (5). Rate of actions started in the 15 s after taking a 2,000+ combo and the first 20 s
  of a round after losing the last one, against the rest of the time.
- Variety: Scripted (1) <-> Mixed (5). Spread within a kind of choice (2026-12-03, so it no longer re-measures risk):
  which button after blocking (among the times they attacked), and which non-risky wake-up option (hold, throw tech,
  a button, jump forward / neutral / back, parry, dash; reversal specials and supers left out). Normalized entropy.
- Resource use: Conservative (1) <-> Spendthrift (5). Drive bars + half a point per super bar + 1 per burnout, per round.
- Risk tolerance: Low (1) <-> High (5). Risky options per round: wake-up reversals (special / super on
  wake-up), Drive Impacts, Drive Reversals, raw Drive Rushes (half weight: 1 bar and a clean or counter hit if
  checked, a generally safe way to start pressure), supers and forward jumps.
- Neutral: Grounded (1) <-> Airborne (5). Forward and neutral jumps per round (2026-12-03).
- Offense mix: Strikes (1) <-> Throws (5). Throws as a share of the hits that opened the opponent up in pressure and
  okizeme (2026-12-03).
- Defense method: Blocks (1) <-> Parries (5). Drive Parry and Drive Reversal as a share of after-block and wake-up
  situations, holding block included (2026-12-03).
- Button economy: Patient (1) <-> Busy (5). Decision presses per round (Theory #4, 2026-12-03); read it next to damage per
  press to tell observant from passive.
- Press value: Low (1) <-> High (5). Damage dealt per decision press (2026-12-04). Feeds the Button economy combination
  label (Theory #4: patient and high value is observant, patient and low is passive).
Movement spectra (2026-12-04, shared_core_movement.py counts in beh_cache.json; neutral frames only, 15+ s needed):
- Footwork rhythm: Stutter-stepper (1) <-> Glider (5). Direction changes per neutral minute, minus 2x the share (%) of
  walking done in 30+ frame stretches (score reversed: more changes = stutter-stepper).
- Direction: Advancer (1) <-> Retreater (5). Forward share (%) of neutral walking plus half the space gained toward the
  opponent per neutral minute (score reversed).
- Neutral posture: Crouched (1) <-> Upright (5). Share of neutral frames crouching (score reversed). Not used in the
  combination labels; an Upright 5 adds the tell "rarely crouches" (open to lows).
- Gap-closing: Walks in (1) <-> Dashes / rushes in (5). Forward dashes plus raw Drive Rushes per round.
- Escape: Holds ground (1) <-> Back-dasher (5). Back dashes per round.

Combination labels (2026-12-04, shog): style_labels() names pairs of spectra (1-2 = one end, 4-5 = the other; no label
when either is 3). See PAIRS and work/proposals/movement-and-combination-labels.md. The site computes the same labels in
web/src/lib/styleLabels.ts: keep the two in step.

Set-only axes (2026-12-03): Composure, Adaptability and Variety describe one set (5-7% of their variance is between players), so
the site shows them on set pages and leaves them out of profile averages and player comparisons (SET_ONLY).

Character baselines (2026-12-03): every other axis is scored against the player's character. spectra_calibrate.py stores
each character's mean raw value per axis (pool without the configured player, shrunk toward the pool mean with SHRINK
player-sets of weight), and score() shifts a raw value by (pool mean - character mean) before the cut points.
"""
import collections as C, json, re, sys

AXES = [
    dict(key='temperament', axis='Temperament (defense)', left='Impulsive', right='Mindful'),
    dict(key='temperament_off', axis='Temperament (offense)', left='Impulsive', right='Mindful'),
    dict(key='elasticity', axis='Adaptability', left='Inelastic', right='Elastic'),
    dict(key='risk', axis='Risk tolerance', left='Low', right='High'),
    dict(key='initiative', axis='Initiative', left='Reactive', right='Proactive'),
    dict(key='composure', axis='Composure', left='Steady', right='Tilts'),
    dict(key='variety', axis='Variety', left='Scripted', right='Mixed'),
    dict(key='resources', axis='Resource use', left='Conservative', right='Spendthrift'),
    dict(key='space', axis='Space', left='Gives ground', right='Takes ground'),
    dict(key='cashin', axis='Cash-in', left='Speculative', right='Cashes in'),
    dict(key='airborne', axis='Neutral', left='Grounded', right='Airborne'),
    dict(key='throwmix', axis='Offense mix', left='Strikes', right='Throws'),
    dict(key='parrymix', axis='Defense method', left='Blocks', right='Parries'),
    dict(key='busy', axis='Button economy', left='Patient', right='Busy'),
    dict(key='pressvalue', axis='Press value', left='Low', right='High'),
    dict(key='rhythm', axis='Footwork rhythm', left='Stutter-stepper', right='Glider'),
    dict(key='direction', axis='Direction', left='Advancer', right='Retreater'),
    dict(key='posture', axis='Neutral posture', left='Crouched', right='Upright'),
    dict(key='closing', axis='Gap-closing', left='Walks in', right='Dashes / rushes in'),
    dict(key='escape', axis='Escape', left='Holds ground', right='Back-dasher'),
]
SET_ONLY = {'composure', 'elasticity', 'variety'}   # describe one set (Variety added 2026-12-03: 7% of its spread is between players); left out of profile averages and player comparisons
CHAR_ADJUST = {a['key'] for a in AXES} - SET_ONLY   # scored against the character's baseline
SHRINK = 20   # player-sets of weight pulling a character's mean toward the pool mean (small samples stay near the pool)
CHAR_MEANS = {}   # {axis_key: {character: mean raw}} from settings 'spectra_char_means' (spectra_calibrate.py)
POOL_MEANS = {}   # {axis_key: pool mean raw}
REVERSED = {'temperament', 'temperament_off', 'elasticity', 'rhythm', 'direction', 'posture'}   # a higher raw value points to the left end
ZERO_FLOOR = {'throwmix', 'parrymix'}   # shares where a raw 0 is the left end whatever the character (none of the openers were throws)
# cut points (20/40/60/80th percentiles of the pool, 2026-11-18); a raw value below cut[0] scores 1, above cut[3] scores 5
CUTS = {
    'temperament': [0.30, 0.38, 0.43, 0.51],   # impulsive share: higher = more impulsive (score reversed)
    'elasticity': [0.0, 0.18, 0.40, 0.71],       # 2026-11-27: second-half share of the opponent's best first-half weapon's damage per round; higher = inelastic (reversed)
    'risk': [2.0, 2.5, 3.5, 4.0],              # risky options per round: higher = more risk
    'temperament_off': [0.07, 0.12, 0.17, 0.26],  # share of immediate re-presses after a blocked attack (score reversed)
    'initiative': [0.37, 0.42, 0.47, 0.56],     # forward-movement share and exchanges started
    'composure': [1.02, 1.15, 1.34, 1.48],      # action rate after adversity / otherwise (most players speed up a bit)
    'variety': [0.51, 0.57, 0.6, 0.69],         # normalized entropy of after-block / wake-up choices
    'resources': [1.26, 1.5, 1.7, 1.94],        # gauge bars spent per round (recalibrated 2026-11-18 after counting the spend that triggers burnout)
    'space': [-0.15, -0.05, 0.05, 0.15],
    'airborne': [0.6, 1.0, 1.4, 2.0],           # forward + neutral jumps per round (placeholders until calibrated)
    'throwmix': [0.05, 0.10, 0.15, 0.22],       # throws / hits in pressure and oki
    'parrymix': [0.03, 0.06, 0.10, 0.15],       # parries + Drive Reversals / after-block and wake-up situations
    'busy': [10.0, 11.5, 12.8, 14.5],           # decision presses per round
    'cashin': [0.31, 0.42, 0.52, 0.65],
    'pressvalue': [150, 200, 250, 320],        # damage per decision press (placeholders until calibrated)
    'rhythm': [20, 45, 60, 80],                # direction changes per neutral minute - 2 x % of walking in 30f+ stretches (placeholders)
    'direction': [38, 44, 49, 55],             # forward % of neutral walking + 0.5 x space gained per neutral minute (placeholders)
    'posture': [32, 38, 42, 47],               # % of neutral frames crouching (placeholders)
    'closing': [0.4, 0.6, 0.8, 1.1],           # forward dashes + raw Drive Rushes per round (placeholders)
    'escape': [0.2, 0.35, 0.5, 0.8],           # back dashes per round (placeholders)         # share of Drive + super spent inside combos that landed (2026-11-27)        # share of live time cornering the opponent minus share cornered (corner_time, 2026-11-27)
}
DEFAULT_CUTS = {k: list(v) for k, v in CUTS.items()}
CUTS_META = {'source': 'built-in (2026-11-18, 33 player-sets)'}


CON = None   # sf6.db connection, for corner time (corner_time table); set by load_cuts / the callers


def load_cuts(con):
    """Use the cut points calibrated by spectra_calibrate.py (settings 'spectra_cuts' in sf6.db) when there are any.
    They are the 20/40/60/80th percentiles of every player-set except the configured player's, each other player
    weighted equally (less below 10 games). Falls back to the built-in cut points."""
    global CUTS_META, CON
    CON = con
    try:
        row = con.execute("select value from settings where key='spectra_cuts'").fetchone()
    except Exception:
        row = None
    if not row:
        return CUTS_META
    d = json.loads(row[0])
    for k, v in (d.get('cuts') or {}).items():
        if k in CUTS and len(v) == 4: CUTS[k] = v
    CUTS_META = {k: v for k, v in d.items() if k != 'cuts'}
    try:
        row = con.execute("select value from settings where key='spectra_char_means'").fetchone()
    except Exception:
        row = None
    if row:
        m = json.loads(row[0]); CHAR_MEANS.clear(); POOL_MEANS.clear()
        CHAR_MEANS.update(m.get('chars') or {}); POOL_MEANS.update(m.get('pool') or {})
    return CUTS_META


def char_key(char):
    """One character name for the baseline; a swap set ('Cammy / Mai') has none."""
    c = (char or '').strip()
    return None if not c or '/' in c else c


def adjust(key, v, char=None):
    """(raw value shifted to the character's baseline, the character's mean or None)"""
    if v is None or key not in CHAR_ADJUST: return v, None
    c = char_key(char); cm = (CHAR_MEANS.get(key) or {}).get(c) if c else None
    if cm is None or key not in POOL_MEANS: return v, None
    return v - cm + POOL_MEANS[key], cm


def score(key, v, char=None):
    """1-5 score for a raw value on one axis (None stays None), against the character's baseline when there is one."""
    if v is None: return None
    raw_v = v
    v, cm = adjust(key, v, char)
    b = _bucket(v, CUTS[key])
    # 2026-12-16: the shift to the pool mean sits badly on skewed shares (throwmix: pool mean 0.117 above the 60th
    # percentile cut 0.085), so 0 throws from a low-throw character (Ryu mean 0.02) scored 4 "Leans to throws".
    # None of the share is the left end; at or below the character's own mean is never right of the middle, at or above never left.
    if key in ZERO_FLOOR and raw_v == 0:
        b = 1
    elif cm is not None:
        if raw_v <= cm: b = min(b, 3)
        if raw_v >= cm: b = max(b, 3)
    return 6 - b if key in REVERSED else b


WORDS = {'risk': ['Very low', 'Low', 'Medium', 'High', 'Very high'],
         'throwmix': ['Strikes', 'Leans to strikes', 'Mixed', 'Leans to throws', 'Throws'],
         'parrymix': ['Blocks', 'Leans to blocking', 'Mixed', 'Leans to parrying', 'Parries'],
         'space': ['Gives ground', 'Leans to giving ground', 'Even', 'Leans to taking ground', 'Takes ground'],
         'cashin': ['Speculative', 'Leans speculative', 'Mixed', 'Leans to cashing in', 'Cashes in'],
         'pressvalue': ['Very low', 'Low', 'Medium', 'High', 'Very high'],
         'rhythm': ['Stutter-stepper', 'Leans to stutter-stepping', 'Mixed', 'Leans to gliding', 'Glider'],
         'direction': ['Advancer', 'Leans to advancing', 'Even', 'Leans to retreating', 'Retreater'],
         'posture': ['Crouched', 'Leans crouched', 'Mixed', 'Leans upright', 'Upright'],
         'closing': ['Walks in', 'Leans to walking in', 'Mixed', 'Leans to dashing in', 'Dashes / rushes in'],
         'escape': ['Holds ground', 'Leans to holding ground', 'Mixed', 'Leans to back-dashing', 'Back-dasher']}
for _a in AXES:
    WORDS.setdefault(_a['key'], [f"Very {_a['left'].lower()}", f"Leans {_a['left'].lower()}", 'In between', f"Leans {_a['right'].lower()}", f"Very {_a['right'].lower()}"])
import os as _os
_CACHE = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), 'beh_cache.json')
BEH = json.load(open(_CACHE, encoding='utf-8')) if _os.path.exists(_CACHE) else {}
PRESS = ('atck', 'special', 'super', 'parry', 'jump')
LIGHTS = {'5LP', '2LP', '5LK', '2LK', 'j.LP', 'j.LK'}   # jabs are tools, not commitments to drop
SKIP_MOVES = ('Throw', 'Getting up', 'Walking', 'BAS_', 'DRD', 'GRD', 'NOKI', 'FC_HOLD')


def _core(m):
    return re.sub(r' \((L|M|H|OD)\)$', '', str(m))


def _bucket(v, cuts):
    return 1 + sum(v > c for c in cuts)


def _rounds(games):
    out = {}
    for g in games:
        try: out[g['game_id']] = sum(int(x) for x in str(g['round_score']).split('-'))
        except Exception: out[g['game_id']] = 3
    return out


def _space(player, gids):
    """(share of live time cornering the opponent - share cornered, evidence) from corner_time; None without data."""
    if CON is None or not gids: return None, 'no corner data'
    q = ','.join('?' * len(gids))
    try:
        pids = [r[0] for r in CON.execute('select player_id from players where name=? union select player_id from player_names where name=?', (player, player))]
        if not pids: return None, 'no corner data'
        pq = ','.join('?' * len(pids))
        mine = CON.execute(f'select sum(active_frames), sum(cornered_frames) from corner_time where replay_id in ({q}) and player_id in ({pq})', (*gids, *pids)).fetchone()
        them = CON.execute(f'select sum(cornered_frames) from corner_time where replay_id in ({q}) and player_id not in ({pq})', (*gids, *pids)).fetchone()
    except Exception:
        return None, 'no corner data'
    act, cor, cng = mine[0] or 0, mine[1] or 0, them[0] or 0
    if act < 3600: return None, 'under a minute of live play with corner data'
    return (cng - cor) / act, f"cornered the opponent {cng / act:.0%} of live time and was cornered {cor / act:.0%} ({act / 60:.0f}s of play)"


def raw(player, games, hits, tim, ev, use, beh=None):
    """raw values for one player in one set; use = list (per game, same order) of {player: Counter(move)}"""
    gids = [g['game_id'] for g in games]
    rounds = _rounds(games)
    # temperament
    t = [x for x in tim if x['player'] == player and not str(x['action']).startswith('blocked')]
    imp = [x for x in t if str(x['action']).split(':')[0] in PRESS and x['frames_until'] is not None and x['frames_until'] <= 2]
    temp = (len(imp) / len(t)) if len(t) >= 8 else None
    # elasticity (Adaptability, redefined 2026-11-27): did the opponent's best weapon keep working? The move that did the
    # most damage to this player in the first half of the set's rounds (2,500+), and its damage per round in the second
    # half as a share of the first half. Lower = they adjusted (score reversed). Needs 4+ rounds.
    order = [(g['game_id'], r) for g in games for r in range(1, rounds.get(g['game_id'], 0) + 1)]
    elas = None; elas_ev = 'not enough evidence (under 4 rounds, or no opponent move did 2,500+ in the first half)'
    if len(order) >= 4:
        half = len(order) // 2; first = set(order[:half]); second = set(order[half:])
        d1 = C.Counter(); d2 = C.Counter()
        for h in hits:
            if h['victim'] != player: continue
            k_ = (h['game_id'], h['round'])
            if k_ in first: d1[h['starter']] += h.get('damage') or 0
            elif k_ in second: d2[h['starter']] += h.get('damage') or 0
        if d1:
            top, dmg1 = d1.most_common(1)[0]
            if dmg1 >= 2500:
                r1 = dmg1 / len(first); r2 = d2[top] / len(second)
                elas = min(3.0, r2 / r1)
                elas_ev = (f"the opponent's best weapon in the first {len(first)} rounds was {top} ({dmg1:,} damage, {r1:,.0f} a round); "
                           f"in the last {len(second)} rounds it did {r2:,.0f} a round ({elas:.0%} of before)")
    elas_winning = False
    # risk
    R = sum(rounds.values()) or 1
    U = C.Counter()
    for u in use: U.update(u.get(player, {}))
    wake_rev = sum(1 for x in tim if x['player'] == player and x['event'] == 'wake-up' and str(x['action']).split(':')[0] in ('special', 'super'))
    raw_dr = sum(1 for e in ev if e['player'] == player and e['type'] == 'raw drive rush')
    supers = sum(n for m, n in U.items() if m.startswith(('SA', 'Critical Art', 'CA')))
    jumps = U.get('BAS_JUMP_F_START', 0)
    risky = 2 * wake_rev + 1.5 * U.get('Drive Impact', 0) + 1.5 * U.get('Drive Reversal', 0) + 0.5 * raw_dr + supers + 0.5 * jumps
    risk = risky / R
    # frame-level counts (behavior.py), summed over the set's games
    if beh is None:
        beh = C.Counter()
        for g in gids: beh.update(BEH.get(g, {}).get(player, {}))
    b = beh
    toff = (b['off_imp'] / b['off_n']) if b.get('off_n', 0) >= 8 else None
    ini = (b['starts'] / b['starts_all']) if b.get('starts_all', 0) >= 6 else None   # 2026-12-04: forward movement moved to Direction
    comp = ((b['hot_act'] / b['hot_f']) / (b['calm_act'] / b['calm_f'])) if b.get('hot_f', 0) >= 600 and b.get('calm_act', 0) > 0 else None
    nburn = sum(1 for e in ev if e['player'] == player and e['type'] == 'burnout')   # the analyzer's burnout events
    res = ((b.get('drive_spent', 0) / 60000 + 0.5 * b.get('super_spent', 0) / 10000 + nburn) / R) if b else None
    # variety (2026-12-03): spread within a kind of choice, so it doesn't re-measure risk. After blocking: which button,
    # among the times they attacked. On wake-up: which non-risky option (reversal specials and supers left out).
    import math
    def _wake_kind(a):
        a = str(a); k = a.split(':')[0]
        if a.startswith(('blocked', 'nothing')): return 'hold'
        if k == 'atck': return 'tech' if 'Throw' in a else 'button'
        if k == 'jump': return 'jump B' if 'JUMP_B' in a else 'jump N' if 'JUMP_N' in a else 'jump F'
        if k in ('parry', 'dash'): return k
        return None   # special / super: a risky reversal, not counted here
    var_parts = []
    ab = C.Counter(_core(str(x['action']).split(':', 1)[1].strip()) for x in tim
                   if x['player'] == player and x['event'] == 'after block' and str(x['action']).startswith('atck'))
    wk = C.Counter(k for k in (_wake_kind(x['action']) for x in tim if x['player'] == player and x['event'] == 'wake-up') if k)
    for cs in (ab, wk):
        n = sum(cs.values())
        if n >= 5 and len(cs) > 1:
            H = -sum(v / n * math.log(v / n) for v in cs.values())
            var_parts.append((n, H / math.log(min(n, 8))))
        elif n >= 5: var_parts.append((n, 0.0))
    var = (sum(n * v for n, v in var_parts) / sum(n for n, _ in var_parts)) if var_parts else None
    space, space_ev = _space(player, gids)
    # Neutral (2026-12-03): forward + neutral jumps per round
    nj = U.get('BAS_JUMP_F_START', 0) + U.get('BAS_JUMP_N_START', 0)
    airborne = nj / R
    # Offense mix: throws as a share of the hits that opened the opponent up (pressure, okizeme)
    op = [h for h in hits if h['attacker'] == player and h.get('situation') in ('pressure', 'oki')]
    nthr = sum(1 for h in op if h.get('hit_kind') == 'throw')
    throwmix = nthr / len(op) if len(op) >= 6 else None
    # Defense method: Drive Parry and Drive Reversal as a share of after-block and wake-up situations (holding block included)
    dsit = [x for x in tim if x['player'] == player and x['event'] in ('after block', 'wake-up')]
    npar = sum(1 for x in dsit if str(x['action']).startswith('parry') or 'Drive Reversal' in str(x['action']))
    parrymix = npar / len(dsit) if len(dsit) >= 10 else None
    # Button economy: decision presses per round (set_stats, from the analyzer's presses.json)
    busy = None; busy_ev = 'no decision-press data'
    if CON is not None and gids:
        try:
            sk = CON.execute('select set_key from games where replay_id=?', (gids[0],)).fetchone()
            pids = [r[0] for r in CON.execute('select player_id from players where name=? union select player_id from player_names where name=?', (player, player))]
            if sk and pids:
                pq = ','.join('?' * len(pids))
                m = dict(CON.execute(f"select metric, sum(value) from set_stats where set_key=? and player_id in ({pq}) and metric in ('decision_presses','press_rounds') group by metric", (sk[0], *pids)).fetchall())
                if (m.get('press_rounds') or 0) >= 2:
                    busy = (m.get('decision_presses') or 0) / m['press_rounds']
                    busy_ev = f"{m.get('decision_presses', 0):.0f} decision presses over {m['press_rounds']:.0f} rounds ({busy:.1f} a round)"
        except Exception:
            pass
    # Press value (2026-12-04): damage dealt per decision press
    pressvalue = None; pv_ev = 'no decision-press data'
    if busy is not None:
        try:   # busy was set, so sk, pids and pq from the Button economy block are in place
            m_ = dict(CON.execute(f"select metric, sum(value) from set_stats where set_key=? and player_id in ({pq}) and metric='decision_presses' group by metric", (sk[0], *pids)).fetchall())
            npress = m_.get('decision_presses') or 0
        except Exception:
            npress = None
        if npress and npress >= 20:
            dealt = sum(h.get('damage') or 0 for h in hits if h['attacker'] == player)
            pressvalue = dealt / npress
            pv_ev = f"{dealt:,} damage dealt over {npress:.0f} decision presses ({pressvalue:.0f} a press)"
        elif npress is not None:
            pv_ev = 'under 20 decision presses'
    # Movement (2026-12-04): neutral movement counts from shared_core_movement.py
    mvn = b.get('mv_neutral', 0) if b else 0
    rhythm = direction = posture = closing = escape = None
    mv_ev = 'under 15 s of neutral movement data'
    if mvn >= 900:
        mins = mvn / 3600; walk = b.get('mv_walk_frames', 0)
        long_pct = 100 * b.get('mv_long_frames', 0) / walk if walk else 0
        rhythm = b.get('mv_turns', 0) / mins - 2 * long_pct
        fw, bk = b.get('mv_fwd', 0), b.get('mv_back', 0)
        direction = (100 * fw / (fw + bk) if fw + bk else 50) + 0.5 * b.get('mv_gain', 0) / mins
        posture = 100 * b.get('mv_crouch', 0) / mvn
        closing = (b.get('mv_dash_f', 0) + b.get('mv_raw_dr', 0)) / R
        escape = b.get('mv_dash_b', 0) / R
    def _mv(t): return t if mvn >= 900 else mv_ev
    # cash-in: share of the Drive and super they spent that went into combos that landed (hits rows: spend inside each combo)
    tot_spent = ((b.get('drive_spent', 0) + b.get('super_spent', 0)) / 10000) if b else 0
    on_hits = sum((h.get('drive_spent') or 0) + (h.get('super_spent') or 0) for h in hits if h['attacker'] == player)
    cashin = min(1.0, on_hits / tot_spent) if tot_spent >= 3 else None
    cash_ev = (f"{on_hits:.1f} of {tot_spent:.1f} Drive and super bars spent went into combos that landed ({cashin:.0%}); the rest went on rushes, parries, OD moves and cancels that didn't connect"
               if cashin is not None else 'under 3 bars spent')
    ev_ = dict(temperament=(f"{len(imp)} of {len(t)} after-block / wake-up choices were a button, special, jump or parry on reversal timing (0-2 frames)" if temp is not None else 'too few after-block / wake-up situations'),
               elasticity=elas_ev,
               temperament_off=(f"once free after their attack was blocked, pressed again within 3 frames {b['off_imp']} of {b['off_n']} times" if toff is not None else 'too few blocked attacks'),
               initiative=(f"started {b['starts']} of {b['starts_all']} neutral exchanges ({ini:.0%})" if ini is not None else 'too few neutral exchanges'),
               composure=(f"pressed {comp:.0%} as often after taking a 2,000+ combo or losing a round as otherwise" if comp is not None else 'not enough time after big damage or a lost round'),
               variety=(f"spread within a kind of choice: {len(ab)} different buttons over {sum(ab.values())} attacks after blocking, {len(wk)} non-risky wake-up options over {sum(wk.values())} wake-ups ({var:.0%} of the maximum)" if var is not None else 'too few attacks after blocking / non-risky wake-ups'),
               resources=(f"{res:.1f} gauge bars spent per round ({b.get('drive_spent', 0) / 10000:.0f} Drive bars, {b.get('super_spent', 0) / 10000:.0f} super bars, {nburn} burnouts over {R} rounds)" if res is not None else 'no frame data'),
               space=space_ev, cashin=cash_ev,
               airborne=f"{nj} forward and neutral jumps over {R} rounds ({airborne:.1f} a round)",
               throwmix=(f"{nthr} of the {len(op)} hits that opened the opponent up in pressure and okizeme were throws ({throwmix:.0%})" if throwmix is not None else 'under 6 hits in pressure and okizeme'),
               parrymix=(f"parried or Drive Reversed in {npar} of {len(dsit)} after-block and wake-up situations ({parrymix:.0%})" if parrymix is not None else 'under 10 after-block / wake-up situations'),
               busy=busy_ev, pressvalue=pv_ev,
               rhythm=_mv(f"{b.get('mv_turns', 0) / max(1, mvn) * 3600:.0f} direction changes per neutral minute; {100 * b.get('mv_long_frames', 0) / max(1, b.get('mv_walk_frames', 0)):.0f}% of walking in 30+ frame stretches ({mvn / 60:.0f}s of neutral)"),
               direction=_mv(f"{100 * b.get('mv_fwd', 0) / max(1, b.get('mv_fwd', 0) + b.get('mv_back', 0)):.0f}% of neutral walking went forward; gained {b.get('mv_gain', 0) / max(1, mvn) * 3600:+.1f} of space per neutral minute"),
               posture=_mv(f"crouching in {100 * b.get('mv_crouch', 0) / max(1, mvn):.0f}% of neutral frames"),
               closing=_mv(f"{b.get('mv_dash_f', 0)} forward dashes and {b.get('mv_raw_dr', 0)} raw Drive Rushes over {R} rounds"),
               escape=_mv(f"{b.get('mv_dash_b', 0)} back dashes over {R} rounds"),
               risk=f"{risk:.1f} risky options per round: {wake_rev} wake-up reversals, {U.get('Drive Impact', 0)} Drive Impacts, {U.get('Drive Reversal', 0)} Drive Reversals, {raw_dr} raw Drive Rushes (half weight), {supers} supers, {jumps} forward jumps over {R} rounds")
    return dict(temperament=temp, temperament_off=toff, elasticity=elas, elasticity_winning=elas_winning, risk=risk, initiative=ini, composure=comp, variety=var, resources=res, space=space, cashin=cashin, airborne=airborne, throwmix=throwmix, parrymix=parrymix, busy=busy,
                pressvalue=pressvalue, rhythm=rhythm, direction=direction, posture=posture, closing=closing, escape=escape), ev_


def spectra(player, games, hits, tim, ev, use, char=None):
    vals, evs = raw(player, games, hits, tim, ev, use)
    out = []
    for a in AXES:
        v = vals[a['key']]
        if v is None and a['key'] == 'elasticity' and vals.get('elasticity_winning'):
            out.append(dict(a, score=3, label='Kept a winning plan', evidence=evs[a['key']])); continue
        if v is None:
            out.append(dict(a, score=None, label='Not enough evidence', evidence=evs[a['key']])); continue
        sc = score(a['key'], v, char)
        _, cm = adjust(a['key'], v, char)
        evd = evs[a['key']] + (f" (scored against the {char_key(char)} average, {cm:.2f}, not the all-character {POOL_MEANS[a['key']]:.2f})" if cm is not None else '')
        out.append(dict(a, score=sc, label=WORDS[a['key']][sc - 1], evidence=evd, raw=round(v, 4), set_only=a['key'] in SET_ONLY))
    return out


# Combination labels (shog, 2026-12-04): (axis A, axis B, {(end of A, end of B): label}). An end counts at 1-2 (left) or
# 4-5 (right); a 3 on either axis gives no label. Keep web/src/lib/styleLabels.ts in step.
PAIRS = [
    ('resources', 'cashin', {('Spendthrift', 'Cashes in'): 'Converter', ('Spendthrift', 'Speculative'): 'Loose spender',
                             ('Conservative', 'Cashes in'): 'Banker', ('Conservative', 'Speculative'): 'Hoarder'}),
    ('busy', 'pressvalue', {('Busy', 'High'): 'Bully', ('Busy', 'Low'): 'Volume presser', ('Patient', 'High'): 'Observer-sniper', ('Patient', 'Low'): 'Quiet'}),
    ('initiative', 'risk', {('Proactive', 'High'): 'Gambler', ('Proactive', 'Low'): 'Grinder', ('Reactive', 'High'): 'Reversal gambler', ('Reactive', 'Low'): 'Cautious'}),
    ('temperament', 'parrymix', {('Impulsive', 'Parries'): 'Early parrier', ('Impulsive', 'Blocks'): 'Early presser', ('Mindful', 'Parries'): 'Reader', ('Mindful', 'Blocks'): 'Holder'}),
    ('throwmix', 'temperament_off', {('Throws', 'Impulsive'): 'Throw-looper', ('Throws', 'Mindful'): 'Shimmy player',
                                     ('Strikes', 'Impulsive'): 'Plus-frame presser', ('Strikes', 'Mindful'): 'Stagger player'}),
    ('direction', 'space', {('Advancer', 'Takes ground'): 'Herder', ('Advancer', 'Gives ground'): 'Cornered advancer',
                            ('Retreater', 'Takes ground'): 'Controller', ('Retreater', 'Gives ground'): 'Pushed back'}),
    ('airborne', 'closing', {('Airborne', 'Dashes / rushes in'): 'Neutral skipper', ('Airborne', 'Walks in'): 'Air-skipper',
                             ('Grounded', 'Dashes / rushes in'): 'Rusher', ('Grounded', 'Walks in'): 'Footsie player'}),
    ('rhythm', 'escape', {('Stutter-stepper', 'Back-dasher'): 'Slippery', ('Stutter-stepper', 'Holds ground'): 'Fencer',
                          ('Glider', 'Back-dasher'): 'Bailer', ('Glider', 'Holds ground'): 'Planted'}),
]
LABEL_ONLY = {'pressvalue'}   # left out of the Balanced lean (it's a value, not a style)
_BYKEY = {a['key']: a for a in AXES}


def _end(key, sc):
    if sc is None: return None
    if sc <= 2: return _BYKEY[key]['left']
    if sc >= 4: return _BYKEY[key]['right']
    return None


def style_labels(scores):
    """Combination labels for one player from {axis_key: 1-5 score} (a set's scores, or a profile's averaged ones).
    Returns [{label, pair, ends, strength}] strongest first, plus 'Rarely crouches' when Neutral posture is 5; with no
    pair label, 'Balanced, <end> lean' from the most extreme spectrum (set-only and label-only ones left out)."""
    out = []
    for a, b, names in PAIRS:
        ea, eb = _end(a, scores.get(a)), _end(b, scores.get(b))
        if ea and eb:
            out.append(dict(label=names[(ea, eb)], pair=f"{_BYKEY[a]['axis']} x {_BYKEY[b]['axis']}", ends=[ea, eb],
                            strength=abs(scores[a] - 3) + abs(scores[b] - 3)))
    out.sort(key=lambda x: -x['strength'])
    if not out:
        cand = [(abs(v - 3), k, v) for k, v in scores.items() if v is not None and k in _BYKEY and k not in SET_ONLY | LABEL_ONLY | {'posture'} and abs(v - 3) >= 1]
        if cand:
            _, k, v = max(cand)
            out.append(dict(label=f"Balanced, {_end(k, v).lower()} lean", pair=_BYKEY[k]['axis'], ends=[_end(k, v)], strength=abs(v - 3)))
        else:
            out.append(dict(label='Balanced', pair=None, ends=[], strength=0))
    if (scores.get('posture') or 0) >= 5:
        out.append(dict(label='Rarely crouches', pair='Neutral posture', ends=['Upright'], strength=0, tell=True))
    return out


def attach(archetypes, sid, games, hits, tim, ev, use):
    """add spectra to the archetype rows of one set (in place); keep any hand-written temperament note as 'adaptation'"""
    for r in archetypes:
        if r.get('set_id') != sid: continue
        sp = spectra(r['player'], games, hits, tim, ev, use, r.get('character'))
        for s_ in sp:   # Full reviews: the reviewer's call wins when it conflicts with the computed score
            ov = (r.get('spectra_override') or {}).get(s_['key'])
            if ov:
                comp = f"computed {s_['score']}/5" if s_['score'] else 'not computed'
                s_['computed_score'] = s_['score']; s_['score'] = ov[0]; s_['label'] = WORDS[s_['key']][ov[0] - 1]
                s_['evidence'] = f"Reviewer's call ({comp}): {ov[1]} Data: {s_['evidence']}"; s_['override'] = True
        old = r.get('doc_temperament')
        if old and old != '—' and not r.get('spectra'): r['adaptation'] = old
        r['spectra'] = sp
        d = {s['key']: s for s in sp}
        r['style_labels'] = style_labels({k: v['score'] for k, v in d.items() if k not in SET_ONLY})
        r['doc_temperament'] = d['temperament']['label'] + (f" ({d['temperament']['score']}/5 toward mindful)" if d['temperament']['score'] else '')
        r['doc_risk_tolerance'] = d['risk']['label'] + (f" ({d['risk']['score']}/5)" if d['risk']['score'] else '')
        r['elasticity'] = d['elasticity']['label'] + (f" ({d['elasticity']['score']}/5 toward elastic)" if d['elasticity']['score'] else '')
    return archetypes
