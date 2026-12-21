"""T-161 (2026-12-20): findings recount --by-patch, on a hand-built tiny sf6.db. Synthetic players and patches only (ADR 0006).

Three eras whose names sort the other way round from their go-lives (so a by-name order would compare the wrong eras):
  E1 '20990301' live 2099-01-01: 100 sets, the winner dealt 3,000 to the loser's 1,000 (2 rounds each)
  E2 '20990201' live 2099-02-01: 100 sets, 50 like E1 and 50 where the winner dealt 1,000 to 3,000
  E3 '20990101' live 2099-03-01: 100 sets like E1
  M: a 'mixed' set, game 1 on E1 (winner higher), game 2 on E2 (winner lower), read from game_stats
  U: no sets.patch; X: 'mixed' with no game_stats rows. Both left out.
"""
import pytest

from shotokan import findings

E1, E2, E3 = '20990301', '20990201', '20990101'


def _rows(key, w, l, dw, dl, rounds=2):
    return [(key, w, 'rounds', rounds), (key, l, 'rounds', rounds), (key, w, 'games', 1), (key, l, 'games', 1),
            (key, w, 'damage_dealt', dw), (key, l, 'damage_dealt', dl)]


def _set(con, key, patch, winner_higher, w=1, l=2):
    con.execute('INSERT INTO sets (set_key, focus_player_id, opp_player_id, winner_player_id, patch) VALUES (?, 1, 2, ?, ?)', (key, w, patch))
    dw, dl = (3000, 1000) if winner_higher else (1000, 3000)
    con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?, ?, ?, ?)', _rows(key, w, l, dw, dl))


@pytest.fixture
def db(tiny_db):
    con, path = tiny_db
    con.executemany('INSERT INTO players (player_id, name) VALUES (?, ?)', [(1, 'P1-Test'), (2, 'P2-Test')])
    con.executemany('INSERT OR REPLACE INTO patches (version, title, go_live_utc) VALUES (?, ?, ?)',
                    [(E1, 'era one', '2099-01-01T02:00:00Z'), (E2, 'era two', '2099-02-01T02:00:00Z'), (E3, 'era three', '2099-03-01T02:00:00Z')])
    for i in range(100):
        _set(con, f'A{i}', E1, True, w=1 + i % 2, l=2 - i % 2)
        _set(con, f'B{i}', E2, i < 50)
        _set(con, f'C{i}', E3, True)
    # M: mixed; its set_stats (the two games summed, a tie) must not be read, its games' rows must
    con.execute("INSERT INTO sets (set_key, focus_player_id, opp_player_id, winner_player_id, patch) VALUES ('M', 1, 2, 1, 'mixed')")
    con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?, ?, ?, ?)', _rows('M', 1, 2, 4000, 4000, 4))
    con.executemany("INSERT INTO games (replay_id, set_key, game_no, patch) VALUES (?, 'M', ?, ?)", [('M-1', 1, E1), ('M-2', 2, E2)])
    gs = [('M-1', p, m, v) for k, p, m, v in _rows('M', 1, 2, 3000, 1000)] + [('M-2', p, m, v) for k, p, m, v in _rows('M', 1, 2, 1000, 3000)]
    con.executemany("INSERT INTO game_stats (set_key, replay_id, player_id, metric, value) VALUES ('M', ?, ?, ?, ?)", gs)
    _set(con, 'U', None, True)
    _set(con, 'X', 'mixed', True)
    con.commit()
    return con, path


def _section(txt, head):
    lines = txt.splitlines()
    i = next(j for j, l in enumerate(lines) if l.startswith(head))
    j = next((j for j in range(i + 1, len(lines)) if lines[j].startswith('## ')), len(lines))
    return lines[i:j]


def test_eras_split_and_left_out(db):
    con, _ = db
    txt = findings.by_patch(con)
    # go-live order, not by name; M counts in E1 and E2; U and X left out
    assert '- 20990301 (era one): 101 sets' in txt and '- 20990201 (era two): 101 sets' in txt and '- 20990101 (era three): 100 sets' in txt
    assert txt.index('- 20990301 (era one)') < txt.index('- 20990201 (era two)') < txt.index('- 20990101 (era three)')
    assert '- Left out, mixed, no per-game stats: 1' in txt and '- Left out, untagged (no sets.patch): 1' in txt


def test_winner_loser_table_per_era(db):
    con, _ = db
    txt = findings.by_patch(con)
    # E1: winners (100 x 3,000 + 3,000) / 202 rounds = 1,500, losers 500; winner higher in all 101
    assert '| Damage dealt | 1,500 | 500 | 100% | 101 |' in _section(txt, '## 20990301 (era one): winner vs loser')
    # E2: winners (50 x 3,000 + 51 x 1,000) / 202 = 995, losers (50 x 1,000 + 51 x 3,000) / 202 = 1,005; 50 of 101 higher
    assert '| Damage dealt | 995 | 1,005 | 50% | 101 |' in _section(txt, '## 20990201 (era two): winner vs loser')


def test_moved_consecutive_eras_only(db):
    con, _ = db
    moved = _section(findings.by_patch(con), '## Moved between eras')
    heads = [l for l in moved if l.startswith('### ')]
    assert heads == ['### 20990301 (era one) to 20990201 (era two)', '### 20990201 (era two) to 20990101 (era three)']   # never E1 to E3
    # 100% of 101 -> 50 of 101 (49.5%): -50 points; then +50
    assert '| Damage dealt | -50 | 1,500 / 500 | 100% | 101 | 995 / 1,005 | 50% | 101 |' in moved
    assert '| Damage dealt | +50 | 995 / 1,005 | 50% | 101 | 1,500 / 500 | 100% | 100 |' in moved


def test_min_sets_both_sides(db):
    con, _ = db
    # E3 has 100 sets: with 101+ required, the E2 -> E3 comparison has no measure; E1 -> E2 (101 each) still has one
    moved = _section(findings.by_patch(con, min_n=101), '## Moved between eras')
    i = moved.index('### 20990201 (era two) to 20990101 (era three)')
    assert moved[i + 2].startswith('0 measures with 101+ sets in both eras; 0 moved')
    assert any(l.startswith('| Damage dealt | -50 |') for l in moved[:i])


def test_one_era_nothing_to_compare(tiny_db):
    con, _ = tiny_db
    con.executemany('INSERT INTO players (player_id, name) VALUES (?, ?)', [(1, 'P1-Test'), (2, 'P2-Test')])
    con.execute("INSERT OR REPLACE INTO patches (version, title, go_live_utc) VALUES (?, 'era one', '2099-01-01T02:00:00Z')", (E1,))
    _set(con, 'A0', E1, True)
    con.commit()
    assert 'Only one patch era in the data: nothing to compare.' in findings.by_patch(con)


def test_part1_unchanged_by_the_shared_helper(db):
    # recount part 1 now comes from the helper by_patch shares: all decided sets pooled, the mixed set from its set_stats
    con, _ = db
    p1 = _section(findings.recount(con, 2, player=1), '## 1. ')
    # winners (250 x 3,000 + 50 x 1,000 + M 4,000 + U, X 2 x 3,000) / 608 rounds = 1,332, losers 406,000 / 608 = 668;
    # higher in 252 of the 302 sets that differ (M, a tie, left out)
    assert '| Damage dealt | 1,332 | 668 | 83% | 302 |' in p1


def test_cli_by_patch(db, monkeypatch, capsys):
    con, path = db
    import paths
    monkeypatch.setattr(paths, 'DB', path.replace(chr(92), '/'))   # store.connect(readonly=True) opens paths.DB
    from shotokan import cli
    cli.main(['findings', 'recount', '--by-patch'])
    out = capsys.readouterr().out
    assert out.startswith('# Findings recount by patch') and '### 20990301 (era one) to 20990201 (era two)' in out
