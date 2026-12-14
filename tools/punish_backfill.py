"""Recompute block punish windows (punish_windows) for sets already in sf6.db, straight from their captures, and their
set_stats / game_stats totals (punish_windows_close / _mid, punishes_landed_close / _mid). Nothing else in a set changes.

  python punish_backfill.py DB [--set KEY] [--workers N]

Why (2026-12-10): a window used to end when the attacker's action changed, so a DP's landing (SPA_SYORYU_START ->
SPA_SYORYU_END) closed it and punishes that hit the landing weren't counted: close blocked DPs showed as 1% punished.
shared_core_analyze.block_punish_windows now follows the move into its own landing / recovery part (_same_move).
2026-12-11: _same_move matched the move parts case-sensitively, so Guile's SPA_SOMERSAULT_Start -> _End (Flash Kick) and
supers' _MISS recovery still closed the window early; 49 close punishes across the database were logged as misses. Fixed
(case-insensitive, MISS added) and rerun on every set.
Players are matched to the capture by side (games.p1_player_id / p2_player_id).
"""
import os, sqlite3, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths   # loads tools\.env (SF6_MOVES) before the analyzer reads it
import shared_core_analyze as A

METRICS = ('punish_windows_close', 'punish_windows_mid', 'punishes_landed_close', 'punishes_landed_mid')


def game_rows(job):
    k, rid, path, game_no, p1, p2 = job
    try:
        r = A.analyze(path, game_no, None)
    except Exception as e:
        return k, rid, None, f'{type(e).__name__}: {e}'
    side_of = {v: s for s, v in r['side_name'].items()}; pid = {'p1': p1, 'p2': p2}
    rows = [(k, rid, x['round'], x['round_timer'], pid[side_of[x['defender']]], pid[side_of[x['attacker']]], x['move'], x['adv'],
             x['distance'], x['range'], x['result'], x['action'], x['wiki_adv'], x['check']) for x in r['punish_windows']]
    return k, rid, rows, None


def counts(rows, player):
    m = {}
    for rg in ('close', 'mid'):
        ws = [x for x in rows if x[4] == player and x[9] == rg and not (x[13] or '').startswith('wiki disagrees')]
        m[f'punish_windows_{rg}'] = len(ws); m[f'punishes_landed_{rg}'] = sum(x[10] == 'punished' for x in ws)
    return m


def backfill(db, only=None, workers=None):
    con = sqlite3.connect(db)
    q = ('SELECT g.set_key, g.replay_id, g.capture_file, g.game_no, g.p1_player_id, g.p2_player_id FROM games g JOIN sets s USING (set_key)'
         + (' WHERE g.set_key = ?' if only else '') + ' ORDER BY g.set_key, g.game_no')
    jobs, miss = [], 0
    for k, rid, cap, gno, p1, p2 in con.execute(q, (only,) if only else ()):
        path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid)
        if path: jobs.append((k, rid, path, gno or 1, p1, p2))
        else: miss += 1
    per_set, done = {}, 0
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for k, rid, rows, err in ex.map(game_rows, jobs, chunksize=4):
            if rows is None:
                print('skip', rid, err); miss += 1; continue
            con.execute('DELETE FROM punish_windows WHERE replay_id=?', (rid,))
            con.executemany('INSERT INTO punish_windows VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)', rows)
            for p in {j[4] for j in jobs if j[1] == rid} | {j[5] for j in jobs if j[1] == rid}:
                for m, v in counts(rows, p).items():
                    con.execute('UPDATE game_stats SET value=? WHERE replay_id=? AND player_id=? AND metric=?', (v, rid, p, m))
            per_set.setdefault(k, []).extend(rows); done += 1
            if done % 200 == 0: con.commit(); print(f'{done}/{len(jobs)}', flush=True)
    for k, rows in per_set.items():
        for (p,) in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key=?', (k,)).fetchall():
            for m, v in counts(rows, p).items():
                con.execute('UPDATE set_stats SET value=? WHERE set_key=? AND player_id=? AND metric=?', (v, k, p, m))
    con.commit()
    print(f'{done} games recomputed, {len(per_set)} sets, {miss} without a capture or skipped')


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'punish_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, int(a[a.index('--workers') + 1]) if '--workers' in a else None)
