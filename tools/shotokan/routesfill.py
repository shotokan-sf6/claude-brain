r"""Recount the combo routes from the captures, without a re-analysis (T-267, 2026-12-27).

The analyzer names every real use of a move in a route now (comboroutes.new_use); until T-267 a move used twice in a row was one
step, in every stored route. This puts the missing steps into the stored rows and redoes only what reads them per set:

  combo_routes.route            only where the capture's route is the stored one with repeats put back. A route that differs in
                                any other way is left as it is and counted (`other`): the set was read by older code, and only a
                                re-analysis (`reanalyze --sets KEY`) can bring all its tables along
  the lethal step               lethal_chances (route taken, miss kind) and the light-confirm counters, in the sets that changed
  the review folder             `route` in review\hits.json, so a later `review full` doesn't bring the old text back

Damage, hits, knockdown, carry and the resources of a combo don't depend on the steps and aren't touched. The carry check, the combo
sheets and the route libraries pool every route of a character: `carry backfill`, `character_combos` and `combo_library --all`
afterwards, once.

Two parts, as shotokan\turnsfill.py (whose cache and reading loop this uses):

  read(db)    no lock, sf6.db read-only: every capture analyzed once in worker processes, its routes kept in work\routes-backfill\cache.db
              with a signature of the code and the capture file. Run again it goes on where it stopped. A game `hits backfill` read with
              this same code is taken from its cache
  write(db)   the writer lock: reads what is still missing, then one commit per set with a clean point after each (store.chunk). A set
              already written from the same reading is skipped; a missing capture skips the set; a failing set is rolled back and listed

  py tools\cli.py routes backfill [--read | --set KEY] [--workers N] [--again]
"""
import collections as C
import hashlib, json, os, pickle, sqlite3, time, zlib

from . import comboroutes as CR
from . import turnsfill as TF

STEPS = ('lethal',)


def cache_path():
    import paths
    return os.path.join(paths.HOME, 'work', 'routes-backfill', 'cache.db')


def read_game(path, game_no=1):
    """One capture's combos in the analyzer's order (the order of the game's hits rows): [(round, timer, attacker's side, damage, route)]."""
    import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
    import shared_core_analyze as A
    r = A.analyze(path, game_no or 1, None)
    side = {v: s for s, v in r['side_name'].items()}
    return [(x['round'], x['round_timer'], side[x['attacker']], x['damage'], x.get('route')) for x in r['rows']]


def _job(a):
    rid, path, gno, sig, _ = a
    try:
        return rid, sig, zlib.compress(pickle.dumps(read_game(path, gno), 4), 1), None
    except Exception as e:
        return rid, sig, None, f'{type(e).__name__}: {e}'


def _borrow(sets, cache, other=None):
    """Take the games `hits backfill` (T-266) read with this same code from its cache: its rows carry the route too, so one reading
    serves both. Returns how many."""
    import paths
    other = other or os.path.join(paths.HOME, 'work', 'hits-backfill', 'cache.db')
    if not os.path.exists(other): return 0
    code = TF.code_sig(); have = dict(cache.execute('SELECT replay_id, sig FROM games')); n = 0
    o = sqlite3.connect(f'file:{other}?mode=ro', uri=True)
    try:
        for rid, path in ((g[0], g[1]) for gs in sets.values() for g in gs if g[1]):
            sig = TF.game_sig(code, path)
            if have.get(rid) == sig: continue
            r = o.execute('SELECT body FROM games WHERE replay_id = ? AND sig = ?', (rid, sig)).fetchone()
            rows = pickle.loads(zlib.decompress(r[0])).get('rows') if r else None
            if rows is None: continue
            body = [(x['round'], x['round_timer'], x['attacker'], x['damage'], x['route']) for x in rows]
            cache.execute('INSERT OR REPLACE INTO games VALUES (?, ?, ?)', (rid, sig, zlib.compress(pickle.dumps(body, 4), 1))); n += 1
    finally:
        o.close()
    cache.commit()
    return n


def _read(sets, cache, workers, say, tick=None, other=None):
    n = _borrow(sets, cache, other)
    if n: say(f'{n} games taken from the reading of hits backfill')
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


def pair(stored, rows):
    """[(stored hits row, analyzer row)] of one game. stored: (hit_id, round, timer, attacker's side, damage, ...) by hit_id. The n-th
    is the n-th when both lists line up, else each stored row takes the first analyzer row with the same four values."""
    if len(stored) == len(rows) and all(s[1:5] == tuple(r[:4]) for s, r in zip(stored, rows)): return list(zip(stored, rows))
    pool = C.defaultdict(list)
    for r in rows: pool[tuple(r[:4])].append(r)
    return [(s, pool[s[1:5]].pop(0)) for s in stored if pool.get(s[1:5])]


def store_set(con, set_key, games, got, n=None):
    """The set's routes with their repeats put back; the caller commits. Returns ({replay_id: [(position of the combo, old, new)]}, counts)."""
    n = C.Counter() if n is None else n
    out = {}
    for rid, path, gno, p1, p2, c1, c2 in games:
        side = {p1: 'p1', p2: 'p2'}
        stored = [(h, rd, t, side.get(a), d, rt) for h, rd, t, a, d, rt in con.execute(
            'SELECT h.hit_id, h.round, h.round_timer, h.attacker_id, h.damage, r.route FROM hits h LEFT JOIN combo_routes r USING (hit_id) '
            'WHERE h.set_key = ? AND h.replay_id = ? ORDER BY h.hit_id', (set_key, rid))]
        pairs = pair(stored, got[rid]); n['unmatched'] += len(stored) - len(pairs)
        for s, r in pairs:
            old, new = s[5], r[4]
            if not old or not new or old == new: continue
            if CR.folded(old) != CR.folded(new): n['other'] += 1; continue
            con.execute('UPDATE combo_routes SET route = ? WHERE hit_id = ?', (new, s[0])); n['routes'] += 1
            out.setdefault(rid, []).append((stored.index(s), old, new))
    return out, n


def refresh_folder(folder, changed):
    """`route` in the review folder's hits.json: the same combos of the same games."""
    p = os.path.join(folder, 'review', 'hits.json')
    if not os.path.exists(p): return 0
    rows = json.load(open(p, encoding='utf-8')); by, n = C.defaultdict(list), 0
    for x in rows: by[x.get('game_id')].append(x)
    for rid, xs in changed.items():
        for i, old, new in xs:
            if i < len(by[rid]) and by[rid][i].get('route') == old: by[rid][i]['route'] = new; n += 1
    if n: json.dump(rows, open(p, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    return n


def write(db, only=None, workers=None, cache=None, again=False, say=print):
    """The writing part, under the writer lock (module doc). Returns counts; `failed` / `skipped` name the sets."""
    from . import store
    from .reanalyze import folder_index, is_live
    con = store.connect(db)   # T-97: writer lock + ensure
    out = dict(sets=0, changed=0, written_before=0, skipped=[], failed=[], other_sets=[]); n = C.Counter()
    c = TF.open_cache(cache or cache_path())
    try:
        sets = TF.plan(con, only)
        sigs, errs = _read(sets, c, workers, say, lambda: store.chunk(con))
        bad = {rid for rid, _ in errs}
        folders = folder_index() if is_live(db) else {}
        where = os.path.normcase(os.path.abspath(db))
        before = dict(c.execute('SELECT set_key, sig FROM written WHERE db = ?', (where,)))
        t = time.time()
        for i, (k, games) in enumerate(sets.items(), 1):
            sig = hashlib.blake2b('|'.join(sigs.get(g[0]) or '-' for g in games).encode(), digest_size=12).hexdigest()
            if not again and before.get(k) == sig: out['written_before'] += 1; continue
            if any(not g[1] or g[0] in bad for g in games): out['skipped'].append(k); continue
            m = C.Counter()
            try:
                got = {g[0]: pickle.loads(zlib.decompress(c.execute('SELECT body FROM games WHERE replay_id = ?', (g[0],)).fetchone()[0])) for g in games}
                changed, m = store_set(con, k, games, got, m)
                if changed: TF._steps(con, db, k, {}, STEPS)
                store.lock.assert_held(db)   # T-150: nothing is committed on a hold that ran out
                con.commit()
            except Exception as e:
                con.rollback(); out['failed'].append(k); say(f'failed {k}: {e}')
                if isinstance(e, store.lock.Locked): raise
                continue
            if changed and k in folders: refresh_folder(folders[k][0], changed)
            c.execute('INSERT OR REPLACE INTO written VALUES (?, ?, ?)', (where, k, sig)); c.commit()
            n.update(m); out['sets'] += 1; out['changed'] += bool(changed)
            if m['other']: out['other_sets'].append(k)
            store.chunk(con)
            if i % 500 == 0: say(f'{i}/{len(sets)} sets, about {(time.time() - t) / i * (len(sets) - i) / 60:.0f} min left')
    finally:
        c.close(); con.close()
    return dict(out, routes=n['routes'], other=n['other'], unmatched=n['unmatched'])
