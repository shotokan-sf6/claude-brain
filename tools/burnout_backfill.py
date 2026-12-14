"""Backfill burnouts that were still running when a capture ended (2026-11-30).

Before 2026-11-30 the analyzer recorded a burnout only when it ended, so a burnout still going when the game's last round
ended was never counted. For each game in sf6.db this re-reads the capture, finds a burnout that started in live play and
lasts to the end, and applies the analyzer's lethal rule (a burnout spent on a combo that kills isn't counted):
  - adds the missing events row ('burnout' or 'lethal burnout');
  - for a counted burnout, adds 1 to resources.burnouts for that round, game_stats 'burnouts' and set_stats 'burnouts'.
Rows already present (same game, round, timer, player and a burnout type) are left alone, so it's safe to run again.

--relabel re-judges every 'burnout' already in the database with the current lethal rule (2026-11-30: a super's cinematic
holds the victim in HOLD and can run past 6 s, so combos ending in a super that killed were counted as burnouts) and turns
lethal ones into 'lethal burnout', taking 1 off resources.burnouts, game_stats and set_stats.

usage: burnout_backfill.py DB [--dry] [--relabel]
"""
import collections as C, gzip, json, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import paths

LIVE = 4


def open_burnouts(fr, side):
    """[(start_index, lethal)] for a burnout that starts in live play and is still on at the last frame."""
    if not fr or not fr[-1][side].get('burnout'): return []
    n = len(fr) - 1
    while n > 0 and fr[n - 1][side].get('burnout'): n -= 1
    if fr[n].get('fight_st') != LIVE: return []
    return [(n, is_lethal(fr, side, n))]


def is_lethal(fr, side, n):
    """Same rule as shared_core_analyze.lethal_burnout (2026-11-30 version): the opponent stays in hitstun or a super's hold
    from the burnout until their life hits 0, in the same round, within 15 s."""
    o = 'p2' if side == 'p1' else 'p1'
    busy = ('DAMAGE', 'HOLD')
    if not any(fr[j][o].get('act_st_name') in busy for j in range(n, min(len(fr), n + 10))): return False
    for j in range(n, min(len(fr), n + 900)):
        if fr[j]['round'] != fr[n]['round']: return False
        if fr[j][o]['hp'] <= 0: return True
        if j > n + 10 and fr[j][o].get('act_st_name') not in busy and fr[j][o]['hp'] > 0: return False
    return False


def relabel(con, dry):
    """Re-judge every counted burnout with the current lethal rule."""
    n = C.Counter()
    evs = con.execute("SELECT e.event_id, e.set_key, e.replay_id, e.round, e.round_timer, e.player_id, g.p1_player_id, g.capture_file FROM events e "
                      "JOIN games g ON g.replay_id = e.replay_id AND g.set_key = e.set_key WHERE e.type = 'burnout'").fetchall()
    cache = {}
    for eid, sk, rid, rnd, timer, pid, p1, cf in evs:
        if rid not in cache:
            path = paths.find_capture(cf or rid)
            try: cache = {rid: json.load((gzip.open if path.endswith('.gz') else open)(path, 'rt', encoding='utf-8'))['frames']} if path else {rid: None}
            except Exception: cache = {rid: None}
        fr = cache[rid]
        if not fr: n['no capture'] += 1; continue
        side = 'p1' if p1 == pid else 'p2'
        start = next((k for k in range(1, len(fr)) if fr[k]['round'] + 1 == rnd and fr[k].get('round_timer') == timer
                      and fr[k][side].get('burnout') and not fr[k - 1][side].get('burnout')), None)
        if start is None: n['start not found'] += 1; continue
        if not is_lethal(fr, side, start): n['still a burnout'] += 1; continue
        n['now lethal'] += 1
        if dry: continue
        con.execute("UPDATE events SET type='lethal burnout', note=COALESCE(note,'') || ' (spent for a combo that killed; not counted as a burnout) [relabel 2026-11-30]' WHERE event_id=?", (eid,))
        con.execute('UPDATE resources SET burnouts = MAX(0, COALESCE(burnouts, 0) - 1) WHERE replay_id=? AND round=? AND player_id=?', (rid, rnd, pid))
        con.execute("UPDATE game_stats SET value = MAX(0, value - 1) WHERE replay_id=? AND player_id=? AND metric='burnouts'", (rid, pid))
        con.execute("UPDATE set_stats SET value = MAX(0, value - 1) WHERE set_key=? AND player_id=? AND metric='burnouts'", (sk, pid))
    if not dry: con.commit()
    print(('relabel would: ' if dry else 'relabel: ') + ', '.join(f'{k} {v}' for k, v in n.items()))


def bump(con, sql_sel, sql_upd, sql_ins, key_sel, key_ins):
    if con.execute(sql_sel, key_sel).fetchone(): con.execute(sql_upd, key_sel)
    else: con.execute(sql_ins, key_ins)


def main():
    db = sys.argv[1]; dry = '--dry' in sys.argv
    con = sqlite3.connect(db)
    if '--relabel' in sys.argv:
        relabel(con, dry); return
    games = con.execute('SELECT set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char, capture_file FROM games').fetchall()
    n = C.Counter()
    for sk, rid, p1, p2, c1, c2, cf in games:
        path = paths.find_capture(cf or rid)
        if not path: n['no capture'] += 1; continue
        try:
            cap = json.load((gzip.open if path.endswith('.gz') else open)(path, 'rt', encoding='utf-8'))
        except Exception:
            n['unreadable'] += 1; continue
        fr = cap['frames']
        for side, pid, ch in (('p1', p1, c1), ('p2', p2, c2)):
            for k, lethal in open_burnouts(fr, side):
                rnd, timer = fr[k]['round'] + 1, fr[k].get('round_timer')
                if con.execute("SELECT 1 FROM events WHERE replay_id=? AND round=? AND round_timer=? AND player_id=? AND type IN ('burnout','lethal burnout')",
                               (rid, rnd, timer, pid)).fetchone():
                    n['already there'] += 1; continue
                typ = 'lethal burnout' if lethal else 'burnout'
                note = f"{(fr[-1]['i'] - fr[k]['i']) / 60:.1f}s, to the end of the game" + (' (spent for a combo that killed; not counted as a burnout)' if lethal else '') + ' [backfill 2026-11-30]'
                n[typ] += 1
                if dry: continue
                con.execute('INSERT INTO events (set_key, replay_id, round, round_timer, player_id, type, note) VALUES (?,?,?,?,?,?,?)', (sk, rid, rnd, timer, pid, typ, note))
                if lethal: continue
                con.execute('UPDATE resources SET burnouts = COALESCE(burnouts, 0) + 1 WHERE replay_id=? AND round=? AND player_id=?', (rid, rnd, pid))
                bump(con, "SELECT 1 FROM game_stats WHERE replay_id=? AND player_id=? AND metric='burnouts'",
                     "UPDATE game_stats SET value = value + 1 WHERE replay_id=? AND player_id=? AND metric='burnouts'",
                     'INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)',
                     (rid, pid), (sk, rid, pid, ch, 'burnouts', 1))
                bump(con, "SELECT 1 FROM set_stats WHERE set_key=? AND player_id=? AND metric='burnouts'",
                     "UPDATE set_stats SET value = value + 1 WHERE set_key=? AND player_id=? AND metric='burnouts'",
                     'INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)',
                     (sk, pid), (sk, pid, 'burnouts', 1))
    if not dry: con.commit()
    print(('would add ' if dry else 'added ') + ', '.join(f'{k} {v}' for k, v in n.items()))


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'burnout_backfill')   # Rule 8: back up before writing (2026-12-13)
    main()
