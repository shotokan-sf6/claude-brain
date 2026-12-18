"""tickets.db backups are atomic (T-119, shog 2026-12-17): VACUUM INTO a .tmp beside the database, renamed to the final
<db>.bak-<date>-<label>[N] only once whole; a failed backup leaves no file under either name. On a temp tickets.db."""
import glob
import sqlite3
import types

import pytest

from shotokan.tickets import store as TS


@pytest.fixture
def db(tmp_path):
    p = str(tmp_path / 'tickets.db')
    con = TS.connect(p)
    TS.add(con, 'A test ticket', 'todo', who='test')
    con.close()
    return p


def test_failed_backup_leaves_no_partial_file(db, monkeypatch):
    had = set(glob.glob(db + '.bak-*'))
    real = sqlite3.connect

    class Torn:   # VACUUM INTO dies halfway (disk full, killed process) after writing part of the file
        def __init__(self, c): self.c = c
        def execute(self, sql, args=()):
            if sql.startswith('VACUUM INTO'):
                with open(args[0], 'wb') as f:
                    f.write(b'half a backup')
                raise sqlite3.OperationalError('disk full')
            return self.c.execute(sql, args)
        def close(self): self.c.close()
    monkeypatch.setattr(TS, 'sqlite3', types.SimpleNamespace(connect=lambda *a, **k: Torn(real(*a, **k)),
                                                             OperationalError=sqlite3.OperationalError))
    with pytest.raises(sqlite3.OperationalError):
        TS.backup(db, 'torn')
    assert set(glob.glob(db + '.bak-*')) == had   # nothing that looks like a backup, and no .tmp left behind


def test_backup_writes_the_final_file(db):
    a = TS.backup(db, 'manual')
    b = TS.backup(db, 'manual')
    assert a.endswith('-manual') and b == a + '2'   # naming and the dedupe loop unchanged
    for p in (a, b):
        c = sqlite3.connect(f'file:{p}?mode=ro', uri=True)
        try:
            assert c.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            assert c.execute('SELECT title FROM tickets').fetchone()[0] == 'A test ticket'
        finally:
            c.close()
    assert glob.glob(db + '.bak-*.tmp') == []
