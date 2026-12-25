"""Mai's flame stocks (Homura) from the capture's action IDs (2026-12-01).

The game keeps no stock counter that REFramework can read (work/stock_probe.lua v1-v8 searched cPlayer, cTeam, the action
engine and gBattle 3 levels deep), but powered-up specials have their own action IDs. In 333 Mai captures these IDs never
appeared before an SA1 in the same round. Rules (confirmed in game, 2026-12-01):
  - SA1 (action 1200, or 1204 when she already has stocks) sets the stocks to 5, on hit or whiff. A blocked SA1, or one
    that gets counter-hit / punished (Mai hit during it), gives none. A second SA1 resets to 5.
  - Every powered special costs exactly 1 stock.
  - Stocks don't carry between rounds.
The OD fan passes through 950 for one frame and the generic OD start 956 before the powered 958; that's one move.
Powered Ryuuenjin starts mirror the plain ones (1047-1051 > 1057-1061), powered Shinobi Bachi is 1018-1021 (plain
1024-1028); 1056 > 1058 / 1060 is a plain Ryuuenjin. Checked on the captures: with these rules no round uses more than 5 powered specials after an SA1.
"""

POWERED_GROUPS = {
    'fan': {950, 951, 952, 953, 954, 955, 957, 958},
    'ryuuenbu': {1031, 1032, 1033, 1034},
    'ryuuenjin': {1057, 1058, 1059, 1060, 1061},
    'Musasabi no Mai': {1070, 1072, 1074},
    '236K': {1018, 1019, 1020, 1021},
}
GROUP_OF = {a: g for g, s in POWERED_GROUPS.items() for a in s}
POWERED = set(GROUP_OF)
CONTINUE = {956: 'fan'}   # generic OD fan start: part of the same fan, never a new use
PLAIN_AFTER = {1056: {1058, 1060}}   # 1056 > 1058 / 1060 is a plain Ryuuenjin (seen in rounds with no SA1), not a powered one
SA1 = {1200, 1204}
MAX_STOCKS = 5


def is_powered(a, prev, state=None):
    """True when action `a` (entered from action `prev`) is a powered special.
    `state` is the frame's act_st_name: real uses are always SPECIAL; the same IDs show up as HOLD
    when Mai is the victim of a grab (e.g. 1018-1021, 1057-1061 while the opponent is in CATCH)."""
    if state is not None and state != 'SPECIAL': return False
    return a in POWERED and a not in PLAIN_AFTER.get(prev, ())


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
            elif is_powered(a, last, me.get('act_st_name')):
                g = GROUP_OF[a]
                if g != last_group and stocks > 0: stocks -= 1
                last_group = g
            elif a in CONTINUE:
                pass   # the generic OD fan start: keeps the group, so 950 > 956 > 958 is one fan but 956 > 958 alone is a new one
            else:
                last_group = None
            last = a
        out[j] = stocks
    return out
