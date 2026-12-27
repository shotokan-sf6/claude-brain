"""Frame-level behaviour counts from REFramework captures, for the player-read spectra (see spectra.py).

usage: behavior.py CAPTURE.json [...]   -> prints per-player counts as JSON
       import behavior; behavior.counts(path) -> {player_name: {...}}

Counts per player per replay (summed over a set before scoring):
- off_n / off_imp   offense: the opponent's blockstun just ended after blocking this player's attack;
                    off_imp = once free, this player started another attack, jump or dash within 0-3 frames (pressing
                    on a fixed timing); anything else (delay, throw later, walk back, block, nothing) counts as a deliberate choice.
- offm_n / offm_imp the same exits where this player was minus, measured from the capture (the opponent was free 1+ frames before
                    this player left their own recovery); offm_imp = this player pressed (attack, special, super, throw) within 0-5
                    frames of being free (MINUS_WINDOW; getting hit or blocking first counts as respecting it): Temperament (offense), "Presses when minus" vs "Respects minus" (2026-12-17, T-77).
- fwd / back        neutral movement frames toward / away from the opponent (walking, dashing, footwork)
- starts / starts_all  neutral exchanges this player started (first attack, jump or dash after 20 quiet frames) / all
- calm_act, calm_f, hot_act, hot_f   actions started (attack, jump, dash, parry) and free frames outside / inside "adversity"
                    windows: the 15 s after taking a 2,000+ combo, and the first 20 s of a round after losing the last one
- drive_spent, super_spent, rounds   Drive and super gauge spent by the player (gauge drops while not being hit or blocking)
- mv_*              neutral movement (steps, direction changes, dashes, crouching, space gained): shared_core_movement.py (2026-12-04)
- n2mk / unc2mk     neutral presses of a cancellable 2MK (that character's 2MK seen cancelled in the captures: frame_data
                    'cancel', shared_core_turns.cancellable) or of a move in UNCONFIRMABLE, and the ones not cancelled
                    (uncancelled(); registry `uncancelled_2mk` through shotokan/uncancelled.py; shog, 2026-12-17)
"""
import json, sys, os, collections as C
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
from shared_core_analyze import load_capture, ATTACK_STATES, JUMP_STATES
import shared_core_movement

MINUS_WINDOW = 5   # offm_imp: a press within 0-5 frames of being free while minus (the defender's fast buttons still win)
VERSION = 3   # beh_cache.json entries carry '_v'; spectra_backfill.ensure_behavior recounts older entries (2: offm_*, n2mk / unc2mk, 2026-12-17;
              # 3: a 2MK's own second action id, its whiff recovery, is no cancel, T-264)
# Other mediums whose cancel can't be hit-confirmed, counted like a cancellable 2MK: {character: {move label}} (e.g.
# {'Ryu': {'2MP'}}). Empty on 2026-12-17: shog names them; a move here counts whether or not its cancel was ever seen.
UNCONFIRMABLE = {}
NEUTRAL_CALM = 30   # a press counts as neutral when neither player was in hitstun, blockstun or a knockdown for 30 frames

ACT = ATTACK_STATES | JUMP_STATES | {'DASH', 'KDASH', 'PARRY'}
MOVE = {'WALK', 'FOOTWORK', 'DASH', 'KDASH'}
STUN = {'DAMAGE', 'DEF', 'GETUP', 'NOKI', 'UKEMI', 'HOLD', 'DOWN'}


def counts(path):
    d = load_capture(path); fr = d['frames']; info = d['info']
    name = {'p1': info['p1_name'], 'p2': info['p2_name']}
    out = {name[s]: C.Counter() for s in ('p1', 'p2')}
    N = len(fr)
    def st(k, s): return fr[k][s].get('act_st_name')
    def stun(k, s): return st(k, s) in STUN or (fr[k][s].get('blockstun') or 0) > 0 or (fr[k][s].get('hitstun') or 0) > 0
    # round winners, for "lost the last round"
    rounds = sorted(set(f['round'] for f in fr))
    last_hp = {}
    for f in fr: last_hp[f['round']] = (f['p1']['hp'], f['p2']['hp'])
    lost_prev = {s: set() for s in ('p1', 'p2')}
    for i, r in enumerate(rounds[1:], 1):
        h1, h2 = last_hp[rounds[i - 1]]
        if h1 < h2: lost_prev['p1'].add(r)
        elif h2 < h1: lost_prev['p2'].add(r)
    round_start = {}
    for k, f in enumerate(fr):
        round_start.setdefault(f['round'], k)
    for s, o in (('p1', 'p2'), ('p2', 'p1')):
        c = out[name[s]]
        c['rounds'] = len(rounds)
        # adversity windows: frames after taking a big combo, or early in a round after losing the previous one
        hot = [False] * N
        # big combos taken: HP drop of 2000+ within a run of hitstun
        k = 0
        while k < N:
            if (fr[k][s].get('hitstun') or 0) > 0 or st(k, s) == 'DAMAGE':
                j = k; hp0 = fr[k - 1][s]['hp'] if k else fr[k][s]['hp']
                while j < N and ((fr[j][s].get('hitstun') or 0) > 0 or st(j, s) in ('DAMAGE', 'DOWN')): j += 1
                if hp0 - fr[min(j, N - 1)][s]['hp'] >= 2000:
                    for x in range(j, min(N, j + 900)):
                        if fr[x]['round'] == fr[j - 1]['round']: hot[x] = True
                k = j + 1
            else:
                k += 1
        for r in lost_prev[s]:
            a = round_start[r]
            for x in range(a, min(N, a + 1200)):
                if fr[x]['round'] == r: hot[x] = True
        quiet = 0
        for k in range(1, N):
            a, b = fr[k][s], fr[k][o]; pa = fr[k - 1][s]
            sa, pas = a.get('act_st_name'), pa.get('act_st_name')
            started = sa in ACT and pas not in ACT
            neutral = not stun(k, s) and not stun(k, o) and sa not in ('WIN', 'LOSE')
            # offense: opponent leaves blockstun
            if (fr[k - 1][o].get('blockstun') or 0) > 0 and (b.get('blockstun') or 0) == 0 and b.get('act_st_name') != 'DAMAGE':
                # wait until this player is free (out of their own recovery); a new move before that is a chain/cancel
                j0 = k
                while j0 < min(N, k + 40) and st(j0, s) in ACT and fr[j0][s].get('action_id') == fr[k][s].get('action_id'): j0 += 1
                if j0 < N and st(j0, s) not in ACT and not stun(j0, s):
                    c['off_n'] += 1
                    minus = j0 > k   # the opponent was free before this player left their recovery
                    if minus: c['offm_n'] += 1
                    for j in range(j0, min(N, j0 + 30)):
                        if stun(j, s): break
                        if st(j, s) in ACT:
                            if j - j0 <= 3: c['off_imp'] += 1
                            if minus and j - j0 <= MINUS_WINDOW and st(j, s) in ATTACK_STATES: c['offm_imp'] += 1
                            break
            if neutral:
                if sa in MOVE:
                    toward = (b['posX'] - a['posX']) * (a.get('spdX') or 0)
                    if toward > 0: c['fwd'] += 1
                    elif toward < 0: c['back'] += 1

            if not stun(k, s) and sa not in ('WIN', 'LOSE'):
                if hot[k]: c['hot_f'] += 1
                else: c['calm_f'] += 1
                if started:
                    if hot[k]: c['hot_act'] += 1
                    else: c['calm_act'] += 1
            # neutral exchange starts
            if not (st(k, s) in ACT or st(k, o) in ACT or stun(k, s) or stun(k, o)):
                quiet += 1
            else:
                if quiet >= 20:
                    if st(k, s) in ACT: out[name[s]]['starts'] += 1
                    out[name[s]]['starts_all'] += 1
                quiet = 0
            # gauges
            if not stun(k, s):
                dd = pa['drive'] - a['drive']
                if dd > 0 and not pa.get('burnout'): c['drive_spent'] += dd   # the drop that empties the gauge counts
                ds = pa['super'] - a['super']
                if ds > 0: c['super_spent'] += ds
            if a.get('burnout') and not pa.get('burnout'): c['burnouts'] += 1
    mv = shared_core_movement.counts(d)
    for s in ('p1', 'p2'): out[name[s]].update(mv[s])
    unc = uncancelled(d)   # names moves (label_capture), so it runs last
    for s in ('p1', 'p2'): out[name[s]].update(unc[s])
    return {k: dict(v) for k, v in out.items()}


def uncancelled(d):
    """{side: Counter(n2mk, unc2mk)}: neutral presses (NEUTRAL_CALM) of the side's cancellable 2MK, or of a move in
    UNCONFIRMABLE, and how many were not cancelled: the move ended (a free frame, or the player got hit) before any other
    action started out of it (special, super, Drive Rush, a chained normal or a jump cancel). Whiffs count as not cancelled,
    also when the 2MK goes on under a second action id (shared_core_turns.goes_on, T-264: C. Viper, Ed, Elena, Blanka, Marisa;
    before, that whiff was two presses, one of them cancelled)."""
    import shared_core_analyze as A, shared_core_turns as T
    side_char, names = A.label_capture(d)
    fr = d['frames']; N = len(fr)
    out = {'p1': C.Counter(), 'p2': C.Counter()}
    def st(k, s): return fr[k][s].get('act_st_name')
    def stun(k, s): return st(k, s) in STUN or (fr[k][s].get('blockstun') or 0) > 0 or (fr[k][s].get('hitstun') or 0) > 0
    for s, o in (('p1', 'p2'), ('p2', 'p1')):
        ch = side_char[s]
        moves = ({'2MK'} if T.cancellable(A.frame_data(ch), '2MK') else set()) | set(UNCONFIRMABLE.get(ch, ()))
        if not moves: continue
        calm = 0
        for k in range(1, N):
            if fr[k]['round'] != fr[k - 1]['round']: calm = 0
            if stun(k, s) or stun(k, o): calm = 0; continue
            calm += 1
            aid = fr[k][s].get('action_id')
            if st(k, s) != 'ATCK' or (st(k - 1, s) == 'ATCK' and fr[k - 1][s].get('action_id') == aid): continue
            if calm < NEUTRAL_CALM or A.pretty(A.mname(names, s, aid), ch) not in moves: continue
            if st(k - 1, s) == 'ATCK' and T.goes_on(names, s, A.mname, fr[k][s], fr[k - 1][s]): continue   # the press under its second id, not another
            out[s]['n2mk'] += 1
            cancelled = False
            for j in range(k + 1, min(N, k + 90)):
                if fr[j]['round'] != fr[k]['round'] or stun(j, s) or st(j, s) not in ACT: break
                if fr[j][s].get('action_id') != fr[j - 1][s].get('action_id') and not T.goes_on(names, s, A.mname, fr[j][s], fr[j - 1][s]): cancelled = True; break
            if not cancelled: out[s]['unc2mk'] += 1
    return out


def set_counts(paths):
    tot = C.defaultdict(C.Counter)
    for p in paths:
        for k, v in counts(p).items(): tot[k].update(v)
    return {k: dict(v) for k, v in tot.items()}


if __name__ == '__main__':
    print(json.dumps({os.path.basename(p): counts(p) for p in sys.argv[1:]}, indent=1))
