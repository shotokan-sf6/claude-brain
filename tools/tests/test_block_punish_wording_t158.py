"""T-158 (shog, 2026-12-20): readers see "block punishes", never "close punishes" / "close block punishes" / "close punish
windows", so it reads clearly against "whiff punishes"; ranged (mid) block punish windows stay internal and a review names
them only as a leak. Metric ids stay as they were (no migration).

1. The registry labels: no reader-facing label says "close punish"; the close counters read "Block punish ..."; both
   meanings carry the glossary definitions; the mid labels are unchanged.
2. quick_review_reads: the mid-range leak (mid_punish_leak / the 'Unsafe moves at range not punished' habit) at 5+
   windows with at most 1 in 10 punished, from the _mv counters when the set has them.
Synthetic players only.
"""
import collections as C
import re

import pytest

import quick_review_reads as Q
from shotokan import metrics as M

ME, OPP = 'P1-Test', 'P2-Test'


# ---- 1. labels -----------------------------------------------------------------------------------------------------------

def test_no_registry_label_says_close_punish():
    bad = [m.key for m in M.ALL if re.search(r'close (block[- ])?punish', m.label, re.I)]
    assert bad == []          # old: close_punish_pct, close_punish_mv_pct, punish_windows_close, punish_windows_close_mv


def test_close_counters_read_block_punishes():
    assert M.get('close_punish_pct').label == 'Block punishes: windows punished, stand-still (%)'
    assert M.get('close_punish_mv_pct').label == 'Block punishes: windows punished, with movement (%)'
    assert M.get('punish_windows_close').label == 'Block punish windows (stand-still)'
    assert M.get('punish_windows_close_mv').label == 'Block punish windows (with movement)'
    assert M.get('punish_close').key == 'close_punish_pct'   # the old alias still resolves: ids unchanged


def test_meanings_carry_the_glossary():
    assert 'blocked and is unsafe on block' in M.get('close_punish_pct').meaning
    assert 'missed completely (15+ frame recovery)' in M.get('whiff_punish_pct').meaning


def test_mid_labels_unchanged_and_marked_internal():
    assert M.get('mid_punish_pct').label == 'Mid punish windows punished, stand-still (%)'
    assert M.get('mid_punish_mv_pct').label == 'Mid punish windows punished, with movement (%)'
    assert M.get('punish_windows_mid').label == 'Mid block-punish windows (stand-still)'
    for k in ('mid_punish_pct', 'mid_punish_mv_pct', 'punish_windows_mid', 'punish_windows_mid_mv'):
        assert 'Internal (T-158' in M.get(k).meaning, k


# ---- 2. the mid-range leak -----------------------------------------------------------------------------------------------

def _w(result='held', rnd=1, timer=60, game=1, note=None, still='yes', moving='yes', who=ME):
    return dict(defender=who, game_no=game, round=rnd, round_timer=timer, range='mid', result=result, check_note=note,
                reach_still=still, reach_moving=moving)


@pytest.mark.parametrize('n,got,leak', [(5, 0, True), (4, 0, False), (9, 0, True), (9, 1, False), (10, 1, True),
                                        (19, 1, True), (19, 2, False), (20, 2, True)])
def test_threshold(n, got, leak):
    assert bool(Q.mid_punish_leak({'punish_windows_mid_mv': n, 'punishes_landed_mid_mv': got})) is leak


def test_prefers_the_with_movement_counters():
    ss = {'punish_windows_mid': 2, 'punishes_landed_mid': 0, 'punish_windows_mid_mv': 6, 'punishes_landed_mid_mv': 0}
    assert Q.mid_punish_leak(ss)[:2] == (6, 0)
    assert Q.mid_punish_leak({'punish_windows_mid': 6, 'punishes_landed_mid': 0})[:2] == (6, 0)   # a set from before T-106
    assert Q.mid_punish_leak({}) is None


def test_missed_rows_follow_the_counter_rule():
    ws = [_w(), _w('punished'), _w(note='wiki disagrees (-2)'), _w(moving='no'), _w(still='no')]
    _, _, missed = Q.mid_punish_leak({'punish_windows_mid_mv': 5, 'punishes_landed_mid_mv': 0}, ws)
    assert len(missed) == 2           # held + out of reach standing still only (in reach after moving)


def test_text():
    assert Q.mid_leak_text(7, 0).startswith('Blocked 7 unsafe moves at range and punished none: a Drive Rush or long-button punish reaches them.')
    assert 'punished only 1:' in Q.mid_leak_text(12, 1)
    assert 'close' not in Q.mid_leak_text(7, 0).lower()


def _game(no, gid):
    return dict(game_id=gid, game_no=no, winner=ME, round_score='2-1', round_winners=f'{ME}, {OPP}, {ME}', played_time=None,
                p1_mr=None, p2_mr=None, p1_rank='Platinum', p2_rank='Platinum', p1=ME, p1_control='C', p2_control='C',
                set_score_after=f'{no}-0')


def _set(ss, pw):
    gs = [_game(1, 'G1')]
    s = dict(focus_games=1, opp_games=0, played_date='2026-01-01', format='FT2', note=None, games_missing=0,
             focus_char='Cammy', opp_char='Ryu', ranked=1, review='Quick')
    return dict(s=s, opp=OPP, games=gs, hits=[], ev=[], tim=[], use=[C.defaultdict(C.Counter)], prog=['1-0'], docs={}, ss=ss, pw=pw)


@pytest.fixture
def _player(monkeypatch):
    monkeypatch.setattr(Q, 'ME', ME)
    monkeypatch.setattr(Q, 'ARCH', None)


def _leak(d):
    return [h for h in d['habits'] if h['habit'] == 'Unsafe moves at range not punished']


def test_habit_in_the_generated_reads(_player):
    ss = {ME: {'punish_windows_mid_mv': 6, 'punishes_landed_mid_mv': 0}, OPP: {'punish_windows_mid_mv': 9, 'punishes_landed_mid_mv': 0}}
    pw = [_w(rnd=2, timer=40), _w(rnd=1, timer=80), _w(who=OPP)]
    d, _ = Q.build_set('Set 1', 1, 'K', _set(ss, pw))
    h = _leak(d)
    assert len(h) == 1 and h[0]['player'] == ME and h[0]['kind'] == 'Leak' and h[0]['times'] == 6
    assert h[0]['seen'] == 'G1 R1 @80; G1 R2 @40'
    assert h[0]['fix'].startswith('Blocked 6 unsafe moves at range and punished none')


def test_no_habit_when_ranged_windows_get_punished(_player):
    ss = {ME: {'punish_windows_mid_mv': 6, 'punishes_landed_mid_mv': 2}}
    d, _ = Q.build_set('Set 1', 1, 'K', _set(ss, []))
    assert not _leak(d)
    d, _ = Q.build_set('Set 1', 1, 'K', _set({}, []) | {'pw': []})   # no counters at all (older sets)
    assert not _leak(d)


def test_load_set_query_runs_on_the_schema(tiny_db):
    con, _ = tiny_db
    con.commit(); con.execute("PRAGMA foreign_keys=OFF")   # only the query's joins matter here, not a whole set row
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")
    con.execute("INSERT INTO games (replay_id, set_key, game_no) VALUES ('R1', 'K', 1)")
    con.execute("INSERT INTO punish_windows (set_key, replay_id, round, round_timer, defender_id, attacker_id, range, result, reach_moving)"
                " VALUES ('K', 'R1', 1, 70, 1, 2, 'mid', 'held', 'yes'), ('K', 'R1', 1, 60, 1, 2, 'close', 'held', 'yes')")
    rows = [dict(zip([c[0] for c in cur.description], r)) for cur in [con.execute(Q.MID_PW_SQL, ('K',))] for r in cur]
    assert [(r['defender'], r['game_no'], r['round_timer']) for r in rows] == [('P1-Test', 1, 70)]


def test_group_tables_leave_internal_metrics_out(monkeypatch):
    """T-158: a report's metric table by group (Defense) showed 'Mid punish windows punished' rows; named keys still work."""
    from shotokan.reports import sections as S
    assert {'mid_punish_pct', 'mid_punish_mv_pct'} <= M.INTERNAL
    monkeypatch.setattr(S, 'group_rows', lambda ctx, c: [])
    monkeypatch.setattr(S, 'label', lambda ctx, c: c)
    out = S.metric_table({}, group='Defense', columns=('player',))
    text = repr(out)
    assert 'Block punishes: windows punished, stand-still (%)' in text
    assert 'Mid punish windows' not in text
    out = S.metric_table({}, keys=['mid_punish_pct'], columns=('player',))
    assert 'Mid punish windows punished' in repr(out)   # asked for by name: an internal (analyst) table may still show it
