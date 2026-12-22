"""T-173: guard type per move (shotokan/guard.py): the internal frame_data `guard` key from FAT atkLvl, the label lookup,
hits.starter_guard (ingest step `guard`, backfill) and the gd_* counters behind the low / ground-overhead starter metrics.

Synthetic data only: a hand-built FAT file and frame_data files in a temp folder, a tiny sf6.db. Each test would have failed
on the old code: shotokan.guard, hits.starter_guard, the `guard` step and the metrics did not exist.
"""
import json
import os
import sqlite3

import pytest

from shotokan import framedata, guard as G, metrics as M


def _mv(inp, lvl, name, kind='normal', cmn=None):
    d = dict(numCmd=inp, moveType=kind, atkLvl=lvl, moveName=name)
    if cmn: d['cmnName'] = cmn
    return name, d


FAT = {
    'Ed': [_mv('2LP', 'L', 'Crouch LP'), _mv('2LK', 'H', 'Crouch LK'), _mv('8HK', 'M', 'Jump HK'),
           _mv('LPLK', 'T', 'Face Buster', 'throw', 'Throw'), _mv('MPMK', None, 'Drive Parry', 'drive')],
    'Ryu': [_mv('6MP', 'M', 'Collarbone Breaker'), _mv('8HK', 'M', 'Jump HK'), _mv('623LP', 'H', 'LP Shoryuken', 'special'),
            _mv('623PP', 'H', 'OD Shoryuken', 'special'), _mv('214LK', 'H', 'LK Tatsumaki Senpukyaku', 'special'),
            _mv('214K (air)', 'H', 'Air Tatsumaki Senpukyaku', 'special'), _mv('LPLK', 'T', 'Shoulder Throw', 'throw', 'Throw')],
    'Cammy': [_mv('2MK', 'L', 'Crouch MK'), _mv('8HK', 'M', 'Jump HK'), _mv('LPLK', 'T', 'Rough Landing', 'throw', 'Throw'),
              _mv('623LK', 'H', 'LK Cannon Spike', 'special'), _mv('623KK', 'H', 'OD Cannon Spike', 'special'),
              _mv('214K (air)', 'H', 'Cannon Strike', 'special'),
              _mv('236P > 5', 'L', 'Hooligan Combination > Razor Edge Slicer', 'special'),
              _mv('236P > 2K', 'M', 'Hooligan Combination > Reverse Edge', 'special'),
              _mv('236HP (hold) > 2K', 'M*M', 'HP Hooligan Combination (hold) > Reverse Edge', 'special'),
              _mv('236236K', 'H', 'Spin Drive Smasher', 'super', 'Super Art Level 1')],
    'JP': [_mv('236MK', 'M', 'MK Torbalan', 'special'), _mv('236HK', 'L', 'HK Torbalan', 'special')],
    'Chun-Li': [_mv('4 or 6MP', 'H', 'Swift Thrust'), _mv('7 or 9HK', 'M', 'Jump HK'), _mv('8HK', 'M', 'Neutral Jump HK')],
    'Zangief': [_mv('5LPLK', 'T', 'Bodyslam', 'throw'), _mv('7 or 8 or 9 > 2HP', 'M', 'Flying Body Press'),
                _mv('2MK > 6MP', 'L*M', 'Low Kick Combo')],
}
ALIASES = {'cammy': {'Cannon Spike': '623?K', 'Cannon Strike (dive kick)': 'j.214K'},
           'ryu': {'Shoryuken': '623?P', 'Tatsumaki Senpukyaku': '214?K'}}


@pytest.fixture
def fd(tmp_path, monkeypatch):
    """A temp frame_data folder with the synthetic characters, `guard` built into it from the synthetic FAT file."""
    d = tmp_path / 'frame_data'; d.mkdir()
    for ch in FAT:
        stem = G._slug(ch)
        (d / f'{stem}.json').write_text(json.dumps({'character': ch, 'aliases': ALIASES.get(stem, {}), 'reach': {'5LP': [1, 1, 3]}}), encoding='utf-8')
    fat = tmp_path / 'SF6FrameData.json'
    fat.write_text(json.dumps({ch: {'moves': {'normal': dict(mv)}} for ch, mv in FAT.items()}), encoding='utf-8')
    monkeypatch.setattr(G, 'FRAME_DATA', str(d))
    G.clear_cache()
    summary = G.build(str(fat), frame_dir=str(d), pulled='2026-12-22', file_date='2026-12-16')
    yield d, fat, summary
    G.clear_cache()


def test_codes_first_hit():
    assert [G.guard_of_code(c) for c in ('H', 'L', 'M', 'T', None, '')] == ['mid', 'low', 'overhead', 'throw', 'none', 'none']
    assert G.guard_of_code('L*H') == 'low' and G.guard_of_code('M*H') == 'overhead' and G.guard_of_code('H*M') == 'mid'


def test_lookup_brief_cases(fd):
    assert G.guard_of('Ed', '2LP') == 'low'
    assert G.guard_of('Ed', '2LK') == 'mid'          # a crouching kick that is not a low (the interim rule's exception)
    assert G.guard_of('Ryu', '6MP') == 'overhead'
    assert G.guard_of('Cammy', "Hooligan > Razor's Edge Slicer") == 'low'
    e = G.lookup('Cammy', 'Hooligan > Reverse Edge (H)')
    assert e['guard'] == 'overhead' and e['jump'] is False   # a ground overhead, counted
    for ch in ('Ed', 'Ryu', 'Cammy', 'Zangief'):             # Zangief lists his throw by direction (5LPLK)
        assert G.guard_of(ch, 'Throw') == 'throw', ch
    assert G.guard_of('Ed', 'Drive Parry') == 'none'


def test_jumping_normals_flagged(fd):
    for ch, lab in (('Ryu', 'j.HK'), ('Ed', 'j.HK'), ('Chun-Li', '9HK'), ('Zangief', '82HP')):
        e = G.lookup(ch, lab)
        assert e['guard'] == 'overhead' and e['jump'] is True, (ch, lab)
    e = G.lookup('Cammy', 'Cannon Strike (dive kick) (H)')   # an air special: jump whatever its guard
    assert e['jump'] is True and e['guard'] == 'mid'
    assert G.is_jump('Ryu', '6MP') is False


def test_strength_aliases_and_unknowns(fd):
    assert G.guard_of('JP', 'Torbalan') is None                 # M overhead, H low: no strength, no guess
    assert G.guard_of('JP', 'Torbalan (M)') == 'overhead' and G.guard_of('JP', 'Torbalan (H)') == 'low'
    assert G.lookup('Cammy', 'Cannon Spike (OD)')['input'] == '623KK'   # the alias, OD doubling the button
    e = G.lookup('Ryu', 'Tatsumaki')                           # the ground version, not the air one
    assert e['guard'] == 'mid' and e['jump'] is False
    assert G.guard_of('Chun-Li', '6MP') == 'mid'              # '4 or 6MP'
    assert G.guard_of('Cammy', 'SA1 Spin Drive Smasher') == 'mid'
    assert G.guard_of('Ryu', '3HK') is None                    # a ground normal frame data doesn't list
    assert G.guard_of('Ryu', 'BAS_FORWARD_START') is None
    assert G.guard_of('Nobody', '2LP') is None                 # no frame data file


def test_build_internal_never_public(fd):
    d, fat, summary = fd
    data = json.loads((d / 'ed.json').read_text(encoding='utf-8'))
    assert data['guard']['2LP'] == {'guard': 'low', 'hits': 'L', 'name': 'Crouch LP'}
    assert data['guard']['8HK']['jump'] is True and 'FAT atkLvl' in data['guard_note']
    assert summary['Ed']['by_guard'] == {'low': 1, 'mid': 1, 'overhead': 1, 'throw': 1, 'none': 1}
    assert 'guard' not in framedata.PUBLIC and 'guard_note' not in framedata.PUBLIC
    pub = framedata.public(data)
    assert 'guard' not in pub and 'guard_note' not in pub and 'reach' in pub
    assert 'guard' in framedata.internal_keys(data)


def test_build_dry_writes_nothing(tmp_path):
    d = tmp_path / 'fd'; d.mkdir()
    (d / 'ed.json').write_text('{"character": "Ed"}', encoding='utf-8')
    fat = tmp_path / 'fat.json'
    fat.write_text(json.dumps({'Ed': {'moves': {'normal': dict(FAT['Ed'])}}, 'Nobody': {'moves': {}}}), encoding='utf-8')
    s = G.build(str(fat), dry=True, frame_dir=str(d))
    assert s['Nobody'] == 'no frame_data file' and s['Ed']['moves'] == 5
    assert json.loads((d / 'ed.json').read_text(encoding='utf-8')) == {'character': 'Ed'}


def _seed(con):
    """Two sets: Cammy (player 1) vs Ryu (player 2) with one game each."""
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'P1-Test'), (2, 'P2-Test')")
    con.executemany('INSERT INTO sets (set_key) VALUES (?)', [('S1',), ('S2',)])
    con.executemany('INSERT INTO games (set_key, replay_id, p1_player_id, p2_player_id, p1_char, p2_char) VALUES (?,?,?,?,?,?)',
                    [('S1', 'R1', 1, 2, 'Cammy', 'Ryu'), ('S2', 'R2', 1, 2, 'Cammy', 'Ryu')])
    hits = [('S1', 'R1', 1, 2, 'Cammy', '2MK', 2000), ('S1', 'R1', 1, 2, 'Cammy', "Hooligan > Razor's Edge Slicer", 1500),
            ('S1', 'R1', 1, 2, 'Cammy', 'Hooligan > Reverse Edge', 1800), ('S1', 'R1', 1, 2, 'Cammy', 'j.HK', 2500),
            ('S1', 'R1', 1, 2, 'Cammy', 'XYZ_RAW', 900), ('S1', 'R1', 2, 1, 'Ryu', '6MP', 1200),
            ('S2', 'R2', 1, 2, 'Cammy', '2MK', 1000), ('S2', 'R2', 2, 1, 'Ryu', 'Throw', 1200)]
    con.executemany('INSERT INTO hits (set_key, replay_id, attacker_id, victim_id, attacker_char, starter, damage) VALUES (?,?,?,?,?,?,?)', hits)
    con.commit()


def _stats(con, key, pid):
    return {m: v for m, v in con.execute('SELECT metric, value FROM set_stats WHERE set_key=? AND player_id=? AND metric LIKE ?', (key, pid, 'gd_%'))}


def test_store_step_and_metrics(fd, tiny_db):
    con, _ = tiny_db
    _seed(con)
    m = G.store(con, 'S1')
    g = dict(con.execute("SELECT starter, starter_guard FROM hits WHERE set_key='S1'"))
    assert g == {'2MK': 'low', "Hooligan > Razor's Edge Slicer": 'low', 'Hooligan > Reverse Edge': 'overhead', 'j.HK': 'overhead',
                 'XYZ_RAW': None, '6MP': 'overhead'}
    p1 = _stats(con, 'S1', 1)
    assert p1 == {'gd_low_n': 2, 'gd_low_dmg': 3500, 'gd_oh_n': 1, 'gd_oh_dmg': 1800, 'gd_known': 4}   # j.HK left out of overheads
    assert _stats(con, 'S1', 2)['gd_oh_n'] == 1 and m[1]['gd_low_n'] == 2
    assert con.execute("SELECT value FROM game_stats WHERE replay_id='R1' AND player_id=1 AND metric='gd_low_dmg'").fetchone()[0] == 3500
    assert _stats(con, 'S2', 1) == {}                          # one set only
    tot = M.pooled([dict(p1, rounds=4)])
    assert M.compute('low_start_damage', tot) == pytest.approx(1750)
    assert M.compute('low_starts', tot) == pytest.approx(0.5)
    assert M.compute('overhead_start_damage', tot) == pytest.approx(1800)
    for k in ('low_starts', 'low_start_damage', 'overhead_starts', 'overhead_start_damage'):
        assert k in M.BY_KEY and k not in M.INTERNAL


def test_backfill_coverage_on_a_copy(fd, tiny_db):
    con, path = tiny_db
    _seed(con)
    con.close()
    cov = G.backfill(path, dry=True)                            # a VACUUM INTO copy: the database itself untouched
    assert (cov['hits'], cov['matched'], cov['unmatched']) == (8, 7, 1)
    assert cov['chars']['Cammy']['top'] == [('XYZ_RAW', 1)] and cov['by_guard']['throw'] == 1
    ro = sqlite3.connect(path)
    assert ro.execute('SELECT COUNT(*) FROM hits WHERE starter_guard IS NOT NULL').fetchone()[0] == 0
    assert ro.execute("SELECT COUNT(*) FROM set_stats WHERE metric LIKE 'gd_%'").fetchone()[0] == 0
    ro.close()
    c2 = sqlite3.connect(path)                                  # fill_all on the database (what the migration and backfill run)
    cov2 = G.fill_all(c2); c2.commit()
    assert cov2['matched'] == 7
    assert _stats(c2, 'S2', 1) == {'gd_low_n': 1, 'gd_low_dmg': 1000, 'gd_oh_n': 0, 'gd_oh_dmg': 0, 'gd_known': 1}
    assert 'XYZ_RAW 1' in G.coverage_text(cov2)
    c2.close()


def test_ingest_step_and_schema(tiny_db):
    from shotokan.review import ingest
    names = [s[0] for s in ingest.STEPS]
    assert 'guard' in names and names.index('guard') < names.index('commit') and ingest.STEPS[names.index('guard')][2] is False
    con, _ = tiny_db
    assert 'starter_guard' in [r[1] for r in con.execute('PRAGMA table_info(hits)')]


def test_guard_of_code_wiki_lh_is_mid():
    # 'LH' without a separator is the wiki's mid code FAT left untranslated (Lily), not low then mid
    assert G.guard_of_code('LH') == 'mid'
    assert G.guard_of_code('L*H') == 'low'
    assert G.guard_of_code('M*H') == 'overhead'
    assert G.guard_of_code(None) == 'none'
