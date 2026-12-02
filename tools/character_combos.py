"""character_combos.py: per-character combo sheets for the site's Characters section (2026-12-02).

For each character, from its common starters (STARTER_MIN+ combos in the database, at most STARTER_MAX):
  efficient   the most efficient route (highest net, combo_efficiency.py: damage + position + oki - Drive and super spent,
              priced with the character's own Drive and super values) per starter, from routes with 3+ uses (else 2, else 1,
              flagged few_uses), by start position (midscreen / corner) and start condition:
                clean hit             landed on a clean hit or a jump-in, and the route works from one (requires natural)
                counter hit           landed on a counter hit; the route needs at most a counter hit
                punish counter / DR   landed on a punish counter, a raw Drive Rush or a meaty hit
  drive_rush  the best starter > DRC route per starter (one DRC, no super or OD, works from a clean hit; highest net),
              midscreen and corner, pooled over every use (counter-hit uses lose the 20% starter bonus), with vs_free: its net
              minus the best meterless route's from the same starter and spot. Often the easiest combos to land, so worth
              listing even when they aren't the most efficient (Sean, 2026-12-02)
  side_switch utility: routes that swap sides (in half or more of their uses) when the attacker starts with their own back
              to the wall (a corner escape); the most efficient one per starter
  lethal      the most damaging route per starter for each Drive budget, with and without super, by position, split by what the
              start needs: clean-hit starts (the route works from a clean hit; damage on a clean hit and on a counter hit or
              punish counter, e.g. a shimmy), counter-hit starts (the first link needs +2) and punish counter / Drive Rush starts
              (+4), from the first link's frame data (requires). Counter hits and punish counters add 20% of the starter's base
              damage, so uses are converted between the two. A combo that killed is capped by the life left, so it's a floor. Drive classes:
              no Drive, 1 OD (2 Drive), 1 DRC (3 Drive or less), 2 OD (4), 1 DRC + OD (4-6), 2 DRCs (4-6, burnout included)
Starters whose chosen route continues the same way (the same steps after the starter: Cammy 2MK / 2MP / 5HP > DRC > ...)
are grouped into one row, each starter with its own damage.

Writes sf6.db table character_combos (char, slug, built_at, combos, data JSON); the SHOTOKAN publisher copies it into the
snapshot. Back up sf6.db first.
usage: python tools/character_combos.py DB [--dry-run] [--char Cammy]
"""
import collections as C, datetime, json, os, re, sqlite3, statistics as S, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combo_efficiency as E   # noqa: E402
from combo_library import needs   # noqa: E402

STARTER_MIN = 20   # combos from a starter before it counts as common
STARTER_MAX = 14
LETHAL_MIN = 2     # uses before a route counts for the lethal table
SIDE_SWITCH_MIN = 50   # % of uses
USES_TIERS = (3, 2, 1)   # efficient routes: 3+ uses, else 2, else 1 (flagged few_uses)
CELLS = [('clean', 'Clean hit', {'natural', 'jump-in'}, {'natural', 'jump-in'}),
         ('ch', 'Counter hit', {'CH'}, {'natural', 'jump-in', 'CH'}),
         ('pcdr', 'Punish counter / Drive Rush', {'PC', 'DR/meaty'}, None)]
POSITIONS = [('midscreen', 'Midscreen'), ('corner', 'Corner')]
STARTS = [('clean', 'Clean-hit starts'), ('ch', 'Counter-hit starts'), ('pc', 'Punish counter / Drive Rush starts')]
COUNTER_BONUS = 0.2   # counter hits and punish counters do 20% more damage on the starter
_bd = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'base_damage.json'), encoding='utf-8'))
BASE = {}   # analyzer character name -> {move: base damage}; the wiki keys use dots and underscores (A.K.I., Dee_Jay)
for _k, _v in _bd.items():
    if isinstance(_v, dict): BASE[_k.replace('_', ' ').replace('.', ' ').replace('  ', ' ').strip()] = _v; BASE[_k] = _v
BASE['AKI'] = _bd.get('A.K.I.', {})
DRIVE_CLASSES = [('0', 'No Drive'), ('od', '1 OD (2 Drive)'), ('drc', '1 DRC (3 Drive or less)'), ('od2', '2 OD (4 Drive)'),
                 ('drcod', '1 DRC + OD (4-6 Drive)'), ('drc2', '2 DRCs (4-6 Drive)')]


def slug(ch):
    return re.sub(r'[^a-z0-9]+', '-', ch.lower()).strip('-')


def tail(route):
    return ' > '.join(route.split(' > ')[1:])


def drive_class(route, drive):
    steps = route.split(' > ')
    drc = sum(s.startswith('DRC') for s in steps)
    if drc >= 2: return 'drc2'
    if drc == 1: return 'drc' if drive <= 3 else 'drcod'
    if drive == 0: return '0'
    return 'od' if drive <= 2 else 'od2' if drive <= 4 else None


CORNER_ONLY = {'Cammy': r'4HK > Spiral Arrow \(L\) > Cannon Spike'}   # enders that need the opponent at the wall (Sean, 2026-12-02)


def corner_only(ch, route):
    return bool(CORNER_ONLY.get(ch) and re.search(CORNER_ONLY[ch], route))


def bad_drc(ch, route):
    """True when a DRC follows a normal the wiki lists as not special-cancelable (Cancel column without Sp), e.g. Cammy 5HK
    (Sean, 2026-12-02): a Drive Rush cancel needs a cancelable button, so the analyzer most likely labelled a raw Drive Rush
    after the move's recovery as a cancel. Such routes are left out of the sheets."""
    H = E.hit_table(ch)
    steps = route.split(' > ')
    return any(s.startswith('DRC') and steps[i - 1] in H and not re.search(r'\bSp\b', H[steps[i - 1]][3] or '') for i, s in enumerate(steps) if i)


def requires(ch, route):
    """What the route's links need beyond a clean hit, from Sean's known links and the wiki frame data (combo_efficiency)."""
    rq = 'natural'
    for need in [n for p, n in E.REQUIRES.get(ch, []) if re.search(p, route)] + [E.link_need(ch, route)]:
        if need and E.COND_ORDER.index(need) > E.COND_ORDER.index(rq): rq = need
    return rq


def group(picks, member_keys):
    """picks: {starter: row} -> rows grouped by the route after the starter, best first."""
    g = C.OrderedDict()
    for st, r in sorted(picks.items(), key=lambda kv: -kv[1]['sort']):
        g.setdefault((tail(r['route']), bool(r.get('standing_only'))), []).append((st, r))   # a starter that forces stand gets its own row
    out = []
    for (t, _), xs in g.items():
        top = max(xs, key=lambda x: x[1]['n'])[1]
        rnd = lambda k, v: round(v, 2) if k == 'carry' else round(v) if isinstance(v, float) else v
        out.append(dict(after=t, starters=[dict(starter=st, **{k: rnd(k, r[k]) for k in member_keys}) for st, r in xs],
                        **{k: rnd(k, top[k]) for k in ('drive', 'super', 'requires', 'standing_only', 'corner_only') if k in top},
                        low_starter=any(E.LOW.match(st) for st, _ in xs)))
    return out


def best_per_starter(ts):
    """The highest-net route per starter, from routes with USES_TIERS[0]+ uses; a starter with none falls back to the next
    tier (Sean, 2026-12-02: show a route when one exists, flagged as a small sample)."""
    picks = {}
    for t in ts:
        tier = next(i for i, m in enumerate(USES_TIERS) if t['n'] >= m)
        cur = picks.get(t['starter'])
        if cur is None or (-tier, t['net'], t['n']) > (-cur[0], cur[1]['net'], cur[1]['n']): picks[t['starter']] = (tier, t)
    return {st: t for st, (_, t) in picks.items()}


def best_lethal(cands):
    """The most damaging route per starter (ties: more uses)."""
    picks = {}
    for c in cands:
        if c['starter'] not in picks or (c['best'], c['n']) > (picks[c['starter']]['best'], picks[c['starter']]['n']): picks[c['starter']] = c
    return picks


def with_crouch_alts(cands, keys, pick=best_per_starter):
    """Grouped best routes, plus for every starter whose best route is standing only, its best route that also works on a
    crouching opponent (Sean, 2026-12-02), tagged crouch_alt and listed after the main rows."""
    main = pick(cands)
    out = group(main, keys)
    need = {st for st, t in main.items() if t.get('standing_only')}
    if need:
        alts = group(pick([t for t in cands if t['starter'] in need and not t.get('standing_only')]), keys)
        for g in alts: g['crouch_alt'] = True
        out += alts
    return out


def build_char(ch, rows, table, lethal_rows):
    cnt = C.Counter(r['starter'] for r in rows if r['char'] == ch and r['starter'])
    starters = [s for s, n in cnt.most_common(STARTER_MAX) if n >= STARTER_MIN]
    T = [t for t in table if t['char'] == ch and t['starter'] in starters and not bad_drc(ch, t['route'])
         and not (t['position'] != 'corner' and corner_only(ch, t['route']))]   # corner-only enders stay out of midscreen and own-corner tables (Sean, 2026-12-02)
    for t in T: t['corner_only'] = corner_only(ch, t['route'])
    for t in T: t['sort'] = t['net']
    for t in T: t['few_uses'] = t['n'] < USES_TIERS[0]
    keys = ('route', 'n', 'few_uses', 'damage', 'net', 'carry', 'kd_adv', 'oki', 'side_switch', 'kd')
    efficient = {}
    for pos, _ in POSITIONS:
        efficient[pos] = {}
        for key, _, conds, allowed in CELLS:
            efficient[pos][key] = with_crouch_alts([t for t in T if t['position'] == pos and t['cond'] in conds
                                                    and (not allowed or t['requires'] in allowed)], keys)
    # Drive Rush combos (Sean, 2026-12-02): the best button > DRC route per starter on a clean hit, even when it isn't the most
    # efficient: they're often the easiest to land. vs_free: its net minus the best meterless route's from the same starter and spot.
    drive_rush = {}
    bonus = lambda st: round(COUNTER_BONUS * BASE[ch][st]) if BASE.get(ch, {}).get(st) else 0
    for pos, _ in POSITIONS:
        here = [t for t in T if t['position'] == pos]
        free = best_per_starter([t for t in here if t['cond'] in ('natural', 'jump-in') and t['cost'] < 50])
        pool = C.defaultdict(list)   # one DRC, no super or OD, works from a clean hit: every use, whatever the starter's hit type
        for t in here:
            steps = t['route'].split(' > ')
            if (len(steps) > 1 and steps[1].startswith('DRC') and sum(x.startswith('DRC') for x in steps) == 1 and not t['super']
                    and t['drive'] <= 3.5 and '(OD)' not in t['route'] and requires(ch, t['route']) == 'natural'):   # a DRC is a cancel: any hit works, so only known links / frame data count, not where it was landed
                pool[(t['starter'], t['route'])].append(t)
        cands = []
        for (st, route), xs in pool.items():
            nat = [x for x in xs if x['cond'] in ('natural', 'jump-in', 'DR/meaty')]
            ref = max(nat or xs, key=lambda x: x['n'])
            adj = 0 if ref in nat else bonus(st)   # counter-hit uses: take the 20% starter bonus back off
            r = dict(ref, n=sum(x['n'] for x in xs), damage=ref['damage'] - adj, net=ref['net'] - adj, requires='natural')
            r['vs_free'] = round(r['net'] - free[st]['net']) if st in free else None
            r['free_route'] = free[st]['route'] if st in free else None
            cands.append(r)
        drive_rush[pos] = with_crouch_alts(cands, keys + ('vs_free', 'free_route'))
    side = with_crouch_alts([t for t in T if t['position'] == 'own corner' and t['side_switch'] >= SIDE_SWITCH_MIN], keys + ('cond',))
    # lethal: most damage per starter, start type, Drive class, super or not, position. Counter hits and punish counters add 20%
    # of the starter's base damage (sf6.db: identical routes do 1.2x on CH and on PC, medians over 285 and 74 routes), so each
    # use is converted to a clean-hit and a counter damage when the starter's base damage is known (base_damage.json, wiki).
    bonus = lambda st: round(COUNTER_BONUS * BASE[ch][st]) if BASE.get(ch, {}).get(st) else None
    L = C.defaultdict(list)
    for r in lethal_rows:
        if r['char'] == ch and r['starter'] in starters and not bad_drc(ch, r['route']) and not (r['position'] != 'corner' and corner_only(ch, r['route'])):
            L[(r['position'], r['route'])].append(r)
    cands = []
    for (pos, route), xs in L.items():
        if len(xs) < LETHAL_MIN or E.route_hits(route) < E.MIN_HITS: continue
        drive, sup = needs(route)
        cls = drive_class(route, drive)
        if cls is None: continue
        rq = requires(ch, route)
        start = 'clean' if rq == 'natural' else 'ch' if rq == 'CH' else 'pc'
        st = C.Counter(x['starter'] for x in xs).most_common(1)[0][0]
        bn = bonus(st)
        clean, counter = [], []
        for x in xs:
            hit_counter = x['kind'] in ('counter hit', 'punish counter')
            if bn is not None:
                clean.append(x['damage'] - bn if hit_counter else x['damage']); counter.append(x['damage'] if hit_counter else x['damage'] + bn)
            else:
                (counter if hit_counter else clean).append(x['damage'])
        main = clean if start == 'clean' else counter
        if not main: continue
        kinds = C.Counter(x['kind'] for x in xs)
        cands.append(dict(position=pos, route=route, starter=st, cls=cls, drive=drive, super=sup, start=start, n=len(xs),
                          best=max(main), median=int(S.median(main)), counter_best=max(counter) if start == 'clean' and counter else None,
                          bonus=bn, n_clean=kinds['clean hit'], n_ch=kinds['counter hit'], n_pc=kinds['punish counter'],
                          kills=sum(x['killed'] for x in xs), requires=rq,
                          standing_only=E.standing_only(ch, route), corner_only=corner_only(ch, route), sort=max(main)))
    lethal = {}
    for pos, _ in POSITIONS:
        lethal[pos] = []
        for start, slabel in STARTS:
            for cls, label in DRIVE_CLASSES:
                for with_super in (False, True):
                    cs = [c for c in cands if c['position'] == pos and c['start'] == start and c['cls'] == cls and bool(c['super']) == with_super]
                    if cs:
                        lethal[pos].append(dict(start=start, start_label=slabel, cls=cls, label=label, with_super=with_super,
                                                groups=with_crouch_alts(cs, ('route', 'n', 'best', 'median', 'counter_best', 'bonus', 'n_clean', 'n_ch', 'n_pc', 'kills', 'super'), best_lethal)))
    return dict(char=ch, slug=slug(ch), starters=[dict(starter=s, n=cnt[s]) for s in starters], combos=sum(cnt.values()),
                efficient=efficient, drive_rush=drive_rush, utility=dict(side_switch=side), lethal=lethal)


def lethal_source(con):
    out = []
    for ch, st, kind, dmg, killed, bs, dst, route in con.execute(f"""
            SELECT h.attacker_char, h.starter, h.hit_kind, h.damage, r.killed, r.back_dist_start, r.dist_start, r.route
            FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key
            WHERE {E.X} AND h.hit_kind IN ('clean hit', 'counter hit', 'punish counter') AND r.route LIKE '% > %' AND r.back_dist_start IS NOT NULL"""):
        if (st or '').startswith('j.'): continue   # jump-ins aren't counted as lethal starters (the jump adds its own damage)
        pos = E.position(bs, dst)
        out.append(dict(char=ch, starter=st, kind=kind, damage=dmg or 0, killed=bool(killed), route=route,
                        position='corner' if pos == 'corner' else 'midscreen'))
    return out


def main():
    db = sys.argv[1]
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    con = sqlite3.connect(db)
    E.MIN_USES = USES_TIERS[-1]
    cal, rows, table = E.build(con)
    lr = lethal_source(con)
    chars = [arg('--char')] if arg('--char') else sorted({r['char'] for r in rows if r['char']})
    built = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    out = []
    for ch in chars:
        d = build_char(ch, rows, table, lr)
        if not d['starters']: continue
        pc = cal['per_char'].get(ch, {})
        d['calibration'] = dict(drive_bar=pc.get('drive_bar', round(cal['drive_bar'])), super_bar=pc.get('super_bar', round(cal['super_bar'])),
                                all_drive_bar=round(cal['drive_bar']), all_super_bar=round(cal['super_bar']))
        out.append(d)
        n = lambda p, k: len(d['efficient'][p][k])
        print(f"{ch}: {len(d['starters'])} starters, efficient rows mid {sum(n('midscreen', k) for k, *_ in CELLS)} corner "
              f"{sum(n('corner', k) for k, *_ in CELLS)}, side switch {len(d['utility']['side_switch'])}, lethal classes "
              f"{len(d['lethal']['midscreen'])}/{len(d['lethal']['corner'])}")
    if '--dry-run' in sys.argv:
        if arg('--json'): json.dump(out, open(arg('--json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        return
    con.execute("""CREATE TABLE IF NOT EXISTS character_combos (   -- 2026-12-02: per-character combo sheets for the site (tools/character_combos.py)
                   char TEXT PRIMARY KEY, slug TEXT, built_at TEXT, combos INTEGER, data TEXT)""")
    if not arg('--char'): con.execute('DELETE FROM character_combos')
    con.executemany('INSERT OR REPLACE INTO character_combos VALUES (?,?,?,?,?)',
                    [(d['char'], d['slug'], built, d['combos'], json.dumps(d, ensure_ascii=False)) for d in out])
    con.commit()
    print(f'wrote {len(out)} characters to character_combos')


if __name__ == '__main__':
    main()
