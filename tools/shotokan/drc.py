"""2MK~Drive Rush break-even (2026-12-16; ported from work\\drc-2026-12-04\\drc_rate.py and winsplit.py, shog's question of
2026-12-04; queued in work\\proposals\\concept-ideas.md, requested by shotokan-coaching).

A cancellable 2MK can't be hit-confirmed, so 2MK~Drive Rush is a 3-bar commitment made before the player knows whether 2MK
hit: on hit it's a combo, on block it's pressure. Per character: how often the cancel became a combo, what each outcome is
worth, what a Drive bar buys in that character's other combos, and the combo rate needed to break even.

  cancels      events rows of type combo / pressure / whiff drive rush cancel whose note starts "from 2MK" (the analyzer's
               Drive Rush classes), excluded sets left out
  combo value  a hit with starter 2MK, no super, 2.5+ Drive bars spent: its damage + dealt minus taken over the next 1-6 s
  pressure     a pressure or whiff cancel: dealt minus taken over the next 0-4 s
  plain block  a blocked 2MK (press_outcomes) with no 2MK cancel at that second or the one before: dealt minus taken over
               the next 0-4 s (250 when the character has under 10); a plain 2MK hit = base damage (base_damage.json, 500
               when missing) + the plain block value (estimated: a lone 2MK hit isn't stored apart)
  d_hit        combo value - plain 2MK hit; d_block = pressure value - plain block
  bar          per starter, the median combo damage with 3 bars of Drive (2.5-3.5) against none (2+ hits, no super), /3,
               weighted by the smaller sample (starters with 5+ each); the character's own value from 30+ weight, else the
               pooled value over every character (marked * in reports)
  break-even   the combo rate p where p x d_hit + (1 - p) x d_block = 3 x bar: be_damage at the bar value, be_margin at 1.5x
               it (Drive also pays for parries and burnout safety); clamped to 0-1; none when d_hit <= d_block
  verdict      Efficient (rate >= be_margin), Pays at full Drive (>= be_damage), Below break-even
  win split    player-sets (decided, not excluded) with 3+ cancels, by their combo rate against the character's break-evens:
               set win rate per bucket (above margin / between / below damage)

The round timer is in whole seconds, so the follow-up windows are approximate. Characters under MIN_CANCELS cancels are left
out of the rows and the break-even file (their cancels still count toward the pooled bar value). `exclude` (player ids)
removes those players' cancels, combos and blocked 2MKs everywhere (the bias check "without the player in focus").

  load(con, set_key=None)                      -> the rows the model reads (one set's with set_key, excluded or not)
  items(D, exclude=())                         -> the samples (cancel / combo / bar / plain): one definition for the model
                                                  and the per-set counters
  model(con, exclude=(), min_cancels=20, only=None) -> {pool_bar, rows, left_out, cancels}; only: (set_key, player_id)
                                                  pairs to keep (a report comparison group: every sample, bar value included)
  win_split(con, model_result, exclude=())     -> {bucket: {n, win}}
  player_split(con, model_result, exclude=(), char=None, min_cancels=20) -> [per player and character]
  breakeven(model_result)                      -> the tools\\drc_breakeven.json dict (read by shared_core_analyze.py on
                                                  every review: keys rate, be_damage, be_margin, attempts, bar, d_hit, d_block, _note)
  write(model_result, path=BE_FILE)            backs the file up (<file>.bak-<date>-<HHMM>) and writes it
  patch_models(model_result) / for_patch(be, char, patch)  (T-105) the model per patch, written to the file's `_patches`
                                                  (and `_patch_order`); the analyzer reads a set's patch entry with for_patch:
                                                  the newest patch at or before the set's with 20+ cancels, marked stale when older

  compute(con, set_key) / store(con, set_key)  the per-set counters drc_* (T-47, 2026-12-16; the ingest step `drc`, after
                                                  `extras`, which writes press_outcomes) into set_stats / game_stats: drc_n,
                                                  drc_combo / drc_pressure / drc_whiff, drc_press_n + drc_press_value,
                                                  drc_combo_n + drc_combo_dmg + drc_combo_value, drc_plain_n + drc_plain_value
                                                  (registry drc_2mk_*). The bar value and the break-even stay pooled per
                                                  character: medians don't sum per set.
  backfill(db, only=None)                      every set from the stored rows (no captures needed)
  band_split(con, res, char=None, pooled=False, min_cancels=20) -> per character (or pooled) and MR band / notables: combo
                                                  rate from the stored counters (game_stats) against the character's break-even

  py tools\\cli.py recount drc [--write] [--exclude-player CFN|NAME ...] [--min N] [--players [MIN]] [--bands [CHAR]] [--out FILE]
  py tools\\cli.py drc backfill [--set KEY]
"""
import collections as C
import datetime as _dt
import json, os, shutil, statistics as S, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

BE_FILE = os.path.join(TOOLS, 'drc_breakeven.json')
TYPES = ('combo drive rush cancel', 'pressure drive rush cancel', 'whiff drive rush cancel')
MIN_CANCELS = 20        # characters with fewer cancels are left out (Lily, Dhalsim on 2026-12-16)
HINT = 60               # under this many cancels a character's row is a hint
SET_MIN = 3             # win split: player-sets with 3+ cancels
MARGIN = 1.5            # be_margin values a bar 1.5x its combo damage
BARS = 3                # a Drive Rush cancel costs 3 bars
PLAIN_MIN, PLAIN_DEFAULT, BASE_DEFAULT = 10, 250, 500
BAR_MIN_STARTER, BAR_MIN_OWN = 5, 30
VERDICTS = ('Efficient', 'Pays at full Drive', 'Below break-even')
SUPER_JUMP_CHARS = {'C.Viper': 'C. Viper'}   # Drive goes to super jump cancels, so 2MK~Drive Rush is rare (2026-12-16 fix)


def load(con, set_key=None):
    """Everything the model reads, in one pass per table. set_key: one set's rows only (the ingest step), excluded or not
    (the per-set counters are stored for every set; readers leave excluded sets out)."""
    if set_key:
        excl = set()
        rids = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key = ?', (set_key,))]
        gq, ga = 'SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ?', (set_key,)
        hw, ew = ' WHERE set_key = ?', ' AND set_key = ?'
        bq = (f"SELECT set_key, replay_id, player_id, round, round_timer, character FROM press_outcomes WHERE move = '2MK' AND outcome = 'blocked' "
              f"AND replay_id IN ({','.join('?' * len(rids))})", tuple(rids))
    else:
        excl = {r[0] for r in con.execute("SELECT set_key FROM sets WHERE coalesce(excluded, '') != ''")}
        gq, ga = 'SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games', ()
        hw = ew = ''
        bq = ("SELECT set_key, replay_id, player_id, round, round_timer, character FROM press_outcomes WHERE move = '2MK' AND outcome = 'blocked'", ())
    sa = (set_key,) if set_key else ()
    ch = {}
    for rid, a, b, ca, cb in con.execute(gq, ga):
        ch[(rid, a)] = ca; ch[(rid, b)] = cb
    hits = C.defaultdict(list)
    for row in con.execute('SELECT replay_id, round, round_timer, attacker_id, victim_id, damage, starter, drive_spent, super_spent, '
                           'hits_in_combo, set_key FROM hits' + hw, sa):
        if row[10] not in excl: hits[(row[0], row[1])].append(row)
    q = ','.join('?' * len(TYPES))
    ev = [r for r in con.execute(f"SELECT set_key, replay_id, round, round_timer, player_id, type FROM events "
                                 f"WHERE note LIKE 'from 2MK%' AND type IN ({q}){ew}", TYPES + sa) if r[0] not in excl]
    blocked = [r for r in con.execute(*bq) if r[0] not in excl] if bq[1] or not set_key else []
    patch, order = {}, []
    if not set_key:   # T-105: each set's patch and the go-live order, for the per-patch break-evens (breakeven())
        try:
            patch = dict(con.execute('SELECT set_key, patch FROM sets'))
            order = [v for v, in con.execute('SELECT version FROM patches WHERE go_live_utc IS NOT NULL ORDER BY go_live_utc, version')]
        except Exception:
            patch, order = {}, []
    return dict(excl=excl, ch=ch, hits=hits, events=ev, blocked=blocked, patch=patch, patch_order=order)


def _net(D, rid, rnd, t, pid, a, b):
    """Damage pid dealt minus took with round timer in (t - b, t - a]."""
    d = k = 0
    for r in D['hits'][(rid, rnd)]:
        if t - b < r[2] <= t - a:
            if r[3] == pid: d += r[5]
            elif r[4] == pid: k += r[5]
    return d - k


def _barval(x):
    g = w = 0
    for key in list(x):
        if key.startswith('bar_') and key.endswith('_0'):
            st = key[4:-2]; z, t3 = x[key], x.get(f'bar_{st}_3', [])
            if len(z) >= BAR_MIN_STARTER and len(t3) >= BAR_MIN_STARTER:
                m = min(len(z), len(t3)); g += (S.median(t3) - S.median(z)) / BARS * m; w += m
    return (g / w, w) if w else (None, 0)


def verdict(rate, be_damage, be_margin):
    if be_damage is None: return 'unclear'
    return VERDICTS[0] if rate >= be_margin else VERDICTS[1] if rate >= be_damage else VERDICTS[2]


def items(D, exclude=()):
    """The model's samples, one definition for the pooled model and the per-set counters (store / backfill):
      ('cancel', set_key, replay_id, player_id, char, kind, value)  a 2MK cancel; kind combo / pressure / whiff, value = dealt
                                                                    minus taken over the next 0-4 s (None for combo)
      ('combo', set_key, replay_id, player_id, char, damage, value) a hit with starter 2MK, no super, 2.5+ bars: its damage, and
                                                                    damage + dealt minus taken over the next 1-6 s
      ('bar', set_key, replay_id, player_id, char, key, damage)     a combo sample for the bar value (key bar_<starter>_<0|3>)
      ('plain', set_key, replay_id, player_id, char, None, value)   a blocked 2MK with no cancel at that second or the one before
    char is None when the games row doesn't name it (the cancel still counts against plain blocks)."""
    ex = set(exclude or ())
    drc = set()
    for sk, rid, rnd, t, pid, typ in D['events']:
        if pid in ex: continue
        drc.add((rid, rnd, t)); kind = typ.split()[0]
        yield ('cancel', sk, rid, pid, D['ch'].get((rid, pid)), kind, None if kind == 'combo' else _net(D, rid, rnd, t, pid, 0, 4))
    for L in D['hits'].values():
        for rid, rnd, t, a, v, dmg, st, ds, ss, n, sk in L:
            cc = D['ch'].get((rid, a))
            if not cc or a in ex: continue
            k = 0 if not ds else 3 if 2.5 <= ds <= 3.5 else None
            if not ss and n and n >= 2 and k is not None: yield ('bar', sk, rid, a, cc, f'bar_{st}_{k}', dmg)
            if st == '2MK' and not ss and ds and ds >= 2.5: yield ('combo', sk, rid, a, cc, dmg, dmg + _net(D, rid, rnd, t, a, 1, 6))
    for sk, rid, pid, rnd, t, cc in D['blocked']:
        if pid in ex or any((rid, rnd, t - d) in drc for d in (0, 1)): continue
        yield ('plain', sk, rid, pid, cc, None, _net(D, rid, rnd, t, pid, 0, 4))


def model(con, exclude=(), min_cancels=MIN_CANCELS, _data=None, only=None):
    """The per-character break-even rows (see the module doc). _data: a load(con) result to reuse (reports cache it).
    only: a set of (set_key, player_id) to keep (a report comparison group, e.g. one MR band): every sample, the bar value
    included, comes from those player-sets (a blocked 2MK still checks every player's cancels)."""
    from shared_core_analyze import base_damage
    D = _data or load(con); ex = set(exclude or ())
    X = C.defaultdict(lambda: C.defaultdict(list))
    for typ, sk, rid, pid, cc, k, v in items(D, ex):
        if not cc or (only is not None and (sk, pid) not in only): continue
        if typ == 'cancel':
            X[cc]['events_' + k].append(1)
            if k != 'combo': X[cc][k].append(v)
        elif typ == 'bar': X[cc][k].append(v)
        elif typ == 'combo': X[cc]['combo'].append(v)
        else: X[cc]['blocked_plain'].append(v)
    allg = allw = 0
    for x in X.values():
        v, w = _barval(x)
        if v is not None: allg += v * w; allw += w
    pool = allg / allw if allw else None
    rows, left = [], {}
    for cc, x in sorted(X.items()):
        nc, npr, nw = len(x['events_combo']), len(x['events_pressure']), len(x['events_whiff'])
        n = nc + npr + nw
        if n < min_cancels:
            if n: left[cc] = n
            continue
        v, w = _barval(x); src = 'own' if v is not None and w >= BAR_MIN_OWN else 'pooled'
        if src == 'pooled': v = pool
        bd = base_damage(cc, '2MK') or BASE_DEFAULT
        bb = S.mean(x['blocked_plain']) if len(x['blocked_plain']) >= PLAIN_MIN else PLAIN_DEFAULT
        hit = S.mean(x['combo']) if x['combo'] else None
        pv = x['pressure'] + x['whiff']; press = S.mean(pv) if pv else None
        if hit is None or press is None or v is None:
            left[cc] = n; continue
        d_hit = hit - (bd + bb); d_blk = press - bb
        be = (lambda V: max(0.0, min(1.0, (BARS * V - d_blk) / (d_hit - d_blk)))) if d_hit > d_blk else (lambda V: None)
        rate = nc / n; bed, bem = be(v), be(MARGIN * v)
        rows.append(dict(char=cc, attempts=n, combos=nc, pressure=npr, whiff=nw, rate=round(rate, 3), combo_value=round(hit),
                         pressure_value=round(press), plain_block=round(bb), plain_block_n=len(x['blocked_plain']), plain_hit=round(bd + bb),
                         d_hit=round(d_hit), d_block=round(d_blk), bar=round(v), bar_src=src,
                         be_damage=None if bed is None else round(bed, 3), be_margin=None if bem is None else round(bem, 3),
                         verdict=verdict(rate, bed, bem)))
    counts = C.Counter()
    for sk, rid, rnd, t, pid, typ in D['events']:
        if pid not in ex and D['ch'].get((rid, pid)) and (only is None or (sk, pid) in only): counts[D['ch'][(rid, pid)]] += 1
    return dict(pool_bar=None if pool is None else round(pool), rows=rows, left_out=left, counts=dict(counts),
                cancels=sum(r['attempts'] for r in rows), min_cancels=min_cancels, exclude=sorted(ex), _data=D, only=only)


def _bucket(rate, r):
    if r.get('be_damage') is None: return None
    return 'above margin' if rate >= r['be_margin'] else 'between' if rate >= r['be_damage'] else 'below damage'


def _per_set(con, res, exclude=()):
    """{(set_key, player_id): [cancels, combos, char]} over the model's events (excluded players left out)."""
    D = res['_data']; ex = set(exclude or ()) | set(res['exclude']); only = res.get('only')
    N = C.defaultdict(lambda: [0, 0, None])
    for sk, rid, rnd, t, pid, typ in D['events']:
        if pid in ex or (only is not None and (sk, pid) not in only): continue
        k = N[(sk, pid)]; k[0] += 1; k[1] += typ.startswith('combo'); k[2] = k[2] or D['ch'].get((rid, pid))
    return N


def win_split(con, res, exclude=(), min_set=SET_MIN):
    """Set win rate of player-sets with min_set+ cancels, by combo rate against their character's break-evens."""
    R = {r['char']: r for r in res['rows']}
    win = dict(con.execute("SELECT set_key, winner_player_id FROM sets WHERE coalesce(excluded, '') = '' AND winner_player_id IS NOT NULL"))
    B = C.defaultdict(lambda: [0, 0])
    for (sk, pid), (n, cmb, cc) in _per_set(con, res, exclude).items():
        if sk not in win or n < min_set or cc not in R: continue
        b = _bucket(cmb / n, R[cc])
        if b: B[b][0] += 1; B[b][1] += win[sk] == pid
    return {b: dict(n=B[b][0], win=round(B[b][1] / B[b][0], 3)) for b in ('above margin', 'between', 'below damage') if B[b][0]}


def player_split(con, res, exclude=(), char=None, min_cancels=MIN_CANCELS):
    """Per player and character: sets, cancels, combo / pressure / whiff, combo rate and the verdict against the
    character's break-even; most cancels first."""
    R = {r['char']: r for r in res['rows']}
    D = res['_data']; ex = set(exclude or ()) | set(res['exclude']); only = res.get('only')
    P = C.defaultdict(lambda: dict(sets=set(), combo=0, pressure=0, whiff=0))
    for sk, rid, rnd, t, pid, typ in D['events']:
        cc = D['ch'].get((rid, pid))
        if pid in ex or not cc or (char and cc != char) or (only is not None and (sk, pid) not in only): continue
        x = P[(pid, cc)]; x['sets'].add(sk); x[typ.split()[0]] += 1
    names = dict(con.execute('SELECT player_id, name FROM players'))
    out = []
    for (pid, cc), x in P.items():
        n = x['combo'] + x['pressure'] + x['whiff']
        if n < min_cancels: continue
        r = R.get(cc); rate = x['combo'] / n
        out.append(dict(player_id=pid, name=names.get(pid, str(pid)), char=cc, sets=len(x['sets']), cancels=n, combo=x['combo'],
                        pressure=x['pressure'], whiff=x['whiff'], rate=round(rate, 3),
                        be_damage=r and r['be_damage'], be_margin=r and r['be_margin'],
                        verdict=verdict(rate, r['be_damage'], r['be_margin']) if r else 'no break-even'))
    return sorted(out, key=lambda x: (-x['cancels'], x['name']))


# ---------------------------------------------------------------- per-set counters (T-47, 2026-12-16; ingest step `drc`)

KEYS = ('drc_n', 'drc_combo', 'drc_pressure', 'drc_whiff', 'drc_press_n', 'drc_press_value', 'drc_combo_n', 'drc_combo_dmg',
        'drc_combo_value', 'drc_plain_n', 'drc_plain_value')


def compute(con, set_key, _data=None):
    """{(replay_id or None, player_id): counters} for one set (None = the whole set), from items() over load(con, set_key):
      drc_n / drc_combo / drc_pressure / drc_whiff   2MK Drive Rush cancels and their class (the analyzer's Drive Rush classes)
      drc_press_n, drc_press_value                   pressure + whiff cancels and the sum of their 0-4 s net (the pressure value)
      drc_combo_n, drc_combo_dmg, drc_combo_value    2MK-started hits with 2.5+ bars and no super: count, damage, damage + 1-6 s net
      drc_plain_n, drc_plain_value                   blocked 2MKs with no cancel at that second or the one before, the 0-4 s net
    Every player and game of the set gets every key (0 when nothing happened). The bar value (medians per starter) and the
    break-even stay pooled per character (model()); the counters are what can be summed per group."""
    D = _data or load(con, set_key)
    out = C.defaultdict(lambda: dict.fromkeys(KEYS, 0))
    for rid, p1, p2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id FROM games WHERE set_key = ?', (set_key,)):
        for p in (p1, p2):
            if p is not None: out[(None, p)]; out[(rid, p)]
    for typ, sk, rid, pid, cc, k, v in items(D):
        if typ == 'bar' or pid is None: continue
        for m in (out[(None, pid)], out[(rid, pid)]):
            if typ == 'cancel':
                m['drc_n'] += 1; m['drc_' + k] += 1
                if k != 'combo': m['drc_press_n'] += 1; m['drc_press_value'] += v
            elif typ == 'combo':
                m['drc_combo_n'] += 1; m['drc_combo_dmg'] += k; m['drc_combo_value'] += v
            else:
                m['drc_plain_n'] += 1; m['drc_plain_value'] += v
    return out


def store(con, set_key):
    """Write the set's counters into set_stats / game_stats (the ingest step `drc`). Returns {player_id: set counters}."""
    m = compute(con, set_key)
    q = ','.join('?' * len(KEYS))
    con.execute(f'DELETE FROM set_stats WHERE set_key=? AND metric IN ({q})', (set_key, *KEYS))
    rids = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE set_key=?', (set_key,))]
    con.executemany(f'DELETE FROM game_stats WHERE replay_id=? AND metric IN ({q})', [(r, *KEYS) for r in rids])   # by game: see sweeps.store
    chars = {}
    for rid, p1, p2, c1, c2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key=?', (set_key,)):
        chars[(rid, p1)] = c1; chars[(rid, p2)] = c2
    con.executemany('INSERT OR REPLACE INTO set_stats VALUES (?,?,?,?)', [(set_key, p, k, v) for (g, p), d in m.items() if g is None for k, v in d.items()])
    con.executemany('INSERT OR REPLACE INTO game_stats VALUES (?,?,?,?,?,?)', [(set_key, g, p, chars.get((g, p)), k, v) for (g, p), d in m.items()
                                                                              if g is not None and (g, p) in chars for k, v in d.items()])
    return {p: d for (g, p), d in m.items() if g is None}


def backfill(db, only=None, quiet=False):
    """Every set (or the sets whose key starts with `only`) from the stored events / hits / press_outcomes: the drc_* counters.
    Needs nothing from the captures. Back up first (the CLI does)."""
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
    return dict(sets=len(keys), **{k: round(v) for k, v in tot.items()})


# ---------------------------------------------------------------- by MR band and notables, from the stored counters

BAND_GROUPS = (('low', '<=1600 MR'), ('mid', '1601-1799 MR'), ('high', '1800+ MR'), ('unknown', 'MR unknown'),
               ('others', 'Not notable (all)'), ('notable', 'Notable'))


def _band(mr):
    """The mr-band reports' cut points (reports.sections.band, mr_band_gaps.py): 1600 and below, 1601-1799, 1800+."""
    return None if not mr else 'low' if mr <= 1600 else 'mid' if mr < 1800 else 'high'


def stored_counters(con):
    """{(set_key, player_id, char): {drc_*: sum}} from game_stats (per game, so a mid-set character switch splits), not
    excluded sets."""
    excl = {r[0] for r in con.execute("SELECT set_key FROM sets WHERE coalesce(excluded, '') != ''")}
    q = ','.join('?' * len(KEYS))
    out = C.defaultdict(C.Counter)
    for sk, pid, cc, m, v in con.execute(f'SELECT set_key, player_id, character, metric, value FROM game_stats WHERE metric IN ({q})', KEYS):
        if sk not in excl and cc: out[(sk, pid, cc)][m] += v or 0
    return out


def band_split(con, res, char=None, pooled=False, min_cancels=MIN_CANCELS, groups=None):
    """Per character (or pooled over the listed characters) and group (BAND_GROUPS: MR band at the set start, notables apart,
    as the mr-band reports): player-sets, cancels, combo rate, combo / pressure / plain-block values from the stored drc_*
    counters, against the character's break-even from `res` (model()). Pooled: the break-even is the cancel-weighted mean of
    the characters' break-evens in that group (each character's cancels against its own line). The plain-block value is None under PLAIN_MIN blocked 2MKs. Cells under min_cancels
    cancels are left out. Excluded players of `res` are left out too."""
    R = {r['char']: r for r in res['rows']}
    notable = {p for p, in con.execute("SELECT player_id FROM player_flags WHERE flag='notable'")}
    mr = {}
    for k, f, o, fm, om in con.execute('SELECT set_key, focus_player_id, opp_player_id, focus_mr_start, opp_mr_start FROM sets'):
        mr[(k, f)] = fm; mr[(k, o)] = om
    ex = set(res['exclude']); want = [g for g in BAND_GROUPS if not groups or g[0] in groups]
    T = C.defaultdict(lambda: dict(sets=set(), c=C.Counter(), w=C.Counter()))
    for (sk, pid, cc), d in stored_counters(con).items():
        if pid in ex or cc not in R or (char and cc != char) or not d['drc_n'] or (pooled and R[cc]['be_damage'] is None): continue
        nb = pid in notable
        gs = ['notable'] if nb else ['others', _band(mr.get((sk, pid))) or 'unknown']
        for g in gs:
            t = T[('all' if pooled else cc, g)]; t['sets'].add((sk, pid)); t['c'].update(d)
            if R[cc]['be_damage'] is not None:
                t['w']['n'] += d['drc_n']; t['w']['bed'] += d['drc_n'] * R[cc]['be_damage']; t['w']['bem'] += d['drc_n'] * R[cc]['be_margin']
    rows = []
    chars = ['all'] if pooled else sorted({c for c, _ in T}, key=lambda c: -R[c]['attempts'])
    for cc in chars:
        for g, lab in want:
            t = T.get((cc, g))
            if not t or t['c']['drc_n'] < min_cancels: continue
            c = t['c']; n = c['drc_n']; rate = c['drc_combo'] / n
            if pooled:
                w = t['w']; bed = w['bed'] / w['n'] if w['n'] else None; bem = w['bem'] / w['n'] if w['n'] else None
            else:
                bed, bem = R[cc]['be_damage'], R[cc]['be_margin']
            rows.append(dict(char=cc, group=g, label=lab, player_sets=len(t['sets']), cancels=int(n), combo=int(c['drc_combo']),
                             pressure=int(c['drc_pressure']), whiff=int(c['drc_whiff']), rate=round(rate, 3),
                             combo_value=round(c['drc_combo_value'] / c['drc_combo_n']) if c['drc_combo_n'] else None,
                             pressure_value=round(c['drc_press_value'] / c['drc_press_n']) if c['drc_press_n'] else None,
                             plain_block=round(c['drc_plain_value'] / c['drc_plain_n']) if c['drc_plain_n'] >= PLAIN_MIN else None,
                             be_damage=None if bed is None else round(bed, 3), be_margin=None if bem is None else round(bem, 3),
                             verdict=verdict(rate, bed, bem)))
    return rows


def _note(res):
    sj = []
    for cc, nm in SUPER_JUMP_CHARS.items():
        n = res['counts'].get(cc, 0)
        listed = any(r['char'] == cc for r in res['rows'])
        sj.append(f"{nm} has {n} 2MK Drive Rush cancels{'' if listed else ', so is not listed'}: 2MK~Drive Rush is rare for {nm} "
                  "because her Drive goes to super jump cancels (labels checked 2026-12-16)")
    left = ', '.join(f'{c} {n}' for c, n in sorted(res['left_out'].items(), key=lambda x: -x[1]) if c not in SUPER_JUMP_CHARS)
    return ("2MK Drive Rush cancel break-even combo rates per character with a cancellable 2MK (py tools\\cli.py recount drc, "
            f"shotokan/drc.py; {_dt.date.today().isoformat()}, from sf6.db, {res['cancels']:,} cancels). be_damage: break-even when a "
            "Drive bar is valued at the damage it buys in that character's combos; be_margin: at 1.5x that (Drive also pays for "
            f"defense / burnout safety). bar: that value (pooled {res['pool_bar']} where the character has too few routes). rate: the "
            f"database average. attempts under {HINT} = a hint. Left out under {res['min_cancels']} cancels: {left or 'none'}. " + '; '.join(sj) + '.')


def _entries(rows):
    out = {}
    for r in sorted(rows, key=lambda r: r['char']):
        if r['be_damage'] is None: continue   # d_hit <= d_block: no break-even (the analyzer formats these as numbers)
        out[r['char']] = dict(rate=r['rate'], be_damage=r['be_damage'], be_margin=r['be_margin'], attempts=r['attempts'], bar=r['bar'],
                              d_hit=r['d_hit'], d_block=r['d_block'])
    return out


class _OnPatch:
    """model(only=...) filter: the (set_key, player_id) pairs of sets on one patch (T-105)."""
    def __init__(self, patch_of, version):
        self.patch_of, self.version = patch_of, version

    def __contains__(self, key):
        return self.patch_of.get(key[0]) == self.version


def patch_models(res):
    """{version: model result} for every patch with sets (T-105), from the same data, exclusions and minimum as res; a 'mixed'
    set (games on two patches) counts only in the pooled model. Empty when res was built from one set or a group."""
    D = res['_data']
    if res.get('only') is not None or not D.get('patch'):
        return {}
    vs = [v for v in D.get('patch_order') or [] if v in set(D['patch'].values())]
    return {v: model(None, exclude=res['exclude'], min_cancels=res['min_cancels'], _data=D, only=_OnPatch(D['patch'], v)) for v in vs}


def breakeven(res):
    """The break-even file: per character the pooled entry (every patch, as before T-105), plus `_patches` {version:
    {character: entry}} from each patch's sets alone (characters with MIN_CANCELS+ cancels on that patch) and `_patch_order`
    (oldest first). Readers pick a patch's entry with for_patch()."""
    out = {'_note': _note(res)}
    out.update(_entries(res['rows']))
    pm = patch_models(res)
    if pm:
        out['_patch_order'] = list(res['_data'].get('patch_order') or [])
        out['_patches'] = {v: _entries(m['rows']) for v, m in pm.items()}
    return out


def for_patch(be, char, patch):
    """(entry, basis, stale) for a character on a patch (T-105, grill P2 / P4; the combo libraries' rule): the entry of the
    newest patch at or before `patch` that has the character, stale when that is an older patch (not enough 2MK cancels
    since the patch: might have changed); a patch newer than the file counts as after every listed one. Without per-patch
    entries for the character (or patch None): the pooled entry, basis None, not stale. (None, None, False) when absent."""
    pooled = be.get(char)
    per = {v: d[char] for v, d in (be.get('_patches') or {}).items() if char in d}
    if patch is None or not per:
        return pooled, None, False
    order = list(be.get('_patch_order') or [])
    idx = lambda v: order.index(v) if v in order else len(order)
    cand = [v for v in per if idx(v) <= idx(patch)]
    if not cand:
        return pooled, None, False   # the character has entries only on later patches: the pooled one, unmarked
    basis = max(cand, key=idx)
    return per[basis], basis, basis != patch


def write(res, path=BE_FILE):
    """Back the break-even file up (<file>.bak-<date>-<HHMM>, beside it) and write the new one. Returns (backup, path)."""
    bak = None
    if os.path.exists(path):
        bak = f"{path}.bak-{_dt.datetime.now().strftime('%Y-%m-%d-%H%M')}"
        shutil.copy2(path, bak)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(breakeven(res), f, indent=1, ensure_ascii=False)
    return bak, path


def _pc(x):
    return '-' if x is None else f'{round(x * 100)}%'


def text(res, ws, players=None, old=None, bands=None):
    """The recount as text: per character (with the change against the current file when given), the win split, players,
    and band_split() rows when given."""
    L = [f"{res['cancels']:,} 2MK Drive Rush cancels, {len(res['rows'])} characters (min {res['min_cancels']}); pooled bar value {res['pool_bar']}"
         + (f"; without player ids {res['exclude']}" if res['exclude'] else '')]
    L.append(f"{'char':10} {'n':>5} {'rate':>5} {'combo':>6} {'press':>6} {'plain':>6} {'d_hit':>6} {'d_blk':>6} {'bar':>5} {'BE dmg/margin':>13}  verdict"
             + ('   (file: rate, BE)' if old else ''))
    for r in sorted(res['rows'], key=lambda r: -r['attempts']):
        o = (old or {}).get(r['char'])
        was = f"   (was {_pc(o['rate'])}, {_pc(o['be_damage'])} / {_pc(o['be_margin'])}, n {o['attempts']})" if o else ('   (new)' if old else '')
        L.append(f"{r['char']:10} {r['attempts']:>5} {_pc(r['rate']):>5} {r['combo_value']:>6} {r['pressure_value']:>6} {r['plain_block']:>6} "
                 f"{r['d_hit']:>+6} {r['d_block']:>+6} {str(r['bar']) + ('*' if r['bar_src'] == 'pooled' else ''):>5} "
                 f"{_pc(r['be_damage']) + ' / ' + _pc(r['be_margin']):>13}  {r['verdict']}{' (hint)' if r['attempts'] < HINT else ''}{was}")
    if old:
        gone = sorted(set(k for k in old if not k.startswith('_')) - {r['char'] for r in res['rows']})
        if gone: L.append('in the current file, not in this recount: ' + ', '.join(gone))
    L.append('left out (under min): ' + (', '.join(f'{c} {n}' for c, n in sorted(res['left_out'].items(), key=lambda x: -x[1])) or 'none')
             + '; ' + ', '.join(f"{nm} {res['counts'].get(c, 0)}" for c, nm in SUPER_JUMP_CHARS.items()) + ' (super jump cancels)')
    L.append(f'win split (player-sets with {SET_MIN}+ cancels): ' + ', '.join(f"{b} {v['n']} sets, won {_pc(v['win'])}" for b, v in ws.items()))
    if players:
        L.append('')
        L.append(f"{'player':22} {'char':10} {'sets':>4} {'n':>5} {'combo':>5} {'press':>5} {'whiff':>5} {'rate':>5}  verdict")
        for p in players:
            L.append(f"{p['name'][:22]:22} {p['char']:10} {p['sets']:>4} {p['cancels']:>5} {p['combo']:>5} {p['pressure']:>5} {p['whiff']:>5} {_pc(p['rate']):>5}  {p['verdict']}")
    if bands is not None:
        L.append('')
        L.append('by MR band at the set start (notables apart), from the stored drc_* counters (game_stats; sets ingested or backfilled since T-47):')
        L.append(f"{'char':10} {'group':18} {'p-sets':>6} {'n':>5} {'rate':>5} {'combo':>6} {'press':>6} {'plain':>6} {'BE dmg/margin':>13}  verdict")
        for r in bands:
            L.append(f"{r['char']:10} {r['label']:18} {r['player_sets']:>6} {r['cancels']:>5} {_pc(r['rate']):>5} "
                     f"{'-' if r['combo_value'] is None else r['combo_value']:>6} {'-' if r['pressure_value'] is None else r['pressure_value']:>6} "
                     f"{'-' if r['plain_block'] is None else r['plain_block']:>6} {_pc(r['be_damage']) + ' / ' + _pc(r['be_margin']):>13}  "
                     f"{r['verdict']}{' (hint)' if r['cancels'] < HINT else ''}")
        if not bands: L.append('(no stored drc_* counters: run `cli.py drc backfill`, or wait for the next re-ingest)')
    return '\n'.join(L)
