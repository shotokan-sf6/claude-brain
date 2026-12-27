"""Tick-throw economy (shog approved 2026-12-15; design in work\\proposals\\tick-throw-economy.md).

A Structure and Conditioning pair (sf6-coach-shog Theory #2): a throw right after the player's own blocked button at +1 or
worse loses to a jab (sf6-coach-shog "Throw timing against jabs"), but getting jabbed now and then may teach the opponent to
press after a blocked light, which frame traps and delayed buttons then catch. Reads the set's pressure_strings /
oki_strings, after_block, hits and events rows (no capture, no table of its own) and writes per-player counters into
set_stats (tt_*); the rates are registry metrics in shotokan/metrics.py (group Offense). Set-level only: the harvest needs
the whole set, so nothing goes into game_stats.

  plant     tick throws: the player's throw recorded as the next row of their string right after their own blocked button
            (any button) at block advantage +1 or worse (measured from the capture, else the wiki's; a measured value below
            -10 is a mismeasure and the wiki's is used). How it went: landed (a throw hit by the player in the window),
            teched (the string's result 'teched': held, no throw hit, since 2026-12-15; or a throw tech event by the opponent
            there and no hit), got hit, whiffed (and whether it was whiff punished),
            unclear. A throw after a press that ended the string (a minus medium / heavy, the third light) has no row and
            isn't seen, as in the focus items.
  harvest   in the same set, before vs after the player's first tick throw:
            - the opponent's press rate after the player's blocked lights at +1 or worse (after_block: the opponent left
              blockstun, the player didn't chain or cancel; press = a strike, not a throw tech, parry or jump)
            - the player's frame traps and delayed (gapped) buttons right after their own blocked light at +1 or worse
              (string rows of kind 'frame trap' / 'gapped' after such a light): hit, got hit, exchange value.
              'Gapped' mixes deliberate delays with sloppy gaps; the data can't tell them apart.
            Sets without a tick throw by the player give the control: the same counts for the first vs second half of the
            set's strings (how much the numbers drift over a set anyway).
  exchange  the value of a press counts the whole exchange the data sees: the press and the rest of its string (net damage;
            a landed throw's damage from its hits row (the string's 'throw' result is a landed throw since 2026-12-15); a whiff
            the opponent whiff punished as minus that punish) plus, when the string ended in a hit, the next oki string if it
            starts within OKI_FOLLOW seconds (the knockdown's oki, for whoever got it). Timing is the round timer (whole
            seconds), so the split before / after the first tick throw is to the second.
  headline  tick-throw economy per set = the tick throws' own exchange value + harvest uplift, where uplift = (exchange value
            per trap / delayed press after the first tick throw - before it) x the presses after; 0 when either side has no
            press in the set (most sets: the samples are small). Registry: tick_throw_economy = tt_econ / tt_n (per tick throw).

  turns     throw share of turns (2026-12-16, the throw-aversion report; shotokan-coaching): per opportunity, so a player with
            more knockdowns doesn't look like a heavier thrower. A turn is an opponent wake-up (wake_ups, the player
            attacking, pressed on or not) or one of the player's pressure strings. Throw turns: wake-ups whose oki choice
            was a throw (wake_ups.choice 'throw') with a normal throw as the first real press of the oki string, plus
            pressure strings with a normal throw ('Throw attempt') on any press. Command grabs are counted apart (ts_cg_*:
            a wake-up whose first real press was a landed command grab, a pressure string with a landed command grab and
            no normal throw); a whiffed command grab has no common name and isn't seen. Counters ts_wk, ts_wk_throw,
            ts_wk_cg, ts_prs, ts_prs_throw, ts_prs_cg, ts_turns, ts_throw_turns, ts_cg_turns, and for the landed share of
            connected throws ts_thr_landed (normal throws landed, hits starter 'Throw') and ts_thr_connected (+ the
            opponent's throw techs, set_stats throw_techs). Written for both players of every set (0 = none, not unknown).

  compute(con, set_key)   -> {player_id: {counter: value}}
  turn_share(con, set_key) -> {player_id: {ts_* counter: value}} (part of compute)
  show(con, set_key)      -> text: the set's tick throws and trap / delayed presses with their exchange values
  store(con, set_key)     -> writes set_stats (replaces this module's counters for the set); the ingest step 'tickthrow'
  backfill(db, only=None) -> every set from the database (cli.py tickthrow backfill; backs up first)

  py tools\\cli.py tickthrow backfill [--set KEY] | show SET_KEY [--player NAME]
"""
import bisect, collections as C, re

LIGHT = re.compile(r'^[25]?L[PK]( \(1\+ drink\))?$')   # as shared_core_turns.LIGHT
TICK_MAX_ADV = 1                      # a throw at +1 or worse loses to a jab (sf6-coach-shog, shog 2026-12-15)
MISMEASURE = -10                      # a measured block advantage below this is a mismeasure (as focus.oki_after_combo)
TRAP_KINDS = ('frame trap', 'gapped')
NOT_PRESS = ('approach', 'frame kill')
OKI_FOLLOW = 6                        # seconds: the next oki string after a hit counts as that exchange's oki
THROW_WINDOW = 5                      # seconds after a string's start in which its throw's hit / tech / whiff punish is looked up
WHIFFED = ('Whiff punished', 'Whiffed throw punished', 'Throw tech punished')   # the punished throw's lens (its own since 2026-12-26)
TABLES = (('pressure_strings', 'p'), ('oki_strings', 'o'))

KEYS = ('tt_lights', 'tt_light_throws', 'tt_n', 'tt_landed', 'tt_got_hit', 'tt_teched', 'tt_whiffed', 'tt_value') + \
       tuple(f'tt_{ph}_{w}_{s}' for ph in ('pre', 'post') for w, stats in (('opp', ('n', 'press')), ('trap', ('n', 'hit', 'got_hit', 'value')))
             for s in stats) + ('tt_uplift', 'tt_econ') + \
       tuple(f'tt_{ph}_{w}_{s}' for ph in ('ctl_early', 'ctl_late') for w, stats in (('opp', ('n', 'press')), ('trap', ('n', 'hit', 'value')))
             for s in stats)
TS_KEYS = ('ts_wk', 'ts_wk_throw', 'ts_wk_cg', 'ts_prs', 'ts_prs_throw', 'ts_prs_cg', 'ts_turns', 'ts_throw_turns', 'ts_cg_turns',
           'ts_thr_landed', 'ts_thr_connected')
KEYS = KEYS + TS_KEYS


def block_adv(measured, wiki):
    """Block advantage of a blocked press: measured from the capture, else the wiki's (a measured value below -10 is a mismeasure)."""
    return measured if measured is not None and measured >= MISMEASURE else wiki


# ---------------------------------------------------------------- loading and the set's timeline

def _load(con, set_key):
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (set_key,)))
    strings = {}
    for tb, t in TABLES:
        for rid, rd, ts, a, d, no, idx, mv, kd, res, dmg, madv, wadv, fol in con.execute(
                f"""SELECT replay_id, round, round_timer, attacker_id, defender_id, string_no, idx, move, kind, result, damage,
                           measured_adv, wiki_adv, follow FROM {tb} WHERE set_key = ? ORDER BY replay_id, string_no, idx""", (set_key,)):
            s = strings.setdefault((t, rid, no), dict(t=t, replay=rid, game=gno.get(rid) or 0, round=rd, ts=ts if ts is not None else -1,
                                                      attacker=a, defender=d, no=no, rows=[]))
            s['rows'].append(dict(idx=idx, move=mv or '', kind=kd, result=res, damage=dmg or 0, adv=block_adv(madv, wadv), follow=fol))
    tl = sorted(strings.values(), key=lambda s: (s['game'], s['round'], -s['ts'], s['t'], s['no']))
    for i, s in enumerate(tl):
        s['i'] = i
        nx = tl[i + 1] if i + 1 < len(tl) else None
        s['next'] = nx if nx and (nx['replay'], nx['round']) == (s['replay'], s['round']) else None
    hits = C.defaultdict(list)
    for hid, rid, rd, t, a, v, dmg, hk, lens, kd in con.execute(
            'SELECT hit_id, replay_id, round, round_timer, attacker_id, victim_id, damage, hit_kind, lens, knockdown FROM hits WHERE set_key = ?', (set_key,)):
        if t is not None: hits[(rid, rd)].append(dict(id=hid, t=t, a=a, v=v, dmg=dmg or 0, kind=hk, lens=lens, kd=bool(kd)))
    techs = C.defaultdict(list)
    for rid, rd, t, p in con.execute("SELECT replay_id, round, round_timer, player_id FROM events WHERE set_key = ? AND type = 'throw tech'", (set_key,)):
        if t is not None: techs[(rid, rd)].append(dict(t=t, p=p))
    after = []
    for rid, rd, t, d, a, mv, wadv, madv, cont, act in con.execute(
            """SELECT replay_id, round, round_timer, defender_id, attacker_id, move, wiki_adv, measured_adv, attacker_continued, action
               FROM after_block WHERE set_key = ?""", (set_key,)):
        if t is not None: after.append(dict(game=gno.get(rid) or 0, round=rd, t=t, defender=d, attacker=a, move=mv or '',
                                            adv=block_adv(madv, wadv), continued=cont, action=act))
    return tl, hits, techs, after


def _window(s):
    """(lo, hi) round timers a string's own hits fall in: from its start for THROW_WINDOW s, not past the next string's start."""
    lo = s['ts'] - THROW_WINDOW
    if s['next'] is not None and s['next']['ts'] < s['ts']:
        lo = max(lo, s['next']['ts'] + 1)
    return lo, s['ts']


def _resolve(tl, hits, techs):
    """Each row's value (net damage, attacker's view) and, for throws, how they went (row['outcome']); per string the hit that
    ended it (s['end_hit']: the hits row, matched on side and damage in the string's window) for the knockdown's oki."""
    used = set()
    for s in tl:
        lo, hi = _window(s)
        hs = sorted((h for h in hits.get((s['replay'], s['round']), []) if lo <= h['t'] <= hi), key=lambda h: -h['t'])
        s['end_hit'] = None
        for r in s['rows']:
            r['value'], r['outcome'] = r['damage'], r['result']
            if r['move'].startswith('Throw') and r['result'] == 'teched':   # held, no throw hit (shared_core_turns, 2026-12-15)
                r['value'], r['outcome'] = 0, 'teched'
            elif r['move'].startswith('Throw') and r['result'] in ('throw', 'hit'):
                h = next((h for h in hs if h['a'] == s['attacker'] and h['kind'] == 'throw' and h['id'] not in used
                          and (r['damage'] <= 0 or h['dmg'] == r['damage'])), None)
                if h:
                    used.add(h['id']); r['value'], r['outcome'] = h['dmg'], 'landed'; s['end_hit'] = h
                elif any(lo <= x['t'] <= hi and x['p'] == s['defender'] for x in techs.get((s['replay'], s['round']), [])):
                    r['value'], r['outcome'] = 0, 'teched'
                else:
                    r['value'], r['outcome'] = (r['damage'], 'landed') if r['damage'] > 0 else (0, 'unclear')
            elif r['result'] in ('hit', 'got hit'):
                side = s['attacker'] if r['result'] == 'hit' else s['defender']
                s['end_hit'] = next((h for h in hs if h['a'] == side and h['dmg'] == abs(r['damage']) and h['id'] not in used), None)
                if s['end_hit']: used.add(s['end_hit']['id'])
            elif r['result'] == 'whiff' and r is s['rows'][-1]:
                h = next((h for h in hs if h['v'] == s['attacker'] and h['lens'] in WHIFFED and h['id'] not in used), None)
                if h:
                    used.add(h['id']); r['value'], r['outcome'] = -h['dmg'], 'whiff punished'; s['end_hit'] = h


def _exchange(s, i, pid):
    """Net damage for pid of row i of string s, the whole exchange: the press's own result (its combo, a landed throw's damage,
    a whiff punish) plus, when it ended the string with a hit that knocked down, the oki string that followed (the next string
    in the round, an oki string by whoever landed that hit, starting within OKI_FOLLOW seconds)."""
    v = (1 if s['attacker'] == pid else -1) * s['rows'][i]['value']
    h, nx = s['end_hit'], s['next']
    if (i == len(s['rows']) - 1 and h is not None and h['kd'] and nx is not None and nx['t'] == 'o' and nx['attacker'] == h['a']
            and 0 <= s['ts'] - nx['ts'] <= OKI_FOLLOW):
        v += (1 if nx['attacker'] == pid else -1) * sum(r['value'] for r in nx['rows'])
    return v


# ---------------------------------------------------------------- per set

def _events(con, set_key):
    tl, hits, techs, after = _load(con, set_key)
    _resolve(tl, hits, techs)
    players = {s['attacker'] for s in tl} | {s['defender'] for s in tl} | {a['attacker'] for a in after}
    keys = [(s['game'], s['round'], -s['ts']) for s in tl]
    for a in after:   # position: the latest string that started at or before this exit from blockstun (-1 = before every string)
        a['pos'] = bisect.bisect_right(keys, (a['game'], a['round'], -a['t'])) - 1
    out = {}
    for pid in players:
        if pid is None: continue
        ticks, traps, lights = [], [], [0, 0]
        for s in tl:
            if s['attacker'] != pid: continue
            rows = s['rows']
            for i, r in enumerate(rows):
                prev = rows[i - 1] if i else None
                if r['result'] == 'blocked' and LIGHT.match(r['move']) and r['adv'] is not None and r['adv'] <= TICK_MAX_ADV:
                    lights[0] += 1; lights[1] += int(r['follow'] == 'throw')
                if (prev and prev['result'] == 'blocked' and not prev['move'].startswith('Throw') and prev['adv'] is not None
                        and prev['adv'] <= TICK_MAX_ADV and prev['follow'] == 'throw' and r['move'].startswith('Throw')):
                    ticks.append(dict(s=s, i=i, tick=prev['move'], adv=prev['adv'], outcome=r['outcome'], value=_exchange(s, i, pid)))
                if (prev and prev['result'] == 'blocked' and LIGHT.match(prev['move']) and prev['adv'] is not None
                        and prev['adv'] <= TICK_MAX_ADV and r['kind'] in TRAP_KINDS and not r['move'].startswith('Throw')):
                    traps.append(dict(s=s, i=i, light=prev['move'], kind=r['kind'], move=r['move'], result=r['result'], value=_exchange(s, i, pid)))
        opp = [a for a in after if a['attacker'] == pid and not a['continued'] and LIGHT.match(a['move'])
               and a['adv'] is not None and a['adv'] <= TICK_MAX_ADV]
        out[pid] = dict(ticks=ticks, traps=traps, lights=lights, opp=opp, i0=ticks[0]['s']['i'] if ticks else None, n=len(tl))
    return out


def compute(con, set_key):
    out = {}
    for pid, e in _events(con, set_key).items():
        m = dict.fromkeys(KEYS, 0)
        m['tt_lights'], m['tt_light_throws'] = e['lights']
        tk = e['ticks']
        m['tt_n'] = len(tk)
        m['tt_landed'] = sum(t['outcome'] == 'landed' for t in tk)
        m['tt_got_hit'] = sum(t['outcome'] == 'got hit' for t in tk)
        m['tt_teched'] = sum(t['outcome'] == 'teched' for t in tk)
        m['tt_whiffed'] = sum(t['outcome'] in ('whiff', 'whiff punished') for t in tk)
        m['tt_value'] = sum(t['value'] for t in tk)
        if e['i0'] is not None:
            i0, pre, post = e['i0'], 'pre', 'post'
        else:   # control: no tick throw by this player; first vs second half of the set's strings
            i0, pre, post = (e['n'] - 1) // 2, 'ctl_early', 'ctl_late'
        for a in e['opp']:
            ph = pre if a['pos'] <= i0 else post
            m[f'tt_{ph}_opp_n'] += 1; m[f'tt_{ph}_opp_press'] += int(a['action'] == 'press')
        for t in e['traps']:
            ph = pre if t['s']['i'] <= i0 else post
            m[f'tt_{ph}_trap_n'] += 1; m[f'tt_{ph}_trap_hit'] += int(t['result'] == 'hit'); m[f'tt_{ph}_trap_value'] += t['value']
            if ph in ('pre', 'post'): m[f'tt_{ph}_trap_got_hit'] += int(t['result'] == 'got hit')
        if m['tt_pre_trap_n'] and m['tt_post_trap_n']:
            m['tt_uplift'] = round((m['tt_post_trap_value'] / m['tt_post_trap_n'] - m['tt_pre_trap_value'] / m['tt_pre_trap_n']) * m['tt_post_trap_n'])
        m['tt_econ'] = m['tt_value'] + m['tt_uplift'] if tk else 0
        out[pid] = m
    for pid, ts in turn_share(con, set_key).items():
        out.setdefault(pid, {}).update(ts)   # a player with no string gets only the ts_* counters
    return out


def _normal_throw(move):
    return (move or '').startswith('Throw')


def turn_share(con, set_key):
    """ts_* counters per player (see the module doc, "turns"): wake-ups and pressure strings, and how many had a throw."""
    row = con.execute('SELECT focus_player_id, opp_player_id FROM sets WHERE set_key = ?', (set_key,)).fetchone()
    pids = [p for p in (row or ()) if p is not None]
    out = {p: dict.fromkeys(TS_KEYS, 0) for p in pids}
    first = {}   # (replay, attacker, string_no) -> the oki string's first real press (move, result)
    for rid, a, no, mv, kd, res in con.execute("""SELECT replay_id, attacker_id, string_no, move, kind, result FROM oki_strings
                                                 WHERE set_key = ? ORDER BY replay_id, attacker_id, string_no, idx""", (set_key,)):
        if kd not in NOT_PRESS: first.setdefault((rid, a, no), (mv or '', res))
    for rid, a, no, ch in con.execute('SELECT replay_id, attacker_id, string_no, choice FROM wake_ups WHERE set_key = ?', (set_key,)):
        if a not in out: continue
        m = out[a]; m['ts_wk'] += 1
        if ch == 'throw':
            mv, res = first.get((rid, a, no), ('', None))
            if _normal_throw(mv): m['ts_wk_throw'] += 1
            elif res == 'throw': m['ts_wk_cg'] += 1
    prs = C.defaultdict(lambda: [False, False])
    for rid, a, no, mv, res in con.execute('SELECT replay_id, attacker_id, string_no, move, result FROM pressure_strings WHERE set_key = ?', (set_key,)):
        s = prs[(rid, a, no)]
        if _normal_throw(mv): s[0] = True
        elif res == 'throw': s[1] = True
    for (rid, a, no), (thr, cg) in prs.items():
        if a not in out: continue
        m = out[a]; m['ts_prs'] += 1; m['ts_prs_throw'] += int(thr); m['ts_prs_cg'] += int(cg and not thr)
    for a, n in con.execute("""SELECT attacker_id, count(*) FROM hits WHERE set_key = ? AND hit_kind = 'throw'
                               AND starter IN ('Throw', 'Throw attempt') GROUP BY attacker_id""", (set_key,)):
        if a in out: out[a]['ts_thr_landed'] = n
    techs = dict(con.execute("SELECT player_id, value FROM set_stats WHERE set_key = ? AND metric = 'throw_techs'", (set_key,)))
    for p, m in out.items():
        m['ts_turns'] = m['ts_wk'] + m['ts_prs']
        m['ts_throw_turns'] = m['ts_wk_throw'] + m['ts_prs_throw']
        m['ts_cg_turns'] = m['ts_wk_cg'] + m['ts_prs_cg']
        opp = [q for q in pids if q != p]
        m['ts_thr_connected'] = m['ts_thr_landed'] + sum(techs.get(q) or 0 for q in opp)
    return out


def store(con, set_key):
    m = compute(con, set_key)
    con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (set_key, *KEYS))
    con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, pid, k, v) for pid, d in m.items() for k, v in d.items()])
    return m


def backfill(db, only=None, quiet=False):
    """Every set (or one) from the database: tt_* counters. Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        store(con, k)
        _chunk(con)
        if n % 200 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(sets=len(keys))


# ---------------------------------------------------------------- show (examples for a review)

def show(con, set_key, player=None):
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    ev, cm = _events(con, sk), compute(con, sk)
    L = [f'Tick-throw economy, {sk} (values: net damage of the whole exchange, the player\'s view)']
    for p in sorted(ev):
        if pid is not None and p != pid: continue
        e, m = ev[p], cm[p]
        L.append(f"{names.get(p)}: {m['tt_n']} tick throws at +1 or worse (landed {m['tt_landed']}, got hit {m['tt_got_hit']}, teched "
                 f"{m['tt_teched']}, whiffed {m['tt_whiffed']}), value {m['tt_value']:+,}; uplift {m['tt_uplift']:+,}; economy {m['tt_econ']:+,}")
        ph = ('pre', 'post') if e['i0'] is not None else ('ctl_early', 'ctl_late')
        lab = ('before the first tick throw', 'after') if e['i0'] is not None else ('no tick throw: first half', 'second half')
        for x, w in zip(ph, lab):
            on, op, tn = m[f'tt_{x}_opp_n'], m[f'tt_{x}_opp_press'], m[f'tt_{x}_trap_n']
            L.append(f"  {w}: opponent pressed after {op} of {on} blocked lights at +1 or worse"
                     + (f" ({100 * op / on:.0f}%)" if on else '') + f"; frame traps / delayed buttons {tn}, hit {m[f'tt_{x}_trap_hit']}, "
                     f"value {m[f'tt_{x}_trap_value']:+,}" + (f" ({m[f'tt_{x}_trap_value'] / tn:+.0f} each)" if tn else ''))
        for t in e['ticks']:
            s = t['s']
            L.append(f"   G{s['game']} R{s['round']} @{s['ts']}  {t['tick']} ({t['adv']:+d}) > throw: {t['outcome']}, {t['value']:+,}")
        for t in e['traps']:
            s = t['s']; when = ('after' if s['i'] > e['i0'] else 'before') if e['i0'] is not None else ''
            L.append(f"   G{s['game']} R{s['round']} @{s['ts']}  {t['light']} > {t['move']} ({t['kind']}{', ' + when if when else ''}): {t['result']}, {t['value']:+,}")
    return '\n'.join(L)
