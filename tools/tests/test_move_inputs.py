"""Input notation, filled inputs and the frame data tab's order (T-132, shog 2026-12-18, grill O1-O5).

Synthetic data only (ADR 0006): a made-up character ("Testchar") with made-up move names and a made-up cache. What each
test pins, each failing on the T-130 code:
  - target combos: every part with its direction (4MP~HK -> 4MP~4HK); the label "X~Y target combo" read too
  - inputs filled from the cache's names and inputs (frame_data invuln_moves): a strength version the cache lists, a guess
    from the other versions, the OD version, a hold in brackets (236[HP]), a follow-up as starter > follow-up, supers by
    level (SA1 / SA3 / Critical Art), a two-button move that isn't OD, a charge written [4]6
  - the captures' vote beats a cache name match that disagrees (a label can be wrong), except a half circle read as a
    quarter circle (41236P -> 236P)
  - an alias without "?" doubles its button for the OD version (j.214K -> j.214KK)
  - the display order: specials by motion and button in numpad order, L / M / H / OD, a hold after its strength, follow-ups
    right under their starter's group; supers SA1, SA2, SA3, CA; normals standing, crouching, jumping, command, target combos
  - the cross-check keeps comparing by the old notation (4MP~4HK is looked up as 4MP~HK), so the publish gate doesn't move
  - build: filled inputs, the hover name for normals, the order, a Critical Art not hidden under its SA3, nothing internal
    (_cmp) in the export
  - invuln build stores every normal's name (move_names) for the hover
  - every strength shown (O1): a label's strength goes into the input (236P -> 236LP, 236[P] -> 236[HP]); a strength-less
    row beside strength rows takes its vote's strength, the OD version, the one strength missing, or becomes a variant; a
    move with one id and no strength evidence stays strength-less
"""
import json
import os
import random

import shared_core_analyze as A
from shotokan import invuln as IV, moveframes as MF

FD = {
    'aliases': {'Test Dive': 'j.214K'},
    'invuln_moves': {
        '236P': {'name': 'Hooli Combination', 'cmn': 'Test'},
        '236HP (hold)': {'name': 'HP Hooli Combination (hold)'},
        '236PP': {'name': 'OD Hooli Combination'},
        '236P > K': {'name': 'Hooli Combination > Test Kick'},
        '236P > 2K': {'name': 'Hooli Combination > Test Edge'},
        '236PP > 2K': {'name': 'OD Hooli Combination > Test Edge'},
        '214LP': {'name': 'LP Test Knuckle'}, '214MP': {'name': 'MP Test Knuckle'}, '214HP': {'name': 'HP Test Knuckle'},
        '214PP': {'name': 'OD Test Knuckle'},
        '46LP': {'name': 'LP Test Ball'}, '46PP': {'name': 'OD Test Ball'},
        '2PP': {'name': 'Test Slide'},
        '236LP (stock)': {'name': 'LP Test Fan (stock)'},
        '236236K': {'name': 'Test Smasher', 'cmn': 'Super Art Level 1'},
        '214214P': {'name': 'Test Bee', 'cmn': 'Super Art Level 2'},
        '214214P (air)': {'name': 'Aerial Test Bee', 'cmn': 'Super Art Level 2 (air)'},
        '236236P': {'name': 'Test Assault', 'cmn': 'Super Art Level 3'},
        '236236P (CA)': {'name': 'Test Assault (Critical Art)', 'cmn': 'Critical Art'},
    },
    'move_names': {'5LP': 'Stand LP', '6HK': 'Test Ripper', '4MP > HK': 'Test Lift Combination', '8LP': 'Jump LP'},
}


def ai(label, name='SPA_TEST', kind='special', strength=None, od=False, button=None, motion=None, fd=FD):
    return MF.assign_input('Testchar', name, label, strength, od, button, motion, (), fd, kind)


# ---------------------------------------------------------------- notation

def test_target_combo_every_part_with_its_direction():
    assert MF.notation('Testchar', 'ATK_4MP_HK', 'Test Lift Combination (4MP~HK)', 'H', False, 'K', None) == '4MP~4HK'
    assert MF.notation('Testchar', 'ATK_TC', 'Target combo (5HP~HK)', 'H', False, 'K', None) == '5HP~5HK'
    assert MF.notation('Testchar', 'ATK_TC', 'Test (5MP~6HP)', 'H', False, 'P', None) == '5MP~6HP'   # its own direction stays
    assert MF.tc_notation('2MK~MK~HK') == '2MK~2MK~2HK'
    assert ai('5MP~HP target combo', name='ATK_TC', kind='normal') == ('5MP~5HP', 'ours')


def test_reference_keys_for_the_other_notations():
    assert MF.ref_keys('4MP~4HK')[:3] == ['4MP~4HK', '4MP~HK', '4MP > HK']
    assert '236P~2K' in MF.ref_keys('236P > 2K')
    assert '236HK (hold)' in MF.ref_keys('236[HK]')
    assert '214K (air)' in MF.ref_keys('j.214K')
    assert '46LP' in MF.ref_keys('[4]6LP')
    assert MF.legacy_input('4MP~4HK') == '4MP~HK' and MF.legacy_input('236LP > 6P') == '236LP~6P'
    assert MF.legacy_input('236MK') == '236MK'


# ---------------------------------------------------------------- inputs from the cache's names (O5)

def test_strength_versions_from_the_cache_and_guesses():
    assert ai('Test Knuckle (M)', strength='M') == ('214MP', 'cache')
    assert ai('Test Knuckle (OD)', od=True) == ('214PP', 'cache')
    assert ai('Test Knuckle') == ('214P', 'guess')                       # no strength: the cache's versions without one
    assert ai('Test Ball (H)', strength='H') == ('[4]6HP', 'guess')       # a charge, H filled in from L and OD
    assert ai('Hooli Combination') == ('236P', 'cache')
    assert ai('Hooli Combination (OD)', od=True) == ('236PP', 'cache')
    assert ai('Test Slide') == ('2PP', 'cache')                          # two buttons, not an OD version
    assert ai('Test Fan (stock)') == (None, None)                        # a state row of the cache is no input of its own


def test_hold_in_brackets():
    assert ai('Hooli Combination', name='SPA_TEST_HOLD') == ('236[HP]', 'cache')
    assert ai('Test Knuckle (H)', name='SPA_KNUCKLE_HOLD', strength='H') == ('214[HP]', 'guess')


def test_follow_up_as_starter_then_follow_up():
    assert ai('Hooli > Test Kick') == ('236P > K', 'cache')                # 'Hooli' is inside 'Hooli Combination'
    assert ai('Hooli > Test Edge (H)', strength='H') == ('236P > 2K', 'cache')
    assert ai('Hooli > Test Edge (OD)', od=True) == ('236PP > 2K', 'cache')
    assert ai('Hooli > Test Edge', motion='41236', button='K') == ('236P > 2K', 'cache')   # the vote saw the starter's motion


def test_supers_by_level():
    assert ai('SA1 Test Smasher', name='SA1_START', kind='super') == ('236236K', 'cache')
    assert ai('SA2', name='SA2_START', kind='super', motion='214', button='P', strength='H') == ('214214P', 'cache')
    assert ai('SA3 Test Assault', name='SAA_START', kind='super') == ('236236P', 'cache')
    assert ai('Critical Art (Test Assault)', name='CAA_HIT', kind='super') == ('236236P', 'cache')
    # no cache: a vote only with a super's motion, without a strength; a missed double motion is no input
    assert ai('SA1 Other', name='SA1_START', kind='super', motion='236236', button='K', strength='L', fd={}) == ('236236K', 'motion')
    assert ai('SA1 Other', name='SA1_START', kind='super', motion='236', button='K', strength='L', fd={}) == (None, None)


def test_the_captures_beat_a_name_match_that_disagrees():
    # the label says Test Knuckle (214P), the captures voted 236 + LP: the label may be wrong, the vote stays
    assert ai('Test Knuckle (L)', strength='L', motion='236', button='P') == ('236LP', 'motion')
    # a half circle for a quarter circle: the cache's 236P (no move of the character is on 41236)
    assert ai('Hooli Combination (OD)', od=True, motion='41236', button='P') == ('236PP', 'cache')
    # a charge the vote saw stays as the vote wrote it
    assert ai('Test Ball (L)', strength='L', motion='[4]6', button='P') == ('[4]6LP', 'motion')


def test_alias_od_doubles_the_button_and_unknown_stays_unknown():
    assert ai('Test Dive (OD)', od=True) == ('j.214KK', 'ours')
    assert ai('Test Dive (L)', strength='L') == ('j.214LK', 'ours')   # the label's strength goes into the input
    assert ai('Mystery Move') == (None, None)


def test_common_name_for_the_hover():
    assert MF.common_name(FD, '6HK', 'normal', '6HK') == 'Test Ripper'
    assert MF.common_name(FD, '4MP~4HK', 'normal', 'Lift (4MP~HK)') == 'Test Lift Combination'
    assert MF.common_name(FD, 'j.LP', 'normal', 'j.LP') == 'Jump LP'
    assert MF.common_name({}, '5HP~5HK', 'normal', 'Target combo (5HP~HK)') == 'Target combo'


# ---------------------------------------------------------------- the frame data tab's order (O1 / O2 / O4)

def _mv(kind, inp, label='', ident=0):
    return dict(kind=kind, input=inp, label=label or inp, id=ident)


def test_specials_grouped_numpad_order_strengths_follow_ups_under_starter():
    want = ['236P', '236[HP]', '236PP', '236P > P', '236P > 2K', '236P > LPLK',
            '236LK', '236MK', '236HK', '236[HK]', '236KK',
            '214LP', '214MP', '214HP', '214PP', 'j.214K', 'j.214KK',
            '623LK', '623MK', '623HK', '623KK', '[4]6LP', None]
    mvs = [_mv('special', x, ident=i) for i, x in enumerate(want)]
    got = sorted(random.Random(7).sample(mvs, len(mvs)), key=MF.order_key)
    assert [m['input'] for m in got] == want


def test_supers_sa1_sa2_sa3_ca_and_normals():
    sup = [_mv('super', '236236P', 'Critical Art (Test Assault)', 4), _mv('super', '236236P', 'SA3 Test Assault', 3),
           _mv('super', '214214P', 'SA2 Test Bee', 2), _mv('super', '236236K', 'SA1 Test Smasher', 1)]
    assert [m['id'] for m in sorted(sup, key=MF.order_key)] == [1, 2, 3, 4]
    norm = ['5LP', '5MP', '5HP', '5LK', '5MK', '5HK', '2LP', '2HK', 'j.LP', 'j.HK', '4MP', '4HK', '6HK', '4MP~4HK', '5HP~5HK']
    mvs = [_mv('normal', x) for x in norm]
    assert [m['input'] for m in sorted(random.Random(3).sample(mvs, len(mvs)), key=MF.order_key)] == norm
    kinds = [_mv('super', '236236K', 'SA1'), _mv('special', '236P'), _mv('drive', 'HPHK'), _mv('throw', 'LPLK'), _mv('normal', '5LP')]
    assert [m['kind'] for m in sorted(kinds, key=MF.order_key)] == ['normal', 'throw', 'drive', 'special', 'super']


# ---------------------------------------------------------------- the cross-check keeps the old keys

def test_check_compares_a_target_combo_by_the_old_key(monkeypatch):
    monkeypatch.setattr(A, 'frame_data', lambda ch: {'block_adv': {'4MP~HK': -3}})
    mv = dict(id=651, input='4MP~4HK', label='Lift', kind='normal',
              fields={'block_adv': dict(value=-3, n=10, agree=1.0, few=False)})
    rep = MF.check({'characters': {'Testchar': {'20261013': [mv]}}}, fat=None)
    assert rep['fields']['block_adv'] == {'agree': 1.0, 'n': 1}


# ---------------------------------------------------------------- build

def _obs_row(con, set_key, patch, move_id, name, obs, starts):
    con.execute('INSERT OR IGNORE INTO sets (set_key, patch) VALUES (?, ?)', (set_key, patch))
    con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                (set_key, 1, 'Testchar', move_id, name, starts, 0, json.dumps(obs)))


def test_build_fills_inputs_names_and_order(tiny_db, tmp_path, monkeypatch):
    con, _ = tiny_db
    folder = str(tmp_path / 'fd')
    os.makedirs(folder)
    labels = {'ATK_6HK': '6HK', 'ATK_5LP': '5LP', 'ATK_4MP_HK': 'Test Lift Combination (4MP~HK)', 'SPA_KNUCKLE': 'Test Knuckle',
              'SPA_TEST_HOLD': 'Hooli Combination', 'SPA_EDGE': 'Hooli > Test Edge', 'SA3_START': 'SA3 Test Assault',
              'CAA_HIT': 'Critical Art (Test Assault)', 'SA1_START': 'SA1 Test Smasher'}
    monkeypatch.setattr(MF, '_label', lambda name, char, A_: labels.get(name, name))
    monkeypatch.setattr(A, 'frame_data', lambda ch: FD)
    ob = lambda vote: {'start': {'classic': 4}, 'vote': {vote: 4}, 'contact': {'block|5': 4}, 'total': {'block|22': 4}}
    rows = [(649, 'ATK_6HK', 'HK'), (600, 'ATK_5LP', 'LP'), (651, 'ATK_4MP_HK', 'HK'), (936, 'SPA_KNUCKLE', 'MP'),
            (947, 'SPA_TEST_HOLD', 'none'), (985, 'SPA_EDGE', 'LK'), (1200, 'SA1_START', 'none'), (1231, 'SA3_START', 'none'),
            (1242, 'CAA_HIT', 'none')]
    for i, (mid, name, vote) in enumerate(rows):
        _obs_row(con, 'S-A', '20261013', mid, name, ob(vote), 4 + i)
    ex = MF.build(con, folder=folder, fat=None)
    mvs = ex['characters']['Testchar']['20261013']
    by = {m['id']: m for m in mvs}
    assert by[936]['input'] == '214MP' and by[936]['input_how'] == 'cache'      # strength M from the vote, input from the cache
    assert by[947]['input'] == '236[HP]' and by[947]['label'] == 'Hooli Combination (hold)'
    assert by[985]['input'] == '236P > 2K'
    assert by[651]['input'] == '4MP~4HK' and by[651]['label'] == 'Test Lift Combination'
    assert by[649]['label'] == 'Test Ripper' and by[600]['label'] == 'Stand LP'
    assert by[1242]['input'] == by[1231]['input'] == '236236P' and not by[1242].get('variant_of')   # CA not under SA3
    assert [m['id'] for m in mvs] == [600, 649, 651, 947, 985, 936, 1200, 1231, 1242]
    assert not any(k.startswith('_cmp') for m in mvs for k in m)
    saved = json.load(open(os.path.join(folder, 'move_frames.json'), encoding='utf-8'))
    assert [m['id'] for m in saved['characters']['Testchar']['20261013']] == [600, 649, 651, 947, 985, 936, 1200, 1231, 1242]


def test_invuln_build_stores_normal_names(tmp_path, monkeypatch):
    fd_dir = tmp_path / 'frame_data'
    fd_dir.mkdir()
    (fd_dir / 'testchar.json').write_text(json.dumps({'character': 'Testchar'}), encoding='utf-8')
    fat = {'Testchar': {'moves': {'normal': {
        'Test Ripper': {'numCmd': '6HK', 'moveName': 'Test Ripper', 'moveType': 'normal'},
        'Test Lift': {'numCmd': '4MP > HK', 'moveName': 'Test Lift', 'moveType': 'normal'},
        'Test Spin': {'numCmd': '214LP', 'moveName': 'LP Test Spin', 'moveType': 'special', 'extraInfo': []}}}}}
    fp = tmp_path / 'fat.json'
    fp.write_text(json.dumps(fat), encoding='utf-8')
    monkeypatch.setattr(IV, 'FRAME_DATA', str(fd_dir))
    IV.build(str(fp))
    out = json.loads((fd_dir / 'testchar.json').read_text(encoding='utf-8'))
    assert out['move_names'] == {'6HK': 'Test Ripper', '4MP > HK': 'Test Lift'}
    assert '214LP' in out['invuln_moves']


# ---------------------------------------------------------------- every strength shown (O1, 2026-12-18)

def test_the_labels_strength_goes_into_the_input():
    assert MF.with_strength('236P', 'L') == '236LP'
    assert MF.with_strength('236[P]', 'H') == '236[HP]'
    assert MF.with_strength('j.214K', 'M') == 'j.214MK'
    assert MF.with_strength('[4]6P', 'H') == '[4]6HP'
    for keep in ('236PP', '214MP', '236P > 2K', '2PP', 'LPLK', '236K'):
        assert MF.with_strength(keep, 'L' if keep != '236K' else None) == keep
    assert ai('Hooli Combination (L)') == ('236LP', 'motion')     # the label's (L) (the captures'), the cache's 236P
    assert ai('Hooli Combination (H)', strength='H') == ('236HP', 'motion')
    assert ai('Test Dive (M)', strength='M') == ('j.214MK', 'ours')
    assert ai('Hooli > Test Edge (H)', strength='H') == ('236P > 2K', 'cache')   # a follow-up: the starter keeps its input


def _sp(ident, inp, label, starts=1, votes=None):
    return dict(kind='special', id=ident, input=inp, label=label, starts=starts, input_how='ours', _votes=votes or {})


def test_a_strength_less_row_takes_a_strength_or_becomes_a_variant():
    mvs = [_sp(1, '236K', 'Test Arrow', 18, {'none': 15, 'LK': 2, 'MK': 1}), _sp(2, '236MK', 'Test Arrow (M)', 70),
           _sp(3, '236HK', 'Test Arrow (H)', 59), _sp(4, '236KK', 'Test Arrow (OD)', 3),
           _sp(5, '214P', 'Test Knuckle', 1, {'PP': 1}), _sp(6, '214LP', 'Test Knuckle (L)', 4),
           _sp(7, '214MP', 'Test Knuckle (M)', 2), _sp(8, '214HP', 'Test Knuckle (H)', 37), _sp(9, '214PP', 'Test Knuckle (OD)', 0),
           _sp(10, '623K', 'Test Spike', 2), _sp(11, '623LK', 'Test Spike (L)', 5), _sp(12, '623MK', 'Test Spike (M)', 9),
           _sp(13, '236P', 'Test Wave', 30), _sp(14, '236LP', 'Test Wave (L)', 5), _sp(15, '236MP', 'Test Wave (M)', 9),
           _sp(16, '236HP', 'Test Wave (H)', 12),
           _sp(20, '41236P', 'Test Hook', 2, {'LP': 2}), _sp(21, '41236P', 'Test Hook', 4, {'none': 3, 'MP': 1}),
           _sp(22, '41236P', 'Test Hook', 4, {'none': 4}),
           _sp(30, '214K', 'Test Cool', 6, {'LK': 5, 'none': 1}), _sp(31, '[4]6P', 'Test Ball', 3, {'HP': 2}),
           _sp(32, '22K', 'Test Float', 3, {'KK': 3})]
    MF.fill_strengths(mvs, FD, 'Testchar')
    by = {m['id']: m for m in mvs}
    assert (by[1]['input'], by[1]['label']) == ('236LK', 'Test Arrow (L)')         # its own LK vote
    assert (by[5]['input'], by[5]['label']) == ('214PP', 'Test Knuckle (OD)')      # a doubled-button vote, the OD row exists
    assert (by[10]['input'], by[10]['input_how']) == ('623HK', 'guess')            # the one strength the group lacks
    assert (by[13]['input'], by[13]['_variant_to']) == ('236HP', 16)               # all there, no vote: a variant
    assert [by[i]['input'] for i in (20, 21, 22)] == ['41236LP', '41236MP', '41236HP']   # two ids, two strengths voted
    assert by[30]['input'] == '214K'                     # one id, any button, nothing else: the move has no strengths
    assert by[31]['input'] == '[4]6HP'                   # one id, but the cache lists a strength version (LP Test Ball)
    assert by[32]['input'] == '22K'                      # a KK vote without an OD row to be
    assert by[2]['input'] == '236MK' and by[9]['input'] == '214PP'


def test_build_keeps_the_strength_rows_as_leaders(tiny_db, tmp_path, monkeypatch):
    con, _ = tiny_db
    folder = str(tmp_path / 'fd')
    os.makedirs(folder)
    labels = {'SPA_K_L': 'Test Knuckle', 'SPA_K_M': 'Test Knuckle', 'SPA_K_H': 'Test Knuckle', 'SPA_K': 'Test Knuckle'}
    monkeypatch.setattr(MF, '_label', lambda name, char, A_: labels.get(name, name))
    monkeypatch.setattr(A, 'frame_data', lambda ch: FD)
    for mid, name, vote, n in ((935, 'SPA_K_L', 'LP', 4), (936, 'SPA_K_M', 'MP', 5), (937, 'SPA_K_H', 'HP', 6), (938, 'SPA_K', 'none', 20)):
        _obs_row(con, 'S-A', '20261013', mid, name, {'start': {'classic': n}, 'vote': {vote: n}, 'contact': {'block|5': n}}, n)
    ex = MF.build(con, folder=folder, fat=None)
    by = {m['id']: m for m in ex['characters']['Testchar']['20261013']}
    assert [by[i]['input'] for i in (935, 936, 937)] == ['214LP', '214MP', '214HP']
    assert by[938]['input'] == '214HP' and by[938]['variant_of'] == 937 and not by[937].get('variant_of')
    assert not any(k.startswith('_') for m in by.values() for k in m)


def test_one_move_whatever_the_button(tiny_db, tmp_path, monkeypatch):
    # shog 2026-12-18: Denjin Charge's L / M / H do the same thing, so it is one row (22P) with the other ids as variants
    assert ('Ryu', 'Denjin Charge') in MF.ONE_MOVE
    monkeypatch.setattr(MF, 'ONE_MOVE', MF.ONE_MOVE | {('Testchar', 'Test Charge')})
    con, _ = tiny_db
    folder = str(tmp_path / 'fd')
    os.makedirs(folder)
    labels = {'SPA_C_1': 'Test Charge', 'SPA_C_2': 'Test Charge', 'SPA_C_3': 'Test Charge', 'SPA_K_L': 'Test Knuckle',
              'SPA_K_H': 'Test Knuckle'}
    monkeypatch.setattr(MF, '_label', lambda name, char, A_: labels.get(name, name))
    monkeypatch.setattr(A, 'frame_data', lambda ch: dict(FD, aliases={'Test Charge': '22?P'}))
    for mid, name, vote, n in ((940, 'SPA_C_1', 'MP', 5), (941, 'SPA_C_2', 'HP', 9), (942, 'SPA_C_3', 'LP', 4),
                               (935, 'SPA_K_L', 'LP', 4), (937, 'SPA_K_H', 'HP', 6)):
        _obs_row(con, 'S-A', '20261013', mid, name, {'start': {'classic': n}, 'vote': {vote: n}, 'contact': {'block|5': n}}, n)
    ex = MF.build(con, folder=folder, fat=None)
    by = {m['id']: m for m in ex['characters']['Testchar']['20261013']}
    assert [by[i]['input'] for i in (940, 941, 942)] == ['22P'] * 3
    assert by[941]['label'] == 'Test Charge' and not by[941].get('variant_of')       # the most started leads
    assert by[940]['variant_of'] == 941 and by[942]['variant_of'] == 941
    assert by[935]['input'] == '214LP' and by[937]['input'] == '214HP'               # other moves keep their strengths
