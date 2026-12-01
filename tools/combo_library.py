"""Build a character's combo route library from sf6.db's combo_routes (2026-11-30).

Groups every combo that character landed by route and starter type (clean hit / counter hit / punish counter), and writes
tools/combos/<char>.json: for each route its starter, the Drive and super it needs (from its steps: DRC 3 bars, DR 1 bar, each
OD move 2 bars; SA1/SA2/SA3 and CA 1/2/3/3 super bars), where it was landed (corner when the victim started within 2.5 of the
wall), how often, best and median damage per starter type, how often it killed, and the farthest players' distance at the
first hit it was landed from (max_dist; the lethal check only offers a route inside that range), and the oki it leaves when it
doesn't kill (oki: the median frame advantage when both players are free again, hits.kd_adv, its range, how many combos it's
measured on, and the most common way the victim got up: hard knockdown, back recovery, normal recovery or none; 2026-11-30).
Mai: route steps tagged "(Homura)" are powered-up specials; `stocks` is how many flame stocks the route uses (2026-12-01).
A route seen fewer than MIN times is left out.
The 'hand' section of an existing file (hand-added routes, e.g. from the wiki) is kept as is.

usage: combo_library.py DB CHARACTER|--all [--min 2]   (--all: every character with combos in combo_routes)
"""
import json, os, re, sqlite3, statistics as S, sys, collections as C

CORNER = 2.5
SUPER = {'SA1': 1, 'SA2': 2, 'SA3': 3, 'CA': 3, 'Critical Art': 3}   # the analyzer labels CA 'Critical Art' (fix 2026-12-01)


def needs(route):
    steps = route.split(' > ')
    drive = sum(3 if s.startswith('DRC') else 1 if s == 'DR' else 2 if '(OD)' in s or ' OD ' in f' {s} ' else 0 for s in steps)
    sup = max([SUPER[m.group(1)] for s in steps for m in [re.match(r'(SA[123]|CA|Critical Art)\b', s)] if m] or [0])
    return min(drive, 6), sup


def oki(xs):
    """The advantage a route leaves when it doesn't kill: {adv (median frames), min, max, n, knockdown (most common)}, or None."""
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


def build(con, char, mn):
    rows = con.execute('''SELECT r.route, h.starter, h.hit_kind, h.damage, r.killed, r.corner_dist_start, r.dist_start, h.kd_adv, h.knockdown
                          FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key
                          WHERE r.attacker_char = ? AND COALESCE(s.excluded, '') = '' AND h.hit_kind != 'throw' AND r.route != '' ''', (char,)).fetchall()
    g = C.defaultdict(list)
    for route, starter, kind, dmg, killed, cd, dist, kd, kdn in rows:
        pos = 'corner' if cd is not None and cd <= CORNER else 'midscreen'
        g[(route, pos)].append((starter, kind, dmg, killed, dist, kd, kdn))
    out = []
    for (route, pos), xs in g.items():
        if len(xs) < mn or ' > ' not in route: continue
        drive, sup = needs(route)
        by = {}
        for kind in sorted({x[1] for x in xs}):
            d = [x[2] for x in xs if x[1] == kind]
            by[kind] = dict(n=len(d), best=max(d), median=int(S.median(d)))
        out.append(dict(route=route, starter=C.Counter(x[0] for x in xs).most_common(1)[0][0], position=pos, drive=drive, super=sup,
                        stocks=route.count('(Homura)'),
                        seen=len(xs), killed=sum(bool(x[3]) for x in xs), damage=by, best=max(x[2] for x in xs),
                        max_dist=max([x[4] for x in xs if x[4] is not None] or [None]) if any(x[4] is not None for x in xs) else None,
                        oki=oki(xs)))
    out.sort(key=lambda r: (r['starter'], -r['best']))
    slug = re.sub(r'[^a-z0-9]+', '_', char.lower()).strip('_')
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'combos', f'{slug}.json')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    hand = json.load(open(path, encoding='utf-8')).get('hand', []) if os.path.exists(path) else []
    json.dump(dict(character=char, built_from=f'sf6.db combo_routes ({len(rows)} combos, routes seen {mn}+ times)', notes=__doc__.split('\n\n')[1],
                   seen=out, hand=hand), open(path, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    print(f'{char}: {len(rows)} combos -> {len(out)} routes -> {path}')


if __name__ == '__main__':
    main()
