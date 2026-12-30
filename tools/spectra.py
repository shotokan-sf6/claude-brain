"""Behaviour spectra for player reads.

Each axis is a 1-5 scale between two opposite ends (3 = in between). Scores are computed from the
capture data of one set, for one player, and compared with every player-set reviewed so far
(the built-in cut points below are the 20/40/60/80th percentiles of the 33 player-sets in sf6.db on 2026-11-18;
spectra_calibrate.py recalibrates them from every player-set except the configured player's, stored in sf6.db and
loaded with load_cuts()).

Axes (2026-12-17, T-71 audit, shog approved T-73 / T-74 / T-76 / T-77)
- Temperament (defense): Reversal timing (1) <-> Delay timing (5). Share of after-block / wake-up situations where
  the player's first action was an attack, special, super, throw, jump or Drive Parry within 2 frames
  (reversal timing). Blocked-again situations (no choice made) are left out. Offense isn't measured here.
  (Ends were Impulsive / Mindful, shared with the offense axis, until 2026-12-17.)
- Temperament (offense): Presses when minus (1) <-> Respects minus (5). After the opponent blocks one of their attacks and
  the player is minus (measured from the capture: the opponent left blockstun 1+ frames before the player left their own
  recovery; behavior.py offm_*), how often the player presses (attack, special, super, throw) within 0-5 frames of being
  free. 2026-12-17 (T-77): until then every blocked attack counted, plus or minus (Keeps pressing <-> Pauses).
- Risk tolerance: Low (1) <-> High (5). Risky options per round: wake-up reversals (special / super on
  wake-up), Drive Impacts, Drive Reversals, raw Drive Rushes (half weight: 1 bar and a clean or counter hit if
  checked, a generally safe way to start pressure) and supers. Forward jumps left out 2026-12-17 (T-77: Jumping counts them).
- Initiative: Reactive (1) <-> Proactive (5). Share of neutral exchanges (after 20+ quiet frames) the player starts.
  (Until 2026-12-04 it was averaged with the forward share of neutral movement; that is the Direction spectrum now.)
- Jumping: Grounded (1) <-> Airborne (5). Forward and neutral jumps per round (2026-12-03; the axis was called Neutral until 2026-12-17).
- Offense mix: Strikes (1) <-> Throws (5). Throws as a share of the hits that opened the opponent up in pressure and
  okizeme (2026-12-03).
- Defense method: Blocks (1) <-> Parries (5). Drive Parry and Drive Reversal as a share of after-block and wake-up
  situations, holding block included (2026-12-03).
- Button economy: Patient (1) <-> Busy (5). Decision presses per round (Theory #4, 2026-12-03). Its qualifier is Press
  value, damage dealt per decision press (2026-12-04; its own spectrum until 2026-12-17, T-74), in Theory #4's words:
  observant (high damage per press) or passive (low). The qualifier is scored like an axis but stored only in spectra_raw, the label
  ("Leans patient, high damage per press") and the style label.
- Poke volume: Few pokes (1) <-> Poke-heavy (5). Neutral pokes per round: medium and heavy normals that can't be
  cancelled, pressed in neutral outside an oki or pressure string (set_stats pokes / rounds; 2026-12-17, T-76).
Internal axes (computed every set, shown on set pages, left out of profiles, player comparisons and the profile line):
- Space: Gives ground (1) <-> Takes ground (5). Share of live time cornering the opponent minus share cornered.
- Drive spending: Saves (1) <-> Spends (5). Drive bars + half a point per super bar + 1 per burnout, per round (was
  Resource use, Conservative <-> Spendthrift). Its qualifier is Cash-in (was its own spectrum until 2026-12-17, T-74): the
  share of the Drive and super spent that went into combos that landed.
Dropped 2026-12-17 (T-73): Composure (Steady <-> Tilts) and Adaptability (Inelastic <-> Elastic): noise as player traits
(ICC 0.01 / 0.03); Variety (Scripted <-> Mixed; shog, 2026-12-17). Press value and Cash-in became qualifiers (above).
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
when either is 3). See PAIRS and work/proposals/movement-and-combination-labels.md. Since 2026-12-17 the spectra step
stores each set's labels in the table style_labels, which the site reads (web/src/lib/styleLabels.ts keeps only notes).

Profile line (2026-12-17, T-75): profile_line() gives a player's 2-3 kept-visible spectra furthest from 3 (0.75+ away,
10+ sets on the character), the "Rarely crouches" tell, and the style labels that hold in most of their sets (internal
spectra may feed a profile label, e.g. Herder uses Space; Drive spending's labels stay on set pages).

Character baselines (2026-12-03): every axis and qualifier is scored against the player's character. spectra_calibrate.py stores each character's mean raw value per axis (pool without the configured player,
shrunk toward the pool mean with SHRINK player-sets of weight), and score() shifts a raw value by (pool mean - character
mean) before the cut points.
"""
import collections as C, json, re, sqlite3, sys

AXES = [
    dict(key='temperament', axis='Temperament (defense)', left='Reversal timing', right='Delay timing'),
    dict(key='temperament_off', axis='Temperament (offense)', left='Presses when minus', right='Respects minus'),
    dict(key='risk', axis='Risk tolerance', left='Low', right='High'),
    dict(key='initiative', axis='Initiative', left='Reactive', right='Proactive'),
    dict(key='airborne', axis='Jumping', left='Grounded', right='Airborne'),
    dict(key='throwmix', axis='Offense mix', left='Strikes', right='Throws'),
    dict(key='parrymix', axis='Defense method', left='Blocks', right='Parries'),
    dict(key='busy', axis='Button economy', left='Patient', right='Busy'),
    dict(key='pokes', axis='Poke volume', left='Few pokes', right='Poke-heavy'),
    dict(key='rhythm', axis='Footwork rhythm', left='Stutter-stepper', right='Glider'),
    dict(key='direction', axis='Direction', left='Advancer', right='Retreater'),
    dict(key='posture', axis='Neutral posture', left='Crouched', right='Upright'),
    dict(key='closing', axis='Gap-closing', left='Walks in', right='Dashes / rushes in'),
    dict(key='escape', axis='Escape', left='Holds ground', right='Back-dasher'),
    # internal (INTERNAL): set pages only
    dict(key='space', axis='Space', left='Gives ground', right='Takes ground'),
    dict(key='resources', axis='Drive spending', left='Saves', right='Spends'),
]
# Qualifiers (2026-12-17, T-74): scored like an axis (cut points, character means) and stored in spectra_raw, but no spectra
# row of their own: they qualify their axis's label and feed its style label. {axis key: qualifier}
QUALIFIERS = {
    'busy': dict(key='pressvalue', axis='Press value', left='Low', right='High', words=('passive', 'observant')),
    'resources': dict(key='cashin', axis='Cash-in', left='Speculative', right='Cashes in', words=('mostly outside combos', 'mostly into combos that land')),
}
QUAL_AXES = list(QUALIFIERS.values())
CALIBRATED = AXES + QUAL_AXES   # everything spectra_calibrate.py sets cut points and character means for
INTERNAL = {'space', 'resources'}   # 2026-12-17 (T-71): shown on set pages, left out of profiles, comparisons and the profile line
VISIBLE = [a['key'] for a in AXES if a['key'] not in INTERNAL]
SET_ONLY = INTERNAL   # old name (2026-12-03: Composure, Adaptability, Variety); kept for callers
DROPPED = {'Composure': 'composure', 'Adaptability': 'elasticity', 'Variety': 'variety', 'Press value': 'pressvalue', 'Cash-in': 'cashin', 'Resource use': 'resources'}   # 2026-12-17: axis names with no spectra rows any more
RENAMED = {'Neutral': 'Jumping', 'Resource use': 'Drive spending'}
CHAR_ADJUST = {a['key'] for a in CALIBRATED}   # scored against the character's baseline
SHRINK = 20   # player-sets of weight pulling a character's mean toward the pool mean (small samples stay near the pool)
CHAR_MEANS = {}   # {axis_key: {character: mean raw}} from settings 'spectra_char_means' (spectra_calibrate.py)
POOL_MEANS = {}   # {axis_key: pool mean raw}
REVERSED = {'temperament', 'temperament_off', 'rhythm', 'direction', 'posture'}   # a higher raw value points to the left end
ZERO_FLOOR = {'throwmix', 'parrymix'}   # shares where a raw 0 is the left end whatever the character (none of the openers were throws)
# cut points (20/40/60/80th percentiles of the pool, 2026-11-18); a raw value below cut[0] scores 1, above cut[3] scores 5
CUTS = {
    'temperament': [0.30, 0.38, 0.43, 0.51],   # reversal-timing share: higher = reversal timing (score reversed)
    'risk': [1.5, 2.0, 3.0, 3.5],              # risky options per round: higher = more risk (placeholders after forward jumps left, 2026-12-17)
    'temperament_off': [0.0, 0.05, 0.12, 0.22],   # share of presses within 0-5 frames while minus after a blocked attack (score reversed; placeholders 2026-12-17)
    'initiative': [0.37, 0.42, 0.47, 0.56],     # exchanges started
    'resources': [1.26, 1.5, 1.7, 1.94],        # gauge bars spent per round (recalibrated 2026-11-18 after counting the spend that triggers burnout)
    'space': [-0.15, -0.05, 0.05, 0.15],        # share of live time cornering the opponent minus share cornered (corner_time, 2026-11-27)
    'airborne': [0.6, 1.0, 1.4, 2.0],           # forward + neutral jumps per round
    'throwmix': [0.05, 0.10, 0.15, 0.22],       # throws / hits in pressure and oki
    'parrymix': [0.03, 0.06, 0.10, 0.15],       # parries + Drive Reversals / after-block and wake-up situations
    'busy': [10.0, 11.5, 12.8, 14.5],           # decision presses per round
    'pokes': [0.15, 0.5, 1.0, 2.0],             # neutral pokes per round (pool percentiles 2026-12-17, before calibration)
    'cashin': [0.31, 0.42, 0.52, 0.65],         # share of Drive + super spent inside combos that landed (qualifier of Drive spending)
    'pressvalue': [150, 200, 250, 320],         # damage per decision press (qualifier of Button economy)
    'rhythm': [20, 45, 60, 80],                # direction changes per neutral minute - 2 x % of walking in 30f+ stretches
    'direction': [38, 44, 49, 55],             # forward % of neutral walking + 0.5 x space gained per neutral minute
    'posture': [32, 38, 42, 47],               # % of neutral frames crouching
    'closing': [0.4, 0.6, 0.8, 1.1],           # forward dashes + raw Drive Rushes per round
    'escape': [0.2, 0.35, 0.5, 0.8],           # back dashes per round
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
         'temperament': ['Reversal timing', 'Leans to reversal timing', 'Mixed', 'Leans to delay timing', 'Delay timing'],
         'temperament_off': ['Presses when minus', 'Leans to pressing when minus', 'Mixed', 'Leans to respecting minus', 'Respects minus'],
         'throwmix': ['Strikes', 'Leans to strikes', 'Mixed', 'Leans to throws', 'Throws'],
         'parrymix': ['Blocks', 'Leans to blocking', 'Mixed', 'Leans to parrying', 'Parries'],
         'pokes': ['Few pokes', 'Leans to few pokes', 'Mixed', 'Leans poke-heavy', 'Poke-heavy'],
         'space': ['Gives ground', 'Leans to giving ground', 'Even', 'Leans to taking ground', 'Takes ground'],
         'resources': ['Saves', 'Leans to saving', 'Mixed', 'Leans to spending', 'Spends'],
         'cashin': ['Speculative', 'Leans speculative', 'Mixed', 'Leans to cashing in', 'Cashes in'],
         'pressvalue': ['Very low', 'Low', 'Medium', 'High', 'Very high'],
         'rhythm': ['Stutter-stepper', 'Leans to stutter-stepping', 'Mixed', 'Leans to gliding', 'Glider'],
         'direction': ['Advancer', 'Leans to advancing', 'Even', 'Leans to retreating', 'Retreater'],
         'posture': ['Crouched', 'Leans crouched', 'Mixed', 'Leans upright', 'Upright'],
         'closing': ['Walks in', 'Leans to walking in', 'Mixed', 'Leans to dashing in', 'Dashes / rushes in'],
         'escape': ['Holds ground', 'Leans to holding ground', 'Mixed', 'Leans to back-dashing', 'Back-dasher']}
for _a in AXES:
    WORDS.setdefault(_a['key'], [f"Very {_a['left'].lower()}", f"Leans {_a['left'].lower()}", 'In between', f"Leans {_a['right'].lower()}", f"Very {_a['right'].lower()}"])
from shotokan import behcache as _behcache
# behaviour counts per replay: history\beh_cache.json (paths.BEH_CACHE; T-86, was tools\beh_cache.json, moved there once by
# behcache.migrate). Written only through behcache.update (atomic, under the cache's file lock), so this import-time read
# never sees a half-written file, and an unreadable one reads as empty instead of failing the import.
_CACHE = _behcache.path()
BEH = _behcache.load()
PRESS = ('atck', 'special', 'super', 'parry', 'jump')
LIGHTS = {'5LP', '5LP (1+ drink)', '2LP', '5LK', '2LK', 'j.LP', 'j.LK'}   # jabs are tools, not commitments to drop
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


def sides(gids):
    """{replay_id: (p1's, p2's player_id)} of these games and {player_id: (current name, every known name)} of who played
    them; ({}, {}) without a database."""
    if CON is None or not gids: return {}, {}
    try:
        q = ','.join('?' * len(gids))
        games = {r[0]: (r[1], r[2]) for r in CON.execute(f'select replay_id, p1_player_id, p2_player_id from games where replay_id in ({q})', tuple(gids))}
        ids = sorted({p for g in games.values() for p in g if p is not None}); q = ','.join('?' * len(ids))
        now = {r[0]: r[1] for r in CON.execute(f'select player_id, name from players where player_id in ({q})', ids)}
        known = {p: {n} for p, n in now.items()}
        for p, n in CON.execute(f'select player_id, name from player_names where player_id in ({q})', ids): known.setdefault(p, set()).add(n)
    except sqlite3.Error:
        return {}, {}
    return games, {p: (now.get(p), known[p]) for p in known}


def who(player, people):
    """player_id behind a name in one set (`people` from sides()): the one who has it now, else the one who had it. A name
    says nothing outside the set, other players can have it too. None when nobody, or both players, fit (T-308)."""
    for fits in ([p for p, (n, _) in people.items() if n == player], [p for p, (_, k) in people.items() if player in k]):
        if fits: return fits[0] if len(fits) == 1 else None
    return None


def behaviour(gid, pid, games, people):
    """One player's behaviour counts of one game. The cache holds them under the names of the capture, p1 first, and players
    rename (T-308): the entry under a name only this player is known by, else the one on this player's side."""
    e = BEH.get(gid) or {}
    ks = [k for k in e if k != '_v']
    if len(ks) != 2 or pid not in games.get(gid, ()): return {}   # one entry: both had the same name, their counts are mixed
    others = set().union(*(k for p, (_, k) in people.items() if p in games[gid] and p != pid))
    own = [k for k in ks if k in people[pid][1] and k not in others]
    return e[own[0] if len(own) == 1 else ks[games[gid].index(pid)]]


def _space(pid, gids):
    """(share of live time cornering the opponent - share cornered, evidence) from corner_time; None without data."""
    if CON is None or not gids or pid is None: return None, 'no corner data'
    q = ','.join('?' * len(gids))
    try:
        mine = CON.execute(f'select sum(active_frames), sum(cornered_frames) from corner_time where replay_id in ({q}) and player_id = ?', (*gids, pid)).fetchone()
        them = CON.execute(f'select sum(cornered_frames) from corner_time where replay_id in ({q}) and player_id <> ?', (*gids, pid)).fetchone()
    except Exception:
        return None, 'no corner data'
    act, cor, cng = mine[0] or 0, mine[1] or 0, them[0] or 0
    if act < 3600: return None, 'under a minute of live play with corner data'
    return (cng - cor) / act, f"cornered the opponent {cng / act:.0%} of live time and was cornered {cor / act:.0%} ({act / 60:.0f}s of play)"


def raw(player, games, hits, tim, ev, use, beh=None):
    """raw values for one player in one set; use = list (per game, same order) of {player: Counter(move)}. `player` can be an
    older name of theirs: the rows carry the current names, the stored counts the player_id (T-308)"""
    gids = [g['game_id'] for g in games]
    played, people = sides(gids)
    pid = who(player, people)
    if pid is not None: player = people[pid][0] or player
    rounds = _rounds(games)
    # temperament
    t = [x for x in tim if x['player'] == player and not str(x['action']).startswith('blocked')]
    imp = [x for x in t if str(x['action']).split(':')[0] in PRESS and x['frames_until'] is not None and x['frames_until'] <= 2]
    temp = (len(imp) / len(t)) if len(t) >= 8 else None
    # risk
    R = sum(rounds.values()) or 1
    U = C.Counter()
    for u in use: U.update(u.get(player, {}))
    wake_rev = sum(1 for x in tim if x['player'] == player and x['event'] == 'wake-up' and str(x['action']).split(':')[0] in ('special', 'super'))
    raw_dr = sum(1 for e in ev if e['player'] == player and e['type'] == 'raw drive rush')
    supers = sum(n for m, n in U.items() if m.startswith(('SA', 'Critical Art', 'CA')))
    # 2026-12-17 (T-77): forward jumps left out; the Jumping spectrum counts them (they were in both, rho +0.45)
    risky = 2 * wake_rev + 1.5 * U.get('Drive Impact', 0) + 1.5 * U.get('Drive Reversal', 0) + 0.5 * raw_dr + supers
    risk = risky / R
    # frame-level counts (behavior.py), summed over the set's games
    if beh is None:
        beh = C.Counter()
        for g in gids: beh.update(behaviour(g, pid, played, people) if people else (BEH.get(g) or {}).get(player, {}))
    b = beh
    toff = (b.get('offm_imp', 0) / b['offm_n']) if b.get('offm_n', 0) >= 6 else None   # 2026-12-17: minus exits only (behavior.py offm_*), 6+ (76% of player-sets; 8+ left 65%)
    ini = (b['starts'] / b['starts_all']) if b.get('starts_all', 0) >= 6 else None   # 2026-12-04: forward movement moved to Direction
    nburn = sum(1 for e in ev if e['player'] == player and e['type'] == 'burnout')   # the analyzer's burnout events
    res = ((b.get('drive_spent', 0) / 60000 + 0.5 * b.get('super_spent', 0) / 10000 + nburn) / R) if b else None
    space, space_ev = _space(pid, gids)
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
            if sk and pid is not None:
                m = dict(CON.execute("select metric, sum(value) from set_stats where set_key=? and player_id=? and metric in ('decision_presses','press_rounds') group by metric", (sk[0], pid)).fetchall())
                if (m.get('press_rounds') or 0) >= 2:
                    busy = (m.get('decision_presses') or 0) / m['press_rounds']
                    busy_ev = f"{m.get('decision_presses', 0):.0f} decision presses over {m['press_rounds']:.0f} rounds ({busy:.1f} a round)"
        except Exception:
            pass
    # Poke volume (2026-12-17, T-76): neutral pokes per round (set_stats pokes / rounds, the registry metric neutral_pokes)
    pokes = None; pk_ev = 'no poke data'
    if CON is not None and gids:
        try:
            sk_ = CON.execute('select set_key from games where replay_id=?', (gids[0],)).fetchone()
            if sk_ and pid is not None:
                m = dict(CON.execute("select metric, sum(value) from set_stats where set_key=? and player_id=? and metric in ('pokes','rounds') group by metric", (sk_[0], pid)).fetchall())
                if (m.get('rounds') or 0) >= 2 and m.get('pokes') is not None:
                    pokes = m['pokes'] / m['rounds']
                    pk_ev = f"{m['pokes']:.0f} neutral pokes (medium and heavy normals that don't cancel) over {m['rounds']:.0f} rounds ({pokes:.1f} a round)"
        except Exception:
            pass
    # Press value (2026-12-04): damage dealt per decision press (Button economy's qualifier since 2026-12-17)
    pressvalue = None; pv_ev = 'no decision-press data'
    if busy is not None:
        try:   # busy was set, so sk from the Button economy block is in place
            m_ = dict(CON.execute("select metric, sum(value) from set_stats where set_key=? and player_id=? and metric='decision_presses' group by metric", (sk[0], pid)).fetchall())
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
               temperament_off=(f"minus after their attack was blocked, pressed within 5 frames of being free {b.get('offm_imp', 0)} of {b['offm_n']} times" if toff is not None else 'too few blocked attacks that left them minus'),
               initiative=(f"started {b['starts']} of {b['starts_all']} neutral exchanges ({ini:.0%})" if ini is not None else 'too few neutral exchanges'),
               resources=(f"{res:.1f} gauge bars spent per round ({b.get('drive_spent', 0) / 10000:.0f} Drive bars, {b.get('super_spent', 0) / 10000:.0f} super bars, {nburn} burnouts over {R} rounds)" if res is not None else 'no frame data'),
               space=space_ev, cashin=cash_ev,
               airborne=f"{nj} forward and neutral jumps over {R} rounds ({airborne:.1f} a round)",
               throwmix=(f"{nthr} of the {len(op)} hits that opened the opponent up in pressure and okizeme were throws ({throwmix:.0%})" if throwmix is not None else 'under 6 hits in pressure and okizeme'),
               parrymix=(f"parried or Drive Reversed in {npar} of {len(dsit)} after-block and wake-up situations ({parrymix:.0%})" if parrymix is not None else 'under 10 after-block / wake-up situations'),
               busy=busy_ev, pressvalue=pv_ev, pokes=pk_ev,
               rhythm=_mv(f"{b.get('mv_turns', 0) / max(1, mvn) * 3600:.0f} direction changes per neutral minute; {100 * b.get('mv_long_frames', 0) / max(1, b.get('mv_walk_frames', 0)):.0f}% of walking in 30+ frame stretches ({mvn / 60:.0f}s of neutral)"),
               direction=_mv(f"{100 * b.get('mv_fwd', 0) / max(1, b.get('mv_fwd', 0) + b.get('mv_back', 0)):.0f}% of neutral walking went forward; gained {b.get('mv_gain', 0) / max(1, mvn) * 3600:+.1f} of space per neutral minute"),
               posture=_mv(f"crouching in {100 * b.get('mv_crouch', 0) / max(1, mvn):.0f}% of neutral frames"),
               closing=_mv(f"{b.get('mv_dash_f', 0)} forward dashes and {b.get('mv_raw_dr', 0)} raw Drive Rushes over {R} rounds"),
               escape=_mv(f"{b.get('mv_dash_b', 0)} back dashes over {R} rounds"),
               risk=f"{risk:.1f} risky options per round: {wake_rev} wake-up reversals, {U.get('Drive Impact', 0)} Drive Impacts, {U.get('Drive Reversal', 0)} Drive Reversals, {raw_dr} raw Drive Rushes (half weight) and {supers} supers over {R} rounds")
    return dict(temperament=temp, temperament_off=toff, risk=risk, initiative=ini, resources=res, space=space, cashin=cashin, airborne=airborne, throwmix=throwmix, parrymix=parrymix, busy=busy,
                pokes=pokes, pressvalue=pressvalue, rhythm=rhythm, direction=direction, posture=posture, closing=closing, escape=escape), ev_


def _qual_word(key, qs):
    """The qualifier's phrase for its axis label: (left words, right words) at 1-2 / 4-5, none at 3."""
    q = QUALIFIERS[key]
    return q['words'][0] if qs is not None and qs <= 2 else q['words'][1] if qs is not None and qs >= 4 else None


def spectra(player, games, hits, tim, ev, use, char=None):
    vals, evs = raw(player, games, hits, tim, ev, use)
    out = []
    for a in AXES:
        v = vals[a['key']]
        q = QUALIFIERS.get(a['key'])
        qd = None
        if q:   # the qualifier (2026-12-17): its own score, raw and evidence, folded into this axis's row
            qv = vals.get(q['key'])
            qs = score(q['key'], qv, char) if qv is not None else None
            qd = dict(key=q['key'], axis=q['axis'], score=qs, raw=None if qv is None else round(qv, 4), word=_qual_word(a['key'], qs), evidence=evs[q['key']])
        if v is None:
            out.append(dict(a, score=None, label='Not enough evidence', evidence=evs[a['key']], qualifier=qd, internal=a['key'] in INTERNAL)); continue
        sc = score(a['key'], v, char)
        _, cm = adjust(a['key'], v, char)
        evd = evs[a['key']] + (f" (scored against the {char_key(char)} average, {cm:.2f}, not the all-character {POOL_MEANS[a['key']]:.2f})" if cm is not None else '')
        label = WORDS[a['key']][sc - 1]
        if qd:
            evd += f". {q['axis']}: {qd['evidence']}" + (f" ({qd['score']}/5)" if qd['score'] else '')
            if qd['word']: label += f", {qd['word']}"
        out.append(dict(a, score=sc, label=label, evidence=evd, raw=round(v, 4), qualifier=qd, internal=a['key'] in INTERNAL))
    return out


# Combination labels (shog, 2026-12-04): (axis A, axis B, {(end of A, end of B): label}). An end counts at 1-2 (left) or
# 4-5 (right); a 3 on either axis gives no label. B may be A's qualifier (Press value, Cash-in; 2026-12-17). The spectra step
# stores each set's labels (table style_labels); the site reads them from there.
# 2026-12-17 (T-71): end names follow the renamed spectra (Temperament ends, Drive spending); Resource use x Cash-in became
# Drive spending x its Cash-in qualifier (names kept). shog, 2026-12-17: Button economy x its qualifier in Theory #4's words
# (patient + observant = Observant, patient + passive = Passive, busy + observant = Button taker, busy + passive = Volume
# presser; were Observer-sniper / Quiet / Bully / Volume presser); Offense mix x the minus-based Temperament (offense) is
# Tick-thrower / Judoka / Turn-Stealer / Turn-Taker (were Throw-looper / Shimmy player / Plus-frame presser / Stagger player).
# shog, 2026-12-26: Reversal-happy was "Reversal gambler" (a choice on defense isn't called a gamble unless it is proven risky);
# same rule. RENAMED maps the old name for rows stored before the next re-analysis.
PAIRS = [
    ('resources', 'cashin', {('Spends', 'Cashes in'): 'Converter', ('Spends', 'Speculative'): 'Loose spender',
                             ('Saves', 'Cashes in'): 'Banker', ('Saves', 'Speculative'): 'Hoarder'}),
    ('busy', 'pressvalue', {('Busy', 'High'): 'Button taker', ('Busy', 'Low'): 'Volume presser', ('Patient', 'High'): 'Observant', ('Patient', 'Low'): 'Passive'}),
    ('initiative', 'risk', {('Proactive', 'High'): 'Gambler', ('Proactive', 'Low'): 'Grinder', ('Reactive', 'High'): 'Reversal-happy', ('Reactive', 'Low'): 'Cautious'}),
    ('temperament', 'parrymix', {('Reversal timing', 'Parries'): 'Early parrier', ('Reversal timing', 'Blocks'): 'Early presser',
                                 ('Delay timing', 'Parries'): 'Reader', ('Delay timing', 'Blocks'): 'Holder'}),
    ('throwmix', 'temperament_off', {('Throws', 'Presses when minus'): 'Tick-thrower', ('Throws', 'Respects minus'): 'Judoka',
                                     ('Strikes', 'Presses when minus'): 'Turn-Stealer', ('Strikes', 'Respects minus'): 'Turn-Taker'}),
    ('direction', 'space', {('Advancer', 'Takes ground'): 'Herder', ('Advancer', 'Gives ground'): 'Cornered advancer',
                            ('Retreater', 'Takes ground'): 'Controller', ('Retreater', 'Gives ground'): 'Pushed back'}),
    ('airborne', 'closing', {('Airborne', 'Dashes / rushes in'): 'Neutral skipper', ('Airborne', 'Walks in'): 'Air-skipper',
                             ('Grounded', 'Dashes / rushes in'): 'Rusher', ('Grounded', 'Walks in'): 'Footsie player'}),
    ('rhythm', 'escape', {('Stutter-stepper', 'Back-dasher'): 'Slippery', ('Stutter-stepper', 'Holds ground'): 'Fencer',
                          ('Glider', 'Back-dasher'): 'Bailer', ('Glider', 'Holds ground'): 'Planted'}),
]
RENAMED = {'Reversal gambler': 'Reversal-happy'}
# Every pair's label may go on a profile (counted over sets), internal spectra included (Herder uses Space; shog,
# 2026-12-17), except Drive spending x Cash-in, which stays on set pages like the Drive spending axis (both track who won).
SET_PAGE_PAIRS = {'resources'}
PROFILE_PAIRS = {a for a, _, _ in PAIRS if a not in SET_PAGE_PAIRS}
LABEL_ONLY = {q['key'] for q in QUAL_AXES}   # qualifiers: left out of the Balanced lean (a value, not a style)
_BYKEY = {a['key']: a for a in CALIBRATED}


def _end(key, sc):
    if sc is None: return None
    if sc <= 2: return _BYKEY[key]['left']
    if sc >= 4: return _BYKEY[key]['right']
    return None


def style_labels(scores):
    """Combination labels for one player from {axis_key: 1-5 score} (one set's scores, qualifiers included).
    Returns [{label, pair, ends, strength, profile}] strongest first, plus 'Rarely crouches' when Neutral posture is 5; with
    no pair label, 'Balanced, <end> lean' from the most extreme kept-visible spectrum. profile: the label may be counted on
    a profile (PROFILE_PAIRS)."""
    out = []
    for a, b, names in PAIRS:
        ea, eb = _end(a, scores.get(a)), _end(b, scores.get(b))
        if ea and eb:
            out.append(dict(label=names[(ea, eb)], pair=f"{_BYKEY[a]['axis']} x {_BYKEY[b]['axis']}", ends=[ea, eb],
                            strength=abs(scores[a] - 3) + abs(scores[b] - 3), profile=a in PROFILE_PAIRS))
    out.sort(key=lambda x: -x['strength'])
    if not out:
        cand = [(abs(v - 3), k, v) for k, v in scores.items() if v is not None and k in VISIBLE and k != 'posture' and abs(v - 3) >= 1]
        if cand:
            _, k, v = max(cand)
            out.append(dict(label=f"Balanced, {_end(k, v).lower()} lean", pair=_BYKEY[k]['axis'], ends=[_end(k, v)], strength=abs(v - 3), profile=False))
        else:
            out.append(dict(label='Balanced', pair=None, ends=[], strength=0, profile=False))
    if (scores.get('posture') or 0) >= 5:
        out.append(dict(label='Rarely crouches', pair='Neutral posture', ends=['Upright'], strength=0, tell=True, profile=False))
    return out


def set_scores(sp):
    """{key: score} from spectra() output, qualifier scores included (the input to style_labels)."""
    d = {s_['key']: s_['score'] for s_ in sp}
    for s_ in sp:
        if s_.get('qualifier'): d[s_['qualifier']['key']] = s_['qualifier']['score']
    return d


def store(con, key, pid, sp, labels):
    """Write one player's spectra for one set: spectra rows (axes only), spectra_raw (axes and qualifiers) and style_labels.
    Earlier rows of that set and player are replaced, so dropped or renamed axes leave nothing behind (2026-12-17)."""
    con.execute('DELETE FROM spectra WHERE set_key=? AND player_id=?', (key, pid))
    con.execute('DELETE FROM spectra_raw WHERE set_key=? AND player_id=?', (key, pid))
    con.execute('DELETE FROM style_labels WHERE set_key=? AND player_id=?', (key, pid))
    for x in sp:
        con.execute('INSERT INTO spectra VALUES (?,?,?,?,?,?)', (key, pid, x['axis'], x['score'], x['label'], x['evidence']))
        for k_, r_ in ((x['key'], x.get('raw')), *(((x['qualifier']['key'], x['qualifier'].get('raw')),) if x.get('qualifier') else ())):
            if r_ is not None:   # the raw value behind the score (personal baseline, recalibration)
                con.execute('INSERT INTO spectra_raw VALUES (?,?,?,?)', (key, pid, k_, r_))
    for i, l in enumerate(labels or []):
        con.execute('INSERT OR REPLACE INTO style_labels VALUES (?,?,?,?,?,?,?,?)',
                    (key, pid, l['label'], l.get('pair'), round(l.get('strength') or 0, 2), int(bool(l.get('tell'))), int(bool(l.get('profile'))), i + 1))


# Profile line (2026-12-17, T-75; work/spectra-audit-2026-12-16 "What the player page should show"). The site's
# publish/common.py profile_line() follows the same rules: keep the two in step.
LINE_MIN_SETS = 10     # sets on the character before a line is shown (the player archetype's minimum)
LINE_MIN_DIST = 0.75   # a trait's mean must be this far from 3
LINE_MAX = 3
LINE_WORDS = {   # how a trait reads in the line, (left end, right end); other axes use their end names
    'temperament': ('Reversal timing on defense', 'Delay timing on defense'), 'temperament_off': ('Presses when minus', 'Respects minus'),
    'risk': ('Low risk', 'High risk'), 'airborne': ('Grounded', 'Jumps a lot'), 'throwmix': ('Strike-heavy offense', 'Throw-heavy offense'),
    'parrymix': ('Blocks', 'Parries'), 'escape': ('Holds ground', 'Back-dashes'), 'posture': ('Crouches a lot', 'Upright'),
}


def profile_line(set_scores_list, set_labels_list=None, min_sets=LINE_MIN_SETS):
    """One player's line on one character from their sets: set_scores_list = [{axis_key: score}], set_labels_list =
    [[label dicts with 'label', 'profile', 'tell']] (one per set with labels). Returns None under min_sets, else
    {traits: [{key, axis, mean, end, word}], tell, labels: [{label, pair, n, of}], text, sets}."""
    n = len(set_scores_list)
    if n < min_sets: return None
    means = {}
    for k in VISIBLE:
        v = [d[k] for d in set_scores_list if d.get(k) is not None]
        if len(v) >= min_sets: means[k] = sum(v) / len(v)
    cand = sorted(((abs(m - 3), k, m) for k, m in means.items() if abs(m - 3) >= LINE_MIN_DIST), reverse=True)[:LINE_MAX]
    traits = []
    for _, k, m in cand:
        side = 0 if m < 3 else 1
        traits.append(dict(key=k, axis=_BYKEY[k]['axis'], mean=round(m, 2), end=_BYKEY[k]['left' if side == 0 else 'right'],
                           word=(LINE_WORDS.get(k) or (_BYKEY[k]['left'], _BYKEY[k]['right']))[side]))
    tell = (means.get('posture') or 0) >= 4.5
    labels, of = [], 0
    if set_labels_list:
        of = len(set_labels_list)
        cnt, pair = C.Counter(), {}
        for L in set_labels_list:
            for l in {x['label']: x for x in L if x.get('profile') and not x.get('tell')}.values():
                cnt[l['label']] += 1; pair[l['label']] = l.get('pair')
        labels = [dict(label=l, pair=pair[l], n=c, of=of) for l, c in cnt.most_common() if c * 2 > of]
    words = [t['word'] for t in traits] + (['rarely crouches'] if tell and 'posture' not in [t['key'] for t in traits] else [])
    if words:
        text = ', '.join([words[0]] + [w[:1].lower() + w[1:] for w in words[1:]])
    else:
        lean = max(((abs(m - 3), k, m) for k, m in means.items()), default=None)
        text = f"Balanced, {_end(lean[1], round(lean[2])).lower()} lean" if lean and _end(lean[1], round(lean[2])) else 'Balanced'
    return dict(traits=traits, tell=tell, labels=labels, text=text, sets=n)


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
        r['style_labels'] = style_labels(set_scores(sp))
        r['doc_temperament'] = d['temperament']['label'] + (f" ({d['temperament']['score']}/5 toward delay timing)" if d['temperament']['score'] else '')
        r['doc_risk_tolerance'] = d['risk']['label'] + (f" ({d['risk']['score']}/5)" if d['risk']['score'] else '')
        r.pop('elasticity', None)   # Adaptability dropped 2026-12-17 (T-73)
    return archetypes
