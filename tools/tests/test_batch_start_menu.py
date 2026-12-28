"""T-207: batch_record.py --start menu, which only looks for an optional local add-on. The add-on here is a made-up one; without it everything is as
before. Nothing here starts a program or touches a real game."""
import importlib, json, os, sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent             # batch\\ is in tools\\, or beside it (the tools repo)
BATCH = next((p for p in (HERE.parent / "batch", HERE.parents[1] / "batch") if (p / "hands_off.py").exists()), None)
if BATCH is None: pytest.skip("the batch scripts aren't here", allow_module_level=True)
A, B, C = "TESTAAAA1", "TESTBBBB2", "TESTCCCC3"
ADDON = '''
import json
class Route:
    ready, scripts = ("app.UIFlowModeSelectHit.Param",), ("extra.lua",)
    def __init__(self, rec): self.rec, self.did, self.seq, self.bad, self.wrong = rec, [], 0, (), []
    def check(self): return None
    def before_start(self): self.did.append("before")
    def prepare(self, ids): self.did.append(("prepare", list(ids)))
    def start(self, rid):
        if rid in getattr(self, "stuck", ()): self.seq += 1; self.phases = ["error"]; return self.seq
        if rid in self.bad: raise self.rec.NotReady("no file")
        self.seq += 1; self.phases = ["playing"]; self.did.append(("start", rid)); (self.rec.DATA / f"{rid}.json").write_text(json.dumps(dict(info={}))); return self.seq
    def started(self): self.did.append("started")
    def status(self): return dict(seq=self.seq, phase=self.phases.pop(0) if self.phases else "done")
    phases = []
    def finish(self, rid, src): self.did.append(("finish", rid)); src.write_text(json.dumps(dict(info=dict(names="here")))); return self.wrong
    def idle(self): self.did.append("idle")
    def close(self): self.did.append("close")
'''


@pytest.fixture
def b(tmp_path, monkeypatch):
    data = tmp_path / "game/reframework/data"; (data / "sf6_batch").mkdir(parents=True); (tmp_path / "home").mkdir()
    for k, v in dict(REFRAMEWORK_DATA=data, SHOTOKAN_REPLAYS=tmp_path / "replays", SHOTOKAN_HOME=tmp_path / "home").items(): monkeypatch.setenv(k, str(v))
    monkeypatch.syspath_prepend(str(BATCH))
    for n in ("batch_record", "hands_off", "capture_check"): sys.modules.pop(n, None)
    b = importlib.import_module("batch_record")
    b.LOG, b.NOT_FOUND_FILE, b.RETRY_FILE = tmp_path / "log.txt", tmp_path / "nf.txt", tmp_path / "ids_retry.txt"
    for n, f in dict(sync_queue=lambda: None, check_scripts=lambda: None, game_pid=lambda: 7, load_check=lambda: False).items(): monkeypatch.setattr(b, n, f)
    monkeypatch.setattr(b.time, "sleep", lambda s: None); monkeypatch.setattr(b, "START_TIMEOUT", 5)
    b.home, b.game = tmp_path / "home", tmp_path / "game"
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["batch_record.py", "--no-obs", "--normal-speed", *args]); b.main()
    b.run_main = run
    yield b
    for n in ("batch_record", "hands_off", "capture_check"): sys.modules.pop(n, None)


def add(b, code=ADDON, keep=True):
    d = b.home / b.ADDON; d.mkdir(parents=True); (d / "menu_start.py").write_text(code); (d / "extra.lua").write_text("--")
    if keep:                                       # the Route of the run, to look at it afterwards
        real = b.load_route
        def load(): b.route = getattr(b, "route", None) or real(); return b.route
        b.load_route = load; b.ROUTE = None; b.load_route()


def test_without_the_add_on_it_says_so_and_plays_nothing(b):
    with pytest.raises(SystemExit, match="needs the optional add-on"): b.run_main("--start", "menu", A)
    assert not (b.BATCH / "command.json").exists()


def test_parts_of_the_add_on_can_be_left_out_too(b):
    """T-227: --without takes the names the add-on has"""
    add(b); b.route.switches, b.route.off = ("quick-one",), []; b.route.switch_off = b.route.off.extend
    b.run_main("--start", "menu", "--without", "quick-one", A); assert b.route.off == ["quick-one"]
    with pytest.raises(SystemExit, match="quick-one, not quick-two"): b.run_main("--start", "menu", "--without", "quick-two", B)
    del b.route.switches                                      # an older add-on has none
    with pytest.raises(SystemExit, match="not quick-one"): b.run_main("--start", "menu", "--without", "quick-one", B)
    assert ("start", B) not in b.route.did


def test_the_search_stays_the_default_and_the_add_on_isnt_even_loaded(b, monkeypatch):
    add(b, "raise RuntimeError('loaded')", keep=False); played = []
    monkeypatch.setattr(b, "record_one", lambda rid, *a: played.append(rid) or "ok"); b.run_main(A)
    assert played == [A] and b.ROUTE is None


def test_the_add_on_starts_and_fills_in_before_the_capture_is_filed(b):
    add(b); b.run_main("--start", "menu", A, B); r = b.route
    assert r.did == [("prepare", [A, B]), ("start", A), "started", ("finish", A), ("start", B), "started", ("finish", B), "idle", "close"]
    assert json.loads((b.REPLAYS / f"{B}.json").read_text())["info"] == dict(names="here")
    assert json.loads((b.BATCH / "command.json").read_text())["action"] == "idle"               # the search script never gets a "play"


def test_one_that_isnt_ready_goes_to_the_retry_list_once_and_isnt_a_failure(b):
    add(b); b.route.bad = (A,); b.run_main("--start", "menu", A, B); log = b.LOG.read_text()
    assert b.RETRY_FILE.read_text().split() == [A] and log.count("NOT PLAYED") == 1 and "FAILED" not in log and b.captured(B)


def test_a_replay_the_game_doesnt_start_isnt_a_failure_and_three_in_a_row_stop(b):
    add(b); b.route.stuck = (A, B, C); D = "TESTDDDD4"; b.run_main("--start", "menu", A, B, C, D); log = b.LOG.read_text()
    assert "FAILED" not in log and log.count("NOT PLAYED") == 6 and "STOPPED: 3 IDs in a row could not be started from the main menu" in log
    assert b.RETRY_FILE.read_text().split() == [A, B, C] and not b.captured(D)


def test_two_that_dont_start_with_a_good_one_between_go_on(b):
    add(b); b.route.stuck = (A, C); b.run_main("--start", "menu", A, B, C); assert b.captured(B) and "STOPPED" not in b.LOG.read_text()


def test_with_obs_a_capture_without_its_video_is_got_ready_and_recorded(b, monkeypatch):
    add(b); b.REPLAYS.mkdir(); [(b.REPLAYS / f"{i}.json").write_text("{}") for i in (A, B)]; (b.REPLAYS / f"{B}.mp4").write_text("v")
    class Obs:
        def start(self): pass
        def stop(self): p = b.home / "out.mp4"; p.write_text("v"); return p
    monkeypatch.setattr(b, "Obs", Obs); monkeypatch.setattr(sys, "argv", ["batch_record.py", "--start", "menu", A, B]); b.main()
    assert b.route.did[0] == ("prepare", [A]) and (b.REPLAYS / f"{A}.mp4").exists() and "FAILED" not in b.LOG.read_text()


def test_the_add_on_is_asked_once_whether_it_works(b):
    add(b); said = ["first", None]; b.route.check = lambda: said.pop(0)
    with pytest.raises(SystemExit, match="first"): b.run_main("--start", "menu", A)


def test_what_before_start_returns_is_called_while_sf6_starts(b, monkeypatch):
    H = importlib.import_module("hands_off"); scripts(b); calls = []
    class Never(Closed):
        t = 0.0
        def clock(self): return self.t
        def sleep(self, s): self.t += s
        def start(self): pass
    h = H.HandsOff(b.DATA, lambda t: None, Never(), before_start=lambda: lambda: calls.append(1)); monkeypatch.setattr(h, "build", lambda: "1")
    h.begin("test")
    with pytest.raises(H.Refused, match="didn't come up"): h.start_game("1")
    assert len(calls) > 5


def test_what_the_add_on_finds_wrong_refuses_the_capture(b):
    add(b); b.route.wrong = ["other characters"]; b.run_main("--start", "menu", "--retries", "0", A)
    assert not b.captured(A) and len(list(b.REJECTED.glob(f"{A}.refused.*"))) == 1 and "capture refused (other characters)" in b.LOG.read_text()


def test_an_older_capture_of_the_replay_isnt_taken_for_the_new_one(b):
    add(b); (b.DATA / f"{A}.json").write_text("old"); b.run_main("--start", "menu", A)
    assert [p.read_text() for p in b.REJECTED.glob(f"{A}.old.*")] == ["old"]


@pytest.mark.parametrize("args", [("--speed", "2")])
def test_what_doesnt_go_together(b, args):
    with pytest.raises(SystemExit): b.run_main("--start", "menu", *args, A)


# ---------------------------------------------------------------- once more after a drift, only with the add-on
@pytest.mark.parametrize("route,trouble,rounds", [(True, [], [[A, B, C], [B, C]]), (False, [], [[A, B, C]]), (True, ["left open"], [[A, B, C]])])
def test_a_drift_starts_the_game_once_more_for_the_rest(b, monkeypatch, route, trouble, rounds):
    seen = []; b.ROUTE = object() if route else None
    def once(ids, obs, a):
        seen.append(list(ids)); b.HANDS_TROUBLE[:] = trouble
        if len(seen) > 1: b.LEFT.clear(); return 0
        b.LEFT[:], b.DRIFTS[:], b.UNTRIED[:] = [A, B, C], [B], [C]; return 1             # A failed for another reason
    monkeypatch.setattr(b, "hands_off_once", once)
    assert b.hands_off_run([A, B, C], None, None) == 1 and seen == rounds


# ---------------------------------------------------------------- the add-on's scripts are switched with ours
def scripts(b, *names):
    auto = b.game / "reframework/autorun"; auto.mkdir()
    for n in ("capture_replay.lua", "batch_replays.lua") + names: (auto / n).write_text(n)
    (b.game / "dinput8.dll").write_text("d"); (b.game / "StreetFighter6.exe").write_text("e"); return auto


class Closed:
    def games(self): return []
    def sleep(self, s): pass
    def clock(self): return 0.0


def test_scripts_of_the_add_on_go_off_and_on_with_ours(b):
    add(b); auto = scripts(b, "extra.lua", "theirs.lua"); H = importlib.import_module("hands_off")
    assert b.addon_scripts() == ("extra.lua",); h = H.HandsOff(b.DATA, lambda t: None, Closed(), extra=b.addon_scripts())
    h.by_hand("off"); assert [p.name for p in auto.iterdir()] == ["theirs.lua"]
    h.by_hand("on"); assert len(list(auto.iterdir())) == 4


def test_scripts_that_arent_in_the_game_are_only_missed_when_the_run_needs_them(b):
    add(b); scripts(b); assert b.addon_scripts() == (); b.ROUTE = object(); assert b.addon_scripts() == ("extra.lua",)


def test_restore_knows_the_add_ons_scripts_from_the_marker(b):
    """the add-on's folder may be gone by then"""
    auto = scripts(b, "extra.lua"); H = importlib.import_module("hands_off"); new = lambda **k: H.HandsOff(b.DATA, lambda t: None, Closed(), **k)
    h = new(extra=("extra.lua",)); h.begin("test"); h.switch_off("scripts"); assert not auto.exists() or not list(auto.iterdir())
    new().restore(); assert sorted(p.name for p in auto.iterdir()) == ["batch_replays.lua", "capture_replay.lua", "extra.lua"] and not h.marker.exists()
