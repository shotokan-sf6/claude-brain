"""T-189 (2026-12-23, grill Q1-Q8): the neutral / whiff-punish drill (`cli.py drill neutral`, shotokan/drill.py) and slot
names for every drill type.

New feature, so each test pins a rule the grill approved: plain looping playback with no reversal entries (Q1, Q7); the
8 slots with their weights (layout v2, T-189c: fixed 1-4 always on, extras 5-8 by --extras / --on); the buttons from one player's or
every player's whiffed pokes (Q2); the distance to hold from the box libraries or the measured contact reach, in squares,
with "not measured" instead of a guess (Q5); the neutral-skip table, unconfirmed and without charge inputs (Q6); slot
names of at most 32 characters on recorded slots only, the wake-up drill included; a description of 2-3 sentences.
Synthetic players, sets and reference data only: the box libraries, frame data and Drive Rush timing are replaced by
hand-built values, so the tests don't move when the measured files are rebuilt.
"""
import json, os, re

import pytest

from shotokan import drill as D, framedata as FD


# ---------------------------------------------------------------- synthetic reference data

def _frames_hurt(n, front_of):
    return {str(f): {'hit': [], 'hurt': [[-0.4, front_of(f), 0.0, 1.0]]} for f in n}


LIBS = {
    'Ryu': {'idle': {'stand': 0.4, 'crouch': 0.47}, 'moves': {
        '614': {'name': 'ATK_5MK', 'label': '5MK', 'active': [8, 10], 'reach': 1.2, 'reach_start': 1.5, 'travel': 0.3,
                'per_frame': _frames_hurt(range(0, 40), lambda f: 1.0 if 8 <= f <= 15 else 0.4)},
        '627': {'name': 'ATK_2MP', 'label': '2MP', 'active': [5, 7], 'reach': 1.1, 'travel': 0.0,
                'per_frame': _frames_hurt(range(0, 10), lambda f: 0.9)},
        '628': {'name': 'ATK_2MP', 'label': '2MP', 'per_frame': _frames_hurt(range(10, 25), lambda f: 0.5)},   # continuation
    }},
    'Cammy': {'idle': {'stand': 0.45, 'crouch': 0.47}, 'moves': {
        '640': {'name': 'ATK_2MK', 'label': '2MK', 'active': [7, 9], 'reach': 1.3, 'reach_start': 1.6, 'travel': 0.3,
                'per_frame': _frames_hurt(range(0, 30), lambda f: 0.45)},
        '641': {'name': 'ATK_5LK', 'label': '5LK', 'active': [4, 6], 'reach': 1.0, 'per_frame': _frames_hurt(range(0, 20), lambda f: 0.45)},
    }},
}
CONTACT = {'Ken': ({'5MK': [1.7, 2.1, 400], '2MK': [1.5, 1.8, 900]}, {'5MK': [1.75, 2.0, 40]}),
           'Cammy': ({'2MK': [1.6, 1.9, 2000], '5LK': [1.3, 1.5, 500]}, {'2MK': [1.9, 2.1, 300], '5LK': [1.4, 1.6, 3]})}
FRAMES = {('Cammy', '2MK'): (8, 3, 18), ('Cammy', '5LK'): (5, 2, 10), ('Ryu', '5MK'): (9, 3, 18), ('Ryu', '2MP'): (5, 3, 10),
          ('Ryu', 'HPHK'): (26, 2, 35), ('Ken', '5MK'): (8, 3, 20), ('Ken', '2MK'): (8, 3, 18), ('Ken', '623HK'): (28, 5, 21),
          ('Ken', 'HPHK'): (26, 2, 35), ('Ryu', '2MK'): (8, 3, 18), ('Ryu', '4HK'): (22, 2, 19), ('Ryu', '5LP'): (4, 3, 7), ('Ken', '5LP'): (4, 3, 7)}

GUARDS = {('Ryu', '2MK'): 'low', ('Ryu', '4HK'): 'overhead', ('Ryu', '5LP'): 'mid'}


@pytest.fixture
def ref(monkeypatch):
    monkeypatch.setattr(D, '_box_lib', lambda c: LIBS.get(c))
    monkeypatch.setattr(D, '_learned_front', lambda c, m: None)
    monkeypatch.setattr(D, '_contact', lambda c: CONTACT.get(c, ({}, {})))
    monkeypatch.setattr(D, '_frames', lambda c, k: FRAMES.get((c, k), (None, None, None)))
    monkeypatch.setattr(D, '_guard', lambda c, m: GUARDS.get((c, m)))
    monkeypatch.setattr(D, '_rush', lambda c: (3, 18))
    monkeypatch.setattr(D, 'TRAVEL', {'Ryu': {'5MK': .5, '2MP': 0, '2MK': 0, '4HK': 0, 'jump': 2.0, 'dr 5LP': 1.0, 'dr 2MK': 2.0}})
    monkeypatch.setattr(D, '_walk_speeds', lambda c: {'Ryu': (0.06, 0.04, '2026-01-01'), 'Cammy': (0.05, 0.03, '2026-01-01')}.get(c))


# ---------------------------------------------------------------- slot names (every drill type)

def test_slot_names_clip_to_32_and_only_on_recorded_slots():
    assert D.NAME_MAX == 32
    assert D.clip_name('  Walk\tfwd\n21f  ') == 'Walk fwd 21f'
    long = 'Ryu Tatsumaki Senpukyaku (OD) @12f extra words'
    assert len(D.clip_name(long)) <= 32 and not D.clip_name(long).endswith(' ')
    assert len(D.clip_name('é' * 40)) == 32                       # codepoints, as the mod counts them
    assert D.clip_name('') is None and D.clip_name(None) is None
    assert D.slot(0, [0x8] * 21, 'Walk fwd 21f')['name'] == 'Walk fwd 21f'
    assert 'name' not in D.slot(1, [], 'Empty slot')              # the mod drops names on slots with no recording
    assert 'name' not in D.slot(2, [0x8], None)


def test_wakeup_slots_get_names():
    g = {(x['option'], x['label']): x for x in D.plan(
        [('block', None, None)] * 12 + [('tech', 'Throw attempt', 6)] * 6 + [('backdash', None, 0)] * 4, 'Ryu')}
    assert D.wakeup_slot_name(g[('block', None)]) == 'Block (wake-up)'
    assert D.wakeup_slot_name(g[('tech', None)]) == 'Throw tech @6f'
    assert D.wakeup_slot_name(g[('backdash', None)]) == 'Backdash'


# ---------------------------------------------------------------- inputs

def test_button_slot_is_press_then_neutral_through_recovery(ref):
    raw, how = D.button_slot('Ryu', '5MK')
    assert raw[:D.PRESS] == [D.BTN['MK']] * D.PRESS
    assert raw[D.PRESS:] == [0] * (29 - D.PRESS + D.SLOT_END) and '29f total' in how   # 9 + 3 + 18 - 1
    raw, how = D.button_slot('Ryu', '2HK')                       # no frame data: a fixed neutral tail, said in the notes
    assert raw[0] == D.DOWN | D.BTN['HK'] and len(raw) == D.PRESS + D.DEFAULT_AFTER and 'not in frame data' in how
    with pytest.raises(D.Unbuildable):
        D.button_slot('Ryu', '5[HP]')


def test_jump_rush_skip_and_drive_impact_inputs(ref):
    raw, _ = D.jump_slot('j.HK')
    assert raw[:D.JUMP_HOLD] == [D.UP | D.FWD] * D.JUMP_HOLD and raw[D.JUMP_PRESS] == D.BTN['HK'] and len(raw) == D.JUMP_TOTAL
    raw, _ = D.rush_slot('Ryu', '5LP')
    pp = D.BTN['MP'] | D.BTN['MK']
    assert raw[:6] == [pp, pp, pp, pp | D.FWD, pp, pp | D.FWD]   # Drive Parry, then 66 with the parry held
    assert raw[6 + 17] == D.BTN['LP']                             # the button on rush frame 18
    raw, how = D.skip_slot('Ken')                                 # HK Dragonlash Kick, 623HK from frame data
    assert raw[:3] == [D.FWD, D.DOWN, D.DOWN | D.FWD | D.BTN['HK']] and 'unconfirmed' in how
    raw, _ = D.di_slot('Ryu')
    assert raw[0] == D.BTN['HP'] | D.BTN['HK'] and len(raw) == 62 + D.SLOT_END
    with pytest.raises(D.Unbuildable, match='no neutral skip'):
        D.skip_slot('Ryu')


def test_neutral_skip_table_is_unconfirmed_motion_inputs():
    assert D.NEUTRAL_SKIPS['Ken'][1] == 'HK Dragonlash Kick' and D.NEUTRAL_SKIPS['Cammy'][1] == 'HP Quick Spin Knuckle'
    for char, (key, name, why, confirmed) in D.NEUTRAL_SKIPS.items():
        assert char in D.MOD_CHARS and not confirmed and why and len(D.clip_name(name)) == len(name)
        assert not any(n in why for n in ('Juzzy', 'Coosco'))                 # no coach names: tools is public
        D.motion_frames(key)                                       # builds: no charge, hold or follow-up input


# ---------------------------------------------------------------- the walks (2026-12-26: the dummy crept forward)

def test_forward_and_back_walks_are_equal_distances(ref):
    fwd, back, how = D.walk_frames('Cammy')
    assert (fwd, back) == (13, 21) and abs(fwd * 0.05 - back * 0.03) < 0.05   # both were 21f: 0.42 units closer per pair
    assert '2026-01-01' in how
    fwd, back, how = D.walk_frames('Ken')
    assert (fwd, back) == (14, 21) and 'no walk speeds for Ken' in how


def test_walk_speed_file():
    """The real file (internal: a public copy of the tools doesn't have it): a source, a date and every character."""
    p = os.path.join(FD.FRAME_DATA, 'fat', 'walk_speeds.json')
    if not os.path.exists(p): pytest.skip('no walk_speeds.json (a public copy)')
    d = json.load(open(p, encoding='utf-8'))
    assert d['source'] and re.fullmatch(r'\d{4}-\d\d-\d\d', d['date']) and set(d['walk']) == set(D.MOD_CHARS)
    assert D.walk_frames('Ryu')[:2] == D.walk_frames('Terry')[:2] == (14, 21)
    for c in D.MOD_CHARS:
        f, b, _ = D._walk_speeds(c)
        fwd, back, _ = D.walk_frames(c)
        assert abs(fwd * f - back * b) <= f / 2 + 1e-9               # within half a frame of walking


def test_walk_speed_file_never_ships():
    for rel in ('fat/walk_speeds.json', 'fat\\walk_speeds.json'):
        assert not FD.ships(rel) and FD.public_text(rel, '{}') is None


# ---------------------------------------------------------------- the 8 slots (layout v2, T-189c)

def test_fixed_slots_and_extras_in_order(ref):
    button, button2 = dict(move='5MK', n=9, dist=2.4), dict(move='2MP', n=5, dist=None)
    slots = D.neutral_slots('Ryu', button, ['button2', 'jump', 'dr', 'di'], button2, ('j.HK', 9, 'player'),
                            ('5LP', 4, 'character'))
    assert [s['weight'] for s in slots] == [3, 3, 3, 2, 2, 1, 1, 1]
    assert [s['name'] for s in slots][2:] == ['Crouch block 16f', 'Ryu 5MK', 'Ryu 2MP', 'Jump-in j.HK', 'DR 5LP', 'Drive Impact']
    for s, d in zip(slots, (D.FWD, D.BACK)):                        # a walk, ended by a crouch block
        n = len(s['raw']) - 8
        assert s['raw'] == [d] * n + [D.DB] * 8 and s['name'] == f"Walk {'fwd' if d == D.FWD else 'back'} {n}-crouch 8"
    assert slots[2]['raw'] == [0x6] * 16                           # crouch block: down-back held 16 frames
    slots = D.neutral_slots('Ryu', button, ['skip', 'di'])          # fewer extras: the rest stay empty
    assert [s['kind'] for s in slots] == ['walk_fwd', 'walk_back', 'crouch_block', 'button', 'skip', 'di', 'empty', 'empty']
    assert slots[4]['raw'] is None and 'no neutral skip' in slots[4]['reason']   # Ryu has no listed skip
    assert [s['raw'] is not None for s in slots] == [True] * 4 + [False, True, False, False]
    rec = [D.slot(i, s['raw'], s['name'], s['weight'], D.slot_on(s, i, {'di'})) for i, s in enumerate(slots)]
    assert [r['is_active'] for r in rec] == [True] * 4 + [False, True, False, False]   # 1-4 always; extras by --on


def test_extras_defaults_and_parsing():
    assert D.default_extras('Ken') == ['button2', 'jump', 'dr', 'skip']
    assert D.default_extras('Ryu') == ['button2', 'jump', 'dr', 'di']   # no neutral skip listed: Drive Impact instead
    assert D.parse_extras(None, 'Ken') == ['button2', 'jump', 'dr', 'skip']
    assert D.parse_extras('dr, skip', 'Ken') == ['dr', 'skip'] and D.parse_extras('', 'Ken') == []
    for bad, why in (('dr,fireball', 'unknown'), ('dr,dr', 'once'), ('button2,jump,dr,skip,di', 'at most 4')):
        with pytest.raises(D.DrillError, match=why):
            D.parse_extras(bad, 'Ken')
    assert D.parse_on(None, ['dr']) == set() and D.parse_on('dr', ['jump', 'dr']) == {'dr'}
    with pytest.raises(D.DrillError, match='not in the extras'):
        D.parse_on('di', ['jump', 'dr'])


# ---------------------------------------------------------------- move, attack, move (T-278)

def _runs(raw):
    out = []
    for v in raw:
        if out and out[-1][0] == v: out[-1][1] += 1
        else: out.append([v, 1])
    return [tuple(x) for x in out]


MK5, MP2 = dict(move='5MK', n=9, dist=None), dict(move='2MP', n=5, dist=None)
F, B, C = 0x8, 0x4, 0x6


def test_every_attack_slot_is_move_attack_move(ref):
    """The player's rule (2026-12-26): slots play at random, so no attack is recorded bare. Fails on the old slots, which
    began with the button."""
    slots = D.neutral_slots('Ken', MK5, ['button2', 'jump', 'dr', 'skip'], dict(move='2MK', n=5, dist=None), ('j.HK', 9, 'player'),
                            ('5LP', 4, 'character'))
    slots += D.neutral_slots('Ryu', MK5, ['normal', 'di'], normal='4HK', frames_in=15)[4:6]
    attacks = [s for s in slots if s['raw'] and s['kind'] in D.ATTACKS]
    assert {s['kind'] for s in attacks} == set(D.ATTACKS)
    def press(raw): return [i for i, v in enumerate(raw) if v & 0x3f0 and (not i or not raw[i - 1] & 0x3f0)]
    for a in attacks:
        assert a['raw'][0] in (F, B, C) and a['raw'][-1] in (F, B, C) and ' > the move > ' in a['how'], a['name']
        for b in attacks:                                           # any attack straight after any other: 30 free frames or more
            assert len(a['raw']) - press(a['raw'])[-1] + press(b['raw'])[0] >= 30, (a['name'], b['name'])


def test_the_steps_around_each_attack(ref):
    """The lengths of the hand-built version players liked (2026-12-27): recovery holds what comes next, not neutral."""
    on = {'button2', 'jump', 'dr'}
    slots = D.neutral_slots('Ryu', MK5, ['button2', 'jump', 'dr'], MP2, ('j.HK', 9, 'player'), ('2MK', 4, 'hand'), on=on)
    assert _runs(slots[3]['raw']) == [(B, 14), (D.BTN['MK'], 3), (C, 29 - 3 + 2 + 12), (B, 8)]          # a standing button: back first
    assert _runs(slots[4]['raw']) == [(F, 10), (C, 8), (D.DOWN | D.BTN['MP'], 3), (C, 17 - 3 + 2 + 10), (B, 15)]   # crouching: forward first
    jump = _runs(slots[5]['raw'])
    assert jump[:5] == [(C, 10), (F, 7), (D.UP | D.FWD, 3), (0, 30), (D.BTN['HK'], 3)] and jump[5] == (C, 10 + 8) and jump[6][0] == B
    rush = _runs(slots[6]['raw'])
    assert rush[0] == (B, 18) and rush[-2:][0][0] == C and rush[-1][0] == B and rush[-1][1] >= 22
    before, after = D.steps_around('Ryu', 'normal', '4HK', 12)
    assert before == [('F', 12), ('C', 8)] and after == [('C', 10), ('B', 18)]      # out again as far as in: 12 x 0.06 = 18 x 0.04


@pytest.mark.parametrize('extras, on', [('jump,dr,normal', 'jump,dr,normal'), ('button2,jump,dr', 'button2,jump,dr'), ('jump,dr', ''),
                                        ('button2,jump,dr', 'button2'), ('jump', 'jump')])
def test_forward_and_back_balance_over_the_picks(ref, extras, on):
    """The dummy crept toward the player 11 to 33 squares a minute; for Ryu every set of recordings that is on stays under 1."""
    xs, on = extras.split(','), {x for x in on.split(',') if x}
    slots = D.neutral_slots('Ryu', MK5, xs, MP2, ('j.HK', 9, 'player'), ('2MK', 4, 'hand'), '4HK' if 'normal' in xs else None, 12, on)
    drift, every = D.pace(slots, on)
    assert abs(drift) < 1 and 1.5 < every < 3.5
    speed = {F: .06, B: -.04}                                       # counted again from the inputs, plus what the moves add
    own = {'button': .5, 'jump': 2.0, 'dr': 2.0}
    live = [s for i, s in enumerate(slots) if D.slot_on(s, i, on)]
    net = sum(s['weight'] * (sum(speed.get(v, 0) for v in s['raw']) + own.get(s['kind'], 0)) for s in live)
    assert net == pytest.approx(sum(s['weight'] * s['dx'] for s in live), abs=.01)


def test_balance_stays_in_its_ranges_and_needs_walk_speeds(ref):
    fwd, back, extra = D.balance('Ryu', 50, 2)                      # far more than walks can make up: the limits, not a long walk
    assert (fwd, back, extra) == (D.WALK_FWD_RANGE[0], D.WALK_BACK_RANGE[1], D.AFTER_EXTRA_MAX)
    assert D.balance('Ryu', -50, 2) == (D.WALK_FWD_RANGE[1], D.WALK_BACK_RANGE[0], 0)
    assert D.balance('Ken', 50, 2) == (14, 21, 0)                    # no speeds: the standard lengths


def test_travel_measured_or_estimated(ref):
    assert D.travel('Ryu', 'dr', '2MK') == (2.0, True) and D.travel('Ryu', 'button', '5MK') == (.5, True)
    assert D.travel('Ryu', 'dr', '5HP') == (D.TRAVEL_KIND['dr'], False)      # not measured: the usual, and the notes say so
    assert D.travel('Ken', 'button', '5MK') == (0, False)


def test_walk_in_brings_the_chosen_normal_into_reach(ref):
    # reach 1.2 units, held at 0.9 sq = 1.8 units: 0.6 units short, 10 frames at 0.06 a frame, plus the spare 2
    n, how = D.walk_in('Ryu', 1.2, 0.9)
    assert n == 12 and 1.8 - n * 0.06 < 1.2 and '0.9 sq' in how
    assert D.walk_in('Ryu', 1.9, 0.9)[0] == 10                       # reaches anyway: the usual walk
    n, how = D.walk_in('Ryu', 0.2, 1.5)
    assert n == D.WALK_IN_MAX and 'falls short' in how              # never a long walk in, and the notes say it
    for args in (('Ryu', None, 0.9), ('Ryu', 1.2, None), ('Ken', 1.2, 0.9)):   # a number missing: the usual walk, said
        n, how = D.walk_in(*args)
        assert n == 10 and 'usual walk' in how


def test_random_slots_make_no_dash_by_accident(ref):
    """Any two slots in a row: two taps the same way are never a dash apart (a neutral gap of 14 frames or less)."""
    slots = [s for s in D.neutral_slots('Ryu', MK5, ['jump', 'normal', 'di'], None, ('j.HK', 9, 'player'), None, '4HK', 12) if s['raw']]
    for a in slots:
        for b in slots:
            runs = _runs([v & 0xf for v in a['raw'] + b['raw']])
            for x, gap, y in zip(runs, runs[1:], runs[2:]):
                if gap[0] == 0 and x[0] == y[0] and x[0] in (F, B): assert gap[1] > 14, (a['name'], b['name'])


# ---------------------------------------------------------------- the distance to hold

def test_hold_distance_from_box_libraries(ref):
    h = D.hold_distance('Ryu', ['5MK', '2MP'], 'Cammy', ['2MK'])
    assert h['per']['5MK'][0] == pytest.approx(1.5 + 0.45) and h['per']['2MP'][0] == pytest.approx(1.1 + 0.45)
    assert h['lo'] == pytest.approx(1.95)
    # Cammy 2MK lands on frame REACT + 8 - 1 = 22: Ryu 5MK's limb is back (0.4) but it travelled 0.3; Ryu 2MP's
    # continuation still shows 0.5 on frame 22
    assert h['punish'] == '2MK' and h['hi'] == pytest.approx(1.6 + 0.5) and h['status'] == 'ok'
    assert h['hold'] == pytest.approx(round((1.95 / 2 + 2.1 / 2) / 2, 2))   # just outside 0.975 sq, inside 1.05 sq
    assert h['recovered'] == ['2MP']                               # 17f total: over before a reaction punish lands
    text = D.hold_text(h, 'Ryu', ['5MK', '2MP'])
    assert text == 'Keep the loop running and hold about 1.0 squares apart (centre to centre), then whiff punish with 2MK.'


def test_hold_distance_from_contact_reach_and_step_in(ref):
    h = D.hold_distance('Ken', ['5MK'], 'Cammy', ['5LK', '2MK'])
    assert h['per']['5MK'] == (1.7, 'contact reach (p90 of 400 contacts)')
    assert [p for p, _ in h['tried']] == ['5LK', '2MK']            # most used first; 5LK doesn't clear 1.7 units
    assert h['tried'][0][1] == 1.3                                 # Ken has no box library: Cammy 5LK's contact reach
    assert h['punish'] == '2MK' and h['hi'] == 1.9                 # contact reach vs an attacking opponent (300 hits)
    assert h['status'] == 'ok' and h['hold'] == 0.9                # 0.85 sq + 0.05, rounded up to 0.1
    h = D.hold_distance('Ken', ['5MK'], 'Cammy', ['5LK'])          # nothing reaches past it: hold outside, step in
    assert h['status'] == 'step in' and h['punish'] == '5LK' and 'step in' in D.hold_text(h, 'Ken', ['5MK'])
    assert 'squares apart (centre to centre)' in D.hold_text(h, 'Ken', ['5MK'])


def test_unmeasured_reach_is_said_not_guessed(ref):
    h = D.hold_distance('Ken', ['3HK'], 'Cammy', ['2MK'])
    assert h['per']['3HK'] == (None, 'not measured') and h['hold'] is None and h['status'] == 'no reach'
    assert D.hold_text(h, 'Ken', ['3HK']) == ('Keep the loop running and hold just outside Ken 3HK (reach not measured), '
                                             'then whiff punish with 2MK.')
    h = D.hold_distance('Ryu', ['5MK'], 'Cammy', [])
    assert h['status'] == 'no punish button' and h['hold'] == 1.1


# ---------------------------------------------------------------- the buttons from sf6.db, and the drill file

def _db(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test'), "
                "(3, '900000003', 'P3-Test')")
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('S1', '2026-01-01'), ('S2', '2026-01-02'), ('S3', '2026-01-03')")
    con.execute("INSERT INTO sets (set_key, played_date, excluded) VALUES ('SX', '2026-01-04', 'betting match')")
    g = "INSERT INTO games (replay_id, set_key, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?, ?, ?, ?, ?, ?)"
    con.execute(g, ('R1', 'S1', 1, 2, 'Ryu', 'Cammy'))
    con.execute(g, ('R2', 'S2', 2, 1, 'Cammy', 'Ryu'))             # player 1 on the p2 side
    con.execute(g, ('R3', 'S3', 3, 2, 'Ryu', 'Cammy'))             # another Ryu player
    con.execute(g, ('RX', 'SX', 1, 2, 'Ryu', 'Cammy'))
    p = ("INSERT INTO pokes (set_key, replay_id, attacker_id, defender_id, move, distance, result, class) "
         "VALUES (?, ?, ?, ?, ?, ?, ?, ?)")
    for i in range(6): con.execute(p, ('S1' if i % 2 else 'S2', 'R1' if i % 2 else 'R2', 1, 2, '5MK', 2.0 + i * 0.2, 'whiff', 'poke'))
    for i in range(4): con.execute(p, ('S1', 'R1', 1, 2, '2MP', 1.6, 'whiff', 'cancellable'))
    for i in range(9): con.execute(p, ('S1', 'R1', 1, 2, '5LP', 1.0, 'whiff', 'light'))      # lights aren't neutral pokes here
    for i in range(5): con.execute(p, ('S1', 'R1', 1, 2, '5HP', 1.4, 'hit', 'cancellable'))  # hits aren't whiffs
    for i in range(9): con.execute(p, ('SX', 'RX', 1, 2, '2HK', 1.4, 'whiff', 'poke'))       # an excluded set
    for i in range(12): con.execute(p, ('S3', 'R3', 3, 2, '2MK', 1.5, 'whiff', 'poke'))      # player 3 (generic only)
    j = "INSERT INTO jump_ins (set_key, replay_id, jumper_id, direction, jump_attack, jump_type) VALUES (?, ?, ?, ?, ?, ?)"
    for i in range(4): con.execute(j, ('S1', 'R1', 1, 'forward', 'j.HK', 'jump'))
    for i in range(7): con.execute(j, ('S3', 'R3', 3, 'forward', 'j.MK', 'jump'))
    ps = "INSERT INTO pressure_strings (set_key, replay_id, attacker_id, string_no, idx, move, kind) VALUES (?, ?, ?, ?, ?, ?, ?)"
    for s in range(2):
        con.execute(ps, ('S1', 'R1', 1, s, 1, 'Drive Rush', 'approach')); con.execute(ps, ('S1', 'R1', 1, s, 2, '5MP', 'opener'))
    for s in range(5):
        con.execute(ps, ('S3', 'R3', 3, s, 1, 'Drive Rush', 'approach')); con.execute(ps, ('S3', 'R3', 3, s, 2, '5LP', 'opener'))
    w = "INSERT INTO whiff_windows (set_key, replay_id, punisher_id, result, chance, punish) VALUES (?, ?, ?, ?, ?, ?)"
    for i in range(5): con.execute(w, ('S1', 'R1', 2, 'punished', 1, '2MK'))
    for i in range(9): con.execute(w, ('S1', 'R1', 2, 'punished', 0, '5LP'))   # not a real chance (short window / busy)
    for i in range(3): con.execute(w, ('S1', 'R1', 2, 'punished', 1, 'Cannon Spike (OD)'))   # not a ground normal
    con.commit()


def test_buttons_from_one_player_and_from_everyone(tiny_db):
    con, _ = tiny_db
    _db(con)
    own, sample = D.whiffed_buttons(con, 'Ryu', 1, 'Cammy')
    assert [(b['move'], b['n']) for b in own] == [('5MK', 6), ('2MP', 4)]       # no lights, hits or excluded sets
    assert own[0]['dist'] == pytest.approx(2.5) and sample[:3] == (10, 2, 1)
    every, sample = D.whiffed_buttons(con, 'Ryu')
    assert [b['move'] for b in every][:1] == ['2MK'] and sample[2] == 2         # player 3's 2MK counts here
    assert D.jump_buttons(con, 'Ryu', 1) == [('j.HK', 4)] and D.jump_buttons(con, 'Ryu')[0] == ('j.MK', 7)
    assert D.rush_buttons(con, 'Ryu', 1) == [('5MP', 2)] and D.rush_buttons(con, 'Ryu')[0] == ('5LP', 5)
    assert D.punish_buttons(con, 'Cammy') == ['2MK']                              # real chances, ground normals
    assert D._pick([('5MP', 2)], [('5LP', 5)]) == ('5LP', 5, 'character')        # under 3 of the player's own
    assert D._pick([('j.HK', 4)], [('j.MK', 7)]) == ('j.HK', 4, 'player')


def _neutral(con, tmp_path, **kw):
    out = tmp_path / 'drills'; out.mkdir(exist_ok=True)
    text, path = D.neutral(con, vs='Cammy', out=str(out), **kw)
    return text, json.load(open(path, encoding='utf-8')), path


def test_neutral_drill_file(tiny_db, tmp_path, ref):
    con, _ = tiny_db
    _db(con)
    text, d, path = _neutral(con, tmp_path, player='900000001', title='t189-test')
    ar = d['action_record']
    assert ar['global_settings'] == dict(info_type=2, loop_type=1, play_type=0, record_countdown=0, record_start_type=1,
                                         record_type=1)                       # as the game saved plain playback
    assert ar['playback_mode'] == 0
    assert not any(e['IsActive'] for t in D.TRIGGERS for e in ar['reversal_slots'][t])   # no reversal entries
    assert d['compatibility'] == {'dummy_character_id': 1, 'dummy_character_name': 'Ryu', 'player_character_id': 9}
    slots = ar['slots']
    assert [s.get('name') for s in slots][2:] == ['Crouch block 16f', 'Ryu 5MK', 'Ryu 2MP', 'Jump-in j.HK', 'DR 5LP',
                                                  'Drive Impact']               # default extras, di for skip
    assert [s['is_active'] for s in slots] == [True] * 4 + [False] * 4          # extras recorded but off by default
    assert [s['weight'] for s in slots] == [3, 3, 3, 2, 2, 1, 1, 1]
    assert all(s['frame_count'] == len(s['raw_inputs']) for s in slots)
    desc = d['metadata']['description']
    # the hold comes from slot 4's button only: 5MK (1.95 units) and Cammy 2MK against it (2.3 units)
    assert desc == ('Vs P1-Test (Ryu) as Cammy: practise whiff punishing 5MK. '
                    'Turn on the other recordings to add a jump-in, Drive Rush and more. '
                    'Keep the loop running and hold about 1.1 squares apart (centre to centre), then whiff punish with 2MK.')
    assert desc.count('. ') + 1 <= 3
    notes = open(path[:-len('.json')] + '.txt', encoding='utf-8').read()
    assert 'an attack every' in notes and 'squares a minute' in notes and 'with every recording on' in notes   # pace and drift
    assert 'Not measured, so estimated: how far Drive Impact moves the dummy.' in notes
    assert 'squares = units / 2' in notes and 'origin to origin' in notes
    assert '5MK 6 whiffs from 1.25 sq' in notes and 'Second button: 2MP 4 whiffs' in notes   # press distances: notes only
    assert "Drive Rush button: 5LP (5 times, every Ryu player)" in notes and notes.strip() in text
    _, d, _ = _neutral(con, tmp_path, char='ryu', extras='jump,dr,skip,di', on='jump,di')
    sl = d['action_record']['slots']
    assert [s.get('name') for s in sl][4:] == ['Jump-in j.MK', 'DR 5LP', None, 'Drive Impact']   # Ryu: no skip, empty
    assert [s['is_active'] for s in sl] == [True] * 4 + [True, False, False, True]
    assert d['metadata']['description'].startswith('Vs Ryu (common pokes) as Cammy: practise whiff punishing 2MK. '
                                                   'Anti-air the jump-in; also on: Drive Impact; turn on the other recordings to add Drive Rush.')


def test_recordings_reminder_only_when_an_extra_is_off(tiny_db, tmp_path, ref, monkeypatch):
    con, _ = tiny_db
    _db(con)
    desc = lambda **kw: _neutral(con, tmp_path, char='Ryu', **kw)[1]['metadata']['description']
    assert '. Turn on the other recordings to add a jump-in and Drive Rush. Keep' in desc(extras='jump,dr')
    assert '. Turn on the other recordings to add a second button. Keep' in desc(extras='button2,skip', button='5MK')   # Ryu has no skip slot
    assert 'recordings' not in desc(extras='jump,dr', on='jump,dr') and 'recordings' not in desc(extras='')
    monkeypatch.setattr(D, 'ON_REMINDER', False)                    # one switch drops it
    assert '. No extras on. Keep the loop running' in desc(extras='jump,dr')


def test_button_choice(tiny_db, tmp_path, ref):
    con, _ = tiny_db
    _db(con)
    _, d, path = _neutral(con, tmp_path, player='900000001', button='2mp')
    sl = d['action_record']['slots']
    assert sl[3]['name'] == 'Ryu 2MP' and sl[4]['name'] == 'Ryu 5MK'   # button2 defaults to the next most whiffed
    assert 'whiff punishing 2MP' in d['metadata']['description'] and 'hold about 0.9 squares' in d['metadata']['description']
    _, d, _ = _neutral(con, tmp_path, player='900000001', button2='5HP')   # by hand: no whiffs in the sample
    assert d['action_record']['slots'][4]['name'] == 'Ryu 5HP'
    _, d, _ = _neutral(con, tmp_path, player='900000001', extras='dr')
    assert [s.get('name') for s in d['action_record']['slots']][4:] == ['DR 5LP', None, None, None]
    with pytest.raises(D.DrillError, match='needs button2'):
        D.neutral(con, player='900000001', vs='Cammy', button2='5HP', extras='dr', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='plain ground normal'):
        D.neutral(con, player='900000001', vs='Cammy', button='5[HP]', out=str(tmp_path))


def test_neutral_refusals(tiny_db, tmp_path, ref):
    con, _ = tiny_db
    _db(con)
    with pytest.raises(D.DrillError, match='one of them'):
        D.neutral(con, player='900000001', char='Ryu', vs='Cammy', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='one of them'):
        D.neutral(con, vs='Cammy', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='no player'):
        D.neutral(con, player='900000009', vs='Cammy', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='no neutral pokes'):
        D.neutral(con, player='900000001', vs='Guile', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='not in the extras'):
        D.neutral(con, char='Ryu', vs='Cammy', extras='jump', on='dr', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='no whiffed neutral pokes'):
        D.neutral(con, char='Ken', vs='Cammy', out=str(tmp_path))
    out = tmp_path / 'dry'; out.mkdir()
    text, path = D.neutral(con, char='Ryu', vs='Cammy', out=str(out), dry=True)
    assert path is None and list(out.iterdir()) == [] and text.startswith('Description: Vs Ryu (common pokes)')


def test_button2_must_differ():
    with pytest.raises(D.DrillError):
        D._choose([], '2mp', '2MP')


# ---------------------------------------------------------------- the Drive Rush button and the chosen normal (T-278)

def test_dr_button_and_normal(tiny_db, tmp_path, ref):
    con, _ = tiny_db
    _db(con)
    text, d, _ = _neutral(con, tmp_path, char='Ryu', button='5MK', extras='jump,dr,normal', on='jump,dr,normal', dr_button='2mk', normal='4hk')
    sl = d['action_record']['slots']
    assert [s.get('name') for s in sl][4:] == ['Jump-in j.MK', 'DR 2MK', 'Ryu 4HK', None]
    assert [s['weight'] for s in sl][4:7] == [1, 1, 1] and [s['is_active'] for s in sl] == [True] * 7 + [False]
    assert D.DOWN | D.BTN['MK'] in sl[5]['raw_inputs'] and D.BTN['LP'] not in sl[5]['raw_inputs']
    assert D.BACK | D.BTN['HK'] in sl[6]['raw_inputs']
    desc = d['metadata']['description']                              # the answers, from the moves' guard types
    assert desc == ('Vs Ryu (common pokes) as Cammy: practise whiff punishing 5MK. '
                    'Anti-air the jump-in, block Drive Rush > 2MK crouching, block 4HK standing. '
                    'Keep the loop running and hold about 1.1 squares apart (centre to centre), then whiff punish with 2MK.')
    assert 'picked by hand' in text and '4HK: overhead, block it standing' in text and '2MK: low, block it crouching' in text


def test_drive_rush_button_default_is_unchanged(tiny_db, tmp_path, ref):
    con, _ = tiny_db
    _db(con)
    _, d, _ = _neutral(con, tmp_path, char='Ryu', extras='dr', on='dr')
    assert d['action_record']['slots'][4]['name'] == 'DR 5LP'
    assert 'Block Drive Rush > 5LP. Keep' in d['metadata']['description']   # a mid: either way, so nothing more


@pytest.mark.parametrize('kw, why', [
    (dict(extras='dr', dr_button='5[HP]'), '--dr-button .* plain ground normal'),
    (dict(extras='dr', dr_button='4LP'), '--dr-button 4LP: no frame data for Ryu 4LP'),
    (dict(extras='jump', dr_button='2MK'), '--dr-button needs dr'),
    (dict(extras='normal', normal='Hadoken'), '--normal .* plain ground normal'),
    (dict(extras='normal', normal='6HK'), '--normal 6HK: no frame data for Ryu 6HK'),
    (dict(extras='normal'), 'go together'), (dict(extras='dr', normal='4HK'), 'go together'), (dict(normal='4HK'), 'go together'),
    (dict(extras='normal', button='5MK', normal='5MK'), 'must differ')])
def test_dr_button_and_normal_refusals(tiny_db, tmp_path, ref, kw, why):
    con, _ = tiny_db
    _db(con)
    out = tmp_path / 'drills'; out.mkdir()
    with pytest.raises(D.DrillError, match=why):
        D.neutral(con, char='Ryu', vs='Cammy', out=str(out), **kw)
    assert list(out.iterdir()) == []                                # nothing written
