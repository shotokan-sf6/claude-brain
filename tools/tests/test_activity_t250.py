"""T-250 (2026-12-26): Active on wake-up / Active under pressure from stored tables (shotokan/activity.py, ingest step 'activity').

Every test fails on the code before it: the module, the step and the metrics did not exist. They pin what counts as a decision
(distance, true blockstrings, the player's own turn, -1 / -2 after a light that chains or not, gaps of 1-2 frames), what counts as
active (the first 12 frames), and the repairs: throw techs and beaten presses the tables call blocking, and the exit a Drive
Reversal leaves behind; and that none of it reaches the publish copy. Synthetic players only.
"""
import pytest

from shotokan import activity as AC
from shotokan import metrics as M


@pytest.mark.parametrize('option, frames, result, hit_kind, kind', [
    ('block', None, 'blocked', None, None),
    ('block', None, 'throw', 'throw', None),              # thrown while blocking: not active
    ('block', None, 'teched', None, 'tech'),              # the hold started before the tech showed
    ('block', None, 'hit', 'counter hit', 'unseen'),      # a press beaten on its first frame
    ('block', None, 'hit', 'clean hit', None),            # blocked the wrong way
    ('tech', 5, 'hit', 'counter hit', 'tech'),
    ('normal', 12, None, None, 'button'),
    ('normal', 13, None, None, None),                     # too late: waited
    ('invrev', 0, None, None, 'reversal'), ('drev', 0, None, None, 'drev'), ('nonrev', 0, None, None, 'special'),
    ('parry', 0, None, None, 'parry'), ('backdash', 0, None, None, 'backdash'), ('iair', 0, None, None, 'jump')])
def test_wake_kind(option, frames, result, hit_kind, kind):
    assert AC.wake_kind(option, frames, result, hit_kind) == kind


@pytest.mark.parametrize('continued, measured, reference, gap, chains, sit', [
    (1, None, -6, None, False, 'pr'), (0, 3, None, None, False, 'pr'), (0, 0, None, None, False, 'pr'), (0, None, 2, None, False, 'pr'),
    (0, 2, -8, None, False, 'pr'), (1, None, -6, 3, False, 'pr'),
    (0, -1, None, None, True, 'pr'), (0, -2, 1, None, True, 'pr'),         # after a light that chains
    (0, -1, None, None, False, 'turn'), (0, -2, 1, None, False, 'turn'),   # after anything else: the player's own turn
    (0, -3, None, None, True, 'turn'), (0, None, -12, None, False, 'turn'),
    (1, None, None, 1, False, 'tg'), (0, 3, None, 2, False, 'tg'),         # too short for a button
    (0, None, None, None, False, None), (0, 77, None, None, False, None)])  # a stopped blockstun counter
def test_exit_situation(continued, measured, reference, gap, chains, sit):
    assert AC.exit_situation(continued, measured, reference, gap, chains) == sit


@pytest.mark.parametrize('action, move, frames, result, contact, kind', [
    ('held', None, None, 'blocked again', 5, None), ('held', None, None, 'teched', 12, 'tech'), ('held', None, None, 'got counter hit', 1, 'unseen'),
    ('held', None, None, 'teched', 13, None), ('held', None, None, 'got counter hit', 35, None),   # long after the pressure: no choice made in it
    ('held', None, None, 'got counter hit', None, None),
    ('held', None, None, 'thrown', 3, None), ('press', '2LP', 0, 'hit first', None, 'button'), ('press', '2LP', 13, 'hit first', None, None),
    ('press', 'Drive Impact', 2, 'nothing', None, 'di'), ('press', 'Hadoken (H)', 0, 'nothing', None, 'special'),
    ('press', 'Shoryuken (OD)', 0, 'hit first', None, 'reversal'), ('throw tech', 'Throw attempt', 4, 'thrown', 6, 'tech'),
    ('jump', None, 1, 'nothing', None, 'jump'), ('backdash', 'Backdash', 0, 'nothing', None, 'backdash'), ('parry', None, 0, 'nothing', None, 'parry')])
def test_exit_kind(monkeypatch, action, move, frames, result, contact, kind):
    from shotokan import invuln
    monkeypatch.setattr(invuln, 'reversal_class', lambda char, label, level=None: 'invincible' if label == 'Shoryuken (OD)' else 'none')
    assert AC.exit_kind('Ryu', action, move, frames, result, contact) == kind


def test_chainable(monkeypatch):
    from shotokan import capcom as CC
    row = lambda i, note, cancel='C': dict(section='Normal Moves', input=i, raw=dict(cancel=cancel, misc=note))
    monkeypatch.setattr(CC, 'load', lambda char, cc_dir=None: dict(moves=[row('5LP', 'Can be rapid canceled'), row('5LK', ''), row('2LK', '', ''),
                                                                         row('2LP', '')]) if char == 'Testa' else None)
    m = lambda i, v: dict(input=i, cancels=dict(value=v))
    monkeypatch.setattr(CC, '_mf', lambda path=None: dict(characters={'Testa': {'1': [
        m('2LK', 'normal 90'), m('5LK', 'special 80, normal 9'), m('2LP', 'special 412, normal 65')]}}))
    AC._chains.cache_clear()
    try:
        assert AC.chainable('Testa', '5LP') is True and AC.chainable('Testa', '5LP (1+ drink)') is True   # Capcom's note
        assert AC.chainable('Testa', '2LK') is True                       # no note, but it chains in the captures
        assert AC.chainable('Testa', '5LK') is False                      # cancels into specials only
        assert AC.chainable('Testa', '2LP') is False                      # 65 of 477: another state's chain, not the light's own
        assert not any(AC.chainable('Testa', x) for x in ('2MP', '5LP~LP', 'Name (5LP~LP)', 'j.LK', '4LK', None))
        assert AC.chainable('Nobody', '5LP') is None                      # no frame data
    finally:
        AC._chains.cache_clear()


@pytest.fixture(autouse=True)
def _lights(request, monkeypatch):
    if request.node.name != 'test_chainable': monkeypatch.setattr(AC, 'chainable', lambda char, move: move == '2LP')


def _db(con):
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S1'), ('S2')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES "
                "('S1', 'R1', 1, 1, 2, 'Cammy', 'Ryu'), ('S1', 'R2', 2, 2, 1, 'Ryu', 'Cammy'), ('S2', 'R3', 1, 1, 2, 'Cammy', 'Ryu')")
    for rid, t, dist in (('R1', 80, 1.0), ('R1', 70, 1.0), ('R1', 60, 4.0), ('R1', 50, 1.0), ('R1', 49, 1.0), ('R1', 40, 1.0), ('R3', 50, 1.0)):
        con.execute("INSERT INTO round_states (set_key, replay_id, round, frame, round_timer, trigger, dist) VALUES (?, ?, 1, ?, ?, 'tick', ?)",
                    ('S2' if rid == 'R3' else 'S1', rid, 6000 - 60 * t, t, dist))

    def wake(sk, rid, t, dist, opt, fr=None, sn=None, d=1):
        con.execute('INSERT INTO wake_ups (set_key, replay_id, round, round_timer, defender_id, attacker_id, distance, def_option, def_frames, string_no) '
                    'VALUES (?, ?, 1, ?, ?, ?, ?, ?, ?, ?)', (sk, rid, t, d, 3 - d, dist, opt, fr, sn))
    wake('S1', 'R1', 90, 1.0, 'block')                     # blocks
    wake('S1', 'R1', 85, 1.0, 'block', sn=1)               # techs the throw
    wake('S1', 'R1', 75, 2.5, 'normal', 3)                 # button
    wake('S1', 'R1', 65, 2.6, 'fjump', 0)                  # too far away to be a decision
    wake('S1', 'R2', 30, 1.0, 'drev', 0)                   # Drive Reversal on wake-up
    wake('S1', 'R2', 20, 1.0, 'parry', 0, d=2)             # the opponent's
    wake('S2', 'R3', 90, 1.0, 'backdash', 0)               # another set
    con.execute("INSERT INTO oki_strings (set_key, replay_id, attacker_id, defender_id, string_no, idx, kind, result) VALUES "
                "('S1', 'R1', 2, 1, 1, 1, 'frame kill', 'whiff'), ('S1', 'R1', 2, 1, 1, 2, 'first press', 'teched')")

    def out(t, cont, meas, act, mv=None, fr=None, res='nothing', rid='R1', sk='S1', blk='5MP', nc=None, gap=None):
        con.execute('INSERT INTO after_block (set_key, replay_id, round, round_timer, defender_id, attacker_id, attacker_continued, measured_adv, '
                    'action, action_move, frames_until, result, move, next_contact, gap) VALUES (?, ?, 1, ?, 1, 2, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                    (sk, rid, t, cont, meas, act, mv, fr, res, blk, nc, gap))
    out(80, 1, None, 'press', '2LP', 0, 'got hit')         # presses into a gap
    out(80, 0, 2, 'held', res='blocked again')             # holds against plus
    out(70, 0, 3, 'press', '2LP', 20)                      # waits first
    out(70, 0, -2, 'press', '2LP', 0)                      # -2 after a medium: the player's own turn
    out(70, 0, -2, 'held', blk='2LP')                      # -2 after a light that chains: still pressure
    out(70, 1, None, 'held', res='got counter hit', nc=35) # hit long after: waited
    out(70, 1, None, 'held', res='blocked again', nc=2, gap=2)   # a gap only a reversal fits
    out(70, 1, None, 'press', 'Shoryuken (OD)', 0, 'hit first', gap=1)
    out(70, 0, -7, 'press', '2LP', 0)                      # the player's own turn
    out(60, 1, None, 'press', '2LP', 0)                    # too far away
    out(49, 1, None, 'press', '2LP', 0)                    # the exit the Drive Reversal at 50 leaves behind: no decision
    out(40, 1, None, 'held', res='teched', nc=2)           # techs a throw: a throw tech fits any gap
    out(50, 1, None, 'jump', None, 0, rid='R3', sk='S2')
    for sk, rid, t in (('S1', 'R1', 50), ('S1', 'R2', 30)):   # out of blockstun; the wake-up one again as a press
        con.execute("INSERT INTO press_outcomes (set_key, replay_id, player_id, round, round_timer, ctx, move, dist) VALUES (?, ?, 1, 1, ?, 'x', 'Drive Reversal', 1.0)", (sk, rid, t))


WANT = {'act_wk_n': 4, 'act_wk_on': 3, 'act_wk_tech': 1, 'act_wk_button': 1, 'act_wk_drev': 1,
        'act_pr_n': 7, 'act_pr_on': 3, 'act_pr_button': 1, 'act_pr_tech': 1, 'act_pr_drev': 1,
        'act_tg_n': 2, 'act_tg_reversal': 1, 'act_turn_n': 2, 'act_turn_on': 2}


def _stored(con, sk, pid):
    return {k: v for k, v in con.execute("SELECT metric, value FROM set_stats WHERE set_key = ? AND player_id = ? AND metric LIKE 'act\\_%' ESCAPE '\\'", (sk, pid))}


@pytest.fixture
def od_dp(monkeypatch):
    from shotokan import invuln
    monkeypatch.setattr(invuln, 'reversal_class', lambda char, label, level=None: 'invincible' if label == 'Shoryuken (OD)' else 'none')


def test_store_and_fill_all(tiny_db, od_dp):
    con, _ = tiny_db
    _db(con)
    AC.store(con, 'S1')
    assert _stored(con, 'S1', 1) == WANT
    assert _stored(con, 'S1', 2) == {'act_wk_n': 1, 'act_wk_on': 1, 'act_wk_parry': 1, 'act_pr_n': 0, 'act_pr_on': 0,
                                     'act_tg_n': 0, 'act_turn_n': 0, 'act_turn_on': 0}
    assert _stored(con, 'S2', 1) == {}                      # the other set is left alone
    con.execute("INSERT INTO set_stats VALUES ('S1', 1, 'act_wk_jump', 9)")   # an old kind goes on a re-store
    con.execute("INSERT INTO set_stats VALUES ('S1', 1, 'active_frames', 5)")
    assert AC.fill_all(con)[0] == 2
    assert _stored(con, 'S1', 1) == WANT and _stored(con, 'S2', 1)['act_wk_backdash'] == 1 and _stored(con, 'S2', 1)['act_pr_jump'] == 1
    assert con.execute("SELECT value FROM set_stats WHERE metric = 'active_frames'").fetchone() == (5,)
    g = dict(con.execute("SELECT replay_id, value FROM game_stats WHERE player_id = 1 AND character = 'Cammy' AND metric = 'act_wk_n'"))
    assert g == {'R1': 3, 'R2': 1, 'R3': 1}


def _frames(def_track, att_track):
    """Two players' frames: tracks of (state, blockstun, action name) per frame."""
    ids = {}; aid = lambda s, n: ids.setdefault((s, n), len(ids) + 1)
    fr = []
    for i, ((ds, bs, dn), (as_, _, an)) in enumerate(zip(def_track, att_track)):
        mk = lambda s, st, b, n: dict(act_st_name=st, blockstun=b, action_id=aid(s, n), action_frame=i, posX=0.0)
        fr.append(dict(i=i, round=0, round_timer=90, p1=mk('p1', as_, 0, an), p2=mk('p2', ds, bs, dn)))
    names = {s: {'%04d' % v: n for (s2, n), v in ids.items() if s2 == s} for s in ('p1', 'p2')}
    return fr, names


@pytest.mark.parametrize('after, press, want', [
    ([('DEF', 9, 'BLOCK')], 'ATK_5LP', (2, 2)),                      # a strike blocked again after 2 free frames
    ([('HOLD', 0, 'HELD')], 'NGA_FRONT', (2, None)),                 # a throw: no gap
    ([('ATCK', 0, 'DP')] * 40, 'ATK_5LP', (None, 1)),                # the player acts through it: from the press and its startup (4)
    ([('STAND', 0, 'IDLE')] * 40, None, (None, None))])              # nothing comes
def test_next_attack(monkeypatch, after, press, want):
    import shared_core_analyze as A, shared_core_turns as T
    monkeypatch.setattr(T, '_timing', lambda *a: (4, 2)); monkeypatch.setattr(A, 'frame_data', lambda char: {})
    monkeypatch.setattr(A, '_same_move', lambda a, b: a == b)
    free = 2 if len(after) == 1 else 0
    d = [('DEF', 5, 'BLOCK')] * 4 + [('STAND', 0, 'IDLE')] * free + after + [('STAND', 0, 'IDLE')] * 10
    k = 4                                                            # the attacker's next press begins 2 frames before the exit
    a = [('ATCK', 0, 'ATK_5MP')] * (k - 2) + [('ATCK', 0, press)] * 30 if press else [('STAND', 0, 'IDLE')] * 60
    fr, names = _frames(d, a[:len(d)] + [('STAND', 0, 'IDLE')] * max(0, len(d) - len(a)))
    lab = lambda n, char: {'ATK_5LP': '5LP', 'ATK_5MP': '5MP', 'NGA_FRONT': 'Throw attempt'}.get(n, n)
    assert T.next_attack(fr, 'p1', 'p2', k, 0, names, {'p1': 'Testa', 'p2': 'Testa'}, A.mname, lab, None) == want


def test_nothing_reaches_the_publish_copy(tiny_db):
    """Before, a set's page and the MCP's get_set handed out every stored act_* counter."""
    from shotokan import publishing as P
    con, path = tiny_db
    _db(con); AC.fill_all(con)
    con.execute("INSERT INTO set_stats VALUES ('S1', 1, 'throws_landed', 3)"); con.commit()
    assert con.execute('SELECT COUNT(gap) FROM after_block').fetchone()[0] == 2
    with P.snapshot_copy(path) as src:
        import sqlite3
        c = sqlite3.connect(src)
        for t in ('set_stats', 'game_stats'): assert not c.execute(f"SELECT 1 FROM {t} WHERE metric LIKE 'act\\_%' ESCAPE '\\'").fetchall()
        assert c.execute("SELECT value FROM set_stats WHERE metric = 'throws_landed'").fetchone() == (3,)
        assert c.execute('SELECT COUNT(gap), COUNT(next_contact) FROM after_block').fetchone() == (0, 0)
        assert c.execute('SELECT COUNT(*) FROM after_block').fetchone()[0] == con.execute('SELECT COUNT(*) FROM after_block').fetchone()[0]
        c.close()
    assert _stored(con, 'S1', 1)                             # sf6.db keeps them


def test_text_shows_both_rates_and_the_sample_note(tiny_db, od_dp):
    con, _ = tiny_db
    _db(con); AC.fill_all(con)
    t = AC.text(con, 1)
    assert 'Active on wake-up: 80.0% of 5' in t and 'Active under pressure: 50.0% of 8' in t and 'Reversal through a gap of 1 or 2 frames (%): 50.0% of 2' in t and 'under 16 sets, not steady yet' in t


def test_metrics_and_step():
    t = M.pooled([dict(act_wk_n=4, act_wk_on=3, act_wk_tech=1), dict(act_wk_n=6, act_wk_on=1)])
    assert M.compute('active_wakeup_pct', t) == 40 and M.compute('active_wakeup_tech_pct', t) == 10   # pooled, not a mean of sets
    assert M.compute('active_wakeup_jump_pct', t) == 0 and M.compute('active_pressure_pct', t) is None
    mine = [m for m in M.ALL if any(k.startswith('act_') for k in m.stored())]
    assert {m.num for m in mine} | {m.den for m in mine if m.den} == set(AC.KEYS)     # every counter has its metric
    for m in mine:
        assert m.key in M.INTERNAL and m.group in ('Defense', 'Base') and m.better is None
        assert not any(w in (m.label + m.meaning).lower() for w in ('gambl', 'risk', 'sean'))
    assert M.get('active_wakeup_pct').label == 'Active on wake-up (%)' and M.get('active_pressure_pct').label == 'Active under pressure (%)'
    from shotokan.review import ingest
    names = [s[0] for s in ingest.STEPS]
    assert names.index('activity') > max(names.index(x) for x in ('reversal', 'timeline', 'extras')) and ingest.STEPS[names.index('activity')][2] is False


def test_strip_private_refuses_the_real_database(tiny_db, monkeypatch):
    from shotokan import publishing as P
    con, db = tiny_db
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'A-Test')"); con.commit()
    monkeypatch.setattr(P.paths, 'DB', db)
    with pytest.raises(ValueError, match='not a publish copy'): P.strip_private(db)
