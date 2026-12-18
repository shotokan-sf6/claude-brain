r"""The test suite and the land gate (T-89, shog 2026-12-17; ADR 0006, T-72 Q10).

Two tiers:
  tools\tests\          pytest, synthetic fixtures only (tests\fixtures\: a hand-built capture, a tiny sf6.db built from
                        schema.sql in a temp folder). No real player, replay, set key or name: it ships in the tools repo.
                        tests\conftest.py points every data path (sf6.db, replays, history, feedback, tickets, the web repo)
                        at a temp folder before anything imports paths.py, so no test can touch live data.
  work\tests-local\     real captures, local only (not synced): skips each test whose capture is missing.

  run(root=None, k=None, local=False, verbose=False, failfast=False)  -> exit code; `cli.py test`, output streamed
  gate(root, stage)     -> (ok, text): codegate.run_tests, the land gate (D2: `code land` refuses when the suite fails).
                           The suite runs on a temp copy of root with the stage laid over it (overlay), so what is tested
                           is what landing would leave in tools\. Output captured; text = the pytest summary line, plus the
                           failing tests when it fails.
  overlay(root, stage, dest)  -> dest: root copied (code and data, not __pycache__ / backup\ / _-prefixed folders / *.bak*
                           / *.log / .env), then every stage file over it

Stdlib only, no package imports: codegate.run_tests loads this file by path, the stage's copy first, so a change to the
gate is itself tested by the new version. pytest is a dependency (`py -m pip install --user pytest`); without it the gate
refuses (a suite that can't run is not a passing suite). No GitHub CI (D3): the suite runs here, at `cli.py test` and at
every `code land`.

  py tools\cli.py test [-k EXPR] [-v] [-x] [--local] [--stage DIR] [--root DIR]
"""
import argparse, importlib.util, os, re, shutil, subprocess, sys, tempfile, time

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS = 'tests'
LOCAL = os.path.join('work', 'tests-local')   # under the coaching folder (SHOTOKAN_HOME, else the folder above tools\)
GATE_TIMEOUT = 600                            # seconds; the suite targets under 60
SKIP_DIRS = {'__pycache__', 'backup', '.git', '.pytest_cache'}
SKIP_FILE = re.compile(r'\.bak|^_bak|\.log$|^\.env$|\.pyc$', re.I)
INSTALL = 'py -m pip install --user pytest'


def have_pytest():
    return importlib.util.find_spec('pytest') is not None


def local_dir(root=None, home=None):
    """work\\tests-local of the coaching folder: home, else SHOTOKAN_HOME, else the nearest folder above root that has one
    (a temp copy such as work\\<ticket>\\try sits inside the coaching folder), else the folder above root."""
    home = home or os.environ.get('SHOTOKAN_HOME')
    if home:
        return os.path.join(home, LOCAL)
    d = os.path.dirname(os.path.abspath(root or TOOLS))
    for _ in range(6):
        if os.path.isdir(os.path.join(d, LOCAL)):
            return os.path.join(d, LOCAL)
        d = os.path.dirname(d)
    return os.path.join(os.path.dirname(os.path.abspath(root or TOOLS)), LOCAL)


def _ignore(d, names):
    out = []
    for n in names:
        if os.path.isdir(os.path.join(d, n)):
            if n in SKIP_DIRS or n.startswith('_'):
                out.append(n)
        elif SKIP_FILE.search(n):
            out.append(n)
    return out


def overlay(root, stage, dest):
    """A copy of root at dest with every file of stage copied over it (same layout as tools\\). Returns dest."""
    shutil.copytree(root, dest, ignore=_ignore)
    if stage:
        for d, dirs, files in os.walk(stage):
            dirs[:] = [x for x in dirs if x != '__pycache__']
            for f in files:
                if f.endswith('.pyc'):
                    continue
                rel = os.path.relpath(os.path.join(d, f), stage)
                os.makedirs(os.path.dirname(os.path.join(dest, rel)), exist_ok=True)
                shutil.copy2(os.path.join(d, f), os.path.join(dest, rel))
    return dest


def _env(root):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', SHOTOKAN_TEST_TOOLS=os.path.abspath(root))
    env.pop('SHOTOKAN_SESSION', None)   # a coordinator's session lock must not reach the tests
    return env


def _cmd(target, k=None, verbose=False, failfast=False):
    cmd = [sys.executable, '-m', 'pytest', target, '-p', 'no:cacheprovider', '-rfEs', '-v' if verbose else '-q']
    if k:
        cmd += ['-k', k]
    if failfast:
        cmd.append('-x')
    return cmd


def run(root=None, k=None, local=False, verbose=False, failfast=False, home=None):
    """`cli.py test`: the suite in root\\tests (tools\\ by default), then work\\tests-local with --local (home: the coaching
    folder; default SHOTOKAN_HOME, else the folder above root). Exit code."""
    root = os.path.abspath(root or TOOLS)
    if not have_pytest():
        print(f'pytest is not installed: {INSTALL}'); return 2
    targets = [os.path.join(root, TESTS)] + ([local_dir(root, home)] if local else [])
    code = 0
    for t in targets:
        if not os.path.isdir(t):
            print(f'no tests in {t}'); code = code or (1 if t.endswith(TESTS) else 0); continue
        t0 = time.time()
        r = subprocess.run(_cmd(t, k, verbose, failfast), cwd=root, env=_env(root))
        print(f'{t}: exit {r.returncode} in {time.time() - t0:.1f} s', flush=True)
        if r.returncode not in (0, 5):   # 5: no tests collected (a -k that matches nothing in one tier)
            code = r.returncode
    return code


def _summary(out):
    """The pytest result line ('12 passed in 3.4s') and the FAILED / ERROR lines of its short summary."""
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    last = next((x.strip('= ') for x in reversed(lines) if re.search(r'\d+ (passed|failed|error)|no tests ran', x)), lines[-1] if lines else 'no output')
    bad = [x for x in lines if x.startswith(('FAILED ', 'ERROR '))]
    return last, bad


def gate(root, stage):
    """The land gate (codegate.run_tests): the suite on root with the stage laid over it, in a temp folder. (ok, text)."""
    if not have_pytest():
        return False, f'tests: pytest is not installed, so the suite cannot run ({INSTALL})'
    t0 = time.time()
    tmp = tempfile.mkdtemp(prefix='shotokan-gate-')
    try:
        dest = overlay(os.path.abspath(root), stage, os.path.join(tmp, 'tools'))
        if not os.path.isdir(os.path.join(dest, TESTS)):
            return False, 'tests: no tests folder in tools\\ or the stage'
        try:
            r = subprocess.run(_cmd(os.path.join(dest, TESTS)), cwd=dest, env=_env(dest), capture_output=True, text=True,
                               encoding='utf-8', errors='replace', timeout=GATE_TIMEOUT)
        except subprocess.TimeoutExpired:
            return False, f'tests: the suite ran over {GATE_TIMEOUT} s'
        last, bad = _summary((r.stdout or '') + '\n' + (r.stderr or ''))
        secs = time.time() - t0
        if r.returncode == 0:
            return True, f'tests: {last} (tools\\ + stage, {secs:.0f} s with the copy)'
        return False, '\n    '.join([f'tests failed: {last} (tools\\ + stage; py tools\\cli.py test --stage {stage} to see them)'] + bad[:20])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='cli.py test', description='run the test suite (tools\\tests; --local adds work\\tests-local)')
    ap.add_argument('-k', help='pytest -k expression: only tests whose names match')
    ap.add_argument('-v', action='store_true', help='one line per test')
    ap.add_argument('-x', action='store_true', help='stop at the first failure')
    ap.add_argument('--local', action='store_true', help='also run the real-capture suite in work\\tests-local (skips missing captures)')
    ap.add_argument('--stage', help='test tools\\ with this stage laid over it (a temp copy), as code land does')
    ap.add_argument('--root', help='test another tools tree (default: the one this file is in)')
    a = ap.parse_args(argv)
    root = os.path.abspath(a.root or TOOLS)
    if not a.stage:
        return run(root, a.k, a.local, a.v, a.x)
    tmp = tempfile.mkdtemp(prefix='shotokan-test-')
    try:
        dest = overlay(root, os.path.abspath(a.stage), os.path.join(tmp, 'tools'))
        print(f'testing {root} with {a.stage} laid over it (copy in {dest})', flush=True)
        return run(dest, a.k, a.local, a.v, a.x, home=os.environ.get('SHOTOKAN_HOME') or os.path.dirname(root))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
