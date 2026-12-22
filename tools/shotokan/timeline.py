"""Game-state timeline (T-36; shog approved 2026-12-16; design in work\\proposals\\game-state-timeline.md).

One `round_states` row = one moment in one round: both players' state (shotokan/gamestate.py state_at, the same definitions
of health, white health, Drive, burnout, super, wall distance and cornered as burnout_events and install_activations), the
round timer, the capture frame and what happened there. It is the data layer under a round win-chance model (proposal
section 5); nothing is scored here and no registry metric comes from it (a state table, not a stat).

shog's scope (2026-12-16): "lets start with events, but also timeline sampled when the round timer is under 40 seconds."
So the rows are the events below, plus a fixed tick every TICK frames of live play once the round timer is under
TICK_UNDER. Since T-12 step 2 (shog 2026-12-19, Q2) TICK_UNDER is 100: a tick every second of the whole round, so the
win-chance line (shotokan/winchance.py) is smooth and its training sample doesn't follow where the events cluster.

  trigger         frame (capture list index -> its 'i')       side            detail / value
  round_start     first live frame of the round (fight_st 4)  -               - / -
  combo_end       the attacker's combo counter (capture        the attacker    'N hits' / combo damage
                  combo_count) drops to 0: the victim
                  recovered or was knocked down. One per
                  combo, single hits included; a combo still
                  running when the round ends (the kill) has
                  no combo_end, the round_end row stands for it
  knockdown       the knockdown hit: the first frame of the    the downed      GETUP / DOWN (the down state) / -
                  hit or held run with no hitstun left before   player
                  the down state (GETUP / DOWN, as
                  safejump.py); a throw: the frame it holds
  wakeup          first frame out of the down state            the player      getup / down / frames in the
                  (reversal.py's wake-up frame)                 waking up       down state
  burnout_start   the capture's burnout flag sets (live play)  the player      - / -
  burnout_end     the flag clears (live play; a burnout that   the player      - / frames burnt out
                  lasts to the round's end has no end row)
  super           the player enters the SUPER state            the player      the super's name / super gauge spent
  drive_impact    a Drive drop on a Drive Impact               the player      Drive Impact / Drive spent (10,000 a bar)
  drive_spend     a Drive drop of SPEND_MIN+ on the player's   the player      Drive Rush / OD / Drive Reversal / Super Jump /
                  own move (not while hit or blocking, except                   Drive spent. Drive Parry is left out (a held
                  a Drive Reversal); burnout._drive_cat names                   drain, not a spend decision)
                  the kind
  neutral_reset   after an exchange (a hit, blockstun or a     -               - / -
                  knockdown), the frame both players have been
                  free on the ground for NEUTRAL_HOLD frames
                  and are NEUTRAL_DIST+ units apart
  tick            every TICK live frames while the round       -               - / -
                  timer is under TICK_UNDER (the whole round)
  round_end       first frame after live play ends (KO,        -               ko / time / - / -
                  time) or the round's last captured frame

Each row also carries the score before the round (p1_rounds / p2_rounds, from the capture's round_results by side, the
life rule without them: burnout.round_winners) and the round's winner side, so the model needs no name matching.
Distances stay in capture units (squares = units / 2).

  facts_from_capture(path, loaded=None)   one game's rows (tuples in COLS order minus set_key / replay_id), no database
  store(con, set_key, extra_dirs, facts)  the ingest step 'timeline': round_states rows for the set
  backfill(db, only, workers)             every set from its captures (cli.py timeline backfill; backs up first)
  show(con, set_key, game, rnd)           one round's rows, for a review
  size(con)                               rows, rows per round, per trigger, and the table's size on disk

  py tools\\cli.py timeline backfill [--set KEY] [--workers N] | show SET_KEY [--game G] [--round R] [--trigger T] | size
"""
import collections as C
import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from . import gamestate as G

TICK = 60               # frames of live play between fixed ticks (1 s)
TICK_UNDER = 100        # ticks while the round timer is under this: 100 = the whole round (T-12, shog 2026-12-19; was 40 from 2026-12-16)
NEUTRAL_DIST = 2.0      # units (1 square) apart for a neutral reset (round start is 3.0 units; the proposal's 2 squares rarely happens)
NEUTRAL_HOLD = 15       # frames both players stay free before a neutral reset (longer than any string's gap)
SPEND_MIN = 2500        # Drive drop (a quarter bar) that counts as a spend; a raw Drive Rush off a parry drops 5,000
GROUND_Y = 0.05         # posY at or below this is on the ground (safejump.GROUND_Y)
LIVE = G.LIVE

DOWN_ST = {'DOWN', 'GETUP'}       # knocked down (safejump.KD_ST). Not UKEMI: both players run it after a throw tech (HOLD > UKEMI
                                  # 43 frames, checked 2026-12-16); not SLEEP: the KO pose, outside live play
HELD_ST = {'DAMAGE', 'HOLD'}                                 # being hit or thrown (T-163: NOKI left out, it is the back dash
                                                             # BAS_DASH_B, never hitstun; as wakeup.py, driveimpact.py)
FREE_ST = {'STD', 'STAND', 'SIT', 'SITD', 'WALK', 'DUCK_WALK', 'FOOTWORK', 'DASH', 'KDASH', 'DEF', 'STAND_TURN', 'SIT_TURN'}
SPEND_KINDS = ('Drive Rush', 'OD', 'Drive Reversal', 'Super Jump')
TRIGGERS = ('round_start', 'combo_end', 'knockdown', 'wakeup', 'burnout_start', 'burnout_end', 'super', 'drive_impact',
            'drive_spend', 'neutral_reset', 'tick', 'round_end')
_ORDER = {t: n for n, t in enumerate(TRIGGERS)}

SIDE_COLS = ('hp', 'hp_max', 'hp_white', 'drive', 'burnout', 'super', 'x', 'wall', 'cornered', 'dizzy')
ROW_COLS = (('round', 'frame', 'round_timer', 'trigger', 'side', 'detail', 'value') +
            tuple(f'p1_{c}' for c in SIDE_COLS) + tuple(f'p2_{c}' for c in SIDE_COLS) +
            ('dist', 'p1_rounds', 'p2_rounds', 'winner'))
COLS = ('set_key', 'replay_id') + ROW_COLS


def facts_from_capture(path, loaded=None):
    """One game's capture -> [row tuple in ROW_COLS order], sorted by frame. loaded: (d, char, names) when already labelled."""
    import shared_core_analyze as A
    from .burnout import _drive_cat, round_winners
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr, info = d['frames'], d.get('info') or {}
    if not fr: return []
    n_ = len(fr)
    raw = lambda s, k: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    lab = lambda s, k: A.pretty(raw(s, k), char[s]) if raw(s, k) else ''
    st = lambda s, k: fr[k][s].get('act_st_name')
    live = lambda k: fr[k].get('fight_st') == LIVE
    maxhp = G.max_hp(fr)
    winners = round_winners(fr, info)
    ev = []                                                    # (frame index, trigger, side, detail, value)

    def free(s, k):
        p = fr[k][s]
        return (st(s, k) in FREE_ST and not (p.get('hitstun') or 0) and not (p.get('blockstun') or 0)
                and (p.get('posY') or 0) <= GROUND_Y)

    rnd = None
    for k in range(n_):
        f = fr[k]
        if f.get('round') != rnd:                              # a new round
            if rnd is not None and started and not ended:
                ev.append((k - 1, 'round_end', None, None, None))
            rnd, r0 = f.get('round'), k
            started = ended = exchange = False
            nlive, tick0, calm = 0, None, 0
            down_from = {'p1': None, 'p2': None}
            burn_from = {'p1': None, 'p2': None}
        if not live(k):
            if started and not ended:
                p1, p2 = f['p1'].get('hp') or 0, f['p2'].get('hp') or 0
                t = f.get('round_timer')
                ev.append((k, 'round_end', None, 'ko' if p1 <= 0 or p2 <= 0 else 'time' if t is not None and t <= 0 else None, None))
                ended = True
            continue
        if ended:
            continue
        if not started:
            ev.append((k, 'round_start', None, None, None)); started = True
        nlive += 1
        t = f.get('round_timer')
        if t is not None and t < TICK_UNDER:
            if tick0 is None: tick0 = nlive
            if (nlive - tick0) % TICK == 0:
                ev.append((k, 'tick', None, None, None))
        prev_ok = k > r0 and live(k - 1)
        for s in ('p1', 'p2'):
            a = f[s]
            if (a.get('hitstun') or 0) or (a.get('blockstun') or 0) or st(s, k) in HELD_ST or st(s, k) in DOWN_ST:
                exchange = True
            if not prev_ok:
                if st(s, k) in DOWN_ST and down_from[s] is None: down_from[s] = k
                if a.get('burnout') and burn_from[s] is None: burn_from[s] = k
                continue
            pa = fr[k - 1][s]
            # combo end: the attacker's counter drops to 0
            cc0, cc1 = pa.get('combo_count') or 0, a.get('combo_count') or 0
            if cc0 > 0 and cc1 == 0:
                ev.append((k, 'combo_end', s, f"{cc0} hit{'s' if cc0 != 1 else ''}", max(pa.get('combo_damage') or 0, a.get('combo_damage') or 0)))
            # knockdown / wake-up
            s0, s1 = st(s, k - 1), st(s, k)
            if s1 in DOWN_ST and s0 not in DOWN_ST:
                j = k
                while j - 1 > r0 and st(s, j - 1) in HELD_ST and not (fr[j - 1][s].get('hitstun') or 0):
                    j -= 1
                ev.append((j, 'knockdown', s, s1, None)); down_from[s] = k
            elif s0 in DOWN_ST and s1 not in DOWN_ST:
                ev.append((k, 'wakeup', s, s0.lower(), k - down_from[s] if down_from[s] is not None else None)); down_from[s] = None
            # burnout
            b0, b1 = bool(pa.get('burnout')), bool(a.get('burnout'))
            if b1 and not b0:
                ev.append((k, 'burnout_start', s, None, None)); burn_from[s] = k
            elif b0 and not b1:
                ev.append((k, 'burnout_end', s, None, k - burn_from[s] if burn_from[s] is not None else None)); burn_from[s] = None
            # super
            if s1 == 'SUPER' and s0 != 'SUPER':
                sup0 = pa.get('super') or 0
                low = min((fr[x][s].get('super') or 0) for x in range(k, min(n_, k + 20)) if fr[x].get('round') == rnd)
                ev.append((k, 'super', s, lab(s, k) or None, max(0, sup0 - low)))
            # Drive spent on the player's own move
            dd = (pa.get('drive') or 0) - (a.get('drive') or 0)
            if dd >= SPEND_MIN:
                kind = _drive_cat(lab(s, k), raw(s, k), dd, s1)
                hit_or_block = s1 in HELD_ST or s1 == 'DEF' or (a.get('hitstun') or 0) or (a.get('blockstun') or 0)
                if kind == 'Drive Impact' and not hit_or_block:
                    ev.append((k, 'drive_impact', s, 'Drive Impact', dd))
                elif kind in SPEND_KINDS and (kind == 'Drive Reversal' or not hit_or_block):
                    ev.append((k, 'drive_spend', s, kind, dd))
        # neutral reset: both free, apart, after an exchange
        if exchange and free('p1', k) and free('p2', k) and \
                abs((f['p1'].get('posX') or 0) - (f['p2'].get('posX') or 0)) >= NEUTRAL_DIST:
            ev.append((k, 'neutral_reset', None, None, None)); exchange = False
    if rnd is not None and started and not ended:
        ev.append((n_ - 1, 'round_end', None, None, None))

    # one row per (frame, trigger, side); rows in frame order
    seen, rows = set(), []
    score = {}
    for k, trig, side, detail, value in sorted(ev, key=lambda e: (e[0], _ORDER[e[1]], e[2] or '')):
        if (k, trig, side) in seen: continue
        seen.add((k, trig, side))
        gs = G.state_at(fr, k, maxhp)
        r = gs['round']
        if r not in score:
            before = [winners.get(x) for x in range(1, r)]
            score[r] = (before.count('p1'), before.count('p2'))
        row = [r, gs['frame'], gs['timer'], trig, side, detail, int(value) if value is not None else None]
        for s in ('p1', 'p2'):
            p = gs[s]
            row += [p['hp'], p['hp_max'], p['hp_white'], p['drive'], p['burnout'], p['super'], p['x'], p['wall'], p['cornered'], p['dizzy']]
        row += [gs['dist'], score[r][0], score[r][1], winners.get(r)]
        rows.append(tuple(row))
    return rows


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file FROM games WHERE set_key = ? ORDER BY game_no', (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def _write(con, set_key, per_game):
    con.execute('DELETE FROM round_states WHERE set_key = ?', (set_key,))
    q = f"INSERT INTO round_states ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})"
    n = 0
    for rid, rows in per_game.items():
        con.executemany(q, [(set_key, rid) + r for r in rows]); n += len(rows)
    return n


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: read the set's captures, write its round_states rows. Returns the number of rows."""
    per_game = {}
    for rid, cap in _set_games(con, set_key):
        if facts is not None and rid in facts:
            per_game[rid] = facts[rid]; continue
        path = _capture_path(rid, cap, extra_dirs)
        if path:
            per_game[rid] = facts_from_capture(path)
    return _write(con, set_key, per_game)


# ---------------------------------------------------------------- backfill (every set, from the captures)

def _job(args):
    sk, rid, path = args
    try:
        return sk, rid, facts_from_capture(path), None
    except Exception as e:
        return sk, rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill round_states for every set (or one) from the captures, without a re-ingest. Back up first.
    Sets are written as their games come back (jobs are in set order), so memory stays one set deep."""
    import sqlite3, time
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    t0 = time.time()
    con = sqlite3.connect(db); con.execute('PRAGMA foreign_keys = ON'); STORE.ensure(con, db)
    q = 'SELECT set_key, replay_id, capture_file FROM games' + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no'
    jobs, miss = [], 0
    for sk, rid, cap in con.execute(q, (only,) if only else ()).fetchall():
        p = _capture_path(rid, cap)
        if p: jobs.append((sk, rid, p))
        else: miss += 1
    n_sets = rows = done = ok = 0
    cur, buf = None, {}

    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)

    def flush():
        nonlocal n_sets, rows
        if cur is not None and buf:
            rows += _write(con, cur, buf); n_sets += 1
            if n_sets % 200 == 0: con.commit()
            _chunk(con)

    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for sk, rid, r, err in ex.map(_job, jobs, chunksize=4):
            done += 1
            if sk != cur:
                flush(); cur, buf = sk, {}
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1
            else:
                buf[rid] = r; ok += 1
            if not quiet and done % 500 == 0: print(f'{done}/{len(jobs)} captures read', flush=True)
    flush()
    con.commit(); con.close()
    return dict(sets=n_sets, games=ok, rows=rows, skipped=miss, secs=round(time.time() - t0, 1))


# ---------------------------------------------------------------- reading it back

def _rows(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join(COLS)} FROM round_states {where} ORDER BY replay_id, frame", args)
    return [dict(zip(COLS, r)) for r in cur]


def show(con, set_key, game=None, rnd=None, trigger=None):
    """Text: one set's timeline (or one game / round), with the round timer as @T and distances in squares."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    games = con.execute('SELECT replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no', (sk,)).fetchall()
    names = dict(con.execute('SELECT player_id, name FROM players'))
    L = []
    for rid, gno, p1, p2, c1, c2 in games:
        if game and gno != game: continue
        who = {'p1': f'{names.get(p1)} ({c1})', 'p2': f'{names.get(p2)} ({c2})'}
        rows = [r for r in _rows(con, 'WHERE set_key = ? AND replay_id = ?', (sk, rid))
                if (rnd is None or r['round'] == rnd) and (trigger is None or r['trigger'] == trigger)]
        L.append(f'G{gno} {rid}: p1 {who["p1"]} vs p2 {who["p2"]}, {len(rows)} rows')
        for r in rows:
            def side(s):
                return (f"{100 * r[s + '_hp'] / max(1, r[s + '_hp_max']):.0f}%" + (f"+{r[s + '_hp_white']}w" if r[s + '_hp_white'] else '') +
                        f" D{r[s + '_drive'] / 10000:.1f}{' BO' if r[s + '_burnout'] else ''} S{r[s + '_super'] / 10000:.1f}"
                        f" wall {r[s + '_wall'] / 2:.1f}sq{' CORNER' if r[s + '_cornered'] else ''}")
            what = r['trigger'] + (f" {who[r['side']].split(' (')[0]}" if r['side'] else '') + (f" {r['detail']}" if r['detail'] else '') + \
                (f" ({r['value']})" if r['value'] is not None else '')
            L.append(f"  G{gno} R{r['round']} @{r['round_timer']} f{r['frame']}  {what:<44} | p1 {side('p1')} | p2 {side('p2')} | {r['dist'] / 2:.1f}sq"
                     f" | score {r['p1_rounds']}-{r['p2_rounds']}, round to {r['winner'] or '-'}")
    return '\n'.join(L) or f'{sk}: no rows'


def size(con):
    """Rows, rounds covered, rows per round and per trigger, and the table + index size (dbstat when SQLite has it)."""
    n = con.execute('SELECT COUNT(*) FROM round_states').fetchone()[0]
    rounds = con.execute('SELECT COUNT(*) FROM (SELECT DISTINCT replay_id, round FROM round_states)').fetchone()[0]
    games = con.execute('SELECT COUNT(DISTINCT replay_id) FROM round_states').fetchone()[0]
    L = [f'round_states: {n:,} rows, {games:,} games, {rounds:,} rounds, {n / max(1, rounds):.1f} rows per round']
    for t, c in con.execute('SELECT trigger, COUNT(*) FROM round_states GROUP BY trigger ORDER BY COUNT(*) DESC'):
        L.append(f'  {t:<14} {c:>9,}  {c / max(1, rounds):6.2f} per round')
    try:
        b = dict(con.execute("SELECT name, SUM(pgsize) FROM dbstat WHERE name IN ('round_states', 'ix_round_states_set') GROUP BY name"))
        L.append(f"  on disk: table {b.get('round_states', 0) / 1e6:.1f} MB, index {b.get('ix_round_states_set', 0) / 1e6:.1f} MB "
                 f"({(sum(b.values())) / max(1, n):.0f} bytes a row)")
    except Exception:
        L.append('  on disk: dbstat not available in this SQLite build')
    return '\n'.join(L)
