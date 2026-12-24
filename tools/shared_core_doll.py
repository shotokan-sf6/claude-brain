"""Blanka-chan doll setups (shog, 2026-12-12): every doll a Blanka puts out, what the opponent was doing when it went out
(knocked down = oki), what both players did next, whether it was set off, and what happened while it was out.

The doll isn't a player action, so it never shows up as a press or in the hits list's move names. It lives in the capture's
experimental `projectiles` log (game work slots, written only when a slot changes): a slot whose `mMasterActId` is 935, 936
or 937 (Blanka's SPA_BOMB family: three doll versions, likely L / M / H) and whose `pl_no` is the owner's side (0 = p1). Its own actions have no names in the move export;
read from 120 replays on 2026-12-12 (likely, not checked in training mode yet):
  939 / 940 / 941 (by version; sometimes 961), 942  the doll appears and lands (during Blanka's doll move)
  952, 943  the doll is out, waiting (Blanka acts meanwhile)
  944, 945  set off by Electric Thunder (945 is the electrified doll; the opponent took damage in about half, blocked most of the rest)
  947       set off by a super (rare)
  950       set off another way (rare; seen with a throw)
  948       the doll hit or was hit (hit_st set)
  949       the doll went away without hitting
Outcomes are measured on the players, not the doll: while the doll is out (to its end, capped at 5 s) and 30 frames after,
did the opponent lose health first (hit), go into blockstun (blocked), or did Blanka lose health first (got hit)?
"""

DOLL_MASTERS = {935: 'L', 936: 'M', 937: 'H'}   # the three doll versions (likely light / medium / heavy, 2026-12-12)
APPEAR, WAIT, THUNDER, SUPER, OTHER, HIT_END, GONE = {939, 940, 941, 942, 961}, {952, 943}, {944, 945}, {947}, {950}, {948}, {949}
END = HIT_END | GONE
CAP = 300   # frames: a doll that never logs an end is followed for 5 s
AFTER = 30
DOWN = ('GETUP', 'DOWN', 'NOKI')


def _instances(proj):
    """Doll instances: [(side, [(frame, action, fields), ...])] from the projectile log, split per slot when the doll appears
    again or the slot goes quiet for 5 s."""
    by = {}
    for q in proj or []:
        f = q.get('fields') or {}
        if f.get('mMasterActId') not in DOLL_MASTERS: continue
        by.setdefault(q['slot'], []).append((q['frame'], f.get('mActionId'), f))
    out = []
    for slot, L in by.items():
        L.sort(key=lambda x: x[0]); cur = []
        for x in L:
            if cur and (x[0] - cur[-1][0] > CAP or (x[1] in APPEAR and cur[-1][1] not in APPEAR)):
                out.append(cur); cur = []
            cur.append(x)
        if cur: out.append(cur)
    return [('p%d' % ((I[0][2].get('pl_no') or 0) + 1), I) for I in out]


def _state_class(st):
    st = st or ''
    if st in ('ATCK', 'SPECIAL', 'SUPER'): return 'pressed'
    if st == 'THROW': return 'threw'
    if st == 'PARRY': return 'parried'
    if st.startswith('JUMP'): return 'jumped'
    if st == 'DEF': return 'blocked'
    if st in ('WALK', 'FOOTWORK'): return 'moved'
    return None


def dolls(fr, names, side_name, other, mname, rid, proj):
    """One row per doll: game_id, round, round_timer, owner, opponent, placed_on (knockdown / opponent hit / neutral),
    trigger (Electric Thunder / super / none), end (hit / gone / open), opp_wake (what the opponent did first once free),
    owner_next (Blanka's first button or special after the doll move), result (hit / blocked / got hit / nothing),
    damage (opponent health lost while the doll was out, +30 f), damage_taken (Blanka's), frames (doll lifetime, to the round's last fight frame at most; T-195)."""
    from shotokan.gamestate import fight_stop
    idx = {f.get('i'): k for k, f in enumerate(fr)}
    rows = []
    for side, I in _instances(proj):
        opp = other[side]
        k0 = idx.get(I[0][0])
        if k0 is None: continue
        acts = [a for _, a, _ in I]
        end_f = next((f for f, a, _ in I if a in END), None)
        k1 = idx.get(end_f) if end_f is not None else None
        if k1 is None: k1 = min(len(fr) - 1, k0 + CAP)
        k1 = min(k1, k0 + CAP)
        rnd = fr[k0].get('round')
        # when it went out: look back to the doll move's start (the doll appears ~40 f after it)
        back = fr[max(0, k0 - 60):k0 + 1]
        o_states = [g[opp].get('act_st_name') for g in back]
        placed = 'knockdown' if any(s in DOWN for s in o_states) else ('opponent hit' if any(s == 'DAMAGE' for s in o_states[-20:]) else 'neutral')
        # the opponent's first action once out of the knockdown / hitstun
        wake = None
        for k in range(k0, min(len(fr), k1 + AFTER)):
            if fr[k].get('round') != rnd: break
            c = _state_class(fr[k][opp].get('act_st_name'))
            if c: wake = c; break
        # Blanka's first button / special / throw after the doll move
        nxt = None
        for k in range(k0, min(len(fr), k1 + AFTER)):
            if fr[k].get('round') != rnd: break
            m = mname(names, side, fr[k][side].get('action_id'))
            if m and (m.startswith(('ATK_', 'SPA_', 'NGA', 'NGS', 'SA', 'CAA')) and not m.startswith('SPA_BOMB')):
                nxt = m; break
        # outcome on the players
        hp_o, hp_s = fr[k0][opp].get('hp') or 0, fr[k0][side].get('hp') or 0
        res, dmg, taken = 'nothing', 0, 0
        for k in range(k0 + 1, min(len(fr), k1 + AFTER)):
            g, p = fr[k], fr[k - 1]
            if g.get('round') != rnd: break
            # first health lost decides hit / got hit (chip while blocking doesn't count as a hit); blockstun alone is blocked
            if res in ('nothing', 'blocked'):
                if (g[opp].get('hp') or 0) < (p[opp].get('hp') or 0) and not (g[opp].get('blockstun') or 0): res = 'hit'
                elif (g[side].get('hp') or 0) < (p[side].get('hp') or 0) and not (g[side].get('blockstun') or 0): res = 'got hit'
                elif res == 'nothing' and (g[opp].get('blockstun') or 0) > 0: res = 'blocked'
            dmg = max(dmg, hp_o - (g[opp].get('hp') or 0)); taken = max(taken, hp_s - (g[side].get('hp') or 0))
        trig = 'Electric Thunder' if any(a in THUNDER for a in acts) else 'super' if any(a in SUPER for a in acts) else 'other' if any(a in OTHER for a in acts) else 'none'
        rows.append(dict(game_id=rid, round=(rnd or 0) + 1, round_timer=fr[k0].get('round_timer'), owner=side_name[side], opponent=side_name[opp],
                         placed_on=placed, trigger=trig, end='hit' if any(a in HIT_END for a in acts) else ('gone' if any(a in GONE for a in acts) else 'open'),
                         opp_wake=wake or 'waited', owner_next=nxt, result=res, damage=max(0, dmg), damage_taken=max(0, taken), frames=fight_stop(fr, k0, k1) - k0, strength=DOLL_MASTERS.get(I[0][2].get('mMasterActId')),
                         actions=' '.join(str(a) for a in dict.fromkeys(acts))))
    return rows


def doll_metrics(rows, name):
    """set_stats / game_stats totals for one player's dolls ({} when they put none out)."""
    mine = [x for x in rows if x['owner'] == name]
    if not mine: return {}
    kd = [x for x in mine if x['placed_on'] == 'knockdown']
    return {'dolls': len(mine), 'doll_oki': len(kd),
            'doll_oki_hit': sum(x['result'] == 'hit' for x in kd), 'doll_oki_blocked': sum(x['result'] == 'blocked' for x in kd),
            'doll_oki_got_hit': sum(x['result'] == 'got hit' for x in kd),
            'doll_oki_net': sum(x['damage'] - x['damage_taken'] for x in kd), 'doll_thunder': sum(x['trigger'] == 'Electric Thunder' for x in mine)}
