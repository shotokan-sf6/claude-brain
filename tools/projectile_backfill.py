"""Fill projectiles (shared_core_projectiles.py, 2026-12-13) for sets already in sf6.db, straight from their captures, plus the
fireball totals in set_stats / game_stats (shared_core_projectiles.metrics). Nothing else in a set changes.

  python projectile_backfill.py DB [--set KEY] [--workers N]

Run `py tools\\projectile_speeds.py` first (the kinds and flight come from frame_data\\projectile_speeds.json) and
`py tools\\cli.py db backup projectiles` before. Games whose capture has no projectile log get no rows and no fireball
stats (unknown, not zero). Players are matched to the capture by side (games.p1_player_id / p2_player_id), so renamed
players still line up.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths   # loads tools\.env (SF6_MOVES) before the analyzer reads it
import shared_core_analyze as A, shared_core_projectiles as PJ


def game_rows(job):
    k, rid, path, game_no, p1, p2 = job
    try:
        r = A.analyze(path, game_no, None)
    except Exception as e:
        return k, rid, None, None, f'{type(e).__name__}: {e}'
    if r.get('projectiles') is None: return k, rid, None, None, 'no projectile log'
    side_of = {v: s for s, v in r['side_name'].items()}; pid = {'p1': p1, 'p2': p2}
    rows = [PJ.db_row(k, x, lambda n: pid[side_of[n]]) for x in r['projectiles']]
    m = {pid[s]: PJ.metrics(r['projectiles'], r['side_name'][s], r['projectile_short_rounds']) for s in ('p1', 'p2')}
    return k, rid, rows, m, None


def backfill(db, only=None, workers=None):
    from shotokan import store
    con = store.connect(db)   # T-97: writer lock + ensure (whole-table rewriter)
    q = ('SELECT g.set_key, g.replay_id, g.capture_file, g.game_no, g.p1_player_id, g.p2_player_id, g.p1_char, g.p2_char FROM games g JOIN sets s USING (set_key)'
         + (' WHERE g.set_key = ?' if only else '') + ' ORDER BY g.set_key, g.game_no')
    jobs, miss, charof = [], 0, {}
    for k, rid, cap, gno, p1, p2, c1, c2 in con.execute(q, (only,) if only else ()):
        path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid)
        if path: jobs.append((k, rid, path, gno or 1, p1, p2)); charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        else: miss += 1
    per_set, done, nolog, n = {}, 0, 0, 0
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for k, rid, rows, m, err in ex.map(game_rows, jobs, chunksize=4):
            con.execute('DELETE FROM projectiles WHERE replay_id=?', (rid,))
            if rows is None:
                if err == 'no projectile log': nolog += 1
                else: print('skip', rid, err); miss += 1
                continue
            con.executemany('INSERT INTO projectiles VALUES (' + ','.join('?' * PJ.COLUMNS) + ')', rows)
            for p, mm in m.items():
                con.execute(f"DELETE FROM game_stats WHERE replay_id=? AND player_id=? AND metric IN ({','.join('?' * len(PJ.KEYS))})", (rid, p, *PJ.KEYS))
                con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(k, rid, p, charof.get((rid, p)), key, v) for key, v in mm.items()])
                agg = per_set.setdefault(k, {}).setdefault(p, {})
                for key, v in mm.items(): agg[key] = agg.get(key, 0) + v
            done += 1; n += len(rows)
            if done % 200 == 0: con.commit(); print(f'{done}/{len(jobs)}', flush=True)
    for k, pm in per_set.items():
        for p, mm in pm.items():
            con.execute(f"DELETE FROM set_stats WHERE set_key=? AND player_id=? AND metric IN ({','.join('?' * len(PJ.KEYS))})", (k, p, *PJ.KEYS))
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, p, key, mm.get(key, 0)) for key in PJ.KEYS])
    con.commit(); con.close()
    print(f'{done} games, {n} objects, {len(per_set)} sets; {nolog} games without a projectile log, {miss} without a capture or skipped')


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'projectile_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, int(a[a.index('--workers') + 1]) if '--workers' in a else None)
