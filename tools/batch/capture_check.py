"""capture_check.py - is a capture whole, and the fight that was really played? (T-193)

batch_record.py calls check() on every capture before it goes into replays\\. By hand:
  py capture_check.py <capture.json or .json.gz> [...]
Prints problems only, never a winner, a health total or a score.

Drift: now and then the game plays a replay's inputs into another fight than the real one (seen after 25 or more replays in one
game session; right again in a fresh game). A drifted capture looks normal, so each round's end is compared with the replay's own
data: both super gauges (info.round_results[n].sa_gauge_start, capture_replay.lua v4.1), who still has health, and, in fast
captures, the round's length.
"""
import gzip, json, sys


def load(path):
    path = str(path)
    with (gzip.open(path, "rb") if path.endswith(".gz") else open(path, "rb")) as f:
        return json.loads(f.read())


def section(f):
    """'intro' = character intro and the two frames before a round call; 'round' = round call to the round's end.
    The stage timer starts again between them, so (round, timer) alone names two frames there."""
    return "intro" if f.get("fight_st") in (1, 2) else "round"


def keys(frames):
    """one key per frame: (round, section, stage timer, n-th time this key appears). n > 0 = the game started the round's
    timer again (it waited)."""
    seen, out = {}, []
    for f in frames:
        k = (f["round"], section(f), f["stage_timer"])
        n = seen.get(k, 0)
        seen[k] = n + 1
        out.append(k + (n,))
    return out


DRIFT = "doesn't end like the match"      # in every problem that says the playback was another fight
LONGEST_WAIT = 460           # battle frames the pause after a round may take when it was played fast: 301 normally, 372 to 432 seen (T-207, 2026-12-24)
TIME_OVER, NO_LOSER = 3, 4                 # finish_type: time over; double K.O. (4 of 9,393 captures; no winner, so its health isn't checked)


def drifted(problems):
    return any(DRIFT in p for p in problems)


def endings(frames, r):
    """the first frame of each ending of round r (fight_st 5: the inputs are over). One, unless frames of another battle, e.g. a
    training session before the replay, got into the capture: the match is the last. From this frame to the next round the super
    gauges don't move, so a regular capture that lost this very frame has the same values on the next one."""
    out, before = [], None
    for f in frames:
        if f["round"] == r:
            if f.get("fight_st") == 5 != before: out.append(f)
            before = f.get("fight_st")
    return out


def compare_ends(frames, results, played):
    """what differs between how the rounds were played and how the match's rounds ended: (problems, notes)"""
    problems, no_gauge = [], False
    results = {x["round"] - 1: x for x in results}
    for r in played:
        ends, real = endings(frames, r), results.get(r)
        if not ends or real is None:
            continue
        end = ends[-1]
        gauge = real.get("sa_gauge_start")
        if gauge is None:
            no_gauge = True
        elif [end["p1"]["super"], end["p2"]["super"]] != list(gauge):
            problems.append(f"round {r + 1} {DRIFT} (super gauges)")
        win, finish = real.get("win_player"), real["finish_type"]
        if win in (0, 1) and finish != NO_LOSER:
            winner, loser = (end[p].get("hp") or 0 for p in (("p1", "p2") if win == 0 else ("p2", "p1")))
            # after a K.O. the loser has no health; when the time ran out the winner has more
            if not (winner > loser if finish == TIME_OVER else loser <= 0 < winner):
                problems.append(f"round {r + 1} {DRIFT} (health)")
    return problems, ["the super gauges weren't compared with the match's: the capture doesn't hold them (capture_replay.lua older than v4.1, or the game did not give them)"] if no_gauge else []


def check(d, want_battle_frames=True, want_fast=False):
    """(problems, notes): any problem = don't use this capture; notes are worth a look."""
    problems, notes = [], []
    frames, info = d.get("frames") or [], d.get("info") or {}
    cap = info.get("capture") or {}
    if not frames:
        return ["no frames"], notes
    if want_battle_frames and cap.get("mode") != "battle_frame":
        problems.append("not read per battle frame (the game didn't report a replay, or the script is an older version)")
    if cap.get("read_errors"):
        problems.append(f"{cap['read_errors']} battle frames could not be read ({cap.get('first_error')})")
    if cap.get("resimulated_late"):
        problems.append("the game simulated already written frames again")
    if cap.get("fast_stopped"):
        notes.append(f"fast-forward stopped: {cap['fast_stopped']}")
    elif want_fast and not cap.get("added_frames"):
        notes.append("fast-forward never ran")
    if cap.get("timer_restarts"):
        notes.append(f"a round's timer started again {cap['timer_restarts']} time(s) (the game waited): extra frames before that round")
    ck = cap.get("check") or {}
    if ck.get("frames"):
        diff = ck.get("different") or {}
        bad = {k: n for k, n in diff.items() if n > 0.01 * ck["frames"]}
        if bad:
            problems.append("the reading right after a battle frame differs from the reading on the drawn frame: "
                            + ", ".join(f"{k} on {n} of {ck['frames']} frames" for k, n in sorted(bad.items())))
        elif diff:
            notes.append("drawn-frame check: small differences in " + ", ".join(f"{k} ({n})" for k, n in sorted(diff.items())))
        if ck.get("unmatched", 0) > 0.05 * ck["frames"]:
            notes.append(f"drawn-frame check: {ck['unmatched']} drawn frames showed another battle frame than the last one read")

    battle = cap.get("mode") == "battle_frame"      # a regular capture has info.capture too (v4.0)
    if battle:   # parts that always took the same number of battle frames in regular captures (700 of them, 2026-12-23)
        for st, name, want in ((2, "character intro", 260), (3, "round call", 190), (6, "wait after the round", 301)):
            n = {}
            for f in frames:
                if f.get("fight_st") == st: n[f["round"]] = n.get(f["round"], 0) + 1
            pace = cap.get("wait_pace") or 1        # v4.2: the game makes a wait played faster longer; nothing reads it (T-207)
            fine = lambda c: abs(c - want) <= 1 or (st == 6 and pace > 1 and want < c <= LONGEST_WAIT)
            odd = [f"{c} in R{r + 1}" for r, c in sorted(n.items()) if not fine(c)]
            if odd:
                notes.append(f"{name}: {', '.join(odd)} battle frames instead of {want}")
    played = sorted({f["round"] for f in frames})
    results = [r for r in info.get("round_results") or [] if r.get("finish_type")]
    if played != list(range(len(played))) or (results and len(results) != len(played)):
        problems.append("the capture's rounds are not the replay's rounds")
    lengths = cap.get("round_lengths") or []
    if lengths and len(lengths) != len(played):
        problems.append("the capture's rounds are not those of the replay's input data")
    for r in played:
        fight = [f["stage_timer"] for f in frames if f["round"] == r and f.get("fight_st") == 4]
        if not fight:
            problems.append(f"round {r + 1} has no fight frames"); continue
        lost = fight[-1] - fight[0] + 1 - len(set(fight))
        if lost and want_battle_frames:
            problems.append(f"round {r + 1}: {lost} battle frames missing during the fight")
        ends = endings(frames, r)
        if not ends:
            problems.append(f"round {r + 1} has no ending"); continue
        if len(ends) > 1:
            notes.append(f"round {r + 1} ended {len(ends)} times: the capture also holds frames of another battle")
        end = ends[-1]
        if r < len(lengths) and abs(end["stage_timer"] - lengths[r]) > 2:
            # whether the inputs of a time over also stop on this frame isn't known yet: a note, the gauges and health decide
            real = next((x for x in results if x["round"] - 1 == r), {})
            (notes if real.get("finish_type") == TIME_OVER else problems).append(f"round {r + 1} {DRIFT} (length)")
    more, hints = compare_ends(frames, results, played)
    if info.get("round_info_changed"):
        hints.append("the game changed the replay's round results while it played (" + ", ".join(sorted(info["round_info_changed"])) + ")")
    return problems + more, notes + hints


if __name__ == "__main__":
    bad = 0
    for p in sys.argv[1:]:
        d = load(p)
        cap = (d.get("info") or {}).get("capture") or {}
        has = cap.get("mode") == "battle_frame"
        problems, notes = check(d, want_battle_frames=has)
        bad += bool(problems)
        print(f"{p}: {'REFUSED' if problems else 'ok'} ({'battle frames' if has else 'regular capture'}, {len(d['frames'])} frames, script {'v' + cap['version'] if cap.get('version') else 'v3.7 or older'})")
        if has:
            n = max(1, cap.get("battle_frames") or 1)
            print(f"  battle frames {cap.get('battle_frames')}, drawn frames {cap.get('drawn_frames')}, added by fast-forward {cap.get('added_frames')}, "
                  f"reading {1000 * (cap.get('hook_seconds') or 0) / n:.2f} ms per battle frame, simulated again {cap.get('resimulated')}")
        elif cap.get("frames"):
            print(f"  reading {1000 * (cap.get('read_seconds') or 0) / cap['frames']:.2f} ms per frame")
        if (cap.get("wait_pace") or 1) > 1 or cap.get("ko_tail"):
            n = {(f["round"], f["fight_st"]): 0 for f in d["frames"] if f.get("fight_st") in (5, 6)}
            for f in d["frames"]:
                if (f["round"], f.get("fight_st")) in n: n[f["round"], f["fight_st"]] += 1
            print(f"  round endings: wait at {cap.get('wait_pace') or 1:g} per drawn frame{', part of the end fast' if cap.get('ko_tail') else ''}; battle frames "
                  + ", ".join(f"R{r + 1} {'end' if s == 5 else 'wait'} {c}" for (r, s), c in sorted(n.items())))
        if "super_live" in cap:          # v4.3
            on = [n for n, k in (("super-live", "super_live"), ("last-ko", "last_ko_tail"), ("after-match", "after_match")) if cap.get(k)]
            print(f"  also fast: {', '.join(on) or 'nothing more'}" + "".join(f"; R{x['round']} at normal speed from {x['stage_timer']}"
                  + (" (gauge not readable)" if x.get("why") == "gauge" else "") for x in cap.get("slowed") or []))
        if cap.get("top_slot"): print(f"  highest projectile slot used: {cap['top_slot']}")
        for x in problems: print("  PROBLEM", x)
        for x in notes: print("  note", x)
    sys.exit(1 if bad else 0)
