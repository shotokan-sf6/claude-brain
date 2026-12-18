"""Store migrations (Rule 1): an empty temp sf6.db built from schema.sql runs every migration up to the latest
user_version and is then in step with schema.sql and layers.py; ensure() again changes nothing."""
from shotokan import store


def test_empty_db_migrates_to_latest(tiny_db):
    con, p = tiny_db
    latest = store.latest_version()
    assert latest >= 20
    assert con.execute('PRAGMA user_version').fetchone()[0] == latest
    assert store.check(con) == []


def test_migration_files_numbered_once():
    ms = store.migrations()
    vs = [v for v, _, _ in ms]
    assert vs == sorted(set(vs)), 'two migrations share a number'
    assert vs == list(range(1, len(vs) + 1)), 'a gap in the migration numbers'


def test_ensure_is_idempotent(tiny_db):
    con, p = tiny_db
    assert store.ensure(con, p) == []


def test_every_table_has_a_layer(tiny_db):
    from shotokan.store import layers
    con, _ = tiny_db
    tables = {t for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
    assert tables - set(layers.TABLES) == set()
