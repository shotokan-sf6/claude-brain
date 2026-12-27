"""The measured startup of a move (T-251, 2026-12-26). Synthetic captures, observations and Capcom rows with made-up numbers.

Each fails on the code before it:
  1. a projectile that connects while the next button comes out isn't that button's contact (Terry's 5HK read 3 frames from
     two fireballs that were blocked during it): a strike stops both players, a projectile only the opponent
  2. the startup is the first frame that starts the move's contacts, not the earliest one seen twice; a travelling move's
     rare first frame still counts
  3. an OD version whose second button came a frame late is that version's start, not the plain one's
  4. a super's projectile spawns after the flash, a Drive Reversal's startup leaves its flash out
  5. a move that strikes before its object appears starts with the strike
  6. Capcom's row for a move is the one with its name when the input's row is another move (an air fireball, an OD follow-up)
  7. a startup that isn't the move's (an object that appears long before it hits, another version's) stays out of the export
     with a mark, so lookup answers with Capcom's
  8. a super's strike that stops only the opponent is its strike (Mai's stocked SA2, Kimberly's SA2)
  9. a rare early group on Capcom's own frame is the startup (Kimberly's 910)
 10. a value Capcom's own row confirms isn't left out because the other tables list another version (Lily's wind Condor Spire)
"""
import json
import os

import pytest

import shared_core_analyze as A
from shotokan import capcom as CC, framedata as FD, moveframes as MF

LP, MP, HP = 0x10, 0x20, 0x40
IDLE = 1
NAMES = {'0615': 'ATK_5HK', '0900': 'SPA_HADO', '0937': 'SPA_HAZANNSHU', '0938': 'SPA_HAZANNSHU', '0850': 'ATK_CTA_4', '1200': 'SAA_HADOUKEN'}


class Cap:
    """A synthetic round: p1 attacks, p2 stands. Every side carries the fields facts_from_capture reads."""

    def __init__(self, n=300):
        side = lambda x: dict(act_st_name='FOOTWORK', action_id=IDLE, action_frame=0, margin_frame=0, end_frame=1, drive=60000, super=0,
                              input=0, blockstun=0, hitstun=0, hitstop=0, burnout=False, posX=x, posY=0.0)
        self.fr = [dict(fight_st=4, i=k, round=0, round_timer=99, p1=side(-0.6), p2=side(0.6)) for k in range(n)]
        for k, f in enumerate(self.fr): f['p2']['action_frame'] = k % 60   # moving, unless a flash holds it
        self.proj, self.hits = [], []

    def move(self, k0, aid, length, margin=25, end=40, inp=0, st='ATCK', stop_at=None, stop=8):
        """One action; stop_at: the action frame its strike connects on, both players stopped for `stop` frames."""
        k = k0
        for af in range(length):
            for n in range(1 + (stop if af == stop_at else 0)):
                self.fr[k]['p1'].update(act_st_name=st, action_id=aid, action_frame=af, margin_frame=margin, end_frame=end)
                if af == stop_at: self.fr[k]['p1']['hitstop'] = stop - n
                k += 1
        self.fr[k0]['p1']['input'] = inp
        return k

    def block(self, k, stun=15, stop=8):
        for j in range(stop + stun):
            self.fr[k + j]['p2'].update(act_st_name='GUARD', hitstop=max(0, stop - j), blockstun=min(stun, stop + stun - j))

    def flash(self, k0, k1):
        for k in range(k0, k1): self.fr[k]['p2']['action_frame'] = self.fr[k0]['p2']['action_frame']
        for k in range(k1, len(self.fr)): self.fr[k]['p2']['action_frame'] = self.fr[k0]['p2']['action_frame'] + k - k1 + 1

    def drive(self, k, v):
        for f in self.fr[k:]: f['p1']['drive'] = v

    def spawn(self, k, master, slot=0):
        self.proj.append(dict(frame=k, slot=slot, fields=dict(mActionId=1, routine_0=1, mActUniqueId=len(self.proj) + 1, mMasterActId=master,
                                                             pl_no=0, attack_cnt=0)))

    def object_hits(self, *ks):
        """The last object connects at these frames"""
        q = self.proj[-1]
        self.proj += [dict(q, frame=k + n, fields=dict(q['fields'], attack_cnt=1 - n)) for k in ks for n in (0, 1)]

    def facts(self, monkeypatch, tmp_path):
        monkeypatch.setenv('SHOTOKAN_ACTION_IDS', str(tmp_path / 'missing.json'))
        nm = dict(NAMES, **{'%04d' % IDLE: 'BAS_STD_Loop'})
        d = dict(info=dict(p1_char='Ryu', p2_char='Ken', p1_control=0, p2_control=0, replay_id='TESTMF51'), frames=self.fr, hits=self.hits,
                 projectiles=self.proj, move_names={'p1': nm, 'p2': {'%04d' % IDLE: 'BAS_STD_Loop'}})
        chars, mn = A.label_capture(d)
        return MF.facts_from_capture(None, (d, chars, mn))['p1']['moves']


# 1.

def test_a_projectile_that_connects_during_the_next_button_is_not_its_contact(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 615, 30, inp=HP); c.block(22)                   # only the opponent stops: a fireball thrown earlier
    c.move(80, 615, 30, inp=HP, stop_at=11); c.block(91)        # the button itself
    ob = c.facts(monkeypatch, tmp_path)[615]['obs']
    assert ob['contact'] == {'block|11': 1}
    assert ob['total'] == {'whiff|25': 1, 'block|25': 1}       # the first one whiffed


def test_a_special_keeps_its_own_projectile_marked(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 900, 40, margin=35, end=60, inp=HP, st='SPECIAL'); c.block(45)
    assert c.facts(monkeypatch, tmp_path)[900]['obs']['contact'] == {'proj|25': 1}


def test_an_older_projectile_before_a_specials_strike_is_left_out(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 900, 50, margin=45, end=60, inp=HP, st='SPECIAL', stop_at=20); c.block(24, stun=6, stop=2); c.block(40)
    c.spawn(8, 900); c.object_hits(24)
    assert c.facts(monkeypatch, tmp_path)[900]['obs']['contact'] == {'block|20': 1}


def test_a_parry_that_ends_is_not_a_contact(monkeypatch, tmp_path):
    c = Cap()
    for f in c.fr[15:26]: f['p2'].update(act_st_name='PARRY', blockstun=-1)   # -1 while parrying, 0 once let go
    c.move(20, 900, 40, margin=35, end=60, inp=HP, st='SPECIAL')
    assert 'contact' not in c.facts(monkeypatch, tmp_path)[900]['obs']


def test_a_wall_bounce_is_not_a_contact(monkeypatch, tmp_path):
    c = Cap()
    for f in c.fr[10:60]: f['p2'].update(act_st_name='DAMAGE')
    for j, f in enumerate(c.fr[22:50]): f['p2']['hitstun'] = 28 - j            # a new reaction, nobody stops
    c.hits.append(dict(frame=23, attacker='p1', victim='p2', attacker_raw_action_id=900, attacker_action_id=900, attacker_action_frame=2,
                       attacker_combo_count=3, fields=dict(DmgValue=600, HitStun=28, HitStopTarget=20)))
    c.move(20, 900, 40, margin=35, end=60, inp=HP, st='SPECIAL')
    assert 'contact' not in c.facts(monkeypatch, tmp_path)[900]['obs']


def _super_strike(c, k):
    """A strike at k that stops the opponent for one frame and the attacker not at all, then one that stops both"""
    c.block(k, stun=12, stop=1); c.block(k + 20)


def test_a_supers_strike_that_stops_only_the_opponent_counts(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 1200, 70, margin=60, end=90, inp=HP, st='SUPER', stop_at=26); _super_strike(c, 26)
    assert c.facts(monkeypatch, tmp_path)[1200]['obs']['contact'] == {'block|6': 1}


def test_a_supers_strike_whose_attacker_stops_a_frame_later_counts(monkeypatch, tmp_path):
    c = Cap()
    k = c.move(20, 1200, 15, margin=60, end=90, inp=HP, st='SUPER')            # 15 frames, then a second part where both stop
    c.move(k, 1201, 40, margin=35, end=60, st='SUPER', stop_at=0); c.block(k - 1, stop=9)
    c.fr[k - 1]['p2']['hitstop'] = 1
    assert c.facts(monkeypatch, tmp_path)[1200]['obs']['contact'] == {'block|14': 1}


def test_the_log_tells_an_older_objects_hit_from_a_supers_strike(monkeypatch, tmp_path):
    def cap(k0):
        c = Cap()
        c.move(20, 1200, 70, margin=60, end=90, inp=HP, st='SUPER', stop_at=26); _super_strike(c, 26)
        if k0: c.spawn(k0, 900); c.object_hits(12, 26)          # its second hit lands during the super
        return c.facts(monkeypatch, tmp_path)[1200]['obs']['contact']
    assert cap(10) == {'block|26': 1} and cap(None) == {'block|6': 1}


def test_a_throws_hits_stop_nobody_and_still_count(monkeypatch, tmp_path):
    c = Cap()
    for f in c.fr[25:60]: f['p2'].update(act_st_name='HOLD')
    for k, dmg in ((40, 500), (50, 700)):
        c.hits.append(dict(frame=k + 1, round=0, attacker='p1', victim='p2', attacker_raw_action_id=900, attacker_action_id=900, attacker_action_frame=k - 20,
                           attacker_combo_count=1 if k == 40 else 2, victim_posY=0.0, victim_counter=dict(dm=False, fw=False), victim_hit=dict(DmgValue=dmg)))
    c.move(20, 900, 40, margin=35, end=60, inp=HP, st='SPECIAL')
    ob = c.facts(monkeypatch, tmp_path)[900]['obs']
    assert ob['contact'] == {'grab|5': 1} and ob['dmg_total'] == {'hit|1200': 1}


def test_a_combo_throws_first_hit_counts(monkeypatch, tmp_path):
    c = Cap()
    for f in c.fr[10:20]: f['p2'].update(act_st_name='DAMAGE')
    for f in c.fr[20:60]: f['p2'].update(act_st_name='HOLD')                   # caught out of the string on the throw's first frame
    c.hits.append(dict(frame=20, round=0, attacker='p1', victim='p2', attacker_raw_action_id=900, attacker_action_id=900, attacker_action_frame=0,
                       attacker_combo_count=5, victim_posY=0.0, victim_counter=dict(dm=False, fw=False), victim_hit=dict(DmgValue=0, HitStun=20)))
    c.move(20, 900, 40, margin=35, end=60, inp=HP, st='CATCH')
    assert 'hit|0' in c.facts(monkeypatch, tmp_path)[900]['obs']['contact']


# 2.

def _startup(contacts, tag='block'):
    return MF.startup_of({'contact': {f'{tag}|{r}': n for r, n in contacts.items()}})


def test_a_few_early_contacts_do_not_start_the_move():
    assert _startup({1: 1, 2: 2, 11: 1203, 12: 11, 13: 46})[0] == 12
    assert _startup({3: 5, 10: 6, 29: 354, 30: 12})[0] == 30


def test_a_rare_first_frame_followed_at_once_is_the_startup():
    assert _startup({6: 2, 7: 9, 8: 30, 9: 160})[0] == 7        # travels: seldom connects at its closest range
    assert _startup({7: 1, 9: 3, 10: 2, 13: 6})[0] == 10
    assert _startup({5: 1, 9: 1})[0] == 6                       # under 3 contacts: the first one


def test_a_rare_group_on_capcoms_frame_is_the_startup():
    got = lambda known, **c: MF.startup_of({'contact': {'block|' + k[1:]: n for k, n in c.items()}}, known)[0]
    assert got(None, _9=13, _12=1, _13=436) == 14                # the share alone
    assert got(10, _9=13, _13=436) == 10 and got(11, _9=13, _13=436) == 10
    assert got(20, _9=13, _13=436) == 14 and got(14, _9=13, _13=436) == 14
    assert got(10, _9=1, _13=436) == 14                          # seen once: nothing
    assert got(11, _10=1, _11=1, _17=8) == 11                    # two within a frame of it
    assert got(14, _9=400, _13=36) == 10                         # never later than the share says


def test_strikes_answer_before_the_projectile():
    assert MF.startup_of({'contact': {'proj|3': 9, 'block|11': 4}})[0] == 12
    assert MF.startup_of({'contact': {'proj|20': 4}})[0] == 21


# 3.

def test_a_late_second_button_starts_the_od_version(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 937, 1, margin=50, end=90, inp=MP, st='SPECIAL')
    c.move(21, 938, 40, margin=35, end=60, inp=MP | HP, st='SPECIAL', stop_at=25); c.drive(22, 40000); c.block(46)
    mv = c.facts(monkeypatch, tmp_path)
    assert 937 not in mv
    assert mv[938]['obs']['contact'] == {'block|25': 1} and mv[938]['obs']['od'] == {'1': 1}


def test_a_part_that_costs_no_drive_stays_the_same_move(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 937, 1, margin=50, end=90, inp=MP, st='SPECIAL')
    c.move(21, 938, 40, margin=35, end=60, st='SPECIAL', stop_at=25); c.block(46)
    mv = c.facts(monkeypatch, tmp_path)
    assert mv[937]['obs']['contact'] == {'block|26': 1} and 938 not in mv


# 4.

def test_flash_frames_are_not_startup(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 1200, 90, margin=80, end=120, inp=HP, st='SUPER'); c.flash(22, 62); c.spawn(66, 1200)
    c.move(150, 850, 40, margin=35, end=60, inp=HP, st='SPECIAL', stop_at=23); c.flash(155, 159); c.block(173)
    mv = c.facts(monkeypatch, tmp_path)
    assert mv[1200]['obs']['spawn'] == {'|7': 1}               # 46 frames in, 39 of them the flash
    assert mv[850]['obs']['contact'] == {'block|20': 1}


def test_a_flash_that_holds_both_sides_is_left_out_once(monkeypatch, tmp_path):
    c = Cap()
    c.move(20, 850, 40, margin=35, end=60, inp=HP, st='SPECIAL', stop_at=5, stop=10)   # both stand still for 10 frames
    for f in c.fr[20:40]: f['p1']['hitstop'] = 0
    c.flash(26, 35); c.move(35, 850, 1, margin=35, end=60, st='SPECIAL')
    for j, k in enumerate(range(35, 60)): c.fr[k]['p1'].update(act_st_name='SPECIAL', action_id=850, action_frame=6 + j, margin_frame=35, end_frame=60)
    c.block(46); c.fr[46]['p1']['hitstop'] = 8
    assert c.facts(monkeypatch, tmp_path)[850]['obs']['contact'] == {'block|17': 1}


# 5.

def test_a_strike_before_the_object_is_the_startup():
    ob = {'start': {'classic': 20}, 'spawn': {'|28': 18}, 'contact': {'block|16': 15}, 'total': {'block|50': 15}}
    su = MF.measure(ob)['startup']
    assert su['value'] == 17 and 'source_kind' not in su and 'recovery' not in MF.measure(ob)   # its active frames aren't known
    ob['contact'] = {'proj|40': 15}
    assert MF.measure(ob)['startup']['value'] == 29
    ob['spawn'] = {'|0': 18}                                    # an orb put out at once: no startup
    assert 'startup' not in MF.measure(ob)


# 6. and 7.

def _row(name, inp, **vals):
    od = name.startswith('OD ')
    st = name[0] if name[:2] in ('L ', 'M ', 'H ') else None
    m = dict(section='Special Moves', name=name, input=inp, strength=st, od=od, startup=None, active=None, recovery=None, hit_adv=None,
             block_adv=None, damage=0, jump=(inp or '').startswith('j.'), raw={'input_raw': inp or ''})
    return dict(m, **vals)


@pytest.fixture
def folder(tmp_path):
    d = tmp_path / 'fd'; (d / 'capcom').mkdir(parents=True)
    rows = [_row('OD Test Blast', '236PP', startup=12), _row('OD Air Blast', 'j.236PP', startup=6),
            _row('OD Test Kick', '236KK', startup=13), _row('OD Test Kick Ender', '236K > 6LK', startup=6),
            _row('[Boosted] H Test Slide', '214HK', startup=9), _row('H Test Slide', '214HK', startup=16),
            _row('L Test Portal', '214LP', startup=150), _row('Standing Heavy Kick', '5HK', startup=12),
            _row('OD Quick Blast', '236PP > 6P', startup=10), _row('Test Orb(Lv1)', 'j.214LP', startup=22), _row('Test Orb(Lv2)', 'j.214LP', startup=22),
            _row('M Test Whirl-kyaku', '214MK', startup=14), _row('Aerial Test Whirl-kyaku', 'j.214K', startup=11),
            _row('OD Test Whirl-kyaku', '214KK', startup=9), _row('OD Aerial Test Whirl-kyaku', 'j.214KK', startup=11),
            _row('Test Warp(Forward)', '6KKK'), _row('Test Warp(Backward)', '4KKK'),
            dict(_row('Test Burst(Lv1)', 'j.214214PP', startup=22), od=True), dict(_row('L Test Burst', 'j.214LP')),
            dict(_row('Test Burst(Lv2)', 'j.214HP', startup=22), strength='H'), _row('OD Test Burst(Lv1)', 'j.214PP', startup=22),
            _row('Test Glide(2)', '214P > 6P', startup=16), _row('L Test Wave(1)', '63214LP', startup=13), _row('L Test Wave(2)', None, startup=30)]
    (d / 'capcom' / 'testchar.json').write_text(json.dumps(dict(character='Testchar', slug='testchar', moves=rows)), encoding='utf-8')
    FD.clear_cache(); yield str(d); FD.clear_cache()


@pytest.mark.parametrize('label, inp, name', [
    ('Air Blast (OD)', '236PP', 'OD Air Blast'),
    ('Test Kick Ender (OD)', '236KK', 'OD Test Kick Ender'),
    ('Test Blast (OD)', '236PP', 'OD Test Blast'),
    ('Test Wave (L)', '236LP', 'L Test Wave(1)'),
    ('Test Blast (Quick Blast) (OD)', '236PP', 'OD Quick Blast'),
    ('Test Orb (H, 1 stock)', '214HP', 'Test Orb(Lv1)'),
    ('Test Glide follow-up (L)', '214LP', 'Test Glide(2)'),
    ('Air Test Whirl', '214MK', 'Aerial Test Whirl-kyaku'),
    ('Air Test Whirl (OD)', '214KK', 'OD Aerial Test Whirl-kyaku'),
    ('Test Warp (back)', '214K', 'Test Warp(Backward)'),
    ('Test Warp (forward)', '236K', 'Test Warp(Forward)'),
    ('Test Burst (H, 1 stock) (OD)', '214PP', 'OD Test Burst(Lv1)'),
    ('Test Burst (H, 1 stock)', '214HP', 'Test Burst(Lv2)'),
    ('Stand HK', '5HK', 'Standing Heavy Kick')])
def test_capcoms_row_is_the_one_with_the_moves_name(folder, label, inp, name):
    cc = os.path.join(folder, 'capcom')
    i, _ = CC.match_move('Testchar', dict(label=label, input=inp), cc)
    assert CC.load('Testchar', cc)['moves'][i]['name'] == name


def test_a_way_without_a_row_of_its_own_has_none(folder):
    cc = os.path.join(folder, 'capcom')
    assert CC.match_move('Testchar', dict(label='Test Warp (up)', input='6KKK'), cc) == (None, None)


def test_a_way_capcom_lists_by_button(folder, monkeypatch):
    monkeypatch.setitem(CC.WAY_STRENGTH, ('testchar', 'testslide', 'up'), 'H')
    cc = os.path.join(folder, 'capcom')
    i, _ = CC.match_move('Testchar', dict(label='Test Slide (up)', input=None), cc)
    assert CC.load('Testchar', cc)['moves'][i]['name'] == 'H Test Slide'


def _entry(i, label, inp, v, **su):
    return dict(id=i, label=label, input=inp, kind='special', starts=50, fields=dict(startup=dict(value=v, n=40, agree=1.0, few=False, **su)))


def test_startups_that_are_not_the_moves_are_marked(folder):
    mvs = [_entry(1, 'Test Portal (L)', '214LP', 31, source_kind='projectile spawn'), _entry(2, 'Test Slide (H)', '214HK', 9),
           _entry(3, 'Stand HK', '5HK', 3), _entry(4, 'Air Blast (OD)', '236PP', 6), _entry(5, 'Test Blast (OD)', '236PP', 13)]
    MF.startup_doubts({'Testchar': {'20261217': mvs}}, folder)
    assert {m['id']: (m.get('startup_doubt') or {}).get('why') for m in mvs} == {1: 'object', 2: 'version', 3: 'unexplained', 4: None, 5: None}
    assert mvs[0]['startup_doubt'] == {'why': 'object', 'value': 31, 'n': 40}      # ours only: Capcom's value never ships


def test_a_marked_startup_reads_capcoms(tiny_db, folder):
    con, _ = tiny_db
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S', '20261217')")
    for mv, name, contact in ((615, 'ATK_5HK', {'block|11': 90}), (616, 'ATK_5MK', {'block|7': 90})):
        ob = {'start': {'classic': 100}, 'vote': {'HK' if mv == 615 else 'MK': 100}, 'contact': contact, 'total': {'whiff|30': 100}}
        con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                    ('S', 1, 'Testchar', mv, name, 100, 0, json.dumps(ob)))
    path = os.path.join(folder, 'capcom', 'testchar.json')
    d = json.load(open(path, encoding='utf-8')); d['moves'].append(_row('Standing Medium Kick', '5MK', startup=20))
    json.dump(d, open(path, 'w', encoding='utf-8')); FD.clear_cache()
    ex = MF.build(con, folder=folder)
    by = {m['input']: m for m in ex['characters']['Testchar']['20261217']}
    assert by['5HK']['fields']['startup']['value'] == 12 and 'startup_doubt' not in by['5HK']
    assert 'startup' not in by['5MK']['fields'] and 'startup' in by['5MK']['withheld'] and by['5MK']['startup_doubt']['value'] == 8
    look = lambda mv: FD.lookup('Testchar', mv, 'startup', mf=ex, cc_dir=os.path.join(folder, 'capcom'), frame_dir=folder)
    assert look('5HK') == (12, 'measured') and look('5MK') == (20, 'capcom')
    assert con.execute("SELECT value FROM move_frames WHERE input = '5MK' AND field = 'startup'").fetchone()[0] == 8   # the table keeps it


# 9. and 10., through build

def _build(tiny_db, folder, monkeypatch, contact, cap=12, wiki=None):
    con, _ = tiny_db
    con.execute("INSERT INTO sets (set_key, patch) VALUES ('S', '20261217')")
    ob = {'start': {'classic': 100}, 'vote': {'HK': 100}, 'contact': contact, 'total': {'whiff|30': 100}}
    con.execute('INSERT INTO move_obs (set_key, player_id, char, move_id, name, starts, modern_starts, obs) VALUES (?,?,?,?,?,?,?,?)',
                ('S', 1, 'Testchar', 615, 'ATK_5HK', 100, 0, json.dumps(ob)))
    monkeypatch.setattr(MF, 'REFERENCE_PATCH', '20261217')
    if wiki: monkeypatch.setattr(MF, '_ref', lambda ch, inp, fk, fat: [('wiki', wiki)] if fk == 'startup' else [])
    m = MF.build(con, folder=folder)['characters']['Testchar']['20261217'][0]
    return (m['fields'].get('startup') or {}).get('value'), m['withheld']


def test_build_hands_capcoms_frame_to_the_startup(tiny_db, folder, monkeypatch):
    assert _build(tiny_db, folder, monkeypatch, {'block|11': 3, 'block|15': 297}) == (12, [])


def test_a_value_capcoms_row_confirms_stays(tiny_db, folder, monkeypatch):
    monkeypatch.setattr(MF, 'PUBLISH_AGREE', 0)                  # the gate itself is another test's
    assert _build(tiny_db, folder, monkeypatch, {'block|11': 90}, wiki=25) == (12, [])


def test_a_value_no_table_confirms_is_left_out(tiny_db, folder, monkeypatch):
    monkeypatch.setattr(MF, 'PUBLISH_AGREE', 0)
    assert _build(tiny_db, folder, monkeypatch, {'block|12': 90}, wiki=25) == (None, ['startup'])
