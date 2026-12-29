"""T-292 (2026-12-29): a perfect parry of a jump-in is its own result, "perfect parried".

A Drive Parry of a jump-in was read from the defender's blockstun, and a perfect parry has none, so the jump was stored as "empty"
(or "landing punished" when the punish after it hit), and a defender who was in a move when the jump started counted as busy.
Now the capture's ParryJust stat says so. "parried" stays a regular parry: a follow-up label (T-293) counts the jumps
after one and must leave perfect parries out. Synthetic captures only: made-up players, Ryu (p1) jumps at Ken (p2).
Every test fails on the code before, except those marked "as before".
"""
import pytest

import shared_core_antiair as J
import shared_core_db as D
from test_driveimpact_t162 import Cap, NAMES as BASE, DMG, STAND, GUARD
from test_wakeup_tech_t254 import loaded as _loaded

JUMP, AIR, JMK, PARRY, MP5, AIRFB = 900, 901, 910, 800, 920, 930
START, UP, HIT, LAND = 100, 104, 138, 146


@pytest.fixture(autouse=True)
def names(monkeypatch):
    extra = {'0800': 'DPA_STD_START', '0900': 'BAS_JUMP_F_START', '0901': 'BAS_JUMP_F_AIR', '0910': 'ATK_JMK', '0920': 'ATK_5MP', '0930': 'SPA_AIRFIREBALL'}
    monkeypatch.setattr('test_wakeup_tech_t254.NAMES', {s: {**n, **extra} for s, n in BASE.items()})


def jump(attack=True, far=False):
    c = Cap(320)
    c.set('p1', 1, 320, posX=-1.0); c.set('p2', 1, 320, posX=6.0 if far else 0.2)
    c.set('p1', START, UP - 1, act_st_name='JUMP', action_id=JUMP, action_frame=lambda i: i - START)
    c.set('p1', UP, LAND - 1, act_st_name='JUMP_NORM', action_id=AIR, action_frame=lambda i: i - UP, posY=1.0)
    if attack: c.set('p1', HIT - 8, LAND - 1, act_st_name='ATCK', action_id=JMK, action_frame=lambda i: i - HIT + 8)
    return c


def parry(c, first=HIT - 4, last=HIT + 20, blockstun=False):
    c.set('p2', first, last, act_st_name='PARRY', action_id=PARRY, action_frame=lambda i: i - first)
    if blockstun: c.set('p2', HIT, HIT + 14, blockstun=lambda i: HIT + 15 - i)
    return c


def stats(*perfect, zero=True):
    """The capture's stats: both sides at 0 on the first frame, then p2's ParryJust going up on each given frame."""
    out = [dict(frame=1, player=p, round=0, stage_timer=1, changed=dict(ParryJust=0, Parry=0)) for p in ('p1', 'p2')] if zero else []
    return out + [dict(frame=f, player='p2', round=0, stage_timer=f, changed=dict(ParryJust=n)) for n, f in enumerate(perfect, 1)]


def fireball(c, thrown, contact, log=True):
    """p1's projectile: on screen from `thrown`, perfect parried by p2 on `contact` (only the defender stops, 10 frames)."""
    c.set('p2', contact, contact + 9, hitstop=lambda i: contact + 10 - i)
    f = dict(mActionId=1, mActUniqueId=7, mMasterActId=AIRFB, pl_no=0)
    c.projs = [dict(frame=thrown, slot=3, fields=dict(f, routine_0=1, attack_cnt=0)),
               dict(frame=contact, slot=3, fields=dict(f, routine_0=2, attack_cnt=1, hit_st=0x80450000)),
               dict(frame=contact + 12, slot=3, fields=dict(f, routine_0=3, attack_cnt=1))] if log else []
    return c


def rows(c, st):
    import defense_backfill as B
    import shared_core_analyze as A
    d, _, _ = _loaded(c); d['stats'] = st; d['projectiles'] = getattr(c, 'projs', [])
    mp = pytest.MonkeyPatch(); mp.setattr(A, 'load_capture', lambda path: d)   # the reader every rebuild and test shares
    try: return B.game_rows('TESTWK01.json', jumps_only=True)[1]
    finally: mp.undo()


def one(c, st):
    r = rows(c, st); assert len(r) == 1
    return r[0]


def test_a_perfect_parry_is_its_own_result():
    r = one(parry(jump()), stats(HIT))
    assert (r['result'], r['defender_free'], r['pressed'], r['anti_air_with']) == ('perfect parried', True, None, None)
    m = J.summary([r], 'p2')
    assert (m['jump_ins_free'], m['jump_ins_stopped'], m['jump_ins_anti_aired'], m['jump_ins_empty']) == (1, 1, 0, 0)


def test_a_punish_that_hits_on_landing_does_not_hide_the_parry():
    c = parry(jump(), last=HIT + 2)
    c.set('p2', HIT + 3, HIT + 20, act_st_name='ATCK', action_id=MP5, action_frame=lambda i: i - HIT - 3)
    c.set('p1', LAND, LAND + 20, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: LAND + 21 - i)
    r = one(c, stats(HIT))
    assert r['result'] == 'perfect parried' and r['pressed'] is None   # the button came after the parry


def test_a_defender_busy_when_the_jump_started_was_free_to_parry():
    c = jump(); c.set('p2', START - 5, HIT - 5, act_st_name='ATCK', action_id=MP5, action_frame=lambda i: i - START + 5)
    r = one(parry(c), stats(HIT))
    assert (r['result'], r['defender_free']) == ('perfect parried', True)


def test_a_perfect_parry_far_from_the_landing_still_counts():
    """An empty jump only counts in range; a jump-in that was touched counts wherever it lands, as a blocked one does."""
    r = one(parry(jump(far=True)), stats(HIT))
    assert r['result'] == 'perfect parried'


def test_a_regular_parry_reads_as_before():
    """As before: blockstun, no ParryJust."""
    assert one(parry(jump(), blockstun=True), stats())['result'] == 'parried'


def test_an_empty_jump_and_a_parry_it_baited_stay_empty():
    """As before."""
    assert one(jump(attack=False), stats())['result'] == 'empty'
    assert one(parry(jump(attack=False)), stats())['result'] == 'empty'


def test_a_block_reads_as_before():
    """As before."""
    c = jump(); c.set('p2', HIT, HIT + 14, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: HIT + 15 - i)
    assert one(c, stats())['result'] == 'blocked'


def test_a_perfect_parry_before_the_jump_or_after_it_is_not_this_jump():
    """As before: the stat only counts while the jumper is in the air or landing."""
    assert one(jump(attack=False), stats(START - 20, LAND + 30))['result'] == 'empty'


@pytest.mark.parametrize('then, want', [(None, 'empty'), ('hit', 'hit'), ('blocked', 'blocked')])
def test_a_fireball_perfect_parried_under_the_jump_is_not_the_jump(then, want):
    """As before (and on the first version of this fix it failed): Ryu jumps after a fireball, Ken perfect parries the fireball,
    and the jump then ends its own way."""
    c = fireball(parry(jump(attack=bool(then)), first=UP + 2, last=UP + 12), START - 30, UP + 8)
    if then == 'hit': c.set('p2', HIT, HIT + 20, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: HIT + 21 - i)
    if then == 'blocked': c.set('p2', HIT, HIT + 14, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: HIT + 15 - i)
    assert one(c, stats(UP + 8))['result'] == want


def swing(c, a, b):
    """p1 is in an attack state on frames a..b of the jump (an air teleport, a float, an early button)."""
    c.set('p1', a, b, act_st_name='SPECIAL', action_id=JMK, action_frame=lambda i: i - a)
    return c


def test_a_fireball_parried_while_the_jumper_is_in_an_attack_does_not_hide_the_anti_air():
    """A fireball thrown before the jump, perfect parried while the jumper is already in a move, then a real anti-air."""
    c = fireball(parry(swing(jump(attack=False), UP + 2, LAND - 1), first=UP + 4, last=UP + 12), START - 30, UP + 8)
    c.set('p2', HIT - 8, HIT + 12, act_st_name='ATCK', action_id=MP5, action_frame=lambda i: i - HIT + 8)
    c.set('p1', HIT, HIT + 30, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: HIT + 31 - i)
    r = one(c, stats(UP + 8))
    assert (r['result'], r['anti_air_with']) == ('anti-air', '5MP')


def test_a_fireball_parried_under_an_attack_does_not_add_a_jump_that_ends_far_away():
    c = fireball(parry(swing(jump(attack=False, far=True), UP + 2, LAND - 1), first=UP + 4, last=UP + 12), START - 30, UP + 8)
    assert rows(c, stats(UP + 8)) == []


def test_a_regular_parry_of_the_jump_in_after_a_perfect_parry_of_the_fireball():
    c = fireball(parry(swing(jump(), UP + 2, HIT - 9), first=UP + 4, blockstun=True), START - 30, UP + 8)
    assert one(c, stats(UP + 8))['result'] == 'parried'


@pytest.mark.parametrize('recovered', [False, True])
def test_the_jumps_own_fireball_perfect_parried_is_its_result(recovered):
    """An air fireball thrown in this jump is the jump-in attack, also when the jumper is out of the move again by then."""
    c = jump(attack=False); c.set('p1', UP + 4, HIT - 4 if recovered else LAND - 1, act_st_name='SPECIAL', action_id=AIRFB, action_frame=lambda i: i - UP - 4)
    r = one(fireball(parry(c), UP + 14, HIT), stats(HIT))
    assert r['result'] == 'perfect parried' and r['defender_free']


def test_a_later_part_of_an_object_set_up_before_the_jump_is_not_the_jumps_own():
    """Arjun's Divine Pillar: a second object appears while the owner is in the air, out of no move of the jump."""
    c = fireball(parry(jump(), first=UP + 4, last=HIT - 1), UP + 8, UP + 8)
    c.set('p2', HIT, HIT + 14, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: HIT + 15 - i)
    assert one(c, stats(UP + 8))['result'] == 'blocked'


def test_a_projectile_the_log_lacks_is_no_jump_in():
    """Only the defender's 10-frame stop says it was a projectile (a late hit, or a full log): nothing says this jump threw it."""
    c = fireball(parry(swing(jump(attack=False), UP + 2, LAND - 1), first=UP + 4, last=UP + 12), START - 30, UP + 8, log=False)
    assert one(c, stats(UP + 8))['result'] == 'empty'


def test_perfect_parries_reads_only_a_rise():
    """The first value is the starting count, not a parry; a frame the capture doesn't have is left out."""
    d, _, _ = _loaded(jump())
    d['stats'] = [dict(frame=1, player='p2', changed=dict(ParryJust=2)), dict(frame=50, player='p2', changed=dict(ParryJust=3)),
                  dict(frame=60, player='p2', changed=dict(ParryJust=3)), dict(frame=70, player='p2', changed=dict(Parry=9)), dict(frame=99999, player='p2', changed=dict(ParryJust=4))]
    got = J.perfect_parries(d)
    assert [d['frames'][k]['i'] for k in got['p2']] == [50] and not got['p1']
    d['stats'] = None
    assert J.perfect_parries(d) == {'p1': {}, 'p2': {}}


def test_the_analyzer_reads_it_too(tmp_path):
    """The ingest path, analyze() itself, not only the rebuild."""
    import json
    import shared_core_analyze as A
    d, _, _ = _loaded(parry(jump())); d['stats'] = stats(HIT)
    p = tmp_path / 'c.json'; p.write_text(json.dumps(d), encoding='utf-8')
    r = A.analyze(str(p), 1, 'P1-Test')
    assert [x['result'] for x in r['jump_ins']] == ['perfect parried']
