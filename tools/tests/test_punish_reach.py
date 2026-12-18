"""The punish reach rule (T-104 R1 / R6, shog 2026-12-17; shotokan/punish.py) on a synthetic frame_data entry:
'yes' within the 90th percentile + 0.1, 'no' past the midpoint of p90 and max + REACH_SLACK (0.3), unknown between;
reach_vs_move first (5+ contacts), else reach (3+), else the library routes' max_dist. And is_starter rejects raw names."""
import pytest

import shared_core_analyze as A
from shotokan import punish as P

CHAR = 'TestChar'   # not a real character: its frame data exists only in this test
P90, MAX = 1.2, 1.6  # reach_vs_move [p90, max, contacts] for 5MP; midpoint 1.4


@pytest.fixture
def fd(monkeypatch):
    data = {'reach_vs_move': {'5MP': [P90, MAX, 6], '2MK': [1.0, 1.3, 4]},   # 2MK: under REACH_VM_MIN contacts
            'reach': {'2MK': [1.1, 1.5, 9], '5HK': [2.0, 2.2, 2]}}            # 5HK: under REACH_ALL_MIN contacts
    monkeypatch.setitem(A._FD, A._norm(CHAR), data)
    return data


def test_reach_source_order(fd):
    assert P.reach_source(CHAR, '5MP') == (P90, MAX, 6, 'reach_vs_move')
    assert P.reach_source(CHAR, '2MK') == (1.1, 1.5, 9, 'reach')       # too few reach_vs_move contacts: every contact
    assert P.reach_source(CHAR, '5HK') is None                         # too few contacts anywhere
    assert P.reach_source(CHAR, 'Hadoken') is None


def test_reach_confirmed_and_midpoint(fd):
    assert P.reach(CHAR, '5MP', []) == pytest.approx((P90, (P90 + MAX) / 2))
    # a starter with no frame-data reach takes its routes' farthest max_dist as both; library routes never extend a known one
    routes = [{'starter': '5HK', 'max_dist': 1.9}, {'starter': '5HK', 'max_dist': 2.1}, {'starter': '5MP', 'max_dist': 3.0}]
    assert P.reach(CHAR, '5HK', routes) == (2.1, 2.1)
    assert P.reach(CHAR, '5MP', routes) == pytest.approx((P90, 1.4))
    assert P.reach(CHAR, 'Hadoken', routes) == (None, None)


@pytest.mark.parametrize('case, want', [
    ('conf', 'yes'),               # within p90 + 0.1
    ('conf+', 'unknown'),          # just past it
    ('far', 'unknown'),            # at midpoint + slack: not yet out of reach
    ('far+', 'no'),                # past it
    ('close', 'yes'),
])
def test_reaches_thresholds(fd, case, want):
    conf, far = P.reach(CHAR, '5MP', [])
    assert P.REACH_SLACK == 0.3 and far == pytest.approx(1.4)
    d = {'conf': conf + 0.1, 'conf+': conf + 0.1 + 1e-6, 'far': far + P.REACH_SLACK, 'far+': far + P.REACH_SLACK + 1e-6,
         'close': 0.5}[case]
    # startup 4, advantage 6: frames 3..5 after the window start count; the closest distance there decides
    dist = [9.0, 9.0, 9.0, d + 0.5, d, d + 0.2]
    assert P.reaches(dist, 4, 6, conf, far) == want


def test_reaches_frame_window_and_airborne(fd):
    conf, far = P.reach(CHAR, '5MP', [])
    assert P.reaches([1.0, 3.0, 3.0, 3.0], 2, 4, conf, far) == 'no'        # the close frame 0 is before startup - 1
    assert P.reaches([3.0, 3.0], 2, 5, conf, far) == 'no'                  # past the list: the last distance seen
    assert P.reaches([None, None, None], 1, 3, conf, far) == 'unknown'     # attacker airborne on every frame that counts
    assert P.reaches([1.0], 1, 1, None, None) == 'unknown'                 # no reach known
    assert P.reaches([], 1, 1, conf, far) == 'unknown'


@pytest.mark.parametrize('name', ['ASSAULT_ROLE', 'BAS_STD_CRH', '5220_DRD_ML_ST', '623K_START_OD', '_237', '_330',
                                  'j.HK', 'Drive Rush > 5HP', 'Drive Impact', 'Throw', 'Hooligan > Fatal Leg', '', None])
def test_is_starter_rejects(name):
    assert not P.is_starter(name)


@pytest.mark.parametrize('name', ['2MK', '5MP', 'Spiral Arrow (OD)', 'Shoryuken (H)', '4HP'])
def test_is_starter_accepts(name):
    assert P.is_starter(name)
