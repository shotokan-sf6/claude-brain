"""Install tracking (shog approved 2026-12-16 via Discord, asked for by Cheez; spec in work\\proposals\\concept-ideas.md,
"Juri Level 2 install tracking", with its two "Widened" bullets).

An install is a super that puts the character into a timed powered-up state. The capture's per-player `buff` (the game's
style_timer) holds the frames left; it is set for exactly six characters (checked on every character, 2026-12-16):

  Juri     SA2 Feng Shui Engine     (214214P)  600 frames; the hold version dashes (variant 'dash')
  Guile    SA2 Solid Puncher        (214214P) 1500 frames; each Sonic Break drains 200
  Blanka   SA2 Lightning Beast      (214214P) 1500 frames; enhanced Blanka Balls drain 100, Rolling Cannon 200
  C.Viper  SA1 Limit Decoupler      (236236K)  700 frames; a strike super, the install starts on its frame 21 (hit, block or whiff)
  Jamie    SA2 The Devil's Song     (214214P)  900 frames of drink level 4; used at drink level 4 it has no timer (Drive only)
  Yasmine  SA2 Nakatagong Lakas     (214214P) 1500 frames; Alon follow-ups and Linya ng Liwanag drain 375

The timer freezes in hitstop (SuperCombo wiki notes via FAT, 2026-12-16), so capture frames installed run longer than the
nominal duration. Jamie's drink levels are a separate resource the capture has no field for (see the report for the options).

One `install_activations` row per activation (facts, from the capture):
  activation  the first frame of the character's install super (raw action code, INSTALLS[char]['code'], in state SUPER: a player
              held by a throw runs the thrower's animation IDs, which can read as the install); round, round_timer,
              frame (capture 'i'). The install itself: start_frame (the frame the buff rises, or jumps up on a refresh), end_frame
              (the first frame without it), install_frames, ended ('timer' / 'round end' / 'refreshed' / 'no install': the
              buff never rose within RISE_WINDOW frames, e.g. the super was hit out of, or Jamie at drink level 4).
              A buff run with no activation found (buff_orphan) is stored with context 'unknown'.
  context     at the activation frame, first match: 'combo' (the opponent in hitstun and the player cancelling from their own
              move: cancelled from a hit), 'knockdown' (the opponent knocked down or getting up, or still falling into a
              knockdown with the player free: an oki activation), 'wake-up' (the player got up in the 20 frames
              before), 'after block' (the player left blockstun in the 20 frames before), 'blocked string' (the opponent
              was blocking in the 20 frames before: after or cancelled from the player's blocked string), 'after hit'
              (the opponent was hit just before, or is in hitstun with the player free and no knockdown follows), else 'neutral'.
  act_result  what the super's own move did (its action run and 15 frames after): hit / blocked (by the super's own action:
              C.Viper's strike, Juri's dash) / got hit (the player was hit in that window: interrupted, or punished after a
              block or whiff) / none. A start of the super code while the install already runs without a refresh is a
              continuation (Juri's dash after the activation), not an activation.
  during      the install window [start_frame, end_frame): dmg_dealt / dmg_taken (life drops, recoverable damage included),
              combos / combos_taken (hits with combo count 1), drains / drain_frames (timer drops beyond 1 a frame: the
              install's own moves), round_won (capture round_results; the life rule without them).
  state       gamestate.state_at at the activation frame: health_lead, own / opp Drive and super (bars, before the spend),
              distance (units), own / opp cornered, own_burnout.
  pressure    filled from the flagged tables: ps_strings / ps_followups / ps_frame_traps / ps_throws (pressure strings that
              started while installed), oki_strings, pokes, presses (decision presses).

The flag `install` (1 / 0, NULL when the capture wasn't read) on pressure_strings, oki_strings, pokes and press_outcomes: the
attacker's install was running. Those rows carry only round + round_timer (strings: the string's start second), so a second
wholly in or out of the install decides it; a second the install starts or ends in is decided by the frame the row's move
starts in that second (its label), else by the majority of its frames. Rows of characters without an install are 0.

Counters per player and game (game_stats / set_stats inst_*, only for the six characters): inst_n, inst_ctx_<context>,
inst_failed, inst_secs, inst_dmg_dealt / inst_dmg_taken, inst_combos, inst_decided / inst_won, inst_ps_* (pressure strings
while installed: strings, followups, frame_traps, gapped, throws, ft_hits, landed), inst_oki_* (strings, followups,
frame_traps, throws), inst_pokes / inst_poke_hits / inst_poke_got_hit, inst_presses / inst_press_hits.

  facts_from_capture(path)        one game's activations + per-second install map (side names), no database
  store(con, set_key)             the ingest step 'install': rows, flags, counters for the set
  backfill(db, only, workers)     every set from its captures (cli.py install backfill; backs up first)
  relabel(con)                    the generic super labels of Blanka / C.Viper / Jamie -> named (migration 0011)
  show(con, set_key, player)      one set's activations, for a review
  table(con, char, notable)       activations by context, and pressure in vs out of the install, per character

  py tools\\cli.py install backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME] | table [--char C] [--notable]
"""
import collections as C
import os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

from . import gamestate as G

INSTALLS = {
    'Juri': dict(code='SAA_FUSUI_ENGINE', sa='SA2', name='Feng Shui Engine', cmd='214214P', frames=600),
    'Guile': dict(code='SAA_SolidPuncher', sa='SA2', name='Solid Puncher', cmd='214214P', frames=1500),
    'Blanka': dict(code='SAA_2_ROLLING_CANON', sa='SA2', name='Lightning Beast', cmd='214214P', frames=1500),
    'C.Viper': dict(code='SAA_1', sa='SA1', name='Limit Decoupler', cmd='236236K', frames=700),
    'Jamie': dict(code='SAA2', sa='SA2', name="The Devil's Song", cmd='214214P', frames=900),
    'Yasmine': dict(code='SAA_2', sa='SA2', name='Nakatagong Lakas', cmd='214214P', frames=1500),
}


def install_name(char):
    """'Juri SA2 Feng Shui Engine': the install named with its character."""
    i = INSTALLS.get(char)
    return f"{char} {i['sa']} {i['name']}" if i else None


# The analyzer's generic labels for these supers -> named (shared_core_analyze CHAR_SUPERS was fixed the same day; relabel()
# renames the stored rows of those characters so old and new sets match without a re-analysis).
RENAMES = {('Blanka', 'SA2'): 'SA2 Lightning Beast', ('C.Viper', 'SA1'): 'SA1 Limit Decoupler', ('Jamie', 'SA2'): "SA2 The Devil's Song"}

RISE_WINDOW = 240      # frames after the super starts within which the buff must rise (measured 2026-12-16 on the captures, super
                       # flash included: Guile 66, Jamie 77, C.Viper 102, Blanka 112, Juri and Yasmine 118, the same every time)
LOOK = 20              # frames before the activation read for its context
CONTEXTS = ('combo', 'knockdown', 'wake-up', 'after block', 'blocked string', 'after hit', 'neutral', 'unknown')
CTX_KEY = {c: c.replace('-', '').replace(' ', '_') for c in CONTEXTS}   # wake-up -> wakeup, blocked string -> blocked_string
DOWN_ST = {'DOWN', 'NOKI', 'GETUP', 'UKEMI', 'SLEEP'}
HIT_ST = {'DAMAGE', 'HOLD'}
ATTACK_ST = {'ATCK', 'SPECIAL', 'SUPER', 'CATCH', 'ATCK_LAND', 'THROW'}
FLAG_TABLES = {   # table: (attacker column, string table)
    'pressure_strings': ('attacker_id', True), 'oki_strings': ('attacker_id', True), 'pokes': ('attacker_id', False), 'press_outcomes': ('player_id', False)}

COLS = ('set_key', 'replay_id', 'round', 'round_timer', 'frame', 'player_id', 'opp_id', 'char', 'opp_char', 'install', 'variant',
        'context', 'act_result', 'start_frame', 'end_frame', 'end_timer', 'install_frames', 'ended', 'buff_start',
        'health_lead', 'own_drive', 'opp_drive', 'own_super', 'opp_super', 'distance', 'own_cornered', 'opp_cornered', 'own_burnout',
        'dmg_dealt', 'dmg_taken', 'combos', 'combos_taken', 'drains', 'drain_frames', 'round_won',
        'ps_strings', 'ps_followups', 'ps_frame_traps', 'ps_throws', 'oki_strings', 'pokes', 'presses')
KEYS = ('inst_n',) + tuple(f'inst_ctx_{v}' for v in CTX_KEY.values()) + \
       ('inst_failed', 'inst_secs', 'inst_dmg_dealt', 'inst_dmg_taken', 'inst_combos', 'inst_decided', 'inst_won',
        'inst_ps_strings', 'inst_ps_followups', 'inst_ps_frame_traps', 'inst_ps_gapped', 'inst_ps_throws', 'inst_ps_ft_hits', 'inst_ps_landed',
        'inst_oki_strings', 'inst_oki_followups', 'inst_oki_frame_traps', 'inst_oki_throws',
        'inst_pokes', 'inst_poke_hits', 'inst_poke_got_hit', 'inst_presses', 'inst_press_hits')


# ---------------------------------------------------------------- capture side (one game)

def facts_from_capture(path, loaded=None):
    """One game's capture -> {'activations': [dict (side names)], 'seconds': {side: {(round, timer): (n, n_on, starts)}}}.
    starts (only for a second partly installed): [(move label, installed)] for each action the side started in it."""
    import shared_core_analyze as A
    from .burnout import round_winners
    if loaded:
        d, char, mn = loaded
    else:
        d = A.load_capture(path)
        char, mn = A.label_capture(d)
    fr, info = d['frames'], d['info']
    out = dict(activations=[], seconds={})
    sides = [s for s in ('p1', 'p2') if char.get(s) in INSTALLS]
    if not fr or not sides: return out
    raw = lambda s, k: (mn.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
    buff = lambda s, k: fr[k][s].get('buff') or 0
    fidx = {f['i']: k for k, f in enumerate(fr) if 'i' in f}
    hits = []                                     # (frame index, attacker side, combo count, the attacker's raw action)
    for h in d.get('hits') or []:
        k = fidx.get(h.get('frame'))
        aid = h.get('attacker_action_id')
        if k is not None: hits.append((k, h.get('attacker'), h.get('attacker_combo_count'),
                                       (mn.get(h.get('attacker')) or {}).get('%04d' % aid, '') if aid is not None else ''))
    hits.sort(key=lambda x: x[0])
    maxhp = G.max_hp(fr)
    winners = round_winners(fr, info)
    for s in sides:
        o = G.OTHER[s]
        ch = char[s]; code = INSTALLS[ch]['code']
        name = install_name(ch)
        # ---- install runs (buff > 0) split at refreshes (the buff jumps up while running)
        rises = [k for k in range(1, len(fr)) if buff(s, k) > 0 and (buff(s, k - 1) == 0 or buff(s, k) > buff(s, k - 1) + 1
                                                                     or fr[k]['round'] != fr[k - 1]['round'])]
        if buff(s, 0) > 0: rises.insert(0, 0)
        # the player's own super only (state SUPER): a player held by a throw or grab super runs the thrower's animation IDs, which
        # their own move table can name as the install (Juri held by a command grab read 'SAA_FUSUI_ENGINE_START'; 2026-12-16)
        starts = [k for k in range(1, len(fr)) if raw(s, k).startswith(code) and fr[k][s].get('act_st_name') == 'SUPER'
                  and not (raw(s, k - 1).startswith(code) and fr[k - 1][s].get('act_st_name') == 'SUPER')]
        used, acts, cont = set(), [], []
        for k0 in starts:
            kr = next((k for k in rises if k0 <= k < k0 + RISE_WINDOW and k not in used and fr[k]['round'] == fr[k0]['round']), None)
            if kr is None and buff(s, k0) > 0:   # the install already running and not refreshed: a continuation (Juri's dash), not an activation
                cont.append(k0); continue
            if kr is not None: used.add(kr)
            acts.append((k0, kr))
        acts += [(None, k) for k in rises if k not in used]        # buff with no activation found
        acts.sort(key=lambda x: x[1] if x[0] is None else x[0])
        all_rises = sorted(k for _, k in acts if k is not None)
        for k0, kr in acts:
            ka = k0 if k0 is not None else kr
            rnd = fr[ka]['round']
            # ---- the install window
            e = end_kind = None
            if kr is not None:
                nxt = next((k for k in all_rises if k > kr), None)
                e = kr
                while e < len(fr) and fr[e]['round'] == rnd and buff(s, e) > 0 and (nxt is None or e < nxt): e += 1
                end_kind = ('refreshed' if nxt is not None and e == nxt and fr[e]['round'] == rnd else
                            'timer' if e < len(fr) and fr[e]['round'] == rnd else 'round end')
            stop = e                                # where its length ends: with the round's last fight frame (T-195); hits and damage are read to e
            if kr is not None:
                stop = G.fight_stop(fr, kr, e)
                if stop < len(fr) and G.fight_over(fr[stop]): end_kind = 'round end'
            # ---- context at the activation frame
            prev = range(max(0, ka - LOOK), ka)
            ost = fr[ka][o].get('act_st_name'); pst = fr[ka - 1][o].get('act_st_name') if ka else None
            if k0 is None: ctx = 'unknown'
            elif ost in HIT_ST or pst in HIT_ST or (fr[ka][o].get('hitstun') or 0) > 0:
                # cancelled from the player's own move on hit = in a combo (checked 2026-12-16: Juri 2MP, Blanka 4HP, Yasmine OD Alon,
                # C.Viper Burn Kick); the player free while the opponent is still falling = an activation on the knockdown
                if ka and fr[ka - 1][s].get('act_st_name') in ATTACK_ST: ctx = 'combo'
                elif any(fr[j][o].get('act_st_name') in DOWN_ST for j in range(ka, min(len(fr), ka + 90))): ctx = 'knockdown'
                else: ctx = 'after hit'
            elif ost in DOWN_ST: ctx = 'knockdown'
            elif any(fr[j][s].get('act_st_name') == 'GETUP' for j in prev): ctx = 'wake-up'
            elif any((fr[j][s].get('blockstun') or 0) > 0 for j in prev): ctx = 'after block'
            elif any((fr[j][o].get('blockstun') or 0) > 0 or fr[j][o].get('act_st_name') == 'DEF' for j in list(prev) + [ka]): ctx = 'blocked string'
            elif any(fr[j][o].get('act_st_name') in HIT_ST for j in prev): ctx = 'after hit'
            else: ctx = 'neutral'
            # ---- the super's own move
            run_end = ka
            while run_end < len(fr) and raw(s, run_end).startswith(code) and fr[run_end][s].get('act_st_name') not in HIT_ST: run_end += 1
            lim = min(len(fr), run_end + 15)      # the super's own move, and 15 frames after it
            act = 'none'
            if k0 is not None:
                own_end = max(lim, e or 0)   # the super's own action, also when it comes back during the install (Juri's dash)
                if any(ka <= k < own_end and a == s and hr.startswith(code) for k, a, _, hr in hits): act = 'hit'   # a hit by the super itself
                elif any(fr[j][s].get('act_st_name') in HIT_ST and fr[j - 1][s].get('act_st_name') not in HIT_ST for j in range(ka + 1, lim)): act = 'got hit'
                elif any((fr[j][o].get('blockstun') or 0) > 0 and not (fr[j - 1][o].get('blockstun') or 0) and raw(s, j).startswith(code)
                         for j in range(ka + 1, own_end)): act = 'blocked'   # blocked: the super's own action put the opponent in blockstun
            variant = None
            if ch == 'Juri' and k0 is not None and (any('_DASH' in raw(s, j) for j in range(ka, lim)) or
                                                    (kr is not None and any(kr <= c < e and '_DASH' in raw(s, c) for c in cont))): variant = 'dash'
            if ch == 'Jamie' and k0 is not None and kr is None and act != 'got hit': variant = 'no timer (likely drink level 4)'
            # ---- during the install
            dealt = taken = combos = combos_taken = drains = drain_frames = 0
            if kr is not None:
                for x in range(kr + 1, e):
                    dealt += max(0, (fr[x - 1][o].get('hp') or 0) - (fr[x][o].get('hp') or 0))
                    taken += max(0, (fr[x - 1][s].get('hp') or 0) - (fr[x][s].get('hp') or 0))
                    dropped = buff(s, x - 1) - buff(s, x)
                    if dropped > 1 and fr[x].get('fight_st') == G.LIVE:   # the install's own moves (Sonic Break, Rolling Cannon, Alon)
                        drains += 1; drain_frames += dropped - 1
                combos = sum(1 for k, a, cc, _ in hits if kr <= k < e and a == s and (cc or 0) <= 1)
                combos_taken = sum(1 for k, a, cc, _ in hits if kr <= k < e and a == o and (cc or 0) <= 1)
            gs = G.state_at(fr, ka, maxhp); me, op = gs[s], gs[o]
            w = winners.get(rnd + 1)
            fi = lambda k: fr[k].get('i', k) if k is not None and k < len(fr) else None
            out['activations'].append(dict(
                side=s, round=rnd + 1, round_timer=fr[ka].get('round_timer'), frame=fi(ka), install=name, variant=variant,
                context=ctx, act_result=act if k0 is not None else None,
                start_frame=fi(kr), end_frame=(fi(stop) if stop is not None and stop < len(fr) else (fi(len(fr) - 1) + 1 if kr is not None else None)),
                end_timer=fr[stop - 1].get('round_timer') if kr is not None else None,
                install_frames=(stop - kr) if kr is not None else 0,
                ended=end_kind if kr is not None else 'no install', buff_start=buff(s, kr) if kr is not None else None,
                health_lead=G.health_lead(gs, s), own_drive=me['drive_bars'], opp_drive=op['drive_bars'],
                own_super=me['super_bars'], opp_super=op['super_bars'], distance=gs['dist'],
                own_cornered=me['cornered'], opp_cornered=op['cornered'], own_burnout=me['burnout'],
                dmg_dealt=dealt, dmg_taken=taken, combos=combos, combos_taken=combos_taken, drains=drains, drain_frames=drain_frames,
                round_won=None if w is None else int(w == s)))
        # ---- per-second install map for the flags
        sec = {}
        prev_raw = None
        for k, f in enumerate(fr):
            key = ((f.get('round') or 0) + 1, f.get('round_timer'))
            if G.fight_over(f) and key in sec: continue   # the timer stands still after the round: those frames aren't that second's (T-195)
            v = sec.setdefault(key, [0, 0, []])
            on = buff(s, k) > 0
            v[0] += 1; v[1] += on
            r_ = raw(s, k)
            if r_ and r_ != prev_raw: v[2].append((A.pretty(r_, ch), int(on)))
            prev_raw = r_
        out['seconds'][s] = {key: (n, n_on, st if 0 < n_on < n else []) for key, (n, n_on, st) in sec.items()}
    return out


def flag_value(seconds, rnd, timer, move):
    """1 / 0: was the install running for a row at (round, timer) whose move is `move`? None when the second isn't in the capture."""
    v = seconds.get((rnd, timer))
    if not v: return None
    n, n_on, starts = v
    if n_on == 0: return 0
    if n_on == n: return 1
    m = next((on for lab, on in starts if move and (lab == move or move.startswith(lab + ' ') or lab.startswith(move))), None)
    return m if m is not None else int(2 * n_on >= n)


# ---------------------------------------------------------------- database side (one set)

def _set_games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, game_no, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ? ORDER BY game_no',
                       (set_key,)).fetchall()


def _flag(con, set_key, games, facts):
    """Set the install flag on the four tables for the set. games: [(rid, p1, p2, c1, c2)]."""
    for t, (col, strings) in FLAG_TABLES.items():
        for rid, p1, p2, c1, c2 in games:
            side = {p1: 'p1', p2: 'p2'}
            chs = {p1: c1, p2: c2}
            rows = con.execute(f"SELECT rowid, {col}, round, round_timer, move{', string_no, idx' if strings else ''} FROM {t} WHERE set_key = ? AND replay_id = ?",
                               (set_key, rid)).fetchall()   # set_key first: the strings and pokes tables are indexed by set
            if not rows: continue
            secs = (facts.get(rid) or {}).get('seconds') if facts.get(rid) is not None else None
            upd = []
            if strings:   # one flag per string, from its first press
                first = {}
                for r in rows:
                    k = (r[1], r[5])
                    if k not in first or (r[6] or 0) < (first[k][6] or 0): first[k] = r
                val = {}
                for k, r in first.items():
                    if chs.get(r[1]) not in INSTALLS: val[k] = 0
                    elif secs is None: val[k] = None
                    else: val[k] = flag_value(secs.get(side.get(r[1]), {}), r[2], r[3], r[4])
                upd = [(val[(r[1], r[5])], r[0]) for r in rows]
            else:
                for r in rows:
                    if chs.get(r[1]) not in INSTALLS: v = 0
                    elif secs is None: v = None
                    else: v = flag_value(secs.get(side.get(r[1]), {}), r[2], r[3], r[4])
                    upd.append((v, r[0]))
            con.executemany(f'UPDATE {t} SET install = ? WHERE rowid = ?', upd)


def _string_rows(con, t, set_key, rid, pid):
    cols = ('replay_id', 'string_no', 'idx', 'kind', 'result', 'hit_kind', 'damage', 'end_reason', 'round', 'round_timer')
    rows = con.execute(f"SELECT {','.join(cols)} FROM {t} WHERE set_key = ? AND replay_id = ? AND attacker_id = ? AND install = 1", (set_key, rid, pid)).fetchall()
    return [dict(zip(cols, r), game_id=r[0], attacker=pid) for r in rows]


def _in_window(a, rnd, timer):
    """Is (round, timer) inside activation a's install (round timer counts down)?"""
    if a['start_frame'] is None or rnd != a['round'] or timer is None: return False
    return (a['end_timer'] if a['end_timer'] is not None else -1) <= timer <= a['round_timer']


def counters(con, set_key, rows):
    """{(replay_id, player_id): {KEYS: value}} for the set's install characters, from the activation rows and the flagged tables.
    Also fills each activation's pressure columns."""
    import shared_core_turns as T
    out = {}
    for rid, p1, p2, c1, c2 in [(g[0], g[3], g[4], g[5], g[6]) for g in _set_games(con, set_key)]:
        for pid, ch in ((p1, c1), (p2, c2)):
            if ch not in INSTALLS: continue
            m = out.setdefault((rid, pid), dict.fromkeys(KEYS, 0))
            mine = [a for a in rows if a['replay_id'] == rid and a['player_id'] == pid]
            for a in mine:
                m['inst_n'] += 1
                m[f"inst_ctx_{CTX_KEY[a['context']]}"] += 1
                if a['start_frame'] is None: m['inst_failed'] += 1
                m['inst_secs'] += round((a['install_frames'] or 0) / 60, 3)
                m['inst_dmg_dealt'] += a['dmg_dealt'] or 0; m['inst_dmg_taken'] += a['dmg_taken'] or 0; m['inst_combos'] += a['combos'] or 0
                if a['round_won'] is not None and a['start_frame'] is not None:
                    m['inst_decided'] += 1; m['inst_won'] += a['round_won']
            for t, pre in (('pressure_strings', 'pressure'), ('oki_strings', 'oki')):
                sr = _string_rows(con, t, set_key, rid, pid)
                c = T._string_counts(sr, pid, pre)
                short = 'ps' if pre == 'pressure' else 'oki'
                m[f'inst_{short}_strings'] = c[f'{pre}_strings']; m[f'inst_{short}_followups'] = c[f'{pre}_followups']
                m[f'inst_{short}_frame_traps'] = c[f'{pre}_frame_traps']; m[f'inst_{short}_throws'] = c[f'{pre}_followup_throws']
                if short == 'ps':
                    m['inst_ps_gapped'] = c['pressure_gapped']; m['inst_ps_ft_hits'] = c['pressure_frame_trap_hits']; m['inst_ps_landed'] = c['pressure_landed']
                # per activation: strings that started in its window
                for a in mine:
                    ss = {(r['string_no']) for r in sr if _in_window(a, r['round'], r['round_timer'])}
                    fol = [r for r in sr if r['string_no'] in ss and r['idx'] > 1 and r['kind'] not in ('approach', 'frame kill', 'first press', 'opener')]
                    if short == 'ps':
                        a['ps_strings'] = len(ss); a['ps_followups'] = len(fol)
                        a['ps_frame_traps'] = sum(r['kind'] in ('frame trap', 'blockstring') for r in fol)
                        a['ps_throws'] = sum(r['kind'] == 'throw' for r in fol)
                    else:
                        a['oki_strings'] = len(ss)
            pk = con.execute('SELECT round, round_timer, result FROM pokes WHERE set_key = ? AND replay_id = ? AND attacker_id = ? AND install = 1', (set_key, rid, pid)).fetchall()
            m['inst_pokes'] = len(pk)
            m['inst_poke_hits'] = sum(r[2] in ('hit', 'counter hit', 'punish counter') for r in pk)
            m['inst_poke_got_hit'] = sum((r[2] or '').startswith('got') for r in pk)
            po = con.execute('SELECT round, round_timer, outcome FROM press_outcomes WHERE replay_id = ? AND player_id = ? AND install = 1', (rid, pid)).fetchall()
            m['inst_presses'] = len(po)
            m['inst_press_hits'] = sum(r[2] in ('clean hit', 'counter hit', 'punish counter', 'throw') for r in po)
            for a in mine:
                a['pokes'] = sum(_in_window(a, r[0], r[1]) for r in pk)
                a['presses'] = sum(_in_window(a, r[0], r[1]) for r in po)
    return out


def build_rows(set_key, rid, pid, chs, acts):
    rows = []
    for b in acts:
        s, o = b['side'], G.OTHER[b['side']]
        r = {c: b.get(c) for c in COLS}
        r.update(set_key=set_key, replay_id=rid, player_id=pid[s], opp_id=pid[o], char=chs[s], opp_char=chs[o],
                 ps_strings=0, ps_followups=0, ps_frame_traps=0, ps_throws=0, oki_strings=0, pokes=0, presses=0)
        rows.append(r)
    return rows


def _write(con, set_key, rows, games, facts):
    _flag(con, set_key, [(g[0], g[3], g[4], g[5], g[6]) for g in games], facts)
    per_game = counters(con, set_key, rows)
    con.execute('DELETE FROM install_activations WHERE set_key = ?', (set_key,))
    con.executemany(f"INSERT INTO install_activations ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                    [tuple(r.get(c) for c in COLS) for r in rows])
    charof = {(g[0], g[3]): g[5] for g in games} | {(g[0], g[4]): g[6] for g in games}
    q = ','.join('?' * len(KEYS))
    for (rid, p) in charof:
        con.execute(f'DELETE FROM game_stats WHERE replay_id = ? AND player_id = ? AND metric IN ({q})', (rid, p, *KEYS))
    tot = C.defaultdict(lambda: C.defaultdict(float))
    for (rid, p), m in per_game.items():
        con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, rid, p, charof.get((rid, p)), k, v) for k, v in m.items()])
        for k, v in m.items(): tot[p][k] += v
    for p in {p for (_, p) in charof}:
        con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND player_id = ? AND metric IN ({q})', (set_key, p, *KEYS))
        if p in tot:
            con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, round(tot[p].get(k, 0), 3)) for k in KEYS])


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step: read the set's captures (only games with an install character), write install_activations, the
    install flags and the inst_* counters. Returns the activation rows."""
    from .burnout import _capture_path
    games = _set_games(con, set_key)
    rows, got = [], {}
    for rid, cap, gno, p1, p2, c1, c2 in games:
        if c1 not in INSTALLS and c2 not in INSTALLS:
            got[rid] = {'activations': [], 'seconds': {}}; continue
        if facts is not None and rid in facts:
            f = facts[rid]
        else:
            path = _capture_path(rid, cap, extra_dirs)
            if not path: got[rid] = None; continue
            f = facts_from_capture(path)
        got[rid] = f
        rows += build_rows(set_key, rid, {'p1': p1, 'p2': p2}, {'p1': c1, 'p2': c2}, f['activations'])
    _write(con, set_key, rows, games, got)
    return rows


# ---------------------------------------------------------------- backfill (every set, from the captures)

def _job(args):
    rid, path = args
    try:
        return rid, facts_from_capture(path), None
    except Exception as e:
        return rid, None, f'{type(e).__name__}: {e}'


def backfill(db, only=None, workers=None, quiet=False):
    """Fill install_activations, the install flags and inst_* for every set (or one) from the captures, without a re-analysis.
    Only captures with an install character are read. Back up first."""
    import sqlite3
    from concurrent.futures import ProcessPoolExecutor
    from . import store as STORE
    from .burnout import _capture_path
    con = sqlite3.connect(db); STORE.ensure(con, db)
    chars = tuple(INSTALLS)
    ph = ','.join('?' * len(chars))
    q = f'SELECT set_key, replay_id, capture_file, p1_char IN ({ph}) OR p2_char IN ({ph}) FROM games' + (' WHERE set_key = ?' if only else '') + ' ORDER BY set_key, game_no'
    jobs, sets, miss = [], C.OrderedDict(), 0
    for sk, rid, cap, has in con.execute(q, chars + chars + ((only,) if only else ())):
        sets.setdefault(sk, [])
        if not has: continue
        p = _capture_path(rid, cap)
        if p: jobs.append((rid, p)); sets[sk].append(rid)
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
            if not quiet and i % 250 == 0: print(f'{i}/{len(jobs)} captures read', flush=True)
    n = acts = 0
    for sk, rids in sets.items():
        acts += len(store(con, sk, facts={r: facts[r] for r in rids if r in facts})); n += 1
        if n % 200 == 0: con.commit()
        _chunk(con)
    con.commit(); con.close()
    return dict(sets=n, captures=len(facts), activations=acts, skipped=miss)


# ---------------------------------------------------------------- relabel (migration 0011)

# (table, label column, how to find the character whose move it is: ('char', column) or ('player', player column))
LABEL_COLUMNS = [
    ('usage', 'move', ('player', 'player_id')), ('timings', 'action', ('player', 'player_id')),
    ('press_outcomes', 'move', ('char', 'character')),
    ('hits', 'starter', ('char', 'attacker_char')), ('hits', 'victim_move', ('char', 'victim_char')),
    ('combo_routes', 'route', ('char', 'attacker_char')),
    ('lethal_chances', 'starter', ('player', 'attacker_id')), ('lethal_chances', 'route_taken', ('player', 'attacker_id')),
    ('lethal_chances', 'lethal_route', ('player', 'attacker_id')),
    ('punish_windows', 'move', ('char', 'attacker_char')), ('punish_windows', 'action', ('char', 'defender_char')),
    ('punish_windows', 'punish_starter', ('char', 'defender_char')), ('punish_windows', 'best_route', ('char', 'defender_char')),
    ('whiff_windows', 'move', ('player', 'whiffer_id')), ('whiff_windows', 'pressed', ('player', 'punisher_id')),
    ('whiff_windows', 'punish', ('player', 'punisher_id')),
    ('jump_ins', 'pressed', ('player', 'defender_id')), ('jump_ins', 'anti_air_with', ('player', 'defender_id')),
    ('oki_strings', 'move', ('player', 'attacker_id')), ('pressure_strings', 'move', ('player', 'attacker_id')),
    ('pokes', 'next_move', ('player', 'attacker_id')),
    ('after_block', 'move', ('player', 'attacker_id')), ('after_block', 'action_move', ('player', 'defender_id')),
    ('projectiles', 'move', ('player', 'owner_id')),
    ('wake_ups', 'reversal_move', ('char', 'defender_char')), ('wake_ups', 'def_move', ('char', 'defender_char')),
    ('fireball_rushes', 'follow_move', ('char', 'character')), ('fireball_rushes', 'mix_move', ('char', 'character')),
]


def _token_rx(old):
    # the bare label as a whole token: not part of a longer name ('SA2_x', 'SA2 Solid Puncher') and not already renamed
    return re.compile(r'(?<![\w\'])' + re.escape(old) + r'(?![\w])(?! [A-Z])')


def relabel(con, renames=None, quiet=True):
    """Rename the generic super labels in every facts table, only for the character whose move it is (idempotent).
    burnout_events.cause_move carries the character ('Blanka SA2'), so it is renamed by that prefix."""
    renames = renames or RENAMES
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    done = C.Counter()
    for (ch, old), new in renames.items():
        rx = _token_rx(old)
        for t, col, (how, who) in LABEL_COLUMNS:
            if t not in have: continue
            if how == 'char':
                sql = f"SELECT rowid, {col} FROM {t} WHERE {who} = ? AND {col} LIKE ?"
                args = (ch, f'%{old}%')
            else:
                sql = (f"SELECT x.rowid, x.{col} FROM {t} x JOIN games g ON g.replay_id = x.replay_id "
                       f"WHERE ((g.p1_player_id = x.{who} AND g.p1_char = ?) OR (g.p2_player_id = x.{who} AND g.p2_char = ?)) AND x.{col} LIKE ?")
                args = (ch, ch, f'%{old}%')
            upd = []
            for rowid, v in con.execute(sql, args).fetchall():
                nv = rx.sub(new, v) if v else v
                if nv != v: upd.append((nv, rowid))
            if upd:
                if t == 'usage':   # primary key (replay_id, player_id, move): merge into an existing named row
                    for nv, rowid in upd:
                        rid, pid, n = con.execute('SELECT replay_id, player_id, n FROM usage WHERE rowid = ?', (rowid,)).fetchone()
                        ex = con.execute('SELECT rowid FROM usage WHERE replay_id = ? AND player_id = ? AND move = ?', (rid, pid, nv)).fetchone()
                        if ex:
                            con.execute('UPDATE usage SET n = n + ? WHERE rowid = ?', (n, ex[0])); con.execute('DELETE FROM usage WHERE rowid = ?', (rowid,))
                        else:
                            con.execute('UPDATE usage SET move = ? WHERE rowid = ?', (nv, rowid))
                else:
                    con.executemany(f'UPDATE {t} SET {col} = ? WHERE rowid = ?', upd)
                done[f'{t}.{col}'] += len(upd)
        if 'burnout_events' in have:
            cur = con.execute("UPDATE burnout_events SET cause_move = ? || substr(cause_move, ?) WHERE cause_move LIKE ? AND cause_move NOT LIKE ?",
                              (f'{ch} {new}', len(f'{ch} {old}') + 1, f'{ch} {old}%', f'{ch} {new}%'))
            done['burnout_events.cause_move'] += cur.rowcount
    if not quiet:
        for k, v in sorted(done.items()): print(f'    {k}: {v}')
    return dict(done)


# ---------------------------------------------------------------- reading it back

def _row_dicts(con, where='', args=()):
    cur = con.execute(f"SELECT {','.join(COLS)} FROM install_activations {where} ORDER BY set_key, replay_id, frame", args)
    return [dict(zip(COLS, r)) for r in cur]


def show(con, set_key, player=None):
    """Text: one set's install activations, game by game (player = a name or CFN to show only theirs)."""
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
                  key=lambda r: (gno.get(r['replay_id']) or 0, r['frame'] or 0))
    if not rows: return f'{sk}: no install activations'
    L = [f'{sk}: {len(rows)} install activations']
    for r in rows:
        res = {1: 'won the round', 0: 'lost the round', None: 'round undecided'}[r['round_won']]
        if r['start_frame'] is None:
            body = f"no install ({r['variant'] or 'the timer never started'}; the super: {r['act_result']})"
        else:
            body = (f"{r['install_frames'] / 60:.1f}s installed, ended {r['ended']} @{r['end_timer']}; the super: {r['act_result']}; "
                    f"dealt {r['dmg_dealt']}, took {r['dmg_taken']}, {r['combos']} combos; {r['ps_strings']} pressure strings "
                    f"({r['ps_frame_traps']} frame traps, {r['ps_throws']} throws of {r['ps_followups']} follow-ups), {r['oki_strings']} oki, "
                    f"{r['pokes']} pokes, {r['presses']} decision presses; {res}")
        L.append(f"  G{gno.get(r['replay_id'])} R{r['round']} @{r['round_timer']}  {names.get(r['player_id'])}: {r['install']}"
                 f"{' (' + r['variant'] + ')' if r['variant'] and r['start_frame'] is not None else ''} [{r['context']}], "
                 f"health {r['health_lead']:+.0f} pts, Drive {r['own_drive']:.1f} vs {r['opp_drive']:.1f}, "
                 f"{r['distance'] / 2:.1f} sq{' (opponent cornered)' if r['opp_cornered'] else ''}: {body}")
    return '\n'.join(L)


def _pct(a, b):
    return f'{100 * a / b:5.1f}%' if b else '    -'


def table(con, char=None, notable=None, min_sets=1):
    """Text: per install character, activations by context, the install's results, and the player's pressure and pokes in vs
    out of the install (non-excluded sets). notable: True = notable players only, False = others, None = everyone."""
    flt, args = "(s.excluded IS NULL OR s.excluded = '')", []
    if notable is not None:
        flt += f" AND {'' if notable else 'NOT '}EXISTS (SELECT 1 FROM player_flags f WHERE f.player_id = a.player_id AND f.flag = 'notable')"
    chars = [char] if char else list(INSTALLS)
    L = []
    for ch in chars:
        rows = con.execute(f"""SELECT a.context, a.start_frame IS NOT NULL, a.install_frames, a.dmg_dealt, a.dmg_taken, a.round_won, a.player_id, a.set_key
                               FROM install_activations a JOIN sets s USING (set_key) WHERE a.char = ? AND {flt}""", (ch, *args)).fetchall()
        if not rows: L.append(f'{install_name(ch)}: no activations'); continue
        ok = [r for r in rows if r[1]]
        by = C.Counter(r[0] for r in rows)
        dec = [r for r in ok if r[5] is not None]
        L.append(f"{install_name(ch)}: {len(rows)} activations by {len({r[6] for r in rows})} players in {len({r[7] for r in rows})} sets; "
                 f"{len(rows) - len(ok)} without an install; {sum(r[2] for r in ok) / 60 / max(1, len(ok)):.1f}s installed each; "
                 f"dealt {sum(r[3] for r in ok) / max(1, len(ok)):.0f} / took {sum(r[4] for r in ok) / max(1, len(ok)):.0f} per install; "
                 f"round won {_pct(sum(r[5] for r in dec), len(dec)).strip()}")
        L.append('  context: ' + ', '.join(f'{c} {by[c]} ({_pct(by[c], len(rows)).strip()})' for c in CONTEXTS if by[c]))
        # pressure / pokes in vs out of the install, for the same players on the same character
        base = f"""FROM {{t}} x JOIN games g ON g.replay_id = x.replay_id JOIN sets s ON s.set_key = x.set_key
                   WHERE ((g.p1_player_id = x.{{col}} AND g.p1_char = ?) OR (g.p2_player_id = x.{{col}} AND g.p2_char = ?)) AND {flt.replace('a.player_id', 'x.' + '{col}')}
                   AND x.{{col}} IN (SELECT player_id FROM install_activations WHERE char = ?) AND x.install IS NOT NULL"""
        for t, lab in (('pressure_strings', 'pressure'), ('oki_strings', 'oki')):
            q = base.format(t=t, col='attacker_id')
            r = con.execute(f"""SELECT x.install, COUNT(DISTINCT x.replay_id || '/' || x.string_no),
                                       SUM(x.idx > 1 AND x.kind NOT IN ('approach', 'frame kill', 'first press', 'opener')),
                                       SUM(x.idx > 1 AND x.kind IN ('frame trap', 'blockstring')), SUM(x.idx > 1 AND x.kind = 'gapped'),
                                       SUM(x.idx > 1 AND x.kind = 'throw'), SUM(x.result IN ('hit', 'throw')), SUM(x.result = 'got hit'),
                                       SUM(CASE WHEN x.damage > 0 THEN x.damage ELSE 0 END), COUNT(*) {q} GROUP BY x.install""", (ch, ch, ch)).fetchall()
            d = {x[0]: x for x in r}
            for inst in (1, 0):
                x = d.get(inst)
                if not x: continue
                _, n, fol, ft, gap, thr, land, got, dmg, presses = x
                L.append(f"  {lab:<8} {'installed' if inst else 'not inst.':<10} strings {n:>6,}  presses/string {presses / max(1, n):4.1f}  "
                         f"follow-ups: frame trap {_pct(ft, fol)} gapped {_pct(gap, fol)} throw {_pct(thr, fol)}  "
                         f"landed {land / max(1, n):.2f}/string  got hit {got / max(1, n):.2f}/string  dmg {dmg / max(1, n):.0f}/string")
        q = base.format(t='pokes', col='attacker_id')
        r = con.execute(f"""SELECT x.install, COUNT(*), SUM(x.result IN ('hit', 'counter hit', 'punish counter')), SUM(x.result LIKE 'got%'),
                                   SUM(x.result = 'blocked'), AVG(x.distance), SUM(x.reward) {q} GROUP BY x.install""", (ch, ch, ch)).fetchall()
        for inst, n, hit, got, blk, dist, rew in sorted(r, key=lambda x: -x[0]):
            L.append(f"  pokes    {'installed' if inst else 'not inst.':<10} n {n:>6,}  hit {_pct(hit, n)}  blocked {_pct(blk, n)}  got hit {_pct(got, n)}  "
                     f"distance {((dist or 0) / 2):.2f} sq  net {((rew or 0) / max(1, n)):+.0f}/poke")
        q = base.format(t='press_outcomes', col='player_id')
        r = con.execute(f"""SELECT x.install, x.ctx, COUNT(*), SUM(x.outcome IN ('clean hit', 'counter hit', 'punish counter', 'throw')),
                                   SUM(x.outcome LIKE 'got%') {q} GROUP BY x.install, x.ctx""", (ch, ch, ch)).fetchall()
        for inst in (1, 0):
            xs = [x for x in r if x[0] == inst]
            if not xs: continue
            n = sum(x[2] for x in xs)
            top = sorted(xs, key=lambda x: -x[2])[:4]
            L.append(f"  presses  {'installed' if inst else 'not inst.':<10} n {n:>6,}  landed {_pct(sum(x[3] for x in xs), n)}  got hit {_pct(sum(x[4] for x in xs), n)}  "
                     f"by situation: " + ', '.join(f'{x[1]} {_pct(x[2], n).strip()}' for x in top))
    return '\n'.join(L)
