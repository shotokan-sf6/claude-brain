"""T-239 (shog 2026-12-25): an okizeme hit gives a link what a Drive Rush would (the meaty button recovers sooner), but not a cancel,
a Drive Rush cancel or a target combo: those start at contact, so they get what the hit type gives. After a raw Drive Rush or
perfect parry everything gets +4. One rule for the lethal check, the efficiency table and the combo sheets. No okizeme hit is
evidence for what an opening needs.
Synthetic data only: test_link_needs_t238's made-up character.
"""
import pytest

import combo_efficiency as CE
from test_link_needs_t238 import CHAR, _combo, _seed, frames, uses   # noqa: F401  frames: autouse here too

CANCEL, LINK, TARGET = '2MP > Charge (H)', '2MP > 5HP', '2MP > Late Hitter (2MP~LK)'   # need a punish counter, a punish counter, a counter hit
RUSH = '2MP > DRC > 5HP'   # never seen: needs a punish counter (T-63)


def _works(route, kind, situation='oki', rush=False, starter='2MP'):
    return CE.Links(CHAR).works(route, *CE.start_cond(starter, kind, situation, rush))


def test_the_routes_used_here():
    links = CE.Links(CHAR)
    assert [CE.link_frames(CHAR, r) for r in (CANCEL, LINK, TARGET)] == [('cancel', 4), ('link', 4), ('target', 1)]
    assert [links.need(r) for r in (CANCEL, LINK, TARGET)] == ['PC', 'PC', 'CH']


@pytest.mark.parametrize('kind', ['clean hit', 'counter hit', 'punish counter'])
def test_a_meaty_covers_a_link_on_any_hit(kind):
    assert _works(LINK, kind)
    assert _works(LINK, kind, situation='neutral') == (kind == 'punish counter')


def test_a_cancel_on_a_meaty_gets_what_the_hit_type_gives():
    assert not _works(CANCEL, 'clean hit') and not _works(CANCEL, 'counter hit') and _works(CANCEL, 'punish counter')
    assert _works('2MP > Charge (M)', 'clean hit')                                  # a natural cancel still is


def test_a_target_combo_on_a_meaty_too():
    assert not _works(TARGET, 'clean hit') and _works(TARGET, 'counter hit')


@pytest.mark.parametrize('route', [RUSH, '2MP > DRC (burnout) > 5HP'])
def test_a_drive_rush_cancel_on_a_meaty_too(route):
    assert not _works(route, 'clean hit') and not _works(route, 'counter hit') and _works(route, 'punish counter')
    links = CE.Links(CHAR, {RUSH: uses(ch=1, pc=5)})                                # one counter hit seen: enough
    assert links.works(route, 'CH', True) and not links.works(route, 'natural', True)
    assert CE.Links(CHAR, {RUSH: uses(5, 0, 5)}).works(route, 'natural', True)


def test_a_rush_from_a_parry_after_the_first_hit_keeps_the_meaty():
    assert not CE.at_contact(CHAR, '2MP > DR > 5HP') and CE.at_contact(CHAR, RUSH) and not CE.at_contact(CHAR, '2MP')


def test_a_rush_first_covers_everything_and_jump_ins_nothing():
    for r in (CANCEL, LINK, TARGET, RUSH):
        assert _works(r, 'clean hit', rush=True) and _works(r, 'clean hit', situation='neutral', rush=True)
        assert not _works(r, 'punish counter', starter='j.HK')                      # as a clean hit, oki or not


def test_what_the_frame_data_cant_tell_keeps_the_meaty():
    k = 'Mystery Kick (L) > 2MP'
    links = CE.Links(CHAR, {k: uses(pc=20)})
    assert links.need(k) == 'PC' and links.works(k, 'natural', True) and not links.works(k, 'natural')


def test_one_answer_per_hit_whatever_was_asked_before():
    links = CE.Links(CHAR)
    assert links.works(CANCEL, 'PC', True) and not links.works(CANCEL, 'natural', True) and links.works(CANCEL, 'DR/meaty')


# ---------------------------------------------------------------- the lethal check

def _route(route, dmg, sup=0, drive=0):
    return dict(route=route, starter='2MP', position='midscreen', max_dist=2.0, super=sup, drive=drive, seen=5, killed=0,
                damage={'clean hit': dict(n=5, median=dmg)}, flagged={})


@pytest.fixture
def library(monkeypatch):
    import lethal_check as LC
    monkeypatch.setattr(LC, '_raw', {CHAR: ([_route(CANCEL, 3000), _route(LINK, 2800, drive=2), _route(TARGET, 1500)], [])})
    monkeypatch.setattr(LC, '_uses', {CHAR: {}})
    for c in ('_lib', '_links'): monkeypatch.setattr(LC, c, {})
    return LC


def _lethal(LC, con, *hits):
    """{hit_id: the route the check suggests}: 2MP alone, with the victim on this much life; hits = (id, kind, life, _combo's options)."""
    for i, kind, hp, kw in hits:
        _combo(con, i, route='2MP', kind=kind, **kw)
        con.execute('UPDATE combo_routes SET drive_before = 6, super_before = 0, victim_hp_before = ? WHERE hit_id = ?', (hp, i))
    LC.check(con, ['S'], commit=False)
    return dict(con.execute('SELECT hit_id, lethal_route FROM lethal_chances'))


def test_lethal_check_on_okizeme_hits(tiny_db, library):
    con, _ = tiny_db
    _seed(con)
    oki = dict(situation='oki')
    got = _lethal(library, con,
                  (1, 'counter hit', 2500, oki),                                    # the cheapest route is a cancel it can't make: the link still kills
                  (2, 'punish counter', 2500, oki),
                  (3, 'counter hit', 2900, oki),                                    # only the cancel does enough: no lethal
                  (4, 'counter hit', 2900, dict(situation='oki', rnd=2, timer=49)),  # right after a raw Drive Rush
                  (5, 'counter hit', 2900, dict(situation='oki', rnd=2, timer=38)),  # right after a perfect parry
                  (6, 'counter hit', 1200, oki), (7, 'clean hit', 1200, oki),       # the target combo needs a counter hit
                  (8, 'counter hit', 2500, {}))                                     # not oki: neither
    assert got == {1: LINK, 2: CANCEL, 4: CANCEL, 5: CANCEL, 6: TARGET, 7: LINK}


def test_lethal_check_drops_a_drive_rush_cancel_the_hit_doesnt_allow(tiny_db, library, monkeypatch):
    con, _ = tiny_db
    _seed(con)
    monkeypatch.setattr(library, '_raw', {CHAR: ([_route(RUSH, 3000, drive=3), _route(LINK, 2800, drive=4)], [])})
    oki = dict(situation='oki')
    got = _lethal(library, con, (1, 'counter hit', 2500, oki), (2, 'counter hit', 2900, oki), (3, 'punish counter', 2900, oki),
                  (4, 'counter hit', 2900, dict(situation='oki', rnd=2, timer=49)))
    assert got == {1: LINK, 3: RUSH, 4: RUSH}


@pytest.mark.parametrize('route, unspent', [
    ('2MP > Charge (M) > SA1 Test Super', 0), ('2MP > SA2', 0), ('2MP > Charge (H) > SA3 Test Super', 0), ('2MP > Critical Art (Test Super)', 0),
    ('2MP > CA', 0), ('2MP > Super 2', 0), ('2MP > Charge (M)', 1), ('2MP > SAFE Kick', 1), ('2MP', 1), (None, 1)])
def test_super_unspent_only_when_the_route_taken_spent_none(library, route, unspent):
    """The pattern held two backspace characters where a word boundary was meant, so every such miss counted as unspent."""
    assert library.super_unspent(route, '2MP > SA3 Test Super', 3) == bool(unspent)
    assert not library.super_unspent(route, '2MP > Charge (M)', 0)                  # the killing route has no super either


def test_no_stray_control_characters_in_the_scripts():
    import glob, os, re
    root = os.path.dirname(os.path.abspath(CE.__file__))
    files = [f for f in glob.glob(os.path.join(root, '**', '*.py'), recursive=True)]
    assert len(files) > 20
    assert [os.path.relpath(f, root) for f in files if re.search(rb'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', open(f, 'rb').read())] == []


def test_the_combos_own_drive_rush_cancel_is_no_rush_first(tiny_db, library):
    con, _ = tiny_db
    _seed(con)
    con.execute("INSERT INTO events (set_key, replay_id, round, round_timer, player_id, type, note) "
                "VALUES ('S', 'G-new', 1, 60, 1, 'combo drive rush cancel', 'from 2MP; 900 damage in the next 1.5s')")   # after the hit, in its second
    assert _lethal(library, con, (1, 'counter hit', 2900, dict(situation='oki'))) == {}


# ---------------------------------------------------------------- the evidence

def test_no_okizeme_hit_is_evidence_for_what_an_opening_needs(tiny_db):
    """A clean hit on someone still getting up or jumping doesn't prove the route works in neutral."""
    con, _ = tiny_db
    _seed(con)
    routes = (CANCEL, LINK, TARGET, RUSH, '2MP > DR > 5HP')
    for i, r in enumerate(routes, 1):
        for j, kind in enumerate(CE.LINK_KINDS): _combo(con, 10 * i + j, route=r, kind=kind, situation='oki')
    assert CE.link_uses(con) == {}
    _combo(con, 1, route=CANCEL, kind='counter hit')
    assert CE.link_uses(con) == {CHAR: {CANCEL: {'counter hit': 1}}}


def test_the_efficiency_table_reads_the_same_condition(tiny_db, monkeypatch):
    con, _ = tiny_db
    _seed(con)
    want = {}
    for i, (route, kind, kw, cond) in enumerate((
            (CANCEL, 'counter hit', dict(situation='oki'), 'CH'), (CANCEL, 'clean hit', dict(situation='oki'), 'natural'),
            (TARGET, 'punish counter', dict(situation='oki'), 'PC'), (LINK, 'clean hit', dict(situation='oki'), 'DR/meaty'),
            (CANCEL, 'counter hit', dict(situation='oki', rnd=2, timer=49), 'DR/meaty'), (CANCEL, 'counter hit', {}, 'CH'),
            (RUSH + ' > 2MP', 'counter hit', dict(situation='oki'), 'CH'),
            ('j.HK > 5HP', 'clean hit', dict(situation='oki'), 'jump-in')), 1):
        _combo(con, i, route=route, kind=kind, **kw); want[i] = cond
    con.execute('UPDATE combo_routes SET carry = 0, back_dist_start = 5, back_dist_end = 5')
    monkeypatch.setattr(CE, 'calibrate', lambda con: ({}, {k: 0 for k in (None, 0, 1, 2, 3, 4)}, 1, 1, {}))   # needs a real database
    _, rows, _ = CE.build(con)
    assert {r['hit_id']: r['cond'] for r in rows} == want


def test_light_confirms_still_leave_okizeme_out(library):
    row = lambda sit: ('S', 'G', 1, 1, 60, '5LP', 'counter hit', sit, CHAR, '5LP', 6, 0, 5.0, 1.0, None, None)
    library._raw[CHAR][0].append(dict(_route('5LP > Charge (L)', 1000), starter='5LP'))
    assert library.light_confirm(row('neutral'), set()) == ('counter hit', False, True, False)   # needs a counter hit
    assert library.light_confirm(row('oki'), set()) is None and library.light_confirm(row('neutral'), {('G', 1, 1, 61)}) is None
