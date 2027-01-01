"""T-313 (2026-12-31): hit confirm windows and the hit confirm numbers (shotokan/confirm.py, ingest step 'confirm').

Every test fails on the code before it: the module, its tables, the step and the metric kind 'gap' did not exist. They pin the two
window formulas and how they are counted, which of measured and calculated is used, what can't be confirmed (under 15f, a 2MK), a button our own
numbers don't cover staying without a window, what commits, what is left out (punishes, chained contacts, a normal pressed after a plus
button), every link of a button that has one of 15f or more counting, the press window (link leniency + the input buffer), the DP-type moves that commit without an advantage of our own, the 25 + 25 floor and cancels without a gap,
that what the player did next never decides whether a contact counts (buttons that hit twice only counted when cancelled on the first hit), that a 2MK ends no light
string, buttons whose advantage isn't published, move ids without a row, and a reading cache that outlives a build, and that nothing reaches the publish copy. Synthetic moves and players only.
"""
import json, os

import pytest

from shotokan import confirm as CO
from shotokan import metrics as M


def _f(v, few=False): return dict(value=v, n=100, few=few)


def _row(i, inp, name, kind='normal', starts=1000, **f):
    return dict(id=i, name=name, label=name, input=inp, kind=kind, starts=starts, fields={k: _f(v) for k, v in f.items()})


# 5MP links: 10 hitstop, 6 startup, 4 active, 22 total, +6 on hit -> 23 hitstun
MOVES = [
    _row(1, '5MP', 'ATK_5MP', startup=6, active=4, total=22, hit_adv=6, block_adv=-1, hitstop_hit=10),
    _row(2, '5LP', 'ATK_5LP', startup=4, active=3, total=14, hit_adv=4, block_adv=-2, hitstop_hit=8),
    _row(3, '2HP', 'ATK_2HP', startup=9, active=4, total=30, hit_adv=1, block_adv=-8, hitstop_hit=12),
    _row(4, '5HP', 'ATK_5HP', startup=8, active=5, total=30, hit_adv=2, block_adv=-3, hitstop_hit=11),
    _row(5, '2MK', 'ATK_2MK', startup=8, active=4, total=27, hit_adv=-1, block_adv=-6, hitstop_hit=11),
    _row(6, '4HP', 'ATK_4HP', startup=6, active=4, total=24, hit_adv=7, block_adv=3, hitstop_hit=12),
    _row(7, '6HP', 'ATK_6HP', startup=6, total=24, hit_adv=1, block_adv=-3, hitstop_hit=12),          # active frames never measured
    _row(8, '2LP', 'ATK_2LP', startup=5, active=2, total=14, hit_adv=4, block_adv=-1, hitstop_hit=8),
    _row(50, '236LP', 'SPA_SAFE', 'special', block_adv=-3), _row(51, '236HP', 'SPA_LAUNCH', 'special', block_adv=-14),
    _row(52, None, 'SPA_UNKNOWN', 'special'), _row(53, '5HP~5HK', 'ATK_TC', 'normal', block_adv=-10), _row(60, '236236P', 'SA1', 'super', block_adv=-20)]
ROW = {r['id']: r for r in MOVES}


@pytest.fixture
def ref(tmp_path, monkeypatch):
    d = tmp_path / 'ref'; d.mkdir()
    (d / 'move_frames.json').write_text(json.dumps(dict(characters={'Testa': {'1': MOVES}})), encoding='utf-8')
    monkeypatch.setenv('SHOTOKAN_FRAME_REF', str(d))
    CO._index.cache_clear(); CO._export.cache_clear(); CO._boxes.cache_clear(); CO._load.cache_clear()
    return d


def _players(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S1', '1')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char, patch) VALUES ('S1', 'R1', 1, 1, 2, 'Testa', 'Testb', '1')")


def _obs(con, mid, **o):
    con.execute("INSERT INTO confirm_obs VALUES ('S1', 1, 'Testa', ?, ?)", (mid, json.dumps(o)))


@pytest.fixture
def built(tiny_db, ref):
    con, _ = tiny_db; _players(con)
    _obs(con, 1, **{'a|ran': 500, 'l|2|5|1': 40, 'l|3|1|1': 30, 'l|1|6|1': 4})        # links into 5LP; 2HP is too slow for +6; 5MP seen too rarely
    _obs(con, 4, **{'a|ran': 500, 'c|special|11|7|10': 90, 'c|special|11|7|14': 20, 'c|super|11|7|15': 1, 'c|special|11|7|15': 1, 'c|special|11|7|19': 1,
                    'c|drive rush|11|7|18': 30, 'c|special|11|9|20': 50})             # the odd 19 and one 15 -> 15 is the latest with 2 at it or after it -> 16f; a rush and a later active frame don't count
    _obs(con, 3, **{'a|ran': 500, 'c|special|12|8|13': 30})                             # 30 seen: the formula
    _obs(con, 5, **{'a|ran': 500, 'c|special|11|7|10': 50})
    _obs(con, 6, **{'a|ran': 500, 'l|2|6|1': 40})
    _obs(con, 7, **{'a|ran': 500, 'c|special|12|5|9': 60})
    _obs(con, 8, **{'a|ran': 500, 'c|special|8|4|6': 60})
    _obs(con, 2, **{'a|ran': 100, 'a|again': 60, 'c|special|8|3|6': 60})                # hits again in 60%: multi-hit
    return con, CO.build(con), ref


def test_a_cancels_window_is_measured_from_100_and_else_the_formula(built):
    _, doc, _ = built; w = doc['characters']['Testa']
    c = w['5HP']['cancel']
    assert (c['measured'], c['formula'], c['n']) == (16, 17, 113)              # what was seen, and the formula beside it
    assert (c['window'], c['source']) == (17, 'calculated') and '1f shorter' in c['basis']   # 1-2f short: a late cancel nobody made
    assert w['2HP']['cancel']['measured'] is None and w['2HP']['cancel']['basis'] == 'under 100 cancels seen'
    assert (w['2HP']['cancel']['window'], w['2HP']['cancel']['source']) == (12 + 4 + 1, 'calculated')
    assert w['5HP']['cancel']['confirmable'] == w['2HP']['cancel']['confirmable'] == 1


@pytest.mark.parametrize('measured, formula, want', [
    (15, 15, (15, 'measured')), (14, 15, (15, 'calculated')), (14, 16, (16, 'calculated')),   # 1-2f under the formula: the formula
    (15, 18, (15, 'measured')), (15, 20, (15, 'measured')),                                   # 3f or more: the button closes early
    (16, 15, (16, 'measured')), (21, 15, (21, 'measured')),                                   # over it: those cancels were seen
    (None, 17, (17, 'calculated')), (16, None, (16, 'measured')), (None, None, (None, None))])
def test_measured_or_calculated(measured, formula, want):
    w, source, basis = CO.choose(measured, formula)
    assert (w, source) == want and bool(basis) == (w is not None)


def test_what_cannot_be_confirmed(built):
    _, doc, _ = built; w = doc['characters']['Testa']
    assert w['2LP']['cancel']['window'] == 11 and w['2LP']['cancel']['why'] == 'under 15f' and not w['2LP']['cancel']['confirmable']
    assert w['2MK']['cancel']['window'] == 16 and not w['2MK']['cancel']['confirmable'] and '2MK' in w['2MK']['cancel']['why']   # stays listed, marked


def test_no_window_is_made_up(built):
    """A button our captures and boxes don't cover says so: never a number from elsewhere."""
    _, doc, _ = built; w = doc['characters']['Testa']
    assert w['6HP']['cancel']['window'] is None and w['6HP']['cancel']['missing'] == 'active frames'
    assert w['5LP']['cancel']['window'] is None and w['5LP']['cancel']['missing'] == 'multi-hit'


def test_the_box_library_fills_the_active_frames(built):
    con, _, ref = built
    hit = lambda *fr: {str(k): dict(hit=[[0, 0, 1, 1]]) for k in fr}
    (ref / 'testa_boxes.json').write_text(json.dumps(dict(moves={'7': dict(per_frame={**hit(5, 6, 7), '8': dict(hit=[])})})), encoding='utf-8')
    CO._boxes.cache_clear()
    assert CO.build(con)['characters']['Testa']['6HP']['cancel']['window'] == 12 + 3 + 1
    (ref / 'testa_boxes.json').write_text(json.dumps(dict(moves={'7': dict(per_frame=hit(5, 6, 9))})), encoding='utf-8')   # off and on again: two hits
    CO._boxes.cache_clear()
    assert CO.build(con)['characters']['Testa']['6HP']['cancel']['window'] is None


def test_link_windows(built):
    """observation = hitstop + hitstun - next startup, confirm = minus the button's recovery, leniency = advantage - startup + 1."""
    _, doc, _ = built
    (e,) = doc['characters']['Testa']['5MP']['links']
    assert (e['to'], e['observation'], e['window'], e['leniency']) == ('5LP', 10 + 23 - 4, 10 + 23 - 4 - 13, 3)
    assert CO.INPUT_BUFFER == 4 and e['press_window'] == 3 + 4   # the buffer opens the early side only: window and observation stay as they are
    assert built[0].execute("SELECT press_window FROM confirm_windows WHERE button = '5MP' AND kind = 'link'").fetchone() == (7,)
    assert not built[0].execute("SELECT COUNT(*) FROM confirm_windows WHERE kind = 'cancel' AND press_window IS NOT NULL").fetchone()[0]   # not measured for cancels
    assert '7f to press' in CO.windows_text('Testa', built[1])


def test_the_table_and_the_file_say_the_same(built):
    con, doc, ref = built
    rows = {(b, k, f): (w, o, c) for b, k, f, w, o, c in con.execute('SELECT button, kind, follow_up, confirm_window, observation_window, confirmable FROM confirm_windows')}
    assert rows[('5MP', 'link', '5LP')] == (16, 29, 1) and rows[('5HP', 'cancel', '')] == (17, 17, 1) and rows[('6HP', 'cancel', '')] == (None, None, 0)
    assert con.execute("SELECT source, measured_window, formula_window, basis FROM confirm_windows WHERE button = '5HP' AND kind = 'cancel'").fetchone() == (
        'calculated', 16, 17, doc['characters']['Testa']['5HP']['cancel']['basis'])
    assert json.loads((ref / 'confirm_windows.json').read_text(encoding='utf-8')) == doc
    CO.build(con); assert con.execute('SELECT COUNT(*) FROM confirm_windows').fetchone()[0] == len(rows)   # again: no doubles


@pytest.mark.parametrize('kind, mid, want', [('super', None, True), ('special', 50, False), ('special', 51, True), ('special', 52, None), ('target combo', 53, True),
                                             ('drive rush', None, False), ('normal', 2, False), ('drive impact', None, False)])
def test_what_commits(kind, mid, want):
    assert CO.commits(kind, ROW.get(mid)) is want


def test_the_yes_or_no_without_a_published_advantage(built):
    """Fireballs have no advantage in the export, and one that disagrees with a reference is kept back: neither is 'safe' by default.
    The kept-back number is never written out."""
    con, _, ref = built
    con.execute("INSERT INTO move_frames (patch, char, move_id, field, value) VALUES ('1', 'Testa', 52, 'block_adv', -40)")
    MOVES.append(_row(54, '236MP', 'SPA_BALL', 'special')); MOVES.append(_row(55, '214MP', 'SPA_BALL2', 'special'))
    try:
        (ref / 'move_frames.json').write_text(json.dumps(dict(characters={'Testa': {'1': MOVES}})), encoding='utf-8')
        CO._index.cache_clear(); CO._export.cache_clear()
        for i, (mid, name) in enumerate([(54, 'SPA_BALL')] * 10 + [(55, 'SPA_BALL2')] * 9):
            con.execute("INSERT INTO confirm_chances (set_key, replay_id, player_id, char, kind, round, round_timer, hit, cancel, next_id, next_kind) VALUES ('S1', 'R1', 1, 'Testa', 'button', 1, ?, 0, 1, ?, 'special')", (99 - 5 * i, mid))
            for t, adv in ((99 - 5 * i - 1, -7), (99 - 5 * i - 4, 9)):   # the exit right after; the next one is another block's
                con.execute("INSERT INTO after_block (set_key, replay_id, round, round_timer, defender_id, attacker_id, move, measured_adv) VALUES ('S1', 'R1', 1, ?, 2, 1, ?, ?)", (t, name, adv))
        doc = CO.build(con); s = CO.settled('Testa', '1', doc)
        assert s['52'] == dict(commits=1, by='not published') and s['50'] == dict(commits=0, by='measured', adv=-3, n=100)
        assert s['54'] == dict(commits=1, by='after a cancel', adv=-7, n=10) and '55' not in s   # 9 seen: too few to say
        assert CO.commits('special', dict(id=54), s) and '-40' not in (ref / 'confirm_windows.json').read_text(encoding='utf-8')
    finally:
        del MOVES[-2:]


def test_a_dp_type_move_commits_without_an_advantage(built, monkeypatch):
    con, _, _ = built
    monkeypatch.setattr(CO, 'DP', {'Testa': {52: 'SPA_UNKNOWN', 50: 'SPA_SAFE', 51: 'Another Move'}})
    s = CO.settle(con)['Testa']['1']
    assert s['52'] == dict(commits=1, by='DP list')
    assert s['50']['commits'] == 0 and s['50']['by'] == 'measured'   # an advantage of our own goes first
    assert not CO.is_dp('Testa', ROW[51])                            # the id is another move now (ids move between patches)
    monkeypatch.setattr(CO, 'DP', {})
    assert '52' not in CO.settle(con)['Testa']['1']                  # any other unknown: not committing


def test_the_dp_list_is_by_move_id():
    assert CO.DP and all(isinstance(i, int) and name for ids in CO.DP.values() for i, name in ids.items())
    assert not any(x in name for ids in CO.DP.values() for name in ids.values() for x in ('Hooligan', 'Sinister', 'Sprint'))


# ---- a capture
def _capture(contacts, next_frames=12):
    """p1 (Testa) throws one button after another: (start frame, id, 'hit' / 'block', stun, next id, k) - the next action k frames after contact."""
    names = {'%04d' % r['id']: r['name'] for r in MOVES} | {'0900': 'BAS_STD_Loop'}
    side = dict(act_st_name='FOOTWORK', action_frame=0, action_id=900, blockstun=0, burnout=False, drive=60000, hitstun=0, hitstop=0, posY=0.0, input=0, margin_frame=0)
    N = max(c[0] for c in contacts) + 90
    fr = [dict(i=1000 + i, round=0, round_timer=99 - i // 60, p1=dict(side), p2=dict(side)) for i in range(N)]
    for start, mid, res, stun, nxt, k in contacts:
        r = ROW[mid]; v = {x: y['value'] for x, y in r['fields'].items()}; hs = v['hitstop_hit']; c = start + v['startup'] - 1
        for i in range(start, c + (k if nxt else hs + v['total'] - v['startup'] + 1)):
            af = i - start if i <= c else v['startup'] - 1 + max(0, i - c - hs)
            fr[i]['p1'].update(act_st_name='ATCK', action_id=mid, action_frame=af, margin_frame=v['total'], hitstop=max(0, hs - (i - c)) if i >= c else 0, input=0x10 if i == start else 0)
        for i in range(c, min(N, c + hs + stun)):
            fr[i]['p2'].update({'hitstun' if res == 'hit' else 'blockstun': stun - max(0, i - c - hs), 'hitstop': max(1, hs - (i - c)) if i <= c + hs else 0})
        if nxt and not any(x[0] == c + k for x in contacts):
            for i in range(c + k, c + k + next_frames):
                fr[i]['p1'].update(act_st_name='SUPER' if nxt == 60 else 'SPECIAL' if ROW[nxt]['kind'] == 'special' else 'ATCK', action_id=nxt, action_frame=i - c - k, margin_frame=30, input=0x10 if i == c + k else 0)
    return dict(frames=fr, info={}, move_names={'p1': names, 'p2': {'0900': 'BAS_STD_Loop'}})


def _facts(*contacts):
    return CO.facts_from_capture('x', loaded=(_capture(contacts), {'p1': 'Testa', 'p2': 'Testb'}, None), patch='1')


def test_contacts_of_a_capture(ref):
    f = _facts((20, 4, 'hit', 23, 51, 14), (120, 4, 'block', 20, None, 0))
    a, b = CO._rows(f['p1'])
    assert (a['button'], a['hitstop'], a['rel'], a['hit'], a['next_id'], a['next_kind'], a['k'], a['press']) == ('5HP', 11, 7, 1, 51, 'special', 14, 14) and f['p2'] == []
    assert a['frame'] == 1000 + 27 and CO.cancelled(a) and a['free'] == 11 + 30 - 7
    assert not b['hit'] and b['next_kind'] is None and not CO.cancelled(b)
    o = CO.observations(f['p1'])[4]
    assert o['c|special|11|7|14'] == 1 and o['a|ran'] == 1 and not o['a|again']   # the cancelled one could not have hit again


LINK = (20, 1, 'hit', 23, 2, 10 + 17)   # 5MP let go 26 frames after contact, 5LP on the next


def test_a_link(ref):
    f = _facts(LINK, (20 + 5 + 27, 2, 'hit', 14, None, 0))
    a, = [c for c in CO.chances(f['p1']) if c['button'] == '5MP']
    assert (a['pressed'], a['linked'], a['next_button'], a['cancel']) == (1, 1, '5LP', 0)
    assert [c['button'] for c in CO.chances(f['p1'])] == ['5MP']   # the linked 5LP is no chance of its own
    assert any(k.startswith('l|2|') and k.endswith('|1') for k in CO.observations(f['p1'])[1])


def test_light_strings(ref):
    """Two lights, the second cancelled; the opponent still in stun from the first."""
    s = lambda res: _facts((20, 2, res, 30, 2, 12), (20 + 3 + 12, 2, res, 20, 51, 9))
    for res in ('hit', 'block'):
        c, = [x for x in CO.chances(s(res)['p1']) if x['kind'] == 'lights']
        assert (c['lights'], c['hit'], c['next_id'], c['cancel']) == (2, int(res == 'hit'), 51, 1)
    longer = _facts((20, 2, 'hit', 30, 2, 12), (20 + 3 + 12, 2, 'hit', 30, 4, 12), (20 + 6 + 24, 4, 'hit', 20, 51, 14))
    c, = [x for x in CO.chances(longer['p1']) if x['kind'] == 'lights']
    assert (c['lights'], c['button'], c['next_id']) == (2, '5HP', 51)   # judged at the string's last contact
    mixed = _facts((20, 2, 'block', 30, 2, 12), (20 + 3 + 12, 2, 'hit', 20, 51, 9))
    assert not [x for x in CO.chances(mixed['p1']) if x['kind'] == 'lights']   # blocked, then hit


def test_a_second_hit_is_the_same_use(ref):
    """The button's second hit, 14 frames after the first: one chance, read at the last hit, whether it was cancelled or not."""
    for nxt, k in ((None, 0), (51, 14 + 13)):
        cap = _capture([(20, 4, 'block', 60, nxt, k or 0)]); c = 20 + 7
        for i in range(c + 14, c + 14 + 11): cap['frames'][i]['p1']['hitstop'] = 11 - (i - c - 14)
        for i in range(c + 14, c + 14 + 11): cap['frames'][i]['p2']['hitstop'] = 11 - (i - c - 14)
        for i in range(c + 14, c + 48): cap['frames'][i]['p2']['blockstun'] = 20
        f = CO.facts_from_capture('x', loaded=(cap, {'p1': 'Testa', 'p2': 'Testb'}, None), patch='1')
        assert [x['again'] for x in CO._rows(f['p1'])] == [1, 0]
        got = CO.chances(f['p1']); assert [(x['kind'], x['frame'], x['cancel']) for x in got] == [('button', 1000 + c, int(nxt is not None))]
        o = CO.observations(f['p1'])[4]; assert (o['a|ran'], o['a|again']) == (1, 1)


def test_a_button_cut_short_stays(ref):
    """The opponent hits p1 out of the button 25 frames after contact: p1 hadn't cancelled, so the contact is there."""
    cap = _capture([(20, 4, 'block', 5, None, 0)])
    for i in range(27 + 25, 27 + 45): cap['frames'][i]['p1'].update(action_id=900, act_st_name='DAMAGE', action_frame=0, hitstun=20)
    read = lambda c: CO._rows(CO.facts_from_capture('x', loaded=(c, {'p1': 'Testa', 'p2': 'Testb'}, None), patch='1')['p1'])
    a, = read(cap)
    assert (a['next_kind'], a['next_id'], a['k']) == (CO.CUT, None, 25) and not CO.cancelled(a)
    assert not CO.observations([tuple(a[k] for k in CO.FIELDS)])[4]['a|ran']   # it could not hit again
    late = _capture([(20, 4, 'block', 5, None, 0)])   # the animation goes on after the first free frame (34): hit at 40, free and doing nothing
    for i in range(27 + 34, 27 + 40): late['frames'][i]['p1'].update({k: v for k, v in late['frames'][27 + 33]['p1'].items()}, action_frame=30 + i - 27 - 34)
    for i in range(27 + 40, 27 + 60): late['frames'][i]['p1'].update(action_id=900, act_st_name='DAMAGE', action_frame=0, hitstun=20)
    b, = read(late)
    assert (b['next_kind'], b['next_id'], b['k'], b['free']) == (None, None, 40, 34)


def test_an_id_without_a_row_is_its_move(ref):
    """Fireballs go on under a second id after a frame or two (Mai 900 -> 901): the move is the one with the row."""
    cap = _capture([(20, 4, 'hit', 23, 51, 14)]); cap['move_names']['p1'] |= {'0070': 'SPA_LAUNCH', '0071': 'SPA_PART'}
    for i in range(27 + 15, 27 + 26): cap['frames'][i]['p1']['action_id'] = 70
    read = lambda c: CO._rows(CO.facts_from_capture('x', loaded=(c, {'p1': 'Testa', 'p2': 'Testb'}, None), patch='1')['p1'])[0]['next_id']
    assert read(cap) == 51
    ix = {51: dict(id=51, kind='special', name='SPA_LAUNCH', parts=[70, 71]), 52: dict(id=52, kind='special', name='SPA_OTHER', parts=[70])}
    assert CO.sibling(ix, 70, 'SPA_LAUNCH') == (51, ix[51]) and CO.sibling(ix, 51, 'SPA_LAUNCH')[0] == 51
    assert CO.sibling(ix, 71, 'SPA_PART') == (71, None)                                   # another name: not certain
    assert CO.sibling(ix | {53: dict(ix[51], id=53)}, 70, 'SPA_LAUNCH') == (70, None)      # two moves claim it: not certain


# ---- what the player did next never decides whether a contact counts
def _x(frame, mid, button, hit, **k):
    d = dict(frame=frame, round=0, timer=90, root=mid, button=button, hitstop=11, rel=7, hit=hit, stun=20, chained=0, air=0, again=0, next_id=None, next_kind=None, next_button=None,
             k=34, free=34, press=None, drive=60000, burnout=0)
    d.update(k); return tuple(d[f] for f in CO.FIELDS)


NEXT = dict(nothing={}, special=dict(next_id=51, next_kind='special', k=14), safe=dict(next_id=50, next_kind='special', k=14), super=dict(next_id=60, next_kind='super', k=14),
            rush=dict(next_id=500, next_kind='drive rush', k=14), late=dict(next_id=51, next_kind='special', k=36), throw=dict(next_id=715, next_kind='throw', k=36), other=dict(next_id=9, next_kind='other', k=40),
            link=dict(next_id=2, next_kind='normal', next_button='5LP', k=34), short_link=dict(next_id=3, next_kind='normal', next_button='2HP', k=34),
            late_normal=dict(next_id=2, next_kind='normal', next_button='5LP', k=60), interrupted=dict(next_kind=CO.CUT, k=30))


@pytest.mark.parametrize('hit', (0, 1))
@pytest.mark.parametrize('what', sorted(NEXT))
def test_the_next_action_never_drops_a_chance(built, what, hit):
    """One contact, everything the player can do after it: always one chance of the same kinds."""
    doc = json.loads(json.dumps(built[1])); ls = doc['characters']['Testa']['5MP']['links']; ls.append(dict(ls[0], to='2HP', window=12, confirmable=0))
    n = lambda *xs: {k for k, v in CO.count(CO.chances(list(xs)), 'Testa', '1', doc).items() if k.endswith('_n') and v == 1}
    s = 'hit' if hit else 'blk'; after = NEXT[what]
    assert n(_x(1000, 4, '5HP', hit, **after)) == {f'hc_cancel_{s}_n', f'hc_drc_{s}_n'}
    assert n(_x(1000, 4, '5HP', hit, again=1, k=48, free=45), _x(1014, 4, '5HP', hit, chained=1, rel=10, **after)) == {f'hc_cancel_{s}_n', f'hc_drc_{s}_n'}   # hit twice
    if what != 'interrupted': assert n(_x(1000, 1, '5MP', hit, **after)) == {f'hc_link_{s}_n'}   # cut short: the link's time never came
    first = _x(1000, 2, '5LP', hit, next_id=2, next_kind='normal', next_button='5LP', k=20)
    assert f'hc_light_{s}_n' in n(first, _x(1023, 2, '5LP', hit, chained=1, **after))


def test_cut_short_before_the_window_ends_is_no_choice(built):
    n = lambda k: CO.count(CO.chances([_x(1000, 4, '5HP', 0, next_kind=CO.CUT, k=k)]), 'Testa', '1', built[1])['hc_cancel_blk_n']
    assert (n(16), n(17)) == (0, 1)   # 5HP: 17f


def test_a_2mk_at_the_end_of_a_light_string_is_not_judged():
    light = lambda f, **k: _x(f, 2, '5LP', 1, next_id=2, next_kind='normal', next_button='5LP', k=20, free=18, **k)
    c, = [x for x in CO.chances([light(1000), light(1023, chained=1), _x(1046, 5, '2MK', 1, chained=1, next_id=51, next_kind='special', k=14)]) if x['kind'] == 'lights']
    assert (c['lights'], c['button'], c['frame'], c['cancel']) == (2, '5LP', 1023, 0)
    alone, = CO.chances([_x(1000, 5, '2MK', 0)]); assert (alone['kind'], alone['button']) == ('button', '2MK')   # a 2MK by itself: its own contact, no string
    assert [x['kind'] for x in CO.chances([light(1000), _x(1023, 5, '2MK', 1, chained=1)])] == ['button']   # one light and a 2MK: no light string


def test_a_button_that_hits_twice_is_left_out(built):
    """By the uses that ran on: 40 cancelled on the first hit don't hide that the others hit twice."""
    con = built[0]; con.execute('DELETE FROM confirm_obs WHERE move_id = 4')
    _obs(con, 4, **{'a|ran': 60, 'a|again': 20, 'c|special|11|7|10': 118, 'c|special|11|7|14': 2})
    doc = CO.build(con); w = doc['characters']['Testa']['5HP']
    assert w['multi_hit'] and w['cancel']['window'] == 15 and w['cancel']['formula'] is None and '5HP' not in CO.judged('Testa', doc)[0]
    assert all(not v for v in CO.count([_c('5HP', 0), _c('5HP', 0, **_go(51)), _c('5HP', 1, **_go(None, 'drive rush'))], 'Testa', '1', doc).values())   # cancelled or not
    con.execute('DELETE FROM confirm_obs WHERE move_id = 4'); _obs(con, 4, **{'a|ran': 60, 'a|again': 3, 'c|special|11|7|10': 118, 'c|special|11|7|14': 2})
    assert not CO.build(con)['characters']['Testa']['5HP']['multi_hit']


def test_ids_a_patch_moved_count_for_the_move_they_were(built, monkeypatch):
    from shotokan import movelabels as MV
    con = built[0]; monkeypatch.setitem(MV.MOVED, 'Testa', ('1', (4, 'ATK_5HP'), {4: 3, 1: 2}))   # {new id: old id}: on patch 1 the old 3 became 4 and the old 2 became 1
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S0', '0'), ('SM', 'mixed')"); con.execute('DELETE FROM confirm_obs')
    ob = lambda k, **o: con.execute("INSERT INTO confirm_obs VALUES (?, 1, 'Testa', 3, ?)", (k, json.dumps(o)))
    ob('S0', **{'a|ran': 7, 'l|2|5|1': 6}); ob('S1', **{'a|ran': 2}); ob('SM', **{'a|ran': 100})
    now, ever = CO._pool(con, '1', 'Testa')
    assert dict(ever[4]) == {'a|ran': 7, 'l|1|5|1': 6} and dict(ever[3]) == dict(now[3]) == {'a|ran': 2}


def test_plus_on_block_from_our_other_numbers(built, monkeypatch):
    """No published advantage: the unpublished one, else the typical one seen, for the yes or no only; neither: not judged."""
    con, _, ref = built; moves = json.loads(json.dumps(MOVES)); del moves[0]['fields']['block_adv']
    (ref / 'move_frames.json').write_text(json.dumps(dict(characters={'Testa': {'1': moves}})), encoding='utf-8'); CO._index.cache_clear(); CO._export.cache_clear()
    five = lambda: (lambda d: (d['characters']['Testa']['5MP']['plus'], d['characters']['Testa']['5MP']['plus_by'], '5MP' in CO.judged('Testa', d)[1], d))(CO.build(con))
    assert five()[:3] == (None, None, False)
    con.executemany("INSERT INTO after_block (set_key, replay_id, round, round_timer, attacker_id, defender_id, move, measured_adv) VALUES ('S1', 'R1', 1, 90, 1, 2, '5MP', ?)", [(-7,)] * 9)
    assert five()[:3] == (None, None, False)   # under ADV_N
    con.execute("INSERT INTO after_block (set_key, replay_id, round, round_timer, attacker_id, defender_id, move, measured_adv) VALUES ('S1', 'R1', 1, 90, 1, 2, '5MP', -7)")
    assert five()[:3] == (0, 'seen', True)
    con.execute("INSERT INTO move_frames (char, patch, move_id, field, value) VALUES ('Testa', '1', 1, 'block_adv', 0.123)")
    got = five(); assert got[:3] == (1, 'not published', False) and '0.123' not in json.dumps(got[3])
    assert got[3]['characters']['Testa']['5MP']['block_adv'] is None


def test_a_build_does_not_make_the_reading_cache_old(tmp_path):
    from shotokan import turnsfill as TF
    d = tmp_path / 'frame_data'; d.mkdir(); (d / 'confirm_windows.json').write_text('1'); (d / 'move_frames.json').write_text('1')
    a = TF.code_sig(str(tmp_path)); (d / 'confirm_windows.json').write_text('2'); assert TF.code_sig(str(tmp_path)) == a
    (d / 'move_frames.json').write_text('2'); assert TF.code_sig(str(tmp_path)) != a


# ---- the counters
def _c(button, hit, **k):
    d = dict.fromkeys(CO.COLS, 0); d.update(kind='button', button=button, hit=hit, next_id=None, next_kind=None, next_button=None, press=None, drive=60000)
    d.update(k); return d


def _go(mid, kind='special', **k): return dict(cancel=1, next_id=mid, next_kind=kind, **k)


def _count(doc, *rows): return {k: v for k, v in CO.count(rows, 'Testa', '1', doc).items() if v}


def test_cancels_count_only_what_commits(built):
    doc = built[1]
    assert _count(doc, _c('5HP', 1, **_go(51)), _c('5HP', 1, **_go(50)), _c('5HP', 1), _c('5HP', 0, **_go(60, 'super')), _c('5HP', 0))\
        == dict(hc_cancel_hit_n=3, hc_cancel_hit_c=1, hc_cancel_blk_n=2, hc_cancel_blk_c=1, hc_drc_hit_n=3, hc_drc_blk_n=2)
    assert _count(doc, _c('5HP', 1, punish=1, **_go(51))) == {}                               # already known
    assert 'hc_cancel_hit_n' not in _count(doc, _c('2MK', 1, **_go(51))) and _count(doc, _c('2LP', 1, **_go(51))) == {}   # can't be confirmed
    assert _count(doc, _c('5HP', 1, press=12, **_go(51)))['hc_cancel_hit_late'] == 1 and 'hc_cancel_hit_late' not in _count(doc, _c('5HP', 1, press=11, **_go(51)))


def test_links_leave_out_plus_buttons_and_count_every_follow_up(built, monkeypatch):
    doc = built[1]
    assert _count(doc, _c('5MP', 1, linked=1, pressed=1, next_button='5LP'), _c('5MP', 1), _c('5MP', 0, pressed=1, next_button='5LP'), _c('5MP', 0))\
        == dict(hc_link_hit_n=2, hc_link_hit_c=1, hc_link_blk_n=2, hc_link_blk_c=1)
    assert doc['characters']['Testa']['4HP']['links'] and _count(doc, _c('4HP', 0, pressed=1, next_button='5LP')) == {}   # +3 on block: pressure
    short = json.loads(json.dumps(doc)); ls = short['characters']['Testa']['5MP']['links']; ls.append(dict(ls[0], to='2HP', window=12, confirmable=0))
    assert _count(short, _c('5MP', 1, linked=1, pressed=1, next_button='2HP'), _c('5MP', 0, pressed=1, next_button='2HP'))\
        == dict(hc_link_hit_n=1, hc_link_hit_c=1, hc_link_blk_n=1, hc_link_blk_c=1)   # the 15f picks the button; a link under it is a yes too, on hit and on block (shog, 2026-12-31)
    for e in short['characters']['Testa']['5MP']['links']: e['confirmable'] = 0
    assert _count(short, _c('5MP', 1, linked=1, pressed=1, next_button='2HP')) == {}   # no link of 15f or more: the button stays out


def test_drive_rush_cancels_stay_apart(built):
    doc = built[1]; rush = lambda b, hit, **k: _c(b, hit, **_go(None, 'drive rush'), **k)
    assert _count(doc, rush('5HP', 0, drive=39999), rush('2HP', 0, drive=40000), rush('2MK', 1), rush('5HP', 1, drive=9000), rush('5HP', 1, burnout=1))\
        == dict(hc_cancel_blk_n=2, hc_cancel_hit_n=2, hc_drc_blk_n=2, hc_drc_blk_c=2, hc_drc_blk_low=1, hc_drc2mk_hit_n=1, hc_drc2mk_hit_c=1)


def test_light_strings_count_apart(built):
    assert _count(built[1], _c('2LP', 1, kind='lights', lights=2, **_go(51)), _c('2LP', 0, kind='lights', lights=3)) == dict(hc_light_hit_n=1, hc_light_hit_c=1, hc_light_blk_n=1)


def test_the_gap_needs_25_hits_and_25_blocks():
    t = dict(hc_link_hit_n=40, hc_link_hit_c=30, hc_link_blk_n=25, hc_link_blk_c=5)
    assert M.compute('confirm_link_gap', t) == pytest.approx(75 - 20) and M.compute('confirm_link_hit_pct', t) == 75
    assert M.compute('confirm_link_gap', dict(t, hc_link_blk_n=24)) is None and M.compute('confirm_link_gap', dict(t, hc_link_hit_n=24)) is None
    pooled = M.pooled([t, dict(hc_link_hit_n=60, hc_link_hit_c=0, hc_link_blk_n=75, hc_link_blk_c=5)])   # pooled, never an average of averages
    assert M.compute('confirm_link_gap', pooled) == pytest.approx(30 - 10)


def test_cancels_are_two_shares_without_a_gap():
    t = dict(hc_cancel_hit_n=40, hc_cancel_hit_c=10, hc_cancel_blk_n=25, hc_cancel_blk_c=5, hc_drc_hit_n=40, hc_drc_hit_c=10, hc_drc_blk_n=24, hc_drc_blk_c=6)
    assert not {'confirm_cancel_gap', 'confirm_drc_gap', 'confirm_drc2mk_gap'} & set(M.BY_KEY) and {'confirm_light_gap', 'confirm_link_gap'} <= set(M.BY_KEY)
    assert M.compute('confirm_cancel_hit_pct', t) == 25 and M.compute('confirm_cancel_block_pct', t) == 20
    assert M.compute('confirm_drc_hit_pct', t) is None and M.compute('confirm_drc_block_pct', t) is None   # 40 hits but 24 blocks: neither side
    assert CO.line('cancel', t) == '25% of 40 hits, 20% of 25 blocks' and 'too few' in CO.line('drc', t)


def test_store_and_recount(tiny_db, ref, built, monkeypatch):
    con = built[0]
    f = _facts((20, 4, 'hit', 23, 51, 14), (120, 4, 'hit', 23, 51, 14), (220, 4, 'block', 20, None, 0))
    con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('S1', 'R1', 1, 'Testa', 'cf_games', 1)")
    con.execute("INSERT INTO hits (set_key, replay_id, round, round_timer, attacker_id, hit_kind) VALUES ('S1', 'R1', 1, ?, 1, 'punish counter')", (99 - 27 // 60,))
    got = CO.store(con, 'S1', facts={'R1': f})
    assert got[1]['hc_cancel_hit_n'] == got[1]['hc_cancel_hit_c'] == 1 and got[1]['hc_cancel_blk_n'] == 1 and got[2]['hc_cancel_hit_n'] == 0   # the punish is out
    n = con.execute('SELECT COUNT(*) FROM confirm_chances').fetchone()[0]
    CO.store(con, 'S1', facts={'R1': f}); assert con.execute('SELECT COUNT(*) FROM confirm_chances').fetchone()[0] == n == 3   # again: no doubles
    assert dict(con.execute("SELECT metric, value FROM set_stats WHERE player_id = 1 AND metric LIKE 'hc!_%' ESCAPE '!'")) == got[1]
    con.execute("DELETE FROM game_stats WHERE metric = 'cf_games'")   # a capture that doesn't mark every punish counter: no numbers, still measured
    assert CO.store(con, 'S1', facts={'R1': f}) == {} and not con.execute('SELECT COUNT(*) FROM confirm_chances').fetchone()[0]
    assert con.execute('SELECT COUNT(*) FROM confirm_obs').fetchone()[0] and not con.execute("SELECT COUNT(*) FROM set_stats WHERE metric LIKE 'hc!_%' ESCAPE '!'").fetchone()[0]


def test_the_step_runs_after_what_it_reads():
    from shotokan import capturefacts, framedata
    from shotokan.review import ingest
    names = [s[0] for s in ingest.STEPS]
    assert names.index('confirm') < names.index('commit') and 'confirm' in capturefacts.STRICT and capturefacts.KINDS[-1] == 'driveimpact'


def test_the_shown_counters_reach_the_publish_copy(tiny_db):
    """The site shows the hit shares, block shares and gaps: all their counters stay in the publish copy. The two numbers it doesn't
    show are internal, and the counters only they use are taken out."""
    from shotokan import publishing as P
    con, db = tiny_db; _players(con)
    con.executemany("INSERT INTO set_stats (set_key, player_id, metric, value) VALUES ('S1', 1, ?, 5)", [(k,) for k in (*CO.KEYS, 'kept')]); con.commit()
    P.strip_private(db)
    assert {r[0] for r in con.execute('SELECT metric FROM set_stats')} == {'kept', *CO.KEYS} - {'hc_cancel_hit_late', 'hc_drc_blk_low'}
    mine = [m for m in M.ALL if any(k.startswith('hc_') for k in m.stored())]
    assert {m.key for m in mine if m.key in M.INTERNAL} == {'confirm_cancel_late_pct', 'confirm_drc_low_drive_pct'}
    assert {m.key for m in mine if m.kind == 'gap'} == {'confirm_light_gap', 'confirm_link_gap'}   # never a gap for cancels, never one score over all
    assert all(m.min_n == 25 and m.den2 for m in mine if m.key not in M.INTERNAL and m.kind != 'base')   # 25 hits and 25 blocks, for a share too


def test_a_base_describes_the_chances_not_the_follow_up():
    """hc_*_n counts every chance; its text used to say 'whatever came next' and then that the button was cancelled into a super."""
    for k in ('cancel', 'light', 'link', 'drc', 'drc2mk'):
        for s in ('hit', 'blk'):
            text = M.BY_KEY[f'hc_{k}_{s}_n'].meaning
            assert text.startswith('Every chance on') and not any(x in text for x in ('cancelled into', 'linked on hit', 'pressed at the same time')), (k, s)
    assert not any('Theory #' in m.meaning for m in M.ALL if m.key.startswith(('hc_', 'confirm_')))


def test_metric_defs_carry_the_second_rate(tiny_db):
    con, _ = tiny_db
    assert con.execute("SELECT kind, num, den, num2, den2, min_n, internal FROM metric_defs WHERE key = 'confirm_link_gap'").fetchone() == (
        'gap', 'hc_link_hit_c', 'hc_link_hit_n', 'hc_link_blk_c', 'hc_link_blk_n', 25, 0)


def test_no_outside_numbers():
    """Rule: FAT's, Capcom's and the wiki's frame numbers never reach a shipped file; the module only reads our own."""
    src = open(CO.__file__, encoding='utf-8').read()
    assert 'import capcom' not in src and 'wiki' not in src.split('"""', 2)[2].lower() and 'fat' not in src.split('"""', 2)[2].lower().replace('fatal', '')
