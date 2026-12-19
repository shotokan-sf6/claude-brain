"""capture_extras redoes a game when its characters' labels change (T-140, 2026-12-18).

Before, capture_extras_done kept only the VERSION, so a relabel (T-78's super names, T-127's Terry / Sagat names) left
press_outcomes / fireball_rushes on the old names until someone ran `extras --force`. Now each game stores both characters'
shared_core_analyze.label_signature and a game whose signature differs (or is NULL, done before T-140) is pending again.
Synthetic rows only (tiny_db).
"""
import capture_extras as X
import shared_core_analyze as A


def _game(con, rid, c1, c2, labels):
    con.execute("insert into sets (set_key) values (?)", ('S-' + rid,))
    con.execute("insert into games (replay_id, set_key, game_no, p1_char, p2_char) values (?,?,1,?,?)", (rid, 'S-' + rid, c1, c2))
    con.execute("insert into capture_extras_done (replay_id, version, presses, rushes, done_at, labels) values (?,?,0,0,'',?)",
                (rid, X.VERSION, labels))


def _pending(con):
    return sorted(g[1] for g in X.pending(con, everything=True))


def test_relabel_makes_only_that_characters_games_pending(tiny_db, monkeypatch):
    con, _ = tiny_db
    _game(con, 'GAME1', 'Terry', 'Ryu', X.labels_of('Terry', 'Ryu'))
    _game(con, 'GAME2', 'Cammy', 'Ryu', X.labels_of('Cammy', 'Ryu'))
    assert _pending(con) == []
    terry = [(k, 'Renamed Burn' if k == 'SP4_EX' else lab) for k, lab in A.CHAR_SPECIALS['Terry']]
    monkeypatch.setitem(A.CHAR_SPECIALS, 'Terry', terry)
    assert _pending(con) == ['GAME1']   # the old code read only the VERSION: nothing pending


def test_games_done_before_the_signature_are_pending(tiny_db):
    con, _ = tiny_db
    _game(con, 'GAME3', 'Sagat', 'Ken', None)
    assert _pending(con) == ['GAME3']
    assert X.pending(con, everything=True, replay_ids={'OTHER'}) == []


def test_signature_is_per_character_and_stable():
    assert A.label_signature('Terry') == A.label_signature('Terry')
    assert A.label_signature('Terry') != A.label_signature('Sagat')
    assert X.labels_of('Terry', 'Ryu') == A.label_signature('Terry') + ',' + A.label_signature('Ryu')
