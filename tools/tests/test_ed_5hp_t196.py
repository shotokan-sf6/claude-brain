"""Ed's 5HP (T-196, shog 2026-12-23): its first frames play SPA_SP5_START, tapped or held, and read 'SP5' before.

A tap goes from SP5 into ATK_5HP and is one 5HP; a full hold stays in SP5 and is 5[HP]; one cut off in its first 6
frames is a 5HP. The game's own ids stay in raw_action_id, and other characters' SPA_SP5 (Terry's Power Charge) are untouched.
Synthetic captures only (ADR 0006).
"""
import shared_core_analyze as A

IDLE, SP5, SP5B, HP, DMG = 1, 605, 606, 614, 400
NAMES = {'0001': 'BAS_STD_Loop', '0605': 'SPA_SP5_START', '0606': 'SPA_SP5_START', '0613': 'SPA_SP5_TURNEND', '0614': 'ATK_5HP',
         '0400': 'DMG_MM'}


def capture(script, char='Ed', hits=()):
    fr = []
    for aid, n in script:
        for j in range(n):
            st = {IDLE: 'FOOTWORK', DMG: 'DAMAGE'}.get(aid, 'ATCK')
            fr.append(dict(fight_st=4, i=len(fr) + 1, round=0, round_timer=99,
                           p1=dict(act_st_name=st, action_id=aid, action_frame=j, drive=60000, input=0, posX=0.0),
                           p2=dict(act_st_name='FOOTWORK', action_id=IDLE, action_frame=0, drive=60000, input=0, posX=1.0)))
    d = dict(info=dict(p1_char=char, p2_char='Ryu', p1_control=0, p2_control=0, replay_id='TEST'), frames=fr, hits=list(hits), stats=[],
             move_names=dict(p1=dict(NAMES), p2={'0001': 'BAS_STD_Loop'}))
    _, names = A.label_capture(d)
    return d, [A.pretty(A.mname(names, 'p1', f['p1']['action_id']), char) for f in d['frames']]


def test_tap_is_one_5hp():
    d, lab = capture([(IDLE, 5), (SP5, 6), (HP, 25), (IDLE, 5)])
    assert set(lab[5:36]) == {'5HP'}
    ids = [f['p1']['action_id'] for f in d['frames'][5:36]]
    assert ids[0] != HP and ids[6] == HP          # its own id: an id starting over would be a second press
    assert d['frames'][5]['p1']['raw_action_id'] == SP5


def test_late_release_is_still_5hp():
    _, lab = capture([(IDLE, 5), (SP5, 29), (HP, 25), (IDLE, 5)])
    assert set(lab[5:59]) == {'5HP'}


def test_full_hold_and_its_hit():
    hit = dict(frame=5 + 60 + 9, attacker='p1', victim='p2', attacker_action_id=SP5B, victim_action_id=IDLE)
    d, lab = capture([(IDLE, 5), (SP5, 60), (SP5B, 26), (IDLE, 5)], hits=[hit])
    assert set(lab[5:91]) == {'5[HP]'}
    assert A.pretty(d['move_names']['p1']['%04d' % d['hits'][0]['attacker_action_id']], 'Ed') == '5[HP]'


def test_cut_off_early_is_5hp_and_later_is_a_hold():
    _, lab = capture([(IDLE, 5), (SP5, 4), (DMG, 20), (IDLE, 5), (SP5, 40), (DMG, 20)])
    assert set(lab[5:9]) == {'5HP'}
    assert set(lab[34:74]) == {'5[HP]'}


def test_hit_out_of_the_tap_start_names_the_victims_move():
    hit = dict(frame=8, attacker='p2', victim='p1', attacker_action_id=IDLE, victim_action_id=SP5)
    d, _ = capture([(IDLE, 5), (SP5, 4), (DMG, 20)], hits=[hit])
    assert A.pretty(d['move_names']['p1']['%04d' % d['hits'][0]['victim_action_id']], 'Ed') == '5HP'


def test_other_characters_keep_sp5():
    _, lab = capture([(IDLE, 5), (SP5, 60), (IDLE, 5)], char='Terry')
    assert '5HP' not in lab and '5[HP]' not in lab


def test_measured_table_reads_the_start_as_5hp():
    from shotokan import moveframes as MF
    row = lambda i, n, l: dict(id=i, name=n, label=l, input=None, input_how=None, kind='special', strength='H', od=False, fields={'startup': {'value': 10}})
    chars = {'Ed': {'20261217': [row(606, 'SPA_SP5_START', 'SP5 (H)'), row(613, 'SPA_SP5_TURNEND', 'SP5_TURNEND (H)')]},
             'Terry': {'20261217': [row(915, 'SPA_SP5_L', 'Power Charge (L)')]}}
    assert MF.ed_5hp(chars) == 2
    (mv,), = chars['Ed'].values()
    assert (mv['label'], mv['input'], mv['kind'], mv['strength']) == ('5HP', '5HP', 'normal', None)
    assert mv['fields']['startup']['value'] == 10
    assert chars['Terry']['20261217'][0]['label'] == 'Power Charge (L)'
    assert MF.ed_5hp(chars) == 0          # a second relabel changes nothing


def test_a_hold_has_no_table_timing(monkeypatch):
    """5[HP] hits 39 to 69 frames after the press, -2 or +4 on block: no table startup or advantage where a press is timed."""
    import shared_core_turns as T
    from shotokan import framedata as FD
    monkeypatch.setattr(FD, 'lookup', lambda *a, **k: (39, 'capcom'))
    monkeypatch.setattr(FD, 'fd_value', lambda *a, **k: 39)
    monkeypatch.setattr(T, 'measured_frames', lambda *a, **k: (10, 4))
    ed, alex = {'character': 'Ed'}, {'character': 'Alex'}
    assert T.startup(ed, '5[HP]') is None and T.press_frames(ed, '5[HP]', 'Ed', 606) == (None, None)
    assert A.block_adv('Ed', '5[HP]') is None
    assert T.startup(ed, '5HP') == 39 and T.press_frames(ed, '5HP', 'Ed', 606) == (39, 39) and A.block_adv('Ed', '5HP') == 39
    assert T.startup(alex, '5[HP]') == 39


def test_the_taps_start_id_gives_the_games_id_back():
    d, _ = capture([(IDLE, 5), (SP5, 6), (HP, 25), (IDLE, 5)])
    a = d['frames'][5]['p1']
    assert a['action_id'] == 900000 + SP5 and a['action_id'] % 100000 == a['raw_action_id'] == SP5


# ---- whiff windows
def whiffs(script, monkeypatch):
    """The whiff rows for p1 (Ed) over the script; 5HP is 10 startup / 4 active, and p2 stands free."""
    import shared_core_whiffs as W
    from shotokan import framedata as FD
    monkeypatch.setattr(FD, 'fd_value', lambda fd, b, f: {'startup': 10, 'active': 4}.get(f) if b == '5HP' else None)
    monkeypatch.setattr(W, 'box_lib', lambda c: None)
    d, _ = capture(script)
    margin = {SP5: 118, SP5B: 118, HP: 25}   # the game's own let-go points
    for f in d['frames']:
        for s in ('p1', 'p2'): f[s].update(hitstun=0, blockstun=0, margin_frame=margin.get(f[s]['raw_action_id'], 60))
    return W.whiff_windows(d['frames'], d['move_names'], {'p1': 'Ed', 'p2': 'Opp'}, {'p1': 'Ed', 'p2': 'Ryu'}, {'p1': 'p2', 'p2': 'p1'},
                           lambda c: {'frames': {'5HP': [10, 4, 18]}} if c == 'Ed' else {}, A.mname, A.pretty, 'TEST')


def test_a_whiffed_tap_is_one_row_with_its_real_recovery(monkeypatch):
    rows = whiffs([(IDLE, 5), (SP5, 6), (HP, 25), (IDLE, 40)], monkeypatch)
    assert [(r['move'], r['window']) for r in rows] == [('5HP', 18)]   # 12 when timed as if ATK_5HP began the move


def test_a_held_5hp_makes_no_whiff_row(monkeypatch):
    assert whiffs([(IDLE, 5), (SP5, 60), (DMG, 20), (IDLE, 80)], monkeypatch) == []


def test_a_tap_hit_in_its_startup_makes_no_whiff_row(monkeypatch):
    assert whiffs([(IDLE, 5), (SP5, 4), (DMG, 20), (IDLE, 120)], monkeypatch) == []
