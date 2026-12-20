"""Report data section `strings` (2026-12-13): pressure and oki strings per comparison group.

Reads pressure_strings / oki_strings (shared_core_turns.py) for each column's (set, player) pairs and classifies each
string with the same rules as the structure and conditioning metrics (shared_core_structure._info), plus frame kills,
press counts and the opening sequence. Graduated from the scratch script behind the 2026-12-13 notable Cammy / Mai
structure report, so `report rebuild` refreshes its tables.

  ["section", "strings", {"part": P, "kind": "pressure" | "oki", "columns": [...]}]   (columns default to the spec's)
  part  profile   what the strings look like: presses, throws, shimmies, frame kills, landed, beaten, damage
        openings  the most common opening sequences (first presses; [x] = a frame kill), args.top (default 5)
        phase     first third of each set's strings against the last third (sets with 6+ strings)
        after     the next string after each outcome (throw landed, strike landed, blocked / whiffed, beaten)
        harvest   oki: the second half of the set after 2+ throws landed in the first half against sets where none landed
Percentages are of strings; (n) is the strings behind a cell. Sets come from the column's group (sets.focus_char /
opp_char, so a set with a mid-set character switch counts under the character played most, T-152).
"""
import collections as C
import os, sys

from . import sections as SX

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
import shared_core_structure as SC  # noqa: E402  (the string classification behind the sc_* metrics)

TABLES = {'pressure': 'pressure_strings', 'oki': 'oki_strings'}
OUTCOMES = (('throw', 'a throw landed'), ('strike', 'a strike landed'), ('none', 'blocked / whiffed'), ('beaten', 'the attacker got hit'))


def _load(ctx, kind, pairs):
    """{(set_key, player_id): [string info, in set order]} for the pairs, cached per kind."""
    cache = ctx.setdefault('strings_cache', {}).setdefault(kind, {})
    need = sorted({k for k, p in pairs if (k, p) not in cache})
    if need:
        con = ctx['con']
        con.execute('CREATE TEMP TABLE IF NOT EXISTS _rk (set_key TEXT PRIMARY KEY)'); con.execute('DELETE FROM _rk')
        con.executemany('INSERT OR IGNORE INTO _rk VALUES (?)', [(k,) for k in need])
        raw = C.defaultdict(lambda: C.defaultdict(list))
        for k, a, gn, no, idx, mv, kd, res, fol, dmg in con.execute(f"""
                SELECT s.set_key, s.attacker_id, g.game_no, s.string_no, s.idx, s.move, s.kind, s.result, s.follow, s.damage
                FROM {TABLES[kind]} s JOIN _rk USING (set_key) JOIN games g ON g.replay_id = s.replay_id
                ORDER BY s.set_key, s.attacker_id, g.game_no, s.string_no, s.idx"""):
            raw[(k, a)][(gn, no)].append(dict(idx=idx, move=mv or '?', kind=kd, result=res, follow=fol, damage=dmg))
        for k in need:   # every pair of a loaded set gets an entry, so the set isn't queried again
            for p in {p for kk, p in pairs if kk == k} | {a for (kk, a) in raw if kk == k}:
                cache[(k, p)] = [i for i in (_info(v) for _, v in sorted(raw[(k, p)].items())) if i]
    return {x: cache.get(x, []) for x in pairs}


def load(con, kind, pairs):
    """{(set_key, player_id): [string info, in set order]} outside a report (focus.py reads the oki shares; 2026-12-15)."""
    return _load({'con': con}, kind, pairs)


def _info(rows):
    i = SC._info(rows)
    if not i:
        return None
    p = [r for r in rows if r['kind'] not in SC.NOT_PRESS]
    res = [r['result'] for r in p]
    i['outcome'] = 'beaten' if 'got hit' in res else 'throw' if i['throw_landed'] else 'strike' if i['landed'] else 'none'
    i['presses'] = len(p)
    i['frame_kill'] = any(r['kind'] == 'frame kill' for r in rows)
    seq, n = [], 0
    for r in rows:
        if r['kind'] == 'approach':   # Drive Rush and other approaches: in the sequence, not a press
            if seq or n: seq.append(r['move'])
            continue
        if r['kind'] == 'frame kill':
            seq.append(f"[{r['move']}]"); continue
        seq.append('throw' if r['move'].startswith('Throw') else r['move']); n += 1
        if n == 3: break
    i['opening'] = ' > '.join(seq[:3])   # the first three steps (presses, approaches, frame kills)
    return i


def _pct(a, b):
    return f'{100 * a / b:.0f}%' if b else '-'


def _mix(xs, kind):
    n = len(xs)
    throw = (lambda x: x['opens_throw']) if kind == 'oki' else (lambda x: x['later_throw'])
    return dict(n=n, multi=_pct(sum(x['presses'] >= 2 for x in xs), n), opens_throw=_pct(sum(x['opens_throw'] for x in xs), n),
                later_throw=_pct(sum(x['later_throw'] for x in xs), n), throw=_pct(sum(throw(x) for x in xs), n),
                shimmy=_pct(sum(x['shimmy'] for x in xs), n), frame_kill=_pct(sum(x['frame_kill'] for x in xs), n),
                landed=_pct(sum(x['landed'] for x in xs), n), beaten=_pct(sum(x['outcome'] == 'beaten' for x in xs), n),
                damage=f"{sum(x['damage'] for x in xs) / n:.0f}" if n else '-')


def section(ctx, part='profile', kind='oki', top=5, **a):
    if kind not in TABLES: raise ValueError(f'strings: kind must be pressure or oki, not {kind!r}')
    cols = SX.columns(ctx, a); H = [SX.label(ctx, c) for c in cols]
    groups = []
    for c in cols:
        pairs = SX.select(ctx, c); S = _load(ctx, kind, pairs)
        groups.append([q for q in (S[x] for x in pairs) if q])
    throw_row = 'Opens with a throw' if kind == 'oki' else 'Throw later in the string'
    if part == 'profile':
        M = [_mix([x for q in g for x in q], kind) for g in groups]
        rows = [['Sets / strings'] + [f'{len(g):,} / {m["n"]:,}' for g, m in zip(groups, M)],
                ['Two or more presses'] + [m['multi'] for m in M]]
        if kind == 'oki': rows += [['Opens with a throw'] + [m['opens_throw'] for m in M]]
        rows += [['Throw later in the string'] + [m['later_throw'] for m in M]]
        rows += [[lab] + [m[k] for m in M] for lab, k in (('Shimmy', 'shimmy'),) + ((('Frame kill before the string', 'frame_kill'),) if kind == 'oki' else ()) + (
                                                         ('Landed (strike or throw)', 'landed'), ('Attacker got hit', 'beaten'), ('Damage per string', 'damage'))]
        return [['table', [''] + H, rows]]
    if part == 'openings':
        tops = [C.Counter(x['opening'] for q in g for x in q if ' > ' in x['opening']).most_common(top) for g in groups]
        rows = [[f'#{i + 1}'] + [f'{t[i][0]} ({t[i][1]})' if i < len(t) else '' for t in tops] for i in range(top)]
        return [['table', ['Opening'] + H, rows], ['note', 'The first three steps of strings with two or more (presses, Drive Rush and other approaches, frame kills in [ ]); numbers in brackets are strings.']]
    if part == 'phase':
        E, L = [], []
        for g in groups:
            e, l = [], []
            for q in g:
                if len(q) < SC.MIN_STRINGS: continue
                k = len(q) // 3; e += q[:k]; l += q[-k:]
            E.append(_mix(e, kind)); L.append(_mix(l, kind))
        labs = tuple(x for x in ((throw_row, 'throw'), ('Shimmy', 'shimmy'), ('Frame kill before the string', 'frame_kill'), ('Landed', 'landed'),
                                 ('Damage per string', 'damage')) if kind == 'oki' or x[1] != 'frame_kill')
        rows = [[lab] + [f'{e[k]} → {l[k]}' for e, l in zip(E, L)] for lab, k in labs]
        rows.append(['Strings (each third)'] + [f'{e["n"]:,} / {l["n"]:,}' for e, l in zip(E, L)])
        return [['table', ['First third → last third of the set'] + H, rows]]
    if part == 'after':
        T = []
        for g in groups:
            tr = C.defaultdict(list)
            for q in g:
                for x, y in zip(q, q[1:]): tr[x['outcome']].append(y)
            T.append({o: _mix(v, kind) for o, v in tr.items()})
        rows = []
        for lab, k in ((throw_row, 'throw'), ('Shimmy', 'shimmy'), ('Frame kill before the string', 'frame_kill'), ('Landed', 'landed')):
            if kind == 'pressure' and k == 'frame_kill': continue
            for o, olab in OUTCOMES:
                rows.append([f'{lab}, after {olab}'] + [f"{t[o][k]} ({t[o]['n']:,})" if o in t else '-' for t in T])
        return [['table', ['Next string'] + H, rows], ['note', 'Numbers in brackets are how many strings followed that outcome.']]
    if part == 'harvest':
        R = []
        for g in groups:
            sp = {'cond': [], 'nocond': []}
            for q in g:
                if len(q) < SC.MIN_STRINGS: continue
                h = len(q) // 2; e = sum(x['throw_landed'] for x in q[:h])
                key = 'cond' if e >= 2 else 'nocond' if e == 0 else None
                if key: sp[key] += q[h:]
            R.append({k: _mix(v, kind) for k, v in sp.items()})
        rows = []
        for lab, k in ((throw_row, 'throw'), ('Landed', 'landed'), ('Damage per string', 'damage')):
            for c, clab in (('cond', '2+ throws landed in the first half'), ('nocond', 'no throw landed in the first half')):
                rows.append([f'{lab}: {clab}'] + [f"{r[c][k]} ({r[c]['n']:,})" for r in R])
        return [['table', ['Second half of the set'] + H, rows],
                ['note', 'Throws landed in the first half of the set (strings of the same kind), then the second half measured. Sets with 6+ strings.']]
    raise ValueError(f'strings: unknown part {part!r} (profile, openings, phase, after, harvest)')


SECTIONS = {'strings': lambda ctx, **a: section(ctx, **a)}
