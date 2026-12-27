r"""What one step of a combo route is, and Ed's Kill Rush in a combo (T-265, T-267; 2026-12-27).

Repeats. A route names each use of a move once. The game plays a move as several action ids (startup, later part, landing) and
one use can hit many times, so a label seen again is usually the same use. Until T-267 every repeat was folded, which also
dropped real second uses: 0 of 290,000 stored routes had a step twice in a row, though Ed's route into two Psycho Uppercuts (H)
or 2LP > 2LP > a special does. `new_use` says which it is, from the action ids and the action frame:

  the same id starts over (action_frame back to 0)                                        a new use
  the id the use began with comes back after another id of the move (its landing, _END)   a new use, once that part has let go
                                                                                          (Guile's Sonic Breaks in one Solid
                                                                                          Puncher swap two ids before that: one step)
  a light under another id, from its frame 0 (the game's own ids for a chained light)     a new use
  the player stood or walked in between, and the move starts over under any id            a new use
  label_capture's use_start (Ed's Flicker, T-214)                                         a new use
  anything else: another id of the move, a loop, a later hit                              the same use

A capture without action frames can't show a repeat, so it stays folded. analyze() keeps a step only when one of the combo's
hits lands in it, so a first use that whiffed is no step.

Ed's Kill Rush (T-265). 6P out of it is Kill Switch Break after 11 or 12 frames of rush (ids 989 / 990) and Kill Switch Chaser
from 13 (991): two moves with their own names (movelabels). `kill_rush` gives, for the combo's first Kill Switch that hit:

  kill_rush_frame    the frames of Kill Rush before the swing (11, 12, 13 ...)
  kill_rush_height   the opponent's height (capture units; 0 = grounded) at the hit just before the rush: the same 11 frames
                     carry a combo from an airborne opponent and drop it from a grounded one, so the frame needs it beside it.
                     NULL when the rush opened the combo

Both are columns of combo_routes, NULL in every other combo.
"""
import re

LIGHT = re.compile(r'^[1-9]L[PK]$')
FREE = {'FOOTWORK', 'WALK', 'DASH', 'KDASH', 'DUCK_WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN'}   # shared_core_analyze.MOVE_STATES
ATTACK = {'ATCK', 'SPECIAL', 'SUPER', 'CATCH'}
KILL_RUSH, KILL_SWITCH = {985, 986, 987, 988}, {989, 990, 991}   # Ed: the forward rush (988 out of a Flicker), 6P out of it
COLS = ('hit_id', 'set_key', 'replay_id', 'attacker_id', 'attacker_char', 'route', 'drive_before', 'super_before', 'victim_hp_before',
        'victim_hp_after', 'killed', 'corner_dist_start', 'dist_start', 'stocks_before', 'attacker_hp_before', 'back_dist_start',
        'back_dist_end', 'carry', 'side_switch', 'install', 'stun', 'kill_rush_frame', 'kill_rush_height')
INSERT = f"INSERT OR REPLACE INTO combo_routes ({', '.join(COLS)}) VALUES ({', '.join('?' * len(COLS))})"


def row(hit_id, set_key, replay_id, attacker_id, attacker_char, r):
    """The combo_routes row (COLS) of one analyzer combo row."""
    return (hit_id, set_key, replay_id, attacker_id, attacker_char) + tuple(r.get(c) for c in COLS[5:])


def folded(route):
    """A route with a step repeated in a row said once, as every route was stored before T-267."""
    steps = (route or '').split(' > ')
    return ' > '.join(s for i, s in enumerate(steps) if not i or steps[i - 1] != s)


def restarted(x, y):
    """The action of the player frame x started over since the frame before (y): the same id, from its start again."""
    af, pf = x.get('action_frame'), y.get('action_frame')
    return x.get('action_id') == y.get('action_id') and None not in (af, pf) and af < pf and af <= 1


def new_use(x, y, start, label, part=False, free=False, between=False):
    """The player frame x (y: the frame before) starts a new use of the move the route already names with `label`, not a later part or
    hit of that use. start = the action id that use began with; part = x's raw name is a later part (movelabels.is_part); free = the
    player was in a movement state since; between = another move came in between."""
    if x.get('use_start'): return True
    af, aid = x.get('action_frame'), x.get('action_id')
    if part or af is None or af > 1: return False
    if aid == y.get('action_id'): return aid == start and restarted(x, y)
    if free or between and aid == start: return True
    if LIGHT.match(label): return af == 0
    if aid != start: return False
    pf, mf, ef = y.get('action_frame'), y.get('margin_frame'), y.get('end_frame')   # margin_frame: where an action lets go
    return None in (pf, mf, ef) or mf >= ef or pf >= mf - 1


def kill_rush(fr, a, v, hits):
    """(kill_rush_frame, kill_rush_height) of the combo's first Kill Switch that hit; (None, None) without one. fr = the frames, a / v = the
    sides of Ed and the opponent, hits = the frame indexes of the combo's hits, in order."""
    rid = lambda k: fr[k][a].get('raw_action_id', fr[k][a].get('action_id'))
    for n, k in enumerate(hits):
        q = k   # a hit can be logged a few frames after the swing ended, but not once another attack is running: that one hit
        while q >= 0 and k - q < 6 and rid(q) not in KILL_SWITCH and not (fr[q][a].get('act_st_name') in ATTACK and (fr[q][a].get('action_frame') or 0) > 0): q -= 1
        if q < 0 or rid(q) not in KILL_SWITCH: continue
        while q and rid(q - 1) in KILL_SWITCH: q -= 1
        j = q
        while j and rid(j - 1) in KILL_RUSH: j -= 1
        if j == q: continue   # the recording starts in the swing: no rush to count
        before = [h for h in hits[:n] if h < q]
        ys = [fr[z][v].get('posY') for z in range(max(0, before[-1] - 2), before[-1] + 1)] if before else []
        ys = [y for y in ys if y is not None]
        return q - j, round(max(ys), 2) if ys else None
    return None, None
