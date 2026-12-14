"""Backfill combo_routes.stun (2026-12-02) for sets ingested before the analyzer stored it.

stun = the victim was stunned (dizzy) when the combo started: the capture's dizzy flag (piyo_now_flag, recorded since
2026-12-02) in the 5 frames up to the first hit, or, in older captures, the victim in the dizzy loop (action 353, after
the 293 / 294 guard break) just before it. Reads each
capture and finds the first hit as the first frame in the combo's round-timer second where the victim is in hitstun.

usage: stun_backfill.py DB [--all]   (default: only rows where stun IS NULL)
"""
import collections as C, gzip, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_db as D, paths


def load(path):
    op = gzip.open if path.endswith('.gz') else open
    with op(path, 'rt', encoding='utf-8') as f:
        return json.load(f)


STUN_ACTIONS = {353}   # the dizzy loop every character shows after a stun (after 293 / 294, the guard break), seen 2026-12-02


def stun_at(fr, k0, v):   # same test as shared_core_analyze.stun_at
    win = [fr[j][v] for j in range(max(0, k0 - 5), k0 + 1) if fr[j]['round'] == fr[k0]['round']]
    if any('dizzy' in p for p in win):
        return int(any(p.get('dizzy') for p in win))
    return int(any(p.get('action_id') in STUN_ACTIONS for p in win[:-1]))


def main():
    db = sys.argv[1]
    con = D.connect(db)   # adds the column on older databases
    where = '' if '--all' in sys.argv else 'WHERE r.stun IS NULL'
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
        sec = C.defaultdict(list)   # (round, round_timer) -> frame indexes
        for k, f in enumerate(fr): sec[(f['round'] + 1, f['round_timer'])].append(k)
        for hit_id, _, rnd, t, att, p1, _ in xs:
            v = 'p2' if att == p1 else 'p1'
            idx = sec.get((rnd, t))
            if not idx: n['unmatched'] += 1; continue
            k0 = next((k for k in idx if (fr[k][v].get('hitstun') or 0) > 0), idx[0])
            s = stun_at(fr, k0, v)
            con.execute('UPDATE combo_routes SET stun=? WHERE hit_id=?', (s, hit_id))
            n['stun' if s else 'none'] += 1
        con.commit(); n['games'] += 1
        if i % 300 == 0: print(f'{i}/{len(by)}', dict(n), flush=True)
    con.close()
    print('stun backfill:', dict(n))


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'stun_backfill')   # Rule 8: back up before writing (2026-12-13)
    main()
