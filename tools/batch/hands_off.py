r"""Switch the recording scripts in SF6 on and off, and start and close the game around a batch (T-201). Used by batch_record.py:

  py batch_record.py --file ids.txt --no-obs --hands-off    switch on, start SF6, record, close SF6, switch off
  py batch_record.py --mods status|on|off                   look at or switch the scripts by hand (SF6 closed)
  py batch_record.py --restore                              after a crash or power cut: put back what was there before the run

What is switched off is one setting per PC, "after_batch" in shotokan.json in the coaching folder. It is only ever read here:
  "scripts"      our two scripts only: capture_replay.lua and batch_replays.lua move from autorun to autorun-shotokan-off
  "reframework"  all of REFramework: dinput8.dll becomes dinput8.dll.shotokan-off (nothing under REFramework loads)
Not set: "scripts".

Rules
- Files are renamed on the same drive, never copied over or deleted, and checked by size and SHA-256 afterwards.
- sf6_batch\hands_off.json (the marker) is on disk before the first file moves and is removed after the last one is back. While it
  is there, a new run and --mods refuse; --restore clears it up.
- Only while SF6 is closed. Only a SF6 that this run started is closed: it came up right after our start (ADOPT_WITHIN), and process, start
  time and path are the same at the end. It is asked to close only on the main menu, CFN or a search screen; anywhere else, after a window
  this script doesn't know, or when anything isn't clear, SF6 stays open, the scripts stay as they are, and the text says what to do.
- This module presses no keys, and puts "idle" in command.json before the start, so an old command can't press any either.
- Whatever goes wrong, the last line says what state things are in and what to do next."""
import contextlib, hashlib, json, os, re, signal, subprocess, sys, time
from pathlib import Path

APP_ID, GAME_EXE = "1364780", "StreetFighter6.exe"
SCRIPTS = ("capture_replay.lua", "batch_replays.lua")
AUTORUN, OFF_FOLDER = Path("reframework/autorun"), Path("reframework/autorun-shotokan-off")
DLL = Path("dinput8.dll")
SETTINGS = {"scripts": SCRIPTS, "reframework": (DLL.name,)}
MARKER, BUILD_FILE = "hands_off.json", "hands_off_build.json"          # in reframework\data\sf6_batch
COMMAND = "command.json"                                               # what batch_replays.lua is told to do
START_TIMEOUT = int(os.getenv("HANDS_OFF_START_TIMEOUT", "420"))       # from the start of SF6 to the search screen
ADOPT_WITHIN = 90                                                      # seconds after our start in which a new SF6 is ours
RELAUNCH_WITHIN = 20                                                   # Steam may start the game once more this soon after the first start
CLOSE_TIMEOUT = 90                                                     # a normal close, before it is forced
SCREEN_WAIT, SCREEN_STILL, STATUS_FRESH = 30, 3, 10                    # seconds: for a screen SF6 may be closed from; it stays; its status is new
UNKNOWN_AFTER, LOADING_AFTER = 20, 180                                 # seconds a window we don't know / a loading screen may stay
READY = ("app.UICFNReplayTopTabSearchChildSearchId.FlowParam", "app.UICFNReplaySearchResult.FlowParam")
ON_THE_WAY = READY + (                                                 # title -> main menu -> CFN -> replays -> search by ID
    "app.menu.UIFlowTitle.Param", "app.UIFlowFGTitleVisual.Param", "app.UIFlowModeSelectUI.Param", "app.UIFlowModeSelectHit.Param",
    "app.UIFlowModeSelectEventMessage.Param", "app.UIFlowMailBox.UIFlowParam", "app.menu.UIFlowFGMainMenuList.Param",
    "app.UIFlowTicker.UIFlowParam", "app.UIStartMenu.FlowParam", "app.UICFNTop.FlowParam", "app.UICFNReplayTop.FlowParam",
    "app.UICFNReplayTopTabSearch.FlowParam", "app.UICFNReplayTopTabMyReplay.FlowParam", "app.UICFNReplayTopTabRecommend.FlowParam")
CLOSE_FROM = READY + (
    "app.UIFlowModeSelectHit.Param", "app.menu.UIFlowFGMainMenuList.Param", "app.UICFNTop.FlowParam", "app.UICFNReplayTop.FlowParam",
    "app.UICFNReplayTopTabSearch.FlowParam", "app.UICFNReplayTopTabMyReplay.FlowParam", "app.UICFNReplayTopTabRecommend.FlowParam",
    "app.UICFNReplayInfoOnline.FlowParam")
LOADING = ("", "none", "app.UIWidget.BaseParam", "app.commentator.UICommentatorSubTitle.Param", "app.worldtour.DemoSubtitles.UIFlowDemoSubtibles.Param")
PLAIN = (("Title", "the title screen"), ("SearchChildSearchId", "the replay search"), ("ReplaySearchResult", "the search result"), ("ReplayInfo", "a replay's page"),
         ("MessageBox", "a message box"), ("ModeSelectEventMessage", "a news window"), ("MailBox", "the mail box"), ("ModeSelectHit", "the main menu"), ("ModeSelect", "the mode selection"),
         ("FGMainMenuList", "the main menu"), ("Ticker", "the main menu"), ("StartMenu", "the start menu"), ("CFNReplay", "CFN > Replays"), ("CFN", "CFN"))
# update required / files missing / files corrupt / update running, paused, started / uninstalling, and every download step. Not here: 4 installed,
# 64 running and the like (Steam's content_log.txt has "Fully Installed,App Running" and "...,Terminating" for every normal SF6 session)
INSTALLED, UPDATING = 4, 2 | 32 | 128 | 256 | 512 | 1024 | 2048 | 0xFFFF0000
TROUBLE = (OSError, subprocess.SubprocessError)


def plain(name):
    """a screen in words; its name in the game goes to the log file only"""
    if name.split("_Create")[0] in LOADING:
        return "loading"
    return next((words for part, words in PLAIN if part in name), "a window this script doesn't know")


class Refused(RuntimeError):
    """Nothing was started or changed, or the run ended early: the text says why and what to do."""


# ---------------------------------------------------------------- the setting of this PC
def setting(start=None):
    """(value, where it came from). Missing: "scripts". A value we don't know, or a file we can't read: refuse."""
    here = Path(start or __file__).resolve()
    dirs = ([Path(os.environ["SHOTOKAN_HOME"])] if os.getenv("SHOTOKAN_HOME") else []) + list(here.parents)[:4]
    f = next((d / "shotokan.json" for d in dirs if (d / "shotokan.json").exists()), None)
    if f is None:
        return "scripts", "no shotokan.json found: only our scripts"
    try:
        v = json.loads(f.read_text(encoding="utf-8-sig")).get("after_batch")
    except (OSError, ValueError, AttributeError) as e:
        raise Refused(f"{f} can't be read ({type(e).__name__}), so it isn't clear what to switch off. Fix the file first")
    if v is None:
        return "scripts", f'"after_batch" not set in {f}: only our scripts'
    if v not in SETTINGS:
        raise Refused(f'"after_batch" in {f} is {v!r}: use "scripts" or "reframework"')
    return v, str(f)


# ---------------------------------------------------------------- Windows: processes, Steam (tests use a made-up one)
class Windows:
    clock, sleep = staticmethod(time.time), staticmethod(time.sleep)

    def games(self):
        """[(pid, started, path)] of every SF6 running; started / path None when Windows doesn't tell"""
        r = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {GAME_EXE}", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode:
            raise Refused("Windows didn't say which programs are running (tasklist failed)")
        return [(int(p),) + self._about(int(p)) for p in re.findall(rf'^"{re.escape(GAME_EXE)}","(\d+)"', r.stdout, re.M | re.I)]

    @staticmethod
    def _about(pid):
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.OpenProcess.restype, k.OpenProcess.argtypes = w.HANDLE, (w.DWORD, w.BOOL, w.DWORD)
        k.GetProcessTimes.argtypes = (w.HANDLE,) + (ctypes.POINTER(w.FILETIME),) * 4
        k.QueryFullProcessImageNameW.argtypes = (w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)); k.CloseHandle.argtypes = (w.HANDLE,)
        h = k.OpenProcess(0x1000, False, pid)                          # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None, None
        try:
            t = [w.FILETIME() for _ in range(4)]; buf, n = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
            ok = k.GetProcessTimes(h, *map(ctypes.byref, t)); named = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
            started = ((t[0].dwHighDateTime << 32) + t[0].dwLowDateTime) / 1e7 - 11644473600 if ok else None
            return started, buf.value if named else None
        finally:
            k.CloseHandle(h)

    def start(self):
        os.startfile(f"steam://rungameid/{APP_ID}")

    def close(self, pid, force=False):
        """ask the window to close (force: end the process). Whether it worked shows in games()."""
        subprocess.run(["taskkill", "/PID", str(pid)] + (["/F"] if force else []), capture_output=True, timeout=30,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def stay_awake(self, on):
        import ctypes
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | (0x3 if on else 0))


# ---------------------------------------------------------------- files
def fingerprint(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return dict(size=p.stat().st_size, sha256=h.hexdigest())


def write_durable(path, obj):
    """on disk before this returns: a power cut must not leave moved files without a marker"""
    tmp = path.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)


class HandsOff:
    def __init__(self, data, log=print, system=None, setting_from=None, detail=None, extra=(), ready=READY, before_start=None):
        """log(text): for the person; detail(text): for the log file only. An optional add-on (T-207) gives the last three: its scripts,
        switched together with ours; the screens a batch can begin on; what to do right before SF6 is started. What that returns is called every
        second until the batch can begin: the add-on goes no further when this program has died"""
        self.scripts, self.ready, self.before_start = SCRIPTS + tuple(extra), tuple(ready), before_start
        self.data, self.sys, self.setting_from = Path(data), system or Windows(), setting_from
        self._log, self._detail = log, detail or (lambda text: None)
        self.game = self.data.parent.parent                            # ...\Street Fighter 6\reframework\data
        self.batch = self.data / "sf6_batch"
        self.marker, self.build_file = self.batch / MARKER, self.batch / BUILD_FILE
        self.mark, self.since, self.relaunched, self.asked = None, None, False, False
        self.leave_open = None                                         # why SF6 must not be closed
        self.trouble = []                                              # what wasn't as it should be; empty after a clean run

    def log(self, text):
        with contextlib.suppress(OSError):                             # a full disk must not stop the clean-up
            self._log(text)

    def detail(self, text):
        with contextlib.suppress(OSError):
            self._detail(text)

    def warn(self, text):
        self.trouble.append(text); self.log("WARNING " + text)

    def running(self):
        """games(), asked up to three times"""
        for n in range(3):
            try:
                return self.sys.games()
            except TROUBLE as e:
                if n == 2:
                    raise Refused(f"Windows didn't say which programs are running ({type(e).__name__})")
                self.sys.sleep(2)

    def situation(self):
        """one line: how things are now, and what to do"""
        try:
            sf6 = "running" if self.running() else "closed"
        except Exception:
            sf6 = "perhaps running (Windows didn't say)"
        try:
            files = ", ".join(f"{n} {s}" for n, s in self.states().items()); open_ = self.marker.exists()
        except OSError as e:
            return f"Now: SF6 {sf6}; the game folder can't be read ({type(e).__name__}). Look at it, then: py batch_record.py --mods status"
        return f"Now: SF6 {sf6}; {files}. " + ("What to do: close SF6 yourself, then run: py batch_record.py --restore" if open_ else
                                              "Nothing is left half done; py batch_record.py --mods on / off switches the scripts")

    # ---- where things are
    def places(self, name):
        """(path when on, path when off) of one file we switch"""
        if name == DLL.name:
            return self.game / DLL, self.game / (DLL.name + ".shotokan-off")
        return self.game / AUTORUN / name, self.game / OFF_FOLDER / name

    def state(self, name):
        on, off = (p.exists() for p in self.places(name))
        return {(True, False): "on", (False, True): "off", (True, True): "both", (False, False): "missing"}[on, off]

    def states(self):
        return {n: self.state(n) for n in (DLL.name,) + self.scripts}

    # ---- checks
    def check_game_folder(self):
        if not (self.game / GAME_EXE).is_file():
            raise Refused(f"{GAME_EXE} isn't in {self.game}: REFRAMEWORK_DATA must be the game's own reframework\\data folder")

    def check_closed(self, why):
        if self.running():
            raise Refused(f"SF6 is running. Close it first: {why}")

    def check_no_marker(self):
        if self.marker.exists():
            raise Refused(f"an earlier run didn't finish cleanly ({self.marker}). With SF6 closed, run: py batch_record.py --restore")

    def check_files(self):
        bad = {n: s for n, s in self.states().items() if s in ("both", "missing")}
        if bad:
            raise Refused("not clear which files to use, nothing was changed: " + "; ".join(
                f"{n} is there twice ({self.places(n)[0]} and {self.places(n)[1]}): keep one" if s == "both" else
                f"{n} is missing (not at {self.places(n)[0]} nor {self.places(n)[1]})" for n, s in bad.items()))

    def build(self):
        """the game's build number from Steam; refuses while an update is waiting or running"""
        f = self.game.parent.parent / f"appmanifest_{APP_ID}.acf"
        try:
            v = dict(re.findall(r'^\s*"(\w+)"\s+"([^"]*)"\s*$', f.read_text(encoding="utf-8", errors="replace"), re.M))
            now, flags = v["buildid"], int(v["StateFlags"])
        except (OSError, KeyError, ValueError) as e:
            raise Refused(f"Steam's file about SF6 can't be read ({f}: {type(e).__name__}), so an update can't be ruled out")
        if not flags & INSTALLED or flags & UPDATING or v.get("TargetBuildID", now) not in (now, "0", ""):
            raise Refused("Steam has an update for SF6 waiting or running. Older replay IDs may stop working after it: look at the game first")
        return now

    def check_build(self, new_ok=False):
        now = self.build()
        try:
            last = json.loads(self.build_file.read_text(encoding="utf-8")).get("build")
        except (OSError, ValueError, AttributeError):
            last = None
        if now != last and not new_ok:
            raise Refused(("SF6 was updated since the last hands-off batch" if last else "no hands-off batch has worked on this PC yet") +
                          f" (build {now}). If the recording scripts work in this version, run it once with --new-build-ok")
        return now

    def note_build(self, build):
        write_durable(self.build_file, dict(build=build, at=time.strftime("%Y-%m-%d %H:%M:%S")))

    # ---- marker and moves
    def _step(self, step, **more):
        self.mark.update(step=step, **more); write_durable(self.marker, self.mark)

    def begin(self, what, setting_=None):
        """the marker: every file, where it was and what it was, before anything moves"""
        self.mark = None
        self.check_game_folder(); self.check_no_marker(); self.check_closed("its files can't be switched while it runs"); self.check_files()
        self.batch.mkdir(parents=True, exist_ok=True)
        files = [dict(name=n, was=s, **fingerprint(self.places(n)[s == "off"])) for n, s in self.states().items()]
        try:
            self.mark = dict(version=1, what=what, setting=setting_, started=time.strftime("%Y-%m-%d %H:%M:%S"), files=files, game=None)
            self._step("nothing moved yet")
        except BaseException:                                          # Ctrl+C or a full disk: nothing has moved, so nothing stays behind
            with no_interrupt():
                self.mark = None
                for p in (self.marker, self.marker.with_suffix(".tmp")):
                    with contextlib.suppress(OSError):
                        p.unlink(missing_ok=True)
                self.log(f"stopped before anything was moved. {self.situation()}")
            raise

    def _move(self, name, to):
        on, off = self.places(name); src, dst = (off, on) if to == "on" else (on, off)
        dst.parent.mkdir(exist_ok=True)
        for n in range(20):
            try:
                if dst.exists():
                    raise Refused(f"{dst} is in the way; nothing was overwritten")
                os.rename(src, dst); break                             # same drive: the file itself isn't rewritten
            except PermissionError:                                    # a virus scanner, or the game letting go of it
                if n == 19:
                    raise Refused(f"{src} can't be moved (still in use?)")
                self.sys.sleep(0.5)
        if off.parent.name == OFF_FOLDER.name and to == "on":
            with contextlib.suppress(OSError):
                off.parent.rmdir()                                     # ours, and only when it is empty

    def _verify(self, want):
        for f in self.mark["files"]:
            n = f["name"]; p = self.places(n)[want[n] == "off"]
            if self.state(n) != want[n] or fingerprint(p) != {k: f[k] for k in ("size", "sha256")}:
                raise Refused(f"{n} isn't as it was (expected at {p}). The marker stays: look at the two places, then --restore")

    def switch(self, want, step):
        """want: {name: 'on' / 'off'}; files it doesn't name stay as they are"""
        want = {**self.states(), **want}
        self._step(step)
        for n, to in want.items():
            if self.state(n) != to:
                self._move(n, to); self.log(f"{n}: {to}")
        self._verify(want)

    def finish(self):
        os.remove(self.marker); self.mark = None

    def switch_on(self):
        self.switch({n: "on" for n in (DLL.name,) + self.scripts}, "switching on")

    def switch_off(self, value):
        self.switch({n: "off" for n in (self.scripts if value == "scripts" else SETTINGS[value])}, "switching off")

    # ---- by hand
    def by_hand(self, to):
        value, where = setting(self.setting_from)
        self.begin(f"mods {to}", value)
        self.switch_on() if to == "on" else self.switch_off(value)
        self.finish()
        self.log(f"switched {to}: " + ("our scripts and REFramework" if to == "on" else f"{value} ({where})"))

    def report(self):
        self.check_game_folder()
        for n, s in self.states().items():
            self.log(f"{n}: {s}")
        for d in (AUTORUN, Path("reframework/plugins")):
            p = self.game / d
            other = sorted(x.name for x in p.iterdir() if x.suffix in (".lua", ".dll") and x.name not in self.scripts) if p.is_dir() else []
            self.log(f"also in {d.name}: {', '.join(other) or 'nothing'}")
        try:
            value, where = setting(self.setting_from); self.log(f"switched off after a hands-off batch: {value} ({where})")
        except Refused as e:
            self.log(f"setting: {e}")
        self.log(f"SF6: {'running' if self.running() else 'closed'}; unfinished run: {'YES, use --restore' if self.marker.exists() else 'no'}")

    def restore(self):
        """everything back to where the marker says it was. Looks at all files first; moves none if one isn't clear."""
        if not self.marker.exists():
            self.log("nothing to restore: no unfinished run"); return
        self.check_game_folder(); self.check_closed("its files can't be moved while it runs")
        try:
            self.mark = json.loads(self.marker.read_text(encoding="utf-8")); files = self.mark["files"]
            self.scripts += tuple(f["name"] for f in files if f["name"] not in (DLL.name,) + self.scripts and re.fullmatch(r"[\w-]+\.lua", f["name"]))
            known = all(f["name"] in self.states() and f["was"] in ("on", "off") for f in files)
        except (OSError, ValueError, KeyError, TypeError):
            known = False
        if not known:
            raise Refused(f"{self.marker} can't be read. Look at --mods status, put the files right by hand, then delete it")
        for f in files:
            n, s = f["name"], self.state(f["name"])
            if s in ("both", "missing"):
                raise Refused(f"{n} is {'there twice' if s == 'both' else 'missing'} ({' and '.join(map(str, self.places(n)))}). Nothing was moved")
            if fingerprint(self.places(n)[s == "off"]) != {k: f[k] for k in ("size", "sha256")}:
                raise Refused(f"{n} was changed since that run (an update?). Nothing was moved: check it, then delete {self.marker} if it is right")
        self.switch({f["name"]: f["was"] for f in files}, "restoring")
        self.finish(); self.log("restored: " + ", ".join(f"{f['name']} {f['was']}" for f in files))

    # ---- SF6
    def _ours(self):
        """our SF6 if it is still running: the same process, start time and path as noted in the marker"""
        g = self.mark and self.mark.get("game")
        return bool(g) and (g["pid"], g["started"], g["path"]) in [tuple(x) for x in self.running()]

    def _still_there(self):
        """our SF6 is in the list, also while it ends: Windows then lists it for a moment without its path or start time"""
        g = self.mark["game"]
        return any(pid == g["pid"] and started in (None, g["started"]) and path in (None, g["path"]) for pid, started, path in self.running())

    def alive(self):
        """False only when it is certain that the SF6 of this run has ended"""
        try:
            return self._ours()
        except Refused:
            return True

    def _find(self):
        """Note the SF6 that came up after our start: the only one running, from this folder, and soon enough to be ours. One time; and
        once more when Steam starts it again within seconds. A SF6 started later is somebody else's."""
        g, now = self.mark.get("game"), self.sys.clock()
        if self._ours() or (self.relaunched if g else now - self.since > ADOPT_WITHIN):
            return
        found, exe = self.running(), os.path.normcase(str((self.game / GAME_EXE).resolve()))
        if len(found) != 1:
            return
        pid, started, path = found[0]
        if started is None or not path or os.path.normcase(str(Path(path).resolve())) != exe or started < self.since - 2:
            return
        if g and started > g["started"] + RELAUNCH_WITHIN:
            return
        self.relaunched = bool(g); self.mark["game"] = dict(pid=pid, started=started, path=path)
        self.log(f"SF6 started (process {pid})"); self._step("SF6 running")

    def _screen(self, since):
        """(screen, dialog text, in a fight) from batch_replays.lua, or None when it hasn't written anything since then"""
        p = self.batch / "status.json"
        try:
            if p.stat().st_mtime < since:
                return None
            s = json.loads(p.read_text(encoding="utf-8")); return str(s.get("top_flow") or ""), str(s.get("msg") or ""), bool(s.get("fight_st"))
        except (OSError, ValueError, AttributeError):
            return None

    def _idle(self):
        """An old "play" in command.json would run as soon as the script loads. 0: any number the script hasn't seen; batch_record's are far higher."""
        write_durable(self.batch / COMMAND, dict(seq=0, action="idle", replay_id=None, speed=1))

    def start_game(self, build):
        """start SF6 through Steam and wait for the screen the batch begins on (the replay search). No key is pressed here."""
        self.check_closed("it was started in the meantime"); goal = plain(self.ready[0])
        self._idle(); self._step("starting SF6")
        waiting = self.before_start() if self.before_start else None
        since = self.since = self.sys.clock(); self.sys.start(); self.log("starting SF6 through Steam")
        last, t, gone = None, since, None
        while self.sys.clock() - since < START_TIMEOUT:
            self.sys.sleep(1); self._find()
            if waiting:
                waiting()
            if self.build() != build:
                raise Refused("SF6 was updated while it started; nothing was recorded")
            if not self.mark["game"]:
                if self.sys.clock() - since > ADOPT_WITHIN:
                    raise Refused(f"SF6 didn't come up within {ADOPT_WITHIN} s after Steam was asked to start it (is Steam running and signed in?)")
                continue
            if self._ours():
                gone = None
            else:
                gone = gone or self.sys.clock()
                if self.running() or self.sys.clock() - gone > RELAUNCH_WITHIN:
                    raise Refused("the SF6 this run started has ended (crashed, or closed by hand)")
                continue
            now = self._screen(since)
            if now != last:
                last, t = now, self.sys.clock()
                if now:
                    self.log(f"  SF6 shows {plain(now[0])}" + (f": {now[1]}" if now[1] else "")); self.detail(f"  screen={now[0] or 'none'}")
            if now is None:
                continue
            name, waited = now[0], self.sys.clock() - t
            if name in self.ready:
                self.log(f"on {goal} after {int(self.sys.clock() - since)} s"); return
            if name not in ON_THE_WAY and waited > (LOADING_AFTER if name.split("_Create")[0] in LOADING else UNKNOWN_AFTER):
                self.leave_open = f"it shows {plain(name)}{f' ({now[1]})' if now[1] else ''}"
                raise Refused(f"SF6 shows {plain(name)}{f' ({now[1]})' if now[1] else ''} and doesn't go on. No key was pressed")
        raise Refused(f"no {goal[4:]} {START_TIMEOUT} s after the start (last seen: {plain(last[0]) if last else 'nothing, the scripts in SF6 did not answer'})")

    def _closable(self):
        """None when SF6 stands on a screen it may be closed from, else why not"""
        t, since, last = self.sys.clock(), None, "the scripts in SF6 don't answer"
        while self.sys.clock() - t < SCREEN_WAIT:
            now = self._screen(self.sys.clock() - STATUS_FRESH)
            if now and now[0] in CLOSE_FROM and not now[2]:
                since = self.sys.clock() if since is None else since
                if self.sys.clock() - since >= SCREEN_STILL:
                    return None
            else:
                since = None; last = "a replay is still on" if now and now[2] else f"it shows {plain(now[0])}" if now else "the scripts in SF6 don't answer"
                if now:
                    self.detail(f"  not closed on screen={now[0] or 'none'}")
            if not self._ours():
                return None
            self.sys.sleep(1)
        return last

    def _ask_to_close(self, pid, force=False):
        self.asked = True
        try:
            self.sys.close(pid, force=force)
        except TROUBLE as e:                                           # whether SF6 ends shows below
            self.log(f"Windows didn't answer the close request ({type(e).__name__})")

    def close_game(self):
        """close our SF6, normally first. None when no SF6 runs any more, else why it is still open."""
        if self.since and not self.mark.get("game"):
            self._find()                                               # it came up just as the run ended
        if self._ours():
            why = self.leave_open or self._closable()
            if why:
                return why
        if self._ours():
            pid = self.mark["game"]["pid"]; self.log("closing SF6")
            try:
                self._step("closing SF6")
            except OSError as e:                                       # a full disk: closing matters more than this note
                self.log(f"the note about this run wasn't updated ({type(e).__name__})")
            self._ask_to_close(pid)
            for force in (False, True):
                t = self.sys.clock()
                while self._still_there() and self.sys.clock() - t < CLOSE_TIMEOUT:
                    self.sys.sleep(1)
                if not self._still_there():
                    break
                if not self._ours():                                   # half gone: never end a process we can't name for certain
                    return "it is ending, but isn't gone yet"
                if force:
                    return "it doesn't end, although it was told to"
                now = self._screen(self.since)
                if not now or now[0] not in CLOSE_FROM or now[2]:      # it asks something, or is saving
                    return f"it didn't close when asked and shows {plain(now[0]) if now else 'nothing'}"
                self.log(f"SF6 didn't close within {CLOSE_TIMEOUT} s: ending the process"); self._ask_to_close(pid, force=True)
        if self.running():
            return "it isn't the one this run started, or that isn't certain"
        if self.mark.get("game") and not self.asked:
            self.warn("SF6 ended by itself during the run (crashed, or closed by hand)")
        elif self.since and not self.mark.get("game"):
            self.warn("Steam was asked to start SF6, but it hadn't come up yet. If it still does, close it by hand")
        return None

    @contextlib.contextmanager
    def session(self, new_build_ok=False):
        """the scripts on and SF6 at the search screen for the block; afterwards SF6 closed and the setting applied, whatever happened"""
        value, where = setting(self.setting_from)
        self.check_game_folder(); self.check_closed("a hands-off run starts and closes its own"); self.check_no_marker()
        build = self.check_build(new_build_ok)
        self.log(f"hands-off: afterwards off: {value} ({where})")
        try:
            self.begin("hands-off batch", value)
            with contextlib.suppress(Exception):
                self.sys.stay_awake(True)
            self.switch_on(); self.start_game(build)
            yield build
        finally:
            if self.mark is not None:
                with no_interrupt():
                    self._clean_up(value)

    def _clean_up(self, value):
        try:
            why = self.close_game()
            if why:
                self.warn(f"SF6 is left open: {why}. The scripts stay as they are. {self.situation()}"); return
            self.switch_off(value); self.finish()
            self.log(f"hands-off: SF6 is closed, switched off: {value}" + (" (not everything went well, see above)" if self.trouble else ""))
        except Exception as e:                                         # whatever it is: say how things are
            self.warn(f"the clean-up didn't finish ({e if isinstance(e, Refused) else f'{type(e).__name__}: {e}'}). {self.situation()}")
        finally:
            with contextlib.suppress(Exception):
                self.sys.stay_awake(False)


@contextlib.contextmanager
def no_interrupt():
    """a second Ctrl+C must not cut the clean-up short"""
    try:
        old = signal.signal(signal.SIGINT, signal.SIG_IGN)
    except ValueError:                                                 # not the main thread
        yield; return
    try:
        yield
    finally:
        signal.signal(signal.SIGINT, old)
