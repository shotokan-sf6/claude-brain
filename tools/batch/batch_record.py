"""batch_record.py - record a list of SF6 replays by replay ID, with no one at the controls.

Works with batch_replays.lua (search + play inside SF6) and capture_replay.lua (frame capture).
For each ID it asks the Lua script to play the replay, starts OBS recording when the match
starts, stops it when the match ends, then moves the video and the capture json into the
replays folder as <ID>.mp4 and <ID>.json.

Setup (once):
  py -m pip install obsws-python python-dotenv   (or pip install ...)
  OBS: Tools > WebSocket Server Settings > Enable (port 4455). Put the password in .env yourself.
  Copy batch_replays.lua next to capture_replay.lua in reframework/autorun.
  Copy .env.example to .env (next to this script) and fill it in.

Usage:
  py batch_record.py A7LWJNR6U PCJFRDBW3 TUE445BB9
  py batch_record.py --file ids.txt          (one ID per line, # comments allowed)
  py batch_record.py --probe                 (no recording: print screen changes, to calibrate)
  py batch_record.py --no-obs ID ...         (play and capture only, no video: fast, about a minute a match)
  py batch_record.py --no-obs --normal-speed ID ...    (the same at the game's normal speed)
  py batch_record.py --no-obs --without NAME ID ...    (leave one faster part out: super-live, last-ko, after-match; README)
  py batch_record.py --start menu ...        (start each replay from the main menu; only with the optional local add-on, see below)

Every capture is checked before it is filed (capture_check.py). Now and then the game plays a replay into another fight than the
real one ("drift": seen after 25 or more replays in one game session, right again in a fresh game). Such a capture goes to
capture_rejected, its video to replays\\rejected, and its ID to ids_retry.txt next to this script; it isn't tried again before SF6
was restarted. Two in a row or three in a run stop the batch. After restarting the game:
  py batch_record.py --file ids_retry.txt [--no-obs]      (an ID leaves the list once it is recorded)

Reading modes (T-193, 2026-12-23). With OBS the game plays at its normal speed and the capture script reads every drawn
frame ("regular"). With --no-obs the script reads every battle frame and the game runs up to 15 of them per drawn frame
("fast"); the capture is the same. Fast needs capture_replay.lua v3.9 or newer in the game: with an older one this script
says so and records in the regular mode. The mode is put back to regular at the end of the run, whatever ends it.
Hands-off (T-201): --hands-off switches the recording scripts on, starts SF6, waits for the search screen, records, closes SF6 and
switches the scripts off again (hands_off.py; what is switched off is this PC's "after_batch" in shotokan.json). --mods
status|on|off does the switching by hand, --restore clears up after a crash.

--start search (the default) finds every replay in CFN > Replays > Search. --start menu needs an optional add-on that isn't part of
this package: a menu_start.py in local-addons/menu-start of the coaching folder. Without it everything else works the same.

Without --hands-off and --start menu, SF6 must be running on CFN > Replays > Search (Keyword Search or a search result), with the window able
to receive input and the mouse pointer off the game window.
"""
import argparse, csv, json, os, shutil, subprocess, sys, threading, time
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).with_name(".env"))
except ImportError:
    pass

DATA = Path(os.getenv("REFRAMEWORK_DATA", r"C:\Program Files (x86)\Steam\steamapps\common\Street Fighter 6\reframework\data"))
_home = os.getenv("SHOTOKAN_HOME")
_replays = os.getenv("SHOTOKAN_REPLAYS") or os.getenv("REPLAYS_DIR") or (os.path.join(_home, "replays") if _home else None)
if not _replays:
    sys.exit("Set SHOTOKAN_REPLAYS (or SHOTOKAN_HOME, or REPLAYS_DIR) in batch/.env: the folder captures and videos are moved to.")
REPLAYS = Path(_replays)
BATCH = DATA / "sf6_batch"
OBS_HOST = os.getenv("OBS_HOST", "localhost")
OBS_PORT = int(os.getenv("OBS_PORT", "4455"))
START_TIMEOUT = int(os.getenv("START_TIMEOUT", "120"))     # seconds from search to match start
MATCH_TIMEOUT = int(os.getenv("MATCH_TIMEOUT", "900"))     # longest replay
END_TIMEOUT = int(os.getenv("END_TIMEOUT", "600"))         # closing the replay menu (600 s: room for a replay restarted by a dropped key, 2026-12-10)

LOG = Path(__file__).with_name("batch_record.log")


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def log_file(msg):
    """for the log file only: names inside the game and the like"""
    with LOG.open("a", encoding="utf-8") as f:
        f.write(time.strftime("%H:%M:%S ") + msg + "\n")


def status():
    for _ in range(20):
        try:
            return json.loads((BATCH / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.05)
    return {}


STATUS_WAIT = int(os.getenv("STATUS_WAIT", "15"))   # seconds; batch_replays.lua writes its status about six times a second


def check_scripts():
    """A run with SF6 started by hand: are the scripts on, and do they answer? Ends the program with what to do; switches nothing."""
    where = "stay on the main menu" if ROUTE else "go to CFN > Replays > Keyword Search, cursor on 'Search by player name'"
    hint = f"Switch them on yourself: close SF6, run `py batch_record.py --mods on`, start SF6 again and {where}"
    try:
        from hands_off import HandsOff
        off = [n for n, s in HandsOff(DATA, extra=addon_scripts()).states().items() if s == "off"]
    except (ImportError, OSError):
        off = []
    if off:
        sys.exit(f"The recording scripts are switched off ({', '.join(off)}), so nothing can be recorded. {hint}")
    p = BATCH / "status.json"
    try:
        first = p.stat().st_mtime
    except OSError:
        sys.exit(f"No status from batch_replays.lua in {BATCH}. Is SF6 running with the script loaded, and REFRAMEWORK_DATA right?")
    t0 = time.time()
    while time.time() - t0 < STATUS_WAIT:
        try:
            m = p.stat().st_mtime
            if m != first or time.time() - m < 5:
                return
        except OSError:                           # being written
            pass
        time.sleep(0.25)
    sys.exit(f"batch_replays.lua in SF6 doesn't answer: its last status is from {time.strftime('%Y-%m-%d %H:%M', time.localtime(first))}. "
             "Start SF6 (or look whether it is frozen); `py batch_record.py --mods status` shows whether the scripts are on")


_seq = int(time.time())
SPEED = 1   # --speed: replay playback speed (batch_replays.lua sets via.Application GlobalSpeed while a replay plays)


def command(action, replay_id=None):
    global _seq
    _seq += 1
    BATCH.mkdir(parents=True, exist_ok=True)
    tmp = BATCH / "command.tmp"
    tmp.write_text(json.dumps({"seq": _seq, "action": action, "replay_id": replay_id, "speed": SPEED}), encoding="utf-8")
    os.replace(tmp, BATCH / "command.json")
    return _seq


# ---- fast mode (T-193): capture_replay.lua reads its way of working from capture_mode.json
MODE_FILE = DATA / "capture_mode.json"
CAPTURE_STATUS = DATA / "capture_status.json"      # written by the script about once a second in this mode
REJECTED = DATA / "capture_rejected"
FAST = {"fast_forward": True, "max_per_draw": 15, "intro": True, "round_call": True, "short_tail": True,
        "wait_pace": 3, "ko_tail": True,         # round endings (T-207): the pause after a round at 3 battle frames per drawn frame, part of the K.O. fast
        "super_live": True, "last_ko_tail": True, "after_match": True}      # the parts of SWITCHES (T-227)
SWITCHES = {"super-live": "super_live",            # --without NAME: before a super ending, fast until the super starts (off: 600 battle frames at normal speed)
            "last-ko": "last_ko_tail",             # part of the K.O. after the last round fast, when no super ended it
            "after-match": "after_match"}          # the saved match's end fast, up to the result menu
SWITCHES_NEED = (4, 3)                             # the first script version that knows them
FAST_NEEDS = (3, 9)                                # the first script version whose fast captures equal the regular ones
ROUND_END_NEEDS = (4, 2)                           # the first one that can play round endings fast (T-207)
MODE_LEASE = 300                                   # seconds the mode lasts without being renewed (a killed run ends by itself)
MODE_WAIT = 20                                     # seconds for the script in the game to take the mode
STALL_TIMEOUT = int(os.getenv("STALL_TIMEOUT", "60"))   # seconds without a new battle frame while a replay plays


class Stalled(RuntimeError):
    """The game stopped running battle frames in the middle of a replay (e.g. frozen at a K.O.)."""


class NoFastMode(RuntimeError):
    """The capture script in the game can't record fast: record in the regular mode instead."""


def write_json(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj), encoding="utf-8")
    for n in range(20):
        try:
            os.replace(tmp, path); return
        except PermissionError:                    # the game is reading it at this moment
            if n == 19:
                raise
            time.sleep(0.1)


def capture_status():
    for _ in range(10):
        try:
            return json.loads(CAPTURE_STATUS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.05)
    return {}


def version(s):
    try:
        return tuple(int(x) for x in str(s.get("version")).split("."))
    except ValueError:
        return (0,)


class CaptureMode:
    """Fast mode for as long as the `with` block runs. The mode file carries an end time that is renewed every minute, so
    the game goes back to regular by itself if this process is killed."""

    def __init__(self, options=FAST):
        self.token = f"{os.getpid()}-{int(time.time())}"
        self.options = dict(options, mode="battle_frame", token=self.token)
        self.stop = threading.Event()

    def renew(self):
        write_json(MODE_FILE, dict(self.options, until=int(time.time()) + MODE_LEASE))

    def _keep(self):
        while not self.stop.wait(60):
            try:
                self.renew()
            except OSError as e:
                log(f"capture mode not renewed ({e})")

    def _taken(self):
        t0 = time.time()
        while time.time() - t0 < MODE_WAIT:
            s = capture_status()
            if s.get("token") == self.token and s.get("mode") == "battle_frame":
                return s
            time.sleep(0.5)
        raise NoFastMode("capture_replay.lua in the game didn't take the fast mode: it is older than v3.9, or not loaded "
                         "(copy the new one into reframework\\autorun, then Reset scripts in the REFramework menu)")

    def __enter__(self):
        try:
            self.renew()
            s = self._taken()
            if version(s) < FAST_NEEDS:
                raise NoFastMode(f"capture_replay.lua in the game is v{s.get('version')}, fast mode needs v3.9 or newer")
            hooks = s.get("hooks") or {}
            if not (hooks.get("frame") and hooks.get("loop")):
                raise NoFastMode("this version of the game doesn't have the methods fast mode hooks into")
        except BaseException:
            restore_regular()
            raise
        parts = [n for n, k in SWITCHES.items() if self.options.get(k)]
        old = parts and version(s) < SWITCHES_NEED
        if old:                                    # it doesn't know them: they aren't sent, and it plays as it always did
            for k in SWITCHES.values(): self.options.pop(k, None)
            self.renew()
        threading.Thread(target=self._keep, daemon=True).start()
        log(f"capture mode: fast (every battle frame, capture_replay.lua v{s.get('version')}); --normal-speed records without it")
        asked = [k for k in ("wait_pace", "ko_tail") if self.options.get(k)]
        if asked and version(s) < ROUND_END_NEEDS:
            log("NOTE faster round endings need capture_replay.lua v4.2 or newer: they play at normal speed (nothing is lost, only time)")
        elif asked:
            log(f"round endings: the wait after a round at {self.options.get('wait_pace') or 1:g} battle frames per drawn frame"
                + (", part of the round's end fast" if self.options.get("ko_tail") else ""))
        if old:
            log(f"NOTE {', '.join(parts)} need capture_replay.lua v4.3 or newer: those parts play as before (nothing is lost, only time)")
        elif any(k in self.options for k in SWITCHES.values()):
            log(f"also fast: {', '.join(parts) or 'nothing more'}" + "".join(f"; {n} switched off" for n in SWITCHES if n not in parts))
        return self

    def __exit__(self, *exc):
        self.stop.set()
        restore_regular()


def restore_regular():
    try:
        write_json(MODE_FILE, {"mode": "regular"})
        log("capture mode: regular")
    except OSError as e:
        log(f"WARNING capture mode not set back ({e}); it ends by itself within {MODE_LEASE // 60} minutes")


def leftover_mode():
    """a regular run after a killed fast run: set the mode back first, so this run is a regular one"""
    try:
        if MODE_FILE.exists() and json.loads(MODE_FILE.read_text(encoding="utf-8")).get("mode") != "regular":
            restore_regular()
            time.sleep(3)      # the script looks at the file every 2 s
    except (OSError, ValueError):
        restore_regular()


class StallWatch:
    """raises Stalled when the capture script sees no new battle frame for STALL_TIMEOUT seconds"""

    def __init__(self):
        self.last, self.t = None, time.time()

    def __call__(self):
        s = capture_status()
        now = (s.get("source"), s.get("frames"), s.get("round"), s.get("stage_timer"))
        if now != self.last:
            self.last, self.t = now, time.time()
        elif time.time() - self.t > STALL_TIMEOUT:
            raise Stalled(f"no new battle frame for {STALL_TIMEOUT} s: the game looks frozen")


def set_aside(src, why):
    """move a capture that must not be used out of the way: capture_rejected\\<ID>.<why>.json"""
    REJECTED.mkdir(exist_ok=True)
    dst = REJECTED / f"{src.stem}.{why}.{int(time.time())}.json"
    move_when_free(src, dst)
    return dst


def set_video_aside(rid, out, why):
    """the video of a capture that must not be used: replays\\rejected\\<ID>.<why>.<time>.mp4, never deleted"""
    folder = REPLAYS / "rejected"
    folder.mkdir(parents=True, exist_ok=True)
    dst = folder / f"{rid}.{why}.{int(time.time())}{Path(out).suffix or '.mp4'}"
    move_when_free(out, dst)
    return dst


# ---- drift: a playback that isn't the match (capture_check.py)
capture_check = None                               # the module, when it is there (load_check)
RETRY_FILE = Path(__file__).with_name("ids_retry.txt")
SESSION_FILE = BATCH / "game_session.json"         # {pid of SF6, replays played by this script, IDs that drifted}
GAME_EXE = "StreetFighter6.exe"
DRIFT_IN_A_ROW, DRIFT_IN_A_RUN = 2, 3


class Drifted(RuntimeError):
    """The game played another fight than the match. It says nothing about the replay: only a fresh game helps."""


def load_check():
    global capture_check
    try:
        import capture_check      # next to this script
        return True
    except ImportError:
        capture_check = None
        return False


def game_pid():
    """SF6's process ID, or None. A new number = the game was restarted."""
    try:
        out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {GAME_EXE}", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                             timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return next((int(r[1]) for r in csv.reader(out.splitlines()) if len(r) > 1 and r[0].lower() == GAME_EXE.lower()), None)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class Session:
    """what this script has played since SF6 was started, kept in a file across runs"""

    def __init__(self):
        self.pid = game_pid()
        old = {}
        try:
            old = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        if self.pid is None:             # SF6 not found, or tasklist failed: keep what the last run knew
            self.pid = old.get("pid")
        same = self.pid is not None and old.get("pid") == self.pid
        self.played, self.drifted = (int(old.get("played") or 0), list(old.get("drifted") or [])) if same else (0, [])

    def save(self):
        try:
            write_json(SESSION_FILE, dict(pid=self.pid, played=self.played, drifted=self.drifted))
        except OSError as e:
            log(f"game session not saved ({e})")

    def count(self):
        self.played += 1
        self.save()

    def drift(self, rid):
        self.drifted.append(rid)
        self.save()


def retry_lines():
    try:
        return [l for l in RETRY_FILE.read_text(encoding="utf-8-sig").splitlines() if l.strip()]
    except FileNotFoundError:
        return []


def write_retry(lines):
    """all or nothing: a full disk must not cost the IDs already in the file"""
    tmp = RETRY_FILE.with_suffix(".tmp")
    tmp.write_text("".join(l + "\n" for l in lines), encoding="utf-8")
    os.replace(tmp, RETRY_FILE)


def _line_id(line):
    return line.partition("#")[0].strip().upper()


def retry_later(rid):
    """add a replay to ids_retry.txt, with its time and battle type (never a result)"""
    try:
        lines = retry_lines()
        if rid not in map(_line_id, lines):
            write_retry(lines + [LINES.get(rid, rid)])
    except (OSError, ValueError) as e:       # ValueError: the file was saved in another encoding; leave it as it is
        log(f"{rid}: NOT added to {RETRY_FILE.name} ({e}); write it down and record it again after restarting the game")


def retry_done(rid):
    try:
        lines = retry_lines()
        left = [l for l in lines if _line_id(l) != rid]
        if len(left) < len(lines):
            write_retry(left)
    except (OSError, ValueError) as e:
        log(f"{rid}: still in {RETRY_FILE.name} ({e})")


def captured(rid):
    return any((REPLAYS / f"{rid}{x}").exists() for x in (".json", ".json.gz"))


def complete(rid, obs):
    """nothing left to record: the capture is there, and with OBS the video too"""
    return captured(rid) and (not obs or (REPLAYS / f"{rid}.mp4").exists())


def aside(move, *args):
    """where a file was set aside, or why it wasn't: a failed move must not hide that the capture was refused"""
    try:
        return str(move(*args))
    except Exception as e:
        return f"NOT moved, still at {args[1] if move is set_video_aside else args[0]} ({e})"


# ---- the optional add-on (T-207): another way to start a replay. This file only looks for it.
ADDON = Path("local-addons/menu-start")
ROUTE = None                                       # the add-on's Route during a --start menu run; None: the search in CFN


class NotReady(RuntimeError):
    """The add-on couldn't get this replay ready. It says nothing about the replay; it isn't asked for again in this run."""


class NotStarted(RuntimeError):
    """The add-on had the replay, but the game didn't start it. That says nothing about the replay either."""


def addon_folder():
    """the add-on's folder in the coaching folder (SHOTOKAN_HOME, or a folder above this script), or None"""
    dirs = ([Path(_home)] if _home else []) + list(Path(__file__).resolve().parents)[:4]
    return next((d / ADDON for d in dirs if (d / ADDON / "menu_start.py").is_file()), None)


def addon_scripts():
    """the add-on's scripts that are in the game (all of them when this run needs them), so that they are switched on and off with ours"""
    folder = addon_folder()
    names = sorted(p.name for p in folder.glob("*.lua")) if folder else []
    game = DATA.parent                             # ...\Street Fighter 6\reframework
    return tuple(n for n in names if ROUTE or any((game / d / n).exists() for d in ("autorun", "autorun-shotokan-off")))


def load_route():
    folder = addon_folder()
    if not folder:
        sys.exit(f"--start menu needs the optional add-on ({ADDON / 'menu_start.py'} in the coaching folder), and it isn't there. Without --start menu the replays are found with the search.")
    import importlib.util
    spec = importlib.util.spec_from_file_location("menu_start", folder / "menu_start.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.Route(sys.modules[__name__])


def idle():
    command("idle")
    if ROUTE:
        ROUTE.idle()


NOT_FOUND_TEXT = "No such replays found"
NOT_FOUND_FILE = Path(__file__).with_name("not_found.txt")


class NotFound(RuntimeError):
    """CFN says the replay ID does not exist. Not a game problem: record it and move on."""


def load_not_found():
    if not NOT_FOUND_FILE.exists():
        return set()
    return {l.split("#")[0].strip().upper() for l in NOT_FOUND_FILE.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()}


HANDS = None                                       # the hands-off run (hands_off.HandsOff) while there is one
LEFT = []                                          # IDs the run couldn't record (not: "not on CFN")
DRIFTS, UNTRIED, HANDS_TROUBLE = [], [], []        # IDs that drifted / weren't tried after a stop; what the clean-up couldn't do
GONE = "SF6 isn't running any more"


def wait_for(pred, timeout, what, poll=0.25, seq=None, watch=None):
    t0, last, looked = time.time(), None, time.time()
    while time.time() - t0 < timeout:
        s = ROUTE.status() if ROUTE else status()
        key = (s.get("phase"), s.get("top_flow"), s.get("note"), s.get("msg"))
        if key != last:
            extra = f" dialog={s.get('msg')}" if s.get("msg") else ""
            log(f"  phase={s.get('phase')} screen={s.get('top_flow')} fight_st={s.get('fight_st')} note={s.get('note')}{extra}")
            last = key
        if NOT_FOUND_TEXT in str(s.get("msg") or "") or NOT_FOUND_TEXT in str(s.get("note") or ""):
            raise NotFound(NOT_FOUND_TEXT)
        if s.get("phase") == "error" and (seq is None or s.get("seq") == seq):   # ignore an old job's error
            raise RuntimeError(s.get("note"))
        if pred(s):
            return s
        if watch:
            watch()
        if HANDS and time.time() - looked > 10:
            looked = time.time()
            if not HANDS.alive():
                raise RuntimeError(GONE)
        if str(s.get("note", "")).startswith("waiting"):
            t0 = time.time()   # the Lua is waiting out a replay that restarted (it has its own 15 min limit)
        time.sleep(poll)
    raise TimeoutError(f"timed out waiting for {what}")


class Obs:
    def __init__(self):
        import obsws_python as obs
        pw = os.getenv("OBS_PASSWORD")          # read from .env, never printed or logged
        self.cl = obs.ReqClient(host=OBS_HOST, port=OBS_PORT, password=pw, timeout=5)
        log(f"OBS connected ({self.cl.get_version().obs_version})")

    def start(self):
        if self.cl.get_record_status().output_active:
            self.cl.stop_record(); time.sleep(1)
        self.cl.start_record()

    def stop(self):
        return self.cl.stop_record().output_path


def move_when_free(src, dst, timeout=60):
    t0 = time.time()
    while True:
        try:
            shutil.move(str(src), str(dst)); return
        except (PermissionError, OSError):
            if time.time() - t0 > timeout:
                raise
            time.sleep(1)


SIDE = {}   # replay ID -> (uploaded_at, battle_type, queue_pos), from the IDs file comments (never results)
LINES = {}  # replay ID -> its line in the IDs file, for ids_retry.txt
SOURCE = None


def write_sidecar(rid, cap, mode=None):
    """<ID>.meta.json next to the capture (2026-12-10): which machine recorded it and when, plus the Buckler time and type,
    so captures can move between PCs and still sort into played order (tools/shotokan/intake/captures.py reads it)."""
    import datetime, hashlib, json, socket
    p = REPLAYS / f"{rid}.meta.json"
    sc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"sidecar": 1, "replay_id": rid}
    ut, bt, pos = SIDE.get(rid, (None, None, None))
    raw = cap.read_bytes()
    how = (json.loads(raw).get("info") or {}).get("capture") or {}      # which script made it and how (v4.0 and newer say so)
    sc.update({k: v for k, v in dict(machine=os.getenv("SHOTOKAN_MACHINE") or socket.gethostname(),
                                     recorded_at=datetime.datetime.now().isoformat(timespec="seconds"), uploaded_at=ut, battle_type=bt,
                                     source=SOURCE, queue_pos=pos, video=f"{rid}.mp4" if (REPLAYS / f"{rid}.mp4").exists() else None,
                                     capture_version=how.get("version"), capture_mode="fast" if mode else "regular",
                                     playback_speed=None if mode else SPEED,
                                     capture_sha256=hashlib.sha256(raw).hexdigest(), capture_bytes=len(raw)).items() if v is not None})
    p.write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")


def record_one(rid, obs, mode=None, session=None):
    vid, cap = REPLAYS / f"{rid}.mp4", REPLAYS / f"{rid}.json"
    if complete(rid, obs):            # with --no-obs a capture alone counts as done
        log(f"{rid}: already in replays, skipped"); return "skipped"
    src = DATA / f"{rid}.json"
    if (mode or ROUTE) and src.exists():     # an old file of this replay would look like this run's capture
        log(f"{rid}: an earlier capture was still in {DATA.name}, set aside as {set_aside(src, 'old').name}")
    seq = ROUTE.start(rid) if ROUTE else command("play", rid)
    log(f"{rid}: {'starting from the main menu' if ROUTE else 'searching'}")
    try:
        wait_for(lambda s: s.get("seq") == seq and s.get("phase") == "playing", START_TIMEOUT, "the replay to start", seq=seq)
    except (RuntimeError, TimeoutError) as e:
        if ROUTE and str(e) != GONE:
            raise NotStarted(str(e)) from None
        raise
    finally:
        if ROUTE:
            ROUTE.started()
    if session:
        session.count(); log(f"{rid}: replay {session.played} of this game session")
    if obs:
        obs.start(); log(f"{rid}: recording")
    try:
        wait_for(lambda s: s.get("phase") in ("ending", "done"), MATCH_TIMEOUT, "the match to end", poll=1, seq=seq if ROUTE else None,
                 watch=StallWatch() if mode else None)
    finally:
        out = obs.stop() if obs else None
    log(f"{rid}: match over")
    try:
        wait_for(lambda s: s.get("phase") == "done", END_TIMEOUT, "the replay to close")
    except TimeoutError:
        if not src.exists():
            raise
        log(f"{rid}: WARNING the replay menu did not close, but the capture was saved; keeping it")
    REPLAYS.mkdir(parents=True, exist_ok=True)
    if src.exists() and (capture_check or ROUTE):
        problems, notes = ROUTE.finish(rid, src) if ROUTE else [], []      # the add-on fills in who played, before the check
        try:
            if not problems and capture_check:
                problems, notes = capture_check.check(capture_check.load(src), want_battle_frames=bool(mode), want_fast=bool(mode))
        except Exception as e:
            problems, notes = [f"it could not be checked ({type(e).__name__}: {e})"], []
        for n in notes:
            log(f"{rid}: note: {n}")
        if problems:
            drift = bool(capture_check and capture_check.drifted(problems))
            why = "drifted" if drift else "refused"
            kept = aside(set_aside, src, why)
            if out:
                kept += f", video {aside(set_video_aside, rid, out, why)}"
            raise (Drifted if drift else RuntimeError)(f"capture refused ({'; '.join(problems)}), kept as {kept}")
    if out and not vid.exists():
        move_when_free(out, vid); log(f"{rid}: video -> {vid}")
    if src.exists() and not cap.exists():
        move_when_free(src, cap); log(f"{rid}: capture -> {cap}")
        try:
            write_sidecar(rid, cap, mode)
        except Exception as e:
            log(f"{rid}: sidecar not written ({e})")
    elif not cap.exists():
        log(f"{rid}: WARNING no capture json found in {DATA}")
    return "ok"


def progress(results, total, t0, timed):
    """One line: bar, done/total, ok/skipped/failed counts, ETA from the average time of recorded (not skipped) replays."""
    done = len(results)
    ok = sum(1 for v in results.values() if v == "ok")
    sk = sum(1 for v in results.values() if v in ("skipped", "not_found"))
    fl = done - ok - sk
    width = 30
    fill = int(width * done / total) if total else width
    bar = "#" * fill + "-" * (width - fill)
    eta = ""
    if timed and done < total:
        left = (sum(timed) / len(timed)) * (total - done)
        eta = f", about {int(left // 3600)}h{int(left % 3600 // 60):02d}m left"
    el = time.time() - t0
    log(f"[{bar}] {done}/{total} ({100 * done // total}%) - ok {ok}, skipped {sk}, failed {fl}; {int(el // 60)}m elapsed{eta}")


def probe():
    log("probe: printing screen changes; navigate SF6 by hand, Ctrl+C to stop")
    last = None
    while True:
        s = status()
        key = (s.get("top_flow"), s.get("fight_st"), s.get("phase"), s.get("msg"))
        if key != last:
            extra = f" dialog={s.get('msg')}" if s.get("msg") else ""
            log(f"screen={s.get('top_flow')} fight_st={s.get('fight_st')} phase={s.get('phase')}{extra}")
            last = key
        time.sleep(0.2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--file")
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--no-obs", action="store_true")
    ap.add_argument("--retries", type=int, default=1)
    ap.add_argument("--speed", type=float, default=1, help="replay playback speed (test: check the capture for skipped frames)")
    ap.add_argument("--normal-speed", action="store_true", help="with --no-obs: record at the game's normal speed (regular mode) instead of fast")
    ap.add_argument("--wait-pace", type=float, metavar="N", help="with --no-obs: the pause after a round at N battle frames per drawn frame, 1 to 15 (default 3)")
    ap.add_argument("--normal-round-ends", action="store_true", help="with --no-obs: the K.O. and the pause after a round at normal speed; the fight stays fast")
    ap.add_argument("--without", action="append", default=[], metavar="NAME", help="with --no-obs: leave one of the faster parts out, to find out what a difference comes from: "
                    + ", ".join(SWITCHES) + " (or a part of the optional add-on). Can be given more than once")
    ap.add_argument("--start", choices=("search", "menu"), default="search", help="how a replay is started: search in CFN (the default), or from the main menu (needs the optional local add-on)")
    ap.add_argument("--hands-off", action="store_true", help="switch the recording scripts on, start SF6, record, close SF6, switch them off")
    ap.add_argument("--new-build-ok", action="store_true", help="with --hands-off: run although SF6 was updated since the last hands-off batch")
    ap.add_argument("--mods", choices=("status", "on", "off"), help="look at or switch the recording scripts by hand (SF6 closed)")
    ap.add_argument("--restore", action="store_true", help="after a crash of a hands-off run: put the scripts back as they were before it")
    a = ap.parse_args()
    global SPEED; SPEED = a.speed
    if a.wait_pace is not None and not 1 <= a.wait_pace <= 15:
        ap.error("--wait-pace takes a number from 1 to 15")
    if a.wait_pace is not None and a.normal_round_ends:
        ap.error("--wait-pace and --normal-round-ends exclude each other")
    if (a.wait_pace is not None or a.normal_round_ends) and (not a.no_obs or a.normal_speed or a.speed != 1):
        ap.error("--wait-pace and --normal-round-ends only work in fast mode: with --no-obs, without --normal-speed and --speed")
    a.without = [n.strip().lower() for x in a.without for n in x.split(",") if n.strip()]
    if any(n in SWITCHES for n in a.without) and (not a.no_obs or a.normal_speed or a.speed != 1):
        ap.error("--without " + "/".join(SWITCHES) + " only works in fast mode: with --no-obs, without --normal-speed and --speed")
    if a.start == "menu" and a.speed != 1:
        ap.error("--start menu doesn't work with --speed")
    if a.mods or a.restore:
        return switch_mods(a)
    if a.hands_off and a.probe:
        sys.exit("--probe needs SF6 started by hand")
    global ROUTE
    ROUTE = load_route() if a.start == "menu" and not a.probe else None
    others = [n for n in a.without if n not in SWITCHES]
    known = getattr(ROUTE, "switches", None) or ()
    if any(n not in known for n in others):
        sys.exit(f"--without knows {', '.join([*SWITCHES, *known])}, not {', '.join(n for n in others if n not in known)}")
    if others:
        ROUTE.switch_off(others)
    if not a.hands_off:
        check_scripts()
        why = ROUTE.check() if ROUTE else None
        if why:
            sys.exit(why)
    if a.probe:
        command("idle"); return probe()
    ids = list(a.ids)
    global SOURCE
    SOURCE = Path(a.file).name if a.file else "command line"
    if a.file:
        for line in Path(a.file).read_text(encoding="utf-8-sig").splitlines():
            rid, _, c = line.partition("#"); rid, c = rid.strip().upper(), c.strip()
            if not rid:
                continue
            ids.append(rid)
            LINES[rid] = line.strip()
            if len(c) >= 16 and c[4] == "-":   # "# 2026-11-22 02:49 ranked: P1 (char) vs P2 (char)"
                SIDE[rid] = (c[:16], c[17:].split(":")[0].strip() or None, None if Path(a.file).name == RETRY_FILE.name else len(ids))
    ids = [i.upper() for i in ids if i]
    known_missing = load_not_found()
    skipped_nf = [i for i in ids if i in known_missing]
    ids = [i for i in ids if i not in known_missing]
    if skipped_nf:
        log(f"not on CFN (from {NOT_FOUND_FILE.name}), not tried: {', '.join(skipped_nf)}")
    if not ids:
        sys.exit("No replay IDs left to record.")
    obs = None if a.no_obs else Obs()
    if not load_check():
        log("NOTE capture_check.py is missing next to batch_record.py: captures aren't checked, and fast mode is off")
    if ROUTE and obs:
        log("NOTE --start menu with OBS: look at the first video, the players' names may be missing on the fight screen")
    try:
        code = hands_off_run(ids, obs, a) if a.hands_off else record_all(ids, obs, a)
    finally:
        if ROUTE:
            ROUTE.close()
    sync_queue()
    if code:
        sys.exit(code)


def record_all(ids, obs, a):
    if not (a.no_obs and not a.normal_speed and a.speed == 1 and run_fast(ids, a)):
        leftover_mode()
        run(ids, obs, a)


def load_hands_off():
    try:
        from hands_off import HandsOff, Refused
        return HandsOff, Refused
    except ImportError:
        sys.exit("hands_off.py is missing next to batch_record.py: copy it from the same version")


AGAIN = "Look at SF6 if it is still open, then run the same command again: it starts a fresh game"


def hands_off_run(ids, obs, a):
    """the same run with SF6 started and closed around it. Returns the exit code: 0 only when everything was recorded and cleaned up.
    With --start menu nobody has to walk to a screen, so after a drift SF6 is started once more for what that left over."""
    DRIFTS.clear()
    code = hands_off_once(ids, obs, a)
    if code != 1 or not ROUTE or not DRIFTS or HANDS_TROUBLE:
        return code
    rest = [i for i in LEFT if i in DRIFTS or i in UNTRIED]
    failed = [i for i in LEFT if i not in rest]
    log(f"hands-off: {len(rest)} replays wait for a fresh game after a drift: starting SF6 once more")
    code = hands_off_once(rest, obs, a)
    if failed:
        log(f"hands-off: not recorded in the first round: {' '.join(failed)}")
    return code or (1 if failed else 0)


def hands_off_once(ids, obs, a):
    global HANDS
    HANDS_TROUBLE.clear()
    HandsOff, Refused = load_hands_off()
    todo = [i for i in ids if not captured(i)]
    if not todo and not obs:
        log("hands-off: every replay is recorded already, SF6 isn't started"); return 0
    if obs:
        log("NOTE hands-off with OBS: look at the first video, OBS has to find the new game window by itself")
    h = HandsOff(DATA, log, detail=log_file, extra=addon_scripts(), **(dict(ready=ROUTE.ready, before_start=ROUTE.before_start) if ROUTE else {}))
    LEFT.clear()
    try:
        with h.session(a.new_build_ok) as build:
            HANDS = h
            try:
                record_all(ids, obs, a)
            finally:
                HANDS = None
                if any(captured(i) for i in todo):
                    try:
                        h.note_build(build)       # the scripts work in this version of the game
                    except OSError as e:
                        log(f"the game's version wasn't noted ({type(e).__name__}): the next hands-off run asks for --new-build-ok again")
    except Refused as e:
        log(f"hands-off STOPPED: {e}"); return 1
    except (OSError, subprocess.SubprocessError) as e:
        log(f"hands-off STOPPED: {type(e).__name__}: {e}"); return 1
    except KeyboardInterrupt:
        log("hands-off STOPPED with Ctrl+C"); return 130
    if LEFT:
        log(f"hands-off: {len(LEFT)} replays weren't recorded: {' '.join(LEFT)}")
    if h.trouble:
        HANDS_TROUBLE[:] = h.trouble
        log("hands-off: look at the WARNING lines above")
    return 1 if LEFT or h.trouble else 0


def switch_mods(a):
    HandsOff, Refused = load_hands_off()
    h = HandsOff(DATA, print, extra=addon_scripts())
    try:
        h.restore() if a.restore else h.report() if a.mods == "status" else h.by_hand(a.mods)
    except Refused as e:
        sys.exit(f"{e}\n{h.situation()}")
    except (OSError, subprocess.SubprocessError) as e:
        sys.exit(f"not finished ({type(e).__name__}: {e})\n{h.situation()}")
    except KeyboardInterrupt:
        print(f"stopped with Ctrl+C\n{h.situation()}"); sys.exit(130)


def run_fast(ids, a):
    """the run in the fast mode; False when the game or the files next to this script can't do it"""
    if not capture_check:
        log("recording at normal speed (regular mode)")
        return False
    try:
        mode = dict(FAST)
        if a.wait_pace is not None: mode["wait_pace"] = a.wait_pace
        if a.normal_round_ends: mode.update(wait_pace=1, ko_tail=False, last_ko_tail=False)
        for n in a.without:
            if n in SWITCHES: mode[SWITCHES[n]] = False
        with CaptureMode(mode):
            run(ids, None, a, mode)
        return True
    except NoFastMode as e:           # raised before the first replay only
        log(f"NOTE recording at normal speed (regular mode): {e}")
        return False


def run(ids, obs, a, mode=None):
    results, timed, t0, stuck = {}, [], time.time(), 0
    total = len(ids)
    session, drifts, row = Session(), 0, 0
    log(f"queue: {total} replays" + (f"; {session.played} already played in this game session" if session.played else ""))
    if ROUTE:
        ROUTE.prepare([i for i in ids if not complete(i, obs) and (captured(i) or i not in session.drifted)])
    for n, rid in enumerate(ids, 1):
        log(f"--- {n}/{total}: {rid}")
        t1 = time.time()
        if rid in session.drifted and not captured(rid):
            log(f"{rid}: it drifted in this game session already, not played again before SF6 is restarted")
            results[rid] = "drifted: waits for a restart of the game"
            continue
        for attempt in range(a.retries + 1):
            try:
                results[rid] = record_one(rid, obs, mode, session)
                if captured(rid):
                    retry_done(rid)
                break
            except NotFound:
                log(f"{rid}: not on CFN (\"{NOT_FOUND_TEXT}\"), skipping")
                results[rid] = "not_found"
                with NOT_FOUND_FILE.open("a", encoding="utf-8") as f:
                    f.write(rid + "\n")
                idle(); time.sleep(3)
                break
            except NotReady as e:        # not logged as FAILED either: the request went wrong, not the replay
                log(f"{rid}: NOT PLAYED, {e}")
                results[rid] = f"not ready: {e}"
                retry_later(rid)
                break
            except NotStarted as e:      # the same: e.g. after a patch the game has no such field any more
                gone = HANDS and not HANDS.alive()
                log(f"{rid}: NOT PLAYED, {e}{' - retrying' if attempt < a.retries and not gone else ''}")
                results[rid] = f"failed: {GONE}" if gone else f"not started: {e}"
                if gone:
                    break
                idle(); time.sleep(3)
                if attempt == a.retries:
                    retry_later(rid)
            except Drifted as e:         # not logged as FAILED: that would count against the replay in the capture queue
                log(f"{rid}: DRIFTED, {e}")
                results[rid] = f"drifted: {e}"
                session.drift(rid); retry_later(rid)
                idle(); time.sleep(3)
                break
            except Stalled as e:
                log(f"{rid}: FAILED ({e})")
                results[rid] = f"stalled: {e}"
                break
            except Exception as e:
                gone = HANDS and not HANDS.alive()
                log(f"{rid}: FAILED ({e}){' - retrying' if attempt < a.retries and not gone else ''}")
                results[rid] = f"failed: {GONE if gone else e}"
                if gone:
                    break
                idle(); time.sleep(3)
        if results.get(rid) != "skipped":
            timed.append(time.time() - t1)
        progress(results, total, t0, timed)
        # the game is lost (title screen, communication error, a menu the script can't navigate):
        # stop instead of failing every remaining ID in 10 s each
        r = str(results.get(rid, ""))
        if r.startswith("drifted"):
            drifts, row = drifts + 1, row + 1
        elif r not in ("skipped", "not_found"):
            row = 0
        if GONE in r:
            log(f"STOPPED: SF6 ended by itself (crashed, or closed by hand). {total - n} IDs not tried. {AGAIN}")
            break
        if row >= DRIFT_IN_A_ROW or drifts >= DRIFT_IN_A_RUN:
            log(f"STOPPED: {f'{row} replays in a row' if row >= DRIFT_IN_A_ROW else f'{drifts} replays in this run'} played another fight than the match "
                f"({session.played} replays played in this game session). {total - n} IDs not tried. " + (AGAIN if HANDS else
                "Close and restart the game, " + ("leave it on the main menu" if ROUTE else "put it on CFN > Replays > Keyword Search, cursor on 'Search by player name'") + ", and run the same command again")
                + " (captured ones are skipped, the drifted ones are played again).")
            break
        if r.startswith("stalled"):
            log(f"STOPPED: {'the game looks frozen' if HANDS else 'look at the game; if it is frozen, close and restart it'}. {total - n} IDs not tried. Record {rid} "
                f"with --normal-speed, then run the same command again (captured ones are skipped).")
            break
        lost = r.startswith("failed") and ("don't know how to reach" in r or "timed out" in r or "too long" in r or "45 minutes" in r)
        stuck = stuck + 1 if lost or r.startswith("not started") else stuck if r.startswith("not ready") else 0
        if stuck >= 3:
            log(f"STOPPED: 3 IDs in a row could not {'be started from the main menu' if ROUTE else 'reach Search by Replay ID'} (last screen in the error above). "
                f"{AGAIN if HANDS else 'Put the game on the main menu and run the same command again' if ROUTE else 'Put the game on CFN > Replays > Keyword Search, cursor on Search by player name, and run the same command again'} "
                f"({total - n} IDs not tried; captured ones are skipped).")
            break
    idle()
    LEFT[:] = [i for i in ids if not captured(i) and results.get(i) != "not_found"]
    DRIFTS[:] = [i for i in LEFT if str(results.get(i, "")).startswith("drifted")]
    UNTRIED[:] = [i for i in LEFT if i not in results]
    again = [k for k, v in results.items() if str(v).startswith(("failed: capture refused", "stalled"))]
    if again:
        log(f"record these again{' with --normal-speed' if mode else ''}: {' '.join(again)}")
    later = [k for k, v in results.items() if str(v).startswith("drifted")]
    if later:
        log(f"drifted from the match: {' '.join(later)} (in {RETRY_FILE.name}). {'Then' if HANDS else 'Restart the game, then'}: py batch_record.py --file {RETRY_FILE.name}"
            f"{' --no-obs' if not obs else ''}{' --hands-off (it starts a fresh game)' if HANDS else ''}")
    log("done: " + ", ".join(f"{k} {v}" for k, v in results.items()))


def sync_queue():
    """Update sf6.db's capture queue (cli.py wanted) from this run: recorded / failed / expired. Skipped where there's no
    sf6.db (a capture-only PC: `inbox import` syncs the queue on the main PC when its bundle comes in, and `cli.py publish`
    syncs it again)."""
    try:
        here = Path(__file__).resolve().parent
        for p in (here.parent, here.parent / "tools"):   # batch\ inside tools\, or next to it (tools repo layout)
            if (p / "paths.py").exists():
                sys.path.insert(0, str(p)); break
        import paths
        if not os.path.exists(paths.DB):
            return
        from shotokan.intake import wanted
        r = wanted.sync()
        log(f"capture queue synced: {dict(r) or 'no changes'}")
    except Exception as e:   # the queue is bookkeeping; never fail a recording run over it
        log(f"capture queue not synced ({e})")


if __name__ == "__main__":
    main()
