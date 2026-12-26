"""T-105 (shog 2026-12-18, grill P2 / P4): combo route libraries per patch.

A route keeps counting after a patch, marked stale ("not seen since the patch": might have changed), until it is seen on
the new patch; a set is judged against the routes of its own patch (a route seen only on a later patch doesn't apply);
the lethal check stores route_patch / route_stale on a missed lethal; the punish starter check and the 2MK~Drive Rush
break-even read the same per-patch view. Synthetic data only: a made-up character, made-up players and set keys.
"""
import json

import pytest

OLD, NEW, LATER = '20261013', '20261217', '20990101'   # two seeded SF6 patch versions and one the file doesn't know
CHAR = 'Testchar'


# ---------------------------------------------------------------- combo_library.build

def _players(con):
    con.execute("INSERT OR IGNORE INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")


def _seed_combos(con):
    """Three routes from 5HP, midscreen: A on the old patch only, B on both, C on the new patch only."""
    _players(con)
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('S-old', '2026-12-01'), ('S-new', '2026-12-18')")
    con.execute(f"INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char, patch) VALUES "
                f"('G-old', 'S-old', 1, 1, 2, '{CHAR}', 'Other', '{OLD}'), ('G-new', 'S-new', 1, 1, 2, '{CHAR}', 'Other', '{NEW}')")
    uses = [('5HP > A', 'G-old', 1000), ('5HP > A', 'G-old', 1100),
            ('5HP > B', 'G-old', 2000), ('5HP > B', 'G-old', 2000), ('5HP > B', 'G-new', 1500),
            ('5HP > C', 'G-new', 3000), ('5HP > C', 'G-new', 3200)]
    for i, (route, rid, dmg) in enumerate(uses, 1):
        sk = 'S-old' if rid == 'G-old' else 'S-new'
        con.execute("INSERT INTO hits (hit_id, set_key, replay_id, attacker_id, victim_id, attacker_char, damage, starter, hit_kind) "
                    "VALUES (?,?,?,1,2,?,?,'5HP','clean hit')", (i, sk, rid, CHAR, dmg))
        con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, attacker_id, attacker_char, route, killed, corner_dist_start, dist_start) "
                    "VALUES (?,?,?,1,?,?,0,5.0,1.0)", (i, sk, rid, CHAR, route))
    con.commit()


def test_build_writes_patches_per_route(tiny_db, tmp_path):
    import combo_library as CL
    con, _ = tiny_db
    _seed_combos(con)
    d = json.load(open(CL.build(con, CHAR, 2, out_dir=str(tmp_path)), encoding='utf-8'))
    assert d['patch_order'].index(OLD) < d['patch_order'].index(NEW)
    r = {x['route']: x for x in d['seen']}
    assert r['5HP > A']['patches'] == {OLD: 2} and 'by_patch' not in r['5HP > A']
    assert r['5HP > C']['patches'] == {NEW: 2}
    b = r['5HP > B']
    assert b['patches'] == {OLD: 2, NEW: 1}
    assert b['by_patch'][OLD]['damage']['clean hit']['median'] == 2000
    assert b['by_patch'][NEW]['damage']['clean hit']['median'] == 1500
    assert b['damage']['clean hit']['n'] == 3   # the pooled fields keep every use


# ---------------------------------------------------------------- the per-patch view

def _route(route, patches, dmg=5000, by_patch=None, **kw):
    r = dict(route=route, starter='5HP', position='midscreen', drive=0, super=0, stocks=0, seen=sum(patches.values()) if patches else 2,
             killed=1, damage={'clean hit': dict(n=2, best=dmg, median=dmg)}, best=dmg, max_dist=2.0, oki=None, **kw)
    if patches is not None:
        r['patches'] = patches
    if by_patch:
        r['by_patch'] = by_patch
    return r


LIB = [
    _route('5HP > A', {OLD: 2}),
    _route('5HP > B', {OLD: 2, NEW: 1}, dmg=4000,
           by_patch={OLD: dict(seen=2, killed=1, best=6000, damage={'clean hit': dict(n=2, best=6000, median=6000)}, flagged={}, max_dist=2.0),
                     NEW: dict(seen=1, killed=0, best=3000, damage={'clean hit': dict(n=1, best=3000, median=3000)}, flagged={}, max_dist=1.5)}),
    _route('5HP > C', {NEW: 2}),
    _route('5HP > Hand', None),   # hand-added: no patch data
]


@pytest.fixture
def lib(monkeypatch):
    import lethal_check as LC
    monkeypatch.setattr(LC, '_raw', {CHAR: (LIB, [OLD, NEW])})
    monkeypatch.setattr(LC, '_lib', {})
    monkeypatch.setattr(LC, '_links', {})
    return LC


def test_new_patch_keeps_old_routes_marked_stale(lib):
    v = {r['route']: r for r in lib.library(CHAR, NEW)}
    assert set(v) == {'5HP > A', '5HP > B', '5HP > C', '5HP > Hand'}
    assert v['5HP > A']['stale'] is True and v['5HP > A']['basis'] == OLD          # not seen since the patch
    assert v['5HP > B']['stale'] is False and v['5HP > B']['damage']['clean hit']['median'] == 3000   # the new patch's numbers
    assert v['5HP > C']['stale'] is False
    assert 'stale' not in v['5HP > Hand']                                          # hand routes count everywhere, unmarked


def test_old_set_judged_against_its_own_patch(lib):
    v = {r['route']: r for r in lib.library(CHAR, OLD)}
    assert '5HP > C' not in v                                                      # only seen after the patch
    assert v['5HP > B']['damage']['clean hit']['median'] == 6000 and v['5HP > B']['stale'] is False
    assert v['5HP > A']['stale'] is False


def test_patch_newer_than_the_file_marks_everything_stale(lib):
    v = {r['route']: r for r in lib.library(CHAR, LATER)}
    assert all(v[k]['stale'] for k in ('5HP > A', '5HP > B', '5HP > C'))
    assert v['5HP > B']['basis'] == NEW


def test_no_patch_is_the_pooled_library(lib):
    assert lib.library(CHAR) == LIB and lib.library(CHAR, None) == LIB


# ---------------------------------------------------------------- the lethal check stores the patch of the suggested route

def _seed_lethal(con, set_key, rid, patch, hit_id):
    _players(con)
    con.execute("INSERT INTO sets (set_key, played_date) VALUES (?, '2026-12-18')", (set_key,))
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char, patch) VALUES (?,?,1,1,2,?, 'Other', ?)",
                (rid, set_key, CHAR, patch))
    con.execute("INSERT INTO hits (hit_id, set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, damage, starter, hit_kind) "
                "VALUES (?,?,?,1,50,1,2,?,800,'5HP','clean hit')", (hit_id, set_key, rid, CHAR))
    # 5HP alone with 4500 life left: only a 5000 route kills (A on the old patch, C on the new; B is 3000 / 6000 by patch)
    con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, attacker_id, attacker_char, route, drive_before, super_before, victim_hp_before, "
                "killed, corner_dist_start, dist_start) VALUES (?,?,?,1,?, '5HP > X', 6, 0, 4500, 0, 5.0, 1.0)", (hit_id, set_key, rid, CHAR))
    con.commit()


def _missed(con, set_key):
    return con.execute('SELECT lethal_route, route_patch, route_stale FROM lethal_chances WHERE set_key = ?', (set_key,)).fetchall()


def test_lethal_check_flags_a_stale_route(lib, tiny_db):
    con, _ = tiny_db
    _seed_lethal(con, 'S-new', 'G-new', NEW, 1)
    lib.check(con, ['S-new'], commit=False)
    # A (stale), C and Hand all kill at the same cost and proof; the first in library order is suggested, with its patch
    assert _missed(con, 'S-new') == [('5HP > A', OLD, 1)]


def test_lethal_check_old_set_ignores_later_routes(lib, tiny_db, monkeypatch):
    import lethal_check as LC
    con, _ = tiny_db
    only_new = [_route('5HP > C', {NEW: 2})]
    monkeypatch.setattr(LC, '_raw', {CHAR: (only_new, [OLD, NEW])})
    _seed_lethal(con, 'S-old', 'G-old', OLD, 1)
    _seed_lethal(con, 'S-new', 'G-new', NEW, 2)
    LC.check(con, ['S-old', 'S-new'], commit=False)
    assert _missed(con, 'S-old') == []                                   # C didn't exist on the old patch
    assert _missed(con, 'S-new') == [('5HP > C', NEW, 0)]


def test_lethal_check_stale_route_stored(tiny_db, monkeypatch):
    import lethal_check as LC
    con, _ = tiny_db
    monkeypatch.setattr(LC, '_raw', {CHAR: ([_route('5HP > A', {OLD: 2})], [OLD, NEW])})
    monkeypatch.setattr(LC, '_lib', {}); monkeypatch.setattr(LC, '_links', {})
    _seed_lethal(con, 'S-new', 'G-new', NEW, 1)
    _seed_lethal(con, 'S-untagged', 'G-untagged', None, 2)
    LC.check(con, ['S-new', 'S-untagged'], commit=False)
    assert _missed(con, 'S-new') == [('5HP > A', OLD, 1)]                # might have changed
    assert _missed(con, 'S-untagged') == [('5HP > A', None, None)]       # untagged game: pooled library, no mark


# ---------------------------------------------------------------- punish starters read the same view

def test_punish_starter_values_by_patch(lib):
    from shotokan import punish as P
    old = P.starter_values(CHAR, 'midscreen', 6, 0, 0, None, OLD)
    new = P.starter_values(CHAR, 'midscreen', 6, 0, 0, None, NEW)
    assert old['5HP'] == (6000, '5HP > B')          # B's old-patch damage; C isn't there yet
    assert new['5HP'][0] == 5000                    # A (stale) / C / Hand at 5000 beat B's new 3000 (one use: no value)


# ---------------------------------------------------------------- 2MK~Drive Rush break-even per patch

BE = {'_note': '', 'Testchar': dict(rate=0.5, be_damage=0.3, be_margin=0.5, attempts=100, bar=250, d_hit=1000, d_block=100),
      '_patch_order': [OLD, NEW],
      '_patches': {OLD: {'Testchar': dict(rate=0.4, be_damage=0.2, be_margin=0.4, attempts=80, bar=250, d_hit=900, d_block=100)}}}


def test_drc_for_patch():
    from shotokan import drc as D
    e, basis, stale = D.for_patch(BE, CHAR, OLD)
    assert e['be_damage'] == 0.2 and basis == OLD and not stale
    e, basis, stale = D.for_patch(BE, CHAR, NEW)
    assert e['be_damage'] == 0.2 and basis == OLD and stale           # too few cancels since the patch: might have changed
    assert D.for_patch(BE, CHAR, None) == (BE[CHAR], None, False)     # no patch: pooled
    assert D.for_patch(BE, 'Nobody', NEW) == (None, None, False)


def test_drc_breakeven_writes_patch_entries(monkeypatch):
    from shotokan import drc as D
    row = lambda be: dict(char=CHAR, rate=0.5, be_damage=be, be_margin=be + 0.2, attempts=50, bar=250, d_hit=1000, d_block=100)
    res = dict(rows=[row(0.3)], exclude=[], min_cancels=20, only=None,
               _data=dict(patch={'S1': OLD, 'S2': NEW, 'S3': 'mixed'}, patch_order=[OLD, NEW]))
    seen = []

    def fake_model(con, exclude=(), min_cancels=20, _data=None, only=None):
        seen.append(only.version)
        assert ('S1', 1) in only if only.version == OLD else ('S2', 1) in only
        assert ('S3', 1) not in only                                   # a mixed set counts only in the pooled model
        return dict(rows=[row(0.2 if only.version == OLD else 0.25)])
    monkeypatch.setattr(D, 'model', fake_model)
    monkeypatch.setattr(D, '_note', lambda res: '')
    out = D.breakeven(res)
    assert out[CHAR]['be_damage'] == 0.3                               # pooled entry kept for older readers
    assert out['_patch_order'] == [OLD, NEW] and seen == [OLD, NEW]
    assert out['_patches'][OLD][CHAR]['be_damage'] == 0.2 and out['_patches'][NEW][CHAR]['be_damage'] == 0.25
