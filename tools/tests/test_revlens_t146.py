"""T-146 (shog, 2026-12-19): the damage lens "Own offense beaten by a reversal" counted any move out of wake-up, lights
included (54 of 81 in one player's sets). It is split by sf6-coach-shog's wake-up classes into 'Own offense beaten by an
invincible reversal' (Drive Reversal; invincible, armor or counter from frame 1 by frame data) and 'Own offense beaten by a
wake-up button' (the rest). shotokan/revlens.py; frame data is the public tools\\frame_data (no player data). Synthetic
players, captures and sets only.

Seams: revlens.lens_for / split_rows / relabel directly; the analyzer through a hand-built capture (two wake-up hits:
a 5LP and a Drive Reversal); ingest_set's call of split_rows is one line, tested through split_rows."""
import json

import pytest

import shared_core_analyze as A
from shotokan import metrics as M
from shotokan import revlens as R

INV, BTN, OLD = R.INVINCIBLE, R.BUTTON, R.OLD


@pytest.mark.parametrize('char, label, lens', [
    ('Ryu', 'Shoryuken (OD)', INV),         # fully invincible from frame 1 (frame data)
    ('Ryu', 'Drive Reversal', INV),         # Drive Reversal: the coach rule's invincible reversal
    ('Ryu', 'SA1 Shinku Hadoken', INV),     # a super by its level
    ('E Honda', 'Sumo Headbutt (OD)', INV), # armor from frame 1 beats a meaty the same way
    ('Ryu', '2LP', BTN),                    # the bug: a light out of wake-up read as a reversal
    ('Ryu', '5LP', BTN),
    ('Ryu', 'Hadoken', BTN),                # a special frame data says is not invincible
    ('Ryu', 'Shoryuken (L)', BTN),          # not invincible from frame 1 in frame data
    ('Ryu', 'Throw', BTN),
    ('Ryu', None, BTN),                     # no label: invincibility unknown is not shown
])
def test_lens_for(char, label, lens):
    assert R.lens_for(char, label) == lens


def test_registry_lenses():
    assert INV in M.LENSES and BTN in M.LENSES and OLD not in M.LENSES
    for L in (INV, BTN):
        assert M.get(f'taken_share: {L}') and M.get(f'taken_dmg: {L}')
    assert f'taken_share: {OLD}' not in M.BY_KEY and f'taken_dmg: {OLD}' not in M.BY_KEY


def test_quick_reads_have_a_fix_for_both():
    import quick_review_reads as Q
    assert INV in Q.LENS_FIX and BTN in Q.LENS_FIX and OLD not in Q.LENS_FIX
    assert Q.LENS_FIX[INV][1] != Q.LENS_FIX[BTN][1]


def test_split_rows_sorts_old_analyzer_output():
    infos = {'G1': dict(p1_name='P1-Test', p1_char='Ryu', p2_name='P2-Test', p2_char='E Honda')}
    hits = [dict(game_id='G1', attacker='P1-Test', starter='2LP', lens=OLD),
            dict(game_id='G1', attacker='P1-Test', starter='Shoryuken (OD)', lens=OLD),
            dict(game_id='G1', attacker='P2-Test', starter='Sumo Headbutt (OD)', lens=OLD),
            dict(game_id='G1', attacker='P2-Test', starter='5MP', lens='Challenging okizeme')]
    assert R.split_rows(hits, infos) == 3
    assert [h['lens'] for h in hits] == [BTN, INV, INV, 'Challenging okizeme']


# ---------------------------------------------------------------- the analyzer on a hand-built capture

SIDE = dict(act_st_name='FOOTWORK', action_frame=0, action_id=1, blockstun=0, burnout=False, drive=60000, hitstun=0,
            hp=10000, hp_recoverable_cap=10000, posX=0.0, posY=0.0, super=0)
NAMES = {'p1': {'0001': 'BAS_STD_Loop', '0050': 'BAS_TECH_GETUP', '0110': 'ATK_5LP', '0120': 'ATK_CTA_4', '0400': 'BAS_DMG_STD'},
         'p2': {'0001': 'BAS_STD_Loop', '0100': 'ATK_5MP', '0400': 'BAS_DMG_STD'}}
# (P1's move id, its startup to the hit, P1 getting up from, P1's move start); P2 presses a meaty 5MP into it
SCENES = ((110, 4, 10, 30), (120, 6, 90, 110))
DAMAGE = 500


def _capture():
    frames, hp2 = [], 10000
    hits_at = {start + su: (aid, su) for aid, su, _, start in SCENES}
    for i in range(1, 171):
        p1, p2 = dict(SIDE, posX=-0.6), dict(SIDE, posX=0.6)
        for aid, su, up, start in SCENES:
            hit = start + su
            if up <= i < start: p1.update(act_st_name='GETUP', action_id=50, action_frame=i - up)
            if start <= i <= hit: p1.update(act_st_name='ATCK', action_id=aid, action_frame=i - start)
            if hit - 6 <= i < hit: p2.update(act_st_name='ATCK', action_id=100, action_frame=i - (hit - 6))   # the meaty
            if hit <= i <= hit + 18: p2.update(act_st_name='DAMAGE', action_id=400, action_frame=i - hit, hitstun=hit + 18 - i)
            if i == hit: hp2 -= DAMAGE
        p2.update(hp=hp2, hp_recoverable_cap=hp2)
        frames.append(dict(fight_st=4, i=i, p1=p1, p2=p2, round=0, round_timer=99 - i // 60, stage_timer=i))
    hits = [dict(attacker='p1', attacker_action_frame=su, attacker_action_id=aid, attacker_combo_count=1, attacker_combo_damage=DAMAGE,
                 frame=hit, round=0, stage_timer=hit, victim='p2', victim_action_id=100, victim_counter=dict(dm=True, fw=False, trg=2),
                 victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=18),
                 victim_hit=dict(ComboAdd=1, DmgKind=0, DmgType=3, DmgValue=DAMAGE, HitStun=18),
                 victim_hp=10000 - DAMAGE * (n + 1), victim_posY=0.0)
            for n, (hit, (aid, su)) in enumerate(sorted(hits_at.items()))]
    info = dict(battle_type=0, note='synthetic test capture (T-146)', p1_cfn_id=None, p1_char='Ryu', p1_char_id=1, p1_control=0,
                p1_lp=None, p1_mr=None, p1_name='P1-Test', p2_cfn_id=None, p2_char='Ken', p2_char_id=2, p2_control=0, p2_lp=None,
                p2_mr=None, p2_name='P2-Test', player_fields=[], replay_id='TESTREV01',
                round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=frames, hits=hits, info=info, move_names=NAMES, projectiles=[], stats=[])


@pytest.fixture(scope='module')
def rows(tmp_path_factory):
    p = tmp_path_factory.mktemp('t146') / 'TESTREV01.json'
    p.write_text(json.dumps(_capture()), encoding='utf-8')
    r = A.analyze(str(p), 1, 'P1-Test')
    return {x['starter']: x for x in r['rows']}


def test_wake_up_light_is_a_button(rows):
    r = rows['5LP']
    assert r['hit_kind'] == 'reversal'     # still a move out of wake-up
    assert r['lens'] == BTN                # was 'Own offense beaten by a reversal'


def test_wake_up_drive_reversal_is_invincible(rows):
    r = rows['Drive Reversal']
    assert r['hit_kind'] == 'reversal' and r['lens'] == INV


def test_analyzer_lenses_are_registry_lenses(rows):
    assert {x['lens'] for x in rows.values()} <= set(M.LENSES)


# ---------------------------------------------------------------- the stored rows (migration 0028)

def _seed(con):
    con.execute("INSERT INTO sets (set_key) VALUES ('T146SET')")
    hs = [('T146SET', 'G1', 1, 2, 'Ryu', '2LP', 300, OLD), ('T146SET', 'G1', 1, 2, 'Ryu', 'Shoryuken (OD)', 1200, OLD),
          ('T146SET', 'G1', 1, 2, 'Ryu', '5MP', 500, 'Counter-hit at mid range'),
          ('T146SET', 'G2', 1, 2, 'Ryu', '5LP', 200, OLD)]
    con.executemany('INSERT INTO hits (set_key, replay_id, attacker_id, victim_id, attacker_char, starter, damage, lens) '
                    'VALUES (?, ?, ?, ?, ?, ?, ?, ?)', hs)
    ss = [('T146SET', 2, 'taken_share: ' + OLD, round(1700 / 2200, 4)), ('T146SET', 2, 'taken_dmg: ' + OLD, 1700),
          ('T146SET', 2, 'taken_share: Counter-hit at mid range', round(500 / 2200, 4)), ('T146SET', 2, 'damage_taken', 2200)]
    con.executemany('INSERT INTO set_stats VALUES (?, ?, ?, ?)', ss)
    gs = [('T146SET', 'G1', 2, 'Ken', 'taken_share: ' + OLD, round(1500 / 2000, 4)), ('T146SET', 'G1', 2, 'Ken', 'taken_dmg: ' + OLD, 1500),
          ('T146SET', 'G2', 2, 'Ken', 'taken_share: ' + OLD, 1.0), ('T146SET', 'G2', 2, 'Ken', 'taken_dmg: ' + OLD, 200)]
    con.executemany('INSERT INTO game_stats VALUES (?, ?, ?, ?, ?, ?)', gs)


def test_relabel_stored_rows(tiny_db):
    con, _ = tiny_db
    _seed(con)
    n = R.relabel(con)
    assert n[INV] == 1 and n[BTN] == 2
    lens = dict(con.execute('SELECT starter, lens FROM hits'))
    assert lens == {'2LP': BTN, 'Shoryuken (OD)': INV, '5MP': 'Counter-hit at mid range', '5LP': BTN}
    st = dict(con.execute("SELECT metric, value FROM set_stats WHERE set_key = 'T146SET' AND player_id = 2"))
    assert 'taken_share: ' + OLD not in st and 'taken_dmg: ' + OLD not in st
    assert st['taken_dmg: ' + INV] == 1200 and st['taken_dmg: ' + BTN] == 500
    assert st['taken_share: ' + INV] == round(1200 / 2200, 4) and st['taken_share: ' + BTN] == round(500 / 2200, 4)
    assert st['taken_share: Counter-hit at mid range'] == round(500 / 2200, 4) and st['damage_taken'] == 2200   # untouched
    g1 = dict(con.execute("SELECT metric, value FROM game_stats WHERE replay_id = 'G1' AND player_id = 2"))
    assert g1 == {'taken_share: ' + INV: round(1200 / 2000, 4), 'taken_dmg: ' + INV: 1200,
                  'taken_share: ' + BTN: round(300 / 2000, 4), 'taken_dmg: ' + BTN: 300}
    g2 = dict(con.execute("SELECT metric, value FROM game_stats WHERE replay_id = 'G2' AND player_id = 2"))
    assert g2 == {'taken_share: ' + BTN: 1.0, 'taken_dmg: ' + BTN: 200}   # no invincible hit in G2: no row, as at ingest
    assert {c for (c,) in con.execute("SELECT DISTINCT character FROM game_stats")} == {'Ken'}
    assert R.relabel(con) == {}   # again: nothing left to change


def test_migration_runs_relabel(tiny_db):
    import importlib.util
    from shotokan import store
    con, _ = tiny_db
    _seed(con)
    p = next(path for v, name, path in store.migrations() if name.endswith('reversal_lens_split'))
    spec = importlib.util.spec_from_file_location('m', p); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    assert mod.up(con) == 3
    assert con.execute('SELECT COUNT(*) FROM hits WHERE lens = ?', (OLD,)).fetchone()[0] == 0
