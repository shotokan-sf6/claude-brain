"""Punish starter chosen vs best available (shog approved 2026-12-16 via Discord).

For every block punish window the defender punished, which starter did they use, and was there a better one? The window
(punish_windows, shared_core_analyze.block_punish_windows) carries, from the capture:
  adv            the attacker's frames left when the defender left blockstun. Completed windows: seen recovering
                 (adv_src 'recovery'). Punished windows: the punish cuts the recovery short, so it comes from the capture's
                 margin_frame - action_frame on the move's last part (adv_src 'margin'; 95% equal to the measured value on
                 completed windows, see block_punish_windows). Else the wiki's block advantage (adv_used falls back to wiki_adv).
  reach_dist     per frame from the window start, the centre distance from where the defender stood to the attacker
                 (NULL while the attacker is airborne), up to the hit when punished
  punish_hit_id  the hits row that punished it, frame-exact (its first hit is the frame the attacker was hit), with its
                 starter and damage (punish_starter, punish_damage)
and this module (the ingest step 'punish', from the database only) adds the best starter the punisher had:
  candidates     every route in the punisher's library (tools\\combos\\<char>.json, as the lethal check reads it) that
                 - starts with a ground starter (not a jump-in, Drive Impact / Reversal / Rush, a dive kick, a throw, or a
                   follow-up like "Hooligan > ..."): NOT_STARTER; named by the analyzer, not a raw action name such as
                   ASSAULT_ROLE or BAS_STD_CRH (combo_library.RAW_NAME, T-104): is_starter;
                 - has startup <= |adv| (startup: framedata.lookup, our measured move_frames.json > Capcom > the wiki's
                   frame_data\\<char>.json frames / hit (T-188; the wiki's alone before); else measured from the captures, frame_data\\startup_measured.json: the 10th percentile of
                   action_frame + 1 at the first hit of combos the starter opened, 3+ combos; written by cli.py punish backfill;
                   on ground normals the measure equals the wiki's startup exactly). A starter with neither is left out
                   (T-104; audit() lists them);
                 - reaches: some frame from startup - 1 to |adv| - 1 after the window start has the attacker grounded and
                   within the starter's reach (reach_dist; past the hit, the last distance seen). The reach (reach_source,
                   T-104, shog 2026-12-17): frame_data reach_vs_move (contacts on an opponent mid-move) with REACH_VM_MIN+
                   contacts, else reach (every contact) with REACH_ALL_MIN+. Reach 'yes' within its 90th percentile + 0.1,
                   'no' beyond the midpoint of its 90th percentile and max + REACH_SLACK (R6), else unknown (also when the attacker is airborne on every frame that
                   counts). The library route max_dist no longer extends it; only a starter without that frame_data reach
                   (specials, target combos, normals with under REACH_ALL_MIN contacts)
                   takes the farthest max_dist of its routes, as both;
                 - fits the resources: Drive and super no more than what the player spent on the punish they did (hits
                   drive_spent / super_spent; never more than they had), Mai's flame stocks, Critical Art only at 25% life
                   or less (lethal_check.affordable / CA_HP), and the punish-counter links (lethal_check.route_need <= PC);
                 - is for the same position (corner when the attacker started within 2.5 units of the wall, as the library).
                 Decision (shog's question is the starter): the judged budget is what the player chose to spend, so a
                 meterless punish is compared with meterless routes and a punish into a super with routes that spend up to
                 that super. best_meterless_* keep the no-resource answer beside it.
  value          a route's median damage from punish-counter uses, else counter-hit uses (the same 1.2x first-hit
                 scaling), else clean hits: the first kind with MIN_N+ uses (route_value); a starter's value is its best
                 feasible route.
  verdict        ref = the larger of the damage dealt and the value of the starter used (used_damage).
                 suboptimal  a starter with reach 'yes' beats ref by max(MIN_GAP, TOL x its value)
                 unknown     only a starter whose reach is unknown would beat ref that way; or the advantage, the
                             link, the route row or the library is missing (verdict_note says which)
                 optimal     otherwise
                 damage_gap = max(0, best_damage - punish_damage) on judged (optimal / suboptimal) punishes: damage left on
                 the punish, starter choice and execution together.
  bands          |adv_used| 4-6, 7-10, 11+ (adv_band); under 4 or unknown: no band.

Moving first (T-106, shog approved 2026-12-18; grill R1-R3): a defender can close distance before pressing: walk forward,
forward dash, or a raw Drive Rush with at least one Drive bar at the window start (punish_windows.defender_drive; 0 in
burnout). shotokan/approach.py measures each character's walk speed, dash frames and distance, and rush lead / first attack
frame / travel per frame from the captures (frame_data\\movement_measured.json, written by the backfill) and lists the
(press frame p, units gained M) options. reaches_moving(): a starter of startup s reaches 'with movement' when for some
option the hit frame p + s - 1 is still inside the window (<= |adv| - 1) and the distance there less M is within its reach;
the same yes / no / unknown thresholds as reaches(). Standing still is one of the options, so 'with movement' is never
stricter. window_reach(w, moving=True) applies it over the starters; the stand-still rule and its counters are unchanged.
Patches (T-105, shog 2026-12-18, grill P4): the candidates come from the library as it stood on the window's game patch
(w['patch'] from games.patch; lethal_check.library(char, patch)): routes seen only on a later patch are left out, routes
last seen on an earlier patch stay (stale), with that patch's damage. A window without a patch (the analyzer's report
lines, an untagged game) uses the pooled library as before.
Stored per window (the punish step): reach_still, reach_moving ('yes' / 'no' / 'unknown', every window, punished ones too).
Counters beside the stand-still ones (window_counts, MV_KEYS): punish_windows_close_mv / punish_windows_mid_mv and
punishes_landed_close_mv / punishes_landed_mid_mv (the same punishes, so a set has both halves of the rate); registry
close_punish_mv_pct / mid_punish_mv_pct next to close_punish_pct / mid_punish_pct (stand-still).

The attacker's side (T-159, shog 2026-12-20, safe by spacing; attacker_counts, ATT_KEYS): per attacker, unsafe_blocked
(their blocked moves at -5 or worse within close or mid range, wiki-disagrees windows out), unsafe_at_range (of those, range
'mid': the line the mid windows use, classified once in the analyzer for both sides) and unsafe_at_range_punished; no reach
filter (out of reach is the spacing working). Written by the ingest (shared_core_db.set_stats, the 'set' step) and by
recount / write_attacker from the stored rows. Registry (INTERNAL): unsafe_at_range_pct, unsafe_at_range_punished_pct.

Counters per defender in set_stats (set-level, like tt_*): pst_n (judged), pst_opt, pst_gap, pst_unknown, and per band
pst_n_46 / pst_opt_46 / pst_gap_46, _710, _11. Registry: punish_starter_optimal_pct, punish_damage_gap and their band splits.

  compute(con, set_key) -> {player_id: counters}; writes the verdict columns
  store(con, set_key)   -> compute + set_stats (the ingest step 'punish')
  rescore(db)           -> every set from the database (cli.py punish rescore): the verdicts, reach_still / reach_moving
                           and pst_*, and (T-104) the window counters punish_windows_close|mid / punishes_landed_close|mid
                           in set_stats and game_stats recounted from the stored punish_windows rows (window_counts),
                           with (T-106) their _mv twins; the audit file
  backfill(db, ...)     -> the capture facts (adv, reach_dist, link, characters, defender_drive) for sets already in sf6.db,
                           the startup and (T-106) movement calibrations, then rescore (cli.py punish backfill)
  audit()               -> (T-104) library routes landed past their starter's reach + REACH_SLACK (suspect max_dist) and
                           starters with no startup, written to AUDIT_FILE (history\\punish-reach-audit.txt)
  show(con, set_key)    -> text, one line per punished window

  py tools\\cli.py punish backfill [--set KEY] [--workers N] | rescore [--set KEY] | audit | show SET_KEY [--player NAME]
"""
import collections as C, json, os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

BANDS = (('4-6', '46', 4, 6), ('7-10', '710', 7, 10), ('11+', '11', 11, 10 ** 6))
TOL, MIN_GAP = 0.15, 300      # a better starter must beat what was done by 15% of its value and 300 damage (route medians vary about that much)
MIN_N = 2                     # library uses a route value needs
REACH_SLACK = 0.3             # units past the farthest contact before a starter is out of reach
CORNER = 2.5                  # units from the wall: a corner start (lethal_check.CORNER, the library's rule)
STARTUP_MIN_N = 3
STARTUP_FILE = os.path.join(TOOLS, 'frame_data', 'startup_measured.json')
NOT_STARTER = re.compile(r'^(j\.|Drive Impact|Drive Reversal|Drive Rush|Throw|Back Throw)|dive kick| > ', re.I)
REACH_VM_MIN = 5              # contacts frame_data reach_vs_move needs to be the reach source (fewer: every contact; T-104)
REACH_ALL_MIN = 3             # contacts frame_data reach needs (fewer: no frame-data reach; shared_core_whiffs.reach_of's minimum)
AUDIT_FILE = ('history', 'punish-reach-audit.txt')   # under paths.HOME (T-104): suspect routes, starters with no startup
KEYS = ('pst_n', 'pst_opt', 'pst_gap', 'pst_unknown') + tuple(f'pst_{s}_{b}' for _, b, _, _ in BANDS for s in ('n', 'opt', 'gap'))
VERDICT_COLS = ('adv_used', 'adv_band', 'best_starter', 'best_route', 'best_damage', 'best_meterless_starter', 'best_meterless_damage',
                'used_damage', 'damage_gap', 'starter_verdict', 'verdict_note')
REACH_COLS = ('reach_still', 'reach_moving')   # T-106: window_reach stand-still / with movement, every window
_startup = None


def band(adv):
    if adv is None: return None
    a = abs(adv)
    return next((b for b, _, lo, hi in BANDS if lo <= a <= hi), None)


def measured_startups():
    global _startup
    if _startup is None:
        try: _startup = json.load(open(STARTUP_FILE, encoding='utf-8')).get('startup', {})
        except (OSError, ValueError): _startup = {}
    return _startup


def startup(char, starter):
    """(frames, source) for a starter: framedata.lookup's (our measured move_frames.json 'measured', Capcom's 'capcom', the
    wiki's 'wiki': ground normals, target combos; T-188, the wiki's alone before), else the punish calibration's
    (startup_measured.json, 'measured'), else (None, None). Internal values: only the verdicts built on them ship."""
    import shared_core_analyze as A
    from . import framedata as FD
    v, src = FD.lookup(char, starter, 'startup', fd=A.frame_data(char))
    if v: return int(v), src
    m = (measured_startups().get(char) or {}).get(starter)
    if m and FD.no_hitbox(char, starter): return None, None   # T-192: a stance's first hit is its follow-up's (Sinister Slide, 3f)
    if m and m[1] >= STARTUP_MIN_N: return int(m[0]), 'measured'
    return None, None


def is_starter(st):
    """A library starter the punish checks may use: a ground starter (NOT_STARTER) named by the analyzer, not a raw action
    name (T-104, shog 2026-12-17: Rashid ASSAULT_ROLE / _237 / _330, Yasmine BAS_STD_CRH / 5220_DRD_ML_ST / 623K_START_OD,
    combo_library.RAW_NAME; the full move vocabulary is T-90)."""
    from combo_library import RAW_NAME
    from .movelabels import is_follow_up   # T-219: a follow-up's label is 'Shadow Slide (Sprint~MK)' now
    return bool(st) and not NOT_STARTER.search(st) and not RAW_NAME.search(st) and not is_follow_up(st)


def reach_source(char, starter):
    """(p90, max, contacts, source) of a starter's frame_data contact distance, units, or None. The reach rule (T-104, R1,
    shog 2026-12-17; the one place it is written): the farthest contact against an opponent mid-move, frame_data
    reach_vs_move (it covers the punished player's extended hurtbox), when it has REACH_VM_MIN+ contacts; else reach, every
    contact (a superset of reach_vs_move, so its max is never shorter) when it has REACH_ALL_MIN+; fewer is treated as
    missing (Akuma 5HK: one contact at 0.7 units). Both come from whiff_reach.py (ground normals only, 720 captures)."""
    import shared_core_analyze as A
    fd = A.frame_data(char)
    vm, al = (fd.get('reach_vs_move') or {}).get(starter), (fd.get('reach') or {}).get(starter)
    if vm and vm[2] >= REACH_VM_MIN: return vm[0], vm[1], vm[2], 'reach_vs_move'
    if al and al[2] >= REACH_ALL_MIN: return al[0], al[1], al[2], 'reach'
    return None


def reach(char, starter, routes):
    """(confirmed, farthest) contact distance for a starter, units; (None, None) when nothing is known.
    farthest = midpoint of reach_source p90 and max ('no' past it + REACH_SLACK; R6), confirmed = its 90th percentile ('yes' within it + 0.1).
    The library's route max_dist no longer extends it (T-104: one route landed on an extended limb set Juri 2MP's reach to
    2.37 units against 1.68 in frame data); routes past it are listed by audit(). A starter reach_source has nothing for
    (specials, target combos: whiff_reach measures ground normals only; normals under REACH_ALL_MIN contacts) keeps the farthest max_dist of its library routes,
    the lethal check's rule, as both."""
    src = reach_source(char, starter)
    # 'no' past the midpoint of p90 and max (shog 2026-12-17, R6): with every capture measured, the max is the longest
    # extended-limb whiff punish and left almost no window out of reach (8,688 mid windows); p90 alone called 9% of landed
    # mid punishes out of reach, the midpoint 3%
    if src: return src[0], (src[0] + src[1]) / 2
    md = [r['max_dist'] for r in routes if r.get('starter') == starter and r.get('max_dist') is not None]
    return (max(md), max(md)) if md else (None, None)


def reaches(dist, s, a, conf, far):
    """'yes' / 'no' / 'unknown': can a starter of startup s hit on some frame s-1 .. a-1 after the window start?"""
    if conf is None or not dist: return 'unknown'
    last = next((d for d in reversed(dist) if d is not None), None)
    ds = [dist[t] if t < len(dist) else last for t in range(s - 1, a)]
    ds = [d for d in ds if d is not None]
    if not ds: return 'unknown'
    d = min(ds)
    if d <= conf + 0.1: return 'yes'
    if d > (far or conf) + REACH_SLACK: return 'no'
    return 'unknown'


def reaches_moving(dist, s, a, conf, far, opts):
    """T-106: reaches() after moving first. opts: [(press frame p, units gained M)] (approach.options); the starter pressed
    on frame p hits on frame p + s - 1, which must be <= a - 1; the distance there (past the list: the last seen; None:
    airborne, skipped) less M, not below 0, is judged with reaches()' thresholds over every option."""
    if conf is None or not dist: return 'unknown'
    last = next((d for d in reversed(dist) if d is not None), None)
    ds = []
    for p, m in opts:
        t = p + s - 1
        if t > a - 1: break
        d = dist[t] if t < len(dist) else last
        if d is not None: ds.append(max(0.0, d - m))
    if not ds: return 'unknown'
    d = min(ds)
    if d <= conf + 0.1: return 'yes'
    if d > (far or conf) + REACH_SLACK: return 'no'
    return 'unknown'


def _lib(char, patch=None):
    """The defender's library routes on the window's patch (T-105: lethal_check.library's view; None = pooled)."""
    import lethal_check as LC
    return LC.library(char, patch)


def _lib_for(char, patch):
    return _lib(char, patch) if patch and patch != 'mixed' else _lib(char)


def window_reach(w, moving=False):
    """'yes' / 'no' / 'unknown' for an unpunished block punish window (2026-12-16; a Ryu High Blade Kick (M) blocked at
    1.1-1.2 squares was counted a missed mid punish though no Ryu starter fast enough reaches that far). w: a punish window
    (adv or wiki_adv, defender_char, reach_dist as a list or JSON). Each ground starter in the defender's combo library
    (NOT_STARTER rules) with startup <= |adv| is checked with reaches(): 'yes' if any reaches, 'no' only when every one of
    them is out of reach, else 'unknown' (no library, advantage or reach data; callers keep those windows).
    T-104 (shog 2026-12-17): raw action names are not starters (is_starter), and a starter with no startup (wiki or
    measured) is left out of the check instead of turning the window 'unknown' (Ken's Dragonlash Kick (OD) did for every Ken
    window); audit() lists those starters so their startup can be added.
    moving=True (T-106): each starter is checked with reaches_moving() over the defender's approach options (walk, forward
    dash, and a raw Drive Rush when w's defender_drive is at least one bar); without movement data it equals stand-still."""
    adv = w.get('adv') if w.get('adv') is not None else w.get('wiki_adv')
    char = w.get('defender_char')
    dist = w.get('reach_dist')
    if isinstance(dist, str):
        try: dist = json.loads(dist)
        except ValueError: dist = None
    lib = _lib_for(char, w.get('patch')) if char else None   # the game's patch (T-105; games.patch via _rows)
    if adv is None or not lib or not dist: return 'unknown'
    a, seen, res = abs(adv), set(), []
    if moving:
        from . import approach as AP
        opts = AP.options(char, a, AP.drive_ok(w.get('defender_drive')))
    for r in lib:
        st = r.get('starter') or ''
        if st in seen or not is_starter(st) or not r['route'].startswith(st): continue
        seen.add(st)
        s, _ = startup(char, st)
        if s is None or s > a: continue
        res.append(reaches_moving(dist, s, a, *reach(char, st, lib), opts) if moving else reaches(dist, s, a, *reach(char, st, lib)))
    if 'yes' in res: return 'yes'
    return 'no' if res and all(x == 'no' for x in res) else 'unknown'


def route_value(r):
    """A route's median damage on a punish: punish-counter uses, else counter-hit uses (the same 1.2x first-hit scaling), else
    clean hits; the first kind with MIN_N+ uses. None when no kind has enough."""
    dmg = r.get('damage') or {}
    for k in ('punish counter', 'counter hit', 'clean hit'):
        if (dmg.get(k) or {}).get('n', 0) >= MIN_N: return dmg[k]['median']
    return None


def starter_values(char, pos, drive, sup, stocks, att_hp, patch=None):
    """{starter: (value, route)}: the best feasible library route per ground starter (on the game's patch, T-105)."""
    import lethal_check as LC
    ca_ok = att_hp is not None and 0 < att_hp <= LC.CA_HP
    out = {}
    for r in _lib_for(char, patch):
        st = r.get('starter') or ''
        if not is_starter(st) or r.get('position') != pos or not r['route'].startswith(st): continue
        if (LC.CA_RE.search(r['route']) and not ca_ok) or not LC.affordable(r, drive, sup, stocks): continue
        if LC.E.COND_ORDER.index(LC.route_need(char, r['route'])) > LC.E.COND_ORDER.index('PC'): continue
        d = route_value(r)
        if d is None: continue
        if st not in out or d > out[st][0]: out[st] = (int(d), r['route'])
    return out


def judge(w):
    """Verdict columns for one punish window dict (punish_windows row + the punish's hits / combo_routes columns)."""
    adv = w['adv'] if w['adv'] is not None else w['wiki_adv']
    v = dict.fromkeys(VERDICT_COLS)
    v['adv_used'], v['adv_band'] = adv, band(adv)
    if w['result'] != 'punished': return v
    note = ('advantage unknown' if adv is None else 'no punish combo linked' if not w.get('punish_hit_id')
            else 'no combo route row' if w.get('drive_before') is None else None)
    char = w.get('defender_char')
    patch = w.get('patch')   # the game's patch (T-105): routes as they stood on it
    if not note and not _lib_for(char, patch): note = f'no combo library for {char}'
    if note:
        v['starter_verdict'], v['verdict_note'] = 'unknown', note
        return v
    a = abs(adv)
    pos = 'corner' if w.get('corner_dist_start') is not None and w['corner_dist_start'] <= CORNER else 'midscreen'
    dist = json.loads(w['reach_dist']) if w.get('reach_dist') else None
    budget = (w['drive_spent'] or 0, w['super_spent'] or 0)   # what they spent on this punish (so they had it)
    lib = _lib_for(char, patch)

    def best(vals):
        yes, unk = None, None
        for st, (val, route) in vals.items():
            s, _ = startup(char, st)
            if s is None or s > a: continue   # no startup known: left out, as in window_reach (T-104)
            r = reaches(dist, s, a, *reach(char, st, lib))
            if r == 'yes' and (yes is None or val > yes[1]): yes = (st, val, route)
            if r == 'unknown' and (unk is None or val > unk[1]): unk = (st, val, route)
        return yes, unk
    vals = starter_values(char, pos, budget[0], budget[1], w.get('stocks_before'), w.get('attacker_hp_before'), patch)
    used = vals.get(w['punish_starter'])
    v['used_damage'] = used[0] if used else None
    yes, unk = best(vals)
    if used and (yes is None or used[0] > yes[1]): yes = (w['punish_starter'], used[0], used[1])   # it reached: it was done
    m_yes, _ = best(starter_values(char, pos, 0, 0, w.get('stocks_before'), None, patch))
    if m_yes: v['best_meterless_starter'], v['best_meterless_damage'] = m_yes[0], m_yes[1]
    dmg = w['punish_damage'] or 0
    ref = max(dmg, v['used_damage'] or 0)
    beats = lambda val: val - ref >= max(MIN_GAP, TOL * val)
    if yes: v['best_starter'], v['best_damage'], v['best_route'] = yes
    if yes and beats(yes[1]):
        v['starter_verdict'], v['verdict_note'] = 'suboptimal', f'{yes[0]} reached and started in time'
    elif unk and beats(unk[1]):
        v['starter_verdict'], v['verdict_note'] = 'unknown', f'{unk[0]} ({unk[1]}) would beat it; its reach is unknown'
    elif yes is None and unk is None:
        v['starter_verdict'], v['verdict_note'] = 'unknown', 'no library route fits'
    else:
        v['starter_verdict'] = 'optimal'
    if v['starter_verdict'] in ('optimal', 'suboptimal'):
        v['damage_gap'] = max(0, (v['best_damage'] or dmg) - dmg)
    return v


def _rows(con, where, args):
    q = f'''SELECT w.rowid, w.set_key, w.replay_id, w.round, w.round_timer, w.defender_id, w.attacker_id, w.move, w.adv, w.adv_src, w.wiki_adv, w.distance,
                   w.range, w.result, w.reach_dist, w.punish_hit_id, w.punish_starter, w.punish_damage,
                   coalesce(w.defender_char, CASE WHEN g.p1_player_id = w.defender_id THEN g.p1_char ELSE g.p2_char END) defender_char,
                   coalesce(w.attacker_char, CASE WHEN g.p1_player_id = w.attacker_id THEN g.p1_char ELSE g.p2_char END) attacker_char,
                   w.defender_drive, h.drive_spent, h.super_spent, r.drive_before, r.super_before, r.stocks_before, r.attacker_hp_before, r.corner_dist_start, g.game_no, g.patch
            FROM punish_windows w JOIN games g USING (replay_id)
            LEFT JOIN hits h ON h.hit_id = w.punish_hit_id LEFT JOIN combo_routes r ON r.hit_id = w.punish_hit_id {where}'''
    cur = con.execute(q, args)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, x)) for x in cur]


def compute(con, set_key, write=True):
    rows = _rows(con, 'WHERE w.set_key = ?', (set_key,))
    players = {r[0] for r in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key = ?', (set_key,))}
    out = {p: dict.fromkeys(KEYS, 0) for p in players}
    for w in rows:
        v = judge(w)
        v['reach_still'], v['reach_moving'] = window_reach(w), window_reach(w, moving=True)   # T-106
        w.update(v)
        if write:
            cols = VERDICT_COLS + REACH_COLS
            con.execute(f"UPDATE punish_windows SET {', '.join(c + ' = ?' for c in cols)} WHERE rowid = ?", (*[v[c] for c in cols], w['rowid']))
        if w['result'] != 'punished': continue
        m = out.setdefault(w['defender_id'], dict.fromkeys(KEYS, 0))
        if v['starter_verdict'] == 'unknown': m['pst_unknown'] += 1; continue
        opt, gap = int(v['starter_verdict'] == 'optimal'), v['damage_gap'] or 0
        m['pst_n'] += 1; m['pst_opt'] += opt; m['pst_gap'] += gap
        b = next((b for name, b, _, _ in BANDS if name == v['adv_band']), None)
        if b: m[f'pst_n_{b}'] += 1; m[f'pst_opt_{b}'] += opt; m[f'pst_gap_{b}'] += gap
    return out, rows


def store(con, set_key):
    m, _ = compute(con, set_key)
    con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (set_key, *KEYS))
    con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, val) for p, d in m.items() for k, val in d.items()])
    return m


PW_KEYS = ('punish_windows_close', 'punish_windows_mid', 'punishes_landed_close', 'punishes_landed_mid')
MV_KEYS = tuple(k + '_mv' for k in PW_KEYS)   # T-106: the same windows counted 'with movement'


def window_counts(ws, player_id):
    """The block punish window counters of one defender from punish_windows rows (dicts: defender_id, range, result,
    check_note, adv, wiki_adv, defender_char, reach_dist): close / mid windows, less those the wiki disagrees with and the
    unpunished ones out of every fast-enough starter's reach (window_reach 'no'; unknown stays counted), and how many were
    punished. A row may carry its window_reach already ('reach'). The ingest's shared_core_db.set_stats applies the same
    rule to the analyzer's windows (rows there say 'defender' / 'check' instead of 'defender_id' / 'check_note').
    T-106: the MV_KEYS twins count the same way with window_reach(moving=True) ('reach_mv' when the row carries it): an
    unpunished window is left out only when no starter reaches even after walking, dashing or (with a bar) Drive Rushing in."""
    m = {}
    who = lambda x: x['defender_id'] if 'defender_id' in x else x.get('defender')
    note = lambda x: (x.get('check_note') if 'check_note' in x else x.get('check')) or ''
    for rg in ('close', 'mid'):
        base = [x for x in ws if who(x) == player_id and x['range'] == rg and not note(x).startswith('wiki disagrees')]
        xs = [x for x in base if not (x['result'] != 'punished' and (x['reach'] if 'reach' in x else window_reach(x)) == 'no')]
        mv = [x for x in base if not (x['result'] != 'punished' and (x['reach_mv'] if 'reach_mv' in x else window_reach(x, moving=True)) == 'no')]
        m[f'punish_windows_{rg}'] = len(xs); m[f'punishes_landed_{rg}'] = sum(x['result'] == 'punished' for x in xs)
        m[f'punish_windows_{rg}_mv'] = len(mv); m[f'punishes_landed_{rg}_mv'] = sum(x['result'] == 'punished' for x in mv)
    return m


ATT_KEYS = ('unsafe_blocked', 'unsafe_at_range', 'unsafe_at_range_punished')   # T-159: the attacker's side of the same windows
ATT_RANGES = ('close', 'mid')   # shared_core_analyze.PUNISH_CLOSE / PUNISH_MID: 'far' is not a block punish at all


def attacker_counts(ws, player_id):
    """T-159 (shog, 2026-12-20; safe by spacing): the attacker's side of the block punish windows. From punish_windows rows
    (dicts: attacker_id, range, result, check_note; or the analyzer's attacker / check): the player's blocked moves at -5 or
    worse within close or mid range (unsafe_blocked), those that ended at range, i.e. on the mid side of the line the mid
    punish windows use (range 'mid': past shared_core_analyze.PUNISH_CLOSE, the same window classified once for both
    sides; unsafe_at_range), and how many of those the defender punished (unsafe_at_range_punished). Wiki-disagrees windows
    are left out, as in window_counts. No reach filter: a window no starter could reach is the spacing working, so it stays
    counted (window_counts drops it on the defender's side, where it is not a missed punish)."""
    who = lambda x: x['attacker_id'] if 'attacker_id' in x else x.get('attacker')
    note = lambda x: (x.get('check_note') if 'check_note' in x else x.get('check')) or ''
    xs = [x for x in ws if who(x) == player_id and x.get('range') in ATT_RANGES and not note(x).startswith('wiki disagrees')]
    far = [x for x in xs if x['range'] == 'mid']
    return dict(unsafe_blocked=len(xs), unsafe_at_range=len(far), unsafe_at_range_punished=sum(x.get('result') == 'punished' for x in far))


ATT_SQL = 'SELECT set_key, replay_id, attacker_id, range, result, check_note FROM punish_windows'


def write_attacker(con, set_key=None):
    """T-159: ATT_KEYS into set_stats / game_stats beside every punish_windows_close row there is (the sets and games whose
    windows were counted; INSERT OR REPLACE), from the stored punish_windows rows. set_key=None: every set in one pass (the
    migration's backfill). Returns {key: total written}."""
    one = ' WHERE set_key = ?' if set_key else ''
    arg = (set_key,) if set_key else ()
    by_set, by_game = C.defaultdict(list), C.defaultdict(list)
    for sk, rid, att, rg, res, note in con.execute(ATT_SQL + one, arg).fetchall():
        w = dict(attacker_id=att, range=rg, result=res, check_note=note)
        by_set[sk].append(w); by_game[rid].append(w)
    tot = C.Counter()
    srows = con.execute("SELECT set_key, player_id FROM set_stats WHERE metric = 'punish_windows_close'" + (' AND set_key = ?' if set_key else ''), arg).fetchall()
    out = []
    for sk, p in srows:
        c = attacker_counts(by_set.get(sk, ()), p); tot.update(c)
        out += [(sk, p, k, v) for k, v in c.items()]
    con.executemany('INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', out)
    grows = con.execute("SELECT set_key, replay_id, player_id, character FROM game_stats WHERE metric = 'punish_windows_close'" + (' AND set_key = ?' if set_key else ''), arg).fetchall()
    con.executemany('INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)',
                    [(sk, rid, p, ch, k, v) for sk, rid, p, ch in grows for k, v in attacker_counts(by_game.get(rid, ()), p).items()])
    return dict(tot)


def recount(con, set_key, stored=False):
    """T-104: punish_windows_* / punishes_landed_* of one set from its stored punish_windows rows (no capture read), into
    the set_stats and game_stats rows that hold them (UPDATE: a set without the counters keeps none). T-106: the MV_KEYS
    twins are written (INSERT OR REPLACE) beside every stand-still counter row there is. Returns {metric: (old total, new
    total)} over the set's players and games (set_stats). stored=True (rescore, right after store()): the reach verdicts
    come from the reach_still / reach_moving columns store() just wrote instead of being worked out again."""
    q = '''SELECT w.replay_id, w.defender_id, w.range, w.result, w.check_note, w.adv, w.wiki_adv, w.reach_dist, w.defender_drive, w.reach_still, w.reach_moving,
                  coalesce(w.defender_char, CASE WHEN g.p1_player_id = w.defender_id THEN g.p1_char ELSE g.p2_char END) defender_char
           FROM punish_windows w JOIN games g USING (replay_id) WHERE w.set_key = ?'''
    cur = con.execute(q, (set_key,)); cols = [c[0] for c in cur.description]
    ws = [dict(zip(cols, x)) for x in cur]
    for w in ws:   # once per window
        still, mv = (w.pop('reach_still'), w.pop('reach_moving')) if stored else (None, None)
        w['reach'] = 'yes' if w['result'] == 'punished' else still or window_reach(w)
        w['reach_mv'] = 'yes' if w['result'] == 'punished' else mv or window_reach(w, moving=True)
    counts = window_counts
    tot = {k: [0, 0] for k in PW_KEYS + MV_KEYS}
    ph = ','.join('?' * len(PW_KEYS))
    oldmv = dict(((p, k), v) for p, k, v in con.execute(f"SELECT player_id, metric, value FROM set_stats WHERE set_key = ? AND metric IN ({ph})", (set_key, *MV_KEYS)))
    for p, metric, old in con.execute(f'SELECT player_id, metric, value FROM set_stats WHERE set_key = ? AND metric IN ({ph})', (set_key, *PW_KEYS)).fetchall():
        c = counts(ws, p); new = c[metric]
        tot[metric][0] += old or 0; tot[metric][1] += new
        if old != new: con.execute('UPDATE set_stats SET value = ? WHERE set_key = ? AND player_id = ? AND metric = ?', (new, set_key, p, metric))
        mk = metric + '_mv'
        tot[mk][0] += oldmv.get((p, mk)) or 0; tot[mk][1] += c[mk]
        con.execute('INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', (set_key, p, mk, c[mk]))
    by_game = C.defaultdict(list)
    for w in ws: by_game[w['replay_id']].append(w)
    for rid, p, ch, metric, old in con.execute(f'SELECT replay_id, player_id, character, metric, value FROM game_stats WHERE set_key = ? AND metric IN ({ph})', (set_key, *PW_KEYS)).fetchall():
        c = counts(by_game.get(rid, []), p); new = c[metric]
        if old != new: con.execute('UPDATE game_stats SET value = ? WHERE replay_id = ? AND player_id = ? AND metric = ?', (new, rid, p, metric))
        con.execute('INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)',
                    (set_key, rid, p, ch, metric + '_mv', c[metric + '_mv']))
    write_attacker(con, set_key)   # T-159: the attacker's side, from the same rows (a backfill may have rebuilt them)
    return {k: tuple(v) for k, v in tot.items()}


def rescore(db, only=None, quiet=False, sets=None):
    """Every set (only: the ones whose key starts so; sets: these keys, T-242) from the database: the verdict columns and pst_* counters, and (T-104) the window counters
    recounted from the stored punish_windows rows (recount), then the audit file. Back up first (the CLI does).
    Run it after a combo library rebuild or a frame data change: both move the verdicts and the counted windows."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    if sets: keys = [k for k in keys if k in set(sets)]
    tot = {k: [0, 0] for k in PW_KEYS + MV_KEYS}
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        store(con, k)
        for m, (o, nw) in recount(con, k, stored=True).items(): tot[m][0] += o; tot[m][1] += nw
        _chunk(con)
        if n % 200 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    au = audit()
    return dict(sets=len(keys), **{m: f'{int(o)} -> {int(nw)}' for m, (o, nw) in tot.items()},
                suspect_routes=au['suspect_routes'], starters_without_startup=au['no_startup'], audit=au['file'])


def audit(path=None):
    """T-104 (shog 2026-12-17): what the reach and startup checks leave out, for fixing at the source. Writes AUDIT_FILE:
      suspect routes     library routes whose max_dist is past their starter's frame_data reach max + REACH_SLACK
                         (character, starter, route, position, max_dist, reach max and its source); not used as reach
      no startup         library starters (is_starter) with no wiki or measured startup: left out of the reach check
    Returns {'suspect_routes': n, 'no_startup': n, 'file': path}."""
    import glob, datetime
    import lethal_check as LC
    sus, nost = [], []
    for p in sorted(glob.glob(os.path.join(TOOLS, 'combos', '*.json'))):
        try: char = json.load(open(p, encoding='utf-8')).get('character')
        except (OSError, ValueError): continue
        if not char: continue
        seen = {}
        for r in LC.library(char):
            st = r.get('starter') or ''
            if not is_starter(st) or not r['route'].startswith(st): continue
            seen[st] = seen.get(st, 0) + 1
            src = reach_source(char, st)
            if src and r.get('max_dist') is not None and r['max_dist'] > src[1] + REACH_SLACK:
                sus.append((char, st, r['route'], r.get('position'), r['max_dist'], src[1], src[3], src[2]))
        nost += [(char, st, n) for st, n in seen.items() if startup(char, st)[0] is None]
    L = [f'Punish reach audit (shotokan/punish.py audit, T-104), {datetime.datetime.now():%Y-%m-%d %H:%M}. Distances in units (squares = units / 2).',
         '', f'Suspect routes: library max_dist past the starter\'s frame_data reach max + {REACH_SLACK} ({len(sus)}). Not used as reach.',
         'character\tstarter\troute\tposition\tmax_dist\treach max\treach source (contacts)']
    L += [f'{c}\t{s}\t{r}\t{pos}\t{md}\t{far}\t{so} ({n})' for c, s, r, pos, md, far, so, n in sorted(sus, key=lambda x: (x[0], x[1], -x[4]))]
    L += ['', f'Starters with no startup (wiki frame data or startup_measured.json): left out of the reach check ({len(nost)}). Add their startup.',
          'character\tstarter\tlibrary routes']
    L += [f'{c}\t{s}\t{n}' for c, s, n in sorted(nost)]
    if not path:
        import paths
        path = os.path.join(paths.HOME, *AUDIT_FILE)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f: f.write('\n'.join(L) + '\n')
    return dict(suspect_routes=len(sus), no_startup=len(nost), file=path)


# ---------------------------------------------------------------- capture facts (backfill)

def _job(job):
    """One game's capture -> (rid, windows, combo count, (startup observations, movement samples), error). Nothing here
    reads the database."""
    rid, path = job
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        import shared_core_analyze as A
        d = A.load_capture(path)
        sc, names = A.label_capture(d)
        fr, info = d['frames'], d['info']
        side_name = {'p1': info['p1_name'], 'p2': info['p2_name']}; other = {'p1': 'p2', 'p2': 'p1'}
        fidx = {f['i']: k for k, f in enumerate(fr)}
        pw = A.block_punish_windows(fr, names, side_name, sc, other, rid)
        combos, _ = A.capture_combos(d, fr, fidx, names)
        starts = []   # (first-hit frame, attacker side name, (index, round, round_timer, attacker side))
        obs = C.defaultdict(list)
        for n, c in enumerate(combos):
            h = c['first']; k = fidx.get(h['frame'])
            starts.append((h['frame'], side_name[c['attacker']], (n, c['round'] + 1, fr[k]['round_timer'] if k is not None else None, c['attacker'])))
            if k is None or 'action_frame' not in fr[k][c['attacker']]: continue
            x = fr[k][c['attacker']]
            if x.get('action_id') != h.get('attacker_action_id') or x.get('act_st_name') not in ('ATCK', 'SPECIAL', 'SUPER'): continue
            obs[sc[c['attacker']] + '\t' + A.pretty(A.mname(names, c['attacker'], x['action_id']), sc[c['attacker']])].append(x['action_frame'] + 1)
        link = {id(w): pay for w, pay in A.link_punish_windows(pw, starts, fidx)}
        for w in pw:
            pay = link.get(id(w))
            w['_combo'] = pay
        side_of = {v: s for s, v in side_name.items()}
        if len(side_of) < 2: return rid, None, None, None, 'both players have the same name'
        for w in pw: w['_dside'], w['_aside'] = side_of[w['defender']], side_of[w['attacker']]
        from . import approach as AP
        return rid, pw, len(combos), (dict(obs), AP.samples(d, sc, names)), None
    except Exception as e:
        return rid, None, None, None, f'{type(e).__name__}: {e}'


def calibrate(obs):
    """{char: {starter: [startup, n]}} from (char, label) -> [action_frame + 1 at the first hit]: the 10th percentile, 3+ combos."""
    out = C.defaultdict(dict)
    for key, v in sorted(obs.items()):
        ch, lab = key.split('\t', 1)
        if len(v) < STARTUP_MIN_N: continue
        v = sorted(v)
        out[ch][lab] = [v[len(v) // 10], len(v)]
    return dict(out)


def backfill(db, only=None, workers=None, quiet=False):
    """Rebuild punish_windows (with the capture facts) for every set (or one) from the captures, refresh the measured
    startups and (T-106) the approach movement table (every set only), then rescore (the verdicts and, from the new rows,
    the punish_windows_* counters). Back up first (the CLI does)."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    import paths, shared_core_db as D
    con = sqlite3.connect(db); STORE.ensure(con, db)
    q = ('SELECT set_key, replay_id, capture_file, p1_player_id, p2_player_id, p1_char, p2_char FROM games'
         + (' WHERE set_key LIKE ?' if only else '') + ' ORDER BY set_key, game_no')
    games = con.execute(q, ((only + '%',) if only else ())).fetchall()
    jobs, meta, miss = [], {}, 0
    for sk, rid, cap, p1, p2, c1, c2 in games:
        p = (cap if cap and os.path.exists(cap) else None) or paths.find_capture(cap or rid) or paths.find_capture(rid)
        if p: jobs.append((rid, p)); meta[rid] = (sk, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2})
        else: miss += 1
    from . import approach as AP
    obs_all = C.defaultdict(list); stat = C.Counter(); mv_all = dict(walk=[], dash=[], rush=[])
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, pw, ncomb, cal_in, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            _chunk(con)
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            obs, mv = cal_in
            for k, v in obs.items(): obs_all[k].extend(v)
            for k in mv_all: mv_all[k] += mv[k]
            sk, pid, ch = meta[rid]
            hits = con.execute('SELECT hit_id, round, round_timer, attacker_id FROM hits WHERE replay_id = ? ORDER BY hit_id', (rid,)).fetchall()
            aligned = len(hits) == ncomb
            rows = []
            for w in pw:
                hid = None
                if w['result'] == 'punished':
                    stat['punished'] += 1
                    c = w.get('_combo')
                    if c is None: stat['no combo'] += 1
                    else:
                        n, rnd, rt, aside = c
                        if aligned and hits[n][1] == rnd and hits[n][2] == rt and hits[n][3] == pid[aside]:
                            hid = hits[n][0]; stat['linked by combo index'] += 1
                        else:   # the stored hits came from an older analyzer: the same combo by round, timer and attacker
                            same = [h for h in hits if h[1] == rnd and h[2] == rt and h[3] == pid[aside]]
                            if len(same) == 1: hid = same[0][0]; stat['linked by round and timer'] += 1
                            else: stat['not linked'] += 1
                    if hid:
                        r = con.execute('SELECT starter, damage FROM hits WHERE hit_id = ?', (hid,)).fetchone()
                        w['punish_hit'], w['punish_starter'], w['punish_damage'] = hid, r[0], r[1]
                stat['windows'] += 1
                rows.append(D.pw_row(sk, w, pid[w['_dside']], pid[w['_aside']], ch[w['_dside']], ch[w['_aside']], hid))
            con.execute('DELETE FROM punish_windows WHERE replay_id = ?', (rid,))
            con.executemany(D.PW_INSERT, rows)
            if not quiet and i % 500 == 0: con.commit(); print(f'{i}/{len(jobs)} captures read', flush=True)
    # the counters (punish_windows_* / punishes_landed_*) are recounted from these rows by rescore() below (recount, T-104)
    con.commit()
    if not only:
        cal = calibrate(obs_all)
        json.dump({'note': 'Measured startup per character and starter label (shotokan/punish.py calibrate, cli.py punish backfill): the 10th '
                           'percentile of action_frame + 1 on the frame of the first hit of every combo the move opened (3+ combos), from the '
                           'captures. On ground normals it equals the wiki startup exactly; the punish step uses the wiki first and this for '
                           'specials and supers (a super\'s flash may be counted in it, which only makes it slower: conservative).',
                   'startup': cal}, open(STARTUP_FILE, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        global _startup
        _startup = None
        stat['startup starters'] = sum(len(v) for v in cal.values())
        mcal = AP.calibrate(mv_all); AP.write(mcal)   # T-106: before rescore, which reads it
        stat['movement characters'] = len(mcal)
    con.close()
    r = rescore(db, only, quiet=True)
    return dict(games=len(jobs), skipped=miss, **stat, **r)


# ---------------------------------------------------------------- show

def show(con, set_key, player=None):
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    q = '''SELECT g.game_no, w.round, w.round_timer, w.defender_id, w.attacker_id, w.attacker_char, w.defender_char, w.move, w.adv_used, w.adv_src,
                  w.punish_starter, w.punish_damage, w.used_damage, w.best_starter, w.best_damage, w.best_route, w.best_meterless_starter,
                  w.best_meterless_damage, w.damage_gap, w.starter_verdict, w.verdict_note
           FROM punish_windows w JOIN games g USING (replay_id) WHERE w.set_key = ? AND w.result = 'punished' ORDER BY g.game_no, w.round, -w.round_timer'''
    L = [f'Punish starters, {sk} (damage; best = highest-value library route the punisher could start, same Drive / super as spent)']
    for (gn, rnd, rt, d, a, ac, dc, mv, adv, src, st, dmg, used, bst, bdm, brt, mst, mdm, gap, vd, note) in con.execute(q, (sk,)):
        if pid is not None and d != pid: continue
        advs = 'adv ?' if adv is None else f'{adv:+d}' + ('' if src else ' wiki')
        L.append(f"  G{gn} R{rnd} @{rt}  {names.get(d)} punished {names.get(a)}'s {ac} {mv} ({advs}) with {dc} {st or '?'} for {dmg if dmg is not None else '?'}"
                 + (f"; best {dc} {bst} {bdm}" if bst else '') + (f" (gap {gap})" if gap else '')
                 + (f"; meterless best {dc} {mst} {mdm}" if mst and mst != bst else '') + f" -> {vd}" + (f" ({note})" if note else ''))
    return '\n'.join(L)
