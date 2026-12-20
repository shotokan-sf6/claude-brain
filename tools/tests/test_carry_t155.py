"""Corner carry priced in health (T-155, shog 2026-12-19): winchance.corner_value (C1) and the damage-over-carry route
check in shotokan/carry.py (C3).

Pins: the corner value is the cornered coefficient over the health slope at @50 (fraction of max health, damage for the
cornered character's max health, the win-% it costs), it follows the weights version asked for; the end-of-combo cornered
rule (the zone, and the wall behind the victim); the carry value (damage + corner value only when the route's carry
reaches the corner from that spot); and the check on a tiny_db: a damage route taken when a carry route from the same
starter was worth 300+ more is flagged, and not when the gap is under 300, when the carry route needs more Drive, when it
carries less than a square farther, when the damage route reaches the corner itself, or when the damage route was seen
fewer than 3 times. Synthetic players, sets and combos only."""
import json, math

import pytest

from shotokan import carry as CA
from shotokan import winchance as W

COEF = dict(hd=3.4, hd_el=0.04, hd_el2=2.7, drive_d=0.04, burnout_d=-0.09, super_d=0.0, lvl3_d=0.05, corner_d=-0.30,
            rpt_d=0.24, gpt_d=0.26)
WEIGHTS = dict(version=7, coef=COEF)
EL = 49 / 99
FRAC = 0.30 / (3.4 + 0.04 * EL + 2.7 * EL * EL)


# ---------------------------------------------------------------- C1: corner_value

def test_corner_value_is_cornered_coefficient_over_health_slope_at_50():
    cv = W.corner_value(weights=WEIGHTS)
    assert cv['timer'] == 50 and cv['version'] == 7
    assert cv['frac'] == pytest.approx(FRAC, rel=1e-9)
    assert cv['hp_max'] == 10000 and cv['damage'] == round(FRAC * 10000)
    assert cv['win_pct'] == pytest.approx(100 * (1 / (1 + math.exp(0.30)) - 0.5), rel=1e-9)
    assert cv['win_pct'] < 0


def test_corner_value_in_the_cornered_characters_health():
    assert W.corner_value('Zangief', weights=WEIGHTS)['damage'] == round(FRAC * 11000)
    assert W.corner_value('Akuma', weights=WEIGHTS)['damage'] == round(FRAC * 9000)
    assert W.corner_value('Cammy', weights=WEIGHTS)['hp_max'] == 10000   # not listed: 10,000
    assert W.max_health(None) == 10000


def test_health_slope_follows_the_timer():
    assert W.health_slope(COEF, 99) == pytest.approx(3.4)
    assert W.health_slope(COEF, 0) == pytest.approx(3.4 + 0.04 + 2.7)
    assert W.corner_value(weights=WEIGHTS, timer=10)['frac'] < W.corner_value(weights=WEIGHTS, timer=90)['frac']


def test_corner_value_refits_with_each_weights_version(tmp_path):
    p = tmp_path / 'w.json'
    v1 = dict(version=1, coef=dict(COEF, corner_d=-0.20))
    v2 = dict(version=2, coef=dict(COEF, corner_d=-0.40))
    p.write_text(json.dumps(dict(about='t', current=2, versions=[v1, v2])), encoding='utf-8')
    cur, old = W.corner_value(path=str(p)), W.corner_value(version=1, path=str(p))
    assert cur['version'] == 2 and old['version'] == 1
    assert cur['frac'] == pytest.approx(2 * old['frac'])
    assert '% health' in W.corner_text(path=str(p))


# ---------------------------------------------------------------- C3: cornered at the end, carry value

def test_ends_cornered_needs_the_zone_and_the_wall_behind():
    z = CA.CORNER_ZONE
    assert z == 1.5                                   # corner_time's zone: 0.75 squares, as round_states pN_cornered
    assert CA.ends_cornered(1.4, 1.4)
    assert CA.ends_cornered(1.4, None)                # no back distance: the nearest wall decides
    assert not CA.ends_cornered(1.6, 1.6)
    assert not CA.ends_cornered(1.0, 14.0)            # near a wall, but it's in front: the attacker has their back to it
    assert not CA.ends_cornered(None, 1.0)


def test_carry_value_adds_the_corner_only_when_the_route_reaches_it():
    rt = dict(damage=1650, carry=9.4)
    assert CA.reaches_corner(rt, 10.0)                # 10.0 - 9.4 = 0.6 units <= 1.5
    assert CA.carry_value(rt, 10.0, 742) == 1650 + 742
    assert not CA.reaches_corner(rt, 12.0)            # 2.6 units short
    assert CA.carry_value(rt, 12.0, 742) == 1650
    assert CA.carry_value(dict(damage=1650, carry=None), 1.0, 742) == 1650


# ---------------------------------------------------------------- C3: the check on a tiny_db

DMG_ROUTE = '2MK > DRC > 2HP > 5HP > Spiral Arrow (H)'
CARRY_ROUTE = '2MK > DRC > 5HP > 4MP > Lift Combination (4MP~HK)'


def _fill(con, carry_dmg=1650, carry_route=CARRY_ROUTE, carry_carry=9.4, dmg_carry=6.0, dmg_n=3, test_start=9.0, test_carry=None):
    """Player A (Cammy) lands, from 2MK clean hits on player B (units): dmg_n uses of the damage route (2,000, carry
    dmg_carry) and 3 of the carry route (carry_dmg, carry carry_carry), all from 20+ units out, where neither reaches the
    wall; then one use of the damage route from test_start units out, carrying test_carry (default dmg_carry), the one
    the check looks at."""
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, 'T1', 'Alpha'), (2, 'T2', 'Bravo')")
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T155SET', '2026-12-19')")
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) "
                "VALUES ('T155G1', 'T155SET', 1, 1, 2, 'Cammy', 'Ryu')")
    hid = [0]

    def combo(route, dmg, start, carry, rnd=1, timer=80):
        hid[0] += 1
        end = start - carry
        con.execute("INSERT INTO hits (hit_id, set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, "
                    "victim_char, damage, starter, hit_kind, corner_dist) VALUES (?, 'T155SET', 'T155G1', ?, ?, 1, 2, 'Cammy', "
                    "'Ryu', ?, '2MK', 'clean hit', ?)", (hid[0], rnd, timer, dmg, end))
        con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, attacker_id, attacker_char, route, drive_before, "
                    "super_before, victim_hp_before, killed, corner_dist_start, dist_start, stocks_before, back_dist_start, "
                    "back_dist_end, carry, side_switch) VALUES (?, 'T155SET', 'T155G1', 1, 'Cammy', ?, 6, 0, 10000, 0, ?, 1.0, "
                    "NULL, ?, ?, ?, 0)", (hid[0], route, start, start, end, carry))
        return hid[0]
    for i in range(dmg_n):
        combo(DMG_ROUTE, 2000, 20.0 + 0.2 * i, dmg_carry, timer=90 - i)
    for i in range(3):
        combo(carry_route, carry_dmg, 20.0 + 0.2 * i, carry_carry, timer=70 - i)
    t = combo(DMG_ROUTE, 2000, test_start, dmg_carry if test_carry is None else test_carry, rnd=2, timer=77)
    con.commit()
    return t


def test_check_flags_the_damage_route_when_the_carry_route_is_worth_300_more(tiny_db):
    con, _ = tiny_db
    t = _fill(con)
    res = CA.check(con, 'Cammy', weights=WEIGHTS)
    cv = W.corner_value('Ryu', weights=WEIGHTS)['damage']
    assert [f['use']['hit_id'] for f in res['flags']] == [t]
    f = res['flags'][0]
    assert f['alt']['route'] == CARRY_ROUTE and f['chosen']['route'] == DMG_ROUTE
    assert f['gap'] == round(1650 + cv - 2000)
    assert f['attacker'] == 'Alpha' and f['victim'] == 'Bravo'
    assert res['checked'] == 7 and res['eligible'] == 7 and res['by_player'][1] == [7, 7, 1]
    txt = CA.check_text(res)
    assert 'G1 R2 @77' in txt and 'Alpha vs Bravo' in txt and 'flagged 1' in txt


def test_check_does_not_flag_under_the_gap(tiny_db):
    con, _ = tiny_db
    _fill(con, carry_dmg=1500)                     # 1,500 + 742 - 2,000 = 242
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []
    assert len(CA.check(con, 'Cammy', gap=200, weights=WEIGHTS)['flags']) == 1


def test_check_same_budget_by_default(tiny_db):
    con, _ = tiny_db
    _fill(con, carry_route='2MK > DRC > 5HP > 4MP > Spiral Arrow (OD) > Cannon Spike (H)')   # DRC + OD: 5 bars against 3
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []
    assert len(CA.check(con, 'Cammy', weights=WEIGHTS, budget='any')['flags']) == 1


def test_check_needs_a_square_more_carry(tiny_db):
    con, _ = tiny_db
    _fill(con, dmg_carry=6.0, carry_carry=7.6, test_start=9.0)   # 9.0 - 7.6 = 1.4 reaches; 9.0 - 6.0 = 3.0 doesn't; 0.8 sq apart
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []


def test_check_skips_a_damage_route_that_reaches_the_corner_itself(tiny_db):
    con, _ = tiny_db
    _fill(con, test_start=7.0, test_carry=5.0)     # this use fell short (ends 2.0 out), but the route's carry (6.0) reaches from 7.0
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []


def test_check_skips_a_combo_that_ended_cornered_or_started_there(tiny_db):
    con, _ = tiny_db
    _fill(con, test_start=7.4, test_carry=6.2)     # ends 1.2 out: cornered
    res = CA.check(con, 'Cammy', weights=WEIGHTS)
    assert res['flags'] == [] and res['checked'] == 7 and res['eligible'] == 6


def test_check_skips_a_combo_that_started_in_the_corner(tiny_db):
    con, _ = tiny_db
    _fill(con, test_start=1.4, test_carry=0.4)     # started inside the zone: the corner was already there
    res = CA.check(con, 'Cammy', weights=WEIGHTS)
    assert res['flags'] == [] and res['eligible'] == 6


def test_check_skips_a_damage_route_seen_under_three_times(tiny_db):
    con, _ = tiny_db
    _fill(con, dmg_n=1)                            # the damage route: 1 earlier use + the test use = 2
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []


def test_routes_text_shows_the_carry_value(tiny_db):
    con, _ = tiny_db
    _fill(con)
    txt = CA.routes_text(con, 'Cammy', '2MK', WEIGHTS)
    assert CARRY_ROUTE in txt and DMG_ROUTE in txt and 'carry value' in txt
