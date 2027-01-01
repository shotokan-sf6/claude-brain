r"""What the defender did about each jump-in, for the sets already stored (T-321, 2026-12-31), and the frames they had left (T-326).

shared_core_antiair.jump_ins gives every jump its `answer`, `answer_move`, `aa_special`, `after_whiff`, `frames_left` and `dp_input` (its docstring says what they
mean); the analyzer and the ingest write them for new sets. This fills them in for the stored ones from their captures, and nothing else:
no row is added or removed, and the other columns (result, pressed, context ...) and counters stay as they are.

Two parts like `turns backfill` (turnsfill.py, whose cache, planning and worker loop it uses): read(db) needs no lock and goes on where
it stopped; write(db) commits set by set under the writer lock and skips sets already written from the same reading, unless this sf6.db has
a free jump of theirs without an answer (a backup put back at the same path). A read jump is
matched to its stored row by round, round timer, players and KEY, in order. A set where a jump finds no partner (stored by another
version of the analyzer; move names don't count, they get corrected) stays as it was and is listed under `unmatched` (`defense_backfill.py DB --jumps --set KEY` rebuilds its rows); so
does a set with a missing capture, under `skipped`.

  py tools\cli.py jumps backfill [--read] [--set KEY | --sets A,B|@FILE] [--workers N] [--again]
  py tools\cli.py jumps answers [--player CFN|NAME] [--char C] [--since DATE] [--ranked]     answers by MR band, `none` by situation and by frames left, DP input time (reads only)
"""
import collections as C
import hashlib, json, os, pickle, statistics, time, zlib

from . import turnsfill as TF

NEW = ('answer', 'answer_move', 'aa_special', 'after_whiff', 'frames_left', 'dp_input')
KEY = ('direction', 'result', 'defender_free', 'context')
GROUPS = (('stopped', 'Stopped'), ('stopped early', 'Already out'), ('parried', 'Parried'), ('anti-air lost', 'Anti-air lost'), ('misinput', 'Misinput'), ('throw', 'Throw'), ('other button', 'Other button'),
          ('late', 'Late'), ('no move', 'Button, no move'), ('moved', 'Moved'), ('none', 'Not ready'))


def cache_path():
    import paths
    return os.path.join(paths.HOME, 'work', 'jumps-backfill', 'cache.db')


def read_game(path):
    """One capture's jump-ins with the sides for names, as the ingest would store them."""
    import defense_backfill as B
    return [{k: x.get(k) for k in ('round', 'round_timer', 'jumper', 'defender') + KEY + NEW} for x in B.game_rows(path, jumps_only=True)[1]]


def _job(a):
    rid, path, _, sig, _ = a
    try:
        return rid, sig, zlib.compress(pickle.dumps(read_game(path), 4), 1), None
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


def store_set(con, set_key, games, got):
    """The new columns of the set's rows and their counters; the caller commits. got: {replay_id: read_game}. Returns the rows written."""
    import shared_core_antiair as AA
    from .jumptypes import _rows
    old = C.defaultdict(C.deque)
    for r in con.execute(f"SELECT rowid, replay_id, round, round_timer, jumper_id, defender_id, {', '.join(KEY)} FROM jump_ins WHERE set_key = ? ORDER BY rowid", (set_key,)):
        old[r[1:]].append(r[0])
    upd = []
    for rid, _, _, p1, p2, _, _ in games:
        pid = {'p1': p1, 'p2': p2}
        for x in got[rid]:
            q = old.get((rid, x['round'], x['round_timer'], pid[x['jumper']], pid[x['defender']], *(int(x[k]) if k == 'defender_free' else x[k] for k in KEY)))
            if not q: raise Unmatched(f"a jump of {rid} R{x['round']} @{x['round_timer']} that is not stored")
            upd.append((*(x[k] for k in NEW), q.popleft()))
    left = sum(map(len, old.values()))
    if left: raise Unmatched(f'{left} stored jumps that were not read')
    con.executemany(f"UPDATE jump_ins SET {', '.join(k + ' = ?' for k in NEW)} WHERE rowid = ?", upd)
    rows = [x for x in _rows(con, set_key) if AA.default(x)]
    tot = {}
    for rid, _, _, p1, p2, c1, c2 in games:
        for p, ch in ((p1, c1), (p2, c2)):
            xs = [x for x in rows if x['replay_id'] == rid and x['defender_id'] == p]
            m = {**AA.answer_counts([x for x in xs if x['defender_free']]), **AA.zone_counts(xs)}; tot.setdefault(p, C.Counter()).update(m)
            con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, ch, k, v) for k, v in m.items()])
    con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for p, m in tot.items() for k, v in m.items()])
    return len(upd)


def refresh_folder(folder, games, got, late):
    """The same fields, and late_read from `late` (jumptypes.late_readable), in the set's review\\jump_ins.json, so a later `review full` doesn't store the rows without them. A file whose rows
    don't line up with the reading stays as it is. Returns True when it was written."""
    p = os.path.join(folder, 'review', 'jump_ins.json')
    if not os.path.exists(p): return False
    rows = json.load(open(p, encoding='utf-8')); by = C.defaultdict(list); same = ('round', 'round_timer') + KEY
    for x in rows: by[x.get('game_id')].append(x)
    if any(len(by.get(g[0], ())) != len(got[g[0]]) or any(x.get(k) != y[k] for x, y in zip(by[g[0]], got[g[0]]) for k in same) for g in games): return False
    for g in games:
        for x, y in zip(by[g[0]], got[g[0]]): x.update({k: y[k] for k in NEW}, late_read=late.get((g[0], g[3] if y['defender'] == 'p1' else g[4]), False))
    with open(p, 'w', encoding='utf-8') as f: json.dump(rows, f, indent=1, ensure_ascii=False)
    return True


def write(db, only=None, workers=None, cache=None, again=False, say=print):
    """The writing part, under the writer lock (module doc). Returns counts; `skipped` (a capture missing or unreadable), `unmatched` and
    `failed` name the sets left as they were."""
    from . import store
    from .jumptypes import late_readable
    from .reanalyze import folder_index, is_live
    con = store.connect(db); out = dict(sets=0, games=0, rows=0, written_before=0, skipped=[], unmatched=[], failed=[])
    c = TF.open_cache(cache or cache_path())
    try:
        sets = TF.plan(con, only)
        sigs, errs = _read(sets, c, workers, say, lambda: store.chunk(con))
        bad = {rid for rid, _ in errs}; folders = folder_index() if is_live(db) else {}
        where = os.path.normcase(os.path.abspath(db))
        before = dict(c.execute('SELECT set_key, sig FROM written WHERE db = ?', (where,))); t = time.time()
        for (k,) in con.execute('SELECT DISTINCT set_key FROM jump_ins WHERE defender_free = 1 AND answer IS NULL'): before.pop(k, None)
        for n, (k, games) in enumerate(sets.items(), 1):
            sig = hashlib.blake2b('|'.join(sigs.get(g[0]) or '-' for g in games).encode(), digest_size=12).hexdigest()
            if not again and before.get(k) == sig: out['written_before'] += 1; continue
            if any(not g[1] or g[0] in bad for g in games): out['skipped'].append(k); continue
            try:
                got = {g[0]: pickle.loads(zlib.decompress(c.execute('SELECT body FROM games WHERE replay_id = ?', (g[0],)).fetchone()[0])) for g in games}
                rows = store_set(con, k, games, got)
                store.lock.assert_held(db)   # T-150: nothing is committed on a hold that ran out
                con.commit()
            except Exception as e:
                con.rollback(); out['unmatched' if isinstance(e, Unmatched) else 'failed'].append(k); say(f'{k} left as it was: {e}')
                if isinstance(e, store.lock.Locked): raise
                continue
            if k in folders: refresh_folder(folders[k][0], games, got, late_readable(con, k))
            c.execute('INSERT OR REPLACE INTO written VALUES (?, ?, ?)', (where, k, sig))
            if n % 25 == 0: c.commit()
            out['sets'] += 1; out['games'] += len(games); out['rows'] += rows
            store.chunk(con)
            if n % 1000 == 0: say(f'{n}/{len(sets)} sets, about {(time.time() - t) / n * (len(sets) - n) / 60:.0f} min left')
    finally:
        c.commit(); c.close(); con.close()
    return out


# ---- reading it back

def table(con, pid=None, char=None, since=None, ranked=False):
    """Text: what defenders did about the jumps they were free for, by MR band (the defender's MR in that game), and the share nothing was
    ready for by situation and by the frames left after their own button (T-326), with how long their DPs took to input and what the frames left leave for one.
    The late share is of the jumps where a late one can be read (late_motions).  pid: one player, whose rows come first and are left out of the groups below (T-327). Each group says how many
    players it has and the share of its jumps from the one with the most: one frequent player can still carry a small group."""
    import shared_core_antiair as AA
    q = ("SELECT j.defender_id, j.answer, j.aa_special, j.context, j.after_whiff, j.defender_free, j.frames_left, j.dp_input, "
         "CASE WHEN g.p1_player_id = j.defender_id THEN g.p1_char ELSE g.p2_char END ch, "
         "CASE WHEN g.p1_player_id = j.defender_id THEN g.p1_mr ELSE g.p2_mr END mr, CASE WHEN g.p1_player_id = j.defender_id THEN g.p1_control ELSE g.p2_control END ctl FROM jump_ins j JOIN games g ON g.replay_id = j.replay_id "
         "JOIN sets s ON s.set_key = j.set_key WHERE j.cancel_from IS NULL AND j.jump_type <> 'arc special' AND (j.defender_free = 1 AND j.answer IS NOT NULL OR j.frames_left IS NOT NULL) "
         "AND COALESCE(s.excluded, '') = ''" + (' AND s.played_date >= ?' if since else '') + (' AND s.ranked = 1' if ranked else ''))
    X = [dict(zip(('p', 'answer', 'sp', 'context', 'after_whiff', 'free', 'left', 'dp', 'ch', 'mr', 'ctl'), r)) for r in con.execute(q, (since,) if since else ())]
    if char: X = [x for x in X if x['ch'] == char]
    reads = {(ch, ctl): bool(AA.late_motions(ch, AA.motions_of(ch, None if ctl is None else ctl == 1))) for ch, ctl in {(x['ch'], x['ctl']) for x in X}}
    own_dp = C.defaultdict(list)   # a player's own DP input times on a character
    for x in X:
        if x['dp'] is not None: own_dp[x['p'], x['ch']].append(x['dp'])
    own_dp = {k: sum(v) / len(v) for k, v in own_dp.items() if len(v) >= 10}
    sel, all_ = [], 'everyone'
    if pid is not None:
        sel, all_, X = [('this player', [x for x in X if x['p'] == pid])], 'other players', [x for x in X if x['p'] != pid]
    sel += [(all_, X)] + [(w, [x for x in X if x['mr'] and lo <= x['mr'] < hi]) for w, lo, hi in (('below 1600', 1, 1600), ('1600-1799', 1600, 1800), ('1800+', 1800, 9999))]
    sel, own = [(w, [x for x in xs if x['free'] and x['answer']]) for w, xs in sel], [(w, [x for x in xs if x['left'] is not None]) for w, xs in sel]   # own: free or not
    pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
    L = ['Jumps the defender was free to anti-air', '', f"{'':14}{'jumps':>8}{'players':>9}{'busiest':>9}" + ''.join(f"{w + '*' * (a == 'late'):>16}" for a, w in GROUPS) + f"{'misinput / anti-air specials':>32}"]
    for w, xs in sel:
        who = C.Counter(x['p'] for x in xs); k = C.Counter(x['answer'] for x in xs); sp = sum(x['sp'] == 1 for x in xs)
        L.append(f"{w:14}{len(xs):>8}{len(who):>9}{pct(max(who.values(), default=0), len(xs)):>9}" + ''.join(f"{pct(k[a], sum(reads[x['ch'], x['ctl']] for x in xs) if a == 'late' else len(xs)):>16}" for a, _ in GROUPS) + f"{k['misinput']} of {sp} ({pct(k['misinput'], sp)})".rjust(32))
    L.append('* of the jumps where a late one can be read: Classic controls, and not A.K.I., C. Viper, Rashid or a character without a readable anti-air special. Throw = a throw input, throw or tech')
    L += ['', 'Not ready (stood, crouched, blocked or walked back; or an earlier button was still out and missed), by situation', '', f"{'':14}" + ''.join(f'{w:>28}' for _, w in AA.SITUATIONS)]
    for w, xs in sel:
        L.append(f'{w:14}' + ''.join(f"{pct(sum(x['answer'] == 'none' for x in ys), len(ys))} of {len(ys)}".rjust(28) for c, _ in AA.SITUATIONS for ys in [[x for x in xs if AA.situation(x) == c]]))
    L += ['', "Jumps during their own ground normal or throw, by frames left from being free of it to the jump's usual arrival: all of them, and not ready of the ones they were free for", '',
          f"{'':14}" + ''.join(f'{w:>32}' for _, w, _, _ in AA.ZONES)]
    for w, xs in own:
        L.append(f'{w:14}' + ''.join(f"{len(ys)}, not ready {pct(sum(x['answer'] == 'none' for x in fs), len(fs))} of {len(fs)}".rjust(32)
                                     for z in AA.ZONES for ys in [[x for x in xs if AA.zone(x['left']) == z[0]]] for fs in [[x for x in ys if x['free'] and x['answer']]]))
    L += ['No time = still in that move when the jump arrives: an answer would take inhuman reaction time, so these are not missed anti-airs (the ones they were free for a moment are still among the not ready above)']
    L += ['', 'DP input time against a jump (first direction to button, both counted; late DPs and DPs out of a held walk or crouch left out), and what the frames left after their own button leave for a DP:',
          f'no time (0 or fewer), only when the motion begins during the recovery, or time for the whole input once free, for a DP that takes {AA.DP_FRAMES} frames and, in the last column, the player\'s own average (players with 10 DPs or more on the character)', '',
          f"{'':14}{'DPs':>8}{'median':>9}{'average':>9}{'no time':>10}{f'1-{AA.DP_FRAMES - 1}: begin early':>20}{f'{AA.DP_FRAMES}+: whole input':>20}{'whole input at their average':>32}"]
    for (w, xs), (_, ys) in zip(sel, own):
        t = sorted(x['dp'] for x in xs if x['dp'] is not None); k = C.Counter(AA.dp_time(x['left']) for x in ys); zs = [x for x in ys if (x['p'], x['ch']) in own_dp]
        fits = sum(AA.dp_time(x['left'], own_dp[x['p'], x['ch']]) == 'after' for x in zs)
        L.append(f"{w:14}{len(t):>8}" + (f'{statistics.median(t):>9.1f}{sum(t) / len(t):>9.1f}' if len(t) >= 10 else f"{'-':>9}{'-':>9}")
                 + f"{k['none']:>10}{k['early']:>20}{k['after']:>20}" + f'{fits} of {len(zs)}'.rjust(32))
    return '\n'.join(L)
