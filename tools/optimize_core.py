"""Shared by optimize_combos.py, optimize_confirms.py and optimize_neutral.py (skills coach-shog-optimization-combo-efficiency, -confirm-efficiency and -neutralskip-defense, 2026-12-31). Read-only on sf6.db.
What a combo is worth here: damage - bar x Drive bars + oki + position. Combos that used super or killed are left out of the average."""
import re, collections as C, bisect, sys
import numpy as np
from shotokan import store
sys.stdout.reconfigure(encoding='utf8')
c = store.connect(readonly=True); c.execute('pragma temp_store=2')
q = lambda s, *a: c.execute(s, a).fetchall()
NORMAL = re.compile(r'[2456][LMH][PK]'); CORNER = 1.5; STAGE = 15.3     # capture units; squares = units / 2
CORNERED = 712                                                          # opponent cornered, health (win-chance refit 2026-12-29, +-59)
B = 200 if '--split-test' in sys.argv else 600                           # bootstrap resamples

def add_args(ap):
    for n, d in (('--player', None), ('--char', None), ('--ref', 'notable'), ('--since', '2026-12-04'), ('--until', '9999')): ap.add_argument(n, default=d)
    ap.add_argument('--bar', type=float, default=395., help='health a Drive bar is worth; 83 (win-chance model) is always shown too')
    ap.add_argument('--split-test', type=int, default=0, help='null test: N random halves of the player\'s own sets against each other')
    ap.add_argument('--seed', type=int, default=7)

class Ctx:
    def __init__(s, A):
        s.A = A; s.mr = {}; s.nota = {r[0] for r in q("select player_id from player_flags where flag='notable'")}
        for k, f, o, a, b in q("select set_key,focus_player_id,opp_player_id,focus_mr_start,opp_mr_start from sets where coalesce(excluded,0)=0 and played_date between ? and ?", A.since, A.until): s.mr[k, f] = a; s.mr[k, o] = b
        s.pid = None
        if A.player:
            s.pid = int(A.player.split(':')[1]) if A.player.startswith('player_id:') else next((r[0] for r in q("select player_id from players where cfn_id=?", A.player)), None)
            if s.pid is None: sys.exit('player not found: use the CFN ID or player_id:N')
        s.half = None
    def side(s, k, p):
        """0 = the player, 1 = the reference, None = neither"""
        if (k, p) not in s.mr: return None
        if s.half is not None: return None if p != s.pid else 0 if k in s.half else 1
        if p == s.pid: return 0
        if s.A.ref == 'notable': return 1 if p in s.nota else None
        m = s.mr[k, p]; lo, hi = (s.A.ref.split('-') + ['9999'])[:2]
        return 1 if m is not None and int(lo) <= m <= int(hi) else None
    def cluster(s, k, p): return k if s.half is not None or p == s.pid else p
    def rounds(s, ch):
        d = C.Counter()
        for k, p, v in q("select set_key,player_id,sum(value) from game_stats where metric='rounds' and character=? group by 1,2", ch):
            if p == s.pid and s.side(k, p) == 0: d[k] += v
        return d
    def splits(s, n, seed=7):
        ks = sorted({k for k, p in s.mr if p == s.pid}); g = np.random.default_rng(seed)
        for _ in range(n): s.half = set(np.array(ks)[g.permutation(len(ks))[:len(ks)//2]].tolist()); yield
        s.half = None

def bucket(a): return '<20' if a < 20 else '20-29' if a < 30 else '30-39' if a < 40 else '40+'
def oki_table(ch):
    """attacker's average net on the next wake-up, by knockdown advantage, opponent NOT cornered (the corner is in `position`).
    The character's own number with 150+ cases, else every character's."""
    W = C.defaultdict(list); d = C.defaultdict(list)
    for r, rd, t, p, ev in q("select replay_id,round,round_timer,attacker_id,ev_net from wake_ups where eligible=1 and ev_net is not null and def_cornered=0"): W[r, rd, p].append((t, ev))
    for r, rd, t, p, kd, h in q("select replay_id,round,round_timer,attacker_id,kd_adv,attacker_char from hits where knockdown is not null and kd_adv between 1 and 70"):
        m = [w for w in W.get((r, rd, p), ()) if 0 <= t-w[0] <= 4]
        if m: v = -max(m)[1]; d['all', bucket(kd)].append(v); d[h, bucket(kd)].append(v)
    return {b: (np.mean(v), 1.96*np.std(v)/len(v)**.5, len(v), w) for b in ('<20', '20-29', '30-39', '40+') for w in [ch if len(d[ch, b]) >= 150 else 'all'] for v in [d[w, b]] if v}
def position_table():
    """P(cornered over the next 3 s) by distance to the wall behind, from round_states of 300 sets; x CORNERED = health"""
    ks = [r[0] for r in q("select set_key from sets where coalesce(excluded,0)=0 and played_date>='2026-12-04' order by set_key")]; ks = [ks[i] for i in np.random.default_rng(1).permutation(len(ks))[:300]]
    n, h = np.zeros(16), np.zeros(16); last = None; buf = []
    def flush():
        if len(buf) < 5: return
        a = np.array(buf, float); f = a[:, 0]; j = np.searchsorted(f, f+180, 'right')
        for w, k in ((1, 2), (3, 4)):
            cs = np.concatenate([[0], np.cumsum(a[:, k])]); i = np.arange(len(f)); ok = (j-i > 1) & (f+180 <= f[-1]); b = np.clip(a[ok, w], 0, 15).astype(int)
            np.add.at(n, b, 1); np.add.at(h, b, (cs[j[ok]]-cs[i[ok]])/(j[ok]-i[ok]))
    for r, rd, *v in c.execute(f"select replay_id,round,frame,p1_wall,p1_cornered,p2_wall,p2_cornered from round_states where set_key in({','.join('?'*len(ks))}) and p1_wall is not null and p2_wall is not null order by replay_id,round,frame", ks):
        if (r, rd) != last: flush(); buf = []; last = (r, rd)
        buf.append(v)
    flush(); return h/np.maximum(n, 1)
def position(P, back):
    """opponent's wall distance `back` -> health for the attacker: the opponent near the corner less the attacker near theirs (about a square apart)"""
    f = lambda d: float(np.interp(min(max(d, 0), 15), np.arange(16)+.5, P)); return CORNERED*(f(back)-f(STAGE-back-2))

def zone(b0, ds):
    """where a combo starts: the opponent within 1.5 squares of the wall, the attacker's own back within 2, or neither. Some routes
    switch sides and only work from 'back to the corner'"""
    return 'midscreen' if b0 is None else 'corner' if b0 <= CORNER*2 else 'back to the corner' if STAGE-b0-(ds or 2) <= 4 else 'midscreen'
GROUPS = ['the player', '1600 and below', '1601-1799', '1800+', 'notables']
def group(x, k, p):
    """index in GROUPS by MR at the start of the set; notables kept out of 1800+, the player out of every band"""
    if x.half is not None: s = x.side(k, p); return None if s is None else 4*s
    if p == x.pid: return 0
    if p in x.nota: return 4
    m = x.mr.get((k, p)); return None if m is None else 1 if m <= 1600 else 2 if m < 1800 else 3
FIELDS = 'set pid start kind n dmg bars super oki pos route zone kd b0 b1 dist install'
def combos(x, ch, OKI, POS, anti_air=False):
    """every grounded hit that starts with a normal; killing combos left out"""
    H = C.namedtuple('H', FIELDS); o = []; PP = C.defaultdict(list)    # combos after a perfect parry do half damage: left out
    for r, rd, p, t in q("select replay_id,round,player_id,round_timer from parries where perfect=1 and hits_parried>0"): PP[r, rd, p].append(t)
    for k, p, st, kd, n, d, dr, su, kn, ka, rt, b0, b1, ds, ins, rid, rnd, tm in q("""select h.set_key,h.attacker_id,h.starter,h.hit_kind,h.hits_in_combo,h.damage,coalesce(h.drive_spent,0),coalesce(h.super_spent,0),
        h.knockdown,h.kd_adv,r.route,r.back_dist_start,r.back_dist_end,r.dist_start,coalesce(r.install,0),h.replay_id,h.round,h.round_timer from hits h join combo_routes r using(hit_id)
        where h.attacker_char=? and coalesce(h.anti_air,0)=0 and coalesce(r.killed,0)=0 and h.hit_kind in('clean hit','counter hit','punish counter')""", ch):
        if (k, p) not in x.mr or not NORMAL.fullmatch(st or ''): continue
        if any(0 <= t-(tm or 0) <= 2 for t in PP.get((rid, rnd, p), ())): continue
        ok = OKI[bucket(ka)][0] if kn and ka and ka >= 1 else 0.
        po = position(POS, b1)-position(POS, b0) if b0 is not None and b1 is not None else 0.
        o.append(H(k, p, st, kd, n, d, dr, su, ok, po, rt or '', zone(b0, ds), ka if kn and ka and ka >= 1 else None, b0, b1, ds, ins))
    return o
def boot(M, seed):
    """cluster bootstrap: row 0 is the plain total, then B resamples. M: clusters x anything"""
    g = np.random.default_rng(seed); w = np.vstack([np.ones(len(M)), g.multinomial(len(M), np.ones(len(M))/len(M), B)]); return (w@M.reshape(len(M), -1)).reshape((B+1,)+M.shape[1:])
def ci(v, d=0): return f'{v[0]:+.{d}f} [{np.percentile(v[1:], 2.5):+.{d}f} to {np.percentile(v[1:], 97.5):+.{d}f}]'
def rng95(v): return np.percentile(v[1:], 2.5), np.percentile(v[1:], 97.5)
def null_report(name, R):
    z = np.array(R); print(f'null test, {len(z)} random halves, {name}: mean {z[:, 0].mean():+.0f}, spread {z[:, 0].std():.0f}, 95% range holds 0 in {100*((z[:, 1] <= 0) & (z[:, 2] >= 0)).mean():.0f}%')
