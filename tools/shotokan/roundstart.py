"""Round starts (2026-12-15): who lands the first hit of a round, what the opening exchange is worth, whether it left the
victim cornered, and whether the player stops an opponent's opener from landing again later in the same set. Reads hits,
combo_routes, press_outcomes, games, sets and set_stats rounds; writes per-player set_stats counters rs_* (KEYS) in the
ingest step 'roundstart' (after 'extras', which writes press_outcomes). The rates are registry metrics (metrics.py, group
Neutral: round_start_first_pct, round_start_opp_first_pct, round_start_net, opener_repeat_pct, round_start_carry_pct,
round_start_cornered_pct); the focus items R1st / OppR1st / RSnet / RSrep / RSCarry / RSCorn mirror them. Set-level only
(the repeats need the whole set).

  per_set(con, pid, keys)  -> {set_key: counts + round-by-round detail} (the player's side)
  compute / store(con, set_key), backfill(db, only=None), show(con, set_key, player=None)
  py tools\\cli.py roundstart backfill [--set KEY] | show SET_KEY [--player NAME|CFN]

Definitions (justified from sf6.db on 2026-12-15, 15,008 rounds with a hit):
  opening window  round timer >= WINDOW (95), the first 5 timer seconds (99..95; the timer counts down from 99). The
                  round-start burst of presses is over by then: decision presses per timer second 17.3k at 99, 12.7k at
                  98, 10.6k at 97, 9.6k at 96, 9.1k at 95, then flat at about 8.9k; the median distance between the players
                  settles the same way. 84% of rounds' first hits land in the window. The site's round_openers (first
                  decision press, publish/derive/extras.py) uses the same cut.
  first hit       the round's first hits row (one row per combo) when it starts in the window; hits are in frame order
                  (hit_id), so a same-second exchange is ordered. A trade (both players' first hits in the same second,
                  each one hitting the other's move) counts as no first hit (its exchange still counts).
  opener          the first hit's starter (hits.starter: '2MP', 'Throw', 'Vertical Rolling (L)'; after a Drive Rush the
                  normal, not 'Drive Rush').
  opening exchange every hit, by either player, that starts within EXCHANGE (6) timer seconds of the first hit. Covers the
                  combo and the oki after its knockdown: 99% of the opening hitter's next oki hits start within 6 s; a
                  combo's damage counts whole even when it runs past the window. Net damage = the player's minus the
                  opponent's; a round with no hit in the window counts 0, so the average is per round start.
  repeat          (adjustment) once an opener of the opponent has landed first on the player in a set, every later round
                  of that set (any game) in which the opponent tried that move again in the window (a decision press of
                  it in press_outcomes, 'Throw attempt' = 'Throw', or a hit with it) is one opportunity; a repeat = it
                  landed on the player in the window again (first or not). Rounds where the opponent didn't try it say
                  nothing about the player's adjustment, so they are left out. Each opener is counted on its own. Sets
                  with no press_outcomes rows are skipped (no attempts to count).
  carry           (2026-12-15, work\\proposals\\concept-ideas.md "Round-start carry") where the opening exchange leaves the
                  player who got hit: cornered = the opening hitter's last hit in the exchange left the victim within
                  CORNERED (1.5 raw units = 0.75 squares, the same zone as corner_time.CORNER_ZONE and
                  combo_efficiency.CORNERED) of the wall behind them (combo_routes.back_dist_end, which follows the side
                  and so reads a side switch right), and the victim landed nothing after that hit in the exchange.
                  Evidence (11,642 decided rounds with an opening hit, 2026-12-15): the opening hitter won 73.5% of rounds
                  when the victim ended cornered (4,208), 51.3% when not (7,434), 55.7% when cornered but the victim hit
                  back inside the exchange (961). Win rate is flat across thresholds 0.5-1.5 units. Corner time in the next
                  15 s isn't measurable: corner_time is stored per round only. A first hit with no combo_routes row (no
                  position) is left out of the denominator.
"""
import collections as C

WINDOW = 95
EXCHANGE = 6
CORNERED = 1.5   # raw units from the wall behind the victim (0.75 squares)
CHUNK = 400


def _in(keys):
    keys = list(keys)
    for i in range(0, len(keys), CHUNK):
        part = keys[i:i + CHUNK]
        yield part, ','.join('?' * len(part))


def _press_move(m):
    return 'Throw' if m == 'Throw attempt' else (m or '')


def load(con, keys):
    """{set_key: dict(players=(a, b), n_rounds (set_stats rounds), rounds=[round dicts in played order])}; a round: replay_id, game_no, round,
    hits=[dict(t, attacker, starter, damage, victim_move)], presses={player_id: set of moves pressed in the window},
    has_presses (the set has press_outcomes rows)."""
    out = {}
    for part, q in _in(keys):
        for sk, a, b in con.execute(f'SELECT set_key, focus_player_id, opp_player_id FROM sets WHERE set_key IN ({q})', part):
            out[sk] = dict(players=(a, b), rounds={}, has_presses=False)
        gno = {}
        for rid, sk, no in con.execute(f'SELECT replay_id, set_key, game_no FROM games WHERE set_key IN ({q})', part):
            gno[rid] = no or 0
        for sk, rid, rd, t, att, st, dmg, vm, bde in con.execute(
                f"""SELECT h.set_key, h.replay_id, h.round, h.round_timer, h.attacker_id, h.starter, h.damage, h.victim_move, r.back_dist_end
                    FROM hits h LEFT JOIN combo_routes r USING (hit_id)
                    WHERE h.set_key IN ({q}) AND h.round_timer IS NOT NULL AND COALESCE(h.hit_kind, '') != 'armor' ORDER BY h.replay_id, h.round, h.hit_id""", part):
            r = out[sk]['rounds'].setdefault((gno.get(rid, 0), rid, rd), dict(replay_id=rid, game_no=gno.get(rid, 0), round=rd, hits=[], presses=C.defaultdict(set)))
            r['hits'].append(dict(t=t, attacker=att, starter=st or '', damage=dmg or 0, victim_move=vm or '', back_end=bde))
        for sk, rid, rd, pid, mv in con.execute(
                f'SELECT set_key, replay_id, round, player_id, move FROM press_outcomes WHERE set_key IN ({q}) AND round_timer >= ?', part + [WINDOW]):
            if sk not in out: continue
            out[sk]['has_presses'] = True
            r = out[sk]['rounds'].setdefault((gno.get(rid, 0), rid, rd), dict(replay_id=rid, game_no=gno.get(rid, 0), round=rd, hits=[], presses=C.defaultdict(set)))
            r['presses'][pid].add(_press_move(mv))
        for sk, v in con.execute(f"SELECT set_key, MAX(value) FROM set_stats WHERE set_key IN ({q}) AND metric = 'rounds' GROUP BY set_key", part):
            if sk in out: out[sk]['n_rounds'] = int(v or 0)
    for sk, s in out.items():
        s['rounds'] = [s['rounds'][k] for k in sorted(s['rounds'])]
        for r in s['rounds']:
            r.update(opening(r['hits']))
    return out


def opening(hits):
    """dict(first=attacker id or None, opener=starter or None, first_t, trade, window_hits={attacker: set of starters},
    exchange={attacker: damage}, cornered=True / False / None (victim ended cornered; None = no first hit or no position))
    for one round's hits (frame order)."""
    win = [h for h in hits if h['t'] >= WINDOW]
    landed = C.defaultdict(set)
    for h in win: landed[h['attacker']].add(h['starter'])
    res = dict(first=None, opener=None, first_t=None, trade=False, window_hits=dict(landed), exchange={}, cornered=None, back_end=None)
    if not win:
        return res
    f = win[0]
    ex = C.Counter(); xs = []
    for h in hits:
        if f['t'] - EXCHANGE <= h['t'] <= f['t']: ex[h['attacker']] += h['damage']; xs.append(h)
    res.update(first_t=f['t'], exchange=dict(ex))
    other = next((h for h in win if h['attacker'] != f['attacker'] and h['t'] == f['t']), None)
    if other and other['victim_move'] == f['starter'] and f['victim_move'] == other['starter']:
        res['trade'] = True   # no first hit; the exchange still counts
    else:
        res.update(first=f['attacker'], opener=f['starter'])
        last = [h for h in xs if h['attacker'] == f['attacker']][-1]
        if last['back_end'] is not None:   # carry: the hitter's last hit in the exchange, and the victim didn't hit back after it
            res['back_end'] = last['back_end']
            res['cornered'] = last['back_end'] <= CORNERED and xs[-1]['attacker'] == f['attacker']
    return res


def per_set(con, pid, keys, data=None):
    """{set_key: dict(rounds, first, opp_first, none, trades, net, repeats, chances, carry, carry_n, opp_carry, opp_carry_n,
    detail)} from the player's side. carry / carry_n: rounds the player landed first that left the opponent cornered / such
    rounds with a known position; opp_carry / opp_carry_n: the same when the opponent landed first (the player cornered)."""
    data = data if data is not None else load(con, keys)
    out = {}
    for sk in keys:
        s = data.get(sk)
        if not s or pid not in s['players']: continue
        opp = s['players'][1] if s['players'][0] == pid else s['players'][0]
        v = dict(first=0, opp_first=0, none=0, trades=0, net=0, repeats=0, chances=0, carry=0, carry_n=0, opp_carry=0, opp_carry_n=0, detail=[])
        lessons = {}   # opener -> index of the round where it first landed first on the player
        for i, r in enumerate(s['rounds']):
            if r['trade']: v['trades'] += 1; v['none'] += 1
            elif r['first'] == pid: v['first'] += 1
            elif r['first'] == opp: v['opp_first'] += 1
            else: v['none'] += 1
            v['net'] += r['exchange'].get(pid, 0) - r['exchange'].get(opp, 0)
            if r['cornered'] is not None:
                side = 'carry' if r['first'] == pid else 'opp_carry'
                v[side + '_n'] += 1; v[side] += int(r['cornered'])
            rep = []
            if s['has_presses']:
                landed = r['window_hits'].get(opp, set())
                tried = r['presses'].get(opp, set()) | landed
                for mv, i0 in lessons.items():
                    if i > i0 and mv in tried:
                        v['chances'] += 1
                        if mv in landed: v['repeats'] += 1; rep.append(mv)
            if r['first'] == opp and not r['trade']:
                lessons.setdefault(r['opener'], i)
            v['detail'].append(dict(game=r['game_no'], round=r['round'], first=('player' if r['first'] == pid else 'opponent' if r['first'] == opp else 'trade' if r['trade'] else None),
                                    opener=r['opener'], t=r['first_t'], net=r['exchange'].get(pid, 0) - r['exchange'].get(opp, 0), repeat=rep,
                                    cornered=r['cornered'], back_end=r['back_end']))
        v['rounds'] = max(s.get('n_rounds') or 0, len(s['rounds']))   # set_stats rounds; a round with no hit or press has no row here
        v['none'] += v['rounds'] - len(s['rounds'])
        out[sk] = v
    return out


# ---------------------------------------------------------------- stored counters (ingest step 'roundstart', 2026-12-15)

KEYS = ('rs_first', 'rs_opp_first', 'rs_trades', 'rs_net', 'rs_repeat', 'rs_repeat_opps', 'rs_carry', 'rs_carry_n', 'rs_opp_carry', 'rs_opp_carry_n')
_FIELDS = dict(rs_first='first', rs_opp_first='opp_first', rs_trades='trades', rs_net='net', rs_repeat='repeats', rs_repeat_opps='chances',
               rs_carry='carry', rs_carry_n='carry_n', rs_opp_carry='opp_carry', rs_opp_carry_n='opp_carry_n')


def compute(con, set_key, data=None):
    """{player_id: {counter: value}} for both players of the set (the counters in KEYS; rounds come from set_stats rounds)."""
    data = data if data is not None else load(con, [set_key])
    s = data.get(set_key)
    if not s:
        return {}
    out = {}
    for pid in s['players']:
        if pid is None: continue
        v = per_set(con, pid, [set_key], data).get(set_key)
        if v: out[pid] = {k: v[f] for k, f in _FIELDS.items()}
    return out


def store(con, set_key):
    """Replace this module's set_stats counters for the set. Needs press_outcomes (ingest step extras) for the repeats."""
    m = compute(con, set_key)
    con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (set_key, *KEYS))
    con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, pid, k, v) for pid, d in m.items() for k, v in d.items()])
    return m


def backfill(db, only=None, quiet=False):
    """Every set (or the sets whose key starts with `only`): rs_* counters. Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    n = 0
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for i in range(0, len(keys), 200):
        part = keys[i:i + 200]
        data = load(con, part)
        for k in part:
            m = compute(con, k, data)
            con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (k, *KEYS))
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, pid, kk, v) for pid, d in m.items() for kk, v in d.items()])
            n += 1
        con.commit()
        _chunk(con, sets=len(part))
        if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.close()
    return dict(sets=n)


def show(con, set_key, player=None):
    """Text: one set's round starts, round by round, from the player's side (default: the set's focus player)."""
    r = con.execute('SELECT set_key, focus_player_id FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not r: return f'no set {set_key}'
    sk, pid = r
    names = dict(con.execute('SELECT player_id, name FROM players'))
    if player:
        q = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, str(player))).fetchone()
        pid = q[0] if q else pid
    v = per_set(con, pid, [sk]).get(sk)
    if not v: return f'{names.get(pid)} is not in {sk}'
    L = [f"Round starts, {sk[:9]}..., {names.get(pid)}'s side: first hit {v['first']}, opponent first {v['opp_first']}, none {v['none']} "
         f"(trades {v['trades']}) of {v['rounds']} rounds; opening-exchange net {v['net']:+,} ({v['net'] / max(1, v['rounds']):+.0f} per round); "
         f"opponent openers repeated {v['repeats']} of {v['chances']}; own opening hit cornered the opponent {v['carry']} of {v['carry_n']}, "
         f"opponent's cornered {names.get(pid)} {v['opp_carry']} of {v['opp_carry_n']}"]
    for d in v['detail']:
        if d['t'] is None:
            L.append(f"  G{d['game']} R{d['round']}  no hit in the first 5 s"); continue
        who = {'player': names.get(pid), 'opponent': 'opponent', 'trade': 'trade'}.get(d['first'], '?')
        pos = '' if d['back_end'] is None else f", victim {d['back_end'] / 2:.2f} squares from the wall behind" + (' (cornered)' if d['cornered'] else ' (hit back inside the exchange)' if d['back_end'] <= CORNERED else '')
        L.append(f"  G{d['game']} R{d['round']} @{d['t']}  first: {who}" + (f" {d['opener']}" if d['opener'] else '') + f", exchange {d['net']:+,}{pos}"
                 + (f"; repeat of {', '.join(d['repeat'])}" if d['repeat'] else ''))
    return '\n'.join(L)
