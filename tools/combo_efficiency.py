"""Combo efficiency (2026-12-01): score every combo on damage, corner carry and oki, in damage-equivalents calibrated from
sf6.db, charge the Drive and super it spent, and rank routes so reviews can suggest better routing.

Calibration (from the database, recomputed every run):
  OKI value      mean damage the attacker lands in "oki" in the 6 s after a combo, by knockdown and kd_adv bucket
  POSITION value net damage (dealt - taken) in the 10 s after a combo, by the victim's distance to the wall behind them
  EXCHANGE rate  damage one Drive bar and one super bar add to a combo from the same character / starter / hit kind,
                 per character, blended toward the all-character value when the character has few samples (2026-12-02)
Per combo:
  damage     the combo's damage
  carry      combo_routes.carry: how far the victim moved toward the wall behind them (away from the attacker); a side
             switch counts against the wall the victim ends with behind them (back_dist, 2026-12-01)
  oki        OKI[knockdown, kd_adv]
  value      damage + (POSITION[back_dist_end] - POSITION[back_dist_start]) + oki
  cost       (drive_spent - drive_gained) * DRIVE_BAR + super_spent * SUPER_BAR   (damage-equivalents)
  net        value - cost (the aggregate)
Start condition of each combo (what made the route possible):
  natural    clean hit, not oki (meaty) and no raw Drive Rush / perfect parry by the attacker in the 2 s before
  CH         counter hit (+2 on the starter)        PC   punish counter (+4)
  DR/meaty   raw Drive Rush starter (+4 on hit) or a hit in oki (likely meaty)     jump-in  starter is a jump attack
Route requirement: the weakest condition the route has been seen to work from (natural needs 2+ natural uses and 10%+ of
its uses), raised by the first link's frame data (link_need: hit advantage vs the next button's startup, measured > Capcom > wiki, T-188) and REQUIRES
(known links, from shog). Link learning uses the counter flags (T-63, 2026-12-16): a natural or counter-hit use counts as
such only in a game whose capture has them (shotokan/counterflags.py); in an older capture it proves at most a punish counter
(the estimate there misses most punish counters), so link_cond() counts it as PC. standing_only: a move in the route
whiffs on crouching opponents and nothing before it forces stand (wiki Notes, frame_data "stand").
Utility the score doesn't measure is flagged instead: side_switch (% of uses where the players swapped sides: a corner escape,
or giving the corner up) and low_starter (2LK / 2MK / 2HK, which hit players who stand or walk back).
Route table: combos of MIN_HITS (3) or more hits only (DR / DRC steps don't count); 2-hit routes are often dropped combos.
Kills, throws and reversals are left out: a combo that kills is worth the round (lethal_check.py covers those).

usage: python tools/combo_efficiency.py [DB] [--char Mai] [--starter 2MK] [--json out.json]
"""
import bisect, collections as C, json, os, re, sqlite3, statistics as S, sys
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import counterflags as CF   # noqa: E402  counter flags per game (T-63, 2026-12-16)

CORNERED = 1.5; CORNER = 2.5; STAGE = 15.3   # stage width (2 x STAGE_EDGE in the analyzer)
MIN_USES = 3   # uses before a route is ranked (character_combos.py lowers it and flags the small samples)
K_DRIVE, K_SUPER = 150, 30   # per-character Drive / super values: combos before the character's own fit counts half
MIN_HITS = 3   # route table: combos of 3+ hits (DR / DRC steps don't count); 2-hit routes are often dropped combos (shog, 2026-12-01)
COND_ORDER = ['natural', 'CH', 'PC', 'DR/meaty']
# known links (shog, 2026-12-01): route prefixes that need more than a clean hit, whatever the data shows
FRAME_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data')
_HIT = {}


def hit_table(ch):   # wiki startup / hit advantage / cancel for ground normals (frame_data/<char>.json "hit", 2026-12-01)
    k = re.sub(r'[^a-z]', '', (ch or '').lower())
    if k not in _HIT:
        try: _HIT[k] = json.load(open(os.path.join(FRAME_DIR, k + '.json'), encoding='utf-8')).get('hit', {})
        except OSError: _HIT[k] = {}
    return _HIT[k]


_FD = {}


def frame_file(ch):   # the whole frame_data/<char>.json (cached)
    k = re.sub(r'[^a-z]', '', (ch or '').lower())
    if k not in _FD:
        try: _FD[k] = json.load(open(os.path.join(FRAME_DIR, k + '.json'), encoding='utf-8'))
        except OSError: _FD[k] = {}
    return _FD[k]


def step_input(ch, step):
    """A route step's input as the wiki writes it: normals as is, target combos from their parentheses ("Target combo
    (5HP~HK)" -> 5HP~HK), specials through frame_data aliases ("Ryuuenbu (H)" -> 214HP, OD doubles the button)."""
    from shotokan import movelabels as MV
    step = step.strip()
    if re.match(r'^(j\.)?[1-9]?[LMH][PK]$', step): return step
    al = frame_file(ch).get('aliases', {})
    # the input a label carries (T-219: "Hun Dun (5LP~LP)", "Saihasho (236LK)"), else the alias under the whole label ("Mighty
    # Tiger (Tiger Nexus~6LK)") or the name alone
    m = re.search(r'\(([1-9j][^()]*~[^()]*)\)', step)
    inp = MV.input_of(step) or (m.group(1) if m else None)   # with the strength the label shows after it: '(214P~6P) (L)' is 214LP~6P
    if inp: return inp
    a = al.get(MV.alias_label(step)) or al.get(step.split(' (')[0])
    if not a: return step
    if '(OD)' in step: return re.sub(r'\?([PK])', lambda x: x.group(1) * 2, a)
    sm = re.search(r'\((L|M|H)\)', step)
    return a.replace('?', sm.group(1)) if sm else a


def standing_only(ch, route):
    """True when the route has a move that whiffs on a crouching opponent (wiki Notes, frame_data "stand") with nothing earlier
    in the route that forces stand (shog, 2026-12-02: Mai 4HK > H Ryuuenbu and Cammy 2HP > 4HK work on crouchers)."""
    sd = frame_file(ch).get('stand')
    if not sd: return False
    ws, fs = set(sd.get('whiffs_crouch', [])), set(sd.get('forces_stand', []))
    forced = False
    for step in route.split(' > '):
        inp = step_input(ch, step)
        if inp in ws and not forced: return True
        if inp in fs: forced = True
    return False


def link_need(ch, route):
    """What the route's first link needs, from frame data (shog, 2026-12-01; measured > Capcom > wiki since T-188): a normal into a normal links when the
    first one's hit advantage is at least the second's startup; 1-2 frames short needs a counter hit (+2), 3-4 a punish
    counter or Drive Rush (+4). Chains (lights), target combos and cancels into specials or supers are natural. Later
    links can't use the starter's counter hit, so only the first link is checked. None when the data can't tell."""
    H = hit_table(ch)
    steps = route.split(' > ')
    if len(steps) < 2 or not H: return None
    a, b = steps[0], steps[1]
    if a not in H or b.startswith(('DR', 'Drive Rush')): return None
    if b == 'SJC': return 'natural'   # C. Viper's super jump cancel: from any grounded normal (but sweep, overhead, 6HK) on hit or block
    tc = re.search(r'\(([1-9][A-Z]+)~', b)   # "Target combo (5HP~HK)": continues from 5HP
    if tc:
        if tc.group(1) == a: return 'natural'
        b = tc.group(1)
    if b not in H:   # a special or super: cancel rules
        return 'natural' if re.search(r'\b(Sp|SA)\b', H[a][3]) else None
    sa, adv, kd, can = H[a]
    # T-188: the hit advantage and the startup through framedata.lookup (measured > Capcom > this wiki table); the knockdown
    # mark, the cancel column and which buttons are ground normals stay the wiki's
    from shotokan import framedata as FD
    wiki = {'hit': H}
    adv = FD.lookup(ch, a, 'hit_adv', fd=wiki)[0]
    sb = FD.lookup(ch, b, 'startup', fd=wiki)[0]
    if kd or adv is None or sb is None: return None
    if 'Chn' in can and b[-2:] in ('LP', 'LK'): return 'natural'
    short = sb - adv
    return 'natural' if short <= 0 else 'CH' if short <= 2 else 'PC' if short <= 4 else None


REQUIRES = {'Cammy': [(r'^2HP > 4HK', 'CH'),      # 2HP is +7 on hit, 4HK starts on frame 9: needs +2 (CH), +4 (PC) or Drive Rush
                      (r'^5LP > 2MP', 'CH')],     # on a clean 5LP: 5LP > 5LP > 5LK or similar instead
            'Mai': [(r'^2MP > 5HP', 'PC')]}       # 2MP is +5 on hit: 5HP only links on a punish counter, meaty or Drive Rush 2MP
LOW = re.compile(r'^2(\[HK\]|(LK|MK|HK)\b)')   # low starters: utility the score doesn't measure (they hit players who stand or walk back; shog, 2026-12-01)
X = "COALESCE(s.excluded,'')=''"


def position(bs, dst):   # corner: the victim's back to the wall; own corner: the attacker's (its back distance = stage - victim's - gap)
    if bs <= CORNER: return 'corner'
    if dst is not None and STAGE - bs - dst <= CORNER: return 'own corner'
    return 'midscreen'


def route_hits(route):
    return sum(1 for s in route.split(' > ') if not s.startswith(('DR', 'Drive Rush', 'SJC')))


def pos_bucket(d):
    return None if d is None else 0 if d <= CORNERED else 1 if d <= 3 else 2 if d <= 5 else 3 if d <= 10 else 4


def kd_bucket(kn, kd):
    return None if kd is None else ('KD' if kn else 'noKD', min(50, max(-10, (kd // 10) * 10)))


def calibrate(con):
    hits = C.defaultdict(list)
    for r in con.execute(f"SELECT h.replay_id, h.round, h.round_timer, h.attacker_id, h.damage, h.situation FROM hits h JOIN sets s USING (set_key) WHERE {X}"):
        hits[(r[0], r[1])].append(r[2:])

    def after(rid, rnd, t, a, win):
        g = l = o = 0
        for tt, att, dmg, sit in hits[(rid, rnd)]:
            if tt < t and t - tt <= win:   # the round timer counts down
                if att == a: g += dmg; o += dmg if sit == 'oki' else 0
                else: l += dmg
        return g, l, o
    oki = C.defaultdict(list); pos = C.defaultdict(list)
    for rid, rnd, t, a, kd, kn, be in con.execute(f"""SELECT h.replay_id, h.round, h.round_timer, h.attacker_id, h.kd_adv, h.knockdown, r.back_dist_end
            FROM hits h JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key WHERE {X} AND h.hit_kind != 'throw' AND r.killed = 0"""):
        b = kd_bucket(kn, kd)
        if b: oki[b].append(after(rid, rnd, t, a, 6)[2])
        p = pos_bucket(be)
        if p is not None: g, l, _ = after(rid, rnd, t, a, 10); pos[p].append(g - l)
    OKI = {b: S.mean(v) for b, v in oki.items() if len(v) >= 20}
    POS = {b: S.mean(v) for b, v in pos.items()}
    g = C.defaultdict(list)
    for ch, st, k, d, dr, sp in con.execute(f"""SELECT h.attacker_char, h.starter, h.hit_kind, h.damage, h.drive_spent, h.super_spent FROM hits h
            JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key WHERE {X} AND h.hit_kind NOT IN ('throw','reversal') AND r.killed = 0"""):
        g[(ch, st, k)].append((d, dr or 0, sp or 0))
    def fit(keys):   # damage one Drive / super bar adds, within groups of the same character, starter and hit kind
        Y, X1, X2 = [], [], []
        for key in keys:
            xs = g[key]
            if len(xs) < 5: continue
            md, m1, m2 = (S.mean(x[i] for x in xs) for i in range(3))
            for d, dr, sp in xs: Y.append(d - md); X1.append(dr - m1); X2.append(sp - m2)
        s11 = sum(a * a for a in X1); s22 = sum(b * b for b in X2); s12 = sum(a * b for a, b in zip(X1, X2))
        s1y = sum(a * y for a, y in zip(X1, Y)); s2y = sum(b * y for b, y in zip(X2, Y)); det = s11 * s22 - s12 * s12
        if det <= 0: return None
        return (s1y * s22 - s2y * s12) / det, (s2y * s11 - s1y * s12) / det, sum(abs(a) > .5 for a in X1), sum(abs(b) > .3 for b in X2)
    DRIVE_BAR, SUPER_BAR, *_ = fit(list(g))
    # per character (2026-12-02, shog: characters convert Drive differently): the character's own fit, blended toward the
    # overall value by how many combos varied in Drive (K_DRIVE) or super (K_SUPER) spent, so a thin sample can't swing it
    PER = {}
    for ch in {k[0] for k in g}:
        f = fit([k for k in g if k[0] == ch])
        if not f: PER[ch] = (DRIVE_BAR, SUPER_BAR); continue
        wd, ws = f[2] / (f[2] + K_DRIVE), f[3] / (f[3] + K_SUPER)
        PER[ch] = (wd * f[0] + (1 - wd) * DRIVE_BAR, ws * f[1] + (1 - ws) * SUPER_BAR)
    return OKI, POS, DRIVE_BAR, SUPER_BAR, PER


def link_cond(r):
    """The start a combo proves for link learning (2026-12-16, T-63): clean-hit and counter-hit labels count only in games
    whose capture has the counter flags; in an older capture the hit may have been a punish counter, so it proves PC at most.
    Jump-in and DR/meaty don't depend on the flags. Used by the route requirement here and character_combos.learn_drc_links."""
    return r['cond'] if r.get('flagged') or r['cond'] not in ('natural', 'CH') else 'PC'


def build(con):
    OKI, POS, DRIVE_BAR, SUPER_BAR, PER = calibrate(con)

    def oki_value(kn, kd):
        b = kd_bucket(kn, kd)
        if b is None: return OKI.get(('noKD', 0), 0)
        return OKI.get(b, OKI.get((b[0], 0), 0))
    rush = set()   # (replay, round, player, timer): raw Drive Rush or perfect parry (Drive Rush from parry is raw too)
    for rid, rnd, pid, t in con.execute("SELECT replay_id, round, player_id, round_timer FROM events WHERE type IN ('raw drive rush', 'perfect parry')"):
        rush.add((rid, rnd, pid, t))
    rows = []
    for (hid, rid, rnd, t, aid, ch, st, kind, sit, dmg, ds, dg, ss, kn, kd, bs, be, carry, route, sw, dst, inst, stn, vstate, flg) in con.execute(f"""
            SELECT h.hit_id, h.replay_id, h.round, h.round_timer, h.attacker_id, h.attacker_char, h.starter, h.hit_kind, h.situation, h.damage,
                   h.drive_spent, h.drive_gained, h.super_spent, h.knockdown, h.kd_adv, r.back_dist_start, r.back_dist_end, r.carry, r.route, r.side_switch, r.dist_start, r.install, r.stun, h.victim_state,
                   {CF.flagged_sql('h.replay_id')}
            FROM hits h JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key
            WHERE {X} AND h.hit_kind NOT IN ('throw', 'reversal') AND r.killed = 0 AND r.carry IS NOT NULL"""):
        ds, dg, ss = ds or 0, dg or 0, ss or 0
        if (st or '').startswith('j.'): cond = 'jump-in'
        elif any((rid, rnd, aid, t + i) in rush for i in range(3)) or sit == 'oki': cond = 'DR/meaty'
        else: cond = {'clean hit': 'natural', 'counter hit': 'CH', 'punish counter': 'PC'}.get(kind, 'DR/meaty')
        oki = oki_value(kn, kd)
        value = dmg + POS[pos_bucket(be)] - POS[pos_bucket(bs)] + oki
        db, sb = PER.get(ch, (DRIVE_BAR, SUPER_BAR))
        cost = max(0, ds - dg) * db + ss * sb
        rows.append(dict(hit_id=hid, char=ch, starter=st, kind=kind, cond=cond, flagged=bool(flg), install=bool(inst), stun=bool(stn), victim_state=vstate, position=position(bs, dst), route=route,
                         damage=dmg, carry=carry, side_switch=bool(sw), ends_cornered=be <= CORNERED, knockdown=kn, kd_adv=kd, oki=round(oki),
                         drive=ds, super=ss, value=round(value), cost=round(cost), net=round(value - cost)))
    # percentile scores among combos with the same character, starter, condition and start position
    peers = C.defaultdict(list)
    for r in rows: peers[(r['char'], r['starter'], r['cond'], r['position'])].append(r)
    for grp in peers.values():
        for m in ('damage', 'carry', 'oki', 'net'):
            vals = sorted(x[m] for x in grp)
            for x in grp: x[m + '_score'] = round(100 * bisect.bisect_left(vals, x[m]) / max(1, len(vals) - 1)) if len(vals) > 1 else 50
    # route requirement: weakest condition seen to work (natural: 2+ uses and 10%+ of them), then the known-link overrides;
    # natural / CH only from captures with the counter flags (2026-12-16, T-63: link_cond)
    uses = C.defaultdict(C.Counter)
    for r in rows: uses[(r['char'], r['route'])][link_cond(r)] += 1
    req = {}
    for (ch, route), cnt in uses.items():
        tot = sum(cnt.values())
        if cnt['jump-in'] == tot: rq = 'jump-in'
        elif cnt['natural'] >= 2 and cnt['natural'] >= 0.1 * tot: rq = 'natural'
        else: rq = next((c for c in COND_ORDER[1:] if cnt[c] >= 2), 'DR/meaty')
        needs = [need for pat, need in REQUIRES.get(ch, []) if re.search(pat, route)] + [link_need(ch, route)]
        for need in needs:
            if need and COND_ORDER.index(need) > COND_ORDER.index(rq if rq in COND_ORDER else 'natural'): rq = need
        req[(ch, route)] = rq
    # route table: per character, condition of use, start position and route (3+ uses)
    groups = C.defaultdict(list)
    for r in rows: groups[(r['char'], r['cond'], r['position'], r['route'])].append(r)
    table = []
    for (ch, cond, pos, route), xs in groups.items():
        if len(xs) < MIN_USES or route_hits(route) < MIN_HITS: continue
        md = lambda k: S.median(x[k] for x in xs)
        table.append(dict(char=ch, starter=xs[0]['starter'], cond=cond, requires=req[(ch, route)], standing_only=standing_only(ch, route),
                          position=pos, route=route, n=len(xs), low_starter=bool(LOW.match(xs[0]['starter'] or '')),
                          side_switch=round(100 * sum(x['side_switch'] for x in xs) / len(xs)), damage=md('damage'), carry=round(md('carry'), 2),
                          cornered=round(100 * sum(x['ends_cornered'] for x in xs) / len(xs)), kd=round(100 * sum(bool(x['knockdown']) for x in xs) / len(xs)),
                          kd_adv=S.median([x['kd_adv'] for x in xs if x['kd_adv'] is not None] or [0]), oki=md('oki'), drive=md('drive'), super=md('super'),
                          value=md('value'), cost=md('cost'), net=md('net')))
    by = C.defaultdict(list)
    for t in table: by[(t['char'], t['starter'], t['cond'], t['position'])].append(t)
    for grp in by.values():
        free = [t['value'] for t in grp if t['cost'] < 50]
        base = max(free) if free else None   # best meterless route from this starter, same condition and position
        for t in grp: t['spend_eff'] = round((t['value'] - base) / t['cost'], 2) if base is not None and t['cost'] >= 50 else None
    cal = dict(drive_bar=DRIVE_BAR, super_bar=SUPER_BAR, per_char={c: dict(drive_bar=round(d), super_bar=round(u)) for c, (d, u) in PER.items()}, position={str(k): v for k, v in POS.items()}, oki={f'{k[0]} {k[1]}': v for k, v in OKI.items()})
    return cal, rows, table


def main():
    db = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'history/sf6.db'
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    cal, rows, table = build(sqlite3.connect(f'file:{db}?mode=ro', uri=True))
    P = cal['position']
    print(f"calibration: Drive bar = {cal['drive_bar']:.0f} damage, super bar = {cal['super_bar']:.0f}; position value by wall-behind distance "
          + ', '.join(f'{P[k]:.0f}' for k in sorted(P)) + f"; {len(rows)} combos, {len(table)} route rows")
    want_c, want_s = arg('--char'), arg('--starter')
    if want_c or want_s:
        for t in sorted(table, key=lambda t: (t['cond'], t['position'], -t['net'])):
            if (want_c and t['char'] != want_c) or (want_s and t['starter'] != want_s): continue
            print(f"{t['cond']:<8} {t['position']:<9} {t['route'][:64]:<64} n={t['n']:<3} dmg {t['damage']:>5.0f} carry {t['carry']:>5.2f} "
                  f"kd {t['kd_adv']:>+4.0f} net {t['net']:>5.0f} eff {t['spend_eff']} req {t['requires']}{' standing' if t['standing_only'] else ''}")
    if arg('--json'):
        json.dump(dict(calibration=cal, routes=table), open(arg('--json'), 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
