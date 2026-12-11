"""Data sections for reports: each one reads sf6.db through the metrics registry and returns blocks.

  run(key, ctx, **args) -> [blocks]

ctx holds the database connection and the report's subject (player_id, name, character) plus caches, so several sections
share one load of set_stats. Add a section: write a function (ctx, **args) -> blocks and register it in SECTIONS.

Comparison groups ("peers") used by the tables:
  player   the subject's sets on the character
  peers    other players of that character who are notable (player_flags) or played the set at 1,900+ MR
  notable  every notable player, any character
"""
import collections as C, statistics as S

from .. import metrics as M

GLANCE = ['counter_hits', 'punish_counters', 'throws', 'jumps_in', 'raw_drive_rush', 'pressure_drive_rush_cancel', 'combo_drive_rush_cancel',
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


def group_rows(ctx, who):
    """Stored counters per set for a comparison group: 'player' | 'peers' | 'notable'."""
    sides, st = _sides(ctx), _stats(ctx)
    pid, ch, nb = ctx['player_id'], ctx.get('char'), ctx['notable']
    if who == 'player':
        keep = [(k, p) for k, p, c, mr, *_ in sides if p == pid and (not ch or c == ch)]
    elif who == 'peers':
        keep = [(k, p) for k, p, c, mr, *_ in sides if p != pid and c == ch and (p in nb or (mr or 0) >= 1900)]
    elif who == 'notable':
        keep = [(k, p) for k, p, c, mr, *_ in sides if p != pid and p in nb]
    else:
        raise ValueError(who)
    return [st[x] for x in keep if x in st]


def fmt(m, v):
    if v is None:
        return '-'
    if m.kind == 'rate' or m.kind == 'share':
        return f'{v:.0f}%'
    if m.kind == 'count':
        return f'{v:,.0f}' if abs(v) >= 100 else f'{v:.2f}'
    return f'{v:,.0f}' if abs(v) >= 100 else f'{v:.2f}'


def metric_table(ctx, keys=None, group=None, columns=('player', 'peers', 'notable')):
    """One row per registry metric: the subject against the comparison groups (pooled over sets)."""
    ms = [M.get(k) for k in keys] if keys else [m for m in M.ALL if m.group == group and m.kind in ('count', 'rate', 'ratio')]
    T = {c: M.pooled(group_rows(ctx, c)) for c in columns}
    head = {'player': ctx['name'], 'peers': f"{CHAR_NAME.get(ctx['char'], ctx['char'])} notable / 1,900+", 'notable': 'All notables'}
    rows = []
    for m in ms:
        unit = ' /rd' if m.kind == 'count' and (m.per or 'round') == 'round' else ''
        rows.append([m.label + unit] + [fmt(m, M.compute(m, T[c])) for c in columns])
    sets_n = '; '.join(f"{head[c]} {T[c]['_sets']:,} sets, {T[c].get('rounds', 0):,.0f} rounds" for c in columns)
    return [['table', ['Stat'] + [head[c] for c in columns], rows], ['note', f'Pooled over sets ({sets_n}). Counts are per round; rates pool every chance.']]


def sets_table(ctx):
    """The subject's sets on the character: date, opponent, type, games, what decided it (top damage starter each side)."""
    con, pid, ch = ctx['con'], ctx['player_id'], ctx['char']
    P = dict(con.execute('select player_id, name from players'))
    S_ = con.execute("""select set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char, ranked, format from sets
                        where ((focus_player_id=:p and focus_char=:c) or (opp_player_id=:p and opp_char=:c)) and coalesce(excluded,'')=''
                        order by played_date, (select min(rowid) from games g where g.set_key=sets.set_key)""", dict(p=pid, c=ch)).fetchall()
    rows = []
    for k, d, f, o, fc, oc, rk, fm in S_:
        op = o if f == pid else f; occ = CHAR_NAME.get(oc if f == pid else fc, oc if f == pid else fc)
        a, b = C.Counter(), C.Counter()
        for at, s, dm in con.execute('select attacker_id, starter, damage from hits where set_key=?', (k,)):
            (a if at == pid else b)[s] += dm
        ng = con.execute('select count(*) from games where set_key=?', (k,)).fetchone()[0]
        (ms, mv), (ts, tv) = (a.most_common(1) or [('-', 0)])[0], (b.most_common(1) or [('-', 0)])[0]
        kind = 'Ranked' if rk else 'Casual' if 'Casual' in (fm or '') else 'Custom room' if 'Custom' in (fm or '') else '-'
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


SECTIONS = {
    'sets': lambda ctx, **a: sets_table(ctx),
    'subject': lambda ctx, **a: subject(ctx),
    'glance': lambda ctx, **a: metric_table(ctx, keys=a.get('keys') or GLANCE, columns=tuple(a.get('columns') or ('player', 'peers', 'notable'))),
    'metrics': lambda ctx, **a: metric_table(ctx, keys=a.get('keys'), group=a.get('group'), columns=tuple(a.get('columns') or ('player', 'peers', 'notable'))),
}


def run(key, ctx, **args):
    if key not in SECTIONS:
        raise KeyError(f'unknown report section {key!r}; known: {", ".join(SECTIONS)}')
    return SECTIONS[key](ctx, **args)
