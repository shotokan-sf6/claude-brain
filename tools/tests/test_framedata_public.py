"""Frame data out of public places (T-118, shog 2026-12-17; shotokan/framedata.py, shotokan/codesync.py).

The local tools\\frame_data keeps every field the analyzer needs; the repo copies get only our own fields. Pinned here:
  - framedata.public() keeps our fields (reach, reach_vs_move, cancel, poke_class, sweep / slide marks, aliases) and drops
    the wiki's and FAT's (block_adv, frames, hit, stand, invuln, invuln_moves, the notes quoting them, any unknown key);
  - `code sync` writes the stripped character files to both repo copies (it skipped frame_data\\ before, so the repos kept
    whatever wiki copy was there) and ships our whole files (boxes, projectile speeds, measured startup, README) as is;
  - the analyzer and the steps that read frame data run on stripped files without an error (thinner, not broken).
Synthetic data only: 'TestChar' is not a real character, and every number below is made up."""
import json, os

import pytest

import shared_core_analyze as A
import shared_core_turns as T
import combo_efficiency as CE
from shotokan import framedata as FD
from shotokan import codesync as CS

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
WIKI = ('source', 'note', 'block_adv', 'frames', 'frames_note', 'hit', 'hit_note', 'stand', 'stand_note',
        'invuln', 'invuln_moves', 'invuln_note')


def full(character='TestChar'):
    """A character file in the local layout: wiki / FAT fields and our own, made-up values."""
    return {
        'character': character,
        'source': 'some wiki page, pulled 2026-01-01',
        'note': 'block_adv: wiki Block Adv by input',
        'block_adv': {'5LP': -1, '5MP': -2, '5MK': -11, '236LP': -5},
        'aliases': {'Test Fireball': '236?P'},
        'frames': {'5LP': [4, 2, 7], '5MP': [6, 3, 12], '5MK': [9, 3, 20], '2HK': [9, 3, 22], 'LPLK': [5, 3, 23]},
        'frames_note': 'frames: wiki Startup / Active / Recovery',
        'reach': {'5LP': [1.3, 1.6, 40], '5MP': [1.5, 1.9, 30], '5MK': [1.7, 2.0, 20]},
        'reach_note': 'reach: measured from the captures',
        'reach_vs_move': {'5MP': [1.6, 1.9, 9]},
        'hit': {'5LP': [4, 4, False, 'Chn Sp SA'], '5MP': [6, 5, False, 'Sp SA'], '2HK': [9, None, True, '-']},
        'hit_note': 'hit: wiki Startup / Hit Adv / Cancel',
        'stand': {'whiffs_crouch': ['5MK'], 'whiffs_crouch_partly': [], 'forces_stand': []},
        'stand_note': 'stand: wiki notes',
        'cancel': {'5MP': [100, 90], '5MK': [10, 0]},
        'cancel_note': 'cancel: measured from combo routes',
        'poke_class': {'5MK': 'poke'},
        'poke_class_note': 'poke_class: set by hand',
        'invuln': {'SA1': True, 'SA2': False, 'SA3': True, 'CA': True},
        'invuln_moves': {'623LP': {'name': 'LP Test Uppercut', 'startup': 3, 'full': [1, 5], 'reversal': True}},
        'invuln_note': 'via FAT',
        'sweep': {'2HK': {'slide': False, 'knockdown': True}},
        'sweep_note': 'sweep: hand list',
        'slide': {'3HK': {'move': '2HK', 'sweep': True}},
        'slide_note': 'slide: hand list',
    }


# ---------------------------------------------------------------- what ships

def test_public_keeps_own_fields_and_drops_wiki_and_fat():
    fd = full(); pub = FD.public(fd)
    for k in ('block_adv', 'frames', 'frames_note', 'hit', 'hit_note', 'stand', 'stand_note', 'invuln', 'invuln_moves', 'invuln_note'):
        assert k not in pub, k
    for k in ('character', 'aliases', 'reach', 'reach_note', 'reach_vs_move', 'cancel', 'cancel_note', 'poke_class',
              'poke_class_note', 'slide', 'slide_note', 'sweep_note'):
        assert pub[k] == fd[k], k
    assert pub['sweep'] == {'2HK': {'slide': False}}             # the wiki's knockdown flag is left out
    assert pub['source'] == FD.SOURCE and 'wiki' not in pub['note'].lower()   # no text quoting the wiki
    assert FD.internal_keys(pub) == []
    assert set(FD.internal_keys(fd)) == set(WIKI) | {'sweep.2HK.knockdown'}
    assert fd['block_adv'] and 'knockdown' in fd['sweep']['2HK']   # the input (the local file) is left alone


def test_unknown_field_stays_internal():
    fd = dict(full(), block_adv_extra={'5LP': -1})
    assert 'block_adv_extra' not in FD.public(fd)
    assert 'block_adv_extra' in FD.internal_keys(fd)


@pytest.mark.parametrize('name, ships_whole', [
    ('testchar_boxes.json', True), ('projectile_speeds.json', True), ('startup_measured.json', True), ('README.md', True),
    ('movement_measured.json', True),   # T-106: ours, ships whole (before: filtered as a character file, emptied)
    ('testchar.json', False)])
def test_public_text_by_file(name, ships_whole):
    text = json.dumps(full()) if name.endswith('.json') else '# notes\n'
    out = FD.public_text(name, text)
    if ships_whole:
        assert out == text
    else:
        assert json.loads(out) == FD.public(full())


def test_backups_and_other_types_do_not_ship():
    assert FD.public_text('testchar.json.bak-2026-01-01', json.dumps(full())) is None
    assert FD.public_text('tool.py', 'x = 1') is None
    assert not FD.ships('testchar.json.bak-2026-01-01') and FD.ships('testchar.json')


# ---------------------------------------------------------------- code sync

@pytest.fixture
def trees(tmp_path, monkeypatch):
    """A fake tools\\ (SRC) and two repo copies; the tools repo already holds an old wiki copy of testchar.json."""
    src, r1, r2 = tmp_path / 'tools', tmp_path / 'repo1' / 'tools', tmp_path / 'repo2' / 'tools'
    fdd = src / 'frame_data'; fdd.mkdir(parents=True)
    (fdd / 'testchar.json').write_text(json.dumps(full(), indent=1), encoding='utf-8')
    (fdd / 'testchar.json.bak-2026-01-01').write_text(json.dumps(full()), encoding='utf-8')
    (fdd / 'testchar_boxes.json').write_text(json.dumps({'character': 'TestChar', 'moves': {'5LP': {'reach': 1.2}}}), encoding='utf-8')
    (fdd / 'startup_measured.json').write_text(json.dumps({'note': 'n', 'startup': {'TestChar': {'5MP': [6, 9]}}}), encoding='utf-8')
    (fdd / 'README.md').write_text('# frame_data\n', encoding='utf-8')
    (r1 / 'frame_data').mkdir(parents=True)
    (r1 / 'frame_data' / 'testchar.json').write_text(json.dumps(full(), indent=1), encoding='utf-8')   # the wiki copy the repo has now
    monkeypatch.setattr(CS, 'SRC', str(src))
    monkeypatch.setattr(CS, 'REPOS', [str(r1), str(r2)])
    return src, r1, r2


def test_code_sync_strips_wiki_fields_from_frame_data(trees):
    src, r1, r2 = trees
    fd_rel = lambda f: os.path.join('frame_data', f)
    assert CS.frame_data_leaks()                                       # the old repo copy holds wiki fields
    ch = CS.changed()
    assert {fd_rel('testchar.json'), fd_rel('testchar_boxes.json'), fd_rel('startup_measured.json'), fd_rel('README.md')} <= set(ch)
    assert fd_rel('testchar.json.bak-2026-01-01') not in ch
    CS.sync()
    for repo in (r1, r2):
        pub = json.load(open(repo / 'frame_data' / 'testchar.json', encoding='utf-8'))
        assert pub == FD.public(full())
        assert not any(k in pub for k in ('block_adv', 'frames', 'hit', 'stand', 'invuln', 'invuln_moves'))
        assert json.load(open(repo / 'frame_data' / 'startup_measured.json', encoding='utf-8'))['startup']['TestChar']['5MP'] == [6, 9]
        assert not (repo / 'frame_data' / 'testchar.json.bak-2026-01-01').exists()
    assert CS.frame_data_leaks() == []
    assert not [f for f in CS.changed() if f.startswith('frame_data')]   # in step after the sync
    assert 'block_adv' in json.load(open(src / 'frame_data' / 'testchar.json', encoding='utf-8'))   # local copy untouched


def test_code_sync_refuses_a_named_backup(trees, capsys):
    synced = CS.sync([os.path.join('frame_data', 'testchar.json.bak-2026-01-01')])
    assert synced == [] and 'not synced' in capsys.readouterr().out


# ---------------------------------------------------------------- the analyzer and the steps on stripped files

def test_analyzer_runs_on_stripped_frame_data(monkeypatch):
    # the fixture capture's characters get stripped frame data: no block_adv, frames, hit, stand, invuln
    for ch in ('Ryu', 'Ken'):
        monkeypatch.setitem(A._FD, A._norm(ch), FD.public(full(ch)))
    r = A.analyze(os.path.join(FIXTURES, 'drive_lens.json'), 1, 'P1-Test')
    assert sorted(x['frame'] for x in r['rows']) == [30, 80, 130, 180]
    assert A.block_adv('Ryu', '5MP') is None and A.block_adv('Ryu', 'Test Fireball (L)') is None
    assert T.startup(A.frame_data('Ryu'), '5MP') is None            # pressure strings: 'unknown startup', not a crash
    assert T.poke_class(A.frame_data('Ryu'), '5MK') == 'poke'        # the hand mark still wins


@pytest.fixture
def stripped_dir(tmp_path, monkeypatch):
    """A frame_data folder with only the public copy of TestChar, every reader pointed at it, caches cleared."""
    from shotokan import invuln, punish, reversal, slides, spots, sweeps
    d = tmp_path / 'frame_data'; d.mkdir()
    (d / 'testchar.json').write_text(json.dumps(FD.public(full())), encoding='utf-8')
    (d / 'startup_measured.json').write_text(json.dumps({'startup': {'TestChar': {'5MP': [6, 9], 'Test Fireball (L)': [12, 1]}}}), encoding='utf-8')
    for mod, attr in ((reversal, 'FRAME_DATA'), (invuln, 'FRAME_DATA'), (sweeps, 'FRAME_DATA'), (slides, 'FRAME_DATA'), (CE, 'FRAME_DIR')):
        monkeypatch.setattr(mod, attr, str(d))
    monkeypatch.setattr(punish, 'STARTUP_FILE', str(d / 'startup_measured.json'))
    monkeypatch.setattr(punish, '_startup', None)
    monkeypatch.setitem(A._FD, A._norm('TestChar'), FD.public(full()))
    for k in ('testchar',):
        monkeypatch.setitem(CE._FD, k, FD.public(full())); monkeypatch.setitem(CE._HIT, k, {})
    caches = (reversal.invuln_levels, reversal._min_invincible_bars, spots.jab_startup, invuln._moves, invuln.lookup)
    for c in caches: c.cache_clear()
    sweeps._CACHE.clear(); slides._CACHE.clear()
    yield d
    for c in caches: c.cache_clear()
    sweeps._CACHE.clear(); slides._CACHE.clear()


def test_steps_tolerate_stripped_frame_data(stripped_dir):
    from shotokan import invuln, punish, reversal, slides, spots, sweeps
    assert reversal.invuln_levels('TestChar') is None                # super eligibility / insurance: uncalibrated
    assert reversal._min_invincible_bars('TestChar') is None
    assert invuln.reversal_class('TestChar', 'Test Uppercut (L)') is None   # wake-up option: unknown reversal
    assert spots.jab_startup('TestChar') == 4                         # minus-light throws: the 4-frame default
    assert punish.startup('TestChar', '5MP') == (6, 'measured')       # measured startup instead of the wiki's
    assert punish.startup('TestChar', 'Test Fireball (L)') == (None, None)   # too few combos measured
    assert CE.link_need('TestChar', '5LP > 5MP') is None              # no hit advantage: the data can't tell
    assert CE.standing_only('TestChar', '5MK > Test Fireball (L)') is False
    assert sweeps.sweeps_of('TestChar') == {'2HK': False}             # our hand marks still ship
    assert slides.is_slide('TestChar', '3HK')
