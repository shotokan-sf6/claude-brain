"""T-308: a player's spectra under a new name. The behaviour cache and hand-written rows hold the names of their day, the
stored rows the player_id; names are matched inside the set only, because other players can have (had) the same one."""
import json, sqlite3

import pytest

import quick_review_reads as W
import spectra as SP
import spectra_backfill as SB

A = dict(rounds=5, starts=8, starts_all=10, offm_n=10, offm_imp=2, drive_spent=300000, super_spent=20000, mv_neutral=1800, mv_walk_frames=900, mv_long_frames=90,
         mv_turns=40, mv_fwd=600, mv_back=300, mv_gain=2, mv_crouch=360, mv_dash_f=4, mv_raw_dr=1, mv_dash_b=2, n2mk=0, unc2mk=0)
B = dict(A, starts=2, offm_imp=9, mv_fwd=200, mv_back=700, mv_crouch=1200, mv_dash_b=9, drive_spent=100000)
FROM_CACHE = {'temperament_off', 'initiative', 'resources', 'cashin', 'rhythm', 'direction', 'posture', 'closing', 'escape'}


@pytest.fixture
def db(tiny_db, monkeypatch):
    con, path = tiny_db
    monkeypatch.setattr(SP, 'CON', con); monkeypatch.setattr(SP, 'BEH', {})
    monkeypatch.setattr(SB, '_stale', lambda rid: False)   # the counts of these games are in the cache: no capture is looked for
    monkeypatch.setattr(W, 'ME', 'P1-Test')
    return con, path


def put(con, key, rid, now=('New-Name', 'Opp-Name'), older=((), ()), ids=(1, 2), cache=('Old-Name', 'Opp-Name')):
    """One set of one game: `now` the two current names, `older` their earlier ones, `cache` the capture's names, p1 first."""
    for p, n, old in zip(ids, now, older):
        con.execute('INSERT OR REPLACE INTO players (player_id, cfn_id, name) VALUES (?,?,?)', (p, f'cfn-{p}', n))
        con.executemany('INSERT OR REPLACE INTO player_names (player_id, name) VALUES (?,?)', [(p, x) for x in (n, *old)])
    con.execute('INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char) VALUES (?,?,?,?,?,?)', (key, '2026-01-01', *ids, 'Ryu', 'Ken'))
    con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char, winner_player_id, round_score) VALUES (?,?,1,?,?,?,?,?,?)',
                (rid, key, *ids, 'Ryu', 'Ken', ids[0], '3-2'))
    con.commit()
    if cache: SP.BEH[rid] = {cache[0]: dict(A), cache[1]: dict(B), '_v': 1}


def raw(name, rid):
    return SP.raw(name, [dict(game_id=rid, round_score='3-2')], [], [], [], [])[0]


def expect(counts):
    con, SP.CON = SP.CON, None
    try: return {k: v for k, v in SP.raw('x', [dict(game_id='-', round_score='3-2')], [], [], [], [], beh=counts)[0].items() if k in FROM_CACHE}
    finally: SP.CON = con


def cached(v): return {k: x for k, x in v.items() if k in FROM_CACHE}


def test_a_renamed_player_keeps_the_values_from_the_cache(db):
    put(db[0], 'S', 'R', older=(('Old-Name',), ()))
    assert None not in expect(A).values()
    assert cached(raw('New-Name', 'R')) == expect(A) and cached(raw('Opp-Name', 'R')) == expect(B)
    assert raw('Old-Name', 'R') == raw('New-Name', 'R')   # a hand-written row's older name is the same player


def test_the_rows_are_read_under_the_current_name(db):
    put(db[0], 'S', 'R', older=(('Old-Name',), ()))
    t = [dict(player='New-Name', event='wake-up', action='special:x', frames_until=0)] * 10
    assert SP.raw('Old-Name', [dict(game_id='R', round_score='3-2')], [], t, [], [])[0]['temperament'] == 1.0


def test_an_opponent_who_had_the_players_name_of_today(db):
    # at the capture the opponent was 'Shared', which the player took later: under the name alone the player gets the opponent's counts
    put(db[0], 'S', 'R', now=('Shared', 'Other'), older=(('Before',), ('Shared',)), cache=('Before', 'Shared'))
    assert cached(raw('Shared', 'R')) == expect(A) and cached(raw('Other', 'R')) == expect(B)


def test_a_capture_name_nobody_recorded_goes_by_side(db):
    put(db[0], 'S', 'R', cache=('Never-Seen', 'Also-New'))
    assert cached(raw('New-Name', 'R')) == expect(A) and cached(raw('Opp-Name', 'R')) == expect(B)


def test_the_name_goes_before_the_side(db):
    put(db[0], 'S', 'R', older=(('Old-Name',), ()), cache=('Opp-Name', 'Old-Name'))   # the cached entry the other way round: A under Opp-Name
    assert cached(raw('Opp-Name', 'R')) == expect(A) and cached(raw('New-Name', 'R')) == expect(B)


def test_two_players_with_one_name_in_a_capture_are_not_mixed(db):
    put(db[0], 'S', 'R', now=('One', 'Two'), older=(('Same',), ('Same',)), cache=('Same', 'Same'))   # one entry: counts of both
    assert set(cached(raw('One', 'R')).values()) == {None} and set(cached(raw('Two', 'R')).values()) == {None}


def test_one_current_name_for_both_players_is_nobody(db):
    put(db[0], 'S', 'R', now=('Same', 'Same'), cache=('One', 'Two'))
    assert set(cached(raw('Same', 'R')).values()) == {None}


def test_stored_counts_and_corner_time_by_player_id(db):
    con = db[0]
    put(con, 'S', 'R', now=('Shared', 'Other'), older=((), ('Shared',)))
    for p, n in ((1, 30), (2, 90)):
        con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', [('S', p, 'decision_presses', n), ('S', p, 'press_rounds', 5), ('S', p, 'pokes', n), ('S', p, 'rounds', 5)])
        con.execute('INSERT INTO corner_time (set_key, replay_id, round, player_id, active_frames, cornered_frames) VALUES (?,?,1,?,7200,?)', ('S', 'R', p, 720 * p))
    v = raw('Shared', 'R')
    assert v['busy'] == 6 and v['pokes'] == 6 and v['space'] == pytest.approx((1440 - 720) / 7200)


def spectra_rows(con): return {t: sorted(map(tuple, con.execute(f'SELECT * FROM {t}')), key=repr) for t in ('spectra', 'spectra_raw', 'style_labels')}


def built(monkeypatch):
    monkeypatch.setattr(W, 'build_set', lambda sid, no, key, D: (dict(archetypes=[dict(set_id=sid, player=W.ME, character='Ryu'), dict(set_id=sid, player=D['opp'], character='Ken')]), {}))


def test_the_recompute_fills_the_gap_and_leaves_the_rest_alone(db, monkeypatch, capsys):
    con, path = db; built(monkeypatch)
    put(con, 'GAP', 'R1', now=('Old-Name', 'Opp-Name'))
    put(con, 'OTHER', 'R2', now=('Third', 'Fourth'), ids=(3, 4), cache=('Third', 'Fourth'))
    SB.backfill(path)
    full = spectra_rows(con)
    con.execute("UPDATE players SET name = 'New-Name' WHERE player_id = 1"); con.execute("INSERT INTO player_names (player_id, name) VALUES (1, 'New-Name')")
    con.execute(f"DELETE FROM spectra_raw WHERE set_key = 'GAP' AND player_id = 1 AND axis_key IN ({','.join('?' * len(FROM_CACHE))})", sorted(FROM_CACHE))
    con.execute("UPDATE spectra SET score = 5 WHERE set_key = 'OTHER' AND axis = 'Escape'"); con.commit()   # would show a set that was scored again
    other = [r for r in spectra_rows(con)['spectra'] if r[0] == 'OTHER']
    assert SB.renamed_sets(con) == ['GAP']
    assert SB.backfill(path, renamed=True) == ['GAP']
    now = spectra_rows(con)
    assert now['spectra_raw'] == full['spectra_raw'] and [r for r in now['spectra'] if r[0] == 'GAP'] == [r for r in full['spectra'] if r[0] == 'GAP']
    assert [r for r in now['spectra'] if r[0] == 'OTHER'] == other
    assert SB.backfill(path, renamed=True) == [] and '0 of 1 sets changed' in capsys.readouterr().out


def test_a_hand_written_row_under_an_older_name(db, monkeypatch):
    con, path = db; built(monkeypatch)
    put(con, 'S', 'R', older=(('Old-Name',), ()))
    con.execute('INSERT INTO review_docs (set_key, dataset, rows) VALUES (?,?,?)', ('S', 'archetypes', json.dumps(
        [dict(player='Old-Name', note='kept', spectra_override=dict(resources=[1, 'saved it.']), spectra=[]), dict(player='Opp-Name', note='kept too')])))
    con.commit()
    SB.backfill(path, ['S'])
    rows = json.loads(con.execute("SELECT rows FROM review_docs WHERE set_key = 'S'").fetchone()[0])
    assert [r['note'] for r in rows] == ['kept', 'kept too'] and all(len(r['spectra']) == len(SP.AXES) for r in rows)
    assert con.execute("SELECT score FROM spectra WHERE player_id = 1 AND axis = 'Drive spending'").fetchone() == (1,)
    assert con.execute("SELECT evidence FROM spectra WHERE player_id = 1 AND axis = 'Drive spending'").fetchone()[0].startswith("Reviewer's call")
    assert next(x['score'] for x in rows[0]['spectra'] if x['key'] == 'resources') == 1
