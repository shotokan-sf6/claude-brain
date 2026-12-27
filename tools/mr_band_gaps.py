"""mr_band_gaps.py: what separates MR bands, for the sf6-mr-band-coaching skill (2026-12-07).

  python tools/mr_band_gaps.py DB                       # recount: print the band tables (markdown)
  python tools/mr_band_gaps.py DB --out FILE.md         # ... and write them to a file
  python tools/mr_band_gaps.py DB --player NAME|CFN     # one player's numbers against the bands (same character too)
  python tools/mr_band_gaps.py DB --view high           # winner split among 1800+ / notable sets instead of <=1600 sets
  python tools/mr_band_gaps.py DB --char Cammy [--vs Juri]   # only player-sets on that character (and that opponent character)

Bands: low <= 1600 MR, mid 1601-1799, high 1800+ (MR at the start of the set; notable-flagged players are their own
group and kept out of high). Excluded sets are left out. Rates are pooled (sum over sum), per round.
"""
import sqlite3, re, sys, os, argparse, collections as C, statistics as S
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shotokan import metrics as M
from shotokan import movelabels as MV

# The stats in the band table, by metrics-registry key (shotokan/metrics.py; 2026-12-10). Labels, scaling (per round,
# pooled rates) and the stored counters they read all come from the registry, so these numbers match the site.
KEYS = ['throws', 'counter_hits', 'punish_counters', 'jumps_in', 'raw_drive_rush', 'pressure_drive_rush_cancel',
        'combo_drive_rush_cancel', 'burnouts', 'drive_impacts', 'drive_impact_hit_pct', 'drive_impact_beaten_pct', 'drive_impact_net', 'drive_impact_reactions', 'perfect_parries', 'damage_per_press', 'anti_air_pct', 'whiff_punish_pct', 'tech_whiff_punishes', 'throw_tech_punish_pct', 'own_tech_whiffs_punished',
        'close_punish_pct', 'wake_up_attack_pct', 'after_block_attack_pct', 'lethal_pct', 'cornering_pct', 'damage_taken']
LENSES = ['Jumped', 'Jumped in on (no anti-air)', 'Counter-hit at mid range', 'Blocking, opened up', 'Whiff punished',
          'Whiffed throw punished', 'Throw tech punished',
          'Unsafe move punished', 'Challenging pressure', 'Pressed after turn ended', 'Own offense beaten by an invincible reversal',
          'Own offense beaten by a wake-up button', 'Thrown standing still']   # T-146: the reversal lens split
MIX = ['light', 'medium', 'heavy', 'jump attack', 'jump (start)', 'throw', 'special', 'OD special', 'super', 'Drive Rush', 'Drive Impact', 'Drive Reversal', 'Drive Parry']
GROUPS = [('low', '<=1600'), ('mid', '1601-1799'), ('high', '1800+'), ('notable', 'Notables')]


def cls(m):
    if m.startswith(('BAS_JUMP', 'BAS_Hi_JUMP')): return 'jump (start)' if m.endswith('_START') else None
    if m in ('Drive Parry', 'Drive Rush', 'Drive Impact', 'Drive Reversal'): return m
    if m.startswith('Throw'): return 'throw'
    if re.match(r'SA\d', m): return 'super'
    m = MV.plain(m)   # T-219: '5LP (1+ drink)' and 'j.HK (neutral)' are their button; a target combo carries its name ('Hun Dun (5LP~LP)')
    tc = re.search(r'\(((?:j\.)?[1-9]?[LMH][PK]~[^()]*)\)', m)
    mm = re.match(r'^(j\.)?([1-9]{1,2})?\[?(LP|LK|MP|MK|HP|HK)', tc.group(1) if tc else MV.bare(re.sub(r' \(.*', '', m)) or m)
    if mm and (tc or len(re.sub(r' \(.*', '', m)) <= 8 or 'target' in m.lower() or 'TC' in m):
        return 'jump attack' if mm.group(1) else {'L': 'light', 'M': 'medium', 'H': 'heavy'}[mm.group(3)[0]]
    return 'OD special' if '(OD)' in m else 'special'


def load(db):
    c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    notable = {p for p, in c.execute("select player_id from player_flags where flag='notable'")}
    R = {}   # rounds per set: the stored 'rounds' counter in set_stats (kept in the return value for callers)
    st = C.defaultdict(dict)
    for k, p, m, v in c.execute("select set_key,player_id,metric,value from set_stats"):
        st[(k, p)][m] = int(v) if m == 'rounds' and v else (v or 0)
        if m == 'rounds': R[k] = int(v or 0)
    sets = c.execute("select set_key,focus_player_id,opp_player_id,winner_player_id,focus_mr_start,opp_mr_start,focus_char,opp_char from sets where coalesce(excluded,'')=''").fetchall()
    use = C.defaultdict(C.Counter)
    for k, p, m, n in c.execute("select set_key,player_id,move,n from usage"):
        x = cls(m)
        if x: use[(k, p)][x] += n
    return c, notable, R, st, sets, use


def band(mr):
    return None if not mr else 'low' if mr <= 1600 else 'mid' if mr < 1800 else 'high'


def value(T, key):
    """A registry metric from pooled counters; rates as fractions (0-1) for the % format."""
    m = M.get(key); v = M.compute(m, T)
    return None if v is None else v / 100 if m.kind == 'rate' else v


def kind_of(key):
    return M.get(key).kind


def label(key):
    m = M.get(key)
    return m.label + (' /rd' if m.kind == 'count' else '')


def fmt(v, kind):
    return '-' if v is None else f'{v:.0%}' if kind == 'rate' else f'{v:,.0f}' if v >= 100 else f'{v:.2f}'


def accumulate(T, s, rounds, u):
    for m, v in s.items():   # includes the stored 'rounds' counter (the per-round denominator)
        if not m.startswith('taken_share'): T[m] += v
    for x, n in u.items(): T['use:' + x] += n


def winner_pool(view, g, q_group):
    """Which decided sets feed the winner split: 'low' = both players <=1600 (neither notable);
    'high' = both players 1800+ or notable (what wins at the top)."""
    if view == 'low': return g == 'low' and q_group == 'low'
    return g in ('high', 'notable') and q_group in ('high', 'notable')


def recount(db, char=None, vs=None, view='low'):
    c, notable, R, st, sets, use = load(db)
    T = C.defaultdict(C.Counter); P = C.defaultdict(set); WL = C.defaultdict(lambda: [[], []])
    for k, f, o, w, fm, om, fc, oc in sets:
        for p, mr, q, qmr, pc, qc in ((f, fm, o, om, fc, oc), (o, om, f, fm, oc, fc)):
            if char and pc != char or vs and qc != vs: continue
            g = 'notable' if p in notable else band(mr); s = st.get((k, p))
            if not g or not s: continue
            accumulate(T[g], s, R.get(k) or 0, use.get((k, p), {})); P[g].add(p)
            qg = 'notable' if q in notable else band(qmr)
            if p == w and winner_pool(view, g, qg) and st.get((k, q)):   # decided set in the pool, from the winner's side
                tw = C.Counter(s); tl = C.Counter(st[(k, q)])
                for key in KEYS:
                    x, y = value(tw, key), value(tl, key)
                    if x is not None and y is not None and x != y: WL[key][0].append(x > y); WL[key][1].append(1)
    pool = 'both players <=1600, neither notable' if view == 'low' else 'both players 1800+ or notable'
    scope = (f"Character: {char}" + (f" vs {vs}" if vs else '') + '. ') if char or vs else ''
    wcol = '<=1600 winner higher' if view == 'low' else '1800+ winner higher'
    out = [scope + "Groups: " + ', '.join(f"{name} {len(P[g])} players / {T[g]['rounds']:,} rounds" + (' (small sample)' if T[g]['rounds'] < 100 else '') for g, name in GROUPS),
           f"Decided sets in the winner split ({pool}): {max((len(v[1]) for v in WL.values()), default=0)}", '',
           '| Stat | ' + ' | '.join(n for _, n in GROUPS) + f' | {wcol} |', '|---' * (len(GROUPS) + 2) + '|']
    for key in KEYS:
        wl = WL.get(key); w = f"{100 * sum(wl[0]) / len(wl[0]):.0f}% of {len(wl[0])}" if wl and wl[0] else '-'
        out.append(f"| {label(key)} | " + ' | '.join(fmt(value(T[g], key), kind_of(key)) for g, _ in GROUPS) + f" | {w} |")
    out += ['', 'Share of damage taken, by lens', '', '| Lens | ' + ' | '.join(n for _, n in GROUPS) + ' |', '|---' * (len(GROUPS) + 1) + '|']
    for l in LENSES:
        out.append(f"| {l} | " + ' | '.join(f"{T[g]['taken_dmg: ' + l] / max(1, T[g]['damage_taken']):.0%}" for g, _ in GROUPS) + ' |')
    out += ['', 'Button mix, presses per round', '', '| Button | ' + ' | '.join(n for _, n in GROUPS) + ' |', '|---' * (len(GROUPS) + 1) + '|']
    for x in MIX:
        out.append(f"| {x} | " + ' | '.join(f"{T[g]['use:' + x] / max(1, T[g]['rounds']):.2f}" for g, _ in GROUPS) + ' |')
    return '\n'.join(out), T


def player(db, who, vs=None):
    c, notable, R, st, sets, use = load(db)
    pid = c.execute("select player_id from players where cfn_id=? or lower(name)=lower(?) order by player_id limit 1", (who, who)).fetchone()
    if not pid:
        pid = c.execute("select player_id from player_names where lower(name)=lower(?) limit 1", (who,)).fetchone()
    if not pid: sys.exit(f'no player {who!r}')
    pid = pid[0]; name = c.execute('select name from players where player_id=?', (pid,)).fetchone()[0]
    me = C.Counter(); mrs = []; n = 0; chars = C.Counter()
    for k, f, o, w, fm, om, fc, oc in sets:
        if pid in (f, o) and st.get((k, pid)):
            mc, qc = (fc, oc) if pid == f else (oc, fc)
            if vs and qc != vs: continue
            accumulate(me, st[(k, pid)], R.get(k) or 0, use.get((k, pid), {})); n += 1; chars[mc] += R.get(k) or 0
            mr = fm if pid == f else om
            if mr: mrs.append(mr)
    if not n: sys.exit(f'{name}: no sets' + (f' vs {vs}' if vs else ''))
    mr = S.median(mrs) if mrs else None
    char = chars.most_common(1)[0][0]
    a, b = ('high', 'notable') if pid in notable or (mr and mr >= 1800) else ('low', 'high')
    view = 'high' if a == 'high' else 'low'
    _, T = recount(db, view=view)
    _, TC = recount(db, char=char, vs=vs, view=view)
    lab_a, lab_b = dict(GROUPS)[a], dict(GROUPS)[b]
    print(f"{name}: {n} sets{' vs ' + vs if vs else ''}, {me['rounds']} rounds, MR median {mr or 'unknown'}, main character {char}"
          f" ({', '.join(f'{k} {v}' for k, v in chars.most_common())} rounds); view: {lab_a} -> {lab_b}")
    print(f"{char} columns: {char} players{' vs ' + vs if vs else ''} in that band ({TC[a]['rounds']} / {TC[b]['rounds']} rounds; under 100 is a hint, not a norm)")
    print(f'| Stat | {name} | {lab_a} | {lab_b} | {char} {lab_a} | {char} {lab_b} | closer to |\n|---|---|---|---|---|---|---|')
    def row(lab, v, va, vb, ca, cb, kind):
        if v is None or va is None or vb is None: near = '-'
        elif min(va, vb) <= v <= max(va, vb): near = lab_b if abs(v - vb) < abs(v - va) else lab_a
        else: near = 'above both' if v > max(va, vb) else 'below both'   # outside the range: good or bad depends on the stat
        print(f"| {lab} | {fmt(v, kind)} | {fmt(va, kind)} | {fmt(vb, kind)} | {fmt(ca, kind)} | {fmt(cb, kind)} | {near} |")
    for key in KEYS:
        row(label(key), value(me, key), value(T[a], key), value(T[b], key), value(TC[a], key) if TC[a]['rounds'] else None,
            value(TC[b], key) if TC[b]['rounds'] else None, kind_of(key))
    print('| Button mix (/rd) | | | | | | |')
    pr = lambda TT, x: TT['use:' + x] / TT['rounds'] if TT['rounds'] else None
    for x in MIX: row(x, pr(me, x), pr(T[a], x), pr(T[b], x), pr(TC[a], x), pr(TC[b], x), 'rd')


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('db'); ap.add_argument('--out'); ap.add_argument('--player')
    ap.add_argument('--view', choices=['low', 'high'], default='low'); ap.add_argument('--char'); ap.add_argument('--vs')
    a = ap.parse_args()
    if a.player: player(a.db, a.player, a.vs)
    else:
        md, _ = recount(a.db, a.char, a.vs, a.view); print(md)
        if a.out: open(a.out, 'w', encoding='utf-8').write(md + '\n')
