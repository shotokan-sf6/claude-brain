"""T-138 A6: changelog.md parsing and code ship on fake git repos in a temp folder (no remote: nothing can be pushed).
The copies / skills / agents checks are injected (checks=[]); the leak scan is the real one."""
import json, os, subprocess

import pytest

import paths
from shotokan import codegate as CG
from shotokan import codeship as SH

CHANGELOG = """# T-7 changelog lines

## tools
- New `thing.py`: does a thing.
- Two-line entry
  - with a sub-bullet

## claude-brain
- Bundled tools: the thing (T-7).

## web
- No change (the site doesn't read it).
- (none; the site picks it up by itself)
"""


def test_parse_sections():
    s = SH.parse(CHANGELOG)
    assert s['tools'] == ['New `thing.py`: does a thing.', 'Two-line entry\n  - with a sub-bullet']
    assert s['claude-brain'] == ['Bundled tools: the thing (T-7).'] and s['web'] == []


def _git(repo, *a):
    return subprocess.run(['git', '-C', repo, *a], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repos(tmp_path, monkeypatch):
    empty = tmp_path / 'gitconfig'
    empty.write_text('')
    for k, v in dict(GIT_CONFIG_GLOBAL=str(empty), GIT_CONFIG_NOSYSTEM='1', GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.invalid',
                     GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@example.invalid').items():
        monkeypatch.setenv(k, v)
    out = {}
    for k in SH.SECTIONS:
        r = str(tmp_path / 'repos' / k)
        os.makedirs(r)
        subprocess.run(['git', 'init', '-q', r], check=True)
        with open(os.path.join(r, 'CHANGELOG.md'), 'w', encoding='utf-8', newline='\n') as f:
            f.write('# Changelog\n\nNewest first.\n\n## 2026-12-01 (old)\n- old entry (T-1)\n')
        if k == 'claude-brain':
            os.makedirs(os.path.join(r, '.claude-plugin'))
            with open(os.path.join(r, '.claude-plugin', 'plugin.json'), 'w') as f:
                json.dump({'name': 'x', 'version': '0.1.9'}, f, indent=2)
        _git(r, 'add', '-A'); _git(r, 'commit', '-q', '-m', 'init')
        out[k] = r
    work, rec, state = str(tmp_path / 'work'), str(tmp_path / 'approved.json'), str(tmp_path / 'ship.json')
    os.makedirs(os.path.join(work, 't7'))
    with open(os.path.join(work, 't7', 'changelog.md'), 'w', encoding='utf-8') as f:
        f.write(CHANGELOG)
    root = str(tmp_path / 'tools'); os.makedirs(root)
    CG.record('land', ticket='T-7', root=root, path=rec)
    trailer = tmp_path / 'trailer.txt'
    trailer.write_text('Co-Authored-By: Test <noreply@example.invalid>\n')
    return dict(repos=out, work=work, rec=rec, state=state, trailer=str(trailer))


def _ship(e, **kw):
    lines = []
    code = SH.ship(repos=e['repos'], work=e['work'], path=e['rec'], state_path=e['state'], checks=[], today='2026-12-20',
                   say=lines.append, **kw)
    return code, lines


def test_ship_dry_then_commit(repos):
    code, lines = _ship(repos)
    assert code == 0 and 'dry run' in lines[-1]
    assert 'old entry' in open(os.path.join(repos['repos']['tools'], 'CHANGELOG.md')).read()
    assert _git(repos['repos']['tools'], 'status', '--porcelain') == ''               # dry: nothing written
    code, lines = _ship(repos, commit=True)
    assert code == 1 and 'no commit trailer' in lines[-1]
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'], title='The thing')
    assert code == 0, lines
    tl = open(os.path.join(repos['repos']['tools'], 'CHANGELOG.md')).read()
    assert tl.index('## 2026-12-20 (The thing)\n- New `thing.py`: does a thing. (T-7)\n- Two-line entry (T-7)\n  - with a sub-bullet') \
        < tl.index('## 2026-12-01 (old)')
    cb = open(os.path.join(repos['repos']['claude-brain'], 'CHANGELOG.md')).read()
    assert '## 0.1.10 (2026-12-20, The thing)\n- Bundled tools: the thing (T-7).' in cb
    assert json.load(open(os.path.join(repos['repos']['claude-brain'], '.claude-plugin', 'plugin.json')))['version'] == '0.1.10'
    msg = _git(repos['repos']['tools'], 'log', '-1', '--format=%B')
    assert msg.startswith('The thing\n') and 'Co-Authored-By: Test <noreply@example.invalid>' in msg
    assert _git(repos['repos']['web'], 'log', '--format=%s').split('\n')[0] == 'init'      # web: nothing to ship, no commit
    assert _git(repos['repos']['tools'], 'remote') == ''                                    # nothing could have been pushed
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'])
    assert code == 0 and lines[-1] == 'nothing to ship'                                     # recorded as shipped


def test_ship_refuses_leaks_and_failed_checks(repos):
    with open(os.path.join(repos['repos']['web'], 'page.md'), 'w', encoding='utf-8') as f:
        f.write('built in ' + os.path.basename(paths.HOME) + '\n')                          # a private string in a changed file
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'])
    assert code == 1 and any('leak: web: page.md:1' in x for x in lines)
    os.remove(os.path.join(repos['repos']['web'], 'page.md'))
    lines = []
    code = SH.ship(repos=repos['repos'], work=repos['work'], path=repos['rec'], state_path=repos['state'], say=lines.append,
                   checks=[('skills in step', lambda: ['tools: skill x behind'])], commit=True, trailer_file=repos['trailer'])
    assert code == 1 and any('skills in step: tools: skill x behind' in x for x in lines)
    assert _git(repos['repos']['tools'], 'status', '--porcelain') == ''


def test_first_run_skips_tickets_already_in_the_changelogs(repos):
    for k in ('tools', 'claude-brain'):
        p = os.path.join(repos['repos'][k], 'CHANGELOG.md')
        with open(p, 'a', encoding='utf-8') as f:
            f.write('- committed by hand before code ship (T-7)\n')
        _git(repos['repos'][k], 'commit', '-qam', 'by hand')
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'])
    assert code == 0 and lines[-1] == 'nothing to ship'
    rec = json.load(open(repos['state']))['shipped']['t7']
    assert sorted(rec['repos']) == list(sorted(SH.SECTIONS)) and all(v['sha'] is None for v in rec['repos'].values())


def test_ship_refuses_a_changed_file_that_is_not_text(repos):
    with open(os.path.join(repos['repos']['web'], 'shot.png'), 'wb') as f:
        f.write(b'\x89PNG\r\n')
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'])
    assert code == 1 and any("aren't text" in x and 'shot.png' in x for x in lines)
    assert _git(repos['repos']['tools'], 'log', '--format=%s').split('\n')[0] == 'init'


def test_ship_scans_the_title_and_trailer(repos):
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'], title='work in ' + os.path.basename(paths.HOME))
    assert code == 1 and any(x.startswith('leak: message CHANGELOG entry') or 'leak: message' in x for x in lines)


def test_a_rerun_after_a_failed_commit_ships_only_the_rest(repos):
    hook = os.path.join(repos['repos']['claude-brain'], '.git', 'hooks', 'pre-commit')
    with open(hook, 'w', newline='\n') as f:
        f.write('#!/bin/sh\nexit 1\n')
    os.chmod(hook, 0o755)
    # a folder shipped before in an older text (so the first-run CHANGELOG fallback is off), now with a bullet that
    # anonymizing changes (so the CHANGELOG text check can't catch a repeat): only the per-repo record can
    with open(repos['state'], 'w') as f:
        json.dump({'shipped': {'t7': {'hash': 'older', 'repos': {k: {'sha': 'x'} for k in SH.SECTIONS}}}}, f)
    with open(os.path.join(repos['work'], 't7', 'changelog.md'), 'a', encoding='utf-8') as f:
        f.write('\n## tools\n- Fixed for ' + paths.PLAYER + '.\n')
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'], title='T')
    assert code == 1 and any('claude-brain: commit failed' in x for x in lines)
    cb = repos['repos']['claude-brain']
    assert json.load(open(os.path.join(cb, '.claude-plugin', 'plugin.json')))['version'] == '0.1.9'   # edits undone
    assert '(T-7)' not in open(os.path.join(cb, 'CHANGELOG.md')).read() and _git(cb, 'status', '--porcelain') == ''
    os.remove(hook)
    code, lines = _ship(repos, commit=True, trailer_file=repos['trailer'], title='T')
    assert code == 0, lines
    tl = repos['repos']['tools']
    log = open(os.path.join(tl, 'CHANGELOG.md')).read()
    assert log.count('does a thing') == 1 and log.count('Fixed for <player>.') == 1         # tools not shipped twice
    assert _git(tl, 'log', '--format=%s').split('\n')[:2] == ['T', 'init']
    assert json.load(open(os.path.join(cb, '.claude-plugin', 'plugin.json')))['version'] == '0.1.10'
    assert open(os.path.join(cb, 'CHANGELOG.md')).read().count('## 0.1.10') == 1


def test_unlanded_ticket_is_not_pending(repos):
    os.makedirs(os.path.join(repos['work'], 't8'))
    with open(os.path.join(repos['work'], 't8', 'changelog.md'), 'w') as f:
        f.write('## tools\n- not landed yet\n')
    assert [it['name'] for it in SH.pending(repos['work'], repos['rec'], {}, repos['repos'])] == ['t7']
    assert SH.bump('0.5.10') == '0.5.11' and SH.bump('1.2') == '1.2.1'
