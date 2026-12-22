"""A review folder and the steps that fill it, in the order a review runs them.

reviews\\<YYYY-MM>\\<date>_<type>_<opponent>\\
  manifest.json     blind pre-set facts (first game header only)          manifest()
  prediction.json   the blind prediction, stored in sf6.db before analysis  predict(); stored_prediction() finds it again
  review\\           analyzer output (report.md, hits.json, ...)            analyze()
  meta.json         what the set is + review_docs (graded prediction, the hand-written review)   write_meta(), full_review()

Replaces the per-session scripts (work\\...\\pred.py, ingest.py, mk2.py, digest.py; 2026-12-10).
"""
import collections as C, datetime, json, os, re, sqlite3, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402

L = lambda p: json.load(open(p, encoding='utf-8'))
W = lambda p, d: json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def folder(date, kind, opponent):
    """reviews\\<YYYY-MM>\\<date>_<kind>_<opponent>; created if missing. kind: ranked | training | tournament | review."""
    safe = re.sub(r'[^\w.-]+', '-', opponent).strip('-').lower() or 'unknown'
    d = os.path.join(paths.HOME, 'reviews', date[:7], f'{date}_{kind}_{safe}')
    os.makedirs(d, exist_ok=True)
    return d


def capture_path(rid):
    """The capture for a replay ID (.json or .json.gz) in the capture folders (paths.find_capture)."""
    p = paths.find_capture(rid)
    if not p:
        raise FileNotFoundError(f'no capture for {rid} in {paths.CAPTURE_DIRS}')
    return p


def manifest(d, first_id):
    """Blind manifest from the first game played only (never a batch: later MR gives results away)."""
    import shared_core_blind_manifest as BM
    m = BM.manifest([capture_path(first_id)])
    W(os.path.join(d, 'manifest.json'), m)
    return m


def predict(d, prediction, db=None):
    """Write prediction.json (with the manifest) and store it in sf6.db before the analyzer runs. T-151: while another job
    holds sf6.db the store queues as a short job (store/lock.py short_job; inside a session, e.g. a queue run, as before)."""
    import shared_core_db as D
    from .. import store
    from ..store import lock
    p = dict(prediction)
    mf = os.path.join(d, 'manifest.json')
    if os.path.exists(mf) and 'manifest' not in p:
        p['manifest'] = L(mf)
    W(os.path.join(d, 'prediction.json'), p)
    with lock.short_job('prediction store', db or store.default_db()):
        con = store.connect(db)
        try:
            pid = D.store_prediction(con, p)
        finally:
            con.close()
    return pid


def stored_prediction(ids, db=None):
    """(prediction_id, body) of the blind prediction already stored for exactly these replay IDs, or None (read-only).
    A rerun after a failed ingest reuses it (2026-12-16): it was stored before the analyzer ran, so it is still blind,
    and it is never replaced. Refuses once any of the games is in sf6.db (the result is known)."""
    import shared_core_db as D
    con = sqlite3.connect(f'file:{db or paths.DB}?mode=ro', uri=True)
    try:
        up = [i.strip().upper() for i in ids]
        if con.execute(f"SELECT COUNT(*) FROM games WHERE replay_id IN ({','.join('?' * len(up))})", up).fetchone()[0]:
            raise SystemExit(f"refused: {', '.join(ids)} already ingested, so the result is known")
        row = con.execute('SELECT prediction_id, body, manifest FROM predictions WHERE replay_ids=?', (D._ids_key(ids),)).fetchone()
    finally:
        con.close()
    if not row:
        return None
    body = json.loads(row[1])
    if 'manifest' not in body and row[2]:
        body['manifest'] = json.loads(row[2])
    return row[0], body


def analyze(d, focus, fmt, ids):
    """Run the analyzer on the set's captures in played order; writes d\\review\\."""
    import subprocess
    out = os.path.join(d, 'review')
    r = subprocess.run([sys.executable, os.path.join(TOOLS, 'shared_core_analyze.py'), out, focus, fmt] + [capture_path(i) for i in ids],
                       capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONUTF8='1'))
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])
    return out


def result(d):
    """(winner name, games won by each player, rounds won by each player) from the analyzer's games.json."""
    g = L(os.path.join(d, 'review', 'games.json'))
    games, rounds = C.Counter(), C.Counter()
    for x in g:
        games[x['winner']] += 1
        for w in (x.get('round_winners') or '').split(','):
            if w.strip():
                rounds[w.strip()] += 1
    win = games.most_common(1)[0][0] if games and len(set(games.values())) > 1 or len(games) == 1 else None
    return win, games, rounds


def grade(prediction, winner, games, rounds, happened='', lessons=''):
    """The graded prediction row for review_docs.prediction (Right / Wrong winner, right / wrong score)."""
    pw, ps = prediction.get('winner'), prediction.get('score', '')
    names = list(dict.fromkeys(list(games) + list(rounds)))   # a sweep has only the winner in games
    if winner is None:
        verdict, actual = 'No winner: no grade', f"Incomplete {'-'.join(str(games[n]) for n in names)}"
    else:
        loser = next((n for n in names if n != winner), '')
        score = f'{games[winner]}-{games[loser]}'
        actual = f'{winner} {score} (rounds {rounds[winner]}-{rounds[loser]})'
        verdict = ('Right winner' if pw == winner else 'Wrong winner') + (', right score' if pw == winner and ps == score else ', wrong score')
    return dict(set_id='Set 1', written_at=prediction.get('written_at'), predicted=f"{pw} {ps} ({prediction.get('confidence', '')})",
                predicted_path=next((p.get('path') for p in prediction.get('players', []) if p.get('player') == pw), ''),
                actual=actual, verdict=verdict, what_happened=happened, lessons=lessons)


def write_meta(d, ids, times, focus, played_date, ranked, fmt, focus_mr, review='Quick', source='', happened='', lessons='', note=''):
    """meta.json for ingest, with the graded prediction. ids and times in played order."""
    pred = L(os.path.join(d, 'prediction.json'))
    win, games, rounds = result(d)
    # a ranked FT2 that never reached 2 game wins (left at 1-0 / 1-1) is incomplete: no winner, no grade (2026-12-14;
    # queue.run already did this, review meta gave a 1-game set a winner)
    incomplete = bool(ranked) and max(games.values() or [0]) < 2
    if incomplete:
        win = None
    caps = {i: capture_path(i).replace('\\', '/') for i in ids}
    m = dict(set_key='_'.join(ids), focus=focus, played_date=played_date, ranked=int(ranked), review=review, format=fmt,
             focus_mr=[focus_mr] if not isinstance(focus_mr, list) else focus_mr, captures=caps, captures_local=caps,
             game_times=times, note=note, source=source, review_docs={'prediction': [grade(pred, win, games, rounds, happened, lessons)]})
    if incomplete:
        m['incomplete'] = True
    old = os.path.join(d, 'meta.json')
    if os.path.exists(old):   # keep hand-written review_docs from an earlier ingest
        for k, v in L(old).get('review_docs', {}).items():
            m['review_docs'].setdefault(k, v)
    W(old, m)
    return m


def ingest(d, db=None):
    from .ingest import ingest as run
    return run(os.path.join(d, 'review'), os.path.join(d, 'meta.json'), db)


def set_players(con, key, captures=None):
    """{player_id: name as captured} for a stored set: each side's name in the set's first game capture, matched to the
    player by the games row (p1 / p2 player_id, which ingest resolved by CFN ID). Falls back to the sf6.db name.
    Players rename (2026-12-16, WukritsCouch -> l8OO27382SS): never match analyzer / report.md names to sf6.db names."""
    import shared_core_db as D
    out = {}
    rows = con.execute('SELECT replay_id, p1_player_id, p2_player_id FROM games WHERE set_key=? ORDER BY game_no', (key,)).fetchall()
    for rid, p1, p2 in rows:
        try:
            info = D.load_info((captures or {}).get(rid) or capture_path(rid))
        except (FileNotFoundError, OSError, KeyError, ValueError):
            continue
        for s, pid in (('p1', p1), ('p2', p2)):
            if pid is not None and info.get(s + '_name'):
                out.setdefault(pid, info[s + '_name'])
        if len(out) == 2:
            break
    for pid, n in con.execute('SELECT player_id, name FROM players WHERE player_id IN (SELECT p1_player_id FROM games WHERE set_key=? '
                              'UNION SELECT p2_player_id FROM games WHERE set_key=?)', (key, key)):
        out.setdefault(pid, n)
    return out


def round_winner_ids(con, key):
    """{replay_id: [winner player_id per round]} from games.round_winners, names matched by player_id (reversal.round_losers:
    the player's current or past names, restricted to the game's two players). Raises when a round can't be matched."""
    from ..reversal import round_losers
    lo = round_losers(con, key)
    out = {}
    for rid, rw, p1, p2 in con.execute('SELECT replay_id, round_winners, p1_player_id, p2_player_id FROM games WHERE set_key=? ORDER BY game_no', (key,)):
        n = len([w for w in (rw or '').split(',') if w.strip()])
        miss = [i for i in range(1, n + 1) if (rid, i) not in lo]
        if miss:
            raise ValueError(f'{rid}: round winner(s) of round {miss} match neither player ({rw!r}); check players / player_names')
        out[rid] = [p2 if lo[(rid, i)] == p1 else p1 for i in range(1, n + 1)]
    return out


def full_review(d, story, turns, habits, arch, plan, fixes, training, findings=None, db=None, dry=False):
    """The hand-written Full review from a compact spec (the old mk2.doc), into meta.json review_docs; marks the set Full
    and re-ingests it. dry=True: build and return the review_docs without writing meta.json or sf6.db (read-only).
      story item: (category, polarity 'W'|'I', headline, detail, evidence, skills, try_this)
      habit item: (player 'S'|'O', kind, area, habit, seen, times, fix, confidence)
      arch: {'S': (archetype, lean, conf, evidence, risk, temperament, counter, adaptation), 'O': (...)}
      plan: {'S': (plan, adjustments, worked, better), 'O': (...)}
      fixes: [(fix, drill, why)]   training: [(focus, drills, minutes)]
    Players are matched by player_id (games rows, resolved by CFN ID at ingest), never by name; the names written are the
    ones in the captures (what report.md shows), not a later sf6.db name (2026-12-16)."""
    db = db or paths.DB
    m = L(os.path.join(d, 'meta.json')); K = m['set_key']; ids = K.split('_')
    c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    f, o, fc, oc = c.execute('select focus_player_id,opp_player_id,focus_char,opp_char from sets where set_key=?', (K,)).fetchone()
    name = set_players(c, K, m.get('captures_local'))
    F, O = name[f], name[o]
    rwi = round_winner_ids(c, K)
    gw = dict(c.execute('select replay_id, winner_player_id from games where set_key=?', (K,)))
    P = {'S': F, 'O': O}; CH = {'S': fc, 'O': oc}
    out = {'story': [dict(story_id=f'S{i}', set_id='Set 1', scope='set', category=a, polarity='Worked well' if p == 'W' else 'To improve', rank=i,
                          headline=h, detail=dt, evidence=e, skills=sk, try_this=t) for i, (a, p, h, dt, e, sk, t) in enumerate(story, 1)]}
    sg = []; sw = so = 0
    for i, rid in enumerate(ids, 1):
        rw = rwi.get(rid, [])
        dm = [sum(v for (v,) in c.execute('select damage from hits where set_key=? and replay_id=? and attacker_id=?', (K, rid, p))) for p in (f, o)]
        a, b = rw.count(f), rw.count(o)
        won = gw.get(rid) == f if gw.get(rid) is not None else a > b
        sw += won; so += (not won)
        sg.append(dict(game_id=rid, set_id='Set 1', game_no=i, result=f"{F if won else O} {max(a, b)}-{min(a, b)}", set_score_after=f'{sw}-{so}',
                       summary=f"{F} {'won' if won else 'lost'} the game (rounds {a}-{b}). Damage: dealt {dm[0]:,}, took {dm[1]:,}.", turning_point=turns.get(i, '')))
    out['story_games'] = sg
    out['habits'] = [dict(set_id='Set 1', player=P[p], kind=k, area=a, habit=h, seen=se, times=t, fix=fx, origin='capture', confidence=cf) for p, k, a, h, se, t, fx, cf in habits]
    out['archetypes'] = [dict(arch_id=f'Set 1-A{i}', set_id='Set 1', player=P[p], character=CH[p], archetype=v[0], lean=v[1], confidence=v[2], evidence=v[3],
                              risk_tolerance=v[4], temperament=v[5], counter=v[6], adaptation=v[7]) for i, (p, v) in enumerate(arch.items(), 1)]
    out['set_gameplan'] = [dict(set_id='Set 1', player=P[p], character=CH[p], plan=v[0], adjustments=v[1], worked=v[2], better=v[3]) for p, v in plan.items()]
    out['fixes'] = [dict(set_id='Set 1', rank=i, fix=a, drill=b, why=w) for i, (a, b, w) in enumerate(fixes, 1)]
    out['training'] = [dict(set_id='Set 1', block=f'Block {i}', focus=a, drills=b, minutes=mn) for i, (a, b, mn) in enumerate(training, 1)]
    st = {p: dict(c.execute('select metric,value from set_stats where set_key=? and player_id=?', (K, pid))) for p, pid in (('S', f), ('O', o))}
    g = lambda p, k: int(st[p].get(k) or 0)
    dmg = {p: sum(v for (v,) in c.execute('select damage from hits where set_key=? and attacker_id=?', (K, pid))) for p, pid in (('S', f), ('O', o))}
    out['findings'] = [dict(finding_id='Set 1-F1', set_id='Set 1', skill='game data', category='Summary', applies_to='both', confidence='High',
        finding=f"Damage: {F} dealt {dmg['S']:,}, took {dmg['O']:,}. " + (   # T-61: counter hits only from captures with the counter flags
                f"Counter hits {g('S','cf_counter_hits')}/{g('O','cf_counter_hits')}, punish counters {g('S','cf_punish_counters')}/{g('O','cf_punish_counters')}"
                + (f" (in {g('S','cf_games')} of {g('S','games')} games with counter flags)" if g('S', 'cf_games') < g('S', 'games') else '') + ', '
                if g('S', 'cf_games') else 'Counter hits and punish counters: unclear (captures without the counter flags), ') +
                f"throws {g('S','throws')}/{g('O','throws')}, burnouts {g('S','burnouts')}/{g('O','burnouts')}, decision presses {g('S','decision_presses')}/{g('O','decision_presses')} ({F} / {O}). "
                f"Cornered {g('S','cornered_frames')//60} s / {g('O','cornered_frames')//60} s.", evidence='hits, set_stats')] + (findings or [])
    from .. import carry   # T-157 Q4: one finding per flagged combo of a checked character (Cammy), either player
    out['findings'] += carry.review_findings(c, K, name)
    c.close()
    if dry:
        return out
    m['review_docs'].update(out)
    m['review'] = 'Full'
    for p in m['review_docs'].get('prediction', []):
        p['lessons'] = (p.get('lessons') or '').replace(' Quick review: generated reads and habits only.', '')
    W(os.path.join(d, 'meta.json'), m)
    ingest(d, db)
    return {k: len(v) for k, v in out.items()}


def digest(d, me=None):
    """A quick read of the analyzer output for writing the review (damage by lens, biggest hits, missed close punishes,
    events, the opponent's wake-up reversals). Returns text."""
    import io
    R = os.path.join(d, 'review'); h = L(os.path.join(R, 'hits.json')); rep = open(os.path.join(R, 'report.md'), encoding='utf-8').read()
    seen = list(dict.fromkeys([x['attacker'] for x in h] + [x['victim'] for x in h]))
    if not me:   # the set's focus as the analyzer names it (meta.json focus: capture name or CFN ID), not sf6.db's current name
        mf = os.path.join(d, 'meta.json'); mn = os.path.join(d, 'manifest.json')
        me = L(mf).get('focus') if os.path.exists(mf) else None
        if me and me not in seen and os.path.exists(mn):   # a CFN ID -> the name in the capture
            me = next((p['name'] for p in L(mn).get('players', []) if str(p.get('cfn_id')) == str(me)), me)
        me = me or paths.PLAYER
    if me not in seen and seen:
        me = seen[0]
    o = io.StringIO(); pr = lambda *a: print(*a, file=o)
    pr('focus', me)
    opp = next((x for x in seen if x != me), '?')
    dm = C.Counter()
    for x in h: dm[x['attacker']] += x['damage']
    pr('damage dealt', dict(dm))
    for who in (me, opp):
        t = C.defaultdict(lambda: [0, 0])
        for x in h:
            if x['victim'] == who: t[x.get('lens')][0] += x['damage']; t[x.get('lens')][1] += 1
        pr(who, 'took', sorted(t.items(), key=lambda k: -k[1][0])[:6])
    pr(f'biggest on {me}:')
    for x in sorted([x for x in h if x['victim'] == me], key=lambda x: -x['damage'])[:7]:
        pr(' ', f"G{x.get('game_no')} R{x.get('round')} @{x.get('round_timer')}", x['damage'], x.get('starter'), x.get('hit_kind'), '| was', x.get('victim_move'))
    for line in rep.split('\n'):
        if re.search(r'close\).*(held|pressed|jumped)', line): pr('MISSED CLOSE', line.strip())
        if re.search(r'event.*(burnout|throw tech|drive reversal)', line) and 'lethal' not in line: pr(line.strip())
    m = re.search(re.escape(opp) + r' wake-up: n=.*\n(.*)', rep)
    if m: pr('opp wake-up reversals:', [s.strip() for s in m.group(1).split(';') if re.search('special|super|SA', s)])
    return o.getvalue()
