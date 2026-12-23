r"""T-190: Buckler's recent and highest MR per phase and character (shotokan/phasemr.py, table player_phase_mr, queue
phase_mr_pulls, ingest step phasemr). Synthetic answers in Buckler's shape and made-up CFN IDs only; never a network call."""
import datetime, importlib, json, os, sqlite3, sys

import pytest

from shotokan import phasemr as PM

A, B, C = '1000000001', '1000000002', '1000000003'   # made-up CFN IDs
NOW = datetime.datetime(2026, 12, 23, 12, 0, 0)       # Phase 14 (2026-11-01 .. 2027-02-01)


def ch(tool, name, lp=-1, league=39, mr=0, ranking=0, master_league=0, played=True):
    return dict(character_id=hash(tool) % 100, is_played=played, character_name=name, character_alpha=name.upper(),
                character_tool_name=tool, character_sort=1,
                league_info=dict(league_point=lp, league_rank=league, master_league=master_league, master_rating=mr,
                                 master_rating_ranking=ranking))


def recent_body():
    return {'response': {'character_league_infos': [
        ch('cammy', 'Cammy', lp=25000, league=36, mr=1800, ranking=9000, master_league=1),
        ch('gouki', 'Akuma', lp=14000, league=30),                   # ranked below Master: LP, no MR
        ch('ryu', 'Ryu'),                                           # not ranked that phase (-1, league 39): no row
        ch('kimberly', 'Kimberly', played=False)]}}


def highest_body():
    return {'response': {'character_league_infos': [
        ch('cammy', 'Cammy', lp=0, league=36, mr=1850, ranking=7000, master_league=2),
        ch('gouki', 'Akuma', lp=0, league=30),
        ch('vega', 'M.Bison', lp=0, league=36, mr=1600, ranking=20000, master_league=1),   # highest only (decayed?): kept
        ch('ryu', 'Ryu', lp=0)]}}


class BucklerError(RuntimeError):
    """Same name as tools\\batch's: phasemr tells fatal errors by the class name and text."""


def fake_fetch(bodies=None, fail=None, calls=None):
    fail = fail or {}

    def fetch(cfn, phase, kind):
        if calls is not None:
            calls.append((cfn, phase, kind))
        if (cfn, phase) in fail:
            raise fail[(cfn, phase)]
        return (bodies or {}).get(kind) or (recent_body() if kind == 'recent' else highest_body())
    fetch.summary = lambda: 'fake'
    return fetch


# ----- answers -> rows

def test_merge_keeps_ranked_characters_with_both_mrs():
    rows = {r['character']: r for r in PM.merge(PM.parse(recent_body()), PM.parse(highest_body()))}
    assert set(rows) == {'Cammy', 'Akuma', 'M Bison'}   # Ryu / Kimberly unranked that phase; Buckler ids mapped to sf6.db names
    c = rows['Cammy']
    assert (c['recent_mr'], c['recent_lp'], c['recent_league_rank'], c['recent_ranking'], c['master_league']) == (1800, 25000, 36, 9000, 1)
    assert (c['highest_mr'], c['highest_ranking'], c['highest_master_league'], c['buckler_char']) == (1850, 7000, 2, 'cammy')
    a = rows['Akuma']
    assert a['recent_mr'] is None and a['recent_lp'] == 14000 and a['highest_mr'] is None and a['recent_ranking'] is None
    b = rows['M Bison']
    assert b['recent_mr'] is None and b['recent_lp'] is None and b['highest_mr'] == 1600


def test_parse_refuses_an_answer_without_a_character_list_but_takes_an_empty_one():
    with pytest.raises(ValueError):
        PM.parse({'response': None, 'message': 'error'})
    assert PM.parse({'response': {'character_league_infos': []}}) == {}


# ----- phases

def test_phases_from_the_anchor_when_publish_json_has_none():
    assert PM.phase_of('2026-12-23', listed={}) == 14
    assert PM.phase_of('2026-10-31', listed={}) == 13
    assert PM.phase_of('2027-02-01', listed={}) == 15
    assert PM.phase_window(13, listed={}) == (datetime.date(2026, 8, 1), datetime.date(2026, 11, 1))
    assert PM.default_phases(datetime.date(2026, 12, 23)) == [14, 13]


# ----- the queue

def _set(con, key='S1', cfns=(A, B)):
    for i, c in enumerate(cfns, 1):
        con.execute('INSERT OR IGNORE INTO players (player_id, cfn_id, name) VALUES (?, ?, ?)', (i, c, f'P{i}-Test'))
    con.execute('INSERT INTO sets (set_key, played_date) VALUES (?, ?)', (key, '2026-12-23'))
    con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id) VALUES (?, ?, 1, 1, 2)', (key + 'G1', key))


def _pulls(con):
    return {(r[0], r[1]): r[2:] for r in con.execute('SELECT cfn_id, phase, status, queued_by, tries FROM phase_mr_pulls')}


def test_ingest_step_queues_the_sets_players_inside_its_savepoint(tiny_db):
    from shotokan.review import ingest as I
    con, _ = tiny_db
    _set(con); con.commit()
    names = [s[0] for s in I.STEPS]
    assert 'phasemr' in names and names.index('phasemr') < names.index('commit')
    assert not next(s for s in I.STEPS if s[0] == 'phasemr')[2]   # optional: a failure never stops an ingest
    import inspect
    from shotokan import reanalyze
    assert 'phasemr' in I.NEW_SET_ONLY and 'NEW_SET_ONLY' in inspect.getsource(reanalyze.per_set)   # a re-ingest of every set queues nobody
    con.execute('BEGIN')
    msg = I._in_savepoint(con, 'phasemr', I._phasemr, dict(con=con, key='S1'))   # the authorizer refuses a commit inside
    con.commit()
    phases = PM.default_phases()
    assert msg.startswith(f'phase MR: {2 * len(phases)} player-phase pulls queued for 2 players')
    assert {k: v[0] for k, v in _pulls(con).items()} == {(c, p): 'queued' for c in (A, B) for p in phases}
    assert I._in_savepoint(con, 'phasemr', I._phasemr, dict(con=con, key='S1')) == 'phase MR: 0 player-phase pulls queued for 2 players'


def test_requeue_only_what_can_have_changed(tiny_db):
    con, _ = tiny_db
    old, fresh = '2026-12-01T10:00:00', '2026-12-20T10:00:00'
    for cfn, ph, st, at, tries in [(A, 14, 'done', fresh, 1), (B, 14, 'done', old, 1), (A, 13, 'done', '2026-10-15T10:00:00', 1),
                                   (B, 13, 'done', '2026-11-02T10:00:00', 1), (C, 14, 'failed', old, 1), (C, 13, 'failed', old, 3)]:
        con.execute('INSERT INTO phase_mr_pulls (cfn_id, phase, status, fetched_at, tries) VALUES (?, ?, ?, ?, ?)', (cfn, ph, st, at, tries))
    assert PM.queue(con, [A, B, C], [14, 13], 'S2', now=NOW) == 3
    st = {k: v[0] for k, v in _pulls(con).items()}
    assert st[(A, 14)] == 'done'      # current phase, pulled 3 days ago
    assert st[(B, 14)] == 'queued'    # current phase, pulled 22 days ago (REFRESH_DAYS 7)
    assert st[(A, 13)] == 'queued'    # past phase pulled before it ended: not final
    assert st[(B, 13)] == 'done'      # past phase pulled after it ended: final
    assert st[(C, 14)] == 'queued' and st[(C, 13)] == 'failed'   # failed: again until MAX_TRIES


# ----- store and the pull

def test_store_upserts_and_marks_the_pull_done(tiny_db):
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (7, ?, 'P7-Test')", (A,))
    rows = PM.merge(PM.parse(recent_body()), PM.parse(highest_body()))
    PM.store(con, A, 14, rows, '2026-12-23T12:00:00')
    hb = highest_body(); hb['response']['character_league_infos'][0]['league_info']['master_rating'] = 1900
    PM.store(con, A, 14, PM.merge(PM.parse(recent_body()), PM.parse(hb)), '2026-12-24T12:00:00')
    got = con.execute("SELECT player_id, highest_mr, recent_mr, fetched_at FROM player_phase_mr WHERE cfn_id = ? AND character = 'Cammy'", (A,)).fetchall()
    assert got == [(7, 1900, 1800, '2026-12-24T12:00:00')]
    assert con.execute('SELECT COUNT(*) FROM player_phase_mr').fetchone()[0] == 3
    assert con.execute('SELECT status, characters, tries, error FROM phase_mr_pulls').fetchall() == [('done', 3, 2, None)]


def test_run_writes_results_marks_lone_failures_and_stops_on_a_fatal_error(tiny_db):
    con, db = tiny_db
    PM.queue(con, [A, B, C], [14], 'test', now=NOW); con.commit()
    calls = []
    fetch = fake_fetch(fail={(B, 14): BucklerError(f'HTTP 404 for https://example.invalid'),
                             (C, 14): BucklerError('403: not logged in or the cookie expired')}, calls=calls)
    said = []
    out = PM.run(db, fetch, from_queue=True, say=said.append)
    assert out['stopped'].startswith('403') and out['failed'] == 1 and out['players'] == 2
    st = {k: v[0] for k, v in _pulls(con).items()}
    assert st == {(A, 14): 'done', (B, 14): 'failed', (C, 14): 'queued'}   # C stays queued for the next run
    assert con.execute('SELECT COUNT(*) FROM player_phase_mr WHERE cfn_id = ?', (A,)).fetchone()[0] == 3
    assert [c[2] for c in calls if c[0] == A] == ['recent', 'highest']


def test_dry_run_writes_nothing(tiny_db):
    con, db = tiny_db
    out = PM.run(db, fake_fetch(), plan={A: [14, 13]}, dry=True, say=lambda m: None)
    assert out['pairs'] == 2 and out['characters'] == 6
    assert con.execute('SELECT COUNT(*) FROM player_phase_mr').fetchone()[0] == 0


def test_cli_pull_from_a_saved_file(tiny_db, tmp_path):
    con, db = tiny_db
    raw = tmp_path / 'raw.json'
    raw.write_text(json.dumps({'responses': [dict(cfn=A, phase=13, kind='recent', body=recent_body()),
                                             dict(cfn=A, phase=13, kind='highest', body=highest_body())]}), encoding='utf-8')
    assert PM.main(['pull', '--from', str(raw), '--db', db]) == 0
    assert con.execute('SELECT phase, COUNT(*) FROM player_phase_mr GROUP BY phase').fetchall() == [(13, 3)]
    assert not os.path.exists(tmp_path / PM.PID_NAME)   # the one-pull marker is released


# ----- blind predictions

def test_for_prediction_hides_rows_pulled_after_the_set(tiny_db):
    con, _ = tiny_db
    rows = PM.merge(PM.parse(recent_body()), PM.parse(highest_body()))
    PM.store(con, A, 14, rows[:1], '2026-12-23T20:00:00')   # current phase, pulled after the set below
    PM.store(con, A, 13, rows[:1], '2026-11-05T09:00:00')   # Phase 13, pulled after it ended: final
    got = [(r['phase'], r['fetched_at']) for r in PM.for_prediction(con, A, '2026-12-23 18:30')]
    assert got == [(13, '2026-11-05T09:00:00')]   # the Phase 14 pull came after the set
    assert [r['phase'] for r in PM.for_prediction(con, A, '2026-12-23 21:00')] == [14, 13]
    # pulled after the set but final: Phase 13 ended (2026-11-01) before a set on 2026-11-20 and was pulled after it ended
    PM.store(con, B, 13, rows[:1], '2026-12-01T09:00:00')
    PM.store(con, B, 14, rows[:1], '2026-12-01T09:00:00')
    assert [r['phase'] for r in PM.for_prediction(con, B, '2026-11-20 10:00')] == [13]


# ----- the background pull after an ingest

def test_after_ingest_starts_a_pull_only_after_a_first_pull_by_hand(tiny_db, monkeypatch):
    con, db = tiny_db
    started, said = [], []
    spawn = lambda cmd, log: started.append(cmd)
    PM.queue(con, [A], [14], 'S1', now=NOW); con.commit()
    assert PM.after_ingest(db, spawn=spawn, say=said.append) is None and not started   # no done pull yet
    PM.store(con, B, 14, [], NOW.isoformat()); con.commit()
    assert PM.after_ingest(db, spawn=spawn, say=said.append) == 1
    assert started and '--queued' in started[0] and started[0][started[0].index('--db') + 1] == os.path.abspath(db)
    monkeypatch.setenv(PM.AUTO_ENV, '0')
    assert PM.after_ingest(db, spawn=spawn, say=said.append) is None and len(started) == 1
    monkeypatch.delenv(PM.AUTO_ENV)

    def boom(cmd, log):
        raise OSError('no python')
    assert PM.after_ingest(db, spawn=boom, say=said.append) is None   # a hook never raises
    assert 'not started' in said[-1]


def test_after_ingest_without_the_tables_does_nothing(tmp_path):
    db = str(tmp_path / 'old.db')
    sqlite3.connect(db).close()
    assert PM.after_ingest(db, spawn=lambda *a: pytest.fail('spawned'), say=lambda m: None) is None


# ----- tools\batch pacing (skips where tools\batch isn't shipped, e.g. the public tools repo)

def test_puller_call_retries_transient_errors_and_doubles_the_delay_on_a_rate_limit(monkeypatch):
    batch = os.path.join(PM.TOOLS, 'batch')
    if not os.path.exists(os.path.join(batch, 'buckler_ranking.py')):
        pytest.skip('tools\\batch not here')
    sys.path.insert(0, batch)
    try:
        R = importlib.import_module('buckler_ranking')
        E = importlib.import_module('buckler_replays').BucklerError
    finally:
        sys.path.remove(batch)
    monkeypatch.setattr(R.time, 'sleep', lambda s: None)
    P = R.Puller('cookie-not-used', 2.5, None, build=False)   # build=False: no request to fetch a buildId
    errs = [E('HTTP 502 for x'), E("405: rate limited by Buckler's firewall; wait a few minutes and try again")]

    def fn():
        if errs:
            raise errs.pop(0)
        return {'ok': 1}
    assert P.call(fn) == {'ok': 1}
    assert (P.retries, P.rate_limited, P.delay, P.requests) == (1, 1, 5.0, 3)


def test_fatal_errors_stop_the_run_and_lone_errors_do_not():
    assert all(PM._fatal(BucklerError(m)) for m in ('403: not logged in', "405: rate limited by Buckler's firewall", '503: Buckler is under maintenance',
                                                     'HTTP 500 for https://example.invalid', 'Connection URLError: refused'))
    assert not PM._fatal(BucklerError('HTTP 404 for https://example.invalid'))
    assert not PM._fatal(ValueError('no character list in the answer'))   # a lone pair's problem: marked failed
