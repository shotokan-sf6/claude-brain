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
  py batch_record.py --no-obs ID ...         (play and capture only, no video)
SF6 must be running on CFN > Replays > Search (Keyword Search or a search result), with the window able
to receive input and the mouse pointer off the game window.
"""
import argparse, json, os, shutil, sys, time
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


def status():
    for _ in range(20):
        try:
            return json.loads((BATCH / "status.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            time.sleep(0.05)
    return {}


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


NOT_FOUND_TEXT = "No such replays found"
NOT_FOUND_FILE = Path(__file__).with_name("not_found.txt")


class NotFound(RuntimeError):
    """CFN says the replay ID does not exist. Not a game problem: record it and move on."""


def load_not_found():
    if not NOT_FOUND_FILE.exists():
        return set()
    return {l.split("#")[0].strip().upper() for l in NOT_FOUND_FILE.read_text(encoding="utf-8").splitlines() if l.split("#")[0].strip()}


def wait_for(pred, timeout, what, poll=0.25, seq=None):
    t0, last = time.time(), None
    while time.time() - t0 < timeout:
        s = status()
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
SOURCE = None


def write_sidecar(rid, cap):
    """<ID>.meta.json next to the capture (2026-12-10): which machine recorded it and when, plus the Buckler time and type,
    so captures can move between PCs and still sort into played order (tools/shotokan/intake/captures.py reads it)."""
    import datetime, hashlib, json, socket
    p = REPLAYS / f"{rid}.meta.json"
    sc = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"sidecar": 1, "replay_id": rid}
    ut, bt, pos = SIDE.get(rid, (None, None, None))
    raw = cap.read_bytes()
    sc.update({k: v for k, v in dict(machine=os.getenv("SHOTOKAN_MACHINE") or socket.gethostname(),
                                     recorded_at=datetime.datetime.now().isoformat(timespec="seconds"), uploaded_at=ut, battle_type=bt,
                                     source=SOURCE, queue_pos=pos, video=f"{rid}.mp4" if (REPLAYS / f"{rid}.mp4").exists() else None,
                                     capture_sha256=hashlib.sha256(raw).hexdigest(), capture_bytes=len(raw)).items() if v is not None})
    p.write_text(json.dumps(sc, ensure_ascii=False, indent=1), encoding="utf-8")


def record_one(rid, obs):
    vid, cap = REPLAYS / f"{rid}.mp4", REPLAYS / f"{rid}.json"
    gz = REPLAYS / f"{rid}.json.gz"   # gzipped after a bundle export: still captured
    if (cap.exists() or gz.exists()) and (vid.exists() or not obs):   # with --no-obs a capture alone counts as done
        log(f"{rid}: already in replays, skipped"); return "skipped"
    seq = command("play", rid)
    log(f"{rid}: searching")
    wait_for(lambda s: s.get("seq") == seq and s.get("phase") == "playing", START_TIMEOUT, "the replay to start", seq=seq)
    if obs:
        obs.start(); log(f"{rid}: recording")
    try:
        wait_for(lambda s: s.get("phase") in ("ending", "done"), MATCH_TIMEOUT, "the match to end", poll=1)
    finally:
        out = obs.stop() if obs else None
    log(f"{rid}: match over")
    src = DATA / f"{rid}.json"
    try:
        wait_for(lambda s: s.get("phase") == "done", END_TIMEOUT, "the replay to close")
    except TimeoutError:
        if not src.exists():
            raise
        log(f"{rid}: WARNING the replay menu did not close, but the capture was saved; keeping it")
    REPLAYS.mkdir(parents=True, exist_ok=True)
    if out and not vid.exists():
        move_when_free(out, vid); log(f"{rid}: video -> {vid}")
    if src.exists() and not cap.exists():
        move_when_free(src, cap); log(f"{rid}: capture -> {cap}")
        try:
            write_sidecar(rid, cap)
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
    a = ap.parse_args()
    global SPEED; SPEED = a.speed
    if not (BATCH / "status.json").exists():
        sys.exit(f"No status from batch_replays.lua in {BATCH}. Is SF6 running with the script loaded, and REFRAMEWORK_DATA right?")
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
            if len(c) >= 16 and c[4] == "-":   # "# 2026-11-22 02:49 ranked: P1 (char) vs P2 (char)"
                SIDE[rid] = (c[:16], c[17:].split(":")[0].strip() or None, len(ids))
    ids = [i.upper() for i in ids if i]
    known_missing = load_not_found()
    skipped_nf = [i for i in ids if i in known_missing]
    ids = [i for i in ids if i not in known_missing]
    if skipped_nf:
        log(f"not on CFN (from {NOT_FOUND_FILE.name}), not tried: {', '.join(skipped_nf)}")
    if not ids:
        sys.exit("No replay IDs left to record.")
    obs = None if a.no_obs else Obs()
    results, timed, t0, stuck = {}, [], time.time(), 0
    total = len(ids)
    log(f"queue: {total} replays")
    for n, rid in enumerate(ids, 1):
        log(f"--- {n}/{total}: {rid}")
        t1 = time.time()
        for attempt in range(a.retries + 1):
            try:
                results[rid] = record_one(rid, obs); break
            except NotFound:
                log(f"{rid}: not on CFN (\"{NOT_FOUND_TEXT}\"), skipping")
                results[rid] = "not_found"
                with NOT_FOUND_FILE.open("a", encoding="utf-8") as f:
                    f.write(rid + "\n")
                command("idle"); time.sleep(3)
                break
            except Exception as e:
                log(f"{rid}: FAILED ({e}){' - retrying' if attempt < a.retries else ''}")
                results[rid] = f"failed: {e}"
                command("idle"); time.sleep(3)
        if results.get(rid) != "skipped":
            timed.append(time.time() - t1)
        progress(results, total, t0, timed)
        # the game is lost (title screen, communication error, a menu the script can't navigate):
        # stop instead of failing every remaining ID in 10 s each
        r = str(results.get(rid, ""))
        lost = r.startswith("failed") and ("don't know how to reach" in r or "timed out" in r or "too long" in r or "45 minutes" in r)
        stuck = stuck + 1 if lost else 0
        if stuck >= 3:
            log(f"STOPPED: 3 IDs in a row could not reach Search by Replay ID (last screen in the error above). "
                f"Put the game on CFN > Replays > Search by Replay ID and run the same command again "
                f"({total - n} IDs not tried; captured ones are skipped).")
            break
    command("idle")
    log("done: " + ", ".join(f"{k} {v}" for k, v in results.items()))
    sync_queue()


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
