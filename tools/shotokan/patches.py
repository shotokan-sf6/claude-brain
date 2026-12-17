r"""SF6 patches and the patch each game was played on (T-65, shog approved 2026-12-16).

The `patches` table (schema.sql) holds every balance version Buckler's battle_change page lists: the version id
('20261217'), its title ('12.17.2026 update') and when it went live (go_live_utc). A game is on the newest patch whose
go-live is at or before the game's time. Go-lives are data, not code: SEED fills an empty table (migration 0016 and the
ingest step), `cli.py patches set VERSION --live ISO` corrects one by hand and retags every game, `patches import PAGE`
adds the versions of a newer battle_change page.

Go-live times: 20261217 went live 2026-12-16 19:52 MST (-07:00), when the game servers went down for it (shog, via
shotokan-recorder). The older ones default to the version date at 02:00 UTC (11:00 JST, the evening before in the
Americas; 20261217 went live at 02:52 UTC) and are marked approx = 1 until someone sets them.

The game's time, in order (games.patch_source says which one was used):
  uploaded_at        captures.uploaded_at, the Buckler upload time
  queue_uploaded_at  capture_queue.uploaded_at, the Buckler time from the IDs file
  played_time        games.played_time (meta game_times; a bare 'HH:MM' is joined to sets.played_date)
  recorded_at        captures.recorded_at: a replay plays only on its own patch (old replays stop playing after a patch),
                     so the patch live at the recording is the game's patch
  played_date        sets.played_date at 12:00 (a date only: `patches check` lists the games on a go-live day)
Stored times are local wall-clock times (buckler_replays.py formats Buckler's epoch with the PC's clock, sidecars use the
PC's clock). They are read in shotokan.json "utc_offset" (e.g. "-07:00") or SHOTOKAN_UTC_OFFSET when set, else the
computer's time zone.

sets.patch is its games' patch ('mixed' when they differ), so reports can group by patch (filters come later: T-65 part 4).

  seed(con)                 SEED into an empty or partial table (INSERT OR IGNORE: hand-set rows are never overwritten)
  tag(con, keys=None)       games.patch / patch_source and sets.patch for those sets (all when None) -> Counter
  store(con, set_key)       the ingest step 'patch' (review/ingest.py, after prediction)
  check(con, ...)           the recorder sanity check (cli.py patches check; inbox import runs it on what it imported)
"""
import collections, datetime as dt, json, os, re, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

DEFAULT_HOUR_UTC = 2
# Buckler battle_change page (props.pageProps.adjust.versions), saved 2026-12-16: work\patch-2026-12-17\battle_change_page.html
SEED = [
    ('20261217', '12.17.2026 update'), ('20261013', '10.13.2026 update'), ('20260803', '08.03.2026 update'),
    ('20260528', '05.28.2026 update'), ('20260415', '04.15.2026 update'), ('20260317', '03.17.2026 update'),
    ('20251216', '12.16.2025 update'), ('20251113', '11.13.2025 update'), ('20251022', '10.22.2025 update'),
    ('20251015', '10.15.2025 update'), ('20250901', '09.01.2025 update'), ('20250805', '08.05.2025 update'),
    ('202506', '202506 Ver.'), ('20250205', '02.05.2025 update'), ('20241202', '12.02.2024 update'),
    ('20240924', '09.24.2024 update'), ('20240626', '06.26.2024 update'), ('202405', '202405 Ver.'),
    ('20240227', '02.27.2024 update'), ('20231201', '12.01.2023 update'), ('20230927', '09.27.2023 update'),
    ('20230808', '08.08.2023 update'), ('20230724', '07.24.2023 update'),
]
# go-lives known exactly: version -> (go_live_utc, note)
KNOWN = {
    '20261217': ('2026-12-17T02:52:00Z', 'shog, 2026-12-16 (via shotokan-recorder): the game servers went down for the patch at '
                                         '2026-12-16 19:52 MST (-07:00); replays uploaded before are pre-patch'),
}
SOURCES = ('uploaded_at', 'queue_uploaded_at', 'played_time', 'recorded_at', 'played_date')
MIXED = 'mixed'


# ---------------------------------------------------------------- times

def _local_tz():
    import paths
    off = os.environ.get('SHOTOKAN_UTC_OFFSET') or paths.CONFIG.get('utc_offset')
    if not off:
        return None   # the computer's time zone
    m = re.fullmatch(r'([+-])(\d{1,2}):?(\d\d)?', str(off).strip())
    if not m:
        raise SystemExit(f'utc_offset {off!r}: use e.g. "-07:00"')
    mins = int(m.group(2)) * 60 + int(m.group(3) or 0)
    return dt.timezone(dt.timedelta(minutes=-mins if m.group(1) == '-' else mins))


def parse(text, tz=None):
    """A stored time ('YYYY-MM-DD HH:MM', ISO with or without seconds / offset / Z) -> aware UTC datetime, or None.
    A time without an offset is local wall-clock time (see the module doc)."""
    if not text or not isinstance(text, str):
        return None
    t = text.strip().replace(' ', 'T', 1)
    if t.endswith('Z'):
        t = t[:-1] + '+00:00'
    try:
        d = dt.datetime.fromisoformat(t)
    except ValueError:
        return None
    if d.tzinfo is None:
        tz = tz if tz is not None else _local_tz()
        d = d.replace(tzinfo=tz) if tz is not None else d.astimezone()   # naive astimezone(): the computer's zone (DST-aware)
    return d.astimezone(dt.timezone.utc)


def iso_utc(d):
    return d.astimezone(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def version_date(v):
    v = str(v)
    if re.fullmatch(r'\d{8}', v):
        return f'{v[:4]}-{v[4:6]}-{v[6:]}'
    if re.fullmatch(r'\d{6}', v):
        return f'{v[:4]}-{v[4:6]}-01'
    raise ValueError(f'patch version {v!r}: expected YYYYMMDD or YYYYMM')


def default_live(v):
    return f'{version_date(v)}T{DEFAULT_HOUR_UTC:02d}:00:00Z'


def _now():
    return dt.datetime.now().isoformat(timespec='seconds')


# ---------------------------------------------------------------- the table

def row_for(v, title, source='seed'):
    if v in KNOWN:
        live, note = KNOWN[v]; approx = 0
    else:
        live, approx = default_live(v), 1
        note = (f'approximate: the version date at {DEFAULT_HOUR_UTC:02d}:00 UTC'
                + (' (month-only version: the 1st)' if len(v) == 6 else '') + '; correct with cli.py patches set')
    return (v, title, version_date(v), live, approx, note, source, _now())


def seed(con, versions=None, source='seed'):
    """Insert the versions (default SEED) the table lacks; rows already there (hand-set go-lives) stay. Returns rows added."""
    n = 0
    for v, title in versions or SEED:
        n += con.execute('INSERT OR IGNORE INTO patches (version, title, version_date, go_live_utc, approx, note, source, updated_at) '
                         'VALUES (?,?,?,?,?,?,?,?)', row_for(v, title, source)).rowcount
    return n


def page_versions(path):
    """[(version, title)] from a saved Buckler battle_change page (its __NEXT_DATA__ props.pageProps.adjust.versions)."""
    h = open(path, encoding='utf-8').read()
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', h, re.S)
    if not m:
        raise SystemExit(f'{path}: no __NEXT_DATA__ block (save the whole battle_change page)')
    vs = json.loads(m.group(1))['props']['pageProps']['adjust']['versions']
    return [(str(x['id']), x.get('title')) for x in vs]


def lives(con):
    """[(go_live datetime, version)] in go-live order."""
    out = []
    for v, live in con.execute('SELECT version, go_live_utc FROM patches WHERE go_live_utc IS NOT NULL'):
        d = parse(live, dt.timezone.utc)
        if d: out.append((d, v))
    return sorted(out)


def patch_at(lv, when):
    """The version live at `when` (aware datetime): the newest go-live at or before it; None before the first."""
    cur = None
    for d, v in lv:
        if d <= when: cur = v
        else: break
    return cur


def set_live(con, version, iso, note=None):
    """Set a go-live by hand (approx = 0). iso: '2026-12-16T19:52-07:00', '2026-12-17T02:52Z', or local time without offset."""
    d = parse(iso)
    if d is None:
        raise SystemExit(f'--live {iso!r}: not a time (e.g. 2026-12-16T19:52-07:00)')
    if not con.execute('SELECT 1 FROM patches WHERE version = ?', (version,)).fetchone():
        raise SystemExit(f'no patch {version} (cli.py patches list; add one with patches add)')
    con.execute("UPDATE patches SET go_live_utc = ?, approx = 0, note = ?, source = 'hand', updated_at = ? WHERE version = ?",
                (iso_utc(d), note or f'set by hand: {iso}', _now(), version))
    return iso_utc(d)


def add(con, version, title=None, live=None, note=None):
    version_date(version)
    if con.execute('SELECT 1 FROM patches WHERE version = ?', (version,)).fetchone():
        raise SystemExit(f'patch {version} exists; change its go-live with patches set')
    r = list(row_for(version, title or f'{version_date(version)} update', 'hand'))
    con.execute('INSERT INTO patches (version, title, version_date, go_live_utc, approx, note, source, updated_at) VALUES (?,?,?,?,?,?,?,?)', r)
    if live:
        set_live(con, version, live, note)


# ---------------------------------------------------------------- tagging

def _times(con, where='', args=()):
    """{replay_id: (set_key, {source: text})} for the games selected."""
    out = {}
    q = ('SELECT g.replay_id, g.set_key, c.uploaded_at, w.uploaded_at, g.played_time, c.recorded_at, s.played_date '
         'FROM games g LEFT JOIN sets s ON s.set_key = g.set_key LEFT JOIN captures c ON c.replay_id = g.replay_id '
         'LEFT JOIN capture_queue w ON w.replay_id = g.replay_id ' + where)
    for rid, k, up, qup, pt, rec, pd in con.execute(q, args):
        if pt and re.fullmatch(r'\d{1,2}:\d\d', pt.strip()):
            pt = f'{pd} {pt.strip()}' if pd else None   # a bare HH:MM (older meta): on the set's played date
        out[rid] = (k, dict(uploaded_at=up, queue_uploaded_at=qup, played_time=pt, recorded_at=rec,
                            played_date=f'{pd} 12:00' if pd else None))
    return out


def game_time(t, tz=None):
    """(aware UTC datetime, source) from a game's times (see _times), in SOURCES order; (None, None) when none parses."""
    for s in SOURCES:
        d = parse(t.get(s), tz)
        if d: return d, s
    return None, None


def tag(con, keys=None):
    """games.patch / patch_source for the games of `keys` (every set when None), then sets.patch. Seeds an empty table.
    Returns Counter {(patch, source): games}."""
    if not con.execute('SELECT 1 FROM patches LIMIT 1').fetchone():
        seed(con)
    lv, tz = lives(con), _local_tz()
    if keys is None:
        rows = _times(con)
    else:
        keys = list(keys); rows = {}
        for i in range(0, len(keys), 500):
            part = keys[i:i + 500]
            rows.update(_times(con, f"WHERE g.set_key IN ({','.join('?' * len(part))})", part))
    n, by_set = collections.Counter(), collections.defaultdict(set)
    upd = []
    for rid, (k, t) in rows.items():
        when, src = game_time(t, tz)
        p = patch_at(lv, when) if when else None
        upd.append((p, src if p else None, rid)); n[(p, src)] += 1; by_set[k].add(p)
    con.executemany('UPDATE games SET patch = ?, patch_source = ? WHERE replay_id = ?', upd)
    con.executemany('UPDATE sets SET patch = ? WHERE set_key = ?',
                    [((next(iter(ps)) if len(ps) == 1 else MIXED), k) for k, ps in by_set.items()])
    return n


def store(con, set_key):
    """The ingest step: tag the set's games. Returns {replay_id: (patch, source)}."""
    tag(con, [set_key])
    return {rid: (p, s) for rid, p, s in con.execute('SELECT replay_id, patch, patch_source FROM games WHERE set_key = ? ORDER BY game_no', (set_key,))}


def summary(con):
    """[(patch, title, go_live_utc, approx, games, sets, {source: games})] newest first, plus untagged games as patch None."""
    srcs = collections.defaultdict(collections.Counter)
    for p, s, n in con.execute('SELECT patch, patch_source, COUNT(*) FROM games GROUP BY 1, 2'):
        srcs[p][s] += n
    sets = dict(con.execute('SELECT patch, COUNT(*) FROM sets GROUP BY 1'))
    out = []
    for v, title, live, approx in con.execute('SELECT version, title, go_live_utc, approx FROM patches ORDER BY go_live_utc DESC'):
        out.append((v, title, live, approx, sum(srcs[v].values()), sets.get(v, 0), dict(srcs[v])))
    for p in [p for p in srcs if p is None or p == MIXED or p not in {r[0] for r in out}]:
        out.append((p, None, None, None, sum(srcs[p].values()), sets.get(p, 0), dict(srcs[p])))
    return out


# ---------------------------------------------------------------- the recorder sanity check

def check(con, ids=None, window_h=24):
    """Contradictions between a capture's Buckler time and its recording time across a go-live, and the related checks.
    A replay plays only on its own patch (pre-patch replays stop playing once the patch is live), so a capture recorded
    after a go-live is a game from that patch on, and one recorded before it is from an earlier patch.

    Returns dict:
      flags      [{replay_id, kind, uploaded_at, recorded_at, patch_up, patch_rec, near}] where
                   'uploaded before, recorded after'  Buckler time on an older patch than the recording: the replay couldn't
                                                      have played; the Buckler time or the recording PC's clock is off
                   'uploaded after, recorded before'  the reverse: the recording PC's clock or the Buckler time is off
                   'recorded before upload'           recorded more than 5 minutes before Buckler's upload time (a clock)
                   'tag disagrees with recording'     games.patch (from another time) is not the patch live at the recording
                 near = within window_h hours of a go-live
      near       captures (or games) with a time within window_h hours of a go-live: {version: count}
      date_only  games tagged from sets.played_date on a go-live day (the date can't tell which side): [replay_id]
      untagged   games with no time at all: [replay_id]
      mixed      sets whose games are on different patches: [set_key]
      versions   Buckler battle_version per patch {patch: {battle_version: games}}, and
      version_split  battle_versions seen on more than one patch: {battle_version: {patch: games}}
      stale_wanted   capture_queue rows still 'wanted' whose Buckler time is before the newest go-live (they won't play): {list: n}
    ids limits the capture checks to those replay IDs (inbox import passes what it imported)."""
    lv, tz = lives(con), _local_tz()
    gl = [d for d, _ in lv]
    near_of = lambda d: d is not None and any(abs((d - g).total_seconds()) <= window_h * 3600 for g in gl)
    near_v = lambda d: next((v for g, v in lv if abs((d - g).total_seconds()) <= window_h * 3600), None)
    flags, near = [], collections.Counter()
    order = {v: i for i, (_, v) in enumerate(lv)}
    where, args = '', ()
    if ids:
        ids = list(ids); where = f"WHERE c.replay_id IN ({','.join('?' * len(ids))})"; args = ids
    q = ('SELECT c.replay_id, COALESCE(c.uploaded_at, w.uploaded_at), c.recorded_at, g.patch, g.patch_source FROM captures c '
         'LEFT JOIN capture_queue w ON w.replay_id = c.replay_id LEFT JOIN games g ON g.replay_id = c.replay_id ' + where)
    for rid, up, rec, gp, gsrc in con.execute(q, args):
        du, dr = parse(up, tz), parse(rec, tz)
        pu, pr = (patch_at(lv, du) if du else None), (patch_at(lv, dr) if dr else None)
        for d in (du, dr):
            if d is not None and near_of(d):
                near[near_v(d)] += 1; break
        base = dict(replay_id=rid, uploaded_at=up, recorded_at=rec, patch_up=pu, patch_rec=pr, near=near_of(du) or near_of(dr))
        if pu and pr and pu != pr:
            flags.append(dict(base, kind='uploaded before, recorded after' if order[pu] < order[pr] else 'uploaded after, recorded before'))
        elif du and dr and (du - dr).total_seconds() > 300:
            flags.append(dict(base, kind='recorded before upload'))
        if pr and gp and gp != MIXED and gp != pr and gsrc != 'recorded_at' and not (pu and pu != pr):   # (a contradiction above says it already)
            flags.append(dict(base, kind='tag disagrees with recording', patch_tag=gp, tag_source=gsrc))
    out = dict(flags=flags, near=dict(near))
    if ids:
        return out
    days = {(g.astimezone(tz) if tz else g.astimezone()).date().isoformat() for g in gl}
    out['date_only'] = [rid for rid, pd in con.execute("SELECT g.replay_id, s.played_date FROM games g JOIN sets s ON s.set_key = g.set_key "
                                                       "WHERE g.patch_source = 'played_date'") if pd in days]
    out['untagged'] = [r[0] for r in con.execute('SELECT replay_id FROM games WHERE patch IS NULL')]
    out['mixed'] = [r[0] for r in con.execute('SELECT set_key FROM sets WHERE patch = ?', (MIXED,))]
    ver = collections.defaultdict(collections.Counter)
    for p, bv, n in con.execute('SELECT patch, battle_version, COUNT(*) FROM games WHERE battle_version IS NOT NULL GROUP BY 1, 2'):
        ver[p][bv] += n
    out['versions'] = {p: dict(c) for p, c in ver.items()}
    split = collections.defaultdict(dict)
    for p, c in ver.items():
        for bv, n in c.items():
            split[bv][p] = n
    out['version_split'] = {bv: d for bv, d in split.items() if len(d) > 1}
    stale = collections.Counter()
    if lv:
        newest = lv[-1][0]
        for lst, up in con.execute("SELECT list, uploaded_at FROM capture_queue WHERE status = 'wanted'"):
            d = parse(up, tz)
            if d and d < newest:
                stale[lst] += 1
    out['stale_wanted'] = dict(stale)
    return out


def format_check(res, limit=30):
    """Text for cli.py patches check / inbox import."""
    L = []
    fl = res['flags']
    L.append(f"{len(fl)} capture flags" + (f" ({sum(f['near'] for f in fl)} within the go-live window)" if fl else ''))
    for f in fl[:limit]:
        L.append(f"  {f['replay_id']}  {f['kind']}: uploaded {f['uploaded_at'] or '-'} ({f['patch_up'] or '-'}), "
                 f"recorded {f['recorded_at'] or '-'} ({f['patch_rec'] or '-'})"
                 + (f"; tagged {f['patch_tag']} from {f['tag_source']}" if f.get('patch_tag') else '') + (' [near a go-live]' if f['near'] else ''))
    if len(fl) > limit:
        L.append(f'  ... {len(fl) - limit} more (--json for all)')
    if res.get('near'):
        L.append('captures within the go-live window: ' + ', '.join(f'{v} {n}' for v, n in sorted(res['near'].items(), key=lambda x: str(x[0]))))
    if 'untagged' in res:
        L.append(f"untagged games (no time at all): {len(res['untagged'])}" + (f" ({', '.join(res['untagged'][:10])})" if res['untagged'] else ''))
        L.append(f"games tagged from a played date on a go-live day: {len(res['date_only'])}" + (f" ({', '.join(res['date_only'][:10])})" if res['date_only'] else ''))
        L.append(f"sets with games on different patches: {len(res['mixed'])}" + (f" ({', '.join(res['mixed'][:10])})" if res['mixed'] else ''))
        L.append('Buckler battle_version by patch: ' + ('; '.join(f"{p}: " + ', '.join(f'{bv} x{n}' for bv, n in sorted(c.items()))
                                                             for p, c in sorted(res['versions'].items(), key=lambda x: str(x[0]))) or 'none stored'))
        if res['version_split']:
            L.append('battle_versions seen on more than one patch: ' + '; '.join(f"{bv}: " + ', '.join(f'{p} x{n}' for p, n in d.items())
                                                                              for bv, d in res['version_split'].items()))
        if res['stale_wanted']:
            L.append("wanted replays from before the newest go-live (they won't play on the new patch): "
                     + ', '.join(f'{k} {n}' for k, n in sorted(res['stale_wanted'].items(), key=lambda x: -x[1])))
        else:
            L.append('wanted replays from before the newest go-live: none')
    return '\n'.join(L)
