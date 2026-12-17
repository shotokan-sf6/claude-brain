"""The review layer as plain files (2026-12-10): everything in sf6.db that can't be rebuilt from captures.

  export_review(db, out)             write every set's hand-written data + the review tables
  export_set(con, set_key, out)      one set (the ingest pipeline calls this after each ingest)
  restore_review(db, src)            put it back into a rebuilt database (missing rows only, unless replace=True)

history\\review-export\\
  sets\\<YYYY-MM>\\<set_key>.json   {"set": hand-set fields, "review_docs": {dataset: rows}, "predictions": [rows]}
  player_flags.json, matchup_notes.json, player_archetype_override.json   (players by CFN ID, so they survive a rebuild)
  export.json                      when and what was exported

Players are written by CFN ID (plus name) because player_id is only a row number. Like sf6.db, this folder stays out of
the repos.
"""
import datetime, json, os, sqlite3

SET_FIELDS = ('played_date', 'ranked', 'format', 'review', 'note', 'excluded', 'reviewed_at')
PLAYER_TABLES = {'player_flags': ('player_id',), 'player_archetype_override': ('player_id',), 'matchup_notes': ('opp_player_id',)}


def default_out(db):
    return os.path.join(os.path.dirname(os.path.abspath(db)), 'review-export')


def _rows(con, sql, args=()):
    cur = con.execute(sql, args)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def _cfn_map(con):
    return {pid: (cfn, name) for pid, cfn, name in con.execute('select player_id, cfn_id, name from players')}


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(tmp, path)


def export_set(con, set_key, out):
    s = _rows(con, f"select {', '.join(SET_FIELDS)} from sets where set_key=?", (set_key,))
    dr = _rows(con, 'select dataset, rows, updated from review_docs where set_key=? order by dataset', (set_key,))
    docs = {r['dataset']: json.loads(r['rows']) for r in dr}
    preds = _rows(con, 'select replay_ids, set_key, written_at, stored_at, manifest, body, grade, graded_at from predictions where set_key=? order by replay_ids', (set_key,))
    for p in preds:
        for k in ('manifest', 'body', 'grade'):
            if p.get(k):
                try:
                    p[k] = json.loads(p[k])
                except ValueError:
                    pass
    if not (s or docs or preds):
        return None
    month = ((s[0]['played_date'] if s else None) or 'undated')[:7]
    ids = set_key.split('_')   # long keys (22 games) pass the Windows path limit: name by first replay + game count
    path = os.path.join(out, 'sets', month, f'{ids[0]}_{len(ids)}g.json')
    _write(path, {'set_key': set_key, 'set': s[0] if s else None, 'review_docs': docs,
                  'review_docs_updated': {r['dataset']: r['updated'] for r in dr}, 'predictions': preds})
    return path


def export_review(db, out=None):
    out = out or default_out(db)
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    keys = sorted({r[0] for r in con.execute('select set_key from sets union select set_key from review_docs '
                                             'union select set_key from predictions where set_key is not null')})
    n = sum(1 for k in keys if export_set(con, k, out))
    orphans = _rows(con, 'select replay_ids, written_at, stored_at, manifest, body from predictions where set_key is null order by replay_ids')
    _write(os.path.join(out, 'predictions_unlinked.json'), orphans)   # predictions stored but not yet ingested
    cfn = _cfn_map(con); counts = {}
    for t, pcols in PLAYER_TABLES.items():
        try:
            rows = _rows(con, f'select * from {t}')
        except sqlite3.OperationalError:
            continue
        for r in rows:
            for c in pcols:
                if r.get(c) is not None:
                    r[c.replace('player_id', 'cfn_id')], r[c.replace('player_id', 'player_name')] = cfn.get(r.pop(c), (None, None))
        _write(os.path.join(out, f'{t}.json'), rows); counts[t] = len(rows)
    con.close()
    _write(os.path.join(out, 'export.json'), {'exported_at': datetime.datetime.now().isoformat(timespec='seconds'), 'db': os.path.basename(db),
                                               'sets': n, 'unlinked_predictions': len(orphans), **counts})
    return out, n


def restore_review(db, src, replace=False):
    """Load an export back into sf6.db: review_docs, predictions and set fields for sets that exist, and the player tables
    (by CFN ID). Missing rows only unless replace=True. Back up the database first (store.backup).
    T-86 (the T-72 audit's F15): opened with store.connect, so it writes under the sf6.db writer lock (refused while
    another writer holds it) on an up-to-date schema."""
    import glob
    from . import connect
    con = connect(db)
    con.execute('PRAGMA foreign_keys = OFF')   # as before (plain sqlite3): rows load in file order, not dependency order
    pid = {str(c): p for p, c in con.execute('select player_id, cfn_id from players')}
    have = {r[0] for r in con.execute('select set_key from sets')}
    verb = 'INSERT OR REPLACE' if replace else 'INSERT OR IGNORE'
    n = dict(sets=0, docs=0, predictions=0)
    j = lambda v: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v
    now = datetime.datetime.now().isoformat(timespec='seconds')
    f = os.path.join(src, 'predictions_unlinked.json')
    for p in (json.load(open(f, encoding='utf-8')) if os.path.exists(f) else []):
        n['predictions'] += con.execute(f'{verb} INTO predictions (replay_ids, written_at, stored_at, manifest, body) VALUES (?,?,?,?,?)',
                                        (p['replay_ids'], p['written_at'], p['stored_at'], j(p.get('manifest')), j(p['body']))).rowcount
    for f in glob.glob(os.path.join(src, 'sets', '*', '*.json')):
        d = json.load(open(f, encoding='utf-8')); k = d['set_key']; upd = d.get('review_docs_updated') or {}
        for ds, rows in d.get('review_docs', {}).items():
            n['docs'] += con.execute(f'{verb} INTO review_docs (set_key, dataset, rows, updated) VALUES (?,?,?,?)',
                                     (k, ds, json.dumps(rows, ensure_ascii=False), upd.get(ds) or now)).rowcount
        for p in d.get('predictions', []):
            n['predictions'] += con.execute(f'{verb} INTO predictions (replay_ids, set_key, written_at, stored_at, manifest, body, grade, graded_at) VALUES (?,?,?,?,?,?,?,?)',
                                            (p['replay_ids'], p.get('set_key'), p['written_at'], p['stored_at'], j(p.get('manifest')), j(p['body']), j(p.get('grade')), p.get('graded_at'))).rowcount
        if d.get('set') and k in have:
            s = d['set']
            n['sets'] += con.execute('UPDATE sets SET review=coalesce(?, review), note=coalesce(?, note), excluded=coalesce(?, excluded), '
                                     'reviewed_at=coalesce(?, reviewed_at) WHERE set_key=?', (s.get('review'), s.get('note'), s.get('excluded'), s.get('reviewed_at'), k)).rowcount
    for t, pcols in PLAYER_TABLES.items():
        f = os.path.join(src, f'{t}.json')
        if not os.path.exists(f):
            continue
        for r in json.load(open(f, encoding='utf-8')):
            for c in pcols:
                cc = c.replace('player_id', 'cfn_id'); r.pop(c.replace('player_id', 'player_name'), None)
                if cc in r:
                    r[c] = pid.get(str(r.pop(cc)))
            if any(r.get(c) is None for c in pcols if c == 'player_id'):
                continue   # player not in this database yet
            cols = list(r)
            con.execute(f'{verb} INTO {t} ({", ".join(cols)}) VALUES ({", ".join("?" * len(cols))})', [r[c] for c in cols])
    con.commit(); con.close()
    return n
