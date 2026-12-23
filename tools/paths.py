"""Where SHOTOKAN's local data lives. Set environment variables (or put them in tools/.env) instead of editing code.

  SHOTOKAN_HOME          the coaching folder (replays, history, reviews). Default: the folder above tools/,
                         which is right when tools/ sits inside the coaching folder (e.g. <coaching folder>\\tools).
  SHOTOKAN_REPLAYS       capture files and videos. Default: $SHOTOKAN_HOME/replays
  SHOTOKAN_DB            the history database. Default: $SHOTOKAN_HOME/history/sf6.db
  SHOTOKAN_FEEDBACK      the review feedback loop (focus.json, corrections.md). Default: $SHOTOKAN_HOME/feedback
  SHOTOKAN_WEB           the site's web repo checkout (publish.py, docs). Default: $SHOTOKAN_HOME/Docker/web
  SHOTOKAN_MANUAL        the site manual's version store (shotokan/manual.py). Default: $SHOTOKAN_HOME/manual
  SHOTOKAN_TICKETS       the ticket tracker's database (shotokan/tickets). Default: $SHOTOKAN_HOME/history/tickets/tickets.db
  SHOTOKAN_TICKETS_URL   the ticket app the CLI goes through while it serves that file. Default: http://127.0.0.1:8200
  SHOTOKAN_BEH_CACHE     the behaviour-count cache the spectra read (shotokan/behcache.py, T-86). Default:
                         $SHOTOKAN_HOME/history/beh_cache.json (runtime caches live in history/, never in tools/)
  SHOTOKAN_CAPTURE_DIRS  extra folders to search for captures, separated by os.pathsep (';' on Windows, ':' elsewhere).
  SF6_MOVES              move-name files (data/sf6_moves from the mods repo); read by shared_core_analyze.py.
  SHOTOKAN_PLAYER        the player in focus (your in-game name). Default: player_name in $SHOTOKAN_HOME/shotokan.json.
  SHOTOKAN_CFN_ID        their CFN ID. Default: cfn_id in shotokan.json.
  SHOTOKAN_DRILLS        the SF6 Drill Share mod's drills folder (cli.py drill, T-178). Default: $REFRAMEWORK_DATA/sf6_training_share/drills
                         when REFRAMEWORK_DATA is set (the game's reframework/data folder, as batch_record.py reads it), else
                         drills_dir in shotokan.json; none set: cli.py drill needs --out.

shotokan.json (written by the plugin's setup, or by hand):
  {"player_name": "<player>", "other_names": ["shog"], "cfn_id": "{{PLAYER_CFN_ID}}", "main_character": "Cammy", "control": "Classic"}

A tools/.env file (KEY=value per line, # comments) is read first; real environment variables win over it.
"""
import json, os

TOOLS = os.path.dirname(os.path.abspath(__file__))


def _load_env(path=os.path.join(TOOLS, '.env')):
    if not os.path.exists(path):
        return
    for line in open(path, encoding='utf-8'):
        line = line.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        k, v = line.split('=', 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_env()
HOME = os.environ.get('SHOTOKAN_HOME') or os.path.dirname(TOOLS)
REPLAYS = os.environ.get('SHOTOKAN_REPLAYS') or os.path.join(HOME, 'replays')
DB = os.environ.get('SHOTOKAN_DB') or os.path.join(HOME, 'history', 'sf6.db')
FEEDBACK = os.environ.get('SHOTOKAN_FEEDBACK') or os.path.join(HOME, 'feedback')   # focus.json + corrections.md (2026-12-15)
# the site's web repo checkout (publisher, docs) and the manual's version store (2026-12-15, shotokan/manual.py)
WEB = os.environ.get('SHOTOKAN_WEB') or os.path.join(HOME, 'Docker', 'web')
MANUAL = os.environ.get('SHOTOKAN_MANUAL') or os.path.join(HOME, 'manual')
# the ticket tracker's own database (2026-12-16, shotokan/tickets): not sf6.db, so it never waits on the sf6.db writer lock
TICKETS = os.environ.get('SHOTOKAN_TICKETS') or os.path.join(HOME, 'history', 'tickets', 'tickets.db')
# runtime caches the runs rewrite (T-86, shog 2026-12-17): in history/, not tools/ (tools/ is code that lands by approval,
# and keeps only the reference tables that ship with the tools repo: combos/, frame_data/, the calibration files)
BEH_CACHE = os.environ.get('SHOTOKAN_BEH_CACHE') or os.path.join(HOME, 'history', 'beh_cache.json')
BEH_CACHE_OLD = os.path.join(TOOLS, 'beh_cache.json')   # where it lived before T-86; behcache.migrate() moves it once


def _config():
    p = os.path.join(HOME, 'shotokan.json')
    if not os.path.exists(p):
        return {}
    try:
        return json.load(open(p, encoding='utf-8'))
    except ValueError:
        raise SystemExit(f'{p} is not valid JSON')


CONFIG = _config()
PLAYER = os.environ.get('SHOTOKAN_PLAYER') or CONFIG.get('player_name') or None
PLAYER_NAMES = [n for n in [PLAYER] + list(CONFIG.get('other_names') or []) if n]   # every name the player has used
PLAYER_CFN = os.environ.get('SHOTOKAN_CFN_ID') or (str(CONFIG['cfn_id']) if CONFIG.get('cfn_id') else None)
# the training drill mod's library folder (T-178, shotokan/drill.py): drill files hold real players' habits, so they stay local
DRILLS = (os.environ.get('SHOTOKAN_DRILLS')
          or (os.path.join(os.environ['REFRAMEWORK_DATA'], 'sf6_training_share', 'drills') if os.environ.get('REFRAMEWORK_DATA') else None)
          or CONFIG.get('drills_dir') or None)


def player_id(con, name=None):
    """The player in focus's players.player_id: by CFN ID first (shotokan.json cfn_id / SHOTOKAN_CFN_ID; players rename),
    then by name, then by an earlier name (player_names). None when not found."""
    if PLAYER_CFN and not name:
        r = con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (PLAYER_CFN,)).fetchone()
        if r: return r[0]
    name = name or PLAYER
    if not name: return None
    r = con.execute('SELECT player_id FROM players WHERE name = ? ORDER BY cfn_id IS NULL LIMIT 1', (name,)).fetchone()
    if r: return r[0]
    try:
        r = con.execute('SELECT player_id FROM player_names WHERE name = ? LIMIT 1', (name,)).fetchone()
    except Exception:
        r = None
    return r[0] if r else None


def require_player(given=None):
    """The player in focus: `given` if passed, else SHOTOKAN_PLAYER / shotokan.json. Stops with a clear message if neither is set."""
    who = given or PLAYER
    if not who:
        raise SystemExit('No player set: pass the player name, or set player_name in ' + os.path.join(HOME, 'shotokan.json') + ' (or SHOTOKAN_PLAYER).')
    return who


CAPTURE_DIRS = [REPLAYS, os.path.join(REPLAYS, '_to_delete')] + [d for d in os.environ.get('SHOTOKAN_CAPTURE_DIRS', '').split(os.pathsep) if d]


def find_capture(replay_id_or_file, extra=()):
    """A capture's path: tries <id>.json and <id>.json.gz in the given folders, then the capture folders. None if not found.
    Accepts a replay ID, a file name, or a stored path from another machine (only its file name is used)."""
    base = str(replay_id_or_file).replace('\\', '/').split('/')[-1]
    stem = base[:-3] if base.endswith('.gz') else base
    if not stem.endswith('.json'):
        stem += '.json'
    for d in [x for x in extra if x] + CAPTURE_DIRS:
        for name in (stem, stem + '.gz'):
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    return None
