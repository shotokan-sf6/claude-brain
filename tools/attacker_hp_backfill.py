"""Backfill combo_routes.attacker_hp_before (2026-12-01) for sets ingested before the analyzer stored it.

The lethal check (lethal_check.py) only offers Critical Art routes when the attacker was at 25% life or less before the
combo, so only combos started with 3 super bars need it. For each game with such a combo and no attacker_hp_before, the
analyzer is re-run on the capture and its combo rows are matched to the stored hits by (round, round timer, attacker,
damage, starter), as in combo_routes_backfill.py. Then re-run lethal_check.py on the touched sets.

usage: attacker_hp_backfill.py DB [--set SET_KEY ...]
"""
import os, sys, collections as C
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, shared_core_db as D, paths


def main():
    db = sys.argv[1]
    only = [sys.argv[i + 1] for i, a in enumerate(sys.argv) if a == '--set']
    con = D.connect(db)   # adds the column on older databases
    name = {r[0]: r[1] for r in con.execute('SELECT player_id, name FROM players')}
    q = '''SELECT DISTINCT g.set_key, g.replay_id, g.game_no, g.capture_file FROM games g JOIN combo_routes r ON r.replay_id = g.replay_id
           WHERE r.super_before >= 3 AND r.attacker_hp_before IS NULL''' + (f" AND g.set_key IN ({','.join('?' * len(only))})" if only else '')
    games = con.execute(q, only).fetchall()
    n = C.Counter(); sets = set()
    for sk, rid, gno, cf in games:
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
            if not cand or r.get('attacker_hp_before') is None: continue
            con.execute('UPDATE combo_routes SET attacker_hp_before=? WHERE hit_id=?', (r['attacker_hp_before'], cand.pop(0)))
            n['filled'] += 1
        con.commit(); sets.add(sk); n['games'] += 1
    con.close()
    print('attacker hp backfill:', dict(n), f'{len(sets)} sets')
    open(os.path.join(os.path.dirname(os.path.abspath(db)), 'attacker_hp_sets.txt'), 'w', newline='\n').write('\n'.join(sorted(sets)))


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'attacker_hp_backfill')   # Rule 8: back up before writing (2026-12-13)
    main()
