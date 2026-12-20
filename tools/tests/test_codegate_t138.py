"""T-138 A3 / A4: code land merges a live change in other lines (3-way against orig\\) and numbers ticket-named migrations.
Temp trees only (root= / path= under tmp_path); run_tests is stubbed so the suite doesn't re-run itself."""
import os

import pytest

from shotokan import codegate as CG


def _tree(root, files):
    for rel, text in files.items():
        p = os.path.join(root, *rel.split('/'))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as f:
            f.write(text.encode() if isinstance(text, str) else text)


def _read(root, rel):
    return open(os.path.join(root, *rel.split('/')), 'rb').read().decode()


TEN = ''.join(f'L{i} = {i}\n' for i in range(1, 11))


def test_fingerprint_semantics_unchanged(tmp_path):
    """The approval fingerprint is the pre-T-138 one, so nothing landed so far needs re-approval."""
    _tree(str(tmp_path), {'a.py': 'A = 1\n', 'shotokan/s.sql': 'SELECT 1;\r\n', 'combos/c.json': '[]'})
    assert CG.fingerprint(CG.code_files(str(tmp_path))) == 'bec5a4e6030d86f5ffd630ab33888f62'


def test_merge3_takes_both_sides_when_apart():
    ours = TEN.replace('L2 = 2', 'L2 = 20')
    theirs = TEN.replace('L9 = 9', 'L9 = 90')
    out, n = CG.merge3(TEN, ours, theirs)
    assert n == 0 and 'L2 = 20' in out and 'L9 = 90' in out and out.count('\n') == 10


def test_merge3_refuses_overlap_and_touching():
    assert CG.merge3(TEN, TEN.replace('L5 = 5', 'L5 = 50'), TEN.replace('L5 = 5', 'L5 = 55')) == (None, 1)
    # adjacent lines count as a conflict (as in git)
    assert CG.merge3(TEN, TEN.replace('L5 = 5', 'L5 = 50'), TEN.replace('L6 = 6', 'L6 = 60'))[0] is None
    # the same change on both sides is no conflict
    same = TEN.replace('L5 = 5', 'L5 = 50')
    assert CG.merge3(TEN, same, same) == (same, 0)
    # an insertion on one side, an edit far away on the other
    out, n = CG.merge3(TEN, TEN.replace('L1 = 1\n', 'L1 = 1\nNEW = 0\n'), TEN.replace('L10 = 10', 'L10 = 100'))
    assert n == 0 and 'NEW = 0' in out and 'L10 = 100' in out


@pytest.fixture
def gate(tmp_path, monkeypatch):
    monkeypatch.setattr(CG, 'run_tests', lambda stage, root=None: (True, 'tests: stubbed'))
    root, rec = str(tmp_path / 'tools'), str(tmp_path / 'approved.json')
    stage, orig = str(tmp_path / 'work' / 't7' / 'stage'), str(tmp_path / 'work' / 't7' / 'orig')
    return root, rec, stage, orig


def test_land_merges_live_change_in_other_lines(gate):
    root, rec, stage, orig = gate
    _tree(orig, {'a.py': TEN})
    _tree(stage, {'a.py': TEN.replace('L9 = 9', 'L9 = 90')})
    _tree(root, {'a.py': TEN.replace('L2 = 2', 'L2 = 20')})          # another ticket landed on a.py since staging
    CG.record('land', ticket='T-6', root=root, path=rec)
    p = CG.plan(stage, root, rec)
    assert p['refuse'] == [] and p['copy'] == [('a.py', 'merge')]   # pre-T-138: refused "changed since staging"
    CG.cleanup(p['prep'])
    assert CG.land('T-7', stage=stage, root=root, path=rec, sync=False) == 0
    got = _read(root, 'a.py')
    assert 'L2 = 20' in got and 'L9 = 90' in got
    assert CG.status(root, rec)['approved']


def test_land_merge_keeps_live_crlf_and_refuses_overlap(gate):
    root, rec, stage, orig = gate
    _tree(orig, {'a.py': TEN})
    _tree(stage, {'a.py': TEN.replace('L9 = 9', 'L9 = 90')})
    _tree(root, {'a.py': TEN.replace('L2 = 2', 'L2 = 20').replace('\n', '\r\n')})
    CG.record('land', root=root, path=rec)
    assert CG.land('T-7', stage=stage, root=root, path=rec, sync=False) == 0
    assert _read(root, 'a.py').count('\r\n') == 10
    _tree(orig, {'b.py': TEN}); _tree(stage, {'b.py': TEN.replace('L5 = 5', 'L5 = 55')})
    _tree(root, {'b.py': TEN.replace('L5 = 5', 'L5 = 50')})
    CG.record('land', root=root, path=rec)
    p = CG.plan(stage, root, rec)
    assert any('changed since staging' in r and 'overlapping' in r for r in p['refuse'])
    CG.cleanup(p['prep'])


def test_number_migrations(tmp_path):
    root = str(tmp_path)
    M = CG.MIGR_DIR
    _tree(root, {M + '0001_a.py': '', M + '0002_t5_b.py': ''})
    files = [M + '0002_t5_b.py', M + '0002_t7_c.py', M + '0003_t8_d.sql', 'shotokan/x.py']
    ren, refuse = CG.number_migrations(files, root)
    assert ren == {M + '0002_t7_c.py': M + '0003_t7_c.py', M + '0003_t8_d.sql': M + '0004_t8_d.sql'} and refuse == []
    _, refuse = CG.number_migrations([M + '0002_plain.py'], root)       # untagged on a taken number
    assert refuse and 'NNNN_tNNN_name' in refuse[0]
    assert CG.number_migrations([M + '0009_t9_e.py'], root)[0] == {M + '0009_t9_e.py': M + '0003_t9_e.py'}   # no gap


def test_land_numbers_migration_and_rewrites_references(gate):
    root, rec, stage, orig = gate
    M = CG.MIGR_DIR
    _tree(root, {M + '0001_a.py': 'def up(con): pass\n', M + '0002_t5_b.py': 'def up(con): pass\n', 'shotokan/x.py': 'X = 1\n'})
    CG.record('land', root=root, path=rec)
    _tree(stage, {M + '0002_t7_c.py': '"""0002 (T-7): migration 0002, file 0002_t7_c.py; not 20021."""\ndef up(con): pass\n',
                  'shotokan/x.py': '# filled by migration 0002 (0002_t7_c)\nX = 2\n'})
    _tree(orig, {'shotokan/x.py': 'X = 1\n'})
    p = CG.plan(stage, root, rec)
    assert p['refuse'] == [] and sorted(p['copy']) == [(M + '0003_t7_c.py', 'new'), ('shotokan/x.py', 'update')]
    assert any('lands as' in n for n in p['notes'])
    CG.cleanup(p['prep'])
    assert CG.land('T-7', stage=stage, root=root, path=rec, sync=False) == 0
    assert not os.path.exists(os.path.join(root, *(M + '0002_t7_c.py').split('/')))
    mig = _read(root, M + '0003_t7_c.py')
    assert mig.startswith('"""0003 (T-7): migration 0003, file 0003_t7_c.py; not 20021.')
    # other files: only the ticket-tagged stem; "migration NNNN" is rewritten in the migration's own file only
    assert _read(root, 'shotokan/x.py').startswith('# filled by migration 0002 (0003_t7_c)')
    assert _read(stage, M + '0002_t7_c.py').startswith('"""0002')    # the stage itself is never rewritten


# ---- checker fixes (2026-12-20) ---------------------------------------------------------------------------------------------

def test_merge_refuses_a_live_change_nobody_approved(gate):
    """A merged land would record the fingerprint with the live edit in it: merge only an approved live file."""
    root, rec, stage, orig = gate
    _tree(root, {'a.py': TEN})
    CG.record('approve', root=root, path=rec)
    _tree(orig, {'a.py': TEN})
    _tree(stage, {'a.py': TEN.replace('L9 = 9', 'L9 = 90')})
    _tree(root, {'a.py': TEN.replace('L2 = 2', 'L2 = 20')})          # edited in tools\ by hand, never approved
    p = CG.plan(stage, root, rec)
    assert p['copy'] == [] and any('live change not approved: run code approve first' in r for r in p['refuse'])
    CG.cleanup(p['prep'])
    assert CG.land('T-7', stage=stage, root=root, path=rec, sync=False) == 1
    assert 'L9 = 90' not in _read(root, 'a.py')
    CG.record('approve', root=root, path=rec)                         # approved: now it merges
    p = CG.plan(stage, root, rec)
    assert p['copy'] == [('a.py', 'merge')] and p['refuse'] == []
    CG.cleanup(p['prep'])


def test_merge3_refuses_the_same_insertion_in_two_places():
    ours = TEN.replace('L1 = 1\n', 'L1 = 1\nimport x\n')
    theirs = TEN.replace('L8 = 8\n', 'L8 = 8\nimport x\n')
    assert CG.merge3(TEN, ours, theirs) == (None, 1)


def test_merge_refuses_a_live_file_with_mixed_line_endings(gate):
    root, rec, stage, orig = gate
    _tree(orig, {'a.py': TEN})
    _tree(stage, {'a.py': TEN.replace('L9 = 9', 'L9 = 90')})
    _tree(root, {'a.py': TEN.replace('L2 = 2', 'L2 = 20').replace('L1 = 1\n', 'L1 = 1\r\n')})
    CG.record('land', root=root, path=rec)
    p = CG.plan(stage, root, rec)
    assert p['copy'] == [] and any('mixes CRLF and LF' in r for r in p['refuse'])
    CG.cleanup(p['prep'])


def test_two_migrations_on_one_number_and_references_stay_local(gate):
    root, rec, stage, orig = gate
    M = CG.MIGR_DIR
    _tree(root, {M + '0001_a.py': '', M + '0002_t5_b.py': '', 'shotokan/x.py': 'X = 1\n'})
    CG.record('land', root=root, path=rec)
    _tree(stage, {M + '0002_t7_c.py': '"""0002 (T-7), after migration 0001."""\n',
                  M + '0002_t8_d.py': '"""0002 (T-8): runs after 0002_t7_c."""\n',
                  'shotokan/x.py': '# migration 0002 is someone else\'s; this one is 0002_t7_c (not 0002_t7_cc)\nX = 2\n'})
    _tree(orig, {'shotokan/x.py': 'X = 1\n'})
    assert CG.land('T-7', stage=stage, root=root, path=rec, sync=False) == 0
    assert _read(root, M + '0003_t7_c.py') == '"""0003 (T-7), after migration 0001."""\n'
    assert _read(root, M + '0004_t8_d.py') == '"""0004 (T-8): runs after 0003_t7_c."""\n'   # own number: 0004, not 0003
    assert _read(root, 'shotokan/x.py').startswith("# migration 0002 is someone else's; this one is 0003_t7_c (not 0002_t7_cc)")


def test_a_merged_file_that_names_a_renumbered_migration_refuses(gate):
    root, rec, stage, orig = gate
    M = CG.MIGR_DIR
    _tree(root, {M + '0001_t5_b.py': '', 'a.py': TEN.replace('L2 = 2', 'L2 = 20')})
    CG.record('land', root=root, path=rec)
    _tree(orig, {'a.py': TEN})
    _tree(stage, {M + '0001_t7_c.py': '', 'a.py': TEN.replace('L9 = 9', '# see 0001_t7_c')})
    p = CG.plan(stage, root, rec)
    assert ('a.py', 'merge') not in p['copy'] and any('names a renumbered migration' in r for r in p['refuse'])
    CG.cleanup(p['prep'])
