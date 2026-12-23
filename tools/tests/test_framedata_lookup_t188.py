"""T-188: the analyzer reads its frame values through framedata.lookup: measured > Capcom > wiki (the T-186 Q3 order).

Pinned here:
  - lookup itself: the order, few / varies measured values skipped, the wiki read from the analyzer's own character file
    (fd) and through the aliases, Capcom's Modern-only rows never answering and a Classic row's Modern part never read;
  - each analyzer seam that read the wiki directly before: shared_core_analyze.block_adv, shared_core_turns.startup /
    active_frames / poke_class, shared_core_whiffs.best_button, punish.startup, spots.jab_startup,
    combo_efficiency.link_need, and the analyzer end to end (pokes' startup from the fixture capture);
  - the ships guard: the block-punish check words keep the shape the web repo's publish scrub strips (T-179), whatever
    the source of the reference value.
Each seam test would have failed on the old code (it returned the wiki's value). Synthetic data only: 'TestChar' is not a
real character, the fixture capture's players are made up, and every number below is made up."""
import json, os, re

import pytest

import shared_core_analyze as A
import shared_core_turns as T
import shared_core_whiffs as W
import combo_efficiency as CE
from shotokan import framedata as FD

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
REF_ENV = 'SHOTOKAN_FRAME_REF'   # FD.REF_ENV


def clear():
    getattr(FD, 'clear_cache', lambda: None)()


def wiki(character='TestChar'):
    """A character file in the local layout (the wiki's tables and our own fields), made-up values."""
    return {
        'character': character,
        'block_adv': {'5LP': -1, '5MP': -2, '5MK': -2, '2HP': -9, '236PP': -6},
        'aliases': {'Test Fireball': '236?P'},
        'frames': {'5LP': [4, 2, 7], '5MP': [6, 3, 12], '5MK': [9, 3, 20], '5HP': [10, 3, 18], 'LPLK': [5, 3, 23]},
        'hit': {'5LP': [4, 4, False, 'Chn Sp SA'], '5MP': [6, 5, False, 'Sp SA']},
        'reach': {'5LP': [1.0, 1.2, 40], '5MP': [1.5, 1.8, 30], '5MK': [1.7, 2.0, 20], '5HP': [1.6, 1.9, 20]},
    }


def measured_entry(label, inp, **fields):
    f = {}
    for k, v in fields.items():
        if isinstance(v, dict): f[k] = v
        else: f[k] = {'value': v}
    return {'label': label, 'input': inp, 'kind': 'normal', 'id': 100 + len(inp), 'starts': 40, 'fields': f}


def capcom_move(name, inp, **vals):
    m = {'section': 'Normal Moves', 'name': name, 'input': inp, 'strength': None, 'od': False, 'startup': None,
         'active': None, 'recovery': None, 'hit_adv': None, 'hit_kd': False, 'block_adv': None, 'block_kd': False,
         'damage': None, 'guard': 'mid', 'guard_hits': 'mid', 'projectile': False, 'jump': False,
         'raw': {'input_raw': inp}}
    m.update(vals)
    return m


@pytest.fixture
def ref(tmp_path, monkeypatch):
    """A SHOTOKAN_FRAME_REF folder: move_frames.json (our measured values) and capcom\\<char>.json, for TestChar and the
    fixture capture's Ryu; caches cleared before and after."""
    d = tmp_path / 'frame_ref'; (d / 'capcom').mkdir(parents=True)
    mf = {'characters': {
        'TestChar': {'20990101': [
            measured_entry('Stand MP', '5MP', startup=3, active=2, block_adv=1),
            measured_entry('Stand LP', '5LP', hit_adv=6),
            measured_entry('Crouch LK', '2LK', startup=3),
            measured_entry('Stand HP', '5HP', startup={'value': 7, 'few': True}, block_adv={'value': 0, 'varies': True}),
        ]},
        'Ryu': {'20990101': [measured_entry('Stand MP', '5MP', startup=7)]},
    }}
    (d / 'move_frames.json').write_text(json.dumps(mf), encoding='utf-8')
    cc = {'character': 'TestChar', 'slug': 'testchar', 'moves': [
        capcom_move('Stand MP', '5MP', startup=8, block_adv=-4),                     # measured wins over these
        capcom_move('Stand MK', '5MK', startup=8, active=4, block_adv=-12),          # no measured value: Capcom's
        capcom_move('Stand HP', '5HP', startup=11, block_adv=-5),                    # measured few / varies: Capcom's
        capcom_move('Stand HK', '5HK', startup=12, block_adv=-3, modern={'input_raw': 'Heavy', 'diff': {'startup': '2'}}),
    ], 'modern_only': [
        {'section': 'Unique Attacks', 'name': 'Test Assist', 'input_raw': 'Assist + Heavy', 'raw': {'startup': '1', 'block': '+9'}},
    ]}
    (d / 'capcom' / 'testchar.json').write_text(json.dumps(cc), encoding='utf-8')
    monkeypatch.setenv(REF_ENV, str(d))
    monkeypatch.setitem(A._FD, A._norm('TestChar'), wiki())
    clear()
    yield d
    clear()


# ---------------------------------------------------------------- lookup

def test_lookup_order_measured_then_capcom_then_wiki(ref):
    fd = wiki()
    assert FD.lookup('TestChar', '5MP', 'startup', fd=fd) == (3, 'measured')
    assert FD.lookup('TestChar', '5MK', 'block_adv', fd=fd) == (-12, 'capcom')
    assert FD.lookup('TestChar', '2HP', 'block_adv', fd=fd) == (-9, 'wiki')
    assert FD.lookup('TestChar', '5LP', 'startup', fd=fd) == (4, 'wiki')
    assert FD.lookup('TestChar', 'Nothing', 'startup', fd=fd) == (None, None)


def test_few_or_varies_measured_values_do_not_count(ref):
    assert FD.lookup('TestChar', '5HP', 'startup', fd=wiki()) == (11, 'capcom')
    assert FD.lookup('TestChar', '5HP', 'block_adv', fd=wiki()) == (-5, 'capcom')


def test_wiki_read_from_the_analyzers_file_and_through_aliases(ref):
    # the old lookup read only frame_data\<char>.json by the label itself: no fd, no aliases
    assert FD.lookup('TestChar', 'Test Fireball (OD)', 'block_adv', fd=wiki()) == (-6, 'wiki')
    assert FD.wiki_key(wiki(), 'Test Fireball (L)') == '236LP' and FD.wiki_key(wiki(), 'Test Fireball') is None
    assert FD.fd_value({'frames': {'5LP': [5, 2, 7]}}, '5LP', 'startup') == 5   # no 'character': fd's wiki values only


def test_capcom_modern_rows_never_replace_classic_values(ref):
    assert FD.lookup('TestChar', '5HK', 'startup', fd=wiki()) == (12, 'capcom')   # the row's Modern diff (2) isn't read
    assert FD.lookup('TestChar', 'Test Assist', 'startup', fd=wiki()) == (None, None)   # a Modern-only row never answers
    assert FD.lookup('TestChar', 'Test Assist', 'block_adv', fd=wiki()) == (None, None)


# ---------------------------------------------------------------- the analyzer's seams

def test_block_adv_uses_the_lookup_order(ref):
    assert A.block_adv('TestChar', '5MP') == 1          # measured (wiki -2)
    assert A.block_adv('TestChar', '5MK') == -12        # Capcom (wiki -2)
    assert A.block_adv('TestChar', '2HP') == -9         # the wiki's
    assert A.block_adv('TestChar', 'Test Fireball (OD)') == -6


def test_turns_startup_active_and_poke_rule(ref):
    fd = A.frame_data('TestChar')
    assert T.startup(fd, '5MP') == 3 and T.active_frames(fd, '5MP') == 2     # measured (wiki 6 / 3)
    assert T.startup(fd, '5MK') == 8 and T.active_frames(fd, '5MK') == 4     # Capcom (wiki 9 / 3)
    assert T.startup(fd, '5LP') == 4 and T.startup(fd, 'Throw') == 5
    assert T.press_frames(fd, '5MP', 'TestChar', 105) == (3, 2)
    assert T.poke_class(fd, '5MK') == 'other'   # Capcom's -12 is past UNSAFE_POKE; the wiki's -2 made it a poke


def test_whiff_punish_button_uses_the_lookup_startup(ref):
    fd = A.frame_data('TestChar')
    assert W.startup_of(fd, '5MP') == 3
    assert W.best_button(fd, 1.0, 20) == ('5MP', 3)     # measured 5MP (3f) beats 5LP (4f); the wiki said 5LP
    assert [b for _, b in W.buttons(fd)][:2] == ['5MP', '5LP'] and 'LPLK' not in [b for _, b in W.buttons(fd)]


def test_punish_starter_startup(ref):
    from shotokan import punish
    assert punish.startup('TestChar', '5MP') == (3, 'measured')
    assert punish.startup('TestChar', '5MK') == (8, 'capcom')
    assert punish.startup('TestChar', '5LP') == (4, 'wiki')


def test_jab_startup_uses_the_lookup(ref, tmp_path, monkeypatch):
    from shotokan import reversal, spots
    d = tmp_path / 'fd'; d.mkdir()
    (d / 'testchar.json').write_text(json.dumps(wiki()), encoding='utf-8')
    monkeypatch.setattr(reversal, 'FRAME_DATA', str(d))
    spots.jab_startup.cache_clear()
    try:
        assert spots.jab_startup('TestChar') == 3   # measured 2LK; the wiki's fastest light was 5LP (4)
    finally:
        spots.jab_startup.cache_clear()


def test_link_need_uses_measured_hit_advantage(ref, monkeypatch):
    monkeypatch.setitem(CE._HIT, 'testchar', wiki()['hit'])
    assert CE.link_need('TestChar', '5LP > 5MP') == 'natural'   # measured 5LP +6 vs 5MP 3f; wiki +4 vs 6f needed a CH


def test_analyzer_end_to_end_reads_measured_startup(ref, monkeypatch):
    # the fixture capture: Ryu's 5MP pokes; the wiki's 5MP startup is 6, our measured value 7
    monkeypatch.setitem(A._FD, A._norm('Ryu'), wiki('Ryu'))
    r = A.analyze(os.path.join(FIXTURES, 'drive_lens.json'), 1, 'P1-Test')
    assert r['pokes'] and {p['startup'] for p in r['pokes'] if p['move'] == '5MP'} == {7}


def test_without_a_reference_folder_the_wiki_values_stay(tmp_path, monkeypatch):
    monkeypatch.setenv(REF_ENV, str(tmp_path / 'empty'))
    monkeypatch.setitem(A._FD, A._norm('TestChar'), wiki())
    clear()
    assert A.block_adv('TestChar', '5MP') == -2 and T.startup(A.frame_data('TestChar'), '5MP') == 6
    clear()


# ---------------------------------------------------------------- ships guard (T-118 / T-179)

SCRUB = re.compile(r"^(?:(.*?) \(wiki [+-]?\d+\)|wiki [+-]?\d+)$")   # the web repo's publish.py _WIKI_NOTE


@pytest.mark.parametrize('ref_adv, adv', [(-12, -11), (-12, -2), (-2, -12), (-6, None), (None, -8), (None, None)])
def test_punish_check_words_stay_scrubbable(ref_adv, adv):
    note = A.punish_check(ref_adv, adv)
    if ref_adv is None:
        assert note == 'unverified'
    else:
        assert SCRUB.match(note), note   # publish strips the number; any other number makes validate() refuse the snapshot
        assert not re.search(r'\d', SCRUB.match(note).group(1) or '')


def test_capcom_and_wiki_fields_still_do_not_ship():
    assert not FD.ships('capcom/testchar.json') and not FD.ships('capcom\\testchar.json')
    assert {'block_adv', 'frames', 'hit'}.isdisjoint(FD.public(wiki()))
