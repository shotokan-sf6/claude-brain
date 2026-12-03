"""Player archetypes (2026-12-03): one archetype per player per character, from all their sets on that character.

    python tools/player_archetype.py DB [--min-sets 5] [--dry-run] [--player NAME]
    python tools/player_archetype.py DB --override "NAME|CFN" CHARACTER ARCHETYPE --reason "..."   (reviewer's call)
    python tools/player_archetype.py DB --override "NAME|CFN" CHARACTER --remove

A set's own read (reads.archetype, the "set style") says how someone played one set; it flips from set to set (players
with 4+ sets match their usual set style in about half their sets). Pooled over 5+ sets on one character, style is
stable (split-half agreement 78-97%, work/archetypes-2026-12-03/). Method:
1. Per pool (player + character, all non-excluded sets) compute per-round behaviour (FEATURES below).
2. Measure each feature against the character's own average (all player-sets on that character), except fireball
   volume, which stays absolute (Zoner is partly about the character's kit).
3. Standardise across every pool with 3+ sets (z-scores).
4. Score each archetype as the weighted mean of its signature (SIGNATURES); the best score wins if it reaches
   THRESHOLD, else Balanced. A second archetype within MARGIN of the first and over the threshold is kept as `secondary`.
Results go to sf6.db table player_archetypes (rewritten each run); reviewer overrides live in player_archetype_override
and are never touched by a run. Runs at every ingest (shared_core_db.py) and before every publish.
"""
import collections as C, datetime, json, os, sqlite3, statistics as S, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MIN_SETS = 5
THRESHOLD = 0.45
MARGIN = 0.15
# ground fireballs by move-label prefix (from full_review_fireball_drive_rush.py, plus JP's Torbalan / Departure and Ed's Psycho Spark)
FIREBALLS = {
    'Ryu': ('Hadoken',), 'Ken': ('Hadoken',), 'Akuma': ('Gou Hadoken',), 'Luke': ('Sand Blast',),
    'Chun-Li': ('Kikoken', 'KIKOUKEN'), 'Guile': ('Sonic Boom', 'SONICBOOM'), 'AKI': ('Nightshade Pulse',),
    'Mai': ('Kachousen',), 'Ingrid': ('Sun Shot',), 'Sagat': ('High Tiger Shot', 'Low Tiger Shot', 'Tiger Shot'),
    'Dhalsim': ('Yoga Fire', 'YOGAFIRE'), 'Dee Jay': ('Air Slasher',), 'Terry': ('Power Wave',),
    'Rashid': ('Whirlwind Shot',), 'Juri': ('Fuha (stock release)',), 'JP': ('Torbalan', 'Departure'), 'Ed': ('Psycho Spark',),
}
ABSOLUTE = {'fireballs'}   # features not measured against the character's average
# archetype -> {feature: weight}; negative weight = less of it. Names and meanings: work/proposals/archetypes-v2.md
SIGNATURES = {
    'Rushdown':          {'buttons pressed': 1, 'pressure DRC': 1, 'combo DRC': 1, 'raw Drive Rush': 1, 'parries on defense': -1},
    'Footsies Enjoyer':  {'anti-air rate': 1, 'whiff punish rate': 1, 'perfect parries': 1, 'own whiffs': -1},
    'Space controller':  {'Drive Reversals': 1, 'throws': 1, 'space': 1, 'presses on defense': -1},
    'Counter-puncher':   {'reversal-timing presses': 1, 'punish counters': 1, 'presses on defense': 1, 'counter hits': 1},
    'Observer':          {'buttons pressed': -1, 'parries on defense': 1, 'raw Drive Rush': -1, 'pressure DRC': -1},
    'Wall':              {'perfect parries': 1, 'throw techs': 1, 'presses on defense': -1, 'counter hits': -1},
    # Maniac (Sean, 2026-12-03): lots of risk: wake-up reversals, big gambles when minus, Drive Impacts, neutral skips.
    # It absorbed the earlier Gambler (Drive Impact / OD heavy): their scores correlated 0.56 and the clearest Gambler was the top Maniac.
    'Maniac':            {'risky options': 2, 'Drive Impacts': 2, 'OD specials (not fireballs)': 1, 'forward jumps': 1,
                          'presses on defense': 1, 'reversal-timing presses': 1},
    'Zoner':             {'fireballs': 2, 'raw Drive Rush': -1, 'pressure DRC': -1, 'anti-air rate': 1},
    'Grappler':          {'throws': 2, 'presses on defense': -0.5, 'combo DRC': -0.5},
}
WHAT = {   # one line per archetype for the evidence text
    'Rushdown': 'presses and Drive Rushes more than the average {c}, rarely parries on defense',
    'Footsies Enjoyer': 'anti-airs, whiff punishes and perfect-parries more than the average {c}, whiffs less',
    'Space controller': 'Drive Reversals, throws and takes ground more than the average {c}, presses less on defense',
    'Counter-puncher': 'presses on defense at reversal timing and lands punish counters more than the average {c}',
    'Observer': 'presses fewer buttons and Drive Rushes less than the average {c}, parries on defense',
    'Wall': 'perfect-parries and techs throws more than the average {c}, rarely presses on defense',
    'Maniac': 'takes more risks than the average {c}: wake-up reversals, Drive Impacts and OD gambles, pressing when minus, jumps and other neutral skips',
    'Zoner': 'throws a lot of fireballs and Drive Rushes less, keeping the opponent out',
    'Grappler': 'throws (command grabs included) far more than the average {c}',
    'Balanced': 'no style stands out against the average {c}',
}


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
    fj = sum(v for m, v in u.items() if m == 'BAS_JUMP_F')
    return {
        'presses on defense': d(s['after_block_attack'] + s['wake_up_attack'], nd),
        'reversal-timing presses': d(s['after_block_attack_f0'] + s['wake_up_attack_f0'], nd),
        'parries on defense': d(s['after_block_parry'] + s['wake_up_parry'], nd),
        'raw Drive Rush': d(s['raw_drive_rush'], R), 'pressure DRC': d(s['pressure_drive_rush_cancel'], R), 'combo DRC': d(s['combo_drive_rush_cancel'], R),
        'throws': d(s['throws'], R), 'throw techs': d(s['throw_techs'], R),
        'counter hits': d(s['counter_hits'], R), 'punish counters': d(s['punish_counters'], R),
        'anti-air rate': d(s['jump_ins_anti_aired'], s['jump_ins_free']), 'perfect parries': d(s['perfect_parries'], R),
        'Drive Reversals': d(s['drive_reversals'], R), 'Drive Impacts': d(r['di'], R), 'OD specials (not fireballs)': d(od_other, R),
        'own whiffs': d(s['whiffs'], R), 'whiff punish rate': d(s['whiff_punishes'], s['whiff_chances']),
        'buttons pressed': d(s['decision_presses'], R), 'space': d(s['cornering_frames'] - s['cornered_frames'], s['active_frames']),
        'fireballs': d(fireballs, R), 'risky options': S.mean(rk) if rk else 0, 'forward jumps': d(fj, R),
    }


def compute(con, min_sets=MIN_SETS):
    sets, rounds, st, use, res = load(con)
    pools = C.defaultdict(list); bychar = C.defaultdict(list)
    for k, dt, f, o, fc, oc, w in sets:
        for p, ch in ((f, fc), (o, oc)):
            if (k, p) in st and ch and '/' not in ch:
                pools[(p, ch)].append((dt, k, None if not w else int(w == p))); bychar[ch].append((k, p))
    cm = {ch: features(ks, ch, rounds, st, use, res) for ch, ks in bychar.items()}
    X = {}
    for pc, v in pools.items():
        if len(v) < 3: continue
        f = features([(k, pc[0]) for _, k, _ in v], pc[1], rounds, st, use, res)
        if f and cm.get(pc[1]): X[pc] = {a: f[a] - (0 if a in ABSOLUTE else cm[pc[1]][a]) for a in f}
    if len(X) < 10: return []
    F = list(next(iter(X.values())))
    mu = {a: S.mean(x[a] for x in X.values()) for a in F}; sd = {a: S.pstdev(x[a] for x in X.values()) or 1 for a in F}
    out = []
    for (p, ch), x in X.items():
        n = len(pools[(p, ch)])
        if n < min_sets: continue
        z = {a: (x[a] - mu[a]) / sd[a] for a in F}
        sc = {name: sum(w * z[a] for a, w in sig.items()) / sum(abs(w) for w in sig.values()) for name, sig in SIGNATURES.items()}
        rank = sorted(sc.items(), key=lambda t: -t[1])
        arch = rank[0][0] if rank[0][1] >= THRESHOLD else 'Balanced'
        sec = rank[1][0] if arch != 'Balanced' and rank[1][1] >= THRESHOLD and rank[0][1] - rank[1][1] <= MARGIN else None
        sig = SIGNATURES.get(arch, {})
        top = sorted(((a, z[a] * (1 if sig.get(a, 0) >= 0 else -1)) for a in sig), key=lambda t: -t[1])[:3] if sig else \
            sorted(((a, z[a]) for a in F), key=lambda t: -abs(t[1]))[:3]
        ev = WHAT[arch].format(c=ch) + '. Strongest signs: ' + ', '.join(f"{a} {z[a]:+.1f}" for a, _ in top) + f' (z vs the {ch} average, {n} sets).'
        won = [w for _, _, w in pools[(p, ch)] if w is not None]
        out.append(dict(player_id=p, character=ch, archetype=arch, secondary=sec, score=round(rank[0][1], 2), sets=n,
                        sets_won=sum(won), sets_decided=len(won), scores=json.dumps({k: round(v, 2) for k, v in rank}), evidence=ev))
    return out


SCHEMA = """CREATE TABLE IF NOT EXISTS player_archetypes (player_id INTEGER, character TEXT, archetype TEXT, secondary TEXT, score REAL,
  sets INTEGER, sets_won INTEGER, sets_decided INTEGER, scores TEXT, evidence TEXT, computed_at TEXT, PRIMARY KEY (player_id, character));
CREATE TABLE IF NOT EXISTS player_archetype_override (player_id INTEGER, character TEXT, archetype TEXT, reason TEXT, added TEXT,
  PRIMARY KEY (player_id, character));"""


def update(db, min_sets=MIN_SETS, dry=False):
    con = sqlite3.connect(db); con.executescript(SCHEMA)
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
    a = sys.argv[1:]; db = a[0]
    if '--override' in a:
        i = a.index('--override'); who, ch = a[i + 1], a[i + 2]
        con = sqlite3.connect(db); con.executescript(SCHEMA); pid = _pid(con, who)
        if '--remove' in a:
            con.execute('delete from player_archetype_override where player_id=? and character=?', (pid, ch)); print('removed')
        else:
            arch = a[i + 3]
            if arch not in SIGNATURES and arch != 'Balanced': sys.exit(f'unknown archetype {arch}: {", ".join(list(SIGNATURES) + ["Balanced"])}')
            reason = a[a.index('--reason') + 1] if '--reason' in a else None
            con.execute('insert or replace into player_archetype_override values (?,?,?,?,?)', (pid, ch, arch, reason, datetime.date.today().isoformat()))
            print(f'override {who} {ch} -> {arch}')
        con.commit(); con.close(); sys.exit()
    ms = int(a[a.index('--min-sets') + 1]) if '--min-sets' in a else MIN_SETS
    rows = update(db, ms, dry='--dry-run' in a)
    con = sqlite3.connect(db); name = dict(con.execute('select player_id, name from players'))
    only = a[a.index('--player') + 1] if '--player' in a else None
    cnt = C.Counter(r['archetype'] for r in rows)
    print(f'{len(rows)} player archetypes (pools with {ms}+ sets):', dict(cnt.most_common()))
    for r in sorted(rows, key=lambda r: (r['archetype'], -r['sets'])):
        if only and name[r['player_id']] != only: continue
        print(f"  {r['archetype']:17} {name[r['player_id']]} ({r['character']}, {r['sets']} sets, score {r['score']}){' + ' + r['secondary'] if r['secondary'] else ''}")
