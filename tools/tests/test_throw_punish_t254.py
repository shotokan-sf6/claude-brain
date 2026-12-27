"""Follow-ups to T-254 / T-255 (2026-12-26). Whiff punishes exclude throws (shog, 2026-12-12): a punished throw or throw tech has a
lens of its own, so wp_hits and the "Whiff punished" damage leave it out and the damage stays visible. safejump's press result reads
a tech by how the hold ends, not by the raw hit log (it misses some landed throws). `reanalyze --strict`: every other set is
done, then exit 5, so `code finish` keeps publishing on hold. Synthetic data only."""
import json, os

import pytest

import shared_core_analyze as A
from shotokan import metrics as M
from shotokan import reanalyze as RA
from shotokan import revlens as L
from shotokan import safejump as SJ
from shotokan import sweeps as SW
from shotokan import tickthrow as TT
import test_wakeup_tech_t254 as WT
from test_driveimpact_t162 import DMG
from test_publish_hold_t223 import broken   # noqa: F401 (fixture)

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fixtures', 'drive_lens.json')
THROW, TECH = 'Whiffed throw punished', 'Throw tech punished'


# ---- the lens -------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize('lens,move,want', [
    ('Whiff punished', 'Throw attempt', THROW), ('Whiff punished', 'Throw tech attempt', TECH),
    ('Whiff punished', '5HP', 'Whiff punished'), ('Whiff punished', None, 'Whiff punished'),
    ('Whiff punished', 'Oicho Throw (whiff)', 'Whiff punished'),        # a command grab stays, as in whiff_windows
    ('Challenging okizeme', 'Throw tech attempt', 'Challenging okizeme'), (None, 'Throw attempt', None)])
def test_throw_lens(lens, move, want):
    assert L.throw_lens(lens, move) == want


def test_the_analyzer_gives_a_punished_throw_its_lens(tmp_path):
    d = json.load(open(FIXTURE, encoding='utf-8'))
    d['move_names']['p2']['0200'] = 'NGS'                                # the victim's move: a normal throw
    d['hits'][0]['victim_counter'] = dict(dm=False, fw=True, trg=2)
    for x in d['frames']:
        if x['i'] <= 30 and x['p2']['action_id'] == 200: x['p2']['act_st_name'] = 'ATCK'
    p = tmp_path / 'cap.json'; p.write_text(json.dumps(d), encoding='utf-8')
    r = next(r for r in A.analyze(str(p), 1, 'P1-Test')['rows'] if r['frame'] == 30)
    assert (r['victim_move'], r['hit_kind'], r['lens']) == ('Throw attempt', 'punish counter', THROW)


def test_old_analyzer_output_is_sorted_on_ingest():
    hits = [dict(game_id='G', attacker='A', starter='2MK', lens='Whiff punished', victim_move=m) for m in ('Throw attempt', '5HP')]
    L.split_rows(hits, {})
    assert [h['lens'] for h in hits] == [THROW, 'Whiff punished']


def test_the_lenses_are_metrics():
    assert {THROW, TECH} == set(L.THROW_WHIFF.values()) <= set(M.LENSES)
    for x in (THROW, TECH): assert M.get(f'taken_dmg: {x}') and M.get(f'taken_share: {x}')


def test_wp_hits_leaves_throws_out(tiny_db):
    con, _ = tiny_db
    con.execute("INSERT INTO players (player_id, name) VALUES (1, 'A-Test'), (2, 'B-Test')")
    con.execute("INSERT INTO sets (set_key, played_date, focus_player_id, opp_player_id) VALUES ('K', '2026-12-10', 1, 2)")
    con.execute("INSERT INTO games (replay_id, set_key, game_no, p1_player_id, p2_player_id, p1_char, p2_char) VALUES ('K', 'K', 1, 1, 2, 'Ryu', 'Ken')")
    con.execute("INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES ('K', 'K', 1, 'Ryu', 'cf_games', 1)")
    for lens, move in (('Whiff punished', '5HP'), ('Whiff punished', 'Throw attempt'), ('Whiff punished', 'Throw tech attempt'), (THROW, 'Throw attempt'), ('Whiff punished', None)):
        con.execute("INSERT INTO hits (set_key, replay_id, round, attacker_id, victim_id, attacker_char, starter, damage, lens, victim_move) VALUES ('K', 'K', 1, 1, 2, 'Ryu', '2HK', 900, ?, ?)", (lens, move))
    m = SW.compute(con, 'K')[(None, 1)]
    assert (m['wp_hits'], m['wp_sweep']) == (2, 2)                       # 4 before: the old lens on a throw counted


@pytest.mark.parametrize('lens', ['Whiff punished', THROW, TECH])
def test_a_tick_throw_still_finds_its_punish(lens):
    s = dict(replay='R', round=1, ts=50, attacker=1, defender=2, next=None, rows=[dict(move='Throw attempt', result='whiff', damage=0)])
    hits = {('R', 1): [dict(id=7, t=49, a=2, v=1, dmg=1500, kind='punish counter', lens=lens, kd=False)]}
    TT._resolve([s], hits, {})
    assert (s['rows'][0]['value'], s['rows'][0]['outcome']) == (-1500, 'whiff punished')


# ---- safejump: thrown or teched -------------------------------------------------------------------------------------------

def _jump_then_throw(end_state, hold):
    """Ryu jumps over Ken's wake-up, lands on WAKE + 4 and throws; no hit is logged. The hold ends in end_state."""
    W = WT.WAKE; c = WT.capture()
    c.set('p1', W - 30, W - 27, act_st_name='JUMP', action_id=900, action_frame=lambda i: i - W + 30)
    c.set('p1', W - 26, W + 3, act_st_name='JUMP_NORM', action_id=901, posY=1.0, action_frame=lambda i: i - W + 26)
    c.set('p1', W + 8, W + 11, act_st_name='ATCK', action_id=WT.THROW, action_frame=lambda i: i - W - 8)
    c.set('p1', W + 12, W + 12 + hold, act_st_name='CATCH', action_id=WT.THROW, action_frame=lambda i: i - W - 8)
    c.set('p2', W + 12, W + 11 + hold, act_st_name='HOLD', action_id=DMG, action_frame=lambda i: i - W - 12)
    c.set('p2', W + 12 + hold, W + 40 + hold, act_st_name=end_state, action_id=DMG, action_frame=lambda i: i - W - 12 - hold)
    d, char, mn = WT.loaded(c)
    for n in (d['move_names'], mn): n['p1'].update({'0900': 'BAS_JUMP_F_START', '0901': 'BAS_JUMP_F_AIR'})
    rows, _ = SJ.facts_from_capture(None, loaded=(d, char, mn))
    r = [x for x in rows if x['side_def'] == 'p2']
    assert len(r) == 1
    return r[0]['next_result']


@pytest.mark.parametrize('end_state,hold,want', [('DAMAGE', 80, 'throw'), ('UKEMI', 8, 'teched')])   # DAMAGE: read 'teched' before
def test_press_result_reads_how_the_hold_ends(end_state, hold, want):
    assert _jump_then_throw(end_state, hold) == want


# ---- reanalyze --strict ---------------------------------------------------------------------------------------------------

def test_strict_does_every_set_then_exits_5(broken, capfd):   # noqa: F811
    run, out = broken
    with pytest.raises(SystemExit) as e: run(3, strict=True)
    log = capfd.readouterr().out
    st = RA._state(str(out))
    assert e.value.code == RA.EXIT_FAILED == 5 and not st['stopped'] and '3 failed, 0 not run' in log   # not stopped at the first
    with pytest.raises(SystemExit) as e: run(3, strict=True, resume=True)                               # still broken: still no success
    assert e.value.code == 5 and '3 to run' in capfd.readouterr().out


def test_max_errors_0_stops_at_the_first_failure(broken, capfd):   # noqa: F811 (why the run uses --strict)
    run, out = broken
    with pytest.raises(SystemExit) as e: run(4, max_errors=0)
    assert e.value.code == RA.EXIT_STOPPED and '1 failed sets, past the limit of 0' in capfd.readouterr().out


def test_strict_with_no_failure_exits_0(broken):   # noqa: F811
    run, out = broken
    assert run(0, strict=True)['exit_code'] == 0
