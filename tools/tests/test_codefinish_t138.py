"""T-138 A5: work\\<ticket>\\after.json and code finish: validation, the landed check, lock steps in one sf6.db window with
SHOTOKAN_SESSION, one backup, the log, resume after a failure. A temp coaching folder, a temp database, fake step scripts."""
import glob, json, os, sqlite3

import pytest

from shotokan import codegate as CG
from shotokan import codefinish as CF
from shotokan.store import lock as DBL

STEP = r'''import os, sys
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out.txt')
with open(out, 'a') as f:
    f.write(sys.argv[1] + '=' + os.environ.get('SHOTOKAN_SESSION', '') + '\n')
if os.path.exists(os.path.join(os.path.dirname(out), 'fail-' + sys.argv[1])):
    sys.exit(3)
print('step', sys.argv[1], 'ok')
'''


def _w(p, text):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.delenv('SHOTOKAN_SESSION', raising=False)
    h = str(tmp_path)
    root, rec, db = os.path.join(h, 'tools'), os.path.join(h, 'approved.json'), os.path.join(h, 'history', 'sf6.db')
    _w(os.path.join(root, 'step.py'), STEP)
    os.makedirs(os.path.dirname(db))
    con = sqlite3.connect(db); con.execute('CREATE TABLE t (x)'); con.commit(); con.close()
    folder = os.path.join(h, 'work', 't9')
    _w(os.path.join(folder, 'stage', 'step.py'), STEP)          # the stage equals tools\: landed
    CG.record('approve', root=root, path=rec)
    return dict(home=h, root=root, rec=rec, db=db, folder=folder)


def _after(folder, steps, **kw):
    _w(os.path.join(folder, 'after.json'), json.dumps(dict(ticket='T-9', steps=steps, **kw)))


def _run(e, **kw):
    lines = []
    code = CF.finish('T-9', folder=e['folder'], home=e['home'], db=e['db'], root=e['root'], path=e['rec'], say=lines.append, **kw)
    return code, lines


def _out(e):
    p = os.path.join(e['root'], 'out.txt')
    return open(p).read().split() if os.path.exists(p) else []


def test_validate_refuses_coordinator_steps():
    bad = CF.validate(dict(steps=[{'run': 'py tools\\cli.py code land T-9'}, {'run': 'py tools\\cli.py publish --upload'},
                                  {'run': 'py tools\\cli.py db lock acquire x'}, {'run': 'py C:\\evil.py'}, {'run': 'del x'},
                                  {'run': 'py tools\\x.py', 'manual': 'both'}, {'run': 'py tools/cli.py code sync'},
                                  {'run': 'py tools\\cli.py db migrate', 'lock': True}, {'manual': 'docs'}], lock='weird'))
    assert len(bad) == 7
    assert sum('coordinator' in b for b in bad) == 3 and any('lock' in b for b in bad)


def test_finish_refuses_unlanded_stage(home):
    _w(os.path.join(home['folder'], 'stage', 'other.py'), 'X = 1\n')
    _after(home['folder'], [{'run': 'py tools\\step.py a'}])
    code, lines = _run(home)
    assert code == 1 and 'has not landed' in lines[-1] and _out(home) == []


def test_finish_runs_lock_steps_in_one_window(home):
    _after(home['folder'], [{'run': 'py tools\\step.py a'}, {'run': 'py tools\\step.py b', 'lock': True},
                            {'run': 'py tools\\step.py c'}, {'run': 'py tools\\step.py d', 'lock': True},
                            {'run': 'py tools\\step.py e'}, {'manual': 'apply the ARCHITECTURE.md text'}])
    code, lines = _run(home)
    assert code == 0, lines
    assert _out(home) == ['a=', 'b=finish-t9', 'c=', 'd=finish-t9', 'e=']
    assert len(glob.glob(home['db'] + '.bak-*-finish-t9*.gz')) == 1          # one backup for the window
    assert DBL.status(home['db']) is None                                       # released
    log = open(os.path.join(home['folder'], 'finish.log'), encoding='utf-8').read()
    assert 'step 2: py tools\\step.py b (SHOTOKAN_SESSION=finish-t9)' in log and 'step b ok' in log and 'released' in log
    assert 'apply the ARCHITECTURE.md text' in lines[-1]
    code, lines = _run(home)                                                    # all done: nothing runs again
    assert code == 0 and len(_out(home)) == 5


def test_finish_resumes_at_the_failed_step(home):
    _after(home['folder'], [{'run': 'py tools\\step.py a', 'lock': True}, {'run': 'py tools\\step.py b', 'lock': True},
                            {'run': 'py tools\\step.py c'}])
    _w(os.path.join(home['root'], 'fail-b'), '')
    code, lines = _run(home)
    assert code == 3 and _out(home) == ['a=finish-t9', 'b=finish-t9'] and DBL.status(home['db']) is None
    os.remove(os.path.join(home['root'], 'fail-b'))
    code, lines = _run(home)
    assert code == 0 and _out(home) == ['a=finish-t9', 'b=finish-t9', 'b=finish-t9', 'c=']
    code, _ = _run(home, start=3)
    assert code == 0 and _out(home)[-1] == 'c='


def test_finish_dry_runs_nothing(home):
    _after(home['folder'], [{'run': 'py tools\\step.py a', 'lock': True}], lock='short')
    code, lines = _run(home, dry=True)
    assert code == 0 and _out(home) == [] and any('short hold' in x for x in lines)


def test_validate_refuses_restore_and_prune_apply_and_a_foreign_ticket(tmp_path):
    steps = [{'run': 'py tools\\cli.py db restore-backup X.gz'}, {'run': 'py tools\\cli.py db restore-review'},
             {'run': 'py tools\\cli.py db prune-backups --apply'}, {'run': 'py tools\\cli.py db prune-backups'}]
    bad = CF.validate(dict(ticket='T-8', steps=steps), folder=str(tmp_path / 't9'))
    assert sum('coordinator' in b for b in bad) == 3 and any('"ticket" T-8' in b for b in bad) and len(bad) == 4
    assert CF.validate(dict(ticket='T-9', steps=steps[3:]), folder=str(tmp_path / 't9')) == []


def test_finish_refuses_an_after_json_of_another_ticket(home):
    _w(os.path.join(home['folder'], 'after.json'), json.dumps(dict(ticket='T-8', steps=[{'run': 'py tools\\step.py a'}])))
    code, lines = _run(home)
    assert code == 2 and _out(home) == [] and 'is not the folder' in lines[0]
