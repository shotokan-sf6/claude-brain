"""The round win-chance model (T-12 step 2, shog 2026-12-19; shotokan/winchance.py).

Pins: antisymmetry (P(p1) + P(p2) = 1, exactly 50% at an even state, swapping the players swaps P), more own health never
lowers P (at every timer), the sign of a swing (a combo raises the attacker's P, a burnout lowers the burnt-out player's),
the per-game context (rounds to win, game point in an FTn set), and a fit round-trip on a tiny_db filled with synthetic
rounds drawn from known weights: the fit recovers their signs, the file gets a new current version, and p() reads it back.
Synthetic rows only."""
import json, math, random

import pytest

from shotokan import winchance as W

COEF = dict(hd=3.36, hd_el=-0.19, hd_el2=3.18, drive_d=0.034, burnout_d=-0.13, super_d=0.082, lvl3_d=0.022, corner_d=-0.30,
            rpt_d=0.26, gpt_d=0.26)
WEIGHTS = dict(version=1, coef=COEF)


def S(**kw):
    """A round_states row: both players at full health, 3 Drive bars, 1 super bar, midscreen, 0-0, @50."""
    r = dict(round=1, frame=100, round_timer=50, trigger='tick', side=None, detail=None, value=None, winner=None)
    for s in ('p1', 'p2'):
        r.update({f'{s}_hp': 10000, f'{s}_hp_max': 10000, f'{s}_drive': 30000, f'{s}_burnout': 0, f'{s}_super': 10000,
                  f'{s}_cornered': 0, f'{s}_rounds': 0})
    r.update(kw)
    return r


def swap(r):
    out = dict(r)
    for k, v in r.items():
        if k.startswith('p1_'): out['p2_' + k[3:]] = v
        if k.startswith('p2_'): out['p1_' + k[3:]] = v
    if r.get('side') in ('p1', 'p2'): out['side'] = 'p2' if r['side'] == 'p1' else 'p1'
    return out


# ---------------------------------------------------------------- antisymmetry

def test_even_state_is_fifty_fifty():
    assert W.p(S(), weights=WEIGHTS) == pytest.approx(0.5, abs=1e-12)


@pytest.mark.parametrize('kw', [dict(p1_hp=4000), dict(p2_drive=0, p2_burnout=1), dict(p1_super=30000, p2_cornered=1),
                                dict(p1_rounds=1, p1_hp=7500, round_timer=12), dict(p2_hp=1, p1_drive=60000)])
def test_p1_plus_p2_is_one_and_swapping_swaps(kw):
    r = S(**kw)
    a, b = W.p_pair(r, weights=WEIGHTS)
    assert a + b == pytest.approx(1.0, abs=1e-12)
    assert W.p(swap(r), weights=WEIGHTS) == pytest.approx(b, abs=1e-12)


def test_game_point_is_antisymmetric_too():
    r = S()
    assert W.p(r, dict(rtw=2, p1_gpt=1, p2_gpt=0), WEIGHTS) > 0.5
    assert W.p(r, dict(rtw=2, p1_gpt=1, p2_gpt=1), WEIGHTS) == pytest.approx(0.5)


# ---------------------------------------------------------------- monotonic in own health

@pytest.mark.parametrize('timer', [99, 75, 50, 25, 10, 0])
def test_more_own_health_never_lowers_p(timer):
    for opp in (1000, 5000, 10000):
        ps = [W.p(S(p1_hp=h, p2_hp=opp, round_timer=timer), weights=WEIGHTS) for h in range(0, 10001, 500)]
        assert all(b >= a for a, b in zip(ps, ps[1:]))
        assert ps[-1] > ps[0]


def test_a_lead_counts_for_more_late():
    early = W.p(S(p1_hp=6000, p2_hp=5000, round_timer=90), weights=WEIGHTS)
    late = W.p(S(p1_hp=6000, p2_hp=5000, round_timer=10), weights=WEIGHTS)
    assert late > early > 0.5


def test_features_clip_and_scale():
    f = W.features(S(p1_drive=70000, p2_drive=-5, p1_super=35000, p1_hp=12000))
    assert f['drive_d'] == pytest.approx(6.0) and f['super_d'] == pytest.approx(2.0) and f['lvl3_d'] == 1
    assert f['hd'] == pytest.approx(0.0)       # health share clipped to 1
    assert W.features(S(round_timer=None))['hd_el'] == 0   # no timer reads as the round's start


# ---------------------------------------------------------------- swings

def _points(rows):
    return [(r, W.p(r, weights=WEIGHTS)) for r in rows]


def test_combo_raises_the_attackers_chance():
    rows = [S(frame=10, trigger='neutral_reset'),
            S(frame=90, trigger='combo_end', side='p2', detail='5 hits', value=2500, p1_hp=7500)]
    sw = W.swings(_points(rows))
    assert len(sw) == 1 and sw[0]['side'] == 'p2'
    assert sw[0]['swing'] > 0 and sw[0]['swing_p1'] < 0
    assert sw[0]['swing'] == pytest.approx(-sw[0]['swing_p1'])


def test_burnout_lowers_the_burnt_out_players_chance():
    rows = [S(frame=10, trigger='drive_spend', side='p1', p1_drive=5000),
            S(frame=20, trigger='burnout_start', side='p1', p1_drive=0, p1_burnout=1)]
    sw = W.swings(_points(rows))
    assert len(sw) == 1 and sw[0]['side'] == 'p1' and sw[0]['swing'] < 0


def test_swing_needs_an_earlier_frame_and_skips_other_triggers():
    rows = [S(frame=50, trigger='knockdown', side='p1'),
            S(frame=50, trigger='combo_end', side='p2', detail='3 hits', value=900, p1_hp=9100),   # same frame: no 'before'
            S(frame=80, trigger='tick'), S(frame=95, trigger='drive_spend', side='p2', p2_drive=10000)]
    assert W.swings(_points(rows)) == []


# ---------------------------------------------------------------- context and fit round-trip on tiny_db

def _fill(con, n_sets=12, seed=3):
    """Synthetic sets: two made-up players, FT2 sets of 2-3 games, rounds of state rows whose winner is drawn from COEF."""
    rnd = random.Random(seed)
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")
    for s in range(n_sets):
        sk = f'test-set-{s:03d}'
        con.execute("INSERT INTO sets (set_key, played_date, format) VALUES (?, ?, 'FT2')", (sk, f'2026-01-{1 + s % 28:02d}'))
        g_won = {1: 0, 2: 0}
        gno = 0
        while max(g_won.values()) < 2:
            gno += 1
            rid = f'TEST{s:03d}{gno}'
            r_won = {'p1': 0, 'p2': 0}
            rows, rno = [], 0
            gp1, gp2 = int(g_won[1] >= 1), int(g_won[2] >= 1)
            while max(r_won.values()) < 2:
                rno += 1
                state = S(round=rno, p1_rounds=r_won['p1'], p2_rounds=r_won['p2'])
                moments = []
                for k in range(8):
                    st = dict(state, frame=rno * 10000 + k * 600, round_timer=99 - k * 12,
                              p1_hp=rnd.randint(500, 10000), p2_hp=rnd.randint(500, 10000),
                              p1_drive=rnd.randint(0, 60000), p2_drive=rnd.randint(0, 60000),
                              p1_super=rnd.randint(0, 30000), p2_super=rnd.randint(0, 30000),
                              p1_cornered=int(rnd.random() < .15), p2_cornered=int(rnd.random() < .15))
                    st['p1_burnout'], st['p2_burnout'] = int(st['p1_drive'] == 0), int(st['p2_drive'] == 0)
                    moments.append(st)
                pr = W.p(moments[-1], dict(rtw=2, p1_gpt=gp1, p2_gpt=gp2), WEIGHTS)
                win = 'p1' if rnd.random() < pr else 'p2'
                r_won[win] += 1
                for m in moments:
                    m['winner'] = win
                rows += moments
            winner_id = 1 if r_won['p1'] == 2 else 2
            g_won[winner_id] += 1
            con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, winner_player_id) VALUES (?, ?, ?, 1, 2, ?)',
                        (rid, sk, gno, winner_id))
            cols = ('set_key', 'replay_id') + W.STATE_COLS
            con.executemany(f"INSERT INTO round_states ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                            [(sk, rid) + tuple(m[c] for c in W.STATE_COLS) for m in rows])
    con.commit()


def test_contexts_rounds_to_win_and_game_point(tiny_db):
    con, _ = tiny_db
    _fill(con, n_sets=3)
    for sk, in con.execute('SELECT set_key FROM sets').fetchall():
        ctx = W.contexts(con, sk)
        games = con.execute('SELECT replay_id, game_no, winner_player_id FROM games WHERE set_key = ? ORDER BY game_no', (sk,)).fetchall()
        assert all(ctx[r]['rtw'] == 2 for r, _, _ in games)
        assert ctx[games[0][0]]['p1_gpt'] == 0 and ctx[games[0][0]]['p2_gpt'] == 0     # game 1 of an FT2: nobody on game point
        w1 = games[0][2]
        assert ctx[games[1][0]][f"p{w1}_gpt"] == 1 and ctx[games[1][0]][f"p{3 - w1}_gpt"] == 0


def test_fit_round_trip(tiny_db, tmp_path):
    con, _ = tiny_db
    _fill(con, n_sets=60)
    res = W.fit(con, folds=3)
    assert res['data']['sets'] == 60 and res['data']['rows'] > 0
    c = res['coef']
    assert c['hd'] + c['hd_el2'] > 0 and c['corner_d'] < c['hd']          # health dominates, as drawn
    m, h = res['cv']['model'], res['cv']['health_only']
    assert 0 < m['log_loss'] < math.log(2) and 0 <= m['ece'] < 0.2
    assert set(h) == {'log_loss', 'brier', 'ece'}
    path = str(tmp_path / 'weights.json')
    assert W.write_version(res, path, note='test') == 1
    res2 = dict(res, coef=dict(c, hd=c['hd'] + 1))
    assert W.write_version(res2, path) == 2
    d = json.load(open(path, encoding='utf-8'))
    assert d['current'] == 2 and [v['version'] for v in d['versions']] == [1, 2]
    v1 = W.load(path, 1)
    assert v1['coef']['hd'] == pytest.approx(c['hd'], abs=1e-6)
    assert W.load(path)['version'] == 2
    r = S(p1_hp=3000)
    expect = 1 / (1 + math.exp(-sum(v1['coef'][k] * f for k, f in W.features(r).items())))
    assert W.p(r, weights=v1) == pytest.approx(expect)


def test_fit_is_antisymmetric_whatever_the_side_order(tiny_db):
    con, _ = tiny_db
    _fill(con, n_sets=20, seed=9)
    a = W.fit(con, folds=0)['coef']
    con.execute('UPDATE round_states SET winner = CASE winner WHEN \'p1\' THEN \'p2\' ELSE \'p1\' END, '
                'p1_hp = p2_hp, p2_hp = p1_hp, p1_drive = p2_drive, p2_drive = p1_drive, p1_super = p2_super, p2_super = p1_super, '
                'p1_burnout = p2_burnout, p2_burnout = p1_burnout, p1_cornered = p2_cornered, p2_cornered = p1_cornered, '
                'p1_rounds = p2_rounds, p2_rounds = p1_rounds')
    con.execute('UPDATE games SET p1_player_id = 2, p2_player_id = 1')
    b = W.fit(con, folds=0)['coef']
    for k in W.FEATURES:
        assert a[k] == pytest.approx(b[k], abs=1e-6)


def test_lines_and_show_text(tiny_db):
    con, _ = tiny_db
    _fill(con, n_sets=1)
    sk = con.execute('SELECT set_key FROM sets').fetchone()[0]
    rid = con.execute('SELECT replay_id FROM games WHERE set_key = ? AND game_no = 1', (sk,)).fetchone()[0]
    cols = ('set_key', 'replay_id') + W.STATE_COLS
    ev = S(round=1, frame=10000 + 700, round_timer=88, trigger='combo_end', side='p1', detail='4 hits', value=3000, p2_hp=2000)
    ev['winner'] = con.execute('SELECT winner FROM round_states WHERE replay_id = ? AND round = 1', (rid,)).fetchone()[0]
    con.execute(f"INSERT INTO round_states ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})", (sk, rid) + tuple(ev[c] for c in W.STATE_COLS))
    gs = W.lines(con, sk, game=1, weights=WEIGHTS)
    assert len(gs) == 1 and gs[0]['names'] == {'p1': 'P1-Test', 'p2': 'P2-Test'}
    for r in gs[0]['rounds']:
        assert r['points'] and all(0 < a < 1 for _, a in r['points'])
    assert gs[0]['top'] and abs(gs[0]['top'][0]['swing_p1']) >= abs(gs[0]['top'][-1]['swing_p1'])
    txt = W.show_text(con, sk, game=1, step=5, weights=WEIGHTS)
    assert W.CAPTION in txt and 'G1 R1' in txt and 'biggest swings' in txt and 'P1-Test combo (4 hits, 3,000 damage)' in txt
