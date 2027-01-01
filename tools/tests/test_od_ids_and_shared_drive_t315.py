"""OD ids the vote map has as something else, and one owner for every bar (T-315, T-316, 2026-12-31).

T-315: Zangief's OD Siberian Express (923 / 924) started out of another special and E. Honda's follow-ups of Sumo Step (OD) (968-972) read
plain. The start is OD only when its Drive went; the plain versions have ids of their own and stay plain.
T-316: an OD move whose first hit met armor left its 2 bars on the absorbed row and the combo it started next had 0; and a drop inside two
rows' windows counted for both.
Synthetic captures and made-up values only (ADR 0006); the cases marked "as before" pin what must not change.
"""
import pytest

import shared_core_analyze as A
from test_move_names_t219 import IDLE, _map, capture
from test_paid_starts_t310 import RYU, SUPER, analyze, cap_of

KK, LP, LK = 0x180, 0x10, 0x80
SIB = {910: 'SPA_OTHER', 917: 'SPA_SIBERIA_NGS_S', 918: 'SPA_SIBERIA_NGS_L', 919: 'SPA_SIBERIA', 923: 'SPA_SIBERIA_NGS_S', 924: 'SPA_SIBERIA_NGS_L', 926: 'SPA_SIBERIA'}
STEP = {959: 'SPA_SUMOSTEP', 960: 'SPA_SUMOSTEP', 963: 'SPA_SUMOSTEP_5TC_Y4', 965: 'SPA_SUMOSTEP_2TC', 968: 'SPA_SUMOSTEP_5TC', 970: 'SPA_SUMOSTEP_5TC_TC',
        971: 'SPA_SUMOSTEP_2TC', 972: 'SPA_SUMOSTEP_2TC'}


def labels(char, names, script, hits=(), drive=()):
    """{frame index a part starts at: its label} of P1, and the labels of the hits."""
    cap = capture(char, names, script, hits=hits, drive=drive); _, nm = A.label_capture(cap)
    lab = lambda i: A.pretty(A.mname(nm, 'p1', i), char)
    out, k = {}, 0
    for aid, n, *_ in script:
        if aid != IDLE: out[k] = lab(cap['frames'][k]['p1']['action_id'])
        k += n
    return out, [lab(h['attacker_action_id']) for h in cap['hits']]


# 1. T-315
@pytest.mark.parametrize('before', [(917, 1), (910, 20)])
@pytest.mark.parametrize('start', [923, 924])
def test_an_od_siberian_express_out_of_another_special_is_od(tmp_path, monkeypatch, before, start):
    # the plain start for a frame before the second button, or another special cancelled into it
    _map(tmp_path, monkeypatch, 'Zangief', {917: ('SPA_SIBERIA_NGS_S', 'shared', None, 45), 923: (None, 'part', None, 0)})
    use, hit = labels('Zangief', SIB, [(IDLE, 100), (*before, LK), (start, 22, KK), (926, 60), (IDLE, 30)], hits=(160,), drive={101 + before[1]: 40000})
    assert use[100 + before[1]].endswith('(OD)') and use[122 + before[1]] == 'Siberian Express (OD)' and hit == ['Siberian Express (OD)']


def test_a_plain_siberian_express_stays_plain():
    for start, drive in ((917, {}), (918, {}), (917, {60: 40000})):   # the last: 2 bars spent on something else before it
        use, hit = labels('Zangief', SIB, [(IDLE, 100), (start, 60, LK), (919, 60), (IDLE, 30)], hits=(200,), drive=drive)
        assert not any('(OD)' in x for x in [*use.values(), *hit])


def test_the_od_start_needs_the_drive_to_go():
    use, _ = labels('Zangief', SIB, [(IDLE, 100), (923, 22, KK), (926, 60), (IDLE, 30)])
    assert not any('(OD)' in x for x in use.values())


def _step(tmp_path, monkeypatch):   # the map as it is: the follow-ups look like punches of a strength
    _map(tmp_path, monkeypatch, 'E Honda', {959: ('SPA_SUMOSTEP', 'shared', None, 300), 960: ('SPA_SUMOSTEP', 'od', None, 60),
                                            **{i: ('SPA_SUMOSTEP', 'pure', 'L', 100) for i in (963, 965, 968, 970, 971, 972)}})


@pytest.mark.parametrize('first, second', [(968, 970), (971, 972)])
def test_what_comes_out_of_an_od_sumo_step_is_od(tmp_path, monkeypatch, first, second):
    _step(tmp_path, monkeypatch)
    use, hit = labels('E Honda', STEP, [(IDLE, 100), (960, 12, KK), (first, 20, LP), (second, 40), (IDLE, 30)], hits=(120, 140), drive={101: 40000})
    assert all(x.endswith('(OD)') for x in [*use.values(), *hit])


def test_what_comes_out_of_a_plain_sumo_step_stays_plain(tmp_path, monkeypatch):
    _step(tmp_path, monkeypatch)
    for first in (963, 965):
        use, hit = labels('E Honda', STEP, [(IDLE, 100), (959, 12, LK), (first, 40, LP), (IDLE, 30)], hits=(120,))
        assert not any('(OD)' in x for x in [*use.values(), *hit])


def test_a_plain_sumo_step_after_an_od_one_stays_plain(tmp_path, monkeypatch):
    _step(tmp_path, monkeypatch)
    use, _ = labels('E Honda', STEP, [(IDLE, 100), (960, 12, KK), (968, 30, LP), (IDLE, 20), (959, 12, LK), (963, 40, LP), (IDLE, 30)], drive={101: 40000})
    assert ['(OD)' in x for x in use.values()] == [True, True, False, False]


# 2. T-316
def absorb(cap, n):
    """Hit n of the capture on the other player's armor: no damage, and they go on with their move."""
    k = sorted(h['frame'] - 1 for h in cap['hits'])[n]; cap['hits'][n]['attacker_combo_damage'] = 0
    for f in cap['frames'][k:k + 18]: f['p2'].update(act_st_name='SPECIAL', action_id=IDLE, hitstun=0)
    return cap


def cost(rows): return [(r['hit_kind'] == 'armor', r['drive_spent'], r['super_spent']) for r in rows]


@pytest.mark.parametrize('first', [110, 130])   # the drop inside the absorbed hit's 20 frames, or before them
def test_an_od_move_that_met_armor_is_paid_by_the_combo_it_starts(tmp_path, first):
    cap = absorb(cap_of(RYU, [(IDLE, 100), (906, 90, 0x30), (IDLE, 90)], [[first], [first + 25]], drive={102: 40000}), 0)
    rows, res = analyze(tmp_path, cap)
    assert cost(rows) == [(True, 0.0, 0.0), (False, 2.0, 0.0)] and res['drive_total_bars'] == 2.0


def test_an_od_move_that_met_armor_and_started_nothing_keeps_its_cost(tmp_path):
    # as before; the 5LP long after it isn't charged
    cap = absorb(cap_of(RYU, [(IDLE, 100), (906, 45, 0x30), (IDLE, 90), (600, 20), (IDLE, 60)], [[115], [240]], drive={102: 40000}), 0)
    rows, _ = analyze(tmp_path, cap)
    assert cost(rows) == [(True, 2.0, 0.0), (False, 0.0, 0.0)]


def test_a_super_that_met_armor_is_paid_by_the_combo_it_starts(tmp_path):
    cap = absorb(cap_of(RYU, [(IDLE, 100), (1210, 60, 0, SUPER), (1211, 90, 0, SUPER), (IDLE, 60)], [[165], [190]], sup={100: 20000}), 0)
    rows, res = analyze(tmp_path, cap)
    assert cost(rows) == [(True, 0.0, 0.0), (False, 0.0, 1.0)] and res['super_bars'] == 1.0


def test_an_od_move_that_hits_twice_apart_is_paid_once(tmp_path):
    # both hits within 20 frames of the drop
    cap = cap_of(RYU, [(IDLE, 100), (906, 60, 0x30), (IDLE, 60)], [[108], [118]], drive={102: 40000})
    for h in cap['hits']: h['attacker_combo_count'] = 1
    for f in cap['frames'][112:118]: f['p2'].update(act_st_name='FOOTWORK', action_id=IDLE, hitstun=0)
    rows, res = analyze(tmp_path, cap)
    assert [r['drive_spent'] for r in rows] == [2.0, 0.0] and res['drive_total_bars'] == 2.0


@pytest.mark.parametrize('char, names, parts', [('E Honda', {900: 'S_Headbutt_Ex'}, (900,)), ('E Honda', {949: 'Hyakkan_START', 957: 'Hyakkan_END'}, (949, 957)),
                                                ('M Bison', {943: 'HEADPRESS_START', 944: 'HEADPRESS_AIR'}, (943, 944))])
def test_an_od_special_without_the_usual_name_is_paid_for_too(tmp_path, char, names, parts):
    cap = cap_of(names, [(IDLE, 100), *[(p, 60 // len(parts), KK) for p in parts], (IDLE, 60)], [[145]], char=char, drive={101: 40000})
    rows, res = analyze(tmp_path, cap)
    assert rows[0]['starter'].endswith('(OD)') and rows[0]['drive_spent'] == res['drive_total_bars'] == 2.0


def row(first, last=None, end=None, absorbed=False, paid=None, grab=None):
    return dict(a='p1', absorbed=absorbed, first=first, last=last or first, end=end or first + 30, paid=paid or {}, grab=grab)


def frames(drive, n=300, **more):
    d, out = 60000, []
    for k in range(n): d = drive.get(k, d); out.append(dict(round=0, p1=dict(drive=d, super=0, burnout=False, **more)))
    return out


def test_a_bar_has_one_owner():
    share = lambda fr, *rows: [x['drive'] for x in A.share_spending(fr, rows)]
    fr = frames({100: 30000})
    assert share(fr, row(90, 110), row(115)) == [30000, 0]                         # spent between a combo's hits: that combo's
    assert share(fr, row(90), row(115)) == [30000, 0]                              # in two windows: the first one's
    assert share(fr, row(90), row(115, paid=dict(drive={100: 30000}))) == [0, 30000]   # it started the second one
    assert share(fr, row(90), row(150, grab=(99, {100: 30000}))) == [0, 30000]     # the same for a grab
    assert share(fr, row(90, absorbed=True, end=150), row(115)) == [0, 30000]      # an absorbed hit gives way
    assert share(fr, row(90, absorbed=True, end=150), row(200)) == [30000, 0]
    # a hit cancelled into an OD move that is absorbed and starts nothing: the hit has the bars, as when the OD move is blocked (shog, 2026-12-31)
    assert share(fr, row(90), row(115, absorbed=True, end=150, paid=dict(drive={100: 30000}))) == [30000, 0]
    assert share(fr, row(150), row(200)) == [0, 0]                                 # before every window: nobody's
