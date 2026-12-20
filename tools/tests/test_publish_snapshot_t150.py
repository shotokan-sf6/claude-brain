"""The publish build reads a frozen copy and needs no lock; its backup prune waits for shog's first apply (T-150 Q5 / Q6,
shog 2026-12-19). Temp databases and fake backup names only."""
import os
import sqlite3
import tempfile

from shotokan import publishing as P
from shotokan.store import lock


def test_snapshot_copy_is_a_temp_copy_while_locked(tiny_db):
    con, p = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000150', 'Snap-Test')"); con.commit()
    lock.release(p, force=True)
    lock.acquire('a batch', p, kind='session', session='t150-batch', hours=1)   # someone holds the writer lock
    try:
        with P.snapshot_copy(p) as src:
            folder = os.path.dirname(src)
            assert os.path.basename(src) == 'sf6.db'                          # the snapshot's source_name stays sf6.db
            assert os.path.commonpath([folder, tempfile.gettempdir()]) == tempfile.gettempdir()
            assert folder != os.path.dirname(p)
            c = sqlite3.connect(src)
            assert c.execute('SELECT name FROM players').fetchall() == [('Snap-Test',)]
            c.close()
        assert not os.path.exists(folder)                                      # deleted afterwards
        assert P.busy(p).startswith('a long job holds sf6.db')               # E2: the hourly run skips while a long job holds it
    finally:
        lock.release(p, session='t150-batch')


def test_publish_prune_waits_for_the_first_apply(tmp_path):
    db = str(tmp_path / 'sf6.db')
    open(db, 'wb').close()
    old = [f'{db}.bak-2026-10-0{i}-x.gz' for i in (2, 3)]   # October 2nd stays (the month's first); the 3rd is outside the rule
    newest = [f'{db}.bak-2026-11-1{i}-x.gz' for i in (1, 2, 3)]   # the newest 3 always stay
    for i, f in enumerate(old + newest):
        open(f, 'wb').write(b'x')
        os.utime(f, (1_800_000_000 + i, 1_800_000_000 + i))
    applied, keep, drop = P.prune_backups_step(db)
    assert not applied and drop == [old[1]] and os.path.exists(old[1])       # reported, not deleted
    open(db + '.prune-applied', 'w').write('2026-12-19T12:00:00\n')            # shog's first `db prune-backups --apply`
    applied, keep, drop = P.prune_backups_step(db)
    assert applied and drop == [old[1]] and not os.path.exists(old[1])


def test_read_only_uris_take_odd_folder_names(tiny_db, tmp_path):
    """A '#' or '%' in the path broke the raw f'file:{db}?mode=ro' URIs; pathlib's as_uri escapes them (checker, T-150)."""
    import shutil
    con, p = tiny_db
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T150-URI', '2026-12-19')"); con.commit()
    odd = tmp_path / 'odd #1 %41 folder'
    odd.mkdir()
    q = str(odd / 'sf6.db')
    lock.release(p, force=True)
    con.execute('PRAGMA wal_checkpoint(TRUNCATE)')
    shutil.copyfile(p, q)
    with P.snapshot_copy(q) as src:
        c = sqlite3.connect(src)
        assert c.execute('SELECT set_key FROM sets').fetchall() == [('T150-URI',)]
        c.close()
    assert P._snapshot_sets(q) == (1, '2026-12-19')


def test_combo_rebuild_reuses_the_window_backup(tiny_db):
    """character_combos.rebuild inside a lock window that has its backup takes no full backup of its own (checker, T-150)."""
    from shotokan import store
    import character_combos
    con, p = tiny_db
    lock.release(p, force=True)
    lock.acquire('chain', p, kind='session', session='t150-chain', hours=1, bind_pid=True)
    try:
        b1 = store.backup_recent(p, 'chain-start')
        con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T150-CMB', '2026-12-19')"); con.commit()
        before = sorted(f for f in os.listdir(os.path.dirname(p)) if '.bak-' in f)
        try:
            character_combos.rebuild(p, quiet=True)
        except Exception:
            pass   # an empty database may have nothing to build; the backup comes first
        assert sorted(f for f in os.listdir(os.path.dirname(p)) if '.bak-' in f) == before
        assert lock.status(p)['backup'] == b1
    finally:
        lock.release(p, session='t150-chain')


def test_hourly_publish_skips_only_for_a_long_job(tmp_path):
    """E2 (shog 2026-12-19): publish auto skips while a long job holds the lock; a short hold or no lock doesn't stop it."""
    db = str(tmp_path / 'sf6.db')
    open(db, 'wb').close()
    assert P.busy(db) is None
    lock.acquire('rev-1', db, kind='session', session='rev-1', short=True)
    try:
        assert P.busy(db) is None                       # a short hold: the run goes ahead (it builds from a copy)
    finally:
        lock.release(db, session='rev-1')
    lock.acquire('queue-run-1', db, kind='session', session='queue-run-1', hours=1, bind_pid=True)
    try:
        assert 'queue-run-1' in P.busy(db)              # a batch: skip this hour
    finally:
        lock.release(db, session='queue-run-1')
    assert P.busy(db) is None
