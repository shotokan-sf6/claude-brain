"""codegate (T-80 / T-83): what the fingerprint covers (is_code), line endings, approve / status, and land on a temp tree.
Every call passes root= and path= under tmp_path: the real tools\\ and history\\code-approved.json are never read."""
import os

import pytest

from shotokan import codegate as CG


@pytest.mark.parametrize('rel', ['metrics.py', 'shotokan/metrics.py', 'shotokan\\store\\schema.sql',
                                 'shotokan/store/migrations/0001_rounds_metric.py', 'shotokan/tickets/schema.sql',
                                 'batch/batch_record.py', 'tests/test_codegate.py'])
def test_is_code_in(rel):
    assert CG.is_code(rel)


@pytest.mark.parametrize('rel', ['combos/cammy.json', 'combos/x.py', 'frame_data/ryu.json', 'frame_data/tool.py',
                                 '__pycache__/x.py', 'shotokan/__pycache__/cli.cpython-312.pyc', 'backup/old.py',
                                 '_pre-player-config-1124/x.py', 'x.py.bak-2026-12-16', '_bak_spectra.py', 'drc_breakeven.json',
                                 'schema.sql', 'docs/ARCHITECTURE.md', 'tests/fixtures/drive_lens.json', '.pytest_cache/v/x.py'])
def test_is_code_out(rel):
    assert not CG.is_code(rel)


def _tree(root, files):
    for rel, text in files.items():
        p = os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(text.encode() if isinstance(text, str) else text)


def test_fingerprint_ignores_line_endings(tmp_path):
    a, b = tmp_path / 'a', tmp_path / 'b'
    _tree(str(a), {'m.py': b'x = 1\ny = 2\n', 'shotokan/s.sql': b'SELECT 1;\n', 'data.json': b'{}'})
    _tree(str(b), {'m.py': b'x = 1\r\ny = 2\r\n', 'shotokan/s.sql': b'SELECT 1;\r\n', 'data.json': b'{"changed": 1}'})
    fa, fb = CG.code_files(str(a)), CG.code_files(str(b))
    assert set(fa) == {'m.py', 'shotokan/s.sql'}            # data.json is not code
    assert CG.fingerprint(fa) == CG.fingerprint(fb)
    _tree(str(b), {'m.py': b'x = 1\r\ny = 3\r\n'})
    assert CG.fingerprint(CG.code_files(str(b))) != CG.fingerprint(fa)


def test_approve_and_status(tmp_path):
    root, rec = str(tmp_path / 'tools'), str(tmp_path / 'history' / 'code-approved.json')
    _tree(root, {'a.py': 'A = 1\n', 'shotokan/b.py': 'B = 1\n', 'combos/c.json': '[]'})
    st = CG.status(root, rec)
    assert st['first_run'] and not st['approved']
    r = CG.record('approve', ticket='T-0', note='test', root=root, path=rec)
    assert r['changed'] is None and set(r['files']) == {'a.py', 'shotokan/b.py'}
    assert CG.status(root, rec)['approved']
    _tree(root, {'combos/c.json': '[1]'})                     # data: still approved
    assert CG.status(root, rec)['approved']
    _tree(root, {'a.py': 'A = 2\n', 'new.py': 'N = 1\n'})
    os.remove(os.path.join(root, 'shotokan', 'b.py'))
    st = CG.status(root, rec)
    assert not st['approved']
    assert st['diff'] == {'changed': ['a.py'], 'new': ['new.py'], 'gone': ['shotokan/b.py']}
    assert CG.short(st).startswith('code not approved: ')
    r2 = CG.record('approve', root=root, path=rec)
    assert r2['changed'] == st['diff'] and len(r2['history']) == 2 and CG.status(root, rec)['approved']


def test_version_unapproved_then_approved(tmp_path):
    root, rec = str(tmp_path / 'tools'), str(tmp_path / 'approved.json')
    _tree(root, {'a.py': 'A = 1\n'})
    v = CG.version(root, rec)
    assert v.startswith('unapproved:')
    CG.record('approve', root=root, path=rec)
    CG._VERSION.clear()   # version() is cached per process and root
    assert CG.version(root, rec) == v.split(':', 1)[1]


def test_live_db_gate_only_on_paths_db(tmp_path):
    import paths
    pending = [(1, '0001_x', 'x.py')]
    CG.require_for_migrations(pending, str(tmp_path / 'copy.db'))   # a copy: never gated
    with pytest.raises(CG.CodeNotApproved):
        CG.require_for_migrations(pending, paths.DB)                 # paths.DB (a temp path in tests) with no approval


@pytest.fixture
def land_tree(tmp_path, monkeypatch):
    """A temp tools\\ (approved), a work\\t0\\stage with one update and one new file, orig\\ with the update's original.
    run_tests is stubbed: the gate's own suite is not re-run from inside the suite."""
    monkeypatch.setattr(CG, 'run_tests', lambda stage, root=None: (True, 'tests: stubbed'))
    root, rec = str(tmp_path / 'tools'), str(tmp_path / 'approved.json')
    stage, orig = str(tmp_path / 'work' / 't0' / 'stage'), str(tmp_path / 'work' / 't0' / 'orig')
    _tree(root, {'a.py': 'A = 1\n', 'b.py': 'B = 1\n'})
    CG.record('approve', root=root, path=rec)
    _tree(orig, {'a.py': 'A = 1\n'})
    _tree(stage, {'a.py': 'A = 2\n', 'shotokan/new.py': 'N = 1\n'})
    return root, rec, stage


def test_land_plan_and_copy(land_tree):
    root, rec, stage = land_tree
    p = CG.plan(stage, root, rec)
    assert p['refuse'] == [] and sorted(p['copy']) == [('a.py', 'update'), ('shotokan/new.py', 'new')]
    assert CG.land(None, stage=stage, dry=True, root=root, path=rec, sync=False) == 0
    assert open(os.path.join(root, 'a.py')).read() == 'A = 1\n'           # dry: nothing copied
    assert CG.land('T-0', stage=stage, root=root, path=rec, sync=False) == 0
    assert open(os.path.join(root, 'a.py')).read() == 'A = 2\n'
    assert CG.status(root, rec)['approved'] and CG.load_approved(rec)['ticket'] == 'T-0'


def test_land_refuses(land_tree, monkeypatch):
    root, rec, stage = land_tree
    _tree(root, {'a.py': 'A = 9\n'})                                        # live changed since staging
    assert any('changed since staging' in r for r in CG.plan(stage, root, rec)['refuse'])
    _tree(root, {'a.py': 'A = 1\n'})
    _tree(stage, {'bad.py': 'def (:\n'})                                    # does not compile
    assert any('does not compile' in r for r in CG.plan(stage, root, rec)['refuse'])
    os.remove(os.path.join(stage, 'bad.py'))
    monkeypatch.setattr(CG, 'run_tests', lambda stage, root=None: (False, 'tests failed: 1 failed'))
    assert 'tests failed: 1 failed' in CG.plan(stage, root, rec)['refuse']  # D2: a failing suite refuses the land
    monkeypatch.setattr(CG, 'run_tests', lambda stage, root=None: (True, 'ok'))
    _tree(root, {'b.py': 'B = 2\n'})                                        # unapproved change outside the stage
    assert any('outside this stage' in r for r in CG.plan(stage, root, rec)['refuse'])


def test_run_tests_prefers_the_stage_gate(tmp_path):
    root, stage = tmp_path / 'tools', tmp_path / 'stage'
    _tree(str(root), {'shotokan/testing.py': 'def gate(root, stage):\n    return True, "live gate"\n'})
    assert CG.run_tests(str(stage), str(root)) == (True, 'live gate')
    _tree(str(stage), {'shotokan/testing.py': 'def gate(root, stage):\n    return False, "stage gate"\n'})
    assert CG.run_tests(str(stage), str(root)) == (False, 'stage gate')
