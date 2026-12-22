"""T-162 (2026-12-21): one row per Drive Impact (context, game-state flags, the opponent's action and frames into it, outcome,
net damage), the near-free chances, the poker chances and the registry metrics behind them (shotokan/driveimpact.py, table
drive_impact_events, ingest step 'driveimpact').

Each test would have failed on the old code: shotokan.driveimpact, the table, the step and the metrics did not exist.
Synthetic captures built here (made-up players, Ryu vs Ken), no real player, replay or set.
"""
import re

import pytest

import shared_core_analyze as A
from shotokan import driveimpact as DI
from shotokan import metrics as M

NAMES = {s: {'0001': 'BAS_STD_Loop', '0100': 'ATK_5HP', '0300': 'ATK_CTA', '0400': 'DMG_HM', '0500': '5090_GRD_CRH_START'}
         for s in ('p1', 'p2')}
STAND, HP5, DIMP, DMG, GUARD = 1, 100, 300, 400, 500


def _side(x):
    return dict(act_st_name='FOOTWORK', action_frame=0, action_id=STAND, blockstun=0, burnout=False, drive=30000, hitstun=0,
                hp=10000, hp_recoverable_cap=10000, posX=x, posY=0.0, super=0, combo_count=0, dir=1 if x < 0 else 0)


class Cap:
    """A one-round capture: P1-Test (Ryu) on the left, P2-Test (Ken) on the right, 2 units apart, both standing."""

    def __init__(self, n=260):
        self.frames = [dict(fight_st=4, i=i, round=0, round_timer=99 - i // 60, stage_timer=i, p1=_side(-1.0), p2=_side(1.0))
                       for i in range(1, n + 1)]
        self.hits = []

    def set(self, side, a, b, **kw):
        """Fields of `side` on capture frames a..b (inclusive); callables get the frame number."""
        for f in self.frames[a - 1:b]:
            f[side].update({k: (v(f['i']) if callable(v) else v) for k, v in kw.items()})

    def drive_impact(self, side, start, end=None):
        end = end or start + 66
        self.set(side, start, end, act_st_name='SPECIAL', action_id=DIMP, action_frame=lambda i: i - start)
        self.set(side, start + 1, len(self.frames), drive=self.frames[start - 1][side]['drive'] - 10000)

    def hit(self, attacker, frame, aid, damage, fw=False, absorbed=False):
        self.hits.append(dict(attacker=attacker, victim='p2' if attacker == 'p1' else 'p1', attacker_action_frame=0,
                              attacker_action_id=aid, attacker_combo_count=1, attacker_combo_damage=0 if absorbed else damage,
                              frame=frame, round=0, stage_timer=frame, victim_action_id=0,
                              victim_counter=dict(dm=False, fw=fw, trg=0), victim_damage_info={}, victim_hit={}, victim_hp=0, victim_posY=0.0))

    def facts(self):
        d = dict(charge=None, frames=self.frames, hits=self.hits, move_names=NAMES, projectiles=[], stats=[],
                 info=dict(p1_char='Ryu', p2_char='Ken', p1_name='P1-Test', p2_name='P2-Test', replay_id='TESTDI01',
                           round_results=[dict(finish_type=0, round=1, win_player=0)]))
        char, mn = A.label_capture(d)
        return DI.facts_from_capture(None, loaded=(d, char, mn))


def _only(f, side='p1'):
    rows = [x for x in f['dis'] if x['side'] == side]
    assert len(rows) == 1, rows
    return rows[0]


# ---- outcomes and context ------------------------------------------------------------------------------------------------

def test_cold_read_blocked_midscreen_is_minus_3():
    c = Cap()
    c.drive_impact('p1', 20)                                          # Drive Impact frames 20..86, the player free at 87
    c.set('p2', 45, 83, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: 84 - i)   # contact on frame 45 (26th frame)
    r = _only(c.facts())
    assert (r['context'], r['opp_action'], r['read_kind']) == ('cold read', 'standing', 'read')
    assert (r['outcome'], r['block_adv'], r['contact_frames']) == ('blocked', -3, 25)
    assert (r['net_di'], r['net']) == (0, 0)
    assert (r['own_drive'], r['opp_drive'], r['opp_burnout'], r['distance']) == (30000, 30000, 0, 2.0)


def test_likely_reaction_to_a_committed_move_crumples():
    c = Cap()
    c.set('p2', 10, 70, act_st_name='ATCK', action_id=HP5, action_frame=lambda i: i - 10)   # Ken 5HP from frame 10
    c.drive_impact('p1', 30)                                          # 20 frames into it: a likely reaction
    c.set('p2', 55, 134, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 135 - i)
    c.set('p2', 55, 260, hp=9000, hp_recoverable_cap=9000)
    c.hit('p1', 55, DIMP, 1000, fw=True)                              # punish counter: a crumple, far from the wall
    r = _only(c.facts())
    assert (r['context'], r['opp_frames_in'], r['read_kind'], r['opp_action_class']) == ('vs committed move', 20, 'likely reaction', 'move')
    assert r['outcome'] == 'crumple'
    assert (r['net_di'], r['dmg_dealt'], r['dmg_taken'], r['net']) == (1000, 1000, 0, 1000)


def test_a_read_under_15_frames_is_not_a_reaction():
    c = Cap()
    c.set('p2', 25, 70, act_st_name='ATCK', action_id=HP5, action_frame=lambda i: i - 25)
    c.drive_impact('p1', 30)                                          # 5 frames into the 5HP: a read
    r = _only(c.facts())
    assert (r['context'], r['opp_frames_in'], r['read_kind']) == ('vs committed move', 5, 'read')


def test_answer_to_drive_impact_breaks_their_armor_and_theirs_is_armor_broken():
    c = Cap()
    c.drive_impact('p2', 20)                                          # Ken's Drive Impact
    c.hit('p2', 45, DIMP, 0, absorbed=True)                           # ... absorbed by Ryu's armor (Ryu stays in his move)
    c.drive_impact('p1', 35)                                          # Ryu answers 15 frames into it
    c.set('p2', 60, 120, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 121 - i)
    c.set('p2', 60, 260, hp=8500, hp_recoverable_cap=8500)
    c.hit('p1', 60, DIMP, 1500)
    f = c.facts()
    me, them = _only(f, 'p1'), _only(f, 'p2')
    assert (me['context'], me['read_kind'], me['opp_frames_in']) == ('answer to Drive Impact', 'answer to Drive Impact', 15)
    assert me['outcome'] == 'broke their armor' and me['net'] == 1500
    assert them['context'] == 'cold read' and them['outcome'] == 'armor broken' and them['net'] == -1500


def test_caught_by_a_reversal_super_in_startup_is_armor_broken_despite_the_freeze():
    # the opponent's super flash freezes the Drive Impact (action_frame holds at 10) for 56 capture frames; the super then
    # catches the player, whose state shows the hold on the first frame out of the Drive Impact. Before the fix the capture
    # frames since the start (71) read 'whiffed'.
    c = Cap()
    c.drive_impact('p1', 20, 90)
    c.set('p1', 30, 85, action_frame=10)
    c.set('p1', 86, 90, action_frame=lambda i: i - 75)
    c.set('p1', 91, 130, act_st_name='HOLD', action_id=DMG, action_frame=0)
    c.set('p1', 100, 260, hp=8000, hp_recoverable_cap=8000)
    c.set('p2', 30, 130, act_st_name='SUPER', action_id=HP5)
    c.hit('p2', 100, HP5, 2000)
    r = _only(c.facts())
    assert r['outcome'] == 'armor broken' and r['net'] == -2000


def test_whiff_with_no_contact():
    c = Cap()
    c.drive_impact('p1', 20)
    r = _only(c.facts())
    assert (r['outcome'], r['contact_frames'], r['block_adv']) == ('whiffed', None, None)


def test_wake_up_context():
    c = Cap()
    c.set('p2', 5, 40, act_st_name='DOWN', action_id=DMG)
    c.drive_impact('p1', 30)
    r = _only(c.facts())
    assert (r['context'], r['opp_action_class'], r['read_kind']) == ('wake-up', 'wakeup', 'read')


# ---- near-free chances (Q6, refinement 4) --------------------------------------------------------------------------------

def test_near_free_burnout_counted_once_and_short_or_hitstun_windows_left_out():
    c = Cap(300)
    c.set('p2', 10, 140, burnout=True, drive=0)                       # 131 frames burnt out, Ryu holds 3 bars: one chance
    c.set('p2', 160, 170, burnout=True, drive=0)                      # 11 frames: shorter than a Drive Impact's startup
    nf = [x for x in c.facts()['chances'] if x['side'] == 'p1' and x['cls'].startswith('nf_')]
    assert [(x['cls'], x['taken']) for x in nf] == [('nf_burnout', 0)]

    c = Cap(300)
    c.set('p2', 10, 140, burnout=True, drive=0)
    c.set('p1', 5, 145, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 146 - i)   # in hitstun the whole time
    assert not [x for x in c.facts()['chances'] if x['side'] == 'p1' and x['cls'].startswith('nf_')]


def test_near_free_taken_marks_the_row_and_the_counters():
    c = Cap(300)
    c.set('p2', 10, 200, burnout=True, drive=0)
    c.drive_impact('p1', 60)
    f = c.facts()
    r = _only(f)
    assert r['near_free'] == 'burnout' and r['opp_burnout'] == 1
    rows, chances = DI.build_rows('S1', [('TESTDI01', {'p1': 1, 'p2': 2}, {'p1': 'Ryu', 'p2': 'Ken'}, f)])
    m = DI.counters(rows, chances)[('TESTDI01', 1)]
    assert (m['dinf_chances'], m['dinf_taken'], m['dinf_bo_chances'], m['dinf_bo_taken']) == (1, 1, 1, 1)
    assert (m['dix_n'], m['dix_opp_burnout'], m['dix_cold_n'], m['dix_cold_neutral_n']) == (1, 1, 1, 1)


def test_poker_chances_and_opp_shown():
    c = Cap(400)
    for a in (20, 120, 220):                                          # Ken shows 5HP three times, Ryu free with a bar
        c.set('p2', a, a + 30, act_st_name='ATCK', action_id=HP5, action_frame=lambda i, a=a: i - a)
    c.drive_impact('p1', 240)                                         # Drive Impact into the third, 20 frames in
    f = c.facts()
    rows, chances = DI.build_rows('S1', [('TESTDI01', {'p1': 1, 'p2': 2}, {'p1': 'Ryu', 'p2': 'Ken'}, f)])
    assert rows[0]['opp_shown'] == 2                                  # two 5HPs shown before this one
    m = DI.counters(rows, chances)[('TESTDI01', 1)]
    assert (m['dic_move_chances'], m['dic_move_taken']) == (3, 1)
    assert m['dic_move_net'] == rows[0]['net']


# ---- database and registry -----------------------------------------------------------------------------------------------

def test_store_writes_rows_and_counters(tiny_db):
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, cfn_id, name) VALUES (1, '900000001', 'P1-Test'), (2, '900000002', 'P2-Test')")
    con.execute("INSERT INTO sets (set_key) VALUES ('S1')")
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) "
                "VALUES ('TESTDI01', 'S1', 1, 1, 2, 'Ryu', 'Ken')")
    c = Cap()
    c.drive_impact('p1', 20)
    c.set('p2', 45, 83, act_st_name='DEF', action_id=GUARD, blockstun=lambda i: 84 - i)
    rows = DI.store(con, 'S1', facts={'TESTDI01': c.facts()})
    assert len(rows) == 1
    got = con.execute('SELECT player_id, opp_id, char, context, outcome, block_adv FROM drive_impact_events').fetchall()
    assert got == [(1, 2, 'Ryu', 'cold read', 'blocked', -3)]
    st = dict(con.execute("SELECT metric, value FROM set_stats WHERE player_id = 1 AND metric LIKE 'dix_%'").fetchall())
    assert st['dix_n'] == 1 and st['dix_cold_n'] == 1 and st['dix_cold_hit'] == 0
    assert con.execute("SELECT value FROM set_stats WHERE player_id = 2 AND metric = 'dix_n'").fetchone() == (0,)
    DI.store(con, 'S1', facts={'TESTDI01': c.facts()})                # runs again without doubling
    assert con.execute('SELECT COUNT(*) FROM drive_impact_events').fetchone() == (1,)


def test_ingest_step_and_registry():
    from shotokan.review import ingest
    names = [s[0] for s in ingest.STEPS]
    assert 'driveimpact' in names and names.index('driveimpact') < names.index('commit')
    keys = {m.key for m in M.ALL}
    for k in ('di_combo', 'di_answer_hit_pct', 'di_committed_net', 'di_cold_neutral', 'di_near_free_taken_pct',
              'di_reaction_pct', 'di_vs_drive_rush_pct', 'di_vs_drive_impact_net', 'di_on_burnout_pct'):
        assert k in keys and k not in M.INTERNAL
    stored = set(DI.KEYS)
    for m in M.ALL:
        if m.key.startswith('di_') or (m.num or '').startswith(('dix_', 'dinf_', 'dic_')):
            assert set(m.stored()) <= stored, m.key                  # every new metric reads counters the step writes
            text = ' '.join(str(v) for v in m.row() if v)
            assert not re.search(r'sean|shog', text, re.I), m.key
            words = re.sub(r'(?i)likely[ -]reactions?', '', f'{m.label} {m.meaning}')
            assert 'reaction' not in words.lower(), m.key                # refinement 5: a reaction is always 'likely'
