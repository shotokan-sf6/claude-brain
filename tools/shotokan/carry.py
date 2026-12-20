"""Corner carry priced in damage, and the damage-over-carry route check (T-155 C3, shog 2026-12-19; read-only on sf6.db).

A combo that ends with the victim cornered is worth its damage plus the corner value (winchance.corner_value: the cornered
coefficient over the health slope at @50, in the cornered character's max health; 742 damage at 10,000 with weights v2).
Cornered at the combo's end is the win-chance model's own definition (corner_time.CORNER_ZONE, 1.5 units = 0.75 squares):
hits.corner_dist (the victim's distance to the nearest wall) within the zone, with that wall behind the victim
(combo_routes.back_dist_end within the zone too, so the attacker is on the inner side).

Route comparison (`routes`): a character's combos grouped by starter, starter type (hits.hit_kind) and route; kills, throws,
reversals and armor hits left out (a kill is worth the round: lethal_check.py). Per route: uses, median damage, carry (the
median carry of the uses that didn't reach the wall, so a wall doesn't shorten it; all uses when fewer than 2 did), how
often it ended cornered, the farthest first-hit distance it was landed from, and the Drive / super / stocks it needs
(combo_library.needs / route_stocks). `carry_value(route, back_dist_start, cv)`: median damage + the corner value when
back_dist_start - carry <= the zone (the route reaches the corner from that spot).

The check (`check`): "took the damage route when the carry route from the same starter was worth more". For each combo that
started outside the corner zone and didn't end cornered (and didn't kill), the routes from the same starter and starter
type that would reach the corner from the same spot are the carry alternatives. One is flagged when:
  - both routes were seen MIN_USES+ times (a route seen once or twice is often a dropped combo, not a choice); the
    alternative opens with the same step as the chosen route (the starter label can differ from
    the route's first step), and the chosen route deals more median damage (the chosen one is the damage route),
  - the chosen route doesn't reach the corner from that spot (by its own carry), and the alternative carries at least
    CARRY_MIN (1 square) farther (so a few tenths of a square either side of the zone's edge can't decide 742 damage),
  - budget 'same' (the default): the alternative spends no more Drive, super or stocks than the chosen route (the corner is
    priced, Drive and super aren't: a route that buys the corner with more Drive is a spend question, sf6-drive-efficiency
    section 3); budget 'any' drops that,
  - the alternative fits the moment: its first hit was landed from at least this far apart (max_dist), and it needs no more
    Drive, super or stocks than the attacker had (combo_routes drive_before / super_before / stocks_before),
  - its median damage doesn't kill (victim_hp_before; a missed kill is the lethal check's),
  - carry value - the chosen route's median damage > GAP (300, shog's C3).
The alternative with the biggest gap is reported. Route medians on both sides compare routes, not one execution (a dropped
or short combo isn't counted as the route). Not in reviews until shog has seen the result (C3).

  py tools\\cli.py carry check --char Cammy [--player NAME|CFN] [--gap 300] [--any-budget] [--examples N] [--version V]
  py tools\\cli.py carry routes --char Cammy [--starter 2MK]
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

GAP = 300          # damage: flag only when the carry route is worth this much more (shog, C3)
MIN_USES = 3       # uses before a route counts as an alternative (combo_efficiency.MIN_USES)
CARRY_MIN = 2.0    # units (1 square): the carry route carries at least this much farther than the damage route
NO_COMBO = ('throw', 'reversal', 'armor')


def _needs(route):
    import combo_library as CL   # the route's Drive / super, as the library and the lethal check count them
    d, s = CL.needs(route)
    return d, s, CL.route_stocks(route)


def ends_cornered(corner_dist, back_dist_end):
    """The victim cornered at the combo's end: the nearest wall within the zone, and behind the victim when known."""
    if corner_dist is None or corner_dist > CORNER_ZONE:
        return False
    return back_dist_end is None or back_dist_end <= CORNER_ZONE


USE_COLS = ('hit_id', 'set_key', 'replay_id', 'game_no', 'round', 'round_timer', 'attacker_id', 'victim_id', 'victim_char',
            'starter', 'hit_kind', 'damage', 'corner_dist', 'route', 'killed', 'back_dist_start', 'back_dist_end', 'carry',
            'dist_start', 'drive_before', 'super_before', 'stocks_before', 'victim_hp_before')


def uses(con, char):
    """Every combo `char` landed with a route (non-excluded sets): [dict(USE_COLS)], in played order."""
    q = ("SELECT h.hit_id, h.set_key, h.replay_id, g.game_no, h.round, h.round_timer, h.attacker_id, h.victim_id, h.victim_char, "
         "h.starter, h.hit_kind, h.damage, h.corner_dist, r.route, r.killed, r.back_dist_start, r.back_dist_end, r.carry, "
         "r.dist_start, r.drive_before, r.super_before, r.stocks_before, r.victim_hp_before "
         "FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key "
         "LEFT JOIN games g ON g.replay_id = h.replay_id "
         "WHERE r.attacker_char = ? AND COALESCE(s.excluded, '') = '' AND COALESCE(r.route, '') LIKE '% > %' "
         f"AND COALESCE(h.hit_kind, '') NOT IN ({','.join('?' * len(NO_COMBO))}) "
         "ORDER BY h.set_key, g.game_no, h.round, h.round_timer DESC, h.hit_id")
    return [dict(zip(USE_COLS, r)) for r in con.execute(q, (char,) + NO_COMBO)]


def routes(us):
    """{(starter, hit_kind, route): stats} over the non-killing uses: n, damage (median), carry, cornered (share),
    max_dist, drive, super, stocks."""
    g = C.defaultdict(list)
    for u in us:
        if not u['killed'] and u['damage'] is not None:
            g[(u['starter'], u['hit_kind'], u['route'])].append(u)
    out = {}
    for key, xs in g.items():
        free = [x['carry'] for x in xs if x['carry'] is not None and not ends_cornered(x['corner_dist'], x['back_dist_end'])]
        allc = [x['carry'] for x in xs if x['carry'] is not None]
        carry = S.median(free) if len(free) >= 2 else (S.median(allc) if allc else None)
        dists = [x['dist_start'] for x in xs if x['dist_start'] is not None]
        d, s, k = _needs(key[2])
        out[key] = dict(starter=key[0], hit_kind=key[1], route=key[2], n=len(xs), damage=S.median(x['damage'] for x in xs),
                        carry=carry, cornered=sum(ends_cornered(x['corner_dist'], x['back_dist_end']) for x in xs) / len(xs),
                        max_dist=max(dists) if dists else None, drive=d, super=s, stocks=k)
    return out


def reaches_corner(rt, back_dist_start):
    """The route ends with the victim cornered from this spot (wall-behind distance at the first hit), by its median carry."""
    if rt.get('carry') is None or back_dist_start is None:
        return False
    return back_dist_start - rt['carry'] <= CORNER_ZONE


def carry_value(rt, back_dist_start, cv):
    """Median damage + the corner value (damage) when the route reaches the corner from this spot."""
    return rt['damage'] + (cv if reaches_corner(rt, back_dist_start) else 0)


def _fits(rt, u):
    if rt['max_dist'] is not None and u['dist_start'] is not None and u['dist_start'] > rt['max_dist']:
        return False
    if rt['drive'] > (u['drive_before'] or 0) + 1e-9 or rt['super'] > (u['super_before'] or 0) + 1e-9:
        return False
    if rt['stocks'] and rt['stocks'] > (u['stocks_before'] or 0):
        return False
    return True


def _first(route):
    return (route or '').split(' > ')[0]


def _within_budget(alt, mine):
    return alt['drive'] <= mine['drive'] and alt['super'] <= mine['super'] and (alt['stocks'] or 0) <= (mine['stocks'] or 0)


def check(con, char, gap=GAP, player_id=None, weights=None, budget='same'):
    """The damage-over-carry check for one character. -> {'char', 'gap', 'corner', 'checked', 'eligible', 'flags': [...],
    'by_player': {player_id: [checked, eligible, flagged]}, 'names'}. checked: non-killing combos with a known spot;
    eligible: of those, started outside the zone and didn't end cornered (the ones that could have taken a carry route)."""
    w = weights or WC.load()
    us = uses(con, char)
    rts = routes(us)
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
        checked += 1; byp[u['attacker_id']][0] += 1
        if u['back_dist_start'] <= CORNER_ZONE or ends_cornered(u['corner_dist'], u['back_dist_end']):
            continue
        eligible += 1; byp[u['attacker_id']][1] += 1
        mine = rts.get((u['starter'], u['hit_kind'], u['route']))
        if not mine or mine['n'] < MIN_USES or reaches_corner(mine, u['back_dist_start']):
            continue
        vc = u['victim_char']
        if vc not in cvs:
            cvs[vc] = WC.corner_value(vc, weights=w)['damage']
        cv = cvs[vc]
        best = None
        for alt in by_starter.get((u['starter'], u['hit_kind']), []):
            if alt['route'] == u['route'] or alt['damage'] >= mine['damage'] or not reaches_corner(alt, u['back_dist_start']):
                continue
            if _first(alt['route']) != _first(u['route']) or mine['carry'] is None or alt['carry'] < mine['carry'] + CARRY_MIN:
                continue
            if not _fits(alt, u) or (budget == 'same' and not _within_budget(alt, mine)):
                continue
            if u['victim_hp_before'] is not None and alt['damage'] >= u['victim_hp_before']:
                continue
            g = carry_value(alt, u['back_dist_start'], cv) - mine['damage']
            if g > gap and (best is None or g > best[0]):
                best = (g, alt)
        if best:
            byp[u['attacker_id']][2] += 1
            flags.append(dict(use=u, chosen=mine, alt=best[1], gap=round(best[0]), corner=cv,
                              attacker=names.get(u['attacker_id']) or '?', victim=names.get(u['victim_id']) or '?'))
    return dict(char=char, gap=gap, budget=budget, corner=WC.corner_value(None, weights=w), checked=checked, eligible=eligible, flags=flags,
                by_player=dict(byp), names=names, routes=len(rts), alternatives=sum(len(v) for v in by_starter.values()))


# ---------------------------------------------------------------- text

def _sq(units):
    return f'{units / 2:.1f}' if units is not None else '?'


def flag_text(f):
    u, a, m = f['use'], f['alt'], f['chosen']
    return (f"{u['set_key']} G{u['game_no']} R{u['round']} @{u['round_timer']}  {f['attacker']} vs {f['victim']} ({u['victim_char']}), "
            f"{u['starter']} {u['hit_kind']}, {_sq(u['back_dist_start'])} sq from the wall:\n"
            f"      took   {u['route']}  ({u['damage']:,} here; route median {m['damage']:,.0f}, carry {_sq(m['carry'])} sq, n={m['n']})\n"
            f"      carry  {a['route']}  (median {a['damage']:,.0f} + corner {f['corner']:,} = {a['damage'] + f['corner']:,.0f}; "
            f"carry {_sq(a['carry'])} sq, n={a['n']}, Drive {a['drive']}, super {a['super']})  gap +{f['gap']:,}")


def check_text(res, examples=10):
    cv = res['corner']
    L = [f"damage-over-carry check, {res['char']} (T-155; read-only): corner value {cv['damage']:,} damage at 10,000 "
         f"({100 * cv['frac']:.1f}% health, weights v{cv['version']}, @{cv['timer']}); flagged when the carry route is worth "
         f"{res['gap']}+ more ({'same Drive / super / stocks or less' if res.get('budget') == 'same' else 'any budget the attacker had'})",
         f"  {res['routes']} routes, {res['alternatives']} with {MIN_USES}+ uses (the alternatives)",
         f"  {res['checked']:,} non-killing combos; {res['eligible']:,} started outside the corner and didn't end cornered; "
         f"flagged {len(res['flags'])} ({100 * len(res['flags']) / max(1, res['eligible']):.1f}% of those)"]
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
    with carry, how often they ended cornered, and the carry value from 3 / 5 / 8 squares out (back_dist 6 / 10 / 16 units)."""
    w = weights or WC.load()
    cv = WC.corner_value(None, weights=w)['damage']
    rts = [r for r in routes(uses(con, char)).values() if r['n'] >= MIN_USES and (starter is None or r['starter'] == starter)]
    L = [f"{char}: routes with {MIN_USES}+ uses; carry value = median damage + {cv:,} (corner) when the route reaches the corner "
         f"from that spot (T-155)"]
    cur = None
    for r in sorted(rts, key=lambda r: (r['starter'] or '', r['hit_kind'] or '', -r['damage'])):
        if (r['starter'], r['hit_kind']) != cur:
            cur = (r['starter'], r['hit_kind'])
            L.append(f"  {r['starter']} ({r['hit_kind']}):  {'dmg':>5} {'carry':>6} {'cornered':>8}   value from 3 / 5 / 8 sq")
        vals = ' / '.join(f"{carry_value(r, d, cv):,.0f}" for d in (6, 10, 16))
        L.append(f"    {r['route'][:70]:<70} {r['damage']:>5,.0f} {_sq(r['carry']):>5}sq {100 * r['cornered']:>7.0f}%   {vals}  n={r['n']}")
    return '\n'.join(L)
