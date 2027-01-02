"""What stopping jumps, raw Drive Rushes and neutral skips is worth a round, for a player against each MR band and the notables. Read-only, prints.
  py optimize_neutral.py --player CFN|player_id:N --char Cammy [--bar 395] [--skips REGEX] [--split-test 20]
Value of an answer = the defender's health and Drive gained on the attacker over the next 6 s, each outcome against the same defender's others.
It is split into the damage of stopping or punishing it, the damage taken, and what follows (pressure after a block, oki, Drive)."""
import argparse, re, sys, collections as C, bisect
import numpy as np
from optimize_core import *
from shotokan import framedata
ap = argparse.ArgumentParser(); add_args(ap)
ap.add_argument('--skips', default=r"^(Yoga Teleport|Dragonlash Kick|SA1 Dragonlash|Quick Spin Knuckle|Hooligan|Demon Raid|Somersault Skull Diver|Kill Rush|Burning Knuckle|Crack Shoot|Scissor Kicks|Hazanshu|Gladius|Tiger Knee Crush)", help='moves counted as neutral skips, from mid range or farther')
A = ap.parse_args(); x = Ctx(A); TH = ['jump-ins', 'raw Drive Rush', 'neutral skips']
OUT = ['stopped', 'perfect parry', 'parried', 'blocked', 'nothing', 'got hit', 'blocked and punished']; STOP = [0, 1, 2, 6]                # the defender's side
WHERE = {'neutral': 'from neutral', 'own_pressure': "during the defender's pressure", 'out_of_pressure': "out of the attacker's pressure", 'throw': 'after a throw'}
JO = {'anti-air': 0, 'air-to-air': 0, 'trade': 0, 'landing punished': 0, 'fireball': 0, 'perfect parried': 1, 'parried': 2, 'blocked': 3, 'empty': 4, 'hit': 5}
def press(o): return 0 if o.startswith('got') or o == 'whiff punished' else 2 if o == 'parried' else 3 if o == 'blocked' else 4 if o.startswith('whiffed') else 5 if o in ('clean hit', 'counter hit', 'punish counter', 'throw') else None
opp = {}
for k, p in x.mr: opp.setdefault(k, []).append(p)
foe = {(k, p): next((z for z in v if z != p), None) for k, v in opp.items() for p in v}
CHARS = {(k, p): ch for k, p, ch in q("select set_key,player_id,character from game_stats where metric='rounds' group by 1,2,3 having sum(value)>0 order by sum(value)")}
RD = {(k, p): v for k, p, v in q("select set_key,player_id,sum(value) from game_stats where metric='rounds' and character=? group by 1,2", A.char) if (k, p) in x.mr}
PP = C.defaultdict(list)
for r, rd, p, t in q("select replay_id,round,player_id,round_timer from parries where perfect=1 and hits_parried>0"): PP[r, rd, p].append(t)
PW = {}
for r, rd, t, p, mv, dm in q("select replay_id,round,round_timer,attacker_id,move,coalesce(punish_damage,0) from punish_windows where result='punished'"): PW.setdefault((r, rd, p, mv), []).append((t, dm))
HD = C.defaultdict(list)
for r, rd, p, t, dm in q("select replay_id,round,attacker_id,round_timer,damage from hits where damage>0"): HD[r, rd, p].append((t or 0, dm))
def dealt(r, rd, p, t): return max((m for z, m in HD.get((r, rd, p), ()) if 0 <= (t or 0)-z <= 2), default=0)      # biggest combo in the next 2 s
E = []                                                         # threat, label, set, defender, outcome, replay, round, timer, the damage of the hit itself (+ the defender's, - the attacker's)
busy = C.Counter()
for k, r, rd, t, d, jp, res, free, cx, side, jt in q("select set_key,replay_id,round,round_timer,defender_id,jumper_id,result,defender_free,context,context_side,jump_type from jump_ins where cancel_from is null and coalesce(jump_type,'jump')='jump' and direction!='back'"):
    if (k, d) not in x.mr or res not in JO or (cx == 'knockdown'): continue
    ball = res == 'fireball'   # T-329: their own fireball hit the jumper, so they stopped it, though it isn't a jump they had to answer
    if d == x.pid and CHARS.get((k, d)) == A.char: busy[bool(free or ball)] += 1
    if free or ball: E.append((0, WHERE.get(cx, cx), k, d, JO[res], r, rd, t, dealt(r, rd, d, t) if JO[res] in (0, 1, 2) else -dealt(r, rd, jp, t) if res == 'hit' else 0))
SK = re.compile(A.skips, re.I)
for k, r, rd, t, p, ch, mv, o, dm in q("select set_key,replay_id,round,round_timer,player_id,character,move,outcome,damage from press_outcomes where ctx in('neutral mid','neutral far') or (ctx='neutral close' and move='Drive Rush')"):
    th = 1 if mv == 'Drive Rush' else 2 if SK.match(mv) else None
    if th is None or (k, p) not in x.mr: continue
    d = foe.get((k, p)); o = press(o)
    if d is None or o is None: continue
    if o == 2 and any(abs(z-(t or 0)) <= 1 for z in PP.get((r, rd, d), ())): o = 1
    dm = -(dm or 0) if o in (0, 5) else dealt(r, rd, d, t) if o in (1, 2) else 0
    if o == 3:
        w = next((m for z, m in PW.get((r, rd, p, mv), ()) if 0 <= (t or 0)-z <= 1), None)
        if w is not None: o, dm = 6, w
    E.append((th, ch if th == 1 else (ch, mv), k, d, o, r, rd, t, dm))

def values():
    """per threat and outcome: health + Drive x bar over 6 s for the defender; row 0 the estimate, then resamples of defenders"""
    ks = sorted({e[2] for e in E}); ks = [ks[i] for i in np.random.default_rng(3).permutation(len(ks))[:900]]; S = C.defaultdict(list); p1 = dict(q("select replay_id,p1_player_id from games"))
    for i in range(0, len(ks), 300):
        b = ks[i:i+300]
        for r, rd, *v in c.execute(f"select replay_id,round,round_timer,p1_hp,p2_hp,p1_drive,p2_drive from round_states where set_key in({','.join('?'*len(b))}) and p1_hp is not null and p2_hp is not null and round_timer is not null order by replay_id,round,frame", b): S[r, rd].append(v)
    T = {z: [-v[0] for v in s] for z, s in S.items()}; W = set(ks); rows = C.defaultdict(list)
    for th, lb, k, d, o, r, rd, t, dm in E:
        s = S.get((r, rd))
        if k not in W or not s or t is None: continue
        i = bisect.bisect_right(T[r, rd], -(t+1))-1; j = bisect.bisect_right(T[r, rd], -(t-6))-1
        if j < 0: continue
        u, v = s[max(i, 0)], s[j]; g = 1 if p1.get(r) == d else -1
        rows[th, d].append((o, g*((v[1]-u[1])-(v[2]-u[2])), g*((v[3] or 0)-(u[3] or 0)-(v[4] or 0)+(u[4] or 0))/10000))
    im = np.array([[np.mean([e[8] for e in E if e[0] == th and e[4] == w] or [0]) for w in range(len(OUT))] for th in range(3)])
    o = {}; g = np.random.default_rng(4)
    for th in range(3):
        M = []
        for (a, d), l in rows.items():
            if a != th or len(l) < 8: continue
            z = np.array(l, float); m = z[:, 1:].mean(0); f = np.zeros((len(OUT), 5))
            for w in range(len(OUT)): y = z[z[:, 0] == w, 1:]; f[w] = (len(y), *(y-m).sum(0), *y.sum(0))
            M.append(f)
        M = np.array(M); w = np.vstack([np.ones(len(M)), g.multinomial(len(M), np.ones(len(M))/len(M), B)]); z = np.tensordot(w, M, 1); n = np.maximum(z[..., 0], 1)
        allm = z[..., 3:].sum(1)/z[..., 0].sum(1)[:, None]; o[th] = z[..., 1]/n+allm[:, None, 0], z[..., 2]/n+allm[:, None, 1], M[..., 0].sum(0)
    return o, im
V, IM = values(); val = lambda th, bar: V[th][0]+bar*V[th][1]

def run(quiet=False):
    lab = [sorted({e[1] for e in E if e[0] == th}) for th in range(3)]; ix = [{l: i for i, l in enumerate(z)} for z in lab]; off = np.cumsum([0]+[len(z) for z in lab]); n = off[3]
    M = [C.defaultdict(lambda: np.zeros((n, len(OUT)))) for _ in GROUPS]; R = [C.Counter() for _ in GROUPS]; who = [set() for _ in GROUPS]; ALL = np.zeros((n, len(OUT)))
    for (k, p), v in RD.items():
        g = group(x, k, p)
        if g is not None: R[g][x.cluster(k, p)] += v; who[g].add(p); M[g][x.cluster(k, p)]
    for th, lb, k, d, o, *_ in E:
        same = CHARS.get((k, d)) == A.char; i = off[th]+ix[th][lb]
        if same or th == 2: ALL[i, o] += 1
        g = group(x, k, d)
        if g is None or not (same or (th == 2 and g)): continue      # skips: bands on any character (the move matters more than who defends)
        M[g][x.cluster(k, d)][i, o] += 1
    G = [g for g in range(5) if R[g] and sum(R[g].values()) >= 50]
    if 0 not in G: sys.exit('under 50 rounds for that player')
    Z = {}
    for g in G:
        ks = list(M[g]); Z[g] = boot(np.array([np.append(M[g][k].ravel(), R[g][k]) for k in ks]), 20+g)
    rd = Z[0][:, -1]; P = Z[0][:, :-1].reshape(B+1, n, -1); res = {}; prior = ALL/np.maximum(ALL.sum(1, keepdims=True), 1)
    for th in range(3):
        sl = slice(off[th], off[th+1]); p = P[:, sl]; f = p.sum(2)/rd[:, None]; res[th, 0] = f, p.sum(1)/np.maximum(p.sum((1, 2)), 1)[:, None], p
        for g in G[1:]:
            z = Z[g][:, :-1].reshape(B+1, n, -1)[:, sl]; m = (z+20*prior[None, sl])/(z.sum(2, keepdims=True)+20)          # the group's rate per label, leaning on everyone's by 20 cases
            res[th, g] = z, (f[..., None]*m).sum(1)/np.maximum(f.sum(1), 1e-9)[:, None], m
    def gap(th, g, bar): return res[th, 0][0].sum(1)*((res[th, 0][1]-res[th, g][1])*val(th, bar)).sum(1)
    PART = ['damage of stopping or punishing it', 'damage taken from it', 'what follows (pressure, oki, Drive)']
    def parts(th, g, bar):
        d = (res[th, 0][1]-res[th, g][1])*res[th, 0][0].sum(1)[:, None]; k = d*IM[th]
        a, b = k[:, STOP].sum(1), k[:, 5]; return [a, b, (d*val(th, bar)).sum(1)-a-b]
    if quiet: t = sum(gap(th, 4, A.bar) for th in range(3)); return (t[0],)+rng95(t)
    pc = lambda m: f"{100*m[0]:.0f}% stopped, {100*(m[1]+m[2]):.0f}% parried ({100*m[1]:.0f} perfect), {100*m[3]:.0f}% blocked"+(f", {100*m[6]:.0f}% blocked and punished" if m[6] >= .005 else '')+f", {100*m[4]:.0f}% nothing, {100*m[5]:.0f}% got hit"
    print(f"{A.char}, player {x.pid}: {rd[0]:.0f} rounds since {A.since}. Drive bar {A.bar:g}. Jumps: only those the player was free to answer ({busy[True]} of {sum(busy.values())}), none after a knockdown, dive kicks and other arc specials left out.")
    print('each group is weighted to the same jump situations, rushing characters and skip moves the player faced')
    print('\nEverything together, what the player gets a round from each: '+', '.join(f"{TH[th]} {(res[th, 0][0].sum(1)*(res[th, 0][1]*val(th, A.bar)).sum(1))[0]:+.0f}" for th in range(3)))
    print('\n== The gap, damage a round, the player less the group (95% range)')
    for g in G[1:]:
        t = sum(gap(th, g, A.bar) for th in range(3)); lo, hi = rng95(t); t8 = sum(gap(th, g, 83.) for th in range(3))
        print(f"  {GROUPS[g]:15} {ci(t)}{' unclear' if lo <= 0 <= hi else ''} (at 83 a bar {t8[0]:+.0f}) | "+', '.join(f'{TH[th]} {gap(th, g, A.bar)[0]:+.0f}' for th in range(3))+f" | {len(who[g])} players, {sum(R[g].values()):.0f} rounds")
    for th in range(3):
        f, m, p = res[th, 0]; v = val(th, A.bar); im = IM[th]; F = f.sum(1); print(f"\n== {TH[th]}: {F[0]:.2f} faced a round ({p[0].sum():.0f})"+(' (a hint, under 50)' if p[0].sum() < 50 else ''))
        print('  worth to the defender over 6 s: '+', '.join(f'{OUT[o]} {v[0, o]:+.0f}'+(f' (hit {im[o]:+.0f}, after {v[0, o]-im[o]:+.0f})' if abs(im[o]) >= 1 else '')+('' if V[th][2][o] >= 100 else ' (few)') for o in (0, 6, 1, 2, 3, 4, 5) if V[th][2][o]))
        print(f'  {GROUPS[0]:15} {pc(m[0])}')
        for g in G[1:]: t = gap(th, g, A.bar); lo, hi = rng95(t); print(f"  {GROUPS[g]:15} {pc(res[th, g][1][0])} | gap {ci(t)}{' unclear' if lo <= 0 <= hi else ''}: "+', '.join(f'{n_} {z[0]:+.0f}' for n_, z in zip(PART, parts(th, g, A.bar))))
        rest = m[:, 1:]/np.maximum(m[:, 1:].sum(1), 1e-9)[:, None]; ten = F*.1*(v[:, 0]-(rest*v[:, 1:]).sum(1)); hit = F*.1*(v[:, 0]-v[:, 5]); print(f'  10 points more stopped: {ci(ten)} a round taken from everything else, {ci(hit)} if they all came from getting hit')
        for i in np.argsort(-p[0].sum(1))[:6]:
            k = p[0, i].sum()
            if k < 10: break
            fa = framedata.lookup(*lab[th][i], 'block_adv')[0] if th == 2 else None
            nm = lab[th][i] if th < 2 else ' '.join(lab[th][i])
            print(f"    {nm}{f' ({fa:+.0f} on block)' if fa is not None else ''}: {k:.0f} faced, stopped or punished {100*(p[0, i, 0]+p[0, i, 6])/k:.0f}%, got hit {100*p[0, i, 5]/k:.0f}%"+''.join(f" | {GROUPS[g]} {100*(res[th, g][2][0, i, 0]+res[th, g][2][0, i, 6]):.0f} / {100*res[th, g][2][0, i, 5]:.0f}%" for g in G[1:])+(' (a hint)' if k < 25 else ''))
if A.split_test: null_report('neutral gap', [run(True) for _ in x.splits(A.split_test, A.seed)])
else: run()
