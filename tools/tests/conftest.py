r"""Test setup (T-89, ADR 0006): tools\ on sys.path, and every data path pointed at a temp folder BEFORE anything imports
paths.py, so no test can read or write the live sf6.db, replays, history, feedback, the ticket database or the web repo.
Synthetic data only: fixtures\ holds a hand-built capture; the tiny sf6.db is built from schema.sql per test (tiny_db).

Run: py tools\cli.py test [-k EXPR]   (or py -m pytest tools\tests from the coaching folder)
"""
import atexit, os, shutil, sys, tempfile

import pytest

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures')
if 'paths' in sys.modules:
    raise RuntimeError('paths.py was imported before the test setup: data paths would point at live data')
sys.path.insert(0, TOOLS)

HOME = tempfile.mkdtemp(prefix='shotokan-tests-')
atexit.register(shutil.rmtree, HOME, True)
LIVE_DB = os.path.join(HOME, 'history', 'sf6.db')   # paths.DB in tests: never created; the code gates protect this path
os.makedirs(os.path.dirname(LIVE_DB), exist_ok=True)
for k, v in dict(SHOTOKAN_HOME=HOME, SHOTOKAN_DB=LIVE_DB, SHOTOKAN_REPLAYS=os.path.join(HOME, 'replays'),
                 SHOTOKAN_FEEDBACK=os.path.join(HOME, 'feedback'), SHOTOKAN_WEB=os.path.join(HOME, 'web'),
                 SHOTOKAN_MANUAL=os.path.join(HOME, 'manual'), SHOTOKAN_TICKETS=os.path.join(HOME, 'history', 'tickets', 'tickets.db'),
                 SHOTOKAN_TICKETS_URL='http://127.0.0.1:9', SHOTOKAN_BEH_CACHE=os.path.join(HOME, 'history', 'beh_cache.json'),
                 SHOTOKAN_CAPTURE_DIRS='', SHOTOKAN_PLAYER='P1-Test', SHOTOKAN_CFN_ID='', SF6_MOVES='',
                 SHOTOKAN_ACTION_IDS=os.path.join(HOME, 'frame_data', 'action_ids.json'),   # T-114: no move id map unless a test writes one
                 SHOTOKAN_FRAME_REF=os.path.join(HOME, 'frame_ref')).items():   # T-188: no measured / Capcom frame values unless a test writes them
    os.environ[k] = v   # set (not setdefault): wins over tools\.env, which paths.py reads with setdefault
os.environ.pop('SHOTOKAN_SESSION', None)


@pytest.fixture
def tiny_db(tmp_path):
    """(connection, path): an empty sf6.db in a temp folder, built by store.connect() from schema.sql with every migration
    run. Not paths.DB, so the code gate (pending migrations need approved code on the live db) doesn't apply."""
    from shotokan import store
    p = str(tmp_path / 'sf6.db')
    con = store.connect(p)
    yield con, p
    con.close()


@pytest.fixture
def capture_path():
    """The hand-built capture (fixtures\\drive_lens.json, from fixtures\\synthetic_capture.py)."""
    return os.path.join(FIXTURES, 'drive_lens.json')
