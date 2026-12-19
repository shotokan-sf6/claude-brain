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
T-128 (shog 2026-12-18), each failing on the T-114 code:
  - the normal value is the first-active-frame clean sample, never a meaty one normalised back
  - the state formula (counter hit +2 / punish counter +4 on hit, Drive Rush +4, added up, + (k - 1) for a meaty)
  - the formula-exception listing (a measured value off the formula; a counter-hit effect unlike a clean hit's)
  - air normals: a landing-based range marked 'varies with height'
  - specials whose clean same-stun samples spread over 2 frames: median + best, 'varies with spacing', with a fit
  - X(Y): total and recovery on contact with the whiff value in brackets; active frames from the meaty spread
  - under 3 first-frame samples: 'few samples', never a meaty fallback
  - hit effects read from the victim's reaction animation
T-130 (shog 2026-12-18), each failing on the T-128 code:
  - the per-state damage (damage_ch, damage_pc, drive_damage_pc) stays in move_frames and out of the export
  - the damage formula: counter hit / punish counter = the move's first hit x 1.2, the rest of a multi-hit move unchanged;
    the export carries the note (damage_formula)
  - the formula report lists the moves whose measured counter-hit / punish-counter damage breaks it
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


def test_strike_recovery_not_measured_without_active_frames():
    # no advantage samples, so no meaty spread: active and recovery stay 'not measured yet' (T-128)
    m = MF.measure({'start': {'classic': 3}, 'contact': {'block|5': 3}, 'total': {'block|22': 3}})
    assert 'recovery' not in m and 'active' not in m and any(x.startswith('active and recovery') for x in MF.NOT_MEASURED)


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
    assert a[600]['fields']['block_adv'] == dict(value=-2, n=4, agree=1.0, few=False)   # T-128: one normal value, no range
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
    saved_600 = next(m for m in saved['characters']['Testchar']['20261217'] if m['id'] == 600)   # T-132: by id, the order is the tab's
    assert saved_600['fields']['block_adv']['carried'] == '20261013'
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


# ---------------------------------------------------------------- T-128: one normal value, the state formula, variable moves

def _ob(**kinds):
    ob = {'start': {'classic': 30}}
    ob.update(kinds)
    return ob


def test_normal_value_is_the_first_frame_clean_sample_not_a_meaty():
    # startup 6 (first contact rel 5); 10 meaty blocks on rel 8 with another stun (+0 there, -3 when normalised back)
    ob = _ob(contact={'block|5': 3, 'block|8': 10, 'hit|5': 4, 'hit|7': 9}, total={'block|22': 13},
             block={'normal|-1|5': 3, 'normal|0|8': 10}, hit={'normal|6|5': 4, 'normal|6|7': 9})
    m = MF.measure(ob)
    assert m['startup']['value'] == 6
    assert m['block_adv']['value'] == -1 and m['block_adv']['n'] == 3     # T-114 normalised the meaties: -3 on 13
    assert m['hit_adv']['value'] == 6 and m['hit_adv']['n'] == 4          # T-114: +4 on 13
    assert 'lo' not in m['block_adv'] and m['block_adv']['later'] == 10


def test_state_formula():
    assert MF.state_value(1, 'hit', ('ch',)) == 3 and MF.state_value(1, 'hit', ('pc',)) == 5
    assert MF.state_value(1, 'hit', ('pc', 'dr')) == 9                      # they add up: +8
    assert MF.state_value(-2, 'block', ('dr',)) == 2
    assert MF.state_value(-2, 'block', ('ch',)) is None                     # a blocked move can't counter hit
    assert MF.state_value(None, 'hit', ('ch',)) is None
    # a meaty on active frame k adds k - 1; the states add on top (Cammy 2HP: +1..+4 on block, +7..+10 on hit)
    assert [MF.state_value(1, 'block', (), frame=k) for k in (1, 2, 3, 4)] == [1, 2, 3, 4]
    assert MF.state_value(7, 'hit', ('pc',), frame=4) == 14


def _F(v, n=10, **kw):
    d = dict(value=v, n=n, agree=1.0, few=False)
    d.update(kw)
    return d


def _E(v, n=10, **counts):
    return dict(value=v, n=n, few=False, counts=counts or {v: n})


def test_formula_exception_listing():
    ok = dict(id=600, input='5MP', label='5MP', fields=dict(hit_adv=_F(1), ch_adv=_F(3), pc_adv=_F(5), block_adv=_F(-2),
              block_adv_dr=_F(2), effect_hit=_E('ground'), effect_ch=_E('ground'), effect_pc=_E('ground')))
    crumple = dict(id=606, input='5HP', label='5HP', fields=dict(hit_adv=_F(2), ch_adv=_F(4), effect_hit=_E('ground'),
                   effect_ch=_E('ground'), effect_pc=_E('crumple', 6, crumple=6)))
    dr_off = dict(id=601, input='2MK', label='2MK', fields=dict(block_adv=_F(-5), block_adv_dr=_F(0)))
    few = dict(id=602, input='2LP', label='2LP', fields=dict(hit_adv=_F(4), ch_adv=_F(9, n=2, few=True)))
    rep = MF.formula_report({'Testchar': {'20261013': [ok, crumple, dr_off, few]}})
    got = {(r['id'], r['field'], r['kind']) for r in rep['rows']}
    assert got == {(606, 'effect_pc', 'effect'), (601, 'block_adv_dr', 'value')}
    r = next(r for r in rep['rows'] if r['id'] == 601)
    assert r['measured'] == 0 and r['formula'] == -1
    assert next(r for r in rep['rows'] if r['id'] == 606)['effects']['pc'] == {'crumple': 6}
    assert any('break the formula' in line for line in rep['lines'])
    # the measured state values and effects stay internal: the export drops them
    pub = MF.public_fields(dict(ok['fields']))
    assert set(pub) == {'hit_adv', 'block_adv'}


def test_air_normal_range_varies_with_height(monkeypatch, tmp_path):
    c = Cap()
    # a jump normal blocked at three heights (contact on action frames 7, 10, 9), landing let-go 3 frames after landing
    for k0, kc in ((20, 7), (80, 10), (140, 9)):
        c.move(k0, 650, 12, 38, 38, inp=MK)
        for j in range(12): c.fr[k0 + j]['p1']['posY'] = 1.0 - j * 0.08
        c.move(k0 + 12, 30, 5, 3, 23, st='JUMP_LAND')
        c.block(k0 + kc, 15)
    f = _facts(c.capture({'0650': 'ATK_8MK', '0030': 'BAS_JUMP_N_LAND'}), monkeypatch, tmp_path)
    ob = f['p1']['moves'][650]['obs']
    assert ob['air'] == {'block|normal|7|7': 1, 'block|normal|10|10': 1, 'block|normal|9|9': 1}   # stun 15 - (15 - kc) ... +7 / +10 / +9
    m = MF.measure(ob, air=True)
    b = m['block_adv']
    assert b['varies'] == 'height' and (b['lo'], b['hi'], b['value'], b['n']) == (7, 10, 9, 3)
    assert MF.fmt_adv(b) == '+7 to +10 (varies with height)'


def test_special_varies_with_spacing():
    sp = {'block|normal|-12|8|20|0|1.0': 3, 'block|normal|-3|17|20|0|5.0': 5, 'block|normal|-2|18|20|0|5.5': 4,
          'block|normal|-1|19|20|0|6.0': 6, 'block|normal|5|25|20|1|2.0': 3}   # the last: a meaty, left out
    ob = _ob(contact={'block|8': 3, 'block|17': 5, 'block|18': 4, 'block|19': 6, 'block|25': 3}, total={'block|40': 21},
             block={'normal|-12|8': 3, 'normal|-3|17': 5, 'normal|-2|18': 4, 'normal|-1|19': 6, 'normal|5|25': 3}, sp=sp)
    m = MF.measure(ob, special=True)
    b = m['block_adv']
    assert b['varies'] == 'spacing' and b['value'] == -2 and b['best'] == -1 and b['first'] == -12 and b['n'] == 18
    assert b['fit']['n'] == 18 and b['fit']['b'] > 0                        # more plus from farther away
    assert MF.fmt_adv(b) == '-2 (best -1, varies with spacing)'
    # a spread of 2 frames or less is one value (the first-frame rule)
    tight = _ob(contact={'block|8': 5, 'block|9': 4}, total={'block|40': 9}, block={'normal|-12|8': 5, 'normal|-11|9': 4},
                sp={'block|normal|-12|8|20|0|1.0': 5, 'block|normal|-11|9|20|0|1.5': 4})
    t = MF.measure(tight, special=True)['block_adv']
    assert 'varies' not in t and t['value'] == -12
    # a wide spread that doesn't follow the distance (a DP's later active frames) is no spacing mark: the first-frame rule
    flat = {'block|normal|-39|4|16|0|1.0': 3, 'block|normal|-36|4|16|0|1.6': 6, 'block|normal|-35|5|16|0|1.0': 3,
            'block|normal|-36|5|16|0|0.8': 4}
    f = MF.measure(_ob(contact={'block|4': 9, 'block|5': 7}, total={'block|56': 16}, sp=flat,
                       block={'normal|-39|4': 3, 'normal|-36|4': 6, 'normal|-35|5': 3, 'normal|-36|5': 4}), special=True)['block_adv']
    assert 'varies' not in f and f['value'] == -36
    # the same spread on a special started in the air (a dive kick) is its height: a range, no fit needed
    h = MF.measure(_ob(contact={'block|4': 9, 'block|5': 7}, total={'block|56': 16}, sp=flat,
                       block={'normal|-39|4': 3, 'normal|-36|4': 6, 'normal|-35|5': 3, 'normal|-36|5': 4}), special=True, aerial=True)['block_adv']
    assert h['varies'] == 'height' and (h['lo'], h['hi']) == (-39, -35)


def test_xy_total_recovery_and_active_from_the_meaty_spread():
    assert MF.xy(23, 26) == '23(26)' and MF.xy(23, 23) == '23' and MF.xy(23, None) == '23' and MF.xy(None, 26) == '(26)'
    # Cammy-like 2MP: startup 7, contacts on active frames 1-3, total 23 on contact, 26 on a whiff that ran out
    # (a whiff cancelled before its let-go reads 23 and is left out)
    ob = _ob(contact={'block|6': 20, 'block|7': 6, 'block|8': 5}, total={'block|23': 31, 'whiff|23': 9, 'whiff|26': 5},
             run={'whiff|26': 5}, block={'normal|-2|6': 20, 'normal|-1|7': 6, 'normal|0|8': 5})
    m = MF.measure(ob)
    assert m['total']['value'] == 23 and m['total_whiff']['value'] == 26
    assert m['active']['value'] == 3 and m['active']['cover'] == 5 and not m['active']['few']
    assert m['recovery']['value'] == 14 and m['recovery_whiff']['value'] == 17
    assert m['meaty_block_adv']['value'] == 0                               # -2 + (3 - 1), internal
    ex = {'characters': {'Testchar': {'20261013': [dict(id=622, input='2MP', label='2MP', name='ATK_2MP', starts=30, fields=m)]}}}
    line = MF.show(ex, 'Testchar').splitlines()[-1]
    assert '14(17)' in line and '23(26)' in line
    # thin coverage of the later frames: active is 'few samples' and recovery isn't derived from it
    thin = MF.measure(_ob(contact={'block|6': 20, 'block|7': 2}, total={'block|23': 22}, block={'normal|-2|6': 20, 'normal|-1|7': 2}))
    assert thin['active']['few'] and 'recovery' not in thin
    # no later frame seen: nothing is known past the first, no active field at all
    assert 'active' not in MF.measure(_ob(contact={'block|6': 20}, total={'block|23': 20}, block={'normal|-2|6': 20}))


def test_few_samples_never_fall_back_to_a_meaty():
    two = MF.measure(_ob(contact={'block|5': 2, 'block|8': 20}, total={'block|22': 22}, block={'normal|-1|5': 2, 'normal|2|8': 20}))
    assert two['block_adv']['value'] == -1 and two['block_adv']['n'] == 2 and two['block_adv']['few'] is True
    # first contacts were parries: no clean first-frame block at all, only meaties
    none = MF.measure(_ob(contact={'parry|5': 3, 'block|8': 20}, total={'block|22': 20}, block={'normal|2|8': 20}))
    assert none['block_adv']['value'] is None and none['block_adv']['few'] is True and none['block_adv']['later'] == 20
    assert MF.fmt_adv(two['block_adv']) == MF.fmt_adv(none['block_adv']) == 'few samples'


def test_hit_effects_from_the_victims_reaction(monkeypatch, tmp_path):
    c = Cap()

    def hit(k0, counter, react, air=False):
        c.move(k0, 600, 30, 22, 30, inp=MP)
        k = k0 + 5
        for j in range(20):
            c.fr[k + j]['p2'].update(act_st_name='DAMAGE', hitstun=20 - j, action_id=react, posY=0.5 if air and j > 2 else 0.0)
        c.hits.append(dict(attacker='p1', victim='p2', frame=k, round=0, attacker_action_id=600, attacker_action_frame=5,
                           attacker_combo_count=1, victim_posY=0.0, victim_counter=counter,
                           victim_hit=dict(DmgValue=600, HitStun=20, HitStopTarget=0)))
    hit(20, dict(dm=False, fw=False), 205)                 # DMG_STD_M_FR_M: a standing reaction
    hit(70, dict(dm=False, fw=True), 276)                  # KUZURE: a crumple on punish counter
    hit(120, dict(dm=True, fw=False), 252, air=True)       # BUTT_B_START_45: blown into the air
    f = _facts(c.capture(NAMES), monkeypatch, tmp_path)
    assert f['p1']['moves'][600]['obs']['fx'] == {'hit|ground': 1, 'pc|crumple': 1, 'ch|launch': 1}


# ---------------------------------------------------------------- T-130: the damage bonus by formula, per-state damage internal

def test_damage_formula():
    assert MF.damage_state_value(700, 'ch') == 840 and MF.damage_state_value(700, 'pc') == 840      # Cammy-like 2HP
    assert MF.damage_state_value(1300, 'pc', first=700) == 1440                 # a two-hit move: only the first hit x 1.2
    assert MF.damage_state_value(1170, 'ch', first=450) == 1260
    assert MF.damage_state_value(None, 'ch') is None
    assert '1.2' in MF.DAMAGE_FORMULA_NOTE and 'first hit' in MF.DAMAGE_FORMULA_NOTE


def test_per_state_damage_is_internal():
    pub = MF.public_fields(dict(damage=_F(700), damage_first=_F(400), damage_ch=_F(840), damage_pc=_F(840),
                                drive_damage_hit=_F(5000), drive_damage_pc=_F(5000), drive_damage_block=_F(2000)))
    assert set(pub) == {'damage', 'damage_first', 'drive_damage_hit', 'drive_damage_block'}


def test_damage_formula_exception_listing():
    single = dict(id=640, input='2HP', label='2HP', fields=dict(damage=_F(700), damage_ch=_F(840), damage_pc=_F(840)))
    multi = dict(id=900, input='623MP', label='Test Upper (M)', fields=dict(damage=_F(1300), damage_first=_F(700),
                 damage_ch=_F(1440), damage_pc=_F(1440)))
    off = dict(id=644, input='4HK', label='4HK', fields=dict(damage=_F(600), damage_ch=_F(720), damage_pc=_F(1080),
               effect_hit=_E('launch'), effect_pc=_E('launch')))
    every = dict(id=661, input='6MP', label='6MP', fields=dict(damage=_F(600), damage_first=_F(200), damage_ch=_F(720)))
    few = dict(id=641, input='2LP', label='2LP', fields=dict(damage=_F(300), damage_ch=_F(500, n=2, few=True)))
    rep = MF.formula_report({'Testchar': {'20261013': [single, multi, off, every, few]}})
    dmg = [r for r in rep['rows'] if r['kind'] == 'damage']
    assert [(r['id'], r['field'], r['measured'], r['formula']) for r in dmg] == [(644, 'damage_pc', 1080, 720)]
    assert rep['checked']['damage_ch'] == 4 and rep['checked']['damage_pc'] == 3   # the few sample is left out
    assert rep['damage']['damage_ch']['kinds'] == {'whole': 2, 'first hit': 1, 'every hit': 1}   # a multi-hit move: either way
    assert rep['damage']['damage_ch']['ratios'] == {1.2: 4}
    assert any(line.startswith('Moves whose damage breaks the damage formula (1)') for line in rep['lines'])
    assert any('4HK' in line and 'damage_pc: measured 1080' in line for line in rep['lines'])


def test_build_keeps_per_state_damage_in_the_table_not_the_export(tiny_db, tmp_path):
    con, _ = tiny_db
    folder = str(tmp_path / 'fd')
    os.makedirs(folder)
    ob = {'start': {'classic': 6}, 'vote': {'HP': 6}, 'contact': {'hit|9': 6}, 'total': {'hit|28': 6},
          'dmg_total': {'hit|700': 6, 'ch|840': 4, 'pc|840': 3}, 'drv': {'hit_dmg|-5000': 6, 'pc_dmg|-10000': 3}}
    _obs_row(con, 'S-A', '20261013', 640, 'ATK_2HP', ob, 6)
    ex = MF.build(con, folder=folder, fat=None)
    f = ex['characters']['Testchar']['20261013'][0]['fields']
    assert f['damage']['value'] == 700 and f['drive_damage_hit']['value'] == 5000
    assert not {'damage_ch', 'damage_pc', 'drive_damage_pc'} & set(f)
    assert not {'damage_ch', 'damage_pc', 'drive_damage_pc'} & set(ex['fields'])
    assert ex['damage_formula'] == MF.DAMAGE_FORMULA_NOTE and ex['formula'] == MF.FORMULA_NOTE
    saved = json.load(open(os.path.join(folder, 'move_frames.json'), encoding='utf-8'))
    assert 'damage_ch' not in json.dumps(saved) and saved['damage_formula'] == MF.DAMAGE_FORMULA_NOTE
    table = dict(con.execute("SELECT field, value FROM move_frames WHERE move_id = 640 AND field LIKE '%damage%'").fetchall())
    assert table == {'damage': 700, 'damage_ch': 840, 'damage_pc': 840, 'drive_damage_hit': 5000, 'drive_damage_pc': 10000}


# ---------------------------------------------------------------- T-140 (shog 2026-12-18), each failing on the T-132 code

def test_od_alias_with_two_buttons_is_not_doubled():
    """An OD alias that already names two buttons stays as it is (Terry's OD Quick Burn read '214LPHPP'); a one-button
    alias still doubles its button for the OD version."""
    fd = A.frame_data('Terry')
    got = MF.assign_input('Terry', 'SPA_SP4_EX_1_2', 'Burning Knuckle (Quick Burn) (OD)', None, True, 'P', None, (), fd, 'special')
    assert got == ('214LPMP or 214LPHP', 'ours')
    assert MF.assign_input('Testchar', 'SPA_DIVE', 'Test Dive (OD)', None, True, 'K', None, (),
                           {'aliases': {'Test Dive': 'j.214K'}}, 'special') == ('j.214KK', 'ours')


def test_under_sampled_id_keeps_last_patchs_od_status(monkeypatch, tmp_path):
    """An id with one start after a patch (status 'unknown') takes the OD / strength the map decided on the patch before:
    Terry's OD Power Charge 0918 read 'Power Charge (L)', a variant of the LK row 0915, until three post-patch starts."""
    import collections
    monkeypatch.setattr(MF, 'check', lambda export, fat=None, folder=None: dict(fields={}, chars={}, lines=[]))
    row = lambda name, n, vote, od=0: {'name': collections.Counter({name: n}), 'obs': {
        'start': {'classic': n}, 'vote': {vote: n}, 'od': {'1': od, '0': n - od}}}
    monkeypatch.setattr(MF, '_load_obs', lambda con, patches=None: {
        ('20261013', 'Terry', 915): row('SPA_SP5_L', 5, 'LK'), ('20261013', 'Terry', 918): row('SPA_SP5_H', 5, 'KK', 5),
        ('20261217', 'Terry', 915): row('SPA_SP5_L', 4, 'LK'), ('20261217', 'Terry', 918): row('SPA_SP5_H', 1, 'LK', 1)})
    ex = MF.build(None, folder=str(tmp_path), write_files=False, write_table=False)
    b = {m['id']: m for m in ex['characters']['Terry']['20261217']}
    assert b[918]['label'] == 'Power Charge (OD)' and b[918]['od'] is True and b[918]['input'] == '236KK'
    assert not b[918].get('variant_of') and b[918]['status_carried'] == '20261013' and b[918]['id_status'] == 'od'
    assert b[915]['label'] == 'Power Charge (L)' and 'status_carried' not in b[915]   # decided on its own patch
