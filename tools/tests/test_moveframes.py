"""Our own move property reference (T-114 Phase 1, shog 2026-12-17) and special strengths from the move id map (T-117).

Synthetic captures and made-up move_obs rows only (ADR 0006): no real player, replay or set. What each test pins:
  - the id map's vote rule (actionids.decide): pure / shared / OD / unknown at the F3 thresholds
  - T-117: a Modern side's special takes its strength from the id map, not the Modern special button's M bit; a Classic
    side's label is the same with and without the map, even a map that disagrees (before T-117 the Modern side read (M)
    from the input)
  - the raw_action_id stamp survives label_capture's OD / strength remaps (the key every value hangs on, Q1)
  - chain detection (Q4): a landing part with buttons mashed stays the root's part; a pressed normal is a new move and the
    first one's cancel
  - the advantage formula stun - (total - rel) with the Drive Rush / burnout split (Q5): +4 blockstun cases are their own
    fields, never mixed into block_adv
  - projectile moves (Q6): startup from the spawn, recovery = total - startup, no advantage
  - thresholds (F3), carry-forward (F4) and the patch-notes 'changed' mark (Q9) in build()
  - the export files pass framedata's public filter unchanged (they are ours)
"""
import json
import os

import pytest

import shared_core_analyze as A
from shotokan import actionids as AID, framedata, moveframes as MF

LP, MP, HP, LK, MK, HK = 0x10, 0x20, 0x40, 0x80, 0x100, 0x200
IDLE = 1


# ---------------------------------------------------------------- the id map rule

def test_decide_rule():
    pure = AID.decide({'MK': 9, 'LK': 1}, 10, 0)
    assert pure['status'] == 'pure' and pure['strength'] == 'M' and pure['button'] == 'K' and pure['n'] == 10
    shared = AID.decide({'LP': 4, 'MP': 3, 'HP': 3}, 10, 0)
    assert shared['status'] == 'shared' and shared['strength'] is None          # under 80%: one id for several strengths
    od = AID.decide({'KK': 6, 'MK': 1}, 7, 6)
    assert od['status'] == 'od' and od['od'] and od['strength'] is None           # 2-bar drain on most starts
    few = AID.decide({'HK': 2}, 2, 0)
    assert few['status'] == 'unknown'                                             # n < 3
    assert AID.decide({'none': 5, 'multi': 2}, 7, 0)['status'] == 'unknown'       # no single-button votes


def test_vote_tag():
    fr = [{'p1': {'input': 0}}, {'p1': {'input': 0x2}}, {'p1': {'input': 0x2 | MK}}, {'p1': {'input': 0x2 | MK}}]
    assert AID.vote_tag(fr, 'p1', 3) == 'MK'                    # the last new button, held since
    fr2 = [{'p1': {'input': 0}}, {'p1': {'input': LK | MK}}]
    assert AID.vote_tag(fr2, 'p1', 1) == 'KK'
    fr3 = [{'p1': {'input': 0}}, {'p1': {'input': LP | MK}}]
    assert AID.vote_tag(fr3, 'p1', 1) == 'multi'


# ---------------------------------------------------------------- T-117: strength from the id

def _special_capture(control, moves):
    """p1 Cammy plays specials from neutral: moves [(action id, input bits)]; p1_control 0 Classic / 1 Modern."""
    frames, starts = [], []

    def add(aid, n, st, inp=0):
        starts.append(len(frames))
        for j in range(n):
            frames.append(dict(fight_st=4, i=len(frames), round=0, round_timer=99,
                               p1=dict(act_st_name=st, action_id=aid, drive=60000, input=inp if j == 0 else 0, blockstun=0, hitstop=0, posX=0.0),
                               p2=dict(act_st_name='FOOTWORK', action_id=IDLE, drive=60000, input=0, blockstun=0, hitstop=0, posX=1.0)))
    add(IDLE, 12, 'FOOTWORK'); starts.clear()
    for aid, inp in moves:
        add(aid, 20, 'SPECIAL', inp)
        add(IDLE, 15, 'FOOTWORK'); starts.pop()
    names = {'0900': 'SPA_SPIRALARROW_L', '0901': 'SPA_SPIRALARROW_L', '0902': 'SPA_SPIRALARROW_H', '%04d' % IDLE: 'BAS_STD_Loop'}
    d = dict(info=dict(p1_char='Cammy', p2_char='Ryu', p1_control=control, p2_control=0, replay_id='TESTT117'), frames=frames,
             hits=[], move_names={'p1': names, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
    return d, starts


def _labels(control, moves):
    d, starts = _special_capture(control, moves)
    chars, mn = A.label_capture(d)
    return [A.pretty(mn['p1']['%04d' % d['frames'][k]['p1']['action_id']], chars['p1']) for k in starts], d


def _write_map(path, entries):
    body = {'Cammy': {'%04d' % i: dict(status='pure', strength=st, od=False) for i, st in entries.items()}}
    path.write_text(json.dumps(dict(version=1, patches={'20261013': body})), encoding='utf-8')


def test_t117_modern_strength_from_the_id(tmp_path, monkeypatch):
    # the Modern special button sets the M bit whatever the strength: before T-117 every one of these read (M)
    moves = [(900, MK), (901, MK), (902, MK)]
    p = tmp_path / 'action_ids.json'
    _write_map(p, {900: 'L', 901: 'M', 902: 'H'})
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p))
    got, _ = _labels(1, moves)
    assert got == ['Spiral Arrow (L)', 'Spiral Arrow (M)', 'Spiral Arrow (H)']
    # no map: a Modern side never reads the input; the name's own strength stays
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
    got, _ = _labels(1, moves)
    assert got == ['Spiral Arrow (L)', 'Spiral Arrow (L)', 'Spiral Arrow (H)']


def test_t117_classic_labels_unchanged(tmp_path, monkeypatch):
    moves = [(900, LK), (901, MK), (902, HK), (902, MK)]   # the last: an id the map doesn't pin keeps the input rule
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
    before, _ = _labels(0, moves)
    p = tmp_path / 'action_ids.json'
    _write_map(p, {900: 'L', 901: 'M'})
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(p))
    after, _ = _labels(0, moves)
    assert before == after == ['Spiral Arrow (L)', 'Spiral Arrow (M)', 'Spiral Arrow (H)', 'Spiral Arrow (M)']
    # a map that disagrees with a Classic input never overrides it (Classic labels unchanged by construction)
    _write_map(p, {900: 'M', 901: 'H'})
    again, _ = _labels(0, moves)
    assert again == before


def test_raw_action_id_survives_the_remaps(tmp_path, monkeypatch):
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
    _, d = _labels(0, [(900, MK)])
    a = next(f['p1'] for f in d['frames'] if f['p1'].get('raw_action_id') == 900)
    assert a['action_id'] != 900 and a['action_id'] % 100000 == 900          # the label's id was remapped (M) ...
    assert d['raw_move_names']['p1']['0900'] == 'SPA_SPIRALARROW_L'          # ... the raw id and name were kept


# ---------------------------------------------------------------- per capture: chains, advantage, states

class Cap:
    """A synthetic round: p1 attacks, p2 stands and blocks. Every frame side carries the fields facts_from_capture reads."""

    def __init__(self, n=400):
        side = lambda x: dict(act_st_name='FOOTWORK', action_id=IDLE, action_frame=0, margin_frame=0, end_frame=1, drive=60000,
                              super=0, input=0, blockstun=0, hitstun=0, hitstop=0, burnout=False, posX=x, posY=0.0)
        self.fr = [dict(fight_st=4, i=k, round=0, round_timer=99, p1=side(-0.6), p2=side(0.6)) for k in range(n)]
        self.hits = []

    def move(self, k0, aid, length, margin, end, inp=0, st='ATCK', press_at=None):
        for j in range(length):
            self.fr[k0 + j]['p1'].update(act_st_name=st, action_id=aid, action_frame=j, margin_frame=margin, end_frame=end)
        self.fr[k0]['p1']['input'] = inp
        if press_at is not None:
            self.fr[press_at]['p1']['input'] = HP
        return k0 + length

    def block(self, k, stun, burnout=False):
        for j in range(stun):
            self.fr[k + j]['p2'].update(act_st_name='GUARD', blockstun=stun - j)
        if burnout:
            for j in range(-2, stun): self.fr[k + j]['p2']['burnout'] = True

    def capture(self, names):
        nm = {'%04d' % IDLE: 'BAS_STD_Loop'}; nm.update(names)
        return dict(info=dict(p1_char='Ryu', p2_char='Ken', p1_control=0, p2_control=0, replay_id='TESTMF01'), frames=self.fr,
                    hits=self.hits, projectiles=[], move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})


def _facts(d, monkeypatch, tmp_path):
    monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
    chars, mn = A.label_capture(d)
    return MF.facts_from_capture(None, (d, chars, mn))


NAMES = {'0600': 'ATK_5MP', '0606': 'ATK_5HP', '0700': 'ATK_CTA_RUSH', '0919': 'SPA_SHORYUKEN_H', '0926': 'SPA_SHORYUKEN_LAND'}


def test_advantage_formula_and_the_drive_rush_burnout_split(monkeypatch, tmp_path):
    c = Cap()
    # 5MP: contact on action frame 5 (startup 6), lets go at action frame 22 (total 22); blockstun 15 -> 15 - (22 - 5) = -2
    for k0 in (20, 60, 100):
        c.move(k0, 600, 30, 22, 30, inp=MP); c.block(k0 + 5, 15)
    # straight out of a Drive Rush: +4 blockstun -> +2, its own case
    c.move(140, 700, 10, 10, 10, st='FOOTWORK'); c.move(150, 600, 30, 22, 30, inp=MP); c.block(155, 19)
    # the defender burnt out: +4 blockstun -> +2, its own case
    c.move(200, 600, 30, 22, 30, inp=MP); c.block(205, 19, burnout=True)
    f = _facts(c.capture(NAMES), monkeypatch, tmp_path)
    ob = f['p1']['moves'][600]['obs']
    assert ob['block'] == {'normal|-2|5': 3, 'dr|2|5': 1, 'burnout|2|5': 1}
    assert ob['total'] == {'block|22': 5} and ob['vote'] == {'MP': 5}
    m = MF.measure(ob)
    assert m['startup']['value'] == 6 and m['total']['value'] == 22
    assert m['block_adv']['value'] == -2 and m['block_adv']['n'] == 3 and m['block_adv']['agree'] == 1.0
    assert m['block_adv_dr']['value'] == 2 and m['block_adv_burnout']['value'] == 2
    assert 700 not in f['p1']['moves']                       # a Drive Rush is movement, never a move of its own


def test_hit_advantage_out_of_a_drive_rush_reads_the_victims_hitstun(monkeypatch, tmp_path):
    # the hit row's HitStun leaves out the Drive Rush +4; the victim's own hitstun shows it
    c = Cap()

    def hit(k0, stun_seen):
        c.move(k0, 600, 30, 22, 30, inp=MP)
        k = k0 + 5
        for j in range(stun_seen):
            c.fr[k + j]['p2'].update(act_st_name='DAMAGE', hitstun=stun_seen - j)
        c.hits.append(dict(attacker='p1', victim='p2', frame=k, round=0, attacker_action_id=600, attacker_action_frame=5,
                           attacker_combo_count=1, victim_posY=0.0, victim_counter=dict(dm=False, fw=False),
                           victim_hit=dict(DmgValue=600, HitStun=20, HitStopTarget=0, FocusOwn=1500, FocusTgt=0, SuperOwn=300, SuperTgt=150)))
    for k0 in (20, 60, 100):
        hit(k0, 20)                                         # 20 - (22 - 5) = +3
    c.move(140, 700, 10, 10, 10, st='FOOTWORK'); hit(150, 24)   # out of a Drive Rush: +7
    f = _facts(c.capture(NAMES), monkeypatch, tmp_path)
    ob = f['p1']['moves'][600]['obs']
    assert ob['hit'] == {'normal|3|5': 3, 'dr|7|5': 1}
    m = MF.measure(ob)
    assert m['hit_adv']['value'] == 3 and m['hit_adv_dr']['value'] == 7 and m['damage']['value'] == 600


def test_chain_parts_and_cancels(monkeypatch, tmp_path):
    assert A._same_move('SPA_SHORYUKEN_H', 'SPA_SHORYUKEN_LAND')   # the precondition: a landing part by name
    c = Cap()
    # a DP and its landing, a button mashed during the rise (no let-go on the rise: margin >= end): one move, one part
    c.move(20, 919, 30, 40, 30, inp=HP, st='SPECIAL', press_at=35); c.move(50, 926, 12, 11, 12, st='SPECIAL')
    # 5MP, HP pressed before its let-go and 5HP starts: a new move, and 5MP's cancel into a normal
    c.move(100, 600, 12, 22, 30, inp=MP); c.block(105, 15)
    c.move(112, 606, 30, 25, 32, inp=HP)
    f = _facts(c.capture(NAMES), monkeypatch, tmp_path)
    mv = f['p1']['moves']
    assert set(mv) == {919, 600, 606}
    assert mv[919]['obs']['chain'] == {'926|1': 1} and mv[919]['obs']['total'] == {'whiff|41': 1}   # 30 + 11: the landing's let-go
    assert mv[600]['obs']['cancel'] == {'normal': 1}
    assert 'chain' not in mv[600]['obs']


# ---------------------------------------------------------------- projectiles

def test_projectile_startup_recovery_and_no_advantage():
    ob = {'start': {'classic': 3}, 'spawn': {'|15': 3}, 'total': {'whiff|48': 2, 'block|48': 1},
          'block': {'normal|-8|20': 1}, 'contact': {'block|20': 1}}
    m = MF.measure(ob)
    assert m['startup']['value'] == 16 and m['startup']['source_kind'] == 'projectile spawn'
    assert m['total']['value'] == 48 and m['recovery']['value'] == 32
    assert 'block_adv' not in m and 'hit_adv' not in m


def test_strike_recovery_not_measured():
    m = MF.measure({'start': {'classic': 3}, 'contact': {'block|5': 3}, 'total': {'block|22': 3}})
    assert 'recovery' not in m and 'recovery (strikes)' in MF.NOT_MEASURED


# ---------------------------------------------------------------- build: thresholds, carry-forward, changed

def _obs_row(con, set_key, patch, move_id, name, obs, starts):
    con.execute('INSERT OR IGNORE INTO sets (set_key, patch) VALUES (?, ?)', (set_key, patch))
    con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                (set_key, 1, 'Testchar', move_id, name, starts, 0, json.dumps(obs)))


def test_build_thresholds_carry_and_changed(tiny_db, tmp_path):
    con, _ = tiny_db
    folder = str(tmp_path / 'fd')
    os.makedirs(folder)
    old = {'start': {'classic': 4}, 'vote': {'MP': 4}, 'contact': {'block|5': 4}, 'total': {'block|22': 4},
           'block': {'normal|-2|5': 4}}
    _obs_row(con, 'S-A', '20261013', 600, 'ATK_5MP', old, 4)
    few = {'start': {'classic': 2}, 'vote': {'HP': 2}, 'contact': {'block|7': 2}, 'total': {'block|30': 2}, 'block': {'normal|-3|7': 2}}
    _obs_row(con, 'S-A', '20261013', 606, 'ATK_5HP', few, 2)
    split = {'start': {'classic': 4}, 'vote': {'LP': 4}, 'contact': {'block|3': 4}, 'total': {'block|13': 3, 'block|14': 1}}
    _obs_row(con, 'S-A', '20261013', 601, 'ATK_5LP', split, 4)
    new = {'start': {'classic': 1}, 'vote': {'MP': 1}, 'contact': {'block|5': 1}, 'total': {'block|22': 1}, 'block': {'normal|-1|5': 1}}
    _obs_row(con, 'S-B', '20261217', 600, 'ATK_5MP', new, 1)
    with open(os.path.join(folder, 'patch_moves_20261217.json'), 'w', encoding='utf-8') as fh:
        json.dump(dict(patch='20261217', moves=[dict(char='Testchar', title='Standing Medium Punch', ids=[600])]), fh)
    ex = MF.build(con, folder=folder, fat=None)
    by = ex['characters']['Testchar']
    a = {m['id']: m for m in by['20261013']}
    assert a[600]['fields']['block_adv'] == dict(value=-2, n=4, agree=1.0, few=False, lo=-2, hi=-2)
    assert a[600]['input'] == '5MP'
    assert a[606]['fields']['block_adv']['few'] is True                        # n < 3
    assert a[601]['fields']['total']['few'] is True and a[601]['fields']['total']['agree'] == 0.75   # under 80%
    b = {m['id']: m for m in by['20261217']}
    ba = b[600]['fields']['block_adv']
    assert ba['value'] == -2 and ba['carried'] == '20261013' and ba['changed'] == '20261217'   # 1 sample: carried, changed
    assert ba['new'] == {'value': -1, 'n': 1}
    assert b[600]['changed_in'] == '20261217'
    assert b[606]['fields']['block_adv']['carried'] == '20261013' and 'changed' not in b[606]['fields']['block_adv']
    rows = con.execute("SELECT value, carried_from, changed_in, few FROM move_frames WHERE patch = '20261217' AND move_id = 600 AND field = 'block_adv'").fetchone()
    assert rows == (-2, '20261013', '20261217', 0)
    saved = json.load(open(os.path.join(folder, 'move_frames.json'), encoding='utf-8'))
    assert saved['characters']['Testchar']['20261217'][0]['fields']['block_adv']['carried'] == '20261013'
    idm = json.load(open(os.path.join(folder, 'action_ids.json'), encoding='utf-8'))
    assert idm['patches']['20261013']['Testchar']['0600']['status'] == 'pure'


def test_publish_gate_withholds_a_field_under_85_percent(monkeypatch):
    ex = {'characters': {}}
    monkeypatch.setattr(MF, 'check', lambda export, fat=None, folder=None: dict(
        fields={'startup': dict(agree=0.9, n=50), 'block_adv': dict(agree=0.7, n=50), 'kd_adv': dict(agree=0.0, n=0)}, chars={}, lines=[]))
    monkeypatch.setattr(MF, '_load_obs', lambda con, patches=None: {
        ('20261013', 'Testchar', 600): {'name': __import__('collections').Counter({'ATK_5MP': 1}), 'obs': {
            'start': {'classic': 4}, 'contact': {'block|5': 4}, 'total': {'block|22': 4}, 'block': {'normal|-2|5': 4}}}})
    ex = MF.build(None, write_files=False, write_table=False)
    mv = ex['characters']['Testchar']['20261013'][0]
    assert ex['gate'] == {'startup': 'publish', 'block_adv': 'withheld', 'kd_adv': 'no cross-check'}
    assert 'startup' in mv['fields'] and 'block_adv' not in mv['fields'] and mv['withheld'] == ['block_adv']


# ---------------------------------------------------------------- the export ships as it is

@pytest.mark.parametrize('name', ['move_frames.json', 'action_ids.json', 'patch_moves_20261217.json'])
def test_export_files_pass_the_public_filter(name):
    text = json.dumps({'characters': {'Testchar': {'20261013': [{'id': 600, 'fields': {'block_adv': {'value': -2}}}]}}})
    assert not framedata.is_character_file(name)
    assert framedata.public_text(name, text) == text
