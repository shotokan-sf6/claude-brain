"""Fill oki strings, pressure strings, pokes and after-block decisions (shared_core_turns.py, 2026-12-13) for sets already in sf6.db, straight from
their captures, plus their set_stats / game_stats totals (shared_core_turns.metrics). Nothing else in a set changes.
T-167: oki_strings rows carry the first press's wake_active / meaty, and strings whose first press came later than
shared_core_turns.OKI_WINDOW are no longer oki (their presses can be pressure strings or pokes now).

  python turns_backfill.py DB [--set KEY] [--workers N]

Players are matched to the capture by side (games.p1_player_id / p2_player_id), so renamed players still line up.
Run `py tools\\cli.py db backup` first.
"""
import os, sys
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths   # loads tools\.env (SF6_MOVES) before the analyzer reads it
import shared_core_analyze as A, shared_core_turns as T
from shared_core_db import AFTER_BLOCK_COLS, STRING_COLS, POKE_COLS, OKI_COLS


def game_rows(job):
    k, rid, path, game_no, p1, p2 = job
    try:
        r = A.analyze(path, game_no, None)
    except Exception as e:
        return k, rid, None, None, f'{type(e).__name__}: {e}'
    side_of = {v: s for s, v in r['side_name'].items()}; pid = {'p1': p1, 'p2': p2}
    P = lambda n: pid[side_of[n]]
    oks = [(k, rid, x['round'], x['round_timer'], P(x['attacker']), P(x['defender']), x['string_no'], x['idx'], x['move'], x['startup'], x['wiki_adv'],
            x['measured_adv'], x['kind'], x['gap'], x['result'], x['hit_kind'], x['damage'], x['ends_turn'], x['end_reason'], x['follow'],
            x.get('wake_active'), x.get('meaty')) for x in r['oki_strings']]   # T-167: the first press's timing
    prs = [(k, rid, x['round'], x['round_timer'], P(x['attacker']), P(x['defender']), x['string_no'], x['idx'], x['move'], x['startup'], x['wiki_adv'],
            x['measured_adv'], x['kind'], x['gap'], x['result'], x['hit_kind'], x['damage'], x['ends_turn'], x['end_reason'], x['follow']) for x in r['pressure_strings']]
    pks = [(k, rid, x['round'], x['round_timer'], P(x['attacker']), P(x['defender']), x['move'], x['startup'], x['distance'], x['result'], x['reward'],
            x['follow'], x['next_move'], x.get('cls')) for x in r['pokes']]
    abl = [(k, rid, x['round'], x['round_timer'], P(x['defender']), P(x['attacker']), x['move'], x['wiki_adv'], x['measured_adv'], x['attacker_continued'],
            x['adv_sign'], x['action'], x['action_move'], x['frames_until'], x['result'], x.get('recovery'), x.get('throw_inv'),
            x.get('next_contact'), x.get('gap')) for x in r['after_block']]
    m = {}
    for s in ('p1', 'p2'):
        nm = r['side_name'][s]
        m[pid[s]] = T.metrics(r['oki_strings'], r['after_block'], nm, r['pressure_strings'], r['pokes'], r.get('wake_ups'))
    return k, rid, (oks, abl, prs, pks), m, None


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
    per_set, done = {}, 0
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for k, rid, rows, m, err in ex.map(game_rows, jobs, chunksize=4):
            if rows is None:
                print('skip', rid, err); miss += 1; continue
            oks, abl, prs, pks = rows
            con.execute('DELETE FROM oki_strings WHERE replay_id=?', (rid,)); con.execute('DELETE FROM after_block WHERE replay_id=?', (rid,)); con.execute('DELETE FROM pressure_strings WHERE replay_id=?', (rid,)); con.execute('DELETE FROM pokes WHERE replay_id=?', (rid,))
            con.executemany(f'INSERT INTO oki_strings ({OKI_COLS}) VALUES (' + ','.join('?' * 22) + ')', oks)
            con.executemany(f'INSERT INTO after_block ({AFTER_BLOCK_COLS}) VALUES (' + ','.join('?' * 19) + ')', abl)
            con.executemany(f'INSERT INTO pressure_strings ({STRING_COLS}) VALUES (' + ','.join('?' * 20) + ')', prs)
            con.executemany(f'INSERT INTO pokes ({POKE_COLS}) VALUES (' + ','.join('?' * 14) + ')', pks)
            for p, mm in m.items():
                for key, v in mm.items():
                    con.execute('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', (k, rid, p, charof.get((rid, p)), key, v))
                agg = per_set.setdefault(k, {}).setdefault(p, {})
                for key, v in mm.items(): agg[key] = agg.get(key, 0) + v
            done += 1
            if done % 200 == 0: con.commit(); print(f'{done}/{len(jobs)}', flush=True)
    for k, pm in per_set.items():
        for p, mm in pm.items():
            con.execute(f"DELETE FROM set_stats WHERE set_key=? AND player_id=? AND metric IN ({','.join('?' * len(T.KEYS))})", (k, p, *T.KEYS))
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, p, key, mm.get(key, 0)) for key in T.KEYS])
    con.commit()
    print(f'{done} games recomputed, {len(per_set)} sets, {miss} without a capture or skipped')


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'turns_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, int(a[a.index('--workers') + 1]) if '--workers' in a else None)
