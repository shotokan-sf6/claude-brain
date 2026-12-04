"""Neutral movement counts from a capture, for the movement spectra (spectra.py; added 2026-12-04).

  import shared_core_movement as M; M.counts(capture_dict) -> {'p1': {...}, 'p2': {...}}

Neutral frames: live play (fight_st 4), the player is in a free ground state (standing, crouching, walking, dashing)
and on the ground, and the opponent isn't in hitstun, blockstun, a knockdown, wake-up, a hold or the air.
Counts per side (keys start with mv_ so they sit next to behavior.py's counts in beh_cache.json):
- mv_neutral          neutral frames
- mv_fwd / mv_back    neutral frames walking toward / away from the opponent (BAS_FORWARD* / BAS_BACKWARD*)
- mv_crouch           neutral frames crouching
- mv_walk_runs        unbroken walks in one direction (a "step"); mv_walk_frames their frames;
  mv_long_frames      frames in steps of 30+ frames (long stretches)
- mv_turns            a step in the other direction within 10 frames of the last one ending (direction changes)
- mv_dash_f / mv_dash_b   forward dashes / back dashes started while the opponent was free
- mv_raw_dr           Drive Rushes started while the opponent wasn't in blockstun or hitstun (raw, not a cancel)
- mv_gain             distance moved toward the opponent during neutral frames (capture units)
Work and calibration: work/movement-2026-12-04/, work/proposals/movement-and-combination-labels.md.
"""
import collections as C
from shared_core_analyze import mname

FREE = {'FOOTWORK', 'WALK', 'DASH', 'KDASH', 'DUCK_WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN'}
OPP_BUSY = {'DAMAGE', 'DOWN', 'GETUP', 'HOLD', 'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'FALL'}
DR = ('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'DRIVE_RUSH')
LONG = 30       # frames: a long stretch of walking
TURN_GAP = 10   # frames: a step the other way this soon after the last one is a direction change


def _kind(n, st):
    if n.startswith('BAS_FORWARD'): return 'F'
    if n.startswith('BAS_BACKWARD'): return 'B'
    if st in ('SIT', 'SITD') or 'CRH' in n: return 'C'
    return 'O'


def counts(d):
    fr = d['frames']; names = d.get('move_names', {})
    out = {}
    for me, op in (('p1', 'p2'), ('p2', 'p1')):
        c = C.Counter(); gain = 0.0
        cur = None; run = 0; last_dir = None; gap = 99; prev_n = ''; prev_x = None
        def close_run():
            nonlocal last_dir, gap
            c['mv_walk_runs'] += 1; c['mv_walk_frames'] += run
            if run >= LONG: c['mv_long_frames'] += run
            last_dir = cur; gap = 0
        for f in fr:
            x, o = f[me], f[op]
            n = mname(names, me, x.get('action_id')) or ''
            live = f.get('fight_st') == 4
            opp_free = o.get('act_st_name') not in OPP_BUSY and not o.get('hitstun') and not o.get('blockstun')
            if live and opp_free:
                if n.startswith(DR) and not prev_n.startswith(DR): c['mv_raw_dr'] += 1
                if n.startswith('BAS_DASH_F') and not prev_n.startswith('BAS_DASH_F'): c['mv_dash_f'] += 1
                if n.startswith('BAS_DASH_B') and not prev_n.startswith('BAS_DASH_B'): c['mv_dash_b'] += 1
            neutral = (live and opp_free and x.get('act_st_name') in FREE and not x.get('hitstun') and not x.get('blockstun')
                       and not (x.get('posY') or 0) and not (o.get('posY') or 0))
            k = _kind(n, x.get('act_st_name')) if neutral else None
            if neutral:
                c['mv_neutral'] += 1
                if k == 'F': c['mv_fwd'] += 1
                elif k == 'B': c['mv_back'] += 1
                elif k == 'C': c['mv_crouch'] += 1
                if prev_x is not None:
                    gain += (x['posX'] - prev_x) * (1 if o['posX'] > x['posX'] else -1)
            wk = k if k in ('F', 'B') else None
            if wk and wk == cur: run += 1
            else:
                if cur: close_run()
                if wk and last_dir and wk != last_dir and gap <= TURN_GAP: c['mv_turns'] += 1
                cur, run = wk, (1 if wk else 0)
            if not wk: gap += 1
            prev_n = n; prev_x = x['posX'] if neutral else None
        if cur: close_run()
        c['mv_gain'] = round(gain, 3)
        out[me] = dict(c)
    return out
