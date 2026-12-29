"""Reversal economy (shog approved 2026-12-15; design in work\\proposals\\reversal-economy.md).

Judges wake-up reversals from the attacker's side, by their impact in damage-equivalents rather than their count. Every
defender wake-up becomes one `wake_ups` row (facts, from the capture + the set's oki_strings / hits rows); the ones where
the defender could reversal are scored:

  defender could reversal ("eligible"): 2+ Drive bars and not burnt out (OD reversal / Drive Reversal), or super meter for a
      super the character's frame data marks invincible (frame_data\\<char>.json "invuln"), or the defender did reversal
      with Drive or super on this wake-up.
  attacker choice (first real press of the oki string, as shared_core_turns):
      meaty (a strike) / throw / jump (a jump at the wake-up with no button recorded)  -> pressed into a possible reversal
      bait (first press whiffed) / block / walk back / held (no press in the oki window)  -> covered
      far: no oki string and the attacker more than FAR units away (not an oki situation; stored, not scored)
  defender reversal (first action within REV_WINDOW frames of waking up; the end of a walk or crouch, or the first frame of a normal
      that turns into the special, isn't one: T-289): drive reversal, od (2-bar special; under 2 bars it
      takes the last of the Drive and burns the defender out, od_spend, T-286), super, special
      (a meterless special on reversal timing, e.g. a DP or a fireball; nothing spent), else none. All are scored by outcome;
      the reversal counters (faced, hit, baited, round-costing, bait discipline) count only the ones that spend Drive or super
      (frame_data has no invincibility data to tell a meterless DP from a wake-up fireball).
  score (attacker's view):
      reversal                -> punish dealt - reversal damage taken + value of the Drive / super it spent
                                 (it hit: -damage + resources; blocked / whiffed / beaten: +punish + resources)
      no reversal, pressed    -> + what the oki string made (net damage, oki_strings)
      no reversal, covered    -> what the string still made - the oki given up (the attacker's usual oki value on this
                                 defender: this set's meaty / throw wake-ups without a reversal when 5+, else the attacker's
                                 character from the calibration, else pooled)
  resource value (state-dependent, reversal_calibration.json): Drive bars x the defender character's Drive bar value, super
      bars x the super bar value; + the burnout cost when the spend put the defender into burnout; + the insurance value
      when the defender spent an invincible super while burnt out (left 0 and flagged where the invincible supers are unknown;
      valued from matched round loss after burnouts with vs without an invincible super, 2026-12-16: see calibrate's _note).

Each row also carries the defender's wake-up option and its 3 s net (def_*, air_*, ev_*; shotokan/wakeup.py, 2026-12-16), scored
with the same calibration, and the set's wev_* counters per defender.

Also, per player and game, the burnout exposure the calibration reads (game_stats / set_stats counters, registry group Drive):
seconds and damage taken while burnt out vs not, cornered vs midscreen, burnout seconds / damage / stuns by super bars held,
and rounds with a burnout (by super bars at its start) and how many were lost.

  facts_from_capture(path, ...)   one game's wake-up facts + exposure counters (no database)
  store(con, set_key)             the ingest step 'reversal': wake_ups rows + set_stats / game_stats for the set
  rescore(con, set_keys=None)     recompute scores and the rev_* counters from stored rows (after `calibrate`)
  calibrate(con)                  -> the calibration dict (written to tools\\reversal_calibration.json by the CLI)
  write_calibration(cal)          backs the file up (<file>.bak-<date>-<HHMM>, beside it) and writes it
  backfill(db, only, workers)     every set from its captures (cli.py reversal backfill; backs up first)
  backfill_low_drive(db, workers) only the wake-ups that can be an OD paid with the last Drive (T-286)
  backfill_missed(db, workers)    only the wake-ups whose special or super the first-action search missed (T-289)

  py tools\\cli.py reversal backfill [--set KEY | --low-drive | --missed] [--workers N] | calibrate [--dry] | rescore | show SET_KEY [--player NAME]
"""
import collections as C
import datetime as _dt
import functools, json, os, statistics as S, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

CALIB_FILE = os.path.join(TOOLS, 'reversal_calibration.json')
FRAME_DATA = os.path.join(TOOLS, 'frame_data')

LIVE = 4                    # fight_st during live play (corner_time.LIVE)
REV_WINDOW = 6              # frames after waking up within which an action counts as a reversal
FAR = 6.0                   # capture units (3 squares): a held wake-up farther than this isn't an oki situation
SET_OKI_MIN = 5             # the set's own oki value needs this many meaty / throw wake-ups without a reversal
COVER = ('bait', 'block', 'walk back', 'held')
PRESSED = ('meaty', 'throw', 'jump')   # a jump on the wake-up (no button recorded) loses to a reversal like a meaty
NOT_PRESS = ('approach', 'frame kill')
OPP_BUSY = {'DAMAGE', 'HOLD', 'GETUP', 'SLEEP', 'UKEMI'}   # the opponent being hit, thrown or knocked down
FREE = {'STD', 'SIT', 'WALK', 'DEF', 'SITD', 'STAND', 'DASH', 'JUMP', 'JUMP_NORM', 'PARRY', 'FOOTWORK'}
RESOURCE_REV = ('od', 'drive reversal', 'super')   # the reversals the counters count; a meterless 'special' is scored, not counted
SUPER_STATS = {'Super1': 'SA1', 'Super2': 'SA2', 'Super3': 'SA3', 'Super35': 'CA'}

# per-attacker counters (set_stats / game_stats; registry metrics rev_*, reversal_economy)
REV_KEYS = ('rev_wakeups', 'rev_score', 'rev_covered', 'rev_faced', 'rev_hit', 'rev_baited', 'rev_bait_payoff',
            'rev_round_costing', 'rev_after_shown', 'rev_after_shown_covered')
# per-player burnout exposure (the calibration's inputs; registry group Drive)
BURN_KEYS = tuple(f'{s}_{q}_{p}' for s in ('live', 'burnout') for q in ('secs', 'dmg') for p in ('corner', 'mid')) + \
            tuple(f'burnout_{q}_s{b}' for q in ('secs', 'dmg', 'stuns') for b in range(4)) + \
            ('burnout_stints', 'burnout_stuns') + tuple(f'burnout_rounds{x}_s{b}' for x in ('', '_lost') for b in range(4))
KEYS = REV_KEYS + BURN_KEYS

COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'frame', 'attacker_id', 'defender_id', 'attacker_char', 'defender_char',
        'distance', 'def_cornered', 'def_drive', 'def_super', 'def_burnout', 'att_hp', 'def_hp', 'eligible', 'eligible_why',
        'choice', 'covered', 'string_no', 'reversal', 'reversal_move', 'rev_level', 'rev_drive', 'rev_super', 'rev_result',
        'rev_damage', 'punish', 'burnout_after', 'insurance', 'oki_damage', 'oki_expected', 'resource_value', 'score',
        'scored', 'round_costing', 'after_shown',
        # the defender's wake-up option and its EV (2026-12-16, shotokan/wakeup.py)
        'def_option', 'def_move', 'def_frames', 'air_delay', 'air_result', 'def_recovery', 'def_throw_inv',
        'ev_dealt', 'ev_taken', 'ev_drive', 'ev_super', 'ev_burnout', 'ev_cost', 'ev_net')
OPT_COLS = ('def_option', 'def_move', 'def_frames', 'air_delay', 'air_result', 'def_recovery', 'def_throw_inv',
            'ev_dealt', 'ev_taken', 'ev_drive', 'ev_super', 'ev_burnout')


# ---------------------------------------------------------------- calibration file and frame data

def load_calibration(path=None):
    p = path or CALIB_FILE
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def write_calibration(cal, path=None):
    """Back the calibration file up (<file>.bak-<date>-<HHMM>, beside it; as drc.write) and write the new one. Returns (backup, path)."""
    import shutil
    p = path or CALIB_FILE; bak = None
    if os.path.exists(p):
        bak = f"{p}.bak-{_dt.datetime.now().strftime('%Y-%m-%d-%H%M')}"
        shutil.copy2(p, bak)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(cal, f, indent=1)
    return bak, p


def _fd_file(char):
    import re
    slug = re.sub(r'[^a-z]', '', (char or '').lower())
    return os.path.join(FRAME_DATA, slug + '.json')


@functools.lru_cache(maxsize=None)
def invuln_levels(char):
    """{'SA1': True/False, ...} from frame_data\\<char>.json "invuln" (the wiki's Invuln column per super), or None when the
    file has no such entry (insurance and super-only eligibility stay uncalibrated for that character)."""
    p = _fd_file(char)
    if not os.path.exists(p): return None
    inv = json.load(open(p, encoding='utf-8')).get('invuln')
    if not isinstance(inv, dict): return None
    return {k: bool(v) for k, v in inv.items() if k in ('SA1', 'SA2', 'SA3', 'CA')}


@functools.lru_cache(maxsize=None)
def _min_invincible_bars(char):
    inv = invuln_levels(char)
    if not inv: return None
    bars = [{'SA1': 1, 'SA2': 2, 'SA3': 3, 'CA': 3}[k] for k, v in inv.items() if v]
    return min(bars) if bars else 99


# ---------------------------------------------------------------- capture pass (one game)

def od_spend(fr, o, win, dd, raw, char):
    """True when the special the defender o started on wake-up was paid for with Drive: an OD. win: the frame indexes from the one
    before the wake-up to 12 after the special's start; dd: the bars that went in them; raw: its name in the capture.
    An OD costs 2 bars. Done with less it takes what is left and burns the player out (T-286, 2026-12-28), so the drain is under
    2 bars: then it's an OD when the gauge went to 0 and either the move is labelled (OD) or the player was still in the
    special when it did (E. Honda's whiffed OD Oicho Throw has no OD label). A plain special spends nothing: a gauge that empties
    after the player was hit out of one is Drive damage, and a 1-bar special (shared_core_analyze.ONE_BAR) is no OD."""
    import shared_core_analyze as A
    if dd >= 1.5: return True
    z = next((k for k in win if (fr[k][o].get('drive') or 0) <= 0), None)
    if dd <= 0 or z is None: return False
    return '(OD)' in A.pretty(raw or '', char) or fr[z][o].get('act_st_name') == 'SPECIAL' and not A.ONE_BAR.match(raw or '')


def facts_from_capture(path, loaded=None):
    """One game's capture -> (wakes, exposure). wakes: a dict per defender wake-up (side names 'p1' / 'p2'); exposure:
    {side: {counter: value}} for BURN_KEYS. Nothing here reads the database. loaded: (d, char, names) when the caller has
    already loaded and labelled the capture (the wake-up backfill)."""
    import shared_core_analyze as A
    from corner_time import cornered as _cornered
    from . import wakeup as W
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)   # the analyzer's move names: strength from inputs, OD (2026-12-15; was the raw move_names)
    fr, info = d['frames'], d['info']
    other = {'p1': 'p2', 'p2': 'p1'}
    nm = lambda s, k: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    # stat counter increments by frame (DrvRev, Super1/2/3/35)
    stat_at = C.defaultdict(list)   # side -> [(frame index, stat)]
    prev = {'p1': {}, 'p2': {}}
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    for s in d.get('stats') or []:
        p = s['player']
        for key, v in s['changed'].items():
            old = prev[p].get(key)
            if old is not None and v is not None and v > old and key in ('DrvRev',) + tuple(SUPER_STATS):
                k = fidx.get(s['frame'])
                if k is not None: stat_at[p].append((k, key))
            prev[p][key] = v
    raw_hits = C.defaultdict(list)   # attacker side -> [frame index]
    countered = C.defaultdict(set)   # victim side -> frame indexes of counter hits (captures with the flags, Classic controls): W.pressed_into (T-254)
    for h in d.get('hits') or []:
        k = fidx.get(h['frame'])
        if k is None: continue
        raw_hits[h['attacker']].append((k, h.get('attacker_combo_damage') or 0))
        cn = h.get('victim_counter'); v = other[h['attacker']]
        if isinstance(cn, dict) and (cn.get('dm') or cn.get('fw')) and not d['info'].get(f'{v}_control'): countered[v].add(k)
    for v in raw_hits.values(): v.sort()

    wakes = []
    for o in ('p1', 'p2'):
        a = other[o]
        for w in range(1, len(fr)):
            if not (fr[w - 1][o].get('act_st_name') == 'GETUP' and fr[w][o].get('act_st_name') != 'GETUP'): continue
            if fr[w].get('fight_st') != LIVE: continue
            D, Aa = fr[w - 1][o], fr[w - 1][a]
            rnd = fr[w]['round']
            same = lambda k: 0 <= k < len(fr) and fr[k]['round'] == rnd
            wk = dict(side_att=a, side_def=o, frame=w, round=rnd + 1, round_timer=fr[w]['round_timer'],
                      distance=round(abs((fr[w][o].get('posX') or 0) - (fr[w][a].get('posX') or 0)), 2),
                      def_cornered=int(_cornered(fr[w][o], fr[w][a])), def_drive=round((D.get('drive') or 0) / 10000, 2),
                      def_super=round((D.get('super') or 0) / 10000, 2), def_burnout=int(bool(D.get('burnout'))),
                      att_hp=Aa.get('hp'), def_hp=D.get('hp'))
            # the attacker around the wake-up (for held wake-ups): blocking, walking back, jumping
            st = [(fr[k][a].get('act_st_name'), nm(a, k)) for k in range(max(0, w - 10), min(len(fr), w + 11)) if same(k)]
            wk['att_state'] = ('block' if any(x == 'DEF' for x, _ in st) else
                               'walk back' if any('BACKWARD' in n or n.startswith('BAS_DASH_B') for _, n in st) else
                               'jump' if any((x or '').startswith(('JUMP', 'SJUMP')) for x, _ in st) else 'held')
            # the defender's first action
            k0 = None; last = min(len(fr) - 1, w + REV_WINDOW); moved = False
            for k in range(w, last + 1):
                stn = fr[k][o].get('act_st_name')
                if stn == 'ATCK' and W.turned_special(fr, o, k, last): continue   # the buttons came a frame apart: the special is the action
                if stn == 'ATCK' and moved: break   # a real normal out of that movement: the super or Drive Reversal after it isn't on wake-up
                if stn in ('SPECIAL', 'SUPER', 'ATCK'):
                    k0 = k; break
                # jumped, dashed / backdashed, parried, got hit or thrown: no reversal. FOOTWORK (the wake-up animation running on,
                # and the end of a walk, a crouch or a guard) commits to nothing: the special comes right out of it (T-289)
                if stn in ('JUMP', 'JUMP_NORM', 'SJUMP', 'DASH', 'PARRY', 'DAMAGE', 'HOLD', 'CATCH', 'NOKI'):
                    break
                moved = moved or stn == 'FOOTWORK' and not nm(o, k).startswith('BAS_TECH')
            kind = level = move = None; dd = sd = 0.0; burn_after = 0
            if k0 is not None and fr[k0][o].get('act_st_name') == 'ATCK' and nm(o, k0).startswith('ATK_') and not nm(o, k0).startswith(('ATK_CTA', 'ATK_SPA')):
                k0 = None   # a real normal: a super it is cancelled into isn't a wake-up reversal (shog, 2026-12-29)
            if k0 is not None:
                n0 = nm(o, k0); stn = fr[k0][o].get('act_st_name')
                win = [k for k in range(w - 1, min(len(fr), k0 + 13)) if same(k)]   # the OD / Drive Reversal drain comes in the first frames
                drv0, sup0 = D.get('drive') or 0, D.get('super') or 0
                if not D.get('burnout'):
                    dd = max(0, drv0 - min(fr[k][o].get('drive') or 0 for k in win)) / 10000
                sd = max(0, sup0 - min(fr[k][o].get('super') or 0 for k in win)) / 10000
                stats = [x for k, x in stat_at[o] if w - 3 <= k <= k0 + 20]
                burn_after = int(not D.get('burnout') and any(fr[k][o].get('burnout') for k in range(w, min(len(fr), k0 + 30)) if same(k)))
                if 'DrvRev' in stats or n0.startswith('ATK_CTA_4'):
                    kind = 'drive reversal'
                elif any(x in SUPER_STATS for x in stats) or stn == 'SUPER' or sd >= 0.9:
                    kind = 'super'
                    level = next((SUPER_STATS[x] for x in stats if x in SUPER_STATS), None) or \
                        ('CA' if n0.startswith('CAA') else f'SA{min(3, max(1, round(sd)))}' if sd >= 0.9 else None)
                elif stn == 'SPECIAL' and not n0.startswith(('ATK_CTA', 'DPA')) and od_spend(fr, o, win, dd, n0, char[o]):
                    kind = 'od'
                elif stn == 'SPECIAL' and not n0.startswith(('ATK_CTA', 'DPA', 'NG')):
                    kind = 'special'
                if kind:
                    move = A.pretty(n0, char[o]) if n0 else None
                    if kind == 'od' and move and '(OD)' not in move: move += ' (OD)'
            if kind in ('special', None): dd = sd = 0.0      # a meterless special spends nothing (a Drive drop there is Drive damage)
            elif kind in ('od', 'drive reversal'): sd = 0.0
            elif kind == 'super' and dd < 0.9: dd = 0.0      # extended supers (Terry SA2) also take a Drive bar
            wk.update(reversal=kind, rev_level=level, reversal_move=move, rev_drive=round(dd, 2),
                      rev_super=round(sd, 2), burnout_after=burn_after if kind in ('od', 'drive reversal', 'super') else 0)
            # how the reversal went: the defender hit, the attacker blocked, the attacker hit the defender during it
            res = hf = pf = None
            if kind:
                end = next((k for k in range(k0 + 1, min(len(fr), k0 + 240)) if not same(k) or fr[k][o].get('act_st_name') in FREE
                            or fr[k][o].get('act_st_name') == 'DAMAGE'), min(len(fr) - 1, k0 + 240))
                hf = next((k for k, _ in raw_hits[o] if k0 <= k <= end + 2), None)
                pf = next((k for k, _ in raw_hits[a] if k0 <= k <= end + 20 and (hf is None or k >= hf - 2)), None)
                blocked = any((fr[k][a].get('blockstun') or 0) > 0 for k in range(k0, end + 1))
                if hf is not None and pf is not None and abs(hf - pf) <= 2: res = 'traded'
                elif hf is not None: res = 'hit'
                elif blocked: res = 'blocked'
                elif pf is not None and pf - k0 < 12: res = 'beaten'      # hit during its startup (not invincible there, or stuffed)
                else: res = 'whiffed'
                if res == 'hit': pf = None
            wk.update(rev_result=res, hit_frame=hf, hit_timer=fr[hf]['round_timer'] if hf is not None else None,
                      punish_frame=pf, punish_timer=fr[pf]['round_timer'] if pf is not None else None,
                      hit_raw=_combo_raw(raw_hits[o], hf), punish_raw=_combo_raw(raw_hits[a], pf))
            # the defender's wake-up option (first action within 12 frames), backdash / air option details and the 3 s net
            # damage with the option's spend (2026-12-16, shotokan/wakeup.py)
            wk.update(W.defender_option(fr, o, a, w, nm, char[o], A.pretty, wk, raw_hits, other, countered[o]))
            wakes.append(wk)

    # burnout exposure per side
    exp = {s: dict.fromkeys(BURN_KEYS, 0) for s in ('p1', 'p2')}
    burnt_prev = {'p1': False, 'p2': False}; dizzy_prev = {'p1': False, 'p2': False}
    round_info = {}   # (round, side) -> super bars at the round's first burnout
    last_live = {}
    for k in range(1, len(fr)):
        f, pf_ = fr[k], fr[k - 1]
        if f.get('fight_st') != LIVE or pf_['round'] != f['round']:
            burnt_prev = {'p1': False, 'p2': False}; dizzy_prev = {'p1': False, 'p2': False}; continue
        last_live[f['round']] = k
        for s in ('p1', 'p2'):
            me, op = f[s], f[other[s]]
            burnt = bool(me.get('burnout')); pos = 'corner' if _cornered(me, op) else 'mid'
            if burnt and not burnt_prev[s]:
                stint_new = True
            else:
                stint_new = False
            # exposure counts only frames where the opponent is free to act: not being hit, thrown or knocked down and not in
            # blockstun (the player's own offense can't cost damage, burnt out or not; many burnouts start inside the player's
            # own combo, which made burnout look cheap before this rule)
            exposed = op.get('act_st_name') not in OPP_BUSY and not (op.get('blockstun') or 0)
            dmg = max(0, (pf_[s].get('hp') or 0) - (me.get('hp') or 0))
            bars = min(3, int((me.get('super') or 0) // 10000))
            e = exp[s]
            if stint_new:
                e['burnout_stints'] += 1
                round_info.setdefault((f['round'], s), bars)
            if burnt and exposed:
                e[f'burnout_secs_{pos}'] += 1; e[f'burnout_dmg_{pos}'] += dmg
                e[f'burnout_secs_s{bars}'] += 1; e[f'burnout_dmg_s{bars}'] += dmg
            elif exposed:
                e[f'live_secs_{pos}'] += 1; e[f'live_dmg_{pos}'] += dmg
            dz = bool(me.get('dizzy'))
            if dz and not dizzy_prev[s]:
                e['burnout_stuns'] += 1; e[f'burnout_stuns_s{bars}'] += 1
            burnt_prev[s], dizzy_prev[s] = burnt, dz
    for (rnd, s), bars in round_info.items():
        exp[s][f'burnout_rounds_s{bars}'] += 1
        k = last_live.get(rnd)
        if k is not None:
            hp, ho = fr[k][s].get('hp') or 0, fr[k][other[s]].get('hp') or 0
            lost = hp <= 0 < ho or (fr[k]['round_timer'] in (0, None) and hp < ho)
            # a round that ended on a KO the capture shows a frame later: look a few frames past the last live frame
            if not lost and hp > 0 and ho > 0:
                for j in range(k + 1, min(len(fr), k + 30)):
                    if fr[j]['round'] != rnd: break
                    if (fr[j][s].get('hp') or 0) <= 0 < (fr[j][other[s]].get('hp') or 0): lost = True; break
            exp[s][f'burnout_rounds_lost_s{bars}'] += int(bool(lost))
    for s in exp:   # frames -> seconds
        for key in exp[s]:
            if '_secs_' in key: exp[s][key] = round(exp[s][key] / 60, 3)
    return wakes, exp, char


def _combo_raw(hits, k):
    """Combo damage from the raw hit list (fallback when no hits row matches): the highest combo damage of the hits that
    follow k within 60 frames of each other."""
    if k is None: return None
    best, last = 0, None
    for f, cd in hits:
        if f < k: continue
        if last is not None and f - last > 60: break
        best = max(best, cd); last = f
    return best


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no',
                       (set_key,)).fetchall()


def _capture_path(rid, cap, extra=()):
    import paths
    return cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra) or paths.find_capture(rid, extra)


def _strings(con, set_key):
    by = C.defaultdict(list)
    for rid, rd, t, att, no, idx, mv, kind, res, dmg, fol in con.execute(
            """SELECT replay_id, round, round_timer, attacker_id, string_no, idx, move, kind, result, damage, follow FROM oki_strings
               WHERE set_key = ? ORDER BY replay_id, string_no, idx""", (set_key,)):
        by[(rid, rd, att, no)].append(dict(t=t, idx=idx, move=mv or '', kind=kind, result=res, damage=dmg or 0, follow=fol))
    out = C.defaultdict(list)   # (replay, round, attacker) -> [(first timer, string_no, rows)]
    for (rid, rd, att, no), rows in by.items():
        out[(rid, rd, att)].append((rows[0]['t'], no, rows))
    return out


def _hits(con, set_key):
    out = C.defaultdict(list)   # (replay, round, attacker) -> [(timer, damage, hit_kind, starter)]
    for rid, rd, t, att, dmg, hk, st in con.execute(
            'SELECT replay_id, round, round_timer, attacker_id, damage, hit_kind, starter FROM hits WHERE set_key = ?', (set_key,)):
        out[(rid, rd, att)].append((t, dmg or 0, hk, st))
    return out


def _match_hit(hits, timer, prefer=None):
    if timer is None: return None
    c = [h for h in hits if h[0] is not None and abs(h[0] - timer) <= 1]
    if not c: return None
    c.sort(key=lambda h: (prefer is not None and h[2] != prefer, abs(h[0] - timer)))
    return c[0]


def _choice(rows, att_state, distance):
    real = [r for r in rows if r['kind'] not in NOT_PRESS]
    if not rows or not real:
        return 'far' if distance is not None and distance > FAR and not rows else att_state
    p = real[0]
    if p['move'].startswith('Throw') or p['result'] == 'throw': return 'throw'
    if p['result'] == 'whiff': return 'bait'
    return 'meaty'


def build_rows(con, set_key, facts):
    """facts: [(replay_id, pid_of_side, char_of_side, wakes)] -> wake_ups row dicts (scores filled by score_rows)."""
    strings, hits = _strings(con, set_key), _hits(con, set_key)
    rows = []
    for rid, pid, chs, wakes in facts:
        used = set()
        for w in sorted(wakes, key=lambda x: x['frame']):
            att, dfn = pid[w['side_att']], pid[w['side_def']]
            cands = [(abs(t - w['round_timer']), no, rs) for t, no, rs in strings.get((rid, w['round'], att), [])
                     if t is not None and w['round_timer'] is not None and -1 <= t - w['round_timer'] <= 1 and no not in used]
            srows, sno = [], None
            if cands:
                cands.sort(key=lambda x: x[0]); _, sno, srows = cands[0]; used.add(sno)
            choice = _choice(srows, w['att_state'], w['distance'])
            if choice == 'bait' and w['reversal'] and w['rev_result'] in ('hit', 'traded'):
                choice = 'meaty'   # the press 'whiffed' through the reversal's invincibility: beaten, not a bait (2026-12-16)
            r = dict(set_key=set_key, replay_id=rid, round=w['round'], round_timer=w['round_timer'], frame=w['frame'],
                     attacker_id=att, defender_id=dfn, attacker_char=chs[w['side_att']], defender_char=chs[w['side_def']],
                     distance=w['distance'], def_cornered=w['def_cornered'], def_drive=w['def_drive'], def_super=w['def_super'],
                     def_burnout=w['def_burnout'], att_hp=w['att_hp'], def_hp=w['def_hp'], choice=choice,
                     covered=int(choice in COVER), string_no=sno, reversal=w['reversal'], reversal_move=w['reversal_move'],
                     rev_level=w['rev_level'], rev_drive=w['rev_drive'], rev_super=w['rev_super'], rev_result=w['rev_result'],
                     burnout_after=w['burnout_after'], oki_damage=sum(x['damage'] for x in srows) if srows else 0,
                     **{c: w.get(c) for c in OPT_COLS})
            r['rev_damage'] = r['punish'] = None
            if w['reversal']:
                if w['rev_result'] in ('hit', 'traded'):
                    h = _match_hit(hits.get((rid, w['round'], dfn), []), w['hit_timer'], 'reversal')
                    r['rev_damage'] = h[1] if h else (w['hit_raw'] or 0)
                    if h and h[3] and h[2] == 'reversal': r['reversal_move'] = h[3]
                if w['rev_result'] in ('blocked', 'whiffed', 'beaten', 'traded') and w['punish_timer'] is not None:
                    h = _match_hit(hits.get((rid, w['round'], att), []), w['punish_timer'])
                    r['punish'] = h[1] if h else (w['punish_raw'] or 0)
                r['rev_damage'] = r['rev_damage'] or 0; r['punish'] = r['punish'] or 0
            rows.append(r)
    return rows


def _val(cal, part, char, field='value'):
    """A calibrated value for a character, falling back to pooled. 0 when uncalibrated."""
    blk = cal.get(part) or {}
    c = (blk.get('chars') or {}).get(char) or {}
    if c.get(field) is not None and c.get('source', 'char') == 'char': return c[field]
    return (blk.get('pooled') or {}).get(field) or 0


def eligibility(r):
    why = []
    if r['def_drive'] >= 2 and not r['def_burnout']: why.append('drive')
    mb = _min_invincible_bars(r['defender_char'])
    if mb and r['def_super'] >= mb: why.append('super')
    if not why and r['reversal'] in ('drive reversal', 'od', 'super') and (r['rev_drive'] or r['rev_super']): why.append('used')
    return '+'.join(why) or None


def round_losers(con, set_key):
    """{(replay_id, round): loser player_id} from games.round_winners (names as captured; a player's current or past name,
    players / player_names). Rounds whose winner can't be matched to exactly one side are left out."""
    names = C.defaultdict(set)
    for pid, n in con.execute("""SELECT player_id, name FROM players WHERE player_id IN (SELECT p1_player_id FROM games WHERE set_key = ?
                                 UNION SELECT p2_player_id FROM games WHERE set_key = ?)""", (set_key, set_key)):
        names[pid].add((n or '').strip().lower())
    for pid, n in con.execute('SELECT player_id, name FROM player_names'):
        if pid in names: names[pid].add((n or '').strip().lower())
    out = {}
    for rid, rw, p1, p2 in con.execute('SELECT replay_id, round_winners, p1_player_id, p2_player_id FROM games WHERE set_key = ?', (set_key,)):
        for i, w in enumerate((rw or '').split(','), 1):
            w = w.strip().lower(); a, b = w in names[p1], w in names[p2]
            if w and a != b: out[(rid, i)] = p2 if a else p1
    return out


def score_rows(rows, cal=None, losers=None):
    """Fill eligible, scored, resource_value, oki_expected, insurance, score, round_costing and after_shown in place.
    losers: {(replay_id, round): loser id} (round_losers); a reversal is round-costing only when it left the attacker at or
    below one combo's damage AND the attacker lost that round (2026-12-15: an OD Flash Kick left Cheez low at G3 R1 @59 of
    L6HAM3FGD..., and Cheez won the round). A round with no known loser keeps the life rule alone."""
    cal = load_calibration() if cal is None else cal
    losers = losers or {}
    one_hit = cal.get('one_hit') or 2000
    for r in rows:
        r['eligible_why'] = eligibility(r)
        r['eligible'] = int(bool(r['eligible_why']))
        r['scored'] = int(r['eligible'] and (r['choice'] != 'far' or bool(r['reversal'])))
    # the attacker's usual oki value on this defender: this set's meaty / throw wake-ups without a reversal (5+), else calibration
    own = C.defaultdict(list)
    for r in rows:
        if r['scored'] and not r['reversal'] and r['choice'] in PRESSED:
            own[(r['attacker_id'], r['defender_id'])].append(r['oki_damage'])
    for r in rows:
        r['resource_value'] = r['oki_expected'] = r['score'] = r['insurance'] = None
        r['round_costing'] = 0
        if not r['scored']: continue
        if r['reversal']:
            ch = r['defender_char']
            v = (r['rev_drive'] or 0) * _val(cal, 'drive_bar', ch) + (r['rev_super'] or 0) * _val(cal, 'super_bar', ch)
            if r['burnout_after']: v += _val(cal, 'burnout', ch, 'cost')
            if r['reversal'] == 'super' and r['def_burnout']:
                inv = invuln_levels(ch)
                if inv and inv.get(r['rev_level'] or ''):
                    ins = _val(cal, 'insurance', ch, 'value'); r['insurance'] = 1; v += ins
                elif inv:
                    r['insurance'] = 0
            r['resource_value'] = round(v)
            r['score'] = round(v + (r['punish'] or 0) - (r['rev_damage'] or 0))
            if r['rev_result'] in ('hit', 'traded') and r['att_hp'] is not None and r['rev_damage']:
                lost = losers.get((r['replay_id'], r['round']))
                r['round_costing'] = int(r['att_hp'] - r['rev_damage'] <= one_hit and (lost is None or lost == r['attacker_id']))
        elif r['choice'] in PRESSED:
            r['score'] = r['oki_damage']
        else:
            xs = own.get((r['attacker_id'], r['defender_id'])) or []
            exp = S.mean(xs) if len(xs) >= SET_OKI_MIN else _val(cal, 'oki_value', r['attacker_char'])
            r['oki_expected'] = round(exp)
            r['score'] = round((r['oki_damage'] or 0) - exp)
    # bait discipline: the next scored wake-up in the same game after the defender showed a reversal, resources still there
    shown = {}
    for r in sorted(rows, key=lambda x: (x['replay_id'], x['frame'])):
        r['after_shown'] = 0
        key = (r['replay_id'], r['attacker_id'])
        if r['scored'] and shown.get(key):
            r['after_shown'] = 1; shown[key] = False
        if r['scored'] and r['reversal'] in RESOURCE_REV: shown[key] = True
    from . import wakeup as W
    for r in rows:   # the wake-up option EV: its spend valued with the same calibration (2026-12-16)
        W.score(r, cal, _val)
    return rows


def counters(rows):
    """{(replay_id, attacker_id): {REV_KEYS counter: value}}"""
    out = {}
    for r in rows:
        m = out.setdefault((r['replay_id'], r['attacker_id']), dict.fromkeys(REV_KEYS, 0))
        if not r['scored']: continue
        m['rev_wakeups'] += 1; m['rev_score'] += r['score'] or 0
        m['rev_covered'] += r['covered']
        if r['reversal'] in RESOURCE_REV:
            m['rev_faced'] += 1
            if r['rev_result'] in ('hit', 'traded'): m['rev_hit'] += 1
            else:
                m['rev_baited'] += 1; m['rev_bait_payoff'] += (r['punish'] or 0) + (r['resource_value'] or 0)
            m['rev_round_costing'] += r['round_costing']
        if r['after_shown']:
            m['rev_after_shown'] += 1; m['rev_after_shown_covered'] += r['covered']
    return out


def _write(con, set_key, rows, exposure, charof, keys):
    """Replace the set's wake_ups rows (when rows is not None) and its counters for `keys` in game_stats / set_stats."""
    if rows is not None:
        con.execute('DELETE FROM wake_ups WHERE set_key = ?', (set_key,))
        con.executemany(f"INSERT INTO wake_ups ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                        [tuple(r.get(c) for c in COLS) for r in rows])
    per_game = C.defaultdict(dict)   # (replay, player) -> counters
    for (rid, p), m in counters(rows if rows is not None else []).items():
        per_game[(rid, p)].update(m)
    for (rid, p), m in (exposure or {}).items():
        per_game[(rid, p)].update(m)
    players = {p for (_, p) in charof}
    for (rid, p) in charof:
        m = per_game.setdefault((rid, p), {})
        for k in keys: m.setdefault(k, 0)
    tot = C.defaultdict(lambda: C.defaultdict(float))
    for (rid, p), m in per_game.items():
        mm = {k: v for k, v in m.items() if k in keys}
        con.execute(f"DELETE FROM game_stats WHERE replay_id = ? AND player_id = ? AND metric IN ({','.join('?' * len(keys))})", (rid, p, *keys))
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, charof.get((rid, p)), k, v) for k, v in mm.items()])
        for k, v in mm.items(): tot[p][k] += v
    for p in players:
        con.execute(f"DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({','.join('?' * len(keys))})", (set_key, p, *keys))
        con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, round(tot[p].get(k, 0), 3)) for k in keys])
    if rows is not None:   # the defender's wake-up option EV counters (set-level, sparse; shotokan/wakeup.py, 2026-12-16)
        from . import wakeup as W
        W.write_counters(con, set_key, rows)


def store(con, set_key, extra_dirs=(), cal=None, facts=None):
    """The ingest step: read the set's captures, build and score its wake-ups, write wake_ups + counters. Returns rows."""
    games = _set_games(con, set_key)
    charof, out_facts, exposure = {}, [], {}
    for rid, cap, gno, p1, p2, c1, c2 in games:
        charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        if facts is not None and rid in facts:
            wakes, exp = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: continue
            wakes, exp, _ = facts_from_capture(path)
        pid = {'p1': p1, 'p2': p2}; chs = {'p1': c1, 'p2': c2}
        out_facts.append((rid, pid, chs, wakes))
        for s, m in exp.items(): exposure[(rid, pid[s])] = m
    rows = score_rows(build_rows(con, set_key, out_facts), cal, round_losers(con, set_key))
    _write(con, set_key, rows, exposure, charof, KEYS)
    return rows


def _row_dicts(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join(COLS)} FROM wake_ups {where} ORDER BY set_key, replay_id, frame", args)
    return [dict(zip(COLS, r)) for r in cur]


def rescore(con, set_keys=None, cal=None):
    """Recompute scores and the rev_* counters from the stored wake_ups rows (after a new calibration). DB only."""
    cal = load_calibration() if cal is None else cal
    keys = set_keys or [k for (k,) in con.execute('SELECT DISTINCT set_key FROM wake_ups')]
    n = 0
    for sk in keys:
        rows = score_rows(_row_dicts(con, 'WHERE set_key = ?', (sk,)), cal, round_losers(con, sk))
        charof = {}
        for rid, cap, gno, p1, p2, c1, c2 in _set_games(con, sk):
            charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
        _write(con, sk, rows, None, charof, REV_KEYS)
        n += 1
    con.commit()
    return n


# ---------------------------------------------------------------- calibration (from sf6.db; re-runnable as it grows)

MIN_DRIVE_COMBOS = 100      # combos that spent Drive, for a character's own Drive bar value
MIN_SUPER_COMBOS = 50       # combos that spent super, for a character's own super bar value
MIN_BURNOUT_SECS = 600      # seconds burnt out (with 60+ s cornered and midscreen each), for a character's own burnout cost
MIN_INS_N = 50              # matched burnouts with and without an invincible super, each, for a character's own insurance
INS_MAX_SE = 4.0            # and a round-loss difference known to +-4 percentage points (one standard error) or better
INS_COVER = 0.9             # the timer band joins the strata when burnouts in strata with both sides keep this share of the sample
INS_LEAD_LIM = 30.0         # health leads (points) the win-% per health point is fitted on (most burnouts fall within it)
MIN_OKI = 100              # meaty / throw wake-ups without a reversal, for a character's own oki value


def _bar_values(con):
    X = "COALESCE(s.excluded,'')=''"
    g = C.defaultdict(list)
    for ch, st, k, dmg, dr, sp in con.execute(f"""SELECT h.attacker_char, h.starter, h.hit_kind, h.damage, h.drive_spent, h.super_spent FROM hits h
            JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key WHERE {X} AND h.hit_kind NOT IN ('throw', 'reversal') AND r.killed = 0"""):
        g[(ch, st, k)].append((dmg or 0, dr or 0, sp or 0))

    def reg(groups):
        Y, X1, X2 = [], [], []; n1 = n2 = 0
        for xs in groups:
            if len(xs) < 5: continue
            md, m1, m2 = (S.mean(x[i] for x in xs) for i in range(3))
            for dmg, dr, sp in xs:
                Y.append(dmg - md); X1.append(dr - m1); X2.append(sp - m2); n1 += dr > 0; n2 += sp > 0
        s11 = sum(a * a for a in X1); s22 = sum(b * b for b in X2); s12 = sum(a * b for a, b in zip(X1, X2))
        s1y = sum(a * y for a, y in zip(X1, Y)); s2y = sum(b * y for b, y in zip(X2, Y)); det = s11 * s22 - s12 * s12
        if not det: return None
        return dict(drive=round((s1y * s22 - s2y * s12) / det), super=round((s2y * s11 - s1y * s12) / det), combos=len(Y), drive_combos=n1, super_combos=n2)

    pooled = reg(g.values())
    drive = dict(pooled=dict(value=pooled['drive'], combos=pooled['combos'], with_spend=pooled['drive_combos']), chars={})
    sup = dict(pooled=dict(value=pooled['super'], combos=pooled['combos'], with_spend=pooled['super_combos']), chars={})
    for ch in sorted({k[0] for k in g if k[0] and not k[0].startswith('char_')}):
        r = reg([v for k, v in g.items() if k[0] == ch])
        if not r: continue
        drive['chars'][ch] = dict(value=r['drive'], combos=r['combos'], with_spend=r['drive_combos'],
                                  source='char' if r['drive_combos'] >= MIN_DRIVE_COMBOS and r['drive'] > 0 else 'pooled')
        sup['chars'][ch] = dict(value=r['super'], combos=r['combos'], with_spend=r['super_combos'],
                                source='char' if r['super_combos'] >= MIN_SUPER_COMBOS and r['super'] > 0 else 'pooled')
    return drive, sup


def _exposure(con):
    """Pooled and per-character burnout exposure counters from game_stats (character = the player's character that game)."""
    X = "COALESCE(s.excluded,'')=''"
    by = C.defaultdict(lambda: C.defaultdict(float))
    q = f"""SELECT g.character, g.metric, SUM(g.value) FROM game_stats g JOIN sets s USING (set_key)
            WHERE {X} AND g.metric IN ({','.join('?' * len(BURN_KEYS))}) GROUP BY g.character, g.metric"""
    for ch, m, v in con.execute(q, BURN_KEYS):
        by[ch][m] += v or 0; by['_pooled'][m] += v or 0
    return by


def _burnout_block(e):
    dps = lambda d, s: (e[d] / e[s]) if e[s] else None
    out = dict(burnout_secs=round(e['burnout_secs_corner'] + e['burnout_secs_mid'], 1),
               burnout_secs_corner=round(e['burnout_secs_corner'], 1), burnout_secs_mid=round(e['burnout_secs_mid'], 1),
               stints=int(e['burnout_stints']))
    for p in ('corner', 'mid'):
        out[f'dps_burnout_{p}'] = round(dps(f'burnout_dmg_{p}', f'burnout_secs_{p}') or 0, 1)
        out[f'dps_live_{p}'] = round(dps(f'live_dmg_{p}', f'live_secs_{p}') or 0, 1)
    out['mean_stint_secs'] = round(out['burnout_secs'] / out['stints'], 2) if out['stints'] else None
    if out['burnout_secs'] and out['mean_stint_secs']:
        extra = sum((e[f'burnout_secs_{p}'] / out['burnout_secs']) * (out[f'dps_burnout_{p}'] - out[f'dps_live_{p}']) for p in ('corner', 'mid'))
        out['extra_dps'] = round(extra, 1)
        out['cost'] = round(extra * out['mean_stint_secs'])
    rounds = sum(e[f'burnout_rounds_s{b}'] for b in range(4)); lost = sum(e[f'burnout_rounds_lost_s{b}'] for b in range(4))
    out['rounds_with_burnout'] = int(rounds); out['rounds_lost_pct'] = round(100 * lost / rounds, 1) if rounds else None
    out['stuns'] = int(e['burnout_stuns'])
    return out


def _insurance_block(e, min_bars):
    """Burnout with an invincible super available (super bars >= min_bars) vs without."""
    def side(levels):
        secs = sum(e[f'burnout_secs_s{b}'] for b in levels); dmg = sum(e[f'burnout_dmg_s{b}'] for b in levels)
        st = sum(e[f'burnout_stuns_s{b}'] for b in levels)
        rd = sum(e[f'burnout_rounds_s{b}'] for b in levels); lost = sum(e[f'burnout_rounds_lost_s{b}'] for b in levels)
        return dict(secs=round(secs, 1), dps=round(dmg / secs, 1) if secs else None, stuns_per_min=round(60 * st / secs, 2) if secs else None,
                    rounds=int(rd), rounds_lost_pct=round(100 * lost / rd, 1) if rd else None)
    w, wo = side([b for b in range(4) if b >= min_bars]), side([b for b in range(4) if b < min_bars])
    return dict(with_super=w, without=wo)


# super insurance from matched round loss (shog approved option 1, 2026-12-16; work\proposals\concept-ideas.md "Super insurance
# from matched round loss"). The damage-per-second comparison above (proxy_any_super) is confounded by round stage; round loss
# after a burnout, matched on the state at its start, is not.

def _timer_band(t):
    return 'early' if t is None or t > 60 else ('mid' if t > 30 else 'late')


def _insurance_rows(con):
    """Non-lethal burnouts in decided rounds of non-excluded sets (burnout_events; the state is gamestate.state_at at the burnout
    frame), for characters whose frame data marks an invincible super: avail = super bars >= the cheapest invincible super."""
    from . import burnout as BO
    X = "COALESCE(s.excluded,'')=''"
    out, skipped = [], C.Counter()
    for ch, sup, cor, lead, t, won, hpm in con.execute(f"""SELECT b.char, b.own_super, b.own_cornered, b.health_lead, b.round_timer,
            b.round_won, b.own_hp_max FROM burnout_events b JOIN sets s USING (set_key)
            WHERE {X} AND b.lethal = 0 AND b.round_won IS NOT NULL"""):
        if not ch or ch.startswith('char_'): continue
        mb = _min_invincible_bars(ch)
        if not mb or mb > 3:
            skipped[ch] += 1; continue
        out.append(dict(char=ch, avail=int((sup or 0) >= mb), lead=lead or 0.0, band=BO.band(lead or 0.0), cor=int(bool(cor)),
                        tb=_timer_band(t), lost=1 - int(won), hp_max=hpm or 10000))
    return out, skipped


def _ins_strat(rs, timer):
    """Stratified round-loss difference (without - with, percentage points): Mantel-Haenszel weights n1 n0 / (n1 + n0) over
    health-lead band x corner (x timer band) strata that hold both sides. cover = share of rs in those strata."""
    g = C.defaultdict(lambda: [[0, 0], [0, 0]])
    for r in rs:
        k = (r['band'], r['cor']) + ((r['tb'],) if timer else ())
        c = g[k][r['avail']]; c[0] += 1; c[1] += r['lost']
    W = num = var = 0.0; m1 = m0 = 0
    for (n0, l0), (n1, l1) in g.values():
        if not n0 or not n1: continue
        w = n0 * n1 / (n0 + n1); p0, p1 = l0 / n0, l1 / n1
        W += w; num += w * (p0 - p1); var += w * w * (p0 * (1 - p0) / n0 + p1 * (1 - p1) / n1)
        m1 += n1; m0 += n0
    if not W: return None
    return dict(diff=100 * num / W, se=100 * var ** 0.5 / W, matched_with=m1, matched_without=m0,
                cover=(m1 + m0) / len(rs), strata='lead x corner x timer' if timer else 'lead x corner')


def _win_slope(rs):
    """Win-% per point of health lead: within-stratum least squares of round won (0 / 1) on the health lead at the burnout,
    strata corner x timer band x invincible super available, leads within +-INS_LEAD_LIM points."""
    g = C.defaultdict(list)
    for r in rs:
        if abs(r['lead']) <= INS_LEAD_LIM: g[(r['cor'], r['tb'], r['avail'])].append((r['lead'], 1 - r['lost']))
    sxx = sxy = 0.0; n = 0
    for xs in g.values():
        if len(xs) < 5: continue
        mx = sum(x for x, _ in xs) / len(xs); my = sum(y for _, y in xs) / len(xs)
        sxx += sum((x - mx) ** 2 for x, _ in xs); sxy += sum((x - mx) * (y - my) for x, y in xs); n += len(xs)
    return (100 * sxy / sxx if sxx else None), n


def _insurance_matched(con):
    """The insurance block: pooled and per-character value in damage-equivalents (see calibrate's _note)."""
    rs, skipped = _insurance_rows(con)
    if not rs: return dict(pooled=dict(value=None), chars={}, uncalibrated=sorted(skipped))
    slope, slope_n = _win_slope(rs)
    hp_pt = sum(r['hp_max'] for r in rs) / len(rs) / 100     # health per point of lead (1% of max health)

    def est(sub, need):
        st = _ins_strat(sub, True)
        if not st or st['cover'] < INS_COVER: st = _ins_strat(sub, False)
        if not st: return None
        lost = lambda a: [r['lost'] for r in sub if r['avail'] == a]
        w, wo = lost(1), lost(0)
        d = dict(n_with=len(w), n_without=len(wo),
                 raw_lost_pct_with=round(100 * sum(w) / len(w), 1) if w else None,
                 raw_lost_pct_without=round(100 * sum(wo) / len(wo), 1) if wo else None,
                 strata=st['strata'], matched_with=st['matched_with'], matched_without=st['matched_without'],
                 matched_share=round(st['cover'], 3), diff_pp=round(st['diff'], 2), diff_se_pp=round(st['se'], 2))
        ok = slope and slope > 0
        d['own_value'] = round(st['diff'] / slope * hp_pt) if ok else None
        d['own_value_se'] = round(st['se'] / slope * hp_pt) if ok else None
        d['_ok'] = bool(ok and st['matched_with'] >= need and st['matched_without'] >= need and d['own_value'] > 0
                        and (need <= 1 or st['se'] <= INS_MAX_SE))
        return d

    pooled = est(rs, 1) or {}
    pooled['value'] = pooled.get('own_value') if pooled.pop('_ok', False) else None
    out = dict(method='matched round loss (2026-12-16)', pooled=pooled, win_pct_per_point=round(slope, 3) if slope else None,
               slope_burnouts=slope_n, hp_per_point=round(hp_pt, 1), chars={}, uncalibrated=sorted(skipped))
    for ch in sorted({r['char'] for r in rs}):
        d = est([r for r in rs if r['char'] == ch], MIN_INS_N)
        if not d: continue
        ok = d.pop('_ok')
        d['min_bars'] = _min_invincible_bars(ch)
        d['source'] = 'char' if ok else 'pooled'
        d['value'] = d['own_value'] if ok else pooled['value']
        out['chars'][ch] = d
    return out


def _oki_values(con):
    X = "COALESCE(s.excluded,'')=''"
    by = C.defaultdict(list)
    for ch, dmg in con.execute(f"""SELECT w.attacker_char, w.oki_damage FROM wake_ups w JOIN sets s USING (set_key)
            WHERE {X} AND w.eligible = 1 AND w.reversal IS NULL AND w.choice IN ('meaty', 'throw')"""):
        by[ch].append(dmg or 0); by['_pooled'].append(dmg or 0)
    pooled = by.pop('_pooled', [])
    out = dict(pooled=dict(value=round(S.mean(pooled)) if pooled else 0, n=len(pooled)), chars={})
    for ch, xs in sorted(by.items()):
        if not ch: continue
        out['chars'][ch] = dict(value=round(S.mean(xs)), n=len(xs), source='char' if len(xs) >= MIN_OKI else 'pooled')
    return out


def calibrate(con):
    drive, sup = _bar_values(con)
    ex = _exposure(con)
    pooled_e = ex.pop('_pooled', C.defaultdict(float))
    burn = dict(pooled=_burnout_block(pooled_e), chars={})
    ins = _insurance_matched(con)
    ins['source'] = ("burnout_events (non-lethal, decided rounds) + frame_data\\<char>.json 'invuln' (the SuperCombo wiki Invuln "
                     "column per super: SA1 / SA2 / SA3 / CA)")
    ins['proxy_any_super'] = dict(pooled=_insurance_block(pooled_e, 1), chars={})
    for ch, e in sorted(ex.items()):
        if not ch or ch.startswith('char_'): continue
        b = _burnout_block(e)
        b['source'] = 'char' if (b['burnout_secs'] >= MIN_BURNOUT_SECS and b['burnout_secs_corner'] >= 60 and b['burnout_secs_mid'] >= 60
                                 and b.get('cost') is not None and b['cost'] > 0) else 'pooled'
        burn['chars'][ch] = b
        ins['proxy_any_super']['chars'][ch] = _insurance_block(e, 1)
    oki = _oki_values(con)
    X = "COALESCE(s.excluded,'')=''"
    dm = sorted(d for (d,) in con.execute(f"""SELECT h.damage FROM hits h JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key
                                            WHERE {X} AND h.hit_kind != 'throw' AND r.killed = 0 AND h.damage > 0"""))
    one_hit = dm[len(dm) // 2] if dm else 2000
    sets = con.execute(f"SELECT COUNT(*) FROM sets s WHERE {X}").fetchone()[0]
    return dict(
        _note=('Reversal economy calibration (shotokan/reversal.py, `py tools\\cli.py reversal calibrate`; re-run as sf6.db grows, then '
               '`reversal rescore`). Values are damage-equivalents. drive_bar / super_bar: damage one more bar adds to a combo from the '
               'same character, starter and hit kind (within-group regression, kills left out); a character with fewer than '
               f'{MIN_DRIVE_COMBOS} Drive / {MIN_SUPER_COMBOS} super combos uses the pooled value (source pooled). burnout: damage taken per '
               'second while burnt out vs not, cornered and midscreen (capture frames, chip included); cost = the extra damage per second '
               '(weighted by where the burnout time was spent) x the mean burnout length: the value of the bars that take a player into '
               'burnout, on top of their bar value. Burnout comes with losing positions, so part of the gap is the situation, not the '
               'burnout. insurance (matched round loss, shog approved 2026-12-16): the value of holding an invincible super while '
               'burnt out, added when a defender spends one on a burnt-out wake-up. From burnout_events (non-lethal burnouts in decided '
               'rounds; the state at the burnout frame is gamestate.state_at): burnouts with an invincible super available (super bars '
               ">= the cheapest super frame_data 'invuln' marks invincible) vs without, round loss compared within health-lead band "
               '(burnout.BANDS) x cornered x timer band (over 60 / 31-60 / 30 and under) strata; the timer band is dropped when the '
               f'strata holding both sides keep under {int(INS_COVER * 100)}% of the burnouts (strata says which). diff_pp = the '
               'Mantel-Haenszel weighted difference (without minus with, percentage points of round loss; diff_se_pp its standard error). '
               'win_pct_per_point = round win % per point of health lead at the burnout (within corner x timer band x availability, '
               f'leads within +-{int(INS_LEAD_LIM)} points), from the same burnouts; value = diff_pp / win_pct_per_point x hp_per_point '
               '(health per point of lead: 1% of max health). A character uses its own value (source char) with '
               f'{MIN_INS_N}+ matched burnouts on each side, diff_se_pp of {INS_MAX_SE:g} or less and a positive value, else the pooled value (source pooled); every character '
               'uses the pooled slope. Lethal burnouts (inside the player\'s own killing combo, often cashed out with super) are left '
               'out: counting them made holding super look far safer than it is. The gap still holds some of the super\'s value as a '
               'damage tool (super_bar counts that too) and whatever else goes with holding bar. Characters with no invincible super '
               "data are listed under uncalibrated. proxy_any_super (exposure counters: 1+ super bar vs none, any super; damage per second "
               'and rounds lost, lethal burnouts included) is kept for context only and not used. oki_value: net damage of an oki string on a wake-up the defender could '
               'have reversaled but did not, pressed with a meaty or throw (the oki given up when covering). one_hit: median combo damage '
               '(a reversal leaving the attacker at or below it is round-costing).'),
        built=_dt.date.today().isoformat(), sets=sets,
        min_samples=dict(drive_combos=MIN_DRIVE_COMBOS, super_combos=MIN_SUPER_COMBOS, burnout_secs=MIN_BURNOUT_SECS, insurance_burnouts=MIN_INS_N, insurance_max_se_pp=INS_MAX_SE, oki=MIN_OKI),
        drive_bar=drive, super_bar=sup, burnout=burn, insurance=ins, oki_value=oki, one_hit=one_hit)


# ---------------------------------------------------------------- backfill (every set, from the captures)

def _job(args):
    rid, path = args
    try:
        wakes, exp, _ = facts_from_capture(path)
        return rid, wakes, exp, None
    except Exception as e:
        return rid, None, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill wake_ups and the counters for every set (or one) from the captures, without a re-ingest. Back up first."""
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
        for i, (rid, wakes, exp, err) in enumerate(ex.map(_job, jobs, chunksize=4), 1):
            _chunk(con)
            if err:
                if not quiet: print('skip', rid, err)
                miss += 1; continue
            facts[rid] = (wakes, exp)
            if not quiet and i % 500 == 0: print(f'{i}/{len(jobs)} captures read', flush=True)
    cal = load_calibration(); n = 0
    for sk, rids in sets_of.items():
        if not any(r in facts for r in rids): continue
        store(con, sk, cal=cal, facts={r: facts[r] for r in rids if r in facts}); n += 1
        if n % 200 == 0: con.commit()
        _chunk(con)
    con.commit(); con.close()
    return dict(sets=n, games=len(facts), skipped=miss)


LOW_DRIVE = """w.reversal = 'special' AND w.def_burnout = 0 AND w.def_drive > 0 AND w.def_drive <= 1.5"""   # could be an OD paid with the last Drive
# the wake-up option step read a special or super within REV_WINDOW frames and the reversal step none, or it named the super (or Drive Reversal) by the
# normal that showed for a frame (T-289)
MISSED = f"""w.def_frames <= {REV_WINDOW} AND (w.reversal IS NULL AND w.def_option IN ('invrev', 'armrev', 'nonrev', 'unkrev')
    OR w.reversal IN ('super', 'drive reversal') AND w.reversal_move GLOB '[2-9][LMH][PK]*')"""


def backfill_low_drive(db, workers=None, quiet=False):
    """The stored wake-ups T-286 is about: ODs paid with 1.5 bars or less that read 'special'."""
    out = backfill_rows(db, LOW_DRIVE, workers, quiet)
    return dict(checked=out['checked'], games=out['games'], od=out['changed'], sets=out['sets'], skipped=out['skipped'])


def backfill_missed(db, workers=None, quiet=False):
    """The stored wake-ups T-289 is about: a special or super the reversal step didn't see."""
    return backfill_rows(db, MISSED, workers, quiet)


def backfill_rows(db, where, workers=None, quiet=False):
    """Read only the games with a stored wake-up that meets `where` again from their captures, without a full backfill. Those rows
    are replaced where the reversal or its move now reads differently, and their sets rescored with their rev_* / wev_* counters.
    Every other row keeps its facts, and a second run finds nothing to change."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    jobs, set_of, miss, want = [], {}, [], C.defaultdict(set)
    for sk, rid, frame, did in con.execute(f'SELECT w.set_key, w.replay_id, w.frame, w.defender_id FROM wake_ups w WHERE {where}'):
        want[sk].add((rid, frame, did))
    for sk, rid, cap in con.execute(f'''SELECT DISTINCT w.set_key, w.replay_id, g.capture_file FROM wake_ups w JOIN games g
            ON g.set_key = w.set_key AND g.replay_id = w.replay_id WHERE {where} ORDER BY w.set_key, g.game_no''').fetchall():
        p = _capture_path(rid, cap); set_of[rid] = sk
        if p: jobs.append((rid, p))
        else: miss.append((rid, 'no capture'))
    facts = C.defaultdict(dict)
    with ProcessPoolExecutor(max_workers=workers or max(1, (os.cpu_count() or 2) - 1)) as ex:
        for rid, wakes, exp, err in ex.map(_job, jobs, chunksize=4):
            _chunk(con)
            if err: miss.append((rid, err))
            else: facts[set_of[rid]][rid] = wakes
    cal = load_calibration(); sets = 0; kinds = C.Counter()
    for sk, by in facts.items():
        got = _refill(con, sk, by, cal, want[sk])
        if got: sets += 1; kinds.update(got); con.commit()
        _chunk(con)
    con.commit(); con.close()
    if not quiet:
        for rid, e in miss: print('WARNING not read:', rid, e)
    return dict(checked=sum(map(len, want.values())), games=sum(map(len, facts.values())), changed=sum(kinds.values()), sets=sets,
                skipped=len(miss), kinds=dict(kinds))


def _refill(con, set_key, facts, cal, want):
    """One set of backfill_rows: facts {replay_id: wakes}, want {(replay_id, frame, defender_id)} -> the reversals of the rows
    replaced (empty: nothing written)."""
    games = _set_games(con, set_key)
    charof = {k: v for rid, _, _, p1, p2, c1, c2 in games for k, v in (((rid, p1), c1), ((rid, p2), c2))}
    built = build_rows(con, set_key, [(g[0], {'p1': g[3], 'p2': g[4]}, {'p1': g[5], 'p2': g[6]}, facts[g[0]]) for g in games if g[0] in facts])
    key = lambda r: (r['replay_id'], r['frame'], r['defender_id'])
    new = {key(r): r for r in built if key(r) in want}
    rows = _row_dicts(con, 'WHERE set_key = ?', (set_key,)); got = []
    for r in rows:
        n = new.get(key(r))
        if n and (n['reversal'], n['reversal_move']) != (r['reversal'], r['reversal_move']): r.update(n); got.append(n['reversal'] or 'none')
    if got: _write(con, set_key, score_rows(rows, cal, round_losers(con, set_key)), None, charof, REV_KEYS)
    return got


# ---------------------------------------------------------------- show (examples for a set)

def show(con, set_key, player=None, limit=None):
    """Text: one set's scored wake-ups from the attacker's side (player = a name or CFN to show only their offense)."""
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (sk,)))
    rows = sorted((r for r in _row_dicts(con, 'WHERE set_key = ?', (sk,)) if pid is None or r['attacker_id'] == pid),
                  key=lambda r: (gno.get(r['replay_id']) or 0, r['frame']))
    L = []
    for att in sorted({r['attacker_id'] for r in rows}):
        mine = [r for r in rows if r['attacker_id'] == att]
        sc = [r for r in mine if r['scored']]
        tot = sum(r['score'] for r in sc)
        rev = [r for r in sc if r['reversal'] in RESOURCE_REV]
        L.append(f"{names.get(att)} attacking: {len(mine)} wake-ups, {len(sc)} scored (defender could reversal), economy "
                 f"{tot / len(sc):+.0f} per wake-up (total {tot:+,})" if sc else f"{names.get(att)}: no scored wake-ups")
        L.append(f"  reversals faced {len(rev)} (hit {sum(r['rev_result'] in ('hit', 'traded') for r in rev)}, baited "
                 f"{sum(r['rev_result'] not in ('hit', 'traded') for r in rev)}), round-costing {sum(r['round_costing'] for r in rev)}, "
                 f"covered {sum(r['covered'] for r in sc)} of {len(sc)}; after a shown reversal covered "
                 f"{sum(r['covered'] for r in sc if r['after_shown'])} of {sum(r['after_shown'] for r in sc)}")
        kinds = C.Counter(r['reversal'] for r in rev)
        L.append('  reversal kinds: ' + (', '.join(f'{k} {v}' for k, v in kinds.most_common()) or 'none'))
        for r in (sc if limit is None else sc[:limit]):
            what = (f"{r['reversal_move'] or r['reversal']} ({r['rev_result']}; dmg {r['rev_damage']}, punish {r['punish']}, "
                    f"resources {r['resource_value']}{', burnout' if r['burnout_after'] else ''})" if r['reversal'] else
                    f"no reversal, oki {r['oki_damage']:+}" + (f" vs usual {r['oki_expected']}" if r['oki_expected'] is not None else ''))
            L.append(f"   G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {r['choice']:<9} D{r['def_drive']:.1f} S{r['def_super']:.1f}"
                     f"{' BO' if r['def_burnout'] else ''}  {what}  -> {r['score']:+}" + ('  ROUND-COSTING' if r['round_costing'] else '')
                     + ('  (after shown)' if r['after_shown'] else ''))
    return '\n'.join(L)
