r"""One fixed copy of the code for a long run (T-84 H2, shog 2026-12-17; audit finding F36).

`cli.py reanalyze` (not --dry) and `cli.py queue run` start a subprocess per set (the analyzer, the reanalyze
workers) and import ingest steps lazily, so an edit to tools\ in the middle of a run used to split the run
across two code versions. Now the run starts by freezing the code into its own output folder and runs everything from
there:

  freeze(dest)   dest\code\ = every code file (codegate.is_code: the *.py and shotokan\*.sql) copied from tools\, and
                 every other file the code may read (combos\, frame_data\, the calibration files, beh_cache.json,
                 reports\style.css, batch\ data) HARD-LINKED to the live file, so data still comes from live tools\ and
                 in-place writes (spectra's beh_cache.json, `recount drc --write`) land in live tools\. When a hard link
                 can't be made (the run folder on another drive) the data file is copied and is then as of the run start.
                 .env files, __pycache__, backup\, _-prefixed folders and *.bak* files are left out. The fingerprint
                 is taken from the copied files (codegate.fingerprint), so it names exactly the code the run used.
                 dest\code\FROZEN.json: fingerprint, code version (codegate.version), time, live tools\, the code files.
  rerun(dest, module, func, kwargs)
                 freeze, then run module.func(**kwargs) in a new Python process from dest\code\ (env SHOTOKAN_FROZEN =
                 the fingerprint, SHOTOKAN_HOME / SHOTOKAN_DB / SHOTOKAN_LIVE_TOOLS pinned to the live values; the
                 parent's environment, .env values included, is inherited). Every subprocess and worker that process
                 starts resolves tools\ to the copy. Waits for it (Ctrl-C reaches the child, which stops itself), then
                 release()s and appends one line to dest\runs.jsonl (start, end, exit code, fingerprint, code version).
  release(dest)  remove the hard links again (dest\code\ keeps only the code and FROZEN.json: what the run used).
  active()       the fingerprint when this process runs from a frozen copy (callers don't freeze twice), else None.
  info()         {'fingerprint', 'version', 'dir', 'frozen_at'} of the copy this process runs from (run summaries).
  live_tools()   the live tools\ (SHOTOKAN_LIVE_TOOLS in a frozen run, else this tools\): for writes that must reach it.
"""
import datetime, json, os, shutil, subprocess, sys

import paths

ENV = 'SHOTOKAN_FROZEN'            # the frozen copy's fingerprint, set in the process that runs from it
ENV_DIR = 'SHOTOKAN_FROZEN_DIR'    # the copy (dest\code)
ENV_LIVE = 'SHOTOKAN_LIVE_TOOLS'   # the live tools\ the copy was taken from
MANIFEST = 'FROZEN.json'
LINKS = '.links.json'              # the hard links release() removes
SKIP_DIRS = {'__pycache__', 'backup', '.git', '.pytest_cache'}


def active():
    return os.environ.get(ENV) or None


def live_tools():
    return os.environ.get(ENV_LIVE) or paths.TOOLS


def info():
    """The frozen copy this process runs from (None when it runs from tools\\ itself)."""
    if not active():
        return None
    d = os.environ.get(ENV_DIR)
    try:
        m = json.load(open(os.path.join(d, MANIFEST), encoding='utf-8'))
    except (OSError, ValueError, TypeError):
        m = {}
    return dict(fingerprint=active(), version=m.get('version'), dir=d, frozen_at=m.get('frozen_at'))


def _now():
    return datetime.datetime.now().isoformat(timespec='seconds')


def _skip_file(name):
    from . import codegate
    return name.startswith('.env') or name.endswith('.pyc') or bool(codegate.SKIP_FILE.search(name))


def release(dest):
    """Remove the hard links freeze() made (never the live files: a hard link is a second name for the same file)."""
    code = os.path.join(dest, 'code')
    lp = os.path.join(code, LINKS)
    try:
        links = json.load(open(lp, encoding='utf-8'))
    except (OSError, ValueError):
        return 0
    n = 0
    for rel in links:
        p = os.path.join(code, *rel.split('/'))
        try:
            os.remove(p); n += 1
        except FileNotFoundError:
            pass
    for d, dirs, files in os.walk(code, topdown=False):   # folders left empty (combos\, frame_data\, ...)
        if d != code and not os.listdir(d):
            os.rmdir(d)
    os.remove(lp)
    return n


def freeze(dest, root=None):
    """dest\\code\\ = the code copied + the data hard-linked (module doc). Returns the manifest."""
    from . import codegate
    root = root or paths.TOOLS
    code = os.path.join(dest, 'code')
    if os.path.isdir(code):   # an earlier freeze in this folder (a --resume): start clean
        release(dest)
        shutil.rmtree(code)
    os.makedirs(code)
    links, copied_data = [], []
    for d, dirs, files in os.walk(root):
        rel_d = os.path.relpath(d, root)
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS and not x.startswith(('_', '.')))
        out_d = code if rel_d == '.' else os.path.join(code, rel_d)
        for f in sorted(files):
            rel = (f if rel_d == '.' else os.path.join(rel_d, f)).replace('\\', '/')
            src, dst = os.path.join(d, f), os.path.join(out_d, f)
            if codegate.is_code(rel):
                os.makedirs(out_d, exist_ok=True); shutil.copy2(src, dst)
            elif not _skip_file(f):
                os.makedirs(out_d, exist_ok=True)
                try:
                    os.link(src, dst); links.append(rel)
                except OSError:   # another drive, or a file system without hard links: a copy, as of now
                    shutil.copy2(src, dst); copied_data.append(rel)
    json.dump(links, open(os.path.join(code, LINKS), 'w', encoding='utf-8'))
    files = codegate.code_files(code)
    fp = codegate.fingerprint(files)
    man = dict(fingerprint=fp, version=codegate.version(root=code), frozen_at=_now(), live_tools=root, home=paths.HOME,
               code_files=len(files), linked=len(links), copied_data=copied_data, files=files)
    tmp = os.path.join(code, MANIFEST + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as fh:
        json.dump(man, fh, indent=1)
    os.replace(tmp, os.path.join(code, MANIFEST))
    return man


# the child: tools\ = the copy, first on sys.path; the live tools\ and the current folder taken off it
BOOT = r'''
import importlib, json, os, sys
code, mod, fn, kw, label = sys.argv[1:6]
n = lambda p: os.path.normcase(os.path.abspath(p or '.'))
drop = {n(os.environ.get('SHOTOKAN_LIVE_TOOLS')), n(os.getcwd())}
sys.path[:] = [code] + [p for p in sys.path if p and n(p) not in drop]
sys.argv = [os.path.join(code, 'cli.py'), label, '(frozen)']
if kw.startswith('@'):   # T-306: the arguments in a file (rerun)
    with open(kw[1:], encoding='utf-8') as fh: kw = fh.read()
r = getattr(importlib.import_module(mod), fn)(**json.loads(kw))
if isinstance(r, dict): r = r.get('exit_code')   # a run's state (reanalyze): stopped or failed is not 0 (T-223)
sys.exit(r if isinstance(r, int) and not isinstance(r, bool) else 0)
'''


def rerun(dest, module, func, kwargs, label, log=lambda m: print(m, flush=True)):
    """Freeze the code into dest\\code and run module.func(**kwargs) from the copy in a new process; returns its exit code."""
    dest = os.path.abspath(dest)
    os.makedirs(dest, exist_ok=True)
    t0 = _now()
    man = freeze(dest)
    code = os.path.join(dest, 'code')
    log(f"code frozen for this run: {man['version']} ({man['code_files']} code files copied, {man['linked']} data files linked"
        + (f", {len(man['copied_data'])} copied" if man['copied_data'] else '') + f") -> {code}")
    env = dict(os.environ, SHOTOKAN_HOME=paths.HOME, SHOTOKAN_DB=paths.DB, PYTHONUTF8='1',
               **{ENV: man['fingerprint'], ENV_DIR: code, ENV_LIVE: paths.TOOLS})
    rc = None
    args = os.path.join(dest, 'args.json')   # a file, not the command line: Windows takes 32,767 characters, about 1,200 set keys (T-306)
    with open(args, 'w', encoding='utf-8') as fh:
        json.dump(kwargs, fh)
    try:
        p = subprocess.Popen([sys.executable, '-c', BOOT, code, module, func, '@' + args, label], env=env)
        while rc is None:
            try:
                rc = p.wait()
            except KeyboardInterrupt:   # the child got the same Ctrl-C and stops at its own pace; a second one kills it
                try:
                    rc = p.wait(timeout=240)   # T-245: a stopped queue run still does its once-per-batch rebuild (about 1 min)
                except (KeyboardInterrupt, subprocess.TimeoutExpired):
                    p.kill(); rc = p.wait()
    finally:
        n = release(dest)
        with open(os.path.join(dest, 'runs.jsonl'), 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(dict(run=label, started=t0, finished=_now(), exit=rc, fingerprint=man['fingerprint'],
                                     version=man['version'], code=code, args=kwargs, links_removed=n), default=str) + '\n')
    return rc
