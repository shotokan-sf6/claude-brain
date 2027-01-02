"""Quick-review a batch of captures, one set at a time (2026-12-10; was work\\queue-*\\build_sets.py + queue_auto.py).

  plan(ids, out, focus=None, before=None)   group the captures into sets (played order) -> <out>\\sets.json;
                                            per player pair, a run ends at a gap or the ranked cap (group(), T-175)
  run(sets_file, first=1, last=None, workers=3)   from a frozen copy of the code in <sets.json folder>\\code (T-84);
                                            per set, in order: blind manifest (first game only) + pre-set history ->
                                            prediction stored -> analyzer -> generated note + grade -> meta.json ->
                                            ingest (Quick) -> quick_review_reads -> gzip captures;
                                            after the last set, or when the run stops on an error or Ctrl-C: the three
                                            whole-database steps once (T-245, shotokan\\globalsteps.py)
  finish()                                  that rebuild by hand, when a killed run left it due
                                            A set counts as done only when its games are in sf6.db; a rerun after a
                                            failed ingest reuses the blind prediction already stored (2026-12-16).

Rules it keeps (shared-core-review): one manifest at a time, right before that set's prediction; nothing about a set's
result is read before its prediction is stored; ranked sets that need splitting stop for a human; incomplete sets stay
incomplete with no grade. Played order comes from intake.played_order (Buckler time, else recording time).
"""
import collections as C, datetime as T, json, math, os, sqlite3, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402
from . import folder as FD  # noqa: E402
from ..intake import captures as K  # noqa: E402

L = lambda p: json.load(open(p, encoding='utf-8'))
fmt_n = lambda n: f'{n:,}'

# one line per character for the generated (Quick) gameplan; a Full review replaces it
CHAR_PLAN = {
    'Ryu': 'Ryu fireballs, Shoryuken anti-airs, Denjin charge and solid punishes',
    'Akuma': 'Akuma fireballs, demon flip mixups, strong oki and big punishes',
    'Luke': 'Luke Sand Blast and 5MP / 2MK~Drive Rush pressure, Flash Knuckle confirms and punishes',
    'Arjun': 'Arjun stance pressure and Drive Rush, needs reads to open up',
    'Terry': 'Terry Power Wave and Burn Knuckle to get in, Crack Shoot and jump pressure',
    'Cammy': 'Cammy whiff punishes and Drive Rush pressure, dive kick and Spiral Arrow',
    'Ingrid': 'Ingrid projectiles and sun-gauge pressure, mixups once in',
    'JP': 'JP zoning with Departure and Torbalan',
    'Guile': 'Guile Sonic Boom zoning and Flash Kick anti-airs',
    'E Honda': 'E. Honda headbutts and Sumo Smash to get in, oicho throw mixups',
    'M Bison': 'M. Bison Scissor Kicks pressure and Psycho Mine setups',
    'AKI': 'A.K.I. poison setups and slippery pressure',
    'Aki': 'A.K.I. poison setups and slippery pressure',
    'C.Viper': 'C. Viper Thunder Knuckle and Burning Kick mixups, fast confirms',
    'Dee Jay': 'Dee Jay jab pressure, Air Slasher and Jackknife Maximum',
    'Dhalsim': 'Dhalsim zoning, teleport to skip neutral',
    'Juri': 'Juri stocks (Fuha) and fast Drive Rush pressure',
    'Jamie': 'Jamie drink levels, Drive Rush pressure and divekicks',
    'Manon': 'Manon medal build-up and command-grab mixups',
    'Ed': 'Ed Psycho Flicker pokes and Psycho Rising anti-airs, Drive Rush pressure',
    'Mai': 'Mai fireballs and flame stocks, Drive Rush pressure',
    'Sagat': 'Sagat fireballs and long pokes (Tiger Knee), anti-airs and low-risk punishes',
    'Kimberly': 'Kimberly run (Bushin Sprint) mixups, spray-can stocks and Drive Rush pressure',
    'Alex': 'Alex grappling: Slash Elbow and command grabs, big punishes',
    'Ken': 'Ken Jinrai and Drive Rush pressure, Dragonlash, big Shoryuken punishes',
    'Chun-Li': 'Chun-Li long pokes and fireballs, Serenity Stream stance, strong whiff punishes',
    'Zangief': 'Zangief command grabs, Drive Rush and lariat anti-airs',
    'Marisa': 'Marisa armored heavies, Gladius and Drive Impact, huge damage',
    'Lily': 'Lily wind stocks and Condor Dive pressure',
    'Rashid': 'Rashid wind (Ysaar) setups, mobility and Drive Rush pressure',
    'Elena': 'Elena long legs, Scratch Wheel, healing super',
    'Blanka': 'Blanka Blanka-chan dolls, ball pressure and crossups',
}
WORKERS = 3   # `queue run --workers`: processes that analyze sets (T-245); 0 = one set at a time
LIMIT_SET, LIMIT_GAME = 300, 60   # seconds a set's worker may take, plus per game (_limit)
gen = lambda c: CHAR_PLAN.get(c, f"{c}: the character's main neutral tools and pressure")


def _info(rid):
    """A capture's info block, without loading the whole capture (T-175; shared_core_db.load_info)."""
    import shared_core_db as DB
    return DB.load_info(FD.capture_path(rid))


# T-175 (shog 2026-12-22): sets are grouped per player pair, not by adjacency in the global played order (a mixed-player
# list interleaves other players' games between a pair's games). Battle types are the capture's info.battle_type, which is
# Buckler's replay_battle_type (intake.captures.BATTLE_TYPES: 1 ranked, 2 casual, 3 battle hub, 4 custom room).
RANKED, CASUAL, BATTLE_HUB, CUSTOM = 1, 2, 3, 4
RANKED_CAP = 3                 # a ranked FT2 set holds at most 3 games
GAP_MINUTES = {CUSTOM: 30}     # Q2: a pair's run ends when the gap to its next game is over 30 min in a custom room ...
GAP_DEFAULT = 5                # ... and over 5 min otherwise (ranked, casual; battle hub too; Q8, shog 2026-12-22, was 10)


def gap_limit(bt):
    """Minutes allowed between two games of one set for this battle type."""
    return GAP_MINUTES.get(bt, GAP_DEFAULT)


def _when(t):
    try:
        return T.datetime.strptime(str(t)[:16].replace('T', ' '), '%Y-%m-%d %H:%M')
    except (TypeError, ValueError):
        return None


def pair_key(info):
    """The pair a game belongs to: battle type and both (CFN ID, character), side-free (sides can swap between games)."""
    return (info['battle_type'], tuple(sorted(((str(info['p1_cfn_id']), info['p1_char']), (str(info['p2_cfn_id']), info['p2_char'])))))


def focus_players(infos, focus=None, focus_char=None, min_focus_games=30):
    """The focus players' CFN IDs (as plan() documents) from the games' info blocks."""
    if focus_char:
        return {str(i[f'{s}_cfn_id']) for i in infos for s in ('p1', 'p2') if i[f'{s}_char'] == focus_char}
    if focus:
        return {str(i[f'{s}_cfn_id']) for i in infos for s in ('p1', 'p2') if focus in (str(i[f'{s}_cfn_id']), i[f'{s}_name'])}
    cnt = C.Counter()
    for i in infos:
        cnt.update([str(i['p1_cfn_id']), str(i['p2_cfn_id'])])
    return {c for c, n in cnt.items() if n >= min_focus_games} or ({paths.PLAYER_CFN} if paths.PLAYER_CFN in cnt else set())


def game_time(rid, times):
    """A game's Buckler time: the sidecar's uploaded_at, else a battle log's (times = intake.captures.battle_log_times())."""
    return (K.read_sidecar(rid) or {}).get('uploaded_at') or times.get(rid, (None,))[0]


def group(games, F, times, before):
    """Group games into sets (T-175, shog 2026-12-22, Q1-Q4). games: [(replay_id, info)] in played order; F: the focus
    CFN IDs; times: {replay_id: 'YYYY-MM-DD HH:MM' or None}. Each player pair (both CFN IDs and characters, battle type)
    is grouped on its own, so other players' games in between don't break its set. A pair's run ends when
      - the gap to that pair's next game is over gap_limit() minutes (5; 30 in a custom room), or
      - a ranked set reaches RANKED_CAP (3) games.
    A game with no time (no uploaded_at in the sidecar or a battle log) joins its pair's open set with no gap check (the
    ranked cap still holds), and its set is marked "untimed": true. Gaps are measured to the open set's last timed game.
    Q4 / Q8: no special case for an immediate rematch of the same two players and characters; the gap rule is what
    separates rematches. Measured on sf6.db's timed ranked sets (2026-12-22): uploads inside a set are 1-5 minutes apart,
    and the same pair's next game after a decided set came 6-10 minutes later, so the gap is 5 minutes (Q8; 10 merged
    those rematches). A rematch inside 5 minutes after a 1- or 2-game set would still join it up to the cap (`queue run`
    stops a ranked set decided before its last game: SPLIT NEEDED). Sets are numbered by their first game, so played
    order is kept."""
    sets, open_ = [], {}
    for rid, i in games:
        key, bt, t = pair_key(i), i['battle_type'], _when(times.get(rid))
        cur = open_.get(key)
        ok = cur is not None and (bt != RANKED or len(cur['ids']) < RANKED_CAP)
        if ok and t is not None and cur['_last'] is not None:
            ok = abs((t - cur['_last']).total_seconds()) <= gap_limit(bt) * 60
        if ok:
            cur['ids'].append(rid)
        else:
            s = 'p1' if str(i['p1_cfn_id']) in F else 'p2'; o = 'p2' if s == 'p1' else 'p1'
            cur = dict(ids=[rid], focus=i[f'{s}_name'], focus_cfn=str(i[f'{s}_cfn_id']), opp=i[f'{o}_name'], opp_cfn=str(i[f'{o}_cfn_id']),
                       fc=i[f'{s}_char'], oc=i[f'{o}_char'], bt=bt, ranked=bt == RANKED, _last=None)
            open_[key] = cur; sets.append(cur)
        if t is not None:
            cur['_last'] = t
    for s in sets:
        tt = [times.get(x) for x in s['ids']]
        s['times'] = [str(x)[:16].replace('T', ' ') for x in tt] if all(tt) else []
        s['untimed'] = not s['times']
        s['before'] = before
        del s['_last']
    return sets


def plan(ids, out, focus=None, before=None, min_focus_games=30, focus_char=None, ids_file=None):
    """Group captures into sets (group(): per player pair, in played order, a run ends at a gap of over 5 minutes (30 in a
    custom room) or at 3 ranked games). focus: a CFN ID or name; default = every player in min_focus_games+ of the games
    (a player's batch), else the configured player. focus_char: whoever plays that character (a batch of many players;
    in a mirror, the side listed first). ids_file: the IDs file the list came from; its timestamp comments are read
    wherever it is (T-176). Captures already in sf6.db are left out. Writes <out>\\sets.json."""
    con = sqlite3.connect(f'file:{paths.DB}?mode=ro', uri=True)
    have = {r[0] for r in con.execute('select replay_id from games')}; con.close()
    times = K.battle_log_times(extra_files=[ids_file] if ids_file else ())
    ids = K.played_order([i for i in ids if i not in have], times=times)
    games = [(r, _info(r)) for r in ids]
    if not games:
        print('nothing new: every capture given is already in sf6.db'); return []
    F = focus_players([i for _, i in games], focus, focus_char, min_focus_games)
    if not F:
        raise SystemExit('no focus player: no one is in %d+ of these games and the configured player is in none; pass --focus' % min_focus_games)
    sets = group(games, F, {r: game_time(r, times) for r in ids}, before or T.datetime.now().strftime('%Y-%m-%d %H:%M'))
    os.makedirs(out, exist_ok=True)
    json.dump(sets, open(os.path.join(out, 'sets.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print(f"{len(games)} games -> {len(sets)} sets ({sum(1 for s in sets if s['times'])} timed, {sum(1 for s in sets if s['untimed'])} untimed); "
          f"focus {dict(C.Counter(s['focus'] for s in sets))}")
    return sets


def _reuse_prediction(s, D, F):
    """A blind prediction already stored for exactly these replays (a rerun after a failed ingest; 2026-12-16): reuse it,
    never replace it. It was stored before the analyzer ran, so it is still blind. None when there is none."""
    old = FD.stored_prediction(s['ids'])
    if not old:
        return None
    pid, pred = old
    m = pred.get('manifest') or FD.manifest(D, s['ids'][0])   # the manifest is blind (first game header only)
    pred['manifest'] = m
    if not os.path.exists(os.path.join(D, 'manifest.json')):
        FD.W(os.path.join(D, 'manifest.json'), m)
    if not os.path.exists(os.path.join(D, 'prediction.json')):
        FD.W(os.path.join(D, 'prediction.json'), pred)
    opp = next(p['name'] for p in m['players'] if p['name'] != F)
    print(f"  reusing stored blind prediction {pid} ({pred.get('written_at')}): {pred.get('winner')} {pred.get('score')} ({pred.get('confidence')})", flush=True)
    return pred, opp


def _predict(s, D, F):
    import shared_core_db as DB
    old = _reuse_prediction(s, D, F)
    if old:
        return old
    m = FD.manifest(D, s['ids'][0]); pl = {p['name']: p for p in m['players']}
    opp = next(k for k in pl if k != F); fm, om = pl[F]['mr'], pl[opp]['mr']
    con = sqlite3.connect(f'file:{paths.DB}?mode=ro', uri=True)
    h = DB.history(con, s['opp_cfn'], s['oc'], s['focus_cfn'], s['fc'], (s['times'] or [s['before']])[0], [])
    second = None
    if s['ranked']:   # T-331: kept beside the MR prediction for a later comparison; never graded, printed or shown
        from . import trial
        second = trial.safe(con, dict(name=F, cfn=s['focus_cfn'], char=s['fc'], mr=fm), dict(name=opp, cfn=s['opp_cfn'], char=s['oc'], mr=om), s['times'][0] if s['times'] else None)
    con.close()
    prior = len(h['vs_player']); ng = len(s['ids']); od = (m.get('mr_odds') or {}).get(F)
    if s['ranked']:
        if od:
            p = od['ft2']; fav = F if p >= .5 else opp; q = max(p, 1 - p)
            conf = 'High' if q >= .75 else 'Medium' if q >= .6 else 'Low'
            place = 'heavy favourite' if p >= .75 else 'favourite' if p >= .6 else 'even' if p > .4 else 'underdog' if p > .25 else 'heavy underdog'
            inp = f"MR {fm} vs {om} ({s['oc']}): game {round(100 * od['game'])}%, FT2 {round(100 * p)}%, {F} {place}."
        else:
            fav, conf = F, 'Medium'; inp = f"MR {fm} vs {om or 'MR unknown'} ({s['oc']}): no MR odds."
        score = '2-1' if ng == 3 else '2-0'
        seen = {1: 'One game: likely left after G1.', 2: 'Two games: a sweep unless the set was left.', 3: 'Three games: 2-1 one way.'}[ng]
    else:
        g = od['game'] if od else .5; fav = F if g >= .5 else opp; q = max(g, 1 - g)
        conf = 'Medium' if q >= .65 else 'Low'
        w = max(math.floor(ng / 2) + 1, round(ng * q)); score = f'{w}-{ng - w}'
        inp = f"Custom room, {ng} games. MR {fm} vs {om} ({s['oc']})" + (f": game {round(100 * g)}% for {F}." if od else ': no MR odds.')
        seen = f'Battle log: {ng} custom-room games against the same opponent.'
    inp += f' {ng} game(s) in the log; {prior} earlier set(s) vs {opp} in sf6.db.'
    seen = (f"Battle log: {ng} game(s) ({' '.join(t[11:] for t in s['times'])}). " if s['times'] else
            f"{ng} game(s) grouped by opponent in recording order (no Buckler times). ") + f"{seen} No result seen."
    fplan = gen(s['fc']) + (', low risk as the favourite' if fav == F and conf != 'Low' else ', reads on shown habits' if fav != F else '')
    ctl = lambda p: 'Modern' if pl[p]['control'] == 1 else 'Classic'
    kind = 'Ranked FT2' if s['ranked'] else f'Custom room ({ng} games)'
    spec = dict(written_at=T.datetime.now().astimezone().isoformat(timespec='seconds'),
                set=f"{kind}: {F} ({s['fc']}, {ctl(F)}, {fm} MR) vs {opp} ({s['oc']}, {ctl(opp)}, {om} MR).", seen_before_writing=seen, inputs=inp,
                players=[dict(player=F, character=s['fc'], plan=fplan, path=fplan), dict(player=opp, character=s['oc'], plan=gen(s['oc']), path=gen(s['oc']))],
                winner=fav, score=score, confidence=conf, key_factors=['MR gap', 'Neutral and punishes', 'Drive economy'], replays=s['ids'])
    if second:
        spec['second'] = second
    FD.predict(D, spec)
    print(f"  predicted {fav} {score} ({conf}) | {inp}", flush=True)
    spec['manifest'] = m
    return spec, opp


class Split(Exception):
    pass


def _note_and_grade(s, D, pred, opp, F):
    RV = os.path.join(D, 'review'); games, hits, events = (L(os.path.join(RV, f'{x}.json')) for x in ('games', 'hits', 'events'))
    gw = C.Counter(g['winner'] for g in games)
    if s['ranked']:
        c = C.Counter()
        for i, g in enumerate(games):
            c[g['winner']] += 1
            if max(c.values()) >= 2 and i < len(games) - 1:
                raise Split(f'SPLIT NEEDED after game {i + 1}')
    rw = C.Counter(w.strip() for g in games for w in (g.get('round_winners') or '').split(',') if w.strip())
    man = pred['manifest']; oc = s['oc']; omr = next(p['mr'] for p in man['players'] if p['name'] == opp)

    def top(p):
        st = C.defaultdict(lambda: [0, 0])
        for h in hits:
            if h['attacker'] == p: st[h['starter']][0] += h['damage']; st[h['starter']][1] += 1
        return ', '.join(f"{k} {fmt_n(v[0])} ({v[1]} hit{'s' * (v[1] != 1)})" for k, v in sorted(st.items(), key=lambda x: -x[1][0])[:3])
    dmg = {p: sum(h['damage'] for h in hits if h['attacker'] == p) for p in (F, opp)}
    lens = C.defaultdict(lambda: [0, 0])
    for h in hits:
        if h['victim'] == F and h.get('lens'): lens[h['lens']][0] += h['damage']; lens[h['lens']][1] += 1
    lz = sorted(lens.items(), key=lambda x: -x[1][0])[:2]
    ev = C.Counter((e['player'], e['type']) for e in events)
    aa = sum(1 for h in hits if h['attacker'] == F and h.get('anti_air'))
    od = (man.get('mr_odds') or {}).get(F) or {}; pr = od.get('ft2' if s['ranked'] else 'game')
    place = 'with no MR odds' if pr is None else 'as a heavy favourite' if pr >= .75 else 'as the favourite' if pr >= .6 else 'in an even match' if pr > .4 else 'as the underdog' if pr > .25 else 'as a heavy underdog'
    gl = '; '.join(f"G{g['game_no']} {'won' if g['winner'] == F else 'lost'} {g['round_score'] if g['winner'] == F else '-'.join(reversed(g['round_score'].split('-')))}" for g in games)
    done = gw[F] != gw[opp] and (max(gw.values()) >= 2 or not s['ranked'])
    extra = [f"{p} burnt out {ev[(p, 'burnout')]} times" for p in (F, opp) if ev[(p, 'burnout')]] + ([f'{F} anti-aired {aa} times'] if aa else [])
    mr = f'{omr} MR' if omr and omr > 0 else 'MR unknown'
    if done:
        won = gw[F] > gw[opp]; w, l = (F, opp) if won else (opp, F)
        head = f"{F} {'won' if won else 'lost'} {gw[w]}-{gw[l]}{' in games' if not s['ranked'] else ''} (rounds {rw[F]}-{rw[opp]}) {'against' if won else 'to'} {opp} ({oc}, {mr}) {place}."
        right = pred['winner'] == w; rs = right and pred['score'] == f'{gw[w]}-{gw[l]}'
        actual = f'{w} {gw[w]}-{gw[l]} (rounds {rw[w]}-{rw[l]})'
        verdict = f"{'Right' if right else 'Wrong'} winner, {'right' if rs else 'wrong'} score"
        lessons = f"Picked {pred['winner']} {pred['score']} ({pred['confidence']}); {'right' if rs else 'right winner, wrong score' if right else 'wrong'}. Quick review: generated reads and habits only."
    else:
        head = f"{'Incomplete set' if s['ranked'] else 'Even set'}: {gw[F]}-{gw[opp]} with {opp} ({oc}, {mr}), no winner (rounds {rw[F]}-{rw[opp]})."
        actual = f'{"Incomplete" if s["ranked"] else "Tied"} {gw[F]}-{gw[opp]}, no winner (rounds {rw[F]}-{rw[opp]})'; verdict = 'No winner: no grade'
        lessons = f"No winner: no grade. Picked {pred['winner']} {pred['score']}. Quick review: generated reads and habits only."
    lt = '; '.join(f'{k.lower()} cost {F} {fmt_n(v[0])} ({v[1]})' for k, v in lz)
    note = f"{head} Damage {fmt_n(dmg[F])} to {fmt_n(dmg[opp])}. {F}'s top starters: {top(F)}; {opp}'s: {top(opp)}." + (f' Biggest leaks: {lt}.' if lt else '') + (f" {'; '.join(extra)}." if extra else '')
    note = note.replace(' 1 times', ' once').replace(' 2 times', ' twice')
    grade = dict(set_id='Set 1', written_at=pred['written_at'], predicted=f"{pred['winner']} {pred['score']} ({pred['confidence']})", actual=actual, verdict=verdict,
                 predicted_path=next((p.get('path', '') for p in pred.get('players', []) if p.get('player') == pred['winner']), ''),
                 what_happened=f'{gl}. ' + note[len(head) + 1:], lessons=lessons)
    return note, grade, done, actual, verdict


def run(sets_file, first=1, last=None, source=None, workers=WORKERS):
    """Quick-review a batch. The analyzer runs as a separate process, so the run holds a session
    writer lock and passes it to them through SHOTOKAN_SESSION (2026-12-16); a session the caller already holds is reused.
    T-150: the run waits in the lock's wait list while another job holds sf6.db, backs up once for its lock window, and
    after each set offers the lock to a waiting short job every 25 sets / 10 minutes (store.chunk).
    Frozen code (T-84 H2, 2026-12-17): the run first copies the code into <sets.json folder>\\code (shotokan\\freeze.py) and
    runs from that copy in a new process, so the analyzer (folder.analyze), every ingest step and quick_review_reads use
    one version for the whole batch; <sets.json folder>\\runs.jsonl gets the fingerprint and code version per run, and each
    set's sets.code_version says which code ingested it.
    workers (T-245): processes that analyze sets while this one predicts and ingests in order (_sets); 0 = one at a time."""
    from .. import freeze
    if not freeze.active():
        sets_file = os.path.abspath(sets_file)
        rc = freeze.rerun(os.path.dirname(sets_file), 'shotokan.review.queue', 'run',
                          dict(sets_file=sets_file, first=first, last=last, source=source, workers=workers), label='queue-run')
        from .. import phasemr
        phasemr.after_ingest()   # T-190: the background Buckler pull of the players the run's ingests queued (never raises)
        if rc:
            sys.exit(rc)
        return None
    from ..store import lock
    if os.environ.get(lock.SESSION_ENV):
        return _run(sets_file, first, last, source, workers)
    label = f'queue-run-{os.getpid()}'
    # T-150 (shog 2026-12-19): a second long job waits for the running one to end (the lock file's wait list); a short job
    # (db lock acquire --short --wait) gets in at this run's next chunk boundary (store.chunk after each set)
    lock.acquire(label, kind='session', hours=12, session=label, bind_pid=True, wait=True, say=lambda m: print(m, flush=True))
    os.environ[lock.SESSION_ENV] = label
    try:
        return _run(sets_file, first, last, source, workers)
    finally:
        os.environ.pop(lock.SESSION_ENV, None)
        try:
            lock.release(session=label)
        except lock.Locked:
            pass


def _reads(D, set_key):
    """The set's generated reads and habits (quick_review_reads --write-reads --set), in this process (T-245; was a child
    process per set). The module's own state is put back as a fresh process would have it."""
    import contextlib, gc, io, traceback
    import quick_review_reads as R
    con, R.ME, failed = R.SP.CON, paths.PLAYER, None
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            R.main(paths.DB, os.path.join(D, 'quick'), True, [set_key])
    except (Exception, SystemExit) as e:
        failed = f'quick_review_reads failed:\n{traceback.format_exc()[-1500:]}' if isinstance(e, Exception) else f'quick_review_reads failed: {e}'
    finally:
        R.SP.CON = con
    if failed:   # after the except block, and collected: the traceback keeps R.main's connection and open write alive,
        gc.collect()   # and the rebuild right after this would find sf6.db locked
        sys.exit(failed)


def _rebuild(say=lambda m: print(m, flush=True)):
    """The once-per-batch steps, when due (T-245). True when nothing is left to do."""
    from .. import globalsteps as GS
    return not GS.run(paths.DB, say=say)


def finish(say=lambda m: print(m, flush=True)):
    """`cli.py queue finish`: the rebuild a stopped batch left due. Refuses while that batch still runs."""
    from .. import globalsteps as GS
    from ..store import lock
    d = GS.read(paths.DB)
    if not d:
        say('nothing due: no batch left a rebuild'); return True
    if GS.live(d):
        say('not now: ' + GS.text(paths.DB)); return False
    say(GS.text(paths.DB))
    with lock.writer('queue finish', paths.DB):
        return _rebuild(say)


def _run(sets_file, first=1, last=None, source=None, workers=0):
    """The batch, then the once-per-batch steps (T-245): also after an error or Ctrl-C, so the sets already in sf6.db are in
    the tables too. A run that is killed leaves the marker (globalsteps.py) and the rebuild is due."""
    try:
        _sets(sets_file, first, last, source, workers)
    except BaseException:
        try:
            _rebuild()
        except BaseException as e:   # a second Ctrl-C: the marker stays; the first error is the one to report
            print(f'  once-per-batch steps not finished ({type(e).__name__}); still due', flush=True)
        raise
    if not _rebuild():
        sys.exit('the sets are ingested, but the once-per-batch steps failed (above); after a fix: py tools\\cli.py queue finish')


class _Item:
    """One set on its way: predicted, being analyzed, or ready to ingest."""
    def __init__(self, n, s, D, pred, opp):
        self.n, self.s, self.D, self.pred, self.opp, self.future = n, s, D, pred, opp, None


def _set_folder(n, s):
    F = s['focus']; t0 = s['times'][0] if s['times'] else None
    day = (t0 or s['before'])[:10]; tag = t0[11:].replace(':', '') if t0 else f'q{n:03d}'
    # The configured player's own sets are named after the opponent (reviews\<month>\<date>_<type>_<opponent>), a
    # batch of other players' sets after the focus player (2026-12-14).
    own = paths.PLAYER_CFN and s['focus_cfn'] == str(paths.PLAYER_CFN)
    safe = ''.join(ch for ch in (s['opp'] if own else F) if ch.isalnum() or ch in '_-') or (s['opp_cfn'] if own else s['focus_cfn'])
    return os.path.join(paths.HOME, 'reviews', day[:7], f"{day}_{'ranked' if s['ranked'] else 'training'}_{safe}_{tag}")


def _note(text):
    """A line for the person reading the log. No results in it: review_lists.safe_line keeps these in run.log."""
    print('  NOTE: ' + text, flush=True)


def _in_db(s):
    con = sqlite3.connect(f'file:{paths.DB}?mode=ro', uri=True)
    try:
        return con.execute(f"SELECT COUNT(*) FROM games WHERE replay_id IN ({','.join('?' * len(s['ids']))})", s['ids']).fetchone()[0]
    finally:
        con.close()


def _taken(it):
    """True when someone else ingested the set (or one of its games) since its prediction: a short job gets the lock between
    two sets (store.chunk), and a Full review must not be replaced by this Quick one."""
    if not _in_db(it.s):
        return False
    _note(f'set {it.n} was added to sf6.db by someone else meanwhile; left as it is')
    return True


def _start(n, s):
    """Set n up to its stored blind prediction. None when it is in sf6.db already."""
    F = s['focus']; t0 = s['times'][0] if s['times'] else None
    if _in_db(s):
        print(f"##### set {n}: already in sf6.db ({F} vs {s['opp']}), skipped", flush=True); return None
    D = _set_folder(n, s)
    os.makedirs(D, exist_ok=True)
    print(f"##### set {n}: {t0 or 'untimed'} {F} {s['fc']} vs {s['opp']} ({s['oc']}) {len(s['ids'])} games", flush=True)
    # "already ingested" comes from sf6.db (above), never from meta.json: a set whose ingest failed left meta.json behind
    # and was skipped on the rerun with nothing in sf6.db (2026-12-16).
    if os.path.exists(os.path.join(D, 'meta.json')):
        print('  meta.json from an earlier run, set not in sf6.db: running it again', flush=True)
    pred, opp = _predict(s, D, F)
    return _Item(n, s, D, pred, opp)


def _fmt(s):
    return 'FT2' if s['ranked'] else f"Custom room ({len(s['ids'])} games)"


def _finish(it, B, infos=None, facts=None):
    """The analyzed set into sf6.db: note + grade, meta.json, ingest, reads. B: the batch (source, label, backed_up). infos,
    facts: what a worker read from the captures (capturefacts.py); None = the steps read them."""
    from .ingest import ingest
    from .. import globalsteps as GS, store
    s, D, pred = it.s, it.D, it.pred; F = s['focus']
    day = (s['times'][0] if s['times'] else s['before'])[:10]
    if _taken(it):   # before its meta.json too; from here to the ingest this process keeps the lock
        return
    try:
        note, grade, done, actual, verdict = _note_and_grade(s, D, pred, it.opp, F)
    except Split as e:
        print(f"  {f'set {it.n}: ' if facts is not None else ''}{e} -- skipped, handle by hand", flush=True); return
    caps = {}
    for rid in s['ids']:
        caps[rid] = K.gzip_verified(FD.capture_path(rid)).replace('\\', '/')
    meta = dict(set_key='_'.join(s['ids']), focus=F, played_date=day, ranked=int(s['ranked']), review='Quick',
                format='Ranked FT2' if s['ranked'] else (f"Casual ({len(s['ids'])} games)" if s['bt'] == 2 else f"Custom room ({len(s['ids'])} games)"),
                focus_mr=[next(p['mr'] for p in pred['manifest']['players'] if p['name'] == F)], captures=caps, captures_local=caps,
                game_times=s['times'], note=note, source=B['source'], review_docs=dict(prediction=[grade]))
    if not done:
        meta['incomplete'] = True
    if not s['times']:
        meta['note'] += f" Played on or before {s['before'][:10]} (no battle log covers it; no game times)."
    tmp = os.path.join(D, 'meta.json.tmp')   # written whole or not at all; kept for a manual `review ingest` if the ingest fails
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(D, 'meta.json'))
    if not B['backed_up']:   # T-97: one backup before the run's first ingest (backup_recent reuses one only while sf6.db is unchanged)
        print('  backup:', store.backup_recent(paths.DB, 'queue-run'), flush=True); B['backed_up'] = True
    GS.begin([meta['set_key']], [s['fc'], s['oc']], paths.DB, label=B['label'])
    if facts is None:
        ingest(os.path.join(D, 'review'), meta, quiet=True, backup=False, skip=GS.GLOBAL_STEPS)
    else:
        import spectra_backfill as SB
        SB.keep(facts.get('behavior'))   # saved to beh_cache.json in batches (SB.flush); _reads and the ingest run in this process
        ingest(os.path.join(D, 'review'), dict(meta, capture_infos=infos), quiet=True, backup=False, skip=GS.GLOBAL_STEPS, facts=facts)
    _reads(D, meta['set_key'])
    print(f"  INGESTED | {actual} | {verdict}" + (f' | set {it.n}' if facts is not None else ''), flush=True)
    store.chunk(db=paths.DB, say=lambda m: print('  ' + m, flush=True))   # T-150: a clean point between sets


def _must_wait(n, s, pend):
    """True when set n's prediction has to wait for a set still on its way: its opponent is in it (the prediction names how
    many earlier sets sf6.db holds against them), or they share a game or a review folder."""
    D = _set_folder(n, s)
    return any(s['opp_cfn'] in (p.s['opp_cfn'], p.s['focus_cfn']) or set(s['ids']) & set(p.s['ids']) or p.D == D for p in pend)


def _limit(s):
    """Seconds this process waits for a set's worker; a set takes 1 to 3 seconds a game."""
    return LIMIT_SET + LIMIT_GAME * len(s['ids'])


class _Pool:
    """The worker processes. One that hangs or dies takes the pool with it (a ProcessPoolExecutor can't replace a worker), so
    they are all ended and a new pool gets the sets still on their way; RESTARTS times a run."""
    RESTARTS = 2

    def __init__(self, n):
        self.n, self.left, self.ex = n, self.RESTARTS, None
        self._open()

    def _open(self):
        from concurrent.futures import ProcessPoolExecutor
        from .. import capturefacts as CF
        self.ex = ProcessPoolExecutor(self.n, initializer=CF.start_worker)

    def submit(self, it):
        from concurrent.futures import Future
        from concurrent.futures.process import BrokenProcessPool
        from .. import capturefacts as CF
        s = it.s
        try:
            it.future = self.ex.submit(CF.quick_set, dict(folder=it.D, focus=s['focus'], fmt=_fmt(s), ids=s['ids'], db=paths.DB))
        except BrokenProcessPool as e:
            it.future = Future(); it.future.set_exception(e)   # its turn comes after the sets before it (_worker_result)

    def restart(self, items):
        """False when the run has used its restarts."""
        self.stop(kill=True)
        if not self.left:
            return False
        self.left -= 1
        self._open()
        for it in items:
            f = it.future
            if not (f.done() and not f.cancelled() and f.exception() is None):
                self.submit(it)
        return True

    def stop(self, kill=False):
        """kill: don't wait for them; each worker with the analyzer it started."""
        import subprocess
        procs = list((getattr(self.ex, '_processes', None) or {}).values()) if kill else []
        for p in procs:
            if p.is_alive():
                if os.name == 'nt':
                    subprocess.run(['taskkill', '/PID', str(p.pid), '/T', '/F'], capture_output=True)
                else:
                    p.kill()
        self.ex.shutdown(wait=not kill, cancel_futures=True)
        for p in procs:
            p.join(10)


def _worker_result(it, pool, pend):
    """(infos, facts) of a set from its worker; pend: the sets behind it. None: no answer within _limit, the set is left out
    and the run goes on. (None, None): its worker died and the pool's restarts are used up, so it was analyzed here. A set
    whose worker refused or whose analyzer failed stops the run, as a failed analyzer always did."""
    from concurrent.futures.process import BrokenProcessPool
    while True:
        try:
            r = it.future.result(timeout=_limit(it.s)); break
        except TimeoutError:
            _note(f"set {it.n} FAILED: its worker gave no result in {_limit(it.s)} s and was stopped; the set is not in sf6.db")
            if not pool.restart(pend):
                raise RuntimeError(f'set {it.n}: the workers failed {pool.RESTARTS + 1} times, the run stops')
            return None
        except BrokenProcessPool:
            again = pool.restart([it, *pend])
            _note(f'set {it.n}: a worker process died; ' + ('new workers started' if again else 'no more restarts, analyzing one set at a time'))
            if not again:
                FD.analyze(it.D, it.s['focus'], _fmt(it.s), it.s['ids'])
                return None, None
    if not r['ok']:
        raise RuntimeError(f"set {it.n}: {r['err']}")
    return r['infos'], r['facts']


def _sets(sets_file, first, last, source, workers=0):
    """The batch's sets, always ingested in order by this process, the only one that writes sf6.db. Manifests and predictions
    too are made here, one at a time in order: the next manifest is opened only after the last prediction is stored.
    workers 0: each set analyzed here, one at a time. workers N (T-245): N processes analyze the predicted sets
    (capturefacts.quick_set), up to N x 2 ahead of the ingest."""
    from .. import codegate, globalsteps as GS
    print(f'code: {codegate.version()} (frozen copy {TOOLS})' + (f'; {workers} workers' if workers else ''), flush=True)
    if GS.read(paths.DB):
        print('an earlier run left its once-per-batch steps; this run does them at its end', flush=True)
    sets = L(sets_file); last = last or len(sets)
    name = os.path.basename(os.path.dirname(os.path.abspath(sets_file)))
    B = dict(source=source or f"Quick review, Claude Code session {T.date.today().isoformat()} (queue {name})", label=f'queue run {name}', backed_up=False)
    if not workers:
        for n in range(first, last + 1):
            it = _start(n, sets[n - 1])
            if it:
                FD.analyze(it.D, it.s['focus'], _fmt(it.s), it.s['ids'])
                _finish(it, B)
        return
    import spectra_backfill as SB
    pend, failed = C.deque(), []

    def finish():
        it = pend.popleft()
        if _taken(it):
            return
        got = _worker_result(it, pool, pend)
        if got is None:
            failed.append(it.n); return
        _finish(it, B, *got)
        SB.flush(every=25)
    pool = _Pool(min(workers, max(1, last - first + 1)))
    done = False
    try:
        for n in range(first, last + 1):
            s = sets[n - 1]
            while pend and (len(pend) >= workers * 2 or _must_wait(n, s, pend)):
                finish()
            it = _start(n, s)
            if not it:
                continue
            pool.submit(it); pend.append(it)
        while pend:
            finish()
        done = True
    finally:
        pool.stop(kill=not done)   # after an error a worker behind this set may hang too: don't wait for it
        SB.flush()
    if failed:   # not 0: a run that left a set out for no reason of its own isn't finished
        sys.exit(f"set(s) {', '.join(map(str, failed))} not in sf6.db: no result from the worker in time; run it again")
