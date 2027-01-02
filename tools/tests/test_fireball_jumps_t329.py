"""T-329 (2027-01-01): jumps at the defender's own fireball. A jumper the fireball hit is a result of its own ('fireball': on neither side of the anti-air
rate), the time left after the throw with one fireball and a fireball trap apart, the measured block advantage and the delay before the next fireball, their
counters and metrics, and the stored sets.

Every test fails on the code before: a jumper a fireball hit read 'anti-air', and none of the columns existed. Synthetic captures and a synthetic projectile log only:
Ryu (p1, left) jumps at Ken (p2) on frame 100, the jump arrives on 138.
"""
import sqlite3

import pytest

import shared_core_antiair as J
import shared_core_db as D
import shared_core_projectiles as P
from shotokan import jumpanswers as JA, jumptypes as JT, metrics as M, store
from test_jump_answers_t321 import (names, db, q, quiet, jump, move, row,   # noqa: F401  (fixtures)
                                    START, UP, HIT, HADO, MP5, DMG, GUARD)

LAG, LEN, BALL = 15, 40, 77   # Ken's throw: the object appears on its frame 15, free after 40; BALL = the throw's action id in the log


@pytest.fixture(autouse=True)
def speeds(monkeypatch):
    monkeypatch.setattr(P, '_SPEEDS', {c: {str(BALL): dict(kind='fireball', speed=.06, offset=.3, sd=.05), '88': dict(kind='object')} for c in ('Ken', 'AKI')})


def throw(c, at, blocked=None, hit=None, end=None, uid=1, master=BALL, code=None, last=None, length=LEN, stun=19):
    """Ken throws on frame `at`; blocked / hit: the contact frame; returns the log's rows for it."""
    c.set('p2', at, last or at + length - 1, act_st_name='SPECIAL', action_id=HADO, action_frame=lambda i: i - at, margin_frame=length)
    touch = blocked or hit; f = dict(mActionId=906, mMasterActId=master, mActUniqueId=uid, pl_no=1, attack_cnt=0, hit_st=0)
    if blocked: c.set('p1', blocked, blocked + stun - 1, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: blocked + stun - i)
    rows = [(at + LAG, dict(f, routine_0=1))]
    if touch: rows.append((touch, dict(f, routine_0=2, attack_cnt=1, hit_st=code or (0x40000 if blocked else 0x80010000))))
    rows.append((end or (touch + 5 if touch else 200), dict(f, routine_0=3, attack_cnt=int(bool(touch)))))
    return [dict(frame=n, slot=uid, fields=x) for n, x in rows]


def read(c, log, char='Ken'):
    """(the one jump-in, the projectiles) as `jumps backfill` reads them."""
    import shared_core_analyze as A
    from test_wakeup_tech_t254 import loaded
    d, _, _ = loaded(c); d['info'].update(p1_control=0, p2_control=0, p2_char=char); d['projectiles'] = log
    mp = pytest.MonkeyPatch(); mp.setattr(A, 'load_capture', lambda path: d)
    try: r = JA.read_game('TESTWK01.json')
    finally: mp.undo()
    return r['jumps'][0], r


def clock(n=320):
    """jump() with Ryu's action frame running on every frame, as in a real capture (the stand-in's stands still, which reads as a freeze)."""
    c = jump(n=n); c.set('p1', 1, n, action_frame=lambda i: i); return c


def struck(at, n=320):
    c = jump(block=False, n=n); c.set('p1', at, at + 30, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: at + 31 - i); return c


# ---- the fireball hits the jumper -------------------------------------------------------------------------------------------------

def test_a_jumper_the_fireball_hit_is_no_anti_air():
    c = struck(120); x, _ = read(c, throw(c, 80, hit=120))
    assert x['was_free'] is True   # Ken was still in the throw: an answered jump was stored as free, and the backfill looks for it there
    assert (x['result'], x['was'], x['defender_free'], x['answer'], x['fireball_hit'], x['fireball_move']) == ('fireball', 'anti-air', False, None, 1, 'Hadoken')


def test_a_button_that_hit_the_jumper_still_is():
    c = struck(130); log = throw(c, 60, end=140); move(c, 126, MP5, last=145); c.set('p2', 130, 138, hitstop=lambda i: 139 - i)
    x, _ = read(c, log); assert (x['result'], x['defender_free'], x['fireball_hit']) == ('anti-air', True, 0)
    log = throw(c, 60, hit=130); move(c, 126, MP5, last=145); c.set('p2', 130, 138, hitstop=lambda i: 139 - i)
    assert read(c, log)[0]['result'] == 'anti-air'   # both on one frame: a strike stops its owner, a fireball doesn't


def traded(at, hit_from):
    """Both are hit on frame `at`: Ryu by `hit_from` (the throw's rows), Ken by the jump attack, and both stop for it."""
    c = struck(at); log = hit_from(c)
    c.set('p2', at, at + 30, act_st_name='DAMAGE', action_id=DMG, action_frame=lambda i: i - at, hitstun=lambda i: at + 31 - i); c.set('p1', at, at + 12, hitstop=lambda i: at + 13 - i); c.set('p2', at, at + 12, hitstop=lambda i: at + 13 - i)
    return read(c, log)[0]


def test_a_fireball_that_trades_with_the_jump_attack_is_the_fireball():
    x = traded(130, lambda c: throw(c, 95, hit=130)); assert (x['was'], x['result'], x['defender_free'], x['fireball_hit'], x['anti_air_with']) == ('trade', 'fireball', False, 1, None)


def test_a_button_that_trades_under_a_fireball_stays_a_trade():
    def button(**kw):
        def f(c): log = throw(c, 60, **kw); move(c, 126, MP5, last=129); return log
        return f
    for kw in (dict(end=150), dict(hit=110, end=150), dict(hit=129, end=150)):   # on screen; touched something before and still there; its contact a frame earlier
        x = traded(130, button(**kw)); assert (x['result'], x['defender_free'], x['fireball_hit']) == ('trade', True, 0), kw
    x = traded(130, lambda c: throw(c, 60, hit=130) + throw(c, 95, hit=130, uid=2, master=88)); assert x['result'] == 'trade'   # another object of theirs hit on that frame too


def test_an_object_that_is_no_fireball_still_anti_airs():
    c = struck(120); x, _ = read(c, throw(c, 80, hit=120, master=88)); assert (x['result'], x['fireball_hit'], x['fireball_situation']) == ('anti-air', None, None)


def test_a_fireball_that_touched_something_before_can_hit_the_jumper():
    c = struck(120); x, _ = read(c, throw(c, 80, hit=110, end=130)); assert x['result'] == 'fireball'          # the log keeps the first contact only
    c = struck(120); x, _ = read(c, throw(c, 80, hit=110, end=130, code=0x02000000)); assert x['result'] == 'anti-air'   # it clashed with another one
    c = struck(120); x, _ = read(c, throw(c, 60, hit=110, end=130) + throw(c, 90, hit=120, uid=2, master=88)); assert x['result'] == 'anti-air'   # the object did it, not the fireball


def test_the_anti_air_rate_leaves_them_out_on_both_sides():
    rows = [dict(row('stopped'), result='anti-air'), dict(row('none'), result='hit')] + [dict(row(None, free=False), result='fireball')] * 2
    for x in rows: x.update(jumper='p1', defender='p2', jump_type='jump', cancel_from=None)
    m = D.defense_metrics(None, rows, 'p2'); assert [m[k] for k in ('jump_ins', 'jump_ins_free', 'jump_ins_anti_aired', 'jump_ins_stopped', 'jump_ins_busy', 'jump_ins_by_fireball')] == [4, 2, 1, 1, 0, 2]
    assert M.compute('anti_air_pct', m) == 50.0
    o = D.defense_metrics(None, rows, 'p1'); assert (o['jumps_in'], o['jumps_in_anti_aired'], o['jumps_in_by_fireball']) == (4, 1, 2)


# ---- the time left ----------------------------------------------------------------------------------------------------------------

def test_one_fireball_in_neutral():
    c = jump(); x, _ = read(c, throw(c, 90)); assert (x['fireball_situation'], x['fireball_left'], x['fireball_hit'], x['frames_left']) == ('neutral', 8, 0, None)   # free on 130, arrives on 138
    c = jump(); x, _ = read(c, throw(c, 90, length=50)); assert x['fireball_left'] == -2                     # the throw as it was, not a listed total
    c = jump(); log = throw(c, 90); c.set('p2', 130, 131, act_st_name='SPECIAL', action_id=HADO, action_frame=lambda i: i - 90)
    assert read(c, log)[0]['fireball_left'] == 6                                                              # seen in it 2 frames longer
    c = jump(); x, _ = read(c, throw(c, 30, end=99)); assert x['fireball_situation'] is None                   # gone when the jump started


def test_a_trap_and_the_other_orders():
    def two(first, second, **kw):
        c = jump(); return read(c, throw(c, first, **kw) + throw(c, second, uid=2), )[0]
    x = two(40, 84, blocked=75); assert (x['fireball_situation'], x['fireball_left']) == ('trap', 14)          # out of blockstun on 94
    assert two(10, 84, blocked=50)['fireball_situation'] == 'other'                                            # out of blockstun on 69: the next one came 15 frames later
    assert two(40, 84, end=70)['fireball_situation'] == 'other'                                                # the one before was not blocked
    c = jump(); log = throw(c, 40, blocked=75) + throw(c, 84, uid=2); assert read(c, log, char='AKI')[0]['fireball_situation'] == 'other'
    assert J.NO_TRAP == ('AKI',)


def test_a_throw_they_could_not_have_held_back():
    c = jump(); x, _ = read(c, throw(c, START + J.REACT - 1)); assert (x['fireball_situation'], x['fireball_left']) == ('other', -13)
    c = jump(); x, _ = read(c, throw(c, START + J.REACT)); assert x['fireball_situation'] is None               # thrown at the jump: a button like another


def test_the_zones_are_those_of_dp_time():
    for n in range(-5, 20): assert {'none': 'nt', 'early': 'f1', 'after': 'f8'}[J.dp_time(n)] == J.fb_zone(n)
    assert J.fb_zone(None) is None


# ---- block advantage and the next one ------------------------------------------------------------------------------------------------

def test_block_advantage_and_delay():
    c = clock(); _, r = read(c, throw(c, 30, blocked=60) + throw(c, 75, uid=2, blocked=110)); a, b = r['objects']
    assert (a['block_adv'], a['next_delay'], a['trap_left']) == (79 - 70, 5, 9 + 38 - LEN) and b['next_delay'] is None


def test_block_advantage_is_empty_when_it_is_not_the_moves_own():
    c = clock(); c.set('p1', 1, 320, burnout=True); assert read(c, throw(c, 30, blocked=60, stun=23))[1]['objects'][0]['block_adv'] is None
    c = clock(); log = throw(c, 30, blocked=60); c.set('p2', 70, 74, act_st_name='PARRY', action_id=800); assert read(c, log)[1]['objects'][0]['block_adv'] is None
    c = clock(); log = throw(c, 30, blocked=60); c.set('p1', 70, 90, act_st_name='DEF', blockstun=lambda i: 91 - i); assert read(c, log)[1]['objects'][0]['block_adv'] is None
    c = clock(); assert read(c, throw(c, 30, blocked=60), char='AKI')[1]['objects'][0]['trap_left'] is None


def test_block_advantage_is_empty_when_time_stood_still():
    def adv(at, n, who='p1', **kw):
        c = clock(); log = throw(c, 30, blocked=60)
        for i in range(at, 200 if at >= 60 else at + n):   # the defender's clock stops for n frames from `at`
            k = at - 1 if i < at + n else i - n
            c.set('p1', i, i, **(dict(blockstun=max(0, 79 - k), act_st_name='DEF' if k < 79 else 'FOOTWORK', action_frame=k) if at >= 60 else dict(action_frame=at - 1)))
        return read(c, log)[1]['objects'][0]['block_adv']
    assert adv(65, 2) == 11 and adv(65, 10) is None and adv(65, 300 - 200) is None   # 2 frames: a hit's own; a Drive Rush's or a super's freeze in the blockstun
    assert adv(48, 3) == 9 and adv(47, 10) is None                                    # and while the fireball flies
    c = clock(400); _, r = read(c, throw(c, 180, blocked=340)); assert r['objects'][0]['block_adv'] == 359 - 220   # a slow fireball from far away is no freeze


def test_the_trap_counters():
    c = clock(); _, r = read(c, throw(c, 30, blocked=60)); assert r['trap'] == dict(p1=dict.fromkeys(JA.TRAP, 0), p2=dict(fireball_trap_n=1, fireball_trap_open=1, fireball_trap_full=0))
    assert set(JA.TRAP) <= set(P.KEYS) and read(jump(), [])[1]['trap'] is None   # no log: unknown, not zero


# ---- counters, metrics, stored sets ---------------------------------------------------------------------------------------------------

def test_the_counters_and_their_metrics():
    xs = [dict(result=r, fireball_situation=s, fireball_left=n) for r, s, n in
          (('hit', 'neutral', 0), ('anti-air', 'neutral', 5), ('hit', 'neutral', 8), ('fireball', 'neutral', 9), ('trade', 'trap', 20), ('hit', 'other', 3), ('hit', None, None))]
    m = J.fireball_counts(xs); assert [m['jump_ins_fbn' + k] for k in ('', '_nt', '_f1', '_f8', '_time', '_aa')] == [3, 1, 1, 1, 2, 1] and (m['jump_ins_fbt'], m['jump_ins_fbt_aa']) == (1, 1)
    assert J.fireball_counts([dict(result='hit')]) == {} and set(m) <= {n for x in M.ALL for n in x.stored()} | {'jump_ins_fbn', 'jump_ins_fbt'}
    by = {x.key: x for x in M.ALL}; t = by['jump_fireball_t_nt_pct']
    assert (t.min_n, by['anti_air_fireball_t_pct'].min_n, by['fireball_trap_open_pct'].min_n) == (20, 20, 20) and 'inhuman reaction time' in t.meaning and 'not missed anti-airs' in t.meaning
    assert M.compute('anti_air_fireball_t_pct', {k: 19 for k in t.stored() | {'jump_ins_fbt_time', 'jump_ins_fbt_aa'}} if isinstance(t.stored(), set) else {'jump_ins_fbt_time': 19, 'jump_ins_fbt_aa': 19}) is None
    for k in by:
        if 'fireball_n_' in k or 'fireball_t_' in k or 'by_fireball' in k: assert not any(w in f'{by[k].label} {by[k].meaning}'.lower() for w in ("didn't", 'pressed nothing', 'tried', 'failed')), k
    assert set(m) <= set(JT.jump_keys())


def test_a_stored_set_gets_the_new_result_and_keeps_its_rows(tiny_db, tmp_path, monkeypatch):
    con, path = tiny_db
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test')"); con.execute("INSERT INTO players (player_id, name) VALUES (2, 'P2-Test')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S')"); con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char, p1_control, p2_control) VALUES ('S', 'TESTWK01', 1, 1, 2, 'Ryu', 'Ken', 0, 0)")
    con.execute("INSERT INTO jump_ins (set_key, replay_id, round, round_timer, jumper_id, defender_id, direction, result, defender_free, pressed, anti_air_with, context, jump_type, answer) VALUES ('S', 'TESTWK01', 1, 70, 1, 2, 'forward', 'anti-air', 1, 'kept', 'Hadoken', 'neutral', 'jump', 'stopped')")
    con.execute("INSERT INTO projectiles (set_key, replay_id, round, round_timer, owner_id, opponent_id, action_id, kind) VALUES ('S', 'TESTWK01', 1, 71, 2, 1, 77, 'fireball')"); con.commit()
    x = dict(round=1, round_timer=70, jumper='p1', defender='p2', direction='forward', result='fireball', was='anti-air', was_free=True, defender_free=False, anti_air_with=None, context='neutral',
             **{**dict.fromkeys(JA.NEW), 'fireball_situation': 'neutral', 'fireball_move': 'Hadoken', 'fireball_left': 9, 'fireball_hit': 1})
    got = {'TESTWK01': dict(jumps=[x], objects=[dict(round=1, round_timer=71, owner='p2', action_id=77, block_adv=6, next_delay=3, trap_left=2)], trap=dict(p1=dict.fromkeys(JA.TRAP, 0), p2=dict.fromkeys(JA.TRAP, 1)))}
    games = [('TESTWK01', None, 1, 1, 2, 'Ryu', 'Ken')]
    for _ in range(2):   # again on its own rows: the same
        assert JA.store_set(con, 'S', games, got) == 1
        assert con.execute('SELECT result, defender_free, anti_air_with, pressed, answer, fireball_left, fireball_hit FROM jump_ins').fetchall() == [('fireball', 0, None, 'kept', None, 9, 1)]
        assert con.execute('SELECT block_adv, next_delay FROM projectiles').fetchall() == [(6, 3)]
        s = dict(con.execute('SELECT metric, value FROM set_stats WHERE player_id = 2')); assert [s[k] for k in ('jump_ins', 'jump_ins_free', 'jump_ins_anti_aired', 'jump_ins_by_fireball', 'fireball_trap_open')] == [1, 0, 0, 1, 1]
    t = JA.fireball_table(con); assert 'Jumpers their own fireball hit (no anti-air needed, on neither side of the anti-air rate): 1' in t and 'not a missed anti-air' in t
    y = dict(x, result='anti-air', defender_free=True, anti_air_with='5MP', answer='stopped', fireball_hit=0)   # a later reading says it was a button after all: back out of the group
    for _ in range(2):
        assert JA.store_set(con, 'S', games, {'TESTWK01': dict(got['TESTWK01'], jumps=[y])}) == 1
        assert con.execute('SELECT result, defender_free, anti_air_with, pressed, answer, fireball_hit FROM jump_ins').fetchall() == [('anti-air', 1, '5MP', 'kept', 'stopped', 0)]
        s = dict(con.execute('SELECT metric, value FROM set_stats WHERE player_id = 2')); assert [s[k] for k in ('jump_ins_free', 'jump_ins_anti_aired', 'jump_ins_by_fireball')] == [1, 1, 0]
    con.execute("UPDATE jump_ins SET result = 'anti-air', defender_free = 0"); x['was_free'] = False   # one that came during the throw was stored as busy
    assert JA.store_set(con, 'S', games, got) == 1 and con.execute('SELECT result FROM jump_ins').fetchall() == [('fireball',)]
    con.execute('SAVEPOINT x'); con.execute('DELETE FROM projectiles'); con.execute("DELETE FROM set_stats WHERE metric LIKE 'fireball_trap%'")   # a set from before the projectiles table
    assert JA.store_set(con, 'S', games, got) == 1 and not con.execute("SELECT 1 FROM set_stats WHERE metric LIKE 'fireball_trap%'").fetchone(); con.execute('ROLLBACK TO x')
    got['TESTWK01']['objects'] = []
    with pytest.raises(JA.Unmatched): JA.store_set(con, 'S', games, got)


def test_the_jump_value_model_knows_the_result():
    import os, re
    src = open(os.path.join(os.path.dirname(J.__file__), 'optimize_neutral.py'), encoding='utf-8').read()
    assert eval(re.search(r'^JO = (\{.*?\})', src, re.M)[1])[J.BY_FIREBALL] == 0


@pytest.mark.parametrize('left, code', [({}, 0), (dict(unmatched=['S']), 1), (dict(skipped=['S']), 1), (dict(failed=['S']), 1)])
def test_the_backfill_command_fails_when_a_set_was_left(left, code, monkeypatch, tmp_path, capsys):
    """`code finish` goes by the exit code: it must not go on over sets that still have the old results."""
    from shotokan import cli
    monkeypatch.setattr(store, 'default_db', lambda: str(tmp_path / 'sf6.db')); monkeypatch.setattr(store, 'backup_recent', lambda *a, **k: 'none')
    monkeypatch.setattr(JA, 'write', lambda *a, **k: {**dict(sets=1, games=1, rows=1, written_before=0, skipped=[], unmatched=[], failed=[]), **left})
    try: cli.main(['jumps', 'backfill']); got = 0
    except SystemExit as e: got = e.code or 0
    assert got == code and '1 sets, 1 games' in capsys.readouterr().out
