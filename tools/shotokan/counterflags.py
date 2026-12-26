"""Counter flags per game (T-61, shog approved option A, 2026-12-16).

Captures from capture_replay v3.6 on (2026-12-04) carry the victim's counter flags on every hit record (`victim_counter`:
counter_dm_flag = counter hit, counter_fw_flag = punish counter). The analyzer reads them; older captures fall back to an
estimate (first hit x1.15+ base damage = counter hit, +2 hitstun over that move's other counter hits = punish counter) that
finds about a fifth of the punish counters and mislabels counter hits (measured 2026-12-16 over 6,447 games: punish counters
25.6% of hits with flags against 5.6% without; counter hits + punish counters 67.1% against 48.3%). So counter-hit and
punish-counter numbers are computed only over games whose capture has the flags.

The per-game fact, written by the ingest `set` step (shared_core_db.set_stats, from the analyzer's games.json `counter_flags`,
else from hits.json: any hit read from the capture, `first_hit_type` 'capture'):
  game_stats / set_stats cf_games            games whose capture has the counter flags (per game: 1 or 0)
                         cf_rounds           rounds in those games: the per-round base of the counter metrics
                         cf_counter_hits     counter hits in those games (hits.hit_kind 'counter hit')
                         cf_punish_counters  punish counters in those games (hits.hit_kind 'punish counter')
The stored `counter_hits` / `punish_counters` stay all games (the estimate included) for older readers; the registry metrics
`counter_hits` / `punish_counters` read the cf_* counters over cf_rounds. Code that filters hits on hit_kind 'punish counter'
or 'counter hit' joins `flagged_sql()` (the lethal check's lone-light rule, the sweep share of whiff punishes).

`cli.py counterflags backfill [--set KEY] [--workers N]` fills the four counters for stored sets from the captures and the
hits table (no re-analysis); `cli.py reanalyze` fills them through the ingest. `cli.py counterflags table` prints the
counter-hit / punish-counter shares of hits with and without the flags, by group.
`cli.py counterflags lights` prints the light-confirm table by group and `counterflags lights-backfill` refills the per-player
light-confirm counters lcf_* (lethal_check.light_confirm, written with the lethal check; T-53 / T-66, 2026-12-16).
"""
import collections as C
import gzip
import os

KEYS = ('cf_games', 'cf_rounds', 'cf_counter_hits', 'cf_punish_counters')
FACT = 'cf_games'
MARK = b'"victim_counter"'


def game_flagged(game, game_hits):
    """True when one game's capture carries the counter flags: games.json `counter_flags` (the analyzer, 2026-12-16), else
    any hits.json row read from the capture (first_hit_type 'capture', written by the analyzer since 2026-12-04)."""
    if 'counter_flags' in game:
        return bool(game['counter_flags'])
    return any(h.get('first_hit_type') == 'capture' for h in game_hits)


def _rounds(round_winners):
    return len([w for w in (round_winners or '').split(',') if w.strip()])


def stats(games, hits, name):
    """The cf_* counters for one player (by the capture name) over the analyzer output's games and hits."""
    flagged = {g['game_id'] for g in games if game_flagged(g, [h for h in hits if h.get('game_id') == g['game_id']])}
    mine = [h for h in hits if h['attacker'] == name and h.get('game_id') in flagged]
    return dict(cf_games=len(flagged), cf_rounds=sum(_rounds(g.get('round_winners')) for g in games if g['game_id'] in flagged),
                cf_counter_hits=sum(h['hit_kind'] == 'counter hit' for h in mine),
                cf_punish_counters=sum(h['hit_kind'] == 'punish counter' for h in mine))


def flagged_sql(rid_expr):
    """An SQL condition: the game `rid_expr` (a replay_id column) has the counter flags (game_stats cf_games)."""
    return f"EXISTS (SELECT 1 FROM game_stats cfg WHERE cfg.replay_id = {rid_expr} AND cfg.metric = '{FACT}' AND cfg.value > 0)"


def flagged(con, set_key=None, replay_ids=None):
    """The replay IDs (of one set, or of the given IDs, or all) whose capture has the counter flags."""
    q = f"SELECT DISTINCT replay_id FROM game_stats WHERE metric = '{FACT}' AND value > 0"
    if set_key is not None:
        return {r[0] for r in con.execute(q + ' AND set_key = ? AND replay_id IN (SELECT replay_id FROM games WHERE set_key = ?)', (set_key, set_key))}   # T-245: no table scan
    if replay_ids is not None:
        ids = list(replay_ids)
        return {r[0] for i in range(0, len(ids), 500) for r in con.execute(q + f" AND replay_id IN ({','.join('?' * len(ids[i:i + 500]))})", ids[i:i + 500])}
    return {r[0] for r in con.execute(q)}


def capture_has_flags(path):
    """True / False from the capture file itself (its hit records carry `victim_counter`); None when it can't be read."""
    try:
        op = gzip.open if str(path).endswith('.gz') else open
        with op(path, 'rb') as f:
            return MARK in f.read()
    except (OSError, EOFError, ValueError):
        return None


def _flag_job(arg):
    rid, path = arg
    return rid, (capture_has_flags(path) if path else None)


def _set_counters(con, set_key, cap_flags):
    """{(replay_id or None, player_id): {cf_*}} for one stored set from games, hits and the captures' flags."""
    games = con.execute('SELECT replay_id, p1_player_id, p2_player_id, round_winners FROM games WHERE set_key = ?', (set_key,)).fetchall()
    out = {}
    for rid, p1, p2, rw in games:
        f = bool(cap_flags.get(rid))
        for p in (p1, p2):
            if p is None: continue
            out[(rid, p)] = dict(cf_games=int(f), cf_rounds=_rounds(rw) if f else 0, cf_counter_hits=0, cf_punish_counters=0)
    for rid, att, kind in con.execute("SELECT replay_id, attacker_id, hit_kind FROM hits WHERE set_key = ? AND hit_kind IN ('counter hit', 'punish counter')", (set_key,)):
        d = out.get((rid, att))
        if d and d['cf_games']:
            d['cf_counter_hits' if kind == 'counter hit' else 'cf_punish_counters'] += 1
    for (rid, p), d in list(out.items()):
        tot = out.setdefault((None, p), dict.fromkeys(KEYS, 0))
        for k in KEYS: tot[k] += d[k]
    return out


def store_set(con, set_key, cap_flags):
    """Writes the cf_* counters of one stored set (set_stats and game_stats). cap_flags: {replay_id: True / False / None}."""
    m = _set_counters(con, set_key, cap_flags)
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND metric IN ({q})', (set_key, *KEYS))
    rids = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key = ?', (set_key,))]
    con.executemany(f'DELETE FROM game_stats WHERE replay_id = ? AND metric IN ({q})', [(r, *KEYS) for r in rids])   # by game: the key's first column
    chars = {}
    for rid, p1, p2, c1, c2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ?', (set_key,)):
        chars[(rid, p1)] = c1; chars[(rid, p2)] = c2
    con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for (g, p), d in m.items() if g is None for k, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, g, p, chars.get((g, p)), k, v) for (g, p), d in m.items()
                                                                              if g is not None for k, v in d.items()])
    return {p: d for (g, p), d in m.items() if g is None}


def backfill(db, only=None, workers=8, quiet=False):
    """The cf_* counters for every stored set (or the sets whose key starts with `only`), from the captures' flags (read in
    worker processes) and the hits table. The CLI backs up first. Then reruns the lethal check and the sweeps step on those
    sets, which read the per-game fact."""
    import sqlite3, sys
    from multiprocessing import Pool
    from . import store as STORE
    tools = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    if tools not in sys.path: sys.path.insert(0, tools)
    import paths
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    games = []
    for k in keys:
        games += con.execute('SELECT replay_id, capture_file FROM games WHERE set_key = ?', (k,)).fetchall()
    jobs = []
    for rid, cap in games:
        p = cap if cap and os.path.exists(cap) else (paths.find_capture(cap or rid, ()) or paths.find_capture(rid, ()))
        jobs.append((rid, p))
    if not quiet: print(f'reading {len(jobs)} captures ({workers} workers)', flush=True)
    if workers > 1 and len(jobs) > 20:
        with Pool(workers) as pool:
            flags = dict(pool.imap_unordered(_flag_job, jobs, chunksize=8))
    else:
        flags = dict(_flag_job(j) for j in jobs)
    import lethal_check
    from . import sweeps
    tot = C.Counter(sets=len(keys), games=len(jobs), flagged=sum(1 for v in flags.values() if v), unreadable=sum(1 for v in flags.values() if v is None))
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        for d in store_set(con, k, flags).values(): tot.update({x: d[x] for x in ('cf_counter_hits', 'cf_punish_counters')})
        sweeps.store(con, k)
        lc = lethal_check.check(con, [k])   # commits
        tot['lethal_chances'] += lc['chances']
        _chunk(con)
        if n % 500 == 0 and not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(tot)


# ---------------------------------------------------------------- the measurement behind T-61

def _group(mr, notable):
    if notable: return 'notable'
    if not mr: return 'MR unknown'
    return '1800+' if mr >= 1800 else ('1601-1799' if mr > 1600 else '<=1600')


def table(con):
    """Counter-hit and punish-counter shares of hits (throws left out), games with and without the counter flags, by group
    (notables, then the attacker's MR in that game). Excluded sets are left out."""
    fl = flagged(con)
    notable = {p for p, in con.execute("SELECT player_id FROM player_flags WHERE flag='notable'")}
    mr = {}
    for rid, p1, p2, m1, m2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_mr, p2_mr FROM games'):
        mr[(rid, p1)] = m1; mr[(rid, p2)] = m2
    cnt = C.defaultdict(C.Counter); gs = C.defaultdict(set)
    for rid, att, kind in con.execute("""SELECT h.replay_id, h.attacker_id, h.hit_kind FROM hits h JOIN sets s USING (set_key)
                                         WHERE COALESCE(s.excluded, '') = '' AND h.hit_kind != 'throw'"""):
        f = 'with flags' if rid in fl else 'without'
        for g in (_group(mr.get((rid, att)), att in notable), 'all'):
            cnt[(g, f)][kind] += 1; cnt[(g, f)]['_n'] += 1; gs[(g, f)].add(rid)
    L = ['Counter hits and punish counters as a share of hits (throws left out), by whether the capture has the counter flags',
         '', '| Group | Capture | Games | Hits | Counter hit | Punish counter | Both |', '|---|---|---|---|---|---|---|']
    for g in ('all', 'notable', '1800+', '1601-1799', '<=1600', 'MR unknown'):
        for f in ('with flags', 'without'):
            c = cnt[(g, f)]; n = c['_n'] or 1
            L.append(f"| {g} | {f} | {len(gs[(g, f)]):,} | {c['_n']:,} | {100 * c['counter hit'] / n:.1f}% | {100 * c['punish counter'] / n:.1f}% | "
                     f"{100 * (c['counter hit'] + c['punish counter']) / n:.1f}% |")
    return '\n'.join(L)
