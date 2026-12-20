"""T-154 B3: tools\\ranked_build.py (the retired quick-dashboard's ranked-set builder, a legacy duplicate of
quick_review_reads) is deleted. Nothing in tools\\ may import, run or name it: code, docs, tests' neighbours, .env.example.
The file itself is skipped here: staging can't delete it, so it is still on disk until the coordinator removes it."""
import os
import re

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = {'__pycache__', 'backup'}
NAME = re.compile(r'\branked_build\b')


def _files():
    for root, dirs, files in os.walk(TOOLS):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(('_', '.'))]
        for f in files:
            if f == 'ranked_build.py' or f == os.path.basename(__file__) or '.bak' in f:
                continue
            if f.endswith(('.py', '.md', '.sql', '.json', '.txt', '.ini', '.example', '.toml', '.cfg')):
                yield os.path.join(root, f)


def test_nothing_in_tools_uses_ranked_build():
    hits = []
    for p in _files():
        try:
            text = open(p, encoding='utf-8', errors='replace').read()
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if NAME.search(line):
                hits.append(f'{os.path.relpath(p, TOOLS)}:{i}: {line.strip()[:120]}')
    assert not hits, 'ranked_build is retired (T-154):\n' + '\n'.join(hits)
