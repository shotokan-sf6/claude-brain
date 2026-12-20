"""T-154 B2: the generated Quick reads' 'Drive Rush / Impact checked' leak.

quick_review_reads.LENS_FIX keyed the leak 'Drive Rush / Drive Impact', but the analyzer names the lens 'Drive Rush / Impact
checked' (shared_core_analyze; metrics.LENSES), so a player hit out of their own Drive Rush or Drive Impact never got the
leak, its fix or its training block. Synthetic players only.
"""
import collections as C

import pytest

import quick_review_reads as Q
from shotokan import metrics

ME, OPP = 'P1-Test', 'P2-Test'
NAME = 'Hit out of your Drive Rush or Drive Impact'


def _hit(att, lens=None, vm=None, dmg=1000, timer=60):
    vic = OPP if att == ME else ME
    return dict(game_id='G1', game_no=1, round=1, round_timer=timer, attacker=att, victim=vic, damage=dmg, hits_in_combo=1,
                starter='2MK', hit_kind='clean hit', anti_air=False, situation='neutral', lens=lens if vic == ME else None,
                victim_state=None, victim_move=vm, note=None, drive_spent=0, super_spent=0, drive_gained=0, drive_damage=0,
                knockdown=0, kd_adv=None, corner_dist=None)


def _set(hits):
    g = dict(game_id='G1', game_no=1, winner=OPP, round_score='0-2', round_winners=f'{OPP}, {OPP}', played_time=None, p1_mr=None,
             p2_mr=None, p1_rank='Platinum', p2_rank='Platinum', p1=ME, p1_control='C', p2_control='C', set_score_after='0-1')
    s = dict(focus_games=0, opp_games=1, played_date='2026-01-01', format='FT2', note=None, games_missing=0, focus_char='Cammy',
             opp_char='Ryu', ranked=1, review='Quick')
    return dict(s=s, opp=OPP, games=[g], hits=list(hits), ev=[], tim=[], use=[C.defaultdict(C.Counter)], prog=['0-1'], docs={}, ss={})


@pytest.fixture(autouse=True)
def _player(monkeypatch):
    monkeypatch.setattr(Q, 'ME', ME)
    monkeypatch.setattr(Q, 'ARCH', None)


def test_drive_rush_impact_leak_and_fix_come_out():
    hits = [_hit(OPP, 'Drive Rush / Impact checked', 'Drive Rush', 1500, t) for t in (80, 60, 40)]
    d, _ = Q.build_set('Set 1', 1, 'K', _set(hits))
    leak = [h for h in d['habits'] if h['habit'] == NAME]
    assert len(leak) == 1 and leak[0]['kind'] == 'Leak' and leak[0]['times'] == 3   # was missing: the key never matched
    assert [f['fix'] for f in d['fixes']] == [NAME] and 'Drive Rush after a confirmed hit' in d['fixes'][0]['drill']
    assert d['training'][0]['focus'] == NAME
    assert [r for r in d['story'] if r['headline'] == NAME and r['polarity'] == 'To improve']


def test_every_lens_fix_key_is_an_analyzer_lens():
    assert set(Q.LENS_FIX) <= set(metrics.LENSES), set(Q.LENS_FIX) - set(metrics.LENSES)
