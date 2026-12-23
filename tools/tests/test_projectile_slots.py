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
