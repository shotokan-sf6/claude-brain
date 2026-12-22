"""T-162b (2026-12-21): Drive Impact outcome fixes found by the coaching recount of drive_impact_events.

1. The capture state NOKI is the back dash (BAS_DASH_B; wakeup.py), not a hit state. driveimpact.py had it in HELD_ST, so a
   back dash through a Drive Impact read as a hit, a back dash after blocking one read as a crumple or wall stun, and a back
   dash on the start frame read as a wake-up with the opponent 'in hitstun'.
2. A crumple is read from the hit's damage reaction (victim_damage_info.actID 276 / 280) when the capture logged the hit;
   a plain hit (actID 200) followed by a combo had read as a crumple through the STUN_MIN frames-in-hitstun fallback.
3. A wall splat is also read from the victim's wall-splat reaction ids (moveframes.REACTION); a hit that carried the
   opponent into the wall more than 30 frames after the contact had read as a crumple.
4. A blocked Drive Impact that pushes the opponent into the wall before the splat is a wall stun: the wall is checked up to
   the frame the splat begins (it was checked over the first 30 frames only, so these read as crumples).

Each test fails on the T-162 code. Synthetic captures from test_driveimpact_t162 (made-up players, Ryu vs Ken).
"""
from test_driveimpact_t162 import Cap, _only, DIMP, DMG, GUARD

BACKDASH = dict(act_st_name='NOKI')


def _hit(c, frame, act, damage=1000, fw=False):
    c.hit('p1', frame, DIMP, damage, fw=fw)
    c.hits[-1]['victim_damage_info'] = {'actID': act}


# ---- 1. the back dash (NOKI) -----------------------------------------------------------------------------------------------

def test_back_dash_through_the_drive_impact_is_a_whiff():
    c = Cap()
    c.drive_impact('p1', 20)                                          # active from its 26th frame (capture frame 45)
    c.set('p2', 46, 66, posX=lambda i: 1.0 + (i - 45) * 0.1, **BACKDASH)   # Ken back dashes out of range, nothing hits
    r = _only(c.facts())
    assert (r['outcome'], r['contact_frames']) == ('whiffed', None)  # T-162: 'hit' (the back dash read as hitstun)


def test_back_dash_after_blocking_is_blocked_not_a_crumple():
    c = Cap()
    c.drive_impact('p1', 20)                                          # the player free at 87
    c.set('p2', 45, 70, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: 71 - i)
    c.set('p2', 71, 90, posX=lambda i: 1.0 + (i - 70) * 0.1, **BACKDASH)   # out of blockstun, back dash while it recovers
    r = _only(c.facts())
    assert r['outcome'] == 'blocked'                                  # T-162: 'crumple'


def test_back_dash_on_the_start_frame_is_a_committed_move():
    c = Cap()
    c.set('p2', 25, 45, **BACKDASH)
    c.drive_impact('p1', 30)
    r = _only(c.facts())
    assert (r['context'], r['opp_action'], r['opp_action_class']) == ('vs committed move', 'back dash', 'dash')   # T-162: wake-up, 'in hitstun'


# ---- 2. crumple from the hit's damage reaction ------------------------------------------------------------------------------

def test_plain_hit_then_a_combo_is_a_hit_not_a_crumple():
    c = Cap()
    c.drive_impact('p1', 20)
    c.set('p2', 45, 140, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 141 - i)   # 95 frames hit: the DI + a combo
    c.set('p2', 45, 260, hp=8000, hp_recoverable_cap=8000)
    _hit(c, 45, 200)                                                  # actID 200: the plain knockback, midscreen
    r = _only(c.facts())
    assert r['outcome'] == 'hit'                                      # T-162: 'crumple' (95 frames >= STUN_MIN)


def test_crumple_from_the_damage_reaction_without_the_punish_counter_flag():
    c = Cap()
    c.drive_impact('p1', 20)
    c.set('p2', 45, 80, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 81 - i)   # only 35 frames logged in hitstun
    c.set('p2', 45, 260, hp=9000, hp_recoverable_cap=9000)
    _hit(c, 45, 276)                                                  # actID 276: crumple (e.g. it armored a hit)
    r = _only(c.facts())
    assert r['outcome'] == 'crumple'                                  # T-162: 'hit'


def test_plain_hit_at_the_wall_is_still_a_wall_stun():
    c = Cap()
    c.set('p1', 1, 260, posX=5.65)
    c.set('p2', 1, 260, posX=7.4)                                     # Ken's back 0.25 units from the wall
    c.drive_impact('p1', 20)
    c.set('p2', 45, 140, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 141 - i)
    _hit(c, 45, 200)
    r = _only(c.facts())
    assert r['outcome'] == 'wall stun'


def test_a_wall_splat_reaction_later_than_30_frames_is_a_wall_stun():
    c = Cap()
    c.set('p1', 1, 260, posX=3.0)
    c.set('p2', 1, 260, posX=5.0)                                     # 2.65 units from the wall: not near it at the contact
    c.drive_impact('p1', 20)
    c.set('p2', 45, 140, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 141 - i)
    c.set('p2', 85, 120, action_id=284)                               # WALL_HIT: carried into the wall 40 frames later
    _hit(c, 45, 200)
    r = _only(c.facts())
    assert r['outcome'] == 'wall stun'                                # T-162: 'crumple' (95 frames in hitstun, far from the wall)


def test_blocked_and_pushed_into_the_wall_is_a_wall_stun():
    c = Cap()
    c.set('p1', 1, 260, posX=4.5)
    c.set('p2', 1, 260, posX=6.35)                                    # 1.3 units from the wall at the contact
    c.drive_impact('p1', 20, 130)                                     # the block's hitstop holds it (as in the captures)
    c.set('p2', 45, 109, act_st_name='DEF', action_id=GUARD, blockstun=34, posX=lambda i: min(7.65, 6.35 + (i - 45) * 0.02))
    c.set('p2', 110, 160, act_st_name='DAMAGE', action_id=DMG, blockstun=19, posX=7.65)   # pushed back 65 frames, then splats
    r = _only(c.facts())
    assert r['outcome'] == 'wall stun'                                # T-162: 'crumple' (the wall checked over 30 frames only)
