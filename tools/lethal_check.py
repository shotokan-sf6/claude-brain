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
  - have links the start allows (2026-12-03): the route's needs (combo_efficiency: the first link from wiki frame data,
    link_need, plus the known links in REQUIRES; a button > DRC > button opening learned from the library) can't exceed the
    combo's start: clean hit < counter hit (+2) < punish counter (+4) < Drive Rush / meaty. A raw Drive Rush or perfect parry
    within 2 timer ticks before the hit, or an okizeme hit, counts as Drive Rush / meaty (as in combo_efficiency.py); a
    jump-in as a clean hit. E.g. Cammy 5LP > 5HP needs a punish counter (5LP +5, 5HP 8f startup), so a counter-hit 5LP
    doesn't get it, however the library labelled the one time it was landed.
A lone cancelable 2MK (the combo was the 2MK alone) is never a missed lethal: its cancel can't be hit-confirmed, it has to be
buffered blind (the 2MK hit-confirm coaching rule). The same goes for a lone light (5LP, 2LP, 5LK, 2LK, j.LP, j.LK), a lone fireball and a lone Drive Impact (shog, 2026-12-08).
Two kinds of missed lethal (miss_kind, shog 2026-12-08): 'missed confirm' when the combo was one other move alone (2MP, 5HP...:
it hit and nothing followed), 'wrong route' when the player did combo but a different route would have killed.
A combo is a lethal chance when such a route exists or the combo killed. Converted = it killed. A missed lethal stores the cheapest
route that kills (least super, then least Drive, then the most often seen). Confidence: 'seen killing' when that route has killed in the database,
else 'likely'; one-off library damage (n = 1) is marked 'likely' too.

lethal_route_oki: the frame advantage the suggested route usually leaves when it doesn't kill (the library's oki.adv), for
comparing it with what the route taken left (hits.kd_adv) (2026-11-30).

super_unspent (2026-12-13, shog): a missed lethal whose killing route spends a super while the route taken spent none, e.g. a
double Drive Rush route that burned out where 2MP > SA3 killed. It can be a missed super input as well as a choice; the capture
can't tell them apart. lethal_missed_burnout counts missed lethals whose route taken burned the player out.

Writes table lethal_chances and set_stats lethal_chances / lethals_converted / lethal_missed_confirm / lethal_wrong_route /
lethal_super_unspent / lethal_missed_burnout per player.

usage: lethal_check.py DB [--set SET_KEY ...] [--all]
"""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
import json, os, re, sqlite3, sys, collections as C

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import combo_efficiency as E   # noqa: E402  link rules (COND_ORDER, REQUIRES, link_need)
from combo_library import CA_RE   # noqa: E402  Critical Art labels (CA_HIT, CAA, ...; 2026-12-08)
_drc = {}   # char -> {"X > DRC > Y": need}, learned from the library like character_combos.learn_drc_links
CORNER = 2.5
CA_HP = 2500   # Critical Art: the attacker at 25% of 10,000 life or less
# Tables: shotokan/store/schema.sql (2026-12-10). STORE.ensure(con) creates them.
_lib = {}
LONE_OK = re.compile(r'^(j\.)?[25]?L[PK]$|^2MK$')   # a lone light or 2MK: can't be confirmed, never a missed lethal
from full_review_fireball_drive_rush import is_fb   # noqa: E402  ground fireballs by label, per character


def lone_ok(route, char):
    """A lone hit that can't be confirmed, so never a missed lethal: a light, 2MK, a fireball or a Drive Impact (shog, 2026-12-08)."""
    r = (route or '').strip()
    if not r or ' > ' in r: return False
    return bool(LONE_OK.match(r)) or r.startswith('Drive Impact') or '(fireball)' in r or is_fb(r, char)
METRICS = ('lethal_chances', 'lethals_converted', 'lethal_missed_confirm', 'lethal_wrong_route', 'lethal_super_unspent', 'lethal_missed_burnout')
SUPER_RE = re.compile(r'(SA[123]|Super|Critical Art|CA)')   # a route step that spends super bars


def super_unspent(route_taken, lethal_route, lethal_super):
    """A missed lethal whose killing route spends a super while the route taken spent none (2026-12-13)."""
    return bool(lethal_super) and not SUPER_RE.search(route_taken or '')


def library(char):
    if char not in _lib:
        p = os.path.join(HERE, 'combos', re.sub(r'[^a-z0-9]+', '_', (char or '').lower()).strip('_') + '.json')
        d = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
        _lib[char] = (d.get('seen') or []) + (d.get('composed') or []) + (d.get('hand') or [])   # composed super routes: 2026-12-08
    return _lib[char]


def _drc_key(route):
    steps = [re.sub(r'^DRC.*', 'DRC', x) for x in route.split(' > ')]
    return ' > '.join(steps[:3]) if len(steps) > 2 and steps[1] == 'DRC' else None


def drc_needs(char):
    """What a button > DRC > button opening needs: natural when the library has it on a clean hit 2+ times and in 10%+ of
    its uses; else counter hit when seen on one; else punish counter (character_combos.learn_drc_links, from the library)."""
    if char not in _drc:
        cnt = C.defaultdict(C.Counter)
        for r in library(char):
            k = _drc_key(r['route'])
            if not k: continue
            for kind, v in (r.get('damage') or {}).items(): cnt[k][kind] += v.get('n') or 0
        _drc[char] = {k: ('natural' if c['clean hit'] >= 2 and c['clean hit'] >= 0.1 * sum(c.values()) else 'CH' if c['counter hit'] else 'PC')
                      for k, c in cnt.items()}
    return _drc[char]


def route_need(char, route):
    """The weakest start the route's links work from (E.COND_ORDER)."""
    rq = 'natural'
    for need in [n for pat, n in E.REQUIRES.get(char, []) if re.search(pat, route)] + [E.link_need(char, route), drc_needs(char).get(_drc_key(route))]:
        if need and E.COND_ORDER.index(need) > E.COND_ORDER.index(rq): rq = need
    return rq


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


def best_lethal(char, starter, kind, pos, drive, sup, hp, dist, stocks=None, att_hp=None, cond='natural'):
    ca_ok = att_hp is not None and 0 < att_hp <= CA_HP
    best = None
    for r in library(char):
        if r.get('starter') != starter or r.get('position') != pos or not r['route'].startswith(starter): continue
        if dist is None or r.get('max_dist') is None or dist > r['max_dist'] + 0.1: continue
        if (CA_RE.search(r['route']) and not ca_ok) or not affordable(r, drive, sup, stocks): continue
        if E.COND_ORDER.index(route_need(char, r['route'])) > E.COND_ORDER.index(cond): continue   # a link this start can't make
        d, n = route_damage(r, kind)
        if d is None or d < hp: continue
        key = (r.get('super') or 0, r.get('drive') or 0, -(r.get('seen') or 0), -d)   # cheapest route that kills, then the most proven
        if best is None or key < best[3]: best = (r, d, n, key)
    return best


def check(con, set_keys):
    STORE.ensure(con)
    out = C.Counter()
    for sk in set_keys:
        con.execute('DELETE FROM lethal_chances WHERE set_key=?', (sk,))
        rush = {(r_, n_, p_, t_) for r_, n_, p_, t_ in con.execute("SELECT replay_id, round, player_id, round_timer FROM events WHERE set_key=? AND type IN ('raw drive rush', 'perfect parry')", (sk,))}
        sit_of = dict(con.execute('SELECT hit_id, situation FROM hits WHERE set_key=?', (sk,)))
        rows = con.execute('''SELECT h.hit_id, h.replay_id, h.attacker_id, h.victim_id, h.round, h.round_timer, h.starter, h.hit_kind, h.damage,
                                     h.attacker_char, r.route, r.drive_before, r.super_before, r.victim_hp_before, r.killed, r.corner_dist_start, r.dist_start, r.stocks_before, r.attacker_hp_before
                              FROM hits h JOIN combo_routes r USING (hit_id) WHERE h.set_key=? AND h.hit_kind NOT IN ('throw', 'reversal', 'armor')''', (sk,)).fetchall()
        per = C.Counter()
        for (hid, rid, a, v, rnd, timer, starter, kind, dmg, char, route, drive, sup, hp, killed, cd, dist, stocks, att_hp) in rows:
            if not hp or hp <= 0 or drive is None or sup is None: continue
            pos = 'corner' if cd is not None and cd <= CORNER else 'midscreen'
            if (starter or '').startswith('j.'): cond = 'natural'   # jump-in
            elif any((rid, rnd, a, timer + i) in rush for i in range(3)) or sit_of.get(hid) == 'oki': cond = 'DR/meaty'
            else: cond = {'clean hit': 'natural', 'counter hit': 'CH', 'punish counter': 'PC'}.get(kind, 'natural')
            b = None if (lone_ok(route, char) and not killed) else best_lethal(char, starter, kind, pos, drive, sup, hp, dist, stocks, att_hp, cond)
            if not killed and not b: continue
            conf = None
            if b: conf = 'seen killing' if (b[0].get('killed') and b[2] > 1) else 'likely'
            miss = b and not killed
            mk = ('wrong route' if ' > ' in (route or '') else 'missed confirm') if miss else None
            su = int(super_unspent(route, b[0]['route'], b[0].get('super'))) if miss else None
            con.execute('INSERT INTO lethal_chances VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (hid, sk, rid, a, v, rnd, timer, starter, kind, hp, drive, sup, pos, int(bool(killed)), dmg, route,
                         b[0]['route'] if miss else None, b[1] if miss else None, None if killed else conf,
                         (b[0].get('oki') or {}).get('adv') if miss else None, mk, su))
            per[(a, 'lethal_chances')] += 1
            per[(a, 'lethals_converted')] += int(bool(killed))
            if mk: per[(a, 'lethal_missed_confirm' if mk == 'missed confirm' else 'lethal_wrong_route')] += 1; out[mk] += 1
            if su: per[(a, 'lethal_super_unspent')] += 1; out['super unspent'] += 1
            if miss and '(burnout)' in (route or ''): per[(a, 'lethal_missed_burnout')] += 1
            out['chances'] += 1; out['converted'] += int(bool(killed))
        con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(METRICS))})", (sk, *METRICS))
        players = [r[0] for r in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key=?', (sk,))]
        for p in players:
            for m in METRICS:
                con.execute('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', (sk, p, m, per[(p, m)]))
    con.commit()
    return out


def main():
    db = sys.argv[1]
    con = sqlite3.connect(db)
    if '--all' in sys.argv: keys = [r[0] for r in con.execute('SELECT set_key FROM sets')]
    else: keys = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--set']
    n = check(con, keys)
    print(f"{len(keys)} sets: {n['chances']} lethal chances, {n['converted']} converted, {n['chances'] - n['converted']} missed "
          f"({n['missed confirm']} missed confirms, {n['wrong route']} wrong routes; super unspent {n['super unspent']})")


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'lethal_check')   # Rule 8: back up before writing (2026-12-13)
    main()
