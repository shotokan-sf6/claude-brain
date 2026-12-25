r"""The per-patch move id map (T-114 Phase 1, T-117; shog 2026-12-17, F1 / Q1 / Q3).

The game names moves by animation, and one animation serves several strengths (every Cammy Cannon Spike plays
SPA_CANNONSPIKE_H; Spiral Arrow id 902 is the M version under an _L name). Each strength and OD version has its own action
id, though, so the id is the key. This map says, per patch and character, what each id is:

  strength   L / M / H from the Classic-side input vote at the id's starts (the last new button in the 10 frames before
             the start: shared_core_analyze's strength-from-input rule); None when the vote is split or thin
  od         True when 50%+ of the id's starts drained 2 Drive bars (the analyzer's OD rule)
  button     P / K / PK (the vote's button), for the input notation of a special
  status     pure (3+ single-button Classic votes, 80%+ on one strength), shared (3+ votes, split: one id for several
             strengths, e.g. Blanka's Electric Thunder: a special known only by such ids is one version and gets no
             strength, T-192; beside pinned ids the input decides on Classic sides), od, unknown (under 3 votes)
  votes, n, share, starts, od_share   the counts behind it (Modern-control starts are counted apart and never vote:
             Modern's special button sets the M bit whatever the strength, T-117)
  root       the chain root for a later part of a multi-part move (moveframes.py chain table), else None

File: tools\frame_data\action_ids.json (ours: measured from our captures; ships), written by `cli.py frames build`
from sf6.db move_obs. Readers: shared_core_analyze.label_capture (T-117: a special's strength from the id where the map
pins it, else on Classic sides the input, else the name's own _L / _M / _H, else none) and shotokan/moveframes.py (input
notation and labels). SHOTOKAN_ACTION_IDS overrides the path (tests point it at a temp file).

Patch for a capture: the sidecar's Buckler upload time (else its recording time) against the patches' go-lives (the seed
and known go-lives in patches.py, no database). An id the capture's patch doesn't decide is taken from the nearest older
patch that does, then the nearest newer one. Ids are stable across patches but for three characters on 20261217 (C. Viper, Ken,
Yasmine: movelabels.MOVED, T-219), whose id is looked up under the number it has on the other patch.

  load(path=None)                 the map (cached per path; {} when the file is missing)
  strength(char, raw_id, patch)   'L' / 'M' / 'H' when the map pins the id, else None
  settled(char, raw_id, patch, name)  the same where 20+ votes decide it, or fewer agree with the raw name's own letter (T-219):
                                  what the analyzer trusts over the input on Classic sides
  entry(char, raw_id, patch)      the id's entry (with 'patch' and 'carried' when taken from another patch), or None
  patch_of_replay(replay_id)      the patch a capture was played on, from its sidecar (None when unknown)
  patch_when(when)                the patch live at a time
  vote_tag(frames, side, k)       the Classic input vote at a start: 'LK', 'MP', 'PP' / 'KK' (two buttons of a kind), 'multi', 'none'
  decide(votes, starts, od_starts)  -> (strength, od, button, status, n, share, od_share): the map's rule in one place
"""
import json, os, re

MIN_VOTES = 3        # single-button Classic votes an id needs before its strength counts (F3: constants n < 3 = few samples)
SETTLED_VOTES = 20   # Classic votes that settle an id's strength on Classic sides too, whatever the input shows (T-219)
MIN_SHARE = 0.8      # share of those votes on one strength (F3: under 80% agreement = few samples; here: 'shared')
OD_SHARE = 0.5       # share of starts with a 2-bar drain that makes an id OD (the analyzer's per-id OD rule)
VOTE_WINDOW = 10     # frames before the start in which the last new button counts (shared_core_analyze, 2026-12-09)
BITS = ((0x10, 'L', 'P'), (0x20, 'M', 'P'), (0x40, 'H', 'P'), (0x80, 'L', 'K'), (0x100, 'M', 'K'), (0x200, 'H', 'K'))

_CACHE = {}
_PATCH_CACHE = {}


def default_path():
    env = os.environ.get('SHOTOKAN_ACTION_IDS')
    if env is not None:
        return env
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'frame_data', 'action_ids.json')


def load(path=None):
    p = path or default_path()
    if not p:
        return {}
    try:
        mt = os.path.getmtime(p)
    except OSError:
        return {}
    hit = _CACHE.get(p)
    if hit and hit[0] == mt:
        return hit[1]
    try:
        d = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        d = {}
    _CACHE[p] = (mt, d)
    return d


def _patch_order(m):
    return sorted((m.get('patches') or {}).keys())


def entry(char, raw_id, patch=None, path=None):
    """The map's entry for (char, raw id) on `patch` (None: the newest patch in the map). An entry the patch doesn't decide
    (status unknown, or missing) comes from the nearest older patch that decides it, then the nearest newer one, marked
    carried=True with its own patch."""
    m = load(path)
    order = _patch_order(m)
    if not order or char is None or raw_id is None:
        return None
    from . import movelabels as MV
    if patch not in order:
        older = [p for p in order if patch and p <= str(patch)]
        patch = older[-1] if older else order[0] if patch else order[-1]   # older than the map: its oldest patch (T-219)
    i = order.index(patch)
    seq = [order[i]] + order[:i][::-1] + order[i + 1:]
    first = None
    for n, p in enumerate(seq):
        i_ = MV.move_id(char, int(raw_id), order[i], p)   # a patch can move a character's ids (T-219)
        e = ((m['patches'].get(p) or {}).get(char) or {}).get('%04d' % i_) if i_ is not None else None
        if not e:
            continue
        if first is None:
            first = dict(e, patch=p, carried=n > 0)
        if e.get('status') in ('pure', 'od', 'shared'):
            return dict(e, patch=p, carried=n > 0)
    return first


def strength(char, raw_id, patch=None, path=None):
    """'L' / 'M' / 'H' when the map pins this id's strength (status pure), else None (shared, OD, unknown or not in the map)."""
    e = entry(char, raw_id, patch, path)
    if e and e.get('status') == 'pure' and e.get('strength') in ('L', 'M', 'H'):
        return e['strength']
    return None


def settled(char, raw_id, patch=None, name=None, path=None):
    """The id's strength when the votes settle it (T-219): status pure with SETTLED_VOTES+ votes on it over every patch, or fewer
    that agree with the letter in the raw name. None otherwise: the input decides on a Classic side, as before."""
    e = entry(char, raw_id, patch, path)
    if not e or e.get('status') != 'pure' or e.get('strength') not in ('L', 'M', 'H'):
        return None
    if (e.get('n') or 0) >= SETTLED_VOTES or re.search(r'_%s(_|$)' % e['strength'], name or e.get('name') or ''):
        return e['strength']
    return None


def patch_when(when):
    """The patch live at `when` (an aware datetime), by the patches' go-lives (patches.SEED / KNOWN; no database)."""
    import datetime as dt
    from . import patches as P
    lives = sorted((P.parse(P.KNOWN[v][0] if v in P.KNOWN else P.default_live(v), dt.timezone.utc), v) for v, _ in P.SEED)
    return P.patch_at(lives, when)


def patch_of_replay(replay_id):
    """The patch live when the replay was played: its sidecar's uploaded_at (Buckler), else recorded_at, against the
    patches' go-lives (patches.SEED / KNOWN; no database). None when there is no sidecar or time."""
    if not replay_id:
        return None
    if replay_id in _PATCH_CACHE:
        return _PATCH_CACHE[replay_id]
    out = None
    try:
        import paths
        from . import patches as P
        sc = os.path.join(paths.REPLAYS, f'{replay_id}.meta.json')
        if os.path.exists(sc):
            s = json.load(open(sc, encoding='utf-8'))
            when = P.parse(s.get('uploaded_at')) or P.parse(s.get('recorded_at'))
            if when:
                out = patch_when(when)
    except Exception:
        out = None
    _PATCH_CACHE[replay_id] = out
    return out


def vote_tag(frames, side, k, window=VOTE_WINDOW):
    """The input vote for a start at frame index k: the last frame in the `window` frames up to k with a new button press
    (bits that weren't held the frame before), read as strength + button ('LK'), two buttons of a kind ('PP' / 'KK': an OD
    input), 'multi' (anything else) or 'none' (no new button, or no input field)."""
    for j in range(k, max(0, k - window), -1):
        x, y = frames[j].get(side), frames[j - 1].get(side)
        if not x or not y or x.get('input') is None or y.get('input') is None:
            return 'none'
        new = x['input'] & ~y['input'] & ~0xF
        if not new:
            continue
        got = [(st, b) for bit, st, b in BITS if new & bit]
        if len(got) == 1:
            return got[0][0] + got[0][1]
        if len(got) == 2 and got[0][1] == got[1][1]:
            return got[0][1] * 2
        return 'multi'
    return 'none'


def decide(votes, starts, od_starts):
    """The map's rule for one id. votes: {tag: n} (Classic starts only); starts / od_starts: every start and those with a
    2-bar drain. Returns dict(strength, od, button, status, n, share, od_share)."""
    single = {t: n for t, n in votes.items() if re.fullmatch(r'[LMH][PK]', t)}
    by_st, by_btn = {}, {}
    for t, n in single.items():
        by_st[t[0]] = by_st.get(t[0], 0) + n
        by_btn[t[1]] = by_btn.get(t[1], 0) + n
    for t, n in votes.items():
        if t in ('PP', 'KK'):
            by_btn[t[0]] = by_btn.get(t[0], 0) + n
    n = sum(by_st.values())
    od_share = round(od_starts / starts, 3) if starts else 0.0
    top = max(by_st, key=by_st.get) if by_st else None
    share = round(by_st[top] / n, 3) if n else 0.0
    btn = None
    if by_btn:
        tot = sum(by_btn.values())
        b = max(by_btn, key=by_btn.get)
        btn = b if by_btn[b] / tot >= MIN_SHARE else 'PK'
    out = dict(strength=None, od=False, button=btn, n=n, share=share, od_share=od_share)
    if starts >= MIN_VOTES and od_share >= OD_SHARE:
        out.update(od=True, status='od')
    elif n >= MIN_VOTES and share >= MIN_SHARE:
        out.update(strength=top, status='pure')
    elif n >= MIN_VOTES:
        out.update(status='shared')
    else:
        out.update(status='unknown')
    return out
