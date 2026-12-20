"""Uncancelled 2MK (shog, 2026-12-17, after the T-71 audit; see tools\\docs\\GLOSSARY.md).

A cancellable 2MK's cancel can't be hit-confirmed, so a single 2MK pressed in neutral and not cancelled is a poke-like use
of a button that is normally an offense starter. Poke volume leaves cancellable mediums out; this counts them on their own.

  cancellable  that character's 2MK has been seen cancelled in the captures: frame_data 'cancel' from cancel_measure.py,
               the same test as the pokes table's 'cancellable' class (shared_core_turns.cancellable)
  other moves  behavior.UNCONFIRMABLE, a hand list {character: {move}} of other mediums shog names as unconfirmable
               (empty on 2026-12-17)
  neutral      neither player in hitstun, blockstun or a knockdown for the 30 frames before the press (behavior.NEUTRAL_CALM)
  cancelled    another action (special, super, Drive Rush, chained normal, jump cancel) started out of the move before it
               ended; a whiff, a 2MK that ran its recovery, or one the player got hit out of is not cancelled

The frame counts come from behavior.uncancelled() (n2mk / unc2mk in beh_cache.json, counted with the spectra's behaviour
counts). This module writes them per set and game:

  compute(con, set_key)   -> {(replay_id or None, player_id): {neutral_2mk, uncancelled_2mk}} (None = the whole set)
  store(con, set_key)     -> writes set_stats / game_stats (the ingest step `uncancelled`, after `spectra`)
  backfill(db, only=None) -> every set (or one); recounts stale behaviour counts first

Registry: `uncancelled_2mk` (a count per round). neutral_2mk is the base for a share.

  py tools\\cli.py uncancelled backfill [--set KEY]
"""
import collections as C
import os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

KEYS = ('neutral_2mk', 'uncancelled_2mk')


def compute(con, set_key, local=None):
    import spectra_backfill as BF, spectra as SP
    BF.ensure_behavior(con, set_key, local)
    names = dict(con.execute('SELECT player_id, name FROM players'))
    m = C.defaultdict(lambda: {k: 0 for k in KEYS})
    for rid, p1, p2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id FROM games WHERE set_key=?', (set_key,)).fetchall():
        b = SP.BEH.get(rid) or {}
        sides = [v for k, v in b.items() if k != '_v']   # behavior.counts keeps p1, p2 order: by side, so a renamed player still matches
        for i, pid in enumerate((p1, p2)):
            c = (sides[i] if len(sides) == 2 else b.get(names.get(pid))) or {}
            for k, src in (('neutral_2mk', 'n2mk'), ('uncancelled_2mk', 'unc2mk')):
                v = c.get(src, 0) or 0
                m[(rid, pid)][k] += v; m[(None, pid)][k] += v
    return dict(m)


def store(con, set_key, local=None):
    m = compute(con, set_key, local)
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key=? AND metric IN ({q})', (set_key, *KEYS))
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
    """Every set (or one): the behaviour counts (recounted where stale), then the counters. Back up first (the CLI does)."""
    import sqlite3
    import spectra_backfill as BF
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    if not only: BF.refresh_behavior(con)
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
