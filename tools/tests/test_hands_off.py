"""T-201: hands_off.py (the recording scripts on and off, SF6 started and closed around a batch), on a made-up game folder and a
made-up Windows. Nothing here starts a program or touches a real game."""
import importlib, json, os, subprocess, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent             # batch\\ is in tools\\, or beside it (the tools repo)
BATCH = next((p for p in (HERE.parent / "batch", HERE.parents[1] / "batch") if (p / "hands_off.py").exists()), None)
if BATCH is None: pytest.skip("the batch scripts aren't here", allow_module_level=True)
SEARCH, MENU = "app.UICFNReplayTopTabSearchChildSearchId.FlowParam", "app.menu.UIFlowFGMainMenuList.Param"
OURS = ("capture_replay.lua", "batch_replays.lua")


class FakeWindows:
    """time passes only while someone sleeps; `screens`: [(seconds after the start, screen, dialog)] that batch_replays.lua reports"""

    def __init__(self, game):
        self.game, self.t, self.running, self.started, self.awake, self.closed = game, 1_000_000.0, [], None, [], []
        self.screens = [(20, "app.UIWidget.BaseParam_CreateByPrefab", ""), (30, "app.menu.UIFlowTitle.Param", ""), (60, MENU, ""), (90, SEARCH, "")]
        self.ignores_close, self.at, self.exe = False, {}, str(game / "StreetFighter6.exe")

    def clock(self): return self.t
    def games(self): return list(self.running)
    def stay_awake(self, on): self.awake.append(on)

    def start(self):
        assert not self.running; self.started = self.t; self.pid = 41

    def close(self, pid, force=False):
        self.closed.append((pid, force))
        if force or not self.ignores_close: self.running = [g for g in self.running if g[0] != pid]

    def sleep(self, s):
        self.t += s
        if self.started is None: return
        dt = self.t - self.started
        if dt >= 5 and self.pid: self.running.append((self.pid, self.started + 5, self.exe)); self.pid = None
        for when, do in list(self.at.items()):
            if dt >= when: del self.at[when]; do()
        now = [x for x in self.screens if dt >= x[0]]
        if now:
            p = self.game / "reframework/data/sf6_batch/status.json"
            p.write_text(json.dumps(dict(top_flow=now[-1][1], msg=now[-1][2])), encoding="utf-8"); os.utime(p, (self.t, self.t))


@pytest.fixture
def made(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(BATCH)); sys.modules.pop("hands_off", None); H = importlib.import_module("hands_off")
    monkeypatch.setenv("SHOTOKAN_HOME", str(tmp_path / "home")); (tmp_path / "home").mkdir()
    apps = tmp_path / "steamapps"; game = apps / "common" / "Street Fighter 6"; auto = game / "reframework/autorun"; auto.mkdir(parents=True)
    (game / "reframework/data/sf6_batch").mkdir(parents=True); (game / "reframework/plugins").mkdir()
    for p, text in ((game / "StreetFighter6.exe", "exe"), (game / "dinput8.dll", "the loader"), (auto / OURS[0], "capture"), (auto / OURS[1], "batch"),
                    (auto / "someone_elses.lua", "theirs"), (game / "save.bin", "save")): p.write_text(text)
    manifest(apps); w = FakeWindows(game); said = []
    h = H.HandsOff(game / "reframework/data", said.append, w, detail=lambda x: h.details.append(x)); h.details = []; h.said = said; h.H = H; h.home = tmp_path / "home"
    yield h, w
    sys.modules.pop("hands_off", None)


def manifest(apps, build="100", target="100", flags="4"):
    (apps / "appmanifest_1364780.acf").write_text(f'"AppState"\n{{\n\t"StateFlags"\t\t"{flags}"\n\t"buildid"\t\t"{build}"\n\t"TargetBuildID"\t\t"{target}"\n}}\n')


def choose(h, value): (h.home / "shotokan.json").write_text(json.dumps(dict(player_name="someone", after_batch=value)))


def tree(h):
    """every file of the game folder with its text, without our own notes"""
    return {str(p.relative_to(h.game)): p.read_text() for p in h.game.rglob("*") if p.is_file() and "sf6_batch" not in str(p)}


# ---------------------------------------------------------------- the setting of the PC
def test_without_a_setting_only_our_scripts_are_switched(made):
    h, _ = made
    assert h.H.setting(h.home / "x.py")[0] == "scripts"
    (h.home / "shotokan.json").write_text('{"player_name": "someone"}'); assert h.H.setting(h.home / "x.py")[0] == "scripts"


@pytest.mark.parametrize("text", ['{"after_batch": "refamework"}', '{"after_batch": ', "[]"])
def test_a_setting_that_isnt_clear_stops_before_anything_changes(made, text):
    h, w = made; (h.home / "shotokan.json").write_text(text); before = tree(h)
    with pytest.raises(h.H.Refused):
        with h.session(True): pass
    assert tree(h) == before and w.started is None and not h.marker.exists()


# ---------------------------------------------------------------- on and off by hand
@pytest.mark.parametrize("value,off", [("scripts", OURS), ("reframework", ("dinput8.dll",))])
def test_off_and_on_again_gives_the_same_files(made, value, off):
    h, _ = made; choose(h, value); before = tree(h)
    h.by_hand("off"); assert {n for n, s in h.states().items() if s == "off"} == set(off) and "someone_elses.lua" in os.listdir(h.game / "reframework/autorun")
    assert sorted(tree(h).values()) == sorted(before.values())                       # moved, never deleted or rewritten
    h.by_hand("on"); assert tree(h) == before and not h.marker.exists() and not (h.game / "reframework/autorun-shotokan-off").exists()


def test_a_changed_setting_still_switches_everything_of_ours_on(made):
    h, _ = made; before = tree(h); choose(h, "scripts"); h.by_hand("off"); choose(h, "reframework"); h.by_hand("off")
    assert set(h.states().values()) == {"off"}
    h.by_hand("on"); assert tree(h) == before


def test_two_copies_or_a_missing_file_refuse(made):
    """an update copied new scripts into autorun while the old ones were switched off"""
    h, _ = made; h.by_hand("off"); (h.game / "reframework/autorun" / OURS[0]).write_text("newer"); before = tree(h)
    for to in ("on", "off"):
        with pytest.raises(h.H.Refused, match="there twice"): h.by_hand(to)
    assert tree(h) == before and not h.marker.exists()
    os.remove(h.game / "reframework/autorun" / OURS[0]); os.remove(h.game / "reframework/autorun-shotokan-off" / OURS[0])
    with pytest.raises(h.H.Refused, match="missing"): h.by_hand("on")


def test_nothing_is_switched_while_the_game_runs(made):
    h, w = made; w.running = [(7, 1.0, w.exe)]; before = tree(h)
    for do in (lambda: h.by_hand("off"), lambda: h.session(True).__enter__()):
        with pytest.raises(h.H.Refused, match="SF6 is running"): do()
    assert tree(h) == before and w.closed == [] and w.started is None


# ---------------------------------------------------------------- the whole run
@pytest.mark.parametrize("value,off", [("scripts", set(OURS)), ("reframework", {"dinput8.dll"})])
def test_a_run_starts_closes_and_switches_off(made, value, off):
    h, w = made; choose(h, value); h.by_hand("off"); quiet = tree(h)
    with h.session(True) as build:
        assert set(h.states().values()) == {"on"} and h.marker.exists() and build == "100" and w.awake == [True]
        assert json.loads(h.marker.read_text())["game"]["pid"] == 41
    assert w.closed == [(41, False)] and not w.running and tree(h) == quiet and not h.marker.exists() and w.awake == [True, False]
    assert {n for n, s in h.states().items() if s == "off"} == off


@pytest.mark.parametrize("error", [KeyboardInterrupt, SystemExit, ValueError])
def test_an_error_in_the_batch_still_closes_and_switches_off(made, error):
    h, w = made
    with pytest.raises(error):
        with h.session(True): raise error()
    assert not w.running and h.state(OURS[0]) == "off" and not h.marker.exists()


def test_a_game_that_wont_close_is_forced_after_the_wait(made):
    h, w = made; w.ignores_close = True
    with h.session(True): t = w.t
    assert w.closed == [(41, False), (41, True)] and w.t - t >= 90 and h.state(OURS[0]) == "off"


def test_a_game_this_run_didnt_start_is_never_closed(made):
    """someone restarted SF6 during the batch: another start time (or number), not ours"""
    h, w = made
    with h.session(True): w.running = [(41, w.t, w.exe)]
    assert w.closed == [] and w.running and h.state(OURS[0]) == "on" and h.marker.exists() and "WARNING" in " ".join(h.said)
    with pytest.raises(h.H.Refused, match="SF6 is running"): h.restore()
    w.running = []; h.restore(); assert h.state(OURS[0]) == "on" and not h.marker.exists()


def test_a_game_from_another_folder_isnt_taken_for_ours(made):
    h, w = made; w.exe = str(h.game.parent / "Another copy" / "StreetFighter6.exe")
    with pytest.raises(h.H.Refused):
        with h.session(True): pytest.fail("not our game")
    assert w.closed == [] and h.marker.exists()


def test_steam_starting_the_game_twice_follows_the_second(made):
    h, w = made; w.at[12] = lambda: setattr(w, "running", [(55, w.t, w.exe)])
    with h.session(True): pass
    assert w.closed == [(55, False)] and not w.running and h.trouble == []


def left_open(h, w, word=""):
    """SF6 untouched, the scripts and the marker as they were, and a text that says so and what to do"""
    text = " ".join(h.said)
    assert w.running and h.marker.exists() and h.state(OURS[0]) == "on" and h.trouble and "left open" in text and "--restore" in text and word in text


@pytest.mark.parametrize("closed_at,again_at", [(30, 45), (45, 70), (12, 40)])
def test_a_game_the_player_starts_himself_during_the_start_is_left_alone(made, closed_at, again_at):
    h, w = made; w.at[closed_at] = lambda: setattr(w, "running", []); w.at[again_at] = lambda: setattr(w, "running", [(77, w.t, w.exe)])
    with pytest.raises(h.H.Refused, match="has ended"):
        with h.session(True): pytest.fail("not our game")
    assert w.closed == [] and (not w.running or h.marker.exists())


def test_a_second_quick_restart_isnt_followed(made):
    h, w = made; w.at[8] = lambda: setattr(w, "running", [(55, w.t, w.exe)]); w.at[14] = lambda: setattr(w, "running", [(56, w.t, w.exe)])
    with pytest.raises(h.H.Refused, match="has ended"):
        with h.session(True): pytest.fail("one relaunch only")
    assert w.closed == []; left_open(h, w)


def test_a_game_that_comes_up_long_after_our_start_is_the_players(made):
    """Steam wasn't signed in, so nothing came up; minutes later the player starts SF6"""
    h, w = made; w.screens = []; w.start = lambda: None; real = w.sleep
    def sleep(s):
        real(s)
        if w.t > 1_000_000 + h.H.ADOPT_WITHIN and not w.running: w.running = [(99, w.t, w.exe)]
    w.sleep = sleep
    with pytest.raises(h.H.Refused, match="didn't come up"):
        with h.session(True): pytest.fail("the batch must not start")
    assert w.closed == []; left_open(h, w)


def test_two_games_at_once_are_never_guessed(made):
    h, w = made; w.at[5] = lambda: w.running.append((99, w.t, w.exe))
    with pytest.raises(h.H.Refused):
        with h.session(True): pytest.fail("which one is ours?")
    assert w.closed == [] and len(w.running) == 2


# ---------------------------------------------------------------- where SF6 may be closed
@pytest.mark.parametrize("screen", [MENU, "app.UICFNTop.FlowParam", SEARCH, "app.UICFNReplaySearchResult.FlowParam", "app.UICFNReplayInfoOnline.FlowParam"])
def test_it_closes_from_the_menu_cfn_and_the_search_screens(made, screen):
    h, w = made
    with h.session(True): w.screens.append((0, screen, ""))
    assert w.closed == [(41, False)] and not w.running and h.trouble == []


@pytest.mark.parametrize("screen", ["app.UIFlowDialog.MessageBoxParam", "app.esports.UIReplayResultMenu.Param", "app.menu.UIFlowTitle.Param", "app.UINew.Param", ""])
def test_anywhere_else_it_stays_open(made, screen):
    h, w = made
    with h.session(True): w.screens.append((0, screen, ""))
    assert w.closed == []; left_open(h, w)
    w.running = []; h.restore(); assert not h.marker.exists()


def test_it_doesnt_close_during_a_replay_or_on_an_old_status(made, monkeypatch):
    h, w = made; real = w.sleep
    def fighting(s):
        real(s); p = h.batch / "status.json"; p.write_text(json.dumps(dict(top_flow=SEARCH, fight_st=4))); os.utime(p, (w.t, w.t))
    with h.session(True): w.sleep = fighting
    assert w.closed == []; left_open(h, w, "a replay is still on"); w.running = []; w.sleep = real; h.restore()
    w.started = None
    with h.session(True): w.started = None                                # the scripts stopped writing: SF6 hangs
    assert w.closed == []; left_open(h, w, "don't answer")


def test_it_waits_until_the_screen_after_a_replay_is_there(made):
    h, w = made
    with h.session(True):
        dt = w.t - w.started; w.screens += [(0, "app.UINew.Param", ""), (dt + 10, SEARCH, "")]
    assert w.closed == [(41, False)] and not w.running


@pytest.mark.parametrize("known", ["start", "nothing"])
def test_it_waits_while_windows_lists_the_ending_game_without_its_path(made, known):
    """in-game test 2026-12-23: SF6 was closing, and the run took it for somebody else's"""
    h, w = made; real = w.sleep
    def close(pid, force=False):
        w.closed.append((pid, force)); g = w.running[0]; w.running = [(pid, g[1] if known == "start" else None, None)]; end = w.t + 3
        def sleep(s):
            real(s)
            if w.t >= end: w.running = []
        w.sleep = sleep
    w.close = close
    with h.session(True): pass
    assert w.closed == [(41, False)] and not w.running and h.state(OURS[0]) == "off" and not h.marker.exists()
    assert not [x for x in h.said if "WARNING" in x]


def test_a_game_that_never_quite_ends_is_not_forced(made):
    h, w = made
    def close(pid, force=False): w.closed.append((pid, force)); w.running = [(pid, None, None)]
    w.close = close
    with h.session(True): pass
    assert w.closed == [(41, False)]; left_open(h, w, "isn't gone yet")


def test_no_forced_end_when_it_asks_something(made):
    h, w = made; w.ignores_close = True; ask = w.close
    def close(pid, force=False): ask(pid, force); w.screens.append((0, "app.UIFlowDialog.MessageBoxParam", "Save?"))
    w.close = close
    with h.session(True): pass
    assert w.closed == [(41, False)]; left_open(h, w, "a message box")


# ---------------------------------------------------------------- what can go wrong on the way
def test_an_old_play_command_is_idle_before_the_game_starts(made):
    h, w = made; cmd = h.batch / "command.json"; cmd.write_text(json.dumps(dict(seq=5, action="play", replay_id="OLD123456"))); seen = []; real = w.start
    w.start = lambda: (seen.append(json.loads(cmd.read_text())), real())
    with h.session(True): pass
    assert seen[0]["action"] == "idle" and seen[0]["replay_id"] is None and seen[0]["seq"] not in (-1, 5)


def test_without_the_idle_command_the_game_isnt_started(made, monkeypatch):
    h, w = made; real = h.H.write_durable
    monkeypatch.setattr(h.H, "write_durable", lambda p, o: real(p, o) if p.name != "command.json" else (_ for _ in ()).throw(OSError(28, "No space left")))
    with pytest.raises(OSError):
        with h.session(True): pytest.fail("must not start")
    assert w.started is None and h.state(OURS[0]) == "off" and not h.marker.exists()


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("tasklist", 30), OSError("broken")])
def test_windows_not_answering_at_the_end_is_said(made, error):
    h, w = made
    def bad(): raise error
    with h.session(True): w.games = bad
    text = h.trouble[-1]
    assert w.closed == [] and h.marker.exists() and "capture_replay.lua on" in text and "didn't say" in text and "--restore" in text and w.awake == [True, False]


def test_windows_not_answering_once_doesnt_matter(made):
    h, w = made; real, n = w.games, [0]
    def sometimes():
        n[0] += 1
        if n[0] % 2: raise subprocess.TimeoutExpired("tasklist", 30)
        return real()
    w.games = sometimes
    with h.session(True): pass
    assert not w.running and h.trouble == []


def test_a_close_request_without_an_answer_still_counts(made):
    h, w = made; real = w.close
    def slow(pid, force=False): real(pid, force); raise subprocess.TimeoutExpired("taskkill", 30)
    w.close = slow
    with h.session(True): pass
    assert not w.running and h.state(OURS[0]) == "off" and not h.marker.exists()


def test_a_full_disk_still_closes_the_game(made, monkeypatch):
    h, w = made
    def full(*a): raise OSError(28, "No space left")
    with h.session(True):
        monkeypatch.setattr(h.H, "write_durable", full); monkeypatch.setattr(h, "_log", full)
    assert w.closed == [(41, False)] and not w.running and h.marker.exists() and h.state(OURS[0]) == "on" and "--restore" in h.trouble[-1]
    monkeypatch.undo(); h.H.HandsOff(h.data, h.said.append, w).restore(); assert not h.marker.exists()


@pytest.mark.parametrize("error", [KeyboardInterrupt, OSError])
def test_a_stop_while_the_marker_is_written_leaves_nothing_behind(made, monkeypatch, error):
    h, w = made; before = tree(h); real = h.H.HandsOff._step
    def stop(self, step, **k): real(self, step, **k); raise error()
    monkeypatch.setattr(h.H.HandsOff, "_step", stop)
    for do in (lambda: h.session(True).__enter__(), lambda: h.by_hand("off")):
        with pytest.raises(error): do()
        assert not h.marker.exists() and tree(h) == before and w.started is None and "Nothing is left half done" in h.said[-1]


def test_an_earlier_marker_isnt_removed_by_a_refused_run(made):
    h, w = made; h.marker.write_text("{}")
    with pytest.raises(h.H.Refused, match="--restore"): h.by_hand("off")
    assert h.marker.exists()


def test_a_crash_of_the_game_is_said(made):
    h, w = made
    with h.session(True): w.running = []
    assert "ended by itself" in h.trouble[0] and h.state(OURS[0]) == "off" and not h.marker.exists() and "not everything went well" in h.said[-1]


def test_a_crash_during_the_start_is_noticed_soon(made):
    h, w = made; w.at[40] = lambda: setattr(w, "running", [])
    with pytest.raises(h.H.Refused, match="has ended"):
        with h.session(True): pytest.fail("the batch must not start")
    assert w.t - w.started < 90 and h.state(OURS[0]) == "off" and not h.marker.exists()


# ---------------------------------------------------------------- windows and updates stop it
@pytest.mark.parametrize("screen,dialog", [("app.UIFlowDialog.MessageBoxParam", "Please agree to the new terms"), ("app.UISomethingNew.Param", "")])
def test_an_unknown_window_ends_the_run(made, screen, dialog):
    h, w = made; w.screens[2:] = [(60, screen, dialog)]
    with pytest.raises(h.H.Refused, match="doesn't go on") as e:
        with h.session(True): pytest.fail("the batch must not start")
    assert dialog in str(e.value) and w.t - w.started < 90 and w.closed == []; left_open(h, w)
    assert not any("app." in x for x in h.said + [str(e.value)]) and screen in " ".join(h.details)      # plain words; the game's name in the log file


def test_a_window_that_goes_away_by_itself_doesnt_stop_it(made):
    h, w = made; w.screens.insert(2, (50, "app.UIFlowDialog.MessageBoxParam", "Connecting"))
    with h.session(True): pass
    assert not w.running


def test_never_reaching_the_search_screen_ends_the_run(made):
    h, w = made; w.screens = w.screens[:3]
    with pytest.raises(h.H.Refused, match="no replay search"):
        with h.session(True): pytest.fail("the batch must not start")
    assert not w.running and h.state(OURS[0]) == "off"


def test_an_old_status_file_doesnt_count_as_the_new_game(made):
    h, w = made; p = h.batch / "status.json"; p.write_text(json.dumps(dict(top_flow=SEARCH))); os.utime(p, (w.t - 60, w.t - 60)); w.screens = []
    with pytest.raises(h.H.Refused, match="did not answer"):
        with h.session(True): pytest.fail("the batch must not start")


@pytest.mark.parametrize("flags", ["4", "68", "8196", "8260"])            # installed; "App Running", "Terminating": normal while and after SF6 runs
def test_steams_running_flag_is_no_update(made, flags):
    h, w = made; manifest(h.game.parent.parent, flags=flags)
    with h.session(True): pass
    assert not w.running and h.trouble == []


@pytest.mark.parametrize("kw", [dict(target="101"), dict(flags="1026"), dict(flags="6"), dict(flags="70"), dict(flags="1048580"), dict(flags="0"), dict(flags="")])
def test_a_waiting_update_refuses(made, kw):
    h, w = made; manifest(h.game.parent.parent, **kw); before = tree(h)
    with pytest.raises(h.H.Refused, match="update"):
        with h.session(True): pass
    assert w.started is None and tree(h) == before


def test_a_new_build_needs_someones_ok(made):
    h, w = made
    with pytest.raises(h.H.Refused, match="new-build-ok"): h.check_build()
    h.note_build("100"); assert h.check_build() == "100"
    manifest(h.game.parent.parent, build="101", target="101")
    with pytest.raises(h.H.Refused, match="was updated"):
        with h.session(): pass
    assert w.started is None and h.check_build(True) == "101"


def test_an_update_during_the_start_ends_the_run(made):
    h, w = made; w.at[65] = lambda: manifest(h.game.parent.parent, target="101")
    with pytest.raises(h.H.Refused, match="update"):
        with h.session(True): pytest.fail("the batch must not start")
    assert not w.running and h.state(OURS[0]) == "off"


# ---------------------------------------------------------------- crash and restore
def crash(h, monkeypatch, after):
    """the PC goes down just before move number `after`"""
    class Power(BaseException): pass
    real, n = h._move, [0]
    def move(*a):
        if n[0] == after: raise Power()
        n[0] += 1; real(*a)
    monkeypatch.setattr(h, "_move", move); return Power


@pytest.mark.parametrize("value,moves", [("scripts", 2), ("reframework", 1)])
def test_a_crash_at_any_move_is_put_back(made, monkeypatch, value, moves):
    h, w = made; choose(h, value); before = tree(h)
    for after in range(moves):
        with monkeypatch.context() as m:
            with pytest.raises(crash(h, m, after)): h.by_hand("off")
        assert h.marker.exists()
        fresh = h.H.HandsOff(h.data, h.said.append, w)                    # a new process after the crash
        for do in (lambda: fresh.by_hand("on"), lambda: fresh.session(True).__enter__()):
            with pytest.raises(h.H.Refused, match="--restore"): do()
        fresh.restore(); assert tree(h) == before and not h.marker.exists()
    fresh.restore(); assert tree(h) == before                             # a second time: nothing to do


def killed(h, w):
    """a run whose process was ended in the middle of the batch: no clean-up, SF6 closed by hand afterwards"""
    w.started = None; s = h.session(True); s.__enter__(); w.running = []; h._clean_up = lambda value: None
    return s


def test_restore_gives_back_what_was_there_not_the_setting(made):
    """killed in the middle of a batch: the scripts were on before it, so they are on afterwards"""
    h, w = made; before = tree(h); s = killed(h, w)
    h.H.HandsOff(h.data, h.said.append, w).restore(); assert tree(h) == before and h.state(OURS[0]) == "on"
    h.by_hand("off"); quiet = tree(h); s2 = killed(h, w); assert h.state(OURS[0]) == "on"
    h.H.HandsOff(h.data, h.said.append, w).restore(); assert tree(h) == quiet


def test_restore_moves_nothing_when_a_file_isnt_the_same(made):
    h, w = made; h.by_hand("off"); s = killed(h, w)
    (h.game / "reframework/autorun" / OURS[1]).write_text("changed by an update"); before = tree(h)
    with pytest.raises(h.H.Refused, match="was changed"): h.restore()
    assert tree(h) == before and h.marker.exists()
    h.marker.write_text("{")
    with pytest.raises(h.H.Refused, match="can't be read"): h.restore()
    assert tree(h) == before


# ---------------------------------------------------------------- batch_record.py
@pytest.fixture
def recorder(made, monkeypatch, tmp_path):
    h, w = made; monkeypatch.setenv("REFRAMEWORK_DATA", str(h.data)); monkeypatch.setenv("SHOTOKAN_REPLAYS", str(tmp_path / "replays"))
    for n in ("batch_record", "capture_check"): sys.modules.pop(n, None)
    b = importlib.import_module("batch_record"); b.LOG, b.NOT_FOUND_FILE, b.RETRY_FILE = (tmp_path / n for n in ("log.txt", "nf.txt", "retry.txt"))
    monkeypatch.setattr(b, "sync_queue", lambda: None); monkeypatch.setattr(h.H, "Windows", lambda: w)
    yield h, w, b
    for n in ("batch_record", "capture_check"): sys.modules.pop(n, None)


def go(b, monkeypatch, *args): monkeypatch.setattr(sys, "argv", ["batch_record.py", *args]); b.main()


def code(b, monkeypatch, *args):
    """the exit code: 0 when main() simply returns"""
    try: go(b, monkeypatch, *args); return 0
    except SystemExit as e: return e.code


def test_hands_off_records_and_notes_the_build(recorder, monkeypatch):
    h, w, b = recorder; seen = []
    def record(ids, obs, a):
        seen.append((list(ids), w.running[0][0], h.state(OURS[0]))); b.REPLAYS.mkdir(parents=True, exist_ok=True); (b.REPLAYS / "A1.json").write_text("{}")
    monkeypatch.setattr(b, "record_all", record); go(b, monkeypatch, "--no-obs", "--hands-off", "--new-build-ok", "A1")
    assert seen == [(["A1"], 41, "on")] and not w.running and h.state(OURS[0]) == "off" and h.check_build() == "100"
    w.started = None; go(b, monkeypatch, "--no-obs", "--hands-off", "A1"); assert w.started is None      # recorded already: SF6 stays closed


def test_a_batch_that_records_nothing_doesnt_vouch_for_the_build(recorder, monkeypatch):
    h, w, b = recorder; monkeypatch.setattr(b, "record_all", lambda *a: None); code(b, monkeypatch, "--no-obs", "--hands-off", "--new-build-ok", "A1")
    with pytest.raises(h.H.Refused): h.check_build()


def test_hands_off_refusals_end_with_an_error_and_no_recording(recorder, monkeypatch):
    h, w, b = recorder; monkeypatch.setattr(b, "record_all", lambda *a: pytest.fail("must not record"))
    with pytest.raises(SystemExit) as e: go(b, monkeypatch, "--no-obs", "--hands-off", "A1")
    assert e.value.code == 1 and w.started is None and "new-build-ok" in b.LOG.read_text(encoding="utf-8")


def test_the_switches_work_from_the_command_line(recorder, monkeypatch, capsys):
    h, w, b = recorder; before = tree(h)
    go(b, monkeypatch, "--mods", "status"); out = capsys.readouterr().out; assert "someone_elses.lua" in out and "unfinished run: no" in out and tree(h) == before
    go(b, monkeypatch, "--mods", "off"); assert h.state(OURS[0]) == "off"
    go(b, monkeypatch, "--restore"); go(b, monkeypatch, "--mods", "on"); assert tree(h) == before


def test_without_hands_off_nothing_changes(recorder, monkeypatch):
    h, w, b = recorder; (h.batch / "status.json").write_text("{}"); before = tree(h); seen = []
    monkeypatch.setattr(b, "record_all", lambda ids, obs, a: seen.append(ids)); go(b, monkeypatch, "--no-obs", "A1")
    assert seen == [["A1"]] and w.started is None and tree(h) == before and not h.marker.exists()


@pytest.mark.parametrize("value,name", [("scripts", OURS[1]), ("reframework", "dinput8.dll")])
def test_a_normal_run_with_the_scripts_off_stops_at_once(recorder, monkeypatch, value, name):
    h, w, b = recorder; (h.batch / "status.json").write_text("{}"); choose(h, value); h.by_hand("off"); before = tree(h)
    monkeypatch.setattr(b, "record_all", lambda *a: pytest.fail("must not record"))
    for args in (("--no-obs", "A1"), ("--probe",)):
        text = code(b, monkeypatch, *args); assert "--mods on" in text and name in text
    assert tree(h) == before and not (h.batch / "command.json").exists()                # switched nothing on, asked the game for nothing


def test_a_normal_run_refuses_an_old_status(recorder, monkeypatch):
    h, w, b = recorder; p = h.batch / "status.json"; p.write_text("{}"); os.utime(p, (1_700_000_000,) * 2); monkeypatch.setattr(b, "STATUS_WAIT", 0.3)
    monkeypatch.setattr(b, "record_all", lambda *a: pytest.fail("must not record"))
    text = code(b, monkeypatch, "--no-obs", "A1"); assert "doesn't answer" in text and "--mods status" in text


def test_a_status_that_starts_to_move_is_fine(recorder, monkeypatch):
    h, w, b = recorder; p = h.batch / "status.json"; p.write_text("{}"); os.utime(p, (1_700_000_000,) * 2); seen = []
    monkeypatch.setattr(b.time, "sleep", lambda s: os.utime(p, (1_700_000_009,) * 2)); monkeypatch.setattr(b, "record_all", lambda ids, obs, a: seen.append(ids))
    assert code(b, monkeypatch, "--no-obs", "A1") == 0 and seen


def batch(b, w, monkeypatch, does):
    """run() with a made-up record_one: does[ID] is what happens"""
    b.REPLAYS.mkdir(parents=True, exist_ok=True); monkeypatch.setattr(b.time, "sleep", lambda s: None); monkeypatch.setattr(b, "game_pid", lambda: 41)
    monkeypatch.setattr(b, "record_all", lambda ids, obs, a: b.run(ids, obs, a)); tried = []
    def one(rid, *a):
        tried.append(rid)
        if isinstance(does.get(rid), Exception): raise does[rid]
        if callable(does.get(rid)): does[rid]()
        (b.REPLAYS / f"{rid}.json").write_text("{}"); return "ok"
    monkeypatch.setattr(b, "record_one", one); return tried


def test_a_clean_run_ends_with_0(recorder, monkeypatch):
    h, w, b = recorder; batch(b, w, monkeypatch, {})
    assert code(b, monkeypatch, "--no-obs", "--hands-off", "--new-build-ok", "A1", "A2") == 0


def test_drifts_end_with_a_code_and_a_text_for_hands_off(recorder, monkeypatch):
    h, w, b = recorder; tried = batch(b, w, monkeypatch, {"A1": b.Drifted("x"), "A2": b.Drifted("x")})
    assert code(b, monkeypatch, "--no-obs", "--hands-off", "--new-build-ok", "A1", "A2", "A3") == 1 and tried == ["A1", "A2"]
    text = b.LOG.read_text(encoding="utf-8")
    assert "starts a fresh game" in text and "--no-obs --hands-off" in text and "put it on CFN" not in text and "A1 A2 A3" in text and not w.running


def test_the_same_drifts_without_hands_off_read_as_before(recorder, monkeypatch):
    h, w, b = recorder; (h.batch / "status.json").write_text("{}"); batch(b, w, monkeypatch, {"A1": b.Drifted("x"), "A2": b.Drifted("x")})
    assert code(b, monkeypatch, "--no-obs", "A1", "A2", "A3") == 0
    text = b.LOG.read_text(encoding="utf-8"); assert "put it on CFN > Replays" in text and "--hands-off" not in text


def test_a_crash_of_the_game_ends_the_batch_at_once(recorder, monkeypatch):
    h, w, b = recorder
    def crash(): w.running = []; raise RuntimeError("timed out in phase playing")
    tried = batch(b, w, monkeypatch, {"A2": crash})
    assert code(b, monkeypatch, "--no-obs", "--hands-off", "--new-build-ok", "A1", "A2", "A3") == 1 and tried == ["A1", "A2"]
    text = b.LOG.read_text(encoding="utf-8"); assert "ended by itself" in text and "A2 A3" in text and h.state(OURS[0]) == "off"


def test_ctrl_c_in_a_batch_is_said_and_cleaned_up(recorder, monkeypatch):
    h, w, b = recorder; seen = []; monkeypatch.setattr(b, "sync_queue", lambda: seen.append(1))
    def stop(*a): raise KeyboardInterrupt
    monkeypatch.setattr(b, "record_all", stop)
    assert code(b, monkeypatch, "--no-obs", "--hands-off", "--new-build-ok", "A1") == 130 and not w.running and seen and "Ctrl+C" in b.LOG.read_text(encoding="utf-8")


@pytest.mark.parametrize("args", [("--mods", "off"), ("--mods", "status"), ("--restore",)])
def test_trouble_in_the_switches_says_how_things_are(recorder, monkeypatch, args):
    h, w, b = recorder; h.marker.write_text("{}") if args == ("--restore",) else None
    def bad(): raise subprocess.TimeoutExpired("tasklist", 30)
    w.games = bad
    text = code(b, monkeypatch, *args); assert "capture_replay.lua on" in text and "perhaps running" in text and ("--restore" in text or "Nothing is left" in text)


def test_a_move_that_fails_says_how_to_go_on(recorder, monkeypatch):
    h, w, b = recorder
    def bad(a, c): raise OSError(17, "another drive")
    with monkeypatch.context() as m:
        m.setattr(h.H.os, "rename", bad); text = code(b, m, "--mods", "off")
    assert "not finished" in text and "--restore" in text and h.marker.exists()
    go(b, monkeypatch, "--restore"); assert set(h.states().values()) == {"on"} and not h.marker.exists()
