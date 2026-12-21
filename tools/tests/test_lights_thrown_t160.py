"""T-160 (2026-12-20): lights (5LP, 2LP, 5LK, 2LK) pressed on wake-up or after blocking that got thrown, from press_outcomes,
Drive Parry and Drive Rush grabs left out. A Quick reads habit at 3+ in a set for a player (names, no pronouns, timestamps
through quick_review_reads.at) and an internal per-round metric (lights_thrown, ingest step 'lightsthrown').

Each test would have failed on the old code: shotokan.lightsthrown, the habit, the 'lightsthrown' step and the metric did not
exist. Synthetic players only.
"""
import collections as C
import re

import pytest

import quick_review_reads as Q
from shotokan import lightsthrown as LT
from shotokan import metrics as M

ME, OPP = 'P1-Test', 'P2-Test'


def _r(move='2LP', ctx='wake-up', opp='pressing', t=70, rnd=1, rid='R1', pid=1, oid=2, game=1):
    return dict(set_key='S1', replay_id=rid, game_no=game, player_id=pid, opp_id=oid, character='Cammy', round=rnd,
                round_timer=t, ctx=ctx, move=move, opp=opp)


# ---- the rule ------------------------------------------------------------------------------------------------------------

def test_keep_leaves_out_drive_rush_and_parry_grabs():
    rows = [_r(t=70), _r(opp='parrying', t=69), _r(opp='rushing/dashing', t=68),
            _r(t=60), _r(t=50), _r(t=40), _r(t=30), _r(t=20, rnd=2)]
    marks = {('R1', 1, 2, 60),      # the opponent's Drive Rush in the press's second
             ('R1', 1, 2, 51),      # ... or the second before (the timer counts down)
             ('R1', 1, 2, 42),      # two seconds before: kept
             ('R1', 1, 1, 30),      # the player's own Drive Rush: kept
             ('R1', 1, 2, 20)}      # another round: kept
    assert [r['round_timer'] for r in LT.keep(rows, marks)] == [70, 40, 30, 20]


def _db(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S1'), ('S2')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES "
                "('S1', 'R1', 1, 1, 2, 'Cammy', 'Ryu'), ('S1', 'R2', 2, 2, 1, 'Ryu', 'Cammy'), ('S2', 'R3', 1, 1, 2, 'Cammy', 'Ryu')")
    ins = ("INSERT INTO press_outcomes (set_key, replay_id, player_id, character, round, round_timer, ctx, move, opp, dist, outcome, damage) "
           "VALUES (?, ?, ?, 'X', ?, ?, ?, ?, ?, 1.0, ?, -1200)")
    for row in (('S1', 'R1', 1, 1, 80, 'wake-up', '2LP', 'pressing', 'got throw'),         # counted
                ('S1', 'R1', 1, 1, 60, 'after blocking', '5LK', 'pressing', 'got throw'),  # counted
                ('S1', 'R2', 1, 2, 50, 'wake-up', '2LP', 'other', 'got throw'),            # counted (game 2, the player is p2)
                ('S1', 'R1', 1, 1, 40, 'wake-up', '2MK', 'pressing', 'got throw'),         # not a light
                ('S1', 'R1', 1, 1, 30, 'oki', '2LP', 'pressing', 'got throw'),             # not wake-up / after blocking
                ('S1', 'R1', 1, 2, 70, 'wake-up', '2LP', 'pressing', 'got clean hit'),     # not thrown
                ('S1', 'R1', 1, 2, 20, 'after blocking', '2LP', 'pressing', 'got throw'),  # Drive Rush grab (events)
                ('S1', 'R1', 1, 3, 20, 'after blocking', '5LP', 'pressing', 'got throw'),  # Drive Parry grab (parries)
                ('S1', 'R1', 2, 3, 50, 'wake-up', '2LK', 'pressing', 'got throw'),         # the opponent's: counted for player 2
                ('S2', 'R3', 1, 1, 50, 'wake-up', '2LP', 'pressing', 'got throw')):        # another set
        con.execute(ins, row)
    con.execute("INSERT INTO events (set_key, replay_id, round, round_timer, player_id, type) VALUES ('S1', 'R1', 2, 21, 2, 'pressure drive rush cancel')")
    con.execute("INSERT INTO parries (set_key, replay_id, round, round_timer, player_id) VALUES ('S1', 'R1', 3, 20, 2)")


def test_rows_on_the_schema(tiny_db):
    con, _ = tiny_db
    _db(con)
    got = [(r['player_id'], r['game_no'], r['round'], r['round_timer'], r['move'], r['ctx']) for r in LT.rows(con, 'S1')]
    assert got == [(1, 1, 1, 80, '2LP', 'wake-up'), (1, 1, 1, 60, '5LK', 'after blocking'), (2, 1, 3, 50, '2LK', 'wake-up'),
                   (1, 2, 2, 50, '2LP', 'wake-up')]
    assert len(LT.rows(con)) == 5 and LT.rows(con, 'NONE') == []


def test_store_and_fill_all(tiny_db):
    con, _ = tiny_db
    _db(con)
    assert LT.store(con, 'S1') == {1: 3, 2: 1}
    ss = dict(((p, s), v) for s, p, v in con.execute("SELECT set_key, player_id, value FROM set_stats WHERE metric = 'lights_thrown'"))
    assert ss == {(1, 'S1'): 3, (2, 'S1'): 1}
    gs = {(r, p): (ch, v) for r, p, ch, v in con.execute("SELECT replay_id, player_id, character, value FROM game_stats WHERE metric = 'lights_thrown'")}
    assert gs == {('R1', 1): ('Cammy', 2), ('R1', 2): ('Ryu', 1), ('R2', 1): ('Cammy', 1), ('R2', 2): ('Ryu', 0)}
    assert LT.fill_all(con) == (2, 5)
    ss = dict(((p, s), v) for s, p, v in con.execute("SELECT set_key, player_id, value FROM set_stats WHERE metric = 'lights_thrown'"))
    assert ss == {(1, 'S1'): 3, (2, 'S1'): 1, (1, 'S2'): 1, (2, 'S2'): 0}


def test_metric_and_step():
    m = M.get('lights_thrown')
    assert (m.kind, m.num, m.per, m.group, m.better) == ('count', 'lights_thrown', 'round', 'Defense', 'lower')
    assert 'lights_thrown' in M.INTERNAL and 'Internal (T-160' in m.meaning and 'shog' not in m.meaning
    t = M.pooled([dict(lights_thrown=3, rounds=5), dict(lights_thrown=1, rounds=3)])
    assert M.compute(m, t) == 0.5            # per round, pooled
    from shotokan.review import ingest
    names = [s[0] for s in ingest.STEPS]
    assert names.index('extras') < names.index('lightsthrown') and ingest.STEPS[names.index('lightsthrown')][2] is False


# ---- the habit -----------------------------------------------------------------------------------------------------------

def _h(move='2LP', ctx='wake-up', t=70, rnd=1, game=1, who=ME):
    return dict(player=who, move=move, ctx=ctx, round_timer=t, round=rnd, game_no=game)


def test_habit_threshold_and_title():
    assert Q.lights_thrown_habit([_h(), _h(t=50)], ME, OPP) is None
    title, seen, n, parts = Q.lights_thrown_habit([_h(t=40, rnd=2), _h(t=77), _h(t=50, game=2), _h(who=OPP)], ME, OPP)
    assert title == '2LP on wake-up got thrown 3 times' and n == 3
    assert seen == 'G1 R1 @77; G1 R2 @40; G2 R1 @50' and parts == '2LP on wake-up 3'
    title, _, n, parts = Q.lights_thrown_habit([_h(), _h(t=60), _h('5LP', 'after blocking', t=50), _h(t=40, ctx='after blocking')], ME, OPP)
    assert title == '2LP / 5LP on wake-up / after blocking got thrown 4 times'
    assert parts == '2LP on wake-up 2, 5LP after blocking 1, 2LP after blocking 1'
    title, *_ = Q.lights_thrown_habit([_h(), _h('5LP'), _h('2LK')], ME, OPP)
    assert title == 'Lights on wake-up got thrown 3 times'


def _game(no, gid):
    return dict(game_id=gid, game_no=no, winner=ME, round_score='2-1', round_winners=f'{ME}, {OPP}, {ME}', played_time=None,
                p1_mr=None, p2_mr=None, p1_rank='Platinum', p2_rank='Platinum', p1=ME, p1_control='C', p2_control='C',
                set_score_after=f'{no}-0')


def _set(lt):
    s = dict(focus_games=1, opp_games=0, played_date='2026-01-01', format='FT2', note=None, games_missing=0,
             focus_char='Cammy', opp_char='Ryu', ranked=1, review='Quick')
    return dict(s=s, opp=OPP, games=[_game(1, 'G1')], hits=[], ev=[], tim=[], use=[C.defaultdict(C.Counter)], prog=['1-0'],
                docs={}, ss={}, pw=[], lt=lt)


PRONOUNS = re.compile(r'\b(he|she|his|her|hers|him|they|their|them)\b', re.I)


def test_habits_in_the_generated_reads(monkeypatch):
    monkeypatch.setattr(Q, 'ME', ME); monkeypatch.setattr(Q, 'ARCH', None)
    lt = [_h(t=80), _h(t=60), _h('5LK', 'after blocking', t=40)] + [_h(t=t, who=OPP) for t in (70, 50, 30)]
    d, _ = Q.build_set('Set 1', 1, 'K', _set(lt))
    hs = {h['player']: h for h in d['habits'] if 'got thrown' in h['habit']}
    me, op = hs[ME], hs[OPP]
    assert (me['kind'], me['area'], me['times'], me['seen']) == ('Leak', 'Defense', 3, 'G1 R1 @80; G1 R1 @60; G1 R1 @40')
    assert me['habit'] == '2LP / 5LK on wake-up / after blocking got thrown 3 times'
    assert me['fix'].startswith(f"{ME} pressed a light on wake-up or after blocking into {OPP}'s throw 3 times (2LP on wake-up 2, 5LK after blocking 1)")
    assert op['habit'] == '2LP on wake-up got thrown 3 times' and op['fix'].startswith(f"(How to beat it) {ME}'s throw beat {OPP}'s light")
    for h in (me, op):
        assert not PRONOUNS.search(h['habit'] + ' ' + h['fix']), h
    d, _ = Q.build_set('Set 1', 1, 'K', _set(lt[:2]))       # 2 in the set: no habit
    assert not [h for h in d['habits'] if 'got thrown' in h['habit']]
    d, _ = Q.build_set('Set 1', 1, 'K', {k: v for k, v in _set([]).items() if k != 'lt'})   # a set built without the rows
    assert not [h for h in d['habits'] if 'got thrown' in h['habit']]
