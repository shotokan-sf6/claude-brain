"""T-286 (2026-12-28): an OD wake-up reversal done with under 2 Drive bars takes what is left and burns the player out.

wake_ups called it 'od' only when 1.5+ bars went, so these read 'special' with rev_drive and burnout_after 0, and the attacker's
reversal counters left them out. The cases marked "as before" pin what must not change: the normal OD, the plain special, and a
gauge that empties for another reason. Synthetic captures: Ryu (p1) knocks down Ken (p2).
"""
import json

import pytest

import shared_core_analyze as A
from shotokan import reversal as R
from test_driveimpact_t162 import NAMES as BASE, DMG
from test_wakeup_tech_t254 import WAKE, capture

DP, DP_OD, ONE_BAR = 850, 853, 860
NAMES = {s: {**n, '0850': 'SPA_SYORYU_H', '0853': 'SPA_SYORYU_OD', '0860': 'SPA_TRACER'} for s, n in BASE.items()}


def cap(before, after, move=DP_OD, start=0, spend=1, burnt=False, hit=None):
    """Ken wakes up with `before` Drive (10,000 a bar) and does `move` `start` frames later; the gauge is at `after` from `spend`
    frames into it. hit: the frame of the move Ryu's 5HP beats it on."""
    c, k = capture(), WAKE + start
    c.set('p2', WAKE, k, act_st_name='STD')
    c.set('p2', 1, k + spend - 1, drive=before, burnout=burnt)
    c.set('p2', k + spend, 320, drive=after, burnout=burnt or after == 0)
    c.set('p2', k, k + 40, act_st_name='SPECIAL', action_id=move, action_frame=lambda i: i - k)
    if hit is not None:
        c.set('p2', k + hit, k + hit + 30, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: k + hit + 31 - i)
        c.hit('p1', k + hit, 100, 1200)
    return dict(charge=None, frames=c.frames, hits=c.hits, move_names=json.loads(json.dumps(NAMES)), projectiles=[], stats=[],
                info=dict(p1_char='Ryu', p2_char='Ken', p1_name='P1-Test', p2_name='P2-Test', replay_id='TESTT286', round_results=[dict(finish_type=0, round=1, win_player=0)]))


def wake(*a, **kw):
    d = cap(*a, **kw)
    char, mn = A.label_capture(d)
    wakes, _, _ = R.facts_from_capture(None, loaded=(d, char, mn))
    assert len(wakes) == 1
    return wakes[0]


def spent(w):
    return w['reversal'], w['rev_drive'], w['burnout_after']


@pytest.mark.parametrize('before, start, spend', [(8760, 0, 1), (3280, 0, 1), (14980, 0, 1), (100, 0, 1), (12000, 4, 2), (9000, 0, 0)])
def test_a_low_drive_od_is_an_od(before, start, spend):
    w = wake(before, 0, start=start, spend=spend)
    assert spent(w) == ('od', round(before / 10000, 2), 1) and w['reversal_move'].endswith('(OD)')
    assert (w['ev_drive'], w['ev_burnout']) == (w['rev_drive'], 1)          # its cost in the wake-up option's EV too


def test_a_low_drive_od_without_the_label_is_an_od():
    w = wake(10060, 0, move=DP)                                            # the game's own name doesn't say OD
    assert spent(w) == ('od', 1.01, 1) and w['reversal_move'].endswith('(OD)')


def test_a_low_drive_od_beaten_on_the_frame_it_paid_is_an_od():
    assert spent(wake(9000, 0, hit=1)) == ('od', 0.9, 1)


def test_a_normal_od():   # as before
    assert spent(wake(50000, 30000)) == ('od', 2.0, 0)
    assert spent(wake(20000, 0)) == ('od', 2.0, 1)


@pytest.mark.parametrize('kw', [dict(before=50000, after=50000), dict(before=9000, after=9000), dict(before=0, after=0),
                                dict(before=9000, after=0, spend=4, hit=4),          # beaten: Drive damage emptied the gauge
                                dict(before=20000, after=12000, spend=4, hit=4)])
def test_a_meterless_special(kw):   # as before
    assert spent(wake(move=DP, **kw)) == ('special', 0.0, 0)


def test_a_burnt_out_players_od_name_is_no_od():   # as before: the refilling gauge of a burnt-out player pays for nothing
    assert spent(wake(2500, 0, burnt=True)) == ('special', 0.0, 0)


def test_a_one_bar_special_is_no_od():   # as before
    assert spent(wake(8000, 0, move=ONE_BAR)) == ('special', 0.0, 0)


def test_the_attackers_counters_count_it():
    """2+ bars aren't needed for a reversal that was done: the wake-up is scored and the reversal counted as faced and baited."""
    w = wake(8760, 0)
    r = dict(w, set_key='S', replay_id='G', attacker_id=1, defender_id=2, attacker_char='Ryu', defender_char='Ken', choice='bait', covered=1,
             oki_damage=0, rev_damage=0, punish=1500)
    R.score_rows([r], cal=dict(drive_bar=dict(pooled=dict(value=400)), burnout=dict(pooled=dict(cost=1000))))
    m = R.counters([r])[('G', 1)]
    assert r['eligible_why'] == 'used' and r['resource_value'] == round(.88 * 400 + 1000)
    assert (m['rev_wakeups'], m['rev_faced'], m['rev_baited'], m['rev_hit']) == (1, 1, 1, 0)


def test_the_backfill_changes_only_the_low_drive_od(tiny_db, tmp_path):
    con, db = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    for sk, kw in (('S1', dict(before=8760, after=0)), ('S2', dict(before=9000, after=9000, move=DP))):
        p = tmp_path / f'{sk}.json'; p.write_text(json.dumps(cap(**kw)), encoding='utf-8')
        con.execute("INSERT INTO sets (set_key, focus_player_id, opp_player_id) VALUES (?, 1, 2)", (sk,))
        con.execute("INSERT INTO games (set_key, replay_id, game_no, capture_file, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?, ?, 1, ?, 1, 2, 'Ryu', 'Ken')", (sk, 'G' + sk, str(p)))
        R.store(con, sk)
    # as the old code stored it: a plain special that spent nothing; one more wake-up in the game keeps its own facts
    con.execute("UPDATE wake_ups SET reversal = 'special', rev_drive = 0, burnout_after = 0, ev_drive = 0, ev_burnout = 0")
    con.execute("INSERT INTO wake_ups (set_key, replay_id, round, round_timer, frame, attacker_id, defender_id, attacker_char, defender_char, distance, def_drive, def_super, "
                "def_burnout, choice, covered, reversal, reversal_move, rev_drive, rev_super, rev_result, rev_damage, punish, burnout_after, oki_damage) "
                "VALUES ('S1', 'GS1', 1, 60, 9999, 1, 2, 'Ryu', 'Ken', 1.0, 1.2, 0, 0, 'meaty', 0, 'special', 'Shoryuken (H)', 0, 0, 'hit', 900, 0, 0, 0)")
    con.commit(); assert R.rescore(con) == 2
    stat = lambda sk, m: con.execute('SELECT value FROM set_stats WHERE set_key = ? AND player_id = 1 AND metric = ?', (sk, m)).fetchone()[0]
    rows = lambda: con.execute('SELECT set_key, frame, reversal, rev_drive, burnout_after, ev_drive, eligible_why FROM wake_ups ORDER BY set_key, frame').fetchall()
    before = rows(); assert stat('S1', 'rev_faced') == 0
    out = R.backfill_low_drive(db, workers=1, quiet=True)
    assert (out['checked'], out['games'], out['od'], out['sets'], out['skipped']) == (3, 2, 1, 1, 0)
    assert rows() == [('S1', WAKE - 1, 'od', 0.88, 1, 0.88, 'used')] + before[1:]
    assert (stat('S1', 'rev_faced'), stat('S1', 'rev_wakeups'), stat('S2', 'rev_faced')) == (1, 1, 0)
    assert R.backfill_low_drive(db, workers=1, quiet=True)['od'] == 0
