"""Backfill combo_routes.install (2026-12-02) for sets ingested before the analyzer stored it.

install = the attacker's level 2 install / mode was running at the first hit: the capture's per-player `buff` (the game's
style_timer, e.g. 1500 frames for Guile's Solid Puncher or Blanka's and Yasmine's level 2, 600 for Juri's Feng Shui Engine)
was above 0. Reads each capture directly and matches the combo by round (hits.round = frame round + 1), round timer and the
attacker's side; the install lasts many seconds, so the round timer's one-second steps are enough.

usage: install_backfill.py DB [--all]   (default: only rows where install IS NULL)
"""
import collections as C, gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_db as D, paths


def load(path):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt', encoding='utf-8') as f:
        return json.load(f)


def main():
    db = sys.argv[1]
    con = D.connect(db)   # adds the column on older databases
    where = '' if '--all' in sys.argv else 'WHERE r.install IS NULL'
    rows = con.execute(f'''SELECT r.hit_id, r.replay_id, h.round, h.round_timer, h.attacker_id, g.p1_player_id, g.capture_file
                           FROM combo_routes r JOIN hits h USING (hit_id) JOIN games g ON g.replay_id = r.replay_id {where}''').fetchall()
    by = C.defaultdict(list)
    for r in rows: by[(r[1], r[6])].append(r)
    n = C.Counter()
    for i, ((rid, cf), xs) in enumerate(by.items(), 1):
        path = paths.find_capture(cf or rid)
        if not path: n['no capture'] += 1; continue
        try: fr = load(path)['frames']
        except Exception as ex: print('error', rid, ex); n['error'] += 1; continue
        on = C.defaultdict(bool)   # (round, round_timer, side) -> install running
        for f in fr:
            for side in ('p1', 'p2'):
                if (f[side].get('buff') or 0) > 0: on[(f['round'] + 1, f['round_timer'], side)] = True
        for hit_id, _, rnd, t, att, p1, _ in xs:
            v = int(on[(rnd, t, 'p1' if att == p1 else 'p2')])
            con.execute('UPDATE combo_routes SET install=? WHERE hit_id=?', (v, hit_id))
            n['install' if v else 'none'] += 1
        con.commit(); n['games'] += 1
        if i % 200 == 0: print(f'{i}/{len(by)}', dict(n), flush=True)
    con.close()
    print('install backfill:', dict(n))


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'install_backfill')   # Rule 8: back up before writing (2026-12-13)
    main()
