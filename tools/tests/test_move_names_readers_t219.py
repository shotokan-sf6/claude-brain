"""What reads the move names (T-219, 2026-12-24, after the check of the first version).

1. An id several versions of a move share (a tapped and a held button, a Sonic Boom and a Sonic Cross) is named per use.
2. An OD special started out of another special is OD by its Drive, where the id map knows the id as an OD.
3. No reader is left behind with an old name: literals, filters and lookups follow the renamed labels.
Synthetic captures and made-up values only (ADR 0006).
"""
import ast, json, os, re

import pytest

import cancel_measure as CM, combo_efficiency as E, full_review_fireball_drive_rush as FF, mr_band_gaps as B, player_archetype as PA
import shared_core_analyze as A, shared_core_antiair as AA, shared_core_turns as T
from shotokan import capcom as CC, framedata as FD, guard as G, invuln as I, movelabels as MV, moveframes as MF
from test_move_names_t219 import HP, IDLE, _map, capture, labels, run

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 1. ---------------------------------------------------------------- ids shared by versions
MARISA = {686: 'ATK_4HP_MAX', 684: 'ATK_4HP_HIT', 685: 'ATK_4HP_MISS', 687: 'ATK_4HP_MAX_HIT', 688: 'ATK_4HP_MAX_HIT', 607: 'ATK_5HP', 608: 'ATK_5HP_MAX', 609: 'ATK_5HP_MAX', 610: 'ATK_5HP_MAX'}
ZANGIEF = {637: 'ATK_5HP_MAX', 609: 'ATK_5HP', 610: 'ATK_5HP', 638: 'ATK_5HP_MAX', 639: 'ATK_5HP_MAX'}


@pytest.mark.parametrize('char, names, start, tap, held, stay, plain, name', [
    ('Marisa', MARISA, 686, 684, 687, 17, '4HP', '4[HP] (charged)'), ('Marisa', MARISA, 607, 608, 609, 18, '5HP', '5[HP] (charged)'),
    ('Zangief', ZANGIEF, 637, 609, 638, 23, '5HP', '5[HP] (hold)')])
def test_a_tap_and_a_hold_share_their_start(tmp_path, char, names, start, tap, held, stay, plain, name):
    tapped = [(IDLE, 40), (start, 5, HP), (tap, 25), (IDLE, 40)]
    charged = [(IDLE, 40), (start, stay, HP), (held, 25), (IDLE, 40)]
    cut = [(IDLE, 40), (start, stay - 2, HP), (IDLE, 40)]   # neither shows: the plain move, not proven held
    for script, want in ((tapped, plain), (charged, name), (cut, plain)):
        assert set(labels(capture(char, names, script))[40:55]) == {want}
        r = run(tmp_path, capture(char, names, script, hits=(50,)))
        assert {k: v for k, v in r['usage'].items() if 'HP' in k} == {want: 1}
        assert r['hits'][0]['route'] == want


def test_a_tap_right_after_a_hold_is_a_new_use(tmp_path):
    script = [(IDLE, 40), (686, 17, HP), (687, 25), (686, 5, HP), (684, 25), (IDLE, 40)]
    u = run(tmp_path, capture('Marisa', MARISA, script))['usage']
    assert (u.get('4HP'), u.get('4[HP] (charged)')) == (1, 1)


def test_a_boom_with_a_blade_out_is_a_sonic_cross(tmp_path):
    names = {901: 'SPA_SONICBOOM_L', 956: 'SPA_SONICCROSS', 918: 'SPA_Sonicblade_L'}
    cross = labels(capture('Guile', names, [(IDLE, 20), (901, 9, HP), (956, 30), (IDLE, 40)]))
    assert {re.sub(r' \((L|M|H)\)$', '', x) for x in cross[20:59]} == {'Sonic Cross (Sonic Blade~6P)'}
    boom = labels(capture('Guile', names, [(IDLE, 20), (901, 40, HP), (IDLE, 40)]))
    assert {x.split(' (')[0] for x in boom[20:60]} == {'Sonic Boom'}


# 2. ---------------------------------------------------------------- OD out of a special
def test_an_od_out_of_another_special(tmp_path, monkeypatch):
    names = {902: 'SPA_SP0_H', 928: 'SPA_SP1_NGS'}
    script, drive = [(IDLE, 40), (902, 20, HP), (928, 30), (IDLE, 40)], {61: 40000}
    for status, od in (('od', True), ('shared', False)):
        _map(tmp_path, monkeypatch, 'Alex', {928: ('SPA_SP1_NGS', status, None, 50)})
        assert labels(capture('Alex', names, script, drive=drive))[70].endswith('(OD)') is od, status
    _map(tmp_path, monkeypatch, 'Alex', {928: ('SPA_SP1_NGS', 'od', None, 50)})
    assert not labels(capture('Alex', names, script))[70].endswith('(OD)')   # no Drive spent
    assert A.pretty('SPA_HEADPRESS_ODA_K_OD', 'M Bison').count('(OD)') == 1


# 3. ---------------------------------------------------------------- readers
def test_juris_fireballs():
    for f in (lambda lab: FF.is_fb(lab, 'Juri'), lambda lab: lab.startswith(PA.FIREBALLS['Juri'])):
        assert f('Saihasho (236LK)') and f('Saihasho (OD)') and not f('Ankensatsu (236MK)') and not f('Fuhajin (M)')   # 214K: a kick that stores a stock


def test_fireball_drive_rush_reads_the_labelled_names_and_the_guard(monkeypatch):
    guards = {'Body Blow (5LP~MP)': 'mid', 'Low Smash Combination (2HK~HP)': 'mid', 'Slide': 'low', 'Enfold (Scutum~LPLK)': 'throw', 'Sprint (Hayagake)': 'none'}
    monkeypatch.setattr(G, 'guard_of', lambda ch, lab: guards.get(lab))
    kind = lambda raw, lab: FF.attack_kind(raw, lab, 'X')
    assert [kind('ATK_X', k) for k in guards] == ['other strike', 'other strike', 'low strike', 'command grab', None]
    assert kind('NGS', 'Throw attempt') == 'throw' and kind('0205_GRD', 'x') is None
    names = {903: 'SPA_FUHA'}
    cap = capture('Juri', names, [(IDLE, 40), (903, 30, HP), (IDLE, 40)])
    seen = []
    monkeypatch.setattr(A, 'label_capture', lambda c, f=A.label_capture: seen.append(1) or f(c))
    FF.scan_game(cap, {'p1': (1, 'Juri'), 'p2': (2, 'Ryu')})
    assert seen


def test_button_classes_of_the_band_gaps():
    want = {'j.HK (neutral)': 'jump attack', '5LP (1+ drink)': 'light', '4[HP] (charged)': 'heavy', 'Hun Dun (5LP~LP)': 'light', '5MP~HP target combo': 'medium', '2MK': 'medium',
            'Saihasho (236LK)': 'special', 'Kick Way (214KK) (OD)': 'OD special', 'Reverse Edge (Hooligan~2K)': 'special', 'Bitter Strikes (5LP~LK) (requires 1+ drink)': 'light', 'SA1 X': 'super'}
    assert {k: B.cls(k) for k in want} == want


def test_step_input(monkeypatch):
    monkeypatch.setattr(E, 'frame_file', lambda ch: {'aliases': {'Mighty Tiger (Tiger Nexus~6LK)': '214K~6LK', 'Shoryuken': '623?P'}})
    want = {'Mighty Tiger (Tiger Nexus~6LK)': '214K~6LK', 'Hun Dun (5LP~LP)': '5LP~LP', 'Saihasho (236LK)': '236LK', '5[HP] (charged)': '5[HP]', 'Shoryuken (H)': '623HP',
            'Shoryuken (OD)': '623PP', '5HP': '5HP', 'Bitter Strikes (5LP~LK) (requires 1+ drink)': '5LP~LK', 'Unknown': 'Unknown', 'Target combo (5HP~HK)': '5HP~HK'}
    assert {k: E.step_input('X', k) for k in want} == want


def test_a_follow_up_counts_with_its_starter():
    app = lambda lab: bool(T.APPROACH.match(MV.ref_label(lab)))
    assert app('Emergency Stop (Sprint~P)') and app('Emergency Stop (Quick Dash~LK)') and app('Arc Step (Sprint)') and app('Drive Rush') and not app('5MK')
    assert AA.is_neutral_skip('Silent Step (Hooligan~P)') and AA.is_neutral_skip('Kill Switch Break (Kill Rush~6P)') and AA.is_neutral_skip("Razor's Edge Slicer (Hooligan)")
    assert not AA.is_neutral_skip('Reverse Edge') and not AA.is_neutral_skip(None)
    assert not CM.is_cancel('Hun Dun (5LP~LP)') and CM.is_cancel('Senpu Kick (Serenity Stream~MK)')


def _capcom(folder, char, *moves):
    (folder / 'capcom').mkdir(exist_ok=True)
    (folder / 'capcom' / f'{char}.json').write_text(json.dumps({'moves': [dict(dict(section='Special Moves', strength=None, od=False, hit_adv=1, guard='mid', jump=False, raw={}), **m) for m in moves]}), encoding='utf-8')
    CC.clear_cache()


def test_capcom_rows_of_follow_ups_and_holds(tmp_path):
    _capcom(tmp_path, 'guile', dict(name='L Sonic Cross', input='214P > 6LP', strength='L', startup=10, block_adv=-1), dict(name='M Sonic Cross', input='214P > 6MP', strength='M', startup=10, block_adv=-1),
            dict(name='OD Sonic Cross1', input='214P > 6PP', od=True, startup=10, block_adv=6), dict(name='OD Sonic Cross2', input='214P > 6PP', od=True, startup=10, block_adv=6),
            dict(name='Demon Guillotine', input='236K > P', startup=16, block_adv=1), dict(name='Standing Heavy Punch(Charged)', input='5[HP]', startup=23, block_adv=5))
    adv = lambda lab: (CC.find('Guile', lab, str(tmp_path / 'capcom'), {}) or {}).get('block_adv')
    assert adv('Sonic Cross (Sonic Blade~6P)') == -1 and adv('Sonic Cross (Sonic Blade~6P) (OD)') == 6
    assert adv('Demon Guillotine (Demon Raid~P) (OD)') == 1 and adv('5[HP] (charged)') == 5
    CC.clear_cache()


def test_a_target_combo_is_blocked_like_its_last_press(monkeypatch):
    rows = {'2MK > 6MP': dict(guard='low', hits='L*M', name='Drake Fang'), '5LP': dict(guard='mid', hits='H', name='Jab'), '214K > LPLK': dict(guard='throw', hits='T', name='Scutum > Enfold')}
    monkeypatch.setattr(G, '_moves', lambda ch, source='fat': (rows, {}, {}) if source == 'fat' else None)
    G.lookup.cache_clear(); G._lookup.cache_clear()
    try:
        assert G.guard_of('X', 'Drake Fang (2MK~6MP)') == 'overhead'
        assert G.guard_of('X', 'Enfold (Scutum~LPLK) (OD)') == 'throw'
    finally: G.lookup.cache_clear(); G._lookup.cache_clear()


def test_two_moves_never_show_one_name():
    mv = lambda lab, inp, full: dict(kind='normal', label=lab, input=inp, _full=full)
    chars = {'X': {'p': [mv('Hun Dun', '5LP~5LP', 'Hun Dun (5LP~LP)'), mv('Hun Dun', '5LP~5LP~5LP', 'Hun Dun (5LP~LP~LP)'), mv('Jab', '5LP', '5LP'), mv('Jab', '5LP', '5LP')]}}
    MF.own_names(chars)
    assert [m['label'] for m in chars['X']['p']] == ['Hun Dun (5LP~LP)', 'Hun Dun (5LP~LP~LP)', 'Jab', 'Jab']


def test_a_held_or_named_normal_is_still_a_poke_and_a_starter(monkeypatch):
    """Neutral pokes went by a bare button at the start of the label: Zangief's 5[HP] and Lily's Desert Storm (6HP) fell out."""
    assert [MV.button(x) for x in ('5[HP] (hold)', 'Desert Storm (6HP)', '5LP (1+ drink)', 'j.HK (neutral)', '5HP')] == ['5HP', '6HP', '5LP', 'j.HK', '5HP']
    assert not any(MV.button(x) for x in ('5[HP]', 'Hun Dun (5LP~LP)', 'Ankensatsu (236MK)', 'Shadow Slide (Sprint~MK)', 'Throw attempt', None))
    import shared_core_turns as T
    import character_combos as K
    labs = ['5[HP] (hold)', 'Desert Storm (6HP)', '5LP (1+ drink)', 'Hun Dun (5LP~LP)', 'Yoso Kick (j.2MK)', 'Ankensatsu (236MK)']
    fr = [dict(i=i, round=0, round_timer=90, p1=dict(act_st_name='ATCK', action_id=i, posX=0), p2=dict(act_st_name='STAND', posX=100)) for i in range(len(labs))]
    monkeypatch.setattr(T, 'replay_patch', lambda rid: None)
    monkeypatch.setattr(T, '_presses', lambda fr, side, *a: list(range(len(fr))) if side == 'p1' else [])
    monkeypatch.setattr(T, '_outcome', lambda *a: ('whiff', {}))
    monkeypatch.setattr(T, '_timing', lambda *a: (None, None))
    rows = T.pokes(fr, None, dict(p1='A', p2='B'), dict(p1='X', p2='Y'), dict(p1='p2', p2='p1'), lambda n, s, i: labs[i or 0], lambda n, c: n, 'r', [], lambda c: {}, None)
    assert [r['move'] for r in rows] == labs[:3] and rows[2]['cls'] == 'light'
    assert [K.strength_of(x) for x in ('5[HP] (charged)', 'Desert Storm (6HP)', 'Hun Dun (5LP~LP)')] == ['H', 'H', None]
    monkeypatch.setitem(K.BASE, 'X', {'5HP': 1000})
    assert K.base_of('X', '5[HP] (charged)') == 1000 and K.base_of('X', '2HP') is None


def test_a_blocked_sweeps_guard_part_is_the_same_move():
    """Ryu's 2HK goes on into 645 when blocked: a second move until T-219, so the punish window was dropped."""
    raw = {i: dict(MV.IDS['Ryu']).get(i) for i in (645,)}
    assert A._same_move('ATK_2HK', raw[645]) and A.pretty(raw[645], 'Ryu') == '2HK'
    assert not A._same_move('ATK_2HK', 'ATK_2HK_G')


def test_marisas_enfold_is_a_throw_landed_but_no_throw_attempt():
    """shog 2026-12-24: Enfold counts like the other command grabs ('Scutum (counter-throw)' was left out). Scutum's strikes don't,
    and Enfold is never a throw attempt (the name every attempt, whiff and tech count goes by): it can't be teched."""
    raw = 'SPA_Scutum_NGA'
    assert all(A.is_grab_hold('HOLD', A.pretty(r, 'Marisa')) for r in (raw, raw + '_OD')) and A.pretty(raw, 'Marisa') == 'Enfold (Scutum~LPLK)'
    assert not any(A.is_grab_hold('DAMAGE', x) for x in ('Enfold (Scutum~LPLK)', 'Tonitrus (Scutum~P)', 'Procella (Scutum~K)', 'Scutum step'))
    assert not A.is_grab_hold('HOLD', 'Scutum (counter-throw)')
    assert not raw.startswith(('NGS', 'NGA', 'NGD')) and 'Throw' not in A.pretty(raw, 'Marisa')


# names no label has any more: what each renamed raw name read as before movelabels had a row for it
def _renamed(monkeypatch):
    new = {}
    for ch, rows in MV.ROWS.items():
        for raw, _ in rows:
            raw = raw.rstrip('!*'); new[ch, raw] = A.pretty(raw, ch)
    monkeypatch.setattr(MV, 'label', lambda *a: None)
    old = {k: A.pretty(k[1], k[0]) for k in new}
    monkeypatch.undo()
    return [(ch, old[ch, raw], lab) for (ch, raw), lab in new.items() if old[ch, raw] != lab]


def test_no_reader_keeps_an_old_name(monkeypatch):
    """Every string in the tools' code that is an old label (or starts one, as the prefix tables do) and no new one's."""
    pairs = _renamed(monkeypatch)
    now = {lab for _, _, lab in pairs} | {A.pretty(raw, ch) for ch, tab in A.CHAR_SPECIALS.items() for raw, _ in [('SPA_' + k, v) for k, v in tab]}
    base = lambda lab: re.sub(r' \((L|M|H|OD)\)$', '', lab or '')
    gone = {base(o) for _, o, _ in pairs if re.search(r'[a-z]{3}.*[ (>]', o)} - {base(n) for n in now}
    assert len(gone) > 20
    left = []
    for d, ds, fs in os.walk(TOOLS):
        ds[:] = [x for x in ds if x not in ('tests', '__pycache__', 'migrations', 'node_modules')]
        for f in fs:
            if not f.endswith('.py') or f in ('shared_core_analyze.py', 'movelabels.py'): continue   # the tables that make the names
            tree = ast.parse(open(os.path.join(d, f), encoding='utf-8').read())
            left += [(f, n.lineno, n.value) for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and base(n.value) in gone]
    assert left == []


def test_startup_file_uses_names_the_analyzer_writes(monkeypatch):
    data = json.load(open(os.path.join(TOOLS, 'frame_data', 'startup_measured.json'), encoding='utf-8'))['startup'] if os.path.exists(os.path.join(TOOLS, 'frame_data', 'startup_measured.json')) else {}
    gone = {(ch, re.sub(r' \((L|M|H|OD)\)$', '', o)) for ch, o, _ in _renamed(monkeypatch) if ' > ' in o or '(stock release)' in o}
    assert [(ch, k) for ch, d in data.items() for k in d if (ch, re.sub(r' \((L|M|H|OD)\)$', '', k)) in gone] == []


def test_jumps_and_drink_steps_show_their_own_names():
    """The name cache has one row for both jumps ('8HK': 'Neutral Jump HK'), so the diagonal jump showed the neutral one's name;
    Jamie's steps that need drinks shared one name, as the input behind a name was only added to names without a bracket."""
    fd = {'move_names': {'8HK': 'Neutral Jump HK', '8HP': 'Jump HP'}}
    assert [MF.common_name(fd, i, 'normal', i) for i in ('j.HK', '8HK', 'j.HP', '8HP')] == ['Jump HK', 'Neutral Jump HK', 'Jump HP', 'Neutral Jump HP']
    assert MF.common_name({'move_names': {'7 or 9HP': 'Splash', '8HP': 'Neutral Jump HP'}}, 'j.HP', 'normal', 'j.HP') == 'Splash'
    mv = lambda inp, full: dict(kind='normal', label='Strikes (requires 1+ drink)', input=inp, _full=full)
    chars = {'X': {'p': [mv('5LP~5LK', 'Strikes (5LP~LK) (requires 1+ drink)'), mv('5LP~5LK~5MP', 'Strikes (5LP~LK~MP) (requires 1+ drink)')]}}
    MF.own_names(chars)
    assert [m['label'] for m in chars['X']['p']] == ['Strikes (5LP~LK) (requires 1+ drink)', 'Strikes (5LP~LK~MP) (requires 1+ drink)']
