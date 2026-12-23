r"""T-175 / T-176 (shog 2026-12-22): the queue planner groups each player pair on its own (a run ends at a gap of over
5 minutes (Q8; was 10), 30 in a custom room, or at 3 ranked games; untimed sets are marked), battle_log_times reads
battle logs and IDs files in tools\batch subfolders and the IDs file `queue plan` was given, `queue regroup` re-plans an ingested run (dry run, apply),
and store.delete_set leaves no rows behind (capture_extras_done included). Synthetic players and replay IDs only."""
import json, os, sqlite3

import pytest

A, B, C_, D_ = ('1000000001', 'P-Alpha'), ('1000000002', 'P-Bravo'), ('1000000003', 'P-Charlie'), ('1000000004', 'P-Delta')


def info(p1, c1, p2, c2, bt=1):
    return dict(battle_type=bt, p1_cfn_id=p1[0], p1_name=p1[1], p1_char=c1, p2_cfn_id=p2[0], p2_name=p2[1], p2_char=c2)


def g(rid, p1, c1, p2, c2, bt=1):
    return (rid, info(p1, c1, p2, c2, bt))


# ---- the planner (review.queue.group / plan) -------------------------------------------------------------------------

def test_interleaved_players_stay_grouped():
    """Other players' games between a pair's games don't break the pair's set (the old planner made 1-game sets)."""
    from shotokan.review import queue as Q
    games = [g('TST000001', A, 'Ryu', B, 'Ken'), g('TST000002', C_, 'Mai', D_, 'Ed'), g('TST000003', B, 'Ken', A, 'Ryu'),
             g('TST000004', C_, 'Mai', D_, 'Ed'), g('TST000005', A, 'Ryu', B, 'Ken')]
    times = {r: f'2026-01-05 10:0{n}' for n, (r, _) in enumerate(games)}
    sets = Q.group(games, {A[0], C_[0]}, times, before='2026-01-06 00:00')
    assert [s['ids'] for s in sets] == [['TST000001', 'TST000003', 'TST000005'], ['TST000002', 'TST000004']]
    assert sets[0]['focus'] == 'P-Alpha' and sets[0]['opp'] == 'P-Bravo' and sets[0]['fc'] == 'Ryu'   # sides swapped in G2
    assert not sets[0]['untimed'] and sets[0]['times'][0] == '2026-01-05 10:00'


def test_gap_limits_split_runs():
    """Over 5 minutes between a pair's games ends a ranked / casual set (Q8: uploads inside a set are 1-5 minutes apart,
    rematches after a decided set 6-10); a custom room allows 30."""
    from shotokan.review import queue as Q
    ranked = [g('TST000011', A, 'Ryu', B, 'Ken'), g('TST000012', A, 'Ryu', B, 'Ken')]
    t = {'TST000011': '2026-01-05 10:00', 'TST000012': '2026-01-05 10:06'}   # 6 minutes splits
    assert [s['ids'] for s in Q.group(ranked, {A[0]}, t, '')] == [['TST000011'], ['TST000012']]
    t['TST000012'] = '2026-01-05 10:05'   # exactly 5 minutes still joins
    assert [s['ids'] for s in Q.group(ranked, {A[0]}, t, '')] == [['TST000011', 'TST000012']]
    casual = [g('TST000013', A, 'Ryu', B, 'Ken', bt=2), g('TST000014', A, 'Ryu', B, 'Ken', bt=2)]
    t = {'TST000013': '2026-01-05 10:00', 'TST000014': '2026-01-05 10:06'}
    assert len(Q.group(casual, {A[0]}, t, '')) == 2
    custom = [g(f'TST00002{n}', A, 'Ryu', B, 'Ken', bt=4) for n in range(3)]
    t = {'TST000020': '2026-01-05 10:00', 'TST000021': '2026-01-05 10:25', 'TST000022': '2026-01-05 11:00'}
    assert [s['ids'] for s in Q.group(custom, {A[0]}, t, '')] == [['TST000020', 'TST000021'], ['TST000022']]
    assert Q.gap_limit(Q.CUSTOM) == 30 and Q.gap_limit(Q.RANKED) == 5 and Q.gap_limit(Q.CASUAL) == 5 and Q.gap_limit(Q.BATTLE_HUB) == 5


def test_ranked_cap_holds():
    """A ranked set holds at most 3 games; a custom room has no cap."""
    from shotokan.review import queue as Q
    ranked = [g(f'TST00003{n}', A, 'Ryu', B, 'Ken') for n in range(5)]
    t = {r: f'2026-01-05 10:0{n}' for n, (r, _) in enumerate(ranked)}
    assert [len(s['ids']) for s in Q.group(ranked, {A[0]}, t, '')] == [3, 2]
    custom = [g(f'TST00004{n}', A, 'Ryu', B, 'Ken', bt=4) for n in range(5)]
    t = {r: f'2026-01-05 10:0{n}' for n, (r, _) in enumerate(custom)}
    assert [len(s['ids']) for s in Q.group(custom, {A[0]}, t, '')] == [5]


def test_untimed_sets_are_marked():
    """Games with no time group within the pair with no gap check (ranked cap kept) and the set says untimed."""
    from shotokan.review import queue as Q
    games = [g('TST000051', A, 'Ryu', B, 'Ken'), g('TST000052', C_, 'Mai', D_, 'Ed'), g('TST000053', A, 'Ryu', B, 'Ken'),
             g('TST000054', A, 'Ryu', B, 'Ken'), g('TST000055', A, 'Ryu', B, 'Ken')]
    sets = Q.group(games, {A[0], C_[0]}, {}, before='2026-01-06 00:00')
    assert [s['ids'] for s in sets] == [['TST000051', 'TST000053', 'TST000054'], ['TST000052'], ['TST000055']]
    assert all(s['untimed'] and s['times'] == [] and s['before'] == '2026-01-06 00:00' for s in sets)


def _ids_file(path, rows, header='# synthetic list'):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(header + '\n')
        for rid, when, bt in rows:
            f.write(f'{rid}  # {when} {bt}: P-Alpha (Ryu) vs P-Bravo (Ken)\n')
    return str(path)


def test_battle_log_times_reads_subfolders_and_given_file(tmp_path):
    """T-176: ids_*.txt in a subfolder of the batch folder is read, and an IDs file given by path, wherever it is."""
    from shotokan.intake import captures as K
    root = tmp_path / 'batch'; (root / 'scratch_x').mkdir(parents=True)
    _ids_file(root / 'ids_top.txt', [('TST000061', '2026-01-05 10:00', 'ranked')])
    _ids_file(root / 'scratch_x' / 'ids_sub.txt', [('TST000062', '2026-01-05 10:03', 'ranked')])
    _ids_file(root / 'scratch_x' / '1000000001.txt', [('TST000064', '2026-01-05 10:09', 'ranked')])   # not an ids_* list
    elsewhere = _ids_file(tmp_path / 'my list.txt', [('TST000063', '2026-01-05 10:06', 'custom_room')])
    t = K.battle_log_times(root=str(root))
    assert t['TST000061'] == ('2026-01-05 10:00', 'ranked') and t['TST000062'] == ('2026-01-05 10:03', 'ranked')
    assert 'TST000063' not in t and 'TST000064' not in t
    t = K.battle_log_times(extra_files=[elsewhere], root=str(root))
    assert t['TST000063'] == ('2026-01-05 10:06', 'custom_room')


def test_battle_log_times_reads_battle_logs_in_subfolders(tmp_path):
    """Q11: battle-log *.json in a subfolder of the batch folder is read (times and types only); __pycache__ is skipped."""
    from shotokan.intake import captures as K
    root = tmp_path / 'batch'; (root / 'scratch_x').mkdir(parents=True); (root / '__pycache__').mkdir()
    row = lambda rid, when: dict(replay_id=rid, uploaded_at=when, battle_type='ranked', p1=dict(name='P-Alpha'), p2=dict(name='P-Bravo'))
    json.dump([row('TST000065', '2026-01-05T10:00:00')], open(root / '1000000001_replays.json', 'w', encoding='utf-8'))
    json.dump([row('TST000066', '2026-01-05 10:04')], open(root / 'scratch_x' / '1000000001.json', 'w', encoding='utf-8'))
    json.dump([row('TST000067', '2026-01-05 10:08')], open(root / '__pycache__' / 'x.json', 'w', encoding='utf-8'))
    (root / 'scratch_x' / 'notes.json').write_text('{"not": "a battle log"}', encoding='utf-8')
    t = K.battle_log_times(root=str(root))
    assert t['TST000065'] == ('2026-01-05 10:00', 'ranked') and t['TST000066'] == ('2026-01-05 10:04', 'ranked')
    assert 'TST000067' not in t


def test_plan_groups_interleaved_pairs_with_ids_file_times(tmp_path, tiny_db, monkeypatch):
    """plan() end to end: the old planner (global adjacency) split the A-B pair into three 1-game sets; times come from the
    IDs file given (outside tools\\batch)."""
    from shotokan.review import queue as Q
    from shotokan.intake import captures as K
    _, db = tiny_db
    infos = {'TST000071': info(A, 'Ryu', B, 'Ken'), 'TST000072': info(C_, 'Mai', D_, 'Ed'), 'TST000073': info(A, 'Ryu', B, 'Ken'),
             'TST000074': info(C_, 'Mai', D_, 'Ed'), 'TST000075': info(A, 'Ryu', B, 'Ken')}
    monkeypatch.setattr(Q, '_info', lambda r: infos[r])
    monkeypatch.setattr(Q.paths, 'DB', db)
    monkeypatch.setattr(K, 'TOOLS', str(tmp_path / 'no-tools'))   # no live battle logs
    f = _ids_file(tmp_path / 'list.txt', [(r, f'2026-01-05 10:0{n}', 'ranked') for n, r in enumerate(infos)])
    out = tmp_path / 'run'
    sets = Q.plan(list(reversed(list(infos))), str(out), focus=None, before='2026-01-06 00:00', min_focus_games=2, ids_file=f)
    assert [s['ids'] for s in sets] == [['TST000071', 'TST000073', 'TST000075'], ['TST000072', 'TST000074']]
    assert all(not s['untimed'] for s in sets)
    assert json.load(open(out / 'sets.json', encoding='utf-8'))[0]['times'] == ['2026-01-05 10:00', '2026-01-05 10:02', '2026-01-05 10:04']


# ---- queue regroup (review.regroup) and store.delete_set -------------------------------------------------------------

def _player(con, p):
    con.execute('INSERT OR IGNORE INTO players (cfn_id, name) VALUES (?, ?)', p)
    return con.execute('SELECT player_id FROM players WHERE cfn_id=?', (p[0],)).fetchone()[0]


def _set(con, key, rows, focus, opp, review='Quick', excluded=None, played='2026-01-05', winner=None):
    """A set with its games (rows: (replay_id, p1, c1, p2, c2)) and some rows in the tables keyed by set_key / replay_id."""
    fid, oid = _player(con, focus), _player(con, opp)
    con.execute('INSERT INTO sets (set_key, played_date, ranked, format, review, focus_player_id, opp_player_id, excluded, winner_player_id) VALUES (?,?,?,?,?,?,?,?,?)',
                (key, played, 1, 'Ranked FT2', review, fid, oid, excluded, _player(con, winner) if winner else None))
    for n, (rid, p1, c1, p2, c2) in enumerate(rows, 1):
        con.execute('INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?,?,?,?,?,?,?)',
                    (rid, key, n, _player(con, p1), _player(con, p2), c1, c2))
        con.execute('INSERT INTO hits (set_key, replay_id, round, damage) VALUES (?,?,1,1000)', (key, rid))
        con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,'m',1)", (key, rid, fid, c1))
        con.execute("INSERT INTO press_outcomes (set_key, replay_id, player_id, move) VALUES (?,?,?,'5MP')", (key, rid, fid))
        con.execute("INSERT INTO capture_extras_done (replay_id, version, presses, rushes, done_at, labels) VALUES (?,1,1,0,'2026-01-05','x')", (rid,))
        con.execute("INSERT INTO captures (replay_id, path) VALUES (?, ?)", (rid, rid + '.json.gz'))
    con.execute("INSERT INTO review_docs (set_key, dataset, rows, updated) VALUES (?, 'prediction', ?, '2026-01-05')",
                (key, json.dumps([{'verdict': 'Right winner, right score'}])))
    ids = '_'.join(r[0] for r in rows)
    con.execute("INSERT INTO predictions (replay_ids, set_key, written_at, stored_at, body, grade, graded_at) VALUES (?,?,?,?,?,?,?)",
                (ids, key, '2026-01-05T09:00', '2026-01-05T09:00', '{}', json.dumps({'verdict': 'Right winner, right score'}), '2026-01-05'))
    con.commit()


def _left_behind(con, key, rids):
    """Rows still pointing at a deleted set or its games (captures / capture_queue, the intake record, excepted)."""
    out = {}
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'"):
        cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")')]
        if 'set_key' in cols:
            n = con.execute(f'SELECT COUNT(*) FROM "{t}" WHERE set_key=?', (key,)).fetchone()[0]
            if n: out[t] = n
        if 'replay_id' in cols and t not in ('captures', 'capture_queue'):
            n = con.execute(f"SELECT COUNT(*) FROM \"{t}\" WHERE replay_id IN ({','.join('?' * len(rids))})", rids).fetchone()[0]
            if n: out[t] = out.get(t, 0) + n
    return out


def test_delete_set_leaves_no_rows(tiny_db):
    """store.delete_set: nothing left for the set or its games; capture_extras_done went too (the old code kept it, so a
    re-ingest skipped those games' extras); the prediction is kept, unlinked, with no grade (out of accuracy)."""
    from shotokan import store
    con, db = tiny_db
    _set(con, 'TST000081_TST000082', [('TST000081', A, 'Ryu', B, 'Ken'), ('TST000082', A, 'Ryu', B, 'Ken')], A, B)
    store.delete_set(con, 'TST000081_TST000082', db)
    assert _left_behind(con, 'TST000081_TST000082', ['TST000081', 'TST000082']) == {}
    assert con.execute("SELECT set_key, grade, graded_at FROM predictions WHERE replay_ids='TST000081_TST000082'").fetchone() == (None, None, None)
    assert con.execute("SELECT COUNT(*) FROM captures WHERE replay_id IN ('TST000081','TST000082')").fetchone()[0] == 2


def _split_run(tmp_path, con):
    """sf6.db holding the old planner's split: A-B (1 game) / C-D (1 game) / A-B (1 game), and a Full-reviewed split pair."""
    _set(con, 'TST000091', [('TST000091', A, 'Ryu', B, 'Ken')], A, B)
    _set(con, 'TST000092', [('TST000092', C_, 'Mai', D_, 'Ed')], C_, D_)
    _set(con, 'TST000093', [('TST000093', B, 'Ken', A, 'Ryu')], A, B)
    _set(con, 'TST000094', [('TST000094', A, 'Ryu', D_, 'Ed')], A, D_, review='Full')
    _set(con, 'TST000095', [('TST000095', A, 'Ryu', D_, 'Ed')], A, D_)
    infos = {'TST000091': info(A, 'Ryu', B, 'Ken'), 'TST000092': info(C_, 'Mai', D_, 'Ed'), 'TST000093': info(B, 'Ken', A, 'Ryu'),
             'TST000094': info(A, 'Ryu', D_, 'Ed'), 'TST000095': info(A, 'Ryu', D_, 'Ed')}
    times = {r: (f'2026-01-05 10:0{n}', 'ranked') for n, r in enumerate(infos)}
    run = tmp_path / 'queue-test'; run.mkdir()
    old_plan = [dict(ids=[r], focus_cfn=A[0] if r != 'TST000092' else C_[0], before='2026-01-06 00:00') for r in infos]
    json.dump(old_plan, open(run / 'sets.json', 'w', encoding='utf-8'))
    return str(run), dict(info=lambda r: infos[r], times=times, have_capture=lambda r: True)


def test_regroup_dry_run_lists_only_changed_groups(tmp_path, tiny_db):
    from shotokan.review import regroup as RG
    con, db = tiny_db
    run, seams = _split_run(tmp_path, con)
    res = RG.dry_run(run, db, **seams)
    assert [[o['set_key'] for o in g['old']] for g in res['changed']] == [['TST000091', 'TST000093']]
    assert res['changed'][0]['new'] == [dict(ids=['TST000091', 'TST000093'], times=['2026-01-05 10:00', '2026-01-05 10:02'], untimed=False)]
    assert res['changed'][0]['timed'] and res['changed'][0]['pair'] == 'P-Alpha (Ryu) vs P-Bravo (Ken)'
    assert [g['held'] for g in res['held']] == ['TST000094: Full review (not Quick)']
    t = res['totals']
    assert (t['changed_groups'], t['old_sets_deleted'], t['new_sets'], t['new_timed'], t['new_untimed'], t['held_groups'], t['unchanged_sets']) == (1, 2, 1, 1, 0, 1, 1)
    saved = json.load(open(os.path.join(run, 'regroup.json'), encoding='utf-8'))
    assert saved['totals'] == t
    assert 'winner' not in json.dumps(saved) and 'round_results' not in json.dumps(saved)   # no results in the dry run
    assert con.execute('SELECT COUNT(*) FROM sets').fetchone()[0] == 5   # read-only


def test_regroup_apply_deletes_cleanly(tmp_path, tiny_db):
    """--apply on a copy: the changed group's old sets are exported, deleted with no rows left, their review folder moved
    aside, and regroup\\sets.json holds only the merged set; the held and unchanged sets stay."""
    from shotokan.review import regroup as RG
    import paths
    con, db = tiny_db
    run, seams = _split_run(tmp_path, con)
    rv = os.path.join(paths.HOME, 'reviews', '2026-01', '2026-01-05_ranked_P-Bravo_1000')
    os.makedirs(rv, exist_ok=True)
    json.dump({'set_key': 'TST000091'}, open(os.path.join(rv, 'meta.json'), 'w', encoding='utf-8'))
    from shotokan.store import export as E
    live = E.export_set(con, 'TST000091', E.default_out(db))   # what an ingest leaves in review-export\sets
    con.close()
    from shotokan.store import lock
    lock.release(db, force=True)   # tiny_db's store.connect held this process's lock; apply takes a session lock
    res = RG.apply(run, db, say=lambda m: None, **seams)
    con = sqlite3.connect(db)
    for k in ('TST000091', 'TST000093'):
        assert _left_behind(con, k, [k]) == {}
        assert con.execute('SELECT set_key, grade FROM predictions WHERE replay_ids=?', (k,)).fetchone() == (None, None)
    assert sorted(r[0] for r in con.execute('SELECT set_key FROM sets')) == ['TST000092', 'TST000094', 'TST000095']
    con.close()
    new = json.load(open(os.path.join(run, 'regroup', 'sets.json'), encoding='utf-8'))
    assert [s['ids'] for s in new] == [['TST000091', 'TST000093']] and new[0]['ranked'] and new[0]['focus_cfn'] == A[0]
    assert not os.path.exists(live)   # restore_review would load it back
    assert all(os.path.exists(o['export']) and os.sep + 'deleted' + os.sep in o['export'] for o in res['changed'][0]['old'])
    assert not os.path.exists(rv) and os.path.isdir(rv + '_superseded')
    assert res['applied']['groups'] == 1


def test_regroup_holds_a_decided_ranked_set(tmp_path, tiny_db):
    """A finished ranked set (it has a winner) and a rematch game inside the 5-minute gap: the blind rule would merge
    them (3 + 0), so the group is held, never applied."""
    from shotokan.review import regroup as RG
    con, db = tiny_db
    _set(con, 'TST0000A1_TST0000A2', [('TST0000A1', A, 'Ryu', B, 'Ken'), ('TST0000A2', A, 'Ryu', B, 'Ken')], A, B, winner=A)
    _set(con, 'TST0000A3', [('TST0000A3', A, 'Ryu', B, 'Ken')], A, B)
    infos = {r: info(A, 'Ryu', B, 'Ken') for r in ('TST0000A1', 'TST0000A2', 'TST0000A3')}
    times = {'TST0000A1': ('2026-01-05 10:00', 'ranked'), 'TST0000A2': ('2026-01-05 10:03', 'ranked'), 'TST0000A3': ('2026-01-05 10:07', 'ranked')}
    run = tmp_path / 'queue-decided'; run.mkdir()
    json.dump([dict(ids=['TST0000A1', 'TST0000A2'], focus_cfn=A[0]), dict(ids=['TST0000A3'], focus_cfn=A[0])], open(run / 'sets.json', 'w', encoding='utf-8'))
    res = RG.dry_run(str(run), db, info=lambda r: infos[r], times=times, have_capture=lambda r: True)
    assert res['changed'] == [] and len(res['held']) == 1
    assert 'TST0000A1_TST0000A2: a decided ranked set would be merged or split' in res['held'][0]['held']


def test_regroup_finds_a_split_across_runs(tmp_path, tiny_db):
    """The pair's first game was ingested from another run: the sf6.db game of the same pair within the gap is pulled in,
    so the split shows in this run's dry run; a later game of the pair (hours away) is left alone."""
    from shotokan.review import regroup as RG
    con, db = tiny_db
    _set(con, 'TST0000B1', [('TST0000B1', A, 'Ryu', B, 'Ken')], A, B)   # from another run
    _set(con, 'TST0000B2', [('TST0000B2', A, 'Ryu', B, 'Ken')], A, B)
    _set(con, 'TST0000B3', [('TST0000B3', A, 'Ryu', B, 'Ken')], A, B)   # same pair, much later
    infos = {r: info(A, 'Ryu', B, 'Ken') for r in ('TST0000B1', 'TST0000B2', 'TST0000B3')}
    times = {'TST0000B1': ('2026-01-05 10:00', 'ranked'), 'TST0000B2': ('2026-01-05 10:03', 'ranked'), 'TST0000B3': ('2026-01-05 15:00', 'ranked')}
    run = tmp_path / 'queue-cross'; run.mkdir()
    json.dump([dict(ids=['TST0000B2'], focus_cfn=A[0])], open(run / 'sets.json', 'w', encoding='utf-8'))
    res = RG.dry_run(str(run), db, info=lambda r: infos[r], times=times, have_capture=lambda r: True)
    assert [[o['set_key'] for o in g['old']] for g in res['changed']] == [['TST0000B1', 'TST0000B2']]
    assert res['changed'][0]['new'][0]['ids'] == ['TST0000B1', 'TST0000B2'] and res['totals']['unchanged_sets'] == 0


def test_scan_writes_held_groups_file(tmp_path, tiny_db):
    """Q9: --scan writes every held group of the runs scanned to one file (run, old set keys, reason); no results."""
    from shotokan.review import regroup as RG
    con, db = tiny_db
    run, seams = _split_run(tmp_path, con)
    out = tmp_path / 'held-groups.json'
    real = RG.plan_run
    RG.plan_run = lambda d, db=None, **k: real(d, db, **seams)
    try:
        RG.scan([run], db, say=lambda m: None, held_out=str(out))
    finally:
        RG.plan_run = real
    held = json.load(open(out, encoding='utf-8'))['held']
    assert [(h['run'], [o['set_key'] for o in h['old']], h['reason']) for h in held] == [
        ('queue-test', ['TST000094', 'TST000095'], 'TST000094: Full review (not Quick)')]
    assert 'winner' not in out.read_text(encoding='utf-8')
