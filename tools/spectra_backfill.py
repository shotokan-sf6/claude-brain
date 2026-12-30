"""Fill the spectra, spectra_raw and style_labels tables (and the spectra in review_docs archetypes) for sets that have none.

shared_core_db.py ingest runs this for the set it just ingested. Some axes (Initiative, Drive spending, Temperament
(offense), the movement spectra) read behaviour counts from history\\beh_cache.json (shotokan/behcache.py, T-86); replays
missing from the cache are added first, from the captures (META captures_local, else the capture folders in paths.py:
SHOTOKAN_REPLAYS / SHOTOKAN_CAPTURE_DIRS), and saved through behcache.update (merged under the cache's lock, atomic write).

  python spectra_backfill.py DB              # every set without spectra
  python spectra_backfill.py DB SET_KEY ...  # these sets (recomputed even if present)
  python spectra_backfill.py DB --renamed    # every set of a player who has had more than one name; stores only the sets that change (T-308)

Everything is matched by player_id: the cache and the hand-written archetypes rows hold the names of their day (T-308).
"""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
import json, sqlite3, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import quick_review_reads as W, spectra as SP, paths
from shotokan import behcache as BC
from shotokan.store.lock import Locked

HERE = os.path.dirname(os.path.abspath(__file__))


def _find(rid, cf, local):
    if local and local.get(rid) and os.path.exists(local[rid]):
        return local[rid]
    return paths.find_capture(cf or rid) or paths.find_capture(rid)


def _stale(rid):
    import behavior
    e = SP.BEH.get(rid)
    return e is None or e.get('_v') != behavior.VERSION


def _count(path):
    import behavior
    return behavior.counts(path)


def _save(new):
    """Persist new cache entries (behcache.update: merged with what other processes saved, atomic) and pull their entries
    into spectra's copy. A cache that can't be saved right now only costs a recount later: the counts stay in memory."""
    if not new: return
    try:
        SP.BEH.update(BC.update(new, base=SP.BEH))
    except (Locked, OSError) as e:
        print(f'beh_cache not saved ({e}); the counts are kept for this run', file=sys.stderr)


_UNSAVED, _SETS = {}, [0]   # counts kept in memory and not in beh_cache.json yet, and the keep() calls since the last save


def keep(new):
    """Behaviour counts a worker read (T-245, capturefacts.py: {replay_id: counts with _v}) into spectra's copy; entries that
    are already current stay. Saved by flush(), so a batch writes the 9 MB cache once per 25 sets, not per set. Until then only
    this process knows them: the reads must run here too (review/queue.py _reads). Lost in a crash, they are recounted."""
    new = {r: c for r, c in (new or {}).items() if _stale(r)}
    SP.BEH.update(new); _UNSAVED.update(new); _SETS[0] += 1


def flush(every=1):
    """Save what keep() took, once at least `every` calls came in."""
    if _UNSAVED and _SETS[0] >= every:
        _save(dict(_UNSAVED)); _UNSAVED.clear(); _SETS[0] = 0


def ensure_behavior(con, key, local=None):
    """Add the set's replays to beh_cache.json (and spectra's in-memory copy) if they're missing or counted by an older
    behavior.VERSION (2026-12-17)."""
    import behavior
    new = {}
    for rid, cf in con.execute('select replay_id, capture_file from games where set_key=?', (key,)).fetchall():
        if not _stale(rid): continue
        path = _find(rid, cf, local)
        if not path: print('no capture for', rid, '(spectra from behaviour counts will be missing)', file=sys.stderr); continue
        new[rid] = dict(behavior.counts(path), _v=behavior.VERSION)
    SP.BEH.update(new)
    _save(new)
    return len(new)


def refresh_behavior(con, workers=6, local=None):
    """Recount every game whose beh_cache.json entry is missing or older than behavior.VERSION, in parallel, saving once
    (spectra_calibrate runs it before a full recompute; 2026-12-17)."""
    import behavior
    from concurrent.futures import ProcessPoolExecutor
    todo = []
    for rid, cf in con.execute('select replay_id, capture_file from games').fetchall():
        if _stale(rid):
            path = _find(rid, cf, local)
            if path: todo.append((rid, path))
    if not todo: return 0
    print(f'behaviour counts: recounting {len(todo)} games ({workers} workers)', flush=True)
    new = {}
    with ProcessPoolExecutor(workers) as ex:   # the workers only count; this process saves (behcache.update) once
        for i, ((rid, _), c) in enumerate(zip(todo, ex.map(_count, [p for _, p in todo], chunksize=8)), 1):
            new[rid] = SP.BEH[rid] = dict(c, _v=behavior.VERSION)
            if i % 500 == 0: print(f'  {i}/{len(todo)}', flush=True)
    _save(new)
    return len(todo)


def renamed_sets(con):
    """Sets of a player known by more than one name, oldest first (T-308)."""
    return [r[0] for r in con.execute("""with r as (select player_id from (select player_id, name from player_names union select player_id, name from players)
                                                      group by player_id having count(*) > 1)
                                         select set_key from sets where set_key in (select set_key from games where p1_player_id in r or p2_player_id in r)
                                         order by played_date, set_key""")]


def _stored(con, key):
    """What this step writes for one set, to tell whether it changed."""
    r = con.execute("select rows from review_docs where set_key=? and dataset='archetypes'", (key,)).fetchone()
    return [sorted(map(tuple, con.execute(f'select * from {t} where set_key=?', (key,))), key=repr) for t in ('spectra', 'spectra_raw', 'style_labels')], json.loads(r[0]) if r else None


def backfill(db, keys=None, me=None, local=None, renamed=False):
    """The spectra of `keys` (default: the sets without any). renamed: every set of a renamed player instead; a set that comes
    out as it is stored is left alone. Returns the sets written."""
    con = sqlite3.connect(db); con.row_factory = sqlite3.Row
    SP.load_cuts(con)   # calibrated cut points (spectra_calibrate.py), else the built-in ones
    STORE.ensure(con)
    if renamed:
        keys = renamed_sets(con)
    elif not keys:
        keys = [r[0] for r in con.execute('select set_key from sets s where not exists (select 1 from spectra p where p.set_key = s.set_key)')]
    done = []
    for key in keys:
        ensure_behavior(con, key, local)
        before = _stored(con, key) if renamed else None
        s = con.execute('select focus_player_id from sets where set_key=?', (key,)).fetchone()
        W.ME = con.execute('select name from players where player_id=?', (s['focus_player_id'],)).fetchone()['name'] or me or paths.PLAYER   # the set's own focus player
        D = W.load_set(con, key); d, _ = W.build_set(key, 0, key, D)
        pid = {W.ME: D['s']['focus_player_id'], D['opp']: D['s']['opp_player_id']}
        people = SP.sides([g['game_id'] for g in D['games']])[1]
        def of(name): return SP.who(name, people) or pid.get(name)   # a hand-written row can carry an older name
        r = con.execute("select rows from review_docs where set_key=? and dataset='archetypes'", (key,)).fetchone()
        rows = json.loads(r['rows']) if r else []
        ovs = {of(a.get('player')): a.get('spectra_override') for a in rows if a.get('spectra_override')}
        for a in d['archetypes']:   # a Full review's reviewer's-call overrides (review_docs archetypes) apply to the computed spectra
            if ovs.get(pid[a['player']]): a['spectra_override'] = ovs[pid[a['player']]]
        SP.attach(d['archetypes'], key, D['games'], D['hits'], D['tim'], D['ev'], D['use'])
        by_player, labels_by = {}, {}
        for a in d['archetypes']:   # spectra rows, raw values (axes and qualifiers) and style labels (2026-12-17: spectra.store)
            p = pid[a['player']]
            by_player[p] = a['spectra']; labels_by[p] = a.get('style_labels')
            SP.store(con, key, p, a['spectra'], a.get('style_labels'))
        if r:   # hand-written reads: keep them, attach the computed spectra
            for a in rows:
                p = of(a.get('player'))
                if p in by_player:   # computed (reviewer overrides already applied); 2026-12-03: always refreshed so new axes reach hand-written reads
                    a['spectra'] = by_player[p]; a['style_labels'] = labels_by[p]; a.pop('elasticity', None)   # 2026-12-17: Adaptability dropped
            con.execute("update review_docs set rows=? where set_key=? and dataset='archetypes'", (json.dumps(rows), key))
        if renamed and _stored(con, key) == before:
            con.rollback(); continue
        con.commit(); done.append(key)
        print('spectra', key, {a['player']: [x['score'] for x in by_player[pid[a['player']]]] for a in d['archetypes']})
    if renamed: print(f'renamed players: {len(done)} of {len(keys)} sets changed')
    con.close()
    return done


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'spectra_backfill')   # Rule 8: back up before writing (2026-12-13)
    backfill(sys.argv[1], [a for a in sys.argv[2:] if a != '--renamed'] or None, renamed='--renamed' in sys.argv)
