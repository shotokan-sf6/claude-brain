"""The writer lock's path and unreadable lock files (T-97 W4, shog 2026-12-17; the T-72 audit's F21).

One lock per database however its path is spelled (os.path.normcase(os.path.realpath(db))), and a lock file caught
mid-write (empty or half-written JSON) is read again a few times before the writer is refused."""
import json
import os
import threading
import time

import pytest

from shotokan.store import lock


def test_one_lock_path_per_database(tmp_path):
    db = str(tmp_path / 'sf6.db')
    other = str(tmp_path / 'sub' / '..' / 'sf6.db')
    assert lock.path(db) == lock.path(other)
    if os.name == 'nt':   # Windows paths are case-blind and take either slash: d:\x and D:/X are one file
        assert lock.path(db.upper()) == lock.path(db.lower()) == lock.path(db.replace('\\', '/'))


def test_symlinked_folder_shares_the_lock(tmp_path):
    real = tmp_path / 'real'
    real.mkdir()
    link = tmp_path / 'link'
    try:
        os.symlink(str(real), str(link), target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip('symlinks not available here')
    assert lock.path(str(link / 'sf6.db')) == lock.path(str(real / 'sf6.db'))


def test_lock_is_taken_by_either_spelling(tmp_path):
    db = str(tmp_path / 'sf6.db')
    lock.acquire('first', db, kind='session', session='t97-spell', hours=1)
    try:
        with pytest.raises(lock.Locked):
            lock.acquire('second', str(tmp_path / 'sub' / '..' / 'sf6.db') if os.name != 'nt' else db.upper())
    finally:
        lock.release(db, session='t97-spell')


def test_unreadable_lock_is_retried(tmp_path, monkeypatch):
    """A lock file caught between its creation and its JSON: once the other writer finishes (here: its process is gone,
    so the lock is stale), this writer takes the lock instead of being refused at once."""
    monkeypatch.setattr(lock, 'UNREADABLE_WAIT', 0.05, raising=False)
    db = str(tmp_path / 'sf6.db')
    p = lock.path(db)
    open(p, 'w').close()   # empty: mid-write

    def finish():
        tmp = p + '.w'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(dict(kind='process', owner='gone', pid=0, host=None, started='2026-12-17T00:00:00'), f)
        for _ in range(20):   # Windows refuses the replace while the reader has the file open for its moment
            try:
                os.replace(tmp, p); return
            except PermissionError:
                time.sleep(0.005)
    t = threading.Timer(0.08, finish)
    t.start()
    try:
        info = lock.acquire('t97 writer', db)
        assert info['pid'] == os.getpid()
    finally:
        t.join()
        lock.release(db, force=True)


def test_lock_that_stays_unreadable_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(lock, 'UNREADABLE_WAIT', 0.01, raising=False)
    db = str(tmp_path / 'sf6.db')
    p = lock.path(db)
    open(p, 'w').close()
    try:
        with pytest.raises(lock.Locked, match='could not be read'):
            lock.acquire('t97 writer', db)
    finally:
        os.remove(p)
