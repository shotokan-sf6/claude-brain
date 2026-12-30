"""Buttons the game's own list names by another direction, and box files on another patch's ids (T-306, 2026-12-30).

Guile's 3HK, JP's 6MK and 6HK, Rashid's and Ryu's 6HK, Dee Jay's 6MK and all six of Dhalsim's low kicks were labelled with a direction
nobody held, so they never met their frame data; Dhalsim's down-back kicks were judged as his slides. C.Viper's boxes were named from the
move list of before the 12.17 patch (her 6MP answered as 6HK), and captures from before that patch looked her hurtboxes up one id off.
Synthetic captures and made-up values only (ADR 0006).
"""
import json, os

import pytest

import box_library as BL
import defense_backfill as DB
import shared_core_analyze as A
import shared_core_whiffs as W
from shotokan import actionids, freeze, movelabels as MV, slides, store
from test_move_names_t219 import IDLE, capture, labels, run

LK, MK, HK, LEFT, RIGHT, DOWN = 0x80, 0x100, 0x200, 0x4, 0x8, 0x2
# char: {action id: (the game's name, the button pressed, input bits)}
BUTTONS = {
    'Guile': {653: ('ATK_4HK', '3HK', DOWN | RIGHT | HK)},
    'JP': {639: ('ATK_3MK', '6MK', RIGHT | MK), 641: ('ATK_4HK', '6HK', RIGHT | HK), 645: ('ATK_4HK', '6HK', RIGHT | HK), 646: ('ATK_4HK', '6HK', RIGHT | HK)},
    'Rashid': {666: ('ATK_3HK', '6HK', RIGHT | HK), 698: ('ATK_3HK', '6HK', RIGHT | HK)},
    'Ryu': {670: ('ATK_3HK', '6HK', RIGHT | HK)},
    'Dee Jay': {661: ('ATK_3MK', '6MK', RIGHT | MK)},
    'Dhalsim': {618: ('ATK_2LK', '1LK', DOWN | LEFT | LK), 619: ('ATK_2LK_B', '1LK', DOWN | LEFT | LK), 620: ('ATK_2LK_C', '1LK', DOWN | LEFT | LK),
                621: ('ATK_2MK', '1MK', DOWN | LEFT | MK), 622: ('ATK_2HK', '1HK', DOWN | LEFT | HK),
                657: ('ATK_3LK', '2LK', DOWN | LK), 658: ('ATK_3MK', '2MK', DOWN | MK), 659: ('ATK_3HK', '2HK', DOWN | HK)}}
EACH = [(c, i, *v) for c, t in BUTTONS.items() for i, v in t.items()]
FRAME_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frame_data')
load = lambda f: json.load(open(os.path.join(FRAME_DATA, f), encoding='utf-8'))
stem = lambda c: c.lower().replace(' ', '')


# ---------------------------------------------------------------- the names

@pytest.mark.parametrize('char, aid, raw, want, bits', EACH)
def test_a_press_reads_as_the_button_that_was_held(tmp_path, char, aid, raw, want, bits):
    cap = lambda: capture(char, {aid: raw}, [(IDLE, 20), (aid, 25, bits), (IDLE, 60)])
    assert set(labels(cap())[20:45]) == {want}
    assert run(tmp_path, cap())['usage'] == {want: 1}


@pytest.mark.parametrize('char, ids', [('Rashid', (666, 698)), ('JP', (641, 645, 646)), ('Dhalsim', (618, 619, 620))])
def test_a_button_that_runs_into_a_later_id_is_one_press(tmp_path, char, ids):
    """Rashid's 6HK goes on under 698, which the game also calls 3HK: with only 666 renamed it read as a 3HK pressed right after."""
    t = BUTTONS[char]; want = t[ids[0]][1]
    cap = capture(char, {i: t[i][0] for i in ids}, [(IDLE, 20), (ids[0], 15, t[ids[0]][2])] + [(i, 15) for i in ids[1:]] + [(IDLE, 60)])
    assert set(labels(cap)[20:20 + 15 * len(ids)]) == {want}
    assert run(tmp_path, cap)['usage'] == {want: 1}


@pytest.mark.parametrize('char', BUTTONS)
@pytest.mark.parametrize('patch', [None, '0', '20261013', '20261217'])
def test_renaming_again_changes_nothing(char, patch):
    """Dhalsim's 2LK is a down-back kick in the raw list and a slide in the corrected one: by name, or twice, one would become the other."""
    nm = {'%04d' % i: v[0] for i, v in BUTTONS[char].items()}
    for _ in range(3):
        MV.rename(char, nm, patch)
        assert {i: A.pretty(nm['%04d' % i], char) for i in BUTTONS[char]} == {i: v[1] for i, v in BUTTONS[char].items()}


def test_the_same_name_on_another_character_or_id_stays():
    assert A.pretty(MV.name_of('Cammy', 653, 'ATK_4HK'), 'Cammy') == '4HK'
    assert MV.name_of('Ryu', 666, 'ATK_4HK') == 'ATK_4HK'          # Ryu has a 4HK of his own
    assert MV.name_of('Guile', 654, 'ATK_4HK') == 'ATK_2HK_3HK'    # the target combo's hit, named before this


@pytest.mark.parametrize('char, aid, raw, want, bits', EACH)
def test_the_button_meets_its_frame_data(char, aid, raw, want, bits):
    fd = A.frame_data(char)
    assert want in fd['frames'] and A.block_adv(char, want) is not None
    assert A.pretty(raw, char) not in fd['frames'] or char == 'Dhalsim'   # his old names were other moves of his


def test_dhalsims_slides_are_the_three_slides():
    assert set(slides.SLIDES['dhalsim']) == {'2LK', '2MK', '2HK'} == set(load('dhalsim.json')['slide'])


# ---------------------------------------------------------------- the measured files

@pytest.mark.parametrize('char', BUTTONS)
def test_the_files_kept_by_button_have_the_new_names(char):
    fd = load(stem(char) + '.json'); st = load('startup_measured.json')['startup'][char]
    gone = {A.pretty(v[0], char) for v in BUTTONS[char].values()} - {v[1] for v in BUTTONS[char].values()}
    for t in ('reach', 'reach_vs_move', 'cancel'): assert not gone & set(fd[t]), t
    assert not gone & set(st)
    boxes = load(stem(char) + '_boxes.json')['moves']
    assert not {(i, m['label']) for i, m in boxes.items() if m['label'] in gone}   # any id, a later part too
    for i, (_, want, _) in BUTTONS[char].items():
        m = boxes.get(str(i))
        if m: assert (W.move_key(m['name'], m['label']), m['label']) == (want, want), i
        if m and m.get('active') and i in (653, 639, 666, 670, 661, 618, 621, 622, 657, 658, 659):   # each file on its own: the same button
            assert abs(fd['frames'][want][0] - (m['active'][0] + 1)) <= 1 and abs(st[want][0] - (m['active'][0] + 1)) <= 2, i


def test_cvipers_boxes_answer_for_their_own_buttons():
    d = load('cviper_boxes.json'); fr = load('cviper.json')['frames']
    assert d['patch'] == MV.NEW and (d['moves']['636']['label'], d['moves']['637']['label']) == ('6MP', '6HK')
    for i, m in d['moves'].items():
        if int(i) < 700 and m.get('active') and m['label'] in fr: assert m['active'][0] + 1 == fr[m['label']][0], (i, m['label'])


def test_a_button_is_found_by_its_label():
    """A.K.I.'s 6HK is named ATK_4HK by the game (T-148): her box sat under 4HK, a button she doesn't have."""
    r = W.box_lib('AKI')['_by_input']
    assert {'6HK', '6HP'} <= set(r) and not {'4HK', '6MP'} & set(r)
    assert not [k for k in r if '82' in k or k.startswith('j')]   # j.2HP hits behind her: never a ground button's reach


# ---------------------------------------------------------------- box files and patches

def test_a_probe_is_named_by_the_patch_it_ran_on():
    old = {635: 'ATK_6MP', 636: 'ATK_6HK', 616: 'ATK_2HK', 617: 'ATK_2HK_GRD', 653: 'ATK_4HK'}
    assert [BL.names_by_id('C.Viper', old, '20261217')[i] for i in (636, 637)] == ['ATK_6MP', 'ATK_6HK']
    assert BL.names_by_id('C.Viper', old, '20261013')[636] == 'ATK_6HK'
    assert BL.names_by_id('Guile', old, '20261217')[653] == 'ATK_3HK'
    assert BL.patch_of_probe('x/box_probe_30_20261230_084350.json') == '20261217'
    assert BL.patch_of_probe('x/box_probe_30_20261210_084350.json') == '20261013'


def _probe(tmp_path, day, acts):
    """A probe file: P1 = character 30, per action id {frame: how far its hurtbox reaches}."""
    fr = {f'{a}:{f}': dict(act_st=8, action_frame=f, action_id=a, char_id=30, dir=1, opp_posX=9, posX=0.0, posY=0.0, side=0,
                           rects=[dict(k='hurt', ox=0.0, oy=0.5, sx=x, sy=0.5), dict(k='hit', ox=x, oy=0.5, sx=0.1, sy=0.1)]) for a, fs in acts.items() for f, x in fs.items()}
    p = tmp_path / f'box_probe_30_{day}_120000.json'
    p.write_text(json.dumps(dict(players=[dict(char_id=30), dict(char_id=1)], frames=fr)), encoding='utf-8')
    return str(p)


def test_a_new_probe_puts_the_kept_boxes_on_its_ids(tmp_path, monkeypatch):
    """Boxes from before the patch (6HK = 636) and after it (637) in one file: one move, under the newer id, every name today's."""
    moves = tmp_path / 'moves'; moves.mkdir()
    (moves / '30_C_Viper.json').write_text(json.dumps(dict(char_name='C.Viper', moves={k: dict(name=v) for k, v in {
        '0616': 'ATK_2HK', '0635': 'ATK_6MP', '0636': 'ATK_6HK'}.items()})), encoding='utf-8')
    monkeypatch.setattr(BL, 'FD', str(tmp_path))
    BL.build([_probe(tmp_path, 20261210, {636: {0: .5}, 635: {0: .6}})], str(moves))
    f = tmp_path / 'cviper_boxes.json'; a = json.loads(f.read_text())
    assert a['patch'] == '20261013' and a['moves']['636']['label'] == '6HK'
    BL.build([_probe(tmp_path, 20261230, {636: {0: .7}})], str(moves))
    b = json.loads(f.read_text())
    assert b['patch'] == '20261217' and {i: (m['label'], m['hurt_front_max']) for i, m in b['moves'].items()} == {'636': ('6MP', .7), '637': ('6HK', .5)}


LIB = dict(character='C.Viper', patch='20261217', idle={}, _by_input={}, moves={
    '616': dict(name='ATK_2MK_PART', per_frame={'0': dict(hurt=[[0, .3, 0, 1]])}), '617': dict(name='ATK_2HK', per_frame={'0': dict(hurt=[[0, 1.5, 0, 1]])})})


@pytest.mark.parametrize('char, aid, patch, front', [
    ('C.Viper', 616, '20261013', 1.5), ('C.Viper', 616, None, 1.5), ('C.Viper', 617, '20261217', 1.5), ('C.Viper', 616, '20261217', .3),
    ('Cammy', 616, '20261013', .3)])
def test_a_captures_id_finds_the_box_of_the_same_move(char, aid, patch, front):
    """2HK is 616 before the patch and 617 after it. No patch known: from before. Characters whose ids never moved: as they are."""
    assert W.front_fn(LIB, None, char, patch)(dict(action_id=aid, action_frame=3)) == front


@pytest.mark.parametrize('char, old, new', [('C.Viper', 635, 636), ('Ken', 931, 932), ('Yasmine', 980, 984), ('Ken', 660, 660), ('Yasmine', 616, 616)])
def test_all_three_moved_characters(char, old, new):
    lib = dict(patch='20261217')
    assert (W.box_id(lib, char, old, '20261013'), W.box_id(lib, char, new, '20261217')) == (new, new)
    assert W.box_id(dict(patch='20261013'), char, new, '20261217') == old


def _side(aid, af=0, st='WALK', x=0.0, margin=None):
    return dict(action_id=aid, action_frame=af, act_st_name=st, posX=x, margin_frame=margin, hitstun=0, blockstun=0)


@pytest.mark.parametrize('patch, aid', [('20261013', 616), ('20261217', 617)])
def test_a_whiffed_button_is_as_long_on_both_patches(monkeypatch, patch, aid):
    """The same whiffed 2HK, 2.2 units away: in reach of a button that covers 1 unit only because the leg is still out 1.5."""
    fr = [dict(fight_st=4, round=0, round_timer=99, p1=_side(1, k, 'STAND'), p2=_side(9, k, 'WALK', 2.2)) for k in range(5)]
    fr += [dict(fight_st=4, round=0, round_timer=99, p1=_side(aid, k, 'ATCK', margin=40), p2=_side(9, k, 'WALK', 2.2)) for k in range(40)]
    fr += [dict(fight_st=4, round=0, round_timer=99, p1=_side(1, k, 'STAND'), p2=_side(9, k, 'WALK', 2.2)) for k in range(20)]
    fd = {'C.Viper': {'frames': {'2HK': [10, 3, 27]}}, 'Testchar': {'frames': {'2MK': [8, 3, 18]}, 'reach': {'2MK': [1.0, 1.0, 9]}}}
    monkeypatch.setitem(W._BOX, 'cviper', LIB)
    monkeypatch.setitem(W._BOX, 'testchar', dict(character='Testchar', idle={}, moves={}, _by_input={'2MK': 1.0}))
    monkeypatch.setattr(actionids, 'patch_of_replay', lambda rid: patch)
    names = {'p1': {'%04d' % aid: 'ATK_2HK', '0001': 'BAS_STD_Loop'}, 'p2': {'0009': 'BAS_WALK_F'}}
    out = W.whiff_windows(fr, names, {'p1': 'A', 'p2': 'B'}, {'p1': 'C.Viper', 'p2': 'Testchar'}, {'p1': 'p2', 'p2': 'p1'}, lambda c: fd[c], A.mname, A.pretty, 'TEST0001')
    assert [(r['move'], r['chance'], r['in_reach']) for r in out] == [('2HK', True, True)]


# ---------------------------------------------------------------- only the sets a change concerns

@pytest.fixture
def sets(tiny_db):
    con, p = tiny_db
    con.executemany('INSERT INTO players (player_id, name) VALUES (?, ?)', [(1, 'P1-Test'), (2, 'P2-Test')])
    for k, a, b in (('S1', 'Ryu', 'Cammy'), ('S2', 'Cammy', 'Ken'), ('S3', 'Ken', 'Ryu'), ('S4', 'Ken', 'Luke'), ('S5', 'Luke', 'Cammy')):
        con.execute("INSERT INTO sets (set_key, played_date, patch) VALUES (?, '2026-12-20', '20261217')", (k,))
        con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?,?,1,1,2,?,?)', (k + 'R', k, a, b))
    con.commit()
    return con, p


def test_sets_with_leaves_out_the_ones_already_done(sets):
    con, _ = sets
    assert store.sets_with(con, ['Ryu']) == ['S1', 'S3'] and store.sets_with(con, ['Ryu', ' Cammy']) == ['S1', 'S2', 'S3', 'S5']
    assert store.sets_with(con, ['Cammy'], ['Ryu', '']) == ['S2', 'S5']
    with pytest.raises(SystemExit): store.sets_with(con, ['Rye'])
    with pytest.raises(SystemExit): store.sets_with(con, ['Cammy'], ['Rye'])


def test_a_whiff_redo_of_some_sets_writes_only_those(sets, monkeypatch):
    con, p = sets; read = []
    monkeypatch.setattr(DB, 'STEP', 2)
    monkeypatch.setattr(DB, '_jobs', lambda games, *a: [(g, 'x', False, True) for g in games])
    row = dict(round=1, round_timer=50, whiffer='p1', punisher='p2', move='2HK', window=20, distance=2.0, punisher_state='WALK', result='missed', why=None,
               punish=None, pressed=None, best='2MK', chance=True, in_reach=True, throw_kind=None)
    monkeypatch.setattr(DB, '_read', lambda job: (read.append(job[0][0]), (job[0], [dict(row)], None, None))[1])
    con.close()
    for _ in range(2): DB.backfill(p, whiffs_only=True, sets=['S5', 'S2', 'S1'])   # again: the same rows
    con = store.connect(p, readonly=True)
    assert read == ['S1', 'S2', 'S5'] * 2
    assert con.execute('SELECT set_key, COUNT(*) FROM whiff_windows GROUP BY 1').fetchall() == [('S1', 1), ('S2', 1), ('S5', 1)]
    assert con.execute("SELECT DISTINCT set_key FROM set_stats WHERE metric = 'whiff_chances' ORDER BY 1").fetchall() == [('S1',), ('S2',), ('S5',)]
    con.close()


def test_a_long_list_of_sets_reaches_the_frozen_run(tmp_path, monkeypatch):
    """The sets of seven characters are 59,000 characters of keys; Windows refuses a command line past 32,767."""
    monkeypatch.setattr(freeze, 'freeze', lambda dest: (os.makedirs(os.path.join(dest, 'code')), dict(version='v', code_files=1, linked=0, copied_data=[], fingerprint='f'))[1])
    monkeypatch.setattr(freeze, 'release', lambda dest: 0)
    (tmp_path / 'run' ).mkdir()
    job = tmp_path / 'made_up_job.py'; job.write_text('def f(sets): return dict(exit_code=len(sets) % 251)')
    monkeypatch.setenv('PYTHONPATH', str(tmp_path))
    keys = ['%09d_%09d' % (i, i) for i in range(3000)]
    assert freeze.rerun(str(tmp_path / 'run'), 'made_up_job', 'f', dict(sets=keys), 'x', log=lambda m: None) == 3000 % 251
