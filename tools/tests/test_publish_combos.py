"""`publish auto --combos` rebuilds the combo sheets in-process under its own writer lock (T-119, shog 2026-12-17).

publish auto holds the sf6.db process lock (lock.hold) for the rest of its run. It used to start character_combos.py as a
child process, whose lock.hold was refused (Locked, exit 1): a process lock is re-entrant only within one process. Now it
calls character_combos.rebuild() in-process, which takes the lock (re-entrant), backs up and builds. The command line keeps
its behaviour: a write takes the lock and a backup, --dry-run only reads. On a tiny temp sf6.db; the heavy combo build is
replaced by a stub where only the locking matters."""
import glob
import os
import sys

import pytest

from shotokan import store
from shotokan.store import lock

SESSION = 't119-other-writer'


class Reached(Exception):
    """publish auto got past the combos step (to prepare())."""


@pytest.fixture
def db(tiny_db):
    """A temp sf6.db with no lock held on it (store.connect held this process's lock: dropped)."""
    con, p = tiny_db
    con.close()
    lock.release(p, force=True)
    yield p
    if lock.status(p):
        lock.release(p, force=True)


@pytest.fixture
def other_writer(db):
    """Another writer's session lock on db (this process is not part of it)."""
    lock.acquire('another writer', db, kind='session', session=SESSION, hours=1)
    yield
    lock.release(db, session=SESSION)


def _stub_build(monkeypatch, db, seen):
    import character_combos

    def build(con, chars=None, dry_run=False, quiet=False):
        seen.append(dict(lock=lock.status(db), chars=chars, dry_run=dry_run))
        return [dict(char='Test-Char')]
    monkeypatch.setattr(character_combos, 'build', build)


def test_publish_auto_combos_runs_under_its_own_lock(db, monkeypatch):
    """The combos step runs while publish auto holds the process lock, with no Locked (the old child process was refused:
    'failed character_combos.py exit 1')."""
    from shotokan import publishing as P, codegate
    import flag_ranked_notables
    seen = []
    _stub_build(monkeypatch, db, seen)
    monkeypatch.setattr(P.paths, 'DB', db)
    monkeypatch.setattr(P, '_cfg', lambda: dict(upload_target='test-target', admin_host='test-admin'))
    monkeypatch.setattr(codegate, 'status', lambda *a, **k: None)
    monkeypatch.setattr(codegate, 'short', lambda *a, **k: '')
    monkeypatch.setattr(P, 'busy', lambda *a, **k: None)
    monkeypatch.setattr(P, '_load_state', lambda: {})
    monkeypatch.setattr(P, 'fingerprint', lambda cfg=None, db=None: dict(content={'sets': 'x'}, sets=[1, '2026-12-17'], stat='s'))
    monkeypatch.setattr(flag_ranked_notables, 'update', lambda *a, **k: [])

    def reached(protect=()):
        raise Reached
    monkeypatch.setattr(P, 'prepare', reached)
    with pytest.raises(Reached):
        res = P._auto(combos=True)
        pytest.fail(f'publish auto stopped at the combos step: {res}')
    assert len(seen) == 1, 'the combo build did not run in this process'
    held = seen[0]['lock']
    assert held and held['live'] and held['kind'] == 'process' and held['pid'] == os.getpid()
    assert held['owner'] == 'publish auto'   # built under publish auto's own lock, not a new one


def test_publish_auto_reports_a_failed_rebuild(db, monkeypatch):
    """An exception in the rebuild is 'failed character_combos', exit 1, and the run stops there."""
    from shotokan import publishing as P, codegate
    import character_combos, flag_ranked_notables

    def boom(con, chars=None, dry_run=False, quiet=False):
        raise ValueError('no combos')
    monkeypatch.setattr(character_combos, 'build', boom)
    monkeypatch.setattr(P.paths, 'DB', db)
    monkeypatch.setattr(P, '_cfg', lambda: dict(upload_target='test-target', admin_host='test-admin'))
    monkeypatch.setattr(codegate, 'status', lambda *a, **k: None)
    monkeypatch.setattr(codegate, 'short', lambda *a, **k: '')
    monkeypatch.setattr(P, 'busy', lambda *a, **k: None)
    monkeypatch.setattr(P, '_load_state', lambda: {})
    monkeypatch.setattr(P, 'fingerprint', lambda cfg=None, db=None: dict(content={'sets': 'x'}, sets=[1, '2026-12-17'], stat='s'))
    monkeypatch.setattr(flag_ranked_notables, 'update', lambda *a, **k: [])
    monkeypatch.setattr(P, 'prepare', lambda protect=(): pytest.fail('publish auto went on after a failed rebuild'))
    res, code = P._auto(combos=True)
    assert code == 1 and res.startswith('failed character_combos') and 'no combos' in res


def test_rebuild_is_reentrant_under_a_held_lock(db, monkeypatch):
    """rebuild() inside a writer that already holds the process lock: no Locked, built under the holder's lock, a backup
    taken first, and the holder's lock still held afterwards."""
    import character_combos
    seen = []
    _stub_build(monkeypatch, db, seen)
    lock.hold('publish auto', db)
    had = set(store.finished_backups(db))
    assert character_combos.rebuild(db, quiet=True) == [dict(char='Test-Char')]
    assert seen and seen[0]['lock']['owner'] == 'publish auto'
    assert set(store.finished_backups(db)) - had, 'no backup before the write'
    held = lock.status(db)
    assert held and held['live'] and held['pid'] == os.getpid() and held['owner'] == 'publish auto'


def test_rebuild_refused_while_another_writer_holds_the_db(db, other_writer, monkeypatch):
    """Refused before any backup or write."""
    import character_combos
    seen = []
    _stub_build(monkeypatch, db, seen)
    had = set(glob.glob(f'{db}.bak-*'))
    with pytest.raises(lock.Locked):
        character_combos.rebuild(db)
    assert seen == [] and set(glob.glob(f'{db}.bak-*')) == had


def test_command_line_unchanged(db, monkeypatch, capsys):
    """`character_combos.py DB --char X` writes under the lock with a fresh backup; --dry-run takes no lock (runs while
    another writer holds sf6.db)."""
    import character_combos
    seen = []
    _stub_build(monkeypatch, db, seen)
    had = set(store.finished_backups(db))
    monkeypatch.setattr(sys, 'argv', ['character_combos.py', db, '--char', 'Test-Char'])
    character_combos.main()
    assert 'wrote 1 characters to character_combos' in capsys.readouterr().out
    assert seen[-1]['chars'] == ['Test-Char'] and not seen[-1]['dry_run'] and seen[-1]['lock']['pid'] == os.getpid()
    assert len(set(store.finished_backups(db)) - had) == 1
    lock.release(db, force=True)
    lock.acquire('another writer', db, kind='session', session=SESSION, hours=1)
    try:
        monkeypatch.setattr(sys, 'argv', ['character_combos.py', db, '--dry-run'])
        character_combos.main()
        assert seen[-1]['dry_run'] and seen[-1]['lock']['kind'] == 'session'
    finally:
        lock.release(db, session=SESSION)
