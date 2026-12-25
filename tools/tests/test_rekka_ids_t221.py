"""Yasmine's rekka on the ids of patch 20261217 (T-221, 2026-12-24): rekka.ids_on. Made-up captures only.

The patch moved Yasmine's stage ids and split some stage 1s in two. Read with the old ids, the M chain 951 > 953 > 954 was a stage 1,
an L-strength stage 3 and a new H chain; 945, the first id of an L, started nothing."""
import shared_core_analyze as A
from shotokan import actionids as ID, movelabels as MV, rekka as RK

NEW, OLD = '20261217', '20261013'
LP, MP, HP = 0x10, 0x20, 0x40


def _chains(monkeypatch, patch, *runs):
    """The chains of a made-up Yasmine who plays each run of ids, 12 frames an id, 40 frames apart."""
    monkeypatch.setattr(ID, 'patch_of_replay', lambda rid: patch)
    n = 60 + sum(12 * len(ids) + 40 for ids, _ in runs)
    side = lambda x: dict(act_st_name='FOOTWORK', action_id=1, drive=60000, input=0, blockstun=0, hitstop=0, hitstun=0, posX=x, hp=10000)
    fr = [dict(fight_st=4, i=k, round=0, round_timer=99, p1=side(-0.8), p2=side(0.8)) for k in range(n)]
    k = 20
    for ids, bit in runs:
        fr[k]['p1']['input'] = bit
        for i in ids:
            for t in range(k, k + 12): fr[t]['p1'].update(act_st_name='SPECIAL', action_id=i)
            k += 12
        k += 40
    names = {'p1': {'0001': 'BAS_STD_Loop'}, 'p2': {'0001': 'BAS_STD_Loop'}}
    d = dict(info=dict(p1_char='Yasmine', p2_char='Ryu', replay_id='TESTRK21'), frames=fr, hits=[], move_names=names)
    return [(c['strength'], c['last_stage'], c['enhanced']) for c in RK.facts_from_capture(None, (d, {'p1': 'Yasmine', 'p2': 'Ryu'}, names))]


def test_new_patch_chains(monkeypatch):
    got = _chains(monkeypatch, NEW, ((945, 946, 947, 948), LP), ((945, 947, 949), LP), ((951, 952, 953, 954), MP), ((951, 953, 954), MP),
                  ((955, 956, 957, 958), HP), ((960, 961, 962, 963), LP | MP), ((928, 929, 930), LP))
    assert got == [('L', 3, 0), ('L', 3, 0), ('M', 3, 0), ('M', 3, 0), ('H', 3, 0), ('OD', 2, 0), ('L', 3, 0)]


def test_new_patch_chains_in_the_install(monkeypatch):
    got = _chains(monkeypatch, NEW, ((966, 967, 968, 969), LP), ((970, 972, 973), MP), ((974, 975, 976), HP), ((978, 979, 980, 981), LP | MP))
    assert got == [('L', 3, 1), ('M', 3, 1), ('H', 3, 1), ('OD', 2, 1)]


def test_the_split_stage_1_is_one_stage(monkeypatch):
    assert _chains(monkeypatch, NEW, ((945, 946), LP), ((951, 952), MP), ((960, 961), LP | MP)) == [('L', 1, 0), ('M', 1, 0), ('OD', 1, 0)]


def test_before_the_patch_nothing_changes(monkeypatch):
    for patch in (OLD, None):
        for char in RK.REKKAS:
            assert RK.ids_on(char, patch) == {i: i for i in RK.REKKAS[char]['stages']}
        assert _chains(monkeypatch, patch, ((946, 947, 948), LP), ((951, 952, 953), MP), ((954, 955, 956, 957), HP), ((959, 960, 961), LP | MP)) == \
               [('L', 3, 0), ('M', 3, 0), ('H', 3, 0), ('OD', 2, 0)]
    assert RK.ids_on('Jamie', NEW) == {i: i for i in RK.REKKAS['Jamie']['stages']}   # Jamie's ids didn't move


def test_the_ids_come_from_the_one_table_of_moved_ids(monkeypatch):
    monkeypatch.setitem(MV.MOVED, 'Yasmine', ('20270101', (1, 'x'), {1928: 928, 1929: 929}))
    monkeypatch.setitem(MV.ADDED, 'Yasmine', {})
    ids = RK.ids_on('Yasmine', '20270101')
    assert ids[1928] == 928 and ids[1929] == 929 and 928 not in ids and ids[930] == 930
    assert RK.ids_on('Yasmine', NEW)[953] == 953
