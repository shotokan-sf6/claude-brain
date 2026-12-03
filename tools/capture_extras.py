"""Capture-based extras stored in sf6.db (2026-12-03), so the site and its MCP server can use them without the captures.

    python tools/capture_extras.py DB [--sets KEY ...] [--all] [--limit N] [--replays DIR]

Per game (each capture is read once):
- press_outcomes: every decision press (full_review_decision_presses.py's records from shared_core_analyze.analyze):
  situation (ctx), move, what the opponent was doing, distance, the first outcome within about 70 frames and its net damage.
- fireball_rushes: every raw Drive Rush, and whether it came behind a fireball (full_review_fireball_drive_rush.scan_game,
  30-frame window): fireball state, contact, follow-up, mixup, damage dealt / taken, Drive spent, round won.
capture_extras_done records each processed game and the VERSION; games already done at this version are skipped, so
it is incremental. Runs for the ingested set at every ingest (shared_core_db.py); --all backfills every game whose
capture is on disk (slow: it re-analyses each capture). Back up sf6.db first; no -journal is left on success."""
import argparse, datetime, os, sqlite3, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, paths
import full_review_fireball_drive_rush as FDR

VERSION = 1
SCHEMA = """
CREATE TABLE IF NOT EXISTS press_outcomes (set_key TEXT, replay_id TEXT, player_id INTEGER, character TEXT, round INTEGER, round_timer INTEGER,
  ctx TEXT, move TEXT, opp TEXT, dist REAL, outcome TEXT, damage INTEGER);
CREATE INDEX IF NOT EXISTS press_outcomes_pk ON press_outcomes (player_id, set_key);
CREATE INDEX IF NOT EXISTS press_outcomes_rid ON press_outcomes (replay_id);
CREATE TABLE IF NOT EXISTS fireball_rushes (set_key TEXT, replay_id TEXT, player_id INTEGER, character TEXT, kind TEXT, round INTEGER, round_timer INTEGER,
  fireball TEXT, od INTEGER, state TEXT, follow TEXT, follow_move TEXT, contact TEXT, guard TEXT, mix TEXT, mix_move TEXT, mix_result TEXT,
  dealt INTEGER, taken INTEGER, net INTEGER, first TEXT, drive_bars REAL, won_round INTEGER);
CREATE INDEX IF NOT EXISTS fireball_rushes_pk ON fireball_rushes (player_id, set_key);
CREATE INDEX IF NOT EXISTS fireball_rushes_rid ON fireball_rushes (replay_id);
CREATE TABLE IF NOT EXISTS capture_extras_done (replay_id TEXT PRIMARY KEY, version INTEGER, presses INTEGER, rushes INTEGER, done_at TEXT);
"""
FDR.ARGS = types.SimpleNamespace(window=30)   # scan_game reads its window from the module's ARGS


def process(db, set_keys=None, everything=False, limit=None, replays=None, quiet=False):
    con = sqlite3.connect(db); con.executescript(SCHEMA)
    done = {r: v for r, v in con.execute('select replay_id, version from capture_extras_done')}
    names = dict(con.execute('select player_id, name from players'))
    q = 'select set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char, capture_file from games'
    args = []
    if set_keys and not everything:
        q += f" where set_key in ({','.join('?' * len(set_keys))})"; args = list(set_keys)
    games = [g for g in con.execute(q, args).fetchall() if done.get(g[1]) != VERSION]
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
        con.executemany('insert into press_outcomes values (?,?,?,?,?,?,?,?,?,?,?,?)',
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
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('db'); ap.add_argument('--sets', nargs='*'); ap.add_argument('--all', action='store_true')
    ap.add_argument('--limit', type=int); ap.add_argument('--replays')
    a = ap.parse_args()
    if not a.all and not a.sets: ap.error('pass --sets KEY ... or --all')
    n, sk, tot = process(a.db, a.sets, a.all, a.limit, a.replays)
    print(f'capture extras: {n} games processed, {sk} skipped (no capture or error), {tot} pending at start')
