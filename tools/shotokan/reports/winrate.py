"""Report data section `win_vs_expected` (2026-12-16, the throw-aversion report; shotokan-coaching): actual win rate against
the MR-expected win rate, binned by any registry metric.

Each player-set (one player's side of one set) gets the metric's value from its own stored counters (a rate is
100 x num / den of that set, a count num / rounds; a set whose denominator is 0 has no value and is left out) and falls
into a bin. Per bin: player-sets, rounds, won (the player won the set), MR expected (the mean of
1 / (1 + 10 ^ ((opp_mr - mr) / 400)) from both players' MR at the set's start) and won - expected in points with a 95%
range (1.96 x sqrt(sum p (1 - p)) / n, the binomial spread around the expected wins). Optional extra columns are registry
metrics pooled over the bin's player-sets (counts per round, rates pooled), never a mean of per-set values.

Player-sets: decided (a set winner), not excluded, both MRs known (> 0), stored counters present, min_rounds+ rounds
(default 4), and in the group when one is given (any comparison group of sections.select: a preset or a dict).

  ["section", "win_vs_expected", {"stat": KEY, "edges": [5, 10, 15, 20, 30], "zero": true, "group": {...} | null,
                                   "min_rounds": 4, "label": "first column header", "rounds": true,
                                   "extra": [KEY | [KEY, "header"], ...], "note": true}]
  edges  cut points: bins (below e1), [e1, e2), ..., [ek and up); with "zero" an exact-0 bin comes first and the first
         bin is (0, e1). Labels: "0", "0-5%", "5-10%", ..., "30%+" (the % only for rates and shares).
"""
import math

from .. import metrics as M
from . import sections as SX


def _expected(mr, omr):
    return 1 / (1 + 10 ** ((omr - mr) / 400))


def _sides(ctx):
    """[(set_key, player_id, won, mr, opp_mr)] for decided, non-excluded sets with both MRs, both sides; cached."""
    if 'wve_sides' not in ctx:
        out = []
        for k, f, o, fm, om, w in ctx['con'].execute(
                """SELECT set_key, focus_player_id, opp_player_id, focus_mr_start, opp_mr_start, winner_player_id FROM sets
                   WHERE winner_player_id IS NOT NULL AND coalesce(excluded, '') = ''"""):
            if (fm or 0) > 0 and (om or 0) > 0:
                out += [(k, f, int(w == f), fm, om), (k, o, int(w == o), om, fm)]
        ctx['wve_sides'] = out
    return ctx['wve_sides']


def _num(x):
    return f'{x:g}'


def _labels(edges, zero, unit):
    labs = ['0'] if zero else []
    labs.append(f'0-{_num(edges[0])}{unit}' if zero else f'under {_num(edges[0])}{unit}')
    labs += [f'{_num(a)}-{_num(b)}{unit}' for a, b in zip(edges, edges[1:])]
    labs.append(f'{_num(edges[-1])}{unit}+')
    return labs


def _bin(v, edges, zero):
    """Index of v's bin (see the module doc)."""
    if zero:
        if v == 0: return 0
        off = 1
    else:
        off = 0
    for i, e in enumerate(edges):
        if v < e: return off + i
    return off + len(edges)


def rows(ctx, stat, group=None, min_rounds=4):
    """[(stats dict, won, expected, value)] for every player-set in scope that has a value for the metric."""
    m = M.get(stat); st = SX._stats(ctx)
    keep = None if group is None else set(SX.select(ctx, group))
    out = []
    for k, p, won, mr, omr in _sides(ctx):
        s = st.get((k, p))
        if not s or (s.get('rounds') or 0) < min_rounds: continue
        if keep is not None and (k, p) not in keep: continue
        v = M.compute(m, M.pooled([s]))
        if v is None: continue
        out.append((s, won, _expected(mr, omr), v))
    return out


def table(ctx, stat, edges, zero=False, group=None, min_rounds=4, label=None, rounds=True, extra=(), note=True):
    m = M.get(stat); unit = '%' if m.kind in ('rate', 'share') else ''
    labs = _labels(list(edges), zero, unit)
    bins = [[] for _ in labs]
    for r in rows(ctx, stat, group, min_rounds):
        bins[_bin(r[3], list(edges), zero)].append(r)
    ex = [(x, None) if isinstance(x, str) else (x[0], x[1]) for x in (extra or ())]
    ex = [(M.get(k), h) for k, h in ex]
    head = [label or m.label.replace(' (%)', ''), 'Player-sets'] + (['Rounds'] if rounds else []) + ['Won', 'MR expected', 'Won - expected'] + \
           [h or (xm.label + (' / round' if xm.kind == 'count' and (xm.per or 'round') == 'round' else '')) for xm, h in ex]
    body = []
    for lab, b in zip(labs, bins):
        if not b: continue
        n = len(b); w = sum(r[1] for r in b) / n; e = sum(r[2] for r in b) / n
        se = math.sqrt(sum(r[2] * (1 - r[2]) for r in b)) / n
        row = [lab, f'{n:,}'] + ([f"{sum(r[0].get('rounds') or 0 for r in b):,.0f}"] if rounds else []) + \
              [f'{100 * w:.0f}%', f'{100 * e:.0f}%', f'{100 * (w - e):+.1f} (±{196 * se:.1f})']
        T = M.pooled([r[0] for r in b])
        for xm, _ in ex:
            v = M.compute(xm, T)
            row.append('-' if v is None else f'{v:.2f}' if xm.kind == 'count' else SX.fmt(xm, v))
        body.append(row)
    out = [['table', head, body]]
    if note:
        total = sum(len(b) for b in bins)
        who = '' if group is None else f" ({SX.label(ctx, group)})"
        out.append(['note', f"{total:,} player-sets{who}: decided, not excluded, both MRs known, {min_rounds}+ rounds. "
                            f"Binned by {m.label.replace(' (%)', '')} in each set. MR expected = 1 / (1 + 10^((opponent MR - MR) / 400)) "
                            f"at the set's start. Won - expected in points, with a 95% range."])
    return out


SECTIONS = {
    'win_vs_expected': lambda ctx, **a: table(ctx, **a),
}
