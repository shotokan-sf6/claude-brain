"""Sweeps (2026-12-16, shog approved via Discord; the list from satorha; spec in work\\proposals\\concept-ideas.md, "Sweep
marker in frame_data").

  mark(dry=False)               -> {char: [moves]}, writes `sweep` / `sweep_note` into tools\\frame_data\\<char>.json and
                                   returns the marked moves; non_knockdown() lists the approved ones that don't knock down
  is_sweep(char, move)          -> True / False (the analyzer's move label: 2HK, 3HP, 1HK)
  compute(con, set_key)         -> {(replay_id or None, player_id): counters} for the set (None = the whole set)
  store(con, set_key)           -> writes the counters into set_stats / game_stats (the ingest step `sweeps`)
  backfill(db, only=None)       -> every set (or one) from the database
  table(con)                    -> text: the sweep share of whiff punishes by MR band, 2HK only vs the approved list

**Which moves are sweeps.** Every character's 2HK except A.K.I.'s and Ed's, plus (shog, 2026-12-16): A.K.I. 2HP, Arjun
2MP, Blanka 3HP (slide), Dee Jay 2MK, Dhalsim 1HK and Dhalsim 2HK (slide), Ed 2HP, Elena 3HK (slide), JP 3HP (cane sweep;
JP 2HK is his leg sweep), M. Bison 3HK (slide), Manon 3HK (slide). Dee Jay 3HK was withdrawn and Kimberly 3MK (a slide that
doesn't knock down) stays out. A.K.I. 2HK (0 on hit) and Ed 2HK (-1 on hit, a cancellable poke) don't knock down and are
not sweeps (shog, 2026-12-16: their sweeps are 2HP). Slides carry `slide: true`. Each entry also records whether the wiki's
frame data (frame_data `hit`, its knockdown column, pulled 2026-12-01) says the move knocks down on a normal hit;
non_knockdown() lists any marked one that doesn't.
The marker lives in frame_data only (frame_data isn't copied to the repos by `code sync`).

**The metric.** A whiff punish is a `hits` row with the lens 'Whiff punished' (the analyzer's damage lens: the victim was
hit while recovering from a whiffed move, or a counter-hit at mid range that turned out to be a punish counter). Punished
throws and throw techs are not whiff punishes (shog, 2026-12-12): they have their own lenses since 2026-12-26 (revlens.throw_lens),
and a row still stored with the old lens is left out by its victim_move. The
attacker gets `wp_hits`, and `wp_sweep` when the combo's starter is one of the attacker character's sweeps; `wp_slide` when it
is one of the character's slides (shotokan/slides.py's list since 2026-12-16, T-37: a slide need not be a sweep). Registry `whiff_punish_sweep_pct` = wp_sweep / wp_hits (pooled). Per set (set_stats) and per game
(game_stats, so a character split works). Database only: rerun `backfill` after the marks change.
Since T-61 (2026-12-16) only games whose capture has the counter flags count (shotokan/counterflags.py): on older captures
the punish-counter estimate misses most punish counters, so most whiff punishes there never get the lens.
"""
import collections as C
import json, os

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FRAME_DATA = os.path.join(TOOLS, 'frame_data')

# frame_data file stem -> {move: slide}; every character also gets 2HK (slide only where listed here)
EXTRA = {
    'aki': {'2HP': False},
    'arjun': {'2MP': False},
    'blanka': {'3HP': True},
    'deejay': {'2MK': False},          # Dee Jay 3HK was withdrawn (shog, 2026-12-16): not a sweep
    'dhalsim': {'1HK': False, '2HK': True},
    'ed': {'2HP': False},
    'elena': {'3HK': True},            # Elena, M. Bison and Manon 3HK added by shog, 2026-12-16 (slides)
    'jp': {'3HP': False},
    'mbison': {'3HK': True},
    'manon': {'3HK': True},
}
NO_2HK = {'aki', 'ed'}                 # A.K.I. 2HK and Ed 2HK don't knock down: not sweeps (shog, 2026-12-16; their sweeps are 2HP)
NAMED = {'aki': 'A.K.I.', 'deejay': 'Dee Jay', 'ehonda': 'E. Honda', 'mbison': 'M. Bison', 'cviper': 'C. Viper', 'chunli': 'Chun-Li', 'jp': 'JP'}
LENS = 'Whiff punished'
KEYS = ('wp_hits', 'wp_sweep', 'wp_slide')
NO_THROWS = "COALESCE(victim_move,'') NOT IN ('Throw attempt', 'Throw tech attempt')"
NOTE = ("sweep: moves marked as sweeps (shog, 2026-12-16; list from satorha): every character's 2HK except A.K.I. and Ed "
        "(their 2HK doesn't knock down; their sweep is 2HP), plus A.K.I. 2HP, Arjun 2MP, Blanka 3HP (slide), Dee Jay 2MK, "
        "Dhalsim 1HK and 2HK (slide), Ed 2HP, Elena 3HK (slide), JP 3HP, M. Bison 3HK (slide), Manon 3HK (slide); Dee Jay 3HK "
        "withdrawn, Kimberly 3MK left out (shog, 2026-12-16). Per move: slide "
        "(true for a slide), knockdown (the wiki's knockdown column in `hit`, normal hit; null when the move isn't in `hit`). "
        "Written by shotokan/sweeps.py (cli.py sweeps mark).")


def _norm(c):
    import re
    return re.sub(r'[^a-z0-9]', '', (c or '').lower())


def stems():
    return sorted(f[:-5] for f in os.listdir(FRAME_DATA)
                  if f.endswith('.json') and '_boxes' not in f and f not in ('projectile_speeds.json', 'startup_measured.json'))


def char_name(stem):
    return NAMED.get(stem) or stem.capitalize()


def wanted(stem):
    out = {} if stem in NO_2HK else {'2HK': False}
    out.update(EXTRA.get(stem, {}))
    return out


def mark(dry=False):
    """Write `sweep` ({move: {slide, knockdown}}) and `sweep_note` into every frame_data file. Returns {stem: {move: entry}}."""
    done = {}
    for stem in stems():
        p = os.path.join(FRAME_DATA, stem + '.json')
        fd = json.load(open(p, encoding='utf-8'))
        hit = fd.get('hit') or {}
        sw = {}
        for mv, slide in wanted(stem).items():
            h = hit.get(mv)
            sw[mv] = dict(slide=slide, knockdown=(bool(h[2]) if isinstance(h, (list, tuple)) and len(h) > 2 else None))
        done[stem] = sw
        if dry or (fd.get('sweep') == sw and fd.get('sweep_note') == NOTE):
            continue
        fd['sweep'] = sw; fd['sweep_note'] = NOTE
        with open(p, 'w', encoding='utf-8') as f:
            json.dump(fd, f, ensure_ascii=False, indent=1)
    _CACHE.clear()
    return done


def non_knockdown(marks=None):
    """[(character, move, why)] for marked sweeps the wiki doesn't list as a knockdown on a normal hit."""
    marks = marks or mark(dry=True)
    out = []
    for stem, sw in sorted(marks.items()):
        for mv, e in sw.items():
            if e['knockdown'] is False: out.append((char_name(stem), mv, 'no knockdown on a normal hit (wiki hit column)'))
            elif e['knockdown'] is None: out.append((char_name(stem), mv, 'not in frame data `hit`: knockdown unchecked'))
    return out


_CACHE = {}


def sweeps_of(char):
    """{move: slide} marked in frame_data for a character (game or file name); falls back to the approved list."""
    stem = _norm(char)
    if stem not in _CACHE:
        p = os.path.join(FRAME_DATA, stem + '.json')
        sw = None
        try: sw = json.load(open(p, encoding='utf-8')).get('sweep')
        except (OSError, ValueError): pass
        _CACHE[stem] = {m: bool(e.get('slide')) for m, e in sw.items()} if sw else wanted(stem)
    return _CACHE[stem]


def is_sweep(char, move):
    return (move or '') in sweeps_of(char)


def _slide(char, move):
    """1 when the move is one of the character's slides (shotokan/slides.py, T-37: slides are their own class since 2026-12-16,
    so a slide that isn't a sweep, Kimberly 3MK, counts too; before that wp_slide counted only sweeps marked slide)."""
    from . import slides
    return int(slides.is_slide(char, move))


def compute(con, set_key):
    out = C.defaultdict(lambda: dict.fromkeys(KEYS, 0))
    pids = [r[0] for r in con.execute('SELECT focus_player_id FROM sets WHERE set_key=? UNION SELECT opp_player_id FROM sets WHERE set_key=?', (set_key, set_key)) if r[0] is not None]
    games = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key=?', (set_key,))]
    for p in pids:
        out[(None, p)]
        for g in games: out[(g, p)]
    from .counterflags import flagged
    fl = flagged(con, set_key=set_key)   # T-61 (2026-12-16): the lens counts punish counters, so only games with the counter flags
    for rid, att, ch, st in con.execute(f'SELECT replay_id, attacker_id, attacker_char, starter FROM hits WHERE set_key=? AND lens=? AND {NO_THROWS}', (set_key, LENS)):
        if rid not in fl: continue
        sw = sweeps_of(ch); sl = _slide(ch, st)
        for key in ((None, att), (rid, att)):
            m = out[key]; m['wp_hits'] += 1
            if (st or '') in sw: m['wp_sweep'] += 1
            m['wp_slide'] += sl
    return out


def store(con, set_key):
    m = compute(con, set_key)
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key=? AND metric IN ({q})', (set_key, *KEYS))
    # by game (the key's first column): a delete by set_key alone scans all of game_stats (4 million rows), which made the first
    # draft of migration 0013 take hours (2026-12-16)
    rids = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key=?', (set_key,))]
    con.executemany(f'DELETE FROM game_stats WHERE replay_id=? AND metric IN ({q})', [(r, *KEYS) for r in rids])
    chars = {}
    for rid, p1, p2, c1, c2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key=?', (set_key,)):
        chars[(rid, p1)] = c1; chars[(rid, p2)] = c2
    con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for (g, p), d in m.items() if g is None for k, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, g, p, chars.get((g, p)), k, v) for (g, p), d in m.items()
                                                                              if g is not None and (g, p) in chars for k, v in d.items()])
    return {p: d for (g, p), d in m.items() if g is None}


def backfill(db, only=None, quiet=False):
    """Every set (or one) from the database: the wp_* counters. Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    tot = C.Counter()
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        for d in store(con, k).values(): tot.update(d)
        _chunk(con)
        if n % 500 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(sets=len(keys), **tot)


# ---------------------------------------------------------------- the MR-band view

BANDS = (('<=1400', 0, 1400), ('1401-1600', 1401, 1600), ('1601-1799', 1601, 1799), ('1800+', 1800, 10 ** 6))


def band(mr, notable):
    if notable: return 'notable'
    if not mr: return None
    return next((b for b, lo, hi in BANDS if lo <= mr <= hi), None)


def table(con):
    """The sweep share of whiff punishes per MR band (the player's MR at the set start; notables apart), with 2HK alone
    beside it for the spec's hand count. Excluded sets are left out."""
    notable = {p for p, in con.execute("SELECT player_id FROM player_flags WHERE flag='notable'")}
    mr = {}
    for k, f, o, fm, om in con.execute("SELECT set_key, focus_player_id, opp_player_id, focus_mr_start, opp_mr_start FROM sets WHERE COALESCE(excluded,'')=''"):
        mr[(k, f)] = fm; mr[(k, o)] = om
    T = C.defaultdict(C.Counter)
    from .counterflags import flagged_sql
    for k, att, ch, st in con.execute(f'SELECT set_key, attacker_id, attacker_char, starter FROM hits h WHERE lens=? AND {NO_THROWS} AND {flagged_sql("h.replay_id")}', (LENS,)):
        if (k, att) not in mr: continue
        b = band(mr[(k, att)], att in notable)
        if not b: continue
        sw = sweeps_of(ch); st = st or ''
        t = T[b]; t['n'] += 1; t['2hk'] += st == '2HK'; t['sweep'] += st in sw; t['slide'] += bool(sw.get(st))
    L = ['Sweep share of whiff punishes (hits with the lens "Whiff punished"), by the attacker\'s MR band at the set start',
         '', '| Band | Whiff punishes | 2HK only | Sweeps (approved list) | of them slides |', '|---|---|---|---|---|']
    for b in [x[0] for x in BANDS] + ['notable']:
        t = T[b]; n = t['n'] or 1
        L.append(f"| {b} | {t['n']:,} | {100 * t['2hk'] / n:.1f}% | {100 * t['sweep'] / n:.1f}% | {t['slide']} |")
    return '\n'.join(L)
