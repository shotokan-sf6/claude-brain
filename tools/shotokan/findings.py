r"""Findings recount (2026-12-13): the numbers behind each publish's observations and sf6-meta-description.md.

Graduated from the scripts the publish skill used to run from work\ (meta_recount.py, notable-2026-11-27\compare.py,
meta-2026-11-28\per_notable.py and rest.py). Every number comes from the metrics registry, pooled the registry's way.

  recount(con, min_sets=5) -> markdown text
  py tools\\cli.py findings recount [--out FILE] [--min-sets 5]
  by_patch(con, moved=8, min_n=100) -> markdown (T-161, 2026-12-20)
  py tools\\cli.py findings recount --by-patch [--out FILE]

Parts:
  1. Winner vs loser of the same set: each count / rate / ratio metric pooled over winners and over losers, and the share
     of sets where the winner was higher (ties left out). Decided, non-excluded sets.
  2. Spectra: winner vs loser mean score per axis and the share of sets where the winner scored higher.
  3. Higher MR: how often the higher-MR player won (both MRs known, decided sets), and the stored predictions' accuracy.
  4. Notables vs everyone else: each metric pooled over notable players' sets and over the rest.
  5. Notables vs their same-set opponents (T-107 widened it, 2026-12-18): each metric pooled over notables' sets against
     non-notable opponents and over those opponents' side of the same sets, the sets where both sides have a value, and
     for each notable with min_sets+ such sets which side was higher (the consistency check).
  Added by T-107 (2026-12-18, from the 2026-12-17 scratch scripts in work\findings-2026-12-17-extra\):
  6. Spectra by MR band: mean score per axis for player-sets in each band (MR at the start of the set; notables apart).
  7. Spectra, notables vs their same-set opponents: means, and the share of sets where the notable scored higher (all /
     notable won / notable lost; ties left out).
  8. Damage taken by lens, winner vs loser: the registry's per-game lens damage (taken_dmg: <lens>) pooled over winners and
     losers, and the share of sets where the loser took more (ties left out).
  9. Style labels: player-sets per label and the share won, all and without the player in focus (paths.player_id).
  10. Player archetypes (player_archetype.MIN_SETS+ sets): players, sets won of decided, confidence words
     (player_archetype.confidence), A / B splits, and the player in focus's rows.
  11. Set styles (reads.archetype): player-sets and share won, all and ranked, without the player in focus (20+ player-sets).
  By patch (T-161, 2026-12-20; replaces the scratch work\findings-2026-12-20c\patch_split.py behind obs-0084): part 1's
  table per patch era (sets.patch; a 'mixed' set split by games.patch over game_stats), eras in go-live order, then the
  measures whose winner-higher share moved 8+ points between consecutive eras (each era against the one before it),
  counting only measures with 100+ sets on both sides.
  Spectra, labels and archetypes are records, not metrics: their means and win shares are counted here; every metric
  number goes through the registry (ADR 0003).
"""
import collections as C

import paths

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
    """The metric for one player-set. A stored row is already the pooled sum of one set, so compute() reads it directly
    (the same value as M.compute(m, M.pooled([row])) without copying the row; T-107)."""
    return M.compute(m, row) if row else None


BANDS = ('<=1600', '1601-1799', '1800+', 'notable', 'MR unknown')


def band(mr, is_notable):
    """The player-set's band: notables apart, then the MR at the start of the set (mr_band_gaps.py's cut points)."""
    if is_notable: return 'notable'
    if not mr: return 'MR unknown'
    return '1800+' if mr >= 1800 else '1601-1799' if mr > 1600 else '<=1600'


def _fmt0(v):
    return '-' if v is None else f'{v:,.0f}'


def _fmt(m, v):
    if v is None: return '-'
    if m.kind == 'rate': return f'{v:.1f}%'
    return f'{v:,.0f}' if abs(v) >= 100 else f'{v:.2f}'


def _winner_loser(pairs):
    """Part 1's numbers for [(winner row, loser row)]: {metric key: (m, winners pooled, losers pooled, winner higher, sets)};
    'sets' counts the pairs where both have a value and they differ (ties left out)."""
    WP, LP = M.pooled([a for a, _ in pairs]), M.pooled([b for _, b in pairs])   # pooled once, not per metric (T-107)
    res = {}
    for m in _metrics():
        hi = n = 0
        for a, b in pairs:
            x, y = _v(m, a), _v(m, b)
            if x is None or y is None or x == y: continue
            n += 1; hi += x > y
        res[m.key] = (m, M.compute(m, WP), M.compute(m, LP), hi, n)
    return res


def _wl_table(res, min_n=20):
    """Part 1's table rows: metrics with min_n+ sets, the most one-sided first."""
    rows = sorted((r for r in res.values() if r[4] >= min_n), key=lambda r: -abs(r[3] / r[4] - 0.5))
    return [f'| {m.label} | {_fmt(m, W)} | {_fmt(m, L)} | {100 * hi / n:.0f}% | {n:,} |' for m, W, L, hi, n in rows]


MIXED = 'mixed'   # patches.MIXED: sets.patch when a set's games are on different patches


def _eras(con, tags):
    """The patch tags in go-live order (patches.go_live_utc; a tag not in the table goes last, by name)."""
    live = dict(con.execute('SELECT version, go_live_utc FROM patches'))
    return sorted(tags, key=lambda v: (live.get(v) is None, live.get(v) or '', v))


def era_pairs(con, sets, st):
    """(pairs, left) for the by-patch recount. pairs {patch: [(winner row, loser row)]}: a set on one patch (sets.patch)
    gives its set_stats rows; a 'mixed' set is split by games.patch, each part the sum of that patch's game_stats rows
    (the same counters per game), with the set's winner and loser. left: Counter of sets left out (untagged, or mixed
    with no per-game stats)."""
    spatch = dict(con.execute('SELECT set_key, patch FROM sets'))
    mixed = {k for k, *_ in sets if spatch.get(k) == MIXED}
    parts = C.defaultdict(lambda: C.defaultdict(lambda: C.defaultdict(dict)))   # set_key -> patch -> player -> {metric: sum}
    if mixed:
        q = ('SELECT gs.set_key, g.patch, gs.player_id, gs.metric, gs.value FROM game_stats gs JOIN games g ON g.replay_id = gs.replay_id '
             'WHERE g.patch IS NOT NULL AND g.patch != ?')
        for k, pt, p, m, v in con.execute(q, (MIXED,)):
            if k in mixed:
                row = parts[k][pt][p]; row[m] = row.get(m, 0) + (v or 0)
    pairs, left = C.defaultdict(list), C.Counter()
    for k, f, o, w, fm, om in sets:
        l = f if w == o else o
        pt = spatch.get(k)
        if not pt:
            left['untagged (no sets.patch)'] += 1
        elif pt == MIXED:
            if k not in parts: left['mixed, no per-game stats'] += 1
            for e, r in parts.get(k, {}).items():
                if r.get(w) and r.get(l): pairs[e].append((r[w], r[l]))
        else:
            a, b = st.get((k, w)), st.get((k, l))
            if a and b: pairs[pt].append((a, b))
    return pairs, left


def by_patch(con, moved=8, min_n=100):
    """The winner-vs-loser recount per patch era, as markdown: part 1's table for each era in go-live order, then the
    measures whose winner-higher share moved `moved`+ points between consecutive eras (each era against the one before
    it), counting only measures with `min_n`+ sets on both sides. Sets as in recount(): decided, not excluded."""
    sets, st, _ = _load(con)
    pairs, left = era_pairs(con, sets, st)
    eras = _eras(con, pairs)
    title = dict(con.execute('SELECT version, title FROM patches'))
    name = lambda e: f'{e} ({title[e]})' if title.get(e) else e
    out = ['# Findings recount by patch', '',
           f'{len(sets):,} decided sets (excluded sets left out), by patch era: sets.patch, or for a set whose games span two '
           "patches ('mixed') each era's games from games.patch and their per-game stats (such a set counts in both eras). "
           'Eras in go-live order; each is compared with the one before it.', '']
    out += [f'- {name(e)}: {len(pairs[e]):,} sets' for e in eras]
    out += [f'- Left out, {why}: {n:,}' for why, n in sorted(left.items())]
    res = {}
    for e in eras:
        res[e] = _winner_loser(pairs[e])
        out += ['', f'## {name(e)}: winner vs loser of the same set ({len(pairs[e]):,} sets)', '',
                '| Metric | Winners | Losers | Winner higher | Sets |', '|---|---|---|---|---|'] + _wl_table(res[e])
    out += ['', f'## Moved between eras: winner-higher share moved {moved}+ points', '',
            f'Measures with {min_n}+ sets (winner and loser differ) in both eras; each era against the one before it.']
    if len(eras) < 2:
        out += ['', 'Only one patch era in the data: nothing to compare.' if eras else 'No patch-tagged sets.']
    for a, b in zip(eras, eras[1:]):
        A, B = res[a], res[b]
        both = [k for k in B if B[k][4] >= min_n and A[k][4] >= min_n]
        rows = []
        for k in both:
            m, w0, l0, hi0, n0 = A[k]; _, w, l, hi, n = B[k]
            d = 100 * hi / n - 100 * hi0 / n0
            if abs(d) >= moved: rows.append((d, m, w0, l0, hi0, n0, w, l, hi, n))
        out += ['', f'### {name(a)} to {name(b)}', '', f'{len(both):,} measures with {min_n}+ sets in both eras; {len(rows)} moved {moved}+ points.']
        if rows:
            out += ['', f'| Metric | Moved | {a}: winners / losers | Winner higher | Sets | {b}: winners / losers | Winner higher | Sets |',
                    '|---|---|---|---|---|---|---|---|']
            for d, m, w0, l0, hi0, n0, w, l, hi, n in sorted(rows, key=lambda r: r[0]):
                out.append(f'| {m.label} | {d:+.0f} | {_fmt(m, w0)} / {_fmt(m, l0)} | {100 * hi0 / n0:.0f}% | {n0:,} | '
                           f'{_fmt(m, w)} / {_fmt(m, l)} | {100 * hi / n:.0f}% | {n:,} |')
    return '\n'.join(out) + '\n'


def _winner_called(predicted, verdict):
    """Whether a graded prediction called the winner; None when it doesn't count (seen before writing, no winner, not graded).
    Reviewers word it 'Right winner, ...', 'Right result ...', 'Right (winner and score)' or 'Correct (winner and score)' (T-284)."""
    v = verdict.strip().lower()
    if '(known' in predicted or 'not blind' in v or 'excluded' in v or not v: return None
    if v.startswith(('no winner', 'incomplete', 'not graded')): return None
    return v.startswith(('right winner', 'right result', 'right (winner', 'correct (winner', 'correct winner'))


def recount(con, min_sets=5, player=None):
    """The findings recount as markdown. player: the player in focus's player_id for the 'without' columns of parts 9-11
    (default paths.player_id(con))."""
    sets, st, notable = _load(con)
    out = [f'# Findings recount', '', f'{len(sets):,} decided sets (excluded sets left out).', '']
    pairs = [(st.get((k, w)), st.get((k, f if w == o else o))) for k, f, o, w, fm, om in sets]
    pairs = [(a, b) for a, b in pairs if a and b]
    # 1. winner vs loser
    out += ['## 1. Winner vs loser of the same set', '', '| Metric | Winners | Losers | Winner higher | Sets |', '|---|---|---|---|---|']
    WP, LP = M.pooled([a for a, _ in pairs]), M.pooled([b for _, b in pairs])   # pooled once, not per metric (T-107)
    out += _wl_table(_winner_loser(pairs))
    # 2. spectra
    sp = C.defaultdict(dict)
    for k, p, ax, s in con.execute('SELECT set_key, player_id, axis, score FROM spectra'):
        if s is not None: sp[(k, p)][ax] = s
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
            ok = _winner_called(str(r.get('predicted', '')), str(r.get('verdict', '')))
            if ok is not None: n += 1; right += ok
    out.append(f'- Graded blind predictions: right winner in {right:,} of {n:,} ({100 * right / n:.0f}%).' if n else '- No graded blind predictions.')
    # 4. notables vs everyone else
    sides = [((k, p), p in notable) for k, f, o, w, fm, om in sets for p in (f, o)]
    N = M.pooled([st[x] for x, nb in sides if nb and x in st]); R = M.pooled([st[x] for x, nb in sides if not nb and x in st])
    out += ['', '## 4. Notables vs everyone else', '', f"Notable player-sets {N['_sets']:,}, others {R['_sets']:,}.", '',
            '| Metric | Notables | Others |', '|---|---|---|']
    for m in _metrics():
        a, b = M.compute(m, N), M.compute(m, R)
        if a is not None and b is not None: out.append(f'| {m.label} | {_fmt(m, a)} | {_fmt(m, b)} |')
    # 5. notables vs their same-set (non-notable) opponents
    by = C.defaultdict(list)
    for k, f, o, w, fm, om in sets:
        for p, q in ((f, o), (o, f)):
            if p in notable and q not in notable and (k, p) in st and (k, q) in st:
                by[p].append((k, q, w == p))
    ok = {p: v for p, v in by.items() if len(v) >= min_sets}
    npairs = sum(len(v) for v in by.values())
    out += ['', f'## 5. Notables vs their same-set opponents ({npairs:,} sets of {len(by)} notables against non-notable opponents; '
                f'"higher": the {len(ok)} notables with {min_sets}+ such sets)', '',
            '| Metric | Notables | Opponents | Sets with a value | Notables higher than their opponents |', '|---|---|---|---|---|']
    NP = M.pooled([st[(k, p)] for p, v in by.items() for k, q, won in v])
    OP = M.pooled([st[(k, q)] for p, v in by.items() for k, q, won in v])
    rows = []
    okp = {p: (M.pooled([st[(k, p)] for k, q, won in v]), M.pooled([st[(k, q)] for k, q, won in v])) for p, v in ok.items()}
    for m in _metrics():
        hi = n = 0
        for p, (pp, qp) in okp.items():
            a, b = M.compute(m, pp), M.compute(m, qp)
            if a is None or b is None or a == b: continue
            n += 1; hi += a > b
        if n < 5: continue
        nv = sum(1 for p, v in by.items() for k, q, won in v if _v(m, st[(k, p)]) is not None and _v(m, st[(k, q)]) is not None)
        rows.append((abs(hi / n - 0.5), m, hi, n, nv))
    for _, m, hi, n, nv in sorted(rows, key=lambda r: -r[0]):
        out.append(f'| {m.label} | {_fmt(m, M.compute(m, NP))} | {_fmt(m, M.compute(m, OP))} | {nv:,} | {hi} of {n} ({100 * hi / n:.0f}%) |')
    # 6. spectra by MR band
    mrof = {}
    for k, f, o, w, fm, om in sets:
        mrof[(k, f)] = fm; mrof[(k, o)] = om
    sg = C.defaultdict(lambda: C.defaultdict(list))
    for k, f, o, w, fm, om in sets:
        for p in (f, o):
            for ax, x in sp.get((k, p), {}).items():
                sg[ax][band(mrof[(k, p)], p in notable)].append(x)
    out += ['', '## 6. Spectra by MR band', '', 'Mean score (player-sets), decided sets; MR at the start of the set, notables apart.', '',
            '| Axis | ' + ' | '.join(BANDS) + ' |', '|---' * (len(BANDS) + 1) + '|']
    for ax in sorted(sg):
        out.append(f'| {ax} | ' + ' | '.join(f'{sum(v) / len(v):.2f} ({len(v):,})' if v else '-' for v in (sg[ax][g] for g in BANDS)) + ' |')
    # 7. spectra: notables vs their same-set opponents
    out += ['', '## 7. Spectra: notables vs their same-set opponents', '',
            'Sets where the two scored differently: the share where the notable scored higher, in all such sets / sets the notable won / lost.', '',
            '| Axis | Notables | Opponents | Notable higher | Notable won | Notable lost |', '|---|---|---|---|---|---|']
    for ax in sorted(sg):
        a, b = [], []; c = {'all': [0, 0], 'won': [0, 0], 'lost': [0, 0]}
        for p, v in by.items():
            for k, q, won in v:
                x, y = sp.get((k, p), {}).get(ax), sp.get((k, q), {}).get(ax)
                if x is None or y is None: continue
                a.append(x); b.append(y)
                if x != y:
                    for g in ('all', 'won' if won else 'lost'):
                        c[g][0] += x > y; c[g][1] += 1
        if a:
            out.append(f'| {ax} | {sum(a) / len(a):.2f} | {sum(b) / len(b):.2f} | ' +
                       ' | '.join(f'{100 * h / n:.0f}% of {n:,}' if n else '-' for h, n in c.values()) + ' |')
    # 8. damage taken by lens, winner vs loser (registry: taken_dmg: <lens>, per game)
    out += ['', '## 8. Damage taken by lens: winner vs loser', '',
            '| Lens | Winners took per game | Losers took per game | Loser took more | Sets |', '|---|---|---|---|---|']
    for lens in M.LENSES:
        m = M.get(f'taken_dmg: {lens}')
        lo = n = 0
        for a, b in pairs:
            x, y = _v(m, a), _v(m, b)
            if x is None or y is None or x == y: continue
            n += 1; lo += y > x
        out.append(f'| {lens} | {_fmt0(M.compute(m, WP))} | {_fmt0(M.compute(m, LP))} | {100 * lo / n:.0f}% | {n:,} |' if n else f'| {lens} | - | - | - | 0 |')
    # 9-11. labels and archetypes (records); "without": the player in focus left out
    me = paths.player_id(con) if player is None else player
    who = paths.PLAYER or 'the player in focus'
    win = {k: w for k, f, o, w, fm, om in sets}
    cnt = C.defaultdict(lambda: [0, 0, 0, 0]); pairname = {}
    from spectra import RENAMED
    for k, p, lab, pair in con.execute('SELECT set_key, player_id, label, pair FROM style_labels'):
        if k not in win: continue
        lab = RENAMED.get(lab, lab); c = cnt[lab]; pairname[lab] = pair
        c[0] += 1; c[1] += win[k] == p
        if p != me: c[2] += 1; c[3] += win[k] == p
    out += ['', '## 9. Style labels: share won', '', f'Player-sets in decided sets; "without": {who}\'s player-sets left out.', '',
            f'| Pair | Label | Player-sets | Won | Without {who} | Won |', '|---|---|---|---|---|---|']
    for lab, c in sorted(cnt.items(), key=lambda x: (pairname[x[0]] or '', -x[1][0])):
        out.append(f'| {pairname[lab] or "-"} | {lab} | {c[0]:,} | {100 * c[1] / c[0]:.0f}% | {c[2]:,} | ' + (f'{100 * c[3] / c[2]:.0f}% |' if c[2] else '- |'))
    import player_archetype as PA
    arch = [r for r in con.execute('SELECT player_id, character, archetype, secondary, score, sets, sets_won, sets_decided FROM player_archetypes')
            if (r[5] or 0) >= PA.MIN_SETS]
    ag = C.defaultdict(lambda: [0, 0, 0, C.Counter()])
    for p, ch, a, sec, sc, n, w, d in arch:
        g = ag[a]; g[0] += 1; g[1] += w or 0; g[2] += d or 0; g[3][PA.confidence(sc or 0)] += 1
    tot = C.Counter(PA.confidence(r[4] or 0) for r in arch)
    out += ['', f'## 10. Player archetypes ({PA.MIN_SETS}+ sets on a character)', '',
            f"{len(arch):,} player-characters; confidence High {tot['High']}, Medium {tot['Medium']}, Low {tot['Low']}; "
            f"{sum(1 for r in arch if r[3])} split A / B.", '',
            '| Archetype | Players | Sets won | Sets decided | Won | High / Medium / Low |', '|---|---|---|---|---|---|']
    for a, g in sorted(ag.items(), key=lambda x: -x[1][0]):
        out.append(f"| {a} | {g[0]} | {g[1]:,} | {g[2]:,} | " + (f'{100 * g[1] / g[2]:.0f}%' if g[2] else '-') +
                   f" | {g[3]['High']} / {g[3]['Medium']} / {g[3]['Low']} |")
    for p, ch, a, sec, sc, n, w, d in arch:
        if p == me:
            out.append(f"- {who}: {ch} {a + (' / ' + sec if sec else '')} ({PA.confidence(sc or 0)}, {sc or 0:.2f}), "
                       f"{w or 0} of {d or 0} decided sets won ({n} sets).")
    ranked = {k: r for k, r in con.execute('SELECT set_key, ranked FROM sets')}
    rd = {(k, p): a for k, p, a in con.execute('SELECT set_key, player_id, archetype FROM reads')}
    fs = C.defaultdict(lambda: [0, 0, 0, 0])
    for k, f, o, w, fm, om in sets:
        for p in (f, o):
            a = rd.get((k, p))
            if not a or p == me: continue
            g = fs[a]; g[0] += 1; g[1] += w == p
            if ranked.get(k): g[2] += 1; g[3] += w == p
    out += ['', f'## 11. Set styles: share won (without {who})', '', 'Player-sets in decided sets (styles with 20+), all and ranked only.', '',
            '| Set style | Player-sets | Won | Ranked | Won |', '|---|---|---|---|---|']
    for a, g in sorted(fs.items(), key=lambda x: -x[1][0]):
        if g[0] >= 20:
            out.append(f'| {a} | {g[0]:,} | {100 * g[1] / g[0]:.0f}% | {g[2]:,} | ' + (f'{100 * g[3] / g[2]:.0f}% |' if g[2] else '- |'))
    return '\n'.join(out) + '\n'
