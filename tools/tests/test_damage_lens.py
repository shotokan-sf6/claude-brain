"""The damage lens (T-87, shog 2026-12-17): a hit on a victim in a Drive Rush (or Drive Impact) reads 'Drive Rush / Impact
checked'; a hit on a Drive Reversal does not (a baited reversal is whiff / unsafe move punished).

The seam: the lens is decided inside shared_core_analyze.analyze() (the hit loop), with no function of its own, so the test
runs the whole analyzer on the hand-built capture fixtures\\drive_lens.json (four hits, see fixtures\\synthetic_capture.py).
A lens function taking (victim state, victim move, the move before, ...) is the seam T-90 / C9 should cut; then this test
can call it directly and the fixture can shrink."""
import importlib.util, json, os

import pytest

import shared_core_analyze as A
from shotokan import metrics as M

DR_DI = 'Drive Rush / Impact checked'
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')


@pytest.fixture(scope='module')
def rows():
    r = A.analyze(os.path.join(FIXTURES, 'drive_lens.json'), 1, 'P1-Test')
    return {x['frame']: x for x in r['rows']}


def test_fixture_matches_its_builder():
    spec = importlib.util.spec_from_file_location('synthetic_capture', os.path.join(FIXTURES, 'synthetic_capture.py'))
    sc = importlib.util.module_from_spec(spec); spec.loader.exec_module(sc)
    assert json.load(open(sc.PATH, encoding='utf-8')) == json.loads(json.dumps(sc.build()))


def test_four_hits(rows):
    assert sorted(rows) == [30, 80, 130, 180]
    assert all(x['attacker'] == 'P1-Test' and x['starter'] == '5MP' and x['damage'] == 600 for x in rows.values())


def test_hit_on_drive_rush_is_checked(rows):
    # regression (T-87): the victim is in hitstun on the hit frame, so only the move before it says Drive Rush
    assert rows[30]['victim_move'] == 'Drive Rush'
    assert rows[30]['lens'] == DR_DI


def test_hit_on_drive_impact_is_checked(rows):
    assert rows[80]['victim_move'] == 'Drive Impact'
    assert rows[80]['lens'] == DR_DI


@pytest.mark.parametrize('frame', [130, 180])   # 130: the victim still shows ATK_CTA_4 on the hit frame; 180: in hitstun
def test_hit_on_drive_reversal_is_not(rows, frame):
    assert rows[frame]['victim_move'] == 'Drive Reversal'
    assert rows[frame]['lens'] != DR_DI
    assert rows[frame]['lens'] == 'Counter-hit at mid range'   # no blockstring before it in the fixture: neutral counter hit


def test_lenses_are_registry_lenses(rows):
    assert {x['lens'] for x in rows.values()} <= set(M.LENSES)
