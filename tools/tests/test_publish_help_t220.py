"""`publish --help` prints the usage and starts nothing; a mistyped flag for auto / prune starts nothing either (T-220, 2026-12-24)."""
import pytest

from shotokan import cli, codegate, publishing as P


@pytest.fixture
def nothing_runs(monkeypatch):
    def no(*a, **k): raise AssertionError('publish started something')
    for name in ('auto', 'prune_report', 'prepare', 'fingerprint', 'snapshot_copy'):
        monkeypatch.setattr(P, name, no)
    monkeypatch.setattr(codegate, 'status', no)
    monkeypatch.setattr(cli.subprocess, 'Popen', no)


@pytest.mark.parametrize('args', [['--help'], ['-h'], ['help'], ['auto', '--help'], ['prune', '--help'], ['prune', '--dry', '-h'],
                                  ['--upload', 'x.db', '--help'], ['auto', '--force', '--help']])
def test_help_only_prints(nothing_runs, capsys, args):
    cli.main(['publish'] + args)
    out = capsys.readouterr().out
    assert all(x in out for x in ('usage:', '--upload', '--target', '--force', 'auto [--check] [--force] [--combos]', 'prune [--dry]'))


@pytest.mark.parametrize('args', [['auto', '--chekc'], ['prune', '--dry-run'], ['prune', 'dry']])
def test_an_unknown_flag_starts_nothing(nothing_runs, args):
    with pytest.raises(SystemExit) as e: cli.main(['publish'] + args)
    assert args[-1] in str(e.value) and 'nothing was done' in str(e.value)


def test_known_flags_still_reach_auto(monkeypatch):
    seen = []
    monkeypatch.setattr(P, 'auto', lambda **k: seen.append(k) or 0)
    with pytest.raises(SystemExit): cli.main(['publish', 'auto', '--check', '--force'])
    assert seen == [dict(force=True, combos=False, check=True)]
