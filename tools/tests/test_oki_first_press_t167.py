"""The oki string's first press and its real meaty timing (T-167, grilled 2026-12-21). Synthetic frames only (ADR 0006).

Q1 the kind of an oki string's first real press is 'first press' (it was 'meaty' whatever the timing: a late dive kick read
   as a meaty beaten by a reversal); stored rows are renamed by the migration, old analyzer output on a re-store too.
Q2 the first press carries wake_active (first active frame - the defender's first free frame; first active = the press's
   first frame + wiki startup - 1) and meaty (active on or before that frame and still active on it).
Q3 only a first press active within OKI_WINDOW (12) frames of the first free frame is oki: a later one drops the string,
   the wake-up keeps no string and the presses stay free for pressure strings / pokes.
"""
import glob, importlib.util, os

import pytest

import shared_core_turns as T

IDLE, HP2, LK5, DIVE = 1, 100, 101, 1022
NAMES = {IDLE: 'BAS_STD_Loop', HP2: '2HP', LK5: '5LK', DIVE: 'Cannon Strike (dive kick) (H)'}
FD = {'frames': {'2HP': [10, 4, 15], '5LK': [5, 3, 12]}}   # [startup, active, recovery], as frame_data\<char>.json
W = 50                                                       # the defender's first frame out of GETUP


def frames(presses, n=140, wake=W):
    """Attacker p1 idle except presses [(first frame, action id, frames)]; defender p2 down until wake, then standing.
    Nothing connects (no hits, no blockstun), so every press whiffs."""
    fr = []
    for k in range(n):
        st, aid, af = 'FOOTWORK', IDLE, 0
        for p, a, ln in presses:
            if p <= k < p + ln: st, aid, af = 'ATCK', a, k - p
        fr.append(dict(i=k + 1, round=0, round_timer=90,
                       p1=dict(act_st_name=st, action_id=aid, action_frame=af, blockstun=0, posX=0.0),
                       p2=dict(act_st_name='DOWN' if k < wake - 20 else 'GETUP' if k < wake else 'FOOTWORK', action_id=IDLE,
                               action_frame=0, blockstun=0, posX=1.0)))
    return fr


def run(presses, **kw):
    taken, wakes = {}, []
    rows = T.oki_strings(frames(presses, **kw), None, {'p1': 'A', 'p2': 'D'}, {'p1': 'Cammy', 'p2': 'Ryu'}, {'p1': 'p2', 'p2': 'p1'},
                         lambda names, side, aid: NAMES.get(aid, ''), lambda n, c: n, 'R1', [], lambda c: FD,
                         lambda a, b: False, lambda c, lab: None, taken, wakes)
    return rows, wakes, taken


def first(rows):
    return next(r for r in rows if r['kind'] == T.FIRST_PRESS)


# ---------------------------------------------------------------- Q1 rename
def test_first_press_kind_is_first_press_not_meaty():
    rows, _, _ = run([(W - 9, HP2, 29)])
    assert [r['kind'] for r in rows] == ['first press']          # before T-167: 'meaty'
    assert T.FIRST_PRESS == 'first press'


def test_frame_kill_then_first_press():
    rows, _, _ = run([(20, LK5, 19), (W - 9, HP2, 29)])         # 5LK whiffs while the defender is down: a frame kill
    assert [r['kind'] for r in rows] == ['frame kill', 'first press']
    assert rows[0]['wake_active'] is None and rows[1]['wake_active'] == 0


def test_legacy_output_renamed_on_restore():
    rows = T.legacy_kinds([dict(kind='meaty'), dict(kind='blockstring')])
    assert [r['kind'] for r in rows] == ['first press', 'blockstring']


def test_followups_leave_the_first_press_out():
    """A first press after a frame kill is idx 2; it is not a follow-up (the old filter left out 'meaty', not 'first press')."""
    rows = [dict(attacker='A', game_id='R1', string_no=1, idx=1, kind='frame kill', result='whiff', damage=0, hit_kind=None),
            dict(attacker='A', game_id='R1', string_no=1, idx=2, kind='first press', result='blocked', damage=0, hit_kind=None, meaty=1,
                 wake_active=0)]
    m = T.metrics(rows, [], 'A')
    assert m['oki_followups'] == 0 and m['oki_strings'] == 1
    assert (m['oki_first_timed'], m['oki_meaty']) == (1, 1)


def test_migration_renames_stored_rows(tiny_db):
    con, _ = tiny_db
    con.execute('PRAGMA foreign_keys = OFF')   # no sets row needed for this check
    con.execute("INSERT INTO oki_strings (set_key, replay_id, string_no, idx, move, kind) VALUES ('S', 'R', 1, 1, '2HP', 'meaty')")
    con.execute("INSERT INTO oki_strings (set_key, replay_id, string_no, idx, move, kind) VALUES ('S', 'R', 1, 2, '5LP', 'blockstring')")
    path = glob.glob(os.path.join(os.path.dirname(T.__file__), 'shotokan', 'store', 'migrations', '*_t167_first_press.py'))[0]
    spec = importlib.util.spec_from_file_location('m_t167', path); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    mod.up(con)
    assert [k for (k,) in con.execute('SELECT kind FROM oki_strings ORDER BY idx')] == ['first press', 'blockstring']
    cols = {r[1] for r in con.execute('PRAGMA table_info(oki_strings)')}
    assert {'wake_active', 'meaty'} <= cols


# ---------------------------------------------------------------- Q2 timing
def test_meaty_press_active_on_the_first_free_frame():
    rows, _, _ = run([(W - 9, HP2, 29)])                         # 2HP (10f) from W-9: active on W
    r = first(rows)
    assert (r['wake_active'], r['meaty']) == (0, 1)


def test_press_active_before_and_still_active_is_meaty():
    rows, _, _ = run([(W - 11, HP2, 29)])                        # active W-2 .. W+1 (4 active frames)
    assert (first(rows)['wake_active'], first(rows)['meaty']) == (-2, 1)


def test_press_over_before_the_wake_up_is_not_meaty():
    rows, _, _ = run([(W - 15, HP2, 29)])                        # active W-6 .. W-3: over before the defender is up
    assert (first(rows)['wake_active'], first(rows)['meaty']) == (-6, 0)


def test_late_first_press_inside_window_is_oki_not_meaty():
    rows, wakes, taken = run([(W, HP2, 29)])                     # active W+9
    r = first(rows)
    assert (r['wake_active'], r['meaty']) == (9, 0)
    assert wakes[0]['string_no'] == 1 and taken['p1'] == {W}


def test_wake_timing_rules():
    assert T.wake_timing(41, 50, 10, 4) == (0, 1)
    assert T.wake_timing(41, 50, 10, None) == (0, 1)             # no active count: active on or before W is enough
    assert T.wake_timing(45, 50, 5, None, throw=True) == (-1, None)   # a throw keeps its timing, no meaty verdict
    assert T.wake_timing(41, 50, None, 4) == (None, None)        # unknown startup: not timed


# ---------------------------------------------------------------- Q3 the 12-frame window
def test_late_first_press_is_not_oki():
    """A press starting W+10 (active W+19) was an oki string before T-167 (presses up to W+30 opened one)."""
    rows, wakes, taken = run([(W + 10, HP2, 29)])
    assert rows == []
    assert wakes[0]['string_no'] is None                         # the wake-up counts as not pressed on
    assert taken.get('p1', set()) == set()                       # free for pressure strings / pokes


@pytest.mark.parametrize('start, kept', [(W + 3, True), (W + 4, False)])   # active W+12 is oki, W+13 isn't
def test_window_cutoff_at_twelve_frames(start, kept):
    rows, wakes, _ = run([(start, HP2, 29)])
    assert bool(rows) is kept
    if kept: assert first(rows)['wake_active'] == T.OKI_WINDOW == 12


def test_window_is_one_constant():
    rows = [dict(kind='first press', wake_active=13)]
    assert T.in_oki_window(rows) is False and T.in_oki_window(rows, window=13) is True
    assert T.in_oki_window([dict(kind='first press', wake_active=None)]) is True   # untimed (unknown startup): kept


def test_later_strings_keep_their_numbers():
    """A dropped wake-up doesn't use up a string number: the next oki string is still string 1."""
    fr = frames([(W + 10, HP2, 29)], n=260)
    for k in range(150, 260):                                    # a second knockdown: down to 180, up from 200
        fr[k]['p2']['act_st_name'] = 'DOWN' if k < 180 else 'GETUP' if k < 200 else 'FOOTWORK'
    for k in range(191, 220):
        fr[k]['p1'].update(act_st_name='ATCK', action_id=HP2, action_frame=k - 191)
    taken, wakes = {}, []
    rows = T.oki_strings(fr, None, {'p1': 'A', 'p2': 'D'}, {'p1': 'Cammy', 'p2': 'Ryu'}, {'p1': 'p2', 'p2': 'p1'},
                         lambda names, side, aid: NAMES.get(aid, ''), lambda n, c: n, 'R1', [], lambda c: FD,
                         lambda a, b: False, lambda c, lab: None, taken, wakes)
    assert [w['string_no'] for w in wakes] == [None, 1]
    assert [(r['string_no'], r['wake_active'], r['meaty']) for r in rows] == [(1, 0, 1)]


# ---------------------------------------------------------------- startup source: the wiki, else the measured reference
def _move_frames(tmp_path):
    import json
    mv = lambda i, su, few=False, ac=None: dict(id=i, fields=dict(startup=dict(value=su, few=few), **({'active': dict(value=ac)} if ac else {})))
    p = tmp_path / 'move_frames.json'
    p.write_text(json.dumps({'characters': {'Cammy': {'20261013': [mv(DIVE, 14)], '20261217': [mv(DIVE, 13), mv(7, 9, few=True)]}}}))
    return str(p)


def test_measured_reference_newest_patch_not_few(tmp_path):
    p = _move_frames(tmp_path)
    assert T.measured_frames('Cammy', DIVE, p) == (13, None)      # the newer patch wins
    assert T.measured_frames('Cammy', 7, p) == (None, None)       # a startup marked few isn't used
    assert T.measured_frames('Ryu', DIVE, p) == (None, None)
    assert T.measured_frames('Cammy', 7300000 + DIVE, p) == (13, None)   # label_capture's strength id (H): the game's id
    assert T.measured_frames('Cammy', 900000 + DIVE, p) == (13, None)    # its OD-chain id


def test_press_frames_prefers_the_wiki(monkeypatch):
    monkeypatch.setattr(T, 'measured_frames', lambda char, aid, path=None: (99, 9))
    assert T.press_frames(FD, '2HP', 'Cammy', HP2) == (10, 4)     # the wiki has it
    assert T.press_frames(FD, 'Cannon Strike (dive kick) (H)', 'Cammy', DIVE) == (99, 9)
    assert T.press_frames(FD, 'Throw attempt', 'Cammy', 5) == (5, None)


def test_late_dive_kick_is_not_oki(monkeypatch):
    """The ticket's case: a dive kick the wiki frames don't cover (measured startup 13) pressed W+2 is active W+14: not oki,
    so it can't read as a meaty beaten by the wake-up reversal. Before T-167 it opened an oki string ('meaty')."""
    monkeypatch.setattr(T, 'measured_frames', lambda char, aid, path=None: (13, None) if aid == DIVE else (None, None))
    rows, wakes, _ = run([(W + 2, DIVE, 30)])
    assert rows == [] and wakes[0]['string_no'] is None
    rows, _, _ = run([(W - 12, DIVE, 30)])                        # timed for the wake-up: active W, a meaty
    assert (first(rows)['wake_active'], first(rows)['meaty']) == (0, 1)
