"""Blanka's 5HP and 6HP by move id (T-305, 2026-12-30).

The game's own move list calls his 5HP ATK_4HP (ids 604, 605) and his 6HP, Wild Nail, ATK_5HP (644, 645). A blocked 6HP was judged with
5HP's block advantage and a blocked 5HP found none, and combos named the wrong button. 'ATK_5HP' is one button in the raw list and the
other in the corrected one, so the swap goes by id: done by name, or twice, it would turn the 5HP into the 6HP.
Synthetic captures and made-up values only (ADR 0006).
"""
import copy, gzip, json, os

import pytest

import shared_core_analyze as A
import shared_core_whiffs as W
from shotokan import drill as D, movelabels as MV, moveframes as MF
from test_move_names_t219 import HP, IDLE, capture, labels, run

RIGHT = 0x8   # P1 is on the left: forward
RAW = {604: 'ATK_4HP', 605: 'ATK_4HP', 644: 'ATK_5HP', 645: 'ATK_5HP', 642: 'ATK_4MK', 643: 'ATK_4MK', 646: 'ATK_3HP'}
WANT = {604: '5HP', 605: '5HP', 644: '6HP', 645: '6HP', 642: '4MK', 643: '4MK', 646: '3HP'}
FRAME_DATA = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frame_data')


def both(**kw):
    """A 5HP (604, on into 605), then a 6HP (644, 645)."""
    return capture('Blanka', RAW, [(IDLE, 20), (604, 17, HP), (605, 16), (IDLE, 20), (644, 18, HP | RIGHT), (645, 30), (IDLE, 60)], **kw)


def names_of(nm):
    return {i: A.pretty(nm['%04d' % i], 'Blanka') for i in RAW}


# ---------------------------------------------------------------- the names

def test_each_id_has_the_button_that_was_pressed(tmp_path):
    assert set(labels(both())[20:53]) == {'5HP'} and set(labels(both())[73:121]) == {'6HP'}
    assert run(tmp_path, both())['usage'] == {'5HP': 1, '6HP': 1}   # the second id is a part of the press, not another one


def test_the_other_blanka_buttons_stay(tmp_path):
    nm = {'%04d' % i: n for i, n in RAW.items()}
    assert names_of(MV.rename('Blanka', nm)) == WANT


@pytest.mark.parametrize('patch', [None, '0', '20261013', '20261217'])
def test_renaming_again_changes_nothing(patch):
    """One button never becomes the other, however often the names are swapped."""
    nm = {'%04d' % i: n for i, n in RAW.items()}
    for _ in range(3):
        MV.rename('Blanka', nm, patch)
        assert names_of(nm) == WANT


def test_labelling_a_capture_twice_changes_nothing():
    cap = both()
    once = labels(cap); names = copy.deepcopy(cap['move_names'])
    assert labels(cap) == once and cap['move_names'] == names


def test_another_characters_button_with_the_same_id_stays():
    for char in ('Cammy', 'Mai', 'Zangief'):
        assert MV.name_of(char, 604, 'ATK_4HP') == 'ATK_4HP' and MV.name_of(char, 644, 'ATK_5HP') == 'ATK_5HP'


# ---------------------------------------------------------------- rows stored before the fix

def test_measured_rows_from_before_and_after_the_fix_add_up_by_id(tiny_db):
    """move_obs keeps the raw name a set was analyzed with: sets from before the fix say ATK_4HP / ATK_5HP for the ids that say
    ATK_5HP / ATK_6HP now. Rolled up by id, no 5HP lands with the 6HPs."""
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test')")
    for key, five, six in (('OLD', 'ATK_4HP', 'ATK_5HP'), ('NEW', 'ATK_5HP', 'ATK_6HP')):
        con.execute("INSERT INTO sets (set_key, played_date, patch) VALUES (?, '2026-12-20', '20261217')", (key,))
        for mid, name, frame in ((604, five, 9), (644, six, 17)):
            con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                        (key, 1, 'Blanka', mid, name, 1, 0, json.dumps({'contact': {f'block|{frame}': 1}})))
    got = MF._load_obs(con)
    assert {k[2]: dict(v['name']) for k, v in got.items()} == {604: {'ATK_5HP': 2}, 644: {'ATK_6HP': 2}}
    assert {k[2]: dict(v['obs']['contact']) for k, v in got.items()} == {604: {'block|9': 2}, 644: {'block|17': 2}}


# ---------------------------------------------------------------- what a block is judged with

FD = {'character': 'Blanka', 'block_adv': {'5HP': -2, '6HP': -14}, 'frames': {'5HP': [10, 7, 17], '6HP': [18, 4, 31]}, 'aliases': {}}


def blocked(aid, part, free_at, stun, first):
    """aid is blocked on frame `first` for `stun` frames; the attacker is free again after free_at frames of it."""
    cap = capture('Blanka', RAW, [(IDLE, 20), (aid, 18, HP | (RIGHT if aid == 644 else 0)), (part, free_at - 18), (IDLE, 80)])
    fr = cap['frames']; cap['move_names']['p2']['0170'] = 'DRD_CM'
    for j in range(first, first + stun): fr[j]['p2'].update(act_st_name='DEF', action_id=170, action_frame=j - first, blockstun=stun - (j - first))
    return cap


@pytest.mark.parametrize('aid, part, free_at, move, adv, windows', [
    (604, 605, 33, '5HP', -2, []),                 # safe: no window. Before: '4HP', a button without a value
    (644, 645, 52, '6HP', -14, [('6HP', -14)])])   # punishable. Before: '5HP', judged with -2
def test_a_block_is_judged_with_its_own_buttons_advantage(tmp_path, monkeypatch, aid, part, free_at, move, adv, windows):
    monkeypatch.setattr(A, 'frame_data', lambda c: FD if c == 'Blanka' else {})
    first = 20 + (9 if aid == 604 else 17)
    p = tmp_path / 'b.json'; p.write_text(json.dumps(blocked(aid, part, free_at, free_at - (first - 20) + adv, first)), encoding='utf-8')
    r = A.analyze(str(p), 1, 'P1-Test')
    assert [(x['move'], x['wiki_adv']) for x in r['after_block']] == [(move, adv)]
    assert [(w['move'], w['wiki_adv']) for w in r['punish_windows']] == windows


# ---------------------------------------------------------------- the measured files

def test_a_new_box_probe_and_reach_run_use_the_names_by_id(tmp_path):
    """Both read the game's own list and would bring the old names back."""
    import box_library, whiff_reach
    got = box_library.names_by_id('Blanka', dict(RAW))
    assert {i: W.move_key(got[i]) for i in RAW} == WANT
    assert box_library.names_by_id('Blanka', got) == got
    assert box_library.names_by_id('Cammy', dict(RAW))[604] == 'ATK_4HP'
    for aid, key in ((604, '5HP'), (644, '6HP')):
        cap = capture('Blanka', RAW, [(IDLE, 20), (aid, 40, HP), (IDLE, 20)], hits=(35,))
        p = tmp_path / f'{aid}.json.gz'
        with gzip.open(p, 'wt', encoding='utf-8') as f: json.dump(cap, f)
        assert [(ch, b) for ch, b, _, _ in whiff_reach.contacts(str(p))] == [('blanka', key)]


def test_the_measured_files_name_the_buttons_as_the_captures_do():
    """Boxes are kept by id, so they show whether their names are the right ones; reach, cancels and startups are kept by button."""
    load = lambda f: json.load(open(os.path.join(FRAME_DATA, f), encoding='utf-8'))
    boxes = load('blanka_boxes.json')['moves']
    for i, want in WANT.items():
        m = boxes.get(str(i))
        if m: assert (W.move_key(m['name']), m['label']) == (want, want), i
    five, six = boxes['604'], boxes['644']
    lib = W.box_lib('Blanka')
    assert (lib['_by_input']['5HP'], lib['_by_input']['6HP']) == (five['reach_start'], six['reach_start']) and '4HP' not in lib['_by_input']
    startups = load('startup_measured.json')['startup']['Blanka']
    assert startups['5HP'][0] == five['active'][0] + 1 and startups['6HP'][0] == six['active'][0] + 1   # each file on its own: the same button
    fd = load('blanka.json')
    for table in ('reach', 'reach_vs_move', 'cancel'):
        assert '4HP' not in fd[table] and {'5HP', '6HP'} <= set(fd[table]), table
    assert fd['cancel']['5HP'][1] > fd['cancel']['6HP'][1]   # 5HP goes into specials, 6HP only into Coward Crouch


def test_the_drill_walks_back_what_a_5hp_moves_forward():
    assert D.travel('Blanka', 'normal', '5HP')[0] > 0 == D.travel('Blanka', 'normal', '6HP')[0]
