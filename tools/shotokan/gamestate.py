"""The game state at one capture frame, one definition for every reader (2026-12-16).

Built with the burnout events (shotokan/burnout.py); the game-state timeline (shotokan/timeline.py, table round_states, T-36,
2026-12-16), the install activations and the safe-jump check use the same definitions of health, white health, health lead,
Drive, burnout, super, wall distance and cornered instead of redefining them.

  max_hp(frames)                  {(round, side): the side's health on the round's first frame} (10,000 for most characters;
                                  10,500 / 9,000 for a few). round is 1-based, side 'p1' / 'p2'.
  state_at(frames, i, maxhp=None) the state at frames[i] (a list index, not the capture's 'i'):
      round (1-based), timer (round timer), frame (the capture's frame number 'i'), live (fight_st == 4), dist (units),
      and per side ('p1' / 'p2'):
        hp, hp_max, hp_pct (100 x hp / hp_max), hp_white (recoverable health: hp_recoverable_cap - hp, the white part of
        the bar; 0 when the capture has no cap), drive (0-60,000; 10,000 = one bar), drive_bars, burnout (0 / 1),
        super (0-30,000), super_bars, x (posX),
        wall (distance to the wall behind the player: the side away from the opponent), cornered (corner_time.cornered:
        within 1.5 units of the wall with the opponent on the inner side), dizzy (0 / 1).
  fight_over(frame)               the round is already decided on this frame (fight_st 5 / 6): the K.O. hit lands on the first such
                                  frame, so hits, damage and K.O.s are read there, but a length or an advantage isn't (T-195).
  fight_stop(frames, k, end)      where a length counted over frames[k:end] stops: the first decided frame, else end.
  health_lead(st, side)           the side's health lead in percentage points of each player's own maximum
                                  (hp_pct[side] - hp_pct[other]); white health counts as lost until it comes back.

Units stay raw (capture units; squares = units / 2) as everywhere in sf6.db; convert when writing text.
Burnout recovery: while burnt out the Drive gauge refills from 0 and the burnout ends when it is full (60,000), so drive / 60,000
is the progress toward recovery. The capture's drive_cooldown is not the time left: it starts negative (-90 to -160 frames,
a delay before the refill) and reads 0 at recovery (checked on 10 burnouts, 2026-12-16), so it isn't part of the state.
"""

import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
from corner_time import STAGE_EDGE, CORNER_ZONE, cornered   # one corner definition: |posX| 7.65 wall, 1.5-unit zone, opponent inside

LIVE = 4               # fight_st during live play
OVER = (5, 6)          # fight_st once the round is decided (the K.O. or time-over, then the wait for the next round)
OTHER = {'p1': 'p2', 'p2': 'p1'}


def fight_over(f):
    """True when the round is already decided on frame f. False for a capture without fight_st: it reads as before (T-195)."""
    return f.get('fight_st') in OVER


def fight_stop(frames, k, end):
    """The first decided frame index in frames[k:end], else end: where a length counted from k stops. A recording keeps a
    different number of frames after a round's end each time, so a length that ran on through them did too (T-195)."""
    return next((j for j in range(k, min(end, len(frames))) if fight_over(frames[j])), end)


def back_wall(me, opp):
    """Distance (units) from the player to the wall behind them, 'behind' being the side away from the opponent; when both
    stand on the same x, the side the player faces away from (dir 1 = facing right)."""
    x, o = me.get('posX') or 0.0, opp.get('posX')
    if o is None or o == x:
        left_behind = (me.get('dir') or 0) == 1
    else:
        left_behind = o > x
    return round(max(0.0, (x + STAGE_EDGE) if left_behind else (STAGE_EDGE - x)), 3)


def max_hp(frames):
    out = {}
    for f in frames:
        rnd = (f.get('round') or 0) + 1
        for s in ('p1', 'p2'):
            if (rnd, s) not in out:
                out[(rnd, s)] = max(1, f[s].get('hp') or 0)
    return out


def side_state(f, s, maxhp=None):
    me, op = f[s], f[OTHER[s]]
    rnd = (f.get('round') or 0) + 1
    hp = me.get('hp') or 0
    hmax = (maxhp or {}).get((rnd, s)) or max(hp, 10000)
    cap = me.get('hp_recoverable_cap')
    drive, sup = me.get('drive') or 0, me.get('super') or 0
    burnt = int(bool(me.get('burnout')))
    return dict(hp=hp, hp_max=hmax, hp_pct=round(100 * hp / hmax, 2), hp_white=max(0, cap - hp) if cap is not None else 0,
                drive=drive, drive_bars=round(drive / 10000, 2), burnout=burnt,
                super=sup, super_bars=round(sup / 10000, 2), x=round(me.get('posX') or 0.0, 3),
                wall=back_wall(me, op), cornered=int(cornered(me, op)), dizzy=int(bool(me.get('dizzy'))))


def state_at(frames, i, maxhp=None):
    """The game state at frames[i]; maxhp from max_hp(frames) (computed for the round when not given)."""
    f = frames[i]
    if maxhp is None:
        rnd = f.get('round')
        j = i
        while j > 0 and frames[j - 1].get('round') == rnd: j -= 1
        maxhp = {((rnd or 0) + 1, s): max(1, frames[j][s].get('hp') or 0) for s in ('p1', 'p2')}
    st = dict(round=(f.get('round') or 0) + 1, timer=f.get('round_timer'), frame=f.get('i', i), live=int(f.get('fight_st') == LIVE),
              dist=round(abs((f['p1'].get('posX') or 0) - (f['p2'].get('posX') or 0)), 3))
    for s in ('p1', 'p2'):
        st[s] = side_state(f, s, maxhp)
    return st


def health_lead(st, side):
    return round(st[side]['hp_pct'] - st[OTHER[side]]['hp_pct'], 2)
