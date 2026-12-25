"""Player archetypes (v2, 2026-12-08): one archetype per player per character, from all their sets on that character.

    python tools/player_archetype.py DB [--min-sets 10] [--dry-run] [--player NAME]
    python tools/player_archetype.py DB --override "NAME|CFN" CHARACTER ARCHETYPE --reason "..."   (reviewer's call)
    python tools/player_archetype.py DB --override "NAME|CFN" CHARACTER --remove

A set's own read (reads.archetype, the "set style") says how someone played one set. Pooled over 10+ sets on one
character, style is steadier. Method (review: work/archetypes-2026-12-08/findings.md):
1. Per pool (player + character, all non-excluded sets) compute per-round behaviour (FEATURES below).
2. Measure each feature against the character's own average (all player-sets on that character) and against the pool's
   MR band (shog, 2026-12-08: lower-MR players press more, Drive Impact more etc.; a player is only a Maniac if they do it
   more than players at their level). The band offset is the band's mean (feature - character average), shrunk toward 0
   by n / (n + BAND_K) pools so a thin band can't swing labels. Fireball volume stays absolute (Zoner is partly kit).
3. Standardise across every pool with 3+ sets (z-scores).
4. Score each archetype as the weighted mean of its signature (SIGNATURES). Signatures use only features that repeat
   between halves of a player's sets (split-half r >= 0.45; throw techs and whiff punish rate are too noisy) and avoid
   sharing features, so archetypes don't compete for the same players. Rushdown / Observer and Counter-puncher / Wall
   are the two ends of one axis each.
5. Per resample (BOOT bootstrap resamples of the pool's sets), the best score wins if it reaches THRESHOLD, else Balanced.
   The label is the one that wins most resamples; one that wins at least SECOND of them as well is kept as `secondary`
   (shown as "A / B": the player sits between the two). `score` is the label's share of resamples, read as a confidence
   word by confidence() (T-101, shog 2026-12-17): 0.7+ High, 0.5-0.69 Medium, under 0.5 Low. "A / B" is already the hedge,
   so a secondary doesn't lower it further.
   Split halves of a pool rarely agree on a single winner when two archetypes score close, so the label says so. Grappler only for characters with a command grab
   (GRAPPLER_CHARS); everyone else who throws a lot is Throw-heavy.
Results go to sf6.db table player_archetypes (rewritten each run); reviewer overrides live in player_archetype_override
and are never touched by a run. Runs at every ingest (shared_core_db.py) and before every publish.
"""
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import store as STORE   # schema owner (2026-12-10): scripts call STORE.ensure(con), never CREATE TABLE
import collections as C, datetime, json, os, random, sqlite3, statistics as S, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MIN_SETS = 10
THRESHOLD = 0.45
MARGIN = 0.15
BAND_K = 10            # band offset weight: n pools / (n + BAND_K)
BOOT = 100             # bootstrap resamples of a pool's sets
CLEAR = 0.5            # a label wins outright when it wins at least this share of resamples
SECOND = 0.2           # a runner-up label shown as "A / B" when it wins at least this share
CONFIDENCE = ((0.7, 'High'), (0.5, 'Medium'))   # T-101: bootstrap share -> confidence word; below 0.5 is Low
# ground fireballs by move-label prefix (from full_review_fireball_drive_rush.py, plus JP's Torbalan / Departure and Ed's Psycho Spark)
FIREBALLS = {
    'Ryu': ('Hadoken',), 'Ken': ('Hadoken',), 'Akuma': ('Gou Hadoken',), 'Luke': ('Sand Blast',),
    'Chun-Li': ('Kikoken', 'KIKOUKEN'), 'Guile': ('Sonic Boom', 'Sonic Cross', 'SONICBOOM'), 'AKI': ('Nightshade Pulse',),
    'Mai': ('Kachousen',), 'Ingrid': ('Sun Shot',), 'Sagat': ('High Tiger Shot', 'Low Tiger Shot', 'Tiger Shot'),
    'Dhalsim': ('Yoga Fire', 'YOGAFIRE'), 'Dee Jay': ('Air Slasher',), 'Terry': ('Power Wave',),
    'Rashid': ('Whirlwind Shot',), 'Juri': ('Saihasho',), 'JP': ('Torbalan', 'Departure'), 'Ed': ('Psycho Spark',),
}
ABSOLUTE = {'fireballs'}   # features not measured against the character's or the band's average
GRAPPLER_CHARS = {'Zangief', 'Manon', 'Lily', 'Alex', 'E Honda'}   # command grab in the kit
# archetype -> {feature: weight}; negative weight = less of it
SIGNATURES = {
    'Rushdown':          {'buttons pressed': 1, 'pressure DRC': 1, 'combo DRC': 1, 'raw Drive Rush': 1},
    'Observer':          {'buttons pressed': -1, 'pressure DRC': -1, 'combo DRC': -1, 'raw Drive Rush': -1},
    'Counter-puncher':   {'presses on defense': 1, 'reversal-timing presses': 1, 'punish counters': 1, 'counter hits': 1},
    'Wall':              {'presses on defense': -1, 'reversal-timing presses': -1, 'perfect parries': 1, 'parries on defense': 1},
    # Maniac (shog, 2026-12-03): lots of risk: wake-up reversals, big gambles when minus, Drive Impacts, neutral skips.
    'Maniac':            {'risky options': 2, 'Drive Impacts': 2, 'OD specials (not fireballs)': 1, 'forward jumps': 1},
    'Footsies Enjoyer':  {'own whiffs': -1, 'anti-air rate': 1, 'whiff punish rate': 0.5},
    'Space controller':  {'space': 2, 'Drive Reversals': 1},
    'Zoner':             {'fireballs': 2, 'anti-air rate': 0.5},
    'Grappler':          {'throws': 1},   # 'Throw-heavy' outside GRAPPLER_CHARS
}
WHAT = {   # one line per archetype for the evidence text
    'Rushdown': 'presses more buttons and Drive Rushes more than the average {c} at this level',
    'Observer': 'presses fewer buttons and Drive Rushes less than the average {c} at this level, letting the opponent act first',
    'Counter-puncher': 'presses on defense at reversal timing and lands counter hits and punish counters more than the average {c} at this level',
    'Wall': 'holds block and parries instead of pressing on defense, more than the average {c} at this level',
    'Maniac': 'takes more risks than the average {c} at this level: wake-up reversals, Drive Impacts and OD gambles, jumps and other neutral skips',
    'Footsies Enjoyer': 'whiffs less and anti-airs and whiff punishes more than the average {c} at this level',
    'Space controller': 'holds more of the screen (pushes the opponent toward the corner) and Drive Reversals more than the average {c} at this level',
    'Zoner': 'throws a lot of fireballs and anti-airs, keeping the opponent out',
    'Grappler': 'throws (command grabs included) far more than the average {c} at this level',
    'Throw-heavy': 'throws far more than the average {c} at this level',
    'Balanced': 'no style stands out against the average {c} at this level',
}
ARCHETYPES = [a for a in SIGNATURES] + ['Throw-heavy', 'Balanced']


def band_of(mr):
    """MR band for the band baseline: below 1600 (leagues below Master count here), 1600-1799, 1800-1999, 2000+."""
    if mr is None: return None
    return 'below 1600' if mr < 1600 else '1600-1799' if mr < 1800 else '1800-1999' if mr < 2000 else '2000+'


st_risk = {}   # (set, player) -> Risk tolerance raw value (risky options per round, spectra.py)


def load(con):
    ok = {k for (k,) in con.execute('select set_key from sets where excluded is null')}
    sets = [r for r in con.execute('select set_key, played_date, focus_player_id, opp_player_id, focus_char, opp_char, winner_player_id from sets') if r[0] in ok]
    rounds = C.Counter()
    for k, rw in con.execute('select set_key, round_winners from games'):
        rounds[k] += len([x for x in (rw or '').split(',') if x.strip()])
    st = C.defaultdict(C.Counter)
    for k, p, m, v in con.execute('select set_key, player_id, metric, value from set_stats'):
        if k in ok: st[(k, p)][m] += v or 0
    use = C.defaultdict(C.Counter)
    for k, p, m, n in con.execute('select set_key, player_id, move, n from usage'):
        if k in ok: use[(k, p)][m] += n
    risk = {}
    for k, p, v in con.execute("select set_key, player_id, raw from spectra_raw where axis_key='risk'"):
        if k in ok and v is not None: risk[(k, p)] = v
    st_risk.clear(); st_risk.update(risk)
    res = C.defaultdict(C.Counter)
    for k, p, od, di, sb in con.execute('select set_key, player_id, od_specials, drive_impact, super_bars from resources'):
        if k in ok: res[(k, p)].update(od=od or 0, di=di or 0, sb=sb or 0)
    mr = C.defaultdict(list)   # (set, player) -> MR per game (0 = a league below Master)
    for k, pa, pb, ma, mb, ra, rb in con.execute('select set_key, p1_player_id, p2_player_id, p1_mr, p2_mr, p1_rank, p2_rank from games'):
        for p, m, r in ((pa, ma, ra), (pb, mb, rb)):
            if m and m > 0: mr[(k, p)].append(m)
            elif r and 'MR' not in str(r) and str(r).strip() not in ('', 'None', 'Unranked'): mr[(k, p)].append(0)
    load.mr = mr
    return sets, rounds, st, use, res


def features(keys, char, rounds, st, use, res):
    s = C.Counter(); u = C.Counter(); r = C.Counter(); R = 0
    for k, p in keys: s.update(st[(k, p)]); u.update(use[(k, p)]); r.update(res[(k, p)]); R += rounds[k]
    if not R: return None
    d = lambda a, b: a / b if b else 0
    fb = FIREBALLS.get(char, ())
    isfb = lambda m: bool(fb) and m.startswith(fb) and 'follow-up' not in m and 'Zanku' not in m
    fireballs = sum(v for m, v in u.items() if isfb(m))
    od_other = sum(v for m, v in u.items() if '(OD)' in m and not isfb(m))   # OD fireballs are zoning, not a gamble
    nd = s['after_block_n'] + s['wake_up_n']
    rk = [st_risk[kp] for kp in keys if kp in st_risk]
    fj = sum(v for m, v in u.items() if m in ('BAS_JUMP_F_START', 'BAS_Hi_JUMP_F_START'))   # capture labels (was 'BAS_JUMP_F', which never matched: 0 for everyone until 2026-12-08)
    return {
        'presses on defense': d(s['after_block_attack'] + s['wake_up_attack'], nd),
        'reversal-timing presses': d(s['after_block_attack_f0'] + s['wake_up_attack_f0'], nd),
        'parries on defense': d(s['after_block_parry'] + s['wake_up_parry'], nd),
        'raw Drive Rush': d(s['raw_drive_rush'], R), 'pressure DRC': d(s['pressure_drive_rush_cancel'], R), 'combo DRC': d(s['combo_drive_rush_cancel'], R),
        'throws': d(s['throws'], R), 'throw techs': d(s['throw_techs'], R),
        # T-61 (2026-12-16): only games whose capture has the counter flags; None (no deviation) when the pool has none
        'counter hits': s['cf_counter_hits'] / s['cf_rounds'] if s['cf_rounds'] else None,
        'punish counters': s['cf_punish_counters'] / s['cf_rounds'] if s['cf_rounds'] else None,
        'anti-air rate': d(s['jump_ins_anti_aired'], s['jump_ins_free']), 'perfect parries': d(s['perfect_parries'], R),
        'Drive Reversals': d(s['drive_reversals'], R), 'Drive Impacts': d(r['di'], R), 'OD specials (not fireballs)': d(od_other, R),
        'own whiffs': d(s['whiffs'], R), 'whiff punish rate': d(s['whiff_punishes'], s['whiff_chances']),
        'buttons pressed': d(s['decision_presses'], R), 'space': d(s['cornering_frames'] - s['cornered_frames'], s['active_frames']),
        'fireballs': d(fireballs, R), 'risky options': S.mean(rk) if rk else 0, 'forward jumps': d(fj, R),
    }


def matrix(con):
    """pools, adjusted feature values (character + shrunk band offset) for pools with 3+ sets, the pool bands, and the
    helpers to re-measure any subset of a pool's sets the same way (used by the stability check)."""
    sets, rounds, st, use, res = load(con); mr = load.mr
    pools = C.defaultdict(list); bychar = C.defaultdict(list)
    for k, dt, f, o, fc, oc, w in sets:
        for p, ch in ((f, fc), (o, oc)):
            if (k, p) in st and ch and '/' not in ch:
                pools[(p, ch)].append((dt, k, None if not w else int(w == p))); bychar[ch].append((k, p))
    cm = {ch: features(ks, ch, rounds, st, use, res) for ch, ks in bychar.items()}

    def rel(pc, keys):
        f = features([(k, pc[0]) for k in keys], pc[1], rounds, st, use, res)
        if not f or not cm.get(pc[1]): return None
        c = cm[pc[1]]   # a feature with no sample (None: counter hits without counter-flag captures) reads as the character's value
        return {a: 0 if f[a] is None or c[a] is None else f[a] - (0 if a in ABSOLUTE else c[a]) for a in f}
    X = {}
    for pc, v in pools.items():
        if len(v) >= 3:
            x = rel(pc, [k for _, k, _ in v])
            if x: X[pc] = x
    if len(X) < 10: return None
    F = list(next(iter(X.values())))
    band = {}
    for pc in X:
        vs = [m for _, k, _ in pools[pc] for m in mr.get((k, pc[0]), [])]
        band[pc] = band_of(S.median(vs)) if vs else None
    off = {}
    for b in set(band.values()) - {None}:
        g = [X[pc] for pc in X if band[pc] == b]; w = len(g) / (len(g) + BAND_K)
        off[b] = {a: 0 if a in ABSOLUTE else w * S.mean(x[a] for x in g) for a in F}
    adj = lambda pc, x: {a: x[a] - off[band[pc]][a] for a in F} if band.get(pc) in off else x
    XA = {pc: adj(pc, x) for pc, x in X.items()}
    mu = {a: S.mean(x[a] for x in XA.values()) for a in F}; sd = {a: S.pstdev(x[a] for x in XA.values()) or 1 for a in F}
    return dict(pools=pools, X=XA, F=F, band=band, off=off, mu=mu, sd=sd, rel=rel, adj=adj)


def score(M, x, char):
    """(archetype, secondary, ranked scores, z) for one adjusted feature vector."""
    F, mu, sd = M['F'], M['mu'], M['sd']
    z = {a: (x[a] - mu[a]) / sd[a] for a in F}
    sc = {n: sum(w * z[a] for a, w in sig.items()) / sum(abs(w) for w in sig.values()) for n, sig in SIGNATURES.items()}
    if char not in GRAPPLER_CHARS: sc['Throw-heavy'] = sc.pop('Grappler')
    rank = sorted(sc.items(), key=lambda t: -t[1])
    arch = rank[0][0] if rank[0][1] >= THRESHOLD else 'Balanced'
    sec = rank[1][0] if arch != 'Balanced' and rank[1][1] >= THRESHOLD and rank[0][1] - rank[1][1] <= MARGIN else None
    return arch, sec, rank, z


def boot_label(M, pc, keys, seed=0):
    """(label, secondary, share of the label, share of the secondary, Counter of labels) over BOOT resamples of keys."""
    rnd = random.Random(seed); cnt = C.Counter()
    for _ in range(BOOT):
        x = M['rel'](pc, [rnd.choice(keys) for _ in keys])
        if x: cnt[score(M, M['adj'](pc, x), pc[1])[0]] += 1
    (a, na), *rest = cnt.most_common() + [(None, 0)]
    sec, ns = rest[0] if rest else (None, 0)
    t = sum(cnt.values()) or 1
    return a, (sec if sec and ns / t >= SECOND else None), na / t, ns / t, cnt


def confidence(share):
    """High / Medium / Low for a label's bootstrap share (player_archetypes.score), the one scale every read uses (T-101)."""
    if share is None: return None
    return next((w for cut, w in CONFIDENCE if share >= cut), 'Low')


def compute(con, min_sets=MIN_SETS):
    M = matrix(con)
    if not M: return []
    out = []
    for (p, ch), x in M['X'].items():
        n = len(M['pools'][(p, ch)])
        if n < min_sets: continue
        _, _, rank, z = score(M, x, ch)
        arch, sec, share, sshare, cnt = boot_label(M, (p, ch), [k for _, k, _ in M['pools'][(p, ch)]], seed=p)
        sig = SIGNATURES.get('Grappler' if arch == 'Throw-heavy' else arch, {})
        top = sorted(((a, z[a] * (1 if sig.get(a, 0) >= 0 else -1)) for a in sig), key=lambda t: -t[1])[:3] if sig else \
            sorted(((a, z[a]) for a in M['F']), key=lambda t: -abs(t[1]))[:3]
        bd = M['band'].get((p, ch))
        ev = WHAT[arch].format(c=ch) + '. Strongest signs: ' + ', '.join(f"{a} {z[a]:+.1f}" for a, _ in top) + \
            f" (z vs the {ch} average{' and the ' + bd + ' band' if bd else ''}, {n} sets)."
        ev += f' {arch} in {share:.0%} of resamples of these sets' + (f', {sec} in {sshare:.0%}' if sec else '') + f' (confidence {confidence(share)}).'
        won = [w for _, _, w in M['pools'][(p, ch)] if w is not None]
        out.append(dict(player_id=p, character=ch, archetype=arch, secondary=sec, score=round(share, 2), sets=n,
                        sets_won=sum(won), sets_decided=len(won),
                        scores=json.dumps({k: round(v, 2) for k, v in rank} | {'resamples': {k: round(v / BOOT, 2) for k, v in cnt.most_common()}}),
                        evidence=ev))
    return out


# Tables: shotokan/store/schema.sql (2026-12-10). STORE.ensure(con) creates them.


def update(db, min_sets=MIN_SETS, dry=False):
    con = sqlite3.connect(db); STORE.ensure(con)
    rows = compute(con, min_sets)
    if not dry:
        now = datetime.datetime.now().isoformat(timespec='seconds')
        con.execute('delete from player_archetypes')
        con.executemany('insert into player_archetypes values (?,?,?,?,?,?,?,?,?,?,?)',
                        [(r['player_id'], r['character'], r['archetype'], r['secondary'], r['score'], r['sets'], r['sets_won'], r['sets_decided'],
                          r['scores'], r['evidence'], now) for r in rows])
        con.commit()
    con.close()
    return rows


def _pid(con, who):
    r = con.execute('select player_id from players where cfn_id=? or name=?', (who, who)).fetchone()
    if not r: sys.exit(f'no player {who}')
    return r[0]


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'player_archetype')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]; db = a[0]
    if '--override' in a:
        i = a.index('--override'); who, ch = a[i + 1], a[i + 2]
        con = sqlite3.connect(db); STORE.ensure(con); pid = _pid(con, who)
        if '--remove' in a:
            con.execute('delete from player_archetype_override where player_id=? and character=?', (pid, ch)); print('removed')
        else:
            arch = a[i + 3]
            if arch not in ARCHETYPES: sys.exit(f'unknown archetype {arch}: {", ".join(ARCHETYPES)}')
            reason = a[a.index('--reason') + 1] if '--reason' in a else None
            con.execute('insert or replace into player_archetype_override values (?,?,?,?,?)', (pid, ch, arch, reason, datetime.date.today().isoformat()))
            print(f'override {who} {ch} -> {arch}')
        con.commit(); con.close(); sys.exit()
    ms = int(a[a.index('--min-sets') + 1]) if '--min-sets' in a else MIN_SETS
    rows = update(db, ms, dry='--dry-run' in a)
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True); name = dict(con.execute('select player_id, name from players'))
    only = a[a.index('--player') + 1] if '--player' in a else None
    cnt = C.Counter(r['archetype'] for r in rows)
    print(f'{len(rows)} player archetypes (pools with {ms}+ sets):', dict(cnt.most_common()))
    for r in sorted(rows, key=lambda r: (r['archetype'], -r['sets'])):
        if only and name[r['player_id']] != only: continue
        print(f"  {r['archetype']:17} {name[r['player_id']]} ({r['character']}, {r['sets']} sets, score {r['score']}, {confidence(r['score'])}){' + ' + r['secondary'] if r['secondary'] else ''}")
