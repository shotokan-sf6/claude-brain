r"""Slides as their own move class (T-37, shog approved 2026-12-16; spec in work\proposals\concept-ideas.md, "Slides as their
own move class").

  mark(dry=False)              -> {stem: {move: entry}}; writes `slide` / `slide_note` into tools\frame_data\<char>.json
  slides_of(char) / is_slide   -> the character's slides (the analyzer's move labels: 3HP, 3HK, 3MK)
  compute(con, set_key)        -> {(replay_id or None, player_id): counters} for the set (None = the whole set)
  store(con, set_key)          -> writes the counters into set_stats / game_stats (the ingest step `slides`)
  backfill(db, only=None)      -> every set (or one) from the database
  table(con)                   -> text: per character, slides per round and their outcomes

**Which moves are slides.** Marked independently of `sweep` (shotokan/sweeps.py), so a move can be a slide, a sweep, or
both (shog, 2026-12-16: "there will be some overlap"). The list (`SLIDES`), checked against the SuperCombo notes via FAT
(work\fat-framedata-2026-12-16\SF6FrameData.json, `extraInfo`):
  slide and sweep  Blanka 3HP (Amazon River Run, "far range slide"), Elena 3HK (Slide), M. Bison 3HK (Hover Kick, "full-screen
                   slide"), Manon 3HK (Tomoe Derriere; shog's word: the wiki says "not a low attack, despite looking like a
                   slide"), Dhalsim 2HK (slide; also labelled 3HK by the analyzer, the same move: Dhalsim has no 3HK)
  slide only       Kimberly 3MK (Water Slicer Slide; no knockdown, so not a sweep); Dhalsim 2LK / 2MK (his LK and MK slides,
                   also labelled 3LK / 3MK; shog, 2026-12-16)
Not slides (shog, 2026-12-16): JP 3HP; A.K.I. Sinister Slide (functions differently).
Manon 3HK confirmed by shog (2026-12-16). `PENDING` is empty.

**The counters** (per player, set and game; DB only):
  from press_outcomes (decision presses: the opponent not being hit or knocked down, so slides inside combos don't count)
    sl_n                every slide pressed
    sl_hit              its first outcome was a hit (clean hit, counter hit, punish counter)
    sl_blocked          blocked;  sl_parried  Drive Parried
    sl_whiffed          nothing connected (whiffed / nothing, whiff punished, got hit after)
    sl_whiff_punished   whiffed and punished (whiff punished, got hit after: hit within 25 frames after the slide ended)
    sl_stuffed          the slide was hit before it ended (got clean hit / counter hit / punish counter / reversal)
    sl_neutral          pressed in neutral (ctx 'neutral close / mid / far')
  from punish_windows (a blocked slide that left a window of -5 or worse), matched to a blocked slide press above (same game,
  player, round and move, round timer within 1 s; slides blocked inside a string or on oki aren't decision presses)
    sl_blk_windows      such windows;  sl_blk_punished  the defender punished it
    sl_punished         sl_whiff_punished + sl_blk_punished
  from hits: the whiff punishes started with a slide are the sweeps step's `wp_slide` (sweeps.compute reads this list).
Registry (group Neutral): slides (per round), slide_hit_pct, slide_blocked_pct, slide_whiffed_pct, slide_stuffed_pct,
slide_punished_pct, slide_neutral_pct, whiff_punish_slide_pct.
"""
import collections as C
import json, os, re

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME_DATA = os.path.join(TOOLS, 'frame_data')

# frame_data stem -> {analyzer label: the frame-data move it is}; overlap with sweeps.py is looked up, not repeated
SLIDES = {
    'blanka': {'3HP': '3HP'},
    'dhalsim': {'2HK': '2HK', '3HK': '2HK', '2LK': '2LK', '3LK': '2LK', '2MK': '2MK', '3MK': '2MK'},   # 3xK: the analyzer's labels when pressed down-forward (Dhalsim has no 3xK; likely). 2LK / 2MK: shog 2026-12-16
    'elena': {'3HK': '3HK'},
    'kimberly': {'3MK': '3MK'},
    'mbison': {'3HK': '3HK'},
    'manon': {'3HK': '3HK'},
}
PENDING = {   # candidates for shog to confirm; not counted
}
NAMED = {'aki': 'A.K.I.', 'deejay': 'Dee Jay', 'ehonda': 'E. Honda', 'mbison': 'M. Bison', 'cviper': 'C. Viper', 'chunli': 'Chun-Li', 'jp': 'JP'}
NOTE = ("slide: moves marked as slides (shog, 2026-12-16, T-37), independent of `sweep`: Blanka 3HP, Dhalsim 2HK (analyzer label 3HK "
        "too), Elena 3HK, Kimberly 3MK, M. Bison 3HK, Manon 3HK. Per analyzer label: move (the frame-data move it is), sweep (also a "
        "sweep in `sweep`). Dhalsim 2LK / 2MK added (shog, 2026-12-16). Written by shotokan/slides.py (cli.py slides mark).")
KEYS = ('sl_n', 'sl_hit', 'sl_blocked', 'sl_parried', 'sl_whiffed', 'sl_whiff_punished', 'sl_stuffed', 'sl_neutral',
        'sl_blk_windows', 'sl_blk_punished', 'sl_punished')
HIT = ('clean hit', 'counter hit', 'punish counter')
WHIFF = ('whiffed / nothing', 'whiff punished', 'got hit after')
WHIFF_PUNISHED = ('whiff punished', 'got hit after')
STUFFED = ('got clean hit', 'got counter hit', 'got punish counter', 'got reversal')


def _norm(c):
    return re.sub(r'[^a-z0-9]', '', (c or '').lower())


def char_name(stem):
    return NAMED.get(stem) or stem.capitalize()


def mark(dry=False):
    """Write `slide` ({label: {move, sweep}}) and `slide_note` into the slide characters' frame_data files (and drop a stale
    `slide` key elsewhere). Returns {stem: {label: entry}}."""
    from . import sweeps
    done = {}
    for stem in sweeps.stems():
        p = os.path.join(FRAME_DATA, stem + '.json')
        fd = json.load(open(p, encoding='utf-8'))
        sw = (fd.get('sweep') or {})
        want = {lab: dict(move=mv, sweep=mv in sw or lab in sw) for lab, mv in SLIDES.get(stem, {}).items()}
        if want: done[stem] = want
        if dry: continue
        if want and (fd.get('slide') != want or fd.get('slide_note') != NOTE):
            fd['slide'] = want; fd['slide_note'] = NOTE
        elif not want and ('slide' in fd or 'slide_note' in fd):
            fd.pop('slide', None); fd.pop('slide_note', None)
        else:
            continue
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(fd, f, ensure_ascii=False, indent=1)
    _CACHE.clear()
    return done


_CACHE = {}


def slides_of(char):
    """{label: frame-data move} marked in frame_data for a character (game or file name); falls back to SLIDES."""
    stem = _norm(char)
    if stem not in _CACHE:
        sl = None
        try: sl = json.load(open(os.path.join(FRAME_DATA, stem + '.json'), encoding='utf-8')).get('slide')
        except (OSError, ValueError): pass
        _CACHE[stem] = {k: e.get('move', k) for k, e in sl.items()} if sl else dict(SLIDES.get(stem, {}))
    return _CACHE[stem]


def is_slide(char, move):
    return (move or '') in slides_of(char)


def compute(con, set_key):
    out = C.defaultdict(lambda: dict.fromkeys(KEYS, 0))
    games = con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key=?', (set_key,)).fetchall()
    chars = {}
    for rid, p1, p2, c1, c2 in games:
        chars[(rid, p1)] = c1; chars[(rid, p2)] = c2
        for p in (p1, p2):
            if p is not None: out[(None, p)]; out[(rid, p)]

    def add(rid, p, k, n=1):
        out[(None, p)][k] += n; out[(rid, p)][k] += n
    rq = ','.join('?' * len(games))   # by replay_id: press_outcomes has no set_key index (a set_key filter scans 390,000 rows per set)
    blocked = C.defaultdict(list)   # (replay, player, round, move) -> round timers of blocked slide presses, for the punish windows
    for rid, p, ch, ctx, mv, oc, rnd, tm in con.execute(f'SELECT replay_id, player_id, character, ctx, move, outcome, round, round_timer FROM press_outcomes '
                                                        f'WHERE replay_id IN ({rq})', [g[0] for g in games]):
        if not is_slide(ch or chars.get((rid, p)), mv): continue
        add(rid, p, 'sl_n')
        if oc in HIT: add(rid, p, 'sl_hit')
        elif oc == 'blocked': add(rid, p, 'sl_blocked'); blocked[(rid, p, rnd, mv)].append(tm)
        elif oc == 'parried': add(rid, p, 'sl_parried')
        elif oc in STUFFED: add(rid, p, 'sl_stuffed')
        if oc in WHIFF: add(rid, p, 'sl_whiffed')
        if oc in WHIFF_PUNISHED: add(rid, p, 'sl_whiff_punished')
        if (ctx or '').startswith('neutral'): add(rid, p, 'sl_neutral')
    # a block-punish window counts only when it belongs to one of those blocked decision presses (same game, player, round and
    # move, round timer within 1 s): a slide blocked inside a string or on oki isn't in sl_n, so it can't be in its punished share
    for rid, att, ach, mv, res, rnd, tm in con.execute('SELECT replay_id, attacker_id, attacker_char, move, result, round, round_timer FROM punish_windows WHERE set_key=?', (set_key,)):
        if not is_slide(ach or chars.get((rid, att)), mv): continue
        ts = blocked.get((rid, att, rnd, mv)) or []
        hit = next((t for t in ts if t is not None and tm is not None and abs(t - tm) <= 1), None)
        if hit is None: continue
        ts.remove(hit)
        add(rid, att, 'sl_blk_windows')
        if res == 'punished': add(rid, att, 'sl_blk_punished')
    for d in out.values():
        d['sl_punished'] = d['sl_whiff_punished'] + d['sl_blk_punished']
    return out, chars


def store(con, set_key):
    m, chars = compute(con, set_key)
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key=? AND metric IN ({q})', (set_key, *KEYS))
    rids = {g for g, p in m if g is not None}
    con.executemany(f'DELETE FROM game_stats WHERE replay_id=? AND metric IN ({q})', [(r, *KEYS) for r in rids])   # by game: see sweeps.store
    con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for (g, p), d in m.items() if g is None for k, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, g, p, chars.get((g, p)), k, v) for (g, p), d in m.items()
                                                                              if g is not None and (g, p) in chars for k, v in d.items()])
    return {p: d for (g, p), d in m.items() if g is None}


def backfill(db, only=None, quiet=False):
    """Every set (or one) from the database: the sl_* counters (and the sweeps step's wp_slide, which reads this list). Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE, sweeps
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    tot = C.Counter()
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        for d in store(con, k).values(): tot.update(d)
        for d in sweeps.store(con, k).values(): tot['wp_slide'] += d['wp_slide']; tot['wp_hits'] += d['wp_hits']
        _chunk(con)
        if n % 500 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(sets=len(keys), **tot)


def table(con):
    """Per slide character: slides per round and the outcome shares, pooled over non-excluded sets (game_stats by character)."""
    T = C.defaultdict(C.Counter)
    q = ','.join('?' * (len(KEYS) + 3))
    for ch, metric, v in con.execute(f"SELECT gs.character, gs.metric, SUM(gs.value) FROM game_stats gs JOIN sets s ON s.set_key = gs.set_key "
                                     f"WHERE COALESCE(s.excluded,'') = '' AND gs.metric IN ({q}) GROUP BY 1, 2", (*KEYS, 'rounds', 'wp_slide', 'wp_hits')):
        if ch and _norm(ch) in SLIDES: T[ch][metric] += v or 0
    pct = lambda a, b: f'{100 * a / b:.1f}%' if b else '-'
    L = ['Slides (T-37): decision presses of each character\'s slides and their first outcome', '',
         '| Character | Slides | Per round | Hit | Blocked | Whiffed | Stuffed | Punished | In neutral | Whiff punishes with a slide |', '|---|---|---|---|---|---|---|---|---|---|']
    for ch in sorted(T):
        t = T[ch]; n = t['sl_n']
        L.append(f"| {ch} ({', '.join(slides_of(ch))}) | {int(n):,} | {t['sl_n'] / t['rounds']:.2f} | {pct(t['sl_hit'], n)} | {pct(t['sl_blocked'], n)} | "
                 f"{pct(t['sl_whiffed'], n)} | {pct(t['sl_stuffed'], n)} | {pct(t['sl_punished'], n)} | {pct(t['sl_neutral'], n)} | "
                 f"{int(t['wp_slide'])} of {int(t['wp_hits'])} ({pct(t['wp_slide'], t['wp_hits'])}) |" if t['rounds'] else f'| {ch} | {int(n)} | - |')
    return '\n'.join(L)
