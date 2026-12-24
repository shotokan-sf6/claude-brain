"""Ed's Psycho Flicker (T-214, 2026-12-24): one use is one move, named from the game's move ids.

A charged or OD Flicker that touches the opponent goes on into the pull (raw name SP_01_PsychoAnchor*), which read as a
move of its own ('Psycho Anchor', with Psycho Spark's -5 on block). A charged Flicker read like the quick one, and an OD on
under 2 Drive bars read plain. Synthetic captures only (ADR 0006).
"""
import pytest

import shared_core_analyze as A
import shared_core_projectiles as P
import shared_core_turns as T
from shotokan import capcom as CC, driveimpact as DI, framedata as FD, moveframes as MF

IDLE = 1
F, SHOOT, PULL = 'SP_01_PsychoFlicker_Start', 'SP_01_PsychoFlicker_Shoot_', 'SP_01_PsychoAnchor'
NAMES = {'0001': 'BAS_STD_Loop', '0929': PULL, '0930': PULL + '_Air', '0931': PULL + '_Air', '0932': PULL + '_Guard',
         '0934': F, '0935': 'SP_01_PsychoFlicker_Loop', '0936': SHOOT + 'L', '0937': SHOOT + 'L', '0940': SHOOT + 'L', '0941': '_0941',
         '0942': F, '0943': 'SP_01_PsychoFlicker_Loop', '0944': SHOOT + 'M', '0948': SHOOT + 'M', '0949': '_0949', '0950': F, '0953': SHOOT + 'H', '0954': SHOOT + 'H',
         '0956': PULL, '0957': PULL + '_Air', '0958': PULL + '_Guard', '0959': F, '0986': 'KILLSTEP_F', '0999': 'SPA_PsychoCombination_H'}
CHARGED = 'Psycho Flicker (charged)'


def capture(script, hits=(), drive=None):
    """script: (action id, frames[, state]) of Ed on p1; hits: (frame index, action id). No input is ever pressed, so every
    strength has to come from the ids."""
    fr = []
    for aid, n, *st in script:
        for j in range(n):
            fr.append(dict(fight_st=4, i=len(fr) + 1, round=0, round_timer=99,
                           p1=dict(act_st_name=st[0] if st else 'FOOTWORK' if aid == IDLE else 'SPECIAL', action_id=aid, action_frame=j,
                                   drive=drive or 60000, input=0, posX=0.0, hitstop=0, blockstun=0, hitstun=0),
                           p2=dict(act_st_name='FOOTWORK', action_id=IDLE, action_frame=0, drive=60000, input=0, posX=1.0, hitstop=0,
                                   blockstun=0, hitstun=0)))
    d = dict(info=dict(p1_char='Ed', p2_char='Ryu', p1_control=0, p2_control=0, replay_id='TEST'), frames=fr, stats=[],
             hits=[dict(frame=k + 1, attacker='p1', victim='p2', attacker_action_id=a, victim_action_id=IDLE) for k, a in hits],
             move_names=dict(p1=dict(NAMES), p2={'0001': 'BAS_STD_Loop'}))
    _, names = A.label_capture(d)
    return d, names, [A.pretty(A.mname(names, 'p1', f['p1']['action_id']), 'Ed') for f in fr]


def presses(d, names, n):
    return [k for k in T._presses(d['frames'], 'p1', 0, n, names, A.mname, A._same_move)]


@pytest.mark.parametrize('script, want', [
    ([(959, 29), (956, 37)], 'Psycho Flicker (OD)'),                 # hit
    ([(959, 29), (957, 37)], 'Psycho Flicker (OD)'),                 # hit in the air
    ([(959, 29), (958, 37)], 'Psycho Flicker (OD)'),                 # blocked
    ([(959, 60)], 'Psycho Flicker (OD)'),                            # whiffed
    ([(934, 1), (959, 29), (958, 37)], 'Psycho Flicker (OD)'),       # one kick a frame before the other
    ([(934, 28), (940, 9), (932, 37)], CHARGED + ' (L)'),
    ([(942, 34), (948, 9), (929, 37)], CHARGED + ' (M)'),
    ([(950, 34), (954, 9), (931, 37)], CHARGED + ' (H)'),
    ([(934, 28), (935, 30), (940, 33)], CHARGED + ' (L)'),           # whiffed: the shot's id says it, not the pull
    ([(942, 82), (949, 9), (929, 37)], CHARGED + ' (M)'),            # level 3: a shot without a name in the move list
    ([(934, 72), (941, 9), (933, 37)], CHARGED + ' (L)'),            # ... and its blocked pull without one
    ([(934, 11), (936, 26), (937, 6)], 'Psycho Flicker (L)'),
    ([(942, 15), (944, 34)], 'Psycho Flicker (M)'),
    ([(950, 12), (953, 20)], 'Psycho Flicker (H)'),
])
def test_one_flicker_is_one_move(script, want):
    n = sum(x[1] for x in script)
    d, names, lab = capture([(IDLE, 5)] + script + [(IDLE, 5)])
    assert set(lab[5:5 + n]) == {want}
    assert presses(d, names, len(lab)) == [5]                          # the shot and the pull are no presses of their own
    assert [f['p1']['raw_action_id'] for f in d['frames'][5:5 + n]] == [a for a, m, *_ in script for _ in range(m)]


def test_od_is_od_without_two_drive_bars():
    _, _, lab = capture([(IDLE, 5), (959, 29), (956, 37), (IDLE, 5)], drive=9000)   # Drive never drops by 2 bars here
    assert set(lab[5:71]) == {'Psycho Flicker (OD)'}


def test_hold_cancelled_into_kill_rush_has_no_charged_shot():
    _, _, lab = capture([(IDLE, 5), (942, 50), (986, 31), (IDLE, 5)])
    assert set(lab[5:55]) == {'Psycho Flicker (M)'} and set(lab[55:86]) == {'Kill Rush'}


def test_hits_of_the_shot_and_the_pull_are_the_same_move():
    d, names, _ = capture([(IDLE, 5), (959, 29), (956, 37), (IDLE, 5)], hits=[(33, 959), (47, 956)])
    got = [A.pretty(names['p1']['%04d' % h['attacker_action_id']], 'Ed') for h in d['hits']]
    assert got == ['Psycho Flicker (OD)'] * 2 and [h['attacker_raw_action_id'] for h in d['hits']] == [959, 956]
    # the shot's hit written a frame after the pull began still names the shot
    d, names, _ = capture([(IDLE, 5), (942, 34), (949, 9), (929, 37)], hits=[(49, 949)])
    assert A.pretty(names['p1']['%04d' % d['hits'][0]['attacker_action_id']], 'Ed') == CHARGED + ' (M)'


def test_back_to_back_flickers_are_two_moves():
    d, names, lab = capture([(IDLE, 5), (959, 29), (956, 37), (950, 12), (953, 20), (950, 12), (953, 20), (IDLE, 5)])
    assert presses(d, names, len(lab)) == [5, 71, 103]
    assert lab[5] == 'Psycho Flicker (OD)' and set(lab[71:135]) == {'Psycho Flicker (H)'}


def test_an_od_flicker_and_the_pull_in_the_routes_steps():
    """What combo_route collapses: one label from start to pull, then the follow-up."""
    _, _, lab = capture([(IDLE, 5), (959, 29), (956, 37), (999, 20), (IDLE, 5)])
    steps = [x for i, x in enumerate(lab) if x != lab[i - 1] and 'STD' not in x]
    assert steps == ['Psycho Flicker (OD)', 'Psycho Blitz']


def test_a_grabbed_ed_does_no_flicker():
    """A throw plays its own actions on the held player: under Ed's table those ids read as the Flicker's."""
    d, names, lab = capture([(IDLE, 5), (932, 40, 'HOLD'), (IDLE, 5), (943, 9, 'HOLD'), (IDLE, 5)])
    assert not any('Flicker' in x or 'Anchor' in x for x in lab)
    assert not any(A.is_move(A.mname(names, 'p1', f['p1']['action_id']), 'Ed') for f in d['frames'][5:45])
    assert d['frames'][5]['p1']['raw_action_id'] == 932


def test_a_grab_that_ends_in_damage_is_no_flicker():
    """The held player's state turns to DAMAGE before the grab's id ends: still the grab's action. A use Ed starts right after is his."""
    d, names, lab = capture([(IDLE, 5), (943, 20, 'HOLD'), (943, 4, 'DAMAGE'), (942, 15), (944, 10), (IDLE, 5)])
    assert not any('Flicker' in x for x in lab[:29]) and set(lab[29:54]) == {'Psycho Flicker (M)'}
    assert [k for k, f in enumerate(d['frames']) if f['p1'].get('use_start')] == [29]


def test_a_flicker_under_way_at_the_first_frame_keeps_its_name():
    _, _, lab = capture([(944, 10), (IDLE, 5)])
    assert set(lab[:10]) == {'Psycho Flicker (M)'}


# ---- two Flickers in a row are two moves for every reader that asks whether a move is still going (T-214)

def blocked(d, a, b):
    """Ryu blocks from frame index a, free at b."""
    for k in range(a, b): d['frames'][k]['p2'].update(blockstun=b - k, act_st_name='DEF')
    return d['frames']


def windows(fr, names):
    return A.block_punish_windows(fr, names, {'p1': 'A', 'p2': 'B'}, {'p1': 'Ed', 'p2': 'Ryu'}, {'p1': 'p2', 'p2': 'p1'}, 'TEST')


@pytest.mark.parametrize('second', [[(942, 15), (944, 34)], []])
def test_the_punish_window_ends_where_the_next_flicker_starts(second):
    d, names, _ = capture([(IDLE, 5), (942, 15), (944, 34)] + second + [(IDLE, 40)])   # the first is over at 54
    fr = blocked(d, 21, 48)
    assert [w['adv'] for w in windows(fr, names)] == [-6]


def test_a_second_flicker_inside_the_blockstun_is_no_window():
    d, names, _ = capture([(IDLE, 5), (942, 15), (944, 20), (942, 15), (944, 34), (IDLE, 40)])   # the second starts at 40
    assert windows(blocked(d, 21, 48), names) == []


def test_the_first_flickers_recovery_ends_at_the_second():
    """After a hit (attacker_free) and after a block (_att_free): the second one was a new press on frame 54."""
    d, names, _ = capture([(IDLE, 5), (942, 15), (944, 34), (942, 15), (944, 34), (IDLE, 40)])
    fr = d['frames']
    for f in fr: f['p1'].update(margin_frame=34, end_frame=40)
    raw = lambda j: A.mname(names, 'p1', fr[j]['p1']['action_id'])
    assert A.attacker_free(fr, 'p1', 25, raw) == 54
    assert T._att_free(blocked(d, 21, 48), 'p1', 21, 21, names, A.mname, A._same_move) == (54, 'press')


def test_one_id_played_twice_is_two_moves():
    """A whiffed OD Flicker is one id from start to end; the second one starts on the next frame."""
    d, names, _ = capture([(IDLE, 5), (959, 60), (959, 60), (IDLE, 40)])
    assert presses(d, names, len(d['frames'])) == [5, 65]
    assert T._att_free(blocked(d, 33, 50), 'p1', 33, 33, names, A.mname, A._same_move) == (65, 'press')


def test_the_projectile_reader_sees_the_second_flicker():
    d, names, _ = capture([(IDLE, 5), (942, 15), (944, 34), (942, 15), (944, 34), (IDLE, 40)])
    fr = d['frames']
    assert P._owner_next(fr, 'p1', 'p2', 25, 80, names, A.mname, A._same_move, []) == 'special'
    assert P._response(fr, 'p1', 'p2', 50, 80, names, A.mname, []) == ('special', 54)
    d, names, _ = capture([(IDLE, 5), (959, 60), (959, 60), (IDLE, 40)])
    assert P._owner_next(d['frames'], 'p1', 'p2', 25, 80, names, A.mname, A._same_move, []) == 'special'
    assert P._response(d['frames'], 'p1', 'p2', 50, 80, names, A.mname, []) == ('special', 65)


def test_the_drive_impact_reader_counts_from_the_second_flicker():
    d, names, _ = capture([(IDLE, 5), (942, 15), (944, 34), (942, 15), (944, 34), (IDLE, 90)])
    for f in d['frames']:
        for s in ('p1', 'p2'): f[s].update(hp=10000, posY=0.0, super=0, burnout=False)
    names['p2']['0300'] = 'ATK_CTA'
    for j, f in enumerate(d['frames'][60:126]): f['p2'].update(act_st_name='SPECIAL', action_id=300, action_frame=j)
    r = DI.facts_from_capture(None, loaded=(d, {'p1': 'Ed', 'p2': 'Ryu'}, names))['dis']
    assert [(x['side'], x['opp_action'], x['opp_frames_in']) for x in r] == [('p2', 'Psycho Flicker (M)', 6)]


def test_the_measured_reference_sees_two_uses():
    """_Shoot_M into _Start reads as 'a later part' by name, so the two were one long move."""
    d, names, _ = capture([(IDLE, 5), (942, 15), (944, 34), (942, 15), (944, 34), (IDLE, 40)])
    m = MF.facts_from_capture(None, (d, {'p1': 'Ed', 'p2': 'Ryu'}, names))['p1']['moves']
    assert set(m) == {942} and sum(m[942]['obs']['start'].values()) == 2


def analyzed(tmp_path, script, block=None, hit=None):
    import json
    d, _, _ = capture(script)
    d['move_names'] = dict(p1=dict(NAMES), p2={'0001': 'BAS_STD_Loop', '0100': 'ATK_5MP'})
    d['info'].update(p1_name='A', p2_name='B', round_results=[dict(finish_type=0, round=1, win_player=0)])
    for k, f in enumerate(d['frames']):
        for s in ('p1', 'p2'):
            f[s].update(hp=10000, hp_recoverable_cap=10000, posY=0.0, super=0, burnout=False, dir=1, combo_count=0)
            f[s]['action_id'] = f[s].pop('raw_action_id'); f[s].pop('use_start', None)
        if block and block[0] <= k < block[1]: f['p2'].update(blockstun=block[1] - k, act_st_name='DEF')
        if hit and hit - 5 <= k < hit + 20: f['p2'].update(act_st_name='ATCK', action_id=100, action_frame=k - hit + 5)
        if hit and hit <= k < hit + 20: f['p1'].update(act_st_name='DAMAGE', action_id=IDLE, hitstun=hit + 20 - k)
    if hit:
        d['hits'] = [dict(attacker='p2', victim='p1', attacker_action_frame=5, attacker_action_id=100, attacker_combo_count=1, attacker_combo_damage=600,
                          frame=hit + 1, round=0, stage_timer=hit, victim_action_id=0, victim_counter=dict(dm=False, fw=False, trg=0),
                          victim_damage_info={}, victim_hit={}, victim_hp=9400, victim_posY=0.0)]
    p = tmp_path / 'a.json'; p.write_text(json.dumps(d), encoding='utf-8')
    return A.analyze(str(p), 1, 'A')


def test_the_usage_count_sees_both(tmp_path):
    for script in ([(942, 15), (944, 34)] * 2, [(959, 60)] * 2):
        R = analyzed(tmp_path, [(IDLE, 5)] + script + [(IDLE, 40)])
        assert [n for lab, n in R['usage']['A'] if 'Flicker' in lab] == [2]


def test_a_second_flicker_hit_after_a_blocked_one_was_pressed_after_the_turn(tmp_path):
    """The hit lands in the second one's startup: the first one's recovery wasn't what got punished."""
    R = analyzed(tmp_path, [(IDLE, 5), (942, 15), (944, 34), (942, 15), (944, 34), (IDLE, 40)], block=(21, 48), hit=60)
    assert [r['lens'] for r in R['rows']] == ['Pressed after turn ended']


def test_ids_that_are_no_flicker_stay():
    """A move list that gives these ids other names (a later patch) is left to the older passes."""
    d = capture([(IDLE, 5)])[0]
    nm = {'0934': 'SPA_SP4_L', '0956': 'SPA_SP4_H'}
    A.label_ed_flicker(d['frames'], [], 'p1', nm)
    assert nm == {'0934': 'SPA_SP4_L', '0956': 'SPA_SP4_H'}


def _row(name, inp, st, adv, su):
    return dict(section='Special Moves', name=name, input=inp, strength=st, od=st is None, startup=su, block_adv=adv, raw={})


@pytest.fixture
def capcom_dir(tmp_path, monkeypatch):
    import json
    (tmp_path / 'capcom').mkdir()
    rows = [_row('L Psycho Flicker(Lv1)', '236LK', 'L', -91, 11), _row('L Psycho Flicker(Lv2)', '236[LK]', 'L', 92, 41),
            _row('M Psycho Flicker(Lv1)', '236MK', 'M', -93, 12), _row('M Psycho Flicker(Lv2)', '236[MK]', 'M', 94, 42),
            _row('H Psycho Flicker(Lv1)', '236HK', 'H', None, 13), _row('H Psycho Flicker(Lv2)', '236[HK]', 'H', None, 43),
            _row('OD Psycho Flicker', '236KK', None, 95, 44), _row('Psycho Spark', '236P', None, -99, 45)]
    (tmp_path / 'capcom' / 'ed.json').write_text(json.dumps(dict(character='Ed', moves=rows)), encoding='utf-8')
    CC.clear_cache()
    yield str(tmp_path / 'capcom')
    CC.clear_cache()


def test_quick_and_charged_read_their_own_row(capcom_dir):
    """Made-up values: each version answers from its own Capcom row, never from Psycho Spark's."""
    mf = {'characters': {'Ed': {'20261217': [dict(id=i, name=F, label=f'Psycho Flicker ({s})', input=inp, starts=9, kind='special', fields={})
                                             for i, s, inp in ((934, 'L', '236LK'), (942, 'M', '236MK'), (950, 'H', '236HK'), (959, 'OD', '236KK'))]}}}
    get = lambda lab, f: FD.lookup('Ed', lab, f, mf=mf, cc_dir=capcom_dir, sources=('measured', 'capcom'))[0]
    want = {'Psycho Flicker (L)': (-91, 11), 'Psycho Flicker (M)': (-93, 12), 'Psycho Flicker (H)': (None, 13), 'Psycho Flicker (OD)': (95, 44),
            CHARGED + ' (L)': (92, 41), CHARGED + ' (M)': (94, 42), CHARGED + ' (H)': (None, 43), CHARGED: (None, None)}
    assert {k: (get(k, 'block_adv'), get(k, 'startup')) for k in want} == want


def test_measured_table_has_no_row_for_the_pull():
    row = lambda i, n, l, inp: dict(id=i, name=n, label=l, input=inp, fields={})
    chars = {'Ed': {'20261217': [row(956, PULL, 'Psycho Anchor', '236LP'), row(957, PULL + '_Air', 'Psycho Anchor', None), row(959, F, 'Psycho Flicker (OD)', '236KK')]},
             'Ryu': {'20261217': [row(956, 'SPA_TATSUMAKI', 'Tatsumaki', '214K')]}}
    assert MF.ed_flicker(chars) == 2
    assert [m['id'] for m in chars['Ed']['20261217']] == [959] and len(chars['Ryu']['20261217']) == 1
    assert MF.ed_flicker(chars) == 0
