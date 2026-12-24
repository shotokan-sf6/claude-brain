"""T-197: capture_replay.lua v4.0 logs every work slot of the game, so slot numbers go past 16. Synthetic log only."""
import shared_core_projectiles as P


def log(slot, side=0, start=10, master=900):
    """one object: it appears, touches the defender 20 frames later, is gone after 30 and leaves its slot at 200"""
    f = lambda **k: dict(dict(mActionId=906, mMasterActId=master, mActUniqueId=slot, pl_no=side, routine_0=1, attack_cnt=0, hit_st=0), **k)
    rows = [(start, f()), (start + 20, f(attack_cnt=1, hit_st=0x40000, routine_0=2)), (start + 30, f(attack_cnt=1, hit_st=0x40000, routine_0=3)), (200, f(mActionId=-1))]
    return [dict(frame=n, slot=slot, fields=x) for n, x in rows], [[n, slot, n / 10, 1.0, 0.1] for n in range(start, 200)]


def test_objects_past_slot_16_count_like_the_others():
    idx = {i: i - 1 for i in range(1, 301)}
    want = None
    for slot in (3, 40, 256):
        rows, pos = log(slot)
        (x,) = P.instances(rows, idx, pos)
        got = {k: v for k, v in x.items() if k not in ("slot", "uid")}
        assert (x["slot"], x["side"], x["f0"], x["fc"], x["fe"], len(x["track"])) == (slot, "p1", 10, 30, 40, 31)
        want = want or got
        assert got == want


def test_a_round_with_40_objects_gives_40():
    rows, pos = [], []
    for n in range(1, 41):
        r, p = log(n, side=n % 2, start=10 + n)
        rows += r; pos += p
    out = P.instances(sorted(rows, key=lambda q: (q["frame"], q["slot"])), {i: i - 1 for i in range(1, 301)}, pos)
    assert [x["slot"] for x in out] == list(range(1, 41)) and all(x["track"] for x in out)


def capture(slots, **cap):
    """two rounds of 300 frames; slots: [(slot, frame it appears)]"""
    rows = [r for s, f in slots for r in log(s, start=f)[0][:3]]
    return dict(info=dict(capture=cap) if cap else {}, projectiles=rows,
                frames=[dict(i=i, round=0 if i <= 300 else 1) for i in range(1, 601)])


def test_rounds_that_ran_out_of_slots_are_counted():
    assert P.short_rounds(capture([(1, 10), (15, 20)])) == 0
    assert P.short_rounds(capture([(16, 10)])) == 1
    assert P.short_rounds(capture([(16, 10), (16, 320)], version="3.9")) == 2


def test_a_capture_that_reads_every_slot_has_no_short_rounds():
    assert P.short_rounds(capture([(16, 10), (17, 40)], version="4.0", top_slot=17)) == 0


def test_an_emptied_slot_16_is_no_object():
    d = capture([]); d["projectiles"] = [dict(frame=5, slot=16, fields=dict(mActionId=-1))]
    assert P.short_rounds(d) == 0


def test_the_mark_is_stored_with_the_fireball_counts():
    from shotokan import metrics as M
    assert P.metrics([], "P1-Test", 2)["fireball_rounds_short"] == 2 and "fireball_rounds_short" in P.KEYS
    assert M.get("fireball_rounds_short").kind == "base"
    assert all("At least" in M.get(k).meaning for k in ("fireballs", "fireballs_faced"))


def test_the_mark_goes_from_the_capture_into_the_database(tmp_path, tiny_db, capture_path, monkeypatch):
    """the analyzer and the ingest on the hand-built capture, with one object in the last slot an old script read"""
    import json, sys
    import shared_core_analyze as A, shared_core_db as D
    con, _ = tiny_db
    d = json.load(open(capture_path, encoding="utf-8")); d["projectiles"] = log(16)[0][:3]
    d["info"]["round_results"] = [dict(finish_type=1, round=1, win_player=0)]; d["frames"][-1]["p2"]["hp"] = 0
    cap = tmp_path / "TESTCAP01.json"; cap.write_text(json.dumps(d), encoding="utf-8"); out = tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["shared_core_analyze.py", str(out), "P1-Test", "FT1", str(cap)]); A.main()
    assert [g["projectile_short_rounds"] for g in json.loads((out / "games.json").read_text(encoding="utf-8"))] == [1]
    key = D.ingest_set(con, str(out), dict(set_key="T197SET", played_date="2026-01-02", focus="P1-Test", format="FT1", captures={"TESTCAP01": str(cap)}, captures_local={"TESTCAP01": str(cap)}), commit=False)
    for t in ("game_stats", "set_stats"):
        assert con.execute(f"SELECT value FROM {t} WHERE set_key = ? AND metric = 'fireball_rounds_short'", (key,)).fetchall() == [(1,), (1,)]
