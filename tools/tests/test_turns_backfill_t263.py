"""`turns backfill` (T-263, shotokan/turnsfill.py): the press-by-press tables of stored sets recounted from their captures, in
two parts that both go on where they stopped. A made-up capture (fixtures\\synthetic_capture.py plus one whiffed 2MP)."""
import copy, json, os, sqlite3, sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures'))
import synthetic_capture as SC
from shotokan import store, turnsfill as TF
from shotokan.store import lock

RID = 'TESTCAP01'


def capture():
    """The fixture capture with a whiffed 2MP on two action ids (627, then 629 from its frame 10) after its last scene."""
    d = SC.build()
    d['move_names']['p1'].update({'0627': 'ATK_2MP', '0629': 'ATK_2MP'})
    last = d['frames'][-1]
    for j in range(120):
        f = copy.deepcopy(last); f.update(i=last['i'] + 1 + j, stage_timer=last['i'] + 1 + j)
        f['p2'].update(SC.SIDE_KEYS, posX=1.0, hp=last['p2']['hp'], hp_recoverable_cap=last['p2']['hp'])
        n = j - 60
        f['p1'].update(SC.SIDE_KEYS, posX=-1.0)
        if 0 <= n < 26: f['p1'].update(act_st_name='ATCK', action_id=627 if n < 10 else 629, action_frame=n, margin_frame=23 if n < 10 else 26, end_frame=31)
        d['frames'].append(f)
    return d


@pytest.fixture
def db(tmp_path, monkeypatch):
    """A temp sf6.db with one made-up set of one game, its capture beside it and one stale poke row."""
    cap = tmp_path / f'{RID}.json'; cap.write_text(json.dumps(capture()), encoding='utf-8')
    p = str(tmp_path / 'sf6.db'); con = store.connect(p)
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char) VALUES ('T263SET', '2026-12-26', 1, 2, 'Ryu', 'Ken')")
    con.execute("INSERT INTO games (set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char) VALUES ('T263SET', ?, 1, ?, 1, 2, 'Ryu', 'Ken')",
                (RID, str(cap)))
    for r in ('whiff', 'got punish counter'):
        con.execute("INSERT INTO pokes (set_key, replay_id, round, round_timer, attacker_id, defender_id, move, result, class) VALUES ('T263SET', ?, 1, 95, 1, 2, '2MP', ?, 'poke')", (RID, r))
    con.execute("INSERT INTO whiff_windows (set_key, replay_id, round, round_timer, whiffer_id, punisher_id, move, window, result, chance) VALUES ('T263SET', ?, 1, 95, 1, 2, '2MP', 14, 'no chance', 0)", (RID,))
    con.commit(); con.close(); lock.release(p, force=True)
    import spectra as SP, spectra_backfill as SB   # the behaviour cache of this test only
    monkeypatch.setattr(SP, 'BEH', {}); monkeypatch.setattr(SB, '_UNSAVED', {}); monkeypatch.setattr(SB, '_SETS', [0]); monkeypatch.setattr(SB, '_save', SP.BEH.update)
    yield p
    if lock.status(p): lock.release(p, force=True)


def q(db, sql):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try: return con.execute(sql).fetchall()
    finally: con.close()


def quiet(*a): pass


def test_recounts_and_resumes(db, tmp_path, monkeypatch):
    c = str(tmp_path / 'cache.db')
    assert TF.read(db, None, 1, c, quiet) == dict(sets=1, games=1, missing=0, failed=0)
    assert len(q(db, 'SELECT 1 FROM pokes')) == 2                       # reading writes nothing to sf6.db
    monkeypatch.setattr(TF, 'read_game', lambda *a: pytest.fail('read a capture again'))   # from here all from the cache
    r = TF.write(db, None, 1, c, say=quiet)
    assert (r['sets'], r['games'], r['skipped'], r['failed']) == (1, 1, [], [])
    assert q(db, "SELECT move, result FROM pokes WHERE move = '2MP'") == [('2MP', 'whiff')]
    for t in ('set_stats', 'game_stats'):
        assert q(db, f"SELECT SUM(value) FROM {t} WHERE player_id = 1 AND metric IN ('poke_whiffs', 'neutral_cancellable_whiffs')") == [(1.0,)]
    assert TF.write(db, None, 1, c, say=quiet)['written_before'] == 1   # a second run has nothing left to do
    assert TF.write(db, None, 1, c, again=True, say=quiet)['sets'] == 1


def test_one_recount_for_whiff_windows_lengths_and_2mk(db, tmp_path, monkeypatch):
    """T-264: the same read brings the whiff windows, the length facts and the behaviour counts."""
    import behavior, spectra as SP
    c = str(tmp_path / 'cache.db'); TF.read(db, None, 1, c, quiet)
    monkeypatch.setattr(behavior, 'counts', lambda *a: pytest.fail('read a capture again'))
    TF.write(db, None, 1, c, say=quiet)
    assert q(db, "SELECT window FROM whiff_windows WHERE move = '2MP'") == [(17,)]
    assert q(db, "SELECT value FROM set_stats WHERE metric = 'whiffs' AND player_id = 1") == q(db, 'SELECT 1.0 * COUNT(*) FROM whiff_windows WHERE whiffer_id = 1')
    ob = json.loads(q(db, 'SELECT obs FROM move_obs WHERE move_id = 627')[0][0]); assert ob['len'] == {'whiff|26': 1}
    assert SP.BEH[RID]['_v'] == behavior.VERSION and q(db, "SELECT COUNT(*) FROM set_stats WHERE metric = 'neutral_2mk'") == [(2,)]


def test_reads_again_after_a_code_change(db, tmp_path, monkeypatch):
    c = str(tmp_path / 'cache.db'); TF.read(db, None, 1, c, quiet)
    calls, real = [], TF.read_game
    monkeypatch.setattr(TF, 'read_game', lambda *a: calls.append(1) or real(*a))
    TF.read(db, None, 1, c, quiet); assert not calls
    monkeypatch.setattr(TF, 'code_sig', lambda tools=None: 'other code')
    TF.read(db, None, 1, c, quiet); assert calls == [1]


def test_reading_needs_no_lock_and_writing_does(db, tmp_path):
    c = str(tmp_path / 'cache.db'); lock.acquire('another writer', db, kind='session', session='t263-other', hours=1)
    try:
        assert TF.read(db, None, 1, c, quiet)['games'] == 1
        with pytest.raises(lock.Locked): TF.write(db, None, 1, c, say=quiet)
    finally:
        lock.release(db, session='t263-other')


def test_a_failing_step_leaves_the_set_as_it_was(db, tmp_path, monkeypatch):
    from shotokan.review import ingest as I
    def boom(ctx): raise ValueError('no')
    monkeypatch.setattr(I, 'STEPS', [('structure', boom, False, None)])
    c = str(tmp_path / 'cache.db'); r = TF.write(db, None, 1, c, say=quiet)
    assert r['failed'] == ['T263SET'] and len(q(db, 'SELECT 1 FROM pokes')) == 2
    monkeypatch.undo()
    assert TF.write(db, None, 1, c, say=quiet)['sets'] == 1             # and it is done on the next run


def test_a_set_without_every_capture_is_left_alone(db, tmp_path):
    os.remove(tmp_path / f'{RID}.json')
    r = TF.write(db, None, 1, str(tmp_path / 'cache.db'), say=quiet)
    assert r['skipped'] == ['T263SET'] and r['sets'] == 0 and len(q(db, 'SELECT 1 FROM pokes')) == 2


def test_the_steps_are_ingest_steps_in_pipeline_order():
    from shotokan.review.ingest import STEPS
    names = [s[0] for s in STEPS]
    assert [n for n in names if n in TF.STEPS] == list(TF.STEPS)


def test_the_old_script_is_the_same_recount(db):
    import turns_backfill
    turns_backfill.backfill(db, 'T263SET', 1)
    assert q(db, "SELECT move, result FROM pokes WHERE move = '2MP'") == [('2MP', 'whiff')]
