"""SHOTOKAN command line: one entry point for the pipeline (2026-12-10).

  py tools\\cli.py <command> ...        (or, from tools\\:  py -m shotokan <command> ...)

Capture intake
  inbox import <zip|folder>               captures (+ sidecars) from another PC -> replays\\ + captures table
  bundle export --out DIR [--since DATE] [--ids A,B] [--videos]     on the capture PC: zip captures + sidecars
  captures backfill                       captures-table rows for captures recorded before sidecars
  captures order ID [ID ...]              played order (Buckler time, else recording time)
  wanted add IDS_FILE [--priority N]      queue an IDs file for capture (the capture queue: replays still to record)
  wanted status                           what's waiting, by list (syncs first: recorded / failed / expired)
  wanted next N [--list NAME] [--out F]   the next N wanted IDs -> an IDs file for batch_record.py --file
  wanted sync | wanted drop LIST|ID ...   refresh statuses from replays\\ + batch_record.log | stop wanting a list or IDs

One set (in this order; see docs\\ARCHITECTURE.md "Review a set")
  review folder DATE KIND OPPONENT        create reviews\\<YYYY-MM>\\<date>_<kind>_<opponent> and print it
  review manifest DIR FIRST_ID            blind manifest from the first game played only
  review predict DIR PREDICTION.json      write prediction.json + store it (refused once the games are ingested)
  review analyze DIR FOCUS FORMAT ID ...  analyzer -> DIR\\review (IDs in played order)
  review meta DIR --ids A,B --focus NAME --date D --format F --mr N [--ranked] [--times T1,T2] [--review Quick|Full]
              [--happened TEXT] [--lessons TEXT] [--source TEXT] [--note TEXT]
  review ingest DIR                       ingest DIR\\review + DIR\\meta.json (every derived step)
  review digest DIR                       quick read of the analyzer output for writing the review
  review full DIR SPEC.json               hand-written Full review (story, turns, habits, arch, plan, fixes, training)

Batches
  queue plan OUT (--ids-file F | --ids A,B | --zip Z | --since DATE) [--focus CFN|NAME | --focus-char CHAR] [--before "YYYY-MM-DD HH:MM"]
  queue run SETS.json [FIRST [LAST]]      Quick-review each set in order

Database and outputs
  db delete-set SET_KEY                   remove a set from every table (backup first; its prediction kept, unlinked)
  db restore-backup FILE                  put a backup (.gz or plain) back as sf6.db (backs up the current one first)
  db prune-backups [--apply]              backup retention: all from the last 3 days, last per day for 7 more, then last per week (dry run without --apply)
  db check | db migrate | db backup LABEL | db sql "SELECT ..."
  db export-review [OUT]                  hand-written data -> history\\review-export (ingest does this per set)
  db restore-review SRC [--replace]       load an export back into sf6.db (missing rows only by default)
  report build SPEC.json                  modular report -> reports\\<out>.html (template + data sections + your text)
  report rebuild [NAME...]                rebuild reports from reports\\specs\\*.json (after a data fix; all, or names containing NAME)
  report sections                         list the data sections and formats (templates) a spec can use
  findings recount [--out FILE] [--min-sets 5]  winners vs losers, spectra, higher MR, notables vs others, per notable (publish stage 1b)
  report evidence CFN CHAR [--from D --to D --ranked --vs C ...]  coaching evidence (neutral distances, oki, hardest matchups, matchups vs higher MR) as text
  recount bands [args...]                 MR-band gaps (mr_band_gaps.py)
  skills check | export [--dry]           shared skills vs the tools / claude-brain repo copies (anonymized)
  code changed | sync [FILES] | check    tool code vs the repo copies: list, write anonymized copies, scan for private strings
  docs                                    regenerate docs\\metrics.md and docs\\data-model.md from the registry
  publish [args...]                       the web repo's publish.py (dry run unless --upload / --target given)
"""
import argparse, json, os, subprocess, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def _ids(v):
    return [x.strip().upper() for x in (v or '').replace(' ', ',').split(',') if x.strip()]


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ('-h', '--help', 'help'):
        print(__doc__); return
    cmd, sub, rest = argv[0], (argv[1] if len(argv) > 1 else None), argv[2:]
    import paths
    from shotokan import store

    if cmd == 'db':
        if sub == 'check':
            con = store.connect(readonly=True); d = store.check(con); print(json.dumps(d, indent=1) if d else 'in step')
        elif sub == 'migrate':
            con = store.connect(); print(f'user_version {con.execute("PRAGMA user_version").fetchone()[0]}'); print(store.check(con) or 'in step')
        elif sub == 'delete-set':
            con = store.connect(); print(json.dumps(store.delete_set(con, rest[0], store.default_db()))); con.close()
        elif sub == 'restore-backup':
            print('safety backup:', store.restore_backup(store.default_db(), rest[0]), '; restored', rest[0])
        elif sub == 'prune-backups':
            keep, drop = store.prune_backups(store.default_db(), apply='--apply' in rest)
            gb = lambda fs: sum(os.path.getsize(f) for f in fs if os.path.exists(f)) / 1e9
            print(f"keep {len(keep)} backups ({gb(keep):.1f} GB); {'deleted' if '--apply' in rest else 'would delete'} {len(drop)}" + ('' if '--apply' in rest else f' ({gb(drop):.1f} GB); --apply to delete'))
        elif sub == 'backup':
            print(store.backup(store.default_db(), rest[0] if rest else 'manual'))
        elif sub == 'export-review':
            from shotokan.store import export as E
            out, n = E.export_review(store.default_db(), rest[0] if rest else None); print(f'{n} sets -> {out}')
        elif sub == 'restore-review':
            from shotokan.store import export as E
            db = store.default_db(); print('backup', store.backup(db, 'restore-review'))
            print(E.restore_review(db, rest[0], replace='--replace' in rest))
        elif sub == 'sql':
            con = store.connect(readonly=True); cur = con.execute(rest[0]); print(' | '.join(d[0] for d in cur.description))
            for r in cur.fetchall(): print(' | '.join('' if v is None else str(v) for v in r))
        else:
            sys.exit('db check | migrate | backup LABEL | sql "..."')
        return

    if cmd in ('inbox', 'bundle', 'captures'):
        from shotokan.intake import captures as K
        if cmd == 'inbox' and sub == 'import':
            K.inbox_import(rest[0])
        elif cmd == 'bundle' and sub == 'export':
            ap = argparse.ArgumentParser(prog='bundle export'); ap.add_argument('--out', required=True); ap.add_argument('--since')
            ap.add_argument('--ids'); ap.add_argument('--videos', action='store_true'); a = ap.parse_args(rest)
            K.bundle_export(a.out, ids=_ids(a.ids) or None, since=a.since, videos=a.videos)
        elif cmd == 'captures' and sub == 'backfill':
            print(f'{K.backfill()} captures registered')
        elif cmd == 'captures' and sub == 'order':
            print(' '.join(K.played_order(_ids(','.join(rest)))))
        else:
            sys.exit(__doc__)
        return

    if cmd == 'review':
        from shotokan.review import folder as FD
        if sub == 'folder':
            print(FD.folder(*rest[:3]))
        elif sub == 'manifest':
            print(json.dumps(FD.manifest(rest[0], rest[1].upper()), indent=1, ensure_ascii=False))
        elif sub == 'predict':
            print('stored prediction', FD.predict(rest[0], json.load(open(rest[1], encoding='utf-8'))))
        elif sub == 'analyze':
            print(FD.analyze(rest[0], rest[1], rest[2], [x.upper() for x in rest[3:]]))
        elif sub == 'meta':
            ap = argparse.ArgumentParser(prog='review meta'); ap.add_argument('dir'); ap.add_argument('--ids', required=True)
            ap.add_argument('--focus', default=paths.PLAYER); ap.add_argument('--date', required=True); ap.add_argument('--format', required=True)
            ap.add_argument('--mr', type=int, default=0); ap.add_argument('--ranked', action='store_true'); ap.add_argument('--times', default='')
            ap.add_argument('--review', default='Quick'); ap.add_argument('--happened', default=''); ap.add_argument('--lessons', default='')
            ap.add_argument('--source', default=''); ap.add_argument('--note', default=''); a = ap.parse_args(rest)
            times = [t.strip() for t in a.times.split(',') if t.strip()]
            m = FD.write_meta(a.dir, _ids(a.ids), times, a.focus, a.date, a.ranked, a.format, a.mr, a.review, a.source, a.happened, a.lessons, a.note)
            print(m['review_docs']['prediction'][0]['verdict'], '|', m['review_docs']['prediction'][0]['actual'])
        elif sub == 'ingest':
            print(FD.ingest(rest[0]))
        elif sub == 'digest':
            print(FD.digest(rest[0]))
        elif sub == 'full':
            sp = json.load(open(rest[1], encoding='utf-8'))
            print(FD.full_review(rest[0], sp['story'], {int(k): v for k, v in (sp.get('turns') or {}).items()}, sp['habits'], sp['arch'],
                                 sp['plan'], sp['fixes'], sp['training'], sp.get('findings')))
        else:
            sys.exit(__doc__)
        return

    if cmd == 'skills':
        from shotokan import skills as SK
        if sub == 'check':
            sys.exit(1 if SK.check() else 0)
        elif sub == 'export':
            SK.export(dry='--dry' in rest)
        else:
            sys.exit('skills check | export [--dry]')
        return

    if cmd == 'code':   # tool code to the tools / claude-brain repo copies, anonymized (2026-12-12)
        from shotokan import codesync as CS
        if sub == 'changed':
            print(chr(10).join(CS.changed()) or 'code copies in step')
        elif sub == 'sync':
            CS.sync([r for r in rest if not r.startswith('-')] or None)
        elif sub == 'check':
            sys.exit(1 if CS.check() else 0)
        else:
            sys.exit('code changed | sync [FILES...] | check')
        return

    if cmd == 'wanted':
        from shotokan.intake import wanted as W
        if sub == 'add':
            ap = argparse.ArgumentParser(prog='wanted add'); ap.add_argument('files', nargs='+'); ap.add_argument('--priority', type=int, default=5)
            a = ap.parse_args(rest)
            for f in a.files:
                W.add(f, a.priority)
        elif sub == 'status':
            W.status()
        elif sub == 'next':
            ap = argparse.ArgumentParser(prog='wanted next'); ap.add_argument('n', type=int); ap.add_argument('--list'); ap.add_argument('--out')
            a = ap.parse_args(rest); W.next_ids(a.n, a.out, a.list)
        elif sub == 'sync':
            print(dict(W.sync()) or 'no changes')
        elif sub == 'drop':
            W.drop(rest)
        else:
            sys.exit(__doc__)
        return

    if cmd == 'queue':
        from shotokan.review import queue as Q
        if sub == 'plan':
            ap = argparse.ArgumentParser(prog='queue plan'); ap.add_argument('out'); ap.add_argument('--ids-file'); ap.add_argument('--ids')
            ap.add_argument('--focus-char')   # 2026-12-14: focus = whoever plays this character (a batch of many players)
            ap.add_argument('--zip'); ap.add_argument('--since'); ap.add_argument('--focus'); ap.add_argument('--before'); a = ap.parse_args(rest)
            ids = _ids(a.ids)
            if a.ids_file:
                ids += [l.split('#')[0].strip().upper() for l in open(a.ids_file, encoding='utf-8-sig') if l.split('#')[0].strip()]
            if a.zip:
                import zipfile
                # captures only: not the sidecars or a transfer bundle's own bundle.json (2026-12-14)
                ents = [e for e in zipfile.ZipFile(a.zip).infolist() if e.filename.endswith(('.json', '.json.gz'))
                        and not e.filename.endswith('.meta.json') and os.path.basename(e.filename) != 'bundle.json']
                # newest entry first = played order for batch-recorded zips (the recorder plays newest first); sidecar or
                # Buckler times, where every game has one, override it in plan()
                ids += [os.path.basename(e.filename).split('.')[0] for e in sorted(ents, key=lambda e: e.date_time, reverse=True)]
            if a.since:
                import datetime, glob
                for p in glob.glob(os.path.join(paths.REPLAYS, '*.json')) + glob.glob(os.path.join(paths.REPLAYS, '*.json.gz')):
                    if not p.endswith('.meta.json') and datetime.datetime.fromtimestamp(os.path.getmtime(p)).date().isoformat() >= a.since:
                        ids.append(os.path.basename(p).split('.')[0])
            Q.plan(list(dict.fromkeys(ids)), a.out, focus=a.focus, before=a.before, focus_char=a.focus_char)
        elif sub == 'run':
            Q.run(rest[0], int(rest[1]) if len(rest) > 1 else 1, int(rest[2]) if len(rest) > 2 else None)
        else:
            sys.exit(__doc__)
        return

    if cmd == 'report':
        from shotokan import reports
        if sub == 'build':
            for sp in rest:
                print('wrote %s (%d bytes)' % reports.build(sp))
        elif sub == 'rebuild':
            import glob
            for sp in sorted(glob.glob(os.path.join(paths.HOME, 'reports', 'specs', '*.json'))):
                if not rest or any(r in sp for r in rest): print('wrote %s (%d bytes)' % reports.build(sp, keep_spec=False))
        elif sub == 'evidence':   # coaching evidence for the mr-band format: report evidence CFN CHAR [--from D] [--to D] [--ranked] [--vs C ...]
            ap = argparse.ArgumentParser(prog='cli.py report evidence')
            ap.add_argument('player'); ap.add_argument('char'); ap.add_argument('--from', dest='date_from'); ap.add_argument('--to', dest='date_to')
            ap.add_argument('--ranked', action='store_true', default=None); ap.add_argument('--vs', nargs='*', default=[])
            ap.add_argument('--only', help='comma list of sections (default neutral,oki,hardest_matchups)')
            a = ap.parse_args(rest)
            print(reports.evidence(a.player, a.char, a.date_from, a.date_to, a.ranked, a.vs, tuple(a.only.split(',')) if a.only else ('neutral', 'oki', 'hardest_matchups')))
        elif sub == 'sections':
            from shotokan.reports import sections as SC
            for k, f in SC.SECTIONS.items(): print(k)
            print('templates:', ', '.join(reports.TEMPLATES))
        else:
            sys.exit(__doc__)
        return
    if cmd == 'recount' and sub == 'bands':
        sys.exit(subprocess.call([sys.executable, os.path.join(TOOLS, 'mr_band_gaps.py'), paths.DB] + rest))
    if cmd == 'docs':
        from shotokan import docs
        for p in docs.write(): print('wrote', p)
        return
    if cmd == 'findings':   # 2026-12-13: replaces the work\ meta scripts the publish skill ran
        from shotokan import store, findings
        ap = argparse.ArgumentParser(prog='cli.py findings recount'); ap.add_argument('--out'); ap.add_argument('--min-sets', type=int, default=5)
        a = ap.parse_args(rest)
        con = store.connect(readonly=True); txt = findings.recount(con, a.min_sets); con.close()
        if a.out: open(a.out, 'w', encoding='utf-8').write(txt); print('wrote', a.out)
        else: print(txt)
        return
    if cmd == 'publish':
        web = os.environ.get('SHOTOKAN_WEB') or os.path.join(paths.HOME, 'Docker', 'SF6-SHOTOKAN-WEB')
        a = ([sub] if sub else []) + rest
        if not any(x in a for x in ('--upload', '--target', '--dry-run')):
            a.append('--dry-run')
        if '--config' not in a:
            a += ['--config', os.path.join(web, 'publish', 'publish.json')]
        if '--source' not in a and '--upload' not in a:
            a += ['--source', paths.DB]
            from shotokan import store; con = store.connect(paths.DB); ch = store.ensure(con, paths.DB); con.close()   # metric_defs current before the snapshot copies it
            if ch: print('store:', '; '.join(ch))
            k, d = store.prune_backups(paths.DB, apply=True)   # retention (2026-12-14)
            if d: print(f'backups: deleted {len(d)} outside the retention rule, {len(k)} kept')
        sys.exit(subprocess.call([sys.executable, os.path.join(web, 'publish', 'publish.py')] + a, env=dict(os.environ, PYTHONUTF8='1')))
    sys.exit(__doc__)


if __name__ == '__main__':
    main()
