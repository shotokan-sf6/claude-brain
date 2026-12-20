"""sf6.db backups are atomic and reused only while the database is unchanged (T-97 W3, shog 2026-12-17; the T-72 audit's
F20). A backup is written as .tmp / .gz.part and renamed to .gz only when whole; backup_recent counts only finished
backups and reuses one only when its recorded content marker equals the database's now. On a tiny temp sf6.db."""
import datetime
import glob
import gzip
import os
import shutil
import sqlite3
import time

import pytest

from shotokan import store


@pytest.fixture
def db(tiny_db):
    con, p = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'Backup-Test-A'), (2, '900000002', 'Backup-Test-B')")
    con.execute("INSERT INTO sets (set_key, played_date, ingested_at) VALUES ('T97SET1', '2026-12-17', '2026-12-17T10:00:00')")
    con.commit()
    yield p, con


def _whole(path):
    """The backup decompresses to a database that passes the integrity check."""
    out = path + '.check.db'
    with gzip.open(path, 'rb') as f, open(out, 'wb') as o:
        shutil.copyfileobj(f, o)
    c = sqlite3.connect(out)
    try:
        return c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    finally:
        c.close()


def test_failed_backup_leaves_no_gz(db, monkeypatch):
    p, _ = db

    def torn(src, dst, length=0):   # the gzip write dies halfway (disk full, killed process)
        dst.write(src.read(1000)); raise OSError('disk full')
    had = set(glob.glob(f'{p}.bak-*'))   # the tiny db's own migration backup
    monkeypatch.setattr(store.shutil, 'copyfileobj', torn)
    with pytest.raises(OSError):
        store.backup(p, 'torn')
    assert glob.glob(f'{p}.bak-*torn*.gz') == []    # no half-written backup that looks finished
    assert set(glob.glob(f'{p}.bak-*')) == had      # and the temp files are cleaned up


def test_backup_recent_ignores_crash_leftovers(db):
    p, _ = db
    stamp = datetime.date.today().isoformat()
    left = [f'{p}.bak-{stamp}-crashed.tmp', f'{p}.bak-{stamp}-crashed2.gz.part']
    for f in left:
        open(f, 'wb').write(b'half a backup')
    b = store.backup_recent(p, 'after-crash')
    assert b not in left and b.endswith('.gz') and _whole(b)


def test_reused_only_while_unchanged(db):
    """Outside a lock window (T-150: inside one, the window's first backup stands; test_store_lock_t150.py)."""
    p, con = db
    from shotokan.store import lock
    lock.release(p, force=True)   # tiny_db's store.connect held the process lock: this is T-97's rule on its own
    b1 = store.backup_recent(p, 'first')
    assert store.backup_recent(p, 'second') == b1            # nothing changed: the same backup
    con.execute("INSERT INTO sets (set_key, played_date, ingested_at) VALUES ('T97SET2', '2026-12-17', '2026-12-17T11:00:00')")
    con.commit()
    b2 = store.backup_recent(p, 'after-ingest')
    assert b2 != b1 and _whole(b2)                            # a set was ingested since: a new backup
    assert store.backup_recent(p, 'again') == b2


@pytest.mark.parametrize('change', [
    "UPDATE sets SET ingested_at = '2026-12-17T12:00:00' WHERE set_key = 'T97SET1'",   # a re-ingest
    "DELETE FROM sets WHERE set_key = 'T97SET1'",                                       # delete-set
    "INSERT INTO player_flags (player_id, flag, note, added) VALUES (2, 'notable', 'test', '2026-12-17')",
    "INSERT OR REPLACE INTO settings (key, value) VALUES ('t97', 'calibrated')",
])
def test_marker_sees_writes(db, change):
    p, con = db
    before = store.marker(p)
    con.execute(change); con.commit()
    assert store.marker(p) != before


def test_marker_matches_its_backup(db):
    """The marker recorded for a backup (taken from the copy itself) equals the database's: VACUUM INTO keeps row counts,
    rowids (here with a gap from a delete) and every value the marker reads."""
    p, con = db
    con.execute('DELETE FROM players WHERE player_id = 1'); con.commit()
    b = store.backup(p, 'same')
    assert store._load_registry(p)[os.path.basename(b)]['marker'] == store.marker(p)


def test_backup_without_marker_is_not_reused(db):
    """A backup from before T-97 (no recorded marker) can't prove it matches: a new one is taken."""
    p, _ = db
    old = f'{p}.bak-{datetime.date.today().isoformat()}-old.gz'
    b = store.backup(p, 'x')
    shutil.copyfile(b, old)
    os.remove(b)
    reg = store._load_registry(p); reg.pop(os.path.basename(b)); store._save_registry(p, reg)
    os.utime(old)
    assert store.backup_recent(p, 'new') not in (old, b)


def test_prune_leaves_backups_being_written(db):
    p, _ = db
    stamp = datetime.date.today().isoformat()
    fresh, stale = f'{p}.bak-{stamp}-busy.tmp', f'{p}.bak-{stamp}-dead.gz.part'
    for f in (fresh, stale):
        open(f, 'wb').write(b'x')
    t = time.time() - 2 * 86400
    os.utime(stale, (t, t))
    b = store.backup(p, 'real')
    keep, drop = store.prune_backups(p)
    assert fresh not in keep + drop      # a backup being written is left alone
    assert stale in drop                 # a crashed one's leftover, over a day old, goes
    assert b in keep
