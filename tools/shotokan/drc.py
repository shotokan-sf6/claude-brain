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

  model(con, exclude=(), min_cancels=20)       -> {pool_bar, rows, left_out, cancels}
  win_split(con, model_result, exclude=())     -> {bucket: {n, win}}
  player_split(con, model_result, exclude=(), char=None, min_cancels=20) -> [per player and character]
  breakeven(model_result)                      -> the tools\\drc_breakeven.json dict (read by shared_core_analyze.py on
                                                  every review: keys rate, be_damage, be_margin, attempts, bar, d_hit, d_block, _note)
  write(model_result, path=BE_FILE)            backs the file up (<file>.bak-<date>-<HHMM>) and writes it

  py tools\\cli.py recount drc [--write] [--exclude-player CFN|NAME ...] [--min N] [--players [MIN]] [--out FILE]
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


def load(con):
    """Everything the model reads, in one pass per table."""
    excl = {r[0] for r in con.execute("SELECT set_key FROM sets WHERE coalesce(excluded, '') != ''")}
    ch = {}
    for rid, a, b, ca, cb in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games'):
        ch[(rid, a)] = ca; ch[(rid, b)] = cb
    hits = C.defaultdict(list)
    for row in con.execute('SELECT replay_id, round, round_timer, attacker_id, victim_id, damage, starter, drive_spent, super_spent, '
                           'hits_in_combo, set_key FROM hits'):
        if row[10] not in excl: hits[(row[0], row[1])].append(row)
    q = ','.join('?' * len(TYPES))
    ev = [r for r in con.execute(f"SELECT set_key, replay_id, round, round_timer, player_id, type FROM events "
                                 f"WHERE note LIKE 'from 2MK%' AND type IN ({q})", TYPES) if r[0] not in excl]
    blocked = [r for r in con.execute("SELECT set_key, replay_id, player_id, round, round_timer, character FROM press_outcomes "
                                      "WHERE move = '2MK' AND outcome = 'blocked'") if r[0] not in excl]
    return dict(excl=excl, ch=ch, hits=hits, events=ev, blocked=blocked)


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


def model(con, exclude=(), min_cancels=MIN_CANCELS, _data=None):
    """The per-character break-even rows (see the module doc). _data: a load(con) result to reuse (reports cache it)."""
    from shared_core_analyze import base_damage
    D = _data or load(con); ex = set(exclude or ())
    X = C.defaultdict(lambda: C.defaultdict(list))
    drc = set()
    for sk, rid, rnd, t, pid, typ in D['events']:
        if pid in ex: continue
        cc = D['ch'].get((rid, pid)); drc.add((rid, rnd, t))
        if not cc: continue
        kind = typ.split()[0]
        X[cc]['events_' + kind].append(1)
        if kind != 'combo': X[cc][kind].append(_net(D, rid, rnd, t, pid, 0, 4))
    for L in D['hits'].values():
        for rid, rnd, t, a, v, dmg, st, ds, ss, n, sk in L:
            cc = D['ch'].get((rid, a))
            if not cc or a in ex: continue
            k = 0 if not ds else 3 if 2.5 <= ds <= 3.5 else None
            if not ss and n and n >= 2 and k is not None: X[cc][f'bar_{st}_{k}'].append(dmg)
            if st == '2MK' and not ss and ds and ds >= 2.5: X[cc]['combo'].append(dmg + _net(D, rid, rnd, t, a, 1, 6))
    for sk, rid, pid, rnd, t, cc in D['blocked']:
        if pid in ex or any((rid, rnd, t - d) in drc for d in (0, 1)): continue
        X[cc]['blocked_plain'].append(_net(D, rid, rnd, t, pid, 0, 4))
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
        if pid not in ex and D['ch'].get((rid, pid)): counts[D['ch'][(rid, pid)]] += 1
    return dict(pool_bar=None if pool is None else round(pool), rows=rows, left_out=left, counts=dict(counts),
                cancels=sum(r['attempts'] for r in rows), min_cancels=min_cancels, exclude=sorted(ex), _data=D)


def _bucket(rate, r):
    if r.get('be_damage') is None: return None
    return 'above margin' if rate >= r['be_margin'] else 'between' if rate >= r['be_damage'] else 'below damage'


def _per_set(con, res, exclude=()):
    """{(set_key, player_id): [cancels, combos, char]} over the model's events (excluded players left out)."""
    D = res['_data']; ex = set(exclude or ()) | set(res['exclude'])
    N = C.defaultdict(lambda: [0, 0, None])
    for sk, rid, rnd, t, pid, typ in D['events']:
        if pid in ex: continue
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
    D = res['_data']; ex = set(exclude or ()) | set(res['exclude'])
    P = C.defaultdict(lambda: dict(sets=set(), combo=0, pressure=0, whiff=0))
    for sk, rid, rnd, t, pid, typ in D['events']:
        cc = D['ch'].get((rid, pid))
        if pid in ex or not cc or (char and cc != char): continue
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


def breakeven(res):
    out = {'_note': _note(res)}
    for r in sorted(res['rows'], key=lambda r: r['char']):
        if r['be_damage'] is None: continue   # d_hit <= d_block: no break-even (the analyzer formats these as numbers)
        out[r['char']] = dict(rate=r['rate'], be_damage=r['be_damage'], be_margin=r['be_margin'], attempts=r['attempts'], bar=r['bar'],
                              d_hit=r['d_hit'], d_block=r['d_block'])
    return out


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


def text(res, ws, players=None, old=None):
    """The recount as text: per character (with the change against the current file when given), the win split, players."""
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
    return '\n'.join(L)
