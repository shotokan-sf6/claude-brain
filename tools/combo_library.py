"""Build a character's combo route library from sf6.db's combo_routes (2026-11-30).

Groups every combo that character landed by route and starter type (clean hit / counter hit / punish counter), and writes
tools/combos/<char>.json: for each route its starter, the Drive and super it needs (from its steps: DRC 3 bars, DR 1 bar, each
OD move 2 bars; SA1/SA2/SA3 and CA 1/2/3/3 super bars), where it was landed (corner when the victim started within 2.5 of the
wall), how often, best and median damage per starter type, how often it killed, and the farthest players' distance at the
first hit it was landed from (max_dist; the lethal check only offers a route inside that range), and the oki it leaves when it
doesn't kill (oki: the median frame advantage when both players are free again, hits.kd_adv, its range, how many combos it's
measured on, and the most common way the victim got up: hard knockdown, back recovery, normal recovery or none; 2026-11-30).
Mai: route steps tagged "(Homura)" are powered-up specials; `stocks` is how many flame stocks the route uses (2026-12-01).
Kimberly (T-136, 2026-12-18): `stocks` is how many spray cans the route throws (a 'Spray can' step 1, 'Double Spray Cans' 2,
kimberly_stocks.cans_in; a can that opened the combo counts, since combo_routes.stocks_before is read before its throw).
Ryu (T-242, 2026-12-26): `stocks` is 1 when a step is a move done with a Denjin Charge ('Hashogeki (Denjin) (H)') that the route didn't
charge itself (denjin_charge.charges_in).
A route seen fewer than MIN times is left out.
The 'hand' section of an existing file (hand-added routes, e.g. from the wiki) is kept as is.
Super levels (2026-12-08): every label style the analyzer uses counts: SA1-3, Critical Art / CA (3), "Super Lv1" / "Super LV3",
"Super 01" / "Super 2", "Misogi (level 2 super)" (super_level). Before this, those unnamed styles counted as 0 bars.
Composed super routes (2026-12-08, the 'composed' section): super-ending routes rarely repeat exactly (each one seen once), so
none reached MIN and the lethal check never offered a super. For each route in 'seen' without a super, ending in move X,
a "route > S" is added for each super S that the character has gone into from X at least TRANS_MIN times in any combo. Its
damage is the route's median plus the super's added damage: the median of (combo damage - the median damage of the same
combo without the super) over that character's combos ending X > S, grouped by the steps before the super (1-2, 3-4, 5+;
falls back to all lengths, each scaled to this route's length by SUPER_ADD and never above their plain median: borrowed as it was,
the damage a super adds to a short combo put long routes too high; T-285, 2026-12-28). Needs ADD_MIN such pairs. Composed routes carry seen 0, `composed_from` and `super_add`; the
lethal check marks them 'likely'.
Counter flags (2026-12-16, T-63): `flagged` per route is {starter type: uses} counted only in games whose capture has the
counter flags (shotokan/counterflags.py), since an older capture's "clean hit" may have been a punish counter. `damage` keeps
every game.
Opening links (T-238, 2026-12-25): the file's `links` is {opening ('X > Y', or 'X > DRC > Y'): {starter type: uses}} over every combo,
the ones seen once included, counted by combo_efficiency.link_uses: flagged captures only, and no oki, Drive Rush, perfect
parry, install, stun or airborne start (those give more frames than the hit type says, or a juggle). lethal_check.links learns what
an opening needs from it.
Starters and max_dist (2026-12-17, T-104): a route's starter is the most common starter among its uses that the analyzer
named; a raw action name (RAW_NAME: ASSAULT_ROLE, BAS_STD_CRH, 5220_DRD_ML_ST, 623K_START_OD, _237 ...) never is, and a route
whose every use has one is left out (the full move vocabulary is T-90). max_dist is the farthest first-hit distance among the
uses that starter opened: a use labelled with another starter doesn't set it (Mai 2MP > Ryuuenbu (H) > Hissatsu Shinobi
Bachi (L) read 2.42 units from one use whose first hit was an OD Kachousen landing during a forward dash, starter
BAS_FORWARD_START, the route read from the 2MP after it; the starter's other 47 uses reach 1.05).
Patches (T-105, shog 2026-12-18, grill P2 / P4): every use carries its game's patch (games.patch, shotokan/patches.py).
`patches` per route is {version: uses} (untagged games count only in the pooled fields); a route used on two or more
patches also gets `by_patch` {version: {seen, killed, best, damage, flagged, max_dist}}, the same fields from that patch's
uses only (one patch: the pooled fields are that patch's). The file's `patch_order` lists the versions oldest first (the
patches table's go-lives). Readers ask for a patch's view (lethal_check.library(char, patch), route_view): a route counts
from the newest patch at or before it that saw it (its basis); one whose basis is older is kept, marked stale ("not seen
since the patch": might have changed), and a route seen only on later patches is left out, so an old set is judged
against its own patch's routes. No data threshold: the first use on a new patch makes a route current again. Composed
routes take their base route's `patches` / `by_patch` (the super's added damage is pooled over patches); hand routes have
no `patches` and count on every patch, never stale.

usage: combo_library.py DB CHARACTER|--all [--min 2]   (--all: every character with combos in combo_routes)
"""
import json, os, re, sqlite3, statistics as S, sys, collections as C
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import counterflags as CF   # noqa: E402  counter flags per game (T-63, 2026-12-16)
import combo_efficiency as E   # noqa: E402  link_uses: where each opening link was landed (T-238)
import kimberly_stocks   # noqa: E402  Kimberly's spray cans in a route (T-136)
import denjin_charge     # noqa: E402  Ryu's Denjin Charge in a route (T-242)

CORNER = 2.5
SUPER = {'SA1': 1, 'SA2': 2, 'SA3': 3, 'CA': 3, 'Critical Art': 3}   # the analyzer labels CA 'Critical Art' (fix 2026-12-01)
TRANS_MIN = 2   # a composed super route needs the move > super transition seen this often
ADD_MIN = 2     # and this many measured super increments
# The damage a super adds by how many steps come before it (1 to 6, then 7+): the median over every character's combos that
# landed with and without it (T-285, 2026-12-28: 6,706 combos). Only the ratio between two lengths is used, to scale a borrowed increment.
SUPER_ADD = {1: (1760, 1525, 1200, 1098, 840, 620, 471), 2: (1931, 1791, 1480, 1251, 1120, 1120, 982), 3: (2905, 2400, 2000, 2000, 2000, 1946, 1730)}
RAW_NAME = re.compile(r'_|^[0-9]{3,}')   # a raw action name the analyzer didn't name (T-104); shotokan/punish.is_starter uses it too
CA_RE = re.compile(r'(^| > )(CA|CAA|Critical Art)(?![A-Za-z0-9])')   # Critical Art: 'Critical Art ...', 'CA', 'CA_HIT', 'CAA'
_SUP_RE = [(re.compile(r'^(SA)([123])(?![0-9])'), None), (re.compile(r'^(CA|CAA|Critical Art)(?![A-Za-z0-9])'), 3),
           (re.compile(r'^Super ?(?:LV|Lv|lv|0)?([123])(?![0-9])'), None), (re.compile(r'\(level ([123]) super\)'), None)]


def super_level(step):
    """Super bars a route step uses (0 if it isn't a super)."""
    for rx, fixed in _SUP_RE:
        m = rx.search(step)
        if m: return fixed or int(m.groups()[-1])
    return 0


def route_stocks(route):
    """The character resource a route spends, matched against combo_routes.stocks_before: Mai's flame stocks ('(Homura)'
    steps), Kimberly's spray cans (T-136) or Ryu's Denjin Charge (T-242). The step labels are each character's own, so one count
    serves them all."""
    return (route or '').count('(Homura)') + kimberly_stocks.cans_in(route) + denjin_charge.charges_in(route)


def needs(route):
    steps = route.split(' > ')
    drive = sum(3 if s.startswith('DRC') else 1 if s in ('DR', 'SJC') else 2 if '(OD)' in s or ' OD ' in f' {s} ' else 0 for s in steps)   # SJC: C. Viper's 1-bar super jump cancel
    sup = max([super_level(s) for s in steps] or [0])
    return min(drive, 6), sup


def oki(xs):
    """The advantage a route leaves when it doesn't kill: {adv (median frames), min, max, n, knockdown (most common)}, or None. Uses that
    were cancelled into another move are left out (E.OWN_KD, T-266)."""
    kd = [(x[5], x[6] or 'none') for x in xs if not x[3] and x[5] is not None]
    if not kd: return None
    a = [k for k, _ in kd]
    return dict(adv=int(S.median(a)), min=min(a), max=max(a), n=len(a), knockdown=C.Counter(k for _, k in kd).most_common(1)[0][0])


def main():
    db, char = sys.argv[1], sys.argv[2]
    mn = int(sys.argv[sys.argv.index('--min') + 1]) if '--min' in sys.argv else 2
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    chars = [r[0] for r in con.execute('SELECT DISTINCT attacker_char FROM combo_routes WHERE attacker_char IS NOT NULL ORDER BY 1')] if char == '--all' else [char]
    for ch in chars: build(con, ch, mn)


def patch_order(con):
    """The patches table's versions, oldest go-live first (T-105); [] without the table."""
    try:
        return [v for v, in con.execute('SELECT version FROM patches WHERE go_live_utc IS NOT NULL ORDER BY go_live_utc, version')]
    except sqlite3.OperationalError:
        return []


def _uses(xs, starter):
    """The per-patch fields of one route from its uses xs (T-105; the same rules as the pooled fields)."""
    dists = [x[4] for x in xs if x[0] == starter and x[4] is not None]
    by = {}
    for kind in sorted({x[1] for x in xs}):
        d = [x[2] for x in xs if x[1] == kind]
        by[kind] = dict(n=len(d), best=max(d), median=int(S.median(d)))
    return dict(seen=len(xs), killed=sum(bool(x[3]) for x in xs), best=max(x[2] for x in xs), damage=by,
                flagged=dict(C.Counter(x[1] for x in xs if x[7])), max_dist=max(dists) if dists else None)


def patch_fields(xs, starter):
    """(patches, by_patch) of one route (T-105): {version: uses} over its tagged uses, and the per-patch fields when two or
    more patches saw it (else None: the pooled fields are that one patch's)."""
    per = C.defaultdict(list)
    for x in xs:
        if x[8]: per[x[8]].append(x)
    pats = {p: len(v) for p, v in sorted(per.items())}
    return pats, ({p: _uses(v, starter) for p, v in sorted(per.items())} if len(per) > 1 else None)


def build(con, char, mn, out_dir=None):
    """Write tools/combos/<slug>.json for one character (out_dir: another folder, for tests; T-105). Returns the path."""
    rows = con.execute(f'''SELECT r.route, h.starter, h.hit_kind, h.damage, r.killed, r.corner_dist_start, r.dist_start, {E.OWN_KD}, h.knockdown,
                                 {CF.flagged_sql('h.replay_id')}, g.patch
                          FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key
                          LEFT JOIN games g ON g.replay_id = h.replay_id
                          WHERE r.attacker_char = ? AND COALESCE(s.excluded, '') = '' AND h.hit_kind != 'throw' AND r.route != '' ''', (char,)).fetchall()
    g = C.defaultdict(list)
    for route, starter, kind, dmg, killed, cd, dist, kd, kdn, flg, patch in rows:
        pos = 'corner' if cd is not None and cd <= CORNER else 'midscreen'
        g[(route, pos)].append((starter, kind, dmg, killed, dist, kd, kdn, bool(flg), patch if patch and patch != 'mixed' else None))
    out, raw_only = [], 0
    for (route, pos), xs in g.items():
        if len(xs) < mn or ' > ' not in route: continue
        named = C.Counter(x[0] for x in xs if x[0] and not RAW_NAME.search(x[0]))
        if not named:
            raw_only += 1; continue   # only raw action names opened it (T-104)
        starter = named.most_common(1)[0][0]
        dists = [x[4] for x in xs if x[0] == starter and x[4] is not None]   # uses that starter opened (T-104)
        drive, sup = needs(route)
        by = {}
        for kind in sorted({x[1] for x in xs}):
            d = [x[2] for x in xs if x[1] == kind]
            by[kind] = dict(n=len(d), best=max(d), median=int(S.median(d)))
        out.append(dict(route=route, starter=starter, position=pos, drive=drive, super=sup,
                        stocks=route_stocks(route),
                        seen=len(xs), killed=sum(bool(x[3]) for x in xs), damage=by, best=max(x[2] for x in xs),
                        flagged=dict(C.Counter(x[1] for x in xs if x[7])),   # uses in flagged captures by starter type (T-63, 2026-12-16)
                        max_dist=max(dists) if dists else None,
                        oki=oki(xs)))
        pats, byp = patch_fields(xs, starter)   # T-105: the patches that saw it, and per patch when more than one
        out[-1]['patches'] = pats
        if byp: out[-1]['by_patch'] = byp
    out.sort(key=lambda r: (r['starter'], -r['best']))
    composed = compose(g, out)
    slug = re.sub(r'[^a-z0-9]+', '_', char.lower()).strip('_')
    path = os.path.join(out_dir or os.path.join(os.path.dirname(os.path.abspath(__file__)), 'combos'), f'{slug}.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    hand = json.load(open(path, encoding='utf-8')).get('hand', []) if os.path.exists(path) else []
    json.dump(dict(character=char, built_from=f'sf6.db combo_routes ({len(rows)} combos, routes seen {mn}+ times)', notes=__doc__.split('\n\n')[1],
                   patch_order=patch_order(con), links=dict(sorted(E.link_uses(con, char).get(char, {}).items())), seen=out, composed=composed, hand=hand), open(path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'{char}: {len(rows)} combos -> {len(out)} routes + {len(composed)} composed super routes -> {path}'
          + (f' ({raw_only} routes opened only by raw action names left out)' if raw_only else ''))
    return path


VIEW_FIELDS = ('seen', 'killed', 'best', 'damage', 'flagged', 'max_dist')


def patch_index(order, patch):
    """A patch's place in patch_order; a version the file doesn't list (a patch newer than the build) comes after all."""
    return order.index(patch) if patch in order else len(order)


def route_view(r, patch, order):
    """One route as the lethal check sees it on `patch` (T-105, grill P2 / P4), or None when it doesn't apply yet.
    patch None (an untagged game) or a route without `patches` (hand-added, or a library built before T-105): the route as
    stored, unmarked. Else its basis is the newest patch at or before `patch` that saw it: None (only later patches saw
    it) -> left out; the basis's own fields from `by_patch` when it has them; `basis` = that version and `stale` = True when
    the basis is older than `patch` ("not seen since the patch": might have changed). A route whose uses were all in
    untagged games (patches {}) counts as stored, unmarked."""
    pats = r.get('patches')
    if patch is None or pats is None:
        return r
    if not pats:
        return r
    i = patch_index(order, patch)
    seen = [p for p in pats if patch_index(order, p) <= i]
    if not seen:
        return None
    basis = max(seen, key=lambda p: patch_index(order, p))
    v = dict(r, basis=basis, stale=basis != patch)
    v.update({k: (r.get('by_patch') or {}).get(basis, {}).get(k, r.get(k)) for k in VIEW_FIELDS} if r.get('by_patch') else {})
    return v


def _bucket(n):
    return '1-2' if n <= 2 else '3-4' if n <= 4 else '5+'


def borrowed(pairs, steps, level):
    """The damage a super adds to a route of `steps` steps, from (damage added, steps before the super) pairs of other lengths (T-285):
    each scaled to this length, and never more than their plain median, so a borrowed increment only gets smaller."""
    t = SUPER_ADD[level]
    at = lambda n: t[min(max(n, 1), len(t)) - 1]
    return min(S.median([a for a, _ in pairs]), S.median([a * at(steps) / at(n) for a, n in pairs]))


def compose(g, out):
    """Composed super routes (see the module notes): seen routes without a super + a super the character has gone into from
    the route's last move, damage = route median + the super's measured added damage."""
    full = C.defaultdict(list)   # route -> [(kind, damage)] over both positions
    for (route, _), xs in g.items():
        full[route] += [(x[1], x[2]) for x in xs]
    trans = C.Counter(); add = C.defaultdict(list)
    for route, xs in full.items():
        st = route.split(' > ')
        if len(st) < 2 or not super_level(st[-1]) or super_level(st[-2]): continue
        trans[(st[-2], st[-1])] += len(xs)
        base = full.get(' > '.join(st[:-1]))
        if not base: continue
        for kind, d in xs:
            same = [b for k, b in base if k == kind] or [b for _, b in base]
            inc = d - S.median(same)
            if inc > 0:
                add[(st[-2], st[-1], _bucket(len(st) - 1))].append((inc, len(st) - 1)); add[(st[-2], st[-1], 'all')].append((inc, len(st) - 1))
    have = {(r['route'], r['position']) for r in out}
    res = []
    for r in out:
        st = r['route'].split(' > ')
        if r['super'] or not st: continue
        for (x, s), n in trans.items():
            if x != st[-1] or n < TRANS_MIN: continue
            route = r['route'] + ' > ' + s
            if (route, r['position']) in have: continue
            inc = add.get((x, s, _bucket(len(st))), [])
            own = len(inc) >= ADD_MIN
            if not own: inc = add.get((x, s, 'all'), [])
            if len(inc) < ADD_MIN: continue
            a = int(S.median([i for i, _ in inc]) if own else borrowed(inc, len(st), super_level(s)))
            if denjin_charge.charges_in(route) > 1 or not denjin_charge.route_fits(route, denjin_charge.charges_in(route)): continue   # T-242: one charge at most
            drive, sup = needs(route)
            dmg = {k: dict(n=v['n'], best=v['best'] + a, median=v['median'] + a) for k, v in r['damage'].items()}
            res.append(dict(route=route, starter=r['starter'], position=r['position'], drive=drive, super=sup, stocks=route_stocks(route),
                            seen=0, killed=0, damage=dmg, flagged=r['flagged'], best=r['best'] + a, max_dist=r['max_dist'], oki=None,
                            composed_from=r['route'], super_add=a, super_add_n=len(inc), transition_seen=n))
            if 'patches' in r:   # T-105: the base route's patches; per patch its damage + the (pooled) super increment
                res[-1]['patches'] = dict(r['patches'])
            if r.get('by_patch'):
                res[-1]['by_patch'] = {p: dict(v, seen=0, killed=0, best=v['best'] + a,
                                               damage={k: dict(n=d['n'], best=d['best'] + a, median=d['median'] + a) for k, d in v['damage'].items()})
                                       for p, v in r['by_patch'].items()}
    res.sort(key=lambda r: (r['starter'], -r['best']))
    return res


if __name__ == '__main__':
    main()
