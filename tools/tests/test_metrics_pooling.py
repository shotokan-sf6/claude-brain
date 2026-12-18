"""Registry pooling (ADR 0003, Rule 3): rates are 100 x sum(num) / sum(den) over sets, never a mean of per-set rates;
counts are per round over the summed rounds. Hand-made set_stats rows in a tiny sf6.db."""
import pytest

from shotokan import metrics as M

RATE = 'lethal_pct'          # lethals_converted / lethal_chances
COUNT = 'whiffs'             # whiffs per round


def _insert(con, rows):
    """Hand-made set_stats rows (set_key, metric, value) for player 1, with their sets rows (set_stats references sets)."""
    con.executemany('INSERT OR IGNORE INTO sets (set_key) VALUES (?)', sorted({(k,) for k, _, _ in rows}))
    con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?, 1, ?, ?)', rows)


def _rows(con, metric_names):
    """{set_key: {metric: value}} for player 1, read back from set_stats."""
    out = {}
    q = 'SELECT set_key, metric, value FROM set_stats WHERE player_id = 1 AND metric IN (%s)' % ','.join('?' * len(metric_names))
    for k, m, v in con.execute(q, metric_names):
        out.setdefault(k, {})[m] = v
    return [out[k] for k in sorted(out)]


def test_registry_definitions():
    r, c = M.get(RATE), M.get(COUNT)
    assert (r.kind, r.num, r.den) == ('rate', 'lethals_converted', 'lethal_chances')
    assert (c.kind, c.num, c.per) == ('count', 'whiffs', 'round')


def test_rate_pooled_not_averaged(tiny_db):
    con, _ = tiny_db
    # set A: 1 of 1 (100%), set B: 1 of 9 (11%). Pooled: 2 / 10 = 20%. A mean of the set rates would say 55.6%.
    rows = [('A', 'lethals_converted', 1), ('A', 'lethal_chances', 1), ('A', 'rounds', 2),
            ('B', 'lethals_converted', 1), ('B', 'lethal_chances', 9), ('B', 'rounds', 3)]
    _insert(con, rows)
    sets = _rows(con, ['lethals_converted', 'lethal_chances', 'rounds'])
    assert len(sets) == 2
    v = M.compute(RATE, M.pooled(sets))
    assert v == pytest.approx(20.0)
    mean_of_rates = sum(M.compute(RATE, M.pooled([s])) for s in sets) / len(sets)
    assert mean_of_rates == pytest.approx(55.555, abs=0.01) and v != pytest.approx(mean_of_rates)


def test_count_per_round_pooled(tiny_db):
    con, _ = tiny_db
    # 10 whiffs over 2 rounds and 2 over 3: 12 / 5 = 2.4 per round (a mean of per-set rates would say 2.83)
    rows = [('A', 'whiffs', 10), ('A', 'rounds', 2), ('B', 'whiffs', 2), ('B', 'rounds', 3)]
    _insert(con, rows)
    sets = _rows(con, ['whiffs', 'rounds'])
    assert M.compute(COUNT, M.pooled(sets)) == pytest.approx(2.4)


def test_zero_denominator_is_none():
    assert M.compute(RATE, M.pooled([{'lethals_converted': 0, 'lethal_chances': 0}])) is None
    assert M.compute(COUNT, M.pooled([{'whiffs': 3}])) is None   # no rounds stored


def test_metric_defs_copied_into_db(tiny_db):
    con, _ = tiny_db
    row = con.execute('SELECT kind, num, den FROM metric_defs WHERE key = ?', (RATE,)).fetchone()
    assert row == ('rate', 'lethals_converted', 'lethal_chances')
    assert con.execute('SELECT COUNT(*) FROM metric_defs').fetchone()[0] == len(M.ALL)
