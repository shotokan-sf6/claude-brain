"""Coaching data sections for the mr-band report format (2026-12-12): neutral buttons by distance, oki choices, a player's
hardest matchups and a matchup against higher-MR games. Each returns report blocks; `report evidence` prints them as text.

All groups go through sections.select (the same comparison-group dicts as every report column), so a section's numbers
match the report's tables. Distances are in training-room squares (capture units / 2).

Press outcomes (press_outcomes.outcome): landed = clean hit, counter hit, punish counter, throw, reversal, whiff punished;
got hit = every 'got ...' outcome; the rest is blocked, parried or whiffed. Net = damage dealt minus taken in the exchange.
"""
import collections as C

from .. import metrics as M
from .. import chars as CHARS
from . import sections as S

LANDED = {'clean hit', 'counter hit', 'punish counter', 'throw', 'reversal', 'whiff punished'}
DIST_BANDS = [(0, .75, 'Under 0.75'), (.75, 1.25, '0.75-1.25'), (1.25, 1.75, '1.25-1.75'), (1.75, 99, '1.75 or more')]


def _subject(ctx, who):
    """The subject's group: an explicit group, else the report's first column when it's a dict, else 'player'."""
    if who: return who
    cols = ctx.get('columns') or []
    return cols[0] if cols and isinstance(cols[0], dict) else 'player'


def _cname(c):
    return S.CHAR_NAME.get(c, c)


def _rounds(ctx, pairs):
    st = S._stats(ctx)
    return sum(st.get(x, {}).get('rounds', 0) for x in pairs)


def _presses(ctx, pairs, where):
    con = ctx['con']; out = []
    for k, p in pairs:
        out += con.execute(f"select move, dist, outcome, damage, opp from press_outcomes where set_key=? and player_id=? and {where}", (k, p)).fetchall()
    return out


def _rate(L, f):
    return f'{100 * sum(1 for x in L if f(x)) / len(L):.0f}%' if L else '-'


def _landed(o): return (o or '') in LANDED
def _got(o): return (o or '').startswith('got')


def _net(L):
    return f'{sum(x[3] or 0 for x in L) / len(L):+,.0f}' if L else '-'


def same_char_groups(ctx, target=None):
    """Default comparison groups for neutral / oki: the report's character by MR (non-notable) and its notables."""
    g = [{'label': 'notable', 'char': '@', 'notable': True, 'exclude_subject': True}]
    bands = [(1401, 1600), (1601, 1800), (1801, None)]
    out = [{'label': f'{lo:,}-{hi:,}' if hi else f'{lo - 1:,}+', 'char': '@', 'mr_min': lo, 'mr_max': hi, 'notable': False, 'exclude_subject': True}
           for lo, hi in bands]
    for d in out:
        if d['mr_max'] is None: d.pop('mr_max')
    return out + g


def _pname(ctx, ps):
    """Display name(s) for a group's 'player' value (id, name, CFN ID or a list): the subject's name for the subject."""
    out = []
    for p in (ps if isinstance(ps, list) else [ps]):
        i = p if isinstance(p, int) else S.player_id(ctx, p)
        if i == ctx.get('player_id') and ctx.get('name'): out.append(ctx['name']); continue
        r = ctx['con'].execute('select name from players where player_id=?', (i,)).fetchone()
        out.append(r[0] if r and r[0] else str(p))
    return ', '.join(out)


def _gbase(ctx, g):
    """A column's name: its own label when given ('@' character groups get the character's name in front), else the
    column's own player; presets as sections.label. T-142: player columns used to read the report subject's name."""
    if g == 'player': return ctx.get('name') or 'Player'
    if isinstance(g, dict) and g.get('player') is not None: return g.get('label') or _pname(ctx, g['player'])
    if isinstance(g, dict) and g.get('char') == '@': return f"{_cname(ctx.get('char'))} {g.get('label')}"
    return S.label(ctx, g)


def _glabel(ctx, g, pairs):
    return f"{_gbase(ctx, g)} ({len({p for _, p in pairs})} pl., {_rounds(ctx, pairs):,.0f} rd)"


def neutral(ctx, who=None, groups=None, top=8, min_rounds=20):
    """Neutral presses by distance (share and net per press) and the subject's top buttons next to each group's rate."""
    subj = _subject(ctx, who); groups = groups or same_char_groups(ctx)
    G = [(subj, S.select(ctx, subj))] + [(g, S.select(ctx, g)) for g in groups]
    G = [G[0]] + [x for x in G[1:] if _rounds(ctx, x[1]) >= min_rounds]
    P = [_presses(ctx, pairs, "ctx like 'neutral%'") for _, pairs in G]
    R = [_rounds(ctx, pairs) or 1 for _, pairs in G]
    H = [_glabel(ctx, g, pairs) for g, pairs in G]; N = [_gbase(ctx, g) for g, _ in G]
    rows = []
    for lo, hi, lab in DIST_BANDS:
        row = [lab]
        for i, L in enumerate(P):
            B = [x for x in L if x[1] is not None and lo <= x[1] / 2 < hi]
            row.append(f"{100 * len(B) / (len(L) or 1):.0f}% ({_net(B)})" if L else '-')
        rows.append(row)
    rows.append(['Neutral presses a round'] + [f'{len(L) / r:.2f}' for L, r in zip(P, R)])
    t1 = ['table', ['Distance (squares)'] + H, rows]
    mv = C.defaultdict(list)
    for x in P[0]: mv[x[0]].append(x)
    others = [C.Counter(x[0] for x in L) for L in P[1:]]
    rows2 = []
    for m, L in sorted(mv.items(), key=lambda kv: -len(kv[1]))[:top]:
        d = sorted(x[1] / 2 for x in L if x[1] is not None)
        rows2.append([m, f'{len(L) / R[0]:.2f}', f'{d[len(d) // 2]:.2f}' if d else '-', f"{_rate(L, lambda x: _landed(x[2]))} / {_rate(L, lambda x: _got(x[2]))}", _net(L)]
                     + [f'{o[m] / r:.2f}' for o, r in zip(others, R[1:])])
    t2 = ['table', ['Button', f'{N[0]} a round', 'Median distance', 'Landed / got hit', 'Net per press'] + [f'{n} a round' for n in N[1:]], rows2]
    note = ['note', "Neutral presses only (press_outcomes). First table: share of each group's neutral presses at that distance, with net damage per press in brackets. "
                    "Landed = clean hit, counter hit, punish counter or throw; net = damage dealt minus taken in the exchange. "
                    f"Groups under {min_rounds} rounds are left out; under 100 rounds is a hint, not a norm."]
    return [t1, t2, note]


def _oki_class(m):
    if m.startswith('Throw'): return 'throws'
    if m == 'Drive Rush': return 'Drive Rush'
    if m == 'Drive Impact' or '(OD)' in m or m.startswith('SA'): return 'OD, super or Drive Impact'
    n = m.split('~')[0]
    if len(n) <= 4 and n[:1].isdigit(): return 'lights' if 'L' in n[1:] else 'mediums and heavies'
    return 'specials'


_MF = {}
DASH = '\u2014'   # a field with too few samples (moveframes 'few') or none


def _measured(char, move, export=None):
    """{field: value dict} for a button (press_outcomes.move, e.g. '2MK') from our measured move property reference
    (tools/frame_data/move_frames.json, T-114; moveframes.load_export): the character's newest patch that has the input, its
    main entry (not a variant), the most-used one when several share the input. {} when the reference doesn't have it.
    T-180 (2026-12-22): replaced the wiki `frames` / `block_adv` read (wiki values are internal, T-118)."""
    from .. import moveframes
    if export is None:
        if 'export' not in _MF: _MF['export'] = moveframes.load_export()
        export = _MF['export']
    pts = (export.get('characters') or {}).get(char) or {}
    for pt in sorted(pts, reverse=True):
        es = [e for e in pts[pt] if e.get('input') == move and not e.get('variant_of')]
        if es:
            return max(es, key=lambda e: e.get('starts') or 0).get('fields') or {}
    return {}


def _value(f):
    """A measured field's value, or None when it has too few samples or none (the report prints a dash)."""
    if not f or f.get('few') or not isinstance(f.get('value'), (int, float)): return None
    return f['value']


def _frames(char, move, export=None):
    """(startup, block advantage) measured, each None when it has too few samples or none."""
    f = _measured(char, move, export)
    return _value(f.get('startup')), _value(f.get('block_adv'))


def _onblock(char, move, export=None):
    """'Startup / on block (measured)' cell: '5f / -3'; a dash for a part with too few samples or none, one dash for both."""
    s, b = _frames(char, move, export)
    if s is None and b is None: return DASH
    return f"{f'{s}f' if s is not None else DASH} / {f'{b:+d}' if b is not None else DASH}"


OKI_CLASSES = ['mediums and heavies', 'lights', 'throws', 'specials', 'Drive Rush', 'OD, super or Drive Impact']


def oki(ctx, who=None, groups=None, top=6, min_rounds=20):
    """Oki: knockdowns a round, the mix of first presses timed for the wake-up, what each paid, and the defenders' wake-up choices."""
    subj = _subject(ctx, who)
    groups = groups or [{'label': '1,201-1,600', 'char': '@', 'mr_min': 1201, 'mr_max': 1600, 'notable': False, 'exclude_subject': True},
                        {'label': '1,601-1,800', 'char': '@', 'mr_min': 1601, 'mr_max': 1800, 'notable': False, 'exclude_subject': True},
                        {'label': '1800+ or notable', 'char': '@', 'notable_or_mr': 1801, 'exclude_subject': True}]
    G = [(subj, S.select(ctx, subj))] + [(g, S.select(ctx, g)) for g in groups]
    G = [G[0]] + [x for x in G[1:] if _rounds(ctx, x[1]) >= min_rounds]
    con, st, sides = ctx['con'], S._stats(ctx), S._sides(ctx)
    opp_of = {(k, p): o for k, p, c, mr, o, oc in sides}
    H = [_glabel(ctx, g, pairs) for g, pairs in G]; N = [_gbase(ctx, g) for g, _ in G]
    cols = []
    for g, pairs in G:
        r = _rounds(ctx, pairs) or 1
        kd = sum(con.execute("select count(*) from hits where set_key=? and attacker_id=? and coalesce(knockdown,'')!=''", x).fetchone()[0] for x in pairs)
        hard = sum(con.execute("select count(*) from hits where set_key=? and attacker_id=? and knockdown='hard knockdown'", x).fetchone()[0] for x in pairs)
        L = _presses(ctx, pairs, "ctx='oki'")
        W = M.pooled([st[(k, opp_of[(k, p)])] for k, p in pairs if (k, opp_of.get((k, p))) in st])
        mix = C.Counter(_oki_class(x[0]) for x in L)
        pr = [x for x in L if x[4] == 'pressing']
        cols.append(dict(r=r, kd=kd, hard=hard, L=L, W=W, mix=mix, pr=pr))
    rows = [['Knockdowns a round'] + [f"{c['kd'] / c['r']:.2f} ({100 * c['hard'] / (c['kd'] or 1):.0f}% hard)" for c in cols],
            ['Oki presses (first press timed for the wake-up)'] + [f"{len(c['L'])} ({len(c['L']) / (c['kd'] or 1):.2f} a knockdown)" for c in cols]]
    for k in OKI_CLASSES:
        if any(c['mix'][k] for c in cols):
            rows.append([f'  {k}'] + [f"{100 * c['mix'][k] / (len(c['L']) or 1):.0f}%" for c in cols])
    def _plus(L):
        k = [x for x in L if isinstance(_frames(ctx.get('char'), x[0])[1], (int, float))]
        return f"{100 * sum(_frames(ctx.get('char'), x[0])[1] >= 0 for x in k) / len(k):.0f}%" if k else '-'
    rows.append(['  plus on block (measured, buttons with enough samples)'] + [_plus(c['L']) for c in cols])
    rows += [['Net damage per oki press'] + [_net(c['L']) for c in cols],
             ['Defender pressed a button (any time on wake-up)'] + [S.fmt(M.get('wake_up_attack_pct'), M.compute(M.get('wake_up_attack_pct'), c['W'])) for c in cols],
             ['Defender pressed at reversal timing'] + [S.fmt(M.get('wake_up_reversal_timing_pct'), M.compute(M.get('wake_up_reversal_timing_pct'), c['W'])) for c in cols],
             ['When the defender pressed: got hit / net'] + [f"{_rate(c['pr'], lambda x: _got(x[2]))} / {_net(c['pr'])} (n={len(c['pr'])})" for c in cols]]
    if ctx.get('char') == 'Blanka':   # Blanka-chan doll setups (shared_core_doll.py, 2026-12-12): a doll placed on a knockdown never counts as an oki press
        for c, (g, pairs) in zip(cols, G):
            D_ = [r for x in pairs for r in con.execute("select result, damage - damage_taken from doll_setups where set_key=? and owner_id=? and placed_on='knockdown'", x)]
            c['doll'] = D_
        rows += [['Doll oki setups (doll out on a knockdown)'] + [f"{len(c['doll'])} ({len(c['doll']) / (c['kd'] or 1):.2f} a knockdown)" for c in cols],
                 ['  opponent hit first / Blanka hit first'] + [f"{100 * sum(r[0] == 'hit' for r in c['doll']) / len(c['doll']):.0f}% / {100 * sum(r[0] == 'got hit' for r in c['doll']) / len(c['doll']):.0f}%" if c['doll'] else '-' for c in cols],
                 ['  net damage per doll oki setup'] + [f"{sum(r[1] for r in c['doll']) / len(c['doll']):+,.0f}" if c['doll'] else '-' for c in cols]]
    t1 = ['table', ['Oki'] + H, rows]
    mv = C.defaultdict(list)
    for x in cols[0]['L']: mv[x[0]].append(x)
    n0 = len(cols[0]['L']) or 1
    others = [C.Counter(x[0] for x in c['L']) for c in cols[1:]]
    rows2 = [[m, _onblock(ctx.get('char'), m), f'{100 * len(L) / n0:.0f}%', f"{_rate(L, lambda x: _landed(x[2]))} / {_rate(L, lambda x: _got(x[2]))}", _net(L)]
             + [f"{100 * o[m] / (len(c['L']) or 1):.0f}%" for o, c in zip(others, cols[1:])]
             for m, L in sorted(mv.items(), key=lambda kv: -len(kv[1]))[:top]]
    t2 = ['table', ['Oki button', 'Startup / on block (measured)', f'{N[0]}: share', 'Landed / got hit', 'Net per press'] + [f'{n}: share' for n in N[1:]], rows2]
    note = ['note', "The analyzer counts a press as oki when it's the attacker's first button timed for the opponent's wake-up; about 1 in 10 knockdowns gets one, "
                    "so compare the mix, not the totals. 'Defender pressed' rows are the opponents' wake-up choices in these sets (all wake-ups). "
                    "Startup / on block are our measured values (move property reference, from the captures) for a button hitting on its first active frame; "
                    f"a meaty that hits on a later active frame is that many frames more plus; {DASH} where the samples are too few. "
                    + ("Doll rows: dolls are read from the capture's projectile log; outcomes are what happened to the players while the doll was out (likely, not checked in training mode)." if ctx.get('char') == 'Blanka' else '')]
    return [t1, t2, note]


def matchup_records(ctx, who=None, ranked=True):
    """The subject's record by opponent character: [(opp_char, sets, games won, games lost, damage taken a round)], hardest first:
    most games lost net, then lower game win rate, then more damage taken a round."""
    con, pid, st = ctx['con'], ctx['player_id'], S._stats(ctx)
    who = who or {'player': pid, 'char': '@'}
    base = dict(who, ranked=True) if ranked else dict(who)
    keys = {k for k, _ in S.select(ctx, base)}
    # a set where someone switched character mid-set (T-152 Q3): each game counts under the matchup it was played in, the set
    # under every opponent character the subject met on `char`; its set-level damage stays under the set's characters (Q2)
    ch = ctx.get('char') if who.get('char') == '@' else who.get('char')
    wide = {k for k, _ in S.select(ctx, dict(base, char=None))} if ch else keys
    played = CHARS.per_set(con, wide); mixed = CHARS.mixed(played); recs = CHARS.game_records(con, mixed)
    by = C.defaultdict(lambda: [0, 0, 0, []])
    for k, f, o, fc, oc, fg, og in con.execute("select set_key, focus_player_id, opp_player_id, focus_char, opp_char, focus_games, opp_games from sets where coalesce(excluded,'')=''"):
        if k in mixed and k in wide and pid in (f, o):
            occ_main = oc if f == pid else fc
            seen = set()
            for (c, occ), (gw, gl) in recs.get((k, pid), {}).items():
                if ch and c != ch: continue
                x = by[occ]; x[1] += gw; x[2] += gl
                if occ not in seen: x[0] += 1; seen.add(occ)
            if k in keys and (k, pid) in st: by[occ_main][3].append(st[(k, pid)])
            continue
        if k not in keys: continue
        occ, gw, gl = (oc, fg, og) if f == pid else (fc, og, fg)
        x = by[occ]; x[0] += 1; x[1] += gw or 0; x[2] += gl or 0
        if (k, pid) in st: x[3].append(st[(k, pid)])
    dt = M.get('damage_taken')
    rec = [(c, n, gw, gl, M.compute(dt, M.pooled(L)) or 0) for c, (n, gw, gl, L) in by.items()]
    return sorted(rec, key=lambda r: (-(r[3] - r[2]), r[2] / ((r[2] + r[3]) or 1), -r[4]))


def hardest_matchups(ctx, n=3, min_sets=2, min_games=4, ranked=True, who=None):
    """Table of the subject's matchups, hardest first, marking the n hardest with enough sets and games."""
    rec = matchup_records(ctx, who, ranked)
    pick = [r[0] for r in rec if r[1] >= min_sets and r[2] + r[3] >= min_games][:n]
    dt = M.get('damage_taken')
    rows = [[_cname(c) + (' (one of the hardest)' if c in pick else ''), s, f'{gw}-{gl}', f'{100 * gw / ((gw + gl) or 1):.0f}%', S.fmt(dt, d)] for c, s, gw, gl, d in rec]
    return [['table', ['Opponent character', 'Sets', 'Games won-lost', 'Game win rate', 'Damage taken /rd'], rows],
            ['note', f"{'Ranked' if ranked else 'All'} sets on {_cname(ctx.get('char'))}, every date in the database. Hardest first: most games lost net, then lower game win rate, "
                     f"then more damage taken a round; the {n} marked have at least {min_sets} sets and {min_games} games."]]


MU_KEYS = ['anti_air_pct', 'whiff_punish_pct', 'close_punish_pct', 'lethal_pct', 'damage_per_press', 'damage_taken', 'cornered_pct', 'throws']


def matchup(ctx, vs, who=None, starters=4):
    """One matchup: the subject against the same character at 1,601+ or notable, and every character by MR, all against `vs`."""
    subj = dict(_subject(ctx, who)) if isinstance(_subject(ctx, who), dict) else {'player': ctx['player_id'], 'char': '@'}
    subj = {k: v for k, v in subj.items() if k not in ('date_from', 'date_to', 'played_before', 'ingested_before', 'label')}   # all dates (T-145 keys too)
    subj.update(vs_char=vs, ranked=True, label=ctx.get('name'))
    G = [subj, {'label': f"{_cname(ctx.get('char'))} 1,601+ or notable", 'char': '@', 'vs_char': vs, 'notable_or_mr': 1601, 'exclude_subject': True},
         {'label': 'Any character 1,201-1,600', 'vs_char': vs, 'mr_min': 1201, 'mr_max': 1600, 'notable': False, 'exclude_subject': True},
         {'label': 'Any character 1,601-1,800', 'vs_char': vs, 'mr_min': 1601, 'mr_max': 1800, 'notable': False, 'exclude_subject': True},
         {'label': 'Any character 1800+ or notable', 'vs_char': vs, 'notable_or_mr': 1801, 'exclude_subject': True}]
    con, st, sides = ctx['con'], S._stats(ctx), S._sides(ctx)
    meta = {(k, p): (o, g1, g2) for k, p, c, mr, o, oc in sides for g1, g2 in [(0, 0)]}
    games = {}
    for k, f, o, fg, og in con.execute("select set_key, focus_player_id, opp_player_id, focus_games, opp_games from sets"):
        games[(k, f)] = (fg or 0, og or 0); games[(k, o)] = (og or 0, fg or 0)
    H, cols = [], []
    for g in G:
        pairs = S.select(ctx, g)
        T = M.pooled([st[x] for x in pairs if x in st])
        gw = sum(games.get(x, (0, 0))[0] for x in pairs); gl = sum(games.get(x, (0, 0))[1] for x in pairs)
        opp_st = C.defaultdict(int); tot = 0; jumps = C.Counter()
        for k, p in pairs:
            o = meta[(k, p)][0]
            for s_, d in con.execute('select starter, damage from hits where set_key=? and attacker_id=? and victim_id=?', (k, o, p)):
                opp_st[s_] += d or 0; tot += d or 0
            for (r,) in con.execute("select result from jump_ins where set_key=? and jumper_id=? and defender_id=? and defender_free=1 and cancel_from is null "
                                  "and coalesce(jump_type, 'jump') != 'arc special'", (k, o, p)):   # arc specials apart (T-56)
                jumps[r] += 1
        H.append(f"{g.get('label')} ({len(pairs)} sets, {T.get('rounds', 0):,.0f} rd)")
        cols.append(dict(T=T, gw=gw, gl=gl, st=sorted(opp_st.items(), key=lambda kv: -kv[1])[:starters], tot=tot, jumps=jumps, n=len(pairs)))
    rows = [['Games won-lost'] + [f"{c['gw']}-{c['gl']}" if c['n'] else '-' for c in cols]]
    for k in MU_KEYS:
        m = M.get(k); unit = ' /rd' if m.kind == 'count' else ''
        rows.append([m.label + unit] + [S.fmt(m, M.compute(m, c['T'])) if c['n'] else '-' for c in cols])
    rows.append([f"{_cname(vs)}'s top starters (share of damage)"] + ['; '.join(f"{s_} {100 * d / c['tot']:.0f}%" for s_, d in c['st']) if c['tot'] else '-' for c in cols])
    rows.append([f"{_cname(vs)}'s free jump-ins: anti-aired / blocked / hit"] + [f"{c['jumps']['anti-air']} / {c['jumps']['blocked']} / {c['jumps']['hit']}" if c['n'] else '-' for c in cols])
    return [['table', ['Against ' + _cname(vs)] + H, rows],
            ['note', f"Every group is in sets against {_cname(vs)}; the first column is {ctx.get('name')}'s ranked sets on {_cname(ctx.get('char'))} (all dates). "
                     "Under 100 rounds is a hint, not a norm; one or two sets is a first look."]]


def matchup_buttons(ctx, vs, who=None, top=6):
    """The subject's neutral buttons in one matchup next to the same character at 1,601+ or notable."""
    G = [{'player': ctx['player_id'], 'char': '@', 'vs_char': vs, 'ranked': True, 'label': ctx.get('name')},
         {'label': f"{_cname(ctx.get('char'))} 1,601+ or notable", 'char': '@', 'vs_char': vs, 'notable_or_mr': 1601, 'exclude_subject': True}]
    out = []
    for g in G:
        pairs = S.select(ctx, g); L = _presses(ctx, pairs, "ctx like 'neutral%'"); r = _rounds(ctx, pairs) or 1
        mv = C.defaultdict(list)
        for x in L: mv[x[0]].append(x)
        rows = []
        for m, X in sorted(mv.items(), key=lambda kv: -len(kv[1]))[:top]:
            d = sorted(x[1] / 2 for x in X if x[1] is not None)
            rows.append([m, f'{len(X) / r:.2f}', f'{d[len(d) // 2]:.2f}' if d else '-', f"{_rate(X, lambda x: _landed(x[2]))} / {_rate(X, lambda x: _got(x[2]))}", _net(X)])
        out.append(['table', [f"{g['label']} vs {_cname(vs)}: button ({len(pairs)} sets, {r:,.0f} rd)", 'A round', 'Median distance', 'Landed / got hit', 'Net per press'], rows])
    return out


SECTIONS = {
    'neutral': lambda ctx, **a: neutral(ctx, **a),
    'oki': lambda ctx, **a: oki(ctx, **a),
    'hardest_matchups': lambda ctx, **a: hardest_matchups(ctx, **a),
    'matchup': lambda ctx, **a: matchup(ctx, **a),
    'matchup_buttons': lambda ctx, **a: matchup_buttons(ctx, **a),
}
