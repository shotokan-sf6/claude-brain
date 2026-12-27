"""Data sections for reports: each one reads sf6.db through the metrics registry and returns blocks.

  run(key, ctx, **args) -> [blocks]

ctx holds the database connection and the report's subject (player_id, name, character) plus caches, so several sections
share one load of set_stats. Add a section: write a function (ctx, **args) -> blocks and register it in SECTIONS.

Comparison groups (the columns of every comparison table; 2026-12-10). A column is a preset name or a group dict:
  "player"   the subject's sets on the character        "peers"   other notable / 1,900+ MR players of that character
  "notable"  every notable player, any character         "self_before" the subject's own sets before date_from (a baseline)
  {"label": "...", "player": NAME|CFN|[...], "char": C, "notable": true, "band": "low|mid|high", "mr_min": N, "mr_max": N,
   "date_from": D, "date_to": D, "ranked": true, "vs_player": NAME, "vs_char": C, "exclude_subject": true,
   "exclude_player": NAME|[...], "notable": false (non-notables only),
   "exclude_sets": [SET_KEY, ...] (leaves those sets out), "played_before": D (played_date before D),
   "ingested_before": D or "D HH:MM" (first ingested before then: sets.reviewed_at, kept on re-ingest, else ingested_at)}
  (every key optional; "char": "@" means the report's character). The last three (T-145, 2026-12-20) keep a follow-up
  report's columns off the sets an earlier report already counted. Dates compare as ISO text, so "before" is strict. MR bands match mr_band_gaps.py: low <= 1600 < mid < 1800 <= high.
A report's default columns come from its spec ("columns"), else player / peers / notable.
"""
import collections as C, statistics as S

from .. import metrics as M

GLANCE = ['counter_hits', 'punish_counters', 'throws', 'tech_whiff_punishes', 'jumps_in', 'raw_drive_rush', 'pressure_drive_rush_cancel', 'combo_drive_rush_cancel',
          'burnouts', 'perfect_parries', 'damage_per_press', 'anti_air_pct', 'whiff_punish_pct', 'close_punish_pct', 'wake_up_attack_pct',
          'after_block_attack_pct', 'lethal_pct', 'cornering_pct', 'damage_taken']
CHAR_NAME = {'M Bison': 'M. Bison', 'E Honda': 'E. Honda', 'C.Viper': 'C. Viper'}
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def _sides(ctx):
    """[(set_key, player_id, char, mr, opp_id, opp_char)] for every decided or undecided, non-excluded set, both sides; cached."""
    if 'sides' not in ctx:
        out = []
        for k, f, o, fc, oc, fm, om in ctx['con'].execute(
                "select set_key, focus_player_id, opp_player_id, focus_char, opp_char, focus_mr_start, opp_mr_start from sets where coalesce(excluded,'')=''"):
            out += [(k, f, fc, fm, o, oc), (k, o, oc, om, f, fc)]
        ctx['sides'] = out
        ctx['notable'] = {p for (p,) in ctx['con'].execute("select player_id from player_flags where flag='notable'")}
    return ctx['sides']


def _stats(ctx):
    if 'stats' not in ctx:
        st = C.defaultdict(dict)
        for k, p, m, v in ctx['con'].execute('select set_key, player_id, metric, value from set_stats'):
            st[(k, p)][m] = v or 0
        ctx['stats'] = st
    return ctx['stats']


def band(mr):
    """MR band, the same cut points as mr_band_gaps.py."""
    return None if not mr else 'low' if mr <= 1600 else 'mid' if mr < 1800 else 'high'


def player_id(ctx, who):
    """A player id from a name, past name or CFN ID (cached)."""
    cache = ctx.setdefault('pid_cache', {})
    if who not in cache:
        con = ctx['con']
        r = con.execute('select player_id from players where cfn_id=? or lower(name)=lower(?) order by player_id limit 1', (str(who), str(who))).fetchone() \
            or con.execute('select player_id from player_names where lower(name)=lower(?) limit 1', (str(who),)).fetchone()
        if not r: raise SystemExit(f'no player {who!r}')
        cache[who] = r[0]
    return cache[who]


def _dates(ctx):
    if 'dates' not in ctx:
        ctx['dates'] = dict(ctx['con'].execute('select set_key, played_date from sets'))
        ctx['ranked'] = dict(ctx['con'].execute('select set_key, ranked from sets'))
        # first ingest (T-145): reviewed_at survives a re-ingest (shared_core_db.ingest_set), ingested_at doesn't
        ctx['first_in'] = dict(ctx['con'].execute('select set_key, coalesce(reviewed_at, ingested_at) from sets'))
    return ctx['dates']


def _set_keys(ctx, g):
    """A group's exclude_sets as a set; an unknown set key is a spec error (a typo would silently keep the set)."""
    xs = g.get('exclude_sets')
    if not xs: return set()
    xs = {xs} if isinstance(xs, str) else set(xs)
    bad = sorted(xs - set(_dates(ctx)))
    if bad: raise SystemExit(f'exclude_sets: no set {", ".join(bad)} in sf6.db')
    return xs


def select(ctx, g):
    """[(set_key, player_id)] for a group (preset name or dict, see the module doc)."""
    if isinstance(g, str):
        if g == 'player': g = {'player': ctx['player_id'], 'char': '@'}
        elif g == 'peers': g = {'char': '@', 'exclude_subject': True, 'notable_or_mr': 1900}
        elif g == 'notable': g = {'notable': True, 'exclude_subject': True}
        elif g == 'self_before': g = {'player': ctx['player_id'], 'char': '@', 'date_to_excl': ctx.get('date_from')}
        else: raise ValueError(f'unknown group {g!r}')
    sides, dates = _sides(ctx), _dates(ctx); nb = ctx['notable']
    ch = ctx.get('char') if g.get('char') == '@' else g.get('char')
    ps = g.get('player'); ps = None if ps is None else {p if isinstance(p, int) else player_id(ctx, p) for p in (ps if isinstance(ps, list) else [ps])}
    vs = player_id(ctx, g['vs_player']) if g.get('vs_player') else None
    ex = g.get('exclude_player'); ex = set() if not ex else {player_id(ctx, x) for x in (ex if isinstance(ex, list) else [ex])}
    xs, first_in = _set_keys(ctx, g), ctx['first_in']
    ib = str(g['ingested_before']).replace(' ', 'T') if g.get('ingested_before') else None   # "2026-12-18 17:18" vs stored ISO "...T17:18:00"
    out = []
    for k, p, c, mr, o, oc in sides:
        d = dates.get(k) or ''
        if ps is not None and p not in ps: continue
        if g.get('exclude_subject') and p == ctx.get('player_id'): continue
        if ch and c != ch: continue
        if g.get('vs_char') and oc != g['vs_char']: continue
        if vs and o != vs: continue
        if g.get('notable') is True and p not in nb: continue
        if g.get('notable') is False and p in nb: continue
        if p in ex: continue
        if g.get('notable_or_mr') and not (p in nb or (mr or 0) >= g['notable_or_mr']): continue
        if g.get('band') and (p in nb or band(mr) != g['band']): continue
        if g.get('mr_min') and (mr or 0) < g['mr_min']: continue
        if g.get('mr_max') and not (mr and mr <= g['mr_max']): continue
        if g.get('date_from') and d < g['date_from']: continue
        if g.get('date_to') and d > g['date_to']: continue
        if g.get('date_to_excl') and d >= g['date_to_excl']: continue
        if k in xs: continue
        if g.get('played_before') and d >= g['played_before']: continue
        if ib and (first_in.get(k) or '') >= ib: continue
        if g.get('ranked') is not None and bool(ctx['ranked'].get(k)) != bool(g['ranked']): continue
        out.append((k, p))
    return out


def label(ctx, g):
    if isinstance(g, dict): return g.get('label') or 'Group'
    return {'player': ctx.get('name') or 'Player', 'peers': f"{CHAR_NAME.get(ctx.get('char'), ctx.get('char'))} notable / 1,900+",
            'notable': 'All notables', 'self_before': f"{ctx.get('name')} before {ctx.get('date_from')}"}[g]


def columns(ctx, a):
    return list(a.get('columns') or ctx.get('columns') or ['player', 'peers', 'notable'])


def group_rows(ctx, who):
    """Stored counters per set for a comparison group (preset or dict)."""
    st = _stats(ctx)
    return [st[x] for x in select(ctx, who) if x in st]


def fmt(m, v):
    if v is None:
        return '-'
    if m.kind == 'rate' or m.kind == 'share':
        return f'{v:.0f}%'
    if m.kind == 'count':
        return f'{v:,.0f}' if abs(v) >= 100 else f'{v:.2f}'
    return f'{v:,.0f}' if abs(v) >= 100 else f'{v:.2f}'


def metric_table(ctx, keys=None, group=None, columns=('player', 'peers', 'notable')):
    """One row per registry metric: each column a group (preset or dict), pooled over its sets."""
    ms = [M.get(k) for k in keys] if keys else [m for m in M.ALL if m.group == group and m.kind in ('count', 'rate', 'ratio')
                                                and m.key not in M.INTERNAL]   # T-158: ranged block punishes stay internal
    ex = ctx.get('exclude') or set()   # top-level spec `exclude` (2026-12-16): drops these metrics from every metric table
    ms = [m for m in ms if m.key not in ex]
    cols = list(columns); T = [M.pooled(group_rows(ctx, c)) for c in cols]; H = [label(ctx, c) for c in cols]
    rows = []
    for m in ms:
        unit = ' /rd' if m.kind == 'count' and (m.per or 'round') == 'round' else ''
        rows.append([m.label + unit] + [fmt(m, M.compute(m, t)) for t in T])
    sets_n = '; '.join(f"{h} {t['_sets']:,} sets, {t.get('rounds', 0):,.0f} rounds" for h, t in zip(H, T))
    small = [h for h, t in zip(H, T) if t.get('rounds', 0) < 100]
    note = f'Pooled over sets ({sets_n}). Counts are per round; rates pool every chance.' + (f" Under 100 rounds ({', '.join(small)}): a hint, not a norm." if small else '')
    # counts over a smaller base (T-61, 2026-12-16: counter hits / punish counters only from captures with the counter flags)
    for den in sorted({m.den for m in ms if m.kind == 'count' and m.den}):
        b = M.get(den) if den in M.BY_KEY else None
        names = ', '.join(m.label for m in ms if m.kind == 'count' and m.den == den)
        note += (f" {names}: per round of the {(b.label if b else den).lower()} only ("
                 + '; '.join(f"{h} {t.get(den, 0):,.0f}" for h, t in zip(H, T)) + ' rounds).')
    return [['table', ['Stat'] + H, rows], ['note', note]]


def sets_table(ctx):
    """The subject's sets on the character: date, opponent, type, games, what decided it (top damage starter each side)."""
    con, pid, ch = ctx['con'], ctx['player_id'], ctx['char']
    P = dict(con.execute('select player_id, name from players'))
    S_ = con.execute("""select set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char, ranked, format from sets
                        where ((focus_player_id=:p and focus_char=:c) or (opp_player_id=:p and opp_char=:c)) and coalesce(excluded,'')=''
                        order by played_date, (select min(rowid) from games g where g.set_key=sets.set_key)""", dict(p=pid, c=ch)).fetchall()
    rows = []
    for k, d, f, o, fc, oc, rk, fm in S_:
        if (ctx.get('date_from') and (d or '') < ctx['date_from']) or (ctx.get('date_to') and (d or '') > ctx['date_to']): continue
        op = o if f == pid else f; occ = CHAR_NAME.get(oc if f == pid else fc, oc if f == pid else fc)
        a, b = C.Counter(), C.Counter()
        for at, s, dm in con.execute('select attacker_id, starter, damage from hits where set_key=?', (k,)):
            (a if at == pid else b)[s] += dm
        ng = con.execute('select count(*) from games where set_key=?', (k,)).fetchone()[0]
        (ms, mv), (ts, tv) = (a.most_common(1) or [('-', 0)])[0], (b.most_common(1) or [('-', 0)])[0]
        kind = 'Ranked' if rk else 'Casual' if 'Casual' in (fm or '') else 'Custom room' if 'Custom' in (fm or '') else (fm or '-')
        rows.append([f'{int(d[8:10])} {MONTHS[int(d[5:7]) - 1]}' if d else '-', f'{P[op]} ({occ})', kind, ng, f"{ctx['name']}'s {ms} ({mv:,}); {P[op]}'s {ts} ({tv:,})"])
    return [['table', ['Date', 'Opponent', 'Type', 'Games', 'Top damage starter each side'], rows]]


def subject(ctx):
    """One line on the subject: sets, rounds, MR median, characters."""
    sides = [x for x in _sides(ctx) if x[1] == ctx['player_id']]
    mine = [x for x in sides if x[2] == ctx['char']]
    mrs = [x[3] for x in mine if x[3] and x[3] > 0]
    rd = sum(_stats(ctx).get((x[0], x[1]), {}).get('rounds', 0) for x in mine)
    return [['p', f"{ctx['name']}: {len(mine)} sets on {CHAR_NAME.get(ctx['char'], ctx['char'])} ({rd:,.0f} rounds)"
                  + (f", MR median {S.median(mrs):,.0f}" if mrs else ', MR unknown') + '.']]


def roster(ctx, char=None, notable_only=False, min_sets=5, keys=None, limit=20):
    """Players on a character: sets, MR median, player archetype, flags and a few registry metrics, most sets first."""
    con, ch = ctx['con'], char or ctx.get('char'); sides, st, nb = _sides(ctx), _stats(ctx), ctx['notable']
    keys = keys or ['damage_per_press', 'anti_air_pct', 'whiff_punish_pct', 'throws', 'lethal_pct']
    by = C.defaultdict(list)
    for k, p, c, mr, *_ in sides:
        if c == ch and (not notable_only or p in nb): by[p].append((k, mr))
    P = dict(con.execute('select player_id, name from players'))
    A = {p: (a, s2) for p, a, s2 in con.execute('select player_id, archetype, secondary from player_archetypes where character=?', (ch,))}
    rows = []
    for p, L in sorted(by.items(), key=lambda x: -len(x[1]))[:None]:
        if len(L) < min_sets: continue
        mrs = [mr for _, mr in L if mr and mr > 0]; T = M.pooled([st[(k, p)] for k, _ in L if (k, p) in st])
        a, s2 = A.get(p, (None, None))
        rows.append([P.get(p, p) + (' (notable)' if p in nb else ''), len(L), f'{S.median(mrs):,.0f}' if mrs else '-',
                     (a + (' / ' + s2 if s2 else '')) if a else '-'] + [fmt(M.get(m), M.compute(M.get(m), T)) for m in keys])
        if len(rows) >= limit: break
    return [['table', ['Player', 'Sets', 'MR median', 'Archetype'] + [M.get(m).label for m in keys], rows],
            ['note', f'{CHAR_NAME.get(ch, ch)} players with {min_sets}+ sets{" (notable only)" if notable_only else ""}; archetypes need 10+ sets.']]


def profile(ctx, min_sets=None):
    """The player-page profile (2026-12-17, T-75): the player archetype, the line of the 2-3 kept-visible spectra furthest
    from 3 (spectra.profile_line: 0.75+ away, 10+ sets on the character), the style labels that hold in most of the sets,
    and every kept-visible spectrum's mean. The site's player page shows the same (web publish/common.py profile_line)."""
    import spectra as SP
    con, pid, ch = ctx['con'], ctx['player_id'], ctx['char']
    keys = [x[0] for x in _sides(ctx) if x[1] == pid and x[2] == ch]
    if ctx.get('date_from') or ctx.get('date_to'):
        d = _dates(ctx); keys = [k for k in keys if (not ctx.get('date_from') or (d.get(k) or '') >= ctx['date_from']) and (not ctx.get('date_to') or (d.get(k) or '') <= ctx['date_to'])]
    by_axis = {a['axis']: a['key'] for a in SP.AXES}
    sc, lab = C.defaultdict(dict), C.defaultdict(list)
    ph = ','.join('?' * len(keys)) or "''"
    for k, ax, v in con.execute(f'select set_key, axis, score from spectra where player_id=? and set_key in ({ph})', (pid, *keys)):
        if ax in by_axis and v is not None: sc[k][by_axis[ax]] = v
    for k, l, pr, pf, tl in con.execute(f'select set_key, label, pair, profile, tell from style_labels where player_id=? and set_key in ({ph})', (pid, *keys)):
        lab[k].append(dict(label=SP.RENAMED.get(l, l), pair=pr, profile=pf, tell=tl))
    line = SP.profile_line([sc[k] for k in keys if sc.get(k)], [lab[k] for k in keys if lab.get(k)], **({'min_sets': min_sets} if min_sets else {}))
    a = con.execute('select archetype, secondary from player_archetypes where player_id=? and character=?', (pid, ch)).fetchone()
    arch = (a[0] + (' / ' + a[1] if a[1] else '')) if a else 'no player archetype yet (10+ sets)'
    who = f"{ctx['name']} on {CHAR_NAME.get(ch, ch)}"
    if not line:
        return [['p', f"{who}: {arch}."], ['note', f'The trait line needs {min_sets or SP.LINE_MIN_SETS}+ sets with spectra on the character.']]
    out = [['p', f"{who}: {arch}. {line['text']}."]]
    if line['labels']:
        out.append(['p', 'Style labels that hold in most sets: ' + '; '.join(f"{x['label']} in {x['n']} of {x['of']} sets" for x in line['labels']) + '.'])
    rows = []
    for k in SP.VISIBLE:
        v = [sc[s_][k] for s_ in keys if sc.get(s_, {}).get(k) is not None]
        if v:
            m = sum(v) / len(v); ax = SP._BYKEY[k]
            rows.append([ax['axis'], f"{ax['left']} - {ax['right']}", f'{m:.2f}', len(v), SP.WORDS[k][int(round(m)) - 1]])
    out += [['table', ['Spectrum', 'Ends (1 - 5)', 'Mean', 'Sets', 'Reads as'], rows],
            ['note', f"Traits: the kept-visible spectra furthest from 3 (at least {SP.LINE_MIN_DIST} away), up to {SP.LINE_MAX}; scores are against the character's average. "
                     'Space and Drive spending stay on set pages. A style label shows here only when it held in more than half of the sets (Space can feed one, e.g. Herder).']]
    return out


def head_to_head(ctx, a=None, b=None):
    """Every set between two players: date, characters, type, games and who won."""
    con = ctx['con']; pa = player_id(ctx, a) if a else ctx['player_id']; pb = player_id(ctx, b or ctx.get('opponent'))
    P = dict(con.execute('select player_id, name from players')); rows = []; w = C.Counter()
    for k, d, f, o, fc, oc, fg, og, win, rk, fm in con.execute(
            """select set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char, focus_games, opp_games, winner_player_id, ranked, format
               from sets where ((focus_player_id=? and opp_player_id=?) or (focus_player_id=? and opp_player_id=?)) and coalesce(excluded,'')=''
               order by played_date""", (pa, pb, pb, pa)):
        ga, gb = (fg, og) if f == pa else (og, fg); ca, cb = (fc, oc) if f == pa else (oc, fc)
        w[win] += 1
        rows.append([d, f'{CHAR_NAME.get(ca, ca)} vs {CHAR_NAME.get(cb, cb)}', 'Ranked' if rk else (fm or '-'), f'{ga}-{gb}',
                     P.get(win, 'no winner (incomplete)') if win else 'no winner (incomplete)'])
    return [['table', ['Date', f'{P[pa]} vs {P[pb]}', 'Type', 'Games', 'Set winner'], rows],
            ['note', f"{len(rows)} sets: {P[pa]} won {w[pa]}, {P[pb]} won {w[pb]}."]]


def matchup_table(ctx, min_sets=2):
    """The subject's sets by opponent character: sets, games won and lost, damage per press both ways."""
    con, pid, ch = ctx['con'], ctx['player_id'], ctx.get('char'); st = _stats(ctx)
    by = C.defaultdict(lambda: [0, 0, 0, [], []])
    from .. import chars as CHARS
    mine = [r[0] for r in con.execute('select set_key from sets where focus_player_id=? or opp_player_id=?', (pid, pid))]
    played = CHARS.per_set(con, mine); mixed = CHARS.mixed(played); recs = CHARS.game_records(con, mixed)
    for k, f, o, fc, oc, fg, og in con.execute("select set_key, focus_player_id, opp_player_id, focus_char, opp_char, focus_games, opp_games from sets where coalesce(excluded,'')=''"):
        if pid not in (f, o): continue
        me, opp, myc, occ, gw, gl = (f, o, fc, oc, fg, og) if f == pid else (o, f, oc, fc, og, fg)
        if k in mixed:   # a mid-set switch (T-152 Q3): games under the matchup they were played in, set stats under the set's characters (Q2)
            seen = set()
            for (c, oc_), (w_, l_) in recs.get((k, me), {}).items():
                if ch and c != ch: continue
                x = by[oc_]; x[1] += w_; x[2] += l_
                if oc_ not in seen: x[0] += 1; seen.add(oc_)
            if not ch or myc == ch:
                if (k, me) in st: by[occ][3].append(st[(k, me)])
                if (k, opp) in st: by[occ][4].append(st[(k, opp)])
            continue
        if ch and myc != ch: continue
        x = by[occ]; x[0] += 1; x[1] += gw or 0; x[2] += gl or 0
        if (k, me) in st: x[3].append(st[(k, me)])
        if (k, opp) in st: x[4].append(st[(k, opp)])
    dpp = M.get('damage_per_press'); rows = []
    for oc, (n, gw, gl, mine, theirs) in sorted(by.items(), key=lambda x: -x[1][0]):
        if n < min_sets: continue
        rows.append([CHAR_NAME.get(oc, oc), n, f'{gw}-{gl}', fmt(dpp, M.compute(dpp, M.pooled(mine))), fmt(dpp, M.compute(dpp, M.pooled(theirs)))])
    return [['table', ['Opponent character', 'Sets', 'Games won-lost', 'Damage per press', "Opponents' damage per press"], rows]]



def _keys(a):
    """The glance / bands metric list: the spec's `keys`, else GLANCE, minus the spec's `exclude` (2026-12-16). Since T-61 the
    counter metrics pool only captures with the counter flags, so they no longer need excluding."""
    ex = set(a.get('exclude') or [])
    return [k for k in (a.get('keys') or GLANCE) if k not in ex]

SECTIONS = {
    'sets': lambda ctx, **a: sets_table(ctx),
    'subject': lambda ctx, **a: subject(ctx),
    'glance': lambda ctx, **a: metric_table(ctx, keys=_keys(a), columns=columns(ctx, a)),
    'metrics': lambda ctx, **a: metric_table(ctx, keys=a.get('keys'), group=a.get('group'), columns=columns(ctx, a)),
    'bands': lambda ctx, **a: metric_table(ctx, keys=_keys(a), columns=(['player'] if ctx.get('player_id') else []) + [
        {'label': f'{b} MR' + (' (' + CHAR_NAME.get(ctx['char'], ctx['char']) + ')' if a.get('same_char') else ''), 'band': k, 'char': '@' if a.get('same_char') else None,
         'exclude_subject': True} for b, k in (('<=1600', 'low'), ('1601-1799', 'mid'), ('1800+', 'high'))] + ['notable']),
    'roster': lambda ctx, **a: roster(ctx, **a),
    'h2h': lambda ctx, **a: head_to_head(ctx, **a),
    'matchups': lambda ctx, **a: matchup_table(ctx, **a),
    'profile': lambda ctx, **a: profile(ctx, **a),   # 2026-12-17 (T-75): archetype, trait line, majority style labels, spectra means
}


def run(key, ctx, **args):
    if key not in SECTIONS:
        raise KeyError(f'unknown report section {key!r}; known: {", ".join(SECTIONS)}')
    return SECTIONS[key](ctx, **args)


# Coaching sections for the mr-band format (neutral distances, oki, hardest matchups, one matchup): reports/coaching.py
from . import coaching as _coaching  # noqa: E402  (imports this module)
SECTIONS.update(_coaching.SECTIONS)

# Pressure / oki string tables (profile, openings, early vs late, after each outcome, structure and conditioning): reports/strings.py
from . import strings as _strings  # noqa: E402
SECTIONS.update(_strings.SECTIONS)

# Actual win rate vs MR-expected win rate, binned by any registry metric (2026-12-16, the throw-aversion report): reports/winrate.py
from . import winrate as _winrate  # noqa: E402
SECTIONS.update(_winrate.SECTIONS)

# 2MK~Drive Rush break-even per character, the win split and the per-player cancel split (2026-12-16; model in shotokan/drc.py): reports/drc.py
from . import drc as _drc  # noqa: E402
SECTIONS.update(_drc.SECTIONS)
