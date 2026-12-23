"""Regroup sets that the old planner split (T-175, shog 2026-12-22, Q5 / Q7).

Before T-175, `queue plan` grouped only games next to each other in the global played order, so in a mixed-player list a
pair's games with other players' games in between became one-game sets. This re-plans a run's captures with the new rule
(review.queue.group: per player pair, a run ends at a gap of over 5 minutes, 30 in a custom room, or at 3 ranked games)
and compares the result with what sf6.db holds for those replay IDs.

  py tools\\cli.py queue regroup RUN_DIR            dry run (read-only on sf6.db): the groups whose sets change -> RUN_DIR\\regroup.json
  py tools\\cli.py queue regroup --scan [RUN_DIR..] [--held-out FILE]   the dry run over several runs (default: every
                                                   work\\queue-* with a sets.json); --held-out: every held group in one file
  py tools\\cli.py queue regroup RUN_DIR --apply    under the sf6.db lock as a batch (one backup), for each changed group:
                                                   export the old sets' review layer, delete them (store.delete_set), move
                                                   their review folders aside (`_superseded`), and write
                                                   RUN_DIR\\regroup\\sets.json with only the merged sets; the reviewer runs it
                                                   with `queue run` (fresh blind predictions)

The run's captures are the replay IDs in its sets.json (and sets.planner.json, the planner's output kept beside a sets.json
regrouped by hand); every other game of a set they belong to in sf6.db is added, so a deleted set's games all go into the
new sets, and so are sf6.db games of the same pairs played within 30 minutes of them, with their sets (a split across two
runs). The "already in sf6.db" filter of `queue plan` is not applied here: the point is the comparison. A group is the
connected set of old sets (sf6.db) and new sets sharing games; it is unchanged when it is one old set with exactly the new
set's games. Groups with a Full / Tournament (not Quick) or excluded old set, a game whose capture is missing, or a
ranked old set that already has a winner but would be merged or split (a rematch inside the gap: sf6.db knows that set
ended, the blind planner can't) are held: listed, never applied. That last check reads sets.winner_player_id to protect
finished sets from --apply; regroup.json says only that the set was decided. Nothing here reads a result: regroup.json carries replay IDs, names, characters and times only.

Old predictions: store.delete_set keeps an old set's predictions row but unlinks it (set_key, grade and graded_at
cleared), and the set's review_docs (the site's prediction grades) are deleted with it, so the old prediction leaves
accuracy (findings counts graded rows only). The ingest writes each set's review layer to history\\review-export\\sets\\,
and restore_review loads every file there whatever sf6.db holds, so --apply moves a deleted set's export file to
history\\review-export\\deleted\\regroup-<date>\\ (after writing a fresh export of it there), where a restore does not look.
"""
import collections as C, datetime as T, glob, json, os, shutil, sqlite3, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402
from . import queue as Q  # noqa: E402
from ..intake import captures as K  # noqa: E402

RUN_FILES = ('sets.json', 'sets.planner.json')
_INFO = {}   # replay_id -> capture info block (a scan reads a capture once)


def _cached_info(rid):
    if rid not in _INFO:
        _INFO[rid] = Q._info(rid)
    return _INFO[rid]


def run_inputs(run_dir):
    """(replay IDs in the run's sets.json / sets.planner.json in their order, focus CFN IDs, {replay_id: before}, the IDs
    files in the run folder (ids*.txt), whose timestamp comments are read too)."""
    ids, F, before = [], set(), {}
    for name in RUN_FILES:
        p = os.path.join(run_dir, name)
        if not os.path.exists(p):
            continue
        for s in json.load(open(p, encoding='utf-8')):
            if s.get('focus_cfn'):
                F.add(str(s['focus_cfn']))
            for r in s.get('ids') or []:
                if r not in before:
                    ids.append(r); before[r] = s.get('before')
    return ids, F, before, sorted(glob.glob(os.path.join(run_dir, 'ids*.txt')))


def _in(con, sql, keys):
    keys = list(keys); out = []
    for i in range(0, len(keys), 500):
        part = keys[i:i + 500]
        out += con.execute(sql.replace('(?)', '(' + ','.join('?' * len(part)) + ')'), part).fetchall()
    return out


def plan_run(run_dir, db=None, info=None, times=None, have_capture=None):
    """The dry run for one run folder (read-only). info(rid) -> capture info block, times: a battle_log_times() result,
    have_capture(rid) -> bool: seams for tests. Returns the result regroup.json holds."""
    info = info or _cached_info
    have_capture = have_capture or (lambda r: bool(paths.find_capture(r)))
    ids, F, before, files = run_inputs(run_dir)
    times = K.battle_log_times(extra_files=files) if times is None else times
    con = sqlite3.connect(f'file:{db or paths.DB}?mode=ro', uri=True)
    try:
        rid2set = dict(_in(con, 'SELECT replay_id, set_key FROM games WHERE replay_id IN (?)', ids))
        keys, rows = set(rid2set.values()), []
        cols = 'replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char'
        pk = lambda r: tuple(sorted(((r[3], r[5]), (r[4], r[6]))))
        reach = 60 * max([Q.GAP_DEFAULT] + list(Q.GAP_MINUTES.values()))
        while True:
            # A pair's split can cross runs (its other game ingested from another run): pull in sf6.db games of the same pair
            # (player IDs + characters) played within the longest gap of one of these games, with their sets, until none is new.
            rows = _in(con, f'SELECT {cols} FROM games WHERE set_key IN (?)', keys)
            when = C.defaultdict(list)
            for r in rows:
                t = Q._when(Q.game_time(r[0], times))
                if t:
                    when[pk(r)].append(t)
            near = set()
            for r in _in(con, f'SELECT {cols} FROM games WHERE p1_player_id IN (?)', {x for r in rows for x in (r[3], r[4])}):
                if r[1] in keys or pk(r) not in when:
                    continue
                t = Q._when(Q.game_time(r[0], times))
                if t and any(abs((t - u).total_seconds()) <= reach for u in when[pk(r)]):
                    near.add(r[1])
            if not near:
                break
            keys |= near
        by_set = C.defaultdict(list)
        for r in sorted(rows, key=lambda r: (r[1], r[2] or 0)):
            by_set[r[1]].append(r[0])
        srows = {k: dict(review=rv, excluded=ex, played_date=pd, focus_cfn=None if cf is None else str(cf), decided=rk == 1 and w is not None)
                 for k, rv, ex, pd, cf, rk, w in _in(con, 'SELECT s.set_key, s.review, s.excluded, s.played_date, p.cfn_id, s.ranked, s.winner_player_id FROM sets s '
                                                   'LEFT JOIN players p ON p.player_id = s.focus_player_id WHERE s.set_key IN (?)', by_set)}
    finally:
        con.close()
    universe, seen = [], set()   # the run's IDs in their order, each with the rest of its sf6.db set right after it, then neighbours
    for r in ids + [x for k in sorted(by_set) for x in by_set[k]]:
        for x in ([r] + by_set.get(rid2set.get(r), [])):
            if x not in seen:
                seen.add(x); universe.append(x)
    rid2set.update({x: k for k, xs in by_set.items() for x in xs})
    missing, infos = set(), {}
    for r in universe:
        if not have_capture(r):
            missing.add(r); continue
        try:
            infos[r] = info(r)
        except Exception:
            missing.add(r)
    order = K.played_order([r for r in universe if r in infos], times=times)
    pos = {r: n for n, r in enumerate(order)}
    F2 = F | {v['focus_cfn'] for v in srows.values() if v['focus_cfn']}
    news = Q.group([(r, infos[r]) for r in order], F2, {r: Q.game_time(r, times) for r in order}, before='')
    now = T.datetime.now().strftime('%Y-%m-%d %H:%M')
    for s in news:
        r0 = s['ids'][0]
        pd = (srows.get(rid2set.get(r0)) or {}).get('played_date')
        s['before'] = before.get(r0) or (f'{pd} 23:59' if pd else now)
    # groups: connected old sets (sf6.db) and new sets sharing games
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x

    def union(xs):
        xs = list(xs)
        for x in xs[1:]:
            parent[find(x)] = find(xs[0])
    for s in news:
        union(s['ids'])
    for k, xs in by_set.items():
        union(xs)
    comp = C.defaultdict(lambda: dict(new=[], old=[]))
    for s in news:
        comp[find(s['ids'][0])]['new'].append(s)
    for k, xs in by_set.items():
        comp[find(xs[0])]['old'].append(k)
    first = lambda c: min([pos.get(x, len(pos)) for s in c['new'] for x in s['ids']] + [pos.get(x, len(pos)) for k in c['old'] for x in by_set[k]])
    changed, held, not_ingested, unchanged = [], [], [], 0
    for c in sorted(comp.values(), key=first):
        if not c['old']:
            not_ingested += c['new']; continue
        if len(c['new']) == 1 and len(c['old']) == 1 and set(c['new'][0]['ids']) == set(by_set[c['old'][0]]):
            unchanged += 1; continue
        olds = sorted(c['old'], key=lambda k: min(pos.get(x, len(pos)) for x in by_set[k]))
        why = []
        gone = [x for k in olds for x in by_set[k] if x in missing]
        if gone:
            why.append(f"capture missing: {', '.join(gone)}")
        for k in olds:
            rv, ex = srows.get(k, {}).get('review'), srows.get(k, {}).get('excluded')
            if rv != 'Quick':
                why.append(f'{k}: {rv or "no"} review (not Quick)')
            if ex:
                why.append(f'{k}: excluded ({ex})')
            if srows.get(k, {}).get('decided') and set(by_set[k]) not in [set(s['ids']) for s in c['new']]:
                why.append(f'{k}: a decided ranked set would be merged or split (a rematch inside the gap?)')
        n0 = (c['new'] or [None])[0]
        g = dict(pair=f"{n0['focus']} ({n0['fc']}) vs {n0['opp']} ({n0['oc']})" if n0 else '?',
                 battle_type=K.BATTLE_TYPES.get(n0['bt'], n0['bt']) if n0 else None,
                 timed=bool(c['new']) and all(not s['untimed'] for s in c['new']),
                 old=[dict(set_key=k, games=by_set[k], review=srows.get(k, {}).get('review')) for k in olds],
                 new=[dict(ids=s['ids'], times=s['times'], untimed=s['untimed']) for s in c['new']],
                 sets=c['new'])
        if why:
            g['held'] = '; '.join(why); held.append(g)
        else:
            changed.append(g)
    for n, g in enumerate(changed + held, 1):
        g['group'] = n
    new_sets = [s for g in changed for s in g['sets']]
    totals = dict(run_games=len(ids), games=len(universe), changed_groups=len(changed), old_sets_deleted=sum(len(g['old']) for g in changed),
                  new_sets=len(new_sets), new_timed=sum(1 for s in new_sets if not s['untimed']), new_untimed=sum(1 for s in new_sets if s['untimed']),
                  held_groups=len(held), unchanged_sets=unchanged, not_ingested_sets=len(not_ingested), missing_captures=len(missing))
    return dict(run=os.path.abspath(run_dir), generated_at=T.datetime.now().isoformat(timespec='seconds'),
                rule='T-175: per player pair (both CFN IDs + characters, battle type); a run ends at a gap over 5 min (30 in a custom room) or 3 ranked games',
                totals=totals, changed=changed, held=held)


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def dry_run(run_dir, db=None, **seams):
    res = plan_run(run_dir, db, **seams)
    _write(os.path.join(run_dir, 'regroup.json'), res)
    return res


def describe(res, groups=True):
    """Text for the console: the changed and held groups (no results), then the totals."""
    out = []
    if groups:
        for g in res['changed'] + res['held']:
            out.append(f"group {g['group']}: {g['pair']}, {g['battle_type']}, {'timed' if g['timed'] else 'untimed'}"
                       + (f"  HELD: {g['held']}" if g.get('held') else ''))
            for o in g['old']:
                out.append(f"  old {o['set_key']}  ({len(o['games'])} game{'s' * (len(o['games']) != 1)})")
            for s in g['new']:
                out.append(f"  new {' '.join(s['ids'])}  " + (f"({', '.join(s['times'])})" if s['times'] else '(untimed)'))
    t = res['totals']
    out.append(f"{os.path.basename(res['run'])}: {t['changed_groups']} changed groups, {t['old_sets_deleted']} old sets -> {t['new_sets']} new sets "
               f"({t['new_timed']} timed, {t['new_untimed']} untimed); held {t['held_groups']}; unchanged {t['unchanged_sets']}; "
               f"not in sf6.db {t['not_ingested_sets']}; missing captures {t['missing_captures']}")
    return '\n'.join(out)


def held_rows(res):
    """The held groups of one dry run, for the held-groups file (Q9): run, pair, old set keys and games, the new grouping,
    the reason. No results beyond the reason's "decided" wording."""
    return [dict(run=os.path.basename(res['run']), group=g['group'], pair=g['pair'], battle_type=g['battle_type'], timed=g['timed'],
                 old=[dict(set_key=o['set_key'], games=o['games'], review=o['review']) for o in g['old']],
                 new=[s['ids'] for s in g['new']], reason=g['held']) for g in res['held']]


def scan(run_dirs, db=None, say=print, held_out=None):
    """The dry run over several runs: regroup.json in each, one line per run and the sum. held_out: also write every held
    group of the runs scanned to this one file (Q9, shog 2026-12-22: held groups stay as they are, for him to look at)."""
    tot = C.Counter(); rows = []
    for d in run_dirs:
        if not any(os.path.exists(os.path.join(d, f)) for f in RUN_FILES):
            continue
        res = dry_run(d, db)
        rows.append(res); tot.update(res['totals'])
        say(describe(res, groups=False))
    say(f"all {len(rows)} runs: {tot['changed_groups']} changed groups, {tot['old_sets_deleted']} old sets -> {tot['new_sets']} new sets "
        f"({tot['new_timed']} timed, {tot['new_untimed']} untimed); held {tot['held_groups']}")
    if held_out:
        _write(os.path.abspath(held_out), dict(generated_at=T.datetime.now().isoformat(timespec='seconds'), runs=[r['run'] for r in rows],
                                               held=[h for r in rows for h in held_rows(r)]))
        say(f"held groups: {tot['held_groups']} -> {held_out}")
    return rows


def default_runs():
    return sorted(d for d in glob.glob(os.path.join(paths.HOME, 'work', 'queue-*')) if os.path.isdir(d))


def _supersede(d):
    n, new = 1, f'{d}_superseded'
    while os.path.exists(new):
        n += 1; new = f'{d}_superseded-{n}'
    os.rename(d, new)
    return new


def apply(run_dir, db=None, say=print, **seams):
    """--apply: under the sf6.db lock as a batch (waits for a running long job; one backup for the window). Re-plans first,
    under the lock, so what is deleted is what sf6.db holds now; held groups are left alone."""
    from .. import store
    from ..store import lock, export as E
    db = db or paths.DB
    own = not os.environ.get(lock.SESSION_ENV)
    label = f'queue-regroup-{os.getpid()}'
    if own:
        lock.acquire(label, db=db, kind='session', hours=4, session=label, bind_pid=True, wait=True, say=say)
        os.environ[lock.SESSION_ENV] = label
    try:
        res = plan_run(run_dir, db, **seams)
        todo = res['changed']
        out_sets = os.path.join(run_dir, 'regroup', 'sets.json')
        if todo:
            say(f'backup: {store.backup_recent(db, "queue-regroup")}')
            con = store.connect(db)
            exp = E.default_out(db)
            keep = os.path.join(exp, 'deleted', f'regroup-{T.date.today().isoformat()}')
            from .. import reanalyze
            folders = reanalyze.folder_index()
            for g in todo:
                for o in g['old']:
                    k = o['set_key']
                    o['export'] = E.export_set(con, k, keep)   # the review layer as it is now, where restore_review won't load it
                    if o['export']:
                        live = os.path.join(exp, os.path.relpath(o['export'], keep))   # the ingest's export of the old set
                        if os.path.exists(live):
                            os.remove(live)
                    o['deleted'] = store.delete_set(con, k, db)
                    d = (folders.get(k) or (None,))[0]
                    if d and os.path.isdir(d):
                        o['folder'] = _supersede(d)
                say(f"group {g['group']}: deleted {', '.join(o['set_key'] for o in g['old'])} -> {len(g['sets'])} new set(s)")
                store.chunk(con=con, db=db, say=say)
            con.close()
        _write(out_sets, [s for g in todo for s in g['sets']])
        res['applied'] = dict(at=T.datetime.now().isoformat(timespec='seconds'), groups=len(todo), sets_json=out_sets)
        _write(os.path.join(run_dir, 'regroup.json'), res)
        say(f"{len(todo)} groups applied; {sum(len(g['sets']) for g in todo)} sets to review: queue run {out_sets}")
        return res
    finally:
        if own:
            os.environ.pop(lock.SESSION_ENV, None)
            try:
                lock.release(db=db, session=label)
            except lock.Locked:
                pass
