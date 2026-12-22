"""Corner carry check fixes (T-157, approved 2026-12-21; grill Q1-Q4): carry from stage positions, censored carry, corner
escape, the ingest step / metric and the Full review line (shotokan/carry.py).

Pins: carry is measured against the wall behind the victim at the END, so a side switch reads as how far the victim got
from the wall that was behind the attacker (T-155 subtracted distances to two different walls, so a side-switch route read
as a long carry); a route's carry is the Kaplan-Meier median with the uses that ended cornered censored (T-155 dropped
them and took the median of the short ones); a side-switch route from a cornered attacker is worth the corner value for
the escape only with carry.ESCAPE on (off by default until T-166 records the attacker's end position); the ingest step writes carry_flags / carry_rounds for the checked character's player only; the metric is
INTERNAL; the review line names players, has the timestamp and gives squares. Synthetic players, sets and combos only."""
import pytest

from shotokan import carry as CA
from shotokan import metrics as M
from shotokan import winchance as W

COEF = dict(hd=3.4, hd_el=0.04, hd_el2=2.7, drive_d=0.04, burnout_d=-0.09, super_d=0.0, lvl3_d=0.05, corner_d=-0.30,
            rpt_d=0.24, gpt_d=0.26)
WEIGHTS = dict(version=7, coef=COEF)
DMG = '2MK > DRC > 2HP > 5HP > Spiral Arrow (H)'
SWAP = '2MK > DRC > 5HP > 4MP > Lift Combination (4MP~HK)'
STAGE = 15.3


def _use(bs, be, sw=0, ds=1.0, corner=None, **kw):
    """A stored combo_routes / hits row as uses() reads it (units). corner: hits.corner_dist (default: the nearer of the
    wall behind and the one in front)."""
    u = dict(hit_id=kw.pop('hit_id', 1), set_key='T157SET', replay_id='T157G1', game_no=1, round=1, round_timer=80, attacker_id=1,
             victim_id=2, victim_char='Ryu', starter='2MK', hit_kind='clean hit', damage=2000, route=DMG, killed=0,
             back_dist_start=bs, back_dist_end=be, carry=round(bs - be, 2), dist_start=ds, drive_before=6, super_before=0,
             stocks_before=None, victim_hp_before=10000, side_switch=sw, corner_dist=min(be, STAGE - be) if corner is None else corner)
    u.update(kw)
    return u


# ---------------------------------------------------------------- Q1: stage positions

def test_geometry_measures_a_side_switch_against_the_wall_behind_the_victim_at_the_end():
    g = CA.geometry(_use(13.4, 3.3, sw=1, ds=1.9))
    # the victim started 15.3 - 13.4 = 1.9 from the wall behind the attacker and ended 3.3 from it: 1.4 farther, not 10.1 closer
    assert g['carry'] == pytest.approx(-1.4) and g['push'] == pytest.approx(1.4) and g['switch']
    assert g['att_back'] == pytest.approx(0.0)        # 15.3 - 13.4 - 1.9: the attacker had their back to the wall
    n = CA.geometry(_use(9.0, 3.0))
    assert n['carry'] == pytest.approx(6.0) and n['push'] == pytest.approx(6.0) and not n['switch']
    assert n['att_back'] == pytest.approx(5.3)
    assert CA.geometry(_use(9.0, 1.0))['censored'] and not n['censored']


def test_a_side_switch_route_does_not_read_as_reaching_the_corner():
    us = [_use(13.0 + 0.1 * i, 3.5, sw=1, route=SWAP, damage=1650, hit_id=i) for i in range(4)]
    rt = CA.routes(us)[('2MK', 'clean hit', SWAP)]
    assert rt['switch'] and rt['carry'] < 0           # T-155: carry column 9.5 -> "reaches the corner from 10 units out"
    assert not CA.reaches_corner(rt, 10.0)
    assert CA.end_room(rt, 10.0) == pytest.approx(STAGE - 10.0 - rt['carry'])


# ---------------------------------------------------------------- Q1: censored carry

def test_km_median():
    assert CA.km_median([]) == (None, False)
    assert CA.km_median([(1, False), (2, False), (3, False)]) == (2, False)
    assert CA.km_median([(1, False), (2, False), (3, False), (4, False)]) == (2, False)   # the lower median, as the estimator gives it
    # a censored 2 leaves the risk set: after 1 -> 3/4, after 3 -> 3/4 x 1/2 = 3/8
    assert CA.km_median([(1, False), (2, True), (3, False), (4, False)]) == (3, False)
    assert CA.km_median([(1, False), (5, True), (6, True)]) == (6, True)                  # mostly censored: a lower bound


def test_wall_reaching_uses_count_as_reaching_not_dropped():
    """Two short uses from far out and three that hit the wall from 8-9 units out: T-155 took the median of the two short
    ones (4.25 units) and said the route can't reach the corner from 9 units out."""
    us = [_use(20.0, 16.0, hit_id=1), _use(20.0, 15.5, hit_id=2),
          _use(8.0, 1.0, hit_id=3), _use(8.6, 0.6, hit_id=4), _use(9.0, 0.5, hit_id=5)]
    rt = CA.routes(us)[('2MK', 'clean hit', DMG)]
    assert rt['carry_censored'] and rt['carry'] == pytest.approx(8.5)
    assert rt['cornered'] == pytest.approx(0.6)
    assert CA.reaches_corner(rt, 9.0) and rt['reach_max'] == pytest.approx(9.0)
    # a lower bound: from farther out than any use was seen reaching the wall it is unknown, not "reaches"
    assert CA.reach_state(rt, 12.0) is None and not CA.reaches_corner(rt, 12.0)


# ---------------------------------------------------------------- the check on a tiny_db

def _fill(con, alt_route=SWAP, alt_dmg=1650, alt_sw=1, alt_bs=13.2, alt_be=3.5, alt_ds=1.0, test_bs=9.0, test_be=3.0, test_ds=1.0,
          rounds=3, dmg_bs=9.0):
    """Player 1 (Cammy) on player 2 (Ryu), 2MK clean hits: 3 uses of the damage route (2,000, carry 6.0 from dmg_bs units out),
    3 of the alternative, then the use the check looks at (the damage route from test_bs, ending test_be out)."""
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, 'T1', 'Alpha'), (2, 'T2', 'Bravo')")
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T157SET', '2026-12-21')")
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) "
                "VALUES ('T157G1', 'T157SET', 1, 1, 2, 'Cammy', 'Ryu')")
    for p, ch in ((1, 'Cammy'), (2, 'Ryu')):
        con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('T157SET', 'T157G1', ?, ?, 'rounds', ?)",
                    (p, ch, rounds))
    hid = [0]

    def combo(route, dmg, bs, be, sw, ds, rnd=1, timer=80):
        hid[0] += 1
        corner = min(be, STAGE - be)
        con.execute("INSERT INTO hits (hit_id, set_key, replay_id, round, round_timer, attacker_id, victim_id, attacker_char, "
                    "victim_char, damage, starter, hit_kind, corner_dist) VALUES (?, 'T157SET', 'T157G1', ?, ?, 1, 2, 'Cammy', "
                    "'Ryu', ?, '2MK', 'clean hit', ?)", (hid[0], rnd, timer, dmg, corner))
        con.execute("INSERT INTO combo_routes (hit_id, set_key, replay_id, attacker_id, attacker_char, route, drive_before, "
                    "super_before, victim_hp_before, killed, corner_dist_start, dist_start, stocks_before, back_dist_start, "
                    "back_dist_end, carry, side_switch) VALUES (?, 'T157SET', 'T157G1', 1, 'Cammy', ?, 6, 0, 10000, 0, ?, ?, "
                    "NULL, ?, ?, ?, ?)", (hid[0], route, min(bs, STAGE - bs), ds, bs, be, round(bs - be, 2), sw))
        return hid[0]
    for i in range(3):   # from 9 units out, 6.0 carry: the attacker 5.3 from their own wall, the victim left 3.0 out
        combo(DMG, 2000, dmg_bs + 0.2 * i, dmg_bs - 6.0 + 0.2 * i, 0, 1.0, timer=90 - i)
    for i in range(3):
        combo(alt_route, alt_dmg, alt_bs + 0.1 * i, alt_be, alt_sw, alt_ds, timer=70 - i)
    t = combo(DMG, 2000, test_bs, test_be, 0, test_ds, rnd=2, timer=77)
    con.commit()
    return t


def test_check_no_longer_flags_a_side_switch_route_as_carry(tiny_db):
    """T-155 read the swap route's carry as 13.2 - 3.5 = 9.7 units and flagged the damage route from 9 units out."""
    con, _ = tiny_db
    _fill(con)
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []


def test_escape_credit_is_off_by_default(tiny_db):
    """T-157 follow-up: no escape value until the attacker's end position is recorded (T-166); the swap route from the
    attacker's corner is judged on carry alone, and doesn't reach."""
    con, _ = tiny_db
    _fill(con, alt_ds=1.8, test_bs=13.5, test_be=8.0, test_ds=1.8)
    assert CA.ESCAPE is False
    assert not CA.escapes(dict(switch=True), 0.0)
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []


def test_escape_and_corner_off_by_default_judges_carry_alone(tiny_db):
    """A swap route that leaves the victim cornered against the wall that was behind the attacker: a carry flag, priced once."""
    con, _ = tiny_db
    _fill(con, alt_dmg=1300, alt_ds=1.8, alt_be=1.0, alt_bs=13.4, test_bs=13.5, test_be=8.0, test_ds=1.8)
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []   # 1,300 + one corner - 2,000 < 300 (with the escape: 2 corners)
    con.execute("UPDATE hits SET damage = 1600 WHERE hit_id IN (SELECT hit_id FROM combo_routes WHERE route = ?)", (SWAP,))
    res = CA.check(con, 'Cammy', weights=WEIGHTS)
    cv = W.corner_value('Ryu', weights=WEIGHTS)['damage']
    assert len(res['flags']) == 1 and res['flags'][0]['kind'] == 'carry'
    assert res['flags'][0]['gap'] == round(1600 + cv - 2000)


def test_check_flags_a_corner_escape_by_side_switch(tiny_db, monkeypatch):
    """With ESCAPE on (T-166): the attacker cornered (back to the wall: 15.3 - 13.5 - 1.8 = 0.0) took the damage route;
    the swap route gets out: 1,650 + the corner value - 2,000 > 300."""
    monkeypatch.setattr(CA, 'ESCAPE', True)
    con, _ = tiny_db
    t = _fill(con, alt_ds=1.8, test_bs=13.5, test_be=8.0, test_ds=1.8)
    res = CA.check(con, 'Cammy', weights=WEIGHTS)
    cv = W.corner_value('Ryu', weights=WEIGHTS)['damage']
    assert [f['use']['hit_id'] for f in res['flags']] == [t]
    f = res['flags'][0]
    assert f['kind'] == 'escape' and f['alt']['route'] == SWAP and f['gap'] == round(1650 + cv - 2000)
    assert 'escape' in CA.check_text(res)


def test_no_escape_when_the_attacker_was_not_cornered(tiny_db, monkeypatch):
    monkeypatch.setattr(CA, 'ESCAPE', True)
    con, _ = tiny_db
    _fill(con, alt_ds=1.8, test_bs=11.0, test_be=5.0, test_ds=1.8)     # 15.3 - 11.0 - 1.8 = 2.5 units: not cornered
    assert CA.check(con, 'Cammy', weights=WEIGHTS)['flags'] == []


def test_escape_and_corner_count_twice(tiny_db, monkeypatch):
    """With ESCAPE on: a swap route that also leaves the victim cornered against the wall that was behind the attacker."""
    monkeypatch.setattr(CA, 'ESCAPE', True)
    con, _ = tiny_db
    _fill(con, alt_dmg=1300, alt_ds=1.8, alt_be=1.0, alt_bs=13.4, test_bs=13.5, test_be=8.0, test_ds=1.8)
    res = CA.check(con, 'Cammy', weights=WEIGHTS)
    cv = W.corner_value('Ryu', weights=WEIGHTS)['damage']
    assert len(res['flags']) == 1 and res['flags'][0]['kind'] == 'escape + carry'
    assert res['flags'][0]['gap'] == round(1300 + 2 * cv - 2000)


def test_check_by_set(tiny_db):
    con, _ = tiny_db
    _fill(con, alt_route='2MK > DRC > 5HP > 4MP > Spiral Arrow (H)', alt_sw=0, alt_bs=9.0, alt_be=0.5, dmg_bs=12.0)
    assert len(CA.check(con, 'Cammy', weights=WEIGHTS, set_key='T157SET')['flags']) == 1
    assert CA.check(con, 'Cammy', weights=WEIGHTS, set_key='OTHER')['flags'] == []


# ---------------------------------------------------------------- Q4: the pipeline, the metric, the review line

def test_store_writes_flags_and_rounds_for_the_checked_character_only(tiny_db):
    con, _ = tiny_db
    _fill(con, alt_route='2MK > DRC > 5HP > 4MP > Spiral Arrow (H)', alt_sw=0, alt_bs=9.0, alt_be=0.5, dmg_bs=12.0, rounds=3)
    assert CA.store(con, 'T157SET', weights=WEIGHTS) == {1: 1}
    st = dict(((p, m), v) for p, m, v in con.execute("SELECT player_id, metric, value FROM set_stats WHERE metric LIKE 'carry_%'"))
    assert st == {(1, 'carry_flags'): 1, (1, 'carry_rounds'): 3}
    gs = {m: v for m, v in con.execute("SELECT metric, value FROM game_stats WHERE metric LIKE 'carry_%' AND player_id = 1")}
    assert gs == {'carry_flags': 1, 'carry_rounds': 3}
    assert M.compute('carry_flags', M.pooled([st and {'carry_flags': 1, 'carry_rounds': 3}])) == pytest.approx(1 / 3)
    # fill_all gives the same rows (and replaces, not adds)
    assert CA.fill_all(con, weights=WEIGHTS) == (1, 1)
    assert con.execute("SELECT COUNT(*) FROM set_stats WHERE metric LIKE 'carry_%'").fetchone()[0] == 2


def test_store_writes_nothing_without_a_checked_character(tiny_db):
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, 'T1', 'Alpha'), (2, 'T2', 'Bravo')")
    con.execute("INSERT INTO sets (set_key, played_date) VALUES ('T157X', '2026-12-21')")
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) "
                "VALUES ('T157X1', 'T157X', 1, 1, 2, 'Ryu', 'Ken')")
    assert CA.store(con, 'T157X', weights=WEIGHTS) == {}
    assert con.execute("SELECT COUNT(*) FROM set_stats WHERE metric LIKE 'carry_%'").fetchone()[0] == 0


def test_metric_is_internal_per_round_of_its_base():
    m = M.get('carry_flags')
    assert m.kind == 'count' and m.den == 'carry_rounds' and m.better == 'lower'
    assert M.get('carry_rounds').kind == 'base'
    assert {'carry_flags', 'carry_rounds'} <= M.INTERNAL
    assert not any(w in s for k in ('carry_flags', 'carry_rounds') for s in (M.get(k).label, M.get(k).meaning) for w in ('shog', 'shog'))


def test_ingest_runs_the_carry_step_inside_the_set_transaction():
    from shotokan.review import ingest
    names = [s[0] for s in ingest.STEPS]
    assert 'carry' in names and names.index('carry') < names.index('commit')
    assert 'carry' not in ingest.OWN_CONNECTION


def test_review_findings_name_the_players_with_timestamps_and_squares(tiny_db):
    con, _ = tiny_db
    _fill(con, alt_route='2MK > DRC > 5HP > 4MP > Spiral Arrow (H)', alt_sw=0, alt_bs=9.0, alt_be=0.5, dmg_bs=12.0)
    fs = CA.review_findings(con, 'T157SET', {1: 'AlphaCap', 2: 'BravoCap'}, weights=WEIGHTS)
    assert len(fs) == 1
    f = fs[0]
    assert f['finding_id'] == 'Set 1-CC1' and f['applies_to'] == 'AlphaCap' and f['category'] == 'Corner carry'
    txt = f['finding']
    assert txt.startswith('G1 R2 @77: AlphaCap ') and 'squares' in txt and 'units' not in txt
    assert 'reaches the corner from there' in txt and '2MK > DRC > 5HP > 4MP > Spiral Arrow (H)' in txt
    assert '4.5 squares from the wall behind BravoCap' in txt   # 9 units / 2
    assert not any(f' {w} ' in f' {txt} ' for w in ('he', 'she', 'his', 'her', 'they', 'their', 'them', 'him', 'it'))
    assert CA.review_findings(con, 'NOPE', weights=WEIGHTS) == []
