"""T-290 (2026-12-29): which uses of a special read (OD).

1. The second button of an OD comes a frame late: the special shows one frame of its plain id, then the OD id, which pays the
   Drive. The plain id got the vote for it, so every other use of the plain move in that game read (OD) too.
2. The opposite: E. Honda's OD Sumo Smash and OD Oicho Throw and M. Bison's OD Shadow Rise have ids of their own under the plain
   move's name, and those names are none of the styles the Drive drain is checked on, so they never read (OD).
Synthetic captures and made-up values only (ADR 0006); the cases marked "as before" pin what must not change.
"""
import pytest

import shared_core_analyze as A
from test_move_names_t219 import IDLE, _map, capture, labels, run

REST = (IDLE, 14)
LATE = [(1101, 1, 0x100), (1102, 12, 0x180)]     # one frame of the plain id, then the OD one; the Drive goes on the frame after
PLAIN = [(1101, 14, 0x100)]


def veil(tmp_path, monkeypatch, second=('SPA_22P', 'od', None, 20)):
    _map(tmp_path, monkeypatch, 'Ingrid', {1101: ('SPA_22P', 'shared', None, 40), 1102: second})
    return {1101: 'SPA_22P', 1102: 'SPA_22P'}


@pytest.mark.parametrize('first', ['late', 'plain'])
def test_the_plain_use_in_the_same_game_is_plain(tmp_path, monkeypatch, first):
    names = veil(tmp_path, monkeypatch)
    od_at, plain_at = (14, 41) if first == 'late' else (42, 14)
    script = [REST, *LATE, REST, *PLAIN, REST] if first == 'late' else [REST, *PLAIN, REST, *LATE, REST]
    got = labels(capture('Ingrid', names, script, drive={od_at + 2: 40000}))
    assert set(got[od_at:od_at + 13]) == {'Sun Veil (OD)'}           # one OD use, its first frame included
    assert set(got[plain_at:plain_at + 14]) == {'Sun Veil'}


def test_it_counts_as_one_od_use_and_one_plain_one(tmp_path, monkeypatch):
    names = veil(tmp_path, monkeypatch)
    got = run(tmp_path, capture('Ingrid', names, [REST, *LATE, REST, *PLAIN, REST], drive={16: 40000}))['usage']
    assert {k: v for k, v in got.items() if 'Sun Veil' in k} == {'Sun Veil (OD)': 1, 'Sun Veil': 1}


def test_an_od_whose_first_part_is_short_is_od(tmp_path, monkeypatch):   # as before: the Drive goes with the OD id's own first frames
    _map(tmp_path, monkeypatch, 'Ingrid', {1101: ('SPA_22P', 'od', None, 40), 1102: ('SPA_22P', 'od', None, 20)})
    got = labels(capture('Ingrid', {1101: 'SPA_22P', 1102: 'SPA_22P'}, [REST, *LATE, REST], drive={15: 40000}))
    assert set(got[14:27]) == {'Sun Veil (OD)'}


def test_without_a_vote_on_the_second_id_the_use_is_still_od(tmp_path, monkeypatch):   # as before: a new move the id map doesn't know yet
    names = veil(tmp_path, monkeypatch, second=('SPA_22P', 'unknown', None, 1))
    got = labels(capture('Ingrid', names, [REST, *LATE, REST], drive={16: 40000}))
    assert set(got[14:27]) == {'Sun Veil (OD)'}


HONDA = {900: 'S_Headbutt_L', 911: 'S_Headbutt_Ex', 948: 'Hyakkan_START', 949: 'Hyakkan_START', 956: 'Hyakkan_END', 957: 'Hyakkan_END',
         993: 'OICHO_Throw_NGS', 998: 'OICHO_Throw_NGS'}
BISON = {910: 'HEADPRESS_START', 913: 'HEADPRESS_AIR', 919: 'SPA_HEADPRESS_K_RE', 943: 'HEADPRESS_START', 944: 'HEADPRESS_AIR', 948: 'SPA_HEADPRESS_K'}


@pytest.mark.parametrize('char, names, plain, od, label', [
    ('E Honda', HONDA, [(948, 20), (956, 8)], [(949, 20), (957, 8)], 'Sumo Smash'),
    ('E Honda', HONDA, [(993, 28)], [(998, 28)], 'Oicho Throw (whiff)'),
    ('M Bison', BISON, [(910, 7), (913, 21)], [(943, 7), (944, 21)], 'Shadow Rise'),
])
def test_an_od_with_the_plain_moves_name(char, names, plain, od, label):
    state = lambda parts: [(i, n, 0, 'SPECIAL') for i, n in parts]
    got = labels(capture(char, names, [REST, *state(od), REST, *state(plain), REST], drive={15: 40000}))
    assert set(got[14:42]) == {f'{label} (OD)'} and set(got[56:84]) == {label}


@pytest.mark.parametrize('first, second, label', [(900, 911, 'Sumo Headbutt (OD)'), (948, 949, 'Sumo Smash (OD)'), (993, 998, 'Oicho Throw (whiff) (OD)')])
def test_hondas_late_second_button_is_one_od_use(tmp_path, first, second, label):
    cap = lambda drive: capture('E Honda', HONDA, [REST, (first, 1, 0x40, 'SPECIAL'), (second, 20, 0x60, 'SPECIAL'), REST], drive=drive)
    assert set(labels(cap({16: 40000}))[14:35]) == {label}
    fam = label.split(' (')[0]
    assert {k: v for k, v in run(tmp_path, cap({16: 40000}))['usage'].items() if fam in k} == {label: 1}


def test_a_special_that_runs_into_another_is_two():   # as before: the headbutt stayed longer than a late button
    got = labels(capture('E Honda', HONDA, [REST, (900, 12, 0x40, 'SPECIAL'), (911, 20, 0x60, 'SPECIAL'), REST], drive={27: 40000}))
    assert set(got[14:26]) == {'Sumo Headbutt (L)'} and set(got[26:46]) == {'Sumo Headbutt (OD)'}


def test_a_late_od_head_press_out_of_shadow_rise_is_od_from_its_first_frame(tmp_path, monkeypatch):   # as before: a follow-up with its own cost
    _map(tmp_path, monkeypatch, 'M Bison', {919: ('SPA_HEADPRESS_K_RE', 'shared', None, 80), 948: ('SPA_HEADPRESS_K', 'od', None, 80)})
    script = [REST, (910, 7, 0, 'SPECIAL'), (913, 21, 0, 'SPECIAL'), (919, 1, 0x100, 'SPECIAL'), (948, 20, 0x300, 'SPECIAL'), REST]
    got = labels(capture('M Bison', BISON, script, drive={44: 40000}))
    assert set(got[14:42]) == {'Shadow Rise'} and set(got[42:63]) == {'Head Press (OD)'}
