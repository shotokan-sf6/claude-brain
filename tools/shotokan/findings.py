r"""Findings recount (2026-12-13): the numbers behind each publish's observations and sf6-meta-description.md.

Graduated from the scripts the publish skill used to run from work\ (meta_recount.py, notable-2026-11-27\compare.py,
meta-2026-11-28\per_notable.py and rest.py). Every number comes from the metrics registry, pooled the registry's way.

  recount(con, min_sets=5) -> markdown text
  py tools\\cli.py findings recount [--out FILE] [--min-sets 5]

Parts:
  1. Winner vs loser of the same set: each count / rate / ratio metric pooled over winners and over losers, and the share
     of sets where the winner was higher (ties left out). Decided, non-excluded sets.
  2. Spectra: winner vs loser mean score per axis and the share of sets where the winner scored higher.
  3. Higher MR: how often the higher-MR player won (both MRs known, decided sets), and the stored predictions' accuracy.
  4. Notables vs everyone else: each metric pooled over notable players' sets and over the rest.
  5. Per notable: for each notable with min_sets+ sets against non-notable opponents, which side was higher on each metric;
     the share of those notables higher than their opponents (the consistency check).
"""
import collections as C

from . import metrics as M


def _load(con):
    sets = con.execute("""SELECT set_key, focus_player_id, opp_player_id, winner_player_id, focus_mr_start, opp_mr_start
                          FROM sets WHERE winner_player_id IS NOT NULL AND coalesce(excluded, '') = ''""").fetchall()
    st = C.defaultdict(dict)
    for k, p, m, v in con.execute('SELECT set_key, player_id, metric, value FROM set_stats'):
        st[(k, p)][m] = v or 0
    notable = {p for (p,) in con.execute("SELECT player_id FROM player_flags WHERE flag = 'notable'")}
    return sets, st, notable


def _metrics():
    return [m for m in M.ALL if m.kind in ('count', 'rate', 'ratio')]


def _v(m, row):
    return M.compute(m, M.pooled([row])) if row else None


def _fmt(m, v):
    if v is None: return '-'
    if m.kind == 'rate': return f'{v:.1f}%'
    return f'{v:,.0f}' if abs(v) >= 100 else f'{v:.2f}'


def recount(con, min_sets=5):
    sets, st, notable = _load(con)
    out = [f'# Findings recount', '', f'{len(sets):,} decided sets (excluded sets left out).', '']
    pairs = [(st.get((k, w)), st.get((k, f if w == o else o))) for k, f, o, w, fm, om in sets]
    pairs = [(a, b) for a, b in pairs if a and b]
    # 1. winner vs loser
    out += ['## 1. Winner vs loser of the same set', '', '| Metric | Winners | Losers | Winner higher | Sets |', '|---|---|---|---|---|']
    rows = []
    for m in _metrics():
        W = M.compute(m, M.pooled([a for a, _ in pairs])); L = M.compute(m, M.pooled([b for _, b in pairs]))
        hi = n = 0
        for a, b in pairs:
            x, y = _v(m, a), _v(m, b)
            if x is None or y is None or x == y: continue
            n += 1; hi += x > y
        if n >= 20: rows.append((abs(hi / n - 0.5), m, W, L, hi, n))
    for _, m, W, L, hi, n in sorted(rows, key=lambda r: -r[0]):
        out.append(f'| {m.label} | {_fmt(m, W)} | {_fmt(m, L)} | {100 * hi / n:.0f}% | {n:,} |')
    # 2. spectra
    sp = C.defaultdict(dict)
    for k, p, ax, s in con.execute('SELECT set_key, player_id, axis, score FROM spectra'):
        sp[(k, p)][ax] = s
    out += ['', '## 2. Spectra: winner vs loser', '', '| Axis | Winners | Losers | Winner higher | Sets |', '|---|---|---|---|---|']
    for ax in sorted({a for d in sp.values() for a in d}):
        w, l, hi, n = [], [], 0, 0
        for k, f, o, wn, fm, om in sets:
            a, b = sp.get((k, wn), {}).get(ax), sp.get((k, f if wn == o else o), {}).get(ax)
            if a is None or b is None: continue
            w.append(a); l.append(b)
            if a != b: n += 1; hi += a > b
        if w: out.append(f'| {ax} | {sum(w) / len(w):.2f} | {sum(l) / len(l):.2f} | {100 * hi / n:.0f}% | {len(w):,} |' if n else f'| {ax} | - | - | - | 0 |')
    # 3. higher MR and predictions
    mr = [(w == (f if fm > om else o)) for k, f, o, w, fm, om in sets if fm and om and fm != om]
    out += ['', '## 3. Higher MR and predictions', '', f'- The higher-MR player won {sum(mr):,} of {len(mr):,} sets ({100 * sum(mr) / len(mr):.0f}%).' if mr else '- No sets with both MRs.']
    import json
    right = n = 0
    for (g,) in con.execute('SELECT grade FROM predictions WHERE grade IS NOT NULL'):
        try: rows_g = json.loads(g)
        except Exception: continue
        for r in rows_g if isinstance(rows_g, list) else [rows_g]:
            pr, v = str(r.get('predicted', '')), str(r.get('verdict', '')).lower()
            if '(known' in pr or 'not blind' in v or 'excluded' in v or not v or v.startswith('no winner'): continue   # seen before writing, or no winner: left out
            n += 1; right += v.startswith('right winner') or v.startswith('right result')
    out.append(f'- Graded blind predictions: right winner in {right:,} of {n:,} ({100 * right / n:.0f}%).' if n else '- No graded blind predictions.')
    # 4. notables vs everyone else
    sides = [((k, p), p in notable) for k, f, o, w, fm, om in sets for p in (f, o)]
    N = M.pooled([st[x] for x, nb in sides if nb and x in st]); R = M.pooled([st[x] for x, nb in sides if not nb and x in st])
    out += ['', '## 4. Notables vs everyone else', '', f"Notable player-sets {N['_sets']:,}, others {R['_sets']:,}.", '',
            '| Metric | Notables | Others |', '|---|---|---|']
    for m in _metrics():
        a, b = M.compute(m, N), M.compute(m, R)
        if a is not None and b is not None: out.append(f'| {m.label} | {_fmt(m, a)} | {_fmt(m, b)} |')
    # 5. per notable
    by = C.defaultdict(list)
    for k, f, o, w, fm, om in sets:
        for p, q in ((f, o), (o, f)):
            if p in notable and q not in notable and (k, p) in st and (k, q) in st:
                by[p].append((st[(k, p)], st[(k, q)]))
    ok = {p: v for p, v in by.items() if len(v) >= min_sets}
    out += ['', f'## 5. Per notable ({len(ok)} notables with {min_sets}+ sets against non-notable opponents)', '',
            '| Metric | Notables higher than their opponents |', '|---|---|']
    rows = []
    for m in _metrics():
        hi = n = 0
        for p, v in ok.items():
            a, b = M.compute(m, M.pooled([x for x, _ in v])), M.compute(m, M.pooled([y for _, y in v]))
            if a is None or b is None or a == b: continue
            n += 1; hi += a > b
        if n >= 5: rows.append((abs(hi / n - 0.5), m, hi, n))
    for _, m, hi, n in sorted(rows, key=lambda r: -r[0]):
        out.append(f'| {m.label} | {hi} of {n} ({100 * hi / n:.0f}%) |')
    return '\n'.join(out) + '\n'
