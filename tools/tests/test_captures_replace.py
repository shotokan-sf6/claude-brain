r"""T-197: `cli.py captures replace`: captures of replays that were recorded again. Synthetic capture, temp folders and database."""
import copy, datetime, gzip, hashlib, json, os, zipfile

import pytest

import paths
from shotokan import behcache
from shotokan.intake import captures as K, replace as R
from shotokan.store import lock

RID, SET = "TESTCAP01", "T197SET"
RID2, SET2 = "TESTCAP02", "T197SET2"


def load(p):
    return json.loads(K.raw_bytes(str(p)))


def put(folder, d, rid=RID, gz=True, **side):
    folder.mkdir(exist_ok=True)
    raw = json.dumps(d).encode(); p = folder / f"{rid}.json{'.gz' if gz else ''}"
    p.write_bytes(gzip.compress(raw) if gz else raw)
    (folder / f"{rid}.meta.json").write_text(json.dumps(dict(replay_id=rid, capture_sha256=hashlib.sha256(raw).hexdigest(), **side)), encoding="utf-8")
    return p


@pytest.fixture
def world(tmp_path, monkeypatch, tiny_db, capture_path):
    """an old capture in replays with a sidecar, its rows, and a newer capture of the same fight with one more projectile"""
    con, db = tiny_db
    old = load(capture_path); last = old["frames"][-1]
    old["frames"] += [dict(last, i=last["i"] + n, stage_timer=last["stage_timer"] + n, fight_st=5, p2=dict(last["p2"], hp=0)) for n in (1, 2, 3)]
    old["info"]["round_results"] = [dict(round=1, win_player=0, finish_type=1)]
    new = copy.deepcopy(old)
    old["projectiles"] = [dict(frame=5, slot=1, fields=dict(mActionId=906))]
    new["projectiles"] = old["projectiles"] + [dict(frame=5, slot=17, fields=dict(mActionId=906))]
    new["info"]["capture"] = dict(version="4.1", top_slot=17)
    monkeypatch.setattr(paths, "REPLAYS", str(tmp_path / "replays"))
    monkeypatch.setattr(paths, "DB", db)
    monkeypatch.setenv("SHOTOKAN_BEH_CACHE", str(tmp_path / "beh_cache.json"))
    put(tmp_path / "replays", old, machine="PC-A", uploaded_at="2026-01-02 03:04", battle_type="ranked", source="list-a", video="v.mp4", capture_version="3.7")
    put(tmp_path / "in", new, machine="PC-B", capture_version="4.1", capture_mode="fast")
    con.execute("INSERT INTO sets (set_key, ingested_at) VALUES (?, '2026-01-03T00:00:00')", (SET,))
    con.execute("INSERT INTO games (set_key, replay_id, game_no) VALUES (?, ?, 1)", (SET, RID))
    K.register(con, RID, str(tmp_path / "replays" / f"{RID}.json.gz"))
    con.execute("UPDATE captures SET imported_at = '2026-01-02T00:00:00'")     # imported before its set was ingested, as in sf6.db
    con.execute("INSERT INTO capture_extras_done (replay_id) VALUES (?)", (RID,)); con.commit()

    class W: pass
    w = W(); w.dir, w.replays, w.new, w.con, w.db, w.old, w.said = tmp_path, tmp_path / "replays", new, con, db, old, []
    w.run = lambda src=None, **k: R.replace(str(src or tmp_path / "in"), db=db, say=lambda *a: w.said.append(" ".join(map(str, a))), **k)
    w.files = lambda: {p.name: p.read_bytes() for p in w.replays.iterdir() if p.is_file()}
    w.extras = lambda: con.execute("SELECT count(*) FROM capture_extras_done").fetchone()[0]
    return w


def test_a_dry_run_changes_nothing_and_names_the_set(world):
    before = world.files()
    r = world.run()
    assert r["replaced"] == [RID] and r["sets"] == [SET] and not r["refused"]
    assert world.files() == before and world.extras() == 1 and "dry run" in world.said[-1]


def test_apply_puts_the_new_capture_in_and_keeps_the_old_one(world):
    before = world.files()
    world.run(apply=True)
    now = world.files()
    assert load(world.replays / f"{RID}.json.gz") == world.new
    kept = {n: b for n, b in now.items() if n.endswith(".bak")}
    assert sorted(kept.values()) == sorted(before.values()) and all(".replaced-" in n for n in kept)
    assert not [n for n in now if n.endswith(".tmp")]
    sc = K.read_sidecar(RID)
    assert (sc["uploaded_at"], sc["battle_type"], sc["source"], sc["video"]) == ("2026-01-02 03:04", "ranked", "list-a", "v.mp4")
    assert (sc["machine"], sc["capture_version"], sc["capture_mode"]) == ("PC-B", "4.1", "fast")
    row = world.con.execute("SELECT sha256, machine, capture_version, uploaded_at, video FROM captures").fetchall()
    assert row == [(sc["capture_sha256"], "PC-B", "4.1", "2026-01-02 03:04", "v.mp4")]
    assert sc["capture_sha256"] == hashlib.sha256(json.dumps(world.new).encode()).hexdigest()
    assert world.extras() == 0 and RID in behcache.load()
    assert SET in next((world.replays / "_inbox").glob("replaced-*.txt")).read_text()
    assert world.run()["same"] == [RID]                       # a second run has nothing to do


def test_a_zip_from_the_other_pc_works_too(world):
    z = world.dir / "bundle.zip"
    with zipfile.ZipFile(z, "w") as f:
        for p in (world.dir / "in").iterdir(): f.write(p, p.name)
        f.writestr("bundle.json", json.dumps(dict(bundle_id="B1")))
    world.run(z, apply=True)
    assert load(world.replays / f"{RID}.json.gz") == world.new and K.read_sidecar(RID)["bundle_id"] == "B1"


def test_an_old_capture_that_was_not_gzipped(world):
    (world.replays / f"{RID}.json.gz").unlink(); put(world.replays, world.old, gz=False)
    world.run(apply=True)
    assert not (world.replays / f"{RID}.json").exists() and load(world.replays / f"{RID}.json.gz") == world.new
    assert len(list(world.replays.glob("*.json.bak"))) == 2   # capture and sidecar


@pytest.mark.parametrize("change, word", [
    (lambda d: [f["p1"].update(posX=f["p1"]["posX"] + 0.5) for f in d["frames"][100:]], "posX"),
    (lambda d: [f["p2"].update(hp=1234) for f in d["frames"][100:150]], "hp"),
    (lambda d: d["frames"].pop(50), "missing"),
    (lambda d: d["info"].update(p1_char="Guile"), "players or characters"),
    (lambda d: d["info"].update(replay_id="TESTCAP99"), "another replay"),
    (lambda d: d["info"].update(capture=dict(mode="battle_frame", read_errors=3)), "could not be read"),
    (lambda d: d["frames"].clear(), "no frames"),
    (lambda d: d["info"].pop("capture"), "older than v4.0"),
    (lambda d: d["info"].update(capture=dict(version="3.9")), "older than v4.0"),
    (lambda d: d.update(projectiles=None), "no projectile log"),
])
def test_another_fight_or_a_bad_capture_is_refused(world, change, word):
    change(world.new); put(world.dir / "in", world.new)
    before = world.files()
    r = world.run(apply=True)
    assert word in r["refused"][RID] and not r["replaced"] and world.files() == before and world.extras() == 1
    assert "1234" not in " ".join(world.said)                 # names what differs, never a value


def test_a_damaged_file_and_an_unknown_replay(world):
    p = world.dir / "in" / f"{RID}.json.gz"; p.write_bytes(gzip.compress(b"{}"))
    put(world.dir / "in", world.new, rid="TESTCAP02")
    r = world.run(apply=True)
    assert "sidecar" in r["refused"][RID] and r["new"] == ["TESTCAP02"] and not r["replaced"]


def test_a_run_that_was_cut_off_is_finished_by_the_next_one(world, monkeypatch):
    real = os.replace
    def cut(a, b):
        if str(b).endswith(f"{RID}.json.gz"): raise KeyboardInterrupt
        return real(a, b)
    monkeypatch.setattr(R.os, "replace", cut)
    with pytest.raises(KeyboardInterrupt): world.run(apply=True)
    assert load(world.replays / f"{RID}.json.gz") == world.old         # never without a capture
    monkeypatch.setattr(R.os, "replace", real)
    world.run(apply=True)
    assert load(world.replays / f"{RID}.json.gz") == world.new and K.read_sidecar(RID)["video"] == "v.mp4"


def test_the_replays_folder_itself_is_refused(world):
    with pytest.raises(SystemExit): world.run(world.replays)


# ---- the checker's points (2026-12-23) ----

@pytest.fixture
def two(world):
    """a second replay in a second set, recorded again too"""
    old, new = copy.deepcopy(world.old), copy.deepcopy(world.new)
    for d in (old, new): d["info"]["replay_id"] = RID2
    put(world.replays, old, rid=RID2); put(world.dir / "in", new, rid=RID2)
    world.con.execute("INSERT INTO sets (set_key, ingested_at) VALUES (?, '2026-01-03T00:00:00')", (SET2,))
    world.con.execute("INSERT INTO games (set_key, replay_id, game_no) VALUES (?, ?, 1)", (SET2, RID2)); world.con.commit()
    world.lists = lambda: [p.read_text(encoding="utf-8") for p in sorted((world.replays / "_inbox").glob("replaced-*.txt"))]
    return world


def cut_after(monkeypatch, n):
    """the run dies after n swaps"""
    real, seen = R._swap, []
    def swap(*a):
        if len(seen) == n: raise KeyboardInterrupt
        seen.append(a[0]); real(*a)
    monkeypatch.setattr(R, "_swap", swap)
    return lambda: monkeypatch.setattr(R, "_swap", real)


def test_a_cut_run_leaves_the_whole_list_and_the_next_one_names_every_set(two, monkeypatch):
    back = cut_after(monkeypatch, 1)
    with pytest.raises(KeyboardInterrupt): two.run(apply=True)
    assert len(two.lists()) == 1 and SET in two.lists()[0] and SET2 in two.lists()[0]
    back()
    r = two.run(apply=True)
    assert r["replaced"] == [RID2] and r["same"] == [RID] and r["sets"] == [SET, SET2]


def test_a_set_is_named_until_it_was_ingested_again(two):
    two.run(apply=True)
    assert two.run()["sets"] == [SET, SET2]
    later = (datetime.datetime.now() + datetime.timedelta(minutes=1)).isoformat(timespec="seconds")
    two.con.execute("UPDATE sets SET ingested_at = ? WHERE set_key = ?", (later, SET)); two.con.commit()
    assert two.run()["sets"] == [SET2]


def test_a_capture_that_was_never_swapped_names_no_set(world):
    put(world.dir / "in", world.old); world.con.execute("UPDATE sets SET ingested_at = '2020-01-01T00:00:00'"); world.con.commit()
    r = world.run()
    assert r["same"] == [RID] and not r["sets"]


def test_files_are_swapped_under_the_lock_in_chunks(two, monkeypatch):
    """behind a short job the first chunk is a short hold, given back before the next; no time per chunk = one replay a chunk"""
    real, held = R._swap, []
    monkeypatch.setattr(R, "_swap", lambda *a: (held.append(lock.status(two.db)), real(*a)))
    monkeypatch.setattr(R, "CHUNK_SECONDS", -1)
    grants, job = [], lock.short_job
    def counted(what, db=None, **k):
        grants.append(what); return job(what, db, **k)
    monkeypatch.setattr(lock, "short_job", counted)
    p = lock.path(two.db); info = dict(kind="session", owner="x", session="x", pid=os.getppid(), host=lock.socket.gethostname(), short=True,
                                      started="2026-01-01T00:00:00", expires=(datetime.datetime.now() + datetime.timedelta(seconds=2)).isoformat())
    lock._release_all()                                       # the fixture's own process lock
    open(p, "w").write(json.dumps(info))                      # another short job, which ends by its expiry
    two.run(apply=True)
    assert len(grants) == 2 and len(held) == 2 and all(h["live"] and h["pid"] == os.getpid() for h in held)
    assert held[0]["session"].startswith("captures-replace-") and held[0]["short"]


def test_apply_is_refused_beside_a_long_job(world):
    lock._release_all(); p = lock.path(world.db); before = world.files()
    other = dict(kind="session", owner="reanalyze", session="reanalyze-1", pid=os.getppid(), host=lock.socket.gethostname(),
                 started="2026-01-01T00:00:00", expires="2099-01-01T00:00:00")
    short = dict(other, short=True, owner="s", session="s", expires=(datetime.datetime.now() + datetime.timedelta(minutes=5)).isoformat())
    wait = dict(label="reanalyze-1", owner="reanalyze", pid=os.getppid(), host=other["host"], since="2026-01-01T00:00:00")
    for info in (other, dict(short, waiters=[dict(wait, role="resume")]), dict(short, waiters=[dict(wait, role="long")])):
        open(p, "w").write(json.dumps(info))
        with pytest.raises(SystemExit) as e: world.run(apply=True)
        assert "refused" in str(e.value) and world.files() == before and world.extras() == 1
        assert world.run()["replaced"] == [RID]                # a dry run only reads
    os.remove(p)


def test_fewer_projectile_objects_than_before(world):
    world.new["projectiles"] = world.new["projectiles"][:1]
    world.old["projectiles"].append(dict(frame=9, slot=2, fields=dict(mActionId=906)))
    put(world.replays, world.old); put(world.dir / "in", world.new)
    assert "fewer projectile objects than the old capture (1, was 2)" in world.run(apply=True)["refused"][RID]


@pytest.mark.parametrize("where, name, word", [
    ("in", f"{RID}.json.gz", "the capture cannot be read"), ("in", f"{RID}.meta.json", "its sidecar cannot be read"),
    ("replays", f"{RID}.json.gz", "the old capture cannot be read"), ("replays", f"{RID}.meta.json", "the old sidecar cannot be read")])
def test_an_unreadable_file_refuses_that_replay_only(two, where, name, word):
    p = two.dir / where / name; p.write_bytes(p.read_bytes()[:40])
    r = two.run(apply=True)
    assert word in r["refused"][RID] and r["replaced"] == [RID2] and any(l.startswith(RID + ": REFUSED") for l in two.said)
    assert load(two.replays / f"{RID2}.json.gz")["projectiles"] == two.new["projectiles"]


def test_a_damaged_zip_member_refuses_that_replay_only(two):
    z = two.dir / "bundle.zip"
    with zipfile.ZipFile(z, "w") as f:
        for p in sorted((two.dir / "in").iterdir()): f.write(p, p.name)
        at = f.getinfo(f"{RID}.json.gz").header_offset + 60
    raw = bytearray(z.read_bytes()); raw[at:at + 20] = bytes(20); z.write_bytes(raw)
    r = two.run(z, apply=True)
    assert "cannot be read" in r["refused"][RID] and r["replaced"] == [RID2]


def test_no_sidecar_is_refused_unless_asked_for(world):
    (world.dir / "in" / f"{RID}.meta.json").unlink()
    assert "no sidecar" in world.run(apply=True)["refused"][RID]
    assert world.run(apply=True, without_sidecar=True)["replaced"] == [RID] and K.read_sidecar(RID)["capture_version"] == "4.1"


def test_an_old_json_left_by_a_cut_run_is_finished(world, monkeypatch):
    (world.replays / f"{RID}.json.gz").unlink(); put(world.replays, world.old, gz=False)
    real = os.remove
    def cut(p, *a, **k):
        if str(p).endswith(f"{RID}.json"): raise KeyboardInterrupt
        return real(p, *a, **k)
    monkeypatch.setattr(R.os, "remove", cut)
    with pytest.raises(KeyboardInterrupt): world.run(apply=True)
    monkeypatch.setattr(R.os, "remove", real)
    assert (world.replays / f"{RID}.json").exists() and (world.replays / f"{RID}.json.gz").exists()
    assert world.run()["same"] == [RID] and (world.replays / f"{RID}.json").exists()       # a dry run says so and leaves it
    r = world.run(apply=True)
    assert r["sets"] == [SET] and not r["refused"] and not (world.replays / f"{RID}.json").exists()
    assert load(world.replays / f"{RID}.json.gz") == world.new and world.old in [load(p) for p in world.replays.glob("*.json.bak") if "meta" not in p.name]


def test_two_old_captures_that_no_run_left_there_are_refused(world):
    put(world.replays, world.old, gz=False); (world.replays / f"{RID}.json").write_text("{}")
    assert "twice" in world.run(apply=True)["refused"][RID]
