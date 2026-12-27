"""Lethal check (2026-11-30): for every combo in a set, was there a route that would have killed, and did the player take it?

For each combo (a hits row with a combo_routes row; throws and reversals left out), the attacker's character library
(tools/combos/<char>.json, built by combo_library.py) is searched for routes that:
  - start with the same starter, at the same position (corner / midscreen), from no farther than the route has been landed
    (the players' distance at the first hit <= the route's max_dist + 0.1);
  - fit the attacker's resources at the first hit: super bars >= the route's super; Drive >= the route's Drive, except that the
    last Drive Rush cancel can be done with less than 3 bars (it burns the player out, which doesn't count when it kills);
  - for Mai, use no more flame stocks (route steps tagged "(Homura)") than she had (combo_routes.stocks_before; NULL counts
    as none, 2026-12-01); for Kimberly, no more spray cans ('Spray can' 1, 'Double Spray Cans' 2; the library's `stocks`)
    than she held (T-136, 2026-12-18: the same stocks_before, from kimberly_stocks.timeline; likely, the game shows no count);
    for Ryu, a '(Denjin)' step needs the Denjin Charge, and with one in hand the plain H / OD version, SA1 and SA2 aren't there to be
    chosen (T-242, 2026-12-26: denjin_charge.route_fits; the same stocks_before, 0 / 1);
  - use Critical Art (labelled 'CA' or 'Critical Art') only when the attacker was at 25% life or less (CA_HP) before the combo
    (combo_routes.attacker_hp_before, 2026-12-01; NULL = unknown, so no CA routes) and had 3 bars (the route's super);
  - do enough damage: the route's median damage for the same starter type (counter hit / punish counter fall back to clean hit,
    the lower scaling) is at least the victim's life before the combo.
  - have links the start allows (2026-12-03): what the route's opening link needs (combo_efficiency.Links.need, T-238: the
    known links in REQUIRES; the frame data for links and cancels; the library's `links`, where the opening was landed, for
    what the frame data can't tell and for button > DRC > button) can't exceed the combo's start: clean hit < counter hit (+2) < punish counter (+4) < Drive Rush / meaty. A raw Drive Rush or perfect parry
    within 2 timer ticks before the hit counts as Drive Rush / meaty, an okizeme hit only for a link: a cancel (Drive Rush cancel too) or a target combo
    starts at contact, so there it gets what the hit type gives (combo_efficiency.start_cond / Links.works, T-239); a jump-in
    counts as a clean hit. E.g. Cammy 5LP > 5HP needs a punish counter (5LP +5, 5HP 8f startup), so a counter-hit 5LP
    doesn't get it, however the library labelled the one time it was landed; Terry 2MP > Power Charge (H) needs one too (4 frames
    more startup than the hitstun left at the cancel).
A lone cancelable 2MK (the combo was the 2MK alone) is never a missed lethal: its cancel can't be hit-confirmed, it has to be
buffered blind (the 2MK hit-confirm coaching rule). The same goes for a lone light (5LP, 2LP, 5LK, 2LK, j.LP, j.LK), a lone fireball and a lone Drive Impact (shog, 2026-12-08).
Exception (T-53, shog 2026-12-16): a lone light that landed as a punish counter can be a missed lethal (a confirmed hit with a
big confirm window), when the game's capture carries the counter flags (shotokan/counterflags.py; the old-capture estimate
doesn't count). A counter-hit light only when LONE_LIGHT_CH is on: shog's rule was to keep it if notables confirm counter-hit
lights consistently (CH_CONFIRM_MIN) and drop it if they also struggle; measured with `counter_hit_light_confirms()`.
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

Light confirms (T-66, shog approved 2026-12-16): the same step writes, per player and set (set_stats) and per game (game_stats),
how many ground lights (5LP, 2LP, 5LK, 2LK) that landed as a counter hit, a punish counter or a clean hit were confirm chances
and how many the player turned into a combo, plus the counter-hit chances where a counter-hit-only route existed and how many
took one (LIGHT_KEYS: lcf_ch_n / lcf_ch_combo, lcf_pc_n / lcf_pc_combo, lcf_clean_n / lcf_clean_combo, lcf_ch_route_n /
lcf_ch_route_took). A chance is light_confirm(): flagged captures only (shotokan/counterflags.py), not oki, not a Drive Rush /
perfect parry start, and the library had a combo from that light the start allows. The T-53 measurement
counter_hit_light_confirms() uses the same rule, by group. Registry: ch_light_confirm_pct, pc_light_confirm_pct,
clean_light_confirm_pct, ch_route_pct. Backfill without the rest of the lethal check: `cli.py counterflags lights-backfill`.

Patches (T-105, shog 2026-12-18, grill P2 / P4): each combo is checked against its game's patch (games.patch) through
library(char, patch): routes seen only on a later patch don't apply (an old set is judged against its own patch's routes),
routes last seen on an earlier patch still do, marked stale. A missed lethal stores route_patch (the patch the suggested
route's numbers come from) and route_stale (1: the route hasn't been seen since the game's patch went live, so it might
have changed; NULL for an untagged game or a route without patch data). The light confirms use the same view. Confidence
('seen killing' / 'likely') is unchanged: it says what the database saw, on the route's own patch.

usage: lethal_check.py DB [--set SET_KEY ...] [--all]
"""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
from shotokan import counterflags as CF   # noqa: E402  per-game counter-flags fact (T-61 / T-53, 2026-12-16)
import json, os, re, sqlite3, sys, collections as C

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import combo_efficiency as E   # noqa: E402  link rules (COND_ORDER, Links)
import denjin_charge as DC   # noqa: E402  Ryu's Denjin Charge (T-242)
from shotokan import comboroutes as CR   # noqa: E402
from combo_library import CA_RE, route_view   # noqa: E402  Critical Art labels (CA_HIT, CAA, ...; 2026-12-08); a route on one patch (T-105)
_links = {}   # char -> combo_efficiency.Links: what its opening links need (T-238)
CORNER = 2.5
CA_HP = 2500   # Critical Art: the attacker at 25% of 10,000 life or less
# Tables: shotokan/store/schema.sql (2026-12-10). STORE.ensure(con) creates them.
_lib = {}   # (char, patch) -> routes (T-105: one view per patch)
_raw = {}   # char -> (routes, patch_order) as stored
_uses = {}   # char -> the file's `links` (None: built before T-238)
LONE_OK = re.compile(r'^(j\.)?[25]?L[PK]( \(1\+ drink\))?$|^2MK$')   # a lone light or 2MK: can't be confirmed, never a missed lethal
LIGHT = re.compile(r'^(j\.)?[25]?L[PK]( \(1\+ drink\))?$')
LONE_LIGHT_PC = True    # T-53 (shog, 2026-12-16): a lone punish-counter light can be a missed lethal (captures with counter flags)
LONE_LIGHT_CH = False   # a lone counter-hit light too? Off: see CH_CONFIRM_MIN and counter_hit_light_confirms()
CH_CONFIRM_MIN = 0.60   # notables must turn this share of counter-hit lights with a route into a combo for the rule to apply
from full_review_fireball_drive_rush import is_fb   # noqa: E402  ground fireballs by label, per character


def lone_ok(route, char, kind=None, flagged=False):
    """A lone hit that can't be confirmed, so never a missed lethal: a light, 2MK, a fireball or a Drive Impact (shog, 2026-12-08).
    A lone light that landed as a punish counter (LONE_LIGHT_PC) or a counter hit (LONE_LIGHT_CH) in a game whose capture has
    the counter flags can be confirmed, so it is checked like any other hit (T-53, 2026-12-16)."""
    r = (route or '').strip()
    if not r or ' > ' in r: return False
    if flagged and LIGHT.match(r) and ((kind == 'punish counter' and LONE_LIGHT_PC) or (kind == 'counter hit' and LONE_LIGHT_CH)):
        return False
    return bool(LONE_OK.match(r)) or r.startswith('Drive Impact') or '(fireball)' in r or is_fb(r, char)
LC_COLS = ('hit_id,set_key,replay_id,attacker_id,victim_id,round,round_timer,starter,hit_kind,victim_hp,drive_before,super_before,position,'
           'converted,damage,route_taken,lethal_route,lethal_route_damage,confidence,lethal_route_oki,miss_kind,super_unspent,route_patch,route_stale')
METRICS = ('lethal_chances', 'lethals_converted', 'lethal_missed_confirm', 'lethal_wrong_route', 'lethal_super_unspent', 'lethal_missed_burnout')
SUPER_RE = re.compile(r'\b(SA[123]|Super|Critical Art|CA)\b')   # a route step that spends super bars


def super_unspent(route_taken, lethal_route, lethal_super):
    """A missed lethal whose killing route spends a super while the route taken spent none (2026-12-13)."""
    return bool(lethal_super) and not SUPER_RE.search(route_taken or '')


def _load(char):
    """(routes, patch_order) of a character's library file, read once."""
    if char not in _raw:
        p = os.path.join(HERE, 'combos', re.sub(r'[^a-z0-9]+', '_', (char or '').lower()).strip('_') + '.json')
        d = json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}
        _raw[char] = ((d.get('seen') or []) + (d.get('composed') or []) + (d.get('hand') or []),   # composed super routes: 2026-12-08
                      list(d.get('patch_order') or []))
        _uses[char] = d.get('links')
    return _raw[char]


def library(char, patch=None):
    """The character's routes. patch None: every route as stored (pooled over patches; the pre-T-105 view). patch = a
    version (the game's games.patch): the routes that applied on that patch (combo_library.route_view, T-105): a route seen
    only on later patches is left out, one last seen on an earlier patch is kept with stale = True and basis = that patch."""
    if (char, patch) not in _lib:
        routes, order = _load(char)
        _lib[(char, patch)] = routes if patch is None else [v for v in (route_view(r, patch, order) for r in routes) if v is not None]
    return _lib[(char, patch)]


def links(char):
    """The character's opening links (combo_efficiency.Links, T-238), from the library file's `links`: where each opening was landed
    in captures with the counter flags, starts that give extra frames left out. A file built before T-238 has none: its
    routes' `flagged` uses stand in. A hand-added route's uses count as they are given."""
    if char not in _links:
        routes = library(char)
        uses = C.defaultdict(C.Counter, {k: C.Counter(v) for k, v in (_uses.get(char) or {}).items()})
        for r in routes:
            if 'composed_from' in r or ('flagged' in r and _uses.get(char) is not None) or not E.link_key(r['route']): continue
            n = r['flagged'] if 'flagged' in r else {k: v.get('n') or 0 for k, v in (r.get('damage') or {}).items()}
            uses[E.link_key(r['route'])].update({k: v for k, v in (n or {}).items() if k in E.LINK_KINDS})
        _links[char] = E.Links(char, uses)
    return _links[char]


def route_need(char, route):
    """The weakest start the route's links work from (E.COND_ORDER): the one rule is combo_efficiency.Links.need (T-238)."""
    return links(char).need(route)


def route_damage(r, kind):
    dmg = r.get('damage') or {}
    for k in (kind, 'clean hit'):
        if k in dmg: return dmg[k]['median'], dmg[k]['n']
    return None, 0


def affordable(r, drive, sup, stocks=None):
    if (r.get('super') or 0) > int(sup + 1e-6): return False
    if (r.get('stocks') or 0) > (stocks or 0): return False   # Mai's flame stocks / Kimberly's spray cans (T-136) / Ryu's charge (T-242): the route needs that many
    if not DC.route_fits(r['route'], stocks): return False   # T-242: the plain version of a move Ryu's charge would change
    need = r.get('drive') or 0
    if drive + 1e-6 >= need: return True
    return 'DRC' in r['route'] and drive > 0 and drive + 1e-6 >= need - 3 + 0.01   # last DRC on what's left (burns out)


def best_lethal(char, starter, kind, pos, drive, sup, hp, dist, stocks=None, att_hp=None, cond='natural', patch=None, meaty=False):
    """The cheapest library route that kills from this start (see the module notes), on the game's patch (T-105: patch None =
    the pooled library). cond, meaty: combo_efficiency.start_cond; what a meaty gives depends on the route (Links.works, T-239).
    -> (route view, damage, uses, key) or None."""
    ca_ok = att_hp is not None and 0 < att_hp <= CA_HP
    best = None
    for r in library(char, patch):
        if r.get('starter') != starter or r.get('position') != pos or not r['route'].startswith(starter): continue
        if dist is None or r.get('max_dist') is None or dist > r['max_dist'] + 0.1: continue
        if (CA_RE.search(r['route']) and not ca_ok) or not affordable(r, drive, sup, stocks): continue
        if not links(char).works(r['route'], cond, meaty): continue   # a link this start can't make
        d, n = route_damage(r, kind)
        if d is None or d < hp: continue
        key = (r.get('super') or 0, r.get('drive') or 0, -(r.get('seen') or 0), -d)   # cheapest route that kills, then the most proven
        if best is None or key < best[3]: best = (r, d, n, key)
    return best


def check(con, set_keys, commit=True):
    """Lethal chances for these sets. commit=False (the ingest pipeline, T-85): the caller owns the transaction and its
    connection is already ensured, so no store.ensure() (its executescript commits) and no commit here."""
    if commit:
        STORE.ensure(con)
    out = C.Counter()
    for sk in set_keys:
        con.execute('DELETE FROM lethal_chances WHERE set_key=?', (sk,))
        rush = {(r_, n_, p_, t_) for r_, n_, p_, t_ in con.execute("SELECT replay_id, round, player_id, round_timer FROM events WHERE set_key=? AND type IN ('raw drive rush', 'perfect parry')", (sk,))}
        sit_of = dict(con.execute('SELECT hit_id, situation FROM hits WHERE set_key=?', (sk,)))
        # games whose capture has the counter flags (T-53 lone-light exception); by replay ID, game_stats' key: by set it scans the table
        fl = CF.flagged(con, replay_ids=[r for r, in con.execute('SELECT replay_id FROM games WHERE set_key=?', (sk,))])
        rows = con.execute('''SELECT h.hit_id, h.replay_id, h.attacker_id, h.victim_id, h.round, h.round_timer, h.starter, h.hit_kind, h.damage,
                                     h.attacker_char, r.route, r.drive_before, r.super_before, r.victim_hp_before, r.killed, r.corner_dist_start, r.dist_start, r.stocks_before, r.attacker_hp_before,
                                     g.patch
                              FROM hits h JOIN combo_routes r USING (hit_id) LEFT JOIN games g ON g.replay_id = h.replay_id
                              WHERE h.set_key=? AND h.hit_kind NOT IN ('throw', 'reversal', 'armor')''', (sk,)).fetchall()
        per = C.Counter()
        for (hid, rid, a, v, rnd, timer, starter, kind, dmg, char, route, drive, sup, hp, killed, cd, dist, stocks, att_hp, gpatch) in rows:
            gpatch = gpatch if gpatch and gpatch != 'mixed' else None   # T-105: the game's patch picks the library's view
            if not hp or hp <= 0 or drive is None or sup is None: continue
            pos = 'corner' if cd is not None and cd <= CORNER else 'midscreen'
            cond, meaty = E.start_cond(starter, kind, sit_of.get(hid), any((rid, rnd, a, timer + i) in rush for i in range(3)))
            one = CR.folded(route)   # T-267: the same light twice still reads as the lone light it was before repeats were steps
            b = None if (lone_ok(one, char, kind, rid in fl) and not killed) else best_lethal(char, starter, kind, pos, drive, sup, hp, dist, stocks, att_hp, cond, gpatch, meaty)
            if not killed and not b: continue
            conf = None
            if b: conf = 'seen killing' if (b[0].get('killed') and b[2] > 1) else 'likely'
            miss = b and not killed
            mk = ('wrong route' if ' > ' in one else 'missed confirm') if miss else None
            su = int(super_unspent(route, b[0]['route'], b[0].get('super'))) if miss else None
            # T-105: the patch the suggested route's numbers come from, and whether it was last seen before the game's patch
            rp = b[0].get('basis') if miss else None
            rs = (int(bool(b[0].get('stale'))) if 'stale' in b[0] else None) if miss else None
            con.execute(f'INSERT INTO lethal_chances ({LC_COLS}) VALUES ({",".join("?" * len(LC_COLS.split(",")))})',
                        (hid, sk, rid, a, v, rnd, timer, starter, kind, hp, drive, sup, pos, int(bool(killed)), dmg, route,
                         b[0]['route'] if miss else None, b[1] if miss else None, None if killed else conf,
                         (b[0].get('oki') or {}).get('adv') if miss else None, mk, su, rp, rs))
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
        store_light_confirms(con, sk)   # T-66 (2026-12-16): light confirms per player, the same chance rule as counter_hit_light_confirms
    if commit:
        con.commit()
    return out


def _combo_route_exists(char, starter, pos, drive, sup, dist, stocks, att_hp, cond, patch=None):
    """(any, ch_link): a library combo from this light (a step past lights) fits the start, the position, the distance and the
    resources; and one whose links need a counter hit exactly (the bigger route a counter hit opens)."""
    ca_ok = att_hp is not None and 0 < att_hp <= CA_HP
    anyr = chr_ = False
    for r in library(char, patch):   # the game's patch (T-105)
        if r.get('starter') != starter or r.get('position') != pos or not r['route'].startswith(starter): continue
        steps = r['route'].split(' > ')
        if not any(not LIGHT.match(x) for x in steps[1:]): continue
        if dist is None or r.get('max_dist') is None or dist > r['max_dist'] + 0.1: continue
        if (CA_RE.search(r['route']) and not ca_ok) or not affordable(r, drive, sup, stocks): continue
        need = route_need(char, r['route'])
        if not links(char).works(r['route'], cond): continue
        anyr = True; chr_ = chr_ or need == 'CH'
        if chr_: break
    return anyr, chr_


GROUND_LIGHTS = ('5LP', '2LP', '5LK', '2LK', '5LP (1+ drink)')   # the last: Jamie's 5LP with drinks (T-219)
# Light confirms per player (T-66, 2026-12-16): set_stats / game_stats counters written with the lethal check, read by the
# registry's ch_light_confirm_pct, pc_light_confirm_pct, clean_light_confirm_pct and ch_route_pct
LIGHT_TAG = {'counter hit': 'ch', 'punish counter': 'pc', 'clean hit': 'clean'}
LIGHT_KEYS = ('lcf_ch_n', 'lcf_ch_combo', 'lcf_pc_n', 'lcf_pc_combo', 'lcf_clean_n', 'lcf_clean_combo', 'lcf_ch_route_n', 'lcf_ch_route_took')


def _light_rows(con, where='', params=()):
    """Ground lights (GROUND_LIGHTS) that landed as a clean hit, counter hit or punish counter, with their combo_routes row, in games
    whose capture has the counter flags. `where` adds a condition on hits h / sets s."""
    q = f"""SELECT h.set_key, h.replay_id, h.attacker_id, h.round, h.round_timer, h.starter, h.hit_kind, h.situation, h.attacker_char, r.route,
                   r.drive_before, r.super_before, r.corner_dist_start, r.dist_start, r.stocks_before, r.attacker_hp_before, g.patch
            FROM hits h JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key LEFT JOIN games g ON g.replay_id = h.replay_id
            WHERE h.hit_kind IN ('clean hit', 'counter hit', 'punish counter') AND h.starter IN ({','.join('?' * len(GROUND_LIGHTS))})
              AND {CF.flagged_sql('h.replay_id')}{' AND ' + where if where else ''}"""
    return con.execute(q, (*GROUND_LIGHTS, *params))


def _rush(con, set_key=None):
    """{(replay_id, round, player_id, round_timer)} of raw Drive Rushes and perfect parries (a Drive Rush / meaty start)."""
    q = "SELECT replay_id, round, player_id, round_timer FROM events WHERE type IN ('raw drive rush', 'perfect parry')"
    return set(con.execute(q + ' AND set_key = ?', (set_key,)) if set_key else con.execute(q))


def light_confirm(row, rush):
    """One ground light from _light_rows: None when it isn't a confirm chance, else (kind, combo, ch_route, ch_took).
    A chance: the attacker's resources are known, the start isn't oki or a Drive Rush / perfect parry within 2 timer ticks
    before, and the library has a combo from that light (a step past lights) that fits the start (clean < counter hit <
    punish counter), the position, the distance and the resources (_combo_route_exists). combo: the route taken has a step past
    lights. ch_route: a counter hit where a route whose links need exactly a counter hit existed; ch_took: the player took a
    route needing a counter hit (or more)."""
    _sk, rid, a, rnd, timer, starter, kind, sit, char, route, drive, sup, cd, dist, stocks, att_hp = row[:16]
    gpatch = row[16] if len(row) > 16 and row[16] != 'mixed' else None   # the game's patch (T-105; _light_rows' last column)
    cond, meaty = E.start_cond(starter, kind, sit, any((rid, rnd, a, (timer or 0) + i) in rush for i in range(3)))
    if drive is None or sup is None or meaty or cond == 'DR/meaty': return None
    pos = 'corner' if cd is not None and cd <= CORNER else 'midscreen'
    anyr, chr_ = _combo_route_exists(char, starter, pos, drive, sup, dist, stocks, att_hp, cond, gpatch)
    if not anyr: return None
    combo = any(not LIGHT.match(x) for x in (route or '').split(' > ')[1:])
    ch_route = kind == 'counter hit' and chr_
    ch_took = bool(ch_route and combo and E.COND_ORDER.index(route_need(char, route)) >= E.COND_ORDER.index('CH'))
    return kind, combo, ch_route, ch_took


def light_confirms(con, set_key):
    """{(replay_id or None, player_id): {LIGHT_KEYS}} for one set (None = the whole set); both players get every game, zeros included."""
    out = C.defaultdict(lambda: dict.fromkeys(LIGHT_KEYS, 0))
    games = con.execute('SELECT replay_id, p1_player_id, p2_player_id FROM games WHERE set_key = ?', (set_key,)).fetchall()
    for rid, p1, p2 in games:
        for p in (p1, p2):
            if p is not None: out[(None, p)]; out[(rid, p)]
    rush = _rush(con, set_key)
    for row in _light_rows(con, 'h.set_key = ?', (set_key,)).fetchall():
        c = light_confirm(row, rush)
        if not c: continue
        kind, combo, ch_route, ch_took = c
        t = LIGHT_TAG[kind]; rid, a = row[1], row[2]
        for key in ((None, a), (rid, a)):
            d = out[key]; d[f'lcf_{t}_n'] += 1; d[f'lcf_{t}_combo'] += int(combo)
            d['lcf_ch_route_n'] += int(ch_route); d['lcf_ch_route_took'] += int(ch_took)
    return out


def store_light_confirms(con, set_key):
    """Writes the light-confirm counters (LIGHT_KEYS) of one set into set_stats and game_stats; returns {player_id: counters}."""
    m = light_confirms(con, set_key)
    q = ','.join('?' * len(LIGHT_KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND metric IN ({q})', (set_key, *LIGHT_KEYS))
    rids = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key = ?', (set_key,))]
    con.executemany(f'DELETE FROM game_stats WHERE replay_id = ? AND metric IN ({q})', [(r, *LIGHT_KEYS) for r in rids])   # by game: the key's first column
    chars = {}
    for rid, p1, p2, c1, c2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ?', (set_key,)):
        chars[(rid, p1)] = c1; chars[(rid, p2)] = c2
    con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for (g, p), d in m.items() if g is None for k, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, g, p, chars.get((g, p)), k, v) for (g, p), d in m.items()
                                                                              if g is not None and (g, p) in chars for k, v in d.items()])
    return {p: d for (g, p), d in m.items() if g is None}


def backfill_light_confirms(db, only=None, quiet=False):
    """The light-confirm counters for every stored set (or the sets whose key starts with `only`), from the database (hits,
    combo_routes, events, the counter-flags fact). The CLI backs up first; STORE.ensure takes the writer lock."""
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    tot = C.Counter(sets=len(keys))
    for n, k in enumerate(keys, 1):
        for d in store_light_confirms(con, k).values(): tot.update(d)
        if n % 500 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(tot)


def counter_hit_light_confirms(con):
    """T-53 measurement (2026-12-16): how often a ground light (5LP, 2LP, 5LK, 2LK) that landed as a clean hit, counter hit or
    punish counter was turned into a combo (a step past lights) when the library had a combo from it that the start allows,
    by group: notables (player_flags), non-notables at 1800+ MR, 1601-1799 and <=1600 (the attacker's MR in that game).
    Only games whose capture has the counter flags; jump-ins, Drive Rush / perfect parry / oki starts and excluded sets left out.
    Also, for counter hits: of those where a route needing a counter hit exactly existed, how often the route taken needed one.
    The same chance rule (light_confirm) as the per-player counters (T-66). Returns {(group, kind): Counter(n, combo, ch_n, ch_took)}."""
    notable = {p for p, in con.execute("SELECT player_id FROM player_flags WHERE flag='notable'")}
    mr = {}
    for rid, p1, p2, m1, m2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_mr, p2_mr FROM games'):
        mr[(rid, p1)] = m1; mr[(rid, p2)] = m2
    rush = _rush(con)
    out = C.defaultdict(C.Counter)
    for row in _light_rows(con, "COALESCE(s.excluded, '') = ''").fetchall():
        rid, a = row[1], row[2]
        m = mr.get((rid, a))
        grp = 'notable' if a in notable else (None if not m else '1800+' if m >= 1800 else '1601-1799' if m > 1600 else '<=1600')
        if not grp: continue
        c = light_confirm(row, rush)
        if not c: continue
        kind, combo, ch_route, ch_took = c
        o = out[(grp, kind)]; o['n'] += 1; o['combo'] += combo
        if ch_route: o['ch_n'] += 1; o['ch_took'] += ch_took
    return out


def counter_hit_light_table(con):
    t = counter_hit_light_confirms(con)
    L = ['Ground lights (5LP, 2LP, 5LK, 2LK) turned into a combo when the library had one from that start (captures with counter flags;',
         'Drive Rush, perfect parry and oki starts left out)', '',
         '| Group | Clean hit | Counter hit | Punish counter | Counter hit: took a counter-hit-only route |', '|---|---|---|---|---|']
    pct = lambda a, b: f'{100 * a / b:.0f}% of {b:,}' if b else '-'
    for g in ('notable', '1800+', '1601-1799', '<=1600'):
        ch = t[(g, 'counter hit')]
        L.append(f"| {g} | {pct(t[(g, 'clean hit')]['combo'], t[(g, 'clean hit')]['n'])} | {pct(ch['combo'], ch['n'])} | "
                 f"{pct(t[(g, 'punish counter')]['combo'], t[(g, 'punish counter')]['n'])} | {pct(ch['ch_took'], ch['ch_n'])} |")
    nb = t[('notable', 'counter hit')]
    r = nb['combo'] / nb['n'] if nb['n'] else 0
    L += ['', f"Notables confirm {100 * r:.0f}% of counter-hit lights with a combo available (threshold CH_CONFIRM_MIN {100 * CH_CONFIRM_MIN:.0f}%): "
          f"lone counter-hit lights {'count' if r >= CH_CONFIRM_MIN else 'stay out'} as lethal chances; LONE_LIGHT_CH is {LONE_LIGHT_CH}."]
    return '\n'.join(L)


def main():
    db = sys.argv[1]
    con = STORE.connect(db)   # T-97: writer lock + ensure (check() commits)
    if '--all' in sys.argv: keys = [r[0] for r in con.execute('SELECT set_key FROM sets')]
    else: keys = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--set']
    n = check(con, keys)
    print(f"{len(keys)} sets: {n['chances']} lethal chances, {n['converted']} converted, {n['chances'] - n['converted']} missed "
          f"({n['missed confirm']} missed confirms, {n['wrong route']} wrong routes; super unspent {n['super unspent']})")


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'lethal_check')   # Rule 8: back up before writing (2026-12-13)
    main()
