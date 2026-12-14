"""Fill the damage lens ("Walked in", "Counter-hit at mid range", ...) on hits taken by the opponent, for sets already in
sf6.db. Until 2026-11-28 the analyzer only kept lenses on hits the focus player took; it now keeps them for both.
This re-runs the analyzer's hit step on each game's capture, copies the lens onto the matching stored hit (same game,
round, timer, attacker side and damage) where it's missing, then rebuilds every player's damage-taken shares
(taken_share / taken_dmg / taken_situation_share) in set_stats and game_stats from the stored hits. Nothing else changes.

  python lens_backfill.py DB [--set KEY] [--overwrite]

--overwrite (2026-12-01): re-read every game in scope and replace lenses that changed (e.g. the new 'Neutral skip'),
not only fill missing ones.
--from LENS (2026-12-04): with --overwrite, only replace hits whose stored lens is LENS (e.g. --from "Walked in" for the
walking-direction split), so nothing else changes.
"""
import collections as C, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, paths

PREFIXES = ('taken_share: ', 'taken_dmg: ', 'taken_situation_share: ')


def taken_metrics(hits):
    """{metric: value} for one player's hits taken: shares and raw damage by lens, shares by situation (as shared_core_db)."""
    taken = sum(h[1] for h in hits); lens = C.Counter(); sit = C.Counter()
    for lz, dmg, s in hits:
        lens[lz or 'Unclear / super'] += dmg; sit[s] += dmg
    m = {}
    for k, v in lens.items(): m['taken_share: ' + k] = round(v / taken, 4) if taken else 0
    for k, v in lens.items(): m['taken_dmg: ' + k] = v
    for k, v in sit.items(): m['taken_situation_share: ' + k] = round(v / taken, 4) if taken else 0
    return m


def backfill(db, only=None, overwrite=False, src=None):
    con = sqlite3.connect(db)
    q = ('SELECT g.set_key, g.replay_id, g.game_no, g.capture_file, g.p1_player_id, g.p2_player_id FROM games g JOIN sets s USING (set_key)'
         + (' WHERE g.set_key = ?' if only else '') + ' ORDER BY g.set_key, g.game_no')
    games = con.execute(q, (only,) if only else ()).fetchall()
    done = miss = filled = 0; sets = set()
    for k, rid, gno, cap, p1, p2 in games:
        if not overwrite and not con.execute('SELECT 1 FROM hits WHERE replay_id=? AND lens IS NULL', (rid,)).fetchone():
            sets.add(k); continue
        path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid)
        if not path: miss += 1; continue
        try:
            res = A.analyze(path, gno, None)
        except Exception as e:
            print('skip', rid, type(e).__name__, e); miss += 1; continue
        pid = {res['side_name']['p1']: p1, res['side_name']['p2']: p2}
        for h in res['rows']:
            if not h.get('lens'): continue
            if src:
                cur = con.execute('UPDATE hits SET lens=? WHERE replay_id=? AND round=? AND round_timer=? AND attacker_id=? AND damage=? AND lens = ?',
                                  (h['lens'], rid, h['round'], h['round_timer'], pid.get(h['attacker']), h['damage'], src))
            else:
                cur = con.execute('UPDATE hits SET lens=? WHERE replay_id=? AND round=? AND round_timer=? AND attacker_id=? AND damage=? AND '
                                  + ('(lens IS NULL OR lens != ?)' if overwrite else 'lens IS NULL'),
                                  (h['lens'], rid, h['round'], h['round_timer'], pid.get(h['attacker']), h['damage']) + ((h['lens'],) if overwrite else ()))
            filled += cur.rowcount
            if overwrite and not src and h.get('hit_kind') == 'throw':   # command grabs now count as throws (2026-12-01)
                con.execute("UPDATE hits SET hit_kind='throw' WHERE replay_id=? AND round=? AND round_timer=? AND attacker_id=? AND damage=? AND hit_kind != 'throw'",
                            (rid, h['round'], h['round_timer'], pid.get(h['attacker']), h['damage']))
        sets.add(k); done += 1
        if done % 50 == 0: con.commit(); print(done, 'games,', filled, 'hits filled')
    # rebuild damage-taken shares for every player in the touched sets, per set and per game, from the stored hits
    for k in sets:
        players = [r[0] for r in con.execute('SELECT DISTINCT victim_id FROM hits WHERE set_key=?', (k,))]
        for p in players:
            hs = con.execute('SELECT replay_id, lens, damage, situation FROM hits WHERE set_key=? AND victim_id=?', (k, p)).fetchall()
            m = taken_metrics([(lz, d, s) for _, lz, d, s in hs])
            con.execute("DELETE FROM set_stats WHERE set_key=? AND player_id=? AND (" + " OR ".join("metric LIKE ?" for _ in PREFIXES) + ")", (k, p, *[x + '%' for x in PREFIXES]))
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(k, p, a, b) for a, b in m.items()])
            for rid in {h[0] for h in hs}:
                ch = (con.execute('SELECT character FROM game_stats WHERE replay_id=? AND player_id=? LIMIT 1', (rid, p)).fetchone() or [None])[0]
                if ch is None:
                    g = con.execute('SELECT p1_player_id, p1_char, p2_char FROM games WHERE replay_id=?', (rid,)).fetchone()
                    ch = g and (g[1] if g[0] == p else g[2])
                gm = taken_metrics([(lz, d, s) for r_, lz, d, s in hs if r_ == rid])
                con.execute("DELETE FROM game_stats WHERE replay_id=? AND player_id=? AND (" + " OR ".join("metric LIKE ?" for _ in PREFIXES) + ")", (rid, p, *[x + '%' for x in PREFIXES]))
                con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(k, rid, p, ch, a, b) for a, b in gm.items()])
        # throws landed, recounted from the stored hits (command grabs became throws on 2026-12-01)
        for p in [r[0] for r in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key=?', (k,))]:
            n = con.execute("SELECT count(*) FROM hits WHERE set_key=? AND attacker_id=? AND hit_kind='throw'", (k, p)).fetchone()[0]
            con.execute("UPDATE set_stats SET value=? WHERE set_key=? AND player_id=? AND metric='throws'", (n, k, p))
            for (rid,) in con.execute('SELECT DISTINCT replay_id FROM game_stats WHERE set_key=? AND player_id=?', (k, p)).fetchall():
                g = con.execute("SELECT count(*) FROM hits WHERE replay_id=? AND attacker_id=? AND hit_kind='throw'", (rid, p)).fetchone()[0]
                con.execute("UPDATE game_stats SET value=? WHERE replay_id=? AND player_id=? AND metric='throws'", (g, rid, p))
    con.commit()
    left = con.execute('SELECT count(*) FROM hits WHERE lens IS NULL').fetchone()[0]
    con.close()
    print(f'lens backfill: {done} games re-read, {miss} without a capture, {filled} hits filled, {len(sets)} sets rebuilt; {left} hits still without a lens')


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'lens_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, '--overwrite' in a, a[a.index('--from') + 1] if '--from' in a else None)
