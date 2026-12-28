"""T-193: batch_record.py's reading modes (fast by default with --no-obs) and capture_check.py. Synthetic captures only."""
import importlib, json, sys, threading, time
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent             # batch\\ is in tools\\, or beside it (the tools repo)
BATCH = next((p for p in (HERE.parent / "batch", HERE.parents[1] / "batch") if (p / "capture_check.py").exists()), None)
if BATCH is None: pytest.skip("the batch scripts aren't here", allow_module_level=True)


def player(t, side):
    return dict(action_id=500 + t // 40, action_frame=t % 40, hp=7391 - t // 50, drive=60000 - t, super=t, hitstun=0, blockstun=0,
                combo_count=0, combo_damage=0, posX=float(t % 90) + side, posY=0.0, input=t % 16)


def capture(battle=True):
    frames, hits, stats, projs, pos = [], [], [], [], []
    def add(r, fs, a, b):
        for t in range(a, b):
            i = len(frames) + 1
            frames.append(dict(i=i, round=r, round_timer=99 - t // 60, stage_timer=t, fight_st=fs, p1=player(t, 0), p2=player(t, 1)))
            if fs == 4 and t % 100 == 0:
                hits.append(dict(frame=i, round=r, stage_timer=t, attacker="p1", victim="p2", victim_hp=7391, attacker_action_id=9))
                stats.append(dict(frame=i, round=r, stage_timer=t, player="p1", changed={"jumps": t}))
                projs.append(dict(frame=i, slot=1, fields={"mActionId": t}))
            if fs == 4 and t % 100 < 10: pos.append([i, 1, float(t), 1.0, 5.0])
    add(0, 1, 1, 5); add(0, 2, 5, 265); add(0, 3, 0, 190); add(0, 4, 190, 700); add(0, 5, 700, 760)
    add(1, 1, 0, 2); add(1, 3, 0, 190); add(1, 4, 190, 500); add(1, 5, 500, 560)
    for f in frames:                                 # from the round's end on: nothing moves, the loser has no health
        if f["fight_st"] == 5:
            end = 700 if f["round"] == 0 else 500
            f["p1"].update(super=3 * end + 1, hp=7391); f["p2"].update(super=3 * end + 2, hp=0)
    info = dict(replay_id="TESTREPLAY", p1_name="WinnerName", p2_name="LoserName", p1_char="Alpha", p2_char="Beta",
                round_results=[dict(round=n, win_player=0, finish_type=1 if n < 3 else 0, sa_gauge_start=[[2101, 2102], [1501, 1502], [0, 0]][n - 1]) for n in range(1, 4)])
    if battle:
        info["capture"] = dict(version="4.1", mode="battle_frame", added_frames=100, read_errors=0, resimulated_late=0, round_lengths=[700, 500], check=dict(frames=900, unmatched=0, different=None))
    return dict(info=info, frames=frames, hits=hits, stats=stats, charge=None, projectiles=projs, projectile_pos=pos, move_names={})


@pytest.fixture
def mods(tmp_path, monkeypatch):
    data = tmp_path / "data"; (data / "sf6_batch").mkdir(parents=True)
    monkeypatch.setenv("REFRAMEWORK_DATA", str(data)); monkeypatch.setenv("SHOTOKAN_REPLAYS", str(tmp_path / "replays"))
    monkeypatch.syspath_prepend(str(BATCH))
    for n in ("batch_record", "capture_check"): sys.modules.pop(n, None)
    b = importlib.import_module("batch_record")
    b.LOG, b.NOT_FOUND_FILE, b.RETRY_FILE = tmp_path / "log.txt", tmp_path / "nf.txt", tmp_path / "ids_retry.txt"
    b.capture_check = importlib.import_module("capture_check")
    monkeypatch.setattr(b, "sync_queue", lambda: None)
    yield b, b.capture_check, data
    for n in ("batch_record", "capture_check"): sys.modules.pop(n, None)


# ---------------------------------------------------------------- capture_check
def test_check_accepts_a_whole_capture(mods):
    assert mods[1].check(capture()) == ([], [])


def test_check_notes_an_intro_of_another_length(mods):
    d = capture(); d["frames"] = [f for f in d["frames"] if not (f["fight_st"] == 2 and f["stage_timer"] > 200)]
    problems, notes = mods[1].check(d)
    assert not problems and "character intro" in notes[0]


def test_a_regular_capture_says_so_and_isnt_a_fast_one(mods):
    """since v4.0 a regular capture has info.capture too"""
    d = capture(); d["info"]["capture"] = dict(version="4.1", mode="regular", fast_forward=False, frames=len(d["frames"]))
    d["frames"] = [f for f in d["frames"] if not (f["fight_st"] == 2 and f["stage_timer"] > 200)]
    assert mods[1].check(d, want_battle_frames=False) == ([], [])
    assert "not read per battle frame" in mods[1].check(d)[0][0]


@pytest.mark.parametrize("change,word", [
    (lambda d: d["frames"].pop(600), "missing"),
    (lambda d: d["info"].pop("capture"), "not read per battle frame"),
    (lambda d: d["info"]["capture"].update(read_errors=2), "could not be read"),
    (lambda d: d["info"]["capture"]["check"].update(different={"action_id": 400}), "action_id"),
    (lambda d: d["info"]["capture"].update(round_lengths=[650, 500]), "round 1 doesn't end like the match (length)"),
    (lambda d: d.update(frames=[f for f in d["frames"] if f["round"] == 0]), "rounds"),
])
def test_check_refuses(mods, change, word):
    d = capture(); change(d)
    problems, _ = mods[1].check(d)
    assert any(word in p for p in problems)


# ---------------------------------------------------------------- capture_check: is it the match?
def ends_moved(d, r, side, **values):
    for f in d["frames"]:
        if f["round"] == r and f["fight_st"] == 5: f[side].update(values)


def regular():
    """a regular capture: no battle-frame counters, and the round's first ending frames weren't drawn"""
    d = capture(); d["info"]["capture"] = dict(version="4.1", mode="regular")
    d["frames"] = [f for f in d["frames"] if not (f["fight_st"] == 5 and f["stage_timer"] in (500, 501, 502, 700))]
    return d


MADE = pytest.mark.parametrize("make,battle", [(capture, True), (regular, False)])


@MADE
def test_the_match_itself_passes(mods, make, battle):
    assert mods[1].check(make(), want_battle_frames=battle) == ([], [])


@MADE
@pytest.mark.parametrize("change,where", [
    (lambda d: ends_moved(d, 1, "p2", super=1503), "round 2 doesn't end like the match (super gauges)"),
    (lambda d: d["info"]["round_results"][1].update(sa_gauge_start=[1502, 1501]), "round 2 doesn't end like the match (super gauges)"),
    (lambda d: ends_moved(d, 0, "p2", hp=1), "round 1 doesn't end like the match (health)"),        # the loser still stands
    (lambda d: ends_moved(d, 0, "p1", hp=0), "round 1 doesn't end like the match (health)"),        # both down
    (lambda d: d["info"]["round_results"][0].update(win_player=1), "round 1 doesn't end like the match (health)"),
])
def test_another_fight_is_refused(mods, make, battle, change, where):
    d = make(); change(d)
    problems, _ = mods[1].check(d, want_battle_frames=battle)
    assert problems == [where] and mods[1].drifted(problems)
    for word in ("Winner", "Loser", "win", "p1", "p2", "7391", "150"): assert word not in problems[0]


def test_frames_of_another_battle_in_front_arent_a_drift(mods):
    """a training session before the replay, in the same file (seen once in 4,232 captures)"""
    d = regular()
    junk = [dict(f, p1=dict(f["p1"], super=7), p2=dict(f["p2"], hp=5000)) for f in d["frames"] if f["round"] == 0 and f["fight_st"] in (4, 5)]
    d["frames"] = junk + d["frames"]
    problems, notes = mods[1].check(d, want_battle_frames=False)
    assert not problems and "round 1 ended 2 times" in notes[0]


@pytest.mark.parametrize("winner,loser,ok", [(5000, 4000, True), (4000, 5000, False), (4000, 4000, False), (4000, 0, True)])
def test_time_over_the_winner_has_more_health(mods, winner, loser, ok):
    d = capture(); d["info"]["round_results"][0]["finish_type"] = 3
    ends_moved(d, 0, "p1", hp=winner); ends_moved(d, 0, "p2", hp=loser)
    assert mods[1].check(d)[0] == ([] if ok else ["round 1 doesn't end like the match (health)"])


def test_time_over_length_is_only_a_note(mods):
    d = capture(); d["info"]["round_results"][0]["finish_type"] = 3; d["info"]["capture"]["round_lengths"] = [650, 500]
    problems, notes = mods[1].check(d)
    assert not problems and "(length)" in notes[0]
    ends_moved(d, 0, "p1", super=1)                                                                   # the gauges still count
    assert mods[1].check(d)[0] == ["round 1 doesn't end like the match (super gauges)"]


def test_a_playback_that_runs_out_of_time_is_refused(mods):
    """the match ended with a K.O.: v4.0 only noted the length here"""
    d = capture(); d["info"]["capture"]["round_lengths"] = [650, 500]; ends_moved(d, 0, "p2", hp=300)
    for f in d["frames"]:
        if f["round"] == 0 and f["fight_st"] == 5: f["round_timer"] = 0
    assert len(mods[1].check(d)[0]) == 2


@MADE
def test_finish_type_4_checks_only_the_gauges(mods, make, battle):
    d = make(); d["info"]["round_results"][0]["finish_type"] = 4; ends_moved(d, 0, "p1", hp=0)
    assert mods[1].check(d, want_battle_frames=battle) == ([], [])


@MADE
def test_an_older_script_without_the_gauges_is_a_note(mods, make, battle):
    d = make()
    for r in d["info"]["round_results"]: del r["sa_gauge_start"]
    problems, notes = mods[1].check(d, want_battle_frames=battle)
    assert not problems and len(notes) == 1 and "older than v4.1" in notes[0]
    ends_moved(d, 0, "p2", hp=1)                                                                      # the health check still works
    assert mods[1].drifted(mods[1].check(d, want_battle_frames=battle)[0])


# ---------------------------------------------------------------- batch_record: which mode
def fake_script(data, stop, version="4.1", hooks=True, frozen=False):
    """what capture_replay.lua does with the mode file"""
    def go():
        n = 0
        while not stop.is_set():
            try: m = json.loads((data / "capture_mode.json").read_text())
            except (OSError, ValueError): m = {}
            n += 0 if frozen else 1
            (data / "s.tmp").write_text(json.dumps(dict(version=version, mode=m.get("mode"), token=m.get("token"), hooks=dict(frame=hooks, loop=hooks), frames=n)))
            try: (data / "s.tmp").replace(data / "capture_status.json")
            except PermissionError: pass
            time.sleep(0.05)
    t = threading.Thread(target=go, daemon=True); t.start(); return t


@pytest.fixture
def script(mods):
    stop = threading.Event(); made = []
    def start(**kw): made.append(fake_script(mods[2], stop, **kw))
    yield start
    stop.set()
    for t in made: t.join()


@pytest.fixture
def runs(mods, monkeypatch):
    """batch_record.main() without a game: what run() was called with, and the mode file while it ran"""
    b, _, data = mods
    (data / "sf6_batch/status.json").write_text("{}")
    monkeypatch.setattr(b, "MODE_WAIT", 1); monkeypatch.setattr(b, "Obs", lambda: "obs")
    seen = []
    def run(ids, obs, a, mode=None):
        f = data / "capture_mode.json"
        seen.append(dict(ids=ids, obs=obs, fast=bool(mode), file=json.loads(f.read_text()) if f.exists() else None))
        if runs.error: raise runs.error()
    runs.error = None
    monkeypatch.setattr(b, "run", run)
    def go(*args):
        monkeypatch.setattr(sys, "argv", ["batch_record.py", *args]); b.main()
        return seen
    go.seen = seen
    go.fail = lambda e: setattr(runs, "error", e)
    return go


def mode_file(data):
    return json.loads((data / "capture_mode.json").read_text())


def test_no_obs_is_fast(mods, script, runs):
    script()
    (r,) = runs("--no-obs", "TESTREPLAY")
    assert r["fast"] and r["obs"] is None and 200 < r["file"]["until"] - time.time() <= 300
    assert {k: r["file"][k] for k in ("mode", "fast_forward", "max_per_draw", "intro", "round_call", "short_tail")} == \
        dict(mode="battle_frame", fast_forward=True, max_per_draw=15, intro=True, round_call=True, short_tail=True)
    assert "after_ko" not in r["file"] and mode_file(mods[2]) == {"mode": "regular"}


def test_round_endings_are_fast_unless_switched_off(mods, script, runs):
    """T-207"""
    script(version="4.2")
    a = runs("--no-obs", "TESTREPLAY")[-1]["file"]
    assert (a["wait_pace"], a["ko_tail"], a["short_tail"]) == (3, True, True)
    assert runs("--no-obs", "--wait-pace", "2.5", "TESTREPLAY")[-1]["file"]["wait_pace"] == 2.5
    b = runs("--no-obs", "--normal-round-ends", "TESTREPLAY")[-1]["file"]
    assert (b["wait_pace"], b["ko_tail"], b["short_tail"]) == (1, False, True) and mods[0].FAST["wait_pace"] == 3


def test_an_older_script_plays_round_endings_at_normal_speed_and_says_so(mods, script, runs):
    script(version="4.1")
    assert runs("--no-obs", "TESTREPLAY")[-1]["fast"]
    assert "need capture_replay.lua v4.2" in mods[0].LOG.read_text(encoding="utf-8")


PARTS = {"super-live": "super_live", "last-ko": "last_ko_tail", "after-match": "after_match"}


def test_the_parts_of_v43_can_be_left_out_one_by_one(mods, script, runs):
    """T-227: a difference between two captures can be traced to one of them"""
    script(version="4.3"); log = lambda: mods[0].LOG.read_text(encoding="utf-8").splitlines()
    a = runs("--no-obs", "TESTREPLAY")[-1]["file"]
    assert all(a[k] is True for k in PARTS.values()) and any("also fast: super-live, last-ko, after-match" in x for x in log())
    for name, key in PARTS.items():
        f = runs("--no-obs", "--without", name, "TESTREPLAY")[-1]["file"]
        assert {k: f[k] for k in PARTS.values()} == {k: k != key for k in PARTS.values()} and any(f"{name} switched off" in x for x in log())
    f = runs("--no-obs", "--without", "super-live,last-ko", "--without", "after-match", "TESTREPLAY")[-1]["file"]
    assert not any(f[k] for k in PARTS.values()) and any("also fast: nothing more" in x for x in log())
    f = runs("--no-obs", "--normal-round-ends", "TESTREPLAY")[-1]["file"]
    assert (f["last_ko_tail"], f["super_live"], f["after_match"]) == (False, True, True) and all(mods[0].FAST[k] is True for k in PARTS.values())


def test_v42_records_as_before_and_gets_no_new_switches(mods, script, runs):
    script(version="4.2")
    f = runs("--no-obs", "TESTREPLAY")[-1]; text = mods[0].LOG.read_text(encoding="utf-8")
    assert f["fast"] and not set(PARTS.values()) & set(f["file"]) and (f["file"]["wait_pace"], f["file"]["ko_tail"]) == (3, True)
    assert text.count("need capture_replay.lua v4.3") == 1 and "also fast" not in text


@pytest.mark.parametrize("args", [["--without", "last-ko"], ["--no-obs", "--normal-speed", "--without", "super-live"], ["--no-obs", "--without", "nonsense"]])
def test_without_is_refused_where_it_does_nothing(mods, script, runs, args):
    with pytest.raises(SystemExit) as e: runs(*args, "TESTREPLAY")
    assert e.value.code and not runs.seen


@pytest.mark.parametrize("args", [["--wait-pace", "2"], ["--no-obs", "--normal-speed", "--wait-pace", "2"], ["--no-obs", "--wait-pace", "20"],
                                  ["--no-obs", "--speed", "2", "--normal-round-ends"], ["--no-obs", "--wait-pace", "2", "--normal-round-ends"], ["--no-obs", "--wait-pace", "0"]])
def test_round_ending_options_outside_fast_mode_are_refused(mods, script, runs, args):
    with pytest.raises(SystemExit) as e: runs(*args, "TESTREPLAY")
    assert e.value.code == 2 and not runs.seen


@pytest.mark.parametrize("pace, wait, noted", [(None, 301, False), (None, 303, True), (None, 372, True), (2, 303, False), (2, 372, False), (15, 373, False), (2, 394, False), (3, 432, False), (3, 500, True), (2, 280, True)])
def test_the_wait_after_a_round_may_be_longer_when_it_was_played_fast(mods, pace, wait, noted):
    d = capture(); at = next(n for n, f in enumerate(d["frames"]) if f["round"] == 1)
    d["frames"][at:at] = [dict(d["frames"][at - 1], fight_st=6, stage_timer=760 + n) for n in range(wait)]
    for n, f in enumerate(d["frames"], 1): f["i"] = n
    if pace: d["info"]["capture"]["wait_pace"] = pace
    problems, notes = mods[1].check(d)
    assert not problems and any("wait after the round" in n for n in notes) == noted


@pytest.mark.parametrize("args", [[], ["--no-obs", "--normal-speed"], ["--no-obs", "--speed", "2"], ["--normal-speed"]])
def test_obs_normal_speed_and_playback_speed_are_regular(mods, script, runs, args):
    script()
    (r,) = runs(*args, "TESTREPLAY")
    assert not r["fast"] and r["file"] is None and (r["obs"] == "obs") == ("--no-obs" not in args)


@pytest.mark.parametrize("error", [KeyboardInterrupt, RuntimeError, SystemExit])
def test_the_mode_is_put_back_whatever_ends_the_run(mods, script, runs, error):
    script(); runs.fail(error)
    with pytest.raises(error): runs("--no-obs", "TESTREPLAY")
    assert len(runs.seen) == 1 and mode_file(mods[2]) == {"mode": "regular"}


@pytest.mark.parametrize("kind,word", [(None, "older than v3.9"), (dict(version="3.8"), "v3.8"), (dict(hooks=False), "methods")])
def test_a_script_that_cant_do_it_records_regular(mods, script, runs, kind, word):
    """an older capture_replay.lua (v3.7 never answers), or a game version without the methods: say so, record, no error"""
    if kind: script(**kind)
    (r,) = runs("--no-obs", "TESTREPLAY")
    assert not r["fast"] and r["file"] == {"mode": "regular"}
    assert word in mods[0].LOG.read_text(encoding="utf-8") and "normal speed" in mods[0].LOG.read_text(encoding="utf-8")


def test_batch_record_alone_records_regular(mods, script, runs, monkeypatch):
    """only batch_record.py was copied: capture_check.py is missing"""
    script(); monkeypatch.setitem(sys.modules, "capture_check", None)
    (r,) = runs("--no-obs", "TESTREPLAY")
    assert not r["fast"] and "capture_check.py is missing" in mods[0].LOG.read_text(encoding="utf-8")


def test_a_regular_run_clears_a_leftover_mode(mods, monkeypatch):
    b, _, data = mods
    (data / "capture_mode.json").write_text(json.dumps({"mode": "battle_frame", "until": time.time() + 200}))
    monkeypatch.setattr(b.time, "sleep", lambda s: None)
    b.leftover_mode()
    assert json.loads((data / "capture_mode.json").read_text())["mode"] == "regular"


def test_frozen_game_is_noticed(mods, script, monkeypatch):
    b = mods[0]; monkeypatch.setattr(b, "STALL_TIMEOUT", 0.3)
    script(frozen=True); time.sleep(0.2)
    w = b.StallWatch()
    with pytest.raises(b.Stalled):
        for _ in range(20): w(); time.sleep(0.1)


@pytest.mark.parametrize("good", [True, False])
def test_capture_is_checked_before_it_is_filed(mods, monkeypatch, good):
    b, _, data = mods
    src = data / "TESTREPLAY.json"; src.write_text("{}")           # an old file, e.g. from another tool
    def wait_for(pred, timeout, what, **kw):
        if what == "the match to end":
            assert not src.exists()                                   # the old one is out of the way
            d = capture()
            if not good: d["frames"].pop(600)
            src.write_text(json.dumps(d))
    monkeypatch.setattr(b, "wait_for", wait_for)
    go = lambda: b.record_one("TESTREPLAY", None, b.FAST)
    if good:
        assert go() == "ok"
        sc = json.loads((b.REPLAYS / "TESTREPLAY.meta.json").read_text())
        assert (sc["capture_mode"], sc["capture_version"]) == ("fast", "4.1") and "playback_speed" not in sc
    else:
        with pytest.raises(RuntimeError, match="capture refused"): go()
        assert not (b.REPLAYS / "TESTREPLAY.json").exists() and len(list((data / "capture_rejected").iterdir())) == 2


# ---------------------------------------------------------------- batch_record: a playback that drifted
@pytest.fixture
def batch(mods, monkeypatch, tmp_path):
    """run() with a made-up game: go(ids, drift={IDs whose playback is another fight}, obs=...)"""
    b, _, data = mods
    now = {}
    monkeypatch.setattr(b.time, "sleep", lambda s: None)
    monkeypatch.setattr(b, "game_pid", lambda: go.pid)
    monkeypatch.setattr(b, "command", lambda action, rid=None: now.update(rid=rid) or 1)

    class Obs:
        def start(self): pass
        def stop(self):
            p = tmp_path / "obs" / f"{len(go.played)}.mp4"; p.parent.mkdir(exist_ok=True); p.write_text("video"); return str(p)

    def wait_for(pred, timeout, what, **kw):
        if what != "the match to end": return
        rid = now["rid"]; go.played.append(rid); d = go.make()
        if rid in go.drift: ends_moved(d, 1, "p2", super=1)
        (data / f"{rid}.json").write_text(json.dumps(d))
    monkeypatch.setattr(b, "wait_for", wait_for)

    def go(ids, drift=(), obs=True, mode=None):
        go.drift, go.played = set(drift), []
        go.make = capture if mode else regular
        b.run(list(ids), Obs() if obs else None, type("A", (), dict(retries=1)), mode)
        return go.played
    go.pid = 100
    return go


def names(folder):
    return sorted(p.name.rsplit(".", 2)[0] + p.suffix for p in folder.iterdir()) if folder.exists() else []


def test_a_drifted_replay_and_its_video_are_set_aside(mods, batch):
    b, _, data = mods; b.LINES["B2"] = "B2  # 2026-01-02 03:04 ranked: One (Alpha) vs Two (Beta)"
    assert batch(["A1", "B2", "C3"], drift={"B2"}) == ["A1", "B2", "C3"]                 # not tried twice, and the others go on
    assert names(data / "capture_rejected") == ["B2.drifted.json"] and names(b.REPLAYS / "rejected") == ["B2.drifted.mp4"]
    assert sorted(p.name for p in b.REPLAYS.iterdir() if p.is_file()) == ["A1.json", "A1.meta.json", "A1.mp4", "C3.json", "C3.meta.json", "C3.mp4"]
    assert b.RETRY_FILE.read_text().splitlines() == [b.LINES["B2"]]
    text = b.LOG.read_text(encoding="utf-8")
    assert "B2: DRIFTED" in text and "FAILED" not in text and "replay 3 of this game session" in text


def test_a_fast_capture_that_drifted(mods, batch):
    batch(["A1", "B2"], drift={"B2"}, obs=False, mode=mods[0].FAST)
    assert names(mods[2] / "capture_rejected") == ["B2.drifted.json"] and "--file ids_retry.txt --no-obs" in mods[0].LOG.read_text(encoding="utf-8")


@pytest.mark.parametrize("drift,played", [("BC", "ABC"), ("BDF", "ABCDEF"), ("BD", "ABCDEFG")])
def test_the_batch_stops_when_the_game_needs_a_restart(mods, batch, drift, played):
    """two in a row, or three in a run"""
    assert batch("ABCDEFG", drift=drift) == list(played)
    text = mods[0].LOG.read_text(encoding="utf-8")
    assert "restart the game" in text.lower() and ("STOPPED" in text) == (played != "ABCDEFG")


def test_only_a_restarted_game_plays_it_again(mods, batch):
    b = mods[0]
    batch(["A1", "B2"], drift={"B2"})
    assert batch(["A1", "B2"]) == [] and "not played again before SF6 is restarted" in b.LOG.read_text(encoding="utf-8")
    assert "2 already played in this game session" in b.LOG.read_text(encoding="utf-8")
    batch.pid = 200
    assert batch(["B2"]) == ["B2"] and (b.REPLAYS / "B2.json").exists() and b.RETRY_FILE.read_text() == ""      # off the list
    assert json.loads(b.SESSION_FILE.read_text()) == dict(pid=200, played=1, drifted=[])


def boom(*a, **k): raise OSError("disk full")


def test_a_drift_counts_even_when_its_video_cant_be_moved(mods, batch, monkeypatch):
    b, _, data = mods; monkeypatch.setattr(b, "set_video_aside", boom)
    assert batch(["A1", "B2", "C3"], drift={"B2"}) == ["A1", "B2", "C3"]                 # not played twice in this session
    text = b.LOG.read_text(encoding="utf-8")
    assert "B2: DRIFTED" in text and "NOT moved" in text and "FAILED" not in text and b.RETRY_FILE.read_text().split() == ["B2"]


def test_a_capture_that_cant_be_checked_is_refused(mods, batch, monkeypatch):
    b, check, data = mods; monkeypatch.setattr(check, "load", boom)
    batch(["B2"])
    assert not (b.REPLAYS / "B2.json").exists() and "could not be checked" in b.LOG.read_text(encoding="utf-8")
    assert "B2.refused.json" in names(data / "capture_rejected") and names(b.REPLAYS / "rejected")


def test_the_retry_list_never_loses_an_id(mods, monkeypatch):
    b = mods[0]; b.retry_later("B2")
    monkeypatch.setattr(b.os, "replace", boom); b.retry_later("C3"); b.retry_done("B2")
    assert b.RETRY_FILE.read_text().split() == ["B2"] and "C3: NOT added" in b.LOG.read_text(encoding="utf-8")
    monkeypatch.undo()


def test_a_retry_list_in_another_encoding_is_left_alone(mods):
    b = mods[0]; b.RETRY_FILE.write_text("B2  # I\u00f1aki", encoding="utf-16"); before = b.RETRY_FILE.read_bytes()
    b.retry_later("C3"); b.retry_done("B2")
    assert b.RETRY_FILE.read_bytes() == before


def test_an_id_stays_on_the_list_until_it_is_captured(mods, batch, monkeypatch):
    b = mods[0]; b.retry_later("B2"); monkeypatch.setattr(b, "record_one", lambda *a, **k: "ok")     # "ok" without a capture
    batch(["B2"])
    assert b.RETRY_FILE.read_text().split() == ["B2"]


def test_a_failed_look_for_the_game_keeps_the_session(mods, batch, monkeypatch):
    b = mods[0]; batch(["A1", "B2"], drift={"B2"})
    monkeypatch.setattr(b, "game_pid", lambda: None)
    assert batch(["B2"]) == [] and json.loads(b.SESSION_FILE.read_text())["drifted"] == ["B2"]


def test_a_later_run_takes_the_retry_list(mods, script, runs):
    b = mods[0]; script()
    b.LINES["B2"] = "B2  # 2026-01-02 03:04 ranked: One (Alpha) vs Two (Beta)"
    b.retry_later("B2"); b.retry_later("C3"); b.retry_later("B2")
    (r,) = runs("--no-obs", "--file", str(b.RETRY_FILE))
    assert r["ids"] == ["B2", "C3"] and b.SIDE["B2"] == ("2026-01-02 03:04", "ranked", None)


def test_without_capture_check_a_regular_run_still_files(mods, batch, monkeypatch):
    monkeypatch.setattr(mods[0], "capture_check", None)
    batch(["B2"], drift={"B2"})
    assert (mods[0].REPLAYS / "B2.json").exists()


def test_regular_capture_is_filed_as_before(mods, monkeypatch):
    b, _, data = mods
    old = capture(battle=False)                                                     # from an older script: no info.capture, no gauges
    for r in old["info"]["round_results"]: del r["sa_gauge_start"]
    (data / "TESTREPLAY.json").write_text(json.dumps(old))
    monkeypatch.setattr(b, "wait_for", lambda *a, **k: None)
    assert b.record_one("TESTREPLAY", None) == "ok"
    sc = json.loads((b.REPLAYS / "TESTREPLAY.meta.json").read_text())
    assert (sc["capture_mode"], sc["playback_speed"]) == ("regular", 1) and "capture_version" not in sc
