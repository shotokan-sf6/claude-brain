"""A tiny hand-built capture (T-89, ADR 0006): no real player, replay or set; two characters, made-up names.

`build()` returns the capture dict (the layout capture_replay.lua writes: info, frames, hits, stats, move_names, projectiles);
`py tools\\tests\\fixtures\\synthetic_capture.py` rewrites drive_lens.json from it. The test reads the JSON and checks it
still equals build(), so the file and this script stay in step.

drive_lens.json: one round, 210 frames, P2-Test (Ken) does four things and P1-Test (Ryu) hits each with 5MP:
  hit 1 @ frame  30  P2 in a Drive Rush      (ATK_CTA_RUSH)  -> lens 'Drive Rush / Impact checked' (T-87)
  hit 2 @ frame  80  P2 in a Drive Impact    (ATK_CTA)       -> lens 'Drive Rush / Impact checked'
  hit 3 @ frame 130  P2 in a Drive Reversal  (ATK_CTA_4)     -> not that lens (T-87: a baited reversal is whiff /
  hit 4 @ frame 180  P2 in a Drive Reversal  (ATK_CTA_4)        unsafe move punished)
On hits 1, 2 and 4 the victim is already in DAMAGE on the hit frame, as in real captures (so the lens reads the move
before the hit: before T-87 only 'Drive Impact' matched there, and 1,933 hits on a Drive Rush read "Counter-hit at mid
range"). On hit 3 the victim still shows ATK_CTA_4 on the hit frame (before T-87 the ATK_CTA prefix flagged it).
"""
import json, os

SIDE_KEYS = dict(act_st_name='FOOTWORK', action_frame=0, action_id=1, blockstun=0, burnout=False, drive=60000, hitstun=0,
                 hp=10000, hp_recoverable_cap=10000, posX=0.0, posY=0.0, super=0)   # the fields the analyzer reads
NAMES = {
    'p1': {'0001': 'BAS_STD_Loop', '0100': 'ATK_5MP'},
    'p2': {'0001': 'BAS_STD_Loop', '0200': 'ATK_CTA_RUSH', '0210': 'ATK_CTA', '0220': 'ATK_CTA_4', '0400': 'BAS_DMG_STD'},
}
N_FRAMES = 210
# (victim move action id, move start frame, hit frame, victim shows the move on the hit frame)
SCENES = ((200, 18, 30, False), (210, 62, 80, False), (220, 112, 130, True), (220, 162, 180, False))
DAMAGE = 600


def build():
    frames = []
    hp2 = 10000
    for i in range(1, N_FRAMES + 1):
        p1 = dict(SIDE_KEYS, posX=-1.0)
        p2 = dict(SIDE_KEYS, posX=1.0)
        for aid, start, hit, move_on_hit in SCENES:
            first_damage = hit + 1 if move_on_hit else hit
            if start <= i < first_damage:   # the victim's move
                p2.update(act_st_name='SPECIAL', action_id=aid, action_frame=i - start)
            if hit - 8 <= i <= hit:   # the attacker's 5MP (startup 8 frames)
                p1.update(act_st_name='ATCK', action_id=100, action_frame=i - (hit - 8))
            if first_damage <= i <= hit + 20:   # hitstun
                p2.update(act_st_name='DAMAGE', action_id=400, action_frame=i - hit, hitstun=hit + 20 - i)
            if i == first_damage:
                hp2 -= DAMAGE
        p2.update(hp=hp2, hp_recoverable_cap=hp2)
        frames.append(dict(fight_st=4, i=i, p1=p1, p2=p2, round=0, round_timer=99 - i // 60, stage_timer=i))
    hits = [dict(attacker='p1', attacker_action_frame=8, attacker_action_id=100, attacker_combo_count=1, attacker_combo_damage=DAMAGE,
                 frame=hit, round=0, stage_timer=hit, victim='p2', victim_action_id=aid,
                 victim_counter=dict(dm=True, fw=False, trg=2),
                 victim_damage_info=dict(actID=-1, dir=0, ext0=0, ext1=0, nageSE=-1, pose=255, time=20),
                 victim_hit=dict(ComboAdd=1, DmgKind=0, DmgType=3, DmgValue=DAMAGE, HitStun=20),
                 victim_hp=10000 - DAMAGE * (n + 1), victim_posY=0.0)
            for n, (aid, _, hit, _) in enumerate(SCENES)]
    info = dict(battle_type=0, note='synthetic test capture (T-89)', p1_cfn_id=None, p1_char='Ryu', p1_char_id=1, p1_control=0,
                p1_lp=None, p1_mr=None, p1_name='P1-Test', p2_cfn_id=None, p2_char='Ken', p2_char_id=2, p2_control=0, p2_lp=None,
                p2_mr=None, p2_name='P2-Test', player_fields=[], replay_id='TESTCAP01',
                round_results=[dict(finish_type=0, round=1, win_player=0)])
    return dict(charge=None, frames=frames, hits=hits, info=info, move_names=NAMES, projectiles=[], stats=[])


PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'drive_lens.json')

if __name__ == '__main__':
    with open(PATH, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(build(), f, separators=(',', ':'))
    print(PATH, os.path.getsize(PATH), 'bytes')
