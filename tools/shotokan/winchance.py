"""Round win chance from the game state (T-12 step 2, shog 2026-12-19; step 1 and its checks: work\\t12\\findings.md).

A logistic model of P(a player wins the round | the state at one moment): both players' health, Drive, burnout, super,
corner and the score, and how much a health lead is worth as the round runs down. It knows only the state, not who is
playing (no MR, no characters): the line is the state's view, not a prediction about these two players (shog's Q3,
2026-12-19: a state-only line with CAPTION; player strength waits for step 3).

P is computed at read time from a `round_states` row (shotokan/timeline.py) with the weights in
tools\\winchance_weights.json; nothing is stored in sf6.db (shog's Q1: no new column).

Features (p1 minus p2, so the model is antisymmetric: P(p1) + P(p2) = 1, exactly 50% at an even state):
  hd           health share difference (hp / the round's starting hp, 0-1)
  hd_el        hd x elapsed, elapsed = (99 - round timer) / 99
  hd_el2       hd x elapsed^2 (a lead counts for more later in the round)
  drive_d      Drive in bars (0-6)
  burnout_d    burnt out 0 / 1
  super_d      super in bars (0-3)
  lvl3_d       super at Level 3 0 / 1
  corner_d     cornered 0 / 1 (round_states pN_cornered: within 0.75 squares of the wall)
  rpt_d        on round point (rounds won >= rounds to win - 1; rounds to win = 2, or more when one side won more)
  gpt_d        on game point (an FTn set: games won before this game >= n - 1; none without a target)
No intercept. Step 1 fitted the same model with health split into a per-side term and hd (identical columns); the
weights file holds their sum as hd.

The fit (moved over from work\\t12\\model.py, numpy only):
  - decided rounds (round_states winner p1 / p2) of non-excluded sets; the round_end row is left out (the state after
    the KO is the answer, not a moment of play);
  - every row is added mirrored (p1 and p2 swapped, label flipped);
  - each row is weighted 1 / (rows in its round), so every round counts once however densely it is sampled;
  - Newton / IRLS on the weighted log loss with a tiny ridge (L2 = 1e-4, as sklearn's C = 1e4 in step 1);
  - a 5-fold cross-validation grouped by set: out-of-fold log loss, Brier and calibration (ECE, 10 bins, both
    orientations) against the health-only baseline (hd alone).

Swings: for a combo_end, burnout_start, super or wakeup row, P after (that row) minus P before (the round's last row at an
earlier frame), for the player whose event it is (combo_end: the attacker).

  p(row, ctx=None, weights=None)            P(p1 wins the round) for one round_states row (a dict)
  features(row, ctx=None)                   the feature dict (p1 minus p2)
  load(path=None, version=None)             one weights version (the current one by default)
  contexts(con, set_key)                    {replay_id: ctx}: rounds to win and game point per game
  lines(con, set_key, game=None, weights=None)  per game and round: (row, P(p1)) points, swings, names
  fit(con, since=None, folds=5)             a new fit and its cross-validation (no file written)
  write_version(res, path=None, note=None)  append it to the weights file as the new current version
  fit_text(res, old=None) / show_text(...)  what the CLI prints
  corner_value(char=None, version=None)     the corner's worth in health (T-155): fraction of max health and damage
  max_health(char)                          a character's max health (MAX_HEALTH, else 10,000)

Corner value (T-155, shog 2026-12-19, C1): being cornered priced in health. At an even state the logit moves by the
cornered coefficient; a health-share change moves it by the health slope hd + hd_el x el + hd_el2 x el^2. So the corner is
worth |corner_d| / slope of the cornered player's max health. Reference moment: @50 (el = 49/99), the findings' read-out
moment (work\\t12\\findings.md section 2); the slope doesn't depend on the health level, only on the timer. It refits with
every weights version (read from the version given, the current one by default). v2: 0.3045 / 4.10 = 7.4% of max health,
742 damage at 10,000, -7.6 win-% at an even state.

  py tools\\cli.py winchance fit [--since DATE] [--dry] | show SET_KEY [--game N] [--step S] [--version V] | corner [--char C]
"""
import datetime as _dt
import json, math, os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

WEIGHTS_FILE = os.path.join(TOOLS, 'winchance_weights.json')
FEATURES = ('hd', 'hd_el', 'hd_el2', 'drive_d', 'burnout_d', 'super_d', 'lvl3_d', 'corner_d', 'rpt_d', 'gpt_d')
HEALTH_ONLY = ('hd',)
SWING_TRIGGERS = ('combo_end', 'burnout_start', 'super', 'wakeup')
CAPTION = "From the game state only, not who's playing; least reliable late in long rounds."
L2 = 1e-4                     # ridge on the coefficients (sklearn C = 1e4 in step 1): next to none
DRIVE_BAR, SUPER_BAR = 10000, 10000
ROUNDS_TO_WIN = 2
STATE_COLS = ('round', 'frame', 'round_timer', 'trigger', 'side', 'detail', 'value',
              'p1_hp', 'p1_hp_max', 'p1_drive', 'p1_burnout', 'p1_super', 'p1_cornered',
              'p2_hp', 'p2_hp_max', 'p2_drive', 'p2_burnout', 'p2_super', 'p2_cornered',
              'p1_rounds', 'p2_rounds', 'winner')
TRIGGER_TEXT = {'round_start': 'round start', 'combo_end': 'combo', 'knockdown': 'knockdown', 'wakeup': 'wake-up',
                'burnout_start': 'burnout', 'burnout_end': 'burnout over', 'super': 'super', 'drive_impact': 'Drive Impact',
                'drive_spend': 'Drive spend', 'neutral_reset': 'neutral', 'tick': '', 'round_end': 'round end'}


# ---------------------------------------------------------------- the state -> P (pure Python: no numpy at read time)

def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def side_state(row, s, ctx=None):
    """One player's model inputs from a round_states row: health share, Drive and super in bars, flags, round / game point."""
    ctx = ctx or {}
    hp_max = row.get(f'{s}_hp_max') or 0
    hp = _clip((row.get(f'{s}_hp') or 0) / hp_max, 0.0, 1.0) if hp_max > 0 else 0.0
    sup = row.get(f'{s}_super') or 0
    rtw = ctx.get('rtw') or ROUNDS_TO_WIN
    return dict(hp=hp, drive=_clip(row.get(f'{s}_drive') or 0, 0, 60000) / DRIVE_BAR,
                burnout=1 if row.get(f'{s}_burnout') else 0, super=_clip(sup, 0, 30000) / SUPER_BAR,
                lvl3=1 if sup >= 30000 else 0, corner=1 if row.get(f'{s}_cornered') else 0,
                rpt=1 if (row.get(f'{s}_rounds') or 0) >= rtw - 1 else 0, gpt=1 if ctx.get(f'{s}_gpt') else 0)


def features(row, ctx=None):
    """The model's features for a round_states row (a dict), p1 minus p2. ctx: {'rtw', 'p1_gpt', 'p2_gpt'} (contexts())."""
    a, b = side_state(row, 'p1', ctx), side_state(row, 'p2', ctx)
    t = row.get('round_timer')
    el = (99 - _clip(99 if t is None else t, 0, 99)) / 99.0
    hd = a['hp'] - b['hp']
    return dict(hd=hd, hd_el=hd * el, hd_el2=hd * el * el, drive_d=a['drive'] - b['drive'], burnout_d=a['burnout'] - b['burnout'],
                super_d=a['super'] - b['super'], lvl3_d=a['lvl3'] - b['lvl3'], corner_d=a['corner'] - b['corner'],
                rpt_d=a['rpt'] - b['rpt'], gpt_d=a['gpt'] - b['gpt'])


def _sigmoid(z):
    return 1.0 / (1.0 + math.exp(-z)) if z >= 0 else math.exp(z) / (1.0 + math.exp(z))


def p(row, ctx=None, weights=None):
    """P(p1 wins the round) at this row's state. weights: a version dict from load() (the current one when None)."""
    coef = (weights or load())['coef']
    f = features(row, ctx)
    return _sigmoid(sum(coef.get(k, 0.0) * v for k, v in f.items()))


def p_pair(row, ctx=None, weights=None):
    """(P(p1), P(p2)); they sum to 1."""
    x = p(row, ctx, weights)
    return x, 1.0 - x


# ---------------------------------------------------------------- the weights file

def _read(path=None):
    with open(path or WEIGHTS_FILE, encoding='utf-8') as f:
        return json.load(f)


def load(path=None, version=None):
    """One weights version: {'version', 'coef', 'fitted_at', 'cv', ...}; the file's current one unless version is given."""
    d = _read(path)
    want = d['current'] if version is None else int(version)
    for v in d['versions']:
        if v['version'] == want:
            return v
    raise KeyError(f'no weights version {want} in {path or WEIGHTS_FILE}')


def write_version(res, path=None, note=None):
    """Append a fit() result to the weights file as a new version and make it current. Returns the version number."""
    path = path or WEIGHTS_FILE
    d = _read(path) if os.path.exists(path) else {'about': ABOUT, 'current': None, 'versions': []}
    n = max((v['version'] for v in d['versions']), default=0) + 1
    entry = dict(version=n, fitted_at=_dt.datetime.now().strftime('%Y-%m-%d %H:%M'), note=note or '',
                 since=res.get('since'), sampling=res.get('sampling'), data=res['data'],
                 coef={k: round(res['coef'][k], 6) for k in FEATURES}, cv=res['cv'])
    d['versions'].append(entry)
    d['current'] = n
    d['about'] = ABOUT
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(d, f, indent=1, ensure_ascii=False)
        f.write('\n')
    os.replace(tmp, path)
    return n


# ---------------------------------------------------------------- the corner in health (T-155)

CORNER_REF_TIMER = 50         # the findings' read-out moment (work\t12\findings.md section 2): mid-round
# Max health by character (the captures' hp_max at round start, round_states 2026-12-19: every game of every character read
# one value). frame_data has no max health; a character not listed here is 10,000.
MAX_HEALTH = {'Akuma': 9000, 'Alex': 10500, 'Arjun': 10500, 'E Honda': 10500, 'Marisa': 10500, 'Zangief': 11000}
DEFAULT_MAX_HEALTH = 10000


def max_health(char=None):
    """A character's max health (MAX_HEALTH; 10,000 for anyone else or no character)."""
    return MAX_HEALTH.get(char, DEFAULT_MAX_HEALTH) if char else DEFAULT_MAX_HEALTH


def health_slope(coef, timer=CORNER_REF_TIMER):
    """d logit / d health-share difference at a round timer: hd + hd_el x el + hd_el2 x el^2, el = (99 - timer) / 99."""
    el = (99 - _clip(timer, 0, 99)) / 99.0
    return coef.get('hd', 0.0) + coef.get('hd_el', 0.0) * el + coef.get('hd_el2', 0.0) * el * el


def corner_value(char=None, version=None, timer=CORNER_REF_TIMER, weights=None, path=None):
    """Being cornered, priced in health (T-155 C1): {'frac' (of max health), 'damage' (frac x the cornered character's max
    health), 'hp_max', 'win_pct' (the win-% it costs at an even state, negative), 'timer', 'version'}.
    char: the cornered character (whose health the damage is counted in). weights: a version dict (else load(path, version))."""
    w = weights or load(path, version)
    coef = w['coef']
    slope = health_slope(coef, timer)
    c = coef.get('corner_d', 0.0)
    frac = abs(c) / slope if slope > 0 else 0.0
    hp = max_health(char)
    return dict(frac=frac, damage=int(round(frac * hp)), hp_max=hp, win_pct=100 * (_sigmoid(-abs(c)) - 0.5), timer=timer,
                version=w.get('version'))


def corner_text(char=None, version=None, weights=None, path=None):
    cv = corner_value(char, version, weights=weights, path=path)
    who = char or 'any character'
    return (f"corner value (weights v{cv['version']}, @{cv['timer']}, even state): cornered costs {cv['win_pct']:.1f} win-%, "
            f"the same as {100 * cv['frac']:.1f}% health = {cv['damage']:,} damage for {who} ({cv['hp_max']:,} max health)")


ABOUT = ('Round win-chance weights (shotokan/winchance.py, T-12). P(p1 wins the round) = sigmoid(sum coef[k] * feature[k]), '
         'features p1 minus p2, no intercept. Each version is one fit; "current" is the one read. Written only by '
         'cli.py winchance fit.')


# ---------------------------------------------------------------- per-game context (rounds to win, game point)

def contexts(con, set_key):
    """{replay_id: {'rtw', 'p1_gpt', 'p2_gpt'}} for one set (or every set when set_key is None)."""
    import re
    ft = re.compile(r'FT(\d+)')
    where, args = ('WHERE g.set_key = ?', (set_key,)) if set_key else ('', ())
    games = con.execute(f'SELECT g.set_key, g.replay_id, g.game_no, g.p1_player_id, g.p2_player_id, g.winner_player_id, s.format '
                        f'FROM games g JOIN sets s ON s.set_key = g.set_key {where} ORDER BY g.set_key, g.game_no', args).fetchall()
    w2 = ('WHERE set_key = ? AND' if set_key else 'WHERE') + " winner IN ('p1', 'p2')"
    won = {}
    for rid, side, n in con.execute(f'SELECT replay_id, winner, COUNT(DISTINCT round) FROM round_states {w2} GROUP BY replay_id, winner', args):
        won[rid] = max(won.get(rid, 0), n)
    out, cur, tally, target = {}, None, {}, None
    for sk, rid, _gno, a, b, winner, fmt in games:
        if sk != cur:
            cur, tally = sk, {}
            m = ft.search(fmt or '')
            target = int(m.group(1)) if m else None
        out[rid] = dict(rtw=max(ROUNDS_TO_WIN, won.get(rid, 0)),
                        p1_gpt=int(target is not None and tally.get(a, 0) >= target - 1),
                        p2_gpt=int(target is not None and tally.get(b, 0) >= target - 1))
        if winner is not None:
            tally[winner] = tally.get(winner, 0) + 1
    return out


# ---------------------------------------------------------------- one set: the line and its swings


def swings(points):
    """points: one round's [(row, P(p1))] in frame order (no round_end). -> [swing dict] for SWING_TRIGGERS rows that have
    an earlier-frame row before them. swing = P after - P before for the event's player (combo_end: the attacker)."""
    out = []
    for i, (row, after) in enumerate(points):
        if row.get('trigger') not in SWING_TRIGGERS or row.get('side') not in ('p1', 'p2'):
            continue
        before = None
        for prow, pp in reversed(points[:i]):
            if prow.get('frame') is not None and row.get('frame') is not None and prow['frame'] < row['frame']:
                before = pp; break
        if before is None:
            continue
        s = row['side']
        b, a = (before, after) if s == 'p1' else (1 - before, 1 - after)
        out.append(dict(row=row, side=s, before=b, after=a, swing=a - b, swing_p1=after - before))
    return out


def lines(con, set_key, game=None, weights=None):
    """One set's win-chance line: [{'game_no', 'replay_id', 'names': {'p1', 'p2'}, 'rounds': [{'round', 'score', 'winner',
    'end', 'points': [(row, P(p1))], 'swings': [...]}], 'top': the 3 biggest swings}]."""
    weights = weights or load()
    sk = con.execute('SELECT set_key FROM sets WHERE set_key = ? OR set_key LIKE ? ORDER BY set_key = ? DESC LIMIT 1',
                     (set_key, set_key + '%', set_key)).fetchone()
    if not sk:
        raise KeyError(f'no set {set_key}')
    sk = sk[0]
    ctx = contexts(con, sk)
    names = dict(con.execute('SELECT player_id, name FROM players'))
    out = []
    for rid, gno, a, b in con.execute('SELECT replay_id, game_no, p1_player_id, p2_player_id FROM games WHERE set_key = ? '
                                      'ORDER BY game_no', (sk,)).fetchall():
        if game and gno != game:
            continue
        rows = [dict(zip(STATE_COLS, r)) for r in con.execute(
            f"SELECT {','.join(STATE_COLS)} FROM round_states WHERE set_key = ? AND replay_id = ? ORDER BY round, frame, rowid", (sk, rid))]
        g = dict(game_no=gno, replay_id=rid, set_key=sk, names={'p1': names.get(a) or 'P1', 'p2': names.get(b) or 'P2'}, rounds=[])
        by_round = {}
        for r in rows:
            by_round.setdefault(r['round'], []).append(r)
        for rnd in sorted(by_round):
            rr = by_round[rnd]
            end = next((r for r in rr if r['trigger'] == 'round_end'), None)
            pts = [(r, p(r, ctx.get(rid), weights)) for r in rr if r['trigger'] != 'round_end']
            g['rounds'].append(dict(round=rnd, score=(rr[0]['p1_rounds'], rr[0]['p2_rounds']), winner=rr[0]['winner'], end=end,
                                    points=pts, swings=swings(pts)))
        allsw = [dict(sw, round=r['round']) for r in g['rounds'] for sw in r['swings']]
        g['top'] = sorted(allsw, key=lambda s: -abs(s['swing_p1']))[:3]
        out.append(g)
    return out


# ---------------------------------------------------------------- the fit (numpy, imported here only)

def _rows_for_fit(con, since=None):
    """(X list of feature tuples, y, round keys, set keys, played dates) for the decided rounds of non-excluded sets."""
    q = (f"SELECT r.set_key, r.replay_id, {','.join('r.' + c for c in STATE_COLS)}, s.played_date "
         "FROM round_states r JOIN sets s ON s.set_key = r.set_key "
         "WHERE s.excluded IS NULL AND r.winner IN ('p1', 'p2') AND r.trigger <> 'round_end'"
         + (' AND s.played_date >= ?' if since else ''))
    ctx = contexts(con, None)
    X, y, rk, sk = [], [], [], []
    for rec in con.execute(q, (since,) if since else ()):
        row = dict(zip(STATE_COLS, rec[2:-1]))
        f = features(row, ctx.get(rec[1]))
        X.append(tuple(f[k] for k in FEATURES))
        y.append(1 if row['winner'] == 'p1' else 0)
        rk.append(f"{rec[1]}:{row['round']}")
        sk.append(rec[0])
    return X, y, rk, sk


def _irls(X, y, w, l2=L2, iters=50, tol=1e-10):
    """Weighted logistic regression, no intercept, by Newton's method. X (n, k), y 0/1, w weights. -> coefficients (k,)."""
    import numpy as np
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        z = X @ b
        pz = 1.0 / (1.0 + np.exp(-z))
        g = X.T @ (w * (pz - y)) + l2 * b
        H = (X * (w * pz * (1 - pz))[:, None]).T @ X + l2 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        b -= step
        if np.max(np.abs(step)) < tol:
            break
    return b


def _mirrored_fit(X, y, w):
    """Every row added mirrored (features negated, label flipped): the fit is antisymmetric by construction."""
    import numpy as np
    return _irls(np.vstack([X, -X]), np.r_[y, 1 - y], np.r_[w, w])


def _predict(X, b):
    import numpy as np
    return 1.0 / (1.0 + np.exp(-(X @ b)))


def group_folds(groups, k=5):
    """Folds grouped by set (as sklearn's GroupKFold): biggest groups first, each to the lightest fold. -> [test index arrays]."""
    import numpy as np
    groups = np.asarray(groups)
    uniq, inv, counts = np.unique(groups, return_inverse=True, return_counts=True)
    fold_of = np.zeros(len(uniq), dtype=int)
    load_ = np.zeros(k)
    for gi in np.argsort(-counts, kind='stable'):
        f = int(np.argmin(load_)); fold_of[gi] = f; load_[f] += counts[gi]
    rf = fold_of[inv]
    return [np.where(rf == f)[0] for f in range(k)]


def scores(y, pr, w, bins=10):
    """Weighted log loss, Brier and calibration on both orientations (the curve is symmetric around 50%)."""
    import numpy as np
    pc = np.clip(pr, 1e-6, 1 - 1e-6)
    ll = float(-np.sum(w * (y * np.log(pc) + (1 - y) * np.log(1 - pc))) / np.sum(w))
    br = float(np.sum(w * (pr - y) ** 2) / np.sum(w))
    yy, pp, ww = np.r_[y, 1 - y], np.r_[pr, 1 - pr], np.r_[w, w]
    edges = np.linspace(0, 1, bins + 1)
    curve, ece, W = [], 0.0, np.sum(ww)
    for i in range(bins):
        m = (pp >= edges[i]) & ((pp < edges[i + 1]) if i < bins - 1 else (pp <= 1))
        if not m.any():
            continue
        pw, yw = float(np.average(pp[m], weights=ww[m])), float(np.average(yy[m], weights=ww[m]))
        curve.append(dict(bin=f'{int(edges[i] * 100)}-{int(edges[i + 1] * 100)}%', pred=round(pw, 4), obs=round(yw, 4),
                          rounds_weight=round(float(np.sum(ww[m])), 1)))
        ece += float(np.sum(ww[m])) / W * abs(pw - yw)
    return dict(log_loss=round(ll, 4), brier=round(br, 4), ece=round(ece, 4), curve=curve)


def fit(con, since=None, folds=5):
    """Fit on round_states (read-only) and cross-validate. -> {'coef', 'cv': {'model', 'health_only', 'always_50'}, 'data', ...}."""
    import numpy as np
    X, y, rk, sk = _rows_for_fit(con, since)
    if not X:
        raise ValueError('no decided rounds to fit on' + (f' since {since}' if since else ''))
    X, y = np.asarray(X, dtype=float), np.asarray(y, dtype=float)
    _, inv, cnt = np.unique(np.asarray(rk), return_inverse=True, return_counts=True)
    w = 1.0 / cnt[inv]                                         # each round counts once
    b = _mirrored_fit(X, y, w)
    hcol = [FEATURES.index(c) for c in HEALTH_ONLY]
    oof, oofh = np.zeros(len(y)), np.zeros(len(y))
    fl = group_folds(sk, folds) if folds and folds >= 2 and len(set(sk)) >= folds else []
    for te in fl:
        tr = np.setdiff1d(np.arange(len(y)), te, assume_unique=True)
        oof[te] = _predict(X[te], _mirrored_fit(X[tr], y[tr], w[tr]))
        oofh[te] = _predict(X[te][:, hcol], _mirrored_fit(X[tr][:, hcol], y[tr], w[tr]))
    cv = dict(folds=len(fl), always_50=dict(log_loss=round(math.log(2), 4), brier=0.25))
    if fl:
        cv['model'] = scores(y, oof, w)
        cv['health_only'] = scores(y, oofh, w)
        cv['health_only'].pop('curve')
    full = con.execute("SELECT 1 FROM round_states WHERE trigger = 'tick' AND round_timer >= 40 LIMIT 1").fetchone()
    return dict(coef={k: float(v) for k, v in zip(FEATURES, b)}, cv=cv, since=since,
                sampling='events + 1 s ticks over the whole round' if full else 'events + 1 s ticks under @40',
                data=dict(rows=int(len(y)), rounds=int(len(cnt)), sets=int(len(set(sk)))))


# ---------------------------------------------------------------- text

def _pct(x):
    return f'{100 * x:.1f}%'


def fit_text(res, old=None):
    """The fit, its cross-validation and the coefficients (against the current version when old is given)."""
    d, cv = res['data'], res['cv']
    L = [f"win-chance fit{' since ' + res['since'] if res.get('since') else ''}: {d['rows']:,} moments, {d['rounds']:,} rounds, "
         f"{d['sets']:,} sets ({res.get('sampling')})"]
    if 'model' in cv:
        m, h = cv['model'], cv['health_only']
        L.append(f"cross-validation ({cv['folds']} folds grouped by set, out of fold; lower is better):")
        L.append(f"  {'':<14} {'log loss':>9} {'Brier':>7} {'ECE':>8}")
        L.append(f"  {'always 50%':<14} {cv['always_50']['log_loss']:>9.4f} {0.25:>7.4f} {'':>8}")
        L.append(f"  {'health only':<14} {h['log_loss']:>9.4f} {h['brier']:>7.4f} {100 * h['ece']:>6.2f}pt")
        L.append(f"  {'this model':<14} {m['log_loss']:>9.4f} {m['brier']:>7.4f} {100 * m['ece']:>6.2f}pt")
        L.append('calibration (model says -> happened):')
        L.append('  ' + '  '.join(f"{_pct(c['pred'])}->{_pct(c['obs'])}" for c in m['curve']))
    else:
        L.append('cross-validation skipped: fewer sets than folds')
    L.append('coefficients' + (f" (current v{old['version']} in brackets)" if old else '') + ':')
    for k in FEATURES:
        L.append(f"  {k:<10} {res['coef'][k]:>9.4f}" + (f"   ({old['coef'].get(k, 0):.4f})" if old else ''))
    return '\n'.join(L)


def _who(g, s):
    return g['names'][s]


def _event_text(g, row):
    t = row.get('trigger')
    if t == 'tick':
        return ''
    s = row.get('side')
    w = TRIGGER_TEXT.get(t, t)
    who = f"{_who(g, s)} " if s in ('p1', 'p2') else ''
    extra = ''
    if t == 'combo_end':
        extra = f" ({row.get('detail')}, {row.get('value') or 0:,} damage)"
    elif t in ('super', 'drive_spend') and row.get('detail'):
        extra = f" ({row['detail']})"
    return f'{who}{w}{extra}'


def swing_text(g, sw):
    row = sw['row']
    who = _who(g, sw['side'])
    return (f"G{g['game_no']} R{sw['round']} @{row.get('round_timer')}  {_event_text(g, row)}: {who} "
            f"{round(100 * sw['before'])} -> {round(100 * sw['after'])} ({100 * sw['swing']:+.0f})")


def sampled(points, step=5):
    """The first point in each step-second slice of the round timer (99, 99-step, ...), so a line reads at about step s."""
    out, seen = [], set()
    for row, pr in points:
        t = row.get('round_timer')
        k = (99 - (99 if t is None else t)) // step if step else len(out)
        if k in seen:
            continue
        seen.add(k); out.append((row, pr))
    return out


def show_text(con, set_key, game=None, step=5, weights=None):
    """Per round: the line at about `step` s (timer, each player's P), then each game's 3 biggest swings."""
    weights = weights or load()
    gs = lines(con, set_key, game, weights)
    if not gs:
        return f'{set_key}: no games'
    L = [f"{gs[0]['set_key']}: round win chance (weights v{weights['version']}). {CAPTION}"]
    for g in gs:
        n1, n2 = g['names']['p1'], g['names']['p2']
        wid = max(len(n1), len(n2), 4)
        L.append('')
        L.append(f"G{g['game_no']}  {n1} vs {n2}")
        for r in g['rounds']:
            win = g['names'].get(r['winner']) if r['winner'] else None
            end = r['end']
            word = {'ko': 'KO', 'time': 'time-out'}.get((end or {}).get('detail'))
            how = f" ({word} @{end['round_timer']})" if end and word else (f" (@{end['round_timer']})" if end else '')
            L.append(f"  G{g['game_no']} R{r['round']}  score {r['score'][0]}-{r['score'][1]}, round to {win or 'no one'}{how}")
            if not r['points']:
                L.append('    (no timeline rows)'); continue
            L.append(f"    {'':>4}  {n1:>{wid}}  {n2:>{wid}}")
            for row, pr in sampled(r['points'], step):
                L.append(f"    {'@' + str(row.get('round_timer')):>4}  {round(100 * pr):>{wid}}  {round(100 * (1 - pr)):>{wid}}  {_event_text(g, row)}".rstrip())
        L.append(f"  G{g['game_no']} biggest swings:")
        for i, sw in enumerate(g['top'], 1):
            L.append(f'    {i}. {swing_text(g, sw)}')
        if not g['top']:
            L.append('    (none)')
    return '\n'.join(L)
