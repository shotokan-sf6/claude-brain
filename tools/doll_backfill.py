"""Fill Blanka-chan doll setups (doll_setups, shared_core_doll.py) for sets already in sf6.db, straight from their captures,
plus their set_stats / game_stats totals (shared_core_doll.doll_metrics). Only games with a Blanka are read; nothing else
in a set changes.

  python doll_backfill.py DB [--set KEY]

Players are matched to the capture by side (games.p1_player_id / p2_player_id), so renamed players still line up.
"""
import os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, shared_core_doll as DL, shared_core_db as D, paths

KEYS = ('dolls', 'doll_oki', 'doll_oki_hit', 'doll_oki_blocked', 'doll_oki_got_hit', 'doll_oki_net', 'doll_thunder')


def game_rows(path):
    d = A.load_capture(path); info = d['info']
    rid = info.get('replay_id') or os.path.basename(path).split('.')[0]
    return DL.dolls(d['frames'], d.get('move_names', {}), {'p1': 'p1', 'p2': 'p2'}, {'p1': 'p2', 'p2': 'p1'}, A.mname, rid, d.get('projectiles'))


def backfill(db, only=None):
    con = sqlite3.connect(db)
    D.STORE.ensure(con)   # schema: shotokan/store/schema.sql
    q = ("SELECT g.set_key, g.replay_id, g.capture_file, g.p1_player_id, g.p2_player_id, g.p1_char, g.p2_char FROM games g JOIN sets s USING (set_key) "
         "WHERE (g.p1_char = 'Blanka' OR g.p2_char = 'Blanka')" + (' AND g.set_key = ?' if only else '') + ' ORDER BY g.set_key, g.game_no')
    games = con.execute(q, (only,) if only else ()).fetchall()
    per_set, done, miss, n = {}, 0, 0, 0
    for k, rid, cap, p1, p2, c1, c2 in games:
        path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid)
        if not path: miss += 1; continue
        try:
            rows = game_rows(path)
        except Exception as e:
            print('skip', rid, type(e).__name__, e); miss += 1; continue
        pid = {'p1': p1, 'p2': p2}; char = {p1: c1, p2: c2}
        con.execute('DELETE FROM doll_setups WHERE replay_id=?', (rid,))
        con.executemany('INSERT INTO doll_setups VALUES (' + ','.join('?' * 17) + ')', [(k, rid, x['round'], x['round_timer'], pid[x['owner']], pid[x['opponent']], x['placed_on'], x['trigger'],
                        x['end'], x['opp_wake'], x['owner_next'], x['result'], x['damage'], x['damage_taken'], x['frames'], x.get('strength'), x['actions']) for x in rows])
        for side in ('p1', 'p2'):
            m = dict.fromkeys(KEYS, 0); m.update(DL.doll_metrics(rows, side))
            if not m['dolls'] and char.get(pid[side]) != 'Blanka': continue
            con.execute('DELETE FROM game_stats WHERE set_key=? AND replay_id=? AND player_id=? AND metric IN (%s)' % ','.join('?' * len(KEYS)), (k, rid, pid[side], *KEYS))
            con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(k, rid, pid[side], char.get(pid[side]), a, b) for a, b in m.items()])
        for x in rows: x['owner'] = pid[x['owner']]
        s = per_set.setdefault(k, ([], set())); s[0].extend(rows); s[1].update(p for p in (p1, p2) if char.get(p) == 'Blanka')
        done += 1; n += len(rows)
        if done % 50 == 0: con.commit(); print(done, 'games')
    for k, (rows, pids) in per_set.items():
        for p in pids:
            m = dict.fromkeys(KEYS, 0); m.update(DL.doll_metrics(rows, p))
            con.execute('DELETE FROM set_stats WHERE set_key=? AND player_id=? AND metric IN (%s)' % ','.join('?' * len(KEYS)), (k, p, *KEYS))
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, p, a, b) for a, b in m.items()])
    con.commit(); con.close()
    print(f'doll backfill: {done} games with a Blanka, {miss} without a capture, {len(per_set)} sets, {n} dolls')


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'doll_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None)
