"""Lengths and advantages end with a round's last fight frame (T-195, 2026-12-23).

A capture goes on after the K.O. or time-over (fight_st 5, then 6 until the next round), and a recording keeps a different number
of those frames each time. A burnout, an install or a projectile that was still there ran on through them, a block advantage was
read from a player the round's end had set free, and two recordings of one replay gave different notes. The K.O. hit itself
lands on the first fight_st 5 frame, so hits, damage and results are still read there. Synthetic frames only (ADR 0006).
"""
import copy, importlib.util, json, os

import pytest

import shared_core_analyze as A
import shared_core_doll as DO
import shared_core_projectiles as PR
import shared_core_turns as T
from shotokan import burnout as BO, gamestate as G, install as IN

HERE = os.path.dirname(os.path.abspath(__file__))
OTHER = {'p1': 'p2', 'p2': 'p1'}


def synthetic():
    spec = importlib.util.spec_from_file_location('synthetic_capture', os.path.join(HERE, 'fixtures', 'synthetic_capture.py'))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.build()


def two_rounds(tail1, tail2, burnt=((150, 'p1'),), fight_st=True):
    """The hand-built round twice, each ended by its fourth hit (P2 at 0 on the first decided frame, 181), followed by tail1 / tail2
    frames after the K.O. `burnt`: (frame of the round, side) a burnout starts on; it lasts until the next round."""
    d = synthetic(); base = d['frames'][:180]; frames, hits, i = [], [], 0
    for rnd, tail in enumerate((tail1, tail2)):
        for k in range(180 + tail):
            f = copy.deepcopy(base[min(k, 179)]); i += 1
            f.update(i=i, round=rnd, stage_timer=k + 1, fight_st=4 if k < 180 else 5 if k < 200 else 6)
            if k >= 180:
                f['p1'].update(act_st_name='FOOTWORK', action_id=1); f['p2'].update(act_st_name='DAMAGE', action_id=400, hp=0, hp_recoverable_cap=0)
            for at, s in burnt:
                if k >= at: f[s].update(burnout=True, drive=0)
            if not fight_st: del f['fight_st']
            frames.append(f)
        hits += [dict(copy.deepcopy(h), frame=h['frame'] + (i - 180 - tail) + (h['frame'] == 180), round=rnd) for h in d['hits']]
    d['info']['round_results'] = [dict(finish_type=1, round=r, win_player=0) for r in (1, 2)]
    return dict(d, frames=frames, hits=hits)


def analyze(tmp_path, d, name='a'):
    p = tmp_path / f'{name}.json'; p.write_text(json.dumps(d), encoding='utf-8')
    return A.analyze(str(p), 1, 'P1-Test')


def notes(R):
    return [(e['round'], e['type'], e['note']) for e in R['events'] if 'burnout' in e['type']]


def test_a_burnout_ends_with_the_rounds_last_fight_frame(tmp_path):
    R = analyze(tmp_path, two_rounds(60, 90))
    assert notes(R) == [(1, 'burnout', '0.5s'), (2, 'burnout', '0.5s, to the end of the game')]   # 1.5s and 2.0s with the frames after


def test_two_recordings_of_one_replay_read_the_same(tmp_path):
    drop = {'frame', 'hit_frame', 'punish_frame'}   # frame numbers of the capture itself
    def strip(x):
        if isinstance(x, dict): return {k: strip(v) for k, v in x.items() if k not in drop}
        return [strip(v) for v in x] if isinstance(x, (list, tuple)) else x
    a, b = (strip({k: v for k, v in analyze(tmp_path, two_rounds(*t), n).items() if k != 'info'}) for n, t in (('a', (40, 45)), ('b', (75, 120))))
    assert [k for k in a if a[k] != b[k]] == []
    assert a['winners'] == ['P1-Test'] * 2 and [r['killed'] for r in a['rows']].count(1) == 2    # the K.O. hits are still read


def test_a_capture_without_fight_st_reads_as_before(tmp_path):
    R = analyze(tmp_path, two_rounds(60, 90, fight_st=False))
    assert notes(R) == [(1, 'burnout', '1.5s'), (2, 'burnout', '2.0s, to the end of the game')]


@pytest.mark.parametrize('clears', [None, 180, 200])
def test_burnout_events_length_and_end(clears):
    """`clears`: the flag goes off on that frame, on or after the K.O.: the round's end, not a recovery."""
    d = two_rounds(60, 60)
    for f in d['frames']:
        if clears and f['stage_timer'] > clears: f['p1']['burnout'] = False
    rows = BO.facts_from_capture('x', (d, *A.label_capture(d)))
    assert [(r['round'], r['duration'], r['ended'], r['recovery_frame']) for r in rows] == [(1, 30, 'ko', None), (2, 30, 'ko', None)]
    assert all(r['dmg_dealt'] > 0 for r in rows)   # the K.O. hit's damage counts


def test_a_burnout_that_recovers_in_the_fight_is_unchanged():
    d = two_rounds(60, 60, burnt=((100, 'p1'),))
    for f in d['frames']:
        if f['stage_timer'] > 140: f['p1']['burnout'] = False
    r = BO.facts_from_capture('x', (d, *A.label_capture(d)))[0]
    assert (r['duration'], r['ended'], r['recovery_frame']) == (40, 'recovered', 141)


def test_an_install_ends_with_the_round():
    d = two_rounds(60, 60, burnt=())
    for f in d['frames']:   # running from the round's 101st frame to its last
        f['p1']['buff'] = max(0, 700 - f['stage_timer']) if f['stage_timer'] > 100 else 0
    out = IN.facts_from_capture('x', (d, {'p1': 'Juri', 'p2': 'Ken'}, A.label_capture(d)[1]))
    a = out['activations'][0]
    assert (a['install_frames'], a['ended'], a['end_frame']) == (80, 'round end', 181)
    assert a['dmg_dealt'] > 0 and a['combos'] == 2                    # hits 3 and 4: the K.O. hit is still the install's
    # the timer stands still after the K.O.: those frames don't outvote the second they are stamped with
    secs = out['seconds']['p1']; assert sum(n for (r, _), (n, _, _) in secs.items() if r == 1) == 180


# ---------------------------------------------------------------- block advantage and punish windows

IDLE, MOVE = 1, 700
NAMES = {IDLE: 'BAS_STD_Loop', MOVE: 'ATK_5HP'}


def blocked(over_at=None, free_at=60, hit_at=None, n=120):
    """p1's 5HP from frame 20 is blocked from 30 to 44 (p2 is free on 45); p1 is free on free_at. over_at: the first decided frame."""
    fr = []
    for k in range(n):
        m, bs = 20 <= k < free_at, max(0, 45 - k) if 30 <= k < 45 else 0
        hurt = hit_at is not None and k >= hit_at
        fr.append(dict(i=k + 1, round=0, round_timer=9, fight_st=4 if over_at is None or k < over_at else 5,
                       p1=dict(act_st_name='DAMAGE' if hurt else 'ATCK' if m else 'FOOTWORK', action_id=MOVE if m and not hurt else IDLE,
                               action_frame=k - 20 if m else 0, blockstun=0, hitstun=20 if hurt else 0, posX=0.0, posY=0.0),
                       p2=dict(act_st_name='DEF' if bs else 'FOOTWORK', action_id=IDLE, action_frame=0, blockstun=bs, posX=1.0, posY=0.0)))
    return fr


ARGS = (None, {'p1': 'A', 'p2': 'D'}, {'p1': 'Ryu', 'p2': 'Ken'}, OTHER)
MN = lambda names, side, aid: NAMES.get(aid, '')


@pytest.mark.parametrize('over_at, adv', [(None, -15), (61, -15), (60, None), (50, None)])
def test_block_advantage_needs_both_players_free_in_the_fight(over_at, adv, monkeypatch):
    monkeypatch.setattr(T, 'replay_patch', lambda rid: None)
    fr = blocked(over_at)
    ab = T.after_block(fr, *ARGS, MN, lambda n, c: '5HP', 'R1', [], lambda a, b: False, lambda c, m: None)
    assert [r['measured_adv'] for r in ab] == [adv]
    ps = T.pressure_strings(fr, *ARGS, MN, lambda n, c: '5HP', 'R1', [], lambda c: {'character': 'Ryu'}, lambda a, b: False, lambda c, m: None)
    assert ps and ps[0]['measured_adv'] == adv


def test_no_punish_window_once_the_round_is_over(monkeypatch):
    monkeypatch.setattr(T, 'replay_patch', lambda rid: None)
    monkeypatch.setattr(A, 'mname', MN); monkeypatch.setattr(A, 'block_adv', lambda char, move: None)
    win = lambda fr: [(w['adv'], w['result'], len(w['reach_dist'])) for w in A.block_punish_windows(fr, *ARGS, 'R1')]
    assert win(blocked()) == [(-15, 'held / walked', 75)]
    assert win(blocked(over_at=70)) == [(-15, 'held / walked', 25)]     # the distances stop with the fight too
    assert win(blocked(over_at=55)) == []                                # free only because the round ended
    assert [w[1] for w in win(blocked(over_at=52, hit_at=52))] == ['punished']   # a punish that is the K.O.


def test_projectile_and_doll_lengths_stop_at_the_rounds_end():
    fr = blocked(over_at=60)
    obj = [dict(frame=f, slot=0, fields=dict(mActionId=a, mMasterActId=950, mActUniqueId=1, pl_no=0, routine_0=r, attack_cnt=0, hit_st=0))
           for f, a, r in ((41, 950, 1), (101, 950, 3))]
    rows = PR.projectiles(fr, *ARGS, MN, lambda n, c: 'x', 'R1', obj, speeds={})
    assert [(r['frames'], r['outcome']) for r in rows] == [(20, 'whiffed')]          # 60 to the end of the log
    m = next(iter(DO.DOLL_MASTERS))
    log = [dict(frame=f, slot=0, fields=dict(mActionId=a, mMasterActId=m, pl_no=0)) for f, a in ((41, next(iter(DO.APPEAR))), (101, next(iter(DO.END))))]
    assert [r['frames'] for r in DO.dolls(fr, None, ARGS[1], OTHER, MN, 'R1', log)] == [20]


def test_knockdown_advantage_needs_both_players_free_in_the_fight(tmp_path):
    """The K.O. combo has none (P1 is free at once, P2 'free' when the round ends); one that finishes in the round keeps its value."""
    def kd(d, name): return [(r['round'], bool(r['killed']), r['kd_adv']) for r in analyze(tmp_path, d, name)['rows']]
    def risen(d, up):   # P2 is out of the last hit's hitstun `up` frames after the K.O.
        for f in d['frames']:
            if f['stage_timer'] > 180 + up: f['p2'].update(act_st_name='FOOTWORK', action_id=1, hitstun=0)
        return d
    a, b = kd(risen(two_rounds(60, 60), 20), 'a'), kd(risen(two_rounds(60, 60), 30), 'b')
    assert a == b and [x[2] for x in a if x[1]] == [None, None]
    assert any(x[2] is not None for x in a if not x[1])
    old = risen(two_rounds(60, 60, fight_st=False), 20)                # without fight_st: as before
    assert [x[2] for x in kd(old, 'c') if x[1]] == [19, 19]


def test_a_parry_held_past_the_rounds_end(tmp_path):
    def parry(tail):
        d = two_rounds(tail, 60, burnt=())
        for f in d['frames']:
            if f['stage_timer'] > 170 and f['round'] == 0: f['p2'].update(act_st_name='PARRY')
        return [(p['round'], p['frames']) for p in analyze(tmp_path, d, f't{tail}')['parries']]
    assert parry(60) == parry(90) == [(1, 10)]


def test_a_reaction_after_the_rounds_end_has_no_time():
    obj = [dict(frame=f, slot=0, fields=dict(mActionId=a, mMasterActId=950, mActUniqueId=1, pl_no=0, routine_0=r, attack_cnt=0, hit_st=0))
           for f, a, r in ((41, 950, 1), (101, 950, 3))]
    mn = lambda names, side, aid: {MOVE: 'ATK_5HP'}.get(aid, 'BAS_STD_Loop')
    def react(over_at):
        fr = blocked(over_at=over_at)
        for k in range(30, 45): fr[k]['p2'].update(act_st_name='FOOTWORK', blockstun=0)
        for k in range(70, 90): fr[k]['p2'].update(act_st_name='ATCK', action_id=MOVE, action_frame=k - 70)
        return [(r['defender_action'], r['react_frames'], r['react_gap']) for r in PR.projectiles(fr, *ARGS, mn, lambda n, c: 'x', 'R1', obj, speeds={})]
    (inside,), (late,) = react(None), react(65)
    assert inside[1] == 30 and late == (inside[0], None, None)


def test_two_battles_in_one_file_repeat_their_round_numbers(tmp_path):
    """Rounds 1-2 and again 1-2: only a burnout in the file's last round runs 'to the end of the game'."""
    a, b = two_rounds(60, 60), two_rounds(60, 60); n = len(a['frames'])
    for f in b['frames']: f['i'] += n
    d = dict(a, frames=a['frames'] + b['frames'], hits=a['hits'] + [dict(h, frame=h['frame'] + n) for h in b['hits']])
    assert [x[2] for x in notes(analyze(tmp_path, d))] == ['0.5s', '0.5s', '0.5s', '0.5s, to the end of the game']


def test_fight_stop():
    fr = [dict(fight_st=s) for s in (4, 4, 5, 6)]
    assert (G.fight_stop(fr, 0, 4), G.fight_stop(fr, 0, 2), G.fight_stop(fr, 2, 4)) == (2, 2, 2)
    assert G.fight_stop([{}, {}], 0, 2) == 2 and not G.fight_over({})
