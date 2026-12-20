"""T-153: the generated Quick reads (quick_review_reads.build_set) on a hand-built set.

1. 'Counter hits in pressure' (habit and story row) counted every counter hit and punish counter in the set; it now counts
   counter hits with hits.situation 'pressure' only, with punish counters there named apart.
2. The story row 'N anti-airs / Their jumps were answered' was Worked well whenever the player landed 2, even beside the
   'Anti-airs X vs Y' leak; it now needs a real edge (no fewer than the opponent, the anti-air rate on free jump-ins faced).
3. Same patterns elsewhere: 'Throws landed' was a strength even when the opponent teched more throws than landed; the Drive
   Rush leak said 'Raw' over every Drive Rush hit; the summary finding called counter hits + punish counters 'Counter hits'.
Synthetic players and replay ids only.
"""
import collections as C

import pytest

import quick_review_reads as Q

ME, OPP = 'P1-Test', 'P2-Test'


def _game(no, gid):
    return dict(game_id=gid, game_no=no, winner=ME, round_score='2-1', round_winners=f'{ME}, {OPP}, {ME}', played_time=None,
                p1_mr=None, p2_mr=None, p1_rank='Platinum', p2_rank='Platinum', p1=ME, p1_control='C', p2_control='C',
                set_score_after=f'{no}-0')


def _hit(att, kind='clean hit', sit='neutral', dmg=1000, aa=False, starter='2MK', lens=None, vm=None, game=1, timer=60):
    vic = OPP if att == ME else ME
    return dict(game_id=f'G{game}', game_no=game, round=1, round_timer=timer, attacker=att, victim=vic, damage=dmg, hits_in_combo=1,
                starter=starter, hit_kind=kind, anti_air=aa, situation=sit, lens=lens if vic == ME else None,
                victim_state=None, victim_move=vm, note=None, drive_spent=0, super_spent=0, drive_gained=0, drive_damage=0,
                knockdown=0, kd_adv=None, corner_dist=None)


def _set(hits, ev=(), ss=None, games=1):
    gs = [_game(i, f'G{i}') for i in range(1, games + 1)]
    s = dict(focus_games=games, opp_games=0, played_date='2026-01-01', format='FT2', note=None, games_missing=0,
             focus_char='Cammy', opp_char='Ryu', ranked=1, review='Quick')
    use = [C.defaultdict(C.Counter) for _ in gs]
    return dict(s=s, opp=OPP, games=gs, hits=list(hits), ev=list(ev), tim=[], use=use, prog=[g['set_score_after'] for g in gs],
                docs={}, ss=ss or {})


@pytest.fixture(autouse=True)
def _player(monkeypatch):
    monkeypatch.setattr(Q, 'ME', ME)
    monkeypatch.setattr(Q, 'ARCH', None)


def _build(D):
    d, stats = Q.build_set('Set 1', 1, 'K', D)
    return d, stats


def _habit(d, name):
    return [h for h in d['habits'] if h['habit'] == name]


def _story(d, start):
    return [r for r in d['story'] if r['scope'] == 'set' and r['headline'].endswith(start)]


def test_counter_hits_in_pressure_counts_only_pressure_counter_hits():
    hits = ([_hit(ME, 'counter hit', 'pressure', 1500) for _ in range(5)] + [_hit(ME, 'counter hit', 'neutral') for _ in range(10)]
            + [_hit(ME, 'punish counter', 'punish') for _ in range(8)] + [_hit(ME, 'punish counter', 'pressure', 2000) for _ in range(2)])
    d, _ = _build(_set(hits))
    h = _habit(d, 'Counter hits in pressure')
    assert len(h) == 1 and h[0]['times'] == 5           # was 25: every CH and PC in the set
    assert '7,500 damage' in h[0]['fix'] and '2 punish counters' in h[0]['fix']
    st = [r for r in d['story'] if r['scope'] == 'set' and 'counter hits' in r['headline']]
    assert [r['headline'] for r in st] == ['5 counter hits in pressure']


def test_no_pressure_habit_when_counter_hits_came_outside_pressure():
    hits = [_hit(ME, 'counter hit', 'neutral') for _ in range(20)] + [_hit(ME, 'punish counter', 'punish') for _ in range(10)]
    d, _ = _build(_set(hits))
    assert not _habit(d, 'Counter hits in pressure')
    assert not [r for r in d['story'] if 'counter hits' in r['headline']]


def test_anti_airs_not_a_strength_beside_the_leak():
    # the repro's shape: 2 anti-airs vs 9, the opponent anti-aired 6 of 15 free jump-ins, the player 2 of 4
    hits = [_hit(ME, aa=True, starter='2MP') for _ in range(2)] + [_hit(OPP, aa=True, starter='5HP') for _ in range(9)]
    ss = {ME: dict(jump_ins_anti_aired=2, jump_ins_free=4), OPP: dict(jump_ins_anti_aired=6, jump_ins_free=15)}
    d, _ = _build(_set(hits, ss=ss))
    assert _habit(d, 'Anti-airs 2 vs 9')
    assert not _story(d, 'anti-airs')                    # was '2 anti-airs' marked Worked well


def test_anti_airs_strength_needs_an_edge():
    ss = {ME: dict(jump_ins_anti_aired=5, jump_ins_free=6), OPP: dict(jump_ins_anti_aired=1, jump_ins_free=5)}
    hits = [_hit(ME, aa=True, starter='2MP') for _ in range(5)] + [_hit(OPP, aa=True, starter='5HP')]
    d, _ = _build(_set(hits, ss=ss))
    row = _story(d, 'anti-airs')
    assert len(row) == 1 and row[0]['polarity'] == 'Worked well' and '5 of 6' in row[0]['detail']
    # same counts, but the player let most free jump-ins through: no strength
    ss_low = {ME: dict(jump_ins_anti_aired=2, jump_ins_free=12), OPP: dict(jump_ins_anti_aired=1, jump_ins_free=5)}
    d, _ = _build(_set([_hit(ME, aa=True) for _ in range(2)] + [_hit(OPP, aa=True)], ss=ss_low))
    assert not _story(d, 'anti-airs')
    # tied counts with nothing to rate: no edge
    d, _ = _build(_set([_hit(ME, aa=True) for _ in range(2)] + [_hit(OPP, aa=True) for _ in range(2)]))
    assert not _story(d, 'anti-airs')


def test_aa_strength_rules():
    assert not Q.aa_strength(2, 9)
    assert not Q.aa_strength(3, 4, {'jump_ins_anti_aired': 3, 'jump_ins_free': 3})
    assert Q.aa_strength(3, 1)
    assert not Q.aa_strength(4, 2, {'jump_ins_anti_aired': 4, 'jump_ins_free': 8}, {'jump_ins_anti_aired': 2, 'jump_ins_free': 3})
    assert Q.aa_strength(4, 2, {'jump_ins_anti_aired': 4, 'jump_ins_free': 8}, {'jump_ins_anti_aired': 1, 'jump_ins_free': 4})


def test_throws_landed_not_a_strength_when_teched_more():
    hits = [_hit(ME, 'throw', 'neutral', starter='Throw') for _ in range(3)]
    ev = [dict(game_id='G1', round=1, round_timer=50, player=OPP, type='throw tech', note='') for _ in range(5)]
    d, _ = _build(_set(hits, ev=ev))
    assert not _habit(d, 'Throws landed')                # was a Strength: '3 throws landed vs 5 teched. Keep throwing'
    d, _ = _build(_set(hits + [_hit(ME, 'throw', 'neutral', starter='Throw') for _ in range(4)], ev=ev))
    assert _habit(d, 'Throws landed')


def test_drive_rush_leak_label_matches_count():
    hits = [_hit(OPP, vm='Drive Rush', lens='Drive Rush / Impact checked', game=g) for g in (1, 1, 2)]
    d, _ = _build(_set(hits, games=2))
    assert _habit(d, 'Drive Rush checked repeatedly, no adjustment')
    assert not [h for h in d['habits'] if h['habit'].startswith('Raw Drive Rush')]


def test_summary_finding_names_punish_counters():
    hits = [_hit(ME, 'counter hit', 'pressure'), _hit(ME, 'punish counter', 'punish'), _hit(OPP, 'counter hit', 'neutral')]
    d, _ = _build(_set(hits))
    f = d['findings'][0]['finding']
    assert 'Counter hits + punish counters 2/1 (in pressure 1/0)' in f
