"""Capture-based extras stored in sf6.db (2026-12-03), so the site and its MCP server can use them without the captures.

    python tools/capture_extras.py DB [--sets KEY ...] [--all] [--old-super-labels] [--force] [--limit N] [--replays DIR]
    py tools\\cli.py extras (--sets KEY ... | --all | --old-super-labels) [--force] [--limit N]   (the same, backs up first)

Per game (each capture is read once):
- press_outcomes: every decision press (full_review_decision_presses.py's records from shared_core_analyze.analyze):
  situation (ctx), move, what the opponent was doing, distance, the first outcome within about 70 frames and its net damage
  (a throw or command grab: the damage that lands later in the grab, T-149).
- fireball_rushes: every raw Drive Rush, and whether it came behind a fireball (full_review_fireball_drive_rush.scan_game,
  30-frame window): fireball state, contact, follow-up, mixup, damage dealt / taken, Drive spent, round won.
capture_extras_done records each processed game, the VERSION and the label signature of its two characters
(shared_core_analyze.label_signature, T-140); games already done at this version with the same labels are skipped, so
it is incremental, and a relabel of a character's moves redoes that character's games at the next ingest, re-analysis
or `extras --all` (a NULL signature, games done before T-140, counts as stale). Runs for the ingested set at every
ingest (shared_core_db.py); --all backfills every game whose
capture is on disk (slow: it re-analyses each capture). --force redoes games already done at this VERSION (2026-12-17: after
a naming change, such as T-78's super names, that didn't bump VERSION; since T-140 a change to the label tables is caught
by the signature); --old-super-labels picks the games whose
press_outcomes / fireball_rushes still carry the pre-T-78 super labels ('Super LV', 'Super Lv', 'Super 0') and implies
--force. Back up sf6.db first; no -journal is left on success."""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
import argparse, datetime, os, sqlite3, sys, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A, paths
import full_review_fireball_drive_rush as FDR

VERSION = 3   # 2: decision-press outcome window skips super flash frames (SA3 read as whiffs), 2026-12-08
#           3: throws and command grabs carry their damage (it lands after the grab), a grabbed presser reads got throw (T-149, 2026-12-20)
# A label change needs no bump (labels_of below); bump VERSION for a change to what the extras measure or to the naming code.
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


def labels_of(c1, c2):
    """The game's label signature: both characters' shared_core_analyze.label_signature (T-140)."""
    return f'{A.label_signature(c1)},{A.label_signature(c2)}'


def pending(con, set_keys=None, everything=False, force=False, replay_ids=None):
    """The games rows to (re)do: not done, done at another VERSION, or done with another label signature (a relabel of
    either character since; NULL before T-140), all of them with force; replay_ids: only these games."""
    done = {r: (v, lab) for r, v, lab in con.execute('select replay_id, version, labels from capture_extras_done')}
    q = 'select set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char, capture_file from games'
    args = []
    if set_keys and not everything:
        q += f" where set_key in ({','.join('?' * len(set_keys))})"; args = list(set_keys)
    return [g for g in con.execute(q, args).fetchall()
            if (force or done.get(g[1]) != (VERSION, labels_of(g[5], g[6]))) and (replay_ids is None or g[1] in replay_ids)]


KEEP = ('side', 'round', 'round_timer', 'ctx', 'move', 'opp', 'dist', 'outcome', 'damage')   # what press_outcomes keeps of a decision press


def facts_from_capture(path, game_no, info):
    """One game's extras without the database (T-245, capturefacts.py): {chars, decisions, rushes}; rushes' player_id is the
    side. chars: the characters they were read with; process() uses them only when sf6.db has the same."""
    chars = (info.get('p1_char'), info.get('p2_char'))
    d = A.analyze(path, game_no, info.get('p1_name') or '')
    rows, _ = FDR.scan_game(A.load_capture(path), {'p1': ('p1', chars[0]), 'p2': ('p2', chars[1])})
    return dict(chars=chars, decisions=[{k: x[k] for k in KEEP if k in x} for x in d['decisions']], rushes=rows)


def process(db, set_keys=None, everything=False, limit=None, replays=None, quiet=False, force=False, replay_ids=None, facts=None):
    """facts: {replay_id: facts_from_capture} read beforehand; a game without them is read here. force: redo games already done at this VERSION and labels; replay_ids: only these games (with force, e.g. old_super_games())."""
    con = sqlite3.connect(db); STORE.ensure(con)
    names = dict(con.execute('select player_id, name from players'))
    games = pending(con, set_keys, everything, force, replay_ids)
    if limit: games = games[:limit]
    n = skipped = 0
    for sk, rid, gn, p1, p2, c1, c2, cf in games:
        f = (facts or {}).get(rid)
        if f and tuple(f['chars']) == (c1, c2):
            d, rows = f, [dict(r, player_id={'p1': p1, 'p2': p2}[r['player_id']]) for r in f['rushes']]
        else:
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
        con.execute('insert or replace into capture_extras_done (replay_id, version, presses, rushes, done_at, labels) values (?,?,?,?,?,?)',
                    (rid, VERSION, len(d['decisions']), len(rows), datetime.datetime.now().isoformat(timespec='seconds'), labels_of(c1, c2)))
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
