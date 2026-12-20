"""Backup retention (T-150 Q5, shog 2026-12-19): every backup from today; the last 3 a day for the previous 3 days; 1 a
day for 14 days; the first of each month forever; then a 30 GB budget, oldest first, never the newest 3. prune_backups is a
dry run unless apply=True, and the first apply writes the flag the publish's automatic prune waits for. Fake names only."""
import datetime
import os

from shotokan import store

TODAY = datetime.date(2026, 12, 19)
GB = 10 ** 9


def _e(day, n, size=GB // 2):
    """(name, date, order, size) for the n-th backup of a day."""
    d = datetime.date.fromisoformat(day)
    return (f'sf6.db.bak-{day}-x{n}.gz', d, n, size)


def test_the_rule():
    es = [_e('2026-12-19', i) for i in range(1, 6)]            # today: all 5
    es += [_e('2026-12-18', i) for i in range(1, 6)]           # yesterday: the last 3
    es += [_e('2026-12-16', i) for i in range(1, 3)]           # 3 days back: both (under 3)
    es += [_e('2026-12-15', i) for i in range(1, 4)]           # 4 days back: the last one
    es += [_e('2026-12-05', i) for i in range(1, 3)]           # 14 days back: the last one
    es += [_e('2026-12-04', i) for i in range(1, 3)]           # 15 days back: none (not a month's first)
    es += [_e('2026-11-02', i) for i in range(1, 3)]           # November: its first only
    es += [_e('2026-12-01', 1)]                                # December's first, kept forever
    keep, drop = store.retention(es, TODAY, budget=10 ** 15)
    k = set(keep)
    assert {f'sf6.db.bak-2026-12-19-x{i}.gz' for i in range(1, 6)} <= k
    assert {f'sf6.db.bak-2026-12-18-x{i}.gz' for i in (3, 4, 5)} <= k and 'sf6.db.bak-2026-12-18-x2.gz' not in k
    assert {'sf6.db.bak-2026-12-16-x1.gz', 'sf6.db.bak-2026-12-16-x2.gz'} <= k
    assert 'sf6.db.bak-2026-12-15-x3.gz' in k and 'sf6.db.bak-2026-12-15-x2.gz' not in k
    assert 'sf6.db.bak-2026-12-05-x2.gz' in k and 'sf6.db.bak-2026-12-05-x1.gz' not in k
    assert not {'sf6.db.bak-2026-12-04-x1.gz', 'sf6.db.bak-2026-12-04-x2.gz'} & k
    assert 'sf6.db.bak-2026-11-02-x1.gz' in k and 'sf6.db.bak-2026-11-02-x2.gz' not in k
    assert 'sf6.db.bak-2026-12-01-x1.gz' in k
    assert set(keep) | set(drop) == {e[0] for e in es} and not set(keep) & set(drop)


def test_budget_drops_oldest_first_never_the_newest_three():
    es = [_e('2026-12-19', i, size=10 * GB) for i in range(1, 6)]   # 50 GB, all from today
    keep, drop = store.retention(es, TODAY, budget=30 * GB)
    assert drop == ['sf6.db.bak-2026-12-19-x1.gz', 'sf6.db.bak-2026-12-19-x2.gz']
    big = [_e('2026-12-19', i, size=40 * GB) for i in range(1, 5)]
    keep, drop = store.retention(big, TODAY, budget=30 * GB)
    assert keep == [f'sf6.db.bak-2026-12-19-x{i}.gz' for i in (2, 3, 4)]   # over budget still, but the newest 3 stay


def test_budget_takes_old_monthly_backups_first():
    es = [_e('2026-10-01', 1, size=20 * GB), _e('2026-11-01', 1, size=5 * GB)] + [_e('2026-12-19', i, size=5 * GB) for i in (1, 2, 3)]
    keep, drop = store.retention(es, TODAY, budget=30 * GB)
    assert drop == ['sf6.db.bak-2026-10-01-x1.gz']


def test_prune_is_dry_until_apply(tmp_path):
    db = str(tmp_path / 'sf6.db')
    open(db, 'wb').close()
    names = [f'{db}.bak-2026-12-18-x{i}.gz' for i in range(1, 6)] + [f'{db}.bak-2026-12-19-y1.gz', f'{db}.bak-undated.gz']
    for i, n in enumerate(names):
        open(n, 'wb').write(b'x' * 10)
        os.utime(n, (1_800_000_000 + i, 1_800_000_000 + i))
    keep, drop = store.prune_backups(db, today=TODAY)
    assert sorted(os.path.basename(f) for f in drop) == ['sf6.db.bak-2026-12-18-x2.gz']   # x1 stays: December's first
    assert f'{db}.bak-undated.gz' in keep               # no date in the name: left alone
    assert all(os.path.exists(n) for n in names) and not store.prune_applied(db)
    store.prune_backups(db, today=TODAY, apply=True)
    assert not any(os.path.exists(f) for f in drop) and store.prune_applied(db)


def test_newest_three_stay_when_everything_is_old():
    """Nothing backed up for weeks: the newest 3 stay even though no day rule keeps them (checker, T-150)."""
    es = [_e('2026-11-20', i) for i in range(1, 6)]   # 29 days old, all one day; November's first is x1
    keep, drop = store.retention(es, TODAY, budget=10 ** 15)
    assert set(keep) == {f'sf6.db.bak-2026-11-20-x{i}.gz' for i in (1, 3, 4, 5)}
    es = [_e('2026-10-15', 1), _e('2026-10-16', 1), _e('2026-10-17', 1), _e('2026-10-18', 1)]
    keep, drop = store.retention(es, TODAY, budget=10 ** 15)
    assert keep == ['sf6.db.bak-2026-10-15-x1.gz', 'sf6.db.bak-2026-10-16-x1.gz', 'sf6.db.bak-2026-10-17-x1.gz', 'sf6.db.bak-2026-10-18-x1.gz']
