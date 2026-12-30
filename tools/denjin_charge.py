"""Ryu's Denjin Charge from the capture's action IDs (T-242, 2026-12-26; modelled on mai_stocks.py).

The capture has no field for the charge, but the moves decide it at every frame:
  - gained when Denjin Charge (22P: 1049 / 1050 / 1051, 52 frames) reaches GAIN_AT; hit out of it earlier, Ryu has none. One at most.
  - used up by the charged version of a move, which has its own action ID: Hadoken (H) 1052 and (OD) 1053, Hashogeki (H) 1061 and
    (OD) 1066, SA1 1201, SA2 1214. The L / M versions and SA3 have none and leave the charge alone.
  - kept through hits, throws and knockdowns; gone at the end of the round.
Checked on 1,040 Ryu games (patches 2026-10-13 and 2026-12-17, the IDs unchanged): all 1,286 charged uses had the charge, none of the
6,647 plain H / OD / SA1 / SA2 uses did. So with a charge the plain H / OD version isn't there to be chosen (route_fits).

The names come from shotokan\\movelabels.py ('Hashogeki (Denjin) (H)'); the charge goes into combo_routes.stocks_before (0 / 1).
"""
import re

CHARGE = frozenset({1049, 1050, 1051})
USES = frozenset({1052, 1053, 1061, 1066, 1201, 1214})
GAIN_AT = 49          # action_frame of the 50th frame (0-based; hitstop doesn't count). Capcom: the stock is there on the 51st
MARK = '(Denjin)'
STEP = 'Denjin Charge'   # the route step that gives one
# the moves a charge changes, as the plain version is labelled
PLAIN = re.compile(r'^(?:(?:Hadoken|Hashogeki) \((?:H|OD)\)|SA1 Shinku Hadoken|SA2 Shin Hashogeki)$')


def is_ryu(char):
    return (char or '').strip().lower() == 'ryu'


def _aid(x):
    return x.get('raw_action_id', x.get('action_id'))


def _walk(frames, side):
    out, bad = [0] * len(frames), []
    held, rnd, last = 0, None, None
    for j, f in enumerate(frames):
        if f.get('round') != rnd: held, rnd, last = 0, f.get('round'), None
        me = f.get(side) or {}
        a = _aid(me) if me.get('act_st_name') in ('SPECIAL', 'SUPER') else None   # a Ryu held by a grab runs the thrower's ids (HOLD)
        if a in CHARGE and (me.get('action_frame') or 0) >= GAIN_AT: held = 1
        elif a in USES and a != last and not (last == 1052 and a == 1053):   # the second button of an OD a frame later: one fireball
            if not held: bad.append(dict(k=j, problem='charged move without a charge'))
            held = 0
        last = a
        out[j] = held
    return out, bad


def timeline(frames, side):
    """1 at every frame the side's Ryu has the charge, else 0 (list aligned with frames)."""
    return _walk(frames, side)[0]


def audit(frames, side):
    """What breaks the rules on this capture: [dict(k, problem)]."""
    return _walk(frames, side)[1]


def before(route, held):
    """The charge in hand before a combo: what its first step shows (a charged move had one, the plain version none: a fireball's hit
    can land after Ryu has charged again), else the timeline's value."""
    first = (route or '').split(' > ')[0]
    return 1 if MARK in first else 0 if PLAIN.match(first) else held


def charges_in(route):
    """Charges a route needs from before it: a '(Denjin)' step uses one, a Denjin Charge step earlier in the route gives it back."""
    need = held = 0
    for s in (route or '').split(' > '):
        if s == STEP: held = 1
        elif MARK in s:
            if held: held = 0
            else: need += 1
    return need


def route_fits(route, stocks):
    """False when the route asks for the plain version of a move while Ryu has the charge: the game gives the charged one. stocks:
    combo_routes.stocks_before (None or 0: no charge). Another character's Hadoken never comes with one."""
    held = bool(stocks) and MARK not in (route or '').split(' > ')[0]
    for s in (route or '').split(' > ')[0 if held else 1:]:
        if s == STEP: held = True
        elif MARK in s: held = False
        elif held and PLAIN.match(s): return False
    return True
