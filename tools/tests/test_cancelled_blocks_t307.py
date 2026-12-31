"""Advantage from cancelled presses (T-307, 2026-12-30).

Some normals start under one action id and go on under another once they hit, are blocked or whiff, with another let-go. A press
cancelled before that switch only shows the first id's, so its advantage was worked out from another outcome's length: Blanka's
5HP read -8 on block (it is -3), because most blocked ones are cancelled. A cancelled press counts only where the presses that ran
to their let-go show the same length. Synthetic captures and made-up values only (ADR 0006).
"""
import pytest

from shotokan import moveframes as MF
from test_moveframes import HP, MP, NAMES, Cap, _facts, _obs_row

SPLIT = dict(NAMES, **{'0601': 'ATK_5MP'})   # 5MP goes on under 601 when it connects: let-go 22, where 600 says 27
STUN = 15                                    # contact on action frame 5: 15 - (22 - 5) = -2 full, 15 - (27 - 5) = -7 as declared


def press(c, k0, full, first=(600, 27), then=(601, 22), touch='block', stun=STUN, link=False):
    """A 5MP that connects on its action frame 5 and runs to its let-go, or gives way to a 5HP on frame 9. link: the 5HP starts on
    the let-go frame itself."""
    if full:
        c.move(k0, first[0], 9, first[1], 40, inp=MP)
        n = (then[1] if link else 28) - 9
        for j in range(n):
            c.fr[k0 + 9 + j]['p1'].update(act_st_name='ATCK', action_id=then[0], action_frame=9 + j, margin_frame=then[1], end_frame=40)
        if link: c.move(k0 + then[1], 606, 20, 18, 26, inp=HP)
    else:
        c.move(k0, first[0], 9, first[1], 40, inp=MP)
        c.move(k0 + 9, 606, 20, 18, 26, inp=HP)
    k = k0 + 5
    if touch == 'block': c.block(k, stun)
    else:
        dm, fw = touch == 'ch', touch == 'pc'
        for j in range(stun): c.fr[k + j]['p2'].update(act_st_name='DAMAGE', hitstun=stun - j)
        c.hits.append(dict(attacker='p1', victim='p2', frame=k, round=0, attacker_action_id=first[0], attacker_action_frame=5,
                           attacker_combo_count=1, victim_posY=0.0, victim_counter=dict(dm=dm, fw=fw),
                           victim_hit=dict(DmgValue=600, HitStun=stun, HitStopTarget=0, FocusOwn=0, FocusTgt=0, SuperOwn=0, SuperTgt=0)))


def measured(monkeypatch, tmp_path, full, cut, **kw):
    c = Cap(60 * (full + cut) + 40)
    for i in range(full + cut): press(c, 20 + 60 * i, i < full, **kw)
    ob = _facts(c.capture(SPLIT), monkeypatch, tmp_path)['p1']['moves'][600]['obs']
    return ob, MF.measure(ob)


def test_cancelled_blocks_do_not_outvote_the_full_ones(monkeypatch, tmp_path):
    ob, m = measured(monkeypatch, tmp_path, 3, 9)
    assert ob['block'] == {'normal|-2|5': 3, 'normal|-7|5|27': 9}   # a cancelled one says what length it was measured with
    b = m['block_adv']
    assert (b['value'], b['n'], b['few'], b['cancelled']) == (-2, 3, False, 9)
    assert (m['total']['value'], m['total']['n']) == (22, 3) and 'total_block' not in m


@pytest.mark.parametrize('touch, field', [('hit', 'hit_adv'), ('ch', 'ch_adv'), ('pc', 'pc_adv')])
def test_hits_the_same(monkeypatch, tmp_path, touch, field):
    _, m = measured(monkeypatch, tmp_path, 3, 9, touch=touch, stun=20)
    assert (m[field]['value'], m[field]['n']) == (3, 3)


def test_a_cancelled_press_counts_where_the_length_is_the_same(monkeypatch, tmp_path):
    """Most normals keep one length, and their cancelled presses are good samples."""
    _, m = measured(monkeypatch, tmp_path, 3, 9, first=(600, 22))
    b = m['block_adv']
    assert (b['value'], b['n'], b['agree']) == (-2, 12, 1.0) and 'cancelled' not in b


def test_the_length_on_a_hit_says_nothing_about_a_block(monkeypatch, tmp_path):
    """Lengths are compared per outcome: a move can let go sooner on a hit than on a block."""
    ob = {'contact': {'hit|5': 5, 'block|5': 5}, 'total': {'hit|27': 5, 'block|22': 3, 'block|27|cut': 5},
          'block': {'normal|-2|5': 3, 'normal|-7|5|27': 5}}
    assert (MF.measure(ob)['block_adv']['value'], MF.measure(ob)['block_adv']['n']) == (-2, 3)


@pytest.mark.parametrize('full, value', [(0, None), (2, -2)])
def test_a_move_that_is_nearly_always_cancelled_stays_open(monkeypatch, tmp_path, full, value):
    """Too few full presses: no guess from the cancelled ones."""
    _, m = measured(monkeypatch, tmp_path, full, 9)
    b = m['block_adv']
    assert (b['value'], b['n'], b['few'], b['cancelled']) == (value, full, True, 9)
    if not full: assert m['total']['few'] is True


def test_a_press_cancelled_after_the_first_of_two_hits_does_not_outvote_the_full_ones():
    """Same length, but the second hit never came: the advantage is counted from the first."""
    ob = {'contact': {'block|5': 25}, 'total': {'block|30': 5, 'block|30|cut': 20}, 'block': {'normal|-4|5': 5, 'normal|-8|5|30': 20}}
    b = MF.measure(ob)['block_adv']
    assert (b['value'], b['n'], b['few']) == (-4, 5, False)
    ob['block'] = {'normal|2|5': 4, 'normal|-2|5': 1, 'normal|-2|5|30': 7}   # full ones that don't agree among themselves settle nothing
    b = MF.measure(ob)['block_adv']
    assert (b['value'], b['n'], b['few']) == (-2, 12, True)


def test_a_blocked_move_that_is_always_punished_keeps_its_value():
    """A blocked reversal never gets to its let-go: the opponent hits it out of its recovery. That is no cancel."""
    ob = {'contact': {'block|5': 9}, 'total': {'block|50|struck': 7, 'block|50': 1}, 'block': {'normal|-30|5|50': 7, 'normal|-30|5': 1}}
    m = MF.measure(ob)
    assert (m['block_adv']['value'], m['block_adv']['n'], m['block_adv']['few']) == (-30, 8, False) and (m['total']['value'], m['total']['few']) == (50, False)
    ob['total'] = {'block|50|cut': 7, 'block|50': 1}   # the same, cancelled
    assert MF.measure(ob)['block_adv']['few'] and not MF.own_total(ob, 'block')
    ob['total'] = {'block|50|struck': 3, 'block|45': 3}   # presses that ran to their let-go come first
    assert MF.own_total(ob, 'block') == {45}


def test_a_move_with_two_versions_keeps_both_lengths():
    """Let go early (70 frames, nearly always punished) or held (116): three full held ones don't outvote the quick ones, nor
    leave their advantage out."""
    ob = {'contact': {'block|5': 21}, 'total': {'block|116': 3, 'block|70|struck': 18, 'whiff|70|cut': 1},
          'block': {'normal|-60|5': 3, 'normal|-16|5|70': 16}}
    m = MF.measure(ob)
    assert MF.own_total(ob, 'block') == {70, 116}
    assert (m['total']['value'], m['total']['n'], m['total']['few']) == (70, 21, False)
    assert (m['block_adv']['value'], m['block_adv']['few']) == (-16, False)
    ob['total'] = {'block|116': 3, 'block|70|struck': 2}   # two struck ones are no version
    assert MF.own_total(ob, 'block') == {116}


def test_a_supers_cinematic_is_not_its_total():
    ob = {'contact': {'hit|5': 8}, 'total': {'hit|688': 4, 'hit|155|cut': 4}, 'run': {'hit|688': 3}}
    t = MF.measure(ob)['total']
    assert (t['value'], t['few']) == (155, True)
    ob['total'].pop('hit|155|cut')
    assert not MF.measure(ob)['total']['few']                 # nothing says another length: as before


def test_a_new_number_needs_this_patchs_uncancelled_presses():
    """Every press together says 57. Another number is only published when the full and the struck presses show it."""
    ob = {'contact': {'block|5': 90}, 'total': {'block|57|cut': 80, 'block|73': 3, 'block|73|struck': 3}}
    assert (MF.measure(ob)['total']['value'], MF.measure(ob)['total']['few']) == (73, False)
    assert MF.measure(ob, into=5)['total']['few']             # those went on into a move of its own (a rekka's next part)
    ob['total'] = {'block|57|cut': 80, 'block|73': 3, 'block|57|struck': 3}
    assert MF.measure(ob)['total']['few']                     # they don't agree
    ob['total'] = {'block|42|cut': 1, 'hit|42': 9, 'hit|42|cut': 4}
    assert MF.measure(ob)['total']['few']                     # only its hits are known, and it was blocked too


def test_a_punished_move_with_two_lengths_keeps_its_value_unless_some_were_cancelled():
    ob = {'contact': {'block|5': 13}, 'total': {'block|71|struck': 9, 'block|74|struck': 4}, 'block': {'normal|-35|5|71': 9, 'normal|-35|5|74': 4}}
    assert (MF.measure(ob)['block_adv']['value'], MF.measure(ob)['block_adv']['n']) == (-35, 13)
    ob['total']['block|60|cut'] = 1
    assert MF.measure(ob)['block_adv']['value'] is None


def test_a_punished_block_is_told_from_a_cancelled_one(monkeypatch, tmp_path):
    c = Cap(200)
    press(c, 20, False, touch='block'); press(c, 100, False, touch='block')
    for j in range(20): c.fr[109 + j]['p1'].update(act_st_name='DAMAGE', action_id=205, action_frame=j, margin_frame=19, end_frame=40, hitstun=20 - j)
    ob = _facts(c.capture(SPLIT), monkeypatch, tmp_path)['p1']['moves'][600]['obs']
    assert ob['total'] == {'block|27|cut': 1, 'block|27|struck': 1}


@pytest.mark.parametrize('state', ['DAMAGE', 'HOLD'])
def test_hit_or_grabbed_out_of_a_whiff_or_a_hit_is_no_cancel_either(monkeypatch, tmp_path, state):
    c = Cap(300)
    for k0, touch in ((20, 'none'), (120, 'hit')):
        press(c, k0, False, touch='block' if touch == 'none' else touch)
        if touch == 'none':
            for j in range(STUN + 1): c.fr[k0 + 5 + j]['p2'].update(act_st_name='FOOTWORK', blockstun=0, hitstun=0)
        for j in range(20): c.fr[k0 + 9 + j]['p1'].update(act_st_name=state, action_id=205, action_frame=j, margin_frame=19, end_frame=40)
    ob = _facts(c.capture(SPLIT), monkeypatch, tmp_path)['p1']['moves'][600]['obs']
    assert ob['total'] == {'whiff|27|struck': 1, 'hit|27|struck': 1}


def test_a_whiff_total_from_punished_presses_stands():
    """A slow projectile move that is mostly hit out of its recovery: nothing was cancelled, so its total isn't unsure."""
    ob = {'start': {'classic': 7}, 'spawn': {'|25': 7}, 'total': {'whiff|106': 2, 'whiff|106|struck': 5}}
    m = MF.measure(ob, special=True)
    assert (m['total']['value'], m['total']['n'], m['total']['few']) == (106, 7, False) and m['recovery']['value'] == 80 and not m['recovery']['few']


def test_excluded_contact_totals_do_not_hide_a_clean_one():
    ob = {'contact': {'block|5': 9}, 'total': {'block|74|cut': 9, 'whiff|68': 6, 'hit|66': 5}, 'run': {'whiff|68': 6}}
    t = MF.measure(ob)['total']
    assert (t['value'], t['n'], t['few'], t.get('whiff_only')) == (68, 6, False, True)
    ob['total'].pop('whiff|68'); ob['run'] = {'whiff|68': 1}   # too few whiffs, and a hit of another length says nothing (a cinematic)
    assert (MF.measure(ob)['total']['value'], MF.measure(ob)['total']['few']) == (74, True)
    ob['total'] = {'block|74|cut': 9, 'hit|74': 5}             # clean hits of that length do
    assert (MF.measure(ob)['total']['value'], MF.measure(ob)['total']['n'], MF.measure(ob)['total']['few']) == (74, 5, False)
    for hit, n, few in ((50, 6, False), (144, 9, True)):
        shot = {'start': {'classic': 9}, 'spawn': {'|15': 9}, 'total': {'block|50|cut': 9, f'hit|{hit}': 6}}
        t = MF.measure(shot, special=True)['total']
        assert (t['value'], t['n'], t['few']) == (50, n, few)


def test_punished_presses_on_block_and_parry_count_together():
    """A super seldom blocked or parried, and always punished: two and one of a length, none cancelled, are three samples."""
    t = MF.measure({'contact': {'block|5': 2, 'parry|5': 1}, 'total': {'block|61|struck': 2, 'parry|61|struck': 1, 'hit|514': 9}})['total']
    assert (t['value'], t['n'], t['few']) == (61, 3, False)


def _adv(total, block):
    return MF.measure({'contact': {'block|5': sum(block.values())}, 'total': total, 'block': block}, kind='normal')['block_adv']


def test_one_full_block_vouches_for_the_length_when_the_whole_move_has_it():
    """Nearly every block cancelled, one or two not: that is enough when every other press of the move has the same length."""
    cut = {'normal|-9|5|51': 12}
    b = _adv({'block|51|cut': 12, 'block|51|struck': 1, 'whiff|51': 9, 'hit|51': 4}, cut)
    assert (b['value'], b['n'], b['few']) == (-9, 12, False)
    for total in ({'block|51|cut': 12, 'block|46': 1, 'whiff|51': 9},                     # the one full block says another length
                  {'block|51|cut': 12, 'whiff|51': 9, 'hit|51': 4},                       # no full block at all: it may be shorter
                  {'block|51|cut': 12, 'block|51': 1, 'whiff|51': 9, 'hit|46': 4},        # the move has two lengths
                  {'block|51|cut': 12, 'block|51': 1}):                                   # too few presses in all
        assert _adv(total, cut)['value'] is None


def test_full_presses_of_every_outcome_back_a_total_of_that_length():
    ob = {'contact': {'block|5': 9}, 'total': {'block|46|cut': 9, 'whiff|46|struck': 2, 'hit|46': 1}}
    t = MF.measure(ob)['total']
    assert (t['value'], t['n'], t['few']) == (46, 3, False)
    ob['total']['hit|60'] = ob['total'].pop('hit|46')
    assert MF.measure(ob)['total']['few']


def _two_patches(tiny_db, tmp_path, old, new, contact='block'):
    con, _ = tiny_db
    st = {'start': {'classic': 9}, 'vote': {'MP': 9}, 'contact': {f'{contact}|5': 9}}
    _obs_row(con, 'S-A', '20261013', 600, 'ATK_5MP', dict(st, **old), 9)
    _obs_row(con, 'S-B', '20261217', 600, 'ATK_5MP', dict(st, **new), 9)
    ex = MF.build(con, folder=str(tmp_path), write_files=False, write_table=False)
    f = next(m for m in ex['characters']['Testchar']['20261217'] if m['id'] == 600)['fields']
    assert not {'left', 'ended', 'prior'} & set().union(*f.values())   # internal
    return f


def test_an_older_total_is_not_carried_over_this_patchs_cancelled_presses(tiny_db, tmp_path):
    """The move may have changed with the patch: this patch's own number stays, as few samples."""
    t = _two_patches(tiny_db, tmp_path, {'total': {'block|41': 6}}, {'total': {'block|30|cut': 9}})['total']
    assert (t['value'], t['few'], t.get('carried')) == (30, True, None)


def test_nor_an_older_advantage(tiny_db, tmp_path):
    f = _two_patches(tiny_db, tmp_path, {'total': {'block|22': 6}, 'block': {'normal|-2|5': 6}},
                     {'total': {'block|27|cut': 9}, 'block': {'normal|-7|5|27': 9}})
    assert f['block_adv']['value'] is None and f['block_adv']['few'] and not f['block_adv'].get('carried')


def test_a_carried_total_is_unsure_where_this_patchs_presses_say_another(tiny_db, tmp_path):
    old = {'total': {'whiff|60': 2, 'whiff|60|struck': 2}, 'run': {'whiff|60': 4}}
    new = {'total': {'whiff|33': 1, 'whiff|33|struck': 2}, 'run': {'whiff|33': 1}}
    t = _two_patches(tiny_db, tmp_path, old, new, contact='grab')['total']
    assert (t['value'], t['few'], t['carried']) == (60, True, '20261013')


def test_a_press_that_goes_on_into_a_move_of_its_own_proves_nothing(tiny_db, tmp_path):
    con, _ = tiny_db
    def one(own_starts):
        con.execute('DELETE FROM move_obs')
        _obs_row(con, 'S-A', '20261217', 947, 'SPA_236P_02', {'start': {'classic': 90}, 'contact': {'block|5': 86}, 'chain': {'949|1': 6},
                                                              'total': {'block|57|cut': 80, 'block|73': 6}}, 90)
        if own_starts: _obs_row(con, 'S-A', '20261217', 949, 'SPA_236P_03', {'start': {'classic': own_starts}, 'contact': {'block|5': own_starts}, 'total': {'block|38': own_starts}}, own_starts)
        ex = MF.build(con, folder=str(tmp_path), write_files=False, write_table=False)
        return next(m for m in ex['characters']['Testchar']['20261217'] if m['id'] == 947)['fields']['total']
    assert (one(0)['value'], one(0)['few']) == (73, False)    # its own later part
    assert one(40)['few']


def test_a_press_that_links_on_its_let_go_frame_is_a_full_one(monkeypatch, tmp_path):
    """The next button starts on the frame the move lets go: not a cancel."""
    ob, m = measured(monkeypatch, tmp_path, 3, 0, link=True)
    assert ob['block'] == {'normal|-2|5': 3} and ob['total'] == {'block|22': 3} and m['block_adv']['value'] == -2


def test_drive_rush_burnout_and_active_frames_leave_them_out_too():
    ob = {'contact': {'block|5': 40, 'block|6': 20}, 'total': {'block|22': 50, 'block|27|cut': 90},
          'block': {'normal|-2|5': 9, 'normal|-7|5|27': 30, 'dr|2|5': 3, 'dr|-3|5|27': 30, 'burnout|2|5': 3, 'burnout|-3|5|27': 30,
                    'normal|-1|6': 12, 'normal|-2|7|27': 30}}   # the last: a cancelled press, never the third active frame
    m = MF.measure(ob, kind='normal')
    assert [m[k]['value'] for k in ('block_adv', 'block_adv_dr', 'block_adv_burnout')] == [-2, 2, 2] and m['active']['value'] == 2


def test_a_specials_spacing_samples_too():
    cut = {f'block|normal|{a}|{r}|20|0|{d}|60': 9 for a, r, d in ((-30, 8, 1.0), (-20, 17, 5.0), (-10, 26, 9.0))}
    ob = {'contact': {'block|8': 12}, 'total': {'block|40': 12, 'block|60|cut': 27}, 'block': {'normal|-12|8': 12},
          'sp': {'block|normal|-12|8|20|0|1.0': 12, **cut}}
    assert MF.measure(ob, special=True, kind='special')['block_adv']['value'] == -12


def test_rows_stored_before_count_as_they_did():
    """They don't say which presses were cancelled: only a new read of the captures changes them."""
    ob = {'contact': {'block|5': 12}, 'total': {'block|22': 3, 'block|27': 9}, 'block': {'normal|-2|5': 3, 'normal|-7|5': 9}}
    assert MF.measure(ob)['block_adv']['value'] == -7


def test_recovery_from_an_unsure_total_is_unsure():
    ob = {'contact': {'block|5': 40}, 'total': {'block|27|cut': 90}, 'block': {'normal|-2|5': 9, 'normal|-1|6': 12}}
    m = MF.measure(ob, kind='normal')
    assert m['active']['value'] == 2 and m['total']['few'] and m['recovery']['few']


def _move(patch, value, few=False, **kw):
    f = dict(value=value, n=1 if few else 9, agree=1.0, few=few, **({'cancelled': 9} if few else {}))
    return {patch: [dict(id=617, input='5HK', label='5HK', fields=dict(block_adv=f), **kw)]}


@pytest.mark.parametrize('old, new, bad', [
    (_move('20261013', -7), _move('20261217', -7), {-7}),                      # both patches: withheld by the older one, as before
    (_move('20261013', None, few=True), _move('20261217', -7), {-7}),          # the older one left open: the newer one is compared
    (_move('20261013', None, few=True), _move('20261217', -5), set()),
    (_move('20261013', None, few=True), _move('20261217', -7, changed_in='20261217'), set())])   # the patch notes explain it
def test_a_doubtful_value_does_not_slip_out_on_the_newer_patch(monkeypatch, old, new, bad):
    """The check reads the reference patch. With its cancelled presses left out a move can be open there, and the same wrong value
    from the newer patch must not pass for want of anything to convict it."""
    monkeypatch.setattr(MF, '_ref', lambda ch, key, fk, fat: [('wiki', -5)] if fk == 'block_adv' else [])
    monkeypatch.setattr(MF, '_capcom_value', lambda *a: None)
    r = MF.check(dict(characters={'Sagat': {**old, **new}}))
    assert set().union(*r['bad'].values()) == bad and all(k == ('Sagat', 617, 'block_adv') for k in r['bad'])
    assert r['fields']['block_adv']['n'] == (0 if old['20261013'][0]['fields']['block_adv']['few'] else 1)   # the gate counts the reference patch alone


def test_a_newer_value_that_is_capcoms_own_stays(monkeypatch):
    """The other reference can be of the older patch: a value the game's own table gives today is not doubtful."""
    monkeypatch.setattr(MF, '_ref', lambda *a: [('wiki', -9)]); monkeypatch.setattr(MF, '_capcom_value', lambda *a: -4)
    assert not MF.check(dict(characters={'Sagat': {**_move('20261013', None, few=True), **_move('20261217', -4)}}))['bad']


def test_two_later_patches_with_different_doubtful_values_are_both_kept_back(monkeypatch):
    monkeypatch.setattr(MF, '_ref', lambda ch, key, fk, fat: [('wiki', -5)] if fk == 'block_adv' else []); monkeypatch.setattr(MF, '_capcom_value', lambda *a: None)
    by = {**_move('20261013', None, few=True), **_move('20261217', -7), **_move('20270115', -8)}
    assert MF.check(dict(characters={'Sagat': by}))['bad'] == {('Sagat', 617, 'block_adv'): {-7, -8}}


def _with_total(patch, value, block, **total):
    return {patch: [dict(id=617, input='5HK', label='5HK', fields=dict(total=dict(value=value, n=9, agree=1.0, few=False) | total, block_adv=block))]}


def test_a_total_is_only_checked_later_for_its_own_cancelled_presses(monkeypatch):
    """Nothing stands in for a withheld total, so a cancelled block doesn't cost the move the total its own presses show."""
    monkeypatch.setattr(MF, '_ref', lambda ch, key, fk, fat: [('wiki', 57)] if fk == 'total' else []); monkeypatch.setattr(MF, '_capcom_value', lambda *a: None)
    cut, ok = dict(value=None, n=0, agree=None, few=True, cancelled=4), dict(value=-9, n=9, agree=1.0, few=False)
    new = _with_total('20261217', 54, ok)
    assert not MF.check(dict(characters={'Ryu': {**_with_total('20261013', 54, cut, few=True, n=1), **new}}))['bad']
    assert MF.check(dict(characters={'Ryu': {**_with_total('20261013', 54, cut, few=True, cancelled=4), **new}}))['bad'] == {('Ryu', 617, 'total'): {54}}


def test_a_field_with_uncounted_or_counted_cancels_is_checked_later(monkeypatch):
    """Two counted presses on the reference patch are too few to compare: the newer patch's value is."""
    monkeypatch.setattr(MF, '_ref', lambda ch, key, fk, fat: [('wiki', -5)] if fk == 'block_adv' else []); monkeypatch.setattr(MF, '_capcom_value', lambda *a: None)
    old = _move('20261013', -7, few=True); f = old['20261013'][0]['fields']['block_adv']; f.pop('cancelled'); f['ended'] = 2
    assert MF.check(dict(characters={'Sagat': {**old, **_move('20261217', -7)}}))['bad'] == {('Sagat', 617, 'block_adv'): {-7}}
