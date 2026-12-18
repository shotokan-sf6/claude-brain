"""Ingest all or nothing per step (T-85, shog 2026-12-17; review/ingest.py): an optional step that raises leaves no rows,
is logged and reported, and the set goes on; a step that commits by itself is refused; a failing required step rolls the
whole set back. On a tiny temp sf6.db with stand-in steps (the real steps need analyzer output)."""
import os
import sqlite3

import pytest

from shotokan.review import ingest as I


def _put(ctx, key):
    ctx['con'].execute('INSERT INTO settings (key, value) VALUES (?, ?)', (key, 'x'))


def _set(ctx):
    ctx['con'].execute("INSERT INTO sets (set_key, code_version) VALUES ('T89SET', ?)", (ctx['code_version'],))
    ctx['key'] = 'T89SET'
    _put(ctx, 't89-set')
    return 'set'


def _ok(ctx):
    _put(ctx, 't89-ok'); return 'ok'


def _boom(ctx):
    _put(ctx, 't89-boom'); raise ValueError('optional step failed halfway')


def _self_commit(ctx):
    _put(ctx, 't89-selfcommit'); ctx['con'].commit(); return 'committed by itself'


def _late_boom(ctx):
    _put(ctx, 't89-late'); raise RuntimeError('after commit')


def _late_ok(ctx):
    _put(ctx, 't89-late-ok'); return 'late ok'


def _required_boom(ctx):
    _put(ctx, 't89-required'); raise KeyError('required step failed')


def _keys(db):
    con = sqlite3.connect(db)
    try:
        return {k for (k,) in con.execute("SELECT key FROM settings WHERE key LIKE 't89-%'")}, \
               {k for (k,) in con.execute('SELECT set_key FROM sets')}
    finally:
        con.close()


@pytest.fixture
def db(tiny_db):
    con, p = tiny_db
    con.close()   # ingest opens its own connection
    return p


def test_optional_failures_leave_no_rows(db, monkeypatch):
    monkeypatch.setattr(I, 'STEPS', [('set', _set, True, ''), ('boom', _boom, False, ''), ('ok', _ok, False, ''),
                                     ('selfcommit', _self_commit, False, ''), ('commit', I._commit, True, None),
                                     ('late_boom', _late_boom, False, ''), ('late_ok', _late_ok, False, '')])
    report = []
    assert I.ingest('unused', {}, db=db, backup=False, quiet=True, report=report) == 'T89SET'
    keys, sets = _keys(db)
    assert keys == {'t89-set', 't89-ok', 't89-late-ok'}       # boom, selfcommit and late_boom left nothing behind
    assert sets == {'T89SET'}
    ok = {name: good for name, _, good in report}
    assert ok == {'set': True, 'boom': False, 'ok': True, 'selfcommit': False, 'commit': True, 'late_boom': False, 'late_ok': True}
    msg = {name: m for name, m, _ in report}
    assert 'not authorized' in msg['selfcommit'] and 'pass commit=False' in msg['selfcommit']
    log = open(os.path.join(os.path.dirname(db), I.FAILURE_LOG), encoding='utf-8').read()
    assert 'step=boom optional' in log and 'step=late_boom optional' in log and 'set=T89SET' in log
    assert not os.path.exists(db + '-journal')


def test_required_failure_rolls_back_the_set(db, monkeypatch):
    monkeypatch.setattr(I, 'STEPS', [('set', _set, True, ''), ('ok', _ok, False, ''), ('mr', _required_boom, True, ''),
                                     ('commit', I._commit, True, None)])
    with pytest.raises(KeyError):
        I.ingest('unused', {}, db=db, backup=False, quiet=True)
    keys, sets = _keys(db)
    assert keys == set() and sets == set()
    assert 'step=mr required' in open(os.path.join(os.path.dirname(db), I.FAILURE_LOG), encoding='utf-8').read()


def test_code_version_written(db, monkeypatch):
    monkeypatch.setattr(I, 'STEPS', [('set', _set, True, ''), ('commit', I._commit, True, None)])
    I.ingest('unused', {}, db=db, backup=False, quiet=True)
    con = sqlite3.connect(db)
    v = con.execute("SELECT code_version FROM sets WHERE set_key = 'T89SET'").fetchone()[0]
    con.close()
    assert v.startswith('unapproved:')   # no approval recorded in the temp home
