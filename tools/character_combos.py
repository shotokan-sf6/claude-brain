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
              listing even when they aren't the most efficient (shog, 2026-12-02)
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
snapshot. rebuild(db, chars) is the whole write (writer lock, backup, build); the command line and `publish auto --combos`
(in-process, T-119) call it; the ingest's `combos` step and reanalyze call build() on their own connection.
usage: python tools/character_combos.py DB [--dry-run [--json OUT]] [--char Cammy]
"""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
import collections as C, datetime, json, os, re, sqlite3, statistics as S, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import combo_efficiency as E   # noqa: E402
from shotokan import movelabels as MV   # noqa: E402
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
for _v in BASE.values(): _v.update({f'{k} (neutral)': d for k, d in list(_v.items()) if re.fullmatch(r'j\.[LMH][PK]', k)})   # a neutral jump's button has the j. row's damage (T-219)


def base_of(ch, st):
    """The starter's base damage; a held or marked button without a row of its own counts as the plain one (a floor)."""
    t = BASE.get(ch, {})
    return t.get(st) or t.get(MV.button(st))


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


CORNER_ONLY = {'Cammy': r'4HK > Spiral Arrow \(L\) > Cannon Spike'}   # enders that need the opponent at the wall (shog, 2026-12-02)


def corner_only(ch, route):
    return bool(CORNER_ONLY.get(ch) and re.search(CORNER_ONLY[ch], route))


def bad_drc(ch, route):
    """True when a DRC follows a normal the wiki lists as not special-cancelable (Cancel column without Sp), e.g. Cammy 5HK
    (shog, 2026-12-02): a Drive Rush cancel needs a cancelable button, so the analyzer most likely labelled a raw Drive Rush
    after the move's recovery as a cancel. Such routes are left out of the sheets."""
    H = E.hit_table(ch)
    steps = route.split(' > ')
    return any(s.startswith('DRC') and steps[i - 1] in H and not re.search(r'\bSp\b', H[steps[i - 1]][3] or '') for i, s in enumerate(steps) if i)


DRC_REQ = {}   # (char, "X > DRC > Y") -> what the opening needs, from where it's been landed (set in main from every combo)


def drc_key(route):
    steps = [re.sub(r'^DRC.*', 'DRC', x) for x in route.split(' > ')]
    return ' > '.join(steps[:3]) if len(steps) > 2 and steps[1] == 'DRC' else None


def learn_drc_links(rows):
    """What a button > DRC > button opening needs (shog, 2026-12-02: Cammy 5LK > DRC > 5MP only on a counter hit or better).
    Frame data can't say: it depends on how early the button is cancelled. Natural when it's been landed on a clean hit (not
    meaty, no raw Drive Rush before) 2+ times and in 10%+ of its uses; else the weakest of counter hit / punish counter seen.
    Clean and counter hits count only from captures with the counter flags (2026-12-16, T-63: E.link_cond; an older
    capture's use counts as a punish counter)."""
    cnt = C.defaultdict(C.Counter)
    for r in rows:
        k = drc_key(r['route'])
        if k: cnt[(r['char'], k)][E.link_cond(r)] += 1
    for key, c in cnt.items():
        tot = sum(c.values())
        if c['natural'] >= 2 and c['natural'] >= 0.1 * tot: DRC_REQ[key] = 'natural'
        elif c['CH'] >= 1: DRC_REQ[key] = 'CH'
        else: DRC_REQ[key] = 'PC'


def requires(ch, route):
    """What the route's links need beyond a clean hit, from shog's known links and the wiki frame data (combo_efficiency)."""
    rq = 'natural'
    for need in [n for p, n in E.REQUIRES.get(ch, []) if re.search(p, route)] + [E.link_need(ch, route), DRC_REQ.get((ch, drc_key(route)))]:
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
                        stocks=top['route'].count('(Homura)'),
                        low_starter=any(E.LOW.match(st) for st, _ in xs)))
    return out


def best_per_starter(ts):
    """The highest-net route per starter, from routes with USES_TIERS[0]+ uses; a starter with none falls back to the next
    tier (shog, 2026-12-02: show a route when one exists, flagged as a small sample)."""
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
    crouching opponent (shog, 2026-12-02), tagged crouch_alt and listed after the main rows."""
    main = pick(cands)
    out = group(main, keys)
    need = {st for st, t in main.items() if t.get('standing_only')}
    if need:
        alts = group(pick([t for t in cands if t['starter'] in need and not t.get('standing_only')]), keys)
        for g in alts: g['crouch_alt'] = True
        out += alts
    return out


def corner_only_new(corner_groups, mid_groups):
    """Corner rows that add something (shog, 2026-12-02): a starter whose corner route is the same as its midscreen route in
    the matching table is dropped (the midscreen route covers it); a different route is the better one at the wall."""
    mid = {(s['starter'], s['route']) for g in mid_groups for s in g['starters']}
    out = []
    for g in corner_groups:
        keep = [s for s in g['starters'] if (s['starter'], s['route']) not in mid]
        if keep: out.append(dict(g, starters=keep))
    return out


START_RANK = {'clean': 0, 'ch': 1, 'pc': 2}


def prune_lethal(lethal):
    """Lethal is about the most damage with the resources you have, not the cheapest route (shog, 2026-12-02): every Drive
    budget / super row keeps its most damaging route per starter. A row is dropped only when, in the same budget and super
    row, an easier start does at least as much (a clean-hit route landed on a counter hit or punish counter, with its
    counter damage) or, for corner rows, a midscreen route does (it works at the wall too). Crouch alternatives are compared
    only with each other. Mai's flame stocks: a route spending more stocks shows only if it beats the best with fewer."""
    es = []
    for pos, cs in lethal.items():
        for c in cs:
            for g in c['groups']:
                for m in g['starters']:
                    clean = m['best'] if c['start'] == 'clean' else None
                    es.append(dict(pos=pos, start=c['start'], cls=c['cls'], ws=c['with_super'], stocks=c.get('stocks') or 0, drive=g.get('drive') or 0, sup=m.get('super') or 0, st=m['starter'],
                                   alt=bool(g.get('crouch_alt')), clean=clean,
                                   counter=(m.get('counter_best') or m['best']) if c['start'] == 'clean' else m['best'], m=m))
    for i, e in enumerate(es): e['i'] = i
    def beats(b, a):   # b makes a redundant
        if b is a or b['st'] != a['st'] or b['alt'] != a['alt'] or not (b['pos'] == 'midscreen' or b['pos'] == a['pos']): return False
        if b['cls'] != a['cls'] or b['ws'] != a['ws'] or b['stocks'] > a['stocks'] or START_RANK[b['start']] > START_RANK[a['start']]: return False   # same budget row; fewer stocks may beat more
        if a['start'] == 'clean':
            if b['clean'] is None or b['clean'] < a['clean']: return False
            same = b['clean'] == a['clean']
        else:
            if b['counter'] < a['counter']: return False
            same = b['counter'] == a['counter']
        cheaper = (START_RANK[b['start']], b['pos'] != a['pos'], b['stocks']) != (START_RANK[a['start']], False, a['stocks'])
        return (not same) or cheaper or b['i'] < a['i']
    drop = {id(a['m']) for a in es if any(beats(b, a) for b in es)}
    out = {}
    for pos, cs in lethal.items():
        out[pos] = []
        for c in cs:
            gs = []
            for g in c['groups']:
                keep = [m for m in g['starters'] if id(m) not in drop]
                if keep: gs.append(dict(g, starters=keep))
            if gs: out[pos].append(dict(c, groups=gs))
    return out


INSTALL_LABEL = {'Guile': 'Solid Puncher (level 2) routes', 'Juri': 'Feng Shui Engine (level 2) routes', 'Blanka': 'Level 2 install routes',
                 'Yasmine': 'Level 2 install / Bayani routes'}
COMMON_STARTERS = 5    # top starters per category (shog, 2026-12-02)
COMMON_ROUTES = 3      # most-used routes per starter
COMMON_MIN = 2         # uses before a route is listed
COMMON_CATS = [('clean', {'natural', 'jump-in'}, {'natural'}), ('ch', {'CH'}, {'natural', 'CH'}), ('pcdr', {'PC', 'DR/meaty'}, None)]


def route_info(ch, route, xs):
    """One listed route from its uses (rows of the same character, starter, category and position)."""
    d = [x['damage'] for x in xs]
    kd = [x['kd_adv'] for x in xs if x['kd_adv'] is not None]
    drive, sup = needs(route)
    return dict(route=route, after=tail(route), n=len(xs), damage=round(S.median(d)), best=max(d), kd_adv=round(S.median(kd)) if kd else None,
                drive=drive, super=sup, stocks=route.count('(Homura)'), standing_only=E.standing_only(ch, route),
                corner_only=corner_only(ch, route), requires=requires(ch, route))


def build_common(ch, rows, min_uses=COMMON_MIN, cats=None):
    """The page's combo lists (shog, 2026-12-02): per category (clean hit, counter hit, punish counter / Drive Rush), the top
    COMMON_STARTERS starters by use and each one's COMMON_ROUTES most-used routes (3+ hits, COMMON_MIN+ uses, first link workable
    in that category). A standing-only route (a move that whiffs on crouchers with no forced stand before it) gets the starter's
    most-used route that works on crouchers added after it (crouch_alt). Midscreen = not in the corner; corner-only routes and
    routes whose ender needs the wall stay out of it. "corner": routes from the corner that the midscreen list doesn't already
    have for that starter and that need the wall or do more damage there than the starter's top midscreen route."""
    out = {'midscreen': {}, 'corner': {}}
    for cat, conds, allowed in (cats or COMMON_CATS):
        mid_routes = {}
        for pos in ('midscreen', 'corner'):
            xs = [r for r in rows if (conds is None or r['cond'] in conds) and (r['position'] == 'corner') == (pos == 'corner')
                  and E.route_hits(r['route']) >= E.MIN_HITS and not bad_drc(ch, r['route'])
                  and (allowed is None or requires(ch, r['route']) in allowed)
                  and not (pos == 'midscreen' and corner_only(ch, r['route']))]
            by = C.defaultdict(lambda: C.defaultdict(list))
            for r in xs: by[re.sub(r' \((L|M|H)\)$', '', r['starter'])][tail(r['route'])].append(r)   # a special's L / M / H strengths share a row (grouped by what follows the starter); OD stays apart
            starters = sorted(by, key=lambda st: -sum(len(v) for v in by[st].values()))
            lst = []
            for st in starters:
                routes = sorted(((rt, v) for rt, v in by[st].items() if len(v) >= min_uses), key=lambda kv: (-len(kv[1]), -S.median(x['damage'] for x in kv[1])))
                if pos == 'corner':
                    seen = mid_routes.get(st, {})
                    top_mid = max(seen.values()) if seen else 0
                    routes = [(rt, v) for rt, v in routes if rt not in seen and (corner_only(ch, v[0]['route']) or S.median(x['damage'] for x in v) > top_mid)]
                if not routes: continue
                rep = lambda v: C.Counter(x['route'] for x in v).most_common(1)[0][0]   # the most-used full route for this continuation
                shown = [route_info(ch, rep(v), v) for rt, v in routes[:COMMON_ROUTES]]
                if shown and all(r['standing_only'] for r in shown):   # nothing shown works on crouchers: add the starter's most-used route that does
                    alt = next((route_info(ch, rep(v), v) for rt, v in routes if not E.standing_only(ch, rep(v)) and rt not in {r['after'] for r in shown}), None)
                    if alt: alt['crouch_alt'] = True; shown.append(alt)
                if pos == 'midscreen': mid_routes[st] = {r['after']: r['damage'] for r in shown}
                lst.append(dict(starter=st, n=sum(len(v) for v in by[st].values()), routes=shown))
                if len(lst) >= COMMON_STARTERS: break
            out[pos][cat] = lst
    return out


def lethal_from(ch, starters, lethal_rows):
    """Lethal rows (unpruned) from these combos: per position, start type, Drive class, super or not and stock count."""
    bonus = lambda st: round(COUNTER_BONUS * base_of(ch, st)) if base_of(ch, st) else None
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
                    row = [c for c in cands if c['position'] == pos and c['start'] == start and c['cls'] == cls and bool(c['super']) == with_super]
                    for stocks in sorted({c['route'].count('(Homura)') for c in row}):   # Mai: a row per flame stock count (shog, 2026-12-02)
                        cs = [c for c in row if c['route'].count('(Homura)') == stocks]
                        lethal[pos].append(dict(start=start, start_label=slabel, cls=cls, label=label, with_super=with_super, stocks=stocks,
                                                groups=with_crouch_alts(cs, ('route', 'n', 'best', 'median', 'counter_best', 'bonus', 'n_clean', 'n_ch', 'n_pc', 'kills', 'super'), best_lethal)))
    return lethal


SUPERS = [(1, 'SA1'), (2, 'SA2'), (3, 'SA3 / CA')]
DRIVE_CATS = [('drc2', '2 DRCs (4+ Drive)'), ('d5', '5 Drive'), ('d6', '6 Drive')]
STRENGTHS = [('L', 'Light'), ('M', 'Medium'), ('H', 'Heavy')]


def drive_cat(route):
    """Lethal Drive category (shog, 2026-12-02): two Drive Rush cancels (4+ Drive, a burnout DRC included), else 5 or 6 Drive
    in total (one DRC with OD moves or a raw Drive Rush, or OD moves alone). Anything spending less isn't a lethal route."""
    steps = route.split(' > ')
    if sum(x.startswith('DRC') for x in steps) >= 2: return 'drc2'
    drive, _ = needs(route)
    return 'd5' if drive == 5 else 'd6' if drive >= 6 else None


def is_jump(starter):   # jump-in starters (shog, 2026-12-02): jump normals and air specials such as Cammy's dive kick
    st = (starter or '').lower()
    return st.startswith('j.') or 'dive kick' in st


def strength_of(starter):
    m = re.match(r'^(?:j\.|[1-9])([LMH])[PK]$', MV.button(starter) or '')   # ground and jump normals, held and named ones too (T-219)
    return m.group(1) if m else None


def lethal_grid(ch, lethal_rows):
    """The page's lethal tables (shog, 2026-12-02): spending everything. For each super level (SA1, SA2, SA3 / CA) and Drive
    category (2 DRCs, 5 Drive, 6 Drive), the most damaging route from a light, a medium and a heavy ground normal, by position.
    Damage on a normal hit and on a punish counter (+20% of the starter's damage); routes whose first link needs a punish
    counter or Drive Rush are tagged and ranked on punish-counter damage; counter-hit-only routes are left out. A corner entry
    shows only when it does more than the midscreen one in the same cell."""
    bonus = lambda st: round(COUNTER_BONUS * base_of(ch, st)) if base_of(ch, st) else None
    L = C.defaultdict(list)
    for r in lethal_rows:
        if bad_drc(ch, r['route']) or (r['position'] != 'corner' and corner_only(ch, r['route'])): continue
        if not strength_of(r['route'].split(' > ')[0]): continue   # the route's first step (a hit's starter can be a later move)
        L[(r['position'], r['route'])].append(r)
    cands = []
    for (pos, route), xs in L.items():
        drive, sup = needs(route)
        dc = drive_cat(route)
        if not sup or not dc: continue
        rq = requires(ch, route)
        if rq == 'CH': continue
        st = route.split(' > ')[0]; bn = bonus(st)
        normal, pc = [], []
        for x in xs:
            counter = x['kind'] in ('counter hit', 'punish counter')
            if bn is not None:
                normal.append(x['damage'] - bn if counter else x['damage']); pc.append(x['damage'] if counter else x['damage'] + bn)
            else:
                (pc if counter else normal).append(x['damage'])
        needs_pc = rq != 'natural'
        key_dmg = max(pc) if needs_pc and pc else max(normal) if normal else None
        if key_dmg is None: continue
        kinds = C.Counter(x['kind'] for x in xs)
        cands.append(dict(position=pos, route=route, after=tail(route), starter=st, strength=strength_of(st), sup=sup, dcat=dc, drive=drive,
                          needs_pc=needs_pc, normal=None if needs_pc or not normal else max(normal), pc=max(pc) if pc else None,
                          est_pc=not (kinds['counter hit'] + kinds['punish counter']), est_normal=not kinds['clean hit'],
                          n=len(xs), kills=sum(x['killed'] for x in xs), stocks=route.count('(Homura)'),
                          standing_only=E.standing_only(ch, route), corner_only=corner_only(ch, route), key=key_dmg))
    out = {}
    for pos, _ in POSITIONS:
        out[pos] = []
        for sup, slab in SUPERS:
            for dc, dlab in DRIVE_CATS:
                entries = []
                for strn, stlab in STRENGTHS:
                    cs = [c for c in cands if c['position'] == pos and c['sup'] == sup and c['dcat'] == dc and c['strength'] == strn]
                    best_n = max((c for c in cs if not c['needs_pc']), key=lambda c: (c['normal'] or 0, c['n']), default=None)
                    best_pc = max((c for c in cs if c['needs_pc']), key=lambda c: (c['pc'] or 0, c['n']), default=None)
                    for c in (best_n, best_pc):
                        if c is None: continue
                        if c is best_pc and best_n and (best_n['pc'] or 0) >= (c['pc'] or 0): continue   # the normal-hit route already does as much on a punish counter
                        entries.append(dict({k: v for k, v in c.items() if k not in ('position', 'key')}, strength_label=stlab))
                if entries: out[pos].append(dict(sup=sup, sup_label=slab, dcat=dc, dcat_label=dlab, entries=entries))
    # corner: only entries that out-damage the midscreen entry in the same cell
    mid = {(r['sup'], r['dcat'], e['strength'], e['needs_pc']): (e['pc'] if e['needs_pc'] else e['normal']) or 0 for r in out['midscreen'] for e in r['entries']}
    corner = []
    for r in out['corner']:
        es = [e for e in r['entries'] if ((e['pc'] if e['needs_pc'] else e['normal']) or 0) > mid.get((r['sup'], r['dcat'], e['strength'], e['needs_pc']), 0)]
        if es: corner.append(dict(r, entries=es))
    out['corner'] = corner
    return out


DI_TYPES = [('stun', 'After a stun'), ('crumple', 'Crumple (hit them mid-attack)'), ('wall', 'Wall splat'), ('other', 'Other Drive Impact hits')]
ALL_CAT = [('all', None, None)]
AT_WALL = ('stun', 'wall')


def is_di(r):
    return (r['starter'] or '').startswith('Drive Impact') or r['route'].startswith('Drive Impact')


def di_type(r):
    """Drive Impact section (shog, 2026-12-02): a combo off a stun (whatever starts it: the Drive Impact that stuns isn't a
    hit), else a Drive Impact that hit them during an attack or special (crumple), one with them near the wall (wall splat),
    or another Drive Impact hit."""
    if r.get('stun'): return 'stun'
    if not is_di(r): return None
    if (r.get('victim_state') or '') in ('ATCK', 'SPECIAL', 'SUPER', 'ATCK_LAND'): return 'crumple'
    if r['position'] == 'corner': return 'wall'
    return 'other'


def build_char(ch, rows, table, lethal_rows):
    cnt = C.Counter(r['starter'] for r in rows if r['char'] == ch and r['starter'])
    starters = [s for s, n in cnt.most_common(STARTER_MAX) if n >= STARTER_MIN]
    T = [t for t in table if t['char'] == ch and t['starter'] in starters and not bad_drc(ch, t['route'])
         and not (t['position'] != 'corner' and corner_only(ch, t['route']))]   # corner-only enders stay out of midscreen and own-corner tables (shog, 2026-12-02)
    for t in T: t['corner_only'] = corner_only(ch, t['route'])
    for t in T: t['sort'] = t['net']
    for t in T: t['few_uses'] = t['n'] < USES_TIERS[0]
    keys = ('route', 'n', 'few_uses', 'damage', 'net', 'carry', 'kd_adv', 'oki', 'side_switch', 'kd')
    # routes that spend Mai's flame stocks go in their own section (shog, 2026-12-02); the main tables use the rest
    T_stock = [t for t in T if '(Homura)' in t['route']]
    T = [t for t in T if '(Homura)' not in t['route']]
    efficient = {}
    for pos, _ in POSITIONS:
        efficient[pos] = {}
        for key, _, conds, allowed in CELLS:
            efficient[pos][key] = with_crouch_alts([t for t in T if t['position'] == pos and t['cond'] in conds
                                                    and (not allowed or t['requires'] in allowed)], keys)
    # Drive Rush combos (shog, 2026-12-02): the best button > DRC route per starter on a clean hit, even when it isn't the most
    # efficient: they're often the easiest to land. vs_free: its net minus the best meterless route's from the same starter and spot.
    drive_rush = {}
    bonus = lambda st: round(COUNTER_BONUS * base_of(ch, st)) if base_of(ch, st) else 0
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
    lethal = lethal_from(ch, starters, [r for r in lethal_rows if not r.get('install') and not r.get('jump')])
    for key, *_ in CELLS:
        efficient['corner'][key] = corner_only_new(efficient['corner'][key], efficient['midscreen'][key])
    drive_rush['corner'] = corner_only_new(drive_rush['corner'], drive_rush['midscreen'])
    lethal = prune_lethal(lethal)   # stock rows are already pruned against fewer stocks, including none (kept as lethal_budget for reports)
    stock_lethal = {pos: [c for c in cs if c.get('stocks')] for pos, cs in lethal.items()}
    lethal = {pos: [c for c in cs if not c.get('stocks')] for pos, cs in lethal.items()}
    stocks = None
    if T_stock or any(stock_lethal.values()):
        # efficient stock routes: the best per starter, kept only when its net beats the starter's best route without stocks
        se = {}
        for pos, _ in POSITIONS:
            se[pos] = {}
            for key, _, conds, allowed in CELLS:
                main_net = {m['starter']: m['net'] for g in efficient[pos][key] if not g.get('crouch_alt') for m in g['starters']}
                gs = with_crouch_alts([t for t in T_stock if t['position'] == pos and t['cond'] in conds
                                       and (not allowed or t['requires'] in allowed)], keys)
                se[pos][key] = [dict(g, starters=keep) for g in gs
                                for keep in [[m for m in g['starters'] if m['net'] > main_net.get(m['starter'], -1e9)]] if keep]
        for key, *_ in CELLS:
            se['corner'][key] = corner_only_new(se['corner'][key], se['midscreen'][key])
        stocks = dict(label='Flame stock (Homura) routes', resource='flame stocks', efficient=se, lethal_budget=stock_lethal,
                      lethal=lethal_grid(ch, [r for r in lethal_rows if r['char'] == ch and '(Homura)' in r['route'] and not r.get('install')]))
    mine = [r for r in rows if r['char'] == ch and r['starter']]
    di = [r for r in mine if di_type(r) and '(Homura)' not in r['route'] and not r.get('install')]
    drive_impact = None
    if di:
        drive_impact = dict(label='Drive Impact and stun combos', combos=len(di),
                            types=[dict(type=t, label=lab, combos=sum(di_type(r) == t for r in di),
                                        common=build_common(ch, [dict(r, position='midscreen') if t in AT_WALL else r for r in di if di_type(r) == t], 1, ALL_CAT),
                                        at_wall=t in AT_WALL)   # stuns and wall splats only happen at the wall: one list (shog, 2026-12-02)
                                   for t, lab in DI_TYPES if any(di_type(r) == t for r in di)])
    plain = [r for r in mine if '(Homura)' not in r['route'] and not r.get('install') and not di_type(r)]
    common = build_common(ch, [r for r in plain if not is_jump(r['starter'])])
    jr = [r for r in plain if is_jump(r['starter'])]
    jump = dict(label='Jump-in combos', combos=len(jr), common=build_common(ch, jr),
                lethal=lethal_grid(ch, [r for r in lethal_rows if r['char'] == ch and r.get('jump') and '(Homura)' not in r['route'] and not r.get('install')])) if jr else None
    install = None
    inst = [r for r in mine if r.get('install')]
    if inst:   # level 2 install / mode running at the first hit (shog, 2026-12-02): its own section
        il = lethal_grid(ch, [r for r in lethal_rows if r['char'] == ch and r.get('install')])
        install = dict(label=INSTALL_LABEL.get(ch, 'Level 2 install routes'), resource='the install', combos=len(inst),
                       common=build_common(ch, inst, 1), lethal=il)   # few install combos so far: routes seen once count
    if stocks is not None:
        stocks['common'] = build_common(ch, [r for r in mine if '(Homura)' in r['route'] and not r.get('install')])
    return dict(char=ch, slug=slug(ch), starters=[dict(starter=s, n=cnt[s]) for s in starters], combos=sum(cnt.values()), common=common, jump=jump, drive_impact=drive_impact, install=install, lethal_budget=lethal,
                efficient=efficient, drive_rush=drive_rush, utility=dict(side_switch=side), stocks=stocks,
                lethal=lethal_grid(ch, [r for r in lethal_rows if r['char'] == ch and '(Homura)' not in r['route'] and not r.get('install') and not r.get('jump')]))


def lethal_source(con):
    out = []
    for ch, st, kind, dmg, killed, bs, dst, route, inst in con.execute(f"""
            SELECT h.attacker_char, h.starter, h.hit_kind, h.damage, r.killed, r.back_dist_start, r.dist_start, r.route, r.install
            FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key
            WHERE {E.X} AND h.hit_kind IN ('clean hit', 'counter hit', 'punish counter') AND r.route LIKE '% > %' AND r.back_dist_start IS NOT NULL"""):
        pos = E.position(bs, dst)
        out.append(dict(char=ch, starter=st, kind=kind, damage=dmg or 0, killed=bool(killed), route=route, install=bool(inst), jump=is_jump(route.split(' > ')[0]),
                        position='corner' if pos == 'corner' else 'midscreen'))
    return out


def build(con, chars=None, dry_run=False, quiet=False):
    """Build the combo sheets for chars (default: every character with combos) and, unless dry_run, write them into
    character_combos (only those characters' rows are replaced when chars is given). Returns the sheets.
    The ingest step `combos` calls this for the set's characters (2026-12-13); the efficiency calibration stays global."""
    E.MIN_USES = USES_TIERS[-1]
    cal, rows, table = E.build(con)
    learn_drc_links(rows)
    lr = lethal_source(con)
    every = sorted({r['char'] for r in rows if r['char']})
    chars = [c for c in chars if c in every] if chars else every
    built = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')
    out = []
    for ch in chars:
        d = build_char(ch, rows, table, lr)
        if not d['starters']: continue
        pc = cal['per_char'].get(ch, {})
        d['calibration'] = dict(drive_bar=pc.get('drive_bar', round(cal['drive_bar'])), super_bar=pc.get('super_bar', round(cal['super_bar'])),
                                all_drive_bar=round(cal['drive_bar']), all_super_bar=round(cal['super_bar']))
        out.append(d)
        if not quiet:
            n = lambda p, k: len(d['efficient'][p][k])
            print(f"{ch}: {len(d['starters'])} starters, efficient rows mid {sum(n('midscreen', k) for k, *_ in CELLS)} corner "
                  f"{sum(n('corner', k) for k, *_ in CELLS)}, side switch {len(d['utility']['side_switch'])}, lethal classes "
                  f"{len(d['lethal']['midscreen'])}/{len(d['lethal']['corner'])}")
    if dry_run:
        return out
    STORE.ensure(con)
    if chars == every: con.execute('DELETE FROM character_combos')
    con.executemany('INSERT OR REPLACE INTO character_combos VALUES (?,?,?,?,?)',
                    [(d['char'], d['slug'], built, d['combos'], json.dumps(d, ensure_ascii=False)) for d in out])
    con.commit()
    return out


def rebuild(db, chars=None, recent=False, quiet=False):
    """Rebuild the combo sheets in db and write them (build()); returns the sheets. Takes the sf6.db writer lock first
    (re-entrant: `publish auto --combos` calls this in-process while it holds the process lock, T-119; a child process
    can't share that lock and was refused), then backs up through store.backup_recent: since T-150 one full backup per lock
    window, so inside a window that has one (publish auto, a chain) it reuses it (recent= is kept for callers).
    Raises lock.Locked when another writer holds sf6.db."""
    from shotokan.store import lock
    lock.hold('character_combos.py', db)   # the writer lock (2026-12-15): one writer at a time
    STORE.backup_recent(db, 'combos')   # T-150: the lock window's backup (one per window), not a full one per step
    con = STORE.connect(db)
    try:
        return build(con, chars, quiet=quiet)
    finally:
        con.close()


def main():
    db = sys.argv[1]
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    chars = [arg('--char')] if arg('--char') else None
    if '--dry-run' in sys.argv:   # reads only (a read-only connection): no lock, no backup
        out = build(STORE.connect(db, readonly=True), chars, dry_run=True)
        if arg('--json'): json.dump(out, open(arg('--json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        return
    out = rebuild(db, chars)
    print(f'wrote {len(out)} characters to character_combos')


if __name__ == '__main__':
    main()
