"""Backfill combo_routes.back_dist_start / back_dist_end / carry (2026-12-01) for sets ingested before the analyzer stored them.

back_dist_* is the victim's distance to the wall behind them (away from the attacker) at the first hit and at the end of the
combo; carry = start - end; side_switch = the players swapped sides. The older corner_dist columns measure to the nearest wall, so a combo that switched sides
read as negative carry. For each game with combos missing carry, the analyzer is re-run on the capture and its combo
rows are matched to the stored hits by (round, round timer, attacker, damage, starter), as in combo_routes_backfill.py.

usage: carry_backfill.py DB [--set SET_KEY ...]
"""
import os, sys, collections as C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, shared_core_db as D, paths


def main():
    db = sys.argv[1]
    only = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--set']
    con = D.connect(db)   # adds the columns on older databases
    name = {r[0]: r[1] for r in con.execute('SELECT player_id, name FROM players')}
    q = '''SELECT DISTINCT g.set_key, g.replay_id, g.game_no, g.capture_file FROM games g JOIN combo_routes r ON r.replay_id = g.replay_id AND r.set_key = g.set_key
           WHERE r.carry IS NULL OR r.side_switch IS NULL''' + (f" AND g.set_key IN ({','.join('?' * len(only))})" if only else '')
    games = con.execute(q, only).fetchall()
    n = C.Counter()
    for i, (sk, rid, gno, cf) in enumerate(games, 1):
        path = paths.find_capture(cf or rid)
        if not path: n['no capture'] += 1; continue
        try: res = A.analyze(path, gno, '')
        except Exception as ex: print('error', rid, ex); n['error'] += 1; continue
        hits = con.execute('''SELECT h.hit_id, h.round, h.round_timer, h.attacker_id, h.damage, h.starter FROM hits h
                              JOIN combo_routes r USING (hit_id) WHERE h.set_key=? AND h.replay_id=?''', (sk, rid)).fetchall()
        pool = C.defaultdict(list)
        for h in hits: pool[(h[1], h[2], name.get(h[3]), h[4], h[5])].append(h[0])
        for r in res['rows']:
            cand = pool.get((r['round'], r['round_timer'], r['attacker'], r['damage'], r['starter']))
            if not cand or r.get('carry') is None: continue
            con.execute('UPDATE combo_routes SET back_dist_start=?, back_dist_end=?, carry=?, side_switch=? WHERE hit_id=?',
                        (r['back_dist_start'], r['back_dist_end'], r['carry'], r.get('side_switch'), cand.pop(0)))
            n['filled'] += 1
        con.commit(); n['games'] += 1
        if i % 50 == 0: print(f'{i}/{len(games)}', dict(n), flush=True)
    con.close()
    print('carry backfill:', dict(n))


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'carry_backfill')   # Rule 8: back up before writing (2026-12-13)
    main()
