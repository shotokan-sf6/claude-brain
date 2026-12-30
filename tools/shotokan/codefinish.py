r"""After-landing steps as data: work\<ticket>\after.json and `code finish T-NN` (T-138 A5, shog 2026-12-18).

Until T-138 each ticket's after-landing steps were prose (work\<ticket>\after.md), run by hand in order, with the sf6.db
lock taken and released around the right ones. after.json is the same list as data; after.md stays for the prose (the
ARCHITECTURE.md text, why a step is needed, runtimes). `code finish` is optional: the steps can still be run by hand.

  {"ticket": "T-105",
   "lock": "long",                  long (default): wait behind a running batch, one backup for the window;
                                    short: a 10-minute short hold, no full backup (T-150 rules); for one quick write
   "hours": 2,                      optional: the session lock's expiry for a long window (default 6)
   "wait_minutes": 60,              optional: give up waiting for the lock after this long (default: wait)
   "steps": [
     {"run": "py tools\\cli.py db migrate", "lock": true, "why": "migration 0029 (reports only)"},
     {"run": "py tools\\combo_library.py history\\sf6.db --all", "why": "reads sf6.db read-only, writes combos\\"},
     {"manual": "ARCHITECTURE.md: apply the text in after.md"}]}

  run      one command, `py tools\<script>.py ...` or `py tools\cli.py ...`, run from the coaching folder without a shell;
           `py` is this Python. Refused: code land / approve / ship / finish, db lock, db restore*, db prune-backups
           --apply and publish (the
           coordinator's), and anything not under tools\.
  lock     true: the step writes sf6.db and runs inside the finish window: a session lock `finish-tNNN` taken once,
           before the first such step (waiting in the wait list like `db lock acquire LABEL --wait`, T-150), with
           SHOTOKAN_SESSION=finish-tNNN for that step; one full backup when the window opens (store.backup_recent: none
           in a short window); released after the last lock step, also on a failure. Steps between two lock steps run
           inside the window without SHOTOKAN_SESSION (a step that writes but isn't marked is refused by the lock).
           T-303 (2026-12-29): a long window's lock is renewed while a step runs (lock.renewing: at most 12 h per step), and a
           lock step gets SHOTOKAN_SESSION_YIELD too, so its clean points (store.chunk) let a waiting short job in.
  on_fail  optional text printed when that step fails (how to go on, when it isn't "fix it and run code finish again").
  manual   printed, never run: the to-do list at the end.

Publish hold (T-223): a run with lock steps writes shotokan\publishhold.py's file once it has the lock, before the backup and
the first of them, and takes it away only when every step ran. After a failure, a crash or a restart the lock is free or
can be released, but nothing is published until the run was finished or `publish hold --clear` says so.
Warnings (T-223): every output line of a step with WARNING in it is kept in finish.json and listed again at the end.

Refused unless the ticket has landed (code stages: every staged file equals tools\, or a land is recorded and nothing was
staged after it). Every step's output goes to the console and to work\<ticket>\finish.log line by line as it comes (T-303:
the steps run with PYTHONUNBUFFERED=1); work\<ticket>\finish.json
records the steps that ran OK, so a second `code finish` resumes at the first step that failed (--from N reruns from
step N, --dry shows the plan).
"""
import contextlib, datetime, functools, json, os, re, shlex, subprocess, sys, time

import paths
from . import codegate as CG
from . import codetry as CT

# (script, first argument, second argument or None, a flag that must be present or None): the coordinator's commands
FORBIDDEN = [(r'cli\.py$', r'^code$', r'^(land|approve|ship|finish)$', None), (r'cli\.py$', r'^db$', r'^lock$', None),
             (r'cli\.py$', r'^db$', r'^restore', None), (r'cli\.py$', r'^db$', r'^prune-backups$', '--apply'),
             (r'cli\.py$', r'^publish$', None, None)]


WARN_MAX = 300   # warning lines kept in finish.json


class FinishError(SystemExit):
    pass


def load(folder):
    p = os.path.join(folder, 'after.json')
    if not os.path.exists(p):
        raise FinishError(f'no {p}: write the after-landing steps there (format: shotokan\\codefinish.py), or run after.md by hand')
    try:
        a = json.load(open(p, encoding='utf-8'))
    except ValueError as e:
        raise FinishError(f'{p} is not valid JSON: {e}')
    return a


def argv(cmd):
    """A step's command as argv: `py tools\\x.py a b` -> [python, 'tools\\x.py', 'a', 'b'] (quotes kept for spaces)."""
    parts = [x[1:-1] if len(x) > 1 and x[0] == x[-1] == '"' else x for x in shlex.split(cmd, posix=False)]
    return parts


def validate(a, home=None, folder=None):
    """[problems] in an after.json (empty: fine)."""
    out = []
    if folder and a.get('ticket'):
        m = re.search(r'(\d+)', str(a['ticket']))
        if not m or int(m.group(1)) not in CT.folder_tickets(os.path.basename(folder)):
            out.append(f'"ticket" {a["ticket"]} is not the folder ({os.path.basename(folder)}) it is in')
    if a.get('lock', 'long') not in ('long', 'short'):
        out.append('"lock" is "long" or "short"')
    steps = a.get('steps')
    if not isinstance(steps, list) or not steps:
        return out + ['"steps" must be a non-empty list']
    for i, s in enumerate(steps, 1):
        if not isinstance(s, dict) or (('run' in s) == ('manual' in s)):
            out.append(f'step {i}: one of "run" or "manual"'); continue
        if 'manual' in s:
            continue
        v = argv(s['run'])
        if len(v) < 2 or v[0].lower() not in ('py', 'python', 'python.exe', 'py.exe'):
            out.append(f'step {i}: run starts with `py tools\\...`: {s["run"]}'); continue
        script = v[1].replace('/', '\\')
        if not script.lower().startswith('tools\\') or not script.lower().endswith('.py') or '..' in script:
            out.append(f'step {i}: only scripts under tools\\ run: {s["run"]}'); continue
        for f in FORBIDDEN:
            if (re.search(f[0], script, re.I) and len(v) > 2 and re.match(f[1], v[2])
                    and (f[2] is None or (len(v) > 3 and re.match(f[2], v[3]))) and (f[3] is None or f[3] in v[3:])):
                out.append(f'step {i}: `{" ".join(v[1:4])}` is the coordinator\'s, not an after-landing step')
    return out


def landed(folder, root=None, path=None):
    """(True, note) when the folder's stage has landed (or there is no stage: nothing to land)."""
    st = os.path.join(folder, 'stage')
    if not os.path.isdir(st):
        return True, 'no stage'
    at = max((t for n, t in CT.lands(path).items() if n in CT.folder_tickets(os.path.basename(folder))), default=None)
    status, note, _ = CT._classify(st, root or CG.TOOLS, at, path)
    return status == 'landed', f'{status}: {note}'


def _now():
    return datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _state(folder):
    try:
        return json.load(open(os.path.join(folder, 'finish.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def _save_state(folder, st):
    p = os.path.join(folder, 'finish.json')
    with open(p + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(st, f, indent=1)
    os.replace(p + '.tmp', p)


def finish(ticket, dry=False, start=None, folder=None, home=None, db=None, root=None, path=None, say=functools.partial(print, flush=True)):
    """`code finish T-NN [--dry] [--from N]`. Returns the exit code."""
    from .store import lock as DBL
    from . import publishhold as PH
    home = home or paths.HOME
    db = db or paths.DB
    folder = folder or CT.ticket_dir(ticket)
    a = load(folder)
    bad = validate(a, home, folder)
    if bad:
        say('after.json refused:\n  ' + '\n  '.join(bad)); return 2
    ok, note = landed(folder, root, path)
    if not ok:
        say(f'refused: {os.path.basename(folder)} has not landed ({note}); code land first'); return 1
    steps = a['steps']
    tk = re.sub(r'\D', '', a.get('ticket') or ticket or os.path.basename(folder)) or 'x'
    label = f'finish-t{tk}'
    st = _state(folder)
    done = {d['n'] for d in st.get('done', []) if d.get('run') == steps[d['n'] - 1].get('run')} if st.get('steps') == len(steps) else set()
    first = start or next((i for i in range(1, len(steps) + 1) if i not in done and 'run' in steps[i - 1]), len(steps) + 1)
    lock_steps = [i for i, s in enumerate(steps, 1) if s.get('lock') and 'run' in s and i >= first]
    short = a.get('lock') == 'short'
    say(f"finish {os.path.basename(folder)}: {len(steps)} steps, from step {first}"
        + (f"; sf6.db lock {label} ({'short hold' if short else 'long window, one backup'}) for steps {lock_steps[0]}-{lock_steps[-1]}" if lock_steps else '; no sf6.db lock'))
    for i, s in enumerate(steps, 1):
        tag = 'manual' if 'manual' in s else ('done  ' if i < first else ('lock  ' if s.get('lock') else 'run   '))
        say(f"  {i:2}. {tag} {s.get('run') or s.get('manual')}" + (f"   ({s['why']})" if s.get('why') else ''))
    if dry:
        say('dry run: nothing run'); return 0
    log = open(os.path.join(folder, 'finish.log'), 'a', encoding='utf-8', buffering=1)   # line by line (T-303)
    log.write(f'\n==== {_now()} code finish {ticket or tk} from step {first}\n')
    held = False
    env0 = {k: v for k, v in os.environ.items() if k not in (DBL.SESSION_ENV, DBL.YIELD_ENV)}
    st = dict(steps=len(steps), done=[d for d in st.get('done', []) if d['n'] < first and d['n'] in done],
              warnings=[w for w in st.get('warnings', []) if 0 < w['n'] < first])
    skipped = [i for i in range(1, first) if 'run' in steps[i - 1] and i not in done]
    if skipped:
        w = f"WARNING step {', '.join(map(str, skipped))} skipped (--from {first}) and not recorded as run here: it must have been run by hand"
        say(w); log.write(w + '\n')
        st['warnings'].append(dict(n=0, line=w[8:]))
    code = 0

    def note(m):   # from the renewing thread
        say(m); log.write(m + '\n')
        if len(st['warnings']) < WARN_MAX: st['warnings'].append(dict(n=0, line=m))
    try:
        for i in range(first, len(steps) + 1):
            s = steps[i - 1]
            if 'manual' in s:
                continue
            if lock_steps and i == lock_steps[0] and not held:
                say(f'taking the sf6.db lock {label} ...')
                DBL.acquire(label, db, kind='session', session=label, short=short, wait=True, hours=a.get('hours'),
                            timeout=a['wait_minutes'] * 60 if a.get('wait_minutes') else None, say=lambda m: say(m))
                held = True
                PH.put(label, db, ticket=f'T-{tk}', why=f'code finish T-{tk} has not finished')   # before anything is written (T-223)
                os.environ[DBL.SESSION_ENV] = label
                try:
                    from . import store
                    b = store.backup_recent(db, label) if os.path.exists(db) else None
                finally:
                    os.environ.pop(DBL.SESSION_ENV, None)
                msg = f'lock {label} held; backup: {b or ("none (short window)" if short else "none")}'
                say(msg); log.write(msg + '\n')
            env = dict(env0, PYTHONIOENCODING='utf-8', PYTHONUNBUFFERED='1')
            if s.get('lock'):
                env[DBL.SESSION_ENV] = label
                if not short: env.update(DBL.lender_env(label, db))   # its clean points let a waiting short job in (T-303)
            v = argv(s['run'])
            cmd = [sys.executable] + v[1:]
            say(f'---- step {i}: {s["run"]}')
            log.write(f'---- {_now()} step {i}: {s["run"]}' + (f' (SHOTOKAN_SESSION={label})' if s.get('lock') else '') + '\n')
            t0 = time.time()
            with DBL.renewing(label, db, say=note) if held and not short else contextlib.nullcontext():   # T-303
                p = subprocess.Popen(cmd, cwd=home, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     encoding='utf-8', errors='replace')
                for line in p.stdout:
                    say(line.rstrip('\n')); log.write(line)
                    if 'WARNING' in line and len(st['warnings']) < WARN_MAX: st['warnings'].append(dict(n=i, line=line.strip()))
                rc = p.wait()
            secs = time.time() - t0
            log.write(f'---- step {i}: exit {rc} in {secs:.0f} s\n'); log.flush()
            if rc != 0:
                say(f'step {i} failed (exit {rc}); fix it and run code finish {ticket or "T-" + tk} again (resumes at step {i})')
                if s.get('on_fail'): say(f"step {i}: {s['on_fail']}")
                code = rc; _save_state(folder, st); break
            st['done'].append(dict(n=i, run=s['run'], at=_now(), secs=round(secs)))
            _save_state(folder, st)
            if held and i == lock_steps[-1]:
                DBL.release(db, session=label); held = False
                say(f'lock {label} released'); log.write(f'lock {label} released\n')
    finally:
        if held:
            try:
                DBL.release(db, session=label)
                say(f'lock {label} released'); log.write(f'lock {label} released\n')
            except DBL.Locked:
                pass
        log.close()
    if st['warnings']:
        say(f"{len(st['warnings'])} warning line(s) from the steps:\n" + '\n'.join(f"  {w['n'] or '-'}: {w['line']}" for w in st['warnings']))
    if code and label in PH.read(db):
        say(f'publishing stays on hold until this run has finished (py tools\\cli.py publish hold shows it; --clear {label} takes it away)')
    if code == 0 and PH.clear(label, db):
        say('the publish hold is cleared')
    manual = [f"  {i}. {s['manual']}" for i, s in enumerate(steps, 1) if 'manual' in s]
    if code == 0:
        say('all steps ran' + ('; by hand:\n' + '\n'.join(manual) if manual else ''))
    return code
