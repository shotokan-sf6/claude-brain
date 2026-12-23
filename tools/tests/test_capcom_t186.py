"""T-186: Capcom's official frame data as an internal source (shotokan/capcom.py, framedata.lookup, guard.py Capcom first).

Pinned here: the raw scrape's format and its length check, the input notation read from Capcom's input icons, the
Properties column ("High" = mid, "Mid" = overhead), the frame cells, the capcom file never shipping (framedata.ships,
codesync), the lookup order measured > Capcom > wiki, the disagreement list, guard type from Capcom ahead of FAT, and the
guard.show crash (it unpacked two of _moves' three values). Synthetic data only: 'TestChar' is not a real character and
every value is made up. Each test would have failed on the old code (no capcom module, no lookup, FAT-only guard).
"""
import json
import os

import pytest

from shotokan import capcom as CC, codesync as CS, framedata as FD, guard as G

COLS = len(CC.COLUMNS)


def row(name, inp, *vals):
    """A Classic row: name, the input cell, then the 14 value cells (missing ones empty)."""
    vals = list(vals) + [''] * (COLS - 2 - len(vals))
    return '\t'.join([name, 'classic:' + inp] + vals)


def raw_entries(lines, slug='testchar', modern=()):
    body = '\n'.join(list(lines) + (['#MODERN'] + list(modern) if modern else []))
    meta = '\t'.join(['META', slug, f'https://example.invalid/{slug}/frame', '2026-12-22T12:00:00.000Z', 'Vitality 10000',
                      f'classic {sum(1 for l in lines if not l.startswith("#"))}', f'modern {len(modern)}', 'fnv 0',
                      f'len {len(body)}'])
    return [meta] + [body[i:i + 990] for i in range(0, len(body), 990)]


LINES = [
    '#Normal Moves',
    row('Standing Light Punch', '[punch_l]L', '4', '4-6', '7', '4', '-1', 'C', '300', '', '250', '-500', '-2000', '300', 'High', 'Can be rapid canceled'),
    row('Crouching Medium Kick', '[kd] [kplus] [kick_m]M', '8', '8-10', '19', '1', '-6', 'C', '500', '', '', '', '', '', 'Low'),
    row('Jumping Heavy Kick', '(During a jump) [kick_h]H', '10', '10-15', '3 frame(s) after landing', '', '', '', '800', '', '', '', '', '', 'Mid'),
    '#Unique Attacks',
    row('Test Combination', '[kl][kplus][punch_m]M[arrow_3][kick_h]H', '5', '5-7', '20', 'D', '-12', '', '1000', '', '', '', '', '', 'HighMid'),
    row('Test Run', '[kick] [kick]', '', '', '20 total frames', '', '', '', '0', '', '', '', '', '', ''),
    row('Test Run Kick', '(During Test Run)[kick_h]H', '16', '16-18', '18', '1', '-4', '', '800', '', '', '', '', '', 'High'),
    '#Special Moves',
    row('L Test Fireball', '[kd][kdr][kr] [kplus] [punch_l]L', '12', '', '47 total frames', '-2', '-6', 'SA3', '600', '', '', '', '', '', 'High - Projectile / High - Mid-air Projectile'),
    row('OD Test Fireball', '[kd][kdr][kr] [kplus] [punch_l]L[punch_m]M', '11', '11-30 | 11-12, 29-30', '40 total frames', 'D', '+2', 'SA2', '1000', '', '', '', '', '', 'High - Projectile'),
    row('H Test Charge', '[klc][kr] [kplus] Hold [punch_h]H', '15', '15-20', '30', 'D', '-20', '', '1200', '', '', '', '', '', 'High'),
    row('L Test Grab', '(When near opponent)[kcircle] [kplus] [punch_l]L', '5', '5-6', '30', '', '', '', '2000', '', '', '', '', '', 'Throw'),
    row('Test Rekka > Finisher', '[kd][kdr][kr] [kplus] [punch][arrow_3][kd] [kplus] [kick]', '18', '18-20', '20', '1', '-2', '', '700', '', '', '', '', '', 'Low'),
    row('L Test Spin', '[kd][kdl][kl] [kplus] [kick_l]L', '10', '10-12', '20', '1', '-3', '', '700', '', '', '', '', '', 'Low'),
    row('H Test Spin', '[kd][kdl][kl] [kplus] [kick_h]H', '12', '12-14', '22', '1', '-5', '', '900', '', '', '', '', '', ''),
    row('Test Grab Follow', '(During Test Slide)[punch_l]L[kick_l]L', '23', '23-24', '40', '', '', '', '1500', '', '', '', '', '', 'Throw'),
    row('Test Strike', '(During H Test Charge)[kd] [kplus] [kick]', '14', '14-16', '20', '2', '-4', '', '600', '', '', '', '', '', 'Mid'),
    row('Test Teleport', '[kl] [kplus] [punch] [punch][punch] [kor] [kl] [kplus] [kick] [kick][kick]', '', '', '40 total frames', '', '', '', '0'),
    '#Super Arts',
    row('SA1 Test Super', '[kd][kdr][kr][kd][kdr][kr] [kplus] [punch]', '9', '9-12', '60', 'D', '-30', '', '2000', '', '', '', '', '', 'High'),
    '#Throws',
    row('Test Throw', '(When near opponent)[knutral] [kor] [kr] [kplus] [punch_l]L[kick_l]L', '5', '5-7', '23', 'D', '', '', '1200', '', '', '', '', '', 'Throw'),
    row('Test Back Throw', '(When near opponent)[kl] [kplus] [punch_l]L[kick_l]L', '5', '5-7', '23', 'D', '', '', '1200', '', '', '', '', '', 'Throw'),
    '#Common Moves',
    row('Drive Impact: Test', '[punch_h]H[kick_h]H', '26', '26-27', '35', 'D', '-3', '', '800', '', '', '', '', '', 'High'),
    row('Drive Parry', '[punch_m]M[kick_m]M', '1', '[*2] 1-12', '33'),
]


def test_parse_raw_and_length_check():
    raw = CC.parse_raw(raw_entries(LINES, modern=['#Normal Moves', '~\tStanding Light Punch\tmodern:[modern_l]L\t8:240']))
    assert raw['meta']['slug'] == 'testchar' and raw['meta']['vitality'] == 10000
    assert len(raw['rows']) == sum(1 for l in LINES if not l.startswith('#'))
    assert raw['rows'][0]['section'] == 'Normal Moves' and raw['rows'][0]['properties'] == 'High'
    assert raw['modern'][0]['diff'] == {'damage': '240'}
    bad = raw_entries(LINES); bad[1] = bad[1][:-1]                      # a copy that lost one character
    with pytest.raises(ValueError):
        CC.parse_raw(bad)


@pytest.mark.parametrize('name, expect', [
    ('Standing Light Punch', '5LP'), ('Crouching Medium Kick', '2MK'), ('Jumping Heavy Kick', 'j.HK'),
    ('Test Combination', '4MP~4HK'), ('L Test Fireball', '236LP'), ('OD Test Fireball', '236PP'),
    ('H Test Charge', '[4]6[HP]'), ('L Test Grab', '360LP'), ('Test Rekka > Finisher', '236P > 2K'),
    ('Test Teleport', '4PPP'), ('SA1 Test Super', '236236P'), ('Test Throw', 'LPLK'), ('Test Back Throw', '4LPLK'),
    ('Drive Impact: Test', 'HPHK'), ('Drive Parry', 'MPMK'),
])
def test_input_notation(name, expect):
    r = next(r for r in CC.parse_raw(raw_entries(LINES))['rows'] if r['name'] == name)
    assert CC.parse_input(r['input_raw'], r['section'], r['name']) == expect


def test_properties_frames_and_advantage():
    recs = {r['name']: CC.move_record(r) for r in CC.parse_raw(raw_entries(LINES))['rows']}
    assert recs['Standing Light Punch']['guard'] == 'mid'               # Capcom "High" (jodan) blocks either way
    assert recs['Crouching Medium Kick']['guard'] == 'low'
    assert recs['Jumping Heavy Kick']['guard'] == 'overhead' and recs['Jumping Heavy Kick']['jump']   # "Mid" (chudan)
    assert (recs['Test Combination']['guard'], recs['Test Combination']['guard_hits']) == ('mid', 'H*M')
    fb = recs['L Test Fireball']
    assert (fb['guard'], fb['guard_hits'], fb['projectile']) == ('mid', 'H', True)   # the air version isn't a second hit
    assert fb['total'] == 47 and fb['recovery'] is None and fb['strength'] == 'L'
    od = recs['OD Test Fireball']
    assert od['od'] and od['active'] == 20 and od['block_adv'] == 2 and od['hit_adv'] is None and od['hit_kd']
    assert recs['Jumping Heavy Kick']['landing'] == 3
    assert recs['Test Throw']['guard'] == 'throw' and recs['Drive Parry']['guard'] == 'none' and recs['Drive Parry']['active'] == 12
    assert recs['Standing Light Punch']['raw']['misc'] == 'Can be rapid canceled'


# ---------------------------------------------------------------- the capcom file is internal

def test_capcom_files_never_ship(tmp_path, monkeypatch):
    for rel in ('capcom/testchar.json', 'capcom\\testchar.json'):
        assert not FD.ships(rel)
        assert FD.public_text(rel, json.dumps({'character': 'TestChar', 'moves': []})) is None
    assert FD.ships('testchar.json') and FD.ships('README.md')
    src = tmp_path / 'tools'; (src / 'frame_data' / 'capcom').mkdir(parents=True)
    (src / 'frame_data' / 'capcom' / 'testchar.json').write_text('{"moves": []}', encoding='utf-8')
    (src / 'frame_data' / 'README.md').write_text('# fd\n', encoding='utf-8')
    monkeypatch.setattr(CS, 'SRC', str(src))
    monkeypatch.setattr(CS, 'REPOS', [str(tmp_path / 'r1'), str(tmp_path / 'r2')])
    assert not [f for f in CS._files() if 'capcom' in f]
    assert CS.render(os.path.join('frame_data', 'capcom', 'testchar.json')) is None   # named by hand: still refused
    assert CS.sync([os.path.join('frame_data', 'capcom', 'testchar.json')]) == []


# ---------------------------------------------------------------- build, match, lookup order, diff

@pytest.fixture
def world(tmp_path, monkeypatch):
    """frame_data with a wiki file, a move_frames.json (our measured values) and a capcom file built from a raw scrape."""
    fd = tmp_path / 'frame_data'; fd.mkdir()
    (fd / 'testchar.json').write_text(json.dumps({
        'character': 'TestChar', 'aliases': {'Test Fireball': '236?P'},
        'block_adv': {'5LP': -9, '2MK': -9, '236LP': -9, 'j.HK': 9},
        'frames': {'5LP': [9, 9, 9], '2MK': [9, 9, 9]},
        'guard': {'5LP': {'guard': 'mid', 'hits': 'H', 'name': 'Stand LP'}, '2MK': {'guard': 'mid', 'hits': 'H', 'name': 'Crouch MK'},
                  '2HK': {'guard': 'low', 'hits': 'L', 'name': 'Crouch HK'},
                  '236LP': {'guard': 'mid', 'hits': 'H', 'name': 'LP Test Fireball'},
                  '214HK': {'guard': 'mid', 'hits': 'H', 'name': 'HK Test Spin'}}}), encoding='utf-8')
    f = lambda v, few=False, n=50: {'value': v, 'n': n, 'agree': 1.0, 'few': few}
    mf = {'patches': ['20260101'], 'characters': {'TestChar': {'20260101': [
        {'id': 1, 'label': 'Stand LP', 'input': '5LP', 'kind': 'normal', 'starts': 100,
         'fields': {'startup': f(4), 'block_adv': f(-1)}},
        {'id': 2, 'label': 'Crouch MK', 'input': '2MK', 'kind': 'normal', 'starts': 90,
         'fields': {'startup': f(8), 'block_adv': f(-4)}},                         # Capcom says -6: a disagreement
        {'id': 3, 'label': 'Test Fireball (L)', 'input': '236LP', 'kind': 'special', 'starts': 80,
         'fields': {'startup': f(13, few=True, n=2), 'block_adv': f(None, few=True, n=0)}},   # thin: Capcom fills it
        {'id': 4, 'label': 'SA1 Test Super', 'input': '236236P', 'kind': 'super', 'starts': 5, 'fields': {'startup': f(60)}},
        {'id': 5, 'label': 'Mystery', 'input': '5PPPKKK', 'kind': 'special', 'starts': 3, 'fields': {}},
    ]}}}
    mfp = fd / 'move_frames.json'; mfp.write_text(json.dumps(mf), encoding='utf-8')
    rawd = tmp_path / 'raw'; rawd.mkdir()
    (rawd / 'testchar.json').write_text(json.dumps(raw_entries(LINES)), encoding='utf-8')
    monkeypatch.setattr(CC, 'FRAME_DATA', str(fd))
    monkeypatch.setattr(G, 'FRAME_DATA', str(fd))
    G.clear_cache()
    summary = CC.build(str(rawd), patch='20260101')
    yield fd, mf, summary
    G.clear_cache()


def test_build_writes_internal_file(world):
    fd, mf, summary = world
    p = fd / 'capcom' / 'testchar.json'
    cc = json.load(open(p, encoding='utf-8'))
    assert summary['testchar']['moves'] == len(cc['moves']) and cc['patch'] == '20260101' and cc['scrape_date'] == '2026-12-22'
    assert cc['character'] == 'TestChar' and 'never shipped' in cc['source'].lower()
    assert all('raw' in m for m in cc['moves'])
    assert 'modern_only' in cc   # Q5: the Modern section is kept (Modern parsing: test at line 65)


def test_match_report_and_lookup_order(world):
    fd, mf, _ = world
    rep = CC.match_report(mf, str(fd / 'capcom'))['testchar']
    assert rep['ours'] == 5 and rep['ours_matched'] == 4 and rep['unmatched_ours'] == ['Mystery']
    assert rep['how']['input'] >= 3
    look = lambda mv, field: FD.lookup('TestChar', mv, field, mf=mf, cc_dir=str(fd / 'capcom'), frame_dir=str(fd))
    assert look('5LP', 'startup') == (4, 'measured')                   # ours first
    assert look('Test Fireball (L)', 'startup') == (12, 'capcom')      # ours is few samples: Capcom next
    assert look('Test Fireball (L)', 'block_adv') == (-6, 'capcom')
    assert look('j.HK', 'block_adv') == (9, 'wiki')                    # Capcom has no block value for it: the wiki
    assert look('Stand LP', 'active') == (3, 'capcom')                 # not measured: Capcom's 4-6 = 3 frames
    assert look('Mystery', 'startup') == (None, None)


def test_diff_lists_disagreements(world):
    fd, mf, _ = world
    rows = CC.diff(mf, str(fd / 'capcom'))
    assert ('TestChar', 'Crouch MK', '2MK', 'block_adv', -4, -6, 50, '') in rows
    assert not [r for r in rows if r[1] == 'Test Fireball (L)']        # few samples are not compared
    sup = next(r for r in rows if r[1] == 'SA1 Test Super')
    assert sup[4:6] == (60, 9) and sup[7].startswith('super') and rows[-1] == sup   # a convention difference, listed last
    assert 'Crouch MK' in CC.diff_text(rows)


def test_guard_capcom_first_then_fat(world, tiny_db):
    G.clear_cache()
    assert G.lookup('TestChar', '2MK')['source'] == 'capcom' and G.guard_of('TestChar', '2MK') == 'low'   # FAT said mid
    assert G.lookup('TestChar', '2HK')['source'] == 'fat' and G.guard_of('TestChar', '2HK') == 'low'       # not in Capcom
    assert G.guard_of('TestChar', 'Test Fireball (L)') == 'mid'
    assert G.lookup('TestChar', '2MK', ('fat',))['guard'] == 'mid'
    assert ('2MK', 'Crouching Medium Kick', 'low', 'mid') in G.cross_check('TestChar')
    con, _ = tiny_db
    con.execute("INSERT INTO hits (set_key, replay_id, attacker_char, starter, damage) VALUES (NULL, 'r', 'TestChar', '2MK', 500)")
    con.execute("INSERT INTO hits (set_key, replay_id, attacker_char, starter, damage) VALUES (NULL, 'r', 'TestChar', '2HK', 900)")
    res = G.capcom_effect(con)
    assert res['rows'] == 2 and res['changed'] == 1 and res['by_change'][('mid', 'low')] == 1


def test_guard_capcom_unknown_asks_fat(world):
    fd, mf, _ = world
    cc = CC.load('testchar', str(fd / 'capcom'))
    spin = next(m for m in cc['moves'] if m['name'] == 'H Test Spin')
    assert spin['guard'] is None                                       # Properties empty on a move that deals damage
    rows = CC.guard_rows(cc)
    assert rows['214HK']['guard'] is None and '4MP > 4HK' not in rows  # kept as unknown; target combo rows left out
    G.clear_cache()
    e = G.lookup('TestChar', '214HK')
    assert (e['guard'], e['source']) == ('mid', 'fat')                 # FAT answers, not Capcom's L row (low)


def test_guard_run_follow_up_is_the_first_hit(world):
    fd, mf, _ = world
    rows = CC.guard_rows(CC.load('testchar', str(fd / 'capcom')))
    assert rows['KK > 5HK']['guard'] == 'mid'                          # a run doesn't hit: its follow-up row stays
    G.clear_cache()
    assert G.lookup('TestChar', 'KK > 5HK')['guard'] == 'mid'
    assert G.lookup('TestChar', 'Test Run > Unlisted Move') is None   # only the non-hitting run found: not 'none'


def test_guard_show_lists_both_sources(world):
    out = G.show('TestChar')                                           # raised ValueError before T-186 (2 of 3 values)
    assert 'Capcom Properties' in out and 'FAT atkLvl' in out and '2MK' in out


def test_follow_ups_and_plain_inputs(world):
    fd, mf, _ = world
    cc = CC.load('testchar', str(fd / 'capcom'))
    strike = next(m for m in cc['moves'] if m['name'] == 'Test Strike')
    assert strike['input'] == '[4]6P > 2K' and strike['follow_up_of'] == 'H Test Charge'   # the starter's input in front
    # a move done out of a move the table doesn't list keeps its own input, but never claims the plain throw input
    assert CC.find('TestChar', 'LPLK', str(fd / 'capcom'), mf)['name'] == 'Test Throw'
