"""T-331: the second prediction (MR + head to head + matchup + form) stored beside the MR one. Made-up players and games."""
import contextlib
import json
import sqlite3

import pytest

from shotokan import store
from shotokan.review import trial

A, B = dict(name='P1-Test', cfn='11', char='Ryu', mr=1500), dict(name='P2-Test', cfn='12', char='Ken', mr=1500)


@pytest.fixture
def db(tmp_path):
    p = str(tmp_path / 't331.db'); con = store.connect(p); con.execute('PRAGMA foreign_keys=OFF')
    con.executemany('INSERT INTO players (player_id, cfn_id, name) VALUES (?,?,?)', [(1, '11', 'P1-Test'), (2, '12', 'P2-Test'), (3, '13', 'P3-Test')])

    def game(n, up, a=1, b=2, ca='Ryu', cb='Ken', won=1, mr=(1500, 1500), excluded=None, listed=False):
        k, r = f'S{n}', f'TST{n:06d}'
        con.execute('INSERT INTO sets (set_key, ranked, excluded) VALUES (?,1,?)', (k, excluded))
        con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char, p1_mr, p2_mr, winner_player_id) VALUES (?,?,1,?,?,?,?,?,?,?)', (r, k, a, b, ca, cb, *mr, won))
        if up:
            con.execute('INSERT INTO captures (replay_id, path, uploaded_at) VALUES (?,?,?)', (r, r, up))
    yield con, game
    con.close()


def test_no_history_leaves_mr_alone_and_says_what_is_missing(db):
    con, _ = db
    r = trial.second(con, A, B, '2026-12-20 10:00')
    assert (r['h2h_games'], r['matchup_games'], r['form_games']) == (0, 0, [0, 0]) and r['winner'] is None and r['focus_chance'] == r['focus_chance_mr'] == .5
    assert trial.second(con, dict(A, mr=1540), dict(B, cfn='999'), '2026-12-20 10:00')['winner'] == 'P1-Test'


def test_only_games_uploaded_before_the_set_count(db):
    con, game = db
    game(1, '2026-12-20 09:59'); game(2, '2026-12-20 10:00'); game(3, '2026-12-21 08:00'); game(4, None); game(5, '2026-12-20 09:00', excluded='1v1me')
    r = trial.second(con, A, B, '2026-12-20T10:00:30')
    assert (r['h2h_games'], r['matchup_games'], r['form_games']) == (1, 1, [1, 1]) and r['winner'] == 'P1-Test' and r['focus_chance'] > .5


def test_both_sides_give_mirrored_chances(db):
    con, game = db
    game(1, '2026-12-19 09:00', won=2, mr=(1600, 1500)); game(2, '2026-12-19 10:00', a=2, b=3, ca='Ken', cb='Ryu', won=2); game(3, '2026-12-10 10:00', a=2, b=1, ca='Ken', cb='Ryu', won=2)
    x, y = trial.second(con, dict(A, mr=1530), B, '2026-12-20 10:00'), trial.second(con, B, dict(A, mr=1530), '2026-12-20 10:00')
    assert x['focus_chance'] + y['focus_chance'] == pytest.approx(1, abs=2e-4) and x['h2h_games'] == y['h2h_games'] == 2 and x['form_games'] == [1, 2] and y['form_games'] == [2, 1]
    assert x['focus_chance_mr'] > .5 > x['focus_chance'], 'losses against a lower MR outweigh 30 MR'


def test_form_keeps_ten_games_of_three_days_and_a_mirror_has_no_matchup(db):
    con, game = db
    for n in range(1, 13):
        game(n, f'2026-12-19 {n:02d}:00', b=3, cb='Ryu')
    game(20, '2026-12-16 10:00', b=3)
    h, m, f, n = trial.features(con, 1, 2, 'Ryu', 'Ken', '2026-12-20 10:00')
    assert n['form_games'] == [10, 0] and f == pytest.approx(5 / 15)
    assert trial.features(con, 1, 3, 'Ryu', 'Ryu', '2026-12-20 10:00')[1] == 0


def test_missing_time_or_mr_is_stored_and_a_failure_never_stops_the_review(db):
    con, _ = db
    assert trial.safe(con, A, B, None)['skipped'] == 'no upload time'
    assert trial.safe(con, A, dict(B, mr=None), None)['skipped'] == 'no upload time and no MR'
    assert trial.safe(con, A, dict(B, mr=-1), '2026-12-20 10:00')['skipped'] == 'no MR'
    with contextlib.closing(sqlite3.connect(':memory:')) as empty:
        assert trial.safe(empty, A, B, '2026-12-20 10:00')['skipped'].startswith('error: OperationalError')


def test_the_weights_are_the_ones_fixed_for_version_1():
    assert trial.VERSION == 1 and [round(c, 4) for c in trial.chances(40)] == [round(c, 4) for c in (0.5979, 0.5960)]
    assert sum(trial.chances(-300, -.5, -.02, -.1)) + sum(trial.chances(300, .5, .02, .1)) == pytest.approx(2)
    assert json.dumps(trial.WEIGHTS)


@pytest.mark.parametrize('ranked', [True, False])
def test_the_queue_stores_it_beside_an_unchanged_mr_prediction(tmp_path, monkeypatch, ranked, capsys):
    import paths
    from shotokan.review import folder as FD, queue as Q
    p = str(tmp_path / 'q.db'); store.connect(p).close(); monkeypatch.setattr(paths, 'DB', p); got = []
    man = dict(players=[dict(name='P1-Test', mr=1540, control=0), dict(name='P2-Test', mr=1500, control=0)], mr_odds={'P1-Test': dict(game=.557, ft2=.585)})
    monkeypatch.setattr(FD, 'manifest', lambda D, i: man); monkeypatch.setattr(Q, '_reuse_prediction', lambda *a: None); monkeypatch.setattr(FD, 'predict', lambda D, spec: got.append(json.loads(json.dumps(spec))))
    s = dict(ids=['TST000001', 'TST000002'], focus_cfn='11', opp_cfn='12', fc='Ryu', oc='Ken', times=['2026-12-20 10:00', '2026-12-20 10:05'], before='2026-12-21 00:00', ranked=ranked)
    Q._predict(s, str(tmp_path), 'P1-Test'); spec = got[0]
    assert spec['winner'] == 'P1-Test' and ('second' in spec) is ranked
    if ranked:
        assert spec['second']['before'] == '2026-12-20 10:00' and spec['second']['winner'] == 'P1-Test' and spec['second']['focus_chance_mr'] == .5979
    assert 'second' not in capsys.readouterr().out + spec['inputs'] + spec['seen_before_writing']
