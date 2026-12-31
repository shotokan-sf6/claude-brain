r"""Recount the press-by-press tables from the captures, without a re-analysis (T-263, 2026-12-26; was tools\turns_backfill.py,
2026-12-13, now a wrapper around fill()).

A change in shared_core_turns.py (what counts as a press, how a string ends) reaches the stored sets two ways: a full
`cli.py reanalyze` (every table, over 4 hours with the lock held), or this, which redoes only what the presses feed:

  oki_strings, pressure_strings, pokes, after_block   the analyzer's rows, and their set_stats / game_stats (turns.metrics)
  whiff_windows                                       the same (shared_core_db.defense_metrics; T-264: windows to a whiff's own let-go)
  STEPS                                               the ingest's own steps that read those tables or count presses in the
                                                      capture, in pipeline order: structure (sc_*), reversal (wake_ups takes
                                                      each oki string's net damage), safejump (knockdowns), moveframes
                                                      (move_obs, which `frames build` rolls up), tickthrow, spots, install (its
                                                      flag on the rewritten rows), uncancelled (its behaviour counts go into the
                                                      behaviour cache, so the spectra don't read the captures again), activity (act_*)
  the review folder's review\*.json                   the same tables' files, so a later `review full` doesn't bring the old rows back

Two parts, so sf6.db is held only while it is written, and a stop or a crash loses nothing:

  read(db)    no lock, sf6.db read-only: every capture analyzed once in worker processes, its rows and step facts kept in
              the cache (work\turns-backfill\cache.db), one row per game with a signature of the code, the frame data and
              the capture file. Run again it goes on where it stopped; after a code change it reads again.
  write(db)   the writer lock: reads what is still missing (sets that came in meanwhile), then one commit per set with a
              clean point after each (store.chunk: a waiting short job gets in). A set already written from the same reading
              is skipped, so it resumes too. A set whose capture is missing or can't be read is left as it was and listed;
              a set whose step fails is rolled back and listed.

  py tools\cli.py turns backfill [--read | --set KEY] [--workers N] [--again]

After it `cli.py frames build` (not before: it rewrites a file the signature covers), then once for the whole database (cli.py reanalyze --post --steps spectra,archetypes,bands,findings,reports): Poke
volume, the archetypes, the MR bands, the findings and the reports read these counters.
"""
import collections as C
import glob, hashlib, json, os, pickle, sqlite3, sys, time, zlib

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

TABLES = ('oki_strings', 'pressure_strings', 'pokes', 'after_block')
FILES = TABLES + ('wake_ups', 'whiffs')            # the analyzer's output files refreshed in the review folder
KEEP = FILES + ('side_name',)          # what the cache keeps of shared_core_analyze.analyze's result
STEPS = ('structure', 'reversal', 'safejump', 'moveframes', 'tickthrow', 'spots', 'uncancelled', 'install', 'activity')
FACTS = ('reversal', 'safejump', 'moveframes', 'install')        # the ones of STEPS that read the capture (capturefacts)


def cache_path():
    import paths
    return os.path.join(paths.HOME, 'work', 'turns-backfill', 'cache.db')


def open_cache(path=None):
    path = path or cache_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path)   # not sf6.db: this job's own work file
    con.execute('CREATE TABLE IF NOT EXISTS games (replay_id TEXT PRIMARY KEY, sig TEXT, body BLOB)')
    con.execute('CREATE TABLE IF NOT EXISTS written (db TEXT, set_key TEXT, sig TEXT, PRIMARY KEY (db, set_key))')
    con.commit()
    return con


NOT_READ = ('confirm_windows.json',)   # frame_data files made from the readings, which no reading looks at: building one doesn't make the cache old (T-313)


def code_sig(tools=None):
    """One hash of what a reading depends on: the analyzer and package modules and the frame data they look up (not NOT_READ)."""
    tools = tools or TOOLS
    h = hashlib.blake2b(digest_size=12)
    for pat in ('shared_core_*.py', 'behavior.py', os.path.join('shotokan', '*.py'), os.path.join('frame_data', '**', '*.json')):
        for p in sorted(glob.glob(os.path.join(tools, pat), recursive=True)):
            if os.path.basename(p) in NOT_READ: continue
            h.update(os.path.relpath(p, tools).replace(os.sep, '/').encode()); h.update(open(p, 'rb').read())
    return h.hexdigest()


def game_sig(code, path):
    st = os.stat(path)
    return f'{code}|{st.st_size}|{st.st_mtime_ns}'


def read_game(path, game_no=1, facts=True):
    """One capture: the analyzer's rows (KEEP) and the step facts (FACTS), as the ingest would get them."""
    import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
    import shared_core_analyze as A
    from . import capturefacts as CF
    r = A.analyze(path, game_no or 1, None)
    out = {k: r[k] for k in KEEP}
    if facts:
        d = A.load_capture(path); info = dict(d['info']); char, mn = A.label_capture(d); ld = (d, char, mn)
        rd = CF._readers(info, char)
        out['facts'] = {k: rd[k](path, ld) for k in FACTS if k in rd}
        import behavior
        out['behavior'] = dict(behavior.counts(path), _v=behavior.VERSION)   # its own copy: it reads the capture before the labels
    return out


def _job(a):
    rid, path, gno, sig, facts = a
    try:
        return rid, sig, zlib.compress(pickle.dumps(read_game(path, gno, facts), 4), 1), None
    except Exception as e:
        return rid, sig, None, f'{type(e).__name__}: {e}'


def plan(con, only=None):
    """{set_key: [(replay_id, capture path or None, game_no, p1 id, p2 id, p1 char, p2 char)]} in played order.
    only: one set key, or a list of them (T-310)."""
    import paths
    q = ('SELECT g.set_key, g.replay_id, g.capture_file, g.game_no, g.p1_player_id, g.p2_player_id, g.p1_char, g.p2_char '
         'FROM games g JOIN sets s USING (set_key)' + (' WHERE g.set_key = ?' if isinstance(only, str) and only else '') + ' ORDER BY g.set_key, g.game_no')
    out, many = {}, set() if isinstance(only, str) else set(only or ())
    for k, rid, cap, gno, p1, p2, c1, c2 in con.execute(q, (only,) if isinstance(only, str) and only else ()).fetchall():
        if many and k not in many: continue
        path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid)
        out.setdefault(k, []).append((rid, path, gno, p1, p2, c1, c2))
    return out


def _read(sets, cache, workers, say, tick=None, facts=True, job=None):
    """Fill the cache for the games in `sets` that aren't in it with today's signature. Returns ({replay_id: sig}, [errors]).
    job: what one worker does with a game instead of _job (hitsfill.py, with a cache file of its own)."""
    from concurrent.futures import ProcessPoolExecutor
    code = code_sig() + ('' if facts else '|rows')
    sigs = {g[0]: game_sig(code, g[1]) for gs in sets.values() for g in gs if g[1]}
    have = dict(cache.execute('SELECT replay_id, sig FROM games'))
    jobs = [(g[0], g[1], g[2], sigs[g[0]], facts) for gs in sets.values() for g in gs if g[1] and have.get(g[0]) != sigs[g[0]]]
    errs = []
    if not jobs: return sigs, errs
    say(f'{len(sigs) - len(jobs)} games read before, {len(jobs)} to read')
    t = time.time()
    def keep(i, res):
        rid, sig, body, err = res
        if err: errs.append((rid, err)); say(f'skip {rid} {err}')
        else: cache.execute('INSERT OR REPLACE INTO games VALUES (?, ?, ?)', (rid, sig, body))
        if tick: tick()
        if i % 50 == 0 or i == len(jobs): cache.commit()
        if i % 500 == 0: say(f'{i}/{len(jobs)} captures read, about {(time.time() - t) / i * (len(jobs) - i) / 60:.0f} min left')
    n = min(workers or 4, len(jobs))
    if n <= 1:
        for i, j in enumerate(jobs, 1): keep(i, (job or _job)(j))
    else:
        with ProcessPoolExecutor(max_workers=n) as ex:
            for i, res in enumerate(ex.map(job or _job, jobs, chunksize=4), 1): keep(i, res)
    cache.commit()
    return sigs, errs


def read(db, only=None, workers=None, cache=None, say=print):
    """The reading part (no lock; sf6.db read-only). Returns counts."""
    from . import store
    con = store.connect(db, readonly=True); sets = plan(con, only); con.close()
    c = open_cache(cache)
    try:
        sigs, errs = _read(sets, c, workers, say)
    finally:
        c.close()
    return dict(sets=len(sets), games=len(sigs), missing=sum(g[1] is None for gs in sets.values() for g in gs), failed=len(errs))


def rows_of(set_key, rid, r, p1, p2):
    """One game's rows as the four tables hold them, and {player_id: turns.metrics}. Players by side, so a renamed player lines up."""
    import shared_core_turns as T
    side_of = {v: s for s, v in r['side_name'].items()}; pid = {'p1': p1, 'p2': p2}
    P = lambda n: pid[side_of[n]]
    head = lambda x, a, b: (set_key, rid, x['round'], x['round_timer'], P(x[a]), P(x[b]))
    string = lambda x: head(x, 'attacker', 'defender') + tuple(x[c] for c in (
        'string_no', 'idx', 'move', 'startup', 'wiki_adv', 'measured_adv', 'kind', 'gap', 'result', 'hit_kind', 'damage', 'ends_turn', 'end_reason', 'follow'))
    rows = dict(
        oki_strings=[string(x) + (x.get('wake_active'), x.get('meaty')) for x in r['oki_strings']],   # T-167: the first press's timing
        pressure_strings=[string(x) for x in r['pressure_strings']],
        pokes=[head(x, 'attacker', 'defender') + (x['move'], x['startup'], x['distance'], x['result'], x['reward'], x['follow'], x['next_move'], x.get('cls'))
               for x in r['pokes']],
        after_block=[head(x, 'defender', 'attacker') + tuple(x[c] for c in ('move', 'wiki_adv', 'measured_adv', 'attacker_continued', 'adv_sign', 'action',
                     'action_move', 'frames_until', 'result')) + tuple(x.get(c) for c in ('recovery', 'throw_inv', 'next_contact', 'gap')) for x in r['after_block']])
    m = {pid[s]: T.metrics(r['oki_strings'], r['after_block'], r['side_name'][s], r['pressure_strings'], r['pokes'], r.get('wake_ups')) for s in ('p1', 'p2')}
    return rows, m


def store_whiffs(con, set_key, games, got):
    """The set's whiff_windows and their counters, as the ingest and defense_backfill.py write them; the caller commits."""
    from shared_core_db import defense_metrics
    con.execute('DELETE FROM whiff_windows WHERE set_key = ?', (set_key,))
    tot = {}
    for rid, path, gno, p1, p2, c1, c2 in games:
        r = got[rid]; pid = {'p1': p1, 'p2': p2}; side_of = {v: s for s, v in r['side_name'].items()}
        P = lambda n: pid[side_of[n]]
        con.executemany('INSERT INTO whiff_windows VALUES (' + ','.join('?' * 18) + ')', [(set_key, rid, x['round'], x['round_timer'], P(x['whiffer']),
                        P(x['punisher']), x['move'], x['window'], x['distance'], x['punisher_state'], x['result'], x['why'], x['punish'], x['pressed'], x['best'],
                        int(x['chance']), None if x.get('in_reach') is None else int(x['in_reach']), x.get('throw_kind')) for x in r['whiffs']])
        for s, p in pid.items():
            m = defense_metrics(r['whiffs'], None, r['side_name'][s])
            con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, c1 if s == 'p1' else c2, k, v) for k, v in m.items()])
            tot.setdefault(p, C.Counter()).update(m)
    for p, m in tot.items():
        con.execute(f"DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({','.join('?' * len(m))})", (set_key, p, *m))
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for k, v in m.items()])


def store_set(con, set_key, games, got):
    """The set's rows and counters from `got` ({replay_id: read_game}); the caller commits."""
    import shared_core_turns as T
    from shared_core_db import AFTER_BLOCK_COLS, STRING_COLS, POKE_COLS, OKI_COLS
    cols = dict(oki_strings=OKI_COLS, pressure_strings=STRING_COLS, pokes=POKE_COLS, after_block=AFTER_BLOCK_COLS)
    tot = {}
    for t in TABLES:
        con.execute(f'DELETE FROM {t} WHERE set_key = ?', (set_key,))   # by set: these tables have no index on replay_id
    for rid, path, gno, p1, p2, c1, c2 in games:
        rows, m = rows_of(set_key, rid, got[rid], p1, p2)
        for t in TABLES:
            con.executemany(f"INSERT INTO {t} ({cols[t]}) VALUES ({','.join('?' * len(cols[t].split(',')))})", rows[t])
        for p, mm in m.items():
            ch = c1 if p == p1 else c2
            con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, ch, k, v) for k, v in mm.items()])
            agg = tot.setdefault(p, C.Counter())
            for k, v in mm.items(): agg[k] += v
    for p, mm in tot.items():
        con.execute(f"DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({','.join('?' * len(T.KEYS))})", (set_key, p, *T.KEYS))
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, mm.get(k, 0)) for k in T.KEYS])


def refresh_folder(folder, games, got):
    """The analyzer's files of these tables in the set's review folder, rewritten in played order (only the ones already there)."""
    n = 0
    for t in FILES:
        p = os.path.join(folder, 'review', f'{t}.json')
        if not os.path.exists(p): continue
        json.dump([x for g in games for x in got[g[0]][t]], open(p, 'w', encoding='utf-8'), indent=1, ensure_ascii=False); n += 1
    return n


def _steps(con, db, set_key, got, steps):
    """The ingest's own step functions for a stored set, each in its savepoint (review.ingest); raises on the first failure."""
    from .review import ingest as I
    ctx = dict(db=db, con=con, key=set_key, meta={}, facts={k: {r: g['facts'][k] for r, g in got.items() if k in g.get('facts', {})} for k in FACTS})
    for name, fn, _, _ in I.STEPS:
        if name not in steps: continue
        try:
            I._in_savepoint(con, name, fn, ctx)
        except Exception as e:
            raise RuntimeError(f'step {name}: {type(e).__name__}: {e}') from e


def write(db, only=None, workers=None, cache=None, again=False, steps=STEPS, say=print):
    """The writing part, under the writer lock (module doc). Returns counts; `failed` / `skipped` name the sets."""
    from . import store
    from .reanalyze import folder_index, is_live
    con = store.connect(db)   # T-97: writer lock + ensure
    out = dict(sets=0, games=0, written_before=0, skipped=[], failed=[])
    c = open_cache(cache)
    try:
        sets = plan(con, only)
        tick = lambda: store.chunk(con)
        sigs, errs = _read(sets, c, workers, say, tick, facts=bool(set(steps) & set(FACTS)))
        bad = {rid for rid, _ in errs}
        folders = folder_index() if is_live(db) else {}
        where = os.path.normcase(os.path.abspath(db))
        before = dict(c.execute('SELECT set_key, sig FROM written WHERE db = ?', (where,)))
        t = time.time()
        for n, (k, games) in enumerate(sets.items(), 1):
            sig = hashlib.blake2b('|'.join([*steps, *(sigs.get(g[0]) or '-' for g in games)]).encode(), digest_size=12).hexdigest()
            if not again and before.get(k) == sig: out['written_before'] += 1; continue
            if any(not g[1] or g[0] in bad for g in games):
                out['skipped'].append(k); continue   # part of a set would leave its totals short: it stays as it was
            try:
                got = {g[0]: pickle.loads(zlib.decompress(c.execute('SELECT body FROM games WHERE replay_id = ?', (g[0],)).fetchone()[0])) for g in games}
                store_set(con, k, games, got)
                if steps:
                    import spectra_backfill as SB
                    store_whiffs(con, k, games, got)
                    SB.keep({r: g['behavior'] for r, g in got.items() if 'behavior' in g}); SB.flush(every=100)
                    _steps(con, db, k, got, steps)
                store.lock.assert_held(db)   # T-150: nothing is committed on a hold that ran out
                con.commit()
            except Exception as e:
                con.rollback(); out['failed'].append(k); say(f'failed {k}: {e}')
                if isinstance(e, store.lock.Locked): raise
                continue
            if k in folders: refresh_folder(folders[k][0], games, got)
            c.execute('INSERT OR REPLACE INTO written VALUES (?, ?, ?)', (where, k, sig)); c.commit()
            out['sets'] += 1; out['games'] += len(games)
            store.chunk(con)
            if n % 200 == 0: say(f'{n}/{len(sets)} sets, about {(time.time() - t) / n * (len(sets) - n) / 60:.0f} min left')
    finally:
        if steps and 'spectra_backfill' in sys.modules: sys.modules['spectra_backfill'].flush()
        c.close(); con.close()
    return out


def fill(db, only=None, workers=None, say=print):
    """The four tables and their counters only, no step after them, through a cache of its own thrown away at the end: what
    tools\\turns_backfill.py and superjump's backfill call (superjump runs the steps itself)."""
    import tempfile
    with tempfile.TemporaryDirectory(prefix='turns-') as d:
        return write(db, only, workers, os.path.join(d, 'cache.db'), again=True, steps=(), say=say)
