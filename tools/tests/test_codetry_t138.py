"""T-138 A1 / A8: try trees hardlinked to a shared base (never to tools\\), removed by land and clean; the stage list
(landed / open / drifted) and archiving. Temp trees only."""
import datetime, os, time

import pytest

from shotokan import codegate as CG
from shotokan import codetry as CT

TEN = ''.join(f'L{i} = {i}\n' for i in range(1, 11))


def _tree(root, files):
    for rel, text in files.items():
        p = os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(text.encode() if isinstance(text, str) else text)


def _read(p):
    return open(p, encoding='utf-8').read()


@pytest.fixture
def ws(tmp_path, monkeypatch):
    monkeypatch.setattr(CG, 'run_tests', lambda stage, root=None: (True, 'tests: stubbed'))
    root, work, rec = str(tmp_path / 'tools'), str(tmp_path / 'work'), str(tmp_path / 'approved.json')
    _tree(root, {'a.py': TEN, 'data.json': '{"v": 1}', 'combos/x.json': '[]', 'run.log': 'log', '__pycache__/a.pyc': 'x',
                 'tests/test_x.py': 'def test_x(): pass\n'})
    CG.record('approve', root=root, path=rec)
    return root, work, rec


def test_try_tree_links_base_and_copies_stage(ws):
    root, work, rec = ws
    stage = os.path.join(work, 't7', 'stage')
    _tree(stage, {'a.py': TEN.replace('L9 = 9', 'L9 = 90'), 'shotokan/new.py': 'N = 1\n'})
    _tree(os.path.join(work, 't7', 'orig'), {'a.py': TEN})
    r = CT.build('T-7', stage=stage, root=root, work=work)
    dest, base = r['dir'], r['base']
    assert dest == os.path.join(work, 't7', 'try', 'tools') and base == os.path.join(work, CT.BASE, 'tools')
    assert 'L9 = 90' in _read(os.path.join(dest, 'a.py')) and _read(os.path.join(dest, 'shotokan', 'new.py')) == 'N = 1\n'
    assert not os.path.exists(os.path.join(dest, 'run.log')) and not os.path.exists(os.path.join(dest, '__pycache__'))
    for rel in ('data.json', 'combos/x.json', 'a.py'):
        assert not os.path.samefile(os.path.join(dest, *rel.split('/')), os.path.join(root, *rel.split('/')))   # never live
    assert not os.path.samefile(os.path.join(dest, 'a.py'), os.path.join(base, 'a.py'))                    # the stage file: own
    if r['link_fallback'] == 0:
        assert os.path.samefile(os.path.join(dest, 'data.json'), os.path.join(base, 'data.json'))
    assert r['copied'] == 2
    # a live data change reaches the try tree at the next code try; a file gone from tools\ leaves it
    time.sleep(0.01)
    _tree(root, {'data.json': '{"v": 2, "more": true}'})
    os.utime(os.path.join(root, 'data.json'), (time.time() + 5, time.time() + 5))
    os.remove(os.path.join(root, 'combos', 'x.json'))
    r2 = CT.build('T-7', stage=stage, root=root, work=work)
    assert _read(os.path.join(dest, 'data.json')) == '{"v": 2, "more": true}' and r2['base_refresh']['copied'] == 1
    assert not os.path.exists(os.path.join(dest, 'combos', 'x.json'))
    assert _read(os.path.join(root, 'data.json')) == '{"v": 2, "more": true}' and 'L9 = 9\n' in _read(os.path.join(root, 'a.py'))


def test_land_removes_the_try_tree(ws):
    root, work, rec = ws
    stage = os.path.join(work, 't7', 'stage')
    _tree(stage, {'shotokan/new.py': 'N = 1\n'})
    CT.build('T-7', stage=stage, root=root, work=work)
    assert os.path.isdir(os.path.join(work, 't7', 'try'))
    assert CG.land('T-7', stage=stage, root=root, path=rec, sync=False) == 0
    assert not os.path.exists(os.path.join(work, 't7', 'try'))
    _tree(os.path.join(work, 't8', 'try', 'tools'), {'a.py': 'hand-built'})    # a try tree code try didn't build stays
    assert CT.remove_try(os.path.join(work, 't8', 'stage')) is False and os.path.isdir(os.path.join(work, 't8', 'try'))


def test_clean_removes_only_marked_landed_trees_by_last_use(ws):
    """Checker 2026-12-20: never an open / drifted stage's tree, never a folder without the marker; age = last use."""
    root, work, rec = ws
    for t in ('t6', 't7', 't8'):
        _tree(os.path.join(work, t, 'stage'), {f'shotokan/{t}.py': 'N = 1\n'})
    for t in ('t6', 't7'):
        assert CG.land(t.upper().replace('T', 'T-'), stage=os.path.join(work, t, 'stage'), root=root, path=rec, sync=False) == 0
    for t in ('t6', 't7', 't8'):
        CT.build(t, stage=os.path.join(work, t, 'stage'), root=root, work=work, path=rec)
    old = time.time() - 5 * 86400
    for t in ('t7', 't8'):                                                       # t6: landed, but used today
        os.utime(os.path.join(work, t, 'try', CT.MARK), (old, old))
    _tree(os.path.join(work, 't9', 'try', 'tools'), {'a.py': 'hand-built'})
    for p in (os.path.join(work, 't9', 'try', 'tools'), os.path.join(work, 't9', 'try')):
        os.utime(p, (old, old))
    out, kept = CT.clean(days=3, dry=True, work=work, path=rec, root=root)
    assert [os.path.basename(os.path.dirname(d)) for d, _, _ in out] == ['t7'] and os.path.isdir(os.path.join(work, 't7', 'try'))
    why = {os.path.basename(os.path.dirname(d)): w for d, w, _ in kept}
    assert why['t8'] == 'stage open: kept' and 'hand-built' in why['t9'] and 'kept until 3 days' in why['t6']
    CT.clean(days=3, work=work, path=rec, root=root)
    assert not os.path.exists(os.path.join(work, 't7', 'try'))
    for t in ('t6', 't8', 't9'):
        assert os.path.isdir(os.path.join(work, t, 'try'))
    out, _ = CT.clean(days=0, work=work, path=rec, root=root)                   # t6 goes; t8 (open) keeps the base
    assert [os.path.basename(os.path.dirname(d)) for d, _, _ in out] == ['t6'] and os.path.isdir(os.path.join(work, CT.BASE))
    assert os.path.isdir(os.path.join(work, 't9', 'try'))                        # never touched


def test_stages_landed_open_drifted_and_archive(ws):
    root, work, rec = ws
    _tree(root, {'b.py': TEN, 'c.py': TEN, 'd.py': TEN})
    # t1: staged and landed; t2: open; t3: live changed in other lines; t4: live changed in the same lines
    _tree(os.path.join(work, 't1', 'stage'), {'shotokan/one.py': 'O = 1\n'})
    _tree(os.path.join(work, 't2', 'orig'), {'b.py': TEN}); _tree(os.path.join(work, 't2', 'stage'), {'b.py': TEN.replace('L1 = 1', 'L1 = 10')})
    _tree(os.path.join(work, 't3', 'orig'), {'c.py': TEN}); _tree(os.path.join(work, 't3', 'stage'), {'c.py': TEN.replace('L9 = 9', 'L9 = 90')})
    _tree(os.path.join(work, 't4-x', 'orig'), {'d.py': TEN}); _tree(os.path.join(work, 't4-x', 'stage'), {'d.py': TEN.replace('L5 = 5', 'L5 = 55')})
    _tree(root, {'c.py': TEN.replace('L2 = 2', 'L2 = 20'), 'd.py': TEN.replace('L5 = 5', 'L5 = 50')})
    CG.record('approve', root=root, path=rec)
    assert CG.land('T-1', stage=os.path.join(work, 't1', 'stage'), root=root, path=rec, sync=False) == 0
    os.remove(os.path.join(root, 'shotokan', 'one.py'))                            # later work changed it: still landed by record
    rows = {os.path.basename(r['folder']): r for r in CT.stages(work=work, path=rec, root=root)}
    assert rows['t1']['status'] == 'landed' and rows['t2']['status'] == 'open'
    assert rows['t3']['status'] == 'drifted' and rows['t3']['note'].startswith('mergeable')
    assert rows['t4-x']['status'] == 'drifted' and rows['t4-x']['note'].startswith('conflict')
    assert 'landed' in CT.describe_stages(list(rows.values()))
    later = datetime.datetime.now() + datetime.timedelta(days=8)
    assert CT.archive(list(rows.values()), days=7, dry=True, now=later) == [os.path.join(work, 't1')]
    assert CT.archive(list(rows.values()), days=7, now=datetime.datetime.now()) == []
    CT.archive(list(rows.values()), days=7, now=later)
    assert os.path.exists(os.path.join(work, 't1', 'stage-archive.zip')) and not os.path.exists(os.path.join(work, 't1', 'stage'))
    assert os.path.isdir(os.path.join(work, 't2', 'stage'))


def test_folder_tickets_and_ticket_dir(tmp_path):
    assert CT.folder_tickets('t80-t83') == [80, 83] and CT.folder_tickets('t66-ch-confirm') == [66]
    assert CT.folder_tickets('t-slowpages') == [] and CT.folder_tickets('t127-report-labels') == [127]
    os.makedirs(tmp_path / 't105'); os.makedirs(tmp_path / 't1050')
    assert CT.ticket_dir('T-105', work=str(tmp_path)) == str(tmp_path / 't105')
    with pytest.raises(SystemExit):
        CT.ticket_dir('T-9', work=str(tmp_path))
