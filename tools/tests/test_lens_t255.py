"""T-255 (shog, 2026-12-26): a wake-up invincible reversal through a meaty reads 'Own offense beaten by an invincible reversal',
not 'Whiff punished' (a meaty that is active or recovering makes it a punish counter); real whiff punishes keep their label, and
whiffed throws / throw techs are their own habits. Also the renamed style label (Reversal-happy). Synthetic data only."""
import json, os

import pytest

import quick_review_reads as Q
import shared_core_analyze as A
import spectra as SP
from shotokan import revlens as L
from test_quick_reads_lens_t154 import ME, OPP, _hit, _set

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'drive_lens.json')


@pytest.mark.parametrize('char,move,woke,lens', [
    ('Terry', 'Rising Tackle (OD)', True, L.INVINCIBLE),       # the wake-up OD reversal through a meaty
    ('Terry', 'Rising Tackle (OD)', False, 'Whiff punished'),  # the same move, not on wake-up
    ('Ryu', 'SA3 Shin Shoryuken', True, L.INVINCIBLE), ('Ryu', 'SA3 Shin Shoryuken', False, 'Whiff punished'),
    ('Cammy', '2MP', True, 'Whiff punished')])                 # a wake-up button on a move that whiffed (T-146's case)
def test_punish_lens(char, move, woke, lens):
    assert L.punish_lens(char, move, woke) == lens


def _first_hit(tmp_path, before, move, phases=1):
    """The fixture's first hit, rebuilt: the attacker's `move` (a raw name) punish-counters a 5HP; `before` = the attacker's
    state in the frames before the move (GETUP: out of wake-up, FOOTWORK: neutral). phases 2: the move goes on as a second action
    just before the hit, as supers and Drive Reversals do."""
    d = json.load(open(FIXTURE, encoding='utf-8'))
    d['move_names']['p1']['0100'], d['move_names']['p2']['0200'] = move, 'ATK_5HP'
    h = d['hits'][0]; h['victim_counter'] = dict(dm=False, fw=True, trg=2)
    for x in d['frames']:
        if x['i'] <= 30 and x['p2']['action_id'] == 200: x['p2']['act_st_name'] = 'ATCK'
        if 22 <= x['i'] <= 30: x['p1'].update(act_st_name='SPECIAL', **(dict(action_frame=x['i'] - 29) if phases == 2 and x['i'] >= 29 else {}))
        elif x['i'] < 22: x['p1']['act_st_name'] = before
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(d), encoding='utf-8')
    return next(r for r in A.analyze(str(p), 1, 'P1-Test')['rows'] if r['frame'] == 30)


@pytest.mark.parametrize('before,move,lens', [
    ('GETUP', 'SPA_SYORYU_EX', L.INVINCIBLE),            # through the meaty: was 'Whiff punished'
    ('FOOTWORK', 'SPA_SYORYU_EX', 'Whiff punished'),     # a real whiff punish with an OD move
    ('FOOTWORK', 'SAA_SHINSYORYU', 'Whiff punished'),    # and with a super
    ('GETUP', 'ATK_2MP', 'Whiff punished')])             # a wake-up button on a whiffed move
@pytest.mark.parametrize('phases', [1, 2])
def test_analyzer_lens(tmp_path, before, move, lens, phases):
    r = _first_hit(tmp_path, before, move, phases)
    assert (r['lens'], r['hit_kind'], r['victim_move']) == (lens, 'punish counter', '5HP')


def test_leaks_split_throws_from_buttons(monkeypatch):
    monkeypatch.setattr(Q, 'ME', ME); monkeypatch.setattr(Q, 'ARCH', None)
    hs = ([_hit(OPP, 'Whiff punished', '5HP', 1000, t) for t in (90, 80, 70)] + [_hit(OPP, 'Whiff punished', 'Throw attempt', 900, t) for t in (60, 50, 40)]
          + [_hit(OPP, 'Whiff punished', 'Throw tech attempt', 800, t) for t in (30, 20, 10)])
    d, _ = Q.build_set('Set 1', 1, 'K', _set(hs))
    got = {h['habit']: h['times'] for h in d['habits'] if h['kind'] == 'Leak'}
    assert got == {'Whiffed buttons punished': 3, 'Whiffed throws punished': 3, 'Throw techs punished (likely shimmies)': 3}   # was one habit, 9 times


def test_leak_key_leaves_other_lenses_alone():
    assert Q.leak_key(dict(lens='Unsafe move punished', victim_move='Throw attempt')) == 'Unsafe move punished'
    assert Q.leak_key(dict(lens=None, victim_move='5HP')) == 'Unclear / super'


def test_reversal_happy_label():
    lab = SP.style_labels(dict(initiative=1, risk=5))
    assert [x['label'] for x in lab] == ['Reversal-happy']
    names = {n for _, _, m in SP.PAIRS for n in m.values()}
    assert set(SP.RENAMED.values()) <= names and not set(SP.RENAMED) & names
    assert {'Gambler', 'Grinder', 'Cautious'} <= names
