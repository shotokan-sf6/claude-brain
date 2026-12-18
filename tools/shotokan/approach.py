"""Approach movement per character: forward walk speed, forward dash, raw Drive Rush (T-106, shog approved 2026-12-18).

The block punish window check (shotokan/punish.py) asks whether a starter reaches from where the defender stood. A
defender can close distance first (T-104: 330 of 499 landed mid punishes came after the defender moved 0.3+ units
forward). This module measures, from the captures, how far each character gets in how many frames, and turns that into
the (press frame, distance gained) options punish.reaches_moving() checks.

Measured per character (calibrate(), written to frame_data\\movement_measured.json by cli.py punish backfill):
  walk    forward walk speed, units per frame: per game and side, the median per-frame step toward the opponent over WALK
          frames (0 < step < 0.2, 30+ frames: the same rule as safejump.facts_from_capture's walk allowance); the
          character's value is the median over games. [speed, games]
  dash    forward dash (BAS_DASH_F): frames from its first frame to the first frame of the next action (it can't be
          cancelled, so nothing comes out sooner) and the distance moved toward the opponent over the dash; medians over
          dashes that ran to their end without being hit or blocking, still 1+ unit from the opponent at the end (a dash
          into the opponent's body stops short) and ran at least to the frame the dash lets go (margin_frame: Rashid's
          dash cancelled into a special at frame 10 isn't a dash anyone can press out of), DASH_MIN+ frames long. [frames, distance, dashes]
  rush    raw Drive Rush: a Drive Rush (ATK_CTA_RUSH / ATK_CTA_DASH / DRIVE_RUSH) started from a Drive Parry (DPA_*).
            lead    the fewest parry frames before the rush starts (10th percentile of the parry frames run before it)
            first   the fewest rush frames before an attack comes out of it (10th percentile, rushes cancelled into an
                    attack; ATCK / SPECIAL / SUPER on the next frame)
            travel  per frame from the rush's first frame, the median distance moved toward the opponent (rushes with no
                    frame where the animation stood still, frames 1+ unit from the opponent; frames with RUSH_MIN+ samples)
          {lead, first, travel, n}
Every value needs MIN_N+ samples (walk: 1+ game); a character without a value has no option of that kind.

Options (options()): pressing a starter on frame p after the defender's first free frame (frame 0) with a gain of M units:
  walk    p = 0, 1, ... with M = walk x p (p = 0 is standing still)
  dash    p = dash frames + w, M = dash distance + walk x w (walk after the dash ends)
  rush    p = lead + m for m >= first, M = travel[m]; only when the defender has at least RUSH_COST Drive and isn't burnt
          out (shog, 2026-12-18: at least one bar at the time)
The momentum a rush carries into the attack's startup is not credited (travel stops where the attack starts), nor walking
during a starter's startup: both make the 'with movement' check stricter, never looser.

  samples(d, side_char, names) -> {'walk': [(char, speed)], 'dash': [(char, frames, dist)], 'rush': [(char, lead, first, travel)]}
  calibrate(samples) -> {char: {...}}          table() -> the stored table        options(char, horizon, drive_ok)
"""
import collections as C, json, os

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(TOOLS, 'frame_data', 'movement_measured.json')
MIN_N = 5            # dashes / rushes a character's value needs
RUSH_MIN = 5         # rush samples a travel frame needs
RUSH_COST = 10000    # Drive a raw Drive Rush needs (one bar; shog 2026-12-18)
RUSH_FRAMES = 45     # rush frames of travel kept
CLEAR = 1.0          # units: a dash / rush frame this close to the opponent may be stopped by their body
DASH_MIN = 12        # frames: shorter BAS_DASH_F runs are other actions under the dash's name (Rashid: 246 of 436 ran 5 frames, 0.3 units)
WALK_MIN = 30        # walking frames a game side needs (safejump's rule)
DR = ('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'DRIVE_RUSH')   # shared_core_movement.DR
ATTACK = ('ATCK', 'SPECIAL', 'SUPER')
_table = None


def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * q))]


def samples(d, side_char, names):
    """One loaded, labelled capture -> movement samples (see the module doc). side_char: {'p1': char, 'p2': char};
    names: label_capture's {side: {'%04d' id: name}}."""
    fr = d['frames']; n_ = len(fr)
    out = dict(walk=[], dash=[], rush=[])
    other = {'p1': 'p2', 'p2': 'p1'}
    for s in ('p1', 'p2'):
        o, ch = other[s], side_char[s]
        nm = lambda k: (names.get(s) or {}).get('%04d' % fr[k][s]['action_id'], '') if fr[k][s].get('action_id') is not None else ''
        x = lambda k, f: fr[k][s].get(f)
        toward = lambda k0: 1 if (fr[k0][o].get('posX') or 0) > (fr[k0][s].get('posX') or 0) else -1
        gap = lambda k: abs((fr[k][o].get('posX') or 0) - (fr[k][s].get('posX') or 0))
        live = lambda k: fr[k].get('fight_st') == 4
        busy = lambda k: x(k, 'act_st_name') == 'DAMAGE' or (x(k, 'hitstun') or 0) > 0 or (x(k, 'blockstun') or 0) > 0
        # ---- walk (safejump.facts_from_capture's rule)
        sp = []
        for k in range(1, n_):
            if x(k, 'act_st_name') == 'WALK' and x(k - 1, 'act_st_name') == 'WALK' and fr[k]['round'] == fr[k - 1]['round']:
                dx = ((x(k, 'posX') or 0) - (x(k - 1, 'posX') or 0)) * toward(k - 1)
                if 0 < dx < 0.2: sp.append(dx)
        if len(sp) >= WALK_MIN: out['walk'].append((ch, sorted(sp)[len(sp) // 2]))
        # ---- forward dashes and raw Drive Rushes
        for k in range(1, n_ - 1):
            n = nm(k)
            if not live(k) or (x(k, 'posY') or 0) > 0: continue
            new = x(k, 'action_id') != x(k - 1, 'action_id') or (x(k, 'action_frame') or 0) < (x(k - 1, 'action_frame') or 0)
            if not new: continue
            if n.startswith('BAS_DASH_F'):
                e = k + 1
                while (e < n_ and fr[e]['round'] == fr[k]['round'] and x(e, 'action_id') == x(k, 'action_id')
                       and (x(e, 'action_frame') or 0) >= (x(e - 1, 'action_frame') or 0) and not busy(e)): e += 1
                if e >= n_ or fr[e]['round'] != fr[k]['round'] or busy(e) or not live(e) or gap(e - 1) < CLEAR: continue
                if x(k, 'margin_frame') and e - k < x(k, 'margin_frame'): continue   # cancelled before it let go (Rashid's dash into a special)
                out['dash'].append((ch, e - k, round(((x(e - 1, 'posX') or 0) - (x(k, 'posX') or 0)) * toward(k), 4)))
            elif n.startswith(DR) and nm(k - 1).startswith('DPA'):
                lead = 0
                while k - 1 - lead >= 0 and nm(k - 1 - lead).startswith('DPA') and fr[k - 1 - lead]['round'] == fr[k]['round']: lead += 1
                e = k + 1; stall = False
                while e < n_ and fr[e]['round'] == fr[k]['round'] and x(e, 'action_id') == x(k, 'action_id') and not busy(e):
                    if (x(e, 'action_frame') or 0) <= (x(e - 1, 'action_frame') or 0): stall = True
                    e += 1
                first = e - k if (e < n_ and fr[e]['round'] == fr[k]['round'] and not busy(e) and x(e, 'act_st_name') in ATTACK) else None
                travel = []
                if not stall:
                    for j in range(k, min(e, k + RUSH_FRAMES)):
                        if gap(j) < CLEAR: break
                        travel.append(round(((x(j, 'posX') or 0) - (x(k, 'posX') or 0)) * toward(k), 4))
                out['rush'].append((ch, lead, first, travel))
    return out


def calibrate(smp):
    """samples (lists concatenated over captures) -> {char: {'walk': [speed, games], 'dash': [frames, dist, n],
    'rush': {'lead', 'first', 'travel', 'n'}}}."""
    wk, ds, rs = C.defaultdict(list), C.defaultdict(list), C.defaultdict(list)
    for ch, v in smp.get('walk', ()): wk[ch].append(v)
    for ch, f, dd in smp.get('dash', ()):
        if f >= DASH_MIN: ds[ch].append((f, dd))
    for ch, lead, first, tr in smp.get('rush', ()): rs[ch].append((lead, first, tr))
    out = C.defaultdict(dict)
    for ch, xs in wk.items():
        out[ch]['walk'] = [round(_pct(xs, 0.5), 4), len(xs)]
    for ch, xs in ds.items():
        if len(xs) >= MIN_N: out[ch]['dash'] = [_pct([f for f, _ in xs], 0.5), round(_pct([dd for _, dd in xs], 0.5), 3), len(xs)]
    for ch, xs in rs.items():
        firsts = [f for _, f, _ in xs if f is not None]
        if len(xs) < MIN_N or len(firsts) < MIN_N: continue
        travel = []
        for j in range(RUSH_FRAMES):
            col = [tr[j] for _, _, tr in xs if len(tr) > j]
            if len(col) < RUSH_MIN: break
            travel.append(round(_pct(col, 0.5), 3))
        out[ch]['rush'] = dict(lead=_pct([l for l, _, _ in xs], 0.1), first=_pct(firsts, 0.1), travel=travel, n=len(xs))
    return {ch: dict(sorted(v.items())) for ch, v in sorted(out.items())}


def write(cal, path=None):
    global _table
    json.dump({'note': 'Approach movement per character (shotokan/approach.py, cli.py punish backfill, T-106), from the captures. '
                       'walk = [forward walk speed, units per frame, games]; dash = [forward dash frames, distance in units, dashes]; '
                       'rush = raw Drive Rush from a Drive Parry: lead (fewest parry frames before it), first (fewest rush frames '
                       'before an attack), travel (median units moved per rush frame), n. Squares = units / 2.',
               'movement': cal}, open(path or FILE, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    _table = None


def table():
    global _table
    if _table is None:
        try: _table = json.load(open(FILE, encoding='utf-8')).get('movement', {})
        except (OSError, ValueError): _table = {}
    return _table


def drive_ok(drive):
    """A raw Drive Rush is possible: the defender's Drive (0 in burnout) was at least RUSH_COST. Unknown (None): no."""
    return drive is not None and drive >= RUSH_COST


def options(char, horizon, rush=False):
    """[(press frame, units gained)] from the defender's first free frame, press frames 0..horizon. Always holds (p, 0) or
    better for every p (standing still), so a 'with movement' check is never stricter than the stand-still one."""
    mv = table().get(char) or {}
    w = (mv.get('walk') or [0])[0] or 0
    best = {p: w * p for p in range(horizon + 1)}
    dash = mv.get('dash')
    if dash:
        f, dd = dash[0], dash[1]
        for p in range(f, horizon + 1): best[p] = max(best[p], dd + w * (p - f))
    r = mv.get('rush')
    if rush and r and r.get('travel'):
        for m in range(r['first'], len(r['travel'])):
            p = r['lead'] + m
            if p <= horizon: best[p] = max(best[p], r['travel'][m])
    return sorted(best.items())
