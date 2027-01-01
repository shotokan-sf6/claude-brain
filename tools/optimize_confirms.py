"""What confirming more hits is worth: Drive Rush cancels, special / super cancels and links. Combo worth held at the player's own.
  py optimize_confirms.py bands --player CFN|player_id:N --char Terry [--bar 395]     every confirmable starter (cancel and link): what it is worth a round for
                        the player, each MR band and the notables, and where the gap comes from
  py optimize_confirms.py gap  --player CFN|player_id:N --char Terry [--ref notable|1800|1600-1799] [--bar 395] [--split-test 20]
  py optimize_confirms.py even --q 45 --e 777 --upgrade 706 [--points 10] [--blocks 2.2] [--block-cost 290]     confirms against a better combo, one button"""
import argparse, re, sys, collections as C, bisect
import numpy as np
from optimize_core import *
ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['gap', 'even', 'bands']); add_args(ap)
for n, d in (('--q', 45.), ('--e', 777.), ('--upgrade', 706.), ('--points', 10.), ('--blocks', 2.2), ('--block-cost', 290.)): ap.add_argument(n, type=float, default=d)
A = ap.parse_args()
if A.mode == 'even':
    k, dq = A.q/100, A.points/100; up = k*A.upgrade; h = dq*A.e; b = dq*A.blocks*A.block_cost
    print(f'better combo (+{A.upgrade:g}) at {A.q:g}% converted: {up:+.0f} a hit\n{A.points:g} more points on hit: {h:+.0f} a hit = {h/k:.0f} more combo worth\n{A.points:g} fewer points of Drive Rush into block: {b:+.0f} a hit\nboth: {h+b:+.0f} a hit = {(h+b)/k:.0f} more combo worth')
    for n, v in (('on hit alone', A.e), ('on hit and off block together', A.e+A.blocks*A.block_cost)): z = 100*up/v; print(f'break-even, {n}: {z:.0f} points'+(f' (more than the {100-A.q:.0f} left: the combo wins)' if z > 100-A.q else ''))
    sys.exit()

TY = ['drive rush', 'special', 'link', 'other combo']          # special = special or super cancel
x = Ctx(A); OKI, POS = oki_table(A.char), position_table()
key = lambda s: re.sub(r'[. ]', '', s).lower()
WIN = C.defaultdict(set)
for ch, b, kd, ok in q("select char,button,kind,confirmable from confirm_windows"):
    if key(ch) == key(A.char) and ok: WIN[b].add(kd)
def first(h):                                                  # how a combo went on from its first hit
    t = h.route.split(' > ')[1] if ' > ' in h.route else ''
    return 0 if t.startswith('DR') else 2 if NORMAL.fullmatch(t) else 3 if '~' in t else 1 if t else None
def typ(nk, cancel, hit, linked):
    if nk == 'drive rush': return 0
    if nk in ('special', 'super'): return 1 if cancel or nk == 'super' else None
    if nk == 'normal': return 2 if linked or not hit else None
    return 3 if nk == 'target combo' else None
CH = [(k, p, b, hit, typ(nk, cn, hit, ln), r, rd, f) for k, p, b, hit, nk, cn, ln, r, rd, f in q("select set_key,player_id,button,hit,next_kind,cancel,linked,replay_id,round,frame from confirm_chances where char=? and kind='button' and coalesce(punish,0)=0 and coalesce(start_kind,'') not in('punish counter') and coalesce(burnout,0)=0", A.char) if (k, p) in x.mr and NORMAL.fullmatch(b or '')]
HT = [h for h in combos(x, A.char, OKI, POS) if h.kind != 'punish counter']

def block_values():
    """health and Drive 6 s after a block, each choice less doing nothing, same player; up to 600 sets"""
    l = [z for z in CH if not z[3]]; ks = sorted({z[0] for z in l}); ks = set(np.array(ks)[np.random.default_rng(3).permutation(len(ks))[:600]].tolist()); S = C.defaultdict(list); kl = sorted(ks)
    for i in range(0, len(kl), 300):
        b = kl[i:i+300]
        for r, rd, *v in c.execute(f"select replay_id,round,frame,p1_hp,p2_hp,p1_drive,p2_drive from round_states where set_key in({','.join('?'*len(b))}) and p1_hp is not null and p2_hp is not null order by replay_id,round,frame", b): S[r, rd].append(v)
    F = {k: [v[0] for v in s] for k, s in S.items()}; p1 = dict(q("select replay_id,p1_player_id from games")); d = C.defaultdict(lambda: C.defaultdict(list))
    for k, p, b, hit, t, r, rd, f in l:
        s = S.get((r, rd))
        if not s or t == 3: continue
        i = bisect.bisect_right(F[r, rd], f-3)-1; j = bisect.bisect_right(F[r, rd], f+360)-1
        if i < 0: continue
        u, v = s[i], s[j]; sg = 1 if p1.get(r) == p else -1; d[p][t].append((sg*((v[1]-u[1])-(v[2]-u[2])), sg*((v[3] or 0)-(u[3] or 0)-(v[4] or 0)+(u[4] or 0))/10000))
    o = {}; g = np.random.default_rng(4)
    for t in (0, 1, 2):
        v = [(len(e[t])*len(e[None])/(len(e[t])+len(e[None])), np.mean(e[t], 0)-np.mean(e[None], 0)) for e in d.values() if e.get(t) and e.get(None)]
        if len(v) < 5: continue
        w = np.array([z[0] for z in v]); e = np.array([z[1] for z in v]); ix = np.vstack([np.arange(len(w)), g.integers(0, len(w), (B, len(w)))]); o[t] = (w[ix][:, :, None]*e[ix]).sum(1)/w[ix].sum(1)[:, None], len(v)
    return o
V = block_values()
if A.split_test: CH = [z for z in CH if z[1] == x.pid]; HT = [h for h in HT if h.pid == x.pid]

def gap(quiet=False):
    me = [z for z in CH if x.side(z[0], z[1]) == 0]; rf = [z for z in CH if x.side(z[0], z[1]) == 1]; rd = x.rounds(A.char)
    if not me or not rf: sys.exit('no chances for the player or the reference')
    bt = sorted({z[2] for z in me}); ix = {b: i for i, b in enumerate(bt)}; n = len(bt)
    def mat(l, keys=()):       # hits, hits by type, blocks, blocks by type
        g = {}
        for k in list(keys)+[x.cluster(z[0], z[1]) for z in l]: g.setdefault(k, len(g))
        M = np.zeros((len(g), n, 10))
        for z in l:
            i = ix.get(z[2])
            if i is None: continue
            m = M[g[x.cluster(z[0], z[1])], i]; o = 0 if z[3] else 5; m[o] += 1
            if z[4] is not None: m[o+1+z[4]] += 1
        return M, g
    P, g = mat(me, rd); N, _ = mat(rf); E = np.zeros((len(g), n, 4, 3)); O = np.zeros((n, 2)); EA = np.zeros((n, 4, 3))    # combo worth by type: count, worth before Drive, bars
    for h in HT:
        i = ix.get(h.start)
        if i is None or x.side(h.set, h.pid) is None: continue
        if h.n == 1: O[i] += (1, h.dmg); continue
        t = first(h)
        if t is None or h.super: continue
        v = (1, h.dmg+h.oki+h.pos, h.bars); EA[i, t] += v
        if x.side(h.set, h.pid) == 0 and h.set in g: E[g[h.set], i, t] += v
    R = np.array([rd[k] for k in g], float); Z = boot(np.concatenate([P.reshape(len(P), -1), E.reshape(len(E), -1), R[:, None]], 1), 1); r = Z[:, -1]; p = Z[:, :n*10].reshape(B+1, n, 10); e = Z[:, n*10:-1].reshape(B+1, n, 4, 3); m = boot(N, 2)
    one = np.where(O[:, 0] > 0, O[:, 1]/np.maximum(O[:, 0], 1), 0)
    own = e[0, :, :, 0] >= 8; src = np.where(own[None, :, :, None], e, EA[None])          # the player's own worth with 8+ combos, else everyone's compared
    def worth(bar): return np.where(src[..., 0] > 0, (src[..., 1]-bar*src[..., 2])/np.maximum(src[..., 0], 1e-9)-one[None, :, None], 0)
    bv = lambda bar: np.stack([V[t][0][:, 0]+bar*V[t][0][:, 1] if t in V else np.zeros(B+1) for t in range(4)], 1)
    use = (p[0, :, 0] >= 25) & (p[0, :, 5] >= 25) & (m[0, :, 0] >= 25) & (m[0, :, 5] >= 25); ui = np.flatnonzero(use)
    conf = np.array([bool(WIN[b]) and b != '2MK' for b in bt])
    with np.errstate(all='ignore'):
        h0, h1 = p[..., 1:5]/p[..., :1], m[..., 1:5]/m[..., :1]; b0, b1 = p[..., 6:]/p[..., 5:6], m[..., 6:]/m[..., 5:6]
    nh, nb = p[..., 0]/r[:, None], p[..., 5]/r[:, None]
    def parts(bar):
        w, v = worth(bar), bv(bar); mix = np.nan_to_num((h0*w).sum(2)/np.maximum(h0.sum(2), 1e-9))
        hit = np.nan_to_num(nh*(h1.sum(2)-h0.sum(2))*mix); blk = np.nan_to_num(nb[..., None]*(b1-b0))*v[:, None, :]; return w, v, mix, hit, blk
    w, v, mix, hit, blk = parts(A.bar)
    if quiet: t = (hit+blk[..., :2].sum(2))[:, use].sum(1); return (t[0],)+rng95(t)
    print(f'{A.char}, player {x.pid}: {r[0]:.0f} rounds, {len(rd)} sets, {p[0, :, 0].sum():.0f} hits and {p[0, :, 5].sum():.0f} blocks | reference {A.ref}: {len({z[1] for z in rf})} players, {m[0, :, 0].sum():.0f} / {m[0, :, 5].sum():.0f}. Punishes left out.')
    for bar in dict.fromkeys((A.bar, 83.)):
        w2, v2, _, h2, k2 = parts(bar); print(f'\n== Drive bar {bar:g}: damage a round from matching the reference (95% range)')
        for nme, s in (('confirmable buttons', use & conf), ('2MK and no 15f window', use & ~conf)):
            if s.any(): print(f'  {nme:30} more hits converted {ci(h2[:, s].sum(1))} | Drive Rush into block {ci(k2[:, s, 0].sum(1))} | specials into block {ci(k2[:, s, 1].sum(1))}')
        print('  one on block, less doing nothing: '+', '.join(f'{TY[t]+("" if t < 2 else " button pressed")} {ci(v2[:, t])}' for t in V))
    print(f'\nby button at {A.bar:g}: share on hit / on block, you (reference)')
    for i in sorted(ui, key=lambda i: -p[0, i, 0]):
        pc = lambda a, b, t: f'{100*a[0, i, t]:.0f}/{100*b[0, i, t]:.0f}'
        print(f"  {bt[i]} {'confirm: '+' + '.join(sorted(WIN[bt[i]])) if conf[i] else 'no 15f window'} | n {p[0, i, 0]:.0f}/{p[0, i, 5]:.0f} (ref {m[0, i, 0]:.0f}/{m[0, i, 5]:.0f}) | "+' | '.join(f'{TY[t]} {pc(h0, b0, t)} ({pc(h1, b1, t)})' for t in range(3)))
    print('\n10 points more, damage a round: each route on its own. "hit" = 10 more points on hit only (a real confirm); "block" = 10 fewer on block; "buffer" = 10 more on both')
    rows = []
    for i in ui:
        room = 1-h0[0, i].sum()
        for t in range(3):
            if src[0, i, t, 0] < 8: continue
            s = min(.1, max(room, 0)); a = s*nh[:, i]*w[:, i, t]; f = min(.1, b0[0, i, t])*nb[:, i]*-v[:, t] if t < 2 and t in V else np.zeros(B+1); bu = a+s*nb[:, i]*v[:, t] if t < 2 and t in V else None
            rows.append(((a+f)[0], f"  {bt[i]} {TY[t]:10} {'confirm' if conf[i] and ('link' if t == 2 else 'cancel') in WIN[bt[i]] else 'buffer ' if t < 2 else 'under 15f'} | one is worth {w[0, i, t]:5.0f} more than a single hit{'' if own[i, t] else ' (everyone)'} | hit {ci(a)} | block {ci(f)}"+(f' | buffer {ci(bu)}' if bu is not None else '')))
    for _, s in sorted(rows, key=lambda z: -z[0]): print(s)
def bands(quiet=False):
    bt = sorted(b for b in WIN if b != '2MK'); ix = {b: i for i, b in enumerate(bt)}; n = len(bt)
    if not n: sys.exit('no confirmable starter known for that character')
    K = 24                                                     # per starter: hits + 4 types, blocks + 4 types, 4 types x (combos, worth before Drive, bars), singles, their damage
    M = [C.defaultdict(lambda: np.zeros(n*K+1)) for _ in GROUPS]; who = [set() for _ in GROUPS]
    def row(k, p):
        g = group(x, k, p); return (None, None) if g is None else (g, M[g][x.cluster(k, p)])
    for k, p, v in q("select set_key,player_id,sum(value) from game_stats where metric='rounds' and character=? group by 1,2", A.char):
        if (k, p) in x.mr:
            g, m = row(k, p)
            if m is not None: m[-1] += v; who[g].add(p)
    for z in CH:
        i = ix.get(z[2])
        if i is None: continue
        g, m = row(z[0], z[1])
        if m is None: continue
        o = i*K+(0 if z[3] else 5); m[o] += 1
        if z[4] is not None: m[o+1+z[4]] += 1
    for h in HT:
        i = ix.get(h.start)
        if i is None: continue
        g, m = row(h.set, h.pid)
        if m is None: continue
        if h.n == 1: m[i*K+22:i*K+24] += (1, h.dmg); continue
        t = first(h)
        if t is not None and not h.super: m[i*K+10+3*t:i*K+13+3*t] += (1, h.dmg+h.oki+h.pos, h.bars)
    G = [g for g in range(5) if M[g] and sum(v[-1] for v in M[g].values()) >= 50]
    if 0 not in G: sys.exit('under 50 rounds for that player')
    Z = {g: boot(np.array(list(M[g].values())), 10+g) for g in G}; every = sum(Z[g][0] for g in G)[:-1].reshape(n, K)
    one = every[:, 23]/np.maximum(every[:, 22], 1); eW = every[:, 10:22].reshape(n, 4, 3)
    def facts(g, bar):
        z = Z[g]; r = z[:, -1:]; y = z[:, :-1].reshape(B+1, n, K); d = y[:, :, 10:22].reshape(B+1, n, 4, 3); own = d[0, :, :, 0] >= 8; s = np.where(own[None, :, :, None], d, eW[None])
        w = np.where(s[..., 0] > 0, (s[..., 1]-bar*s[..., 2])/np.maximum(s[..., 0], 1e-9)-one[None, :, None], 0)
        return dict(h=y[:, :, 0]/r, s=y[:, :, 1:5]/np.maximum(y[:, :, :1], 1e-9), w=w, b=y[:, :, 5]/r, c=y[:, :, 6:10]/np.maximum(y[:, :, 5:6], 1e-9), n=y[0, :, 0], m=y[0, :, 5], r=r[0, 0])
    hv = lambda h, s, w: h*(one+(s*w).sum(2))
    def blk(f, bar): return f['b']*sum(f['c'][:, :, t]*(V[t][0][0, 0]+bar*V[t][0][0, 1]) for t in (0, 1) if t in V)
    def split(a, b, bar):
        """a less b, by part: each of landing, converting and combo worth swapped in every order, then averaged; blocks add on their own"""
        from itertools import permutations
        o = {k: 0 for k in 'hsw'}
        for pr in permutations('hsw'):
            cur = {k: b[k] for k in 'hsw'}; last = hv(**cur)
            for k in pr: cur[k] = a[k]; new = hv(**cur); o[k] = o[k]+(new-last)/6; last = new
        o['b'] = blk(a, bar)-blk(b, bar); return o
    PART = {'h': 'landing it more or less often', 's': 'converting hits', 'w': 'worth of the combo', 'b': 'cancels into block'}
    if quiet:
        o = split(facts(0, A.bar), facts(4, A.bar), A.bar); t = sum(o.values()).sum(1); return (t[0],)+rng95(t)
    F = {g: facts(g, A.bar) for g in G}; f0 = F[0]
    print(f"{A.char}, player {x.pid}. Confirmable starters (15f+ window): "+', '.join(f"{b} ({' and '.join(sorted(WIN[b]))})" for b in bt)+f'. Clean and counter hits only, no punishes, no supers. Drive bar {A.bar:g}.')
    print('value a round = hits x (single hit + share converted x what the combo adds) + blocks x cost of cancelling into them'); print('\n== All confirmable starters together')
    for g in G:
        t = (hv(F[g]['h'], F[g]['s'], F[g]['w'])+blk(F[g], A.bar)).sum(1); f83 = facts(g, 83.); t8 = (hv(f83['h'], f83['s'], f83['w'])+blk(f83, 83.)).sum(1)
        print(f"  {GROUPS[g]:15} {t[0]:5.0f} a round ({t8[0]:.0f} at 83 a bar) | {F[g]['h'][0].sum():.2f} hits a round, {100*(F[g]['h'][0]*F[g]['s'][0].sum(1)).sum()/F[g]['h'][0].sum():.0f}% converted | {F[g]['r']:.0f} rounds, {len(who[g])} players")
    O = {g: split(f0, F[g], A.bar) for g in G if g}
    print('\n== Where the gap comes from, damage a round, the player less the group (95% range)')
    for g, o in O.items():
        t = sum(o.values()).sum(1); lo, hi = rng95(t); o8 = split(facts(0, 83.), facts(g, 83.), 83.)
        print(f"  {GROUPS[g]:15} {ci(t)}{' unclear' if lo <= 0 <= hi else ''} | at 83 a bar {ci(sum(o8.values()).sum(1))}"); [print(f'      {PART[k]:30} {ci(o[k].sum(1))}') for k in sorted(o, key=lambda k: -abs(o[k].sum(1)[0]))]
    print('\n== By starter')
    for i in sorted(range(n), key=lambda i: -max(f0['n'][i], 0)):
        if f0['n'][i] < 25 and not any(F[g]['n'][i] >= 100 for g in G): continue
        print(f"  {bt[i]} ({' and '.join(sorted(WIN[bt[i]]))})")
        for g in G:
            f = F[g]; sh = f['s'][0, i]; tot = sh.sum(); v = (hv(f['h'], f['s'], f['w'])+blk(f, A.bar))[0, i]; add = (sh*f['w'][0, i]).sum()/max(tot, 1e-9)
            print(f"    {GROUPS[g]:15} {v:5.0f} a round | {f['h'][0, i]:.2f} hits, {100*tot:.0f}% converted (Drive Rush {100*sh[0]:.0f}, special {100*sh[1]:.0f}, link {100*sh[2]:.0f}) adding {add:.0f} each | on block: Drive Rush {100*f['c'][0, i, 0]:.0f}%, special {100*f['c'][0, i, 1]:.0f}% | n {f['n'][i]:.0f}/{f['m'][i]:.0f}{' (a hint)' if f['n'][i] < 25 else ''}")
        for g, o in O.items():
            t = sum(o.values())[:, i]; lo, hi = rng95(t); k = sorted(o, key=lambda k: -abs(o[k][0, i])); print(f"      against {GROUPS[g]}: {ci(t)}{' unclear' if lo <= 0 <= hi else ''}: "+', '.join(f'{PART[z]} {o[z][0, i]:+.0f}' for z in k if abs(o[z][0, i]) >= 3))
if A.mode == 'bands':
    if A.split_test: null_report('confirm bands', [bands(True) for _ in x.splits(A.split_test, A.seed)])
    else: bands()
elif A.split_test: null_report('confirm gap', [gap(True) for _ in x.splits(A.split_test, A.seed)])
else: gap()
