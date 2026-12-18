"""T-107 (2026-12-18): the findings recount's added parts (5 widened, 6-11), on a hand-built tiny sf6.db. The numbers were
worked out by hand from the rows below; synthetic players only (ADR 0006).

  notables 10-14: two sets each against opponent 3 (MR 1500), notable won both; notable 10 one more set that 3 won
  player 1 (the player in focus, MR 1700) vs player 4 (MR 1900; MR unknown in S19): 20 sets, 4 won S0-S14, even ones ranked
"""
import pytest

from shotokan import findings, metrics as M

WP = 'taken_dmg: Whiff punished'


def _set(con, key, p, q, winner, pmr, qmr, taken_p, taken_q, ranked=1):
    con.execute('INSERT INTO sets (set_key, focus_player_id, opp_player_id, winner_player_id, focus_mr_start, opp_mr_start, ranked) '
                'VALUES (?, ?, ?, ?, ?, ?, ?)', (key, p, q, winner, pmr, qmr, ranked))
    for pid, taken in ((p, taken_p), (q, taken_q)):
        rows = [('rounds', 2), ('games', 1)] + ([(WP, taken)] if taken else [])
        con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?, ?, ?, ?)', [(key, pid, m, v) for m, v in rows])


@pytest.fixture
def db(tiny_db):
    con, _ = tiny_db
    con.executemany('INSERT INTO players (player_id, name) VALUES (?, ?)',
                    [(1, 'P1-Test'), (3, 'Opp-B'), (4, 'Opp-C')] + [(n, f'Notable-{n}') for n in range(10, 15)])
    con.executemany("INSERT INTO player_flags (player_id, flag) VALUES (?, 'notable')", [(n,) for n in range(10, 15)])
    for n in range(10, 15):
        for i in range(2):
            k = f'N{n}-{i}'
            _set(con, k, n, 3, n, None, 1500, 100, 300)
            con.executemany("INSERT INTO spectra (set_key, player_id, axis, score) VALUES (?, ?, 'Jumping', ?)", [(k, n, 4), (k, 3, 2)])
    _set(con, 'N10-x', 3, 10, 3, 1500, None, 200, 500)
    con.executemany("INSERT INTO spectra (set_key, player_id, axis, score) VALUES ('N10-x', ?, 'Jumping', ?)", [(10, 4), (3, 2)])
    for i in range(20):
        k = f'S{i}'
        _set(con, k, 1, 4, 4 if i < 15 else 1, 1700, None if i == 19 else 1900, 0, 0, ranked=int(i % 2 == 0))
        con.executemany("INSERT INTO spectra (set_key, player_id, axis, score) VALUES (?, ?, 'Jumping', ?)", [(k, 1, 3), (k, 4, 5)])
        con.executemany("INSERT INTO style_labels (set_key, player_id, label, pair) VALUES (?, ?, 'Herder', 'Direction x Space')", [(k, 1), (k, 4)])
        con.executemany('INSERT INTO reads (set_key, player_id, archetype) VALUES (?, ?, ?)', [(k, 4, 'Aggressive'), (k, 1, 'Defensive')])
    con.executemany('INSERT INTO player_archetypes (player_id, character, archetype, secondary, score, sets, sets_won, sets_decided) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                    [(4, 'Ryu', 'Rushdown', None, 0.75, 20, 15, 20), (3, 'Ken', 'Rushdown', 'Wall', 0.55, 11, 1, 11),
                     (1, 'Ken', 'Zoner', None, 0.3, 20, 5, 20), (10, 'Ryu', 'Zoner', None, 0.9, 5, 5, 5)])   # the last: under 10 sets
    con.commit()
    return con


def _part(txt, n):
    """The lines of part n (from its heading to the next)."""
    lines = txt.splitlines()
    i = next(j for j, l in enumerate(lines) if l.startswith(f'## {n}. '))
    j = next((j for j in range(i + 1, len(lines)) if lines[j].startswith('## ')), len(lines))
    return lines[i:j]


def test_lens_damage_is_a_registry_metric():
    # the per-game lens damage the findings report reads goes through the registry (ADR 0003), one per lens
    m = M.get(WP)
    assert (m.kind, m.num, m.per, m.group) == ('count', WP, 'game', 'Damage taken')
    assert all(f'taken_dmg: {l}' in M.BY_KEY for l in M.LENSES)
    assert M.compute(m, M.pooled([{WP: 300, 'games': 2}, {WP: 100, 'games': 2}])) == 100   # 400 over 4 games


def test_single_set_value_equals_pooled():
    # findings._v reads a stored row directly (T-107 speed-up): the same value as pooling the one row, for every metric
    row = {k: (i % 7) + 1 for i, k in enumerate(sorted({x for m in M.ALL for x in m.stored()} | {'rounds', 'games'}))}
    for m in M.ALL:
        assert findings._v(m, row) == M.compute(m, M.pooled([row])), m.key


def test_notables_vs_same_set_opponents(db):
    p = _part(findings.recount(db, 2, player=1), 5)
    assert p[0].startswith('## 5. Notables vs their same-set opponents (11 sets of 5 notables')
    # notables (5 x 2 x 100 + 500) / 11 games, opponents (5 x 2 x 300 + 200) / 11; each notable took less: 0 of 5
    assert '| Damage taken per game: Whiff punished | 136 | 291 | 11 | 0 of 5 (0%) |' in p


def test_spectra_by_band_and_notables(db):
    txt = findings.recount(db, 2, player=1)
    assert '| Jumping | 2.00 (11) | 3.00 (20) | 5.00 (19) | 4.00 (11) | 5.00 (1) |' in _part(txt, 6)
    assert '| Jumping | 4.00 | 2.00 | 100% of 11 | 100% of 10 | 100% of 1 |' in _part(txt, 7)


def test_lens_damage_winner_vs_loser(db):
    p = _part(findings.recount(db, 2, player=1), 8)
    # winners (10 x 100 + 200) / 31 games, losers (10 x 300 + 500) / 31; the loser took more in all 11 sets with a difference
    assert '| Whiff punished | 39 | 113 | 100% | 11 |' in p
    assert '| Walked in | - | - | - | 0 |' in p   # no set where the two differ


def test_labels_archetypes_and_set_styles(db):
    txt = findings.recount(db, 2, player=1)
    assert '| Direction x Space | Herder | 40 | 50% | 20 | 75% |' in _part(txt, 9)
    p10 = _part(txt, 10)
    assert '3 player-characters; confidence High 1, Medium 1, Low 1; 1 split A / B.' in p10
    assert '| Rushdown | 2 | 16 | 31 | 52% | 1 / 1 / 0 |' in p10
    assert '| Zoner | 1 | 5 | 20 | 25% | 0 / 0 / 1 |' in p10
    assert any(l.endswith(': Ken Zoner (Low, 0.30), 5 of 20 decided sets won (20 sets).') for l in p10)
    p11 = _part(txt, 11)
    assert '| Aggressive | 20 | 75% | 10 | 80% |' in p11
    assert not any(l.startswith('| Defensive ') for l in p11)   # the player in focus is left out
