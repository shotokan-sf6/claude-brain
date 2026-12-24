"""Burnout events (shog, 2026-12-16 via Discord; spec in work\\proposals\\concept-ideas.md, "Burnout events and a game-state
timeline", part 1).

One `burnout_events` row per burnout (facts, from the capture): when it started (round, round timer, frame), who burnt out,
what emptied the gauge, both players' state at that frame (shotokan/gamestate.py state_at, the definitions the future
game-state timeline will share), when the player recovered, what happened during the burnout and how the round ended.

  burnout     a run of frames with the capture's burnout flag set (the analyzer's events 'burnout' / 'lethal burnout').
              lethal = 1 when the burnout started inside the player's own combo and that combo killed
              (shared_core_analyze.lethal_burnout_at; not counted as a burnout anywhere, so the counters skip it).
  cause       decided from the Drive drop that emptied the gauge (the frame the flag starts):
                hit    the player was being hit on that frame (DAMAGE / HOLD, or a hit on them within 2 frames):
                       detail 'Drive Impact' (the hit or its combo's starter was a Drive Impact), 'punish counter' (the combo
                       started with a punish counter, whose hits all take Drive; the counter flags exist from capture v3.6,
                       so older captures' punish counters read 'other'), 'throw' (throws and command grabs take Drive),
                       else 'other'
                spend  the player's own action spent it: 'Drive Rush', 'OD' (any Drive drop on a special: an OD with
                       under 2 bars left drains only what is left, so the analyzer's 2-bar OD label can miss it), 'Drive Parry',
                       'Drive Reversal', 'Drive Impact' (by the analyzer's move names), else 'other'
                block  the player was blocking (DEF or blockstun, not acting): detail 'Drive Impact', 'special', 'super' or
                       'normal' by the opponent's move
              cause_move names the move with its character ("Ryu Hadoken (H)"): the opponent's for hit / block, the player's
              for spend. cause_drive: bars of the drop that emptied the gauge.
  state       own_* / opp_* at the burnout frame: health, max health, white (recoverable) health, Drive (the opponent's;
              the player's own is 0), super, distance to the wall behind, cornered; distance; health_lead (percentage points
              of each player's own maximum, own - opp; gamestate.health_lead); opp_burnout.
  recovery    recovery_frame: the capture frame the flag clears in the same round (NULL when the round ended first; a
              flag that clears in the frames after the round's end is no recovery, T-195);
              duration: frames burnt out (to recovery, or to the round's last fight frame); ended: recovered / ko / time.
  during      frames after the burnout frame until recovery: dmg_taken / dmg_dealt (life drops, recoverable damage
              included), chip (life lost while blocking, not hit), chip_ko (the player's life reached 0 on a chip frame),
              di_stuns (the opponent's Drive Impacts started during the burnout that stunned the player: the capture's stun
              flag (dizzy, v3.6+) rising within DI_STUN_WINDOW frames; older captures: blocked, then put into a hit state),
              di_stun_kind ('wall splat' when the player was within WALL_SPLAT units of the wall behind them in the stun,
              else 'crumple'; 'both' when there were both). A Drive Impact blocked midscreen while burnt out gives long
              blockstun, not a stun; the stun is the wall splat near the wall, or a crumple from a Drive Impact hit.
  round_won   1 / 0 for the burnt-out player (capture round_results by side; the life rule for captures without them),
              NULL when the round has no winner.

Counters per player and game (game_stats / set_stats, registry group Drive; lethal burnouts left out, as `burnouts`):
  bo_n (= set_stats burnouts), bo_block / bo_spend / bo_hit and their details, bo_decided / bo_lost (rounds decided / lost
  after a burnout, one per burnout), bo_lead / bo_lead_lost (burnouts with a health lead of LEAD+ points), bo_dmg_taken,
  bo_dmg_dealt, bo_chip, bo_chip_ko, bo_di_stun, bo_secs.

  facts_from_capture(path)      one game's burnouts (side names), no database
  store(con, set_key)           the ingest step 'burnout': burnout_events rows + counters for the set
  backfill(db, only, workers)   every set from its captures (cli.py burnout backfill; backs up first)
  show(con, set_key, player)    one set's burnouts, for a review
  table(con, ...)               round loss after a burnout by health lead band (+ the not-burnt-out control from captures)

  py tools\\cli.py burnout backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME] | table [--player CFN|NAME] [--char C] [--control]
"""
import collections as C
import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from . import gamestate as G

LEAD = 5.0                  # health lead (percentage points) that counts as leading
WALL_SPLAT = 0.6            # units from the wall behind during a Drive Impact stun: a wall splat, else a crumple
DI_BLOCK_WINDOW = 45        # frames after the opponent's Drive Impact starts within which the player blocks it
DI_STUN_WINDOW = 100        # frames after it starts within which the stun begins (about 51 after a blocked one; 85 seen)
BLOCK_ST = {'DEF'}
HIT_ST = {'DAMAGE', 'HOLD'}
ACT_ST = {'SPECIAL', 'SUPER', 'PARRY', 'ATCK', 'DASH', 'CATCH'}

COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'frame', 'player_id', 'opp_id', 'char', 'opp_char', 'lethal',
        'cause', 'cause_detail', 'cause_move', 'cause_drive',
        'own_hp', 'own_hp_max', 'own_hp_white', 'own_super', 'own_wall', 'own_cornered',
        'opp_hp', 'opp_hp_max', 'opp_hp_white', 'opp_drive', 'opp_burnout', 'opp_super', 'opp_wall', 'opp_cornered',
        'distance', 'health_lead', 'recovery_frame', 'duration', 'ended',
        'dmg_taken', 'dmg_dealt', 'chip', 'chip_ko', 'di_stuns', 'di_stun_kind', 'round_won')
SPEND_KEYS = {'Drive Rush': 'rush', 'OD': 'od', 'Drive Parry': 'parry', 'Drive Reversal': 'drev', 'Drive Impact': 'di', 'Super Jump': 'sjump', 'other': 'other'}
HIT_KEYS = {'Drive Impact': 'di', 'punish counter': 'pc', 'throw': 'throw', 'other': 'other'}
KEYS = ('bo_n', 'bo_block', 'bo_block_di', 'bo_spend', 'bo_hit') + tuple(f'bo_spend_{v}' for v in SPEND_KEYS.values()) + \
       tuple(f'bo_hit_{v}' for v in HIT_KEYS.values()) + \
       ('bo_decided', 'bo_lost', 'bo_lead', 'bo_lead_lost', 'bo_dmg_taken', 'bo_dmg_dealt', 'bo_chip', 'bo_chip_ko', 'bo_di_stun', 'bo_secs')


def _is_di(raw):
    return bool(raw) and raw.startswith('ATK_CTA') and not raw.startswith(('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'ATK_CTA_4'))


def _drive_cat(lab, raw, dd, st=None):
    """The analyzer's resource categories (shared_core_analyze resources: drive_cat). OD also for any Drive drop on a special
    that isn't a Drive move: an OD with under 2 bars left drains only what is left (and burns the player out), so the
    analyzer's 2-bar OD label misses it (Blanka Vertical Rolling read plain (M))."""
    for k in ('Drive Rush', 'Drive Parry', 'Drive Impact', 'Drive Reversal'):
        if lab.startswith(k): return k
    if raw.startswith('DRIVE_RUSH'): return 'Drive Rush'
    if raw.startswith('BAS_Hi_JUMP'): return 'Super Jump'   # C. Viper's High Jump, 1 bar (2026-12-16; read as OD before)
    if '(OD)' in lab or lab.endswith('_OD') or '_EX' in lab or dd >= 15000 or st == 'SPECIAL': return 'OD'
    return 'other'


def round_winners(fr, info):
    """{round (1-based): 'p1' / 'p2'} from the capture's round_results (by side); the life rule when it has none."""
    out = {}
    rr = info.get('round_results') or []
    if rr:
        for r in rr:
            if r.get('finish_type') and r.get('win_player') in (0, 1):
                out[r['round']] = 'p1' if r['win_player'] == 0 else 'p2'
        return out
    by = C.defaultdict(list)
    for f in fr: by[(f.get('round') or 0) + 1].append(f)
    for rnd, fs in by.items():
        ko = next((f for f in fs if f['p1']['hp'] <= 0 or f['p2']['hp'] <= 0), None)
        if ko:
            if ko['p1']['hp'] <= 0 < ko['p2']['hp']: out[rnd] = 'p2'
            elif ko['p2']['hp'] <= 0 < ko['p1']['hp']: out[rnd] = 'p1'
        elif fs[-1]['round_timer'] is not None and fs[-1]['round_timer'] <= 0 and fs[-1]['p1']['hp'] != fs[-1]['p2']['hp']:
            out[rnd] = 'p1' if fs[-1]['p1']['hp'] > fs[-1]['p2']['hp'] else 'p2'
    return out


def facts_from_capture(path, loaded=None):
    """One game's capture -> [burnout dict] (sides 'p1' / 'p2'). loaded: (d, char, names) when already labelled."""
    import shared_core_analyze as A
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr, info = d['frames'], d['info']
    if not fr: return []
    other = G.OTHER
    raw = lambda s, k: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    lab = lambda s, k: A.pretty(raw(s, k), char[s]) if raw(s, k) else ''
    named = lambda s, text: f'{char[s]} {text}' if text else None
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    hits_on = C.defaultdict(list)          # victim side -> [(frame index, hit)]
    for h in d.get('hits') or []:
        k = fidx.get(h.get('frame'))
        if k is not None: hits_on[h['victim']].append((k, h))
    for v in hits_on.values(): v.sort(key=lambda x: x[0])
    hit_frames = {s: {k for k, _ in v} for s, v in hits_on.items()}
    maxhp = G.max_hp(fr)
    winners = round_winners(fr, info)

    def combo_start(s, k):
        """The hit that started the combo containing the latest hit on s at or before frame index k."""
        prev = [x for x in hits_on.get(s, []) if x[0] <= k]
        if not prev: return None, None
        last = prev[-1]
        for kk, h in reversed(prev):
            if (h.get('attacker_combo_count') or 0) <= 1:
                return kk, h
            if last[0] - kk > 600: break
        return last

    def hit_raw(h):
        a = h.get('attacker')
        aid = h.get('attacker_action_id')
        return (mn.get(a) or {}).get('%04d' % aid, '') if aid is not None else ''

    out = []
    for s in ('p1', 'p2'):
        o = other[s]
        n = 1
        while n < len(fr):
            if not (fr[n][s].get('burnout') and not fr[n - 1][s].get('burnout')):
                n += 1; continue
            k = n
            rnd = fr[k]['round']
            e = k
            while e < len(fr) and fr[e][s].get('burnout') and fr[e]['round'] == rnd: e += 1
            stop = G.fight_stop(fr, k, e)      # the length ends with the round's last fight frame (T-195); damage is read to e
            recovered = stop < len(fr) and fr[stop]['round'] == rnd and not G.fight_over(fr[stop])
            last = stop - 1
            n = e
            # ---- the drop that emptied the gauge (the flag starts on that frame; look back a little when it didn't)
            j = next((j for j in range(k, max(0, k - 30), -1) if (fr[j - 1][s].get('drive') or 0) > (fr[j][s].get('drive') or 0)), k)
            a, pa = fr[j][s], fr[j - 1][s]
            dd = max(0, (pa.get('drive') or 0) - (a.get('drive') or 0))
            st_, pst = a.get('act_st_name'), pa.get('act_st_name')
            hit_here = [h for kk, h in hits_on.get(s, []) if j - 2 <= kk <= j]
            own_raw = raw(s, j) or raw(s, j - 1)
            own_lab = lab(s, j) or lab(s, j - 1)
            cause = detail = move = None
            # a hit recorded on the drop frame only causes it when the player isn't spending on that frame, or the hit itself
            # takes Drive (FocusTgt): E. Honda's OD Sumo Headbutt emptied the gauge on the frame a Ryu 5LK (FocusTgt 0) hit,
            # and the burnout read "hit by Ryu 5LK" (2026-12-16, set D47KPQBDP G3 R1 @84)
            spending = st_ in ACT_ST and dd > 0 and not any(((h.get('victim_hit') or {}).get('FocusTgt') or 0) != 0 for h in hit_here)
            if st_ in HIT_ST or (hit_here and not spending):
                cause = 'hit'
                h = hit_here[-1] if hit_here else None
                ck, ch = combo_start(s, j)
                hr = hit_raw(h) if h else raw(o, j)
                sr = hit_raw(ch) if ch else ''
                if _is_di(hr) or _is_di(sr) or _is_di(raw(o, j)):
                    detail = 'Drive Impact'
                elif any(((x or {}).get('victim_counter') or {}).get('fw') for x in (h, ch)):
                    detail = 'punish counter'
                elif hr.startswith(('NGA', 'NGS')) or (A.pretty(hr, char[o]) if hr else '').startswith('Throw'):
                    detail = 'throw'      # throws and command grabs take Drive from the victim (FocusTgt -10,000 on a throw)
                else:
                    detail = 'other'
                mv = A.pretty(hr, char[o]) if hr else lab(o, j)
                move = named(o, mv)
            elif st_ in ACT_ST or _is_di(own_raw) or own_raw.startswith(('ATK_CTA', 'DPA', 'DRIVE_RUSH', 'BAS_Hi_JUMP')):
                cause = 'spend'
                detail = _drive_cat(own_lab, own_raw, dd, st_)
                if detail == 'Drive Impact' and not _is_di(own_raw): detail = 'other'
                move = named(s, own_lab)
            elif st_ in BLOCK_ST or (a.get('blockstun') or 0) > 0 or pst in BLOCK_ST:
                cause = 'block'
                oraw, olab = raw(o, j), lab(o, j)
                ost = fr[j][o].get('act_st_name')
                detail = ('Drive Impact' if _is_di(oraw) else 'super' if ost == 'SUPER' or oraw.startswith(('SA', 'CAA')) else
                          'special' if ost == 'SPECIAL' else 'normal')
                move = named(o, olab)
            else:
                cause, detail, move = 'spend', 'other', named(s, own_lab)
            # ---- state at the burnout frame
            gs = G.state_at(fr, k, maxhp)
            me, op = gs[s], gs[o]
            # ---- during the burnout (frames after the burnout frame, to recovery)
            taken = dealt = chip = 0; chip_ko = 0
            for x in range(k + 1, e):
                dme = max(0, (fr[x - 1][s].get('hp') or 0) - (fr[x][s].get('hp') or 0))
                dop = max(0, (fr[x - 1][o].get('hp') or 0) - (fr[x][o].get('hp') or 0))
                taken += dme; dealt += dop
                if dme:
                    blocking = any(fr[y][s].get('act_st_name') in BLOCK_ST or (fr[y][s].get('blockstun') or 0) > 0 for y in (x - 1, x))
                    # struck: a recorded hit, or already in a hit state the frame before. Not the hit state on this frame alone:
                    # a chip KO shows DEF, then DAMAGE on the KO frame with no hit recorded
                    struck = any(y in hit_frames.get(s, ()) for y in (x - 1, x)) or fr[x - 1][s].get('act_st_name') in HIT_ST
                    if blocking and not struck:
                        chip += dme
                        if (fr[x][s].get('hp') or 0) <= 0: chip_ko = 1
            stuns = []
            prev = raw(o, k - 1) if k > 0 else ''
            has_dizzy = 'dizzy' in fr[k][s]
            for t in range(k, e):
                r_ = raw(o, t)
                if _is_di(r_) and not _is_di(prev):
                    win = [x for x in range(t, min(len(fr), t + DI_STUN_WINDOW)) if fr[x]['round'] == rnd]
                    if has_dizzy:   # capture v3.6+: the stun flag (piyo_now_flag) set while the Drive Impact connects
                        c = next((x for x in win if fr[x][s].get('dizzy') and not fr[x - 1][s].get('dizzy')), None)
                    else:           # older captures: a guard crush (blocked, then put into a hit state)
                        b = next((x for x in win if x < t + DI_BLOCK_WINDOW and
                                  (fr[x][s].get('act_st_name') in BLOCK_ST or (fr[x][s].get('blockstun') or 0) > 0)), None)
                        c = next((x for x in win if b is not None and x > b and fr[x][s].get('act_st_name') in HIT_ST), None)
                    if c is not None:
                        near = min(G.back_wall(fr[x][s], fr[x][o]) for x in range(c, min(len(fr), c + 30)) if fr[x]['round'] == rnd)
                        stuns.append('wall splat' if near <= WALL_SPLAT else 'crumple')
                prev = r_
            kinds = set(stuns)
            w = winners.get(rnd + 1)
            ko = any((fr[x][s].get('hp') or 0) <= 0 or (fr[x][o].get('hp') or 0) <= 0 for x in range(max(k, last - 2), min(len(fr), last + 30)) if fr[x]['round'] == rnd)
            out.append(dict(side=s, frame_idx=k, round=rnd + 1, round_timer=fr[k].get('round_timer'), frame=fr[k].get('i', k),
                            lethal=int(A.lethal_burnout_at(fr, s, k)), cause=cause, cause_detail=detail, cause_move=move,
                            cause_drive=round(dd / 10000, 2),
                            own_hp=me['hp'], own_hp_max=me['hp_max'], own_hp_white=me['hp_white'], own_super=me['super_bars'],
                            own_wall=me['wall'], own_cornered=me['cornered'],
                            opp_hp=op['hp'], opp_hp_max=op['hp_max'], opp_hp_white=op['hp_white'], opp_drive=op['drive_bars'],
                            opp_burnout=op['burnout'], opp_super=op['super_bars'], opp_wall=op['wall'], opp_cornered=op['cornered'],
                            distance=gs['dist'], health_lead=G.health_lead(gs, s),
                            recovery_frame=fr[e].get('i', e) if recovered else None,
                            duration=(fr[e].get('i', e) if recovered else fr[last].get('i', last) + 1) - fr[k].get('i', k),
                            ended='recovered' if recovered else ('ko' if ko else 'time'),
                            dmg_taken=taken, dmg_dealt=dealt, chip=chip, chip_ko=chip_ko, di_stuns=len(stuns),
                            di_stun_kind=('both' if len(kinds) > 1 else next(iter(kinds))) if kinds else None,
                            round_won=None if w is None else int(w == s)))
    return out


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no',
                       (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def counters(rows):
    """{(replay_id, player_id): {KEYS counter: value}} over non-lethal burnouts."""
    out = {}
    for r in rows:
        m = out.setdefault((r['replay_id'], r['player_id']), dict.fromkeys(KEYS, 0))
        if r['lethal']: continue
        m['bo_n'] += 1
        m[f"bo_{r['cause']}"] += 1
        if r['cause'] == 'spend': m[f"bo_spend_{SPEND_KEYS.get(r['cause_detail'], 'other')}"] += 1
        elif r['cause'] == 'hit': m[f"bo_hit_{HIT_KEYS.get(r['cause_detail'], 'other')}"] += 1
        elif r['cause_detail'] == 'Drive Impact': m['bo_block_di'] += 1
        if r['round_won'] is not None:
            m['bo_decided'] += 1; m['bo_lost'] += 1 - r['round_won']
            if (r['health_lead'] or 0) >= LEAD:
                m['bo_lead'] += 1; m['bo_lead_lost'] += 1 - r['round_won']
        m['bo_dmg_taken'] += r['dmg_taken'] or 0; m['bo_dmg_dealt'] += r['dmg_dealt'] or 0
        m['bo_chip'] += r['chip'] or 0; m['bo_chip_ko'] += r['chip_ko'] or 0; m['bo_di_stun'] += r['di_stuns'] or 0
        m['bo_secs'] += round((r['duration'] or 0) / 60, 3)
    return out


def build_rows(set_key, rid, pid, chs, facts):
    rows = []
    for b in facts:
        s, o = b['side'], G.OTHER[b['side']]
        r = {c: b.get(c) for c in COLS}
        r.update(set_key=set_key, replay_id=rid, player_id=pid[s], opp_id=pid[o], char=chs[s], opp_char=chs[o])
        rows.append(r)
    return rows


def _write(con, set_key, rows, charof):
    con.execute('DELETE FROM burnout_events WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO burnout_events ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r.get(c) for c in COLS) for r in rows])
    per_game = counters(rows)
    for key in charof:
        per_game.setdefault(key, dict.fromkeys(KEYS, 0))
    tot = C.defaultdict(lambda: C.defaultdict(float))
    q = ','.join('?' * len(KEYS))
    for (rid, p), m in per_game.items():
        con.execute(f'DELETE FROM game_stats WHERE replay_id = ? AND player_id = ? AND metric IN ({q})', (rid, p, *KEYS))
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, charof.get((rid, p)), k, v) for k, v in m.items()])
        for k, v in m.items(): tot[p][k] += v
    for p in {p for (_, p) in charof}:
        con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({q})', (set_key, p, *KEYS))
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, round(tot[p].get(k, 0), 3)) for k in KEYS])


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: read the set's captures, write burnout_events + counters. Returns the rows."""
    rows, charof = [], {}
    for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, set_key):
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


# ---------------------------------------------------------------- backfill (every set, from the captures)

def _job(args):
    rid, path = args
    try:
        return rid, facts_from_capture(path), None
    except Exception as e:
        return rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill burnout_events and the bo_* counters for every set (or one) from the captures, without a re-ingest. Back up first."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    q = 'SELECT set_key, replay_id, capture_file FROM games' + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no'
    jobs, sets_of, miss = [], C.defaultdict(list), 0
    for sk, rid, cap in con.execute(q, (only,) if only else ()):
        p = _capture_path(rid, cap)
        if p: jobs.append((rid, p)); sets_of[sk].append(rid)
        else: miss += 1
    facts = {}
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for i, (rid, f, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            _chunk(con)
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            facts[rid] = f
            if not quiet and i % 500 == 0: print(f'{i}/{len(jobs)} captures read', flush=True)
    n = rows = 0
    for sk, rids in sets_of.items():
        if not any(r in facts for r in rids): continue
        rows += len(store(con, sk, facts={r: facts[r] for r in rids if r in facts})); n += 1
        if n % 200 == 0: con.commit()
        _chunk(con)
    con.commit(); con.close()
    return dict(sets=n, games=len(facts), burnouts=rows, skipped=miss)


# ---------------------------------------------------------------- reading it back

def _row_dicts(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join(COLS)} FROM burnout_events {where} ORDER BY set_key, replay_id, frame", args)
    return [dict(zip(COLS, r)) for r in cur]


def show(con, set_key, player=None):
    """Text: one set's burnouts, game by game (player = a name or CFN to show only theirs)."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    rows = sorted((r for r in _row_dicts(con, 'WHERE set_key = ?', (sk,)) if pid is None or r['player_id'] == pid),
                  key=lambda r: (gno.get(r['replay_id']) or 0, r['frame']))
    if not rows: return f'{sk}: no burnouts'
    L = [f'{sk}: {len(rows)} burnouts ({sum(r["lethal"] for r in rows)} lethal, not counted)']
    for r in rows:
        res = {1: 'won the round', 0: 'lost the round', None: 'round undecided'}[r['round_won']]
        end = f"recovered after {r['duration'] / 60:.1f}s" if r['ended'] == 'recovered' else f"burnt out {r['duration'] / 60:.1f}s until the round ended ({r['ended']})"
        stun = f", Drive Impact stun: {r['di_stun_kind']} x{r['di_stuns']}" if r['di_stuns'] else ''
        L.append(f"  G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {names.get(r['player_id'])} ({r['char']})"
                 f"{' LETHAL' if r['lethal'] else ''}: {r['cause']} / {r['cause_detail']} ({r['cause_move'] or '?'}, {r['cause_drive']:.2f} bars); "
                 f"health {r['health_lead']:+.0f} pts (own {r['own_hp']}+{r['own_hp_white']} white, opp {r['opp_hp']}), opp Drive {r['opp_drive']:.1f}, "
                 f"super {r['own_super']:.1f} vs {r['opp_super']:.1f}, wall behind {r['own_wall'] / 2:.1f} sq{' (cornered)' if r['own_cornered'] else ''}; "
                 f"{end}; took {r['dmg_taken']}, dealt {r['dmg_dealt']}, chip {r['chip']}{' (chip KO)' if r['chip_ko'] else ''}{stun}; {res}")
    return '\n'.join(L)


BANDS = ((-1e9, -30, 'behind 30+'), (-30, -15, 'behind 15-30'), (-15, -5, 'behind 5-15'), (-5, 5, 'even (within 5)'),
         (5, 15, 'ahead 5-15'), (15, 30, 'ahead 15-30'), (30, 1e9, 'ahead 30+'))


def band(lead):
    for lo, hi, name in BANDS:
        if lo <= lead < hi: return name
    return None


def _control_job(path):
    """Not-burnt-out control from one capture: every 60 live frames (1 s), each side's health lead band and whether that side
    lost the round; {(band, burnt): [n, lost]}, counted per tick."""
    import shared_core_analyze as A
    try:
        d = A.load_capture(path)
    except Exception as e:
        return None
    fr = d['frames']
    if not fr: return {}
    maxhp = G.max_hp(fr); winners = round_winners(fr, d['info'])
    out = C.defaultdict(lambda: [0, 0]); t = 0
    for k, f in enumerate(fr):
        if f.get('fight_st') != G.LIVE: continue
        t += 1
        if t % 60: continue
        w = winners.get((f.get('round') or 0) + 1)
        if w is None: continue
        st = G.state_at(fr, k, maxhp)
        for s in ('p1', 'p2'):
            b = band(G.health_lead(st, s))
            c = out[(b, st[s]['burnout'])]; c[0] += 1; c[1] += int(w != s)
    return dict(out)


def control(db, workers=None, set_keys=None):
    """The health-lead control from every capture of non-excluded sets (reads captures; a few minutes with workers)."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    q = """SELECT g.replay_id, g.capture_file FROM games g JOIN sets s USING (set_key) WHERE (s.excluded IS NULL OR s.excluded = '')"""
    paths_ = [p for p in (_capture_path(r, c) for r, c in con.execute(q)) if p]
    con.close()
    tot = C.defaultdict(lambda: [0, 0])
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for res in ex.map(_control_job, paths_, chunksize=4):
            for key, (n, l) in (res or {}).items():
                tot[key][0] += n; tot[key][1] += l
    return dict(tot), len(paths_)


def table(con, where='', args=(), ctl=None):
    """Text: round loss rate after a (non-lethal) burnout by the burnt-out player's health lead at its start, against the
    not-burnt-out control (ctl from control(), per 1 s tick of live play) when given. Decided rounds of non-excluded sets."""
    rows = con.execute(f"""SELECT b.health_lead, b.round_won FROM burnout_events b JOIN sets s USING (set_key)
                           WHERE b.lethal = 0 AND b.round_won IS NOT NULL AND (s.excluded IS NULL OR s.excluded = '') {where}""", args).fetchall()
    by = C.defaultdict(lambda: [0, 0])
    for lead, won in rows:
        c = by[band(lead)]; c[0] += 1; c[1] += 1 - won
    ahead = [(lead, won) for lead, won in rows if lead >= LEAD]
    L = [f'Round loss after a burnout, by health lead at the burnout (non-lethal burnouts, decided rounds): {len(rows):,} burnouts']
    hdr = f"  {'health lead':<17}{'burnouts':>9}{'lost %':>8}"
    if ctl: hdr += f"{'control ticks':>15}{'lost %':>8}"
    L.append(hdr)
    for lo, hi, name in BANDS:
        n, l = by.get(name, (0, 0))
        line = f"  {name:<17}{n:>9,}{(100 * l / n if n else 0):>7.1f}%"
        if ctl:
            cn, cl = ctl.get((name, 0), (0, 0))
            line += f"{cn:>15,}{(100 * cl / cn if cn else 0):>7.1f}%"
        L.append(line)
    if ahead:
        n, l = len(ahead), sum(1 - w for _, w in ahead)
        line = f"  {'ahead 5+ (all)':<17}{n:>9,}{100 * l / n:>7.1f}%"
        if ctl:
            cn = sum(ctl.get((b, 0), (0, 0))[0] for b in ('ahead 5-15', 'ahead 15-30', 'ahead 30+'))
            cl = sum(ctl.get((b, 0), (0, 0))[1] for b in ('ahead 5-15', 'ahead 15-30', 'ahead 30+'))
            line += f"{cn:>15,}{(100 * cl / cn if cn else 0):>7.1f}%"
        L.append(line)
    if ctl:
        L.append('  control: every second of live play in the same captures, the health leader by band while not burnt out '
                 '(ticks, not rounds: a long lead weighs more)')
    return '\n'.join(L)


def causes(con, where='', args=()):
    """Text: burnouts by cause and detail (non-lethal), with the share of rounds lost."""
    rows = con.execute(f"""SELECT b.cause, b.cause_detail, COUNT(*), SUM(b.round_won IS NOT NULL), SUM(b.round_won = 0),
                                  AVG(b.dmg_taken), AVG(b.duration) FROM burnout_events b JOIN sets s USING (set_key)
                           WHERE b.lethal = 0 AND (s.excluded IS NULL OR s.excluded = '') {where}
                           GROUP BY 1, 2 ORDER BY 1, 3 DESC""", args).fetchall()
    tot = sum(r[2] for r in rows) or 1
    L = [f"  {'cause':<7}{'detail':<16}{'n':>7}{'share':>8}{'lost %':>8}{'dmg taken':>11}{'secs':>7}"]
    for cause, det, n, dec, lost, dmg, dur in rows:
        L.append(f"  {cause:<7}{det or '-':<16}{n:>7,}{100 * n / tot:>7.1f}%{(100 * lost / dec if dec else 0):>7.1f}%{dmg or 0:>11.0f}{(dur or 0) / 60:>7.1f}")
    return '\n'.join(L)
