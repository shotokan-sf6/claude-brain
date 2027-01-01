"""What better combo routing is worth: damage, Drive, oki and corner carry. Conversion rate held at the player's own.
  py optimize_combos.py gap   --player CFN|player_id:N --char Terry [--ref notable|1800|1600-1799] [--bar 395] [--split-test 20]
  py optimize_combos.py improve --player CFN --char Terry [--top 6] [--min 5] [--checker SCRIPT]     the player's most common combos, and for each situation the
                        best overall, most damage, best oki and most corner carry, with the reason. Suggested routes are ones 1800+ and notable players use. --checker: a script
                        that takes a route (--char, --ch, --pc, --corner, --json) and says whether it connects; with it, built routes are suggested too
  py optimize_combos.py route --char Terry --button 2MP [--kind clean|counter|punish] [--zone midscreen|corner] [--player ...]"""
import argparse, collections as C
import numpy as np
from optimize_core import *
ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['gap', 'route', 'improve']); add_args(ap)
ap.add_argument('--button'); ap.add_argument('--kind', default='clean'); ap.add_argument('--zone'); ap.add_argument('--top', type=int, default=6); ap.add_argument('--checker'); ap.add_argument('--min', type=int, default=5); A = ap.parse_args()
CONFIRM = {b for ch, b in q("select char,button from confirm_windows where kind='cancel' and confirmable=1") if re.sub(r'[. ]', '', ch).lower() == re.sub(r'[. ]', '', A.char or '').lower()}
x = Ctx(A); OKI, POS = oki_table(A.char), position_table(); H = combos(x, A.char, OKI, POS)
if A.split_test: H = [h for h in H if h.pid == x.pid]
val = lambda h, bar=None: h.dmg-(A.bar if bar is None else bar)*h.bars+h.oki+h.pos

def tables():
    print('oki, opponent not cornered:', ', '.join(f'{k} {v[0]:+.0f}+-{v[1]:.0f} ({v[3]})' for k, v in OKI.items()))
    print('position, health by squares to the wall behind the opponent:', ', '.join(f'{u/2:g}: {position(POS, u):+.0f}' for u in (0, 2, 4, 6, 8, 10, 12)))
def gap(quiet=False):
    L = [(x.side(h.set, h.pid), h) for h in H]; me = [h for s, h in L if s == 0]; rf = [h for s, h in L if s == 1]
    if not me or not rf: sys.exit('no hits for the player or the reference')
    cells = sorted({(h.start, h.kind, h.zone) for h in me}); ix = {k: i for i, k in enumerate(cells)}; rd = x.rounds(A.char)
    def mat(l, extra=()):    # hits, combos without super, damage, bars, oki, position
        g = {}
        for k in list(extra)+[x.cluster(h.set, h.pid) for h in l]: g.setdefault(k, len(g))
        M = np.zeros((len(g), len(cells), 6))
        for h in l:
            i = ix.get((h.start, h.kind, h.zone))
            if i is None: continue
            z = M[g[x.cluster(h.set, h.pid)], i]; z[0] += h.n > 1
            if h.n > 1 and h.super == 0: z[1:] += (1, h.dmg, h.bars, h.oki, h.pos)
        return M, g
    P, g = mat(me, rd); N, _ = mat(rf); R = np.array([[rd[k]] for k in g], float); PR = boot(np.concatenate([P.reshape(len(P), -1), R], 1), 1); r = PR[:, -1]; p = PR[:, :-1].reshape(B+1, len(cells), 6); n = boot(N, 2)
    use = (p[0, :, 1] >= 8) & (n[0, :, 1] >= 8)
    if not use.any(): sys.exit('too few combos in common')
    p, n, uc = p[:, use], n[:, use], [k for k, u in zip(cells, use) if u]
    with np.errstate(all='ignore'): d = np.nan_to_num(n[..., 2:]/n[..., 1:2]-p[..., 2:]/p[..., 1:2])*(p[..., :1]/r[:, None, None])      # a round, by part
    tot = lambda bar: d[..., 0]-bar*d[..., 1]+d[..., 2]+d[..., 3]
    if quiet: t = tot(A.bar).sum(1); return (t[0],)+rng95(t)
    print(f'{A.char}, player {x.pid}: {r[0]:.0f} rounds, {len(rd)} sets, {p[0, :, 1].sum():.0f} combos used | reference {A.ref}: {len({h.pid for h in rf})} players, {n[0, :, 1].sum():.0f} combos'); tables()
    print('\nRouting gap to the reference, damage a round (95% range). Plus = the reference gets more')
    print('  damage  ', ci(d[..., 0].sum(1))); print('  oki     ', ci(d[..., 2].sum(1))); print('  position', ci(d[..., 3].sum(1))); print('  Drive bars spent', ci(d[..., 1].sum(1), 2))
    for bar in dict.fromkeys((A.bar, 83.)): print(f'  TOTAL at {bar:g} a bar', ci(tot(bar).sum(1)))
    t = tot(A.bar); a = lambda m, i: (m[0, i, 2]-A.bar*m[0, i, 3]+m[0, i, 4]+m[0, i, 5])/m[0, i, 1]
    print('\nby starter: combos you/ref | worth of one combo you v ref | damage, bars, oki, position a round | total a round (* = clear of zero)')
    for i in np.argsort(-t[0])[:16]:
        lo, _ = rng95(t[:, i]); print(f"  {' '.join(uc[i]):30} {p[0, i, 1]:4.0f}/{n[0, i, 1]:<4.0f} | {a(p, i):5.0f} v {a(n, i):5.0f} | {d[0, i, 0]:+4.0f} {d[0, i, 1]:+.2f} {d[0, i, 2]:+4.0f} {d[0, i, 3]:+4.0f} | {ci(t[:, i])}"+(' *' if lo > 0 else ''))
def route():
    l = [h for h in H if h.start == A.button and h.kind.startswith(A.kind) and (not A.zone or h.zone == A.zone)]
    if not l: sys.exit('no such hits')
    one = [h.dmg for h in l if h.n == 1]; s = np.mean(one) if one else 0; rd = sum(x.rounds(A.char).values()) if x.pid else 0; mine = sum(h.pid == x.pid and h.n > 1 for h in l)
    print(f"{A.char} {A.button} {A.kind} {A.zone or 'any position'}: {len(l)} hits, {100*np.mean([h.n > 1 for h in l]):.0f}% became a combo; single hit {s:.0f}; Drive bar {A.bar:g}"+(f'; the player: {mine} combos in {rd:.0f} rounds' if x.pid else '')); tables()
    R = C.defaultdict(list)
    for h in l:
        if h.n > 1 and h.super == 0: R[h.route].append(h)
    print('seen/yours | damage  bars  oki  position | WORTH at %g | at 83 | route   (under 5 seen: a hint)' % A.bar)
    for k, v in sorted([z for z in R.items() if len(z[1]) >= 2], key=lambda z: -np.mean([val(h) for h in z[1]]))[:25]:
        m = lambda f: np.mean([f(h) for h in v]); print(f"{len(v):4}/{sum(h.pid == x.pid for h in v):<4} | {m(lambda h: h.dmg):5.0f} {m(lambda h: h.bars):4.1f} {m(lambda h: h.oki):+5.0f} {m(lambda h: h.pos):+5.0f} | {m(val):5.0f} | {m(lambda h: val(h, 83)):5.0f} | {k}")
LIGHT = re.compile(r'[2456]L[PK]')
def written(rt):
    """a stored route as we write combos: "," = link, ">" = cancel, specials with their input"""
    from shotokan import capcom
    o = ''; prev = None
    for t in rt.split(' > '):
        nrm = NORMAL.fullmatch(t); name = {'DRC': 'Drive Rush', 'DR': 'raw Drive Rush'}.get(t, t)
        if not nrm and name == t:
            e = capcom.measured_entry(A.char, t) if 'burnout' not in t else None; i = (e or {}).get('input')
            if i and i not in t and '~' not in t: name = f'{t} ({i})'
        link = prev and nrm and not prev.startswith('DR') and not (LIGHT.fullmatch(t) and LIGHT.fullmatch(prev))
        o += name if not prev else (', ' if link else ' > ')+name; prev = t
    return o
def unsafe(k):
    """None, or why a route can't be advised: on a clean or counter hit, a button that can't be confirmed, cancelled straight into a move that is unsafe on block"""
    from shotokan import framedata
    st, kind, _, rt = k; t = rt.split(' > ')[1]
    if kind == 'punish counter' or NORMAL.fullmatch(t) or t.startswith('DR') or (st in CONFIRM and st != '2MK'): return None
    a = framedata.lookup(A.char, t, 'block_adv')[0]
    return f'the block advantage of {t} is not known' if a is None else f'{t} is {a:+.0f} on block' if a < -3 else None
def typed(rt):
    """a stored route as a route checker reads it: 'DRC 2HP', '5HP~HK', names for specials"""
    o = []
    for t in rt.split(' > '):
        m = re.search(r'\(([2456]?[LMH][PK]~[^)]*)\)', t)
        if m and o and o[-1].split()[-1] == m[1].split('~')[0]: o[-1] = o[-1][:len(o[-1])-len(o[-1].split()[-1])]+m[1]
        elif o and o[-1] in ('DRC', 'DR'): o[-1] += ' '+t
        else: o.append(m[1] if m else t)
    return ' > '.join(o)
def check(rt, kind, zn):
    import subprocess, json
    a = [sys.executable, A.checker, typed(rt), '--char', A.char.lower(), '--json']+(['--ch'] if kind == 'counter hit' else ['--pc'] if kind == 'punish counter' else [])+(['--corner'] if zn == 'corner' else [])
    try: return json.loads(subprocess.run(a, capture_output=True, text=True, encoding='utf8', timeout=20).stdout)
    except Exception: return None
def build(sit, R, L, stat, limit=60):
    """Routes nobody landed from this spot, joined from two real ones at a pair of moves they share; only those the checker says connect."""
    from concurrent.futures import ThreadPoolExecutor
    heads = [(k[3].split(' > '), len(v)) for k, v in R.items() if k[:3] == sit and len(v) >= 3]; seen = {k[3] for k in R if k[:3] == sit}; tails = C.defaultdict(dict)
    for k, v in R.items():
        if k[2] != sit[2] or len(v) < 3: continue
        t = k[3].split(' > ')
        for i in range(1, len(t)-1): tails[t[i-1], t[i]].setdefault(tuple(t[i+1:]), stat(k))
    cand = {}
    for h, _ in heads:
        for i in range(1, len(h)):
            for t, d in tails.get((h[i-1], h[i]), {}).items():
                rt = ' > '.join(h[:i+1]+list(t))
                if rt in seen or len(h[:i+1])+len(t) > 9 or rt.count('DRC') > 1 or 'burnout' in rt or rt.count('(OD)') > 1 or unsafe(sit+(rt,)): continue
                if rt not in cand or d['worth'](A.bar) > cand[rt]['worth'](A.bar): cand[rt] = d
    top = sorted(cand, key=lambda z: -cand[z]['worth'](A.bar))[:limit]
    with ThreadPoolExecutor(8) as ex: got = list(ex.map(lambda z: check(z, sit[1], sit[2]), top))
    o = []
    for rt, g in zip(top, got):
        if not g or g.get('status') != 'works' or not g.get('damage'): continue
        d = cand[rt]; reach = (g.get('spacing') or {}).get('max')
        if reach is not None and reach < .3: continue
        z = dict(k=sit+(rt,), route=rt, n=0, players=0, dmg=g['damage'], bars=g.get('drive_used', 0), oki=d['oki'], kd=d['kd'], carry=d['carry'], pos=d['pos'], dist=reach or 0, no=None, frm=d['route'],
                 tight=min((l['leeway'] for l in g['links'] if l.get('how') == 'link' and l.get('leeway') is not None), default=None))
        z['worth'] = lambda bar, z=z: z['dmg']-bar*z['bars']+z['oki']+z['pos']; o.append(z)
    return o
def improve():
    """Same starter, hit kind and place only, so every route offered has been seen landing from that very situation."""
    L = [h for h in H if h.n > 1 and h.super == 0 and not h.install and ' > ' in h.route]; me = [h for h in L if h.pid == x.pid]; rd = sum(x.rounds(A.char).values())
    if not me or not rd: sys.exit('no combos for that player')
    R = C.defaultdict(list); mine = C.defaultdict(C.Counter); starts = C.defaultdict(list)
    for h in L: R[h.start, h.kind, h.zone, h.route].append(h)
    for h in me:
        mine[h.start, h.zone, h.route][h.kind] += 1
        if h.b0 is not None: starts[h.start, h.kind, h.zone].append(h.b0)      # carry is valued from where the player's own hits start, for every route alike
    memo = {}; strong = lambda h: h.pid != x.pid and (h.pid in x.nota or (x.mr.get((h.set, h.pid)) or 0) >= 1800); spot = C.Counter((h.start, h.kind, h.zone) for h in L if strong(h))
    def stat(k):
        if k in memo: return memo[k]
        v = R[k]; m = lambda f: float(np.mean([f(h) for h in v])); al = [h.b0-h.b1 for h in v if h.b0 is not None and h.b1 is not None]; ca = float(np.mean((k[2] == 'midscreen' and [h.b0-h.b1 for h in v if h.b0 is not None and h.b1 is not None and h.b1 > .3]) or al or [0.]))
        kd = [h.kd for h in v if h.kd]; d = memo[k] = dict(k=k, route=k[3], n=len(v), players=len({h.pid for h in v}), dmg=m(lambda h: h.dmg), bars=m(lambda h: h.bars), oki=m(lambda h: h.oki), carry=ca/2,
            pos=float(np.mean([position(POS, max(0, b-ca))-position(POS, b) for b in starts.get(k[:3]) or [6.]])), kd=int(np.median(kd)) if len(kd)*2 > len(v) else None, dist=float(np.median([h.dist or 0 for h in v]))/2, no=unsafe(k), top=sum(map(strong, v)), topp=len({h.pid for h in v if strong(h)}))
        d['worth'] = lambda bar: d['dmg']-bar*d['bars']+d['oki']+d['pos']; return d
    W = lambda z: z['worth'](A.bar)
    line = lambda s: f"{s['dmg']:.0f} damage, {s['bars']:.1f} bars, "+(f"knockdown +{s['kd']} (oki {s['oki']:+.0f})" if s['kd'] else 'no knockdown')+f", carry {s['carry']:.1f} squares ({s['pos']:+.0f}), worth {W(s):.0f}"
    def why(a, b):
        w = [(a['dmg']-b['dmg'], 'damage'), (-A.bar*(a['bars']-b['bars']), f"Drive ({a['bars']-b['bars']:+.1f} bars)"), (a['oki']-b['oki'], 'oki'), (a['pos']-b['pos'], 'corner carry')]
        return ', '.join(f'{t} {v:+.0f}' for v, t in sorted(w, key=lambda z: -abs(z[0])) if abs(v) >= 25) or 'about the same in every part'
    def pools(sit):
        a = [stat(z) for z in R if z[:3] == sit and len(R[z]) >= 3]; ok = [z for z in a if not z['no']]; use = lambda z: z['top'] >= A.min and z['topp'] >= 2 and (z['top'] >= .05*spot[sit] or (z['top'] >= 10 and z['topp'] >= 3))
        return [z for z in ok if use(z)], [z for z in ok if not use(z)], [z for z in a if z['no']]
    used = len(me); top = sorted(mine.items(), key=lambda z: -sum(z[1].values()))[:A.top]; tot = 0
    print(f"{A.char}, player {x.pid}: {rd:.0f} rounds, {used} combos from a normal (no super, no kills, no installs). Drive bar {A.bar:g}. Suggested routes: common at 1800+ and among notables since {A.since} (landed {A.min}+ times by 2+ of them, and 5%+ of their combos there or 10+ times by 3+), from the same starter, hit and place; numbers from every player's uses."); tables()
    for j, ((st, zn, rt), kinds) in enumerate(top, 1):
        c_ = sum(kinds.values()); kind = kinds.most_common(1)[0][0]; s = stat((st, kind, zn, rt)); good, few, bad = pools((st, kind, zn))
        print(f"\n{j}. {written(rt)}, {zn}\n   used {c_} times ({c_/rd:.2f} a round, {100*c_/used:.0f}% of combos): {', '.join(f'{k} {v}' for k, v in kinds.most_common())}\n   on {kind}: {line(s)}")
        if s['no']: print(f"   note: {st} can't be confirmed and {s['no']}, so this one is a risk when blocked")
        if any(z[:3] == (st, kind, zn) and z[3].startswith(rt+' > ') and len(R[z]) >= 3 for z in R): print('   also the start of a longer route: some of these are likely drops')
        if not good: print('   no route seen often enough to compare'); continue
        pick = [('Best overall', max(good, key=W)), ('Most damage', max(good, key=lambda z: z['dmg'])), ('Best oki', max(good, key=lambda z: (round(z['oki']), W(z))))]
        if zn != 'corner': pick.append(('Most corner carry', max(good, key=lambda z: z['carry'])))
        pick.append(('Best overall if a bar is worth 83', max(good, key=lambda z: z['worth'](83.)))); free = [z for z in good if z['bars'] < .3]
        if free and pick[0][1]['bars'] >= .3: pick.append(('Best without Drive', max(free, key=W)))
        seen = {}
        for t, z in pick:
            if z['route'] in seen:
                if t[:12] != 'Best overall': print(f"   {t}: same as {seen[z['route']]}")
                continue
            seen[z['route']] = t[0].lower()+t[1:]
            if z['route'] == rt: print(f'   {t}: the one already used'); continue
            d = W(z)-W(s); print(f"   {t}: {written(z['route'])}\n      {line(z)}; 1800+ and notables: {z['top']} times, {z['topp']} players, {100*z['top']/max(spot[z['k'][:3]], 1):.0f}% of their combos here; from {z['dist']:.1f} squares\n      {d:+.0f} a combo, {d*kinds[kind]/rd:+.0f} a round: {why(z, s)}")
        b = pick[0][1]; h = max(few, key=W, default=None)
        if h and W(h) > W(b)+100: print(f"   Seen, but not common at 1800+ ({h['n']} times, {h['players']} player{'s' if h['players'] > 1 else ''} in all): {written(h['route'])}, worth {W(h):.0f}")
        if A.checker:
            bl = build((st, kind, zn), R, L, stat); z = max(bl, key=W, default=None)
            if z and W(z) > max(W(b), W(s))+50:
                print(f"   BUILT, not seen in a match: {written(z['route'])}\n      {line(z)}; connects and does this damage by the route checker; oki and carry are those of {written(z['frm'])}; first hit within {z['dist']:.1f} squares"+(f", tightest link {z['tight']+4} frames with the buffer" if z['tight'] is not None else '')+f"\n      {W(z)-W(s):+.0f} a combo over the one used, {W(z)-W(b):+.0f} over the best one seen: {why(z, b)}. Try it in training mode first")
            else: print('   Built routes: none beat the best one seen')
        r = max(bad, key=W, default=None)
        if r and W(r) > W(b): print(f"   Left out: {written(r['route'])}, worth {W(r):.0f} on hit, but {st} can't be confirmed and {r['no']}")
        for k, v in kinds.most_common():
            g = pools((st, k, zn))[0]
            if not g: continue
            z = max(g, key=W); d = max(W(z)-W(stat((st, k, zn, rt))), 0); tot += d*v/rd
            if k != kind and v >= 10: print(f"   On {k} ({v}): "+('the one already used is best' if z['route'] == rt else f"best overall {written(z['route'])}, {d:+.0f} a combo"))
    print(f'\nAll {len(top)} swapped for the best overall: {tot:+.0f} a round, if every one lands')
if A.split_test: null_report('routing gap', [gap(True) for _ in x.splits(A.split_test, A.seed)])
elif A.mode == 'gap': gap()
elif A.mode == 'improve': improve()
else: route()
