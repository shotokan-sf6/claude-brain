"""Mai's flame stocks (Homura) from the capture's action IDs (2026-12-01).

The game keeps no stock counter that REFramework can read (work/stock_probe.lua v1-v8 searched cPlayer, cTeam, the action
engine and gBattle 3 levels deep), but powered-up specials have their own action IDs. In 333 Mai captures these IDs never
appeared before an SA1 in the same round. Rules (confirmed in game, 2026-12-01):
  - SA1 (action 1200, or 1204 when she already has stocks) sets the stocks to 5, on hit or whiff. A blocked SA1, or one
    that gets counter-hit / punished (Mai hit during it), gives none. A second SA1 resets to 5.
  - Every powered special costs exactly 1 stock.
  - Stocks don't carry between rounds.
The OD fan passes through 950 for one frame and the generic OD start 956 before the powered 958; that's one move.
Checked on the captures: with these rules no round uses more than 5 powered specials after an SA1.
"""

POWERED_GROUPS = {
    'fan': {950, 951, 952, 953, 954, 955, 957, 958},
    'ryuuenbu': {1031, 1032, 1033, 1034},
    'ryuuenjin': {1057, 1059, 1061},
    '8PP': {1070, 1072, 1074},
    '236K': {1020},
}
GROUP_OF = {a: g for g, s in POWERED_GROUPS.items() for a in s}
POWERED = set(GROUP_OF)
CONTINUE = {956: 'fan'}   # generic OD fan start: part of the same fan, never a new use
SA1 = {1200, 1204}
MAX_STOCKS = 5


def is_mai(char):
    return (char or '').strip().lower() == 'mai'


def timeline(frames, side, op):
    """Stock count for `side` at every frame (list aligned with frames). Stocks are granted when the SA1 action ends."""
    out = [0] * len(frames)
    stocks, rnd, last, last_group, sa = 0, None, None, None, None
    for j, f in enumerate(frames):
        if f.get('round') != rnd:
            stocks, rnd, last, last_group, sa = 0, f.get('round'), None, None, None
        me, o = f.get(side) or {}, f.get(op) or {}
        a = me.get('action_id')
        if sa is not None:   # an SA1 resolving
            b = o.get('blockstun') or 0
            if b > sa['pb']: sa['blocked'] = True
            sa['pb'] = b
            if me.get('act_st_name') == 'DAMAGE': sa['hit'] = True
            if a not in SA1:
                if not sa['blocked'] and not sa['hit']: stocks = MAX_STOCKS
                sa = None
        if a != last:
            if a in SA1 and last not in SA1:
                sa = dict(blocked=False, hit=False, pb=o.get('blockstun') or 0)
            elif a in POWERED:
                g = GROUP_OF[a]
                if g != last_group and stocks > 0: stocks -= 1
                last_group = g
            elif a in CONTINUE:
                last_group = CONTINUE[a]
            else:
                last_group = None
            last = a
        out[j] = stocks
    return out
