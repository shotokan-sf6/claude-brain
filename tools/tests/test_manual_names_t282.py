"""T-282: a player named like an ordinary word, a character or a move doesn't block the publish or blank that word in the
manual; every other player name is still replaced and still reported."""
import re

import pytest
from shotokan import manual as M

WORDS = ['Copy', 'Four', 'Loose', 'Over', 'Space', '+2 on block', 'Alex', 'Sagat', 'Hooligan', 'Omega', 'Power', 'Pursuit',
         'Cancel', 'Devil', 'Early', 'Element', 'Mirror', 'Silent', 'Snake']  # T-319


@pytest.fixture
def names(tmp_path, monkeypatch):
    """A database whose players carry those words as names, and one real name."""
    import sqlite3
    db = tmp_path / 'names.db'; con = sqlite3.connect(db)
    con.execute('CREATE TABLE players (name TEXT)'); con.execute('CREATE TABLE player_names (name TEXT)')
    con.executemany('INSERT INTO players VALUES (?)', [(w,) for w in WORDS + ['Zorblax']]); con.commit(); con.close()
    monkeypatch.setattr(M.paths, 'DB', str(db)); monkeypatch.setattr(M, '_NAMES', None)
    yield
    M._NAMES = None


@pytest.mark.parametrize('word', WORDS)
def test_plain_words_stay(names, word):
    line = f'x {word} own wake-ups'
    red = set()
    assert M.sanitize(line, red) == line and not red
    assert M.leak_check({'m': line}) == []


def test_a_player_name_is_still_caught(names):
    red = set()
    assert M.sanitize('Zorblax blocks', red) == '[player] blocks' and red == {'Zorblax'}
    assert any('player name: Zorblax' in p for p in M.leak_check({'m': 'Over Zorblax blocks'}))
