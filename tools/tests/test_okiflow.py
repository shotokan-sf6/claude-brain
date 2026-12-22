"""Cammy oki 2HP flow and EV model (T-115, shog 2026-12-17; shotokan/okiflow.py, read-only v1).

Pins the rules decided in the grilling (E1-E6): the follow-up classes (frame trap by move + kind, 2MP~DRC its own option,
every 2HP > 2HP a stagger with the defender's gap), the plausible-advantage rule and the setup fallback, what a result
shows, the flow's steps and the 2-of-last-3 update, the life-state floor, the end values of the EV, the after_block link
(unambiguous rows only; a blocked tight frame trap = no early press shown), the turn value (openers at even or better)
and the prior's pooling. Synthetic rows only, on the tiny_db fixture."""
import pytest

from shotokan import okiflow as O


def R(move, kind='blockstring', result='blocked', **kw):
    d = dict(move=move, kind=kind, result=result, startup=None, gap=None, measured_adv=None, wiki_adv=None, hit_kind=None,
             damage=0, end_reason=None, follow=None)
    d.update(kw)
    return d


# ---------------------------------------------------------------- pure rules

@pytest.mark.parametrize('rows, option, label, gap', [
    ([R('2HP', 'first press'), R('5LP')], 'frame trap', '5LP (gap 2f)', 2),                              # 4 - 1 - 1
    ([R('2HP', 'first press'), R('2LP', 'frame trap', gap=-1)], 'frame trap', '2LP (gap 2f)', 2),        # stored gap + 3
    ([R('2HP', 'first press'), R('5MP', 'gapped', gap=3)], 'other', '5MP (gapped, gap 6f)', 6),          # by kind: a late button
    ([R('2HP', 'first press'), R('2MP'), R('Drive Rush', 'approach', 'approach'), R('2HP')], 'frame trap + DR', '2MP~DRC (gap 5f)', 5),
    ([R('2HP', 'first press'), R('2HP', startup=10)], 'stagger', '2HP (gap 8f)', 8),                    # pressed at once: 10 - 1 - 1
    ([R('2HP', 'first press'), R('2HP', 'gapped', gap=5)], 'stagger', '2HP (gap 8f)', 8),               # stored gap (vs a 4f button) + 3
    ([R('2HP', 'first press'), R('Throw attempt', 'throw', 'throw')], 'throw', 'throw', None),
    ([R('2HP', 'first press', follow='shimmy')], 'shimmy', 'shimmy', None),
    ([R('2HP', 'first press', follow='walk forward')], 'other', 'walk forward', None),
    ([R('2HP', 'first press'), R('2MK')], 'other', '2MK', None),
])
def test_classify(rows, option, label, gap):
    assert O.classify(rows, 0, 1) == (option, label, gap)


def test_stagger_gap_uses_the_advantage():
    assert O.classify([R('2HP', 'first press'), R('2HP', startup=10)], 0, 5)[2] == 4     # after a Drive Rush (+5)


@pytest.mark.parametrize('move, adv, option, gap', [
    ('5LP', 1, 'frame trap', 2), ('5LP', 3, 'gap 0', 0), ('5MP', 5, 'gap 0', 0),   # T9: gap 0 is its own class
    ('5LP', 4, 'true blockstring', -1), ('2LP', 5, 'true blockstring', -2),
    ('5MP', 4, 'frame trap', 1), ('5MP', 6, 'true blockstring', -1), ('2MP', 1, 'frame trap', 5),
])
def test_true_blockstring_rule(move, adv, option, gap):
    # shog's T4: gap = startup - 1 - advantage; below 0 the follow-up connects while the defender is still in blockstun
    opt, label, g = O.classify([R('2HP', 'first press'), R(move)], 0, adv)
    assert (opt, g) == (option, gap) and label == f'{move} (gap {gap}f)'


def test_chained_light_is_always_a_frame_trap():
    # shog 2026-12-17: a light chained from a light frame traps whatever the gap formula says (5LP > 5LP at +4 would be -1)
    assert O.is_chain(R('5LP'), R('5LP')) and O.is_chain(R('2LP'), R('5LP'))
    assert not O.is_chain(R('2HP'), R('5LP'))                 # 2HP is no light: the gap rule applies
    assert not O.is_chain(R('5LP'), R('5LP', 'frame trap'))   # pressed after the defender was free: a link, judged by its gap
    assert not O.is_chain(R('5LP'), R('5MP'))
    assert O.classify([R('5LP', 'first press'), R('5LP')], 0, 4) == ('frame trap', '5LP (chain)', -1)
    assert O.classify([R('2HP', 'first press'), R('5LP')], 0, 4)[0] == 'true blockstring'


def test_gap_zero_is_its_own_class():
    # shog's T9: neither a true blockstring nor a frame trap; like TB in the model: shows nothing, not a flow option
    assert O.classify([R('2HP', 'first press'), R('5LP', 'frame trap', gap=-3)], 0, 1)[:2] == ('gap 0', '5LP (gap 0f)')   # measured
    assert O.shown_of('gap 0', R('2HP'), R('5LP', result='hit', hit_kind='counter hit')) is None
    assert not O.followed('gap 0', ('frame trap',))
    assert O.step_pick([('frame trap', 'no early press'), ('gap 0', None)])[0] == ('stagger',)   # no step of its own
    assert O.step_pick([('frame trap', 'pressed early'), ('gap 0', None), ('frame trap', 'no early press')])[2] is False   # no 2-of-3 vote
    assert O.classify([R('5LP', 'first press'), R('5LP')], 0, 3)[0] == 'frame trap'   # a chained light stays a frame trap


def test_true_blockstring_with_drive_rush_and_likely_mark():
    rows = [R('2HP', 'first press'), R('2MP'), R('Drive Rush', 'approach', 'approach'), R('2HP')]
    assert O.classify(rows, 0, 8, 'likely') == ('true blockstring', '2MP~DRC (gap -2f?)', -2)   # inferred advantage: '?'
    assert O.classify([R('2HP', 'first press'), R('5LP', 'frame trap', gap=-2)], 0, 3, 'likely')[1] == '5LP (gap 1f)'   # measured gap: no '?'
    assert O.shown_of('true blockstring', R('2HP'), R('5LP')) is None
    assert not O.followed('true blockstring', ('frame trap',))
    assert O.step_pick([('true blockstring', None)])[0] == ('frame trap',)   # shows nothing: no step


def test_advantage_measured_when_plausible_else_the_executed_value():
    # T-121 (shog 2026-12-17, reverses T-115's T2): an inferred advantage is the setup's properly executed value, never the
    # measured mode; a measured value is what the defender faced and is kept as is
    assert O.advantage(dict(measured_adv=3, wiki_adv=1), 'H arrow > dash') == (3, 'measured')
    assert O.advantage(dict(measured_adv=1, wiki_adv=1), 'H arrow > dash') == (1, 'measured')    # late: still +1 for the class
    assert O.advantage(dict(measured_adv=-40, wiki_adv=5), 'Drive Rush') == (5, 'likely')        # mismeasure
    assert O.advantage(dict(measured_adv=None, wiki_adv=1), '5LK frame kill') == (4, 'likely')
    assert O.advantage(dict(measured_adv=None, wiki_adv=1), 'H arrow > dash') == (3, 'likely')   # the spec's value
    assert O.advantage(dict(measured_adv=None, wiki_adv=1), 'later press') == (1, 'likely')
    with pytest.raises(TypeError):                                                                 # no learned mode to pass in
        O.advantage(dict(measured_adv=None, wiki_adv=1), 'H arrow > dash', {'H arrow > dash': (1, 200)})
    assert [O.possible_adv(k) for k in ('H arrow > dash', '5LK frame kill', 'Drive Rush', 'first press')] == [3, 4, 5, 1]


def test_execution_note():
    assert O.execution_note(1, 'measured', 'H arrow > dash', 3) == 'late dash or 2HP: +1 measured, +3 possible'
    assert O.execution_note(2, 'measured', '5LK frame kill', 4) == 'late 5LK or 2HP: +2 measured, +4 possible'
    assert O.execution_note(3, 'measured', 'H arrow > dash', 3) is None          # done right
    assert O.execution_note(4, 'measured', 'H arrow > dash', 3) is None          # a meaty can add frames: still done right
    assert O.execution_note(3, 'likely', 'H arrow > dash', 3) is None            # inferred: the slip isn't guessed
    assert O.execution_note(1, 'measured', 'first press', 1) is None


def test_execution_stats_typical_and_done_right():
    rows = ([dict(setup_key='H arrow > dash', adv=1, adv_src='measured')] * 3 + [dict(setup_key='H arrow > dash', adv=3, adv_src='measured')]
            + [dict(setup_key='H arrow > dash', adv=4, adv_src='measured')] + [dict(setup_key='H arrow > dash', adv=3, adv_src='likely')] * 5
            + [dict(setup_key='Drive Rush', adv=5, adv_src='measured'), dict(setup_key='Drive Rush', adv=3, adv_src='measured')]
            + [dict(setup_key='first press', adv=2, adv_src='measured')])
    st = O.execution_stats(rows)
    assert st['H arrow > dash'] == dict(possible=3, typical=1, n=5, right=2)      # inferred rows don't count
    assert st['Drive Rush'] == dict(possible=5, typical=5, n=2, right=1)          # a tie: the higher value
    assert 'first press' not in st                                                # no timed setup


def test_low_measured_advantage_classifies_at_the_measured_value():
    # at the measured +1 a 5LP leaves a 2f gap (a frame trap); at the possible +3 it would have been gap 0
    rows = [R('2HP', 'first press'), R('5LP')]
    assert O.classify(rows, 0, *O.advantage(dict(measured_adv=1), 'H arrow > dash')) == ('frame trap', '5LP (gap 2f)', 2)
    assert O.classify(rows, 0, *O.advantage(dict(measured_adv=None), 'H arrow > dash'))[:2] == ('gap 0', '5LP (gap 0f?)')


def test_setup_of():
    rows = [R('Drive Rush', 'approach', 'approach'), R('2HP')]
    assert O.setup_of(rows, 1) == ('Drive Rush', 'Drive Rush')
    rows = [R('2MP', 'first press'), R('Drive Rush', 'approach', 'approach'), R('2HP')]
    assert O.setup_of(rows, 2) == ('Drive Rush', '2MP~Drive Rush')
    rows = [R('5LK', 'frame kill', 'whiff'), R('2HP', 'first press')]
    assert O.setup_of(rows, 1, 'Cammy Spiral Arrow (H)', None) == ('5LK frame kill', 'H arrow > 5LK frame kill')
    assert O.setup_of([R('2HP', 'first press')], 0, 'Cammy Spiral Arrow (H)', 'forward dash') == ('H arrow > dash', 'H arrow > dash')
    assert O.setup_of([R('2HP', 'first press'), R('2HP')], 1)[0] == 'later press'


@pytest.mark.parametrize('option, nx, shown', [
    ('frame trap', R('5LP', result='hit', hit_kind='counter hit'), 'pressed early'),
    ('frame trap', R('5LP'), 'no early press'),                        # E4: a blocked tight frame trap
    ('frame trap', R('5LP', result='hit', hit_kind='clean hit'), 'moved'),
    ('stagger', R('2HP', result='hit', hit_kind='counter hit'), 'delayed press'),
    ('stagger', R('2HP'), 'held'),
    ('stagger', R('2HP', result='got hit'), 'pressed early'),
    ('throw', R('Throw attempt', 'throw', 'throw'), 'held'),
    ('throw', R('Throw attempt', 'throw', 'teched'), 'tech'),
    ('throw', R('Throw attempt', 'throw', 'whiff'), 'moved'),
    ('other', R('2MK'), None),
])
def test_shown(option, nx, shown):
    assert O.shown_of(option, R('2HP'), nx) == shown


def test_shown_shimmy():
    assert O.shown_of('shimmy', R('2HP', end_reason='shimmy hit'), None) == 'tech'
    assert O.shown_of('shimmy', R('2HP', end_reason='no follow-up'), None) == 'held'


def test_flow_steps():
    assert O.step_pick([])[0] == ('frame trap',)
    assert O.step_pick([('frame trap', 'no early press')])[0] == ('stagger',)
    assert O.step_pick([('frame trap', 'pressed early')])[0] == ('frame trap',)
    assert O.step_pick([('frame trap', 'pressed early'), ('frame trap', 'no early press')])[0] == ('throw',)   # they stopped pressing
    assert O.step_pick([('frame trap', 'no early press'), ('stagger', 'held')])[0] == ('throw',)
    assert O.step_pick([('throw', 'tech')])[0] == ('stagger', 'shimmy')
    assert O.step_pick([('stagger', 'pressed early')])[0] == ('frame trap',)
    assert O.step_pick([('frame trap + DR', 'no early press')])[0] == ('stagger',)       # FT+DR is a frame trap for the flow
    assert O.step_pick([('other', None)])[0] == ('frame trap',)                           # nothing to read yet


def test_flow_update_two_of_last_three():
    pick, why, updated = O.step_pick([('throw', 'held'), ('frame trap', 'pressed early'), ('stagger', 'held')])
    assert (pick, updated) == (('throw',), True) and 'held shown 2 of the last 3' in why
    # only the last three count: two old 'held' and then two 'pressed early'
    pick, _, updated = O.step_pick([('throw', 'held'), ('throw', 'held'), ('frame trap', 'pressed early'), ('frame trap', 'pressed early')])
    assert (pick, updated) == (('frame trap',), True)


def test_mix_and_life_state_floor():
    prior = {'held': 0.5, 'press 0-2f': 0.3, 'press 3f+': 0.1, 'tech': 0.1}
    m, pick = O.mix(('throw',), prior)
    assert abs(sum(m.values()) - 1) < 1e-9 and pick == ('throw',) and max(m, key=m.get) == 'throw'
    m, pick = O.mix(('throw',), prior, risky=True)
    assert m['throw'] == pytest.approx(O.FLOOR) and m['stagger'] <= O.FLOOR and pick == ('frame trap',)
    assert abs(sum(m.values()) - 1) < 1e-9
    assert O.mix(('frame trap',), prior, updated=True)[0]['frame trap'] > O.mix(('frame trap',), prior)[0]['frame trap']


def test_followed():
    assert O.followed('frame trap + DR', ('frame trap',)) and O.followed('shimmy', ('stagger', 'shimmy'))
    assert not O.followed('other', ('frame trap',)) and not O.followed('throw', ('stagger',))


@pytest.mark.parametrize('last, kd, state', [
    (R('Throw attempt', 'throw', 'throw'), None, 'kd for'),            # a throw knocks down
    (R('5MP', result='hit'), True, 'kd for'),
    (R('5LP', result='hit'), False, 'turn for'),
    (R('2HP', result='got hit'), True, 'kd against'),
    (R('2HP', result='got hit'), False, 'turn against'),
    (R('5MP', end_reason='not plus'), None, 'turn against'),
    (R('5LK', result='whiff'), None, 'turn against'),
    (R('Throw attempt', 'throw', 'teched'), None, 'neutral'),
    (R('2HP', end_reason='no follow-up'), None, 'neutral'),
    (R('2HP', end_reason='shimmy hit'), True, 'kd for'),
])
def test_end_state(last, kd, state):
    assert O.end_state(last, kd) == state


def test_drive_bars():
    rows = [R('2HP', 'first press'), R('2MP'), R('Drive Rush', 'approach', 'approach'), R('2HP')]
    assert O.drive_bars(rows, 0) == 3                                  # Drive Rush cancel
    assert O.drive_bars([R('2HP', 'first press'), R('Drive Rush', 'approach', 'approach'), R('2HP')], 0) == 1   # 2HP can't cancel: raw
    assert O.drive_bars([R('5LK', 'frame kill', 'whiff'), R('Drive Rush', 'approach', 'approach'), R('2HP')], 0) == 1  # raw (after a whiff)


def test_after_block_class():
    assert O.ab_class('held', None, 1) == 'no early press shown'       # E4
    assert O.ab_class('held', None, 0) == 'held'
    assert O.ab_class('press', 2, 0) == 'press 0-2f' and O.ab_class('press', 3, 0) == 'press 3f+'
    assert O.ab_class('throw tech', 5, 0) == 'tech'


# ---------------------------------------------------------------- on a tiny sf6.db

CAL = {'oki_value': {'pooled': {'value': 400}, 'chars': {'Cammy': {'value': 550, 'source': 'char'}}},
       'drive_bar': {'pooled': {'value': 395}, 'chars': {'Cammy': {'value': 381, 'source': 'char'}}}}
OKI = ('set_key', 'replay_id', 'round', 'round_timer', 'attacker_id', 'defender_id', 'string_no', 'idx', 'move', 'startup',
       'wiki_adv', 'measured_adv', 'kind', 'gap', 'result', 'hit_kind', 'damage', 'end_reason', 'follow')


def _ins(con, table, **kw):
    con.execute(f"INSERT INTO {table} ({', '.join(kw)}) VALUES ({', '.join('?' * len(kw))})", list(kw.values()))


def _string(con, no, timer, rows, attacker=1, defender=2, replay='RPLA1', set_key='SETA'):
    for i, r in enumerate(rows, 1):
        d = dict(set_key=set_key, replay_id=replay, round=1, round_timer=timer, attacker_id=attacker, defender_id=defender,
                 string_no=no, idx=i, startup=None, wiki_adv=None, measured_adv=None, gap=None, result='blocked', hit_kind=None,
                 damage=0, end_reason=None, follow=None)
        d.update(r)
        _ins(con, 'oki_strings', **{k: d[k] for k in OKI})


@pytest.fixture
def flow_db(tiny_db):
    con, _ = tiny_db
    _ins(con, 'players', player_id=1, cfn_id='900001', name='P1-Test')
    _ins(con, 'players', player_id=2, cfn_id='900002', name='P2-Test')
    _ins(con, 'players', player_id=3, cfn_id='900003', name='P3-Test')
    _ins(con, 'sets', set_key='SETA', played_date='2026-01-02', focus_player_id=1, opp_player_id=2, focus_char='Cammy', opp_char='Ryu',
         focus_mr_start=1700, opp_mr_start=1700)
    _ins(con, 'games', replay_id='RPLA1', set_key='SETA', game_no=1, played_time='2026-01-02 20:00', p1_player_id=1, p2_player_id=2)
    _ins(con, 'sets', set_key='SETB', played_date='2026-01-02', focus_player_id=2, opp_player_id=3, focus_char='Ryu', opp_char='Ken')
    _ins(con, 'games', replay_id='RPLB1', set_key='SETB', game_no=1, played_time='2026-01-02 21:00', p1_player_id=2, p2_player_id=3)
    # 1: 2HP > 5LP tight, blocked: frame trap, no early press; one blocked 2HP and one after_block row -> linked (E2, E4)
    _string(con, 1, 90, [dict(move='2HP', kind='first press', measured_adv=1, follow='blockstring'),
                         dict(move='5LP', kind='blockstring', end_reason='not plus')])
    _ins(con, 'after_block', set_key='SETA', replay_id='RPLA1', round=1, round_timer=89, defender_id=2, attacker_id=1, move='2HP',
         attacker_continued=1, action='held', result='blocked again')
    # 2: H arrow > dash, 2HP > 2HP gapped (stagger, held) > nothing: two blocked 2HPs -> no link
    _string(con, 2, 70, [dict(move='2HP', kind='first press', follow='gapped'), dict(move='2HP', kind='gapped', gap=5, end_reason='no follow-up')])
    _ins(con, 'after_block', set_key='SETA', replay_id='RPLA1', round=1, round_timer=69, defender_id=2, attacker_id=1, move='2HP',
         attacker_continued=0, action='held', result='blocked again')
    _ins(con, 'wake_ups', set_key='SETA', replay_id='RPLA1', round=1, round_timer=70, frame=1000, attacker_id=1, defender_id=2,
         string_no=2, att_hp=9000)
    _ins(con, 'knockdowns', set_key='SETA', replay_id='RPLA1', round=1, round_timer=72, wake_frame=1000, attacker_id=1, defender_id=2,
         kd_move='Cammy Spiral Arrow (H)', frame_kill='forward dash')
    # 3: 2HP > throw lands (knockdown): the flow said throw (after stagger -> held)
    _string(con, 3, 50, [dict(move='2HP', kind='first press', follow='throw'),
                         dict(move='Throw attempt', kind='throw', result='throw', hit_kind='throw', damage=1200, end_reason='throw')])
    _ins(con, 'hits', set_key='SETA', replay_id='RPLA1', round=1, round_timer=50, attacker_id=1, victim_id=2, attacker_char='Cammy',
         victim_char='Ryu', damage=1200, knockdown='hard knockdown')
    # 4: low life: held showed 2 of the last 3 -> throw, but a punish counter would kill -> frame trap (risky by life state)
    _string(con, 4, 30, [dict(move='2HP', kind='first press', follow='blockstring'),
                         dict(move='5MP', kind='blockstring', result='hit', hit_kind='counter hit', damage=2000, end_reason='hit')])
    _ins(con, 'wake_ups', set_key='SETA', replay_id='RPLA1', round=1, round_timer=30, frame=3000, attacker_id=1, defender_id=2,
         string_no=4, att_hp=1000)
    _ins(con, 'hits', set_key='SETA', replay_id='RPLA1', round=1, round_timer=31, attacker_id=2, victim_id=1, attacker_char='Ryu',
         victim_char='Cammy', damage=2500, hit_kind='punish counter')
    # Ryu's turns: one opened at +1 (net 300) counts; one opened at -12 (really Cammy's punish, net -2000) doesn't
    for no, (adv, dmg) in enumerate(((1, 300), (-12, -2000)), 1):
        _ins(con, 'pressure_strings', set_key='SETA', replay_id='RPLA1', round=2, round_timer=60 - no, attacker_id=2, defender_id=1,
             string_no=no, idx=1, move='5MP', kind='opener', wiki_adv=adv, result='blocked', damage=0)
        _ins(con, 'pressure_strings', set_key='SETA', replay_id='RPLA1', round=2, round_timer=60 - no, attacker_id=2, defender_id=1,
             string_no=no, idx=2, move='2LP', kind='blockstring', result='hit', damage=dmg)
    con.commit()
    return con


def test_turn_values_count_turns_opened_at_even_or_better(flow_db):
    tv = O.turn_values(flow_db)
    assert tv['_pooled'][:2] == (300, 1)
    assert tv['Ryu'] == (300, 1, 'pooled')          # under MIN_TURN: the pooled value


def test_build_rows(flow_db):
    rows, ctx = O.build(flow_db, cal=CAL)
    by = {(x['string_no'], x['idx']): x for x in rows}
    assert len(rows) == 5
    a = by[(1, 1)]
    assert (a['option'], a['choice'], a['adv'], a['adv_src'], a['shown']) == ('frame trap', '5LP (gap 2f)', 1, 'measured', 'no early press')
    assert a['link']['cls'] == 'no early press shown'
    assert (a['pick'], a['followed'], a['reason']) == (('frame trap',), True, 'first 2HP')
    assert a['end'] == 'turn against' and a['ev'] == -300                            # minus Ryu's turn value
    b = by[(2, 1)]
    assert (b['option'], b['gap'], b['setup'], b['adv_src'], b['link']) == ('stagger', 8, 'H arrow > dash', 'likely', None)
    assert (b['pick'], b['followed']) == (('stagger',), True)                       # frame trap blocked -> stagger
    assert by[(2, 2)]['option'] == 'other' and by[(2, 2)]['setup'] == 'after 2HP'
    c = by[(3, 1)]
    assert (c['option'], c['shown'], c['pick'], c['followed']) == ('throw', 'held', ('throw',), True)
    assert c['end'] == 'kd for' and c['ev'] == 1200 + 550
    d = by[(4, 1)]
    assert d['risky'] and d['updated'] and d['pick'] == ('frame trap',) and d['followed']
    assert 'risky by life state' in d['reason'] and d['mix']['throw'] == pytest.approx(O.FLOOR)
    assert d['end'] == 'turn for' and d['ev'] == 2000 + 300            # no knockdown found: the turn is kept (Cammy: pooled turn value)
    assert ctx['drive_bar'] == 381


@pytest.fixture
def exec_db(flow_db):
    """flow_db + 22 heavy Spiral Arrow > dash 2HPs that measured: 20 at +1 (late) and 2 at +3 (done right), each > 5LP.
    20+ measured at +1 is what made T-115's T2 infer +1 for the unmeasured string 2."""
    con = flow_db
    for k in range(22):
        no, frame, timer = 10 + k, 10000 + 100 * k, 99 - k
        _string(con, no, timer, [dict(move='2HP', kind='first press', measured_adv=1 if k < 20 else 3, follow='blockstring'),
                                 dict(move='5LP', kind='blockstring', end_reason='not plus')], replay='RPLA1')
        _ins(con, 'wake_ups', set_key='SETA', replay_id='RPLA1', round=2, round_timer=timer, frame=frame, attacker_id=1, defender_id=2,
             string_no=no, att_hp=9000)
        _ins(con, 'knockdowns', set_key='SETA', replay_id='RPLA1', round=2, round_timer=timer + 2, wake_frame=frame, attacker_id=1,
             defender_id=2, kd_move='Cammy Spiral Arrow (H)', frame_kill='forward dash')
    con.commit()
    return con


def test_inferred_advantage_is_not_the_measured_mode(exec_db):
    rows, ctx = O.build(exec_db, cal=CAL)
    by = {(x['string_no'], x['idx']): x for x in rows}
    b = by[(2, 1)]                                                      # H arrow > dash, not measured
    assert (b['setup_key'], b['adv'], b['adv_src']) == ('H arrow > dash', 3, 'likely')   # T-115's T2 gave the mode, +1
    assert (b['setup_key'], b['adv'], b['adv_src'], b['possible'], b['exec_note']) == ('H arrow > dash', 3, 'likely', 3, None)
    late = by[(10, 1)]                                                  # measured +1: classed at +1, with the execution note
    assert (late['adv'], late['adv_src'], late['option'], late['gap']) == (1, 'measured', 'frame trap', 2)
    assert late['exec_note'] == 'late dash or 2HP: +1 measured, +3 possible'
    right = by[(30, 1)]                                                 # measured +3: gap 0, done right
    assert (right['adv'], right['option'], right['gap'], right['exec_note']) == (3, 'gap 0', 0, None)
    assert ctx['execution']['H arrow > dash'] == dict(possible=3, typical=1, n=22, right=2)


def test_execution_in_the_report(exec_db):
    rep = O.report(exec_db, set_key='SETA', cal=CAL)
    t = O.text(rep)
    assert 'H arrow > dash: possible +3, typical +1 (22 measured), done right 2 of 22; these: done right 2 of 22' in t
    assert 'Execution: 20 of 22 measured 2HPs after a timed setup lost frames (H arrow > dash 20 of 22)' in t
    assert 'late dash or 2HP: +1 measured, +3 possible' in t and ' Execution' in t.split('\n')[5]   # the table's column
    j = O.as_json(rep)
    assert j['context']['execution']['H arrow > dash']['typical'] == 1 and j['context']['setup_adv']['H arrow > dash'] == 3
    assert any(r['exec_note'] for r in j['rows'])
    allt = O.text(O.report(exec_db, everyone=True, cal=CAL))
    assert 'done right 2 of 22\n' in allt and 'these:' not in allt


def test_report_text_and_coverage(flow_db):
    rep = O.report(flow_db, set_key='SETA', cal=CAL)
    assert len(rep['rows']) == 5 and all(x['opponent'] == 'P2-Test' for x in rep['rows'])
    t = O.text(rep)
    assert t.startswith('2HP flow: P1-Test, set SETA: 5 blocked oki 2HP')
    assert 'linked (after_block, unambiguous only) 1 of 5 (20%)' in t
    assert 'early read' in t and 'Misses' in t and 'risky by life state' in t
    assert O.as_json(rep)['rows'][0]['option'] == 'frame trap'


def test_no_cammy_no_section(flow_db):
    rep = O.report(flow_db, set_key='SETB', cal=CAL)
    assert rep['none'] and 'no 2HP flow section' in O.text(rep)


def test_prior_pools_bands_then_falls_back_to_all_moves(flow_db):
    con = flow_db
    con.execute('DELETE FROM after_block')
    for act, fu, mv in (('press', 1, '2HP'), ('held', None, '2HP'), ('jump', 4, '5MP')):
        _ins(con, 'after_block', set_key='SETA', replay_id='RPLA1', round=1, round_timer=10, defender_id=2, attacker_id=1, move=mv,
             attacker_continued=0, action=act, frames_until=fu)
    _ins(con, 'after_block', set_key='SETA', replay_id='RPLA1', round=1, round_timer=9, defender_id=2, attacker_id=1, move='2HP',
         attacker_continued=1, action='held')                               # not free: left out of the prior
    p = O.priors(con, min_n=2)['1601-1799']
    assert (p['n'], p['source'], p['bands']) == (2, 'blocked 2HP', ['1601-1799']) and p['share'] == {'press 0-2f': 0.5, 'held': 0.5}
    p = O.priors(con, min_n=3)['1601-1799']
    assert (p['n'], p['source']) == (3, 'all blocked moves') and p['share']['jump'] == pytest.approx(1 / 3)
    _ins(con, 'player_flags', player_id=2, flag='notable')
    assert O.priors(con, min_n=2)['notable']['n'] == 2
