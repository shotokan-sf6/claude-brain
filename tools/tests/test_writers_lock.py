"""The old sf6.db writers take the writer lock (T-97 W1, shog 2026-12-17; the T-72 audit's F16, F17, F18).

flag_ranked_notables, archetype_calibrate, spectra_calibrate, projectile_backfill, turns_backfill,
shared_core_structure.backfill and lethal_check main open sf6.db through store.connect: refused (lock.Locked) before any
write while another writer holds the database, allowed inside that writer's session (how `reanalyze --post` runs
spectra_calibrate) and re-entrant when this process already holds the process lock (how `publish auto` runs
flag_ranked_notables). Dry runs only read and take no lock. On a tiny temp sf6.db with made-up players."""
import json
import sqlite3
import sys

import pytest

from shotokan import store
from shotokan.store import lock

SESSION = 't97-other-writer'


@pytest.fixture
def db(tmp_path):
    """A temp sf6.db with one made-up ranked player, and no lock held on it."""
    p = str(tmp_path / 'sf6.db')
    con = store.connect(p)
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'Ranked-Test'), (2, '900000002', 'Other-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id) VALUES ('T97SET', '2026-12-17', 1, 2)")
    con.commit(); con.close()
    lock.release(p, force=True)   # store.connect held the process lock for the rest of the process: drop it
    yield p
    if lock.status(p):
        lock.release(p, force=True)


@pytest.fixture
def rankings(tmp_path):
    p = tmp_path / 'rankings.json'
    p.write_text(json.dumps(dict(pulled_at='2026-12-17T00:00:00', per_character={},
                                 overall=[dict(cfn_id='900000001', rank=1)])), encoding='utf-8')
    return str(p)


@pytest.fixture
def other_writer(db):
    """Another writer's session lock on db (this process is not part of it)."""
    lock.acquire('another writer', db, kind='session', session=SESSION, hours=1)
    yield
    lock.release(db, session=SESSION)


def _flags(db):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    try:
        return con.execute("SELECT COUNT(*) FROM player_flags WHERE flag = 'notable'").fetchone()[0]
    finally:
        con.close()


def _entry_points(db, rankings, monkeypatch):
    import flag_ranked_notables, archetype_calibrate, spectra_calibrate, projectile_backfill, turns_backfill
    import shared_core_structure, lethal_check
    monkeypatch.setattr(sys, 'argv', ['lethal_check.py', db, '--all'])
    return {
        'flag_ranked_notables.update': lambda: flag_ranked_notables.update(db, rankings),
        'archetype_calibrate.calibrate': lambda: archetype_calibrate.calibrate(db, rewrite=False),
        'spectra_calibrate.calibrate': lambda: spectra_calibrate.calibrate(db),
        'projectile_backfill.backfill': lambda: projectile_backfill.backfill(db, workers=1),
        'turns_backfill.backfill': lambda: turns_backfill.backfill(db, workers=1),
        'shared_core_structure.backfill': lambda: shared_core_structure.backfill(db),
        'lethal_check.main': lethal_check.main,
    }


def test_refused_while_another_writer_holds_the_db(db, rankings, other_writer, monkeypatch):
    for name, run in _entry_points(db, rankings, monkeypatch).items():
        with pytest.raises(lock.Locked):
            run()
            pytest.fail(f'{name} wrote without the writer lock')
    assert _flags(db) == 0


def test_inside_the_holders_session(db, rankings, other_writer, monkeypatch):
    """`reanalyze --post` and a coordinator's session run these with SHOTOKAN_SESSION set: no deadlock, they write."""
    import flag_ranked_notables, shared_core_structure
    monkeypatch.setenv(lock.SESSION_ENV, SESSION)
    assert [n for _, n, _ in flag_ranked_notables.update(db, rankings)] == ['Ranked-Test']
    assert _flags(db) == 1
    assert shared_core_structure.backfill(db) == 1   # one set: its counters stored under the session
    run = _entry_points(db, rankings, monkeypatch)   # the ones that run on a set with no games (the calibrations need a pool)
    for name in ('projectile_backfill.backfill', 'turns_backfill.backfill', 'lethal_check.main'):
        run[name]()


def test_reentrant_under_this_process_lock(db, rankings):
    """`publish auto` holds the process lock (lock.hold) and then calls flag_ranked_notables.update in-process."""
    import flag_ranked_notables
    lock.hold('publish auto', db)
    try:
        flag_ranked_notables.update(db, rankings)
        assert _flags(db) == 1
    finally:
        lock.release(db, force=True)


def test_dry_run_reads_only(db, rankings, other_writer):
    import flag_ranked_notables
    assert len(flag_ranked_notables.update(db, rankings, dry=True)) == 1
    assert _flags(db) == 0
