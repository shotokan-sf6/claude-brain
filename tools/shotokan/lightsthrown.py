r"""Lights thrown on wake-up / after blocking (T-160, approved 2026-12-20; grill Q3 / Q4).

From press_outcomes (decision presses; capture_extras, the ingest's `extras` step): the player's light (LIGHTS: 5LP, 2LP,
5LK, 2LK) pressed on wake-up or after blocking (CTXS) whose first outcome was being grabbed ('got throw'; T-149 reads a
grabbed presser that way). Drive Parry and Drive Rush grabs are left out (grill Q3):
  - the opponent parrying or Drive Rushing on the frame the light started (press_outcomes.opp 'parrying' / 'rushing/dashing');
  - likely ones: a Drive Rush (events: raw / pressure / combo / whiff drive rush) or a Drive Parry (parries) of the opponent's
    in the same round, in the same second as the press or the one before (round timer t .. t + DR_SECONDS; the timer counts
    down). The press rows carry no frame link to the throw, so this is by the second. On the 2026-12-20 database 281 of the
    823 lights thrown this way came within a second of the opponent's Drive Rush, which the opp column never shows (on the
    press frame the rush was already a throw), and 154 within a second of their Drive Parry.

  rows(con, set_key=None)   -> the lights thrown, Drive Rush / Parry grabs left out (dicts: set_key, replay_id, game_no,
                               player_id, opp_id, character, round, round_timer, ctx, move, opp); every set when set_key is None
  keep(rows, marks)         -> the exclusion rule on candidate rows and the opponent's marks {(replay_id, round, player_id, round_timer)}
  store(con, set_key)       -> set_stats / game_stats lights_thrown for every player of the set, 0 when none (the ingest step `lightsthrown`)
  fill_all(con)             -> the same for every set in one pass (the T-159 / T-160 migration's backfill)
Registry (INTERNAL): lights_thrown (Defense, per round). The Quick reads habit (quick_review_reads.lights_thrown_habit) reads rows().
"""
import collections as C

LIGHTS = ('5LP', '2LP', '5LK', '2LK', '5LP (1+ drink)')   # the last: Jamie's 5LP with drinks (T-219)
CTXS = ('wake-up', 'after blocking')
OPP_OUT = ('parrying', 'rushing/dashing')   # press_outcomes.opp on the press frame
DR_SECONDS = 1                              # an opponent's Drive Rush / Drive Parry this many seconds before the press, or in its second
KEY = 'lights_thrown'

_ph = lambda n: ','.join('?' * n)
CAND_SQL = ("SELECT p.set_key, p.replay_id, g.game_no, p.player_id, "
            "CASE WHEN g.p1_player_id = p.player_id THEN g.p2_player_id ELSE g.p1_player_id END, "
            "p.character, p.round, p.round_timer, p.ctx, p.move, p.opp "
            "FROM press_outcomes p JOIN games g ON g.replay_id = p.replay_id "
            f"WHERE p.outcome = 'got throw' AND p.ctx IN ({_ph(len(CTXS))}) AND p.move IN ({_ph(len(LIGHTS))})")
COLS = ('set_key', 'replay_id', 'game_no', 'player_id', 'opp_id', 'character', 'round', 'round_timer', 'ctx', 'move', 'opp')
MARK_SQL = ("SELECT replay_id, round, player_id, round_timer FROM events WHERE type LIKE '%drive rush%'{w} "
            "UNION SELECT replay_id, round, player_id, round_timer FROM parries{w2}")


def _games(con, set_key):
    return con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ?', (set_key,)).fetchall()


def marks(con, set_key=None):
    """{(replay_id, round, player_id, round_timer)} of every Drive Rush and Drive Parry (of the set, or all)."""
    if set_key:
        q = MARK_SQL.format(w=' AND set_key = ?', w2=' WHERE set_key = ?'); a = (set_key, set_key)
    else:
        q = MARK_SQL.format(w='', w2=''); a = ()
    return {tuple(r) for r in con.execute(q, a)}


def keep(rows, mk):
    """The rows that are not (likely) a Drive Rush or Drive Parry grab: the opponent wasn't parrying or Drive Rushing when the
    light started, and has no Drive Rush / Drive Parry mark in the same round at round timer t .. t + DR_SECONDS."""
    out = []
    for r in rows:
        if r['opp'] in OPP_OUT: continue
        t = r['round_timer']
        if t is not None and any((r['replay_id'], r['round'], r['opp_id'], t + d) in mk for d in range(DR_SECONDS + 1)): continue
        out.append(r)
    return out


def rows(con, set_key=None):
    """The lights thrown on wake-up / after blocking (keep's rule applied), in played order."""
    if set_key:
        rids = [g[0] for g in _games(con, set_key)]
        if not rids: return []
        q, a = CAND_SQL + f' AND p.replay_id IN ({_ph(len(rids))})', (*CTXS, *LIGHTS, *rids)   # by replay_id: press_outcomes has no set_key index
    else:
        q, a = CAND_SQL, (*CTXS, *LIGHTS)
    cand = [dict(zip(COLS, r)) for r in con.execute(q, a)]
    out = keep(cand, marks(con, set_key) if cand else set())
    return sorted(out, key=lambda r: (r['set_key'] or '', r['game_no'] or 0, r['round'] or 0, -(r['round_timer'] or 0)))


def _write(con, games, found):
    """games: [(set_key, replay_id, p1, p2, c1, c2)]; found: the kept rows. INSERT OR REPLACE for every player of every game."""
    per = C.Counter((r['replay_id'], r['player_id']) for r in found)
    srow, grow = C.Counter(), []
    for sk, rid, p1, p2, c1, c2 in games:
        for p, ch in ((p1, c1), (p2, c2)):
            if p is None: continue
            n = per.get((rid, p), 0)
            srow[(sk, p)] += n; grow.append((sk, rid, p, ch, KEY, n))
    con.executemany('INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', [(sk, p, KEY, n) for (sk, p), n in srow.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)', grow)
    return {p: n for (sk, p), n in srow.items()}


def store(con, set_key):
    """The ingest step `lightsthrown`: {player_id: lights thrown} for the set, written to set_stats / game_stats."""
    return _write(con, [(set_key, *g) for g in _games(con, set_key)], rows(con, set_key))


def fill_all(con):
    """Every set in one pass (press_outcomes scanned once). Returns (sets, lights thrown)."""
    games = con.execute('SELECT set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key IS NOT NULL').fetchall()
    found = rows(con)
    _write(con, games, found)
    return len({g[0] for g in games}), len(found)
