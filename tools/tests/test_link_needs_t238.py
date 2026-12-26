"""T-238 (shog 2026-12-25): what a combo's opening link needs (clean hit < counter hit < punish counter).

A button cancelled into a special is timed from the frame data (its startup against the hitstun left at the cancel), checked
against where the link has been landed; uses that can't prove a link on that hit (older captures' estimated hit types, oki,
Drive Rush, perfect parry, installs, stuns, juggles) aren't counted. Synthetic data only: a made-up character, players and sets.
"""
import json

import pytest

import combo_efficiency as CE

CHAR = 'Testchar'
#            startup, hit adv, knocks down, cancel column
HIT = {'2MP': [6, 5, False, 'Sp SA'], '5HP': [9, 2, False, 'Sp SA'], '5HK': [12, 1, False, '-'], '5LP': [4, 4, False, 'Chn Sp SA'],
       '2LP': [4, 4, False, 'Chn Sp SA'], '6HK': [18, None, True, 'Sp SA']}
#            startup, active, recovery
FRAMES = {'2MP': [6, 4, 13], '5HP': [9, 4, 18], '5HK': [12, 4, 21], '5LP': [4, 3, 7],
          '236LP': [14, 5, 24], '236MP': [20, 6, 23], '236HP': [25, 9, 27], '623HP': [7, 5, 30],
          '2MP~MK': [20, 3, 27], '2MP~LK': [22, 3, 22]}
ALIASES = {'Charge': '236?P', 'Uppercut': '623?P',
           'Two Hitter (2MP~MK)': '2MP~MK', 'Late Hitter (2MP~LK)': '2MP~LK'}


@pytest.fixture(autouse=True)
def frames(tmp_path, monkeypatch):
    """The made-up character's frame data as the wiki file; no measured or Capcom values (conftest's empty reference folder)."""
    from shotokan import framedata as FD
    (tmp_path / 'testchar.json').write_text(json.dumps(dict(character=CHAR, hit=HIT, frames=FRAMES, aliases=ALIASES)), encoding='utf-8')
    monkeypatch.setattr(CE, 'FRAME_DIR', str(tmp_path)); monkeypatch.setattr(FD, 'FRAME_DATA', str(tmp_path))
    monkeypatch.setattr(CE, '_HIT', {}); monkeypatch.setattr(CE, '_FD', {})
    FD.clear_cache()
    yield
    FD.clear_cache()


def uses(cl=0, ch=0, pc=0):
    return {k: n for k, n in zip(CE.LINK_KINDS, (cl, ch, pc)) if n}


def needs(route, links):
    return CE.Links(CHAR, links).need(route)


# ---------------------------------------------------------------- the frame data times a cancel

def test_slow_special_needs_a_punish_counter():
    # 2MP leaves 5 + 4 - 1 + 13 = 21 frames of hitstun at the cancel: the 25-frame special is 4 short
    assert CE.link_frames(CHAR, '2MP > Charge (H)') == ('cancel', 4)
    assert needs('2MP > Charge (H) > 5HP', {}) == 'PC'                              # no uses at all: the frame data alone
    assert needs('2MP > Charge (H)', {'2MP > Charge (H)': uses(pc=29)}) == 'PC'


def test_natural_cancels_stay_natural():
    assert CE.link_frames(CHAR, '2MP > Charge (M)') == ('cancel', -1)
    assert needs('2MP > Charge (M)', {}) == 'natural'
    # room to spare: never landed on a clean hit says how players confirm, not what connects
    links = {'5HP > Uppercut (H)': uses(ch=1, pc=51), '5HP > Charge (L)': uses(cl=40, ch=10, pc=10)}
    assert needs('5HP > Uppercut (H)', links) == 'natural'


def test_target_combos_are_timed_and_go_by_the_uses():
    other = {'2MP > Charge (M)': uses(cl=20, ch=40, pc=40)}
    assert CE.link_frames(CHAR, '2MP > Two Hitter (2MP~MK)') == ('target', -1) and CE.link_frames(CHAR, '2MP > Late Hitter (2MP~LK)') == ('target', 1)
    fits, late = '2MP > Two Hitter (2MP~MK)', '2MP > Late Hitter (2MP~LK)'
    assert needs(fits, dict(other, **{fits: uses(pc=9)})) == 'natural'              # 1.8 clean hits to be expected: says little
    assert needs(fits, dict(other, **{fits: uses(pc=33)})) == 'PC'                  # its second button comes out too late
    assert needs(fits, dict(other, **{fits: uses(cl=2, ch=10, pc=21)})) == 'natural'
    assert needs(late, dict(other, **{late: uses(ch=5, pc=2)})) == 'CH' and needs(late, {}) == 'CH'


def test_supers_chains_and_target_combos_are_natural():
    links = {'2MP > SA1 Big Beam': uses(pc=30), '5LP > 2LP': uses(pc=30), '2MP > Target combo (2MP~HP)': uses(pc=30)}
    for r in links: assert needs(r, links) == 'natural', r                          # the target combo has no frame data


@pytest.mark.parametrize('route', [
    'Uppercut (OD) > Slam (Uppercut~PP)',                       # the label names its parent
    'Uppercut (OD) > Second Cut (Uppercut follow-up)',
    'Mystery Kick (H) > Mystery Kick follow-up (H)',
    'Charge (H) > Long Charge (236P~6PP) (H)', 'Charge (OD) > Long Charge (236P~6PP) (OD)',   # its input starts with the parent's
    'Mystery Kick (L) > Quiet Kick (L)',                        # movelabels.FOLLOWS says it
    'Chops (5MP~MP) > Chops (5MP~MP~MP)'])                      # a target combo's third hit
def test_a_follow_up_is_natural_however_its_opener_lands(route, monkeypatch):
    from shotokan import movelabels as MV
    monkeypatch.setitem(MV.FOLLOWS, CHAR, {'Quiet Kick': ('Mystery Kick',)})
    assert needs(route, {route: uses(ch=8, pc=30)}) == 'natural'


@pytest.mark.parametrize('route', [
    'Mystery Kick (L) > 2MP', 'Charge (L) > Uppercut (H)', 'Charge (L) > Slam (Uppercut~PP)', 'Chops (5MP~MP) > 2MP',
    '236HP~6P > Long Charge (236P~6PP) (H)'])
def test_a_real_link_after_a_special_keeps_the_rule(route):
    assert needs(route, {route: uses(ch=8, pc=30)}) == 'CH' and needs(route, {route: uses(pc=30)}) == 'PC'


def test_parents_of_a_follow_up():
    from shotokan import movelabels as MV
    assert MV.parents('Luke', 'Slam Dunk (Rising Uppercut~PP)') == ('Rising Uppercut',)
    assert MV.parents('Akuma', 'Misogi (Gou Shoryuken follow-up)') == ('Gou Shoryuken',)
    assert MV.parents('Arjun', 'Arm of Justice follow-up (L)') == ('Arm of Justice',)
    assert MV.parents('Ken', 'Kasai Thrust Kick') == ('Kazekama Shin Kick', 'Gorai Axe Kick', 'Senka Snap Kick')
    assert MV.parents('Ken', 'Shoryuken (H)') == () and MV.parents('Ken', 'Chin Buster (5MP~HP)') == () and MV.parents('Ken', None) == ()


def test_a_link_that_just_fits_goes_by_the_uses():
    # 5HP leaves 2 + 4 - 1 + 18 = 23: 25 frames is 2 short, exactly what a counter hit gives
    assert CE.link_frames(CHAR, '5HP > Charge (H)') == ('cancel', 2)
    assert needs('5HP > Charge (H)', {'5HP > Charge (H)': uses(pc=4)}) == 'CH'      # too few uses to say it fails there
    many = {'5HP > Charge (H)': uses(pc=85), '5HP > Charge (L)': uses(cl=5, ch=30, pc=60)}
    assert needs('5HP > Charge (H)', many) == 'PC'                                  # 28 counter hits to be expected, none seen
    assert needs('5HP > Charge (H)', dict(many, **{'5HP > Charge (H)': uses(ch=10, pc=75)})) == 'CH'


def test_uses_can_prove_more_than_the_frame_data():
    # a held version the label doesn't show: 4 short by the frame data, landed on clean hits
    assert needs('2MP > Charge (H)', {'2MP > Charge (H)': uses(cl=15, ch=7, pc=8)}) == 'natural'
    assert needs('2MP > Charge (H)', {'2MP > Charge (H)': uses(cl=1, pc=40)}) == 'PC'   # one odd label proves nothing


# ---------------------------------------------------------------- what the frame data can't tell

def test_unknown_link_goes_by_its_uses_from_link_min():
    n = CE.LINK_MIN
    assert CE.link_frames(CHAR, 'Mystery Kick (L) > 2MP') == (None, None)
    assert needs('Mystery Kick (L) > 2MP', {'Mystery Kick (L) > 2MP': uses(pc=n - 1)}) == 'natural'   # too few to say
    assert needs('Mystery Kick (L) > 2MP', {'Mystery Kick (L) > 2MP': uses(pc=n)}) == 'PC'
    assert needs('Mystery Kick (L) > 2MP', {'Mystery Kick (L) > 2MP': uses(ch=n)}) == 'CH'
    assert needs('Mystery Kick (L) > 2MP', {'Mystery Kick (L) > 2MP': uses(cl=3, pc=n)}) == 'natural'
    assert needs('6HK > Charge (L)', {'6HK > Charge (L)': uses(pc=27)}) == 'PC'                       # a knockdown: no hit advantage


def test_more_than_four_frames_short_is_not_a_clean_hit_link():
    assert CE.link_need(CHAR, '5HK > 5HP') is None                                 # 8 short
    assert needs('5HK > 5HP', {}) == 'PC'                                          # was natural
    assert needs('5HK > 5HP', {'5HK > 5HP': uses(ch=5, pc=5)}) == 'CH'


def test_drive_rush_cancel_openings():
    k = '2MP > DRC > 5HP'
    assert needs('2MP > DRC (burnout) > 5HP > SA1', {k: uses(cl=8, ch=64, pc=29)}) == 'natural'
    assert needs(k, {k: uses(ch=1)}) == 'CH'
    assert needs(k, {k: uses(pc=3)}) == 'PC' and needs(k, {}) == 'PC'


def test_a_thin_clean_share_needs_three_clean_hits():
    k = '2MP > DRC > 5HP'
    assert needs(k, {k: uses(cl=2, ch=22, pc=16)}) == 'CH'                          # 5%, but only 2 clean hits
    assert needs(k, {k: uses(cl=3, ch=22, pc=16)}) == 'natural'                     # 7% from 3
    assert needs(k, {k: uses(cl=2, ch=10, pc=8)}) == 'natural'                      # 2 are enough at 10%
    assert needs(k, {k: uses(cl=3, ch=40, pc=40)}) == 'CH'                          # under 5%


def test_known_links_win(monkeypatch):
    monkeypatch.setitem(CE.REQUIRES, CHAR, [(r'^2MP > Charge \(M\)', 'CH')])
    assert needs('2MP > Charge (M)', {'2MP > Charge (M)': uses(cl=20)}) == 'CH'


# ---------------------------------------------------------------- which uses count

def _seed(con):
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('S', '2026-12-18')")
    for rid, flagged in (('G-new', 1), ('G-old', 0)):
        con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?, 'S', 1, 1, 2, ?, 'Other')", (rid, CHAR))
        con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('S', ?, 1, ?, 'cf_games', ?)", (rid, CHAR, flagged))
    con.execute("INSERT INTO events (set_key, replay_id, round, round_timer, player_id, type) VALUES ('S', 'G-new', 2, 50, 1, 'raw drive rush'), "
                "('S', 'G-new', 2, 40, 1, 'perfect parry')")


def _combo(con, i, route='2MP > Charge (H)', rid='G-new', kind='clean hit', rnd=1, timer=60, situation='neutral', state='WALK', install=0, stun=0, dmg=2000):
    con.execute("INSERT INTO hits (hit_id, set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, damage, starter, hit_kind, situation, victim_state) "
                "VALUES (?, 'S', ?, ?, ?, 1, 2, ?, ?, ?, ?, ?, ?)", (i, rid, rnd, timer, CHAR, dmg, route.split(' > ')[0], kind, situation, state))
    con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, attacker_id, attacker_char, route, killed, corner_dist_start, dist_start, install, stun) "
                "VALUES (?, 'S', ?, 1, ?, ?, 0, 5.0, 1.0, ?, ?)", (i, rid, CHAR, route, install, stun))


def test_only_plain_uses_from_flagged_captures_count(tiny_db):
    con, _ = tiny_db
    _seed(con)
    _combo(con, 1, kind='punish counter')
    _combo(con, 2, kind='punish counter', route='2MP > Charge (H) > 5HP')          # another route with the same opening
    _combo(con, 3, rid='G-old')                                                     # estimated hit types: no proof
    _combo(con, 4, rid='G-old', kind='counter hit')
    _combo(con, 5, situation='oki')
    _combo(con, 6, rnd=2, timer=49)                                                 # right after a raw Drive Rush
    _combo(con, 7, rnd=2, timer=38)                                                 # right after a perfect parry
    _combo(con, 8, install=1)
    _combo(con, 9, stun=1)
    _combo(con, 10, state='JUMP')
    _combo(con, 11, route='j.HK > 5HP')
    _combo(con, 12, route='2MP > DRC (burnout) > 5HP', kind='counter hit')
    assert CE.link_uses(con) == {CHAR: {'2MP > Charge (H)': {'punish counter': 2}, '2MP > DRC > 5HP': {'counter hit': 1}}}
    assert CE.link_uses(con, 'Other') == {}


def _rush(con, timer, typ='pressure drive rush cancel', note='from 2MK; 900 damage in the next 1.5s', player=1):
    con.execute("INSERT INTO events (set_key, replay_id, round, round_timer, player_id, type, note) VALUES ('S', 'G-new', 1, ?, ?, ?, ?)", (timer, player, typ, note))


@pytest.mark.parametrize('typ', ['pressure drive rush cancel', 'whiff drive rush cancel'])
def test_starts_out_of_a_cancelled_drive_rush_dont_count(tiny_db, typ):
    con, _ = tiny_db
    _seed(con)
    for i, t in enumerate((90, 80, 70, 60, 50), 1): _combo(con, i, timer=t)
    _rush(con, 90, typ); _rush(con, 81, typ)                                        # the same tick, the tick before: +4 on the hit
    _rush(con, 72, typ)                                                             # two ticks before: 60+ frames, too late for the rush's button
    _rush(con, 60, typ, 'from 2MK; 0 damage in the next 1.5s')                      # led to no hit
    _rush(con, 50, typ, player=2)                                                   # the opponent's
    assert CE.link_uses(con) == {CHAR: {'2MP > Charge (H)': {'clean hit': 3}}}


def test_a_combos_own_drive_rush_cancel_doesnt_rule_it_out(tiny_db):
    con, _ = tiny_db
    _seed(con)
    _combo(con, 1, route='2MP > DRC > 5HP', timer=60); _rush(con, 60, 'combo drive rush cancel', 'from 2MP; 900 damage in the next 1.5s')
    _combo(con, 2, route='2MP > DRC > 5HP', timer=40); _rush(con, 41, 'combo drive rush cancel', 'from 2MP; 900 damage in the next 1.5s')   # an earlier combo's
    assert CE.link_uses(con) == {CHAR: {'2MP > DRC > 5HP': {'clean hit': 1}}}


def test_old_captures_never_prove_a_clean_hit_link(tiny_db):
    con, _ = tiny_db
    _seed(con)
    for i in range(1, 21): _combo(con, i, rid='G-old', kind='clean hit' if i % 2 else 'counter hit')
    assert CE.Links(CHAR, CE.link_uses(con).get(CHAR)).need('2MP > Charge (H)') == 'PC'


# ---------------------------------------------------------------- the readers share the rule

@pytest.fixture
def built(tiny_db, tmp_path, monkeypatch):
    """A route library written by combo_library.build and read by the lethal check."""
    import combo_library as CL, lethal_check as LC
    con, _ = tiny_db
    _seed(con)
    for i in range(1, 11): _combo(con, i, kind='punish counter', dmg=5000)
    _combo(con, 11, rid='G-old', dmg=4800)                                          # an old capture's "clean hit"
    for i in range(12, 16): _combo(con, i, route='2MP > Charge (M)', dmg=3000)
    con.commit()
    d = tmp_path / 'home' / 'combos'
    CL.build(con, CHAR, 2, out_dir=str(d))
    monkeypatch.setattr(LC, 'HERE', str(tmp_path / 'home'))
    for c in ('_raw', '_uses', '_lib', '_links'): monkeypatch.setattr(LC, c, {})
    return con, LC, json.load(open(d / 'testchar.json', encoding='utf-8'))


def test_library_file_carries_the_links(built):
    _, LC, d = built
    assert d['links'] == {'2MP > Charge (H)': {'punish counter': 10}, '2MP > Charge (M)': {'clean hit': 4}}
    assert LC.route_need(CHAR, '2MP > Charge (H)') == 'PC' and LC.route_need(CHAR, '2MP > Charge (M)') == 'natural'


def test_lethal_check_offers_it_only_on_a_punish_counter(built):
    _, LC, _ = built
    def best(kind, cond, hp): return LC.best_lethal(CHAR, '2MP', kind, 'midscreen', 6, 0, hp, 1.0, cond=cond)
    assert best('clean hit', 'natural', 4000) is None and best('counter hit', 'CH', 4000) is None
    assert best('punish counter', 'PC', 4000)[0]['route'] == '2MP > Charge (H)'
    assert best('clean hit', 'natural', 2500)[0]['route'] == '2MP > Charge (M)'     # the natural cancel is still offered


def test_light_confirm_chance_reads_the_same_rule(built, monkeypatch):
    _, LC, _ = built
    args = (CHAR, '2MP', 'midscreen', 6, 0, 1.0, None, None)
    monkeypatch.setitem(LC._lib, (CHAR, None), [r for r in LC.library(CHAR) if r['route'] == '2MP > Charge (H)'])
    assert LC._combo_route_exists(*args, 'CH') == (False, False) and LC._combo_route_exists(*args, 'PC') == (True, False)


def test_library_from_before_t238_falls_back_to_the_routes(monkeypatch):
    import lethal_check as LC
    r = dict(route='2MP > DRC > 5HP', starter='2MP', damage={'clean hit': dict(n=9, median=1)}, flagged={'counter hit': 3})
    hand = dict(route='2MP > DRC > 2LP', starter='2MP', damage={'clean hit': dict(n=2, median=1)})
    monkeypatch.setattr(LC, '_raw', {CHAR: ([r, hand], [])}); monkeypatch.setattr(LC, '_uses', {})
    monkeypatch.setattr(LC, '_lib', {}); monkeypatch.setattr(LC, '_links', {})
    assert LC.route_need(CHAR, r['route']) == 'CH' and LC.route_need(CHAR, hand['route']) == 'natural'


def test_combo_sheets_read_the_same_rule(built, monkeypatch):
    import character_combos as CC
    con, LC, _ = built
    monkeypatch.setattr(CC, 'LINKS', {'stale': None})
    monkeypatch.setattr(CC.E, 'build', lambda con: (dict(per_char={}, drive_bar=1, super_bar=1), [], []))   # the calibration needs a real database
    monkeypatch.setattr(CC.E, 'MIN_USES', CC.E.MIN_USES)   # build() lowers it
    CC.build(con, dry_run=True, quiet=True)
    assert 'stale' not in CC.LINKS and CC.LINKS[CHAR].uses == CC.E.link_uses(con)[CHAR]
    for r in ('2MP > Charge (H)', '2MP > Charge (M)', '5HP > DRC > 2MP'):
        assert CC.requires(CHAR, r) == LC.route_need(CHAR, r), r


def test_a_super_jump_cancel_out_of_a_special_is_natural():
    import combo_efficiency as E
    assert E.link_frames('C.Viper', 'Seismic Hammer (L) > SJC') == ('sure', None)
    assert E.link_frames('C.Viper', '2HP > SJC') == ('sure', None)
