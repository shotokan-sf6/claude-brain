"""T-264: a whiffed normal is as long as its own let-go says, also when it whiffs on a second action id. Whiff-punish windows,
the count of 2MKs that weren't cancelled, the measured lengths on whiff, hit and block, and the drill's dummy. Made-up frames only."""
import json

import pytest

import behavior
import shared_core_analyze as A
import shared_core_turns as T
import shared_core_whiffs as W
from shotokan import capcom, drill, moveframes as MF

IDLE, MP = 1, 32
FD = {'W': {'frames': {'2MP': [7, 3, 14]}}, 'P': {'frames': {'5LP': [4, 2, 8]}, 'reach_vs_move': {'5LP': [2.0, 2.2, 9]}, 'reach': {'5LP': [2.0, 2.2, 9]}}}
NAMES = {'p1': {627: 'ATK_2MP', 629: 'ATK_2MP', 1: 'BAS_STD_Loop'}, 'p2': {9: 'BAS_FORWARD_START'}}


@pytest.fixture(autouse=True)
def no_boxes(monkeypatch):
    monkeypatch.setattr(W, '_BOX', {'w': None, 'p': None}); monkeypatch.setattr(W, '_LEARNED', {'fronts': {}})


def windows(parts, extra=None):
    """The rows of one p1 whiff: parts = [(action id, its first action frame, frames, margin)], p2 walking in reach."""
    s = lambda aid, af, st, x, m=None: dict(action_id=aid, action_frame=af, act_st_name=st, posX=x, margin_frame=m, hitstun=0, blockstun=0)
    acts = [(1, k, 'STAND', None) for k in range(5)] + [(a, f + j, 'ATCK', m) for a, f, n, m in parts for j in range(n)]
    acts += [(1, k, 'STAND', None) for k in range(40)]
    fr = [dict(fight_st=4, round=0, round_timer=99, p1=s(a, f, st, 0.0, m), p2=s(9, i, 'WALK', 1.5)) for i, (a, f, st, m) in enumerate(acts)]
    for i, kw in (extra or {}).items(): fr[i]['p1'].update(kw)
    return W.whiff_windows(fr, NAMES, {'p1': 'W', 'p2': 'P'}, {'p1': 'W', 'p2': 'P'}, {'p1': 'p2', 'p2': 'p1'}, lambda c: FD.get(c, {}),
                           lambda n, sd, a: n[sd].get(a, '_%d' % a), lambda n, c=None: (n or '').replace('ATK_', ''), 'R1')


def test_the_window_runs_to_the_whiffs_own_let_go():
    """23 frames on hit and block, 26 on whiff: the window was 14 ('short window', no chance), it is 17: a missed punish."""
    r, = windows([(627, 0, 10, 23), (629, 10, 16, 26)])
    assert (r['window'], r['result'], r['why'], r['chance']) == (17, 'missed', None, True)


def test_the_extra_frames_are_not_added_twice():
    """A capture whose first id already declares the whiff's length keeps it."""
    assert [r['window'] for r in windows([(627, 0, 10, 26), (629, 10, 16, 26)])] == [17]
    assert [r['window'] for r in windows([(627, 0, 26, 26)])] == [17]


def test_under_15_frames_is_never_a_missed_chance():
    r, = windows([(627, 0, 10, 20), (629, 10, 13, 23)])
    assert (r['window'], r['result'], r['why'], r['chance']) == (14, 'no chance', 'short window', False)
    r, = windows([(627, 0, 10, 20), (629, 10, 14, 24)])
    assert (r['window'], r['result']) == (15, 'missed')              # the floor itself, reached by the real length


def test_a_second_id_the_game_does_not_name_is_the_same_whiff():
    """Before, the press was dropped at the unnamed id: no row at all."""
    assert [(r['move'], r['window']) for r in windows([(627, 0, 10, 23), (659, 10, 16, 26)])] == [('2MP', 17)]


def test_the_same_button_again_has_its_own_window():
    rows = windows([(627, 0, 10, 23), (629, 10, 16, 26), (627, 0, 10, 23), (629, 10, 16, 26)])
    assert [r['window'] for r in rows] == [17, 17]


def test_a_tap_start_is_still_a_whiff_of_its_own():
    """The tap after a hold-or-tap start (Ed's 5HP) follows the start; the start itself must not be read as a part of what came before."""
    fr = lambda aid, af, **k: dict(round=0, p1=dict(action_id=aid, action_frame=af, act_st_name='ATCK', **k))
    m = lambda n, s, a: {1: 'ATK_5HP', 2: 'ATK_5HP'}[a]
    assert not W.continues(fr(1, 5, tap_start=True), fr(2, 0, tap_start=True), 'p1', None, m)


# ---------------------------------------------------------------- 2MK not cancelled

def mk2(parts):
    """behavior.uncancelled of a neutral 2MK played as parts [(action id, name, first action frame, frames, state)], then idle."""
    names = {'%04d' % IDLE: 'BAS_STD_Loop', **{'%04d' % a: n for a, n, *_ in parts}}
    acts = [(IDLE, k, 'FOOTWORK') for k in range(30)] + [(a, f + j, st) for a, _, f, n, st in parts for j in range(n)] + [(IDLE, k, 'FOOTWORK') for k in range(30)]
    side = lambda aid, af, st, x: dict(act_st_name=st, action_id=aid, action_frame=af, blockstun=0, hitstun=0, posX=x, posY=0.0, input=0)
    fr = [dict(fight_st=4, i=i, round=0, round_timer=90, p1=side(*a, -1.0), p2=side(IDLE, i, 'FOOTWORK', 1.0)) for i, a in enumerate(acts)]
    d = dict(info=dict(p1_char='C. Viper', p2_char='Ryu', p1_control=0, p2_control=0), frames=fr, hits=[], move_names={'p1': names, 'p2': {'0001': 'BAS_STD_Loop'}})
    r = behavior.uncancelled(d)['p1']
    return r['n2mk'], r['unc2mk']


def test_a_2mks_own_whiff_recovery_is_no_cancel():
    assert mk2([(615, 'ATK_2MK', 0, 11, 'ATCK'), (616, 'ATK_2MK_PART', 11, 18, 'ATCK')]) == (1, 1)   # before: (2, 1), its own second id a cancel and then another press
    assert mk2([(615, 'ATK_2MK', 0, 27, 'ATCK')]) == (1, 1)


def test_a_cancelled_2mk_still_is_one():
    rush = (700, 'ATK_CTA_RUSH', 0, 20, 'SPECIAL')
    assert mk2([(615, 'ATK_2MK', 0, 12, 'ATCK'), rush]) == (1, 0)
    assert mk2([(615, 'ATK_2MK', 0, 11, 'ATCK'), (616, 'ATK_2MK_PART', 11, 4, 'ATCK'), rush]) == (1, 0)


def test_older_behaviour_counts_are_counted_again():
    assert behavior.VERSION >= 3


# ---------------------------------------------------------------- a normal's own second id that starts over

@pytest.mark.parametrize('name, a, b, same', [('ATK_82HP', 692, 693, True), ('ATK_5HP_MAX', 608, 613, True), ('ATK_82HP', 693, 692, False), ('ATK_5LP', 600, 601, False)])
def test_the_two_restarting_normals_are_one_press(name, a, b, same):
    m = lambda n, s, i: name
    assert T.goes_on(None, 'p1', m, dict(action_id=b, action_frame=0, act_st_name='ATCK'), dict(action_id=a, action_frame=16, act_st_name='ATCK')) is same


# ---------------------------------------------------------------- measured lengths

class Cap:
    """p1 presses normals on a standing p2, every frame with what facts_from_capture reads."""
    def __init__(self, n):
        side = lambda x: dict(act_st_name='FOOTWORK', action_id=IDLE, action_frame=0, margin_frame=0, end_frame=1, drive=60000, super=0, input=0,
                              blockstun=0, hitstun=0, hitstop=0, burnout=False, posX=x, posY=0.0)
        self.fr = [dict(fight_st=4, i=k, round=0, round_timer=99, p1=side(-0.6), p2=side(0.6)) for k in range(n)]; self.k = 10

    def press(self, *parts, block=None, stop=0, parry=False):
        """parts (action id, first action frame, frames, margin, end); block: contact on that frame, `stop` frames of hitstop."""
        k0 = k = self.k; self.fr[k]['p1']['input'] = MP
        for aid, af, n, m, e in parts:
            for j in range(n):
                self.fr[k]['p1'].update(act_st_name='ATCK', action_id=aid, action_frame=af + j, margin_frame=m, end_frame=e); k += 1
                if block is not None and k - 1 == k0 + block:
                    for i in range(stop):
                        self.fr[k]['p1'].update(self.fr[k - 1]['p1'], hitstop=stop - i); self.fr[k]['p2'].update(hitstop=stop - i); k += 1
        if block is not None:
            for j in range(15): self.fr[k0 + block + j]['p2'].update(act_st_name='PARRY' if parry else 'GUARD', blockstun=15 - j)
        self.k = k + 12

    def facts(self, monkeypatch, tmp_path, names):
        monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
        nm = {'%04d' % IDLE: 'BAS_STD_Loop'}
        d = dict(info=dict(p1_char='Ryu', p2_char='Ken', p1_control=0, p2_control=0, replay_id='TESTLEN01'), frames=self.fr, hits=[], projectiles=[],
                 move_names={'p1': {**nm, **names}, 'p2': nm})
        ch, mn = A.label_capture(d)
        return MF.facts_from_capture(None, (d, ch, mn))['p1']['moves']


WHIFF, BLOCK = [(600, 0, 10, 23, 31), (601, 10, 20, 26, 33)], [(600, 0, 27, 23, 31)]
N5 = {'0600': 'ATK_5MP', '0601': 'ATK_5MP'}


def test_lengths_by_result_from_the_capture(monkeypatch, tmp_path):
    c = Cap(500)
    c.press(*WHIFF); c.press(*BLOCK, block=6, stop=9); c.press(*BLOCK, block=6, parry=True)
    c.press((600, 0, 14, 23, 31))                                    # cut short: never got to its let-go
    ob = c.facts(monkeypatch, tmp_path, N5)[600]['obs']
    assert ob['len'] == {'whiff|26': 1, 'block|23': 1}                # hitstop left out, the parried and the cut press too
    assert ob['len_id'] == {'whiff|601|10': 1}


def obs(whiff=None, block=None, hit=None, ids=None):
    n = {f'{o}|{v}': c for o, x in (('whiff', whiff), ('block', block), ('hit', hit)) for v, c in (x or {}).items()}
    return dict(start={'classic': 40}, vote={'MP': 40}, contact={'block|5': 40}, total={'block|26': 30, 'block|23': 5, 'whiff|26': 12}, run={'whiff|26': 12}, len=n, len_id=ids or {})


def test_lengths_need_ten_presses_and_90_percent():
    f = MF.measure(obs({26: 12}, {23: 11}, {23: 3}, {'whiff|601|10': 12}), kind='normal')
    assert (f['len_whiff']['value'], f['len_block']['value'], 'len_hit' in f) == (26, 23, False)   # 3 hits are too few: left out
    assert (f['whiff_id']['value'], f['whiff_id']['lo']) == (601, 10)
    # the plain totals tell the same story (the cancelled presses declared 26)
    assert (f['total']['value'], f['total_whiff']['value']) == (23, 26)
    for o in (obs({26: 9}, {23: 11}), obs({26: 12}, {23: 9}), obs({26: 12}), obs({26: 8, 27: 4}, {23: 11}), obs({26: 12}, {23: 9, 24: 2})):
        assert not set(MF.measure(o, kind='normal')) & set(MF.LEN_FIELDS)


def test_the_whiff_id_stays_internal():
    f = MF.measure(obs({26: 12}, {23: 11}, None, {'whiff|601|10': 12}), kind='normal'); MF.public_fields(f)
    assert 'len_whiff' in f and 'whiff_id' not in f


def test_lengths_are_this_patchs_own(tiny_db, tmp_path):
    """Never carried from an older patch, and no older total beside them."""
    con, _ = tiny_db; (tmp_path / 'fd').mkdir()
    def row(key, patch, mv, ob):
        con.execute('INSERT OR IGNORE INTO sets (set_key, patch) VALUES (?, ?)', (key, patch))
        con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?, 1, ?, ?, ?, 40, 0, ?)', (key, 'Testchar', mv, 'ATK_5MP', json.dumps(ob)))
    row('S-A', '20261013', 600, obs({26: 12}, {23: 11})); row('S-B', '20261217', 600, obs({24: 12}, {24: 11}))
    row('S-A', '20261013', 700, obs({26: 12}, {23: 11})); row('S-B', '20261217', 700, dict(obs(), len={}))
    new = {m['id']: m['fields'] for m in MF.build(con, folder=str(tmp_path / 'fd'), fat=None, quiet=True)['characters']['Testchar']['20261217']}
    assert (new[600]['len_whiff']['value'], new[600]['total']['value'], 'total_whiff' in new[600]) == (24, 24, False)
    assert not set(new[700]) & set(MF.LEN_FIELDS)


def test_a_carried_recovery_follows_the_lengths(tiny_db, tmp_path, monkeypatch):
    """Active frames carried from the older patch, the recovery with them: it is this patch's total that counts (Blanka 4HP read 27(22))."""
    con, _ = tiny_db; (tmp_path / 'fd').mkdir()
    for key, patch, ob in (('S-A', '20261013', obs({26: 12}, {26: 11})), ('S-B', '20261217', obs({26: 12}, {23: 11}))):
        con.execute('INSERT INTO sets (set_key, patch) VALUES (?, ?)', (key, patch))
        con.execute("INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?, 1, 'Testchar', 600, 'ATK_5MP', 40, 0, ?)", (key, json.dumps(ob)))
    real, n = MF.measure, []
    def measure(ob, *a, **k):   # the older patch alone has the active frames
        f = real(ob, *a, **k); n.append(1)
        if len(n) == 1: f['active'] = dict(value=3, n=20, agree=1.0, few=False); f['recovery'] = dict(value=26 - 6 - 3 + 1, n=20, agree=1.0, few=False)
        return f
    monkeypatch.setattr(MF, 'measure', measure)
    f = MF.build(con, folder=str(tmp_path / 'fd'), fat=None, quiet=True)['characters']['Testchar']['20261217'][0]['fields']
    assert (f['recovery']['value'], f['recovery_whiff']['value'], f['recovery']['carried']) == (15, 18, '20261013')


@pytest.mark.parametrize('ref, shown', [(26, True), (24, True), (23, True), (25, False)])
def test_a_reference_must_match_one_of_the_lengths(ref, shown, tiny_db, tmp_path, monkeypatch):
    """One reference total against 26 on whiff, 24 on hit, 23 on block. Before, 24 withheld a right total, and 25, which none
    of ours is, withheld the total but published the three lengths."""
    con, _ = tiny_db; (tmp_path / 'fd').mkdir()
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S-A', '20261013')")
    for mv, name in [(600, 'ATK_5MP')]:
        con.execute("INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES ('S-A', 1, 'Testchar', ?, ?, 40, 0, ?)",
                    (mv, name, json.dumps(obs({26: 12}, {23: 11}, {24: 10}))))
    monkeypatch.setattr(MF, '_ref', lambda ch, key, fk, fat: [('test', ref)] if fk == 'total' else [])
    if not shown: monkeypatch.setattr(MF, 'PUBLISH_AGREE', 0.0)   # the move's own check alone
    ex = MF.build(con, folder=str(tmp_path / 'fd'), fat=None, quiet=True)
    mv = next(m for m in ex['characters']['Testchar']['20261013'] if m['id'] == 600)
    names = {'total', 'total_whiff', 'len_whiff', 'len_hit', 'len_block'}
    assert names & set(mv['fields']) == (names if shown else set())
    assert (names <= set(mv['withheld'])) is not shown
    assert con.execute("SELECT value FROM move_frames WHERE move_id = 600 AND field = 'len_hit'").fetchone() == (24,)   # the internal table keeps them


@pytest.mark.parametrize('ref, shown', [(18, True), (16, True), (15, True), (17, False)])
def test_a_reference_must_match_one_of_the_recoveries(ref, shown, tiny_db, tmp_path, monkeypatch):
    """Totals 26 / 24 / 23 with startup 6 and 3 active frames: recovery 18 on whiff, 16 on hit, 15 on block. Before, 16 withheld a
    right recovery, and 17, which none of them is, still published the whiff's."""
    con, _ = tiny_db; (tmp_path / 'fd').mkdir()
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S-A', '20261013')")
    ob = obs({26: 12}, {23: 11}, {24: 10}); real = MF.measure
    con.execute("INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES ('S-A', 1, 'Testchar', 600, 'ATK_5MP', 40, 0, ?)", (json.dumps(ob),))
    def measure(ob, *a, **k):   # the meaty spread that gives the active frames is another test's
        c = lambda v: dict(value=v, n=20, agree=1.0, few=False)
        return dict(real(ob, *a, **k), active=c(3), recovery=c(15), recovery_whiff=c(18))
    monkeypatch.setattr(MF, 'measure', measure); monkeypatch.setattr(MF, '_ref', lambda ch, key, fk, fat: [('test', ref)] if fk == 'recovery' else [])
    if not shown: monkeypatch.setattr(MF, 'PUBLISH_AGREE', 0.0)   # the move's own check alone
    mv = MF.build(con, folder=str(tmp_path / 'fd'), fat=None, quiet=True)['characters']['Testchar']['20261013'][0]
    names = {'recovery', 'recovery_whiff'}
    assert names & set(mv['fields']) == (names if shown else set()) and names & set(mv['withheld']) == (set() if shown else names)
    assert 'total' in mv['fields'] and 'len_hit' in mv['fields']         # the total has its own check


# ---------------------------------------------------------------- the drill's dummy

def test_the_dummys_whiffed_button_takes_the_whiffs_length(monkeypatch):
    drill._whiff_total.cache_clear()
    monkeypatch.setattr(drill, '_frames', lambda c, k: (7, 3, 14))    # 23 on hit and block
    e = dict(fields=dict(len_whiff=dict(value=26, few=False)))
    monkeypatch.setattr(capcom, 'measured_entry', lambda c, k, mf=None: e)
    assert (drill.total_frames('Ryu', '2MP'), drill.total_frames('Ryu', '2MP', whiff=True)) == (23, 26)
    assert len(drill.button_slot('Ryu', '2MP')[0]) == 26 + drill.SLOT_END
    e['fields'] = {}
    assert drill.total_frames('Ryu', '5MP', whiff=True) == 23        # not measured: the frame data's
