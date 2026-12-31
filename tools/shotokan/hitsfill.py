r"""Recount the numbers of the stored combos from the captures, without a re-analysis (T-266, 2026-12-27).

When a combo is over for both players decides more than its knockdown advantage: the same frame ends the window its Drive and super are
counted in. After a change of that rule (shared_core_analyze.attacker_free, flash_frames) this redoes, and nothing else:

  hits, combo_routes, resources   the columns in HITS / ROUTES / RESOURCES, on the rows as they are: no row is added or removed, and
                                  hit_id, labels, routes and hand-written notes stay
  STEPS                           the ingest's own steps that use the rule or read those columns, in pipeline order: safejump
                                  (knockdowns, sj_*, the first oki choice), moveframes (move_obs: knockdown advantage per move, rolled
                                  up by `frames build`), punish (what a punish had to spend), drc (Drive and super of a 2MK)
  the review folder's review\hits.json and resources.json    the same fields, so a later `review full` doesn't bring the old ones back

Two parts like `turns backfill` (turnsfill.py, whose cache, planning and worker loop it uses): read(db) needs no lock and goes on where it
stopped; write(db) commits set by set under the writer lock and skips sets already written from the same reading. An analyzer row is
matched to its stored one by round, round timer, players, damage and hit count, in order. A set where a row finds no partner (it was
stored by another version of the analyzer) stays as it was and is listed under `unmatched`: re-ingest it.

   py tools\cli.py hits backfill [--read] [--set KEY | --sets A,B|@FILE] [--workers N] [--again]

After it `cli.py frames build`, then the combo libraries and `reanalyze --post` (ARCHITECTURE.md, "When the attacker is free").
"""
import collections as C
import hashlib, json, os, pickle, time, zlib

from . import turnsfill as TF

HITS = ('kd_adv', 'kd_busy', 'drive_spent', 'super_spent', 'drive_gained', 'drive_damage', 'corner_dist', 'victim_drive_after')
ROUTES = ('victim_hp_after', 'killed', 'back_dist_end', 'carry', 'side_switch')
RESOURCES = ('loss_hit_drive_impact', 'loss_hit_punish_counter')
KEY = ('round', 'round_timer', 'damage', 'hits_in_combo')
STEPS = ('safejump', 'moveframes', 'punish', 'drc')
FACTS = ('safejump', 'moveframes')   # the ones of STEPS that read the capture (capturefacts)


def cache_path():
    import paths
    return os.path.join(paths.HOME, 'work', 'hits-backfill', 'cache.db')


def read_game(path, game_no=1):
    """One capture: the analyzer's combo rows and resource rows with the player's side for the name, and the step facts."""
    import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
    import shared_core_analyze as A
    from . import capturefacts as CF
    r = A.analyze(path, game_no or 1, None)
    side = {v: s for s, v in r['side_name'].items()}
    rows = [dict({k: x.get(k) for k in KEY + HITS + ROUTES}, attacker=side[x['attacker']], victim=side[x['victim']], frame=x.get('frame'),
                 route=x.get('route')) for x in r['rows']]
    res = [dict({k: x.get(k) for k in RESOURCES}, round=x['round'], player=side[x['player']]) for x in r['resources']]
    d = A.load_capture(path); info = dict(d['info']); char, mn = A.label_capture(d); rd = CF._readers(info, char)
    return dict(rows=rows, resources=res, facts={k: rd[k](path, (d, char, mn)) for k in FACTS if k in rd})


def _job(a):
    rid, path, gno, sig, _ = a
    try:
        return rid, sig, zlib.compress(pickle.dumps(read_game(path, gno), 4), 1), None
    except Exception as e:
        return rid, sig, None, f'{type(e).__name__}: {e}'


def _read(sets, cache, workers, say, tick=None):
    return TF._read(sets, cache, workers, say, tick, job=_job)


def read(db, only=None, workers=None, cache=None, say=print):
    """The reading part (no lock; sf6.db read-only). Returns counts."""
    from . import store
    con = store.connect(db, readonly=True); sets = TF.plan(con, only); con.close()
    c = TF.open_cache(cache or cache_path())
    try:
        sigs, errs = _read(sets, c, workers, say)
    finally:
        c.close()
    return dict(sets=len(sets), games=len(sigs), missing=sum(g[1] is None for gs in sets.values() for g in gs), failed=len(errs))


class Unmatched(Exception):
    pass


def pair(stored, rows, pid):
    """[(stored row, analyzer row)] of one game, by KEY and the players, in order; Unmatched when either side has one left over.
    stored: dicts with KEY, attacker_id, victim_id; pid: {'p1': player id, 'p2': player id}."""
    pool = C.defaultdict(C.deque)
    for x in rows: pool[(pid[x['attacker']], pid[x['victim']]) + tuple(x[k] for k in KEY)].append(x)
    out = []
    for h in stored:
        q = pool.get((h['attacker_id'], h['victim_id']) + tuple(h[k] for k in KEY))
        if not q: raise Unmatched(f"a stored combo of R{h['round']} @{h['round_timer']}")
        out.append((h, q.popleft()))
    left = sum(map(len, pool.values()))
    if left: raise Unmatched(f'{left} combos that are not stored')
    return out


def _dicts(cur):
    n = [c[0] for c in cur.description]
    return [dict(zip(n, x)) for x in cur]


def store_set(con, set_key, games, got):
    """The changed numbers of one set's rows; the caller commits. Returns how many combos changed."""
    old = C.defaultdict(list)
    for h in _dicts(con.execute(f"SELECT h.hit_id, h.replay_id, h.attacker_id, h.victim_id, {', '.join('h.' + c for c in KEY + HITS)}, r.hit_id has_route, "
                                f"{', '.join('r.' + c for c in ROUTES)} FROM hits h LEFT JOIN combo_routes r ON r.hit_id = h.hit_id WHERE h.set_key = ? "
                                'ORDER BY h.hit_id', (set_key,))):
        old[h['replay_id']].append(h)
    n = 0
    for rid, path, gno, p1, p2, c1, c2 in games:
        pid = {'p1': p1, 'p2': p2}
        for h, x in pair(old.get(rid, []), got[rid]['rows'], pid):
            a = [c for c in HITS if h[c] != x[c]]; b = [c for c in ROUTES if h['has_route'] and h[c] != x[c]]
            if a: con.execute(f"UPDATE hits SET {', '.join(c + ' = ?' for c in a)} WHERE hit_id = ?", (*(x[c] for c in a), h['hit_id']))
            if b: con.execute(f"UPDATE combo_routes SET {', '.join(c + ' = ?' for c in b)} WHERE hit_id = ?", (*(x[c] for c in b), h['hit_id']))
            n += bool(a or b)
        con.executemany(f"UPDATE resources SET {', '.join(c + ' = ?' for c in RESOURCES)} WHERE replay_id = ? AND round = ? AND player_id = ?",
                        [(*(x[c] for c in RESOURCES), rid, x['round'], pid[x['player']]) for x in got[rid]['resources']])
    return n


def refresh_folder(folder, games, got):
    """The same fields in the set's review\\hits.json and resources.json. A file whose rows don't line up with the reading stays as it is.
    Returns the number of files written."""
    n = 0
    for name, cols in (('hits', HITS + ROUTES), ('resources', RESOURCES)):
        p = os.path.join(folder, 'review', f'{name}.json')
        if not os.path.exists(p): continue
        rows = json.load(open(p, encoding='utf-8')); by = C.defaultdict(list)
        for x in rows: by[x.get('game_id')].append(x)
        new = {g[0]: got[g[0]]['rows' if name == 'hits' else 'resources'] for g in games}
        same = ('frame',) + KEY if name == 'hits' else ('round',)
        if any(len(by.get(r, ())) != len(v) or any(x.get(c) != y[c] for x, y in zip(by[r], v) for c in same) for r, v in new.items()): continue
        for r, v in new.items():
            for x, y in zip(by[r], v): x.update({c: y[c] for c in cols})
        json.dump(rows, open(p, 'w', encoding='utf-8'), indent=1, ensure_ascii=False); n += 1
    return n


def _kd(con, set_key):
    return dict(((r, f), v) for r, f, v in con.execute('SELECT replay_id, kd_frame, kd_adv FROM knockdowns WHERE set_key = ?', (set_key,)))


def write(db, only=None, workers=None, cache=None, again=False, say=print):
    """The writing part, under the writer lock (module doc). Returns counts; `skipped` (a capture missing or unreadable), `unmatched` and
    `failed` name the sets left as they were."""
    from . import store
    from .reanalyze import folder_index, is_live
    con = store.connect(db)
    out = dict(sets=0, games=0, hits=0, knockdowns=0, written_before=0, skipped=[], unmatched=[], failed=[])
    c = TF.open_cache(cache or cache_path())
    try:
        sets = TF.plan(con, only)
        sigs, errs = _read(sets, c, workers, say, lambda: store.chunk(con))
        bad = {rid for rid, _ in errs}
        folders = folder_index() if is_live(db) else {}
        where = os.path.normcase(os.path.abspath(db))
        before = dict(c.execute('SELECT set_key, sig FROM written WHERE db = ?', (where,)))
        t = time.time()
        for n, (k, games) in enumerate(sets.items(), 1):
            sig = hashlib.blake2b('|'.join(sigs.get(g[0]) or '-' for g in games).encode(), digest_size=12).hexdigest()
            if not again and before.get(k) == sig: out['written_before'] += 1; continue
            if any(not g[1] or g[0] in bad for g in games):
                out['skipped'].append(k); continue
            try:
                got = {g[0]: pickle.loads(zlib.decompress(c.execute('SELECT body FROM games WHERE replay_id = ?', (g[0],)).fetchone()[0])) for g in games}
                old = _kd(con, k); hits = store_set(con, k, games, got)
                TF._steps(con, db, k, got, STEPS)
                new = _kd(con, k)
                store.lock.assert_held(db)   # T-150: nothing is committed on a hold that ran out
                con.commit()
            except Exception as e:
                con.rollback(); out['unmatched' if isinstance(e, Unmatched) else 'failed'].append(k); say(f'{k} left as it was: {e}')
                if isinstance(e, store.lock.Locked): raise
                continue
            if k in folders: refresh_folder(folders[k][0], games, got)
            c.execute('INSERT OR REPLACE INTO written VALUES (?, ?, ?)', (where, k, sig)); c.commit()
            out['sets'] += 1; out['games'] += len(games); out['hits'] += hits
            out['knockdowns'] += sum(old.get(x) != v for x, v in new.items())
            store.chunk(con)
            if n % 200 == 0: say(f'{n}/{len(sets)} sets, about {(time.time() - t) / n * (len(sets) - n) / 60:.0f} min left')
    finally:
        c.close(); con.close()
    return out
