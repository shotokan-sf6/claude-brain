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
import json

import pytest

from shotokan import drill as D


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
          ('Ken', 'HPHK'): (26, 2, 35), ('Ryu', '5LP'): (4, 3, 7), ('Ken', '5LP'): (4, 3, 7)}


@pytest.fixture
def ref(monkeypatch):
    monkeypatch.setattr(D, '_box_lib', lambda c: LIBS.get(c))
    monkeypatch.setattr(D, '_learned_front', lambda c, m: None)
    monkeypatch.setattr(D, '_contact', lambda c: CONTACT.get(c, ({}, {})))
    monkeypatch.setattr(D, '_frames', lambda c, k: FRAMES.get((c, k), (None, None, None)))
    monkeypatch.setattr(D, '_rush', lambda c: (3, 18))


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


# ---------------------------------------------------------------- the 8 slots (layout v2, T-189c)

def test_fixed_slots_and_extras_in_order(ref):
    button, button2 = dict(move='5MK', n=9, dist=2.4), dict(move='2MP', n=5, dist=None)
    slots = D.neutral_slots('Ryu', button, ['button2', 'jump', 'dr', 'di'], button2, ('j.HK', 9, 'player'),
                            ('5LP', 4, 'character'))
    assert [s['weight'] for s in slots] == [4, 4, 4, 2, 2, 1, 1, 1]
    assert [s['name'] for s in slots] == ['Walk fwd 21f', 'Walk back 21f', 'Crouch block 10f', 'Ryu 5MK', 'Ryu 2MP',
                                          'Jump-in j.HK', 'DR 5LP', 'Drive Impact']
    assert slots[0]['raw'] == [D.FWD] * 21 and slots[1]['raw'] == [D.BACK] * 21
    assert slots[2]['raw'] == [0x6] * 10                           # crouch block: down-back held 10 frames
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
    assert text == 'Hold about 1.0 squares apart (centre to centre) and whiff punish with 2MK.'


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
    assert D.hold_text(h, 'Ken', ['3HK']) == 'Hold just outside Ken 3HK (reach not measured) and whiff punish with 2MK.'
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
    assert [s.get('name') for s in slots] == ['Walk fwd 21f', 'Walk back 21f', 'Crouch block 10f', 'Ryu 5MK', 'Ryu 2MP',
                                              'Jump-in j.HK', 'DR 5LP', 'Drive Impact']   # default extras, di for skip
    assert [s['is_active'] for s in slots] == [True] * 4 + [False] * 4          # extras recorded but off by default
    assert [s['weight'] for s in slots] == [4, 4, 4, 2, 2, 1, 1, 1]
    assert all(s['frame_count'] == len(s['raw_inputs']) for s in slots)
    desc = d['metadata']['description']
    # the hold comes from slot 4's button only: 5MK (1.95 units) and Cammy 2MK against it (2.3 units)
    assert desc == ('Vs P1-Test (Ryu) as Cammy: practise whiff punishing 5MK. No extras on. '
                    'Hold about 1.1 squares apart (centre to centre) and whiff punish with 2MK.')
    assert desc.count('. ') + 1 <= 3
    notes = open(path[:-len('.json')] + '.txt', encoding='utf-8').read()
    assert 'squares = units / 2' in notes and 'origin to origin' in notes
    assert '5MK 6 whiffs from 1.25 sq' in notes and 'Second button: 2MP 4 whiffs' in notes   # press distances: notes only
    assert "Drive Rush button: 5LP (5 times, every Ryu player)" in notes and notes.strip() in text
    _, d, _ = _neutral(con, tmp_path, char='ryu', extras='jump,dr,skip,di', on='jump,di')
    sl = d['action_record']['slots']
    assert [s.get('name') for s in sl][4:] == ['Jump-in j.MK', 'DR 5LP', None, 'Drive Impact']   # Ryu: no skip, empty
    assert [s['is_active'] for s in sl] == [True] * 4 + [True, False, False, True]
    assert d['metadata']['description'].startswith('Vs Ryu (common pokes) as Cammy: practise whiff punishing 2MK. '
                                                   'Extras on: jump-in, Drive Impact.')


def test_button_choice(tiny_db, tmp_path, ref):
    con, _ = tiny_db
    _db(con)
    _, d, path = _neutral(con, tmp_path, player='900000001', button='2mp')
    sl = d['action_record']['slots']
    assert sl[3]['name'] == 'Ryu 2MP' and sl[4]['name'] == 'Ryu 5MK'   # button2 defaults to the next most whiffed
    assert 'whiff punishing 2MP' in d['metadata']['description'] and 'Hold about 0.9 squares' in d['metadata']['description']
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
