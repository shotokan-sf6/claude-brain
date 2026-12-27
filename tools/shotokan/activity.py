r"""Active on wake-up / Active under pressure (T-250, shog 2026-12-26): how often the defender does something other than block
or wait when it is a real decision, and which kind of thing.

"Active" describes the player; it says nothing about whether the choice pays (the check is in work\t250\risk.md). Everything
comes from tables already stored (wake_ups, oki_strings, after_block, press_outcomes, round_states), no captures.

A decision (one row of events()), by situation:
  wk     a wake-up (wake_ups) with the attacker within NEAR of the defender. wake_ups' own 'far' never happens (it starts at 6
         units and the screen is 5 wide), so the distance is judged here.
  pr     under pressure: the player left blockstun (after_block: a true blockstring never leaves it, so it is no row and no
         choice) with the attacker within NEAR, and the attacker had already started the next move (attacker_continued: a gap
         in the string), was even or plus (measured advantage, else the reference value), or was at -1 or -2 (SMALL) after a
         light that chains (chainable): they can chain or stagger another one (shog, 2026-12-26). Also a Drive Reversal out of
         blockstun (press_outcomes, those that are not a wake_ups one), its own kind: it is a decision made in blockstun.
  tg     a tight gap: the attacker's next strike leaves the player TIGHT (1 or 2) free frames (after_block.gap). A button can't
         come out, an invincible reversal can, so it is a chance for a reversal only: act_tg_n and act_tg_reversal, not in pr
         (shog, 2026-12-26). A throw there stays in pr, since a throw tech answers it.
  turn   ... with the attacker minus otherwise (-1 or -2 after a medium, heavy, special or a light that doesn't chain, or -3 or
         worse): the player's own turn, not pressure
The choice is the first action within WINDOW (12) frames of being free, as wake_ups.def_option reads it. A later one counts as
waiting: a press 0-12 frames after blocking gets beaten 24-43% of the time, one later 10-20%, so the pressure is over by then.
The same limit holds for what the attacker's next contact shows (after_block.next_contact): a tech or a counter hit later than
that is no choice made under this pressure. next_contact and gap come from the analyzer; sets analyzed before T-250 have
neither until a re-analysis (cli.py reanalyze), and count their tight gaps as pressure and those techs as blocking until then.

What the stored rows miss, repaired here (checked on 400 captures: 5,647 wake-ups, 12,281 exits from blockstun):
  - a throw tech of a throw that was already on the player: the hold starts before any throw animation, so def_option says
    'block' and after_block says 'held'. It reads 'teched' in the first oki press / after_block.result -> tech. Without this, 9
    in 20 wake-up throw techs were missing: nearly all of the ones that worked. After a block only when the throw came within
    WINDOW frames.
  - a press beaten on its first frames (a counter hit on a player read as blocking or holding) -> unseen: some press, the kind
    isn't stored. After a block only when the hit came within WINDOW frames.
  - after a Drive Reversal the capture's blockstun counter stands still and runs out about 77 frames later, which after_block
    stores as one more exit: dropped. So is an exit measured at more than MAX_ADV frames plus (not a real exit).
With these the stored tables agree with the captures on 98.5% of wake-ups and 99.6% of the pressure decisions.
Rows stored before T-254 also miss an action after a few frames of standing guard on wake-up (def_option stopped there) and a
parry that caught the meaty at once: about 2.3 points too low until the re-analysis. T-254 puts the techs and the beaten presses into def_option itself; the repairs stay for old rows.

  events(con, set_key=None)     every decision: dicts set_key, replay_id, player_id, opp_id, char, round, round_timer, sit, kind,
                                src ('wake_ups' / 'after_block' / 'press_outcomes'), rowid
  chainable(char, move)         whether a light cancels into another light
  counters(con, set_key=None)   {(set_key, replay_id, player_id, char): {counter: n}}; every player of every game is a key
  store(con, set_key)           the ingest step `activity`: set_stats / game_stats act_* for the set
  fill_all(con)                 every set in one pass (migration T-250's backfill, cli.py activity backfill); (sets, rows)
  text(con, player_id, char)    the player's two rates by kind beside everyone's (cli.py activity show)
Counters: act_<sit>_n (decisions), act_<sit>_on (active; not for tg), and for wk / pr act_<sit>_<kind>, for tg act_tg_reversal
(only when above 0).
Registry (INTERNAL): active_wakeup_pct, active_pressure_pct, active_wakeup_<kind>_pct, active_pressure_<kind>_pct,
own_turn_active_pct, tight_gap_reversal_pct. The counters and the gap column never leave sf6.db: publishing.snapshot_copy takes
them out of the copy the site is built from.
"""
import collections as C
import functools
import re

NEAR = 2.5         # units, centre to centre (1.25 squares): past it 1 wake-up in 4 is touched at all (mostly fireballs, Drive Rush), 1 blocked string in 10
WINDOW = 12        # frames after being free in which the first action is the choice (wakeup.OPT_WINDOW)
SMALL = 2          # the attacker at -1 .. -SMALL after a chainable light: still under pressure
TIGHT = 2          # a gap of 1 .. TIGHT free frames before the next strike: only an invincible reversal comes out in time
CHAIN_N, CHAIN_SHARE = 10, 0.15   # measured cancels into another normal before a light Capcom doesn't mark counts as chaining
MAX_ADV = 60       # a measured advantage above this is a stopped blockstun counter, not a recovery
DR_EXIT = (1, 2)   # round-timer seconds from a Drive Reversal to the exit after_block stores for it
from .metrics import ACTIVE_KINDS   # (code, label, what) per kind: one list for the registry and this module
KINDS = tuple(k for k, _, _ in ACTIVE_KINDS)
SITS = ('wk', 'pr', 'turn')
BY_KIND = ('wk', 'pr')
BASE = tuple(f'act_{s}_{x}' for s in SITS for x in ('n', 'on')) + ('act_tg_n',)
KEYS = BASE + ('act_tg_reversal',) + tuple(f'act_{s}_{k}' for s in BY_KIND for k in KINDS)
WAKE_KIND = dict(tech='tech', invrev='reversal', armrev='reversal', nonrev='special', unkrev='special', drev='drev', parry='parry',
                 di='di', backdash='backdash', dash='other', fjump='jump', njump='jump', bjump='jump', iair='jump', dair='jump',
                 normal='button', other='other')
AB_KIND = {'throw tech': 'tech', 'jump': 'jump', 'parry': 'parry', 'backdash': 'backdash', 'drive rush': 'other'}
NORMAL = re.compile(r'^(?:[1-9]|j\.)')
LIGHT = re.compile(r'^[25]L[PK]')


@functools.lru_cache(maxsize=None)
def _chains(char):
    """{light input: (Capcom's 'can be rapid canceled' note or None without a row, cancels into a normal, all cancels)}."""
    from . import capcom as CC
    out = {}
    for m in (CC.load(char) or {}).get('moves') or ():
        i = m.get('input') or ''
        if LIGHT.fullmatch(i) and m.get('section') == 'Normal Moves':
            note = 'rapid cancel' in ((m.get('raw') or {}).get('misc') or '').lower()
            out[i] = [note or out.get(i, [False])[0], 0, 0]
    chars = (CC._mf() or {}).get('characters') or {}
    for pat in next((chars[k] for k in chars if CC._slug(k) == CC._slug(char)), {}).values():
        for e in pat:
            i = e.get('input') or ''
            if not LIGHT.fullmatch(i): continue
            row = out.setdefault(i, [None, 0, 0])
            for part in (((e.get('fields') or e).get('cancels') or {}).get('value') or '').split(', '):
                kind, _, n = part.rpartition(' ')
                if n.isdigit(): row[1] += (kind == 'normal') * int(n); row[2] += int(n)
    return out


def chainable(char, move):
    """Does this light cancel into another light? Capcom's note in the frame data ('Can be rapid canceled'; its cancel column only
    covers specials), or our own measured cancels: Akuma, Kimberly and Dhalsim's 2LK chain without the note (116 to 748 seen
    each, 45 for Kimberly 5LP). None: no frame data for it, False: a light that doesn't chain, or no light."""
    m = LIGHT.match(move or '')
    if not m or '~' in move: return False
    row = _chains(char).get(m.group(0))
    if row is None: return None
    return bool(row[0]) or row[1] >= CHAIN_N and row[1] >= CHAIN_SHARE * row[2]


def press_kind(char, move):
    """The kind of an after_block press from its move label: button, reversal (invincible or armored from frame 1 in the frame
    data), special (any other special or super), drev, di."""
    from . import invuln
    mv = move or ''
    if mv.startswith('Drive Reversal'): return 'drev'
    if mv.startswith('Drive Impact'): return 'di'
    if NORMAL.match(mv): return 'button'
    m = re.match(r'(SA[123]|CA)\b', mv)
    return 'reversal' if invuln.reversal_class(char, None if m else mv, m.group(1) if m else None) in ('invincible', 'armor') else 'special'


def wake_kind(option, frames, first_result, first_hit_kind):
    """The kind of a wake-up choice, None for block / wait. first_*: the attacker's first oki press (oki_strings)."""
    if option and option != 'block' and (frames is None or frames <= WINDOW):
        return WAKE_KIND.get(option, 'other')
    if first_result == 'teched': return 'tech'
    if first_result == 'hit' and first_hit_kind == 'counter hit': return 'unseen'
    return None


def exit_situation(continued, measured, reference, gap=None, chains=False):
    """pr / tg / turn for an exit from blockstun, None when it can't be read. gap: after_block.gap; chains: the blocked move was
    a light that chains."""
    adv = measured if measured is not None else reference
    if not continued and (adv is None or adv > MAX_ADV): return None
    if gap is not None and 1 <= gap <= TIGHT: return 'tg'
    return 'pr' if continued or adv >= 0 or adv >= -SMALL and chains else 'turn'


def exit_kind(char, action, move, frames, result, contact=None):
    """The kind of the choice after blocking, None for block / wait (also an action later than WINDOW frames). contact:
    after_block.next_contact, the frames until the attacker touched the player again."""
    if action != 'held' and frames is not None and frames <= WINDOW:
        return press_kind(char, move) if action == 'press' else AB_KIND.get(action, 'other')
    if action == 'held' and contact is not None and contact <= WINDOW:
        if result == 'teched': return 'tech'
        if result == 'got counter hit': return 'unseen'
    return None


def _games(con, set_key):
    w, a = ('WHERE set_key = ?', (set_key,)) if set_key else ('WHERE set_key IS NOT NULL', ())
    return con.execute(f'SELECT set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games {w}', a).fetchall()


def events(con, set_key=None):
    char = {(rid, p): (sk, ch) for sk, rid, p1, p2, c1, c2 in _games(con, set_key) for p, ch in ((p1, c1), (p2, c2))}
    w, a = ('WHERE x.set_key = ?', (set_key,)) if set_key else ('', ())
    out, wake_dr = [], set()

    def add(rid, pid, opp, rnd, t, sit, kind, src, rowid):
        if (rid, pid) not in char: return
        sk, ch = char[(rid, pid)]
        out.append(dict(set_key=sk, replay_id=rid, player_id=pid, opp_id=opp, char=ch, round=rnd, round_timer=t, sit=sit, kind=kind, src=src, rowid=rowid))

    # wake-ups, with the attacker's first oki press
    first = {}
    for rid, att, sn, res, hk in con.execute(
            f"SELECT x.replay_id, x.attacker_id, x.string_no, x.result, x.hit_kind FROM oki_strings x {w}{' AND' if w else 'WHERE'} x.kind = 'first press'", a):
        first.setdefault((rid, att, sn), (res, hk))
    for rowid, rid, rnd, t, d, att, dist, opt, fr, sn in con.execute(
            f'SELECT x.rowid, x.replay_id, x.round, x.round_timer, x.defender_id, x.attacker_id, x.distance, x.def_option, x.def_frames, x.string_no FROM wake_ups x {w}', a):
        if opt == 'drev': wake_dr |= {(rid, rnd, d, t + i) for i in (-1, 0, 1)}
        if opt is None or dist is None or dist > NEAR: continue
        add(rid, d, att, rnd, t, 'wk', wake_kind(opt, fr, *first.get((rid, att, sn), (None, None))), 'wake_ups', rowid)
    # Drive Reversals out of blockstun: every Drive Reversal press that isn't a wake-up's
    late = C.Counter()          # (replay, round, player, timer) -> Drive Reversals whose stopped blockstun ends about then
    opp_of = {}
    for (rid, p) in char: opp_of.setdefault(rid, []).append(p)
    for rowid, rid, rnd, t, d, dist in con.execute(
            f"SELECT x.rowid, x.replay_id, x.round, x.round_timer, x.player_id, x.dist FROM press_outcomes x {w}{' AND' if w else 'WHERE'} x.move = 'Drive Reversal'", a):
        if (rid, rnd, d, t) in wake_dr: continue
        late[(rid, rnd, d, t)] += 1
        if dist is not None and dist > NEAR: continue
        add(rid, d, next((p for p in opp_of.get(rid, ()) if p != d), None), rnd, t, 'pr', 'drev', 'press_outcomes', rowid)
    # exits from blockstun
    near = {(rid, rnd, t): v for rid, rnd, t, v in con.execute(
        f'SELECT x.replay_id, x.round, x.round_timer, AVG(x.dist) FROM round_states x {w} GROUP BY 1, 2, 3', a)}
    for rowid, rid, rnd, t, d, att, cont, meas, ref, act, mv, fr, res, blk, nc, gap in con.execute(
            'SELECT x.rowid, x.replay_id, x.round, x.round_timer, x.defender_id, x.attacker_id, x.attacker_continued, x.measured_adv, x.wiki_adv, '
            f'x.action, x.action_move, x.frames_until, x.result, x.move, x.next_contact, x.gap FROM after_block x {w} ORDER BY x.rowid', a):
        if cont and late:       # the exit a Drive Reversal's stopped blockstun counter leaves behind
            k = next(((rid, rnd, d, t + s) for s in DR_EXIT if late.get((rid, rnd, d, t + s))), None)
            if k: late[k] -= 1; continue
        sit = exit_situation(cont, meas, ref, gap, chainable(char.get((rid, att), (None, None))[1], blk))
        if sit is None: continue
        dist = near.get((rid, rnd, t))
        if dist is not None and dist > NEAR: continue
        add(rid, d, att, rnd, t, sit, exit_kind(char.get((rid, d), (None, None))[1], act, mv, fr, res, nc), 'after_block', rowid)
    return out


def counters(con, set_key=None):
    out = {(sk, rid, p, ch): C.Counter(dict.fromkeys(BASE, 0)) for sk, rid, p1, p2, c1, c2 in _games(con, set_key)
           for p, ch in ((p1, c1), (p2, c2)) if p is not None}
    for e in events(con, set_key):
        d = out[(e['set_key'], e['replay_id'], e['player_id'], e['char'])]
        d[f"act_{e['sit']}_n"] += 1
        if e['sit'] == 'tg': d['act_tg_reversal'] += e['kind'] == 'reversal'
        elif e['kind']:
            d[f"act_{e['sit']}_on"] += 1
            if e['sit'] in BY_KIND: d[f"act_{e['sit']}_{e['kind']}"] += 1
    return out


def _write(con, cnt, set_key=None):
    ph = ','.join('?' * len(KEYS))
    if set_key:       # by each table's key (T-245): a set_key filter alone scans all of game_stats
        con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND metric IN ({ph})', (set_key, *KEYS))
        con.executemany(f'DELETE FROM game_stats WHERE replay_id = ? AND metric IN ({ph})', [(rid, *KEYS) for rid in {k[1] for k in cnt}])
    else:
        for tb in ('set_stats', 'game_stats'): con.execute(f'DELETE FROM {tb} WHERE metric IN ({ph})', KEYS)
    per = C.defaultdict(C.Counter); g = []
    for (sk, rid, p, ch), d in cnt.items():
        per[(sk, p)].update(d); g += [(sk, rid, p, ch, k, v) for k, v in d.items()]
    con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', [(sk, p, k, v) for (sk, p), d in per.items() for k, v in d.items()])
    con.executemany('INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)', g)
    return per


def store(con, set_key):
    """The ingest step `activity`: {player_id: {counter: n}} for the set, written to set_stats / game_stats."""
    return {p: d for (_, p), d in _write(con, counters(con, set_key), set_key).items()}


def fill_all(con):
    cnt = counters(con)
    per = _write(con, cnt)
    return len({sk for sk, _ in per}), sum(map(len, per.values())) + sum(map(len, cnt.values()))


def text(con, player_id=None, char=None):
    """Both rates and their kinds, pooled over sets that aren't excluded; player_id None: every player."""
    from . import metrics as M
    w, a = "COALESCE(s.excluded, '') = ''", []
    if player_id is not None: w += ' AND x.player_id = ?'; a.append(player_id)
    if char: w += ' AND x.character = ?'; a.append(char)
    tot = lambda w, a: dict(con.execute(f"SELECT x.metric, SUM(x.value) FROM game_stats x JOIN sets s USING (set_key) WHERE x.metric IN ({','.join('?' * len(KEYS))}) AND {w} GROUP BY 1", (*KEYS, *a)))
    me, everyone = tot(w, a), tot("COALESCE(s.excluded, '') = ''" + (' AND x.character = ?' if char else ''), [char] if char else [])
    n_sets = con.execute(f"SELECT COUNT(DISTINCT x.set_key) FROM game_stats x JOIN sets s USING (set_key) WHERE x.metric = 'act_wk_n' AND {w}", a).fetchone()[0]
    L = [f'{n_sets} sets']
    f = lambda k, t: '-' if M.compute(k, t) is None else f'{M.compute(k, t):.1f}%'
    for name, head, sit in (('wakeup', 'Active on wake-up', 'wk'), ('pressure', 'Active under pressure', 'pr')):
        L.append(f"{head}: {f(f'active_{name}_pct', me)} of {int(me.get(f'act_{sit}_n') or 0)} (everyone {f(f'active_{name}_pct', everyone)})"
                 + (f' - under {M.ACTIVE_MIN_SETS[sit]} sets, not steady yet' if n_sets < M.ACTIVE_MIN_SETS[sit] else ''))
        L += [f"  {lab:<34}{f(f'active_{name}_{k}_pct', me):>7}  (everyone {f(f'active_{name}_{k}_pct', everyone)})" for k, lab, _ in ACTIVE_KINDS]
    for k in ('tight_gap_reversal_pct', 'own_turn_active_pct'):
        m = M.get(k); L.append(f"{m.label}: {f(k, me)} of {int(me.get(m.den) or 0)} (everyone {f(k, everyone)})")
    return '\n'.join(L)
