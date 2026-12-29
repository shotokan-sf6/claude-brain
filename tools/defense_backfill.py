"""Fill whiff punishes (whiff_windows) and jump-ins (jump_ins) for sets already in sf6.db, straight from their captures,
plus their set_stats / game_stats totals (shared_core_db.defense_metrics). Nothing else in a set changes.

  python defense_backfill.py DB [--set KEY] [--jumps | --whiffs] [--workers N]

--jumps rebuilds only jump_ins and the jump-in counters (whiff_windows and the whiff stats stay as they are); used for the
jump-in context backfill (2026-12-15). --whiffs (T-137, 2026-12-18; `cli.py whiffs backfill`) rebuilds only whiff_windows
and the whiff counters (jump_ins stay as they are). --workers reads the captures in N processes (default 1); the writes stay in this one.

Players are matched to the capture by side (games.p1_player_id / p2_player_id), so renamed players still line up.
"""
import os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths   # loads tools\.env (SF6_MOVES) before the analyzer reads it
import shared_core_analyze as A, shared_core_whiffs as W, shared_core_antiair as J, shared_core_db as D



def game_rows(path, jumps_only=False, whiffs_only=False):
    d = A.load_capture(path); fr = d['frames']; info = d['info']
    # the analyzer's naming pass (move lists, OD, strength from inputs), so rows match an ingest's labels. Before 2026-12-15
    # this read the capture's raw move_names: rebuilt jump_ins / whiff_windows lost strengths ("Tensenrin" for "Tensenrin (M)")
    side_char, names = A.label_capture(d)
    rid = info.get('replay_id') or os.path.basename(path).split('.')[0]
    side_name = {'p1': 'p1', 'p2': 'p2'}   # sides stand in for names; mapped to player ids below
    other = {'p1': 'p2', 'p2': 'p1'}
    return (None if jumps_only else W.whiff_windows(fr, names, side_name, side_char, other, A.frame_data, A.mname, A.pretty, rid),
            None if whiffs_only else J.jump_ins(fr, names, side_name, side_char, other, A.mname, A.pretty, rid, J.perfect_parries(d)))


def _read(job):
    """Worker: (game row, path) -> (game row, whiff rows, jump rows, error)."""
    g, path, jumps_only, whiffs_only = job
    try:
        whf, jin = game_rows(path, jumps_only, whiffs_only)
        return g, whf, jin, None
    except Exception as e:
        return g, None, None, f'{type(e).__name__} {e}'


def _jobs(games, jumps_only, miss, whiffs_only=False):
    for g in games:
        k, rid, cap = g[:3]
        path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid)
        if not path: miss.append(rid); continue
        yield g, path, jumps_only, whiffs_only


def backfill(db, only=None, jumps_only=False, workers=1, whiffs_only=False):
    from shotokan import store
    con = store.connect(db)   # writable: takes the sf6.db writer lock (or runs under SHOTOKAN_SESSION)
    store.ensure(con)         # schema: shotokan/store/schema.sql
    q = 'SELECT g.set_key, g.replay_id, g.capture_file, g.p1_player_id, g.p2_player_id, g.p1_char, g.p2_char FROM games g JOIN sets s USING (set_key)' + (' WHERE g.set_key = ?' if only else '') + ' ORDER BY g.set_key, g.game_no'
    games = con.execute(q, (only,) if only else ()).fetchall()
    per_set, done, missed = {}, 0, []
    jobs = _jobs(games, jumps_only, missed, whiffs_only)
    if workers > 1:
        import multiprocessing
        pool = multiprocessing.Pool(workers); results = pool.imap(_read, jobs, chunksize=4)
    else:
        pool = None; results = map(_read, jobs)
    for (k, rid, cap, p1, p2, c1, c2), whf, jin, err in results:
        if err:
            print('skip', rid, err); missed.append(rid); continue
        pid = {'p1': p1, 'p2': p2}
        if jin is not None: con.execute('DELETE FROM jump_ins WHERE replay_id=?', (rid,))
        if whf is not None:
            con.execute('DELETE FROM whiff_windows WHERE replay_id=?', (rid,))
            con.executemany('INSERT INTO whiff_windows VALUES (' + ','.join('?' * 18) + ')', [(k, rid, x['round'], x['round_timer'], pid[x['whiffer']], pid[x['punisher']], x['move'], x['window'], x['distance'],
                            x['punisher_state'], x['result'], x['why'], x['punish'], x['pressed'], x['best'], int(x['chance']), int(x['in_reach']), x.get('throw_kind')) for x in whf])
        con.executemany('INSERT INTO jump_ins VALUES (' + ','.join('?' * 20) + ')', [] if jin is None else [(k, rid, x['round'], x['round_timer'], pid[x['jumper']], pid[x['defender']], x['direction'], x['jump_attack'], x['result'],
                        int(x['defender_free']), x['pressed'], x['anti_air_with'], None if x['opened'] is None else int(x['opened']), x['distance'], x['land_distance'],
                        x.get('context'), x.get('context_gap'), x.get('context_side'), x.get('jump_type'), x.get('cancel_from')) for x in jin])   # T-137: None = --whiffs
        # per game: each side's metrics under its player id
        char = {p1: c1, p2: c2}
        for side in ('p1', 'p2'):
            m = D.defense_metrics(whf, jin, side)
            con.execute('DELETE FROM game_stats WHERE set_key=? AND replay_id=? AND player_id=? AND metric IN (%s)' % ','.join('?' * len(m)), (k, rid, pid[side], *m))
            con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(k, rid, pid[side], char.get(pid[side]), a, b) for a, b in m.items()])
        # relabel sides as player ids for the set totals
        for x in whf or (): x['whiffer'], x['punisher'] = pid[x['whiffer']], pid[x['punisher']]
        for x in jin or (): x['jumper'], x['defender'] = pid[x['jumper']], pid[x['defender']]
        s = per_set.setdefault(k, (None if whf is None else [], None if jin is None else [], set()))
        if whf is not None: s[0].extend(whf)
        if jin is not None: s[1].extend(jin)
        s[2].update((p1, p2))
        done += 1
        if done % 250 == 0: con.commit(); print(done, 'games', flush=True)
    if pool: pool.close(); pool.join()
    for k, (whf, jin, pids) in per_set.items():
        for p in pids:
            m = D.defense_metrics(whf, jin, p)
            con.execute('DELETE FROM set_stats WHERE set_key=? AND player_id=? AND metric IN (%s)' % ','.join('?' * len(m)), (k, p, *m))
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, p, a, b) for a, b in m.items()])
    con.commit(); con.close()
    msg = f'defense backfill{" (jump-ins only)" if jumps_only else " (whiffs only)" if whiffs_only else ""}: {done} games, {len(missed)} without a capture or skipped, {len(per_set)} sets'
    print(msg)
    return msg


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'defense_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, '--jumps' in a, int(a[a.index('--workers') + 1]) if '--workers' in a else 1, '--whiffs' in a)
