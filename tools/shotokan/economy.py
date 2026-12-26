r"""The economy counters (T-181, shog 2026-12-22, grill Q5): numbers the MR bands page used to compute from other tables by
itself, stored per set and game like every other counter so the registry pools them (Rule 3).

From tables the `set` step already wrote (sf6.db only, no captures):
  resources (per round and player)  econ_drive_spent (drive_total), econ_od_bars (od_specials), econ_super_spent (super_bars),
                                    econ_drive_lost_block (loss_block), econ_drive_gain_block (gain_block); written only for a
                                    player with resources rows in that game, so a set without them stays out of the pooled rate
                                    instead of reading 0
  resources + games.round_winners   econ_rounds_lost (rounds the player lost, with a resources row for that round) and
                                    econ_lost_full_super (of those, the rounds they ended holding 3 super bars, super_end >= 2.95).
                                    The loser comes from the game's round results, matched to the game's two players by current
                                    or past name (reversal.round_losers, Rule 7), not from who took the last hit (the old page's
                                    rule, which a time-out or chip finish got wrong)
  set_stats / game_stats            set_decision_presses: both players' decision presses in the set (game), the base of press share
  hits (by attacker)                econ_dealt_all (every hit's damage) and 'econ_dealt: <situation>' for neutral, pressure, oki,
                                    punish (hits.situation), the bases of the Damage dealt in <situation> shares

  counters(con, set_key=None) -> {(set_key, replay_id, player_id, character): {counter: value}}; every set when set_key is None
  store(con, set_key)         -> the ingest step `economy`: set_stats / game_stats for the set; {player_id: drive bars spent}
  fill_all(con)               -> every set in one pass (migration 0035's backfill); (sets, game-player rows)
Registry: press_share, drive_spent_pr, od_pr, drive_lost_block_pr, drive_gain_block_pr, super_pr, lost_round_full_super,
dealt_<situation>, and the bases set_decision_presses, econ_rounds_lost, econ_dealt_all.
"""
import collections as C

SITUATIONS = ('neutral', 'pressure', 'oki', 'punish')
FULL_SUPER = 2.95          # super_end at or above this: 3 bars held (the old MR bands page's rule)
RES = (('econ_drive_spent', 'drive_total'), ('econ_od_bars', 'od_specials'), ('econ_super_spent', 'super_bars'),
       ('econ_drive_lost_block', 'loss_block'), ('econ_drive_gain_block', 'gain_block'))
KEYS = tuple(k for k, _ in RES) + ('econ_rounds_lost', 'econ_lost_full_super', 'set_decision_presses', 'econ_dealt_all') + \
    tuple(f'econ_dealt: {s}' for s in SITUATIONS)


def _num(v):
    return v if isinstance(v, (int, float)) else 0   # some older resources rows hold text


def counters(con, set_key=None):
    from . import reversal
    w, a = ('WHERE set_key = ?', (set_key,)) if set_key else ('WHERE set_key IS NOT NULL', ())
    games = con.execute(f'SELECT set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games {w}', a).fetchall()
    out, char, opp = {}, {}, {}
    for sk, rid, p1, p2, c1, c2 in games:
        for p, ch, o in ((p1, c1, p2), (p2, c2, p1)):
            if p is None: continue
            out[(sk, rid, p, ch)] = d = {'econ_dealt_all': 0, 'econ_rounds_lost': 0, 'econ_lost_full_super': 0}
            for s in SITUATIONS: d[f'econ_dealt: {s}'] = 0
            char[(rid, p)] = (sk, ch); opp[(rid, p)] = o
    key = lambda rid, p: (char[(rid, p)][0], rid, p, char[(rid, p)][1]) if (rid, p) in char else None
    # resources: per round and player
    super_end = {}
    cols = ', '.join(c for _, c in RES)
    for r in con.execute(f'SELECT replay_id, round, player_id, super_end, {cols} FROM resources {w}', a):
        k = key(r[0], r[2])
        if k is None: continue
        d = out[k]
        for (name, _c), v in zip(RES, r[4:]):
            d[name] = d.get(name, 0) + _num(v)
        super_end[(r[0], r[1], r[2])] = _num(r[3])
    # rounds lost, from the game's round results (Rule 7: names as captured, matched to the game's two players)
    sets = {k[0] for k in out}
    for sk in sorted(sets):
        for (rid, rnd), loser in reversal.round_losers(con, sk).items():
            k = key(rid, loser)
            if k is None or (rid, rnd, loser) not in super_end: continue   # no resources row: what they held is unknown
            out[k]['econ_rounds_lost'] += 1
            out[k]['econ_lost_full_super'] += int(super_end[(rid, rnd, loser)] >= FULL_SUPER)
    # damage dealt by situation (hits by attacker)
    for rid, att, sit, dmg in con.execute(f'SELECT replay_id, attacker_id, situation, sum(damage) FROM hits {w} GROUP BY 1, 2, 3', a):
        k = key(rid, att)
        if k is None: continue
        out[k]['econ_dealt_all'] += dmg or 0
        if sit in SITUATIONS: out[k][f'econ_dealt: {sit}'] += dmg or 0
    # both players' decision presses in the game (game_stats), else the set's (set_stats) for a set without game rows
    dp = {(r[0], r[1]): r[2] or 0 for r in con.execute(
        f"SELECT replay_id, player_id, value FROM game_stats {w} AND metric = 'decision_presses'"
        + (' AND replay_id IN (SELECT replay_id FROM games WHERE set_key = ?)' if set_key else ''), (*a, set_key) if set_key else a)}   # T-245: by the key's first column
    for (sk, rid, p, ch), d in out.items():
        o = opp.get((rid, p))
        if (rid, p) in dp:
            d['set_decision_presses'] = dp[(rid, p)] + dp.get((rid, o), 0)
    return out


def _write(con, rows, set_key=None):
    """rows: counters(). Replaces every economy counter of the set (every set when set_key is None)."""
    ph = ','.join('?' * len(KEYS))
    for t in ('set_stats', 'game_stats'):
        if set_key:   # T-245: game_stats by replay ID (its key's first column), not a scan of the whole table
            con.execute(f'DELETE FROM {t} WHERE set_key = ? AND metric IN ({ph})' + (' AND replay_id IN (SELECT replay_id FROM games WHERE set_key = ?)' if t == 'game_stats' else ''),
                        (set_key, *KEYS) + ((set_key,) if t == 'game_stats' else ()))
        else: con.execute(f'DELETE FROM {t} WHERE metric IN ({ph})', KEYS)
    srow, grow = C.defaultdict(lambda: C.defaultdict(float)), []
    for (sk, rid, p, ch), d in rows.items():
        for m, v in d.items():
            srow[(sk, p)][m] += v; grow.append((sk, rid, p, ch, m, v))
    # a set without game_stats rows: press share from the set's own decision presses
    missing = C.defaultdict(list)
    for (sk, p), d in srow.items():
        if 'set_decision_presses' not in d: missing[sk].append(p)
    for sk, ps in missing.items():
        dp = dict(con.execute("SELECT player_id, value FROM set_stats WHERE set_key = ? AND metric = 'decision_presses'", (sk,)).fetchall())
        tot = sum(v or 0 for v in dp.values())
        for p in ps:
            if p in dp: srow[(sk, p)]['set_decision_presses'] = tot
    con.executemany('INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)',
                    [(sk, p, m, v) for (sk, p), d in srow.items() for m, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)', grow)
    return srow


def store(con, set_key):
    """The ingest step `economy`: {player_id: Drive bars spent} for the set, written to set_stats / game_stats."""
    s = _write(con, counters(con, set_key), set_key)
    return {p: d.get('econ_drive_spent') for (sk, p), d in s.items()}


def fill_all(con):
    """Every set in one pass. Returns (sets, game-player rows)."""
    rows = counters(con)
    _write(con, rows)
    return len({k[0] for k in rows}), len(rows)
