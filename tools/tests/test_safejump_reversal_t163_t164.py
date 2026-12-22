"""T-163 / T-164 (2026-12-21): the back dash out of the hit states, and defender-aware safe-jump numbers.

T-163. The capture state NOKI is the back dash (BAS_DASH_B; wakeup.py), never hitstun. timeline.py had it in HELD_ST, so a
back dash in neutral opened an 'exchange' and a neutral_reset row followed it; safejump.py had it in HIT_ST, so a back dash
right before a knockdown with no logged hit was taken for the knockdown hit (kd_frame, kd_adv). Both tests fail on the old
sets.

T-164. The coaching rule of 2026-12-21: the number against a wake-up = the jumper's standard number - (the defender's fastest
usable reversal startup - 5) (shotokan/wakerev.py, table from frame data's invuln_moves). A super needs its bars, an OD move
2+ Drive bars and no burnout, an enhanced (stocked) move a stock; otherwise the fastest free one; an armored reversal flags
the knockdown 'safe jump beaten by armor'. The table tests use a made-up invuln_moves (no wiki data: the public tools repo
ships without it); the classify tests fail on the old code (fixed +42, no sj_magic / rev_* / armor).

Synthetic captures from test_driveimpact_t162 (made-up players, Ryu vs Ken); no real player, replay or set.
"""
import pytest

import shared_core_analyze as A
from shotokan import safejump as SJ
from shotokan import timeline as TL
from shotokan import wakerev as WR
from test_driveimpact_t162 import Cap, NAMES, DMG

BACKDASH = dict(act_st_name='NOKI')


def _loaded(c):
    d = dict(charge=None, frames=c.frames, hits=c.hits, move_names=NAMES, projectiles=[], stats=[],
             info=dict(p1_char='Ryu', p2_char='Ken', p1_name='P1-Test', p2_name='P2-Test', replay_id='TESTSJ01',
                       round_results=[dict(finish_type=0, round=1, win_player=0)]))
    char, mn = A.label_capture(d)
    return d, char, mn


# ---- T-163: timeline ------------------------------------------------------------------------------------------------------

def _triggers(c):
    rows = TL.facts_from_capture(None, loaded=_loaded(c))
    i = TL.ROW_COLS.index('trigger')
    return [r for r in rows if r[i] == 'neutral_reset']


def test_back_dash_in_neutral_is_no_exchange():
    c = Cap()
    c.set('p2', 50, 70, posX=lambda i: 1.0 + (i - 49) * 0.05, **BACKDASH)   # Ken back dashes, nothing touches anyone
    c.set('p2', 71, 260, posX=2.05)
    assert _triggers(c) == []                                         # before T-163: a neutral_reset at frame 71


def test_a_hit_still_ends_in_a_neutral_reset():
    c = Cap()
    c.set('p2', 50, 70, act_st_name='DAMAGE', action_id=DMG, hitstun=lambda i: 71 - i)
    assert len(_triggers(c)) == 1


# ---- T-163: safejump's knockdown hit --------------------------------------------------------------------------------------

def test_back_dash_before_a_knockdown_is_not_the_knockdown_hit():
    c = Cap()
    c.set('p2', 40, 60, posX=lambda i: 1.0 + (i - 39) * 0.05, **BACKDASH)   # a back dash, then down with no logged hit
    c.set('p2', 61, 100, act_st_name='DOWN', action_id=DMG)
    c.set('p2', 101, 120, act_st_name='GETUP', action_id=DMG)
    rows, _ = SJ.facts_from_capture(None, loaded=_loaded(c))
    r = [x for x in rows if x['side_def'] == 'p2']
    assert len(r) == 1
    assert r[0]['kd_frame'] == 61 and r[0]['kd_adv'] is None         # before T-163: kd_frame 40 (the back dash's first frame)
    assert r[0]['def_drive_w'] == 30000 and r[0]['def_super_w'] == 0 and r[0]['def_burnout_w'] == 0 and r[0]['def_stock_w'] is None


# ---- T-164: the reversal table (made-up frame data) -----------------------------------------------------------------------

FD = {
    'Slowdp': {   # an Ed-like character: the free reversal is a 10f anti-air DP
        '623LP': dict(name='LP Slow Upper', cmn='LP DP', startup='10', air=[1, 15]),
        '623PP': dict(name='OD Slow Upper', cmn='OD DP', startup='13', full=[1, 16]),
        '236236P': dict(name='Big Super', cmn='Super Art Level 3', startup='10', full=[1, 14]),
        'HPHK': dict(name='Drive Impact: Thing', cmn='Drive Impact', startup='26', armor=[1, 27]),
        '6HPHK': dict(name='Drive Reversal: Thing', cmn='Drive Reversal', startup='20(18)', full=[1, 20]),
    },
    'Stocky': {   # a Lily-like character: 6f free, 4f with a stock, a 5+2 super
        '623LP': dict(name='LP Spin', cmn='LP DP', startup='6', air=[1, 10]),
        '623LP (enhanced)': dict(name='LP Spin (enhanced)', cmn='LP DP (enhanced)', startup='4', air=[1, 10]),
        '214214P': dict(name='Wind Super', cmn='Super Art Level 3', startup='5+2', full=[1, 8]),
        '214214P (CA)': dict(name='Wind Super (Critical Art)', cmn='Critical Art', startup='5+2', full=[1, 8]),
        '236236K (air)': dict(name='Air Super', cmn='Super Art Level 2 (air)', startup='3', full=[1, 12]),
    },
    'Armory': {   # an E. Honda-like character: no free reversal, an armored OD move, a 7f SA1
        '46PP': dict(name='OD Headbutt', cmn='OD Headbutt', startup='9', armor=[1, 8]),
        '236236P': dict(name='Small Super', cmn='Super Art Level 1', startup='7', strike=[1, 11]),
        '22K': dict(name='Counter Stance', cmn='Counter', startup='6', full=[1, 14]),
        '42684268P': dict(name='Grab Super', cmn='Command Grab Super', startup='6+0', full=[1, 7]),
    },
}


@pytest.fixture
def fd(monkeypatch):
    monkeypatch.setattr(WR, '_raw', lambda char: FD.get(char))
    WR.entries.cache_clear()
    yield
    WR.entries.cache_clear()


def test_startup_parsing():
    assert [WR.startup_of(x) for x in ('5', '5+2', '20(18)', '12(18/50)', '6+0', None, '')] == [5, 7, 20, 12, 6, None, None]


def test_table_rows(fd):
    got = {c: [(e['move'], e['kind'], e['res'], e['startup']) for e in WR.entries(c)] for c in FD}
    assert got['Slowdp'] == [('LP Slow Upper', 'anti-air', 'free', 10), ('Big Super', 'invincible', 'SA3', 10),
                             ('OD Slow Upper', 'invincible', 'od', 13)]          # no Drive Impact / Drive Reversal
    assert got['Stocky'] == [('LP Spin (enhanced)', 'anti-air', 'stock', 4), ('LP Spin', 'anti-air', 'free', 6),
                             ('Wind Super', 'invincible', 'SA3', 7)]               # no CA, no air version
    assert got['Armory'] == [('Small Super', 'invincible', 'SA1', 7), ('OD Headbutt', 'armor', 'od', 9)]   # no counter, no grab


def test_usable_needs_the_resources(fd):
    assert WR.usable('Slowdp', 0, 1, 0)['startup'] == 10                      # burnt out, no bars: the free DP
    assert WR.usable('Stocky', 60000, 0, 30000, 0)['startup'] == 6            # SA3 (7f) is slower than the free 6f
    assert WR.usable('Stocky', 60000, 0, 30000, 1)['move'] == 'Stocky LP Spin (enhanced)' + WR.LIKELY
    assert WR.usable('Stocky', None, None, None, None, def_move='Stocky Tomahawk Buster (wind) (L)')['startup'] == 4
    a = WR.usable('Armory', 20000, 0, 0)
    assert (a['move'], a['armor']) == (None, 'Armory OD Headbutt')
    a = WR.usable('Armory', 20000, 1, 10000)                                  # burnt out: no OD; one bar: SA1
    assert (a['move'], a['startup'], a['armor']) == ('Armory Small Super', 7, None)
    assert WR.usable('Armory', 10000, 0, 0) == dict(move=None, startup=None, res=None, armor=None)
    assert WR.magic(42, 10) == 37 and WR.magic(42, 4) == 43 and WR.magic(46, 5) == 46 and WR.magic(42, None) == 42


def test_lily_stocks_counted_from_actions():
    names = {1: 'BAS_STD_Loop', 2: 'SPA_CondorWind_L_START', 3: 'SPA_CondorWind_START_OD', 4: 'SPA_TomahawkBuster_Wind_START'}
    seq = [1] * 10 + [2] * 5 + [1] * 50 + [3] * 5 + [1] * 50 + [2] * 5 + [1] * 50 + [4] * 5 + [1] * 10
    frames = [dict(round=0 if k < 120 else 1, p1=dict(action_id=a)) for k, a in enumerate(seq)]
    st = WR.lily_stocks(frames, 'p1', lambda k: names[seq[k]])
    assert st[9] == 0 and st[10] == 1 and st[65] == 3 and st[120] == 3 and st[175] == 2   # +1, OD +2, cap 3, carried, -1


# ---- T-164: classify -----------------------------------------------------------------------------------------------------

def _row(defender, d, **kw):
    r = dict(attacker_char='Ryu', defender_char=defender, kd_adv=45, dist_free=1.0, contact='block', contact_rel=0,
             jump_rel=-d, air_rel=-5, land_rel=3, air_move='Ryu j.HK', choice='jump',
             def_drive_w=0, def_super_w=0, def_burnout_w=1, def_stock_w=None)
    r.update(kw)
    return SJ.classify(r, {})


def test_slow_reversal_lowers_the_number(fd):
    r = _row('Slowdp', 38)
    assert (r['sj_magic'], r['rev_startup'], r['rev_move']) == (37, 10, 'Slowdp LP Slow Upper')
    assert (r['jump_class'], r['choice'], r['sj_available']) == ('safe', 'safe jump', 1)   # before T-164: meaty (38 < 42)


def test_stocked_fast_reversal_raises_the_number(fd):
    r = _row('Stocky', 42, def_stock_w=1)
    assert (r['sj_magic'], r['jump_class']) == (43, 'meaty')                 # before T-164: safe at 42
    assert _row('Stocky', 42, def_stock_w=0)['jump_class'] == 'safe'        # 6f free: 41


def test_armored_reversal_is_not_safe(fd):
    r = _row('Armory', 44, def_drive_w=30000, def_burnout_w=0)
    assert r['jump_class'] == 'meaty' and r['sj_available'] == 0
    assert r['exception'] == 'safe jump beaten by armor (Armory OD Headbutt)'
    r = _row('Armory', 44, def_drive_w=30000, def_burnout_w=1)              # burnt out: no OD; no bars: nothing usable
    assert (r['jump_class'], r['sj_magic'], r['rev_move'], r['exception']) == ('safe', 42, None, None)


def test_unknown_resources_use_the_free_reversal(fd):
    r = _row('Slowdp', 38, def_drive_w=None, def_super_w=None, def_burnout_w=None)
    assert r['sj_magic'] == 37
    r = _row('Armory', 44, def_drive_w=None, def_super_w=None, def_burnout_w=None)
    assert r['exception'] is None and r['sj_magic'] == 42


def test_counted_stock_is_marked_likely(fd):
    # Q2 follow-up (2026-12-21): a stock reversal known only from the counted stock is 'likely' until stocks carrying between
    # rounds is checked in training mode; seen on the wake-up (a Wind Tomahawk Buster) it is certain
    r = _row('Stocky', 42, def_stock_w=1)
    assert r['rev_move'] == 'Stocky LP Spin (enhanced) (likely: stock counted from her actions)' and r['sj_magic'] == 43
    seen = WR.usable('Stocky', None, None, None, 0, def_move='Stocky Tomahawk Buster (wind) (L)')
    assert seen['move'] == 'Stocky LP Spin (enhanced)'
    assert WR.usable('Stocky', 0, 1, 0, 0)['move'] == 'Stocky LP Spin'                       # no stock: free, unmarked
    assert '(likely: stock counted from her actions)' in WR.table_text('Stocky')
