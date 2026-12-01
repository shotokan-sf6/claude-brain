"""Lethal check (2026-11-30): for every combo in a set, was there a route that would have killed, and did the player take it?

For each combo (a hits row with a combo_routes row; throws and reversals left out), the attacker's character library
(tools/combos/<char>.json, built by combo_library.py) is searched for routes that:
  - start with the same starter, at the same position (corner / midscreen), from no farther than the route has been landed
    (the players' distance at the first hit <= the route's max_dist + 0.1);
  - fit the attacker's resources at the first hit: super bars >= the route's super; Drive >= the route's Drive, except that the
    last Drive Rush cancel can be done with less than 3 bars (it burns the player out, which doesn't count when it kills);
  - for Mai, use no more flame stocks (route steps tagged "(Homura)") than she had (combo_routes.stocks_before; NULL counts
    as none, 2026-12-01);
  - use Critical Art (labelled 'CA' or 'Critical Art') only when the attacker was at 25% life or less (CA_HP) before the combo
    (combo_routes.attacker_hp_before, 2026-12-01; NULL = unknown, so no CA routes) and had 3 bars (the route's super);
  - do enough damage: the route's median damage for the same starter type (counter hit / punish counter fall back to clean hit,
    the lower scaling) is at least the victim's life before the combo.
A lone cancelable 2MK (the combo was the 2MK alone) is never a missed lethal: its cancel can't be hit-confirmed, it has to be
buffered blind (the 2MK hit-confirm coaching rule).
A combo is a lethal chance when such a route exists or the combo killed. Converted = it killed. A missed lethal stores the cheapest
route that kills (least super, then least Drive, then the most often seen). Confidence: 'seen killing' when that route has killed in the database,
else 'likely'; one-off library damage (n = 1) is marked 'likely' too.

lethal_route_oki: the frame advantage the suggested route usually leaves when it doesn't kill (the library's oki.adv), for
comparing it with what the route taken left (hits.kd_adv) (2026-11-30).

Writes table lethal_chances and set_stats lethal_chances / lethals_converted per player.

usage: lethal_check.py DB [--set SET_KEY ...] [--all]
"""
import json, os, re, sqlite3, sys, collections as C

HERE = os.path.dirname(os.path.abspath(__file__))
CORNER = 2.5
CA_HP = 2500   # Critical Art: the attacker at 25% of 10,000 life or less
SCHEMA = '''CREATE TABLE IF NOT EXISTS lethal_chances (
  hit_id INTEGER PRIMARY KEY REFERENCES hits ON DELETE CASCADE, set_key TEXT, replay_id TEXT, attacker_id INTEGER, victim_id INTEGER,
  round INTEGER, round_timer INTEGER, starter TEXT, hit_kind TEXT, victim_hp INTEGER, drive_before REAL, super_before REAL, position TEXT,
  converted INTEGER, damage INTEGER, route_taken TEXT, lethal_route TEXT, lethal_route_damage INTEGER, confidence TEXT,
  lethal_route_oki INTEGER);'''
_lib = {}


def library(char):
    if char not in _lib:
        p = os.path.join(HERE, 'combos', re.sub(r'[^a-z0-9]+', '_', (char or '').lower()).strip('_') + '.json')
        d = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
        _lib[char] = (d.get('seen') or []) + (d.get('hand') or [])
    return _lib[char]


def route_damage(r, kind):
    dmg = r.get('damage') or {}
    for k in (kind, 'clean hit'):
        if k in dmg: return dmg[k]['median'], dmg[k]['n']
    return None, 0


def affordable(r, drive, sup, stocks=None):
    if (r.get('super') or 0) > int(sup + 1e-6): return False
    if (r.get('stocks') or 0) > (stocks or 0): return False   # Mai: a route with powered specials needs that many flame stocks
    need = r.get('drive') or 0
    if drive + 1e-6 >= need: return True
    return 'DRC' in r['route'] and drive > 0 and drive + 1e-6 >= need - 3 + 0.01   # last DRC on what's left (burns out)


def best_lethal(char, starter, kind, pos, drive, sup, hp, dist, stocks=None, att_hp=None):
    ca_ok = att_hp is not None and 0 < att_hp <= CA_HP
    best = None
    for r in library(char):
        if r.get('starter') != starter or r.get('position') != pos or not r['route'].startswith(starter): continue
        if dist is None or r.get('max_dist') is None or dist > r['max_dist'] + 0.1: continue
        if (re.search(r'(^| > )(CA|Critical Art)\b', r['route']) and not ca_ok) or not affordable(r, drive, sup, stocks): continue
        d, n = route_damage(r, kind)
        if d is None or d < hp: continue
        key = (r.get('super') or 0, r.get('drive') or 0, -(r.get('seen') or 0), -d)   # cheapest route that kills, then the most proven
        if best is None or key < best[3]: best = (r, d, n, key)
    return best


def check(con, set_keys):
    con.executescript(SCHEMA)
    if 'lethal_route_oki' not in [r[1] for r in con.execute('PRAGMA table_info(lethal_chances)')]:
        con.execute('ALTER TABLE lethal_chances ADD COLUMN lethal_route_oki INTEGER')
    out = C.Counter()
    for sk in set_keys:
        con.execute('DELETE FROM lethal_chances WHERE set_key=?', (sk,))
        rows = con.execute('''SELECT h.hit_id, h.replay_id, h.attacker_id, h.victim_id, h.round, h.round_timer, h.starter, h.hit_kind, h.damage,
                                     h.attacker_char, r.route, r.drive_before, r.super_before, r.victim_hp_before, r.killed, r.corner_dist_start, r.dist_start, r.stocks_before, r.attacker_hp_before
                              FROM hits h JOIN combo_routes r USING (hit_id) WHERE h.set_key=? AND h.hit_kind NOT IN ('throw', 'reversal')''', (sk,)).fetchall()
        per = C.Counter()
        for (hid, rid, a, v, rnd, timer, starter, kind, dmg, char, route, drive, sup, hp, killed, cd, dist, stocks, att_hp) in rows:
            if not hp or hp <= 0 or drive is None or sup is None: continue
            pos = 'corner' if cd is not None and cd <= CORNER else 'midscreen'
            b = None if (route == '2MK' and not killed) else best_lethal(char, starter, kind, pos, drive, sup, hp, dist, stocks, att_hp)
            if not killed and not b: continue
            conf = None
            if b: conf = 'seen killing' if (b[0].get('killed') and b[2] > 1) else 'likely'
            miss = b and not killed
            con.execute('INSERT INTO lethal_chances VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (hid, sk, rid, a, v, rnd, timer, starter, kind, hp, drive, sup, pos, int(bool(killed)), dmg, route,
                         b[0]['route'] if miss else None, b[1] if miss else None, None if killed else conf,
                         (b[0].get('oki') or {}).get('adv') if miss else None))
            per[(a, 'lethal_chances')] += 1
            per[(a, 'lethals_converted')] += int(bool(killed))
            out['chances'] += 1; out['converted'] += int(bool(killed))
        con.execute("DELETE FROM set_stats WHERE set_key=? AND metric IN ('lethal_chances','lethals_converted')", (sk,))
        players = [r[0] for r in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key=?', (sk,))]
        for p in players:
            for m in ('lethal_chances', 'lethals_converted'):
                con.execute('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', (sk, p, m, per[(p, m)]))
    con.commit()
    return out


def main():
    db = sys.argv[1]
    con = sqlite3.connect(db)
    if '--all' in sys.argv: keys = [r[0] for r in con.execute('SELECT set_key FROM sets')]
    else: keys = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--set']
    n = check(con, keys)
    print(f"{len(keys)} sets: {n['chances']} lethal chances, {n['converted']} converted, {n['chances'] - n['converted']} missed")


if __name__ == '__main__':
    main()
