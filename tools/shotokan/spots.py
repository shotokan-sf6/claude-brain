"""Three coaching spots (shog approved 2026-12-16; proposed by a Full review: a gapped light > medium link, a reversal at game
point, throws taken after the opponent's minus lights). General: any player, any character.

Reads the set's pressure_strings / oki_strings, wake_ups (the reversal step), after_block, hits, whiff_windows, games and
sets (no capture, no table of its own) and writes per-player counters into set_stats (set-level only); the rates are
registry metrics in shotokan/metrics.py and the focus items gapped_light_pairs, keypoint_rev_covered and
minus_light_throw_taken read them.

  glp_*  gapped light pairs (Offense). In the player's own oki and pressure strings, every pair of adjacent presses (idx,
         idx + 1) where the first is the player's blocked light (5LP, 2LP, 5LK, 2LK) and the second a strike that is not a
         light: not a throw, not a Drive Rush / dash (kind approach) or frame kill, and judged against the light (kind
         blockstring = chained or cancelled before the defender was free, frame trap = gap <= 0, gapped = gap > 0). Jumps and
         air moves have no startup on record (kind 'unknown startup') and are left out, as is any press whose gap can't be
         judged. Gaps of DELAY = 16 frames or more are left out of both counts (shog, 2026-12-16: likely deliberate delays,
         not links; before, they were 27-29% of the Cammy pairs). glp_n = the remaining pairs, glp_gapped = gap 1-15 (a
         4-frame button pressed on the defender's first free frame is active first: shared_core_turns, shog's rule
         startup <= 4 + advantage). A short deliberate delay still counts as gapped; the data can't tell it from a sloppy link.

  kr_*   keypoint reversal cover (Offense). The opponent's wake-ups (wake_ups, the player attacking) at a keypoint for the
         player, while the opponent has a reversal ready: 3 super bars (Level 3, and CA at low life), or 2+ Drive and not
         burnt out (OD reversal; whether the character's OD special is invincible isn't checked: frame_data has no such
         field). Keypoint (decided 2026-12-16; the lethal one added the same day, shog):
           round point  winning this round wins the game for the player: the player has already won (rounds to win - 1)
                        rounds of this game (games.round_winners, names matched to the player's current or past names as
                        in reversal.round_losers; rounds to win = the most rounds either player won in the game, at least 2)
           game point   winning this game wins the set for the player: the set's format names a target (FTn, e.g. Ranked
                        FT2) and the player has already won n - 1 games (games.winner_player_id, game order); every round
                        of that game counts. Sets without a target (training / custom blocks counted in games) have none.
           lethal       a reversal the opponent can afford would kill the player: the player's life at the wake-up
                        (wake_ups.att_hp) <= that reversal's likely damage. Affordable: SA1 with 1+ super bar, SA2 with
                        2+, SA3 with 3, CA with 3 and the opponent at 25% life or less (2,500), an OD reversal with 2+
                        Drive and not burnt out. Only levels the opponent's character has used as a wake-up reversal
                        somewhere in sf6.db count (frame_data marks no invincibility, so a super or OD never seen as a
                        reversal is not assumed to be one). Likely damage = the median damage of that character's
                        wake-up reversals of that level that hit or traded (wake_ups.rev_damage, the damage of the
                        reversal's combo from its hits row), with MIN_SAMPLES = 3 or more; with fewer, the median of that
                        level over every character. frame_data has no damage column, so it isn't a source. A lethal
                        wake-up counts whatever the gauges for round / game point say (its own reversal is the one ready).
         A round whose winner can't be matched counts as not won by the player (a keypoint may be missed, never added).
         For round and game point the opponent needs Level 3 or the OD reversal ready, as above.
         kr_n = those wake-ups, kr_covered = the player covered (wake_ups.covered: bait, block, walk back, held),
         kr_rev = the opponent reversed with Drive or super, kr_rev_hit = that reversal hit or traded.

  mlt_*  minus-light throws (Defense). Every time the player left blockstun from the opponent's light (5LP, 2LP, 5LK, 2LK)
         that wasn't chained or cancelled (after_block, attacker_continued 0) and left the opponent at -1 or worse by the
         capture's measured advantage (a measured value below -10 is a mismeasure; rows with no measured value or a
         mismeasure are left out: the wiki's value can't see a meaty or a Drive Rush), and the player's fastest light
         beats a throw there: jab startup <= 5 - advantage (frame_data; a throw is 5 frames and wins no tie, shog's
         "Throw timing against jabs"; every character has a 4-frame light, so every row at -1 or worse qualifies).
         mlt_n = those exits. The opponent's throw attempts there (mlt_throws): the player was thrown (after_block result
         'thrown': the attacker's throw hit landed within 45 frames, matched to a normal throw hits row, starter 'Throw',
         stamped at most LOOKBACK = 2 round-timer seconds after the exit (the hold animation runs before the damage); a
         command grab is left out), teched (result 'teched'), or the player hit the throw (result 'hit first' and a hits
         row by the player whose victim_move is 'Throw attempt' in the same seconds), or the throw whiffed (result
         'nothing' or 'hit first' and a whiff_windows row, throw_kind 'throw', by the opponent there; 'blocked again' or
         'got hit' means the opponent's next action was a strike). mlt_taken = thrown, mlt_teched, mlt_beaten.
         A walk-up throw inside the 45 frames counts too; a jab pressed at once still beats it unless the blocked light's
         pushback left the thrower out of jab range, which these tables can't see. sf6-coach-shog: taking a throw is often
         the right call; this is the one spot where a jab beats the throw.

  compute(con, set_key)   -> {player_id: {counter: value}}
  store(con, set_key)     -> writes set_stats (replaces this module's counters for the set); the ingest step 'spots'
  backfill(db, only=None) -> every set from the database (cli.py spots backfill; backs up first)
  show(con, set_key)      -> text: the set's pairs, keypoint wake-ups and minus-light throws (for a review)

  py tools\\cli.py spots backfill [--set KEY] | show SET_KEY [--player NAME]
"""
import collections as C
import functools, json, os, re

from .tickthrow import LIGHT, MISMEASURE

TABLES = (('pressure_strings', 'pressure'), ('oki_strings', 'oki'))
JUDGED = ('blockstring', 'frame trap', 'gapped')   # string kinds judged against the press before (gap known or chained)
COVER = ('bait', 'block', 'walk back', 'held')     # wake_ups.covered choices (reversal.COVER)
SPEND = ('drive reversal', 'od', 'super')
THROW_STARTUP = 5
MAX_ADV = -1                                       # the opponent's light at -1 or worse
LOOKBACK = 2                                       # round-timer seconds: a throw's damage hit lands up to 2 s after the exit (45 frames + the throw animation)
FT = re.compile(r'\bFT\s?(\d+)\b', re.I)
DELAY = 16                                         # a gap of 16+ frames after a light is a deliberate delay, not a link (shog, 2026-12-16)
MIN_SAMPLES = 3                                    # wake-up reversals of a level per character before its own median is used
CA_LIFE = 2500                                     # Critical Art: 3 bars and 25% life or less (of 10,000)
SUPER_BARS = (('SA1', 1), ('SA2', 2), ('SA3', 3), ('CA', 3))

KEYS = ('glp_n', 'glp_gapped', 'kr_n', 'kr_covered', 'kr_rev', 'kr_rev_hit',
        'mlt_n', 'mlt_throws', 'mlt_taken', 'mlt_teched', 'mlt_beaten')


@functools.lru_cache(maxsize=None)
def jab_startup(char):
    """The character's fastest light normal (5LP / 2LP / 5LK / 2LK) startup: measured > Capcom > the wiki's frame_data\\<char>.json
    `frames` (framedata.lookup, T-188; the wiki's alone before); 4 when unknown."""
    from .reversal import _fd_file
    from . import framedata as FD
    p = _fd_file(char)
    try:
        fd = json.load(open(p, encoding='utf-8'))
    except (OSError, ValueError):
        fd = {}
    lights = dict.fromkeys(['5LP', '2LP', '5LK', '2LK'] + [k for k in (fd.get('frames') or {}) if LIGHT.match(k)])
    s = [v for v in (FD.lookup(char, k, 'startup', fd={'frames': fd.get('frames') or {}})[0] for k in lights) if isinstance(v, int)]
    return min(s) if s else 4


# ---------------------------------------------------------------- gapped light pairs

def _pairs(con, set_key):
    """[(attacker, dict)] for every light > non-light pair judged against the light."""
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (set_key,)))
    out = []
    for tb, label in TABLES:
        prev = None
        for row in con.execute(f"""SELECT replay_id, round, round_timer, attacker_id, string_no, idx, move, kind, gap, result
                                   FROM {tb} WHERE set_key = ? ORDER BY replay_id, attacker_id, string_no, idx""", (set_key,)):
            rid, rd, t, a, no, idx, mv, kd, gap, res = row
            mv = mv or ''
            if (prev and prev[0] == rid and prev[3] == a and prev[4] == no and prev[5] == idx - 1 and LIGHT.match(prev[6] or '')
                    and prev[9] == 'blocked' and not LIGHT.match(mv) and not mv.startswith('Throw') and mv != 'Drive Rush' and kd in JUDGED
                    and not (kd == 'gapped' and (gap is None or gap >= DELAY))):
                out.append((a, dict(table=label, game=gno.get(rid) or 0, round=rd, t=t, light=prev[6], move=mv, kind=kd, gap=gap,
                                    result=res, gapped=kd == 'gapped' and (gap is None or gap > 0))))
            prev = row
    return out


# ---------------------------------------------------------------- keypoints

def _keypoints(con, set_key):
    """{(replay_id, round): {player_id: 'round point' / 'game point' / 'round point + game point'}} for the set's rounds."""
    from .reversal import round_losers
    fmt = (con.execute('SELECT format FROM sets WHERE set_key = ?', (set_key,)).fetchone() or [''])[0] or ''
    m = FT.search(fmt)
    target = int(m.group(1)) if m else None
    losers = round_losers(con, set_key)
    games = con.execute("""SELECT replay_id, game_no, p1_player_id, p2_player_id, winner_player_id, round_winners FROM games
                           WHERE set_key = ? ORDER BY game_no""", (set_key,)).fetchall()
    won_games = C.Counter()
    out = {}
    for rid, gno, p1, p2, gw, rw in games:
        n = len([x for x in (rw or '').split(',') if x.strip()])
        winners = {}
        for i in range(1, n + 1):
            lo = losers.get((rid, i))
            if lo is not None: winners[i] = p2 if lo == p1 else p1
        cnt = C.Counter(winners.values())
        rtw = max([2] + list(cnt.values()))
        for i in range(1, max(n, 1) + 3):   # rounds past the recorded ones (a round still being played) get a state too
            before = C.Counter(w for j, w in winners.items() if j < i)
            st = {}
            for p in (p1, p2):
                tags = []
                if before[p] >= rtw - 1: tags.append('round point')
                if target and won_games[p] >= target - 1: tags.append('game point')
                if tags: st[p] = ' + '.join(tags)
            out[(rid, i)] = st
        if gw is not None: won_games[gw] += 1
    return out


_RDMG = {}


def reversal_damage(con):
    """{'used': {(char, level)}, 'char': {(char, level): (median, n)}, 'pooled': {level: median}} from every wake_ups
    reversal that spent Drive or super (level = SA1 / SA2 / SA3 / CA, or OD). Damage from reversals that hit or traded
    (rev_damage > 0). Cached per database file for the process."""
    key = con.execute('PRAGMA database_list').fetchone()[2] or id(con)
    if key in _RDMG: return _RDMG[key]
    import statistics
    used, dm, pool = set(), C.defaultdict(list), C.defaultdict(list)
    for ch, rv, lvl, res, d in con.execute("SELECT defender_char, reversal, rev_level, rev_result, rev_damage FROM wake_ups WHERE reversal IN ('od', 'super')"):
        lv = 'OD' if rv == 'od' else lvl
        if not lv or not ch: continue
        used.add((ch, lv))
        if res in ('hit', 'traded') and (d or 0) > 0:
            dm[(ch, lv)].append(d); pool[lv].append(d)
    out = dict(used=used, char={k: (statistics.median(v), len(v)) for k, v in dm.items()},
               pooled={k: statistics.median(v) for k, v in pool.items()})
    _RDMG[key] = out
    return out


def likely_damage(rd, char, level):
    """(damage, source) of a wake-up reversal of this level by this character, or (None, why) when it isn't counted."""
    if (char, level) not in rd['used']: return None, 'never used as a wake-up reversal'
    m, n = rd['char'].get((char, level), (None, 0))
    if n >= MIN_SAMPLES: return m, f'{char} median of {n}'
    if level in rd['pooled']: return rd['pooled'][level], f'all characters median ({n} of {char})'
    return None, 'no measured damage'


def lethal_reversal(rd, char, att_hp, def_drive, def_super, def_burnout, def_hp):
    """The affordable reversal that would kill the player, as (level, damage, source), or None."""
    if att_hp is None: return None
    opts = [lv for lv, bars in SUPER_BARS if (def_super or 0) >= bars and (lv != 'CA' or (def_hp is not None and def_hp <= CA_LIFE))]
    if (def_drive or 0) >= 2 and not def_burnout: opts.append('OD')
    best = None
    for lv in opts:
        d, src = likely_damage(rd, char, lv)
        if d is not None and att_hp <= d and (best is None or d > best[1]): best = (lv, d, src)
    return best


def _wakeups(con, set_key):
    kp = _keypoints(con, set_key)
    rdm = reversal_damage(con)
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (set_key,)))
    out = []
    for rid, rd, t, a, dfn, dch, dd, ds, db, ahp, dhp, choice, cov, rev, mv, lvl, rd_, rs_, res, dmg in con.execute(
            """SELECT replay_id, round, round_timer, attacker_id, defender_id, defender_char, def_drive, def_super, def_burnout,
                      att_hp, def_hp, choice, covered, reversal, reversal_move, rev_level, rev_drive, rev_super, rev_result, rev_damage
               FROM wake_ups WHERE set_key = ? ORDER BY replay_id, frame""", (set_key,)):
        if cov is None: continue
        res3 = (ds or 0) >= 3; resd = (dd or 0) >= 2 and not db
        key = kp.get((rid, rd), {}).get(a) if (res3 or resd) else None
        leth = lethal_reversal(rdm, dch, ahp, dd, ds, db, dhp)
        if leth: key = ' + '.join(x for x in (key, f"lethal ({leth[0]} {leth[1]:,.0f} vs {ahp:,} life; {leth[2]})") if x)
        if not key: continue
        spent = rev in SPEND and ((rd_ or 0) > 0 or (rs_ or 0) > 0)
        out.append((a, dict(game=gno.get(rid) or 0, round=rd, t=t, point=key, lethal_only=key.startswith('lethal'), ready=' + '.join(x for x, y in (('Level 3', res3), ('OD', resd)) if y) or (leth[0] if leth else '-'),
                            drive=dd, super=ds, choice=choice, covered=bool(cov), rev=rev if spent else None, rev_move=lvl or mv,
                            rev_result=res if spent else None, rev_damage=dmg)))
    return out


# ---------------------------------------------------------------- minus-light throws

def _minus_lights(con, set_key):
    gno = dict(con.execute('SELECT replay_id, game_no FROM games WHERE set_key = ?', (set_key,)))
    charof = {}
    for rid, p1, p2, c1, c2 in con.execute('SELECT replay_id, p1_player_id, p2_player_id, p1_char, p2_char FROM games WHERE set_key = ?', (set_key,)):
        charof[(rid, p1)] = c1; charof[(rid, p2)] = c2
    hits = C.defaultdict(list)
    for hid, rid, rd, t, a, v, st, hk, vm, dmg in con.execute(
            'SELECT hit_id, replay_id, round, round_timer, attacker_id, victim_id, starter, hit_kind, victim_move, damage FROM hits WHERE set_key = ?', (set_key,)):
        if t is not None: hits[(rid, rd)].append(dict(id=hid, t=t, a=a, v=v, starter=st or '', kind=hk, vmove=vm or '', dmg=dmg or 0))
    whiffs = C.defaultdict(list)
    for rid, rd, t, w in con.execute("SELECT replay_id, round, round_timer, whiffer_id FROM whiff_windows WHERE set_key = ? AND throw_kind = 'throw'", (set_key,)):
        if t is not None: whiffs[(rid, rd)].append((t, w))
    used = set()
    out = []
    for rid, rd, t, d, a, mv, madv, act, amv, fu, res in con.execute(
            """SELECT replay_id, round, round_timer, defender_id, attacker_id, move, measured_adv, action, action_move, frames_until, result
               FROM after_block WHERE set_key = ? AND attacker_continued = 0 ORDER BY replay_id, round, round_timer DESC""", (set_key,)):
        if t is None or not LIGHT.match(mv or '') or madv is None or madv < MISMEASURE or madv > MAX_ADV: continue
        if jab_startup(charof.get((rid, d))) > THROW_STARTUP - madv: continue
        near = lambda h: t - LOOKBACK <= h['t'] <= t and h['id'] not in used
        hs = hits.get((rid, rd), [])
        r = dict(game=gno.get(rid) or 0, round=rd, t=t, light=mv, adv=madv, action=act, action_move=amv, frames=fu, result=res, outcome=None, damage=0)
        if res == 'thrown':
            h = next((h for h in hs if near(h) and h['a'] == a and h['v'] == d and h['kind'] == 'throw'), None)
            if h is None or h['starter'] != 'Throw':
                r['outcome'] = 'command grab' if h is not None else 'thrown (no throw row)'
                out.append((d, r)); continue
            used.add(h['id']); r['outcome'], r['damage'] = 'taken', h['dmg']
        elif res == 'teched':
            r['outcome'] = 'teched'
        elif res in ('hit first', 'nothing'):   # blocked again / got hit: the opponent's next action was a strike, not a throw
            h = next((h for h in hs if near(h) and h['a'] == d and h['v'] == a and h['vmove'] == 'Throw attempt'), None) if res == 'hit first' else None
            if h is not None:
                used.add(h['id']); r['outcome'], r['damage'] = 'beaten', h['dmg']
            elif any(t - LOOKBACK <= wt <= t and w == a for wt, w in whiffs.get((rid, rd), [])):
                r['outcome'] = 'whiffed'
        out.append((d, r))
    return out


# ---------------------------------------------------------------- per set

def compute(con, set_key):
    players = {p for r in con.execute('SELECT p1_player_id, p2_player_id FROM games WHERE set_key = ?', (set_key,)) for p in r if p is not None}
    out = {p: dict.fromkeys(KEYS, 0) for p in players}
    for a, x in _pairs(con, set_key):
        if a not in out: continue
        out[a]['glp_n'] += 1; out[a]['glp_gapped'] += int(x['gapped'])
    for a, x in _wakeups(con, set_key):
        if a not in out: continue
        m = out[a]
        m['kr_n'] += 1; m['kr_covered'] += int(x['covered']); m['kr_rev'] += int(x['rev'] is not None)
        m['kr_rev_hit'] += int(x['rev'] is not None and x['rev_result'] in ('hit', 'traded'))
    for d, x in _minus_lights(con, set_key):
        if d not in out or x['outcome'] in ('command grab', 'thrown (no throw row)'): continue
        m = out[d]
        m['mlt_n'] += 1
        if x['outcome']:   # taken / teched / beaten / whiffed: a throw attempt
            m['mlt_throws'] += 1
            if x['outcome'] != 'whiffed': m['mlt_' + x['outcome']] += 1
    return out


def store(con, set_key):
    m = compute(con, set_key)
    con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (set_key, *KEYS))
    con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, pid, k, v) for pid, d in m.items() for k, v in d.items()])
    return m


def backfill(db, only=None, quiet=False):
    """Every set (or one) from the database: glp_* / kr_* / mlt_* counters. Back up first (the CLI does)."""
    import sqlite3
    from . import store as STORE
    con = sqlite3.connect(db); STORE.ensure(con, db)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets' + (' WHERE set_key LIKE ?' if only else ''), ((only + '%',) if only else ()))]
    from .store import chunk as _chunk   # T-150: clean points for the writer lock (a waiting short job gets in)
    for n, k in enumerate(keys, 1):
        store(con, k)
        _chunk(con)
        if n % 200 == 0:
            con.commit()
            if not quiet: print(f'{n}/{len(keys)} sets', flush=True)
    con.commit(); con.close()
    return dict(sets=len(keys))


# ---------------------------------------------------------------- show (examples for a review)

def show(con, set_key, player=None):
    sk = con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',)).fetchone()
    if not sk: return f'no set {set_key}'
    sk = sk[0]
    names = dict(con.execute('SELECT player_id, name FROM players'))
    pid = None
    if player:
        r = con.execute('SELECT player_id FROM players WHERE name = ? OR cfn_id = ?', (player, player)).fetchone()
        pid = r[0] if r else None
    cm = compute(con, sk)
    pairs, wakes, lights = _pairs(con, sk), _wakeups(con, sk), _minus_lights(con, sk)
    pct = lambda n, d: f' ({100 * n / d:.0f}%)' if d else ''
    L = [f'Coaching spots, {sk}']
    for p in sorted(cm):
        if pid is not None and p != pid: continue
        m = cm[p]
        L.append(f"{names.get(p)}:")
        L.append(f"  Gapped light pairs: {m['glp_gapped']} of {m['glp_n']}{pct(m['glp_gapped'], m['glp_n'])} light > non-light follow-ups gapped (gap 1-15 frames; 16+ left out)")
        by = C.Counter((x['light'], x['move']) for a, x in pairs if a == p)
        gp = C.Counter((x['light'], x['move']) for a, x in pairs if a == p and x['gapped'])
        for (lt, mv), n in by.most_common(8):
            L.append(f"    {lt} > {mv}: gapped {gp[(lt, mv)]} of {n}")
        for a, x in pairs:
            if a == p and x['gapped']:
                L.append(f"     G{x['game']} R{x['round']} @{x['t']}  {x['light']} > {x['move']} ({x['table']}, gap {x['gap']}): {x['result']}")
        L.append(f"  Keypoint wake-ups with a reversal ready: covered {m['kr_covered']} of {m['kr_n']}{pct(m['kr_covered'], m['kr_n'])}; "
                 f"opponent reversed {m['kr_rev']}, hit {m['kr_rev_hit']}")
        for a, x in wakes:
            if a != p: continue
            rv = f", reversal {x['rev_move'] or x['rev']} {x['rev_result']}" + (f" ({x['rev_damage']:,})" if x['rev_damage'] else '') if x['rev'] else ''
            L.append(f"     G{x['game']} R{x['round']} @{x['t']}  {x['point']}, ready {x['ready']} (Drive {x['drive']:.1f}, super {x['super']:.1f}): "
                     f"{x['choice']}{rv}")
        L.append(f"  Minus-light throws: {m['mlt_taken']} taken of {m['mlt_throws']} throw attempts{pct(m['mlt_taken'], m['mlt_throws'])} "
                 f"after {m['mlt_n']} blocked opponent lights at -1 or worse (teched {m['mlt_teched']}, beaten {m['mlt_beaten']})")
        for d, x in lights:
            if d != p or not x['outcome']: continue
            act = x['action'] + (f" {x['action_move']}" if x['action_move'] else '') + (f" at {x['frames']}f" if x['frames'] is not None else '')
            L.append(f"     G{x['game']} R{x['round']} @{x['t']}  {x['light']} ({x['adv']:+d}) > throw: {x['outcome']} (player {act})"
                     + (f", {x['damage']:,}" if x['damage'] else ''))
    return '\n'.join(L)
