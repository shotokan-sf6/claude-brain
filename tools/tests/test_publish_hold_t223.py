"""T-223: a stopped or failed re-analysis exits non-zero, a few failed sets are listed as warnings, and nothing is published
between the first lock step of `code finish` and the end of a run whose every step went through. Before, a stopped run exited 0,
and after a failed step the next hourly publish uploaded the half-updated database. Made-up sets and fake step scripts only."""
import json, os, sqlite3, subprocess, sys

import pytest

from shotokan import cli, codegate as CG, codefinish as CF, freeze, publishhold as PH, publishing as P, reanalyze as RA
from shotokan.store import lock as DBL

STEP = r'''import os, sys
here = os.path.dirname(os.path.abspath(__file__))
hold = os.path.exists(os.path.join(os.path.dirname(here), 'history', 'sf6.db.publish-hold'))
open(os.path.join(here, 'out.txt'), 'a').write(sys.argv[1] + ('+' if hold else '-') + '\n')
if sys.argv[1] == 'w': print('12:00:00   WARNING failed MADEUP: no frames')
if os.path.exists(os.path.join(here, 'fail-' + sys.argv[1])): sys.exit(3)
'''


def _w(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f: f.write(text)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv('SHOTOKAN_SESSION', raising=False)
    h = str(tmp_path); root = os.path.join(h, 'tools'); db = os.path.join(h, 'history', 'sf6.db')
    _w(os.path.join(root, 'step.py'), STEP); os.makedirs(os.path.dirname(db))
    con = sqlite3.connect(db); con.execute('CREATE TABLE t (x)'); con.commit(); con.close()
    folder = os.path.join(h, 'work', 't9'); _w(os.path.join(folder, 'stage', 'step.py'), STEP)
    CG.record('approve', root=root, path=os.path.join(h, 'approved.json'))
    step = lambda x, **k: dict(run=f'py tools\\step.py {x}', **k)
    _w(os.path.join(folder, 'after.json'), json.dumps(dict(ticket='T-9', steps=[
        step('a'), step('w', lock=True), step('b', lock=True, on_fail='go on with --resume'), step('c')])))

    def run(**kw):
        lines = []
        code = CF.finish('T-9', folder=folder, home=h, db=db, root=root, path=os.path.join(h, 'approved.json'), say=lines.append, **kw)
        return code, '\n'.join(lines)

    def fail(x, on=True):
        p = os.path.join(root, 'fail-' + x)
        _w(p, '') if on else os.remove(p)
    return dict(db=db, run=run, fail=fail, out=lambda: open(os.path.join(root, 'out.txt')).read().split())


def test_the_hold_covers_the_lock_steps_and_goes_when_all_steps_ran(home):
    code, out = home['run']()
    assert code == 0 and home['out']() == ['a-', 'w+', 'b+', 'c+']     # also while the last step, without the lock, runs
    assert PH.read(home['db']) == {} and 'the publish hold is cleared' in out
    assert '1 warning line(s)' in out and out.count('WARNING failed MADEUP') == 2   # in the step's output, and again at the end


def test_a_failed_step_leaves_the_hold_and_the_resumed_run_clears_it(home):
    home['fail']('b')
    code, out = home['run']()
    assert code == 3 and DBL.status(home['db']) is None                  # the lock is free, so other writers go on
    assert 'code finish T-9 has not finished' in PH.text(home['db']) and 'publishing stays on hold' in out and 'go on with --resume' in out
    since = PH.read(home['db'])['finish-t9']['since']
    home['fail']('b', False); home['fail']('c')
    assert home['run']()[0] == 3 and PH.read(home['db'])['finish-t9']['since'] == since    # the last step has no lock: still held
    home['fail']('c', False)
    code, out = home['run']()
    assert code == 0 and PH.read(home['db']) == {} and 'WARNING failed MADEUP' in out     # the first run's warning is kept


def test_going_on_after_a_step_run_by_hand(home):
    home['fail']('b'); home['run']()
    code, out = home['run'](start=4)
    assert code == 0 and PH.read(home['db']) == {} and 'step 3 skipped (--from 4)' in out


def test_a_crash_leaves_the_hold(home, monkeypatch):
    real = subprocess.Popen

    def popen(cmd, *a, **k):
        if cmd[-1] == 'b': raise KeyboardInterrupt
        return real(cmd, *a, **k)
    monkeypatch.setattr(CF.subprocess, 'Popen', popen)
    with pytest.raises(KeyboardInterrupt): home['run']()
    assert 'finish-t9' in PH.read(home['db'])


def test_a_hold_that_cannot_be_read_still_holds(tmp_path):
    db = str(tmp_path / 'sf6.db')
    assert PH.text(db) is None
    _w(PH.path(db), '{"finish-t9": ')
    assert 'could not be read' in PH.text(db)
    PH.put('finish-t9', db, why='x'); PH.put('other', db, why='y')
    assert PH.clear('finish-t9', db) == ['finish-t9'] and list(PH.read(db)) == ['other']
    assert PH.clear(None, db) == ['other'] and not os.path.exists(PH.path(db))


@pytest.fixture
def held(tmp_path, monkeypatch):
    db = str(tmp_path / 'sf6.db')
    monkeypatch.setattr(P.paths, 'DB', db)
    monkeypatch.setattr(CG, 'status', lambda *a, **k: {}); monkeypatch.setattr(CG, 'short', lambda *a, **k: None)
    PH.put('finish-t9', db, why='code finish T-9 has not finished')
    return db


def test_the_hourly_publish_skips_and_says_why(held, monkeypatch, tmp_path):
    def no(*a, **k): raise AssertionError('publish auto went on')
    for name in ('busy', 'prepare', 'snapshot_copy', '_run'): monkeypatch.setattr(P, name, no)
    monkeypatch.setattr(P, '_cfg', lambda: dict(upload_target='host:/x', admin_host='host'))
    monkeypatch.setattr(P, '_Lock', lambda: type('L', (), dict(acquire=lambda s: True, release=lambda s: None))())
    lines = []
    monkeypatch.setattr(P, '_log_line', lines.append); monkeypatch.setattr(P, 'LAST_LOG', str(tmp_path / 'last.log'))
    for force in (False, True): assert P.auto(force=force) == 0
    assert len(lines) == 2 and all('deferred (publish hold: finish-t9 since' in x and 'T-9 has not finished' in x for x in lines)


def test_a_manual_publish_refuses_unless_forced(held, monkeypatch, capsys):
    class Started(Exception): pass
    def popen(*a, **k): raise Started
    monkeypatch.setattr(cli.subprocess, 'Popen', popen)
    with pytest.raises(SystemExit) as e: cli.main(['publish', '--upload', 'x.db', '--target', 'h:/x'])
    assert 'refused' in str(e.value) and 'publish hold' in str(e.value)
    with pytest.raises(Started): cli.main(['publish', '--upload', 'x.db', '--target', 'h:/x', '--force'])
    assert 'WARNING: publish hold: finish-t9' in capsys.readouterr().out


def test_the_hold_command_shows_and_clears(held, capsys):
    cli.main(['publish', 'hold']); assert 'finish-t9 since' in capsys.readouterr().out
    with pytest.raises(SystemExit): cli.main(['publish', 'hold', '--claer'])
    cli.main(['publish', 'hold', '--clear', 'finish-t8']); assert 'nothing to clear' in capsys.readouterr().out and PH.read(held)
    cli.main(['publish', 'hold', '--clear']); assert 'publishing is free' in capsys.readouterr().out and not PH.read(held)


# ---- reanalyze: the exit code ----------------------------------------------------------------------------------------

@pytest.mark.parametrize('ret, code', [("{'exit_code': 3}", 3), ("{'exit_code': 0}", 0), ("{}", 0), ('4', 4), ('None', 0), ('True', 0)])
def test_the_frozen_child_passes_a_runs_exit_code_on(tmp_path, ret, code):
    _w(str(tmp_path / 'made_up_job.py'), f'def f(): return {ret}\n')
    assert subprocess.run([sys.executable, '-c', freeze.BOOT, str(tmp_path), 'made_up_job', 'f', '{}', 'x']).returncode == code


@pytest.fixture
def broken(tiny_db, tmp_path, monkeypatch):
    """n made-up sets whose capture can't be read, so each one fails; run() is the real `reanalyze` with its frozen child."""
    con, db = tiny_db
    monkeypatch.setattr(P.paths, 'DB', db)
    rep, made = os.environ['SHOTOKAN_REPLAYS'], []

    def run(n, **kw):
        con.execute("INSERT OR IGNORE INTO players (player_id, name) VALUES (1, 'A-Test'), (2, 'B-Test')")
        for i in range(n):
            rid = f'T223BAD{i}'
            con.execute('INSERT OR IGNORE INTO sets (set_key, played_date, focus_player_id, opp_player_id) VALUES (?, ?, 1, 2)', (rid, '2026-12-01'))
            con.execute('INSERT OR IGNORE INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id) VALUES (?, ?, 1, 1, 2)', (rid, rid))
            made.append(os.path.join(rep, rid + '.json')); _w(made[-1], '{"broken": ')
        con.commit(); DBL.release(db, force=True)
        return RA.main(workers=1, skip_post=True, out=str(tmp_path / 'run'), **kw)
    yield run, tmp_path / 'run'
    for p in made:
        if os.path.exists(p): os.remove(p)


def test_a_run_past_the_error_limit_exits_3(broken, capfd):
    run, out = broken
    with pytest.raises(SystemExit) as e: run(6)
    log = capfd.readouterr().out
    assert e.value.code == RA.EXIT_STOPPED == 3 and 'STOPPED: 4 failed sets, past the limit of 3' in log and log.count('WARNING failed T223BAD') == 4


def test_a_few_failed_sets_exit_0_and_are_listed(broken, capfd):
    run, out = broken
    st = run(2)
    log = capfd.readouterr().out
    assert st['exit_code'] == 0 and not st['stopped'] and 'WARNING: 2 set(s) FAILED' in log and 'WARNING failed T223BAD0: ' in log


def test_a_stop_file_stops_the_run_once(broken, capfd):
    run, out = broken
    os.makedirs(out); (out / 'STOP').write_text('')
    with pytest.raises(SystemExit) as e: run(3)
    assert e.value.code == 3 and 'STOPPED: STOP file' in capfd.readouterr().out
    st = run(3, resume=True)                                             # the file is taken away: every set gets its turn
    assert st['exit_code'] == 0 and not (out / 'STOP').exists() and '3 failed, 0 not run' in capfd.readouterr().out


def test_a_failed_whole_database_step_exits_4(tiny_db, tmp_path, monkeypatch, capsys):
    con, db = tiny_db
    def step(name, *a):
        if name == 'bands': raise RuntimeError('no such band')
    monkeypatch.setattr(RA, '_post_step', step)
    R = RA.Run(str(tmp_path / 'run'))
    assert RA.post(db, R, dict(keys=[]), ['bands', 'drc'])['exit_code'] == RA.EXIT_POST == 4
    assert 'WARNING: 1 whole-database step(s) FAILED (errors.log): bands: RuntimeError: no such band' in capsys.readouterr().out
    assert RA.post(db, R, dict(keys=[]), ['drc'])['exit_code'] == 0
    R.logf.close()


def test_a_stopped_reads_run_is_no_success(monkeypatch):
    from shotokan import readsregen as RR
    monkeypatch.setattr(RR, 'main', lambda **k: dict(stopped='x', failed={'K': 'e'}))
    monkeypatch.setattr(RR, 'report', lambda res: ['x'])
    with pytest.raises(SystemExit) as e: cli.main(['reads', 'regen'])
    assert e.value.code == 3


def test_finish_stops_with_the_re_analysis_and_goes_on_after_a_resume_by_hand(broken, tiny_db, tmp_path, monkeypatch):
    """The whole way with the real commands: step 1 is stopped by a STOP file, --resume by hand, code finish --from 2."""
    run, out = broken
    con, db = tiny_db
    run(2)                                                               # makes the two sets
    monkeypatch.delenv('SHOTOKAN_SESSION', raising=False); monkeypatch.setenv('SHOTOKAN_DB', db)
    tools = CG.TOOLS
    again, folder = tmp_path / 'again', tmp_path / 't9'
    cmd = f'py tools\\cli.py reanalyze --live --workers 1 --skip-post --out "{again}"'
    _w(str(folder / 'after.json'), json.dumps(dict(ticket='T-9', steps=[dict(run=cmd, lock=True), dict(run='py tools\\cli.py help')])))
    os.makedirs(again); (again / 'STOP').write_text('')
    lines = []
    def finish(**k): return CF.finish('T-9', folder=str(folder), home=os.path.dirname(tools), db=db, root=tools, path=str(tmp_path / 'approved.json'), say=lines.append, **k)
    assert finish() == 3, '\n'.join(lines)[-3000:]
    assert 'finish-t9' in PH.read(db) and DBL.status(db) is None         # not published, and free for the resume
    st = RA.main(workers=1, skip_post=True, out=str(again), resume=True, live=True)
    assert st['exit_code'] == 0 and 'finish-t9' in PH.read(db)
    assert finish(start=2) == 0, '\n'.join(lines)[-3000:]
    assert PH.read(db) == {}
