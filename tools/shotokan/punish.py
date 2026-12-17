"""Punish starter chosen vs best available (shog approved 2026-12-16 via Discord).

For every block punish window the defender punished, which starter did they use, and was there a better one? The window
(punish_windows, shared_core_analyze.block_punish_windows) carries, from the capture:
  adv            the attacker's frames left when the defender left blockstun. Completed windows: seen recovering
                 (adv_src 'recovery'). Punished windows: the punish cuts the recovery short, so it comes from the capture's
                 margin_frame - action_frame on the move's last part (adv_src 'margin'; 95% equal to the measured value on
                 completed windows, see block_punish_windows). Else the wiki's block advantage (adv_used falls back to wiki_adv).
  reach_dist     per frame from the window start, the centre distance from where the defender stood to the attacker
                 (NULL while the attacker is airborne), up to the hit when punished
  punish_hit_id  the hits row that punished it, frame-exact (its first hit is the frame the attacker was hit), with its
                 starter and damage (punish_starter, punish_damage)
and this module (the ingest step 'punish', from the database only) adds the best starter the punisher had:
  candidates     every route in the punisher's library (tools\\combos\\<char>.json, as the lethal check reads it) that
                 - starts with a ground starter (not a jump-in, Drive Impact / Reversal / Rush, a dive kick, a throw, or a
                   follow-up like "Hooligan > ..."): NOT_STARTER;
                 - has startup <= |adv| (startup: the wiki's for ground normals and target combos, frame_data\\<char>.json
                   frames / hit; else measured from the captures, frame_data\\startup_measured.json: the 10th percentile of
                   action_frame + 1 at the first hit of combos the starter opened, 3+ combos; written by cli.py punish backfill;
                   on ground normals the measure equals the wiki's startup exactly);
                 - reaches: some frame from startup - 1 to |adv| - 1 after the window start has the attacker grounded and
                   within the starter's reach (reach_dist; past the hit, the last distance seen). Reach 'yes' when within
                   the starter's confirmed reach + 0.1 (the larger of frame_data reach p90 and the farthest distance the
                   library has a route from that starter landed from, max_dist, the lethal check's rule); 'no' when beyond its
                   farthest contact (frame_data reach max / max_dist) + REACH_SLACK; else unknown (also when the attacker is
                   airborne on every frame that counts, or there's no reach data);
                 - fits the resources: Drive and super no more than what the player spent on the punish they did (hits
                   drive_spent / super_spent; never more than they had), Mai's flame stocks, Critical Art only at 25% life
                   or less (lethal_check.affordable / CA_HP), and the punish-counter links (lethal_check.route_need <= PC);
                 - is for the same position (corner when the attacker started within 2.5 units of the wall, as the library).
                 Decision (shog's question is the starter): the judged budget is what the player chose to spend, so a
                 meterless punish is compared with meterless routes and a punish into a super with routes that spend up to
                 that super. best_meterless_* keep the no-resource answer beside it.
  value          a route's median damage from punish-counter uses, else counter-hit uses (the same 1.2x first-hit
                 scaling), else clean hits: the first kind with MIN_N+ uses (route_value); a starter's value is its best
                 feasible route.
  verdict        ref = the larger of the damage dealt and the value of the starter used (used_damage).
                 suboptimal  a starter with reach 'yes' beats ref by max(MIN_GAP, TOL x its value)
                 unknown     only a starter whose reach or startup is unknown would beat ref that way; or the advantage, the
                             link, the route row or the library is missing (verdict_note says which)
                 optimal     otherwise
                 damage_gap = max(0, best_damage - punish_damage) on judged (optimal / suboptimal) punishes: damage left on
                 the punish, starter choice and execution together.
  bands          |adv_used| 4-6, 7-10, 11+ (adv_band); under 4 or unknown: no band.

Counters per defender in set_stats (set-level, like tt_*): pst_n (judged), pst_opt, pst_gap, pst_unknown, and per band
pst_n_46 / pst_opt_46 / pst_gap_46, _710, _11. Registry: punish_starter_optimal_pct, punish_damage_gap and their band splits.

  compute(con, set_key) -> {player_id: counters}; writes the verdict columns
  store(con, set_key)   -> compute + set_stats (the ingest step 'punish')
  rescore(db)           -> every set from the database (cli.py punish rescore)
  backfill(db, ...)     -> the capture facts (adv, reach_dist, link, characters) for sets already in sf6.db, the startup
                           calibration, then rescore (cli.py punish backfill)
  show(con, set_key)    -> text, one line per punished window

  py tools\\cli.py punish backfill [--set KEY] [--workers N] | rescore | show SET_KEY [--player NAME]
"""
import collections as C, json, os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

BANDS = (('4-6', '46', 4, 6), ('7-10', '710', 7, 10), ('11+', '11', 11, 10 ** 6))
TOL, MIN_GAP = 0.15, 300      # a better starter must beat what was done by 15% of its value and 300 damage (route medians vary about that much)
MIN_N = 2                     # library uses a route value needs
REACH_SLACK = 0.3             # units past the farthest contact before a starter is out of reach
CORNER = 2.5                  # units from the wall: a corner start (lethal_check.CORNER, the library's rule)
STARTUP_MIN_N = 3
STARTUP_FILE = os.path.join(TOOLS, 'frame_data', 'startup_measured.json')
NOT_STARTER = re.compile(r'^(j\.|Drive Impact|Drive Reversal|Drive Rush|Throw|Back Throw)|dive kick| > ', re.I)
KEYS = ('pst_n', 'pst_opt', 'pst_gap', 'pst_unknown') + tuple(f'pst_{s}_{b}' for _, b, _, _ in BANDS for s in ('n', 'opt', 'gap'))
VERDICT_COLS = ('adv_used', 'adv_band', 'best_starter', 'best_route', 'best_damage', 'best_meterless_starter', 'best_meterless_damage',
                'used_damage', 'damage_gap', 'starter_verdict', 'verdict_note')
_startup = None


def band(adv):
    if adv is None: return None
    a = abs(adv)
    return next((b for b, _, lo, hi in BANDS if lo <= a <= hi), None)


def measured_startups():
    global _startup
    if _startup is None:
        try: _startup = json.load(open(STARTUP_FILE, encoding='utf-8')).get('startup', {})
        except (OSError, ValueError): _startup = {}
    return _startup


def startup(char, starter):
    """(frames, source) for a starter: the wiki's (ground normals, target combos), else the measured one, else (None, None)."""
    import shared_core_analyze as A
    fd = A.frame_data(char)
    for k in ('frames', 'hit'):
        v = (fd.get(k) or {}).get(starter)
        if v and v[0]: return int(v[0]), 'wiki'
    m = (measured_startups().get(char) or {}).get(starter)
    if m and m[1] >= STARTUP_MIN_N: return int(m[0]), 'measured'
    return None, None


def reach(char, starter, routes):
    """(confirmed, farthest) contact distance for a starter, units; None when nothing is known."""
    import shared_core_analyze as A, shared_core_whiffs as W
    fd = A.frame_data(char)
    p90 = W.reach_of(fd, starter)
    mx = [v[1] for v in ((fd.get('reach') or {}).get(starter), (fd.get('reach_vs_move') or {}).get(starter)) if v]
    md = [r['max_dist'] for r in routes if r.get('starter') == starter and r.get('max_dist') is not None]
    conf = max([x for x in (p90, max(md) if md else None) if x is not None], default=None)
    far = max(mx + md + ([conf] if conf is not None else []), default=None)
    return conf, far


def reaches(dist, s, a, conf, far):
    """'yes' / 'no' / 'unknown': can a starter of startup s hit on some frame s-1 .. a-1 after the window start?"""
    if conf is None or not dist: return 'unknown'
    last = next((d for d in reversed(dist) if d is not None), None)
    ds = [dist[t] if t < len(dist) else last for t in range(s - 1, a)]
    ds = [d for d in ds if d is not None]
    if not ds: return 'unknown'
    d = min(ds)
    if d <= conf + 0.1: return 'yes'
    if d > (far or conf) + REACH_SLACK: return 'no'
    return 'unknown'


def _lib(char):
    import lethal_check as LC
    return LC.library(char)


def window_reach(w):
    """'yes' / 'no' / 'unknown' for an unpunished block punish window (2026-12-16; a Ryu High Blade Kick (M) blocked at
    1.1-1.2 squares was counted a missed mid punish though no Ryu starter fast enough reaches that far). w: a punish window
    (adv or wiki_adv, defender_char, reach_dist as a list or JSON). Each ground starter in the defender's combo library
    (NOT_STARTER rules) with startup <= |adv| is checked with reaches(): 'yes' if any reaches, 'no' only when every one of
    them is out of reach, else 'unknown' (no library, advantage, startup or reach data; callers keep those windows)."""
    adv = w.get('adv') if w.get('adv') is not None else w.get('wiki_adv')
    char = w.get('defender_char')
    dist = w.get('reach_dist')
    if isinstance(dist, str):
        try: dist = json.loads(dist)
        except ValueError: dist = None
    lib = _lib(char) if char else None
    if adv is None or not lib or not dist: return 'unknown'
    a, seen, res = abs(adv), set(), []
    for r in lib:
        st = r.get('starter') or ''
        if not st or st in seen or NOT_STARTER.search(st) or not r['route'].startswith(st): continue
        seen.add(st)
        s, _ = startup(char, st)
        if s is None: res.append('unknown'); continue
        if s > a: continue
        res.append(reaches(dist, s, a, *reach(char, st, lib)))
    if 'yes' in res: return 'yes'
    return 'no' if res and all(x == 'no' for x in res) else 'unknown'


def route_value(r):
    """A route's median damage on a punish: punish-counter uses, else counter-hit uses (the same 1.2x first-hit scaling), else
    clean hits; the first kind with MIN_N+ uses. None when no kind has enough."""
    dmg = r.get('damage') or {}
    for k in ('punish counter', 'counter hit', 'clean hit'):
        if (dmg.get(k) or {}).get('n', 0) >= MIN_N: return dmg[k]['median']
    return None


def starter_values(char, pos, drive, sup, stocks, att_hp):
    """{starter: (value, route)}: the best feasible library route per ground starter."""
    import lethal_check as LC
    ca_ok = att_hp is not None and 0 < att_hp <= LC.CA_HP
    out = {}
    for r in _lib(char):
        st = r.get('starter') or ''
        if not st or NOT_STARTER.search(st) or r.get('position') != pos or not r['route'].startswith(st): continue
        if (LC.CA_RE.search(r['route']) and not ca_ok) or not LC.affordable(r, drive, sup, stocks): continue
        if LC.E.COND_ORDER.index(LC.route_need(char, r['route'])) > LC.E.COND_ORDER.index('PC'): continue
        d = route_value(r)
        if d is None: continue
        if st not in out or d > out[st][0]: out[st] = (int(d), r['route'])
    return out


def judge(w):
    """Verdict columns for one punish window dict (punish_windows row + the punish's hits / combo_routes columns)."""
    adv = w['adv'] if w['adv'] is not None else w['wiki_adv']
    v = dict.fromkeys(VERDICT_COLS)
    v['adv_used'], v['adv_band'] = adv, band(adv)
    if w['result'] != 'punished': return v
    note = ('advantage unknown' if adv is None else 'no punish combo linked' if not w.get('punish_hit_id')
            else 'no combo route row' if w.get('drive_before') is None else None)
    char = w.get('defender_char')
    if not note and not _lib(char): note = f'no combo library for {char}'
    if note:
        v['starter_verdict'], v['verdict_note'] = 'unknown', note
        return v
    a = abs(adv)
    pos = 'corner' if w.get('corner_dist_start') is not None and w['corner_dist_start'] <= CORNER else 'midscreen'
    dist = json.loads(w['reach_dist']) if w.get('reach_dist') else None
    budget = (w['drive_spent'] or 0, w['super_spent'] or 0)   # what they spent on this punish (so they had it)
    lib = _lib(char)

    def best(vals):
        yes, unk = None, None
        for st, (val, route) in vals.items():
            s, _ = startup(char, st)
            if s is not None and s > a: continue
            r = 'unknown' if s is None else reaches(dist, s, a, *reach(char, st, lib))
            if r == 'yes' and (yes is None or val > yes[1]): yes = (st, val, route)
            if r == 'unknown' and (unk is None or val > unk[1]): unk = (st, val, route)
        return yes, unk
    vals = starter_values(char, pos, budget[0], budget[1], w.get('stocks_before'), w.get('attacker_hp_before'))
    used = vals.get(w['punish_starter'])
    v['used_damage'] = used[0] if used else None
    yes, unk = best(vals)
    if used and (yes is None or used[0] > yes[1]): yes = (w['punish_starter'], used[0], used[1])   # it reached: it was done
    m_yes, _ = best(starter_values(char, pos, 0, 0, w.get('stocks_before'), None))
    if m_yes: v['best_meterless_starter'], v['best_meterless_damage'] = m_yes[0], m_yes[1]
    dmg = w['punish_damage'] or 0
    ref = max(dmg, v['used_damage'] or 0)
    beats = lambda val: val - ref >= max(MIN_GAP, TOL * val)
    if yes: v['best_starter'], v['best_damage'], v['best_route'] = yes
    if yes and beats(yes[1]):
        v['starter_verdict'], v['verdict_note'] = 'suboptimal', f'{yes[0]} reached and started in time'
    elif unk and beats(unk[1]):
        v['starter_verdict'], v['verdict_note'] = 'unknown', f'{unk[0]} ({unk[1]}) would beat it; its reach or startup is unknown'
    elif yes is None and unk is None:
        v['starter_verdict'], v['verdict_note'] = 'unknown', 'no library route fits'
    else:
        v['starter_verdict'] = 'optimal'
    if v['starter_verdict'] in ('optimal', 'suboptimal'):
        v['damage_gap'] = max(0, (v['best_damage'] or dmg) - dmg)
    return v


def _rows(con, where, args):
    q = f'''SELECT w.rowid, w.set_key, w.replay_id, w.round, w.round_timer, w.defender_id, w.attacker_id, w.move, w.adv, w.adv_src, w.wiki_adv, w.distance,
                   w.range, w.result, w.reach_dist, w.punish_hit_id, w.punish_starter, w.punish_damage,
                   coalesce(w.defender_char, CASE WHEN g.p1_player_id = w.defender_id THEN g.p1_char ELSE g.p2_char END) defender_char,
                   coalesce(w.attacker_char, CASE WHEN g.p1_player_id = w.attacker_id THEN g.p1_char ELSE g.p2_char END) attacker_char,
                   h.drive_spent, h.super_spent, r.drive_before, r.super_before, r.stocks_before, r.attacker_hp_before, r.corner_dist_start, g.game_no
            FROM punish_windows w JOIN games g USING (replay_id)
            LEFT JOIN hits h ON h.hit_id = w.punish_hit_id LEFT JOIN combo_routes r ON r.hit_id = w.punish_hit_id {where}'''
    cur = con.execute(q, args)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, x)) for x in cur]


def compute(con, set_key, write=True):
    rows = _rows(con, 'WHERE w.set_key = ?', (set_key,))
    players = {r[0] for r in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key = ?', (set_key,))}
    out = {p: dict.fromkeys(KEYS, 0) for p in players}
    for w in rows:
        v = judge(w); w.update(v)
        if write:
            con.execute(f"UPDATE punish_windows SET {', '.join(c + ' = ?' for c in VERDICT_COLS)} WHERE rowid = ?", (*[v[c] for c in VERDICT_COLS], w['rowid']))
        if w['result'] != 'punished': continue
        m = out.setdefault(w['defender_id'], dict.fromkeys(KEYS, 0))
        if v['starter_verdict'] == 'unknown': m['pst_unknown'] += 1; continue
        opt, gap = int(v['starter_verdict'] == 'optimal'), v['damage_gap'] or 0
        m['pst_n'] += 1; m['pst_opt'] += opt; m['pst_gap'] += gap
        b = next((b for name, b, _, _ in BANDS if name == v['adv_band']), None)
        if b: m[f'pst_n_{b}'] += 1; m[f'pst_opt_{b}'] += opt; m[f'pst_gap_{b}'] += gap
    return out, rows


def store(con, set_key):
    m, _ = compute(con, set_key)
    con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (set_key, *KEYS))
    con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, val) for p, d in m.items() for k, val in d.items()])
    return m


def rescore(db, only=None, quiet=False):
    """Every set (or one) from the database: the verdict columns and pst_* counters. Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    for n, k in enumerate(keys, 1):
        store(con, k)
        if n % 200 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(sets=len(keys))


# ---------------------------------------------------------------- capture facts (backfill)

def _job(job):
    """One game's capture -> (rid, windows, combo starts, startup observations, error). Nothing here reads the database."""
    rid, path = job
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        import shared_core_analyze as A
        d = A.load_capture(path)
        sc, names = A.label_capture(d)
        fr, info = d['frames'], d['info']
        side_name = {'p1': info['p1_name'], 'p2': info['p2_name']}; other = {'p1': 'p2', 'p2': 'p1'}
        fidx = {f['i']: k for k, f in enumerate(fr)}
        pw = A.block_punish_windows(fr, names, side_name, sc, other, rid)
        combos, _ = A.capture_combos(d, fr, fidx, names)
        starts = []   # (first-hit frame, attacker side name, (index, round, round_timer, attacker side))
        obs = C.defaultdict(list)
        for n, c in enumerate(combos):
            h = c['first']; k = fidx.get(h['frame'])
            starts.append((h['frame'], side_name[c['attacker']], (n, c['round'] + 1, fr[k]['round_timer'] if k is not None else None, c['attacker'])))
            if k is None or 'action_frame' not in fr[k][c['attacker']]: continue
            x = fr[k][c['attacker']]
            if x.get('action_id') != h.get('attacker_action_id') or x.get('act_st_name') not in ('ATCK', 'SPECIAL', 'SUPER'): continue
            obs[sc[c['attacker']] + '\t' + A.pretty(A.mname(names, c['attacker'], x['action_id']), sc[c['attacker']])].append(x['action_frame'] + 1)
        link = {id(w): pay for w, pay in A.link_punish_windows(pw, starts, fidx)}
        for w in pw:
            pay = link.get(id(w))
            w['_combo'] = pay
        side_of = {v: s for s, v in side_name.items()}
        if len(side_of) < 2: return rid, None, None, None, 'both players have the same name'
        for w in pw: w['_dside'], w['_aside'] = side_of[w['defender']], side_of[w['attacker']]
        return rid, pw, len(combos), dict(obs), None
    except Exception as e:
        return rid, None, None, None, f'{type(e).__name__}: {e}'


def calibrate(obs):
    """{char: {starter: [startup, n]}} from (char, label) -> [action_frame + 1 at the first hit]: the 10th percentile, 3+ combos."""
    out = C.defaultdict(dict)
    for key, v in sorted(obs.items()):
        ch, lab = key.split('\t', 1)
        if len(v) < STARTUP_MIN_N: continue
        v = sorted(v)
        out[ch][lab] = [v[len(v) // 10], len(v)]
    return dict(out)


def backfill(db, only=None, workers=None, quiet=False):
    """Rebuild punish_windows (with the capture facts) for every set (or one) from the captures, refresh the measured
    startups (every set only), the punish_windows_* counters, then rescore. Back up first (the CLI does)."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    import paths, shared_core_db as D
    con = sqlite3.connect(db); STORE.ensure(con, db)
    q = ('SELECT set_key, replay_id, capture_file, p1_player_id, p2_player_id, p1_char, p2_char FROM games'
         + (' WHERE set_key LIKE ?' if only else '') + ' ORDER BY set_key, game_no')
    games = con.execute(q, ((only + '%',) if only else ())).fetchall()
    jobs, meta, miss = [], {}, 0
    for sk, rid, cap, p1, p2, c1, c2 in games:
        p = (cap if cap and os.path.exists(cap) else None) or paths.find_capture(cap or rid) or paths.find_capture(rid)
        if p: jobs.append((rid, p)); meta[rid] = (sk, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2})
        else: miss += 1
    obs_all = C.defaultdict(list); stat = C.Counter(); per_set = C.defaultdict(list)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, pw, ncomb, obs, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            for k, v in obs.items(): obs_all[k].extend(v)
            sk, pid, ch = meta[rid]
            hits = con.execute('SELECT hit_id, round, round_timer, attacker_id FROM hits WHERE replay_id = ? ORDER BY hit_id', (rid,)).fetchall()
            aligned = len(hits) == ncomb
            rows = []
            for w in pw:
                hid = None
                if w['result'] == 'punished':
                    stat['punished'] += 1
                    c = w.get('_combo')
                    if c is None: stat['no combo'] += 1
                    else:
                        n, rnd, rt, aside = c
                        if aligned and hits[n][1] == rnd and hits[n][2] == rt and hits[n][3] == pid[aside]:
                            hid = hits[n][0]; stat['linked by combo index'] += 1
                        else:   # the stored hits came from an older analyzer: the same combo by round, timer and attacker
                            same = [h for h in hits if h[1] == rnd and h[2] == rt and h[3] == pid[aside]]
                            if len(same) == 1: hid = same[0][0]; stat['linked by round and timer'] += 1
                            else: stat['not linked'] += 1
                    if hid:
                        r = con.execute('SELECT starter, damage FROM hits WHERE hit_id = ?', (hid,)).fetchone()
                        w['punish_hit'], w['punish_starter'], w['punish_damage'] = hid, r[0], r[1]
                stat['windows'] += 1
                rows.append(D.pw_row(sk, w, pid[w['_dside']], pid[w['_aside']], ch[w['_dside']], ch[w['_aside']], hid))
            con.execute('DELETE FROM punish_windows WHERE replay_id = ?', (rid,))
            con.executemany(D.PW_INSERT, rows)
            per_set[sk].append((rid, rows))
            if not quiet and i % 500 == 0: con.commit(); print(f'{i}/{len(jobs)} captures read', flush=True)
    # the old counters from the same windows (as punish_backfill.counts / shared_core_db.set_stats)
    def counts(rows, p):   # rows are PW_COLS tuples; unpunished windows out of every starter's reach are left out (window_reach)
        m = {}
        oor = lambda x: x[10] != 'punished' and window_reach(dict(adv=x[7], wiki_adv=x[12], defender_char=x[15], reach_dist=x[17])) == 'no'
        for rg in ('close', 'mid'):
            ws = [x for x in rows if x[4] == p and x[9] == rg and not (x[13] or '').startswith('wiki disagrees') and not oor(x)]
            m[f'punish_windows_{rg}'] = len(ws); m[f'punishes_landed_{rg}'] = sum(x[10] == 'punished' for x in ws)
        return m
    for sk, games_rows in per_set.items():
        allrows = [r for _, rows in games_rows for r in rows]
        for rid, rows in games_rows:
            for (p,) in con.execute('SELECT DISTINCT player_id FROM game_stats WHERE replay_id = ?', (rid,)).fetchall():
                for m, v in counts(rows, p).items():
                    con.execute('UPDATE game_stats SET value = ? WHERE replay_id = ? AND player_id = ? AND metric = ?', (v, rid, p, m))
        for (p,) in con.execute('SELECT DISTINCT player_id FROM set_stats WHERE set_key = ?', (sk,)).fetchall():
            for m, v in counts(allrows, p).items():
                con.execute('UPDATE set_stats SET value = ? WHERE set_key = ? AND player_id = ? AND metric = ?', (v, sk, p, m))
    con.commit()
    if not only:
        cal = calibrate(obs_all)
        json.dump({'note': 'Measured startup per character and starter label (shotokan/punish.py calibrate, cli.py punish backfill): the 10th '
                           'percentile of action_frame + 1 on the frame of the first hit of every combo the move opened (3+ combos), from the '
                           'captures. On ground normals it equals the wiki startup exactly; the punish step uses the wiki first and this for '
                           'specials and supers (a super\'s flash may be counted in it, which only makes it slower: conservative).',
                   'startup': cal}, open(STARTUP_FILE, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        global _startup
        _startup = None
        stat['startup starters'] = sum(len(v) for v in cal.values())
    con.close()
    r = rescore(db, only, quiet=True)
    return dict(games=len(jobs), skipped=miss, sets=r['sets'], **stat)


# ---------------------------------------------------------------- show

def show(con, set_key, player=None):
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    q = '''SELECT g.game_no, w.round, w.round_timer, w.defender_id, w.attacker_id, w.attacker_char, w.defender_char, w.move, w.adv_used, w.adv_src,
                  w.punish_starter, w.punish_damage, w.used_damage, w.best_starter, w.best_damage, w.best_route, w.best_meterless_starter,
                  w.best_meterless_damage, w.damage_gap, w.starter_verdict, w.verdict_note
           FROM punish_windows w JOIN games g USING (replay_id) WHERE w.set_key = ? AND w.result = 'punished' ORDER BY g.game_no, w.round, -w.round_timer'''
    L = [f'Punish starters, {sk} (damage; best = highest-value library route the punisher could start, same Drive / super as spent)']
    for (gn, rnd, rt, d, a, ac, dc, mv, adv, src, st, dmg, used, bst, bdm, brt, mst, mdm, gap, vd, note) in con.execute(q, (sk,)):
        if pid is not None and d != pid: continue
        advs = 'adv ?' if adv is None else f'{adv:+d}' + ('' if src else ' wiki')
        L.append(f"  G{gn} R{rnd} @{rt}  {names.get(d)} punished {names.get(a)}'s {ac} {mv} ({advs}) with {dc} {st or '?'} for {dmg if dmg is not None else '?'}"
                 + (f"; best {dc} {bst} {bdm}" if bst else '') + (f" (gap {gap})" if gap else '')
                 + (f"; meterless best {dc} {mst} {mdm}" if mst and mst != bst else '') + f" -> {vd}" + (f" ({note})" if note else ''))
    return '\n'.join(L)
