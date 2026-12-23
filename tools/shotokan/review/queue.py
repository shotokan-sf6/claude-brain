"""Quick-review a batch of captures, one set at a time (2026-12-10; was work\\queue-*\\build_sets.py + queue_auto.py).

  plan(ids, out, focus=None, before=None)   group the captures into sets (played order) -> <out>\\sets.json;
                                            per player pair, a run ends at a gap or the ranked cap (group(), T-175)
  run(sets_file, first=1, last=None)        from a frozen copy of the code in <sets.json folder>\\code (T-84);
                                            per set, in order: blind manifest (first game only) + pre-set history ->
                                            prediction stored -> analyzer -> generated note + grade -> meta.json ->
                                            ingest (Quick) -> quick_review_reads -> gzip captures
                                            A set counts as done only when its games are in sf6.db; a rerun after a
                                            failed ingest reuses the blind prediction already stored (2026-12-16).

Rules it keeps (shared-core-review): one manifest at a time, right before that set's prediction; nothing about a set's
result is read before its prediction is stored; ranked sets that need splitting stop for a human; incomplete sets stay
incomplete with no grade. Played order comes from intake.played_order (Buckler time, else recording time).
"""
import collections as C, datetime as T, json, math, os, sqlite3, subprocess, sys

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
gen = lambda c: CHAR_PLAN.get(c, f"{c}: the character's main neutral tools and pressure")


def _info(rid):
    """A capture's info block. Read with raw_decode from the "info" key (about 4x faster than loading the whole capture,
    T-175: queue regroup reads thousands); the whole capture when that fails."""
    import gzip
    p = FD.capture_path(rid)
    raw = (gzip.open(p) if p.endswith('.gz') else open(p, 'rb')).read()
    k = raw.find(b'"info"')
    if k >= 0:
        try:
            i = raw.index(b'{', k)
            info = json.JSONDecoder().raw_decode(raw[i:].decode('utf-8'))[0]
            if isinstance(info, dict) and 'p1_cfn_id' in info and 'battle_type' in info:
                return info
        except ValueError:
            pass
    return json.loads(raw)['info']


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


def run(sets_file, first=1, last=None, source=None):
    """Quick-review a batch. Child steps (quick_review_reads) run as separate processes, so the run holds a session
    writer lock and passes it to them through SHOTOKAN_SESSION (2026-12-16); a session the caller already holds is reused.
    T-150: the run waits in the lock's wait list while another job holds sf6.db, backs up once for its lock window, and
    after each set offers the lock to a waiting short job every 25 sets / 10 minutes (store.chunk).
    Frozen code (T-84 H2, 2026-12-17): the run first copies the code into <sets.json folder>\\code (shotokan\\freeze.py) and
    runs from that copy in a new process, so the analyzer (folder.analyze), every ingest step and quick_review_reads use
    one version for the whole batch; <sets.json folder>\\runs.jsonl gets the fingerprint and code version per run, and each
    set's sets.code_version says which code ingested it."""
    from .. import freeze
    if not freeze.active():
        sets_file = os.path.abspath(sets_file)
        rc = freeze.rerun(os.path.dirname(sets_file), 'shotokan.review.queue', 'run',
                          dict(sets_file=sets_file, first=first, last=last, source=source), label='queue-run')
        from .. import phasemr
        phasemr.after_ingest()   # T-190: the background Buckler pull of the players the run's ingests queued (never raises)
        if rc:
            sys.exit(rc)
        return None
    from ..store import lock
    if os.environ.get(lock.SESSION_ENV):
        return _run(sets_file, first, last, source)
    label = f'queue-run-{os.getpid()}'
    # T-150 (shog 2026-12-19): a second long job waits for the running one to end (the lock file's wait list); a short job
    # (db lock acquire --short --wait) gets in at this run's next chunk boundary (store.chunk after each set)
    lock.acquire(label, kind='session', hours=12, session=label, bind_pid=True, wait=True, say=lambda m: print(m, flush=True))
    os.environ[lock.SESSION_ENV] = label
    try:
        return _run(sets_file, first, last, source)
    finally:
        os.environ.pop(lock.SESSION_ENV, None)
        try:
            lock.release(session=label)
        except lock.Locked:
            pass


def _run(sets_file, first=1, last=None, source=None):
    from .ingest import ingest
    from .. import codegate
    print(f'code: {codegate.version()} (frozen copy {TOOLS})', flush=True)
    sets = L(sets_file); last = last or len(sets)
    source = source or f"Quick review, Claude Code session {T.date.today().isoformat()} (queue {os.path.basename(os.path.dirname(os.path.abspath(sets_file)))})"
    backed_up = False   # T-97: one backup before the run's first ingest (backup_recent reuses one only while sf6.db is unchanged)
    for n in range(first, last + 1):
        s = sets[n - 1]; F = s['focus']; t0 = s['times'][0] if s['times'] else None
        con = sqlite3.connect(f'file:{paths.DB}?mode=ro', uri=True)
        seen = con.execute(f"SELECT COUNT(*) FROM games WHERE replay_id IN ({','.join('?' * len(s['ids']))})", s['ids']).fetchone()[0]; con.close()
        if seen:
            print(f"##### set {n}: already in sf6.db ({F} vs {s['opp']}), skipped", flush=True); continue
        day = (t0 or s['before'])[:10]; tag = t0[11:].replace(':', '') if t0 else f'q{n:03d}'
        # The configured player's own sets are named after the opponent (reviews\<month>\<date>_<type>_<opponent>), a
        # batch of other players' sets after the focus player (2026-12-14).
        own = paths.PLAYER_CFN and s['focus_cfn'] == str(paths.PLAYER_CFN)
        safe = ''.join(ch for ch in (s['opp'] if own else F) if ch.isalnum() or ch in '_-') or (s['opp_cfn'] if own else s['focus_cfn'])
        D = os.path.join(paths.HOME, 'reviews', day[:7], f"{day}_{'ranked' if s['ranked'] else 'training'}_{safe}_{tag}")
        os.makedirs(D, exist_ok=True)
        print(f"##### set {n}: {t0 or 'untimed'} {F} {s['fc']} vs {s['opp']} ({s['oc']}) {len(s['ids'])} games", flush=True)
        # "already ingested" comes from sf6.db (above), never from meta.json: a set whose ingest failed left meta.json behind
        # and was skipped on the rerun with nothing in sf6.db (2026-12-16).
        if os.path.exists(os.path.join(D, 'meta.json')):
            print('  meta.json from an earlier run, set not in sf6.db: running it again', flush=True)
        pred, opp = _predict(s, D, F)
        FD.analyze(D, F, 'FT2' if s['ranked'] else f"Custom room ({len(s['ids'])} games)", s['ids'])
        try:
            note, grade, done, actual, verdict = _note_and_grade(s, D, pred, opp, F)
        except Split as e:
            print(f'  {e} -- skipped, handle by hand', flush=True); continue
        caps = {}
        for rid in s['ids']:
            caps[rid] = K.gzip_verified(FD.capture_path(rid)).replace('\\', '/')
        meta = dict(set_key='_'.join(s['ids']), focus=F, played_date=day, ranked=int(s['ranked']), review='Quick',
                    format='Ranked FT2' if s['ranked'] else (f"Casual ({len(s['ids'])} games)" if s['bt'] == 2 else f"Custom room ({len(s['ids'])} games)"),
                    focus_mr=[next(p['mr'] for p in pred['manifest']['players'] if p['name'] == F)], captures=caps, captures_local=caps,
                    game_times=s['times'], note=note, source=source, review_docs=dict(prediction=[grade]))
        if not done:
            meta['incomplete'] = True
        if not s['times']:
            meta['note'] += f" Played on or before {s['before'][:10]} (no battle log covers it; no game times)."
        tmp = os.path.join(D, 'meta.json.tmp')   # written whole or not at all; kept for a manual `review ingest` if the ingest fails
        with open(tmp, 'w', encoding='utf-8') as fh:
            json.dump(meta, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, os.path.join(D, 'meta.json'))
        if not backed_up:
            from .. import store
            print('  backup:', store.backup_recent(paths.DB, 'queue-run'), flush=True); backed_up = True
        ingest(os.path.join(D, 'review'), meta, quiet=True, backup=False)
        r = subprocess.run([sys.executable, os.path.join(TOOLS, 'quick_review_reads.py'), paths.DB, os.path.join(D, 'quick'), '--write-reads', '--set', meta['set_key'], '--no-backup'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', env=dict(os.environ, PYTHONUTF8='1'))
        if r.returncode:
            sys.exit(f'quick_review_reads failed:\n{r.stderr[-1500:]}')
        print(f"  INGESTED | {actual} | {verdict}", flush=True)
        from .. import store
        store.chunk(db=paths.DB, say=lambda m: print('  ' + m, flush=True))   # T-150: a clean point between sets
