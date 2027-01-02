"""T-321 (2026-12-31): what the defender did about a jump they were free to anti-air (jump_ins.answer, answer_move, aa_special), a whiffed
normal just before the jump (after_whiff), their counters and metrics, and `jumps backfill`.

Every test fails on the code before: none of it existed. Synthetic captures only: made-up players, Ryu (p1, left) jumps at Ken (p2).
The jump starts on frame 100, the defender can react from 112 and the jump kick arrives on 138.
"""
import json, sqlite3

import pytest

import shared_core_antiair as J
import shared_core_db as D
from shotokan import invuln as INV, jumpanswers as JA, metrics as M, store
from shotokan.store import lock
from test_driveimpact_t162 import Cap, NAMES as BASE, DMG, GUARD
from test_wakeup_tech_t254 import loaded as _loaded

JUMP, AIR, JMK, PARRY, MP5, HADO, DP, DASH, LP5, LP2, HP2 = 900, 901, 910, 800, 920, 940, 941, 950, 921, 922, 923
START, UP, HIT, LAND = 100, 104, 138, 146
NEW = {'0800': 'DPA_STD_START', '0900': 'BAS_JUMP_F_START', '0901': 'BAS_JUMP_F_AIR', '0910': 'ATK_JMK', '0920': 'ATK_5MP', '0921': 'ATK_5LP', '0922': 'ATK_2LP', '0923': 'ATK_2HP', '0940': 'SPA_HADO_L',
       '0941': 'SPA_SYORYU_L_START', '0950': 'BAS_DASH_F'}
LP, MP, LK, MPMK = 0x10, 0x20, 0x80, 0x120


@pytest.fixture(autouse=True)
def names(monkeypatch):
    monkeypatch.setattr('test_wakeup_tech_t254.NAMES', {s: {**n, **NEW} for s, n in BASE.items()})


def bits(numpad, mirrored):
    """The stick in capture bits: 1 up, 2 down, 4 left, 8 right; forward is left for a mirrored side."""
    f, b = (4, 8) if mirrored else (8, 4)
    return (2 if numpad < 4 else 1 if numpad > 6 else 0) | (f if numpad in (3, 6, 9) else b if numpad in (1, 4, 7) else 0)


def jump(block=True, n=320):
    c = Cap(n)
    c.set('p1', 1, n, posX=-1.0, input=0, input_side=0); c.set('p2', 1, n, posX=0.2, input=0, input_side=1)
    c.set('p1', START, UP - 1, act_st_name='JUMP', action_id=JUMP, action_frame=lambda i: i - START)
    c.set('p1', UP, LAND - 1, act_st_name='JUMP_NORM', action_id=AIR, action_frame=lambda i: i - UP, posY=1.0)
    c.set('p1', HIT - 8, LAND - 1, act_st_name='ATCK', action_id=JMK, action_frame=lambda i: i - HIT + 8)
    if block: c.set('p2', HIT, HIT + 14, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: HIT + 15 - i)
    return c


def stick(c, at, *dirs, button=0, side=1):
    """p2's stick, 3 frames a direction, the last one on frame `at` with the button (held 3 frames)."""
    for n, q in enumerate(reversed(dirs)):
        for i in range(at - 3 * n - (2 if n else 0), at - 3 * n + 1 if n else at + 3):
            s = side(i) if callable(side) else side
            c.set('p2', i, i, input=bits(q, s) | (button if i >= at else 0), input_side=s)


def move(c, at, aid, state='ATCK', last=HIT - 1):
    c.set('p2', at, last, act_st_name=state, action_id=aid, action_frame=lambda i: i - at)
    return c


def read(c, perfect=(), control=0, char='Ken'):
    import defense_backfill as B
    import shared_core_analyze as A
    d, _, _ = _loaded(c); d['info'].update(p1_control=0, p2_control=control, p2_char=char)
    d['stats'] = [dict(frame=1, player=p, round=0, stage_timer=1, changed=dict(ParryJust=0, Parry=0)) for p in ('p1', 'p2')]
    d['stats'] += [dict(frame=f, player='p2', round=0, stage_timer=f, changed=dict(ParryJust=n)) for n, f in enumerate(perfect, 1)]
    mp = pytest.MonkeyPatch(); mp.setattr(A, 'load_capture', lambda path: d)
    try: r = B.game_rows('TESTWK01.json', jumps_only=True)[1]
    finally: mp.undo()
    assert len(r) == 1
    return r[0]


def answer(c, **kw):
    r = read(c, **kw)
    return r['answer'], r['answer_move'], r['aa_special']


# ---- the answers -----------------------------------------------------------------------------------------------------------

def test_standing_there_is_none():
    assert answer(jump()) == ('none', None, 0)


def test_a_normal_is_another_button():
    c = jump(); stick(c, 126, 5, button=MP); move(c, 126, MP5)
    assert answer(c) == ('other button', '5MP', 0)


def test_a_623_that_gives_a_normal_is_a_misinput():
    c = jump(); stick(c, 128, 6, 2, 3, button=LP); move(c, 128, LP5)
    assert answer(c) == ('misinput', '5LP', 1)


def test_a_623_that_gives_the_fireball_or_nothing_is_a_misinput():
    c = jump(); stick(c, 128, 6, 3, 6, button=LP); move(c, 128, HADO, 'SPECIAL')
    assert answer(c) == ('misinput', 'Hadoken', 1)
    c = jump(); stick(c, HIT - 1, 6, 2, 3, button=LP)
    assert answer(c) == ('misinput', None, 1)


@pytest.mark.parametrize('dirs, held, aid, want', [
    ((6, 3), 3, LP5, 'other button'),      # the stick says 2LP, and a standing button came out: no cut-off 623
    ((6, 3), 3, LP2, 'misinput'),          # a tap of 6, then 3 and the crouching light of that stick
    ((3, 6), 3, LP5, 'misinput'),
    ((6, 3), 8, LP2, 'other button'),      # a walk up into the same button
    ((6, 3), 3, HP2, 'other button'),      # 2HP is an anti-air of its own
    ((2, 3), 3, LP2, 'other button'),
])
def test_a_623_with_a_direction_missing_against_a_walk_up(dirs, held, aid, want):
    c = jump(); c.set('p2', 100, 127 - held, input=0)
    c.set('p2', 128 - held - 3 + 1, 125, input=bits(dirs[0], 1)); c.set('p2', 126, 127, input=bits(dirs[1], 1))
    stick(c, 128, dirs[1], button=LP); move(c, 128, aid)
    assert answer(c)[0::2] == (want, int(want == 'misinput'))


def test_the_sticks_the_game_takes_as_a_623():
    def fr(s, mirrored=0): return [dict(p2=dict(input=bits(int(q), mirrored), input_side=mirrored)) for q in s]
    for s in ('555566223', '555563366', '3332233', '666663366', '5566332366', '4446611333', '5569633369'): assert J.dp_shape(fr(s), 'p2', len(s) - 1), s
    for s in ('5552233666', '5556666333', '5533366', '444555666', '6623' + '3' * 13, '66233333333'): assert not J.dp_shape(fr(s), 'p2', len(s) - 1), s
    assert J.dp_shape(fr('555566223', 1), 'p2', 8)


def test_the_motion_needs_its_own_button():
    c = jump(); stick(c, 128, 6, 2, 3, button=LK); move(c, 128, MP5)
    assert answer(c)[0::2] == ('other button', 0)


def test_a_plain_quarter_circle_cannot_be_read():
    """A fireball that was meant and a 623 gone wrong look the same: no misinput, and unknown whether they went for the anti-air."""
    c = jump(); stick(c, 128, 2, 3, 6, button=LP); move(c, 128, HADO, 'SPECIAL')
    assert answer(c) == ('other button', 'Hadoken', None)
    c = jump(); stick(c, 128, 2, 3, 6, button=LK); move(c, 128, MP5)   # the other button: no 623 to get wrong
    assert answer(c)[0::2] == ('other button', 0)


def test_a_motion_done_while_the_jumper_crosses_over_reads_by_the_side_of_each_frame():
    c = jump(); stick(c, 128, 6, 2, 3, button=LP, side=lambda i: int(i < 124)); move(c, 128, LP5)
    assert answer(c)[0] == 'misinput'
    same = jump(); stick(same, 128, 6, 2, 3, button=LP)
    same.set('p2', 124, 131, input_side=0); move(same, 128, LP5)   # the same bits with the sides switched: 6 then 2 1, no anti-air
    assert answer(same)[0] == 'other button'


def test_a_special_out_of_a_motion_with_the_cross_over_inside_cannot_be_read():
    c = jump(); stick(c, 128, 6, 2, 3, button=LP, side=lambda i: int(i < 124)); move(c, 128, HADO, 'SPECIAL')
    assert answer(c) == ('other button', 'Hadoken', None)


@pytest.mark.parametrize('button, late', [(LP | LK, 0), (LP, LK)])
def test_a_throw_after_a_623_is_a_throw(button, late):
    c = jump(); stick(c, 128, 6, 2, 3, button=button); move(c, 128, LP5)
    if late: c.set('p2', 129, 130, input=bits(3, 1) | LP | LK)
    assert answer(c)[0] == 'other button'


def test_the_anti_air_special_that_loses():
    c = jump(); stick(c, 128, 6, 2, 3, button=LP); move(c, 128, DP, 'SPECIAL')
    assert answer(c) == ('anti-air lost', 'Shoryuken', 1)


def test_the_anti_air_that_works():
    c = jump(block=False); stick(c, 128, 6, 2, 3, button=LP); move(c, 128, DP, 'SPECIAL', 150)
    c.set('p1', 132, 160, act_st_name='DAMAGE', action_id=DMG)
    assert answer(c) == ('stopped', 'Shoryuken', 1)


def test_a_button_that_was_already_out_is_no_press_in_time():
    """It stopped the jump (ready), but they didn't press it once they could react: out of the share of presses that worked."""
    c = jump(block=False); move(c, 108, MP5, last=140); stick(c, 120, 5, button=LP)   # pressed again during it: nothing new came out
    c.set('p1', 125, 160, act_st_name='DAMAGE', action_id=DMG)
    assert answer(c) == ('stopped early', '5MP', 0)


def under(c, from_, last=LAND + 1, side_from=134):
    """p2 (mirrored) walks left, toward the jumper, who lands behind them."""
    c.set('p2', from_, last, act_st_name='WALK', input=4); c.set('p2', side_from, last, input_side=0)
    c.set('p1', HIT - 8, LAND - 1, act_st_name='JUMP_NORM', action_id=AIR); return c


def test_walking_under_an_empty_jump_is_a_movement_and_blocking_it_is_not():
    assert answer(under(jump(block=False), 118))[0] == 'moved'
    assert answer(under(jump(block=False), 90))[0] == 'none'              # already walking when they could first react
    c = jump(block=False); c.set('p2', 118, LAND + 1, act_st_name='WALK', input=8)
    c.set('p1', HIT - 8, LAND - 1, act_st_name='JUMP_NORM', action_id=AIR)
    assert answer(c)[0] == 'none'                                          # back: the same input as blocking
    c = jump(); c.set('p2', 118, HIT - 1, act_st_name='WALK', input=4); c.set('p2', 134, LAND, input_side=0)
    assert answer(c)[0] == 'none'                                          # a cross-up, blocked


def test_a_button_with_nothing_out_and_a_dash():
    c = jump(); stick(c, HIT - 1, 5, button=LP)
    assert answer(c) == ('no move', None, 0)
    c = jump(); move(c, 120, DASH, 'DASH')
    assert answer(c) == ('moved', None, 0)


def test_a_parry_that_met_nothing_and_a_perfect_one():
    c = jump(block=False); c.set('p1', HIT - 8, LAND - 1, act_st_name='JUMP_NORM', action_id=AIR)   # an empty jump
    stick(c, 125, 5, button=MPMK); move(c, 125, PARRY, 'PARRY', 160)
    assert answer(c)[0] == 'parried'
    c = jump(block=False); c.set('p1', HIT - 8, LAND - 1, act_st_name='JUMP_NORM', action_id=AIR)
    stick(c, 118, 5, button=MPMK); move(c, 118, PARRY, 'PARRY', 130)
    assert answer(c)[:2] == ('other button', 'Drive Parry')                # let go before the landing
    c = jump(); stick(c, 115, 5, button=MPMK); move(c, 115, PARRY, 'PARRY', 125)
    assert answer(c)[:2] == ('other button', 'Drive Parry')                # blocked: the parry didn't meet it
    c = jump(block=False); stick(c, 130, 5, button=MPMK); move(c, 130, PARRY, 'PARRY', 160)
    assert answer(c, perfect=(HIT,))[0] == 'parried'


def test_the_press_buffer_reaches_back_four_frames():
    """A press just before the reaction time that comes out after it counts; one that came out before doesn't."""
    c = jump(); stick(c, 110, 5, button=MP); move(c, 113, MP5, last=130)
    assert answer(c)[0] == 'other button'
    c = jump(); stick(c, 108, 5, button=MP); move(c, 109, MP5, last=118)
    assert answer(c)[0] == 'none'


def test_a_busy_defender_has_no_answer():
    c = move(jump(), START - 5, MP5)
    r = read(c); assert (r['defender_free'], r['answer'], r['answer_move'], r['aa_special']) == (False, None, None, None)


@pytest.mark.parametrize('control, char', [(1, 'Ken'), (None, 'Ken'), (0, 'E Honda')])
def test_what_cannot_be_read_is_unknown_not_zero(control, char):
    """Modern or unknown controls, and a character whose motion the near misses can't be told apart for."""
    c = jump(); stick(c, 128, 6, 2, 3, button=LP); move(c, 128, LP5)
    assert answer(c, control=control, char=char)[0::2] == ('other button', None)


def test_the_anti_air_specials_come_from_the_frame_data():
    for c, lab in (('Luke', 'Rising Uppercut (H)'), ('Akuma', 'Gou Shoryuken (L)'), ('Cammy', 'Cannon Spike (M)'), ('Ken', 'Shoryuken (OD)')): assert INV.anti_air(c, lab), (c, lab)
    for c, lab in (('Ken', 'Hadoken (L)'), ('Cammy', 'Spiral Arrow (H)'), ('Ryu', '2HP')): assert not INV.anti_air(c, lab), (c, lab)
    assert INV.anti_air_motions('Cammy') == {('623', 'K')} and ('623', 'P') not in INV.anti_air_motions('M Bison')


# ---- a whiffed normal before the jump ----------------------------------------------------------------------------------------

def poke(c, side, a, b, aid=MP5):
    c.set(side, a, b, act_st_name='ATCK', action_id=aid, action_frame=lambda i: i - a)
    return c


def test_a_whiff_just_before_the_jump_splits_neutral_and_keeps_the_context():
    assert [(r['context'], r['after_whiff']) for r in (read(jump()), read(poke(jump(), 'p2', 60, 80)), read(poke(jump(), 'p1', 60, 80)))] == [
        ('neutral', None), ('neutral', 'defender'), ('neutral', 'jumper')]


def test_the_window_and_the_later_whiff():
    assert read(poke(jump(), 'p2', 50, START - 31))['after_whiff'] == 'defender'   # free again on START - 30
    assert read(poke(jump(), 'p2', 50, START - 32))['after_whiff'] is None
    assert read(poke(poke(jump(), 'p2', 50, 74), 'p1', 70, 90))['after_whiff'] == 'jumper'


@pytest.mark.parametrize('what', ['blocked', 'hit', 'parried', 'armor', 'special'])
def test_only_a_normal_that_touched_nothing_is_a_whiff(what):
    c = poke(jump(), 'p2', 60, 80, HADO if what == 'special' else MP5)
    if what == 'special': c.set('p2', 60, 80, act_st_name='SPECIAL')
    if what == 'armor': c.set('p2', 66, 70, hitstop=lambda i: 71 - i)
    if what == 'parried': c.set('p1', 62, 70, act_st_name='PARRY', action_id=PARRY)
    if what == 'hit': c.set('p1', 66, 76, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 77 - i)
    if what == 'blocked': c.set('p1', 66, 76, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: 77 - i)
    assert read(c)['after_whiff'] is None


# ---- counters and metrics ------------------------------------------------------------------------------------------------------

def row(answer, context='neutral', whiff=None, sp=0, free=True):
    return dict(jumper='p1', defender='p2', result='blocked', defender_free=free, opened=False, context=context, jump_type='jump', cancel_from=None,
                answer=answer if free else None, aa_special=sp, after_whiff=whiff)


def test_the_counters_add_up():
    rows = [row('stopped', sp=1), row('misinput', sp=1), row('anti-air lost', sp=1), row('other button'), row('no move'), row('parried'), row('moved'),
            row('none'), row('none', whiff='defender'), row('none', 'own_pressure'), row('stopped early'), row(None, free=False)]
    m = J.summary(rows, 'p2')
    assert [m['jump_ins_' + k] for k in ('ans_n', 'ready', 'parry', 'went', 'went_stopped', 'aa_special', 'misinput')] == [11, 8, 1, 5, 1, 3, 1]
    assert sum(m[f'jump_ins_{c}_ans'] for c, _ in J.SITUATIONS) == m['jump_ins_ans_n']
    assert (m['jump_ins_whiffd_none'], m['jump_ins_inpress_none'], m['jump_ins_plain_none'], m['jump_ins_kd_ans']) == (1, 1, 1, 0)
    assert (m['jump_ins_free'], m['jump_ins_neutral']) == (11, 11)   # the counters from before: as they were


def test_rows_without_an_answer_give_no_counters():
    assert not any('_ans' in k or k == 'jump_ins_ready' for k in J.summary([row('none'), {**row('none'), 'answer': None}], 'p2'))


def test_every_counter_has_a_metric_and_the_words_blame_nobody():
    used = {n for m in M.ALL for n in m.stored()}; new = J.answer_counts([row('none')])
    assert set(new) - {'jump_ins_parry'} <= used
    mine = [m for m in M.ALL if set(m.stored()) & set(new)]
    assert len(mine) == 19
    for m in mine:
        text = f'{m.label} {m.meaning}'.lower()
        assert not any(w in text for w in ("didn't try", 'did not try', 'did nothing', 'pressed nothing')), m.key
        assert m.kind == 'base' or m.min_n >= 10, m.key


# ---- the stored sets -------------------------------------------------------------------------------------------------------------

def quiet(*a): pass


@pytest.fixture
def db(tmp_path):
    """A temp sf6.db with one made-up game whose jump row has no answer yet, and its capture."""
    c = jump(); stick(c, 128, 6, 2, 3, button=LP); move(c, 128, LP5)
    d, _, _ = _loaded(c); d['info'].update(p1_control=0, p2_control=0)
    cap = tmp_path / 'TESTJMP01.json'; cap.write_text(json.dumps(d), encoding='utf-8')
    p = str(tmp_path / 'sf6.db'); con = store.connect(p)
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char) VALUES ('T321SET', '2026-12-31', 1, 2, 'Ryu', 'Ken')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char, p1_control, p2_control) VALUES ('T321SET', 'TESTJMP01', 1, ?, 1, 2, 'Ryu', 'Ken', 0, 0)", (str(cap),))
    r = JA.read_game(str(cap))['jumps'][0]
    con.execute("INSERT INTO jump_ins (set_key, replay_id, round, round_timer, jumper_id, defender_id, direction, jump_attack, result, defender_free, context, jump_type) "
                "VALUES ('T321SET', 'TESTJMP01', ?, ?, 1, 2, ?, 'an old name', ?, 1, ?, 'jump')", (r['round'], r['round_timer'], r['direction'], r['result'], r['context']))
    con.execute("INSERT INTO set_stats VALUES ('T321SET', 2, 'jump_ins_free', 1)")
    con.commit(); con.close(); lock.release(p, force=True)
    yield p
    if lock.status(p): lock.release(p, force=True)


def q(db, sql):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try: return con.execute(sql).fetchall()
    finally: con.close()


def test_the_backfill_fills_only_the_new_columns_and_resumes(db, tmp_path, monkeypatch):
    c = str(tmp_path / 'cache.db'); before = q(db, 'SELECT jump_attack, result, context, pressed FROM jump_ins')
    assert JA.read(db, None, 1, c, quiet) == dict(sets=1, games=1, missing=0, failed=0)
    assert q(db, 'SELECT answer FROM jump_ins') == [(None,)]                # reading writes nothing to sf6.db
    monkeypatch.setattr(JA, 'read_game', lambda *a: pytest.fail('read a capture again'))
    r = JA.write(db, None, 1, c, say=quiet)
    assert (r['sets'], r['rows'], r['unmatched'], r['failed']) == (1, 1, [], [])
    assert q(db, 'SELECT answer, answer_move, aa_special, after_whiff FROM jump_ins') == [('misinput', '5LP', 1, None)]
    assert q(db, 'SELECT jump_attack, result, context, pressed FROM jump_ins') == before
    for t in ('set_stats', 'game_stats'):
        assert dict(q(db, f"SELECT metric, value FROM {t} WHERE player_id = 2 AND metric IN ('jump_ins_misinput', 'jump_ins_ready', 'jump_ins_ans_n')")) == dict(jump_ins_misinput=1, jump_ins_ready=1, jump_ins_ans_n=1)
    assert JA.write(db, None, 1, c, say=quiet)['written_before'] == 1
    con = store.connect(db); con.execute('UPDATE jump_ins SET answer = NULL'); con.commit(); con.close()   # a backup from before put back at the same path
    assert JA.write(db, None, 1, c, say=quiet)['sets'] == 1 and q(db, 'SELECT answer FROM jump_ins') == [('misinput',)]
    con = store.connect(db, readonly=True); text = JA.table(con, 2); con.close()
    assert 'this player' in text and '1 of 1 (100.0%)' in text


def test_the_groups_leave_the_player_out():
    """T-327: a player with many jumps is not compared with their own."""
    con = sqlite3.connect(':memory:')
    con.executescript('CREATE TABLE sets (set_key, played_date, ranked, excluded); CREATE TABLE games (set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char, p1_mr, p2_mr, p1_control, p2_control);'
                      'CREATE TABLE jump_ins (set_key, replay_id, defender_id, answer, aa_special, context, after_whiff, defender_free, cancel_from, jump_type, direction, frames_left, dp_input)')
    for rid, pid, mr, n, a in (('A', 2, 1500, 8, 'none'), ('B', 3, 1500, 3, 'stopped'), ('C', 4, 1900, 1, 'stopped')):
        con.execute("INSERT INTO sets VALUES (?, '2027-01-01', 1, NULL)", (rid,)); con.execute("INSERT INTO games VALUES (?, ?, 1, ?, 'Ryu', 'Ken', 1500, ?, 0, 0)", (rid, rid, pid, mr))
        con.executemany("INSERT INTO jump_ins VALUES (?, ?, ?, ?, 0, 'neutral', NULL, 1, NULL, 'jump', 'forward', NULL, NULL)", [(rid, rid, pid, a)] * n)
    row = lambda text, w: next(l for l in text.splitlines() if l.startswith(w)).replace(w, '', 1).split()
    t = JA.table(con, 2)
    assert row(t, 'this player')[:3] == ['8', '1', '100.0%'] and row(t, 'other players')[:4] == ['4', '2', '75.0%', '100.0%']
    assert row(t, 'below 1600')[:3] == ['3', '1', '100.0%'] and 'everyone' not in t
    t = JA.table(con)
    assert row(t, 'everyone')[:3] == ['12', '3', '66.7%'] and row(t, 'below 1600')[:2] == ['11', '2'] and 'this player' not in t


def test_a_set_that_does_not_line_up_stays_as_it_was(db, tmp_path):
    con = store.connect(db); con.execute("UPDATE jump_ins SET result = 'hit'"); con.commit(); con.close()
    assert JA.write(db, None, 1, str(tmp_path / 'cache.db'), say=quiet)['unmatched'] == ['T321SET']
    assert q(db, 'SELECT answer FROM jump_ins') == [(None,)] and not q(db, "SELECT 1 FROM set_stats WHERE metric = 'jump_ins_ready'")


def test_the_review_folder_file_gets_the_answers_too(db, tmp_path):
    got = {'TESTJMP01': JA.read_game(str(tmp_path / 'TESTJMP01.json'))}; games = [('TESTJMP01', None, 1, 1, 2, 'Ryu', 'Ken')]; late = {('TESTJMP01', 1): False, ('TESTJMP01', 2): True}
    p = tmp_path / 'review' / 'jump_ins.json'; p.parent.mkdir()
    old = {k: got['TESTJMP01']['jumps'][0][k] for k in ('round', 'round_timer') + JA.KEY}
    p.write_text(json.dumps([dict(old, game_id='TESTJMP01', kept=1)]), encoding='utf-8')
    assert JA.refresh_folder(str(tmp_path), games, got, late)
    r = json.loads(p.read_text(encoding='utf-8'))[0]; assert (r['answer'], r['kept'], r['late_read']) == ('misinput', 1, True)
    p.write_text(json.dumps([dict(old, game_id='TESTJMP01', result='hit')]), encoding='utf-8')
    assert not JA.refresh_folder(str(tmp_path), games, got, late)


def test_the_ingest_stores_the_answer():
    """The ingest's own INSERT has a place for every column of the table, in the schema's order."""
    import re, inspect
    import defense_backfill as B
    con = sqlite3.connect(':memory:'); con.executescript(store.schema_sql())
    cols = [r[1] for r in con.execute('PRAGMA table_info(jump_ins)')]
    assert cols[-10:] == ['answer', 'answer_move', 'aa_special', 'after_whiff', 'frames_left', 'dp_input', 'fireball_situation', 'fireball_move', 'fireball_left', 'fireball_hit']
    for m in (D, B):
        src = inspect.getsource(m); i = src.index('INSERT INTO jump_ins'); part = src[i:src.index('for x in jin]', i)]
        assert int(re.search(r"'\?'\] ?\* ?(\d+)|'\?' \* (\d+)", part).group(2)) == len(cols)
        assert re.findall(r"x\.get\('(\w+)'\)", part)[-10:] == cols[-10:]


def test_the_anti_air_lookup_survives_a_rebuilt_move_cache():
    """invuln's caches are cleared one by one in places: an entry read again is the same move."""
    assert INV.anti_air('Ken', 'Shoryuken (H)')
    INV._moves.cache_clear(); INV.lookup.cache_clear(); INV.anti_air.cache_clear()
    assert INV.anti_air('Ken', 'Shoryuken (H)') and not INV.anti_air('Ken', 'Hadoken (L)')
