"""The measured frame values follow the analyzer (T-192, third part, 2026-12-23).

1. A measured entry's label is the one label_capture writes: no strength on a special that is one version whatever the
   button, nor on a follow-up its own button picks; the input stays. Before, the id's strength stayed in the label, so
   'Leopard Snap (Lynx Song~6LK)' found no measured value.
2. A move without a hitbox of its own gives no startup, advantage or damage: its contacts are its follow-ups'. Before,
   A.K.I.'s Sinister Slide read as a 3-frame move.
3. `frames relabel` puts both on a move_frames.json already built, values and id map untouched.
4. A label that covers several ids with different values isn't answered by one of them: Capcom answers when the rows of
   those versions agree, then the wiki. Before, the id with the most starts answered: 'Mallet Smash (Lynx Song~6HK)' read the
   boosted version's advantage.
Synthetic observations, a made-up Capcom table and made-up numbers only.
"""
import json, os

import pytest

import shared_core_analyze as A
from shotokan import capcom as CC, framedata as FD, moveframes as MF

P1, P2 = '20261013', '20261217'


def _obs(tag, starts=60, contact=None, block=None, whiff=40, spawn=None):
    """tag: the button voted at every start; contact / block: {rel: n} / {(advantage, rel): n}."""
    o = {'start': {'classic': starts}, 'vote': tag if isinstance(tag, dict) else {tag: starts}, 'total': {f'whiff|{whiff}': starts}}
    if contact: o['contact'] = {f'block|{r}': n for r, n in contact.items()}; o['total'][f'block|{whiff + 9}'] = sum(contact.values())
    if block: o['block'] = {f'normal|{a}|{r}': n for (a, r), n in block.items()}
    if spawn: o['spawn'] = {f'|{r}': n for r, n in spawn.items()}
    return o


def _add(con, char, patch, move_id, name, obs):
    con.execute('INSERT OR IGNORE INTO sets (set_key, patch) VALUES (?, ?)', ('S-' + patch, patch))
    con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                ('S-' + patch, 1, char, move_id, name, sum(obs['start'].values()), 0, json.dumps(obs)))


def _row(name, inp, **vals):
    m = dict(section='Special Moves', name=name, input=inp, strength=None, od=False, startup=None, active=None, recovery=None,
             hit_adv=None, block_adv=None, damage=0, jump=False, raw={'input_raw': inp})
    return dict(m, **vals)


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / 'fd'; (d / 'capcom').mkdir(parents=True)
    clear = getattr(FD, 'clear_cache', lambda: None)
    clear(); yield str(d); clear()


def _capcom(folder, slug, *rows):
    with open(os.path.join(folder, 'capcom', slug + '.json'), 'w', encoding='utf-8') as fh:
        json.dump(dict(character=slug, slug=slug, moves=list(rows)), fh)


def _newest(ex, char):
    by = ex['characters'][char]
    return {m['id']: m for m in by[sorted(by)[-1]]}


def _attack(tag, rel=9):
    return _obs(tag, contact={rel: 30}, block={(-4, rel): 30})


# 1. The labels the analyzer writes

def _elena(con):
    for i, b in enumerate('LMH'):
        _add(con, 'Elena', P1, 900 + i, 'SPA_01_RHINO_HORN', _attack(b + 'K'))
    _add(con, 'Elena', P1, 971, 'SPA_03_LP2', _attack('LK'))


def test_button_picked_follow_up_has_no_strength_in_its_label(tiny_db, folder):
    con, _ = tiny_db; _elena(con)
    m = _newest(MF.build(con, folder=folder), 'Elena')
    assert m[971]['label'] == 'Leopard Snap (Lynx Song~6LK)' and m[971]['strength'] == 'L'
    assert [m[i]['label'] for i in (900, 901, 902)] == ['Rhino Horn (L)', 'Rhino Horn (M)', 'Rhino Horn (H)']


def test_one_version_special_has_no_strength_in_its_label(tiny_db, folder):
    # voted LK on the newest patch, every kick on the one before: one id, one version (map_one_version)
    con, _ = tiny_db
    _add(con, 'Dee Jay', P1, 985, 'SPA_5_Joschool', dict(_attack('LK'), vote={'LK': 20, 'MK': 20, 'HK': 20}))
    _add(con, 'Dee Jay', P2, 985, 'SPA_5_Joschool', _attack('LK'))
    m = _newest(MF.build(con, folder=folder), 'Dee Jay')
    assert m[985]['label'] == 'Jus Cool' and m[985]['id_status'] == 'pure'


def test_follow_up_has_no_strength_of_its_starter(tiny_db, folder):
    con, _ = tiny_db
    for i, b in enumerate('LMH'):
        _add(con, 'Akuma', P1, 989 + i, 'SPA_HYAKKI', _attack(b + 'K'))
    _add(con, 'Akuma', P1, 1001, 'SPA_HYAKKI_GOSHO', dict(_attack('HP'), vote={'LP': 20, 'MP': 20, 'HP': 20}))   # one id for every button
    _add(con, 'Akuma', P2, 1001, 'SPA_HYAKKI_GOSHO', _attack('HP'))
    m = _newest(MF.build(con, folder=folder), 'Akuma')
    assert m[1001]['label'] == 'Demon Guillotine (Demon Raid~P)'


def test_a_name_that_always_reads_its_strength_keeps_it(tiny_db, folder):
    con, _ = tiny_db
    _add(con, 'Luke', P1, 920, 'SPA_HADOSHO', _attack('LP'))
    assert _newest(MF.build(con, folder=folder), 'Luke')[920]['label'] == A.pretty('SPA_HADOSHO', 'Luke') == 'Flash Knuckle (L)'


# 2. No hitbox, no startup

def test_move_capcom_lists_without_a_hitbox_gives_no_contact_values(tiny_db, folder):
    con, _ = tiny_db
    _capcom(folder, 'aki', _row('Sinister Slide', '2PP'), _row('Venomous Fang', '2PP > K', startup=19, damage=900))
    _add(con, 'AKI', P1, 990, 'SPA_Akidako', dict(_obs('PP', contact={2: 9}, block={(-12, 2): 9}), dmg={'hit|700': 9}, dmg_total={'hit|700': 9}))
    _add(con, 'AKI', P1, 994, 'SPA_Akidako_Modokuga', _attack('LK', 18))
    m = _newest(MF.build(con, folder=folder), 'AKI')
    assert m[990]['no_hitbox'] is True and m[990]['fields'] == {'total': m[990]['fields']['total']}
    assert m[990]['fields']['total']['value'] == 40                          # its own (whiff) total, not the follow-up's
    assert 'no_hitbox' not in m[994] and m[994]['fields']['startup']['value'] == 19


def test_no_hitbox_is_not_the_follow_up_on_its_input_nor_an_attack_that_connects(tiny_db, folder):
    con, _ = tiny_db
    _capcom(folder, 'marisa', _row('Scutum', '214K'))
    _add(con, 'Marisa', P1, 952, 'SPA_Scutum_START', _obs('LK', contact={9: 20}))
    _add(con, 'Marisa', P1, 965, 'SPA_Scutum_NGA', _obs('LK', contact={9: 60}, block={(-3, 9): 60}))   # connects every time
    m = _newest(MF.build(con, folder=folder), 'Marisa')
    assert m[952]['no_hitbox'] is True and 'startup' not in m[952]['fields']
    assert 'no_hitbox' not in m[965] and m[965]['fields']['startup']['value'] == 10
    _capcom(folder, 'kimberly', _row('Sprint', '236K'))
    CC.clear_cache()
    assert CC.no_attack('Kimberly', 'Sprint (Hayagake)', '236K', os.path.join(folder, 'capcom')) is True
    assert CC.no_attack('Kimberly', 'Sprint > LK', '236LK', os.path.join(folder, 'capcom')) is None


def test_no_hitbox_from_the_captures_where_capcom_has_no_row(tiny_db, folder):
    # touched the opponent on 2 of 100 starts (a stray projectile); a jump normal, a projectile move and a rarely seen move
    # are never judged that way
    con, _ = tiny_db
    _add(con, 'Testchar', P1, 1009, 'ATK_6HK', _obs('HK', 100, contact={3: 2}))
    _add(con, 'Testchar', P1, 653, 'ATK_8HP', _obs('HP', 100, contact={8: 3}))
    _add(con, 'Testchar', P1, 900, 'SPA_HADO', _obs('LP', 100, spawn={12: 95}))
    _add(con, 'Testchar', P1, 640, 'ATK_4HK', _obs('HK', 20))
    m = _newest(MF.build(con, folder=folder), 'Testchar')
    assert {i for i in m if m[i].get('no_hitbox')} == {1009}
    assert 'startup' not in m[1009]['fields'] and m[900]['fields']['startup']['value'] == 13


def _entry(label, inp, **kw):
    return dict(dict(label=label, input=inp, kind='special', id=990, starts=50, fields={'total': {'value': 40}}), **kw)


def test_no_source_answers_for_a_move_without_a_hitbox(folder, monkeypatch):
    # another row on its input (JP's Departure for Departure: Shadow) or the wiki's would; nor does the punish calibration,
    # whose first hit is the follow-up's
    from shotokan import punish as PU
    _capcom(folder, 'testchar', _row('Portal', '214P', startup=150, damage=800))
    mf = {'characters': {'TestChar': {P1: [_entry('Test Stance', '214P', no_hitbox=True), _entry('Test Kick', '236K', id=991)]}}}
    json.dump(mf, open(os.path.join(folder, 'move_frames.json'), 'w'))
    monkeypatch.setenv('SHOTOKAN_FRAME_REF', folder)
    wiki = {'character': 'TestChar', 'aliases': {'Test Stance': '214P'}, 'frames': {'214P': [7, 2, 9]}}
    assert FD.lookup('TestChar', 'Test Stance', 'startup', fd=wiki) == (None, None)
    assert FD.lookup('TestChar', '214P', 'startup', fd=wiki) == (150, 'capcom')          # the input itself still answers
    monkeypatch.setitem(A._FD, A._norm('TestChar'), wiki)
    monkeypatch.setattr(PU, 'measured_startups', lambda: {'TestChar': {'Test Stance': [3, 60], 'Test Kick': [5, 60]}})
    assert PU.startup('TestChar', 'Test Stance') == (None, None)
    assert PU.startup('TestChar', 'Test Kick') == (5, 'measured')


# 3. relabel

def test_relabel_changes_labels_and_no_hitbox_moves_only(tiny_db, folder, monkeypatch):
    con, _ = tiny_db; _elena(con)
    for i, b in enumerate('LMH'):
        _add(con, 'Elena', P1, 939 + i, 'SPA_03_MOVE_1', _obs(b + 'P', contact={20: 9}))
    want = MF.build(con, folder=folder)['characters']
    before = {f: open(os.path.join(folder, f), encoding='utf-8').read() for f in ('move_frames.json', 'action_ids.json')}
    # the same table as the build before T-192 left it
    with monkeypatch.context() as m:
        m.setattr(MF, 'analyzer_labels', lambda chars, ids: 0)
        MF.build(con, folder=folder)
    old = {i: x['label'] for i, x in _newest(MF.load_export(folder), 'Elena').items()}
    assert old[971] == 'Leopard Snap (Lynx Song~6LK) (L)'
    _capcom(folder, 'elena', _row('L Lynx Song', '236LP', strength='L')); CC.clear_cache()
    assert MF.relabel(con, folder, dry=True)[0] == 1
    assert _newest(MF.load_export(folder), 'Elena')[971]['label'] == old[971]            # dry: nothing written
    n, bare = MF.relabel(con, folder)
    assert n == 1 and [mv['id'] for _, _, mv in bare] == [939]
    got = _newest(MF.load_export(folder), 'Elena')
    assert set(got[939]['fields']) == {'total'} and got[939]['no_hitbox'] is True
    for i in (900, 901, 902, 940, 971):
        assert got[i]['fields'] == want['Elena'][P1][[m['id'] for m in want['Elena'][P1]].index(i)]['fields']
        assert got[i]['label'] == _newest({'characters': want}, 'Elena')[i]['label']
    assert open(os.path.join(folder, 'action_ids.json'), encoding='utf-8').read() == before['action_ids.json']
    assert MF.relabel(con, folder) == (0, [])


def test_relabel_command_keeps_the_old_table(tiny_db, folder, monkeypatch):
    import glob
    from shotokan import cli, store
    con, path = tiny_db; _elena(con); con.commit()
    MF.build(con, folder=folder)
    f = os.path.join(folder, 'move_frames.json')
    old = open(f, encoding='utf-8').read().replace('"Leopard Snap (Lynx Song~6LK)"', '"Leopard Snap (Lynx Song~6LK) (L)"')
    open(f, 'w', encoding='utf-8').write(old)
    real_relabel, real_load, real_connect = MF.relabel, MF.load_export, store.connect
    monkeypatch.setattr(MF, 'FRAME_DATA', folder)
    monkeypatch.setattr(MF, 'load_export', lambda folder=folder: real_load(folder))
    monkeypatch.setattr(MF, 'relabel', lambda con, dry=False: real_relabel(con, folder, dry))
    monkeypatch.setattr(store, 'connect', lambda *a, **k: real_connect(path, readonly=True))
    cli.main(['frames', 'relabel', '--dry'])
    assert not glob.glob(f + '.bak-*') and open(f, encoding='utf-8').read() == old
    cli.main(['frames', 'relabel'])
    kept = glob.glob(f + '.bak-*')
    assert len(kept) == 1 and open(kept[0], encoding='utf-8').read() == old
    assert _newest(real_load(folder), 'Elena')[971]['label'] == 'Leopard Snap (Lynx Song~6LK)'
    assert not FD.ships(os.path.basename(kept[0]))           # stays out of the repos
    monkeypatch.setattr('time.strftime', lambda *a: 'later')
    cli.main(['frames', 'relabel'])                          # nothing left to change: no second copy
    assert glob.glob(f + '.bak-*') == kept


# 4. One label, several ids

def _ids(*entries):
    return {'characters': {'TestChar': {P1: list(entries)}}}


def _val(label, inp, id, starts, **vals):
    """A measured entry; a value is a number or (number, {flags})."""
    fields = {k: dict(dict(value=v[0], n=9, few=False), **v[1]) if isinstance(v, tuple) else dict(value=v, n=9, few=False) for k, v in vals.items()}
    return dict(label=label, input=inp, kind='special', id=id, starts=starts, fields=fields)


def _ask(folder, mf, label, field, wiki=None):
    CC.clear_cache()
    return FD.lookup('TestChar', label, field, mf=mf, cc_dir=os.path.join(folder, 'capcom'), fd=wiki or {})


def test_boosted_version_does_not_answer_for_the_plain_one(folder):
    # Mallet Smash / Leopard Snap: same input, the boosted id has the most starts; the plain one's value is carried
    _capcom(folder, 'testchar', _row('Smash', '236P > 6HK', startup=31, block_adv=-5), _row('[Boosted]Smash', 'HK', startup=31, block_adv=7),
            _row('Skull', 'P', startup=13))
    mf = _ids(
        _val('Song > Smash', '236P > 6HK', 10, 3, block_adv=7, startup=31),
        _val('Song > Smash', '236P > 6HK', 11, 2, block_adv=(-5, {'carried': P1}), startup=31),
        _val('Skull', None, 20, 6, startup=15), _val('Skull', None, 21, 2, startup=(13, {'carried': P1})))
    assert _ask(folder, mf, 'Song > Smash', 'block_adv') == (-5, 'capcom')
    assert _ask(folder, mf, 'Song > Smash', 'startup') == (31, 'measured')     # the ids agree on this one
    assert _ask(folder, mf, 'Skull', 'startup') == (13, 'capcom')              # Somersault Skull Diver


def test_label_over_two_strengths_answers_only_where_they_agree(folder):
    # Double Rolling Sobat: MK and HK share the name; Capcom lists both, with different values
    _capcom(folder, 'testchar', _row('Quick Sobat', '236MK', startup=14, block_adv=-7, damage=900),
            _row('Double Sobat', '236HK', startup=19, block_adv=-11, damage=900))
    mf = _ids(_val('Double Sobat', '236MK', 30, 90, startup=14, block_adv=-7, damage=850),
                 _val('Double Sobat', '236HK', 31, 9, startup=19, block_adv=-11, damage=950))
    wiki = {'character': 'TestChar', 'frames': {'236MK': [14, 2, 20], '236HK': [19, 2, 20]}, 'aliases': {'Double Sobat': '236MK'}}
    assert _ask(folder, mf, 'Double Sobat', 'startup', wiki) == (None, None)   # nor may the wiki pick one
    assert _ask(folder, mf, 'Double Sobat', 'block_adv', wiki) == (None, None)
    assert _ask(folder, mf, 'Double Sobat', 'damage', wiki) == (900, 'capcom')
    assert _ask(folder, mf, '236HK', 'startup', wiki) == (19, 'measured')      # the input still names one version


def test_no_answer_when_ids_and_capcom_rows_disagree(folder):
    # Kasai Thrust Kick: no input of its own, three Capcom rows with the name
    _capcom(folder, 'testchar', _row('Thrust', '6K', startup=16, block_adv=-13), _row('Thrust', '6K', startup=12, block_adv=-13))
    mf = _ids(_val('Thrust', None, 40, 5, startup=16, block_adv=-9), _val('Thrust', None, 41, 4, startup=12, block_adv=-13),
                 _val('Thrust', None, 42, 9))
    assert _ask(folder, mf, 'Thrust', 'startup') == (None, None)
    assert _ask(folder, mf, 'Thrust', 'block_adv') == (-13, 'capcom')          # Capcom's rows agree here


def test_the_wiki_answers_when_capcom_has_no_row(folder):
    _capcom(folder, 'testchar', _row('Other', '214P', startup=9))
    mf = _ids(_val('Lone', '236P', 50, 9, startup=16), _val('Lone', '236P', 51, 4, startup=12))
    assert _ask(folder, mf, 'Lone', 'startup', {'character': 'TestChar', 'frames': {'236P': [17, 2, 20]}}) == (17, 'wiki')


def test_one_id_or_ids_that_agree_answer_as_before(folder):
    # few samples, a varying value and a move without a hitbox are no second value; a carried one is
    _capcom(folder, 'testchar', _row('Kick', '236K', startup=99))
    base = _val('Kick', '236K', 60, 9, startup=16)
    for others in ([], [_val('Kick', '236K', 61, 4, startup=16)], [_val('Kick', '236K', 61, 4, startup=(12, {'few': True}))],
                   [_val('Kick', '236K', 61, 4, startup=(12, {'varies': True}))], [dict(_val('Kick', '236K', 61, 4), no_hitbox=True)]):
        assert _ask(folder, _ids(base, *others), 'Kick', 'startup') == (16, 'measured'), others
    mf = _ids(base, _val('Kick', '236K', 61, 4, startup=(12, {'carried': P1})))
    assert _ask(folder, mf, 'Kick', 'startup') == (99, 'capcom')
    old = {'characters': {'TestChar': {P1: [_val('Kick', '236K', 61, 4, startup=12)], P2: [base]}}}
    assert _ask(folder, old, 'Kick', 'startup') == (16, 'measured')            # only the newest patch counts


def test_a_row_of_another_move_on_the_same_input_does_not_answer(folder):
    # Alon (L) and Daloy ng Tubig (L) share 236LP; Sprint's own row is not Sprint > HK's
    _capcom(folder, 'testchar', _row('L First', '236LP', strength='L', block_adv=-6), _row('L Second', '236LP > 6P', strength='L', block_adv=-14),
            _row('Run', '236K', damage=0))
    mf = _ids(_val('First (L)', '236LP', 70, 30, block_adv=-6),
                 _val('Second (L)', '236LP', 71, 9, block_adv=-14), _val('Second (L)', '236LP', 72, 4, block_adv=-6),
                 _val('Run', '236K', 80, 30), _val('Run > HK', '236HK', 81, 9, damage=900), _val('Run > HK', '236HK', 82, 4, damage=1080))
    assert _ask(folder, mf, 'Second (L)', 'block_adv') == (-14, 'capcom')
    assert _ask(folder, mf, 'Run > HK', 'damage') == (None, None)
