"""Backfill combo_routes (2026-11-30; 2026-12-01: also stocks_before and "(Homura)" route steps for Mai) for sets ingested before the analyzer wrote combo routes.

For each game with a capture, re-runs the analyzer and matches its combo rows to the game's hits rows by
(round, round timer, attacker, damage, starter); writes one combo_routes row per matched hit. Resumable: games already
done are listed in the log file.

usage: combo_routes_backfill.py DB LOG.json [--set SET_KEY ...] [--limit N]
"""
import json, os, sqlite3, sys, collections as C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, shared_core_db as D, paths


def main():
    db, logp = sys.argv[1], sys.argv[2]
    only = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--set']
    limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
    con = D.connect(db)   # creates combo_routes if missing
    done = json.load(open(logp)) if os.path.exists(logp) else {}
    name = {r[0]: r[1] for r in con.execute('SELECT player_id, name FROM players')}
    q = 'SELECT set_key, replay_id, game_no, capture_file FROM games' + (f" WHERE set_key IN ({','.join('?' * len(only))})" if only else '') + ' ORDER BY set_key, game_no'
    games = con.execute(q, only).fetchall()
    n = C.Counter(); ran = 0
    for sk, rid, gno, cf in games:
        key = f'{sk}|{rid}'
        if key in done: continue
        if limit is not None and ran >= limit: break
        path = paths.find_capture(cf or rid)
        if not path: done[key] = 'no capture'; n['no capture'] += 1; continue
        try: res = A.analyze(path, gno, '')
        except Exception as ex: done[key] = f'error {ex}'; n['error'] += 1; continue
        ran += 1
        hits = con.execute('SELECT hit_id, round, round_timer, attacker_id, attacker_char, damage, starter FROM hits WHERE set_key=? AND replay_id=?', (sk, rid)).fetchall()
        pool = C.defaultdict(list)
        for h in hits: pool[(h[1], h[2], name.get(h[3]), h[5], h[6])].append(h)
        m = 0
        for r in res['rows']:
            cand = pool.get((r['round'], r['round_timer'], r['attacker'], r['damage'], r['starter']))
            if not cand or r.get('route') is None: continue
            h = cand.pop(0)
            con.execute('INSERT OR REPLACE INTO combo_routes VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        (h[0], sk, rid, h[3], h[4], r['route'], r.get('drive_before'), r.get('super_before'), r.get('victim_hp_before'),
                         r.get('victim_hp_after'), r.get('killed'), r.get('corner_dist_start'), r.get('dist_start'), r.get('stocks_before'),
                         r.get('attacker_hp_before'), r.get('back_dist_start'), r.get('back_dist_end'), r.get('carry'), r.get('side_switch'), r.get('install'), r.get('stun')))
            m += 1
        con.commit()
        done[key] = f'{m}/{len(hits)}'; n['matched'] += m; n['hits'] += len(hits)
        json.dump(done, open(logp, 'w'))
        print(key, done[key], flush=True)
    print('DONE', dict(n))


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'combo_routes_backfill')   # Rule 8: back up before writing (2026-12-13)
    main()
