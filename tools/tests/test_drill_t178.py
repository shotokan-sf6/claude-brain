"""T-178 (2026-12-23, grill Q1-Q5) and T-178b (the player's in-game tests, 2026-12-23): the wake-up drill generator for
the SF6 Drill Share mod (shotokan/drill.py, cli.py drill wakeup).

T-178b tests would each have failed on the T-178 code: the mix was in the slot weights (the game ignores them), the dummy
guard was 3 (Auto: it stand-blocked), the description carried every detail (it overflowed the mod's panel), and specials
were always recordings (a frame-0 reversal came out 2 frames late; Ryu Shoryuken is now a native entry).

New feature, so each test pins a rule the grill approved: the facing-relative input bits and move inputs (Q2), the 1-10
weights, the 5% floor and the 15 wake-up minimum (Q3), Classic non-charge moves only with the rest listed (Q4), and the
drill file in the mod's format with the reversal trigger and its Count (the player's probe drills, 2026-12-23).
Synthetic players only; move inputs come from the shipped frame data (game data, not a player).
"""
import json

import pytest

from shotokan import drill as D

DB = D.DOWN | D.BACK


def test_input_bits_are_facing_relative():
    assert (D.UP, D.DOWN, D.BACK, D.FWD) == (0x1, 0x2, 0x4, 0x8)
    assert D.BTN == {'LP': 0x10, 'MP': 0x20, 'HP': 0x40, 'LK': 0x80, 'MK': 0x100, 'HK': 0x200}
    assert D.NUMPAD['1'] == 0x6 and D.NUMPAD['3'] == 0xA and D.NUMPAD['9'] == 0x9


def test_tech_is_timed_from_the_wake_up_frame():
    raw, late = D.slot_inputs('tech', None, 'Ryu', 6)
    assert raw[:6] == [DB] * 6                       # blocking until the late tech
    assert raw[6:6 + D.PRESS] == [0x10 | 0x80] * D.PRESS
    assert raw[6 + D.PRESS:] == [DB] * D.TAIL and late == 0


def test_block_holds_down_back():
    raw, late = D.slot_inputs('block', None, 'Ryu', None)
    assert raw == [DB] * D.BLOCK_FRAMES and late == 0


def test_backdash_is_back_neutral_back():
    raw, late = D.slot_inputs('backdash', None, 'Ryu', 0)
    assert raw[:4] == [D.BACK, 0, D.BACK, D.BACK] and late == 2
    raw, late = D.slot_inputs('backdash', None, 'Ryu', 5)   # later: the second tap lands on frame 5, neutral before the first
    assert raw[:6] == [DB, DB, 0, D.BACK, 0, D.BACK] and late == 0


def test_od_dp_from_frame_data_and_how_late_it_comes_out():
    raw, late = D.slot_inputs('invrev', 'Shoryuken (OD)', 'Ryu', 0)
    assert raw[:2] == [D.FWD, D.DOWN]
    assert raw[2] == D.DOWN | D.FWD | D.BTN['LP'] | D.BTN['MP']   # 623PP, OD = two punches
    assert late == 2                                             # a frame-0 reversal comes out 2 frames late
    raw, late = D.slot_inputs('invrev', 'Shoryuken (OD)', 'Ryu', 4)
    assert raw[:2] == [DB, DB] and raw[2] == D.FWD and late == 0


def test_normal_from_its_numpad_label():
    raw, _ = D.slot_inputs('normal', '2LP', 'Ryu', 3)
    assert raw[3] == D.DOWN | D.BTN['LP']


@pytest.mark.parametrize('option,label,char,reason', [
    ('drev', None, 'Ryu', 'blockstun'),
    ('iair', 'Cannon Strike (dive kick) (L)', 'Cammy', 'air option'),
    ('unkrev', 'Something', 'Ryu', 'not in frame data'),
    ('normal', '5[HP] (charged)', 'Ryu', 'state or hold'),
])
def test_options_v1_cannot_build(option, label, char, reason):
    with pytest.raises(D.Unbuildable, match=reason):
        D.slot_inputs(option, label, char, 0)


def test_charge_inputs_are_not_built():
    with pytest.raises(D.Unbuildable, match='charge'):
        D.motion_frames('28KK')
    with pytest.raises(D.Unbuildable, match='charge'):
        D.motion_frames('46LP')
    assert D.motion_frames('236236P (CA)')[1] == 5


def _rows():
    # 25 wake-ups: block 12, tech 6, OD DP 4, Drive Reversal 2 (8%: listed, not built), 2LP 1 (4%: dropped)
    return ([('block', None, None)] * 12 + [('tech', 'Throw attempt', f) for f in (4, 5, 6, 7, 8, 9)]
            + [('invrev', 'Shoryuken (OD)', 0)] * 4 + [('drev', 'Drive Reversal', 0)] * 2 + [('normal', '2LP', 2)])


def test_native_special_mapping():
    assert D.native_special('Ryu', 'invrev', 'Shoryuken (OD)') == (1, 3)       # the player's ryu-dp-test: OD = Level 3
    assert D.native_special('Ryu', 'nonrev', 'Shoryuken (H)') == (1, 2)        # H = Level 2
    assert D.native_special('Ryu', 'invrev', 'Shoryuken (L) (OD)') == (1, 3)
    assert D.native_special('Ryu', 'invrev', 'Shoryuken') is None              # no strength in the label: a recording
    assert D.native_special('Ken', 'invrev', 'Shoryuken (OD)') is None         # no mapping: a recording
    assert D.native_special('Ryu', 'normal', '2LP') is None
    assert D.NATIVE_SPECIALS[('Ryu', 'Shoryuken')] == (1, True)


@pytest.mark.parametrize('counts,alloc', [
    ([7, 2, 1], [7, 2, 1]), ([12, 6, 4], [5, 3, 2]), ([50, 11, 9], [7, 2, 1]), ([1, 1, 1], [4, 3, 3]),
    ([100] + [1] * 9, [1] * 10), ([100, 1], [9, 1]),
])
def test_allocate_largest_remainder_at_least_one(counts, alloc):
    assert D.allocate(counts) == alloc and sum(alloc) == D.REVERSAL_ENTRIES


def _rows():
    # 25 wake-ups: block 12, tech 6, OD DP 4, Drive Reversal 2 (8%: listed, not built), 2LP 1 (4%: dropped)
    return ([('block', None, None)] * 12 + [('tech', 'Throw attempt', f) for f in (4, 5, 6, 7, 8, 9)]
            + [('invrev', 'Shoryuken (OD)', 0)] * 4 + [('drev', 'Drive Reversal', 0)] * 2 + [('normal', '2LP', 2)])


def test_plan_entries_floor_unbuilt_and_native():
    g = {(x['option'], x['label']): x for x in D.plan(_rows(), 'Ryu')}
    assert g[('block', None)]['entries'] == 5 and g[('block', None)]['slot'] == 0
    assert g[('tech', None)]['entries'] == 3 and g[('tech', None)]['at'] == 6 and g[('tech', None)]['slot'] == 1
    dp = g[('invrev', 'Shoryuken (OD)')]
    assert dp['status'] == 'native' and dp['native'] == (1, 3) and dp['entries'] == 2 and dp['slot'] is None
    assert g[('drev', None)]['status'] == 'unbuilt'
    assert g[('normal', '2LP')]['status'] == 'dropped'               # under 5%
    k = {(x['option'], x['label']): x for x in D.plan(_rows(), 'Ken')}   # no mapping for Ken: the DP is a recording
    assert k[('invrev', 'Shoryuken (OD)')]['status'] == 'recording' and k[('invrev', 'Shoryuken (OD)')]['slot'] == 2


def test_plan_needs_15_wake_ups():
    with pytest.raises(D.DrillError, match='15'):
        D.plan([('block', None, None)] * 14, 'Ryu')


def test_plan_keeps_at_most_8_recordings():
    rows = []
    for i, b in enumerate(['LP', 'MP', 'HP', 'LK', 'MK', 'HK']):
        rows += [('normal', f'2{b}', 1)] * (10 - i) + [('normal', f'5{b}', 1)] * (10 - i)
    plan = D.plan(rows, 'Ryu')
    assert sum(x['status'] == 'recording' for x in plan) == 8 and sum(x['status'] == 'over' for x in plan) == 4
    assert sum(x['entries'] for x in plan) == 10


def test_plan_native_options_dont_take_recording_slots():
    rows = [('normal', f'2{b}', 1) for b in ['LP', 'MP', 'HP', 'LK', 'MK', 'HK']] * 3
    rows += [('normal', f'5{b}', 1) for b in ['LP', 'MP']] * 3 + [('invrev', 'Shoryuken (OD)', 0)] * 3
    plan = D.plan(rows, 'Ryu')   # 8 recordings + 1 native special = 9 options, nothing over
    assert sum(x['status'] == 'recording' for x in plan) == 8 and sum(x['status'] == 'native' for x in plan) == 1
    assert not any(x['status'] == 'over' for x in plan)


def _db(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('S1', '2026-01-01'), ('S2', '2026-01-02')")
    con.execute("INSERT INTO sets (set_key, played_date, excluded) VALUES ('SX', '2026-01-03', 'betting match')")
    ins = ("INSERT INTO wake_ups (set_key, attacker_id, defender_id, attacker_char, defender_char, def_option, def_move, def_frames) "
           "VALUES (?, 2, 1, ?, ?, ?, ?, ?)")
    for i, (opt, lab, fr) in enumerate(_rows()):
        con.execute(ins, ('S1' if i % 2 else 'S2', 'Cammy', 'Ryu', opt, f'Ryu {lab}' if lab else None, fr))
    con.execute(ins, ('S1', 'Ken', 'Ryu', 'tech', 'Ryu Throw attempt', 3))         # another character: left out
    con.execute(ins, ('SX', 'Cammy', 'Ryu', 'tech', 'Ryu Throw attempt', 3))       # an excluded set: left out
    con.commit()


def _write(con, tmp_path, **kw):
    out = tmp_path / 'drills'; out.mkdir(exist_ok=True)
    text, path = D.wakeup(con, '900000001', 'cammy', out=str(out), **kw)
    return text, json.load(open(path, encoding='utf-8')), path


def test_drill_file_in_the_mods_format(tiny_db, tmp_path):
    con, _ = tiny_db
    _db(con)
    out = tmp_path / 'drills'; out.mkdir()
    (out / 'manifest.json').write_text('{"files": ["other_00000000.json"]}', encoding='utf-8')
    text, d, path = _write(con, tmp_path, title='t178-test-v2')
    name = path.replace('\\', '/').split('/')[-1]
    assert d['version'] == 1 and d['metadata']['title'] == 't178-test-v2' and name.startswith('t178-test-v2_')
    assert d['compatibility'] == {'dummy_character_id': 1, 'dummy_character_name': 'Ryu', 'player_character_id': 9}
    assert d['training_settings']['dummy_guard'] == 0                           # no block: only the block recording blocks
    slots = d['action_record']['slots']
    assert len(slots) == 8 and [s['slot_index'] for s in slots] == list(range(1, 9))
    assert [s['is_valid'] for s in slots] == [True, True] + [False] * 6        # block and tech; the DP is native
    assert all(s['frame_count'] == len(s['raw_inputs']) and s['weight'] == 1 for s in slots)
    assert slots[2]['raw_inputs'] == [] and slots[2]['title']['mData1'] == 0
    rev = d['action_record']['reversal_slots']
    assert set(rev) == {'down', 'guard', 'damage'} and all(len(v) == 10 for v in rev.values())
    down = rev['down']
    assert [(e['Type'], e['SkillIndex'], e['Level']) for e in down] == [(4, 0, 0)] * 5 + [(4, 1, 0)] * 3 + [(2, 1, 3)] * 2
    assert all(e['IsActive'] and e['IsValid'] and e['Count'] == 1 for e in down)
    assert down[0] == {'Count': 1, 'Delay': 0, 'Frame': 0, 'IsActive': True, 'IsFrame': False, 'IsValid': True,
                       'Level': 0, 'SkillIndex': 0, 'Type': 4}
    assert all(e['Type'] == -1 and e['SkillIndex'] == -1 and not e['IsActive'] for e in rev['guard'] + rev['damage'])
    assert d['action_record']['playback_mode'] == 0 and d['action_record']['global_settings']['record_type'] == 0
    man = json.loads((out / 'manifest.json').read_text(encoding='utf-8'))
    assert man['files'] == ['other_00000000.json', name]                        # the sidecar is not listed


def test_short_description_and_notes_sidecar(tiny_db, tmp_path):
    con, _ = tiny_db
    _db(con)
    text, d, path = _write(con, tmp_path)
    desc = d['metadata']['description']
    assert desc == ('P1-Test (Ryu) wake-up options vs Cammy, from 25 wake-ups in 2 sets. '
                    'Mix: Block 50%, Throw tech 30%, Shoryuken (OD) 20%. Reset after each try.')   # triggered: 2026-12-26
    assert desc.count('. ') + 1 <= 3 and len(desc) < 200
    side = path[:-len('.json')] + '.txt'
    notes = open(side, encoding='utf-8').read()
    assert not side.endswith('.json')                                           # the mod's scan reads *.json only
    assert '2026-01-01 to 2026-01-02' in notes and 'Drive Reversal 8% (timed off blockstun)' in notes
    assert 'Button: 2LP 4%' in notes and 'native special (Type 2, SkillIndex 1, Level 3)' in notes
    assert notes.strip() in text                                                # the same notes on stdout


def test_triggers_and_count(tiny_db, tmp_path):
    con, _ = tiny_db
    _db(con)
    _, d, _ = _write(con, tmp_path, trigger='guard')
    rev = d['action_record']['reversal_slots']
    assert all(e['IsActive'] and e['Count'] == 3 for e in rev['guard']) and not any(e['IsActive'] for e in rev['down'])
    desc = d['metadata']['description']
    assert desc.endswith(' Plays on block after blocked hit 3; reset after each try.') and desc.count('. ') + 1 <= 3
    _, d, _ = _write(con, tmp_path, trigger='guard', count=2)                   # on block after the 2nd blocked hit
    assert {e['Count'] for e in d['action_record']['reversal_slots']['guard']} == {2}
    _, d, _ = _write(con, tmp_path, trigger='damage')
    assert sum(e['IsActive'] for e in d['action_record']['reversal_slots']['damage']) == 10
    assert d['metadata']['description'].endswith(' Plays on hit; reset after each try.')


def test_refusals(tiny_db, tmp_path, monkeypatch):
    import paths
    monkeypatch.setattr(paths, 'DRILLS', None)
    con, _ = tiny_db
    _db(con)
    with pytest.raises(D.DrillError, match='no player'):
        D.wakeup(con, '900000009', 'Cammy', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='no wake-ups'):
        D.wakeup(con, '900000001', 'Guile', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='15'):
        D.wakeup(con, '900000001', 'Ken', out=str(tmp_path))
    with pytest.raises(D.DrillError, match='drills folder'):
        D.wakeup(con, '900000001', 'Cammy', out='')   # no --out and no paths.DRILLS


def test_dry_run_writes_nothing(tiny_db, tmp_path):
    con, _ = tiny_db
    _db(con)
    out = tmp_path / 'drills'; out.mkdir()
    text, path = D.wakeup(con, '900000001', 'Cammy', out=str(out), dry=True)
    assert path is None and list(out.iterdir()) == [] and '5x Block: chosen 48%, recording slot 1' in text
