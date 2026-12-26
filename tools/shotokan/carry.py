"""Corner carry priced in damage, and the damage-over-carry route check (T-155 C3, 2026-12-19; T-157, 2026-12-21).

A combo that ends with the victim cornered is worth its damage plus the corner value (winchance.corner_value: the cornered
coefficient over the health slope at @50, in the cornered character's max health; 742 damage at 10,000 with weights v2).
Cornered at the combo's end is the win-chance model's own definition (corner_time.CORNER_ZONE, 1.5 units = 0.75 squares):
hits.corner_dist (the victim's distance to the nearest wall) within the zone, with that wall behind the victim
(combo_routes.back_dist_end within the zone too, so the attacker is on the inner side).

Stage positions (T-157 Q1). combo_routes keeps, at the first hit and when the victim is free again (the frame hits.corner_dist
and the cornered rule use), the victim's distance to the wall behind them (back_dist_start / back_dist_end: the side away
from the attacker), the players' distance (dist_start) and whether they swapped sides (side_switch). From those, with the
stage edge (EDGE, |posX| 7.65 at the walls, shared_core_analyze.STAGE_EDGE), `geometry` puts both players on the stage:
  - carry is measured against the wall behind the victim at the END: how much closer to that wall the combo left them.
    Without a side switch that is back_dist_start - back_dist_end (the T-155 carry); with one, that wall is the one that
    was behind the attacker, so carry = (STAGE - back_dist_start) - back_dist_end (STAGE = 2 x EDGE). T-155 subtracted
    distances to two different walls there (Cammy's bare Lift Combination ender, 4MP~HK, swaps sides in about 9 of 10
    uses, which read as about 4.7 squares of carry);
  - the attacker's distance to the wall behind them at the first hit: STAGE - back_dist_start - dist_start.
Per route (`routes`): the share of uses that swapped sides; the route swaps (`switch`) when half or more did, and its carry
comes from the uses that agree. Carry is censored-aware (Q1): a use that ended cornered was stopped by the wall, so it
carried at least that far. The route's carry is the Kaplan-Meier median with those uses right-censored at their measured
carry (the product-limit estimate: each uncensored carry, in order, scales the share still "carrying farther" by
1 - 1 / at risk; censored uses leave the risk set without scaling it); the median is the first carry where that share is
at most one half. When more than half the uses reached the wall the median is not reached: the carry is then the farthest
measured carry, a lower bound, marked carry_censored. T-155 took the median of the uses that did not reach the wall, which
pulled down routes used near the corner (2MK > DRC > 2HP > 5HP > Spiral Arrow (H)). `push` is the plain median of how far
the victim moved along the first hit's push direction (= carry without a side switch); shown for comparison, not used.

From a spot (`reach_state`, `reaches_corner`, `escapes`, `carry_value`): the victim's distance at the first hit to the wall
that will be behind them at the end is back_dist_start, or STAGE - back_dist_start for a route that swaps sides; the route
reaches the corner when that minus its carry is within the zone. A censored carry (a lower bound) also reaches from as far
out as its uses were seen reaching the wall (reach_max); from farther out it is unknown: an alternative must reach for sure,
and a route taken that may reach is not flagged. Corner escape (T-157 Q2):
a route that swaps sides, from a spot where the attacker started cornered (their own back wall within the zone), escapes
the corner. carry_value = median damage + the corner value when the route reaches the corner + the corner value again
when it escapes (the escape is priced in the victim's health like the corner: the cornered coefficient over the health
slope, so the same damage). The escape credit is OFF by default (ESCAPE = False, T-157 follow-up): after a non-switching combo
the attacker has usually advanced out of the corner too, and the attacker's end position isn't stored, so the credit could
count a gain both routes get. Until T-166 records it, a side-switching route from the attacker's corner is judged on carry alone.

Route comparison (`routes`): a character's combos grouped by starter, starter type (hits.hit_kind) and route; kills, throws,
reversals and armor hits left out (a kill is worth the round: lethal_check.py). Per route: uses, median damage, carry,
switch, how often it ended cornered, the farthest first-hit distance it was landed from, and the Drive / super / stocks it
needs (combo_library.needs / route_stocks).

The check (`check`): "took the damage route when the carry route from the same starter was worth more". For each combo that
started outside the corner zone and didn't end cornered (and didn't kill), the routes from the same starter and starter
type that gain position the route taken doesn't (reach the corner, or escape it) are the alternatives. One is flagged when:
  - both routes were seen MIN_USES+ times (a route seen once or twice is often a dropped combo, not a choice); the
    alternative opens with the same step as the chosen route (the starter label can differ from
    the route's first step), and the chosen route deals more median damage (the chosen one is the damage route),
  - a corner the alternative reaches: the chosen route doesn't reach it from that spot (reach_state False: by its own carry,
    and not a censored carry from farther out than it was seen reaching),
    and the alternative leaves the victim at least CARRY_MIN (1 square) closer to the wall behind them (so a few tenths of
    a square either side of the zone's edge can't decide 742 damage); an escape needs the attacker cornered at the first
    hit and the chosen route not swapping sides,
  - budget 'same' (the default): the alternative spends no more Drive, super or stocks than the chosen route (the corner is
    priced, Drive and super aren't: a route that buys the corner with more Drive is a spend question, sf6-drive-efficiency
    section 3); budget 'any' drops that,
  - the alternative fits the moment: its first hit was landed from at least this far apart (max_dist), and it needs no more
    Drive, super or stocks than the attacker had (combo_routes drive_before / super_before / stocks_before),
  - its median damage doesn't kill (victim_hp_before; a missed kill is the lethal check's),
  - carry value (alternative) - carry value (route taken) > GAP (300).
The alternative with the biggest gap is reported (kind 'carry'; 'escape' / 'escape + carry' only with ESCAPE on). Route medians on both sides
compare routes, not one execution (a dropped or short combo isn't counted as the route). Oki is not priced (it stays in words).

In the pipeline (T-157 Q4): the ingest step `carry` (store) writes set_stats / game_stats carry_flags (flagged combos) and
carry_rounds (rounds played as a checked character, CHARS: Cammy) for the set's players on a checked character; the routes
are pooled over every stored combo of the character at that time, so `cli.py carry backfill` (fill_all) refreshes every set
against the current pool. Registry (INTERNAL): carry_flags per round of carry_rounds. The Full review writes one finding per
flagged combo (review_findings, through review.folder.full_review).

  py tools\\cli.py carry check --char Cammy [--player NAME|CFN] [--set KEY] [--gap 300] [--any-budget] [--examples N] [--version V]
  py tools\\cli.py carry routes --char Cammy [--starter 2MK]
  py tools\\cli.py carry backfill [--set KEY]
"""
import collections as C
import os
import statistics as S
import sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from corner_time import CORNER_ZONE   # noqa: E402  one corner definition (1.5 units), as round_states pN_cornered
from shotokan import winchance as WC  # noqa: E402
import denjin_charge as DC   # noqa: E402

GAP = 300          # damage: flag only when the carry route is worth this much more (T-155 C3)
MIN_USES = 3       # uses before a route counts as an alternative (combo_efficiency.MIN_USES)
CARRY_MIN = 2.0    # units (1 square): the carry route leaves the victim at least this much closer to the wall
NO_COMBO = ('throw', 'reversal', 'armor')
EDGE = 7.65        # |posX| at the walls (shared_core_analyze.STAGE_EDGE)
STAGE = 2 * EDGE   # wall to wall
CHARS = ('Cammy',)   # characters the pipeline checks (the Cammy library first: T-155 C3, T-157 Q4)
KEY, BASE = 'carry_flags', 'carry_rounds'
ESCAPE = False     # the corner-escape credit (Q2), off until the attacker's end position is recorded (T-166): after a
                   # non-switching combo the attacker has usually left the corner too, so the credit could count twice


def _needs(route):
    import combo_library as CL   # the route's Drive / super, as the library and the lethal check count them
    d, s = CL.needs(route)
    return d, s, CL.route_stocks(route)


def ends_cornered(corner_dist, back_dist_end):
    """The victim cornered at the combo's end: the nearest wall within the zone, and behind the victim when known."""
    if corner_dist is None or corner_dist > CORNER_ZONE:
        return False
    return back_dist_end is None or back_dist_end <= CORNER_ZONE


def geometry(u):
    """One use on the stage (module doc): {'switch', 'carry', 'push', 'att_back', 'room', 'censored'}. carry: how much closer to the
    wall behind the victim at the end the combo left them; push: how far the victim moved along the first hit's push
    direction; att_back: the attacker's distance to the wall behind them at the first hit; room: the victim's distance at the
    first hit to the wall behind them at the end (back_dist_start, or STAGE - back_dist_start after a side switch); censored: the use ended cornered
    (the wall stopped it). None where the stored distances are missing."""
    bs, be, sw = u.get('back_dist_start'), u.get('back_dist_end'), u.get('side_switch')
    ds = u.get('dist_start')
    out = dict(switch=bool(sw), carry=None, push=None, censored=ends_cornered(u.get('corner_dist'), be),
               att_back=round(max(0.0, STAGE - bs - ds), 2) if None not in (bs, ds) else None,
               room=None if bs is None else round(STAGE - bs if sw else bs, 2))
    if None not in (bs, be):
        out['carry'] = round((STAGE - bs - be) if sw else (bs - be), 2)
        out['push'] = -out['carry'] if sw else out['carry']
    return out


def km_median(obs):
    """Kaplan-Meier median of [(value, censored)], censored = at least that value. -> (median, censored): (None, False) for
    no data; (the largest value, True) when more than half are censored before the estimate reaches one half."""
    if not obs:
        return None, False
    xs = sorted(obs, key=lambda o: (o[0], o[1]))   # at a tie, events before censorings (the usual convention)
    s, risk, i, n = 1.0, len(xs), 0, len(xs)
    while i < n:
        v, d, c = xs[i][0], 0, 0
        while i < n and xs[i][0] == v:
            c += bool(xs[i][1]); d += not xs[i][1]; i += 1
        if d:
            s *= 1 - d / risk
            if s <= 0.5 + 1e-12:
                return v, False
        risk -= d + c
    return max(o[0] for o in obs), True


USE_COLS = ('hit_id', 'set_key', 'replay_id', 'game_no', 'round', 'round_timer', 'attacker_id', 'victim_id', 'victim_char',
            'starter', 'hit_kind', 'damage', 'corner_dist', 'route', 'killed', 'back_dist_start', 'back_dist_end', 'carry',
            'dist_start', 'drive_before', 'super_before', 'stocks_before', 'victim_hp_before', 'side_switch')


def uses(con, char):
    """Every combo `char` landed with a route (non-excluded sets): [dict(USE_COLS) + geometry], in played order."""
    q = ("SELECT h.hit_id, h.set_key, h.replay_id, g.game_no, h.round, h.round_timer, h.attacker_id, h.victim_id, h.victim_char, "
         "h.starter, h.hit_kind, h.damage, h.corner_dist, r.route, r.killed, r.back_dist_start, r.back_dist_end, r.carry, "
         "r.dist_start, r.drive_before, r.super_before, r.stocks_before, r.victim_hp_before, r.side_switch "
         "FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key "
         "LEFT JOIN games g ON g.replay_id = h.replay_id "
         "WHERE r.attacker_char = ? AND COALESCE(s.excluded, '') = '' AND COALESCE(r.route, '') LIKE '% > %' "
         f"AND COALESCE(h.hit_kind, '') NOT IN ({','.join('?' * len(NO_COMBO))}) "
         "ORDER BY h.set_key, g.game_no, h.round, h.round_timer DESC, h.hit_id")
    out = []
    for r in con.execute(q, (char,) + NO_COMBO):
        u = dict(zip(USE_COLS, r))
        u['geo'] = geometry(u)
        out.append(u)
    return out


def routes(us):
    """{(starter, hit_kind, route): stats} over the non-killing uses: n, damage (median), switch (half or more of the uses
    swapped sides) and switch_share, carry (Kaplan-Meier median over the uses that agree with switch, wall-reachers
    censored) and carry_censored, push (median), cornered (share), max_dist, drive, super, stocks."""
    g = C.defaultdict(list)
    for u in us:
        if not u['killed'] and u['damage'] is not None:
            g[(u['starter'], u['hit_kind'], u['route'])].append(u)
    out = {}
    for key, xs in g.items():
        geos = [x.get('geo') or geometry(x) for x in xs]
        known = [x['side_switch'] for x in xs if x['side_switch'] is not None]
        share = sum(known) / len(known) if known else 0.0
        sw = share >= 0.5
        agree = [gg for gg in geos if gg['carry'] is not None and gg['switch'] == sw]
        carry, cens = km_median([(gg['carry'], gg['censored']) for gg in agree])
        walled = [gg['room'] for gg in agree if gg['censored'] and gg['room'] is not None]
        pushes = [gg['push'] for gg in agree]
        dists = [x['dist_start'] for x in xs if x['dist_start'] is not None]
        d, s, k = _needs(key[2])
        out[key] = dict(starter=key[0], hit_kind=key[1], route=key[2], n=len(xs), damage=S.median(x['damage'] for x in xs),
                        switch=sw, switch_share=share, carry=carry, carry_censored=cens, reach_max=max(walled) if walled else None,
                        push=S.median(pushes) if pushes else None,
                        cornered=sum(gg['censored'] for gg in geos) / len(xs),
                        max_dist=max(dists) if dists else None, drive=d, super=s, stocks=k)
    return out


def wall_room(rt, back_dist_start):
    """The victim's distance at the first hit to the wall that will be behind them when the route ends."""
    if back_dist_start is None:
        return None
    return STAGE - back_dist_start if rt.get('switch') else back_dist_start


def end_room(rt, back_dist_start):
    """Where the route leaves the victim from this spot: distance to the wall behind them (by its carry), or None."""
    w = wall_room(rt, back_dist_start)
    return None if w is None or rt.get('carry') is None else w - rt['carry']


def reach_state(rt, back_dist_start):
    """True when the route ends with the victim cornered from this spot (back_dist_start at the first hit), by its carry, or,
    for a censored carry (a lower bound: more than half its uses reached the wall), when it was seen reaching the wall from
    this far or farther (reach_max); None for a censored carry from farther out than that (unknown); False otherwise."""
    e = end_room(rt, back_dist_start)
    if e is None:
        return False
    if e <= CORNER_ZONE:
        return True
    if rt.get('carry_censored'):
        rm = rt.get('reach_max')
        return True if rm is not None and wall_room(rt, back_dist_start) <= rm else None
    return False


def reaches_corner(rt, back_dist_start):
    """The route reaches the corner from this spot (reach_state is True)."""
    return reach_state(rt, back_dist_start) is True


def escapes(rt, att_back):
    """The route gets the attacker out of the corner: it swaps sides and the attacker started cornered (att_back = their
    distance to the wall behind them at the first hit). Always False while ESCAPE is off (the default, T-157)."""
    return ESCAPE and bool(rt.get('switch')) and att_back is not None and att_back <= CORNER_ZONE


def carry_value(rt, back_dist_start, cv, att_back=None):
    """Median damage + the corner value when the route reaches the corner from this spot + the corner value again when it
    escapes the attacker's corner."""
    return rt['damage'] + (cv if reaches_corner(rt, back_dist_start) else 0) + (cv if escapes(rt, att_back) else 0)


def _fits(rt, u):
    if rt['max_dist'] is not None and u['dist_start'] is not None and u['dist_start'] > rt['max_dist']:
        return False
    if rt['drive'] > (u['drive_before'] or 0) + 1e-9 or rt['super'] > (u['super_before'] or 0) + 1e-9:
        return False
    if rt['stocks'] and rt['stocks'] > (u['stocks_before'] or 0):
        return False
    return DC.route_fits(rt['route'], u['stocks_before'])   # T-242: not the plain version of a move Ryu's charge changes, as lethal_check.affordable


def _first(route):
    return (route or '').split(' > ')[0]


def _within_budget(alt, mine):
    return alt['drive'] <= mine['drive'] and alt['super'] <= mine['super'] and (alt['stocks'] or 0) <= (mine['stocks'] or 0)


def check(con, char, gap=GAP, player_id=None, weights=None, budget='same', set_key=None, us=None, rts=None):
    """The damage-over-carry check for one character. -> {'char', 'gap', 'corner', 'checked', 'eligible', 'flags': [...],
    'by_player': {player_id: [checked, eligible, flagged]}, 'names'}. checked: non-killing combos with a known spot;
    eligible: of those, started outside the zone and didn't end cornered (the ones that could have taken a carry route).
    set_key: only that set's combos are judged (the routes stay pooled over every use); us / rts: precomputed uses / routes."""
    w = weights or WC.load()
    us = uses(con, char) if us is None else us
    rts = routes(us) if rts is None else rts
    by_starter = C.defaultdict(list)
    for rt in rts.values():
        if rt['n'] >= MIN_USES:
            by_starter[(rt['starter'], rt['hit_kind'])].append(rt)
    names = dict(con.execute('SELECT player_id, name FROM players'))
    cvs = {}
    flags, checked, eligible, byp = [], 0, 0, C.defaultdict(lambda: [0, 0, 0])
    for u in us:
        if u['killed'] or u['back_dist_start'] is None or u['damage'] is None:
            continue
        if player_id is not None and u['attacker_id'] != player_id:
            continue
        if set_key is not None and u['set_key'] != set_key:
            continue
        checked += 1; byp[u['attacker_id']][0] += 1
        if u['back_dist_start'] <= CORNER_ZONE or ends_cornered(u['corner_dist'], u['back_dist_end']):
            continue
        eligible += 1; byp[u['attacker_id']][1] += 1
        mine = rts.get((u['starter'], u['hit_kind'], u['route']))
        if not mine or mine['n'] < MIN_USES:
            continue
        bs = u['back_dist_start']
        ab = (u.get('geo') or geometry(u))['att_back']
        m_reach, m_esc = reach_state(mine, bs) is not False, escapes(mine, ab)   # a route taken that may reach (censored): no flag
        if m_reach and m_esc:
            continue
        vc = u['victim_char']
        if vc not in cvs:
            cvs[vc] = WC.corner_value(vc, weights=w)['damage']
        cv = cvs[vc]
        mine_val = carry_value(mine, bs, cv, ab)
        best = None
        for alt in by_starter.get((u['starter'], u['hit_kind']), []):
            if alt['route'] == u['route'] or alt['damage'] >= mine['damage'] or _first(alt['route']) != _first(u['route']):
                continue
            g_reach = reaches_corner(alt, bs) and not m_reach
            g_esc = escapes(alt, ab) and not m_esc
            if not (g_reach or g_esc):
                continue
            if g_reach and not g_esc:   # a corner the route taken doesn't reach: by a square or more, on measured carries
                em, ea = end_room(mine, bs), end_room(alt, bs)
                if em is None or ea is None or em - ea < CARRY_MIN:
                    continue
            if not _fits(alt, u) or (budget == 'same' and not _within_budget(alt, mine)):
                continue
            if u['victim_hp_before'] is not None and alt['damage'] >= u['victim_hp_before']:
                continue
            g = carry_value(alt, bs, cv, ab) - mine_val
            if g > gap and (best is None or g > best[0]):
                best = (g, alt, 'escape + carry' if g_esc and reaches_corner(alt, bs) else 'escape' if g_esc else 'carry')
        if best:
            byp[u['attacker_id']][2] += 1
            flags.append(dict(use=u, chosen=mine, alt=best[1], gap=round(best[0]), corner=cv, kind=best[2],
                              attacker=names.get(u['attacker_id']) or '?', victim=names.get(u['victim_id']) or '?'))
    return dict(char=char, gap=gap, budget=budget, corner=WC.corner_value(None, weights=w), checked=checked, eligible=eligible, flags=flags,
                by_player=dict(byp), names=names, routes=len(rts), alternatives=sum(len(v) for v in by_starter.values()))


# ---------------------------------------------------------------- the pipeline: set_stats / game_stats carry_flags, carry_rounds

def _games(con, set_key=None):
    q = 'SELECT set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key IS NOT NULL'
    return con.execute(q + (' AND set_key = ?' if set_key else ''), ((set_key,) if set_key else ())).fetchall()


def _rounds(con, set_key=None):
    """{(replay_id, player_id): rounds} from game_stats 'rounds'."""
    q = "SELECT replay_id, player_id, value FROM game_stats WHERE metric = 'rounds'" + (' AND set_key = ? AND replay_id IN (SELECT replay_id FROM games WHERE set_key = ?)' if set_key else '')   # T-245: no table scan
    return {(r, p): v or 0 for r, p, v in con.execute(q, ((set_key, set_key) if set_key else ()))}


def _write(con, games, flags, rounds):
    """carry_flags / carry_rounds for every player on a checked character, per game and per set (0 flags when none);
    rows of these two keys for the games' sets are replaced. -> {(set_key, player_id): flags}."""
    per = C.Counter((f['use']['replay_id'], f['use']['attacker_id']) for f in flags)
    keys = sorted({g[0] for g in games})
    for i in range(0, len(keys), 500):
        part = keys[i:i + 500]
        ph = ','.join('?' * len(part))
        for t in ('set_stats', 'game_stats'):
            by_game = f' AND replay_id IN (SELECT replay_id FROM games WHERE set_key IN ({ph}))' if t == 'game_stats' else ''   # T-245: no table scan
            con.execute(f'DELETE FROM {t} WHERE metric IN (?, ?) AND set_key IN ({ph}){by_game}', (KEY, BASE, *part, *(part if by_game else ())))
    srow, grow = C.Counter(), []
    sr = C.Counter()
    for sk, rid, p1, p2, c1, c2 in games:
        for p, ch in ((p1, c1), (p2, c2)):
            if p is None or ch not in CHARS:
                continue
            n, rd = per.get((rid, p), 0), rounds.get((rid, p), 0)
            srow[(sk, p)] += n; sr[(sk, p)] += rd
            grow += [(sk, rid, p, ch, KEY, n), (sk, rid, p, ch, BASE, rd)]
    con.executemany('INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)',
                    [(sk, p, KEY, n) for (sk, p), n in srow.items()] + [(sk, p, BASE, n) for (sk, p), n in sr.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)', grow)
    return dict(srow)


def set_flags(con, set_key, weights=None):
    """The set's flagged combos (every checked character in it), in played order."""
    chars = sorted({c for g in _games(con, set_key) for c in g[4:] if c in CHARS})
    out = []
    for ch in chars:
        out += check(con, ch, weights=weights, set_key=set_key)['flags']
    return out


def store(con, set_key, weights=None):
    """The ingest step `carry`: {player_id: flagged combos} for the set's players on a checked character."""
    games = _games(con, set_key)
    if not any(c in CHARS for g in games for c in g[4:]):
        return {}
    w = _weights(weights)
    if w is None:
        return {}
    res = _write(con, games, set_flags(con, set_key, w), _rounds(con, set_key))
    return {p: n for (sk, p), n in res.items()}


def fill_all(con, only=None, weights=None):
    """Every set (or the sets whose key starts with `only`), the routes pooled once per character. -> (sets, flags)."""
    games = [g for g in _games(con) if not only or g[0].startswith(only)]
    w = _weights(weights)
    flags = []
    for ch in CHARS:
        if w is None:
            break
        us = uses(con, ch)
        rts = routes(us)
        keys = {g[0] for g in games}
        flags += [f for f in check(con, ch, weights=w, us=us, rts=rts)['flags'] if f['use']['set_key'] in keys]
    _write(con, games, flags, _rounds(con))
    return len({g[0] for g in games}), len(flags)


def _weights(weights):
    """The win-chance weights (None when the weights file has no fit yet: the step then writes nothing)."""
    if weights is not None:
        return weights
    try:
        return WC.load()
    except (FileNotFoundError, KeyError, ValueError):
        return None


# ---------------------------------------------------------------- text

def _sq(units):
    return f'{units / 2:.1f}' if units is not None else '?'


def stamp(u):
    """G1 R2 @77 (the review timestamp)."""
    return f"G{u.get('game_no') or '?'} R{u['round']} @{u['round_timer']}"


def flag_text(f):
    u, a, m = f['use'], f['alt'], f['chosen']
    return (f"{u['set_key']} {stamp(u)}  {f['attacker']} vs {f['victim']} ({u['victim_char']}), "
            f"{u['starter']} {u['hit_kind']}, {_sq(u['back_dist_start'])} sq from the wall behind the victim"
            + (f", {f['attacker']}'s back {_sq(u['geo']['att_back'])} sq from the wall" if f.get('kind', '').startswith('escape') else '') + f" [{f.get('kind', 'carry')}]:\n"
            f"      took   {u['route']}  ({u['damage']:,} here; route median {m['damage']:,.0f}, carry {_sq(m['carry'])} sq, n={m['n']})\n"
            f"      carry  {a['route']}  (median {a['damage']:,.0f}; carry {_sq(a['carry'])} sq{', swaps sides' if a.get('switch') else ''}, "
            f"n={a['n']}, Drive {a['drive']}, super {a['super']})  gap +{f['gap']:,}")


def review_line(f, names=None):
    """One Full review finding's text for a flagged combo: the timestamp, the players by name, distances in squares."""
    u, a, m = f['use'], f['alt'], f['chosen']
    nm = names or {}
    att = nm.get(u['attacker_id']) or f['attacker']
    vic = nm.get(u['victim_id']) or f['victim']
    gain = {'carry': 'reaches the corner from there',
            'escape': f"swaps sides, so {att} gets out of the corner",
            'escape + carry': f"swaps sides and reaches the corner: {att} gets out of the corner and {vic} ends up in it"}[f.get('kind', 'carry')]
    where = f"{_sq(u['back_dist_start'])} squares from the wall behind {vic}"
    if f.get('kind', 'carry').startswith('escape'):
        where = f"with {att}'s back {_sq(u['geo']['att_back'])} squares from the wall"
    worth = a['damage'] + f['corner'] * (2 if f.get('kind') == 'escape + carry' else 1)
    return (f"{stamp(u)}: {att} landed {u['starter']} ({u['hit_kind']}) on {vic} {where} and took {u['route']} "
            f"({u['damage']:,} damage; the route's median {m['damage']:,.0f}). {a['route']} {gain}: median {a['damage']:,.0f} "
            f"+ {f['corner']:,} per corner = about {worth:,.0f}, {f['gap']:,} more than the route taken "
            f"(seen {a['n']} times, Drive {a['drive']:g}). Likely; oki not priced.")


def review_findings(con, set_key, names=None, weights=None):
    """The Full review findings for a set (one per flagged combo of a checked character, in played order), ids Set 1-CC<n>
    (their own series, so they never clash with the reviewer's Set 1-F<n>). names: {player_id: name in the captures}."""
    w = _weights(weights)
    try:
        fl = set_flags(con, set_key, w) if w is not None else []
    except Exception:   # a review never fails on the carry check; the findings are left out
        return []
    nm = names or {}
    return [dict(finding_id=f'Set 1-CC{i}', set_id='Set 1', skill='sf6-drive-efficiency', category='Corner carry',
                 applies_to=nm.get(f['use']['attacker_id']) or f['attacker'], confidence='Medium', finding=review_line(f, nm),
                 evidence='combo_routes, hits (carry check, T-157)')
            for i, f in enumerate(fl, 1)]


def check_text(res, examples=10):
    cv = res['corner']
    L = [f"damage-over-carry check, {res['char']} (T-155 / T-157; read-only): corner value {cv['damage']:,} damage at 10,000 "
         f"({100 * cv['frac']:.1f}% health, weights v{cv['version']}, @{cv['timer']}); flagged when the carry route is worth "
         f"{res['gap']}+ more ({'same Drive / super / stocks or less' if res.get('budget') == 'same' else 'any budget the attacker had'})",
         f"  {res['routes']} routes, {res['alternatives']} with {MIN_USES}+ uses (the alternatives)",
         f"  {res['checked']:,} non-killing combos; {res['eligible']:,} started outside the corner and didn't end cornered; "
         f"flagged {len(res['flags'])} ({100 * len(res['flags']) / max(1, res['eligible']):.1f}% of those)"]
    kinds = C.Counter(f.get('kind', 'carry') for f in res['flags'])
    if kinds:
        L.append('  by kind: ' + ', '.join(f'{k} {n}' for k, n in kinds.most_common()))
    top = sorted(res['by_player'].items(), key=lambda kv: -kv[1][1])[:12]
    if top:
        L.append('  by player (combos, could carry, flagged):')
        for pid, (c, e, f) in top:
            L.append(f"    {res['names'].get(pid) or pid}: {c}, {e}, {f}" + (f" ({100 * f / e:.1f}%)" if e else ''))
    pairs = C.Counter((f['use']['starter'], f['use']['route'], f['alt']['route']) for f in res['flags'])
    if pairs:
        L.append('  most common choices flagged (starter: took -> carry):')
        for (st, took, alt), n in pairs.most_common(8):
            L.append(f'    {n:>3}  {st}: {took}  ->  {alt}')
    if examples and res['flags']:
        L.append(f'  examples (biggest gaps, up to {examples}):')
        for f in sorted(res['flags'], key=lambda f: -f['gap'])[:examples]:
            L.append('    ' + flag_text(f))
    return '\n'.join(L)


def routes_text(con, char, starter=None, weights=None):
    """The route comparison for one character: per starter and starter type, routes with MIN_USES+ uses by median damage,
    with carry (against the wall behind the victim at the end; '+' = a lower bound, most uses reached the wall), whether it
    swaps sides, how often it ended cornered, and the carry value from 3 / 5 / 7 squares out (back_dist 6 / 10 / 14 units)."""
    w = weights or WC.load()
    cv = WC.corner_value(None, weights=w)['damage']
    rts = [r for r in routes(uses(con, char)).values() if r['n'] >= MIN_USES and (starter is None or r['starter'] == starter)]
    L = [f"{char}: routes with {MIN_USES}+ uses; carry value = median damage + {cv:,} (corner) when the route reaches the corner "
         f"from that spot (T-155; carry against the wall behind the victim at the end, T-157)"]
    cur = None
    for r in sorted(rts, key=lambda r: (r['starter'] or '', r['hit_kind'] or '', -r['damage'])):
        if (r['starter'], r['hit_kind']) != cur:
            cur = (r['starter'], r['hit_kind'])
            L.append(f"  {r['starter']} ({r['hit_kind']}):  {'dmg':>5} {'carry':>7} {'swap':>4} {'cornered':>8}   value from 3 / 5 / 7 sq")
        vals = ' / '.join(f"{carry_value(r, d, cv):,.0f}" for d in (6, 10, 14))
        c = _sq(r['carry']) + ('+' if r.get('carry_censored') else '')
        L.append(f"    {r['route'][:70]:<70} {r['damage']:>5,.0f} {c:>6}sq {100 * r['switch_share']:>3.0f}% {100 * r['cornered']:>7.0f}%   {vals}  n={r['n']}")
    return '\n'.join(L)
