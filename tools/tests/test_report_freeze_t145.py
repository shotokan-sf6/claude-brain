"""T-145 (2026-12-20): frozen report specs and the group keys exclude_sets / played_before / ingested_before.

A follow-up report's columns must be able to leave out sets an earlier report already counted (exclude_sets, played_before,
ingested_before on a group), and a report whose text was written against its day's data gets "frozen": true, which
`report rebuild` (and `reanalyze --post`) skips and lists, and `report build` refuses unless --force.
Synthetic data only: two made-up players and four made-up sets in tiny_db.
"""
import json, os

import pytest

from shotokan import reports
from shotokan.reports import sections as S

# set_key, played_date, first ingest (reviewed_at), latest ingest (ingested_at: rewritten by a re-ingest), ranked
SETS = [('T145A', '2026-12-16', '2026-12-16T20:00:00', '2026-12-20T01:00:00', 1),
        ('T145B', '2026-12-17', '2026-12-17T21:00:00', '2026-12-20T01:00:00', 1),
        ('T145C', '2026-12-17', '2026-12-19T07:09:00', '2026-12-20T01:00:00', 1),   # a late bundle: played the 17th, in the db the 19th
        ('T145D', '2026-12-18', '2026-12-18T18:00:00', '2026-12-20T01:00:00', 0)]


def _db(tiny_db):
    con, p = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    for k, d, rv, ing, rk in SETS:
        con.execute('INSERT INTO sets (set_key, played_date, ranked, focus_player_id, opp_player_id, focus_char, opp_char, '
                    'reviewed_at, ingested_at) VALUES (?,?,?,1,2,?,?,?,?)', (k, d, rk, 'Blanka', 'Ken', rv, ing))
        for pid in (1, 2):
            con.execute("INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,'rounds',4)", (k, pid))
    con.commit()
    return con, p


def _ctx(con):
    return dict(con=con, player_id=1, name='P1-Test', char='Blanka', columns=None)


def _keys(con, g):
    return sorted(k for k, p in S.select(_ctx(con), g) if p == 1)


def test_exclude_sets_leaves_those_sets_out(tiny_db):
    con, _ = _db(tiny_db)
    g = {'player': 1, 'char': 'Blanka', 'date_from': '2026-12-17'}
    assert _keys(con, g) == ['T145B', 'T145C', 'T145D']
    assert _keys(con, dict(g, exclude_sets=['T145B', 'T145C'])) == ['T145D']
    assert _keys(con, dict(g, exclude_sets='T145D')) == ['T145B', 'T145C']   # one key as a string


def test_exclude_sets_unknown_key_is_an_error(tiny_db):
    con, _ = _db(tiny_db)
    with pytest.raises(SystemExit, match='T145Z'):
        S.select(_ctx(con), {'player': 1, 'exclude_sets': ['T145A', 'T145Z']})


def test_played_before_is_strict(tiny_db):
    con, _ = _db(tiny_db)
    assert _keys(con, {'player': 1, 'char': 'Blanka', 'played_before': '2026-12-17'}) == ['T145A']
    assert _keys(con, {'player': 1, 'char': 'Blanka', 'played_before': '2026-12-18', 'ranked': True}) == ['T145A', 'T145B', 'T145C']


def test_ingested_before_uses_the_first_ingest_not_the_latest(tiny_db):
    con, _ = _db(tiny_db)
    # every set was re-ingested on the 20th (ingested_at); the first ingest (reviewed_at) decides
    assert _keys(con, {'player': 1, 'ingested_before': '2026-12-18'}) == ['T145A', 'T145B']
    # a time, written with a space or ISO "T": the 18 Dec 17:18 report's sets
    assert _keys(con, {'player': 1, 'ingested_before': '2026-12-18 17:18'}) == ['T145A', 'T145B']
    assert _keys(con, {'player': 1, 'ingested_before': '2026-12-18T18:30'}) == ['T145A', 'T145B', 'T145D']
    # the late bundle: played on the 17th like T145B, but ingested after the earlier report
    assert _keys(con, {'player': 1, 'date_from': '2026-12-17', 'date_to': '2026-12-17', 'ingested_before': '2026-12-18'}) == ['T145B']


def test_group_rows_follow_the_new_keys(tiny_db):
    con, _ = _db(tiny_db)
    rows = S.group_rows(_ctx(con), {'player': 1, 'char': 'Blanka', 'exclude_sets': ['T145A'], 'played_before': '2026-12-18'})
    assert len(rows) == 2   # T145B, T145C


SPEC = {'template': 'free', 'title': 'T-145 test', 'heading': 'T-145 test', 'date': '2026-12-20', 'sections': {}}


def _spec(tmp_path, name, **kw):
    sp = dict(SPEC, out=name + '.html', **kw)
    p = tmp_path / (name + '.json')
    p.write_text(json.dumps(sp), encoding='utf-8')
    return str(p)


def test_build_refuses_a_frozen_spec_unless_forced(tiny_db, tmp_path):
    _, db = _db(tiny_db)
    sp = _spec(tmp_path, 't145-frozen', frozen=True)
    out = tmp_path / 'out'; out.mkdir()
    with pytest.raises(reports.Frozen):
        reports.build(sp, db=db, out_dir=str(out))
    assert not (out / 't145-frozen.html').exists()
    path, n = reports.build(sp, db=db, out_dir=str(out), force=True)
    assert os.path.isfile(path) and n > 0


@pytest.fixture
def spec_dir():
    """reports\\specs under the test HOME (conftest: a temp folder); removes only the files the test made."""
    import tempfile, paths
    assert os.path.abspath(paths.HOME).startswith(os.path.abspath(tempfile.gettempdir())), 'paths.HOME must be the test temp folder'
    d = os.path.join(paths.HOME, 'reports', 'specs')
    os.makedirs(d, exist_ok=True)
    assert not [f for f in os.listdir(d) if f.startswith('t145-')]
    made = []
    yield d, made
    for p in made:
        for f in (p, os.path.join(paths.HOME, 'reports', os.path.basename(p)[:-5] + '.html')):
            if os.path.exists(f): os.remove(f)


def _saved(spec_dir, name, **kw):
    d, made = spec_dir
    p = os.path.join(d, name + '.json')
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(dict(SPEC, out=name + '.html', **kw), f)
    made.append(p)
    return p


def test_rebuild_skips_and_lists_frozen_specs(tiny_db, tmp_path, spec_dir):
    _, db = _db(tiny_db)
    live = _saved(spec_dir, 't145-live')
    froz = _saved(spec_dir, 't145-kept', frozen=True)
    out = tmp_path / 'out'; out.mkdir()
    built, skipped = reports.rebuild(['t145-'], db=db, out_dir=str(out))
    assert [os.path.basename(o) for o, _ in built] == ['t145-live.html']
    assert skipped == [froz]
    assert not (out / 't145-kept.html').exists()
    assert live   # (built from its saved spec)


def test_build_refuses_to_overwrite_a_frozen_saved_report(tiny_db, tmp_path, spec_dir):
    """A new spec file with the frozen report's out name would overwrite its page and saved spec."""
    import paths
    _, db = _db(tiny_db)
    _saved(spec_dir, 't145-same', frozen=True)
    fresh = _spec(tmp_path, 't145-same')   # not frozen itself
    with pytest.raises(reports.Frozen, match='overwrite'):
        reports.build(fresh, db=db)
    assert not os.path.exists(os.path.join(paths.HOME, 'reports', 't145-same.html'))
    out = tmp_path / 'scratch'; out.mkdir()
    reports.build(fresh, db=db, out_dir=str(out))   # a scratch build touches nothing frozen


def test_cli_report_build_and_rebuild(tiny_db, tmp_path, spec_dir, monkeypatch, capsys):
    import paths
    from shotokan import cli
    _, db = _db(tiny_db)
    monkeypatch.setattr(paths, 'DB', db)
    froz = _saved(spec_dir, 't145-cli', frozen=True)
    with pytest.raises(SystemExit, match='refused: report t145-cli is frozen'):
        cli.main(['report', 'build', froz])
    assert not os.path.exists(os.path.join(paths.HOME, 'reports', 't145-cli.html'))
    cli.main(['report', 'build', froz, '--force'])
    assert os.path.exists(os.path.join(paths.HOME, 'reports', 't145-cli.html'))
    capsys.readouterr()
    cli.main(['report', 'rebuild', 't145-cli'])
    assert 'skipped (frozen)' in capsys.readouterr().out


def test_reanalyze_post_reports_step_skips_frozen(tiny_db, tmp_path, spec_dir):
    from shotokan import reanalyze
    _, db = _db(tiny_db)
    before = len([f for f in os.listdir(spec_dir[0]) if f.endswith('.json')])   # other tests' specs, if any were left
    _saved(spec_dir, 't145-post-live')
    _saved(spec_dir, 't145-post-kept', frozen=True)
    msg = reanalyze._post_step('reports', db, str(tmp_path), live=False)
    assert msg.startswith(f'{before + 1} reports') and 'skipped (frozen): t145-post-kept.json' in msg
    assert os.path.exists(os.path.join(str(tmp_path), 'reports', 't145-post-live.html'))
    assert not os.path.exists(os.path.join(str(tmp_path), 'reports', 't145-post-kept.html'))
