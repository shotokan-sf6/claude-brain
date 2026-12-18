"""Rekka chains (T-110, shog 2026-12-17, K1-K10; Jamie first, the table generic).

A rekka is a special with follow-up presses (stages). One `rekka_chains` row per attempt: who, when, the first stage's
label (the analyzer's, with its strength), strength, enhanced, branch, the last stage reached, and per stage what it did
and what the defender did after it. Facts, from the capture, written by the ingest step 'rekka' (inside its savepoint, T-85);
nothing else writes the table.

  REKKAS      the per-character definition, the one place a rekka is described: the game's action ids of each stage
              -> (stage 1-3, branch 'punch' / 'kick' / None, strength). Ids, because the move list's animation names
              carry no strength (Jamie's 900 / 904 / 908 / 912 are all SPA2_P); checked against the names and the wiki's
              block advantage (T-110: -6 L/M/H, -3 OD, -15 kick 2 measured). Jamie only for now (K4); other characters
              get their own tickets (K8).
  chain       starts on a stage-1 id; each later id of a higher stage is the next stage (a second id of the same stage,
              e.g. Jamie 918 / 919, is the same stage); a stage-1 id inside a chain starts a new chain.
  strength    from the first stage's id (L / M / H / OD). enhanced: the first stage's name is the game's enhanced version
              (shared_core_analyze.ENHANCED_EX, Jamie SPA2_EX_*; K9: from the name; the drink level is T-111).
  branch      punch / kick from stage 2's id; 'none' when the chain stopped at stage 1.
  s<n>_result hit (a hit row by the attacker in the stage's window), blocked (the defender's blockstun rose), parried (no
              hit or block, the defender in PARRY while the attacker froze in hitstop), interrupted (the attacker was hit
              or grabbed before the stage made contact), whiffed (none of these).
  s<n>_adv    measured advantage of the chain's last stage when it was blocked or hit and the attacker simply recovered:
              the defender's first free frame minus the attacker's (shared_core_turns' after_block rule; on hit only when
              the defender was not knocked down and no further hit followed). NULL on earlier stages (cancelled into the
              next one) and when the attacker was hit first.
  s<n>_def    after a blocked stage, what the defender did from their first free frame (shared_core_turns._defender_action,
              30 frames, ended by the next stage's contact): 'hit by next stage' (the next stage hit them, whatever they
              did), 'pressed' (a button, special, super, throw or throw tech), 'waited' (held: blocked the next stage or did
              nothing), 'jumped', 'parried', 'backdashed', 'drive rush', or 'no gap' (the next stage, or another move the attacker cancelled into, hit or was blocked
              before the defender was free: no choice to make). s<n>_def_move: the move pressed; s<n>_def_won: 1 when that
              press hit the attacker before the attacker hit them (within 90 frames), else 0 (NULL when not pressed).
  last_blocked the last stage that was blocked (NULL when none).

Counters (game_stats / set_stats, registry group Offense / Defense; only in games with a rekka character):
  attacker  rk_n (chains), rk_stop1 / rk_stop2 / rk_stop3 (chains whose last stage was 1 / 2 / 3)
  defender  rkd_s<n>_n (blocked stage n with a gap: the base), rkd_s<n>_press, rkd_s<n>_wait, rkd_s<n>_hit (n = 1, 2;
            the next stage hit them), for n = 1..3

  facts_from_capture(path, loaded)   one game's chains (side names), no database
  store(con, set_key, facts=)        the ingest step 'rekka'
  backfill(db, only, workers)        every set with a rekka character, from the captures (cli.py rekka backfill)
  show(con, set_key, player)         one set's chains, for a review
  table(con, char, ...)              stop shares and defender choices per stage, pooled

  py tools\\cli.py rekka backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME|CFN] | table [--char C] [--player CFN|NAME]
"""
import collections as C
import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

OTHER = {'p1': 'p2', 'p2': 'p1'}


def _jamie():
    st = {}
    for sid, strength in zip((900, 904, 908, 912), 'L M H OD'.split()):   # hit 1, then punch 2 / 3 at +1 / +2
        st[sid] = (1, None, strength); st[sid + 1] = (2, 'punch', strength); st[sid + 2] = (3, 'punch', strength)
    for k2, strength in zip((917, 921, 925, 929), 'L M H OD'.split()):   # kick 2, then kick 3 (two ids each)
        st[k2] = (2, 'kick', strength); st[k2 + 1] = (3, 'kick', strength); st[k2 + 2] = (3, 'kick', strength)
    # the enhanced rekka (SPA2_EX_*): hit 1 at L / M / H / OD position; 938 / 939 punch 2 / 3 after L / M / H, 942 / 943 after OD
    st.update({934: (1, None, 'L'), 935: (1, None, 'M'), 936: (1, None, 'H'), 941: (1, None, 'OD'),
               938: (2, 'punch', None), 939: (3, 'punch', None), 942: (2, 'punch', 'OD'), 943: (3, 'punch', 'OD')})
    return st


# character -> {'move': the special's name, 'stages': {game action id: (stage, branch, strength)}}
REKKAS = {
    'Jamie': {'move': 'Freeflow Strikes', 'stages': _jamie()},   # 236P, ~6P, ~6P~6P, ~6K, ~6K~6K (T-110)
}
STAGES = 3
HIT_ST = {'DAMAGE', 'HOLD'}
DOWN_ST = {'DOWN', 'NOKI', 'GETUP', 'UKEMI', 'SLEEP'}
WON_WINDOW = 90   # frames after the defender's first free frame in which their press must land first (s<n>_def_won)
DEF_NAME = {'press': 'pressed', 'throw tech': 'pressed', 'held': 'waited', 'jump': 'jumped', 'parry': 'parried',
            'backdash': 'backdashed', 'drive rush': 'drive rush'}

STAGE_COLS = ('result', 'adv', 'def', 'def_move', 'def_won')
COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'frame', 'player_id', 'opp_id', 'char', 'opp_char', 'move', 'strength',
        'enhanced', 'branch', 'last_stage', 'last_blocked', 'distance') + \
       tuple(f's{n}_{c}' for n in range(1, STAGES + 1) for c in STAGE_COLS)
KEYS_ATT = ('rk_n', 'rk_stop1', 'rk_stop2', 'rk_stop3')
KEYS_DEF = tuple(k for n in range(1, STAGES + 1) for k in (f'rkd_s{n}_n', f'rkd_s{n}_press', f'rkd_s{n}_wait') +
                 ((f'rkd_s{n}_hit',) if n < STAGES else ()))
KEYS = KEYS_ATT + KEYS_DEF


def is_rekka_char(char):
    return char in REKKAS


def _gid(a):
    """The game's action id: label_capture remaps strength-labelled ids to 7x00000 + id and OD later phases to 900000 + id."""
    return None if a is None else (a % 100000 if a >= 900000 else a)


def facts_from_capture(path, loaded=None):
    """One game's capture -> [chain dict] (sides 'p1' / 'p2'). loaded: (d, char, names) when already labelled."""
    import shared_core_analyze as A
    import shared_core_turns as T
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr = d['frames']; N = len(fr)
    if not fr or not any(is_rekka_char(char.get(s)) for s in ('p1', 'p2')): return []
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    hits_at = C.defaultdict(list)
    for h in d.get('hits') or []:
        k = fidx.get(h.get('frame'))
        if k is not None: hits_at[k].append(h)
    st_ = lambda k, s: fr[k][s].get('act_st_name')
    raw = lambda k, s: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    out = []
    for s in ('p1', 'p2'):
        R = REKKAS.get(char.get(s))
        if not R: continue
        o, ids = OTHER[s], R['stages']
        gid = lambda k: _gid(fr[k][s].get('action_id'))

        def first_hit(k0, k1, by):
            """Frame index of the first hit by side `by` in [k0, k1), else None."""
            for t in range(k0, min(N, k1)):
                if any(h.get('attacker') == by for h in hits_at.get(t, ())): return t
            return None

        k = 1
        while k < N:
            a = gid(k)
            if not (a in ids and ids[a][0] == 1 and gid(k - 1) != a):
                k += 1; continue
            # walk the chain's stages
            stages, j, rnd = [], k, fr[k]['round']
            while j < N and fr[j]['round'] == rnd:
                aa = gid(j)
                if aa not in ids: break
                stg = ids[aa][0]
                if not stages:
                    stages.append(dict(aid=aa, stage=stg, branch=ids[aa][1], start=j))
                elif aa != stages[-1]['aid']:
                    if stg == 1: break                               # a new chain
                    if stg > stages[-1]['stage']:
                        stages.append(dict(aid=aa, stage=stg, branch=ids[aa][1], start=j))
                    elif stg < stages[-1]['stage']: break
                    else: stages[-1]['aid'] = aa                     # same stage, another id (Jamie 918 -> 919)
                j += 1
            end = j
            for si, sg in enumerate(stages):
                stop = stages[si + 1]['start'] if si + 1 < len(stages) else end
                sg.update(stop=stop, result=None, contact=None, adv=None, dfree=None, def_=None, def_move=None, def_won=None)
                last = si + 1 == len(stages)
                for t in range(sg['start'], stop):
                    if any(h.get('attacker') == s for h in hits_at.get(t, ())):
                        sg.update(result='hit', contact=t); break
                    if t > 0 and (fr[t][o].get('blockstun') or 0) > (fr[t - 1][o].get('blockstun') or 0):
                        sg.update(result='blocked', contact=t); break
                    if st_(t, s) in HIT_ST or any(h.get('attacker') == o for h in hits_at.get(t, ())):
                        sg.update(result='interrupted'); break
                if sg['result'] is None:
                    if last and end < N and fr[end]['round'] == rnd and (st_(end, s) in HIT_ST or any(h.get('attacker') == o for h in hits_at.get(end, ()))):
                        sg['result'] = 'interrupted'
                    elif any(st_(t, o) == 'PARRY' and (fr[t][s].get('hitstop') or 0) > 0 for t in range(sg['start'], stop)):
                        sg['result'] = 'parried'
                    else:
                        sg['result'] = 'whiffed'
            # after each blocked stage: the defender's first free frame, their choice, and the last stage's advantage
            for si, sg in enumerate(stages):
                nxt = stages[si + 1] if si + 1 < len(stages) else None
                last = nxt is None
                if sg['result'] == 'blocked':
                    F = None
                    for t in range(sg['contact'] + 1, min(N, sg['contact'] + 120)):
                        if fr[t]['round'] != rnd: break
                        if nxt and nxt['contact'] is not None and t >= nxt['contact']: break
                        if (fr[t][o].get('blockstun') or 0) == 0 and (fr[t][o].get('hitstop') or 0) == 0 and st_(t, o) not in HIT_ST:
                            F = t; break
                    sg['dfree'] = F
                    if F is None:   # still in blockstun when the next stage (or another move: Jamie 914 > SA2) made contact
                        sg['def_'] = 'no gap'
                    else:
                        act, mv, _, _, _ = T._defender_action(fr, o, F, mn, char, A.mname, A.pretty)
                        sg['def_'] = DEF_NAME.get(act, act)
                        if sg['def_'] == 'pressed':
                            sg['def_move'] = mv
                            th, ts = first_hit(F, F + WON_WINDOW, o), first_hit(F, F + WON_WINDOW, s)
                            sg['def_won'] = int(th is not None and (ts is None or th < ts))
                        if nxt and nxt['result'] == 'hit':
                            sg['def_'] = 'hit by next stage'
                if last and sg['result'] in ('blocked', 'hit') and sg['contact'] is not None:
                    af = None   # the attacker's first free frame (the move simply recovered)
                    for t in range(sg['contact'], min(N, sg['contact'] + 150)):
                        if fr[t]['round'] != rnd: break
                        x = st_(t, s)
                        if x in HIT_ST: break
                        if x in T.FREE: af = t; break
                        if gid(t) not in ids and x in T.ACT: break   # cancelled into another move
                    kf = None
                    if sg['result'] == 'blocked':
                        kf = sg['dfree']
                    else:   # on hit: the defender out of hitstun, on their feet, with no further hit by the attacker
                        for t in range(sg['contact'] + 1, min(N, sg['contact'] + 150)):
                            if fr[t]['round'] != rnd or st_(t, o) in DOWN_ST: break
                            if t > sg['contact'] + 1 and any(h.get('attacker') == s for h in hits_at.get(t, ())): break
                            if (fr[t][o].get('hitstun') or 0) == 0 and (fr[t][o].get('hitstop') or 0) == 0 and st_(t, o) in T.FREE:
                                kf = t; break
                    if af is not None and kf is not None:
                        sg['adv'] = kf - af
            k0 = stages[0]['start']
            first_raw = raw(k0, s)
            blocked = [sg['stage'] for sg in stages if sg['result'] == 'blocked']
            ch = dict(side=s, round=fr[k0]['round'] + 1, round_timer=fr[k0].get('round_timer'), frame=fr[k0].get('i'),
                      move=A.pretty(first_raw, char[s]) if first_raw else R['move'],
                      strength=ids[stages[0]['aid']][2] if stages else None,
                      enhanced=int(A.enhanced_name(first_raw, char[s])),
                      branch=next((sg['branch'] for sg in stages if sg['branch']), 'none'),
                      last_stage=stages[-1]['stage'], last_blocked=max(blocked) if blocked else None,
                      distance=round(abs((fr[k0][s].get('posX') or 0) - (fr[k0][o].get('posX') or 0)), 3))
            for sg in stages:
                n = sg['stage']
                ch.update({f's{n}_result': sg['result'], f's{n}_adv': sg['adv'], f's{n}_def': sg['def_'],
                           f's{n}_def_move': sg['def_move'], f's{n}_def_won': sg['def_won']})
            out.append(ch)
            k = max(end, k + 1)
    return out


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no',
                       (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def counters(rows):
    """{(replay_id, player_id): {KEYS counter: value}}: attacker counters for the rekka player, defender counters for the opponent."""
    out = {}
    for r in rows:
        a = out.setdefault((r['replay_id'], r['player_id']), dict.fromkeys(KEYS, 0))
        dfn = out.setdefault((r['replay_id'], r['opp_id']), dict.fromkeys(KEYS, 0))
        a['rk_n'] += 1
        a[f"rk_stop{r['last_stage']}"] += 1
        for n in range(1, STAGES + 1):
            if r.get(f's{n}_result') != 'blocked': continue
            d = r.get(f's{n}_def')
            if d in (None, 'no gap'): continue
            dfn[f'rkd_s{n}_n'] += 1
            if d == 'pressed': dfn[f'rkd_s{n}_press'] += 1
            elif d == 'waited': dfn[f'rkd_s{n}_wait'] += 1
            elif d == 'hit by next stage' and n < STAGES: dfn[f'rkd_s{n}_hit'] += 1
    return out


def build_rows(set_key, rid, pid, chs, facts):
    rows = []
    for b in facts:
        s, o = b['side'], OTHER[b['side']]
        r = {c: b.get(c) for c in COLS}
        r.update(set_key=set_key, replay_id=rid, player_id=pid[s], opp_id=pid[o], char=chs[s], opp_char=chs[o])
        rows.append(r)
    return rows


def _write(con, set_key, rows, charof):
    """rekka_chains rows + counters. charof: {(replay_id, player_id): char} for the games with a rekka character only."""
    con.execute('DELETE FROM rekka_chains WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO rekka_chains ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r.get(c) for c in COLS) for r in rows])
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM game_stats WHERE set_key = ? AND metric IN ({q})', (set_key, *KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND metric IN ({q})', (set_key, *KEYS))
    if not charof: return
    per_game = counters(rows)
    for key in charof:
        per_game.setdefault(key, dict.fromkeys(KEYS, 0))
    tot = C.defaultdict(lambda: C.defaultdict(float))
    for (rid, p), m in per_game.items():
        if (rid, p) not in charof: continue
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, charof[(rid, p)], k, v) for k, v in m.items()])
        for k, v in m.items(): tot[p][k] += v
    for p in {p for (_, p) in charof}:
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, tot[p].get(k, 0)) for k in KEYS])


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: the set's games with a rekka character -> rekka_chains + counters. Returns the rows. Games without
    one are not read (and a set without one only has stale rows removed)."""
    rows, charof = [], {}
    for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, set_key):
        if not (is_rekka_char(c1) or is_rekka_char(c2)): continue
        charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        if facts is not None and rid in facts:
            f = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: continue
            f = facts_from_capture(path)
        rows += build_rows(set_key, rid, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2}, f)
    _write(con, set_key, rows, charof)
    return rows


# ---------------------------------------------------------------- backfill (sets with a rekka character, from the captures)

def _job(args):
    rid, path = args
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        return rid, facts_from_capture(path), None
    except Exception as e:
        return rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill rekka_chains and the rk_* / rkd_* counters for every set with a rekka character (or one set) from the captures,
    without a re-analysis. The labels come from the current analyzer (label_capture). Back up first."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    chars = sorted(REKKAS)
    q = (f"SELECT set_key, replay_id, capture_file FROM games WHERE (p1_char IN ({','.join('?' * len(chars))}) OR p2_char IN ({','.join('?' * len(chars))}))"
         + (' AND set_key = ?' if only else '') + ' ORDER BY set_key, game_no')
    jobs, sets_of, miss = [], C.defaultdict(list), 0
    for sk, rid, cap in con.execute(q, (*chars, *chars) + ((only,) if only else ())):
        p = _capture_path(rid, cap)
        if p: jobs.append((rid, p)); sets_of[sk].append(rid)
        else: miss += 1
    facts = {}
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, f, err) in enumerate(ex.map(_job, jobs, chunksize=2), 1):
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            facts[rid] = f
    n = rows = 0
    for sk, rids in sets_of.items():
        rows += len(store(con, sk, facts={r: facts[r] for r in rids if r in facts})); n += 1
        if n % 100 == 0: con.commit()
    con.commit(); con.close()
    return dict(sets=n, games=len(facts), chains=rows, skipped=miss)


# ---------------------------------------------------------------- reading it back

def _row_dicts(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join(COLS)} FROM rekka_chains {where} ORDER BY set_key, replay_id, frame", args)
    return [dict(zip(COLS, r)) for r in cur]


def _player(con, player):
    if not player: return None
    r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ? ORDER BY cfn_id = ? DESC', (player, player, player)).fetchone()
    return r[0] if r else -1


def show(con, set_key, player=None):
    """Text: one set's rekka chains, game by game (player = a name or CFN: only theirs)."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = _player(con, player)
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    rows = sorted((r for r in _row_dicts(con, 'WHERE set_key = ?', (sk,)) if pid is None or r['player_id'] == pid),
                  key=lambda r: (gno.get(r['replay_id']) or 0, r['frame']))
    if not rows: return f'{sk}: no rekka chains'
    L = [f'{sk}: {len(rows)} rekka chains']
    for r in rows:
        parts = []
        for n in range(1, r['last_stage'] + 1):
            x = r[f's{n}_result']
            if x is None: continue
            t = f"{n}:{x}" + (f" ({r[f's{n}_adv']:+d})" if r[f's{n}_adv'] is not None else '')
            if r[f's{n}_def']:
                t += f" -> {names.get(r['opp_id'])} {r[f's{n}_def']}" + (f" {r[f's{n}_def_move']}" if r[f's{n}_def_move'] else '') + \
                     (' (won)' if r[f's{n}_def_won'] else '')
            parts.append(t)
        L.append(f"  G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {names.get(r['player_id'])} ({r['char']}) {r['move']}"
                 f"{' enhanced' if r['enhanced'] else ''}, branch {r['branch']}, stage {r['last_stage']}, {r['distance'] / 2:.2f} sq: " + '; '.join(parts))
    return '\n'.join(L)


def _pct(a, b):
    return f'{100 * a / b:.0f}% ({a}/{b})' if b else '-'


def table(con, char=None, player=None):
    """Text: stop shares (attacker) and the defender's choice after each blocked stage, pooled over the rows."""
    where, args = [], []
    if char: where.append('char = ?'); args.append(char)
    pid = _player(con, player)
    if pid is not None: where.append('(player_id = ? OR opp_id = ?)'); args += [pid, pid]
    rows = _row_dicts(con, ('WHERE ' + ' AND '.join(where)) if where else '', tuple(args))
    if not rows: return 'no rekka chains'
    m = counters([dict(r, opp_id=-2, player_id=-1) for r in rows])
    att = C.Counter(); dfn = C.Counter()
    for (_, p), v in m.items():
        (att if p == -1 else dfn).update(v)
    n = att['rk_n']
    L = [f"{n} rekka chains ({char or 'every character'}{', player ' + player if player else ''})",
         f"  stopped at stage 1 {_pct(att['rk_stop1'], n)}, 2 {_pct(att['rk_stop2'], n)}, 3 {_pct(att['rk_stop3'], n)}",
         f"  branch: " + ', '.join(f'{b} {c}' for b, c in C.Counter(r['branch'] for r in rows).most_common()),
         '  the defender after a blocked stage (with a gap):']
    for s in range(1, STAGES + 1):
        b = dfn[f'rkd_s{s}_n']
        L.append(f"    stage {s}: n {b}, pressed {_pct(dfn[f'rkd_s{s}_press'], b)}, waited {_pct(dfn[f'rkd_s{s}_wait'], b)}"
                 + (f", hit by stage {s + 1} {_pct(dfn[f'rkd_s{s}_hit'], b)}" if s < STAGES else ''))
    return '\n'.join(L)
