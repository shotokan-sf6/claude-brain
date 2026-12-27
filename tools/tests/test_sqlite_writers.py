"""No sf6.db writer outside the store (T-97 W5, shog 2026-12-17; the T-72 audit's Rule 5 group, F16-F18).

Every sqlite3.connect() under tools\\ (outside shotokan\\store, which owns the connections, and tests\\, which use temp
databases) must be one of:
  - read-only: ':memory:' or a URI with mode=ro;
  - locked: in the same function (or module body) a writer-lock call comes first (store.ensure / store.connect / lock.hold /
    lock.writer / lock.acquire), or store.ensure(<that connection>) follows (the documented connect-then-ensure pattern,
    ARCHITECTURE.md Rule 1: ensure() takes the writer lock before any write);
  - on the allow-list below, with its reason.
Anything else is a plain writable connection that skips the writer lock (one writer at a time) and ensure(): open it with
store.connect(db) (or readonly=True), or add a lock call. Static (AST) check: it can't tell which database a variable
names, which is what the allow-list is for.
"""
import ast
import os

import pytest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

STORE_NAMES = {'store', 'STORE', '_store'}
LOCK_NAMES = {'lock', 'DBL', 'LOCK'}

# (file relative to tools\, text on the connect's line) -> why it is allowed
ALLOW = {
    ('shotokan/turnsfill.py', "con = sqlite3.connect(path)   # not sf6.db"):
        "open_cache: the backfill's own work file (work\\turns-backfill\\cache.db); sf6.db goes through store.connect (T-263)",
    ('shotokan/review/ingest.py', "sqlite3.connect(ctx['db'])"):
        "the combos step's own connection inside the ingest, which already holds the writer lock; character_combos.build "
        "runs store.ensure on it before writing",
    ('shotokan/reanalyze.py', 'con = sqlite3.connect(db)'):
        "regen_reads / the combos post step: inside reanalyze's session lock (take_lock / inside_session), held by this "
        "process; quick_review_reads.main and character_combos.build run store.ensure",
    ('shotokan/readsregen.py', 'con = sqlite3.connect(db, timeout=timeout)'):
        "writable(): a BEGIN IMMEDIATE probe after a failed set, rolled back at once (writes nothing), inside reads regen's "
        "session lock held by this process (T-154)",
    ('shotokan/publishing.py', 'con = sqlite3.connect(path); n = 0'):
        "strip_private: writes only snapshot_copy's temporary publish copy, never sf6.db (it refuses paths.DB; T-250, "
        "tests/test_activity_t250.py)",
    ('shotokan/cli.py', 'rids = X.old_super_games(c)'):
        'reads only (old_super_games) before `extras` backs up and writes through capture_extras.process (store.ensure)',
}
ALLOW_FILES = {
    'shotokan/tickets/store.py': "tickets.db, the ticket tracker's own database (not sf6.db; its own schema and backups)",
}
# T-97 W2: unreferenced one-offs (covered by `cli.py reanalyze`), deleted by the coordinator after landing; drop this then.
PENDING_DELETE = {'relabel_moves.py', 'relabel_resolve.py'}


def _readonly(call):
    if not call.args:
        return False
    a = call.args[0]
    parts = [a] if isinstance(a, ast.Constant) else (a.values if isinstance(a, ast.JoinedStr) else [])
    texts = [p.value for p in parts if isinstance(p, ast.Constant) and isinstance(p.value, str)]
    return any(t == ':memory:' or 'mode=ro' in t for t in texts)


def _base(node):
    v = node.func.value
    return v.id if isinstance(v, ast.Name) else (v.attr if isinstance(v, ast.Attribute) else None)


def _is_connect(node):
    return (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'connect'
            and isinstance(node.func.value, ast.Name) and node.func.value.id == 'sqlite3')


def _lock_call(node):
    """(kind, first-arg name) for a writer-lock call, else None."""
    if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)):
        return None
    attr, base = node.func.attr, _base(node)
    first = node.args[0].id if node.args and isinstance(node.args[0], ast.Name) else None
    if attr == 'ensure' and base in STORE_NAMES:
        return 'ensure', first
    if attr == 'connect' and base in STORE_NAMES:
        ro = any(k.arg == 'readonly' and not (isinstance(k.value, ast.Constant) and not k.value.value) for k in node.keywords)
        return (None if ro else ('connect', None))
    if attr in ('hold', 'writer', 'acquire') and base in LOCK_NAMES:
        return 'lock', None
    return None


def _scopes(tree):
    """Yield (scope node, [nodes in it, not in nested functions])."""
    todo = [tree]
    while todo:
        scope = todo.pop()
        own, stack = [], list(ast.iter_child_nodes(scope))
        while stack:
            n = stack.pop()
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                todo.append(n); continue
            own.append(n); stack.extend(ast.iter_child_nodes(n))
        yield scope, own


def violations(src, rel='<src>'):
    """[(line, text)] of writable sqlite3 connections in src that take no writer lock (see the module docstring)."""
    tree = ast.parse(src)
    lines = src.splitlines()
    out = []
    for _, nodes in _scopes(tree):
        target = {}
        for n in nodes:
            if isinstance(n, ast.Assign) and _is_connect(n.value) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                target[id(n.value)] = n.targets[0].id
        locks = [(n.lineno, _lock_call(n)) for n in nodes if _lock_call(n)]
        for n in nodes:
            if not _is_connect(n) or _readonly(n):
                continue
            name = target.get(id(n))
            if any(ln <= n.lineno for ln, _ in locks):
                continue   # the writer lock is taken first in this function
            if name and any(k == ('ensure', name) and ln >= n.lineno for ln, k in locks):
                continue   # connect, then store.ensure(con): ensure takes the lock before any write
            text = lines[n.lineno - 1].strip()
            if any(rel == f and t in text for f, t in ALLOW):
                continue
            out.append((n.lineno, text))
    return out


def _files():
    for root, dirs, files in os.walk(TOOLS):
        rel_root = os.path.relpath(root, TOOLS).replace(os.sep, '/')
        dirs[:] = [d for d in dirs if not d.startswith(('_', '.')) and d not in ('__pycache__', 'backup')
                   and not (rel_root == '.' and d == 'tests')
                   and not (rel_root == 'shotokan' and d == 'store')]
        for f in files:
            if f.endswith('.py') and not f.startswith('_'):
                rel = (f if rel_root == '.' else f'{rel_root}/{f}')
                if rel not in ALLOW_FILES and rel not in PENDING_DELETE:
                    yield rel


def test_no_sf6db_writer_outside_the_store():
    bad = []
    for rel in _files():
        src = open(os.path.join(TOOLS, rel), encoding='utf-8').read()
        bad += [f'{rel}:{ln}: {t}' for ln, t in violations(src, rel)]
    assert not bad, ('writable sqlite3 connections that skip the writer lock (open them with store.connect(db), or '
                     'readonly / mode=ro; see tests/test_sqlite_writers.py):\n  ' + '\n  '.join(bad))


def test_allow_list_entries_still_match():
    """An allow-list entry whose line is gone is stale: remove it (keeps the list small and honest)."""
    stale = []
    for f, t in ALLOW:
        p = os.path.join(TOOLS, f)
        if not os.path.exists(p) or t not in open(p, encoding='utf-8').read():
            stale.append(f'{f}: {t}')
    assert not stale, 'stale allow-list entries: ' + '; '.join(stale)


@pytest.mark.parametrize('src, bad', [
    ("import sqlite3\ndef f(db):\n    con = sqlite3.connect(db)\n    con.execute('DELETE FROM x')\n", True),
    ("import sqlite3\ncon = sqlite3.connect(DB)\n", True),
    ("import sqlite3\ndef f(db):\n    return sqlite3.connect(f'file:{db}?mode=ro', uri=True)\n", False),
    ("import sqlite3\nref = sqlite3.connect(':memory:')\n", False),
    ("import sqlite3\ndef f(db):\n    con = sqlite3.connect(db); STORE.ensure(con, db)\n", False),
    ("import sqlite3\ndef f(db):\n    con = sqlite3.connect(db)\n    x = 1\n    STORE.ensure(con)\n", False),
    ("import sqlite3\ndef f(db):\n    lock.hold('me', db)\n    con = sqlite3.connect(db)\n", False),
    ("import sqlite3\ndef f(db):\n    store.connect(db).close()\n    con = sqlite3.connect(db)\n", False),
    ("import sqlite3\ndef f(db):\n    store.connect(db, readonly=True).close()\n    con = sqlite3.connect(db)\n", True),
    ("import sqlite3\ndef f(db):\n    con = sqlite3.connect(db)\n    other = sqlite3.connect(db)\n    STORE.ensure(other)\n", True),
    ("import sqlite3\ndef f(db):\n    STORE.ensure(c)\n    def g():\n        return sqlite3.connect(db)\n", True),
])
def test_the_rule(src, bad):
    """The classification itself: plain writable connects are caught; read-only, lock-first and connect-then-ensure pass;
    a lock in an outer function doesn't cover a nested one."""
    assert bool(violations(src)) is bad
