"""capture_replay.lua run in a real Lua 5.4 against a made-up game (fixtures/fake_sf6_lua.txt): its two reading modes and the
projectile slots. T-193 / T-197. Needs `lupa` (a Lua interpreter for Python) and the script; skipped without them.
SHOTOKAN_CAPTURE_LUA / SHOTOKAN_CAPTURE_LUA_OLD: another copy of the script, and a v3.7 one to compare with."""
import os
from pathlib import Path

import pytest

lupa = pytest.importorskip("lupa.lua54")
HERE = Path(__file__).resolve().parent
# next to the tools (a coaching folder), or in the mods folder beside tools (the plugin)
PLACES = [Path(os.getenv("SHOTOKAN_CAPTURE_LUA") or HERE.parent / "capture_replay.lua"), HERE.parents[1] / "mods/autorun/capture_replay.lua"]
NEW = next((p for p in PLACES if p.exists()), None)
if NEW is None: pytest.skip("capture_replay.lua isn't here", allow_module_level=True)
OLD = Path(os.getenv("SHOTOKAN_CAPTURE_LUA_OLD") or "no-old-script")
FAKE = (HERE / "fixtures/fake_sf6_lua.txt").read_text(encoding="utf-8")
ROUNDS = [{"len": 1500, "finish": 1}, {"len": 1300, "finish": 1}]
BATTLE = {"mode": "battle_frame"}
FAST = {"mode": "battle_frame", "fast_forward": True}


def to_py(v):
    if lupa.lua_type(v) == "table":
        keys = list(v.keys())
        if keys and all(isinstance(k, int) for k in keys) and sorted(keys) == list(range(1, len(keys) + 1)):
            return [to_py(v[k]) for k in range(1, len(keys) + 1)]
        return {k: to_py(x) for k, x in v.items()}
    return v


def play(script=NEW, **opts):
    L = lupa.LuaRuntime()
    L.execute(FAKE)
    conv = lambda x: L.table_from({k: conv(v) for k, v in x.items()}) if isinstance(x, dict) else \
        L.table_from([conv(v) for v in x]) if isinstance(x, list) else x
    opts.setdefault("rounds", ROUNDS)
    r = to_py(L.globals().FAKE.run(script.read_text(encoding="utf-8"), conv(opts)))
    r["cap"] = r["files"].get("TESTREPLAY.json")
    return r


def body(cap):
    """the capture without info.capture"""
    return dict(cap, info={k: v for k, v in cap["info"].items() if k != "capture"})


def v37(cap):
    """... and without the match's super gauges (v4.1)"""
    cap = body(cap); cap["info"]["round_results"] = [{k: v for k, v in r.items() if k != "sa_gauge_start"} for r in cap["info"]["round_results"]]
    return cap


def fight(cap):
    return [(f["round"], f["stage_timer"]) for f in cap["frames"] if f["fight_st"] == 4]


ALL_FIGHT = [(r, t) for r, x in enumerate(ROUNDS) for t in range(190, x["len"])]


@pytest.mark.skipif(not OLD.exists(), reason="the v3.7 script isn't here")
@pytest.mark.parametrize("per_draw", [[1], [1, 0], [1, 1, 2, 0, 3]])
def test_regular_mode_is_v37(per_draw):
    for config in (None, {"mode": "regular"}, {"mode": "battle_frame", "until": 5}):       # no file, regular, a lease that ran out
        new = play(per_draw=per_draw, config=config)
        assert v37(new["cap"]) == play(OLD, per_draw=per_draw)["cap"]
        assert not new["hooked"]                    # regular mode installs no hook


def test_battle_frames_equal_the_regular_read():
    r = play(config=BATTLE)
    assert body(r["cap"]) == body(play()["cap"])     # one battle frame per drawn frame: nothing may differ
    c = r["cap"]["info"]["capture"]
    assert (c["missing_frames"], c["read_errors"], c["resimulated"], c["added_frames"]) == (0, 0, 0, 0)
    assert c["check"]["frames"] > 2000 and c["flow_changes"] == 7       # every change of the match's flow was caught


def test_the_round_ends_on_the_same_frame_as_in_a_regular_capture():
    """the flow sets fight_st 5 after UpdateFrameEnd: v3.8 saw it one battle frame late (T-193, in game 2026-12-23)"""
    first5 = lambda cap: [min(f["stage_timer"] for f in cap["frames"] if f["round"] == r and f["fight_st"] == 5) for r in (0, 1)]
    for config in (None, BATTLE, FAST, dict(FAST, short_tail=True, intro=True, round_call=True)):
        assert first5(play(config=config)["cap"]) == [1500, 1300]


@pytest.mark.parametrize("per_draw", [[1, 3, 0, 2, 1], [2], [3, 0], [5]])
def test_battle_frames_dont_depend_on_the_drawn_frames(per_draw):
    want = body(play(config=BATTLE)["cap"])
    lumpy = play(config=BATTLE, per_draw=per_draw)
    assert body(lumpy["cap"]) == want
    assert len(play(per_draw=[1, 3, 0, 2, 1])["cap"]["frames"]) < len(want["frames"])      # the regular read loses some


@pytest.mark.parametrize("extra", [{}, {"max_per_draw": 4}, {"round_call": True}, {"short_tail": True}])
def test_fast_forward_same_capture_fewer_drawn_frames(extra):
    slow, fast = play(config=BATTLE), play(config=dict(FAST, **extra))
    assert body(fast["cap"]) == body(slow["cap"])
    assert fast["drawn"] < slow["drawn"] * (0.65 if extra.get("max_per_draw") != 4 else 0.75)
    assert fast["max_in_draw"] <= extra.get("max_per_draw", 15)
    assert fast["cap"]["info"]["capture"]["round_lengths"] == [x["len"] for x in ROUNDS]
    assert "fast_stopped" not in fast["cap"]["info"]["capture"]


def test_cap_never_above_15():
    assert play(config=dict(FAST, max_per_draw=300))["max_in_draw"] == 15


@pytest.mark.parametrize("finish,margin", [(1, 45), (6, 600), (7, 600)])
def test_normal_speed_before_the_end_of_a_round(finish, margin):
    seen = []
    play(rounds=[{"len": 1500, "finish": finish}], config=FAST, probe=lambda st, done: seen.append((st["fs"], st["timer"], done)) if done > 1 else None)
    assert {fs for fs, _, _ in seen} == {4}                              # never in the intro, the round call or after the K.O.
    assert max(t for _, t, _ in seen) <= 1500 - margin and max(t for _, t, _ in seen) >= 1500 - margin - 15


def test_never_outside_a_replay():
    r = play(is_replay=False, config=FAST, per_draw=[1])
    assert r["max_in_draw"] == 1
    assert body(r["cap"]) == body(play(is_replay=False)["cap"]) and r["cap"]["info"]["capture"]["mode"] == "regular"


@pytest.mark.parametrize("opts", [{"missing_method": "app.BattleRollback"}, {"bad_input": True}, {"read_error_at": 700}])
def test_failures_play_at_normal_speed(opts):
    r = play(config=FAST, **opts)
    c = r["cap"]["info"]["capture"]
    assert c["fast_stopped"]
    if "read_error_at" in opts:
        assert c["read_errors"] >= 1 and c["battle_frames"] - c["added_frames"] > 1500
    else:
        assert r["max_in_draw"] == 1 and fight(r["cap"]) == ALL_FIGHT


def test_no_frame_hook_falls_back_to_drawn_frames():
    r = play(config=FAST, missing_method="app.BattleFlow")
    assert r["max_in_draw"] == 1 and body(r["cap"]) == body(play()["cap"])
    assert r["status"][-1]["hooks"]["frame"] is False


def test_simulated_again_frames_are_replaced():
    r = play(config=BATTLE, rollback_at=900)
    assert body(r["cap"]) == body(play(config=BATTLE)["cap"])
    assert r["cap"]["info"]["capture"]["resimulated"] >= 1 and r["cap"]["info"]["capture"]["resimulated_late"] == 0


def test_waiting_before_a_round_makes_no_extra_round():
    r = play(config=FAST, wait_segment=2)
    assert {f["round"] for f in r["cap"]["frames"]} == {0, 1} and fight(r["cap"]) == ALL_FIGHT
    assert r["cap"]["info"]["capture"]["timer_restarts"] == 1


def test_a_paused_replay_stays_paused():
    r = play(config=FAST, pause_at=500)
    assert fight(r["cap"]) == ALL_FIGHT


def test_replay_flag_that_comes_late():
    r = play(config=FAST, late_replay=30)
    assert fight(r["cap"]) == ALL_FIGHT and r["cap"]["info"]["capture"]["late_start"]


def test_replay_left_early_is_dropped():
    assert play(config=BATTLE, leave_at=1200)["cap"] is None


def test_self_check_sees_a_state_that_changes_after_the_read():
    c = play(config=dict(BATTLE, read_at="before"), late_state=True)["cap"]["info"]["capture"]["check"]
    assert c["different"] or c["unmatched"]


def test_status_carries_the_token_and_no_results():
    r = play(config=dict(FAST, token="abc"))
    s = r["status"][-1]
    assert s["token"] == "abc" and s["mode"] == "battle_frame"
    assert set(s) <= {"version", "time", "mode", "fast_forward", "token", "hooks", "source", "frames", "round", "stage_timer", "fast_stopped", "read_errors", "last_error",
                      "saved", "saved_at", "after_frames"}


def test_menu_button_beats_the_runs_renewals():
    """'Back to regular' is pressed; batch_record.py then writes its mode file again with the same token"""
    r = play(config=dict(FAST, token="abc"), press="Back to regular", renew_at=20)
    assert r["max_in_draw"] == 1 and body(r["cap"]) == body(play()["cap"])


SWITCHES = {"intro": 200, "round_call": 300}       # drawn frames each one saves here, at least


@pytest.mark.parametrize("name", list(SWITCHES))
def test_extra_speed_changes_nothing_in_the_fight(name):
    slow, fast = play(config=BATTLE), play(config=dict(FAST, **{name: True}))
    f = lambda r: [{k: v for k, v in x.items() if k != "i"} for x in r["cap"]["frames"] if x["fight_st"] == 4]
    assert f(fast) == f(slow)
    assert play(config=FAST)["drawn"] - fast["drawn"] > SWITCHES[name]
    assert "fast_stopped" not in fast["cap"]["info"]["capture"]


def test_normal_speed_from_the_ko_to_the_next_round():
    """unless wait_pace / ko_tail say otherwise. The first switch for it (after_ko, 2026-12-23) is gone"""
    seen = []
    play(config=dict(FAST, intro=True, round_call=True, short_tail=True, after_ko=True),
         probe=lambda st, done: seen.append(st["fs"]) if done > 1 else None)
    assert {2, 3, 4} == set(seen)


THREE = [{"len": 900, "finish": 1}, {"len": 800, "finish": 1}, {"len": 850, "finish": 1}]


def waits(cap):
    n = {}
    for f in cap["frames"]:
        if f["fight_st"] == 6: n[f["round"]] = n.get(f["round"], 0) + 1
    return n


@pytest.mark.parametrize("pace", [2, 2.5, 3])
def test_the_wait_after_a_round_at_an_even_pace(pace):
    """T-207: fewer drawn frames, the same capture (its last frame can come one or two later, at the next drawn frame)"""
    slow, fast = play(rounds=THREE, config=FAST), play(rounds=THREE, config=dict(FAST, wait_pace=pace))
    a, b = waits(slow["cap"]), waits(fast["cap"])
    assert set(a) == set(b) == {0, 1} and all(0 <= b[r] - a[r] <= pace for r in a)
    rest = lambda r: [{k: v for k, v in x.items() if k != "i"} for x in r["cap"]["frames"] if x["fight_st"] != 6]
    assert rest(fast) == rest(slow)
    saved = slow["drawn"] - fast["drawn"]
    assert abs(saved - 2 * 301 * (1 - 1 / pace)) < 12
    assert fast["cap"]["info"]["capture"]["wait_pace"] == pace and "fast_stopped" not in fast["cap"]["info"]["capture"]


def test_a_wait_that_also_needs_real_time():
    """what the game seems to do (372 frames at 15 per drawn frame): an even 2 keeps the length, 15 makes it longer"""
    at = lambda pace: waits(play(rounds=THREE, wait_draws=115, config=dict(FAST, wait_pace=pace))["cap"])
    assert all(abs(n - 301) <= 2 for n in at(2).values()) and all(n > 1000 for n in at(15).values())


@pytest.mark.parametrize("fps", [100, 120, 240])
@pytest.mark.parametrize("needs", [dict(wait_seconds=1.9), dict(wait_draws=115), {}], ids=["seconds", "drawn frames", "battle frames only"])
def test_the_wait_doesnt_get_longer_when_the_game_draws_more_frames_a_second(needs, fps):
    """T-227: v4.3 gave every drawn frame the same share, so a wait that needs a number of seconds took twice the battle frames at 120. What the
    real one waits for isn't known: whichever it is, it may not get longer than at 60 (capture_check.py notes more than 460)"""
    at = lambda n: waits(play(rounds=THREE, fps=n, **needs, config=dict(FAST, wait_pace=3))["cap"])
    usual, now = at(60), at(fps)
    assert set(now) == {0, 1} and all(301 <= now[r] <= max(usual[r], 460 if fps == 240 and "wait_seconds" in needs else 0) + 6 for r in now)      # at 240 a frame of its own each is 456 in 1.9 s


@pytest.mark.parametrize("fps", [20, 24, 50, 59, 61, 64])
def test_at_the_usual_rate_and_below_it_the_wait_is_paced_as_before(fps):
    r = play(rounds=THREE, fps=fps, config=dict(FAST, wait_pace=3)); usual = play(rounds=THREE, config=dict(FAST, wait_pace=3))
    assert body(r["cap"]) == body(usual["cap"]) and r["drawn"] == usual["drawn"]


@pytest.mark.parametrize("fps", [24, 60, 120, 240])
def test_more_drawn_frames_a_second_change_nothing_else_and_the_capture_names_them(fps):
    r, slow = (play(rounds=THREE, fps=n, config=dict(FAST, wait_pace=3, ko_tail=True)) for n in (fps, 60))
    rest = lambda x: [{k: v for k, v in f.items() if k != "i"} for f in x["cap"]["frames"] if f["fight_st"] != 6]
    assert rest(r) == rest(slow) and r["max_in_draw"] <= 15 and abs(r["cap"]["info"]["capture"]["draw_rate"] - fps) < 1.5


@pytest.mark.parametrize("finish, sped", [(1, {4, 5, 6}), (6, {4}), (7, {4}), (0, {4})])
def test_round_ends_never_fast_after_a_super_or_in_the_last_round(finish, sped):
    seen, last = set(), set()
    def look(st, done):
        if done > 1: (last if st["round"] == 1 else seen).add(st["fs"])
    r = play(rounds=[{"len": 1500, "finish": finish}, {"len": 1500, "finish": 1}], config=dict(FAST, wait_pace=3, ko_tail=True), probe=look)
    assert seen == sped and last == {4} and r["max_in_draw"] <= 15


def test_ko_tail_only_where_every_round_has_frames():
    seen = []
    play(rounds=THREE, config=dict(FAST, ko_tail=True), probe=lambda st, done: seen.append((st["fs"], st["timer"] - THREE[st["round"]]["len"])) if done > 1 and st["fs"] != 4 else None)
    assert {fs for fs, _ in seen} == {5} and min(t for _, t in seen) > 30 and max(t for _, t in seen) <= 110


def test_short_tail_keeps_the_long_one_for_supers():
    for finish, margin in ((1, 20), (6, 600), (7, 600)):
        seen = []
        play(rounds=[{"len": 1500, "finish": finish}], config=dict(FAST, short_tail=True), probe=lambda st, done: seen.append(st["timer"]) if done > 1 and st["fs"] == 4 else None)
        assert 1500 - margin - 15 <= max(seen) <= 1500 - margin


# ---------------------------------------------------------------- a super ending: fast until the super starts (T-227, v4.3)
LIVE = dict(FAST, short_tail=True, super_live=True)
SA, CA, UNKNOWN, DOUBLE_KO, TIME_OVER, PERFECT = 6, 7, 0, 4, 3, 8


def last_fast(finish, supers=(), config=LIVE, blind=None, length=1500):
    """(the last timer of the fight that was added to a drawn frame, info.capture). The capture must be the one read at normal speed."""
    rounds, seen = [dict(len=length, finish=finish, supers=[dict(t=length - before, by=by, bars=bars) for before, by, bars in supers], **({"blind": blind} if blind else {}))], []
    r = play(rounds=rounds, config=config, probe=lambda st, done: seen.append(st["timer"]) if done > 1 and st["fs"] == 4 else None)
    assert body(r["cap"]) == body(play(rounds=rounds, config=BATTLE)["cap"])
    return max(seen), r["cap"]["info"]["capture"]


def near(timer, want): return want - 15 <= timer <= want


@pytest.mark.parametrize("finish, supers, start", [
    (SA, [(240, 1, 1)], 240),
    (SA, [(570, 2, 3)], 570),
    (CA, [(530, 1, 3)], 530),
    (CA, [(660, 2, 3)], 660),                       # longer than the 600 of v4.2
    (UNKNOWN, [(300, 1, 2)], 300),
    (DOUBLE_KO, [(250, 2, 1)], 250),
    (PERFECT, [(450, 1, 3)], 450),
    (SA, [(500, 1, 1), (200, 1, 1)], 500),          # blocked, or it didn't end the round: from the first one on
    (SA, [(500, 1, 1), (450, 2, 1)], 500),
    (SA, [(1301, 2, 1), (240, 1, 1)], 240),         # one from long before doesn't matter
])
def test_fast_until_the_super_starts(finish, supers, start):
    timer, c = last_fast(finish, supers)
    assert near(timer, 1500 - start) and c["slowed"] == [dict(round=1, stage_timer=1500 - start, why="super")]


@pytest.mark.parametrize("finish, before, stretch", [(SA, 620, 600), (SA, 1290, 600), (CA, 720, 700), (UNKNOWN, 720, 700)])
def test_a_super_that_starts_before_the_last_stretch_makes_all_of_it_normal(finish, before, stretch):
    timer, c = last_fast(finish, [(before, 1, 1)])
    assert near(timer, 1500 - stretch) and c["slowed"] == [dict(round=1, stage_timer=1500 - stretch, why="super")]


@pytest.mark.parametrize("finish", [SA, CA, UNKNOWN, DOUBLE_KO, PERFECT])
def test_no_super_seen_is_fast_to_the_usual_end(finish):
    timer, c = last_fast(finish)
    assert near(timer, 1480) and c["slowed"] == {}


@pytest.mark.parametrize("finish, stretch", [(SA, 600), (CA, 700), (UNKNOWN, 700), (PERFECT, 700)])
@pytest.mark.parametrize("blind", [[400, 402], [190, 1499]])
def test_a_gauge_that_cant_be_read_makes_the_last_stretch_normal(finish, stretch, blind):
    timer, c = last_fast(finish, blind=blind)
    assert near(timer, 1500 - stretch) and c["slowed"][0]["why"] == "gauge"


@pytest.mark.parametrize("finish", [1, TIME_OVER])
def test_other_endings_arent_watched(finish):
    timer, c = last_fast(finish, [(300, 1, 1)])
    assert near(timer, 1480) and c["slowed"] == {}


def test_the_ko_after_a_super_stays_at_normal_speed_whatever_the_ending_says():
    """a perfect with a super behind it: 80 frames of its K.O. would be fast without the watch"""
    def ko(finish, supers, **more):
        seen = set()
        play(rounds=[dict(len=1500, finish=finish, supers=supers), dict(len=900, finish=1)], config=dict(LIVE, ko_tail=True, wait_pace=3, **more),
             probe=lambda st, done: seen.add(st["fs"]) if done > 1 and st["round"] == 0 else None)
        return seen - {4}
    s = [dict(t=1200, by=1)]
    assert ko(PERFECT, s) == set() and ko(PERFECT, []) == {5, 6} and ko(PERFECT, s, super_live=False) == {5, 6} and ko(1, s) == {5, 6}


def test_without_super_live_it_is_v42():
    for finish, margin in ((SA, 600), (CA, 600), (UNKNOWN, 600), (PERFECT, 20)):
        timer, c = last_fast(finish, [(660, 1, 3)], config=dict(LIVE, super_live=False))
        assert near(timer, 1500 - margin) and c["super_live"] is False and "ca_margin" not in c and c["slowed"] == {}


def test_supers_of_other_rounds_dont_count():
    rounds = [dict(len=900, finish=1, supers=[dict(t=880, by=1)]), dict(len=900, finish=SA, supers=[dict(t=700, by=2, bars=2)])]
    c = play(rounds=rounds, config=LIVE)["cap"]["info"]["capture"]
    assert c["slowed"] == [dict(round=2, stage_timer=700, why="super")]


def test_a_live_stop_saves_drawn_frames():
    rounds = [dict(len=2000, finish=SA, supers=[dict(t=1760, by=1)])]
    assert play(rounds=rounds, config=dict(LIVE, super_live=False))["drawn"] - play(rounds=rounds, config=LIVE)["drawn"] > 320


# ---------------------------------------------------------------- after the last round and after the match (T-227, v4.3)
@pytest.mark.parametrize("finish, supers, sped", [(1, (), {4, 5}), (TIME_OVER, (), {4, 5}), (SA, (240,), {4}), (UNKNOWN, (), {4}), (PERFECT, (240,), {4}), (PERFECT, (), {4, 5})])
def test_part_of_the_last_ko_is_fast_without_a_super(finish, supers, sped):
    seen = set()
    rounds = [dict(len=900, finish=1), dict(len=900, finish=finish, supers=[dict(t=900 - b, by=1) for b in supers])]
    look = lambda st, done: seen.add((st["fs"], st["timer"] - 900 if st["fs"] == 5 else 0)) if done > 1 and st["round"] == 1 else None
    r = play(rounds=rounds, config=dict(LIVE, last_ko_tail=True), probe=look)
    assert {fs for fs, _ in seen} == sped and body(r["cap"]) == body(play(rounds=rounds, config=BATTLE)["cap"])
    if 5 in sped: assert min(t for fs, t in seen if fs == 5) > 30 and max(t for fs, t in seen if fs == 5) <= 110


def test_the_two_ko_switches_are_apart():
    def ko(**more):
        seen = set(); play(rounds=THREE, config=dict(LIVE, **more), probe=lambda st, done: seen.add(st["round"]) if done > 1 and st["fs"] == 5 else None)
        return seen
    assert ko() == set() and ko(ko_tail=True) == {0, 1} and ko(last_ko_tail=True) == {2} and ko(ko_tail=True, last_ko_tail=True) == {0, 1, 2}


def test_after_the_match_fast_once_the_capture_is_saved():
    slow, fast = play(config=LIVE), play(config=dict(LIVE, after_match=True))
    assert max(slow["after_match"][1:]) == 1 and max(fast["after_match"][1:]) == 15
    assert fast["after_match"][0] <= 1                       # nothing before the file was written
    assert fast["saved_at_battle_frame"] == slow["saved_at_battle_frame"] and body(fast["cap"]) == body(slow["cap"])
    assert sum(n - 1 for n in fast["after_match"] if n > 1) <= 400 and fast["status"][-1]["after_frames"] == 400
    assert fast["cap"]["info"]["capture"]["after_match"] is True and slow["cap"]["info"]["capture"]["after_match"] is False


@pytest.mark.parametrize("opts", [dict(save_fails=True), dict(is_replay=False), dict(read_error_at=700), dict(bad_input=True)])
def test_no_fast_end_when_the_capture_isnt_saved_or_fast_mode_stopped(opts):
    r = play(config=dict(LIVE, after_match=True), **opts)
    assert max(r["after_match"][1:]) <= 1


def test_the_status_names_the_saved_capture():
    for config in (None, LIVE):                              # regular captures too: the way back to the menu waits for the file in both
        s = play(config=config)["status"][-1]
        assert s["saved"] == "TESTREPLAY" and s["saved_at"] >= 1000000
    assert not any(s.get("saved") for s in play(config=LIVE, save_fails=True)["status"])


# ---------------------------------------------------------------- how the capture was made
def test_every_capture_says_how_it_was_made():
    how = lambda **o: play(**o)["cap"]["info"]["capture"]
    r, f = how(), how(config=dict(FAST, intro=True))
    assert r["version"] == f["version"] and float(r["version"]) >= 4
    assert (r["mode"], r["fast_forward"]) == ("regular", False) and r["frames"] == len(play()["cap"]["frames"]) and "read_seconds" in r
    assert (f["mode"], f["fast_forward"], f["max_per_draw"], f["intro"], f["round_call"], f["short_tail"]) == ("battle_frame", True, 15, True, False, False)


# ---------------------------------------------------------------- projectile slots (T-197)
def slots(cap):
    """{(round, slot): action ids} of the objects in the capture"""
    out = {}
    for q in cap["projectiles"]:
        if q["fields"].get("mActionId", -1) != -1:
            out.setdefault((cap["frames"][q["frame"] - 1]["round"], q["slot"]), set()).add(q["fields"]["mActionId"])
    return out


@pytest.mark.parametrize("config", [None, BATTLE, FAST])
def test_objects_past_slot_16_are_recorded(config):
    """the game doesn't use a slot twice in a round: up to v3.9 everything from the 17th object on was lost"""
    cap = play(config=config, objects=40)["cap"]
    assert slots(cap) == {(r, n): {700 + n} for r in (0, 1) for n in range(1, 41)}
    assert cap["info"]["capture"]["top_slot"] == 40
    assert {q["slot"] for q in cap["projectiles"] if q["frame"] == 1} == set(range(1, 17))     # as before: no 256 empty rows
    for n in (3, 30):         # the contact, the end, and a position on every frame the object is there
        rows = [q["fields"] for q in cap["projectiles"] if q["slot"] == n]
        assert {1, 2, 3} <= {f["routine_0"] for f in rows}
        assert [f["mActionId"] for f in rows].count(-1) == (2 if n <= 16 else 1)       # emptied between the rounds, and seen so
        at = [p[0] for p in cap["projectile_pos"] if p[1] == n]
        k = {f["i"]: f for f in cap["frames"]}
        want = [i for i, f in k.items() if f["fight_st"] in (4, 5, 6) and f["stage_timer"] >= 190 + 25 * n]
        assert at == want


def test_projectiles_are_the_same_in_every_mode():
    want = play(objects=40)["cap"]
    for config in (BATTLE, FAST):
        got = play(config=config, objects=40)["cap"]
        assert (got["projectiles"], got["projectile_pos"]) == (want["projectiles"], want["projectile_pos"])


def test_an_object_far_ahead_is_still_found():
    """the slots past the highest used one are looked at in turn: an object out of order is found within half a second"""
    cap = play(objects=3, stray=200)["cap"]
    first = next(q for q in cap["projectiles"] if q["slot"] == 200)
    assert 400 <= cap["frames"][first["frame"] - 1]["stage_timer"] <= 432


@pytest.mark.skipif(not OLD.exists(), reason="the v3.7 script isn't here")
def test_slots_1_to_16_are_those_of_v37():
    new, old = play(objects=40)["cap"], play(OLD, objects=40)["cap"]
    assert [q for q in new["projectiles"] if q["slot"] <= 16] == old["projectiles"]
    assert [p for p in new["projectile_pos"] if p[1] <= 16] == old["projectile_pos"] and not [q for q in old["projectiles"] if q["slot"] > 16]


# ---------------------------------------------------------------- how the match's rounds ended (v4.1)
MODES = pytest.mark.parametrize("config", [None, FAST])


def gauges(cap):
    return [r.get("sa_gauge_start") for r in cap["info"]["round_results"]]


def played_gauges(cap):
    return [next([f["p1"]["super"], f["p2"]["super"]] for f in cap["frames"] if f["round"] == r and f["fight_st"] == 5) for r in (0, 1)]


@MODES
def test_the_matchs_gauges_are_stored(config):
    cap = play(config=config)["cap"]
    assert gauges(cap) == [[4501, 4502], [3901, 3902], [0, 0], [0, 0], [0, 0]] and gauges(cap)[:2] == played_gauges(cap)


@MODES
def test_they_are_the_matchs_not_the_playbacks(config):
    """the game writes into RoundInfo while it plays: read at the end, a drifted playback would be compared with itself"""
    cap = play(config=config, drift=2, rewrites=True)["cap"]
    assert gauges(cap)[1] == [3901, 3902] != played_gauges(cap)[1]
    assert cap["info"]["round_info_changed"] == ["win_player"]
    assert "round_info_changed" not in play(config=config)["cap"]["info"]


def test_no_gauges_outside_a_replay():
    assert gauges(play(is_replay=False)["cap"]) == [None] * 5
