r"""`py tools\cli.py ticket ...` (2026-12-16): the ticket tracker's command line. See shotokan\cli.py's help for usage.

Every command goes through client.open_backend(): the ticket app's API while it serves this tickets.db, the file when
it doesn't. Who did it (the event log's `who`): --by NAME, else SHOTOKAN_TICKET_BY, else SHOTOKAN_SESSION, else "cli".
"""
import argparse, datetime, json, os, sys

from . import client as CL, store as S

USAGE = r"""ticket commands (py tools\cli.py ticket ...):
  add --title T --kind K [--body TEXT | --body-file F] [--options-json JSON|@FILE] [--owner O] [--source S]
      [--key DEDUPE] [--tags a,b] [--priority high|normal|low]
  list [--status S,S|all] [--kind K] [--owner O] [--tag T] [--q TEXT] [--json]   (default status: open,deferred)
  show N [--json]
  approve N [--option KEY] [--note TEXT] | reject N [--note] | defer N [--note] | start N [--note] | done N [--note]
  reopen N [--note] | note N TEXT
  decided [--since 24h|7d|ISO] [--json]   decided since then; without --since, the approved ones not started yet
  import todo [--dry] [--todo FILE] [--concepts FILE]   TODO-sean.md + concept-ideas.md -> tickets (dedupe keys)
  backup [LABEL] | where
  any command: --db PATH (default history\tickets.db) · --direct (open the file, not the app; refused while the app
               serves that file) · --by NAME (who, for the event log; default SHOTOKAN_TICKET_BY / SHOTOKAN_SESSION / cli)
  While the ticket app (http://127.0.0.1:8200) serves the file, every command goes through its API (one writer).
kinds: """ + ', '.join(S.KINDS) + '; owners: ' + ', '.join(S.OWNERS) + '; statuses: ' + ', '.join(S.STATUSES)


def _local(ts):
    if not ts: return ''
    t = datetime.datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone()
    return t.strftime('%Y-%m-%d %H:%M')


def _age(ts):
    if not ts: return ''
    d = datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(ts.replace('Z', '+00:00'))
    s = int(d.total_seconds())
    return f'{s // 86400}d' if s >= 86400 else f'{s // 3600}h' if s >= 3600 else f'{max(s // 60, 0)}m'


def _table(rows):
    if not rows:
        return '(no tickets)'
    out = [f"{'#':<6} {'status':<11} {'kind':<15} {'owner':<8} {'pri':<6} {'age':>4}  title"]
    for t in rows:
        out.append(f"{t['tid']:<6} {t['status']:<11} {t['kind']:<15} {t['owner']:<8} {t['priority_name']:<6} {_age(t['created_at']):>4}  {t['title']}")
    return '\n'.join(out)


def _show(t):
    out = [f"{t['tid']}  {t['title']}",
           f"  status {t['status']} · kind {t['kind']} · owner {t['owner']} · priority {t['priority_name']}"
           + (f" · tags {', '.join(t['tags'])}" if t['tags'] else ''),
           f"  created {_local(t['created_at'])} · updated {_local(t['updated_at'])}"
           + (f" · decided {_local(t['decided_at'])}" if t.get('decided_at') else '')]
    if t.get('source'): out.append(f"  source {t['source']}")
    if t.get('dedupe_key'): out.append(f"  key {t['dedupe_key']}")
    if t.get('decided_at'):
        out.append(f"  decision: {t['status']}" + (f" option {t['decision_option']}" if t.get('decision_option') else '')
                   + (f" ({t['decision_note']})" if t.get('decision_note') else ''))
    out += ['', t.get('body') or '(no body)']
    if t['options']:
        out += ['', 'Options:']
        for o in t['options']:
            out.append(f"  [{o['key']}] {o['label']}" + ('  (recommended)' if o['recommended'] else ''))
            if o.get('detail'): out.append(f"      {o['detail']}")
    if t.get('events'):
        out += ['', 'Log:']
        for e in t['events']:
            ch = (f"{e['from_status']} -> {e['to_status']}" if e['from_status'] else f"-> {e['to_status']}")                 if e['from_status'] != e['to_status'] and e['to_status'] else ''
            out.append(f"  {_local(e['at'])}  {e['who']:<16} {e['action']:<8} {ch}"
                       + (f" option {e['option']}" if e.get('option') else '') + (f"  {e['note']}" if e.get('note') else ''))
    return '\n'.join(out)


def _read_arg(v):
    """@FILE -> the file's text."""
    if v and v.startswith('@'):
        return open(v[1:], encoding='utf-8').read()
    return v


def main(argv):
    if not argv or argv[0] in ('-h', '--help', 'help'):
        print(USAGE); return 0
    p = argparse.ArgumentParser(prog='cli.py ticket', add_help=False)
    p.add_argument('cmd'); p.add_argument('args', nargs='*')
    p.add_argument('--db'); p.add_argument('--direct', action='store_true'); p.add_argument('--by')
    p.add_argument('--title'); p.add_argument('--kind'); p.add_argument('--body'); p.add_argument('--body-file')
    p.add_argument('--options-json'); p.add_argument('--owner'); p.add_argument('--source'); p.add_argument('--key')
    p.add_argument('--tags'); p.add_argument('--priority'); p.add_argument('--status'); p.add_argument('--tag')
    p.add_argument('--q'); p.add_argument('--json', action='store_true'); p.add_argument('--option'); p.add_argument('--note')
    p.add_argument('--since'); p.add_argument('--dry', action='store_true'); p.add_argument('--todo'); p.add_argument('--concepts')
    a = p.parse_args(argv)
    who = a.by or os.environ.get('SHOTOKAN_TICKET_BY') or os.environ.get('SHOTOKAN_SESSION') or 'cli'
    try:
        return _run(a, who)
    except S.TicketError as e:
        print(f'ticket: {e}', file=sys.stderr); return 2


def _need_n(a):
    if not a.args:
        raise S.TicketError(f'{a.cmd} needs a ticket number (12 or T-12)')
    return S.parse_tid(a.args[0])


def _run(a, who):
    cmd = a.cmd
    if cmd == 'import':
        return _import(a, who)
    be = CL.open_backend(a.db, direct=a.direct)
    out = lambda obj, text: print(json.dumps(obj, indent=1, ensure_ascii=False) if a.json else text)
    if cmd == 'where':
        print(be.where()); return 0
    if cmd == 'add':
        body = open(a.body_file, encoding='utf-8').read() if a.body_file else (a.body or '')
        t, created = be.add(title=a.title, kind=a.kind, body=body, options=_read_arg(a.options_json), owner=a.owner or 'shog',
                            source=a.source, key=a.key, tags=a.tags, priority=a.priority, who=who)
        out(dict(ticket=t, created=created), f"{'added' if created else 'exists (same key)'} {t['tid']}: {t['title']}  [{be.where()}]")
        return 0
    if cmd == 'list':
        rows = be.listing(status=a.status, kind=a.kind, owner=a.owner, tag=a.tag, q=a.q or (' '.join(a.args) or None))
        out(rows, _table(rows)); return 0
    if cmd == 'show':
        t = be.get(_need_n(a)); out(t, _show(t)); return 0
    if cmd in S.ACTIONS:
        t = be.act(_need_n(a), cmd, option=a.option, note=a.note, who=who)
        out(t, f"{t['tid']} {t['status']}" + (f" (option {t['decision_option']})" if cmd == 'approve' and t.get('decision_option') else '')
            + f": {t['title']}"); return 0
    if cmd == 'note':
        n = _need_n(a); text = a.note or ' '.join(a.args[1:])
        t = be.note(n, text, who=who); out(t, f"{t['tid']}: note added"); return 0
    if cmd == 'decided':
        rows = be.decided(a.since)
        if a.json:
            out(rows, '')
        else:
            if not rows: print('(nothing decided)' if a.since else '(no approved tickets waiting)')
            for t in rows:
                print(f"{t['tid']:<6} {t['status']:<9} {_local(t['decided_at'])}"
                      + (f"  option {t['decision_option']}" if t.get('decision_option') else '') + f"  {t['title']}"
                      + (f"\n         note: {t['decision_note']}" if t.get('decision_note') else ''))
        return 0
    if cmd == 'backup':
        path = be.backup(a.args[0] if a.args else 'manual'); print(f'backup: {path}' if path else 'nothing to back up yet'); return 0
    raise S.TicketError(f'unknown ticket command {cmd!r}\n{USAGE}')


def _import(a, who):
    if (a.args[:1] or [None])[0] != 'todo':
        raise S.TicketError('usage: ticket import todo [--dry] [--todo FILE] [--concepts FILE]')
    import paths
    from . import importer as IM
    todo = a.todo or os.path.join(paths.HOME, 'TODO-sean.md')
    concepts = a.concepts or os.path.join(paths.HOME, 'work', 'proposals', 'concept-ideas.md')
    found, problems, stats = IM.collect(todo, concepts)
    by = {}
    for t in found:
        by.setdefault((t['tags'][0], t['kind'], t['owner']), []).append(t)
    print(f"import todo{' (dry run: nothing written)' if a.dry else ''}")
    for f, st in stats.items():
        print(f"  {f}: " + ', '.join(f'{k} {v}' for k, v in st.items()))
    for (src, kind, owner), ts in sorted(by.items()):
        print(f'  {src}: {len(ts)} {kind} for {owner}')
    if a.dry:
        print('\nwould add (or find by key):')
        for t in found:
            print(f"  [{t['kind']:<10} {t['owner']:<5}] {t['title'][:95]}\n      key {t['key']}  source {t['source'][:70]}")
    else:
        be = CL.open_backend(a.db, direct=a.direct)
        b = be.backup('import')
        if b: print(f'  backup: {b}')
        new = 0
        for t in found:
            tk, created = be.add(title=t['title'], kind=t['kind'], body=t['body'], owner=t['owner'], source=t['source'],
                                 key=t['key'], tags=t['tags'], who=who)
            new += created
            if created: print(f"  added {tk['tid']}: {tk['title'][:90]}")
        print(f'  {new} added, {len(found) - new} already there  [{be.where()}]')
    if problems:
        print(f'\nnot imported / to check ({len(problems)}):')
        for x in problems: print('  ' + x)
    return 0
