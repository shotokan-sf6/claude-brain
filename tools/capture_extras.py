"""Capture-based extras stored in sf6.db (2026-12-03), so the site and its MCP server can use them without the captures.

    python tools/capture_extras.py DB [--sets KEY ...] [--all] [--old-super-labels] [--force] [--limit N] [--replays DIR]
    py tools\\cli.py extras (--sets KEY ... | --all | --old-super-labels) [--force] [--limit N]   (the same, backs up first)

Per game (each capture is read once):
- press_outcomes: every decision press (full_review_decision_presses.py's records from shared_core_analyze.analyze):
  situation (ctx), move, what the opponent was doing, distance, the first outcome within about 70 frames and its net damage.
- fireball_rushes: every raw Drive Rush, and whether it came behind a fireball (full_review_fireball_drive_rush.scan_game,
  30-frame window): fireball state, contact, follow-up, mixup, damage dealt / taken, Drive spent, round won.
capture_extras_done records each processed game and the VERSION; games already done at this version are skipped, so
it is incremental. Runs for the ingested set at every ingest (shared_core_db.py); --all backfills every game whose
capture is on disk (slow: it re-analyses each capture). --force redoes games already done at this VERSION (2026-12-17: after
a naming change, such as T-78's super names, that didn't bump VERSION); --old-super-labels picks the games whose
press_outcomes / fireball_rushes still carry the pre-T-78 super labels ('Super LV', 'Super Lv', 'Super 0') and implies
--force. Back up sf6.db first; no -journal is left on success."""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
import argparse, datetime, os, sqlite3, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, paths
import full_review_fireball_drive_rush as FDR

VERSION = 2   # 2: decision-press outcome window skips super flash frames (SA3 read as whiffs), 2026-12-08
# Tables: shotokan/store/schema.sql (2026-12-10). STORE.ensure(con) creates them.
FDR.ARGS = types.SimpleNamespace(window=30)   # scan_game reads its window from the module's ARGS


OLD_SUPER = ('Super LV%', 'Super Lv%', 'Super 0%')   # labels before T-78's super names (2026-12-17)


def old_super_games(con):
    """Replay ids whose press_outcomes or fireball_rushes rows still carry a pre-T-78 super label."""
    out = set()
    for tb, cols in (('press_outcomes', ('move', 'opp')), ('fireball_rushes', ('follow_move', 'mix_move'))):
        w = ' OR '.join(f'{c} LIKE ?' for c in cols for _ in OLD_SUPER)
        out |= {r[0] for r in con.execute(f'select distinct replay_id from {tb} where {w}', [p for _ in cols for p in OLD_SUPER])}
    return out


def process(db, set_keys=None, everything=False, limit=None, replays=None, quiet=False, force=False, replay_ids=None):
    """force: redo games already done at this VERSION; replay_ids: only these games (with force, e.g. old_super_games())."""
    con = sqlite3.connect(db); STORE.ensure(con)
    done = {r: v for r, v in con.execute('select replay_id, version from capture_extras_done')}
    names = dict(con.execute('select player_id, name from players'))
    q = 'select set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char, capture_file from games'
    args = []
    if set_keys and not everything:
        q += f" where set_key in ({','.join('?' * len(set_keys))})"; args = list(set_keys)
    games = [g for g in con.execute(q, args).fetchall() if (force or done.get(g[1]) != VERSION) and (replay_ids is None or g[1] in replay_ids)]
    if limit: games = games[:limit]
    n = skipped = 0
    for sk, rid, gn, p1, p2, c1, c2, cf in games:
        path = paths.find_capture(cf or rid, extra=(replays,)) or paths.find_capture(rid, extra=(replays,))
        if not path: skipped += 1; continue
        try:
            d = A.analyze(path, gn or 1, names.get(p1) or '')
            cap = A.load_capture(path)
            rows, _ = FDR.scan_game(cap, {'p1': (p1, c1), 'p2': (p2, c2)})
        except Exception as e:
            if not quiet: print('skipped', rid, repr(e)[:160], file=sys.stderr)
            skipped += 1; continue
        pid = {'p1': p1, 'p2': p2}; ch = {'p1': c1, 'p2': c2}
        con.execute('delete from press_outcomes where replay_id=?', (rid,)); con.execute('delete from fireball_rushes where replay_id=?', (rid,))
        con.executemany('insert into press_outcomes (set_key, replay_id, player_id, character, round, round_timer, ctx, move, opp, dist, outcome, damage) '
                        'values (?,?,?,?,?,?,?,?,?,?,?,?)',   # by name: the install column is the install step's (2026-12-16)
                        [(sk, rid, pid[x['side']], ch[x['side']], x['round'], x['round_timer'], x['ctx'], x['move'], x.get('opp'), x.get('dist'), x['outcome'], x['damage'])
                         for x in d['decisions']])
        con.executemany('insert into fireball_rushes values (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                        [(sk, rid, r['player_id'], r['char'], r['kind'], r['round'], r['timer'], r['fireball'], int(r['od']), r['state'], r['follow'], r['follow_move'],
                          r['contact'], r['guard'], r['mix'], r['mix_move'], r['mix_result'], r['dealt'], r['taken'], r['net'], r['first'], r['drive_bars'],
                          None if r['won_round'] is None else int(r['won_round'])) for r in rows])
        con.execute('insert or replace into capture_extras_done values (?,?,?,?,?)',
                    (rid, VERSION, len(d['decisions']), len(rows), datetime.datetime.now().isoformat(timespec='seconds')))
        n += 1
        if n % 20 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(games)} games', flush=True)
    con.commit(); con.close()
    return n, skipped, len(games)


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'capture_extras')   # Rule 8: back up before writing (2026-12-13)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('db'); ap.add_argument('--sets', nargs='*'); ap.add_argument('--all', action='store_true')
    ap.add_argument('--old-super-labels', action='store_true'); ap.add_argument('--force', action='store_true')
    ap.add_argument('--limit', type=int); ap.add_argument('--replays')
    a = ap.parse_args()
    if not a.all and not a.sets and not a.old_super_labels: ap.error('pass --sets KEY ..., --all or --old-super-labels')
    rids = None
    if a.old_super_labels:
        _c = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True); rids = old_super_games(_c); _c.close(); a.force = True
    n, sk, tot = process(a.db, a.sets, a.all or (a.old_super_labels and not a.sets), a.limit, a.replays, force=a.force, replay_ids=rids)
    print(f'capture extras: {n} games processed, {sk} skipped (no capture or error), {tot} pending at start')
