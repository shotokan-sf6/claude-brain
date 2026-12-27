r"""C. Viper's super jumps and the bare DRIVE_RUSH (2026-12-16, shog via Discord; spec in work\proposals\concept-ideas.md,
"C. Viper Drive Rush labels and super jumps").

  backfill(db, workers=None, steps=None)   -> {step: summary}: every derived table that changes, for the C. Viper and Chun-Li
                                              sets only, in the pipeline's rebuild order (no full re-analysis of every set)
  show(con, set_key, player=None)          -> text: one set's super jumps (jump_ins), SJC route steps and Drive by category
  table(con)                               -> text: C. Viper's jump / anti-air / Drive numbers per round (sf6-character-notes)

**Why her Drive Rush read low.** Not a label miss: Chun-Li and C. Viper both carry a bare DRIVE_RUSH action, which the events
(raw / pressure / combo Drive Rush) and the resource log already read (that is how Chun-Li got fixed), and C. Viper's Drive Rush
numbers in `resources` match her captures. She spends her Drive elsewhere: the High Jump (super jump, 1 bar, cancelable from
any grounded normal but the sweep, overhead and 6HK, and from Seismic Hammer, on hit or block) and her 1-bar follow-ups
(Tracer Combination, Knuckled Pursuit, Double Burn), which the resource log put in `drive_other` (3.87 bars a round against
0.05 or less for everyone else). Two real gaps were found on the way: (1) `usage` never counted a DRIVE_RUSH start, so both
characters had 0 Drive Rushes in move usage (the character baselines' "0.00*"); (2) the High Jump runs in the game's SPECIAL
state, so every reader took it for a special move.

**What changed in the analyzer** (shared_core_analyze, shared_core_antiair, shared_core_turns): `label_capture` marks High Jump
frames with the super-jump state SJUMP (`mark_super_jumps`), so they are a jump for timings ('jump: BAS_Hi_JUMP_F_START'), wake-up
options and strings, not a press, a reversal or a jump attack; `usage` counts DRIVE_RUSH; the resource log has a 'Super Jump'
category (`resources.drive_super_jump`) and puts the 1-bar follow-ups in 'OD specials'; combo routes get an 'SJC' step; `jump_ins`
gets `jump_type` ('jump' / 'super jump') and `cancel_from` (the move a super jump cancel came out of); the jump-in counters leave
super jump cancels out (they are combo and blockstring extensions) and count them as `super_jump_cancels` (raw super jumps:
`super_jumps_raw`); oki / pressure strings get an 'SJC' row (kind 'approach', like a Drive Rush cancel without the +4).

**Backfill** (`py tools\cli.py superjump backfill --workers 8`, backs up first). Step 'analyze' runs the analyzer once per
C. Viper or Chun-Li game (723 of 6,416 games) and updates in place only what it changes: `resources` Drive columns, `usage`
'Drive Rush', and for C. Viper games `combo_routes.route` (SJC steps) plus `hits` lens / situation / victim_state (a hit on her
during a super jump now reads like a hit on a jump), with the damage-taken lens shares recounted. Then, for the C. Viper sets
in pipeline order: turns (strings, after_block, pokes), install flags, structure, wake-ups (reversal step code; timings rows
whose first action is a super jump), burnout events, safe jumps (no recalibration), capture extras (press_outcomes,
fireball_rushes; Chun-Li too: the fireball-rush scan missed DRIVE_RUSH), round starts, tick throws, coaching spots, sweeps;
then jump_ins (`defense_backfill.py --jumps`) and `reversal rescore` for the C. Viper sets.
"""
import collections as C
import os, sys

from . import comboroutes as CR

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

CHARS = ('C.Viper', 'Chun-Li')     # the two characters with a bare DRIVE_RUSH; only C. Viper has a super jump
SJ_CHAR = 'C.Viper'
DRIVE_COLS = (('drive_rush', 'Drive Rush'), ('drive_parry', 'Drive Parry'), ('drive_impact', 'Drive Impact'), ('drive_reversal', 'Drive Reversal'),
              ('od_specials', 'OD specials'), ('drive_other', 'other'), ('drive_super_jump', 'Super Jump'))
STEPS = ('analyze', 'turns', 'install', 'structure', 'wakeup', 'burnout', 'safejump', 'extras', 'roundstart', 'tickthrow', 'spots',
         'sweeps', 'jumps', 'rescore')


def _games(con, chars=CHARS):
    q = ('SELECT set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE '
         + ' OR '.join(['p1_char = ? OR p2_char = ?'] * len(chars)) + ' ORDER BY set_key, game_no')
    return con.execute(q, [c for c in chars for _ in (0, 1)]).fetchall()


def _analyze(job):
    rid, path, gno = job
    try:
        import paths  # noqa: F401  (loads tools\.env: SF6_MOVES)
        import shared_core_analyze as A
        r = A.analyze(path, gno or 1, '')
        keep = {k: r[k] for k in ('side_name', 'side_char', 'resources', 'usage', 'rows')}
        return rid, keep, None
    except Exception as e:
        return rid, None, f'{type(e).__name__} {e}'


def _lens_recount(con, set_key, players):
    """The damage-taken shares by lens and situation (shared_core_db.set_stats) for these players, from the stored hits."""
    games = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key=?', (set_key,))]
    for p in players:
        for scope in [None] + games:
            q = 'SELECT damage, lens, situation FROM hits WHERE set_key=? AND victim_id=?' + (' AND replay_id=?' if scope else '')
            hs = con.execute(q, (set_key, p) + ((scope,) if scope else ())).fetchall()
            taken = sum(h[0] or 0 for h in hs)
            lens, sit = C.Counter(), C.Counter()
            for d, l, s in hs: lens[l or 'Unclear / super'] += d or 0; sit[s] += d or 0
            m = {}
            for k, v in lens.items(): m['taken_share: ' + k] = round(v / taken, 4) if taken else 0; m['taken_dmg: ' + k] = v
            for k, v in sit.items(): m['taken_situation_share: ' + k] = round(v / taken, 4) if taken else 0
            like = "(metric LIKE 'taken_share: %' OR metric LIKE 'taken_dmg: %' OR metric LIKE 'taken_situation_share: %')"
            if scope is None:
                con.execute(f'DELETE FROM set_stats WHERE set_key=? AND player_id=? AND {like}', (set_key, p))
                con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for k, v in m.items()])
            else:
                ch = con.execute('SELECT CASE WHEN p1_player_id=? THEN p1_char ELSE p2_char END FROM games WHERE replay_id=?', (p, scope)).fetchone()
                con.execute(f'DELETE FROM game_stats WHERE replay_id=? AND player_id=? AND {like}', (scope, p))
                con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, scope, p, ch[0] if ch else None, k, v) for k, v in m.items()])


def _apply(con, g, res, n):
    """Write one game's analyzer output into the columns this fix changes."""
    sk, rid, gno, cap, p1, p2, c1, c2 = g
    pid = {'p1': p1, 'p2': p2}; ch = {'p1': c1, 'p2': c2}
    by_name = {res['side_name'][s]: pid[s] for s in ('p1', 'p2')}
    # resources: every Drive column of every round (only the categories moved)
    for r in res['resources']:
        p = by_name.get(r['player'])
        if p is None: continue
        b = r['drive_bars']
        old = con.execute('SELECT drive_rush, drive_rush_cancel FROM resources WHERE replay_id=? AND round=? AND player_id=?', (rid, r['round'], p)).fetchone()
        if not old: n['resources_missing'] += 1; continue
        if abs((old[0] or 0) - (b.get('Drive Rush') or 0)) > 0.011 or abs((old[1] or 0) - (r.get('drive_rush_cancel_bars') or 0)) > 0.011:
            n['resources_drive_rush_changed'] += 1   # a sanity check: the fix doesn't touch Drive Rush
        con.execute('UPDATE resources SET ' + ', '.join(f'{c} = ?' for c, _ in DRIVE_COLS) + ', drive_total = ?, drive_rush_cancel = ? '
                    'WHERE replay_id=? AND round=? AND player_id=?',
                    [b.get(k) for _, k in DRIVE_COLS] + [r['drive_total_bars'], r.get('drive_rush_cancel_bars'), rid, r['round'], p])
        n['resources_rows'] += 1
    # usage: the Drive Rush count (DRIVE_RUSH wasn't counted before)
    for s in ('p1', 'p2'):
        if ch[s] not in CHARS: continue
        u = dict(res['usage'].get(res['side_name'][s], []))
        con.execute("DELETE FROM usage WHERE replay_id=? AND player_id=? AND move='Drive Rush'", (rid, pid[s]))
        if u.get('Drive Rush'):
            con.execute('INSERT INTO usage VALUES (?,?,?,?,?)', (sk, rid, pid[s], 'Drive Rush', u['Drive Rush'])); n['usage_drive_rush'] += u['Drive Rush']
    if SJ_CHAR not in (c1, c2): return False
    # combo routes and the hit rows' lens: the n-th analyzer row is the game's n-th hits row (checked by round, timer, attacker)
    hits = con.execute('SELECT hit_id, round, round_timer, attacker_id, lens, situation, victim_state FROM hits WHERE replay_id=? AND set_key=? ORDER BY hit_id', (rid, sk)).fetchall()
    rows = res['rows']
    ok = len(hits) == len(rows) and all(h[1] == r['round'] and h[2] == r['round_timer'] and h[3] == by_name.get(r['attacker']) for h, r in zip(hits, rows))
    if not ok:
        n['routes_unaligned_games'] += 1; return False
    changed = False
    for h, r in zip(hits, rows):
        cur = con.execute('SELECT route FROM combo_routes WHERE hit_id=?', (h[0],)).fetchone()
        new = r.get('route')
        if cur and new is not None and cur[0] != new:
            # only the SJC steps: the new route without them must be the stored one (another difference would be a re-analysis
            # of something else, left alone and counted)
            st = [x for x in new.split(' > ') if x != 'SJC']
            if CR.folded(' > '.join(st)) == CR.folded(cur[0]):   # T-267: repeats are steps now, and may not be in the stored one yet
                con.execute('UPDATE combo_routes SET route=? WHERE hit_id=?', (new, h[0])); n['routes_sjc_added'] += 1
            else:
                n['routes_other_diff'] += 1
        # a hit on C. Viper during a super jump: its lens / situation now read as a hit on a jump
        if r.get('victim_state') == 'SJUMP' and (h[4], h[5], h[6]) != (r.get('lens'), r.get('situation'), r.get('victim_state')):
            con.execute('UPDATE hits SET lens=?, situation=?, victim_state=? WHERE hit_id=?', (r.get('lens'), r.get('situation'), r.get('victim_state'), h[0]))
            n['hits_relabelled'] += 1; n[f"hits_lens_was_{h[4]}"] += 1; changed = True
    return changed


def backfill(db, workers=None, steps=None, quiet=False):
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    steps = steps or STEPS
    say = (lambda *a: None) if quiet else (lambda *a: print(*a, flush=True))
    out = {}
    con = sqlite3.connect(db); STORE.ensure(con, db)
    games = _games(con)
    vsets = sorted({g[0] for g in games if SJ_CHAR in (g[6], g[7])})
    allsets = sorted({g[0] for g in games})
    con.close()
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    if 'analyze' in steps:
        import paths
        con = sqlite3.connect(db)
        jobs = []
        for g in games:
            p = g[3] if g[3] and os.path.exists(g[3]) else paths.find_capture(g[3] or g[1]) or paths.find_capture(g[1])
            if p: jobs.append((g[1], p, g[2]))
        meta = {g[1]: g for g in games}
        n = C.Counter(); lens_sets = C.defaultdict(set)
        with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
            for i, (rid, res, err) in enumerate(ex.map(_analyze, jobs, chunksize=4), 1):
                _chunk(con)
                if err: n['errors'] += 1; say('skip', rid, err); continue
                g = meta[rid]
                if _apply(con, g, res, n): lens_sets[g[0]].update((g[4], g[5]))
                if i % 100 == 0: con.commit(); say(f'analyze: {i}/{len(jobs)} games')
        for sk, ps in lens_sets.items(): _lens_recount(con, sk, ps)
        con.commit(); con.close()
        n['games'] = len(jobs); n['lens_sets'] = len(lens_sets)
        out['analyze'] = dict(n); say('analyze:', out['analyze'])

    def per_set(name, fn, keys):
        if name not in steps: return
        tot = C.Counter()
        for i, k in enumerate(keys, 1):
            r = fn(k)
            if isinstance(r, dict): tot.update({a: b for a, b in r.items() if isinstance(b, (int, float))})
            if i % 25 == 0: say(f'{name}: {i}/{len(keys)} sets')
        out[name] = dict(tot, sets=len(keys)); say(f'{name}:', out[name])

    import turns_backfill, shared_core_structure, capture_extras
    from . import install, wakeup, burnout, safejump, roundstart, tickthrow, spots, sweeps, reversal
    per_set('turns', lambda k: turns_backfill.backfill(db, k, workers), vsets)
    per_set('install', lambda k: install.backfill(db, k, workers, quiet=True), vsets)
    if 'structure' in steps:
        con = sqlite3.connect(db)
        for k in vsets: shared_core_structure.store(con, k)
        con.commit(); con.close(); out['structure'] = dict(sets=len(vsets)); say('structure:', out['structure'])
    per_set('wakeup', lambda k: wakeup.backfill(db, k, workers, quiet=True), vsets)
    per_set('burnout', lambda k: burnout.backfill(db, k, workers, quiet=True), vsets)
    per_set('safejump', lambda k: safejump.backfill(db, k, workers, quiet=True, recalibrate=False), vsets)
    if 'extras' in steps:
        con = sqlite3.connect(db)
        rids = [g[1] for g in games]
        con.executemany('DELETE FROM capture_extras_done WHERE replay_id=?', [(r,) for r in rids]); con.commit(); con.close()
        nn, sk_, _ = capture_extras.process(db, allsets, quiet=True)
        out['extras'] = dict(games=nn, skipped=sk_); say('extras:', out['extras'])
    per_set('roundstart', lambda k: roundstart.backfill(db, k, quiet=True), allsets)
    per_set('tickthrow', lambda k: tickthrow.backfill(db, k, quiet=True), vsets)
    per_set('spots', lambda k: spots.backfill(db, k, quiet=True), vsets)
    per_set('sweeps', lambda k: sweeps.backfill(db, k, quiet=True), vsets)
    if 'jumps' in steps:   # jump_ins and their counters (both players' jump-ins in a C. Viper set); other sets got jump_type 'jump' from 0014
        import defense_backfill
        for k in vsets: defense_backfill.backfill(db, k, True, workers or 1)
        out['jumps'] = dict(sets=len(vsets))
    if 'rescore' in steps:
        con = sqlite3.connect(db)
        reversal.rescore(con, vsets); con.commit(); con.close()
        out['rescore'] = dict(sets=len(vsets)); say('rescore: done')
    return out


# ---------------------------------------------------------------- reading it back

def show(con, set_key, player=None):
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key=?', (sk,)))
    L = [f'Super jumps and Drive by category, {sk}']
    q = 'SELECT replay_id, round, round_timer, jumper_id, direction, jump_type, cancel_from, jump_attack, result, defender_free FROM jump_ins WHERE set_key=? AND jump_type=?'
    for rid, rd, t, j, d, jt, cf, ja, res, free in sorted(con.execute(q, (sk, 'super jump')), key=lambda r: (gno.get(r[0]) or 0, r[1], -(r[2] or 0))):
        if player and names.get(j) != player: continue
        L.append(f"  G{gno.get(rid)} R{rd} @{t}  {names.get(j)}: {'C. Viper super jump cancel from ' + cf if cf else 'C. Viper super jump (neutral)'} "
                 f"{d}, {ja or 'no air attack'} -> {res}{'' if free else ' (defender busy)'}")
    for (route,) in con.execute("SELECT route FROM combo_routes WHERE set_key=? AND route LIKE '%SJC%'", (sk,)):
        L.append(f'  route: C. Viper {route}')
    for p, *v in con.execute('SELECT player_id, ' + ', '.join(f'ROUND(SUM({c}), 2)' for c, _ in DRIVE_COLS) + ', COUNT(*) FROM resources WHERE set_key=? GROUP BY player_id', (sk,)):
        L.append(f"  {names.get(p)}: " + ', '.join(f'{lab} {x}' for (_, lab), x in zip(DRIVE_COLS, v[:-1])) + f' bars over {v[-1]} rounds')
    return '\n'.join(L)


def table(con, me=None):
    """C. Viper's numbers per round, as player (left out: the configured player) and against her: jumps by type, anti-airs,
    Drive by category, Drive Rush events. For sf6-character-notes."""
    side = {}
    for rid, p1, p2, c1, c2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games'):
        side[(rid, p1)] = (c1, c2); side[(rid, p2)] = (c2, c1)
    T = C.defaultdict(C.Counter)
    keys = ('rounds', 'jumps_in', 'jumps_in_anti_aired', 'super_jump_cancels', 'super_jumps_raw', 'jump_ins', 'jump_ins_free', 'jump_ins_anti_aired',
            'raw_drive_rush', 'pressure_drive_rush_cancel', 'combo_drive_rush_cancel', 'anti_airs')
    for rid, p, ch, m, v in con.execute('SELECT replay_id, player_id, character, metric, value FROM game_stats WHERE metric IN (%s)' % ','.join('?' * len(keys)), keys):
        if p == me: continue
        c, o = side.get((rid, p), (ch, None))
        if c == SJ_CHAR: T['as'][m] += v or 0
        if o == SJ_CHAR: T['vs'][m] += v or 0
        T['all'][m] += v or 0
    U = C.defaultdict(C.Counter)
    for rid, p, mv, n in con.execute('SELECT replay_id, player_id, move, n FROM usage'):
        if p == me: continue
        c, _ = side.get((rid, p), (None, None))
        grp = 'as' if c == SJ_CHAR else 'all'
        for g in {grp, 'all'}: U[g][mv] += n
    R = C.defaultdict(C.Counter)
    for rid, p, *v in con.execute('SELECT replay_id, player_id, ' + ', '.join(c for c, _ in DRIVE_COLS) + ' FROM resources'):
        if p == me: continue
        c, _ = side.get((rid, p), (None, None))
        for g in ({'as', 'all'} if c == SJ_CHAR else {'all'}):
            R[g]['rounds'] += 1
            for (col, _), x in zip(DRIVE_COLS, v): R[g][col] += x or 0
    pr = lambda g, k: T[g][k] / max(1, T[g]['rounds'])
    pct = lambda a, b: f'{100 * a / b:.0f}%' if b else '-'
    L = ['C. Viper per round (the configured player left out)', '',
         '| | C. Viper players | against C. Viper | everyone |', '|---|---|---|---|']
    L.append(f"| Rounds | {T['as']['rounds']:,.0f} | {T['vs']['rounds']:,.0f} | {T['all']['rounds']:,.0f} |")
    for lab, k in (('Jump-ins (no super jump cancels)', 'jumps_in'), ('  of them raw super jumps', 'super_jumps_raw'), ('Super jump cancels', 'super_jump_cancels'),
                   ('Raw Drive Rush', 'raw_drive_rush'), ('Pressure Drive Rush cancels', 'pressure_drive_rush_cancel'), ('Combo Drive Rush cancels', 'combo_drive_rush_cancel'),
                   ('Anti-airs landed', 'anti_airs')):
        L.append(f"| {lab} | {pr('as', k):.2f} | {pr('vs', k):.2f} | {pr('all', k):.2f} |")
    L.append(f"| Own jump-ins anti-aired | {pct(T['as']['jumps_in_anti_aired'], T['as']['jumps_in'])} | {pct(T['vs']['jumps_in_anti_aired'], T['vs']['jumps_in'])} | {pct(T['all']['jumps_in_anti_aired'], T['all']['jumps_in'])} |")
    L.append(f"| Jump-ins faced anti-aired, when free | {pct(T['as']['jump_ins_anti_aired'], T['as']['jump_ins_free'])} | {pct(T['vs']['jump_ins_anti_aired'], T['vs']['jump_ins_free'])} | {pct(T['all']['jump_ins_anti_aired'], T['all']['jump_ins_free'])} |")
    ur = lambda g, mv: U[g][mv] / max(1, T[g if g != 'vs' else 'all']['rounds'])
    L += ['', 'Move usage per round (starts): C. Viper players vs everyone',
          f"  forward jumps {ur('as', 'BAS_JUMP_F_START'):.2f} vs {ur('all', 'BAS_JUMP_F_START'):.2f}; neutral {ur('as', 'BAS_JUMP_N_START'):.2f} vs {ur('all', 'BAS_JUMP_N_START'):.2f}; "
          f"back {ur('as', 'BAS_JUMP_B_START'):.2f} vs {ur('all', 'BAS_JUMP_B_START'):.2f}; super jump starts F {ur('as', 'BAS_Hi_JUMP_F_START'):.2f} / N {ur('as', 'BAS_Hi_JUMP_N_START'):.2f}; "
          f"Drive Rush {ur('as', 'Drive Rush'):.2f} vs {ur('all', 'Drive Rush'):.2f}; Drive Parry {ur('as', 'Drive Parry'):.2f} vs {ur('all', 'Drive Parry'):.2f}",
          '', 'Drive spent per round (bars): C. Viper players vs everyone',
          '  ' + '; '.join(f"{lab} {R['as'][c] / max(1, R['as']['rounds']):.2f} vs {R['all'][c] / max(1, R['all']['rounds']):.2f}" for c, lab in DRIVE_COLS)]
    return '\n'.join(L)
