"""Turn capture_replay.lua files into review datasets (schema: full-review-report's review-datasets.md) plus a report.

usage: shared_core_analyze.py OUTDIR FOCUS_NAME SET_FORMAT capture1.json [capture2.json ...]
  OUTDIR      : where sets/games/hits/events/timings json + report.md go
  FOCUS_NAME  : the player in focus (P1 on the dashboard): their in-game name, as in shotokan.json
  SET_FORMAT  : FT2 / FT3 / FT5 (all captures are treated as one set, in the order given)
"""
import json, os, re, sys, collections as C
import mai_stocks   # Mai flame stocks (Homura) from action IDs, 2026-12-01
import denjin_charge   # Ryu's Denjin Charge from action IDs (T-242, 2026-12-26)
import kimberly_stocks   # Kimberly's spray cans from action IDs, names and can hits (T-136, 2026-12-18)
import shared_core_antiair   # jump-ins, and the neutral-skip moves (2026-12-01)
from shotokan import movelabels as MV   # names by the game's move ids, and the names shown for them (T-219)
from shotokan import comboroutes as CR   # a route step's repeats, Ed's Kill Rush in a combo (T-265, T-267)

BASE_DAMAGE = {}   # base damage by character and move, from base_damage.json (SuperCombo wiki); used to spot counter hits (first hit x1.15+)
# Full roster from the SuperCombo wiki (base_damage.json, next to this script).
def _norm(c):
    return re.sub(r'[^a-z0-9]', '', (c or '').lower())
_CHAR_ALIAS = {'char33': 'yasmine'}  # capture labels for characters missing from the game's enum export
try:
    _bd = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'base_damage.json'), encoding='utf-8'))
    for _k, _v in _bd.items():
        if not _k.startswith('_'):
            BASE_DAMAGE[_k] = _v
except FileNotFoundError:   # without it no hit can be marked a counter hit (2026-12-04: the hand-entered fallback table was removed)
    print('WARNING: base_damage.json not found next to shared_core_analyze.py; counter hits will not be detected', file=sys.stderr)
_BD_NORM = {_norm(k): v for k, v in BASE_DAMAGE.items()}


GRAB_SUPER = re.compile(r'Bolshoi|Shun Goku|command grab', re.I)   # supers that are grabs


def is_grab_hold(vst, label):
    """Command grabs (2026-12-01): the victim is held (HOLD), not hit (DAMAGE), when the damage lands. Screw Piledriver,
    Siberian Express, Power Bomb, Entrapment, Fatal Leg Twister, Oicho Throw... were filed as clean hits before. Counter-throws
    stay as they were, and so do cinematic strike supers that hold the victim (e.g. Juri's SA3); grab supers count. Marisa's
    Enfold (Scutum~LPLK) counts since T-219 (shog 2026-12-24): it was 'Scutum (counter-throw)', but it's a command grab with
    an input of its own."""
    if vst != 'HOLD' or not label or 'counter' in label.lower(): return False
    is_super = label.startswith(('SA', 'Super', 'Critical Art', 'CAA', 'CA '))
    return not is_super or bool(GRAB_SUPER.search(label))


def base_damage(char, label):
    c = _norm(char)
    return _BD_NORM.get(_CHAR_ALIAS.get(c, c), {}).get(re.sub(r' \(neutral\)$', '', label or ''))   # a neutral jump's button: the wiki's one j. row (T-219)
JUMP_STATES = {'JUMP', 'JUMP_NORM', 'SJUMP', 'SJUMP_NORM', 'WJUMP', 'WSJUMP', 'TJUMP', 'FALL', 'JDEF'}
MOVE_STATES = {'FOOTWORK', 'WALK', 'DASH', 'KDASH', 'DUCK_WALK', 'STAND', 'SIT', 'SITD', 'STAND_TURN', 'SIT_TURN'}
# damage lens for a hit on a player who was moving or standing in neutral, by their movement just before it (2026-12-04, shog):
# 'Walked in' only when walking or dashing forward; throws get their own lenses (a walk-forward throw is likely a mistimed shimmy or walk-up)
WALK_LENS = {'strike': {'forward': 'Walked in', 'back': 'Hit walking back', 'still': 'Hit standing still'},
             'throw': {'forward': 'Thrown walking forward', 'back': 'Thrown walking back', 'still': 'Thrown standing still'}}
ATTACK_STATES = {'ATCK', 'SPECIAL', 'SUPER', 'CATCH', 'ATCK_LAND'}
# block punish range (distance in capture units between the players when the defender leaves blockstun): calibrated
# on 2026-11-24 ranked sets, where point-blank DP / Tiger Uppercut / Flash Kick blocks were 0.9-1.6 apart and spaced
# -5/-6 pokes 1.8-3.8 apart. Tune as character reach data comes in.
PUNISH_CLOSE, PUNISH_MID = 1.6, 2.6
REACH_FRAMES = 90   # punish windows: frames of reach_dist kept (a -90 window is a whiffed super's; 2026-12-16)


def sq(d):
    """A capture distance as training-room squares (shog, 2026-12-05: 1.5 units = 0.75 squares, so 2 units a square)."""
    return '?' if d is None else f'{d / 2:.2f} sq'
_FD = {}


def frame_data(char):
    """tools/frame_data/<char>.json: the wiki's frame values by input, our own fields and the analyzer-label aliases ({}
    when none). Frame values are read through shotokan.framedata.lookup (measured > Capcom > this file's wiki values, T-188)."""
    c = _norm(char)
    if c not in _FD:
        p = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data', c + '.json')
        try: _FD[c] = json.load(open(p, encoding='utf-8'))
        except (OSError, ValueError): _FD[c] = {}
    return _FD[c]


# Held moves whose timing depends on how long the button was held, so no single table value fits a press (T-196): Ed's 5[HP]
# hits 39 to 69 frames after the press and is -2 (Lv1) or +4 (Lv2) on block. The analyzer times and judges them without a
# table value (startup and block advantage None; the measured advantage stays); framedata.lookup still lists Capcom's.
HOLD_VARIES = {('Ed', '5[HP]')}


def block_adv(char, label):
    """Block advantage for an analyzer move label, or None: our measured value (frame_data/move_frames.json), else
    Capcom's (Classic rows), else the wiki's (T-188, 2026-12-23: framedata.lookup, the order set in T-186 Q3). The
    wiki's normals match the input directly (5MK, 2HP); specials go through the character's aliases ("Shoryuken":
    "623?P", so "Shoryuken (OD)" -> 623PP). Internal (T-118): the value goes only into internal columns (wiki_adv) and
    the check_note words, which the web repo's publish scrubs; the punish verdicts built on it ship."""
    if not label or (char, label) in HOLD_VARIES: return None
    from shotokan import framedata as FD
    return FD.lookup(char, label, 'block_adv', fd=frame_data(char))[0]


def mname(names, side, aid):
    return names.get(side, {}).get('%04d' % aid, '_%d' % aid) if aid is not None else ''


SPECIALS = [('SPIRALARROW', 'Spiral Arrow'), ('CANNONSPIKE', 'Cannon Spike'), ('CANNONSTRIKE', 'Cannon Strike (dive kick)'),
            ('QUICKSPIN', 'Quick Spin Knuckle'), ('HOOLIGAN', 'Hooligan Combination'), ('ROLLING_8', 'Vertical Ball'),
            ('ROLLING_B', 'Blanka Ball'), ('ROLLING_F', 'Blanka Ball'), ('ROLLING', 'Blanka Ball'), ('THUNDER', 'Electric Thunder'),
            ('SURPRISE', 'Surprise Forward'), ('ACSELSPINKNUCKLE', 'Quick Spin Knuckle'), ('HADOSHO', 'Rising Uppercut'), ('SYORYU', 'Rising Uppercut'),
            ('RisingUpper', 'Rising Uppercut'), ('HADO', 'Sand Blast'), ('SandBlast', 'Sand Blast'), ('FlashKnuckle_Air', 'Air Flash Knuckle'),
            ('FLASHKNUCKLE', 'Flash Knuckle'), ('Avenger', 'Avenger'), ('SOKUTOU', 'Avenger kick'), ('SHOUT', 'Shout of Earth')]


# character-specific names win over the shared list (Ryu and Luke both use HADO / SYORYU / SOKUTOU)
CHAR_SPECIALS = {
    # Juri: Fuhajin stores a kick stock (214K); Fuha is the stocked 236K release; Shiku-sen is the air dive kick; Tensenrin the 623P DP
    'Juri': [('FUHAJIN', 'Fuhajin (stock)'), ('FUHA_S', 'Fuha (stock release)'), ('FUHA', 'Fuha (stock release)'), ('SHIKKUSEN', 'Shiku-sen (dive kick)'), ('TENSENRIN', 'Tensenrin')],
    # Blanka (names checked against SuperCombo's special list; AERIAL taken to be the 63214K hop, +1 to +3 on block)
    # 2026-12-09: BST_ROLLING is the real Backstep Rolling (63214K hop-back roll). The three rolls share the names of their later parts
    # (ROLLING_F_Loop, ROLLING_B_Loop, ROLLING_GUARD, ROLLING_END, ROLLING_LAND), so those names say nothing about the roll: the move id
    # does, and movelabels.IDS names every part by it (T-274, 2026-12-27: before, the landing of a blocked Vertical Rolling read as
    # Blanka Ball and the bounce of a Blanka Ball as Vertical Rolling). roll_origin below still names a hit from the roll's _START,
    # because a capture hit keeps the game's own id and so has no OD. ROLLING_B is left for the rolls inside SA2 Lightning Beast
    'Blanka': [('BST_ROLLING', 'Backstep Rolling'), ('ROLLING_8', 'Vertical Rolling'), ('ROLLING_B', 'Vertical Rolling'), ('ROLLING', 'Blanka Ball'), ('THUNDER', 'Electric Thunder'),
               ('AERIAL', 'Rainbow Rolling (63214K)'), ('WILDHUNT', 'Wild Hunt (command grab)'), ('BOMB', 'Blanka-chan Bomb'), ('SURPRISE', 'Surprise Forward/Back')],
    'Ryu': [('HADOSHO', 'Hashogeki'), ('HADO', 'Hadoken'), ('SYORYU', 'Shoryuken'), ('TATSUMAKI_AIR', 'Air Tatsumaki'),
            ('TATSUMAKI', 'Tatsumaki'), ('SOKUTOU', 'High Blade Kick'), ('KIAITAME', 'Denjin Charge')],
    # Luke (2026-11-24, from his move export): the Flash Knuckle family sits together between Sand Blast and Air Flash Knuckle:
    # HADOSHO = L, MOROTE_M / MOROTE_H = M / H, FLASHKNUCKLE_EX = OD (read from the export's order, not a confirmed name).
    # SOKUTOU_L starts Avenger; AvengerImpalar / AvengerNoChaser are its K / P follow-ups.
    'Luke': [('HADOSHO', 'Flash Knuckle (L)'), ('MOROTE', 'Flash Knuckle'), ('SYORYU', 'Rising Uppercut'), ('RisingUpper', 'Rising Uppercut'),
             ('HADO', 'Sand Blast'), ('SandBlast', 'Sand Blast'), ('FlashKnuckle_Air', 'Air Flash Knuckle'), ('FLASHKNUCKLE', 'Flash Knuckle'),
             ('AvengerImpalar', 'Avenger > Impaler'), ('AvengerNoChaser', 'Avenger > No Chaser'), ('Avenger', 'Avenger'), ('SOKUTOU', 'Avenger')],
}
SUBMOVES = {'funkeyslycer': 'Funky Slicer', 'wanningmoon': 'Waning Moon', 'juglinstep': 'Juggling Step', 'juglinsway': 'Juggling Sway'}
CHAR_SPECIALS.update({
    # Mai's specials carry numpad names (236P_Normal_Start, 623K_OD_Start)
    'Mai': [('623K', 'Ryuuenjin (DP)'), ('236K', 'Hissatsu Shinobi Bachi'), ('214P', 'Ryuuenbu'), ('236P', 'Kachousen (fireball)')],
    'Guile': [('SONICBOOM', 'Sonic Boom'), ('SOMERSAULT', 'Flash Kick'), ('Sonicblade', 'Sonic Blade'), ('SONICBLADE', 'Sonic Blade')],
    # A.K.I.: internal Japanese names; Jatoben = Serpent Lash and ShienHou = Nightshade Pulse are solid, the Akidako / Jakeiko labels less so
    # A.K.I. (2026-11-26, checked against SuperCombo inputs from the captures): Akidako is 2PP Sinister Slide (not Snake Step),
    # Jakeiko is 236K Snake Step (not Cruel Fate), Kyosyutotu is 214K Cruel Fate; ShienSen / ShihouSan are 214MP / 214HP.
    'AKI': [('Jatoben', 'Serpent Lash'), ('ShienHou', 'Nightshade Pulse'), ('ShienTui', 'Nightshade Chaser'), ('ShienSen', 'Orchid Spring'),
            ('ShihouSan', 'Toxic Wreath'), ('Akidako_Ganzigarame_Miss', 'Entrapment (whiff)'), ('Akidako_Ganzigarame', 'Entrapment (Sinister Slide grab)'),
            ('Akidako_Jarenko', 'Heel Strike (Sinister Slide)'), ('Akidako_Modokuga', 'Venomous Fang (Sinister Slide)'),
            ('Akidako_END', 'Sinister Slide exit'), ('Akidako', 'Sinister Slide'), ('Jakeiko', 'Snake Step'), ('Kyosyutotu', 'Cruel Fate')],
    # Ken (2026-11-24, from his move export and capture sequences): SPA_JINRAI_1 is the first kick; SPA_JINRAI_L/M/H are the
    # follow-ups (M hit crouch-blockers, so it's the overhead Gorai Axe Kick; L hit standing blockers, the low Kazekama Shin Kick);
    # the _EX follow-ups (after OD Jinrai) are Kasai Thrust Kick. SYORYU_START_FUNJIN is both the OD Shoryuken and the one from Quick Dash
    # (two action ids, one name), so it stays 'Shoryuken' and the Drive-drain check adds (OD).
    'Ken': [('SYORYU', 'Shoryuken'), ('HADO', 'Hadoken'),
            ('JINRAI_1', 'Jinrai Kick'), ('JINRAI_L_EX', 'Kasai Thrust Kick'), ('jinrai_M_EX', 'Kasai Thrust Kick'), ('JINRAI_M_EX', 'Kasai Thrust Kick'),
            ('JINRAI_H_EX', 'Kasai Thrust Kick'), ('JINRAI_L', 'Kazekama Shin Kick'), ('JINRAI_M', 'Gorai Axe Kick'), ('JINRAI_H', 'Senka Snap Kick'),
            ('JINRAI', 'Jinrai Kick'), ('RYUBI', 'Dragonlash Kick'), ('TATSUMAKI_AIR', 'Air Tatsumaki'), ('TATSUMAKI', 'Tatsumaki')],
    # Cammy (2026-11-24, from her move export): FC_* is Hooligan Combination; its follow-ups are Razor's Edge Slicer (no input),
    # Fatal Leg Twister (the throw), Reverse Edge (down + K) and Silent Step (P); Hooligan Cannon Strike already reads as Cannon Strike.
    'Cammy': [('FC_THROW', "Hooligan > Fatal Leg Twister"), ('RAZEREDGE', "Hooligan > Razor's Edge Slicer"), ('REVEDGE', 'Hooligan > Reverse Edge'),
              ('S_STEP', 'Hooligan > Silent Step'), ('FC', 'Hooligan Combination')],
    # M. Bison (2026-11-24): Double Knee Press is the Scissor Kicks; HEADPRESS_* without a button is the Shadow Rise jump, whose
    # follow-ups are Head Press (K, then Somersault Skull Diver with P) and Devil Reverse (P); Backfist Combo plants the Psycho Mine.
    'M Bison': [('DOUBLE_KNEEPRESS_MH', 'Scissor Kicks (M/H)'), ('DOUBLE_KNEEPRESS', 'Scissor Kicks'), ('SOMERSAULT_SKULL_DRIVER', 'Somersault Skull Diver'),
                ('HEADPRESS_P', 'Devil Reverse'), ('HEADPRESS_ODA_K', 'Head Press (OD)'), ('HEADPRESS_ODD_K', 'Head Press (OD)'), ('HEADPRESS_K', 'Head Press'),
                ('HEADPRESS', 'Shadow Rise'), ('BACKFIST_COMBO', 'Backfist Combo'), ('PSYCHO_CRUSHER', 'Psycho Crusher Attack'),
                ('VEGA_WARP', 'Bison Warp'), ('PSYCHO_FIELD', 'Psycho Field')],
    'Dee Jay': [('1_Airslasher', 'Air Slasher'), ('1_AirSlasher', 'Air Slasher'), ('2_JackKnife', 'Jackknife Maximum'),
                ('3_H_DowbleRollingSobat', 'Double Rolling Sobat'), ('3_M_RollingSobat', 'Double Rolling Sobat'),
                ('3_L_FakeRollingstep', 'Double Rolling Sobat (feint)'), ('3_EX_DowbleRollingSobat', 'Double Rolling Sobat'),
                ('5_EX_Joschool', 'Jus Cool (OD)'), ('5_Joschool', 'Jus Cool'), ('4_H_Macinegunapper', 'Machine Gun Upper (H)'), ('4_Macinegunapper', 'Machine Gun Upper'), ('4_MachineGun', 'Machine Gun Upper')],
    # Terry (T-135, shog 2026-12-18; checked against frame_data\terry.json and the captures' motion + button votes):
    # SP5 = Power Charge (236K: SPA_SP5_L is LK / MK, SPA_SP5_H HK / OD KK), SP4_EX = Quick Burn (214LP, OD 214LP+MP; its _EX
    # is not OD, see NAME_EX_NOT_OD: the Drive drain decides), SP3 = Burning Knuckle (214MP / HP, OD MP+HP). Before T-135
    # SP5 read Quick Burn / Burning Knuckle, SP3 Power Charge and SP4_EX 'Power Charge (OD)' (every LP Quick Burn read OD).
    # T-140 (shog 2026-12-18): the game calls 214LP Quick Burn, but it reads as Burning Knuckle with Quick Burn in brackets:
    # 'Burning Knuckle (Quick Burn) (L)' / '(OD)'. The strength stays last, where pretty(), the strength pass, block_adv,
    # invuln.lookup, moveframes and character_combos read it; the brackets keep it apart from 214MP / HP (SP3).
    'Terry': [('SP0_H', 'Round Wave'), ('SP0_L_M', 'Power Wave'), ('SP0_EX', 'Power Wave (OD)'), ('SP0', 'Power Wave'),
              ('SP5', 'Power Charge'), ('SP4_EX', 'Burning Knuckle (Quick Burn)'), ('SP3', 'Burning Knuckle'), ('SP2_M', 'Crack Shoot'), ('SP2', 'Crack Shoot'),
              ('ATK_SPA_SP1_L', 'Rising Tackle (L)'), ('ATK_SPA_SP1_M_H_EX', 'Rising Tackle'), ('ATK_SPA_SP1_END', 'Rising Tackle'),
              ('ATK_SPA_SP2_M', 'Crack Shoot'),
              ('ATK_SPA_SP1', 'Rising Tackle'), ('ATK_SPA_SP2', 'Crack Shoot')],   # the OD / strength passes' names (ATK_SPA_SP1_START_OD, ATK_SPA_SP1_M_START, ATK_SPA_SP2_OD; T-112 Y4)
})
CHAR_SPECIALS.update({
    # Arjun (Oct 2026): numpad names. 236P / 22K / 236K / Throw_Grab / supers are solid; 03 = Divine Pillar and 623P = Cruel Shoulder
    # (SP_Attack = Justice Beyond, the pillar strike) are inferred from move behaviour, not confirmed
    'Arjun': [('236P_6P', 'Arm of Justice follow-up'), ('236P', 'Arm of Justice'), ('236K_LP', 'Breathing Shockwave (forward)'),
              ('236K_MP', 'Breathing Shockwave (diagonal)'), ('236K_HP', 'Breathing Shockwave (up)'), ('236K', 'Breathing Ring'),
              ('22K_Parry', 'Indomitable Defense counter'), ('22K_Attack', 'Moral Breakdown'), ('22K', 'Indomitable Defense (stance)'),
              ('623P_SP_Attack', 'Justice Beyond (pillar strike)'), ('623P_GUARD', 'Cruel Shoulder'), ('623P', 'Cruel Shoulder'),
              ('03', 'Divine Pillar'), ('Throw_Grab_OD', 'Ghastly Interrogation (OD)'), ('Throw_Grab', 'Ghastly Interrogation'),
              ('Throw_START', 'Ghastly Interrogation')],
})
CHAR_SPECIALS.update({
    # Akuma (2026-11-25, internal names checked against SuperCombo's move list): SYORYU = Gou Shoryuken (623P), GOHADO = Gou Hadoken
    # (236P, Full / Half are likely its charge levels), ZANKU = Zanku Hadoken (j.236P), SHAKKA = Adamant Flame (214P, Ex = OD),
    # HYAKKI = Demon Raid (236K) with GOSHO = Demon Guillotine (P), GOZIN = Demon Blade Kick (K), CANCEL = Demon Swoop (2, likely),
    # GORASEN = OD Demon Gou Rasen; ASURA = Ashura Senku teleport, ASURA_NG* = Oboro Throw (its LPLK follow-up);
    # MISOGI (SPA_MISOGI_AIR / _LAND): a follow-up after Gou Shoryuken (OD or not), no super spent in any of 240 uses
    # (2026-12-16; was labelled 'Misogi (level 2 super)', which made the combo library ask 2 super bars for its routes).
    'Akuma': [('SYORYU', 'Gou Shoryuken'), ('GOHADO', 'Gou Hadoken'), ('ZANKU', 'Zanku Hadoken'),
              ('SHAKKA_Ex', 'Adamant Flame (OD)'), ('SHAKKA', 'Adamant Flame'),
              ('HYAKKI_GOSHO', 'Demon Raid > Demon Guillotine'), ('HYAKKI_GOZIN', 'Demon Raid > Demon Blade Kick'),
              ('HYAKKI_GORASEN', 'Demon Raid > Demon Gou Rasen'), ('HYAKKI_CANCEL', 'Demon Raid > Demon Swoop'), ('HYAKKI', 'Demon Raid'),
              ('TATSUMAKI_AIR', 'Aerial Tatsumaki Zanku-Kyaku'), ('TATSUMAKI', 'Tatsumaki Zanku-Kyaku'),
              ('ASURA_NG', 'Ashura Senku > Oboro Throw'), ('ASURA_F', 'Ashura Senku (forward)'), ('ASURA_B', 'Ashura Senku (back)'),
              ('MISOGI', 'Misogi (Gou Shoryuken follow-up)')],
})
CHAR_SPECIALS.update({
    # Sagat (2026-11-25, checked against SuperCombo's move list): TigerShot_CRH = Low Tiger Shot (236LP), TigerShot_STD = High
    # Tiger Shot (236MP / HP), TigerKnee = Tiger Knee Crush (236K), 03 = Tiger Nexus (214K). T-127 (shog 2026-12-18): 3_L_HIT /
    # 3_M_HIT / 3_H_HIT are its 6K follow-ups, picked by the kick pressed after the starter whatever its strength: LK Mighty
    # Tiger, MK Greedy Tiger, HK Nova Tiger (frame_data\sagat.json 214K > 6LK / 6MK / 6HK). Before T-127 all four read 'Tiger
    # Nexus', the follow-ups with the follow-up button's strength. 3_HIT_L / _M / _H: the names the strength pass made then.
    'Sagat': [('TigerUppercut', 'Tiger Uppercut'), ('TigerShot_CRH', 'Low Tiger Shot'), ('TigerShot_STD', 'High Tiger Shot'),
              ('TigerShot', 'Tiger Shot'), ('TigerKnee', 'Tiger Knee Crush'), ('03', 'Tiger Nexus'),
              ('3_L_HIT', 'Tiger Nexus > Mighty Tiger'), ('3_M_HIT', 'Tiger Nexus > Greedy Tiger'), ('3_H_HIT', 'Tiger Nexus > Nova Tiger'),
              ('3_HIT_L', 'Tiger Nexus > Mighty Tiger'), ('3_HIT_M', 'Tiger Nexus > Greedy Tiger'), ('3_HIT_H', 'Tiger Nexus > Nova Tiger'),
              ('3_', 'Tiger Nexus')],
    # Ingrid (2026-11-25): 236P = Sun Shot, 236K = Sun Rise, 214P = Sun Flare (_Air = Solar Burst, Stock1/2 = meter stocks),
    # 22P_DAGEKI / 22P_Tama are taken to be Sun Veil (the wiki's 22K counter) catching a strike / a projectile: the wiki has no 22P,
    # and DAGEKI is "strike", Tama "ball" (inferred, not confirmed)
    'Ingrid': [('236P', 'Sun Shot'), ('236K', 'Sun Rise'), ('214P_H_Stock1_Air', 'Solar Burst (H, 1 stock)'), ('214P_H_Stock2_Air', 'Solar Burst (H, 2 stock)'),
               ('214P_H_Stock1', 'Sun Flare (H, 1 stock)'), ('214P_H_Stock2', 'Sun Flare (H, 2 stock)'), ('214P_OD_Air', 'Solar Burst (OD)'),
               ('214P_M_Air', 'Solar Burst (M)'), ('214P_L_Air', 'Solar Burst (L)'), ('214P', 'Sun Flare'),
               ('KKK', 'Vanishing Sun'), ('22P_DAGEKI', 'Sun Veil (counter, strike)'), ('22P_Tama', 'Sun Veil (counter, projectile)'), ('22P', 'Sun Veil')],
})
LINGER = {'Arjun': ('SPA_03', 'SPA_236K')}   # moves whose hitbox stays out after the character moves on
CHAR_SUPERS = {
    'Ryu': [('SAA_HADOUKEN', 'SA1 Shinku Hadoken'), ('SAA_HADOSHO', 'SA2 Shin Hashogeki'), ('SAD_SHINSYORYU', 'Critical Art (Shin Shoryuken)'),
            ('SAA_SHINSYORYU', 'SA3 Shin Shoryuken'), ('CAA', 'Critical Art (Shin Shoryuken)')],
    'Terry': [('SAA_BusterWolf', 'SA1 Buster Wolf'), ('SAA_2', 'SA2'), ('SA3', 'SA3'), ('CA', 'Critical Art')],
    'Juri': [('SAA_SAKKAIFUHAJIN', 'SA1 Sakkai Fuhazan'), ('SAA_FUSUI_ENGINE', 'SA2 Feng Shui Engine'), ('SAA_03', 'SA3'), ('SAD_03', 'SA3'), ('CAA_03', 'Critical Art'), ('CAD_03', 'Critical Art')],
    'Arjun': [('SAA_SA1', 'SA1 Howling Destruction'), ('SAA_SA2', 'SA2 Instant Oblivion'), ('SAD_SA2', 'SA2 Instant Oblivion'), ('SA3', "SA3 Yaksha's Order"), ('CAA', "Critical Art (Yaksha's Order)")],
    'M Bison': [('SAA_KNEEPRESS_NIGHTMARE', 'SA1 Knee Press Nightmare'), ('SAD_KNEEPRESS_NIGHTMARE', 'SA1 Knee Press Nightmare'),
                ('SAA2', 'SA2 Psycho Punisher'), ('SAD2', 'SA2 Psycho Punisher'), ('SAA_FINAL_PSYCHO_CRUSHER', 'SA3 Unlimited Psycho Crusher'),
                ('SAA_START', 'SA3 Unlimited Psycho Crusher'), ('SAA_HIT', 'SA3 Unlimited Psycho Crusher'), ('SAD_HIT', 'SA3 Unlimited Psycho Crusher'),
                ('CAA_HIT', 'Critical Art (Unlimited Psycho Crusher)'), ('CAD_HIT', 'Critical Art (Unlimited Psycho Crusher)')],
    'Ken': [('SAA_RYUBI', 'SA1 Dragonlash Flame'), ('SAA_2_SippuJinrai', 'SA2 Shippu Jinrai-kyaku'), ('SAA_SHINRYUREPPA', 'SA3 Shinryu Reppa'),
            ('SAD_SHINRYUREPPA', 'SA3 Shinryu Reppa'), ('CAA_SHINRYUREPPA', 'Critical Art (Shinryu Reppa)'), ('CAD_SHINRYUREPPA', 'Critical Art (Shinryu Reppa)')],
    'Luke': [('SAA_HADOUKEN', 'SA1 Vulcan Blast'), ('SAA_Ereser', 'SA2 Eraser'), ('SAA_PALERIDER', 'SA3 Pale Rider'), ('SAD_PALERIDER', 'SA3 Pale Rider'),
             ('CAA_PALERIDER', 'Critical Art (Pale Rider)'), ('CAD_PALERIDER', 'Critical Art (Pale Rider)')],
    'Sagat': [('SAA_SA1', 'SA1 Tiger Cannon'), ('SAA2_NGS', 'SA2 Savage Tiger (grab)'), ('SAA2', 'SA2 Savage Tiger'), ('SAD2', 'SA2 Savage Tiger'),
              ('SA3', 'SA3 Tiger Vanquisher'), ('CA_', 'Critical Art (Tiger Vanquisher)')],
    # Ingrid: SAA_01 = SA1 Shining Sun, SAA_02 = SA2 Order of the Sun (both with stock versions), SA3 = Cosmic Ray; SAA_Boss unknown
    'Ingrid': [('SAA_01', 'SA1 Shining Sun'), ('SAD_01', 'SA1 Shining Sun'), ('SAA_02', 'SA2 Order of the Sun'), ('SAD_02', 'SA2 Order of the Sun'),
               ('SA3', 'SA3 Cosmic Ray'), ('CA_', 'Critical Art (Cosmic Ray)')],
    # Akuma: Shun Goku Satsu (Raging Demon) is his alternate Critical Art (CAA2 / CAD2); SHINRA = SA3 Sip of Calamity,
    # HOUTENGOUKA = SA2 Empyrean's End (inferred from the name and the wiki list), KONGO_KOKURETSUZAN = level 2 Super Art
    'Akuma': [('CAA2', 'Critical Art (Shun Goku Satsu)'), ('CAD2', 'Critical Art (Shun Goku Satsu)'),
              ('SAA_GOHADO', 'SA1 Messatsu Gohado'), ('SAA_GOZANKU', 'SA1 Tenma Gozanku'),
              ('SAA_HOUTENGOUKA', "SA2 Empyrean's End"), ('SAD_HOUTENGOUKA', "SA2 Empyrean's End"),
              ('SAA_SHINRA', 'SA3 Sip of Calamity'), ('SAD_SHINRA', 'SA3 Sip of Calamity'),
              ('CAA_SHINRA', 'Critical Art (Sip of Calamity)'), ('CAD_SHINRA', 'Critical Art (Sip of Calamity)'),
              ('SAA_KONGO_KOKURETSUZAN', 'Kongou-Kokuretsuzan (level 2 super)')],
    # SAA_2_ROLLING_CANON = SA2 Lightning Beast, Blanka's install (capture buff 1500; named 2026-12-16, shotokan/install.py)
    'Blanka': [('SAA_1_SHOUT', 'SA1'), ('SAA_2_ROLLING_CANON', 'SA2 Lightning Beast'), ('SAA_3_CANON_BALL', 'SA3'), ('SAD_3_CANON_BALL', 'SA3'), ('CAA_CANON_BALL', 'Critical Art'), ('CAD_CANON_BALL', 'Critical Art')],
}

CHAR_NORMALS = {
    'Cammy': [('ATK_4MP_HK', 'Lift Combination (4MP~HK)'), ('ATK_TC_5HP_5HK', 'Target combo (5HP~HK)'), ('SPD_FC_THROW', 'Hooligan > Fatal Leg Twister')],
    'M Bison': [('ATK_5MPTC_P', '5MP > P target combo'), ('ATK_5MPTC_K', '5MP > K target combo'), ('IMM_VEGA_BOMB', 'Psycho Mine explosion')],
    'Sagat': [('ATK_2MP_HP', 'Tiger Slash (2MP~HP)'), ('ATK_2MP_HK', 'Tiger Rise (2MP~HK)'), ('ATK_5HP_HK', 'Tiger Sting (5HP~HK)'),
              ('ATK_6HK_HIT', '6HK')],
    'Ingrid': [('ATK_5MP_TC', 'Pretty Heel Kick (5MP~MK)'), ('ATK_4MK_TC', 'Glowing Touch 2 (4MK~HP)'), ('ATK_4HP_TC', 'Luminous Uppercut 2 (4HP~HP)')],
    'Akuma': [('ATK_5MP_MP', 'Viscera Piercer (5MP~MP)'), ('ATK_5MK_HK', 'Bone Crusher Axe Kick (5MK~HK)'),
              ('ATK_6HP_TC_TC', 'Kikoku Combination (6HP~6HP~HK)'), ('ATK_6HP_TC', 'Kikoku Combination (6HP~6HP)'),
              ('ATK_92MK', 'Tenmaku Blade Kick (j.2MK)')],
    'Ken': [('ATK_5MP_HP', 'Chin Buster (5MP~HP)'), ('ATK_5MK_MK_HK', 'Triple Flash Kick (5MK~MK~HK)'), ('ATK_5MK_MK', 'Triple Flash Kick (5MK~MK)'),
            ('ATK_HK_SHIDEN', 'Quick Dash > Thunder Kick'), ('ATK_MK_FUMIKOMI', 'Quick Dash > Forward Step Kick'),
            ('KK_LK_FUNJIN_STOP', 'Quick Dash > Emergency Stop'), ('KK_LK_FUNJIN', 'Quick Dash')],
}


# 2026-11-25 (PhenomTheMoose / CFN Good sets): names read from the move codes. Super slots (SA1/SA2/SA3) follow the SAA number;
# special names are the well-known ones for each code. Codes not listed stay raw (unnamed) until checked.
for _c, _rows in {
    'Mai': [('SAA_1_POWERUP', 'SA1 (powered up)'), ('SAA_1', 'SA1'), ('SAA_2', 'SA2'), ('SA3_HIT', 'SA3'), ('START_HIT', 'SA3'), ('CA_HIT', 'Critical Art')],
    'Jamie': [('SAA3_GETUGASAIHOU', 'SA3 Getsuga Saiho'), ('SAA_GETUGASAIHOU', 'SA3 Getsuga Saiho'), ('SAA2', "SA2 The Devil's Song"), ('SAA1', 'SA1'), ('MASIN_MAX', 'SA2 (max)')],   # SAA2 = the install (buff 900; named 2026-12-16)
    'Rashid': [('SAA1_G', 'SA1 Super Rashid Kick'), ('SAA1', 'SA1 Super Rashid Kick'), ('SAA2', 'SA2 Ysaar'), ('SAA3', 'SA3 Altair'), ('SA3', 'SA3 Altair')],
    'Dhalsim': [('SAA_YOGAINFERNO', 'SA1 Yoga Inferno'), ('SAA_YOGASUNBURST', 'SA2 Yoga Sunburst'), ('SAA_YOGAGAIA', 'SA3 Yoga Gaia')],
    'Kimberly': [('SAA_Lv1', 'SA1 Bushin Beats'), ('SAA_Lv2', 'SA2 Bushin Scramble'), ('SAA_Lv3', 'SA3 Bushin Ninjastar Cypher')],
    'Marisa': [('SAA1', 'SA1 Javelin of Marisa'), ('SAA2', 'SA2 Phalanx'), ('SAA3', 'SA3 Goddess of the Hunt')],
    'Manon': [('SAA_01', 'SA1 Arabesque'), ('SAA_1', 'SA1 Arabesque'), ('SAA_2', 'SA2 Étoile'), ('SAA_3', 'SA3 Pas de Deux'), ('SAD_3', 'SA3 Pas de Deux'),
              ('CAA', 'Critical Art (Pas de Deux)'), ('CAD', 'Critical Art (Pas de Deux)')],   # SAA_01 read 'Super 01' before 2026-12-16
    'Sagat': [('START_HIT', 'SA3 Tiger Vanquisher')],   # 3 bars spent with it (2026-11-25)
}.items():
    CHAR_SUPERS.setdefault(_c, [])[:0] = _rows
for _c, _rows in {
    # Jamie's rekka (T-109 / T-110, shog 2026-12-17, K7; names from the wiki's frame data): hit 1 Freeflow Strikes (L/M/H from the
    # input, OD from the Drive drain), the punch branch Freeflow Strikes 2 / 3 (236P~6P, ~6P~6P), the kick branch Freeflow Kicks
    # 2 / 3 (236P~6K, ~6K~6K). The game's SPA2_EX_* is the enhanced rekka (no Drive spent; ENHANCED_EX), not OD: before T-109 it
    # read 'Freeflow Strikes (OD)' and the real OD (2 bars) read plain. Stage / branch per attempt: shotokan/rekka.py, rekka_chains.
    'Jamie': [('SPA2_EX_P_P_P', 'Freeflow Strikes 3 (enhanced)'), ('SPA2_EX_P_P', 'Freeflow Strikes 2 (enhanced)'),
              ('SPA2_EX_P', 'Freeflow Strikes (enhanced)'), ('SPA2_P_P_P', 'Freeflow Strikes 3'), ('SPA2_P_P', 'Freeflow Strikes 2'),
              ('SPA2_P_K_K', 'Freeflow Kicks 3'), ('SPA2_P_K', 'Freeflow Kicks 2'), ('SPA2', 'Freeflow Strikes')],
    'Rashid': [('SPINING_MIXER', 'Spinning Mixer'), ('EAGLE_SPIKE', 'Eagle Spike'), ('WHIRLWINDSHOT', 'Whirlwind Shot'), ('ARABIAN_CYCLONE', 'Arabian Cyclone'),
               ('ARABIAN_SKYHIGH', 'Arabian Skyhigh'), ('WING_STROKE', 'Wing Stroke')],
    'Dhalsim': [('YOGAFIRE', 'Yoga Fire'), ('YOGAFRAME', 'Yoga Flame'), ('YOGABLAST', 'Yoga Blast'), ('YOGAARCH', 'Yoga Arch'), ('YOGACOMET', 'Yoga Comet'),
                ('YOGAFLOAT', 'Yoga Float'), ('YOGATELEPORT', 'Yoga Teleport')],
    'Kimberly': [('Hayagake', 'Sprint (Hayagake)'), ('Tengu', 'Nue Twister')],   # SPA_Tengu: air command grab (punch inputs, _DMG / _MISS parts); was 'Tengu Stone' until 2026-12-16 (shog)
    'Marisa': [('Scutum_NGA', 'Scutum (counter-throw)'), ('Gradius_MAX', 'Gladius (charged)')],
}.items():
    CHAR_SPECIALS.setdefault(_c, [])[:0] = _rows
for _c, _rows in {
    'Dhalsim': [('ATK_82K', 'j.2K (drill)'), ('ATK_82P', 'j.2P (drill)')],
    'Mai': [('ATK_4HK_TC', '4HK target combo')],
    'Ed': [('ATK_5HP_MAX', '5[HP]')],   # named by label_ed_5hp (T-196)
    'Marisa': [('ATK_5HP_MAX', '5[HP] (charged)'), ('ATK_4HP_MAX', '4[HP] (charged)'), ('ATK_6HK_MAX', '6[HK] (charged)'), ('ATK_5HK_MAX', '5[HK] (charged)'),
               ('ATK_3HP_MAX', '3[HP] (charged)'), ('ATK_2HK_MAX', '2[HK] (charged)')],
}.items():
    CHAR_NORMALS.setdefault(_c, [])[:0] = _rows


# 2026-11-26 (Zastorial / A.K.I. sets): super slots follow the SAA number; specials are the well-known names for each code.
for _c, _rows in {
    'AKI': [('SAA_01', 'SA1'), ('SAA_02', 'SA2'), ('SAA_03', 'SA3')],
    'C.Viper': [('SAA_02', 'SA2'), ('SAA_01', 'SA1 Limit Decoupler'), ('SAA_03', 'SA3')],
    'Dhalsim': [('SAA_LV3', 'SA3 Yoga Gaia')],
    'Yasmine': [('SAA_SA1', 'SA1'), ('SA3_HIT', 'SA3'), ('SA3', 'SA3')],
    'Alex': [('SAA1', 'SA1'), ('SAA2', 'SA2'), ('SAA3', 'SA3')],
    'Ingrid': [('START', 'SA3 Cosmic Ray')],   # bare START spent 3 bars (2026-11-26)
}.items():
    CHAR_SUPERS.setdefault(_c, [])[:0] = _rows
for _c, _rows in {
    'Chun-Li': [('KIKOUKEN', 'Kikoken'), ('TENNSHOU', 'Tenshokyaku'), ('HYAKURETSU', 'Hyakuretsukyaku'), ('SPINNINGBIRD', 'Spinning Bird Kick')],
    'C.Viper': [('THN', 'Thunder Knuckle'), ('BURNING', 'Burning Kick')],
    'Alex': [('AirKneeSmash', 'Air Knee Smash')],
    'Yasmine': [('ATK_SPA_236P', '236P special'), ('236P', '236P special'), ('214P', '214P special'), ('623K', '623K special'), ('236K', '236K special')],
}.items():
    CHAR_SPECIALS.setdefault(_c, [])[:0] = _rows
CHAR_NORMALS.setdefault('Kimberly', [])[:0] = [('ATK_GOKUSA_Kim_5MP_5HP_TC', '5MP~HP target combo')]


# 2026-11-26: names from the SuperCombo wiki move lists, matched to the internal codes by the inputs in the captures
# (motion + button at each move's start, across all captures in replays\).
for _c, _rows in {
    'AKI': [('SAA_01', 'SA1 Deadly Implication'), ('SAA_02', 'SA2 Tainted Talons'), ('SAA_03', 'SA3 Claws of Ya Zi')],
    'Elena': [('SAA_01', 'SA1 Meteor Volley'), ('SAA_02', 'SA2 Revival Dance'), ('SA3', 'SA3 Song of the Grasslands')],
}.items():
    CHAR_SUPERS.setdefault(_c, [])[:0] = _rows
for _c, _rows in {
    # Jamie: SPA1 214P, SPA3 623K, SPA_4 j.214K (air), SPA5 63214K (NGA = the grab part on hit), SPA6 236K
    'Jamie': [('SPA1', 'Swagger Step'), ('SPA3', 'Arrow Kick'), ('4_', 'Luminous Dive Kick'), ('SPA5', 'Tenshin'), ('SPA6', 'Bakkai')],
    # Elena: 00 = 214K, 01 = 236K, 02 = 623K, 03 = 236P and its 6P / 6LK / 6MK / 6HK follow-ups, 04 = 214P
    'Elena': [('00_SPIN_SYTHE', 'Spinning Scythe'), ('01_RHINO_HORN', 'Rhino Horn'), ('02_WHEEL', 'Scratch Wheel'), ('03_MOVE_1', 'Lynx Song'),
              ('03_MOVE', 'Lynx Whirl'), ('03_LP', 'Lynx Song > Leopard Snap'), ('03_MP', 'Lynx Song > Harvest Circle'), ('03_HP', 'Lynx Song > Mallet Smash'),
              ('04_ADD', 'Moon Glider follow-up'), ('04', 'Moon Glider')],
    # Alex: SP0 = 236P (L/M Flash Axe, H/OD Flash Chop), SP1 = 63214P Power Bomb (NGS = the attempt, NGA = the grab on hit)
    'Alex': [('SP0_H', 'Flash Chop'), ('SP0_EX', 'Flash Chop'), ('SP0', 'Flash Axe'), ('SP1_NGA', 'Power Bomb'), ('SP1_NGS', 'Power Bomb (attempt)'),
             ('SP1', 'Power Bomb')],
}.items():
    CHAR_SPECIALS.setdefault(_c, [])[:0] = _rows
for _c, _rows in {
    'Jamie': [('ATK_22P', 'The Devil Inside (drink)')],
    # A.K.I. command normals (T-148, shog 2026-12-19): the game's motion names don't follow the input. ATK_4HK is 6HK Qiu Niu
    # (every Classic start held forward + HK, side-aware; 14f startup, +2 on block, as the wiki's 6HK) and ATK_6MP is 6HP
    # Chi Wen (forward + HP, 16f). A.K.I. has no 4HK or 6MP. Before, 166 presses read '4HK' and 0 read '6HK'.
    'AKI': [('ATK_82HP', 'j.2HP (Gong Fu)'), ('SPD_Akidako_Ganzigarame_Miss', 'Entrapment (whiff)'), ('SPD_Akidako_Ganzigarame', 'Entrapment (Sinister Slide grab)'),
            ('ATK_4HK', '6HK'), ('ATK_6MP', '6HP')],
    # Alex: ATK_S_* are Prowler Stance (2PP) and its follow-ups
    'Alex': [('ATK_S_STD_CRH', 'Prowler Stance'), ('ATK_S_DASH_ATTACK', 'Prowler > Slashing Elbow'), ('ATK_S_DASH_F', 'Prowler > Low Rush'),
             ('ATK_S_DASH_B', 'Prowler > Low Retreat'), ('ATK_S_LP', 'Prowler > Palm Jab'), ('ATK_S_MP', 'Prowler > Shoulder Launcher'),
             ('ATK_S_HP_MAX', 'Prowler > Heavy Lariat (hold)'), ('ATK_S_HP', 'Prowler > Heavy Lariat'), ('ATK_S_LK', 'Prowler > Tactical Hop'),
             ('ATK_S_MK', 'Prowler > Air Stampede'), ('ATK_S_HK', 'Prowler > Sweep Combination'), ('ATK_S_NGA', 'Prowler throw'), ('ATK_S_NGS', 'Prowler throw'),
             ('ATK_5HK_MAX', '5[HK] (hold)'), ('ATK_5HP_MAX', '5[HP] (hold)'), ('ATK_92HP', 'j.2HP (Flying Cross Chop)')],
}.items():
    CHAR_NORMALS.setdefault(_c, [])[:0] = _rows

# 2026-11-29 (nox nostra / LegenddaddyTTV sets): SuperCombo move list, matched to the codes by the inputs at each move's start
# (a one-off move_inputs.py script). JP: SP1 22P, SP2 214P (IN/OUT = ~214LP/MP Window, BOM = ~214HP Shadow), SP3 236P,
# SP4 22K (ATE = the counter), SP5 236K, SP6 214K (NGA = the grab). Manon: Lv = 63214P (damage tier Lv1 / Lv3 / Lv5 by medals,
# 2,000-3,700 on the wiki), 04 = 236P hit grab (GF = ~K Grand Fouetté, CAN = feint), 03 = 236K, 02 = 214K (HIGH = HK overhead).
for _c, _rows in {
    'JP': [('SP1', 'Triglav'), ('SP2_BOM', 'Departure: Shadow'), ('SP2_IN', 'Departure: Window'), ('SP2_OUT', 'Departure: Window'),
           ('SP2_LAND', 'Departure: Window'), ('SP2', 'Departure'), ('SP3', 'Stribog'), ('SP4', 'Amnesia (counter)'), ('SP5', 'Torbalan'),
           ('SP6', 'Embrace (command grab)')],
    'Manon': [('Lv1_NGS', 'Manège Doré (command grab, whiffed)'), ('Lv1', 'Manège Doré (command grab, Lv1)'), ('Lv3', 'Manège Doré (command grab, Lv3)'),
              ('Lv5', 'Manège Doré (command grab, Lv5)'), ('04_GF', 'Renversé > Grand Fouetté'), ('04_CAN', 'Renversé (feint)'),
              ('04_Lv', 'Renversé (hit grab)'), ('04', 'Renversé (hit grab)'), ('03', 'Rond-point'), ('02_HIGH', 'Dégagé (HK, overhead)'),
              ('02_MIDDLE', 'Dégagé (MK)'), ('02_LOW', 'Dégagé (LK)'), ('02', 'Dégagé')],
}.items():
    CHAR_SPECIALS.setdefault(_c, [])[:0] = _rows


# 2026-11-30 (Paladin / RickDawgAZ batches): names for codes that still read raw. Specials are the SuperCombo names for each
# code, checked against the inputs at each move's start (work\names-2026-11-30\scan.py). Super slots: the Critical Art reuses
# the SA3 code (CAA_X = SAA_X), so that code is SA3; supers whose slot no code or input shows keep a "Super" name only.
# Checked against the SuperCombo Data pages the same day (supers, Honda, Chun-Li's Serenity Stream follow-ups, Ed, Zangief, Lily).
# Still named from the code only: Honda's 236K itself ("Sumo Step"; the wiki lists only its follow-ups) and Kimberly's 22P
# SprayBomb ("Spray can").
for _c, _rows in {
    'Zangief': [('CAA_ATOMICBUSTER', 'Critical Art (Bolshoi Storm Buster)'), ('CAD_ATOMICBUSTER', 'Critical Art (Bolshoi Storm Buster)'),
                ('SAA_ATOMICBUSTER', 'SA3 Bolshoi Storm Buster'), ('SAD_ATOMICBUSTER', 'SA3 Bolshoi Storm Buster'),
                ('SAA_SLARIAT', 'SA2 Cyclone Lariat'), ('SAD_SLARIAT', 'SA2 Cyclone Lariat'),
                ('SAA_RUSSIASLAM', 'SA1 Aerial Russian Slam'), ('SAD_RUSSIASLAM', 'SA1 Aerial Russian Slam')],
    'E Honda': [('SAA_SENSYURAKU', 'SA3 The Final Bout'), ('SAD_SENSYURAKU', 'SA3 The Final Bout'),
                ('CAA_SENSYURAKU', 'Critical Art (The Final Bout)'), ('CAD_SENSYURAKU', 'Critical Art (The Final Bout)'),
                ('SAA_ONIMUSOU', 'SA2 Ultimate Killer Head Ram'), ('SAD_ONIMUSOU', 'SA2 Ultimate Killer Head Ram'),
                ('SAA_Lv1', 'SA1 Show of Force')],   # SAA_Lv1 read 'Super Lv1' before 2026-12-16
    'Lily': [('SAA_RAGINGTYPHOON', 'SA3 Raging Typhoon'), ('SAD_RAGINGTYPHOON', 'SA3 Raging Typhoon'), ('CAA_RAGINGTYPHOON', 'Critical Art (Raging Typhoon)'),
             ('CAD_RAGINGTYPHOON', 'Critical Art (Raging Typhoon)'), ('SAA_THUNDERBIRD', 'SA2 Thunderbird'), ('SAD_THUNDERBIRD', 'SA2 Thunderbird'), ('SAA_BREATHING', 'SA1 Breezing Hawk')],
    'C.Viper': [('SAA_1', 'SA1 Limit Decoupler'), ('SAA_02', 'SA2'), ('SAD_02', 'SA2'), ('SA3_HIT', 'SA3'), ('CA_HIT', 'Critical Art')],   # SAA_1 = the install (buff 700; named 2026-12-16)
    'Chun-Li': [('SAA_KIKOUSHOU', 'SA1 Kikosho'), ('SAA_HOUYOKUSEN', 'SA2 Hoyoku-sen'), ('SAA_SOUTENRANKA', 'SA3 Soten Ranka'),
                ('SAD_SOUTENRANKA', 'SA3 Soten Ranka'), ('CAA_SOUTENRANKA', 'Critical Art (Soten Ranka)'), ('CAD_SOUTENRANKA', 'Critical Art (Soten Ranka)')],
    'Guile': [('SAA_SonicHurricane', 'SA1 Sonic Hurricane'), ('SAA_2_SonicBreak', 'SA2 Solid Puncher (Sonic Break)'), ('SAA_SolidPuncher', 'SA2 Solid Puncher'),
              ('SAA_CROSSFIRE', 'SA3 Crossfire Somersault'), ('SAD_CROSSFIRE', 'SA3 Crossfire Somersault'),
              ('CAA_CROSSFIRE', 'Critical Art (Crossfire Somersault)'), ('CAD_CROSSFIRE', 'Critical Art (Crossfire Somersault)')],
    'Ed': [('SAA_SA1', 'SA1 Psycho Storm'), ('SAA_2', 'SA2 Psycho Cannon'), ('SAA_PSYCHOCHAMBER', 'SA3 Psycho Chamber'), ('SAD_PSYCHOCHAMBER', 'SA3 Psycho Chamber'),
           ('CAA_PSYCHOCHAMBER', 'Critical Art (Psycho Chamber)'), ('CAD_PSYCHOCHAMBER', 'Critical Art (Psycho Chamber)')],
}.items():
    CHAR_SUPERS.setdefault(_c, [])[:0] = _rows
for _c, _rows in {
    'Zangief': [('PILEDRIVER_NGS', 'Screw Piledriver (whiff)'), ('PILEDRIVER', 'Screw Piledriver'), ('DLARIAT', 'Double Lariat'),
                ('BORSCHT_NGS', 'Borscht Dynamite (whiff)'), ('BORSCHT', 'Borscht Dynamite'), ('SIBERIA_NGS', 'Siberian Express (whiff)'),
                ('SIBERIA', 'Siberian Express'), ('SUPLEX_NGS', 'Russian Suplex (whiff)'), ('SUPLEX', 'Russian Suplex'), ('22HK', 'Tundra Storm')],
    'E Honda': [('S_Headbutt', 'Sumo Headbutt'), ('HyakuretsuHarite', 'Hundred-Hand Slap'), ('Hyakkan', 'Sumo Smash'), ('OICHO_Throw_NGS', 'Oicho Throw (whiff)'), ('OICHO_Throw', 'Oicho Throw'),
                # Sumo Step follow-ups (T-127, shog 2026-12-18, the cache's names): 5TC (and 5TC_Y4) is the first P, Teppo Double
                # Slap; 5TC_TC the second P after it, Teppo Triple Slap; 2TC (2P) Taiho Cannon Lift. Before T-127: 'Teppo Triple Slap 1 / 2'.
                ('SUMOSTEP_5TC_TC', 'Teppo Triple Slap'), ('SUMOSTEP_5TC', 'Teppo Double Slap'), ('SUMOSTEP_2TC', 'Taiho Cannon Lift'), ('SUMOSTEP', 'Sumo Step (236K)'),
                ('ATK_22P', 'Neko Damashi'), ('ATK_22K', 'Sumo Spirit'), ('ATK_TC_22K', 'Sumo Spirit')],   # ATK_TC_22K_S_Y2: unnamed before 2026-12-16
    'Lily': [('CondorSpire_Wind', 'Condor Spire (wind)'), ('CondorSpire', 'Condor Spire'), ('CondorDive_Wind', 'Condor Dive (wind)'),
             ('CondorDive', 'Condor Dive'), ('CondorWind', 'Condor Wind'), ('TomahawkBuster_Wind', 'Tomahawk Buster (wind)'),
             ('TomahawkBuster', 'Tomahawk Buster')],
    'C.Viper': [('Seismo_feint', 'Seismic Hammer (feint)'), ('Seismo', 'Seismic Hammer'), ('THN', 'Thunder Knuckle'), ('BURNING_OD', 'Burn Kick (OD)'),
                ('Burning_Air', 'Burn Kick'), ('Burning_Kick', 'Burn Kick'), ('Burning', 'Burn Kick')],
    'Chun-Li': [('HAZANNSHU', 'Hazanshu'), ('HYAKUREN', 'Hundred Lightning Kicks'), ('HYAKURETSU', 'Hundred Lightning Kicks'), ('TENNSHOU', 'Tensho Kicks'), ('KIKOUKEN', 'Kikoken'), ('SPIN', 'Spinning Bird Kick')],
    'Ed': [('SP4', 'Psycho Uppercut'), ('PsychoSpark', 'Psycho Spark'), ('PsychoShoot', 'Psycho Shoot'), ('PsychoCombination', 'Psycho Blitz'),
           ('PsychoFlicker', 'Psycho Flicker'), ('KILLSTEP_P', 'Kill Rush > Kill Switch'), ('KILLSTEP_B', 'Kill Rush (backward)'), ('KILLSTEP', 'Kill Rush'), ('SP_01_PsychoFlicker_MAX', 'Psycho Flicker (charged)'), ('SP_01_PsychoFlicker', 'Psycho Flicker'),
           ('SP_01_PsychoAnchor', 'Psycho Flicker')],
    'Kimberly': [('Hayagake_IZUNA', 'Sprint > Bushin Izuna Otoshi'), ('Hayagake_Jump_Kick', 'Sprint > jump kick'), ('Hayagake_Jump', 'Sprint > jump'),
                 ('Hayagake_LP', 'Sprint > LP'), ('Hayagake_LK', 'Sprint > LK'), ('Hayagake_MK', 'Sprint > MK'), ('Hayagake_HK', 'Sprint > HK'),
                 ('BushinSenpu', 'Bushin Senpukyaku'), ('ChargeChop', 'Vagabond Edge'),
                 # T-136 (shog 2026-12-18, K2; the cache's names): kimberly_stocks.rename gives the double throws (981-983) and the
                 # refill (973 / 974, SPA_SprayBomb_R) their own raw names. SpraySmoke is 214P Hidden Variable (her teleport), not a
                 # can: 'Spray can (smoke)' before T-136, and the refill read 'Spray can (L)' from its LK input.
                 ('SprayBombSpread', 'Double Spray Cans'), ('SprayRefill', 'Refill Spray Cans'), ('SprayBomb', 'Spray can'),
                 ('SpraySmoke', 'Hidden Variable'), ('Tengu', 'Nue Twister')],
    'Marisa': [('Scutum_NGA', 'Scutum (counter-throw)'), ('Gradius_MAX', 'Gladius (charged)'), ('Gradius', 'Gladius'), ('Dimachaerus', 'Dimachaerus'), ('Quadriga', 'Quadriga'), ('Phalanx', 'Phalanx'),
               ('Scutum_Step', 'Scutum > step'), ('Scutum_P', 'Scutum > P'), ('Scutum_K', 'Scutum > K'), ('Scutum', 'Scutum')],
    'Guile': [('SOMERSAULT', 'Flash Kick')],
}.items():
    CHAR_SPECIALS.setdefault(_c, [])[:0] = _rows
CHAR_NORMALS.setdefault('Chun-Li', [])[:0] = [('ATK_S_' + b, f'Serenity Stream > {n}') for b, n in (('LP', 'Orchid Palm'), ('MP', 'Snake Strike'), ('HP', 'Lotus Fist'),
                                                                                   ('LK', 'Forward Strike'), ('MK', 'Senpu Kick'), ('HK', 'Tenku Kick'))]


# Yasmine (2026-11-30): SuperCombo names (Street_Fighter_6/Yasmine/Data), matched to the codes by the inputs at each move's
# start: 236P_01 = 236P Daloy ng Tubig, 236P_02 = its ~6P follow-up Alon, 236P_03 = the second ~6P follow-up, "Alon 2" (T-125: the
# wiki lists one follow-up only, so the name is ours; both follow-ups are a new forward + punch press in the captures, and before
# T-125 both read "Alon", which merged rekka stages 2 and 3), 214P = Talim ng Hangin, 236K = Mukha ng Langit
# (~K Kulog, ~P Ulan), 623K = Lipad ng Agila, 22P = Pangil sa Likuran, 214K (4KK input) = Linya ng Liwanag (the SA2 follow-up);
# SA1 Hiwa ng Kalangitan (236236K), SA2 Nakatagong Lakas (214214P), SA3 Pamumukadkad ng Sampaguita (236236P, bare START too).
CHAR_SUPERS.setdefault('Yasmine', [])[:0] = [
    ('SAA_SA1', 'SA1 Hiwa ng Kalangitan'), ('SAD_SA1', 'SA1 Hiwa ng Kalangitan'), ('SAA_2', 'SA2 Nakatagong Lakas'),
    ('SA3_HIT', 'SA3 Pamumukadkad ng Sampaguita'), ('SA3', 'SA3 Pamumukadkad ng Sampaguita'), ('START', 'SA3 Pamumukadkad ng Sampaguita'),
    ('CA_HIT', 'Critical Art (Pamumukadkad ng Sampaguita)')]
CHAR_SPECIALS.setdefault('Yasmine', [])[:0] = [
    ('ATK_SPA_236P_01', 'Daloy ng Tubig'), ('ATK_SPA_236P_03', 'Alon 2'), ('ATK_SPA_236P_02', 'Alon'), ('236P_HIT', 'Alon'), ('236P_DMG', 'Alon'),
    ('236P', 'Daloy ng Tubig'), ('214P_Faint', 'Talim ng Hangin (feint)'), ('214P', 'Talim ng Hangin'), ('214K', 'Linya ng Liwanag'),
    ('236K_ATK_P', 'Mukha ng Langit > Ulan'), ('236K_ATK2', 'Mukha ng Langit > follow-up'), ('236K_ATK', 'Mukha ng Langit > Kulog'),
    ('236K', 'Mukha ng Langit'), ('623K', 'Lipad ng Agila'), ('22P', 'Pangil sa Likuran')]


# 2026-12-17 (T-78): supers that still read as the generic 'Super ' / 'Critical Art ' + the raw code ('Super LV3', 'Super Lv2_
# sunrisefestival_P1', 'Super 03', 'Super 2_KATAYOKU', 'Critical Art GETUGASAIHOU'). Names from tools\frame_data\<char>.json
# (SuperCombo wiki, cmn 'Super Art Level N' / 'Critical Art'); slots from the code's level number and the super bars spent at
# its start (work\t78\supscan.py). The bar counts were already right (combo_library.super_level read the level digit); only
# the names were missing. Every part of a multi-part super gets the one name, so a route shows it once (repeats collapse):
# Dee Jay's Sunrise Festival P1-P3 / K1-K3 / _Finish rhythm hits (the wiki's Lowkey / Marvelous / Headliner tiers and the
# Climactic Strike / Encore Beat finishers can't be told apart from the code), Alex's KATAYOKU = Omega Wing Buster (the SA2
# back-turn version). Marisa's SAA2 read 'SA2 Phalanx' (her 214P special's name) before; the wiki's SA2 is Meteorite.
for _c, _rows in {
    'JP': [('SAA_LV1', 'SA1 Chornobog'), ('SAD_LV1', 'SA1 Chornobog'), ('SAA_LV2', 'SA2 Lovushka'), ('SAD_LV2', 'SA2 Lovushka'),
           ('SAA_LV3', 'SA3 Interdiction'), ('SAD_LV3', 'SA3 Interdiction'),
           ('CAA', 'Critical Art (Interdiction)'), ('CAD', 'Critical Art (Interdiction)')],
    'Dee Jay': [('SAA_Lv1', 'SA1 The Greatest Sobat'), ('SAD_Lv1', 'SA1 The Greatest Sobat'),
                ('SAA_Lv2', 'SA2 Sunrise Festival'), ('SAD_Lv2', 'SA2 Sunrise Festival'),
                ('SAA_Lv3', 'SA3 Weekend Pleasure'), ('SAD_Lv3', 'SA3 Weekend Pleasure'),
                ('CAA_Lv3', 'Critical Art (Weekend Pleasure)'), ('CAD_Lv3', 'Critical Art (Weekend Pleasure)')],
    'Marisa': [('SAA_03', 'SA3 Goddess of the Hunt'), ('SAD_03', 'SA3 Goddess of the Hunt'),
               ('CAA_03', 'Critical Art (Goddess of the Hunt)'), ('CAD_03', 'Critical Art (Goddess of the Hunt)'),
               ('SAA1', 'SA1 Javelin of Marisa'), ('SAD1', 'SA1 Javelin of Marisa'), ('SAA2', 'SA2 Meteorite'), ('SAD2', 'SA2 Meteorite')],
    'Alex': [('SAA_2_KATAYOKU', 'SA2 Omega Wing Buster'), ('SAD_2_KATAYOKU', 'SA2 Omega Wing Buster'),
             ('SAA_2', 'SA2 Sledgecross Hammer'), ('SAD_2', 'SA2 Sledgecross Hammer'), ('SAA2', 'SA2 Sledgecross Hammer'),
             ('SAA1', 'SA1 Raging Spear'), ('SAD1', 'SA1 Raging Spear'),
             ('SAA3', 'SA3 The Final Prison'), ('SA3', 'SA3 The Final Prison'), ('CA_', 'Critical Art (The Final Prison)')],
    # Critical Arts only (these characters' SA labels were already named or stay slot-only):
    'AKI': [('CAA_03', 'Critical Art (Claws of Ya Zi)'), ('CAD_03', 'Critical Art (Claws of Ya Zi)')],
    'Dhalsim': [('CAA_LV3', 'Critical Art (Yoga Gaia)'), ('CAD_LV3', 'Critical Art (Yoga Gaia)')],   # same name as his SA3 label
    'Jamie': [('CAA_GETUGASAIHOU', 'Critical Art (Getsuga Saiho)'), ('CAD_GETUGASAIHOU', 'Critical Art (Getsuga Saiho)')],
    'Kimberly': [('CAA_HIT', 'Critical Art (Bushin Ninjastar Cypher)'), ('CAD_HIT', 'Critical Art (Bushin Ninjastar Cypher)')],
    'Rashid': [('CAA', 'Critical Art (Altair)'), ('CAD', 'Critical Art (Altair)')],
}.items():
    CHAR_SUPERS.setdefault(_c, [])[:0] = _rows


def pretty(n, char=None):
    """game move name -> readable label (shotokan/movelabels.py's rows first, T-219)"""
    lab = MV.label(n, char)
    if lab: return lab
    n = re.sub(r'_PART(?=_|$)', '', n or '')   # a later part reads as its move
    for k, lab in CHAR_NORMALS.get(char, []):   # unique attacks and target combos, which read as plain normals otherwise
        if n == k or n.startswith(k + '_'): return lab
    for k, lab in CHAR_SUPERS.get(char, []):
        if n.startswith(k): return lab
    if n.startswith('SPA_'):
        core = n[4:]
        for k, lab in CHAR_SPECIALS.get(char, []) + SPECIALS:
            if core.startswith(k):
                m = re.search(r'_(L|M|H|EX|OD)(?:_|$)', core[len(k):] + '_')
                return lab + (f" ({'OD' if m.group(1) == 'EX' else m.group(1)})" if m and not lab.endswith(' (OD)') else '')
        return re.sub(r'_(START|Loop|LAND|END|CR)$', '', core)
    for k, lab in CHAR_SPECIALS.get(char, []):   # some characters' specials have no SPA_ prefix (Dee Jay's 1_Airslasher, Ken's JINRAI)
        if n.startswith(k):
            rest = n[len(k):]
            m = re.search(r'_(L|M|H|EX|Ex|OD)(?:_|$)', rest + '_')   # Ex: E. Honda's OD versions (S_Headbutt_Ex)
            extra = ' (feint)' if 'fake' in rest.lower() and 'feint' not in lab else ''
            sub = re.match(r'_\d_([a-z]+)', rest)
            return lab + (f" > {SUBMOVES.get(sub.group(1), sub.group(1).title())}" if sub else '') + extra + (f" ({'OD' if m.group(1) in ('EX', 'Ex') else m.group(1)})" if m else '')
    for k, lab in (('SAA_D-ASSAULT', 'SA3 Delta Red Assault'), ('CAA_D-ASSAULT', 'Critical Art (Delta Red Assault)'),
                   ('SAA_SPIN_DRIVE', 'SA1 Spin Drive Smasher'), ('SA1', 'SA1 Spin Drive Smasher'), ('SAA_KILLERBEE', 'SA2 Killer Bee Spin'),
                   ('SA2_KILLERBEE', 'SA2 Killer Bee Spin'), ('SAA_1_SHOUT', 'SA1 Shout of Earth'), ('SAA_2_ROLLING', 'SA2 Lightning Beast'),
                   ('SAA_3_CANON', 'SA3 Ground Shave Cannonball'), ('CAA_CANON', 'Critical Art (Ground Shave Cannonball)')):
        if n.startswith(k): return lab
    m = re.match(r'ATK_8([LMH][PK])', n)
    if m: return 'j.' + m.group(1)
    m = re.match(r'ATK_(\d?[jJ]?\d*[LMH][PK].*)$', n)
    if m: return re.sub(r'_(Y\d|B|C|F)$', '', m.group(1))
    for pre, lab in (('SPA_', ''), ('SA1', 'SA1 '), ('SA2', 'SA2 '), ('SAA_', 'Super '), ('CAA_', 'Critical Art '),
                     ('NGA', 'Throw'), ('NGS', 'Throw attempt'), ('DPA', 'Drive Parry'), ('ATK_CTA_4', 'Drive Reversal'),
                     ('ATK_CTA_RUSH', 'Drive Rush'), ('ATK_CTA_DASH', 'Drive Rush'), ('DRIVE_RUSH', 'Drive Rush'), ('ATK_CTA', 'Drive Impact')):
        if n.startswith(pre): return (lab + n[len(pre):]).strip() if lab in ('', 'SA1 ', 'SA2 ', 'Super ', 'Critical Art ') else lab
    return n


def normal_input(n, char=None):
    """The numpad input of a ground normal from its raw name (ATK_2MK_... -> '2MK'), or None when n isn't one. Where the
    character's CHAR_NORMALS name the move as a bare input, that wins: the game's motion name doesn't always follow the input
    (A.K.I.'s ATK_4HK is 6HK, T-148). whiff_reach.py and the whiff windows key frame data by this, so reach, the wiki frames
    and the labels agree."""
    m = re.match(r'ATK_([1-9][LMH][PK])', n or '')
    if not m: return None
    lab = pretty(n, char)
    return lab if re.fullmatch(r'[1-9][LMH][PK]', lab or '') else m.group(1)


def tstr(rnd, timer):
    return f'R{rnd} @{timer}'


MOVE_PREFIX = ('ATK_', 'SPA_', 'SA', 'CAA', 'NG')
NOT_MOVE = re.compile(r'^(NG[DEF]|\d{4}_|_\d|BAS_|DEM_)|(^|_)(DMG|GRD|DRD)(_|$)')   # being thrown / throw escapes, reactions


def is_move(n, char=None):
    """True when the raw action name n is an attack the player chose (2026-12-16, Full review of WH58QS6VK): the game's prefixes
    (ATK_, SPA_, SA*, CAA, NGA / NGS), or one of the character's specials / supers / unique attacks named without a prefix
    (E. Honda's S_Headbutt_*, Hyakkan_*, HyakuretsuHarite_*, OICHO_Throw_*; Mai's numpad names; Dee Jay's 1_Airslasher ...).
    Before, a hit by E. Honda's Sumo Headbutt read as a trade and took the starter from the 2LP cancelled into it ("2LP 1,100"),
    and a Sumo Smash after a throw escape read "NGE" (the escape's UKEMI action). NGD / NGE / NGF (held, throw escape) are not moves."""
    if not n or NOT_MOVE.search(n): return False
    if n.startswith(MOVE_PREFIX): return True
    return any(n.startswith(k) for k, _ in CHAR_SPECIALS.get(char, []) + CHAR_SUPERS.get(char, []) + CHAR_NORMALS.get(char, []))




def _same_move(a, b):
    """True when action b is a later part of move a (its landing or recovery), not a new move: SPA_SYORYU_START -> SPA_SYORYU_END.
    Before 2026-12-10 a block punish window ended at that change, so a DP's landing (where punishes hit) fell outside it."""
    if not a or not b: return False
    if a == b: return bool(MV.is_part(b))   # two later parts in a row share the name (Marisa's 5[HP] 609, 610); it read as a new press (T-219)
    parts = {'START', 'END', 'LOOP', 'LAND', 'LANDING', 'RECOVERY', 'FALL', 'MISS', 'PART'}   # PART: movelabels' later parts (T-219); MISS: a super's blocked / whiffed recovery (Guile SA3, 2026-12-11)
    split = lambda n: [t.upper() for t in n.split('_') if t.upper() not in parts and not t.isdigit()]   # case-insensitive: Guile's SPA_SOMERSAULT_Start -> _End (2026-12-11)
    sa, sb = split(a), split(b)
    # SPA_SYORYU_START_OD -> SPA_SYORYU_END_OD; a variant can land into the plain landing: SPA_SYORYU_START_FUNJIN_OD -> SPA_SYORYU_END_OD
    return sa[:2] == sb[:2] and set(sb) <= set(sa) and any(t.upper() in parts for t in b.split('_'))


def move_family(n):
    """A move's family, so a special's _LAND / _END recovery isn't read as a new action (SPA_SYORYU_END -> SPA_SYORYU)."""
    return re.sub(r'_(START|END|LAND|LAND_EX|Loop|HIT|MISS|AIR|PART|\d+)$', '', re.sub(r'_PART_(L|M|H|OD)$', '_PART', n or ''))


FREE_ACTIONS = ('ATK_', 'SPA_', 'SA', 'CAA', 'NG', 'DPA', 'BAS_JUMP', 'BAS_DASH', 'DRIVE_RUSH')   # a new action of these: the player chose it
FREE_CANCELS = ('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'DRIVE_RUSH', 'DPA', 'BAS_JUMP', 'BAS_DASH')   # movement: free even as a cancel
LATER_PART = {'END', 'LAND', 'LANDING', 'LOOP', 'HIT', 'MISS', 'FALL', 'RECOVERY', 'PART'}   # a word of the raw name that says: a later part, never a press
STANCE = 'ATK_S_'   # Alex's Prowler, Chun-Li's Serenity Stream: a stance has no let-go point, so what is done out of it is a new action


def chosen_action(n, char=None):
    """True when the raw name n can be a new action the player chose, for attacker_free (T-266): the game's prefixes (FREE_ACTIONS), a
    super jump, or any other name the package knows as one of char's moves (is_move: Ed's KILLSTEP_F, Ken's KK_LK_FUNJIN, E. Honda's
    S_Headbutt_*, Jamie's SPA1_*, M. Bison's HEADPRESS_START, Ingrid's 214P_*). Not a move's later part (LATER_PART), whatever its prefix."""
    if any(t.upper() in LATER_PART for t in (n or '').split('_')): return False
    return n.startswith(FREE_ACTIONS) or is_super_jump_start(n) or is_move(n, char)


def action_family(n):
    """The move a raw name belongs to, all its versions, parts and follow-ups alike: 'rolling' for SPA_ROLLING_H_START and
    SPA_ROLLING_B_H_Loop, 'headpress', 'saa_2', 's_headbutt', 'atk_8mp' for ATK_8MP and ATK_8MP_MP."""
    b = special_base(n)
    if b: return b.lower()
    t = (n or '').lower().split('_')
    return '_'.join(t[:2]) if len(t[0]) <= 3 else t[0]


def let_go(x):
    """Whether an action had let go by the frame x (its action frame reached margin_frame): True / False, or None when it has no
    let-go point of its own (margin_frame == end_frame: a stance, a loop, a part running into the next) or the capture doesn't say."""
    af, mf, ef = x.get('action_frame'), x.get('margin_frame'), x.get('end_frame')
    return None if None in (af, mf, ef) or mf >= ef else af >= mf - 1


def still_busy(cur, n, px, char=None):
    """The move cur, whose running part has no let-go point (its last frame px), goes on into n: a later part or a follow-up, so its player
    isn't free yet (Blanka Ball's bounce, Ken's fall out of his level 2, M. Bison's dive out of the Head Press). False out of a stance, when
    cur is no move (a jump, a wake-up), and when the part ran to its end and n is another move."""
    if (cur or '').startswith(STANCE) or n.startswith(STANCE) or not is_move(cur, char): return False
    af, ef = px.get('action_frame'), px.get('end_frame')
    return None in (af, ef) or af < ef - 1 or action_family(n) == action_family(cur)


def attacker_free(fr, a, k_hit, raw, limit=400, char=None):
    """The attacker's first free frame index after their hit at frame index k_hit, for knockdown advantage (hits.kd_adv and
    shotokan/safejump.py's knockdowns.kd_adv, one rule for both). raw(j) = the attacker's raw action name at frame index j; char = their
    character, whose own move names count too (chosen_action).
    Free: a movement state or a guard state (DEF), or a new action the attacker chose. When the previous action had let go (let_go), any
    chosen action is new, the same move again too (Kimberly's Sprint after a Sprint follow-up, a second fireball). When it has no let-go
    point, the new one is a later part or a follow-up and the attacker still busy (still_busy). Before its let-go it is a cancel: the
    attacker is locked into the new move until that one lets go in turn; a cancel into movement (Drive Rush, Drive Parry, a jump or
    dash) is free.
    2026-12-16 (Full review of 88CEMEJLD, G1 R3 @77): before, any new action was free, so Ryu's 2HP cancelled into a Hashogeki
    that whiffed on the falling M. Bison read +73; Ryu was free 19 frames before M. Bison. T-266 (2026-12-27): only the prefixes counted
    as chosen, so Ed's Heavy Psycho Blitz read +9 before a Kill Rush and +40 before anything else, and a repeated move read as its own
    recovery; and a later part with another name read as free (Ken's level 2 +109 for +36).
    A part that began after the let-go and runs into another move was that move's start under a wrong name (Blanka's Wild Hunt begins on
    an action the game calls SPA_ROLLING_H_LAND): free on its first frame.
    None when the round ends first or no free frame within `limit` frames."""
    cur, late = raw(k_hit), None   # late: the frame a later part began on although the move had let go
    for j in range(k_hit + 1, min(len(fr), k_hit + limit)):
        if fr[j]['round'] != fr[k_hit]['round']: return None
        x, px = fr[j][a], fr[j - 1][a]
        if x.get('act_st_name') in MOVE_STATES or x.get('act_st_name') == 'DEF': return j   # guarding (a proximity guard) is free
        go, again = let_go(px), x.get('use_start')   # use_start (label_capture): a new use, whatever its name (T-214)
        if x.get('action_id') == px.get('action_id') and not again:
            if not go or (x.get('action_frame') or 0) >= px['action_frame']: continue
            again = True   # the same action from its start again after its let-go
        n = raw(j)
        if not again and not (chosen_action(n, char) and (go is not None or not still_busy(cur, n, px, char))):
            if late is not None and go is None and chosen_action(n, char) and action_family(n) != action_family(cur): return late
            late = j if go else None
            cur = n; continue   # the move's own recovery / landing part or a follow-up out of it, or a state that isn't a choice
        if go is not False or n.startswith(FREE_CANCELS) or is_super_jump_start(n): return j
        cur, late = n, None   # cancelled into n: not free until n lets go
    return None


def first_choice(fr, a, k_hit, ka, raw, char=None):
    """The frame from which what the attacker does is a choice after their hit: the first free frame ka (attacker_free), or before it a
    follow-up they chose out of a move that keeps them busy (Cammy's Slicer out of a Hooligan, Rashid's j.HK out of Wing Stroke). For the
    first oki choice of shotokan/safejump.py: such a follow-up is their meaty although they were never free before it (T-266). None when
    ka is None (never free: the round ended) and there was no such follow-up."""
    cur = raw(k_hit)
    for j in range(k_hit + 1, len(fr) if ka is None else ka):
        x, px = fr[j][a], fr[j - 1][a]
        if fr[j]['round'] != fr[k_hit]['round']: break
        if x.get('action_id') == px.get('action_id') and not x.get('use_start'): continue
        n = raw(j)
        if let_go(px) is None and chosen_action(n, char) and action_family(n) != action_family(cur): return j
        cur = n
    return ka


def kept_busy(fr, a, k_hit, ka, raw, char=None):
    """True when the attacker went from their hit into another move before they were free on frame ka (attacker_free): a cancel that
    locked them, or a follow-up out of a move that keeps them busy (Swing Combination into a Hooligan). The advantage is what they
    really had, but it is that choice's number, not the hitting move's: hits.kd_busy and knockdowns.kd_busy, and everything that
    pools the advantage per move or route leaves these out (T-266)."""
    move = pretty(raw(k_hit), char)
    for j in range(k_hit + 1, ka):
        x, n = fr[j][a], raw(j)
        if x.get('action_id') == fr[j - 1][a].get('action_id') and not x.get('use_start'): continue
        if chosen_action(n, char) and not n.startswith('BAS_') and pretty(n, char) != move: return True
    return False


def hit_before_free(fr, a, k_hit, ka):
    """True when the attacker was hit or thrown after their own hit and before they were free on frame ka: how long that lasted says
    nothing about the advantage. Not a trade (hit on the same frame or the next)."""
    down = lambda j: fr[j][a].get('act_st_name') in ('DAMAGE', 'HOLD')
    return any(down(j) and not down(j - 1) for j in range(k_hit + 2, ka))


FLASH_MOVES = ('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'DRIVE_RUSH', 'SA', 'CAA')   # their start stops the other player: Drive Rush 9-10 frames, supers 50+


def out_of_wakeup(fr, k, side):
    """True when the move `side` hits with at frame index k was started out of a wake-up (T-255): back over the move's frames (it can
    change action on the way: a super's flash, a Drive Reversal), then GETUP within the 6 frames before it, wake_ups' reversal window."""
    j = min(k, len(fr) - 1)
    while j > 0 and fr[j][side].get('act_st_name') in ATTACK_STATES: j -= 1
    return any(fr[i][side].get('act_st_name') == 'GETUP' and fr[i]['round'] == fr[k]['round'] for i in range(max(0, j - 6), j + 1))


def flash_frames(fr, side, lo, hi, raw):
    """How many frame indexes in (lo, hi] the other player stood still for `side`'s Drive Rush or super flash (T-248): same
    action, action frame and place as the frame before, no hitstop, while side's move runs. The screen freeze is no time for
    anyone, so an advantage counted across it leaves these out. raw(j) = side's raw action name at frame index j."""
    o, n = ('p2' if side == 'p1' else 'p1'), 0
    for j in range(max(1, lo + 1), min(len(fr), hi + 1)):
        y, py, x, px = fr[j][o], fr[j - 1][o], fr[j][side], fr[j - 1][side]
        if (y.get('hitstop') or 0) or (x.get('hitstop') or 0) or fr[j]['round'] != fr[j - 1]['round']: continue
        n += (all(y.get(c) == py.get(c) for c in ('action_id', 'action_frame', 'posX', 'posY'))
              and x.get('action_frame') != px.get('action_frame') and raw(j).startswith(FLASH_MOVES))
    return n


def is_armor_absorb(fr, fidx, h):
    """True when the capture hit h landed on armor (2026-12-16, Full review of 88CEMEJLD: Ryu's Hashogeki on M. Bison's Drive
    Impact was a clean hit for 0 and a lethal chance). The capture marks no armor flag; an absorbed hit is a logged hit with
    no combo damage after which the victim never enters DAMAGE / HOLD or hitstun (this frame and the next 3) and keeps
    running their own move: Drive Impact, E. Honda's OD Sumo Headbutt, Alex's Heavy Lariat, armored 5HP holds. 37 of 9,795
    sampled hits (0.4%), every one on armor."""
    if h.get('attacker_combo_damage'): return False
    k = fidx.get(h.get('frame')); v = h.get('victim')
    if k is None or v not in ('p1', 'p2'): return False
    return not any(fr[j][v].get('act_st_name') in ('DAMAGE', 'HOLD') or (fr[j][v].get('hitstun') or 0) > 0
                   for j in range(k, min(len(fr), k + 4)))


def block_punish_windows(fr, names, side_name, side_char, other, rid):
    # ---- block punish windows: each time a player leaves blockstun while the attacker is still recovering from the move
    # they blocked, by 5 frames or more (frames measured from the capture: blockstun end -> attacker free / new action).
    # A move restarted before the blockstun ended (5MK into 5MK, chained jabs) is a frame trap, not a window. Range is the
    # distance between the players when the defender is free: 'close' is in reach of a 4-5f button, 'mid' needs a long
    # button, 'far' (fireballs, spaced limbs) isn't a block punish at all. The reference block advantage (block_adv: our
    # measured move_frames.json, else Capcom's, else the wiki's; T-188) confirms the measured value when it has the move.
    # 2026-12-16 (punish starter chosen vs best available, shog): a punished window's advantage is measured too. The punish
    # cuts the attacker's recovery short, so the frame they would have been free is never seen; the capture's margin_frame
    # (the action frame at which the current action lets go) minus action_frame gives the frames left. A move in parts (a DP
    # rising, then its landing) shows margin_frame == end_frame on the parts that run into the next one, so the count is taken
    # on the first frame from the window start where the attacker is in a part with margin_frame < end_frame (the last part):
    # frames left = (that frame - window start) + (margin_frame - action_frame). On 248 completed windows in 150 captures this
    # equals the measured advantage in 236 (95%); on punished windows it finds the last part in 194 of 196. No such frame before
    # the hit -> adv stays None (the punish step falls back to the wiki's). adv_src: 'recovery' (seen recovering), 'margin'
    # (from margin_frame), None. reach_dist: per frame from the window start, the centre distance from the defender (where they
    # stood when free) to the attacker, None while the attacker is airborne; up to the hit for a punished window (the punish
    # moves the attacker after that), capped at REACH_FRAMES. hit_frame: the capture frame ('i') of the punish's first hit,
    # for linking the window to its combo (the hits row whose first hit is that frame).
    import shared_core_turns   # ref_block
    from shotokan.gamestate import fight_over
    punish_windows = []; patch = shared_core_turns.replay_patch(rid)
    FREE_ST = MOVE_STATES | JUMP_STATES | {'PARRY', 'DEF'}
    for side in ('p1', 'p2'):
        o = other[side]; s0 = None
        for k in range(1, len(fr)):
            if fr[k].get('fight_st') != 4: s0 = None; continue
            b0, b1 = fr[k - 1][side].get('blockstun') or 0, fr[k][side].get('blockstun') or 0
            if b1 > 0 and b0 == 0: s0 = k
            if not (b0 > 0 and b1 == 0) or s0 is None or fr[k][side].get('act_st_name') == 'DAMAGE': continue
            x = fr[k][o]; aid = x.get('action_id'); ost = x.get('act_st_name')
            if ost in FREE_ST or ost in ('DAMAGE', 'HOLD', 'GETUP', 'DOWN') or ost in JUMP_STATES: continue
            def _part(a0, a1):   # a1 is a later part of the move a0 (a new action id under the same name, or _same_move)
                n0, n1 = mname(names, o, a0), mname(names, o, a1)
                return bool(n0) and (n0 == n1 or _same_move(n0, n1))
            # a move whose action id changes under the same name mid-blockstun is still the same move (Manon SA1 Arabesque,
            # SAA_01 1200 -> 1201; 2026-12-16, set 65MXMJBX7: its window was skipped and the 3,071 punish of it never counted)
            if any(fr[j][o].get('use_start')   # the same move done again (T-214: two Flickers in a row share a name)
                   or (fr[j][o].get('action_id') != fr[j - 1][o].get('action_id') and not _part(fr[j - 1][o].get('action_id'), fr[j][o].get('action_id')))
                   or (fr[j][o].get('action_id') == fr[j - 1][o].get('action_id') and (fr[j][o].get('action_frame') or 0) < (fr[j - 1][o].get('action_frame') or 0))
                   for j in range(s0 + 1, k + 1)):
                continue   # cancelled or restarted during the blockstun
            e = None; hit = False; cur = aid
            for j in range(k, min(len(fr), k + 150)):
                y = fr[j][o]; st = y.get('act_st_name')
                if st == 'DAMAGE' or (y.get('hitstun') or 0) > 0: e = j; hit = True; break
                if (fr[j][side].get('blockstun') or 0) > 0: break   # blocked something again (a projectile, a second hit)
                if j > k and y.get('use_start'): e = j; break   # a second one: the first is over (T-214)
                if st not in FREE_ST and y.get('action_id') != cur and _part(cur, y.get('action_id')):
                    cur = y.get('action_id'); continue   # the move's own landing / recovery part (SPA_SYORYU_START -> SPA_SYORYU_END, 2026-12-10)
                if st in FREE_ST or y.get('action_id') != cur or (j > k and (y.get('action_frame') or 0) < (fr[j - 1][o].get('action_frame') or 0)):
                    e = j; break
            if e is None or (not hit and fight_over(fr[e])): continue   # the round was over before the attacker was free: no window (T-195)
            # frames the attacker's animation stood still (same action, same action_frame) don't count: a Drive Rush out of a
            # Drive Parry froze M. Bison's 5MK recovery for 10 frames, so a -3 (wiki, on block) read -13 (88CEMEJLD G1 R1 @93, 2026-12-16)
            frozen = sum(1 for j in range(k, e) if fr[j][o].get('action_id') == fr[j - 1][o].get('action_id')
                         and fr[j][o].get('action_frame') is not None and fr[j][o].get('action_frame') == fr[j - 1][o].get('action_frame'))
            adv = None if hit else -(e - k - frozen)
            if adv is not None and adv > -5: continue
            adv_src = None if hit else 'recovery'
            adv_m = None
            if hit:   # frames the attacker had left, from margin_frame on the move's last part (2026-12-16)
                for j in range(k, e):
                    y = fr[j][o]; mf, ef, af = y.get('margin_frame'), y.get('end_frame'), y.get('action_frame')
                    if mf is None or ef is None or af is None: break
                    if mf < ef: adv_m = -((j - k) + (mf - af)); break
            rd = []
            for j in range(k, min(len(fr), k + REACH_FRAMES, e + 1 if hit else k + REACH_FRAMES)):
                if not hit and fight_over(fr[j]): break
                y = fr[j][o]
                rd.append(None if (y.get('posY') or 0) > 0.3 else round(abs((fr[k][side].get('posX') or 0) - (y.get('posX') or 0)), 2))
            res, act = ('punished', None) if hit else (None, None)
            if not hit:
                for j in range(k, e + 1):
                    st = fr[j][side].get('act_st_name')
                    if st == 'DAMAGE': res = 'got hit'; break
                    if st in ('ATCK', 'SPECIAL', 'SUPER', 'THROW'):
                        res = 'pressed, no hit'; act = pretty(mname(names, side, fr[j][side].get('action_id')), side_char[side]); break
                    if st == 'PARRY': res = 'drive parry'; break
                    if st in JUMP_STATES: res = 'jumped'; break
                    if st in ('DASH', 'KDASH'): res = 'dashed'; break
                res = res or 'held / walked'
            dist = abs((fr[k][side].get('posX') or 0) - (x.get('posX') or 0))
            # T-188: `wiki` is the reference value (measured > Capcom > wiki, block_adv); the field keeps its name (wiki_adv)
            # or the move id's own measured value when the label has none and this window doesn't contradict it (T-192, ref_block)
            move = pretty(mname(names, o, aid), side_char[o])
            wiki = shared_core_turns.ref_block(block_adv, side_char[o], move, aid, patch, adv_m if hit else adv, turn=False)
            check = punish_check(wiki, adv)
            if hit and wiki is not None and wiki > -5: continue
            if hit and adv_m is not None: adv, adv_src = adv_m, 'margin'   # after `check`, which judges the seen recovery only
            punish_windows.append(dict(game_id=rid, round=fr[k]['round'] + 1, round_timer=fr[k]['round_timer'], defender=side_name[side], attacker=side_name[o],
                                       move=move, adv=adv, distance=round(dist, 2), range=('close' if dist <= PUNISH_CLOSE else 'mid' if dist <= PUNISH_MID else 'far'),
                                       result=res, action=act, wiki_adv=wiki, check=check, adv_src=adv_src, reach_dist=rd,
                                       attacker_char=side_char[o], defender_char=side_char[side], hit_frame=fr[e]['i'] if hit else None,
                                       # T-106: the defender's Drive on the first free frame (0 in burnout): a raw Drive Rush in needs a bar
                                       defender_drive=0 if fr[k][side].get('burnout') else fr[k][side].get('drive')))
    return punish_windows


def punish_check(ref, adv):
    """A block-punish window's check_note: the reference block advantage (block_adv: measured > Capcom > wiki, T-188) against
    the advantage measured in the capture (None: the recovery wasn't seen). 'unverified' (no reference), 'wiki -5' (no
    measured value), else 'ok' (within 3 frames) / 'later hit blocked' (measured less minus: multi-hit and late-blocked moves
    such as DPs and OD specials measure less minus than the first-hit value; the window is still real) / 'wiki disagrees',
    with ' (wiki -5)'. The words keep 'wiki' whatever the source (T-188): the web repo's publish scrub strips '(wiki N)' /
    'wiki N' (T-179) and its validate() refuses any other number, and the API's counting rule leaves 'wiki disagrees' out."""
    if ref is None: return 'unverified'
    if adv is None: return 'wiki %+d' % ref
    return ('ok' if abs(ref - adv) <= 3 else 'later hit blocked' if ref < adv else 'wiki disagrees') + ' (wiki %+d)' % ref


LINK_SLACK = 3   # frames: a combo's first hit may be logged a frame or two from the frame the victim shows hitstun


def link_punish_windows(pw, starts, fidx):
    """Pair each punished block punish window with the combo that punished it (2026-12-16). starts: (capture frame 'i' of a
    combo's first hit, attacker name, payload) for every combo of the game. A window pairs with the defender's combo whose
    first hit is nearest its hit_frame, within LINK_SLACK frames. Yields (window, payload)."""
    by = {}
    for f, att, pay in starts:
        if f in fidx: by.setdefault(att, []).append((fidx[f], pay))
    for w in pw:
        if w.get('hit_frame') is None or w['hit_frame'] not in fidx: continue
        ke = fidx[w['hit_frame']]
        c = [(abs(kk - ke), n, pay) for n, (kk, pay) in enumerate(by.get(w['defender'], ())) if abs(kk - ke) <= LINK_SLACK]
        if c: yield w, min(c, key=lambda t: t[:2])[2]


def load_capture(path):
    """A capture file, plain (.json) or gzip-compressed (.json.gz)."""
    if path.endswith('.gz'):
        import gzip
        with gzip.open(path, 'rt', encoding='utf-8') as f:
            return json.load(f)
    return json.load(open(path, encoding='utf-8'))


def lethal_burnout_at(fr, side, n):
    """True when the burnout starting at frames[n] starts inside the player's own combo and that combo kills (the opponent is
    in hitstun from the burnout until their HP hits 0, in the same round): spending everything for lethal isn't counted as a
    burnout. Shared by analyze() (events 'lethal burnout') and shotokan/burnout.py (burnout_events.lethal), 2026-12-16."""
    # (2026-11-30: a super's cinematic holds the victim in HOLD, not DAMAGE, and can run past 6 s, so HOLD counts as
    #  still in the combo and the window is 15 s; combos ending in a super that killed were counted as burnouts before)
    o = 'p2' if side == 'p1' else 'p1'
    busy = ('DAMAGE', 'HOLD')
    if not any(fr[j][o].get('act_st_name') in busy for j in range(n, min(len(fr), n + 10))): return False
    for j in range(n, min(len(fr), n + 900)):
        if fr[j]['round'] != fr[n]['round']: return False
        if fr[j][o]['hp'] <= 0: return True
        if j > n + 10 and fr[j][o].get('act_st_name') not in busy and fr[j][o]['hp'] > 0: return False
    return False


# Special-move name styles (T-109 / T-112, shog 2026-12-17, K6 / Y1-Y4): the OD pass (Drive drain) and the strength-from-input
# pass in label_capture read a name as a special through special_split(), one rule for every style the game uses:
#   SPA_      SPA_<NAME>_...     most characters (SPA_CANNONSPIKE_H, SPA_4_L_Start)
#   SPA<n>    SPA<digit>_...     Jamie (SPA1 Swagger Step, SPA2_P Freeflow Strikes, SPA3_L_Start Arrow Kick, SPA6_L Bakkai)
#   ATK_SPA_  ATK_SPA_<NAME>_... Yasmine (ATK_SPA_236P_01_L Daloy ng Tubig), Terry (ATK_SPA_SP1_* Rising Tackle)
#   SP_       SP_<nn>_...        Ed (SP_01_PsychoFlicker_Start)
# Before T-109 both passes read only SPA_, so no Jamie special had a strength or a real OD, Yasmine's OD Daloy ng Tubig read
# '(L)' (its own action ids, named like L), Terry's OD Rising Tackle and Ed's OD Psycho Flicker read plain.
SPECIAL_STYLES = (('ATK_SPA_', re.compile(r'(ATK_SPA_)(.+)$')), ('SPA_', re.compile(r'(SPA_)(.+)$')),
                  ('SPA<n>', re.compile(r'(SPA)(\d.*)$')), ('SP_', re.compile(r'(SP_)(.+)$')))
# names whose _EX is the game's enhanced version, not OD (no Drive spent): Jamie's rekka (T-109). OD there still comes from
# the Drive drain (enhanced OD: SPA2_EX_P -> SPA2_EX_P_OD, 'Freeflow Strikes (enhanced) (OD)').
ENHANCED_EX = {'Jamie': ('SPA2_EX',)}
# names whose _EX is neither OD nor enhanced, only part of the game's motion name: Terry's SPA_SP4_EX_1_2 is LP Quick Burn and
# OD Quick Burn alike (T-135; 'Burning Knuckle (Quick Burn)' since T-140), so the Drive drain decides OD there, as for any
# special, and the input gives the LP its strength
NAME_EX_NOT_OD = {'Terry': ('SPA_SP4_EX',)}


def label_signature(char):
    """A short hash of the tables that name char's moves (T-140): its CHAR_NORMALS / CHAR_SPECIALS / CHAR_SUPERS entries,
    its ENHANCED_EX / NAME_EX_NOT_OD prefixes and the shared SPECIALS / SUBMOVES lists. capture_extras stores it per game,
    so a label change for one character redoes that character's games (T-78's and T-127's relabels left press_outcomes /
    fireball_rushes on the old names until --force). A change to the naming passes themselves (pretty(), label_capture)
    still needs a capture_extras.VERSION bump."""
    import hashlib
    parts = (CHAR_NORMALS.get(char, []), CHAR_SPECIALS.get(char, []), CHAR_SUPERS.get(char, []), ENHANCED_EX.get(char, ()),
             NAME_EX_NOT_OD.get(char, ()), SPECIALS, sorted(SUBMOVES.items()), MV.signature(char))
    return hashlib.sha1(repr(parts).encode('utf-8')).hexdigest()[:10]
# an _EX after a list of two or more strengths is shared by them, not OD by name: Terry's ATK_SPA_SP1_M_H_EX_START is the M, H
# and OD Rising Tackle (only the OD one drains 2 bars), so the drain decides (Y4)
SHARED_EX = re.compile(r'_[LMH](_[LMH])+_EX(?=_|$)')


def special_split(n):
    """(prefix, core) when the raw name n is a special in one of SPECIAL_STYLES, else (None, None):
    'SPA_CANNONSPIKE_H' -> ('SPA_', 'CANNONSPIKE_H'), Jamie's 'SPA2_P' -> ('SPA', '2_P'), 'ATK_SPA_236P_01_L' -> ('ATK_SPA_', '236P_01_L')."""
    for _, rx in SPECIAL_STYLES:
        m = rx.match(n or '')
        if m: return m.group(1), m.group(2)
    return None, None


def special_base(n, letters=False):
    """The special's family token, which strengths and OD chains are grouped by: SPA_ style the core's first token
    ('CANNONSPIKE'; letters=True: letters only, so None for 'SPA_4_...', the OD chain's rule since 2026-11), other styles
    the prefix with it ('SPA2', 'ATK_SPA_236P'; SP_ two tokens, 'SP_01_PsychoFlicker'). None when n is not a special.
    letters=True keeps a number inside the token (T-219): JP's and Alex's SPA_SP1_ / SPA_SP2_ all read 'SP' before, so an OD
    one made the next special OD too."""
    pre, core = special_split(n)
    if pre is None: return None
    if letters and pre == 'SPA_': m = re.match(r'[A-Za-z][A-Za-z0-9]*', core)
    elif pre == 'SP_': m = re.match(r'[A-Za-z0-9]+_[A-Za-z0-9]+|[A-Za-z0-9]+', core)   # Ed: SP_01_PsychoFlicker vs SP_01_PsychoAnchor
    else: m = re.match(r'[A-Za-z0-9]+', core)
    if not m: return None
    return m.group(0) if pre == 'SPA_' else pre + m.group(0)


def special_family(n, char=None):
    """special_base, or '~' + the prefix of a special in OTHER_SPECIALS; None when n is neither. The '~' keeps M. Bison's Shadow Rise
    (HEADPRESS_*) apart from the Head Press done out of it (SPA_HEADPRESS_K): two moves, each with its own Drive cost."""
    return special_base(n) or next(('~' + p for p in OTHER_SPECIALS.get(char, ()) if (n or '').startswith(p)), None)


def became_od(fr, s, k, is_od):
    """The special started at frame k turned into another id within OD_SWITCH frames, one the move id map knows as OD: the
    second button of an OD came a frame late. The Drive goes after the switch, so it was paid by that id (T-290)."""
    was = fr[k][s]['action_id']
    for j in range(k + 1, min(len(fr), k + OD_SWITCH + 1)):
        a = fr[j].get(s)
        if not a or a.get('act_st_name') != 'SPECIAL' or fr[j].get('round') != fr[k].get('round'): return False
        if a.get('action_id') != was: return is_od(a['action_id'])
    return False


def enhanced_name(n, char=None):
    return any((n or '').startswith(p) for p in ENHANCED_EX.get(char, ()))


def od_name(n, char=None):
    """True when the raw name itself says OD: _OD, or _EX unless that _EX is an enhanced version (ENHANCED_EX) or shared by
    several strengths (SHARED_EX)."""
    if re.search(r'_OD(_|$)', n or ''): return True
    if any((n or '').startswith(p) for p in NAME_EX_NOT_OD.get(char, ())): return False
    return bool(re.search(r'_EX(_|$)', n or '')) and not enhanced_name(n, char) and not SHARED_EX.search(n)


def strip_strength(n):
    """The name without its strength tokens (_L / _M / _H, and a shared _M_H_EX list): the base the OD and strength passes
    put their own label on."""
    return re.sub(r'_(L|M|H)(?=_|$)', '', SHARED_EX.sub('', n))


def _actionids():
    """shotokan.actionids (the per-patch move id map, T-114 / T-117), or None where the package isn't importable."""
    try:
        from shotokan import actionids
        return actionids if actionids.load() else None
    except Exception:
        return None


def map_strength_names(char, aid=None):
    """The special names that come in strengths for char, from the move id map (T-192, 2026-12-23; shotokan/actionids.py,
    tools\\frame_data\\action_ids.json, every patch in it): a raw name without its _L / _M / _H (strip_strength) counts when
    its ids are pinned (status pure) to two or more different strengths by the Classic input vote. Separate ids per strength
    are the game's own sign that the move has strengths, whatever its animation name says (Elena's Spinning Scythe plays
    SPA_00_SPIN_SYTHE at every strength, ids 0920-0922 L / M / H). A follow-up, stance move or command grab that plays one id
    whatever the button (status shared), or whose ids all vote one strength, never counts. Empty without the map."""
    aid = _actionids() if aid is None else aid
    if not aid or not char: return frozenset()
    seen = C.defaultdict(set)
    for pv, p in (aid.load().get('patches') or {}).items():
        for i, e in ((p or {}).get(char) or {}).items():
            n = MV.name_of(char, int(i), e.get('name'), pv) or ''   # T-219
            if e.get('status') == 'pure' and e.get('strength') in ('L', 'M', 'H') and special_split(n)[0] and not od_name(n, char):
                seen[strip_strength(n)].add(e['strength'])
    return frozenset(k for k, v in seen.items() if len(v) >= 2)


PHASE = re.compile(r'_(LOOP|LAND|END|HIT)(_|$)', re.I)   # a later part of a special (Blanka's SPA_ROLLING_F_Loop_CR)


def map_one_version(char, aid=None):
    """(names, families) the move id map knows as one version whatever the button for char (T-192, second part, 2026-12-23),
    which label_capture's capture-derived fallback therefore never labels. An id the Classic votes split over several
    strengths (status shared, on any patch) is one version: any two punches play A.K.I.'s Sinister Slide
    0990, and every punch plays Blanka's Electric Thunder 0926. families: the special_base tokens with such an id and no
    name in map_strength_names (the whole special, its follow-ups and phases with it). names: such a name inside a family
    that does come in strengths (Ken's Quick Dash Shoryuken SPA_SYORYU_START_FUNJIN), its later phases excepted (PHASE). A
    shared id under a name that has pinned ones too (Chun-Li's Spinning Bird Kick 0944) isn't listed: that special comes in
    strengths. Checked family by family against the frame data: none lists L / M / H of its own but Elena's Lynx Whirl (its
    0956 starts vote LP and MK, so the press can't say) and Jamie's Freeflow Kicks, which the starter decides (carried).
    Empty without the map."""
    aid = _actionids() if aid is None else aid
    if not aid or not char: return frozenset(), frozenset()
    in_str = map_strength_names(char, aid)
    str_fams = {special_base(k) for k in in_str}
    names, fams = set(), set()
    for pv, p in (aid.load().get('patches') or {}).items():
        for i, e in ((p or {}).get(char) or {}).items():
            n = MV.name_of(char, int(i), e.get('name'), pv) or ''   # T-219
            if e.get('status') != 'shared' or not special_split(n)[0] or od_name(n, char) or strip_strength(n) in in_str: continue
            if special_base(n) not in str_fams: fams.add(special_base(n))
            elif not PHASE.search(n): names.add(strip_strength(n))
    return frozenset(names), frozenset(fams)


# Follow-ups whose own button picks them (T-192, second part, 2026-12-23): they never take the starter's strength. The button
# is in the name (Kimberly's SPA_Hayagake_LP, Elena's SPA_03_MP_2 / SPA_03_LP2 / SPA_03_HP2: the numbered ones were missed
# before), or the name has to be listed: Yasmine's Mukha ng Langit > Ulan / Kulog / follow-up (SPA_236K_ATK_P / _ATK / _ATK2).
# Later phases of a start (Cannon Spike's rise and landing) and follow-ups the starter's strength decides (Jamie's Freeflow,
# Marisa's Dimachaerus) carry it as before.
BUTTON_FOLLOWUP = re.compile(r'_[LMH][PK]\d*(_|$)')
BUTTON_FOLLOWUPS = {'Yasmine': ('SPA_236K_ATK',)}


def button_followup(n, char=None):
    """True when the raw special name n is a follow-up picked by its own button (BUTTON_FOLLOWUP, BUTTON_FOLLOWUPS)."""
    return bool(BUTTON_FOLLOWUP.search(n or '')) or any((n or '').startswith(p) for p in BUTTON_FOLLOWUPS.get(char, ()))


def strength_split(n):
    """('SPA_CANNONSPIKE', 'H', '') for a special's raw name with an _L / _M / _H in it, else None."""
    pre, core = special_split(n)
    m = re.match(r'(.+?)_(L|M|H)(_.*)?$', core) if pre else None
    return (pre + m.group(1), m.group(2), m.group(3) or '') if m else None


def name_strengths(names):
    """{name before the strength ('SPA_CANNONSPIKE', 'SPA3', 'ATK_SPA_236P_01'): {'L', 'M', 'H'} seen} over raw names."""
    out = C.defaultdict(set)
    for v in names:
        m = strength_split(v)
        if m: out[m[0]].add(m[1])
    return out


def list_name(n, strengths, od=False, char=None):
    """The raw name as the labelling's first passes leave it: an OD special gets _OD, and an _L / _M / _H the move list has
    alone (name_strengths) goes."""
    if od and special_split(n)[0] and not od_name(n, char): return strip_strength(n) + '_OD'
    m = strength_split(n)
    return m[0] + m[2] if m and len(strengths[m[0]]) == 1 and not SHARED_EX.search(n) else n


def strength_rule(char, strengths, names, aid=None):
    """in_strengths(raw name, special_base): whether the special comes in strengths for char (T-192; the one place it is
    written: label_capture and the measured frame values' labels, shotokan/moveframes.py, both read it). strengths:
    name_strengths of the move list; names: the move list's names as the labelling has them (OD ones marked). aid: the
    actionids module (or anything with its load()); None: no map, the names decide."""
    has_str = {special_base(k) for k in strengths if special_base(k)}
    has_str |= {special_base(v) for v in names if special_base(v) and re.search(r'_(L|M|H|EX|OD)(_|$)', special_split(v)[1])}
    str_names = map_strength_names(char, aid) if aid else frozenset()
    one_names, one_fams = map_one_version(char, aid) if aid else (frozenset(), frozenset())
    # a name the move list itself gives in 2+ strengths comes in strengths whatever the votes (Ingrid's SPA_214P_M /
    # _H_Stock1; Cammy's SPA_CANNONSTRIKE, the airborne part of SPA_CANNONSTRIKE_L_START / _M_START / _H_START)
    listed = {k for k, v in strengths.items() if len(v) > 1}
    listed |= {strip_strength(v) for v in names if strength_split(v) and strength_split(v)[0] in listed}

    def in_strengths(n, b):
        k = strip_strength(n)
        return k in str_names or (b in has_str and (k in listed or (k not in one_names and b not in one_fams)))
    return in_strengths


def with_strength_name(n, st):
    """The raw special name with the strength st in it ('SPA_CANNONSPIKE_H_START', 'L' -> 'SPA_CANNONSPIKE_L_START')."""
    m = re.match(r'(.*?)((?:_(?:START|Start|Loop|LOOP|LAND|Land|END|End|CR|AIR|Air))*)$', strip_strength(n))
    return f'{m.group(1)}_{st}{m.group(2)}'


def takes_strength(n, st, char=None):
    """Whether the raw special name n can be shown with the strength st: not a follow-up its own button picks, an OD or
    enhanced name, nor one whose label already says its version ('Sun Flare (H, 1 stock)')."""
    return (not button_followup(n, char) and not od_name(n, char) and not enhanced_name(n, char)
            and pretty(with_strength_name(n, st), char).endswith(f'({st})')   # a known special label
            and not re.search(r'\([^)]*[,/][^)]*\)|\(OD\)', pretty(n, char)))


ED_TAP_FRAMES = 6   # a tapped Ed 5HP leaves SPA_SP5_START after 6 frames; one cut off by then can't be told from a hold


def label_ed_5hp(d, fr, s, nm):
    """Ed's 5HP on side s, in place (T-196, 2026-12-23). Every 5HP starts in SPA_SP5_START: a tap goes into ATK_5HP after 6
    frames (later when the button is let go late), a hold stays in SP5 and hits 39 frames after the press at the
    earliest, 69 on a full hold (its action_frame reads 68 or more either way: the counter jumps to 60 on release, so it is not
    time from the press). Before, the
    press read 'SP5' and a tapped 5HP was never counted as one (sf6.db: 1,313 neutral SP5 presses, no 5HP).
    An SP5 run that goes into ATK_5HP, or is over within ED_TAP_FRAMES, reads 5HP; any other reads 5[HP].
    The tap's start keeps an id of its own (900000 + id, the later-part convention: readers take id % 100000): with ATK_5HP's id, action_frame starting over would read as a
    second press (shared_core_turns). raw_action_id keeps the game's id."""
    held = {int(k) for k, v in nm.items() if v.startswith('SPA_SP5_')}
    tap = {int(k) for k, v in nm.items() if v == 'ATK_5HP'}
    if not held or not tap: return
    for aid in held: nm['%04d' % aid] = 'ATK_5HP_MAX'
    remap, k = {}, 0
    while k < len(fr):
        a = fr[k].get(s) or {}
        if a.get('action_id') not in held: k += 1; continue
        j = k + 1
        while (j < len(fr) and (fr[j].get(s) or {}).get('action_id') in held and fr[j].get('round') == fr[k].get('round')
               and not (fr[j][s]['action_id'] == a['action_id'] and fr[j][s].get('action_frame') == 0 and fr[j - 1][s].get('action_frame'))):
            j += 1   # SP5's own parts (605-613); the first part starting over is a new press
        after = (fr[j].get(s) or {}).get('action_id') if j < len(fr) else None
        if after in tap or j - k <= ED_TAP_FRAMES:
            for f in fr[k:j]:
                aid = f[s]['action_id']; new = 900000 + aid
                nm.setdefault('%04d' % new, 'ATK_5HP')
                f[s]['action_id'] = new; remap[f['i']] = (aid, new)
                f[s]['tap_start'] = ED_TAP_FRAMES   # the whiff windows time the move from here (shared_core_whiffs)
        k = j
    for h in d.get('hits') or []:   # the hit list keeps the game's ids
        for role in ('attacker', 'victim'):
            r = remap.get(h.get('frame')) if h.get(role) == s else None
            if r and h.get(role + '_action_id') == r[0]: h[role + '_action_id'] = r[1]


# Ed's Psycho Flicker, by the game's move ids (T-214, 2026-12-24; 406 Ed captures, 3,464 Flickers). Each strength has its
# own ids: the start (every version plays it), the charge loop, the quick shot's parts and one shot per charge level. A charged
# or OD Flicker that touches the opponent goes on into the pull (raw name PsychoAnchor): 929-933 after a charged one, 956-958
# after OD, never after a quick shot (2,269 of them).
FLICKER_START = {934: 'L', 942: 'M', 950: 'H', 959: 'OD'}
FLICKER_PULL = {i: None for i in range(929, 934)} | {i: 'OD' for i in (956, 957, 958)}   # hit, hit in the air (x2), blocked (Lv2, Lv3); OD the same
FLICKER_IDS = {i: st for a, b, st in ((934, 941, 'L'), (942, 949, 'M'), (950, 955, 'H'), (959, 959, 'OD')) for i in range(a, b + 1)} | FLICKER_PULL
FLICKER_CHARGED = {940, 941, 948, 949, 954, 955}   # the shot of a held button: level 2, level 3 (941, 949, 955 have no name in the move list)
FLICKER_KARA = 3   # frames: one kick's start cut off this soon by the OD start is the OD input's first kick
FLICKER_ID = {(False, 'L'): 7100000, (False, 'M'): 7200000, (False, 'H'): 7300000, (False, 'OD'): 900000,
              (True, 'L'): 7400000, (True, 'M'): 7500000, (True, 'H'): 7600000, (True, None): 7700000}   # + the game's id
THROWN_ID = 8000000   # + the game's id: a frame that isn't the player's own move


def label_ed_flicker(fr, hits, s, nm):
    """Ed's Psycho Flickers on side s, in place, after the OD and strength passes (T-214). One use is one name from its start to its
    end, taken from its move ids: 'Psycho Flicker (L)' quick, '(charged) (L)' when the shot is a charged one (or a charged
    pull follows), whether it touches the opponent or not, '(OD)' from the OD start or pull whatever Drive was left (an OD
    Flicker on under 2 bars read plain). The pull keeps the use's name with _END, a later part (_same_move): never a move.
    A hold that ends without a shot (cancelled into Kill Rush, or hit first) stays the plain strength. The first frame of
    a use gets use_start, which every reader that asks "is this still the same move" checks: two in a row are two moves. While
    Ed is held (HOLD) by a throw or command grab the game plays the grab's own actions on Ed under these ids: no move name.
    Before, the pull read as a move of its own ('Psycho Anchor', with Psycho Spark's -5 on block), a charged Flicker as the
    quick one, and a start whose button the input didn't show as a Flicker without a strength."""
    known = {i for i in FLICKER_IDS if re.search(r'Psycho(Flicker|Anchor)', nm.get('%04d' % i, '')) or (i in (933, 941, 949, 955) and re.fullmatch(r'_?\d*', nm.get('%04d' % i, '')))}
    if not any(i in known for i in FLICKER_START): return
    raw = lambda k: (fr[k].get(s) or {}).get('raw_action_id')
    held = lambda k: (fr[k].get(s) or {}).get('act_st_name') == 'HOLD'
    remap, k = {}, 0

    def rename(j, new, name):
        nm['%04d' % new] = name
        remap[fr[j]['i']] = (raw(j), new); fr[j][s]['action_id'] = new

    while k < len(fr):
        if raw(k) not in known: k += 1; continue
        new = lambda k: raw(k) in FLICKER_START and (not k or raw(k) != raw(k - 1) or (fr[k][s].get('action_frame') or 0) < (fr[k - 1][s].get('action_frame') or 0))
        if held(k) or (raw(k) not in FLICKER_START and k and fr[k].get('round') == fr[k - 1].get('round')):
            # a grab's action, to its end: the state can change to DAMAGE before the id does. Every run without a start is one
            # (32 of 32 on the 406 captures); only at the capture's or a round's first frame can a real one be under way
            r = fr[k].get('round')
            while k < len(fr) and raw(k) in known and fr[k].get('round') == r and (held(k) or not new(k) or raw(k) == raw(k - 1)):
                rename(k, THROWN_ID + raw(k), '_%04d' % raw(k)); k += 1
            continue
        k0 = k; k += 1
        while (k < len(fr) and raw(k) in known and not held(k) and fr[k].get('round') == fr[k0].get('round')):
            if new(k):
                if not (raw(k) == 959 and k - k0 <= FLICKER_KARA and raw(k - 1) in FLICKER_START): break   # the next Flicker
            k += 1
        ids = {raw(j) for j in range(k0, k)}
        st = 'OD' if any(FLICKER_IDS[i] == 'OD' for i in ids) else next((FLICKER_IDS[i] for i in sorted(ids) if FLICKER_IDS[i]), None)
        charged = st != 'OD' and bool(ids & FLICKER_CHARGED or any(i in FLICKER_PULL for i in ids))
        name = 'SP_01_PsychoFlicker' + ('_MAX' if charged else '') + (f'_{st}' if st else '')
        for j in range(k0, k):
            rename(j, FLICKER_ID[charged, st] + raw(j), name + ('_END' if raw(j) in FLICKER_PULL else ''))
        fr[k0][s]['use_start'] = True
    for h in hits:   # the hit list keeps the game's ids; a shot can land on the frame after Ed's action moved on
        for role in ('attacker', 'victim'):
            rid = h.get(role + '_raw_action_id')
            if h.get(role) != s or rid not in known or h.get('frame') is None: continue
            r = next((remap[i] for i in range(h['frame'], h['frame'] - 6, -1) if i in remap and remap[i][0] == rid), None)
            if r: h[role + '_action_id'] = r[1]


OD_SWITCH = 3       # most frames an OD special stays in its L / M / H id before the second button makes it the OD id (T-219)
# specials whose raw names have none of SPECIAL_STYLES' prefixes and that have an OD version (T-290): the late second button reads them too
OTHER_SPECIALS = {'E Honda': ('S_Headbutt', 'HyakuretsuHarite', 'Hyakkan', 'OICHO_Throw'), 'Ingrid': ('214P',), 'M Bison': ('HEADPRESS',)}
OD_EX = re.compile(r'_Ex(_|$)')   # E. Honda's spelling: S_Headbutt_Ex
OLD_PATCH = '0'      # sorts before every patch: actionids.entry answers from the oldest patch in the map (T-219)
HOLD_ID = 7700000    # + the game's id: a part of a held use (movelabels.HOLDS)
TAP_ID = 7600000     # + the game's id: a tap's second part whose id is a move of its own elsewhere (Alex's 977)


def label_holds(fr, hits, s, nm, char):
    """Names each use of the ids several versions of a move share (movelabels.HOLDS, T-219), on side s, in place, after the OD and strength passes. A use whose start goes on into the hold's parts is the held move from its first
    frame to its last ('4[HP] (charged)'), any other the plain one: tapped, or cut off before either shows. The start's frames
    of a tapped normal get tap_start (the frames a tap stays there: the whiff windows time the move from its next part),
    held ones get held (the game's id of the hold's first part: moveframes.py measures the hold under it). A start right
    after a use of the same move gets use_start: a new use."""
    rows = {r[0]: r for r in MV.HOLDS.get(char, ())}
    if not rows: return
    raw = lambda k: (fr[k].get(s) or {}).get('raw_action_id')
    af = lambda k: (fr[k].get(s) or {}).get('action_frame') or 0
    thrown = lambda k: (fr[k].get(s) or {}).get('act_st_name') in ('HOLD', 'DAMAGE')
    same = lambda k: fr[k].get('round') == fr[k - 1].get('round')
    remap, k = {}, 0

    def rename(j, off, name):
        nm['%04d' % (off + raw(j))] = name
        remap[fr[j]['i']] = (raw(j), off + raw(j)); fr[j][s]['action_id'] = off + raw(j)

    while k < len(fr):
        if raw(k) not in rows or thrown(k): k += 1; continue
        start, tap, held, stay, plain, name, st = rows[raw(k)]
        k0 = k; k += 1
        while k < len(fr) and raw(k) == start and same(k) and af(k) >= af(k - 1) and not thrown(k): k += 1
        nxt = raw(k) if k < len(fr) and same(k) and not thrown(k) else None
        if k0 and same(k0) and raw(k0 - 1) in (start,) + tap + held: fr[k0][s]['use_start'] = True
        if nxt in held if held else nxt not in tap and k - k0 > MV.HOLD_STAY:
            for j in range(k0, k): rename(j, HOLD_ID, MV._named(name, st)); fr[j][s]['held'] = nxt if held else start
            while k < len(fr) and raw(k) in held and same(k) and not thrown(k):
                rename(k, HOLD_ID, MV._named(name, st, True)); fr[k][s]['held'] = nxt; k += 1
            continue
        if stay and plain:
            for j in range(k0, k): fr[j][s]['tap_start'] = stay
        if nxt in tap and not MV.is_part(nm.get('%04d' % nxt)):
            while k < len(fr) and raw(k) == nxt and same(k) and not thrown(k): rename(k, TAP_ID, MV._named(plain, st, True)); k += 1
    for h in hits:   # the hit list keeps the game's ids; a hit can land on the frame after the action moved on
        for role in ('attacker', 'victim'):
            rid = h.get(role + '_raw_action_id')
            if h.get(role) != s or h.get('frame') is None: continue
            r = next((remap[i] for i in range(h['frame'], h['frame'] - 6, -1) if i in remap and remap[i][0] == rid), None)
            if r: h[role + '_action_id'] = r[1]


def label_rolls(fr, s, nm, char):
    """Marks a roll of Blanka's that starts straight out of the one before with use_start, on side s, in place, after the strength passes
    (T-274). All parts of a roll carry the roll's name and a start says START, a word _same_move reads as a later part, so a roll pressed
    on the first free frame of another's landing read as more of it: no use, no press, no step of an oki or pressure string. A start after
    a part is always a new roll: 640 of 640 in 891 games came after the part had let go. A start right after another start isn't: that is
    the OD's second button a frame or two late (115 of 115), and its first frames get the OD start's label here when the OD pass left
    them because a roll came before."""
    starts = MV.ROLL_STARTS.get(char)
    if not starts: return
    raw = lambda k: (fr[k].get(s) or {}).get('raw_action_id')
    for k in range(1, len(fr)):
        a, b = fr[k].get(s) or {}, fr[k - 1].get(s) or {}
        was = nm.get('%04d' % (b.get('action_id') or 0), '')
        if raw(k) not in starts or raw(k) == raw(k - 1) or fr[k].get('round') != fr[k - 1].get('round') or a.get('act_st_name') in ('HOLD', 'DAMAGE'): continue
        if not was.startswith('SPA_') or 'ROLLING' not in was or raw(k - 1) in starts or not (MV.is_part(was) or '_WTM' in was): continue
        a['use_start'] = True
        j = k + 1
        while j < len(fr) and raw(j) == raw(k): j += 1
        if j < len(fr) and j - k <= OD_SWITCH and starts[raw(k)] != 'OD' and starts.get(raw(j)) == 'OD' and fr[j].get('round') == fr[k].get('round'):
            for i in range(k, j): fr[i][s]['action_id'] = fr[j][s]['action_id']


def label_capture(d):
    """The analyzer's naming pass over one loaded capture (2026-12-15: split out of analyze() so every reader of a capture
    names moves the same way). Picks each side's move list (SF6_MOVES), marks OD specials from their Drive drain and takes
    special strengths from the input bitmask (special-strength rule, 2026-12-09), remapping action ids in d['frames'] and
    d['hits'] in place. Returns (side_char, names): names[side] maps '%04d' action ids to the labelled game names.
    Before 2026-12-15 defense_backfill.py and reversal.py read the capture's raw move_names, so jump_ins / whiff_windows
    rebuilt by the backfill lost strengths and OD labels (21 of one Juri player's 33 Tensenrin anti-airs read plain)."""
    info, fr, names = d['info'], d['frames'], d.get('move_names', {})
    d['move_names'] = names
    # T-114 (Q1, shog 2026-12-17): the game's own action id, kept before the OD / strength passes below remap action_id
    # (900000 + id, 7x00000 + id): raw_action_id on every frame side, attacker_raw_action_id / victim_raw_action_id on every
    # hit, and each game id's own name (movelabels.rename done, before the OD pass renames ids in place) in raw_move_names.
    # shotokan/moveframes.py keys every measurement by these. setdefault: a second label_capture keeps the first stamp.
    for f in fr:
        for s_ in ('p1', 'p2'):
            a_ = f.get(s_)
            if a_ and 'action_id' in a_: a_.setdefault('raw_action_id', a_['action_id'])
    for h in d.get('hits') or []:
        for role in ('attacker', 'victim'):
            if role + '_action_id' in h: h.setdefault(role + '_raw_action_id', h[role + '_action_id'])
    # T-219: names by the game's move ids, before anything reads them (movelabels.rename: ids that share a name with another
    # move, later parts, and the ids the 12.17 patch moved under a move list exported before it)
    _pa = _actionids()
    patch_ = (_pa.patch_of_replay(info.get('replay_id')) or OLD_PATCH) if _pa else None   # a capture without a sidecar is from before
    # the sidecars (2026-12-10): its ids are the old ones, and the newest patch's votes on them are other moves' (Yasmine, Ken)
    for s_, nm_ in names.items():
        if nm_: MV.rename(info.get(s_ + '_char'), nm_, patch_)
    if 'raw_move_names' not in d:
        d['raw_move_names'] = {s_: dict(v) for s_, v in names.items()}
    side_char = {'p1': info['p1_char'], 'p2': info['p2_char']}
    # per-replay fixes for captures with stale labels (made before capture v3.1), e.g. {"6GNK8JVHX": {"p1": "Cammy", "p2": "Luke"}}
    ov = json.loads(os.environ.get('SF6_CHAR_OVERRIDE') or '{}').get(info.get('replay_id'), {})
    for s_, c_ in ov.items():
        side_char[s_] = c_; info[s_ + '_char'] = c_
    # The capture's character ids can be stale (read before the replay loaded). If the
    # sf6_moves files are available (env SF6_MOVES=dir), pick each side's character by
    # which move list covers the most of its action ids, and re-attach the move names.
    mdir = os.environ.get('SF6_MOVES')
    # names shog typed into Move Export v4 for characters the game doesn't name (sf6_moves/char_names.json: {"33": "Yasmine"})
    cnames = {}
    if mdir and os.path.exists(os.path.join(mdir, 'char_names.json')):
        cnames = json.load(open(os.path.join(mdir, 'char_names.json'), encoding='utf-8'))
    for s_ in ('p1', 'p2'):
        m_ = re.match(r'char_(\d+)$', side_char[s_] or '')
        if m_ and m_.group(1) in cnames:
            side_char[s_] = cnames[m_.group(1)]
    if mdir and os.path.isdir(mdir):
        lists = {}
        for fn in os.listdir(mdir):
            m = re.match(r'(\d+)_(.+)\.json$', fn)
            if m:
                mv = json.load(open(os.path.join(mdir, fn), encoding='utf-8')).get('moves', {})
                lists[m.group(2)] = mv
                for alt in (m.group(2).replace('_', ' '), m.group(2).replace('_', '. ')):   # Dee_Jay -> Dee Jay, C_Viper -> C. Viper
                    lists.setdefault(alt, mv)
                cid = str(int(m.group(1)))
                lists.setdefault('char_' + cid, mv)  # old files / labels by id
                if cid in cnames: lists.setdefault(cnames[cid], mv)
        for s in ('p1', 'p2'):
            ids = C.Counter('%04d' % f[s]['action_id'] for f in fr if f.get(s) and f[s].get('action_id') is not None)
            tot = sum(ids.values()) or 1
            cov = {c: sum(n for i, n in ids.items() if i in mv) / tot for c, mv in lists.items()}
            best = max(cov, key=cov.get) if cov else None
            if side_char[s] not in lists:
                # many action ids are shared between characters, so a missing move list can't be guessed from another
                print(f"warning: no sf6_moves file for {s} ({side_char[s]}); keeping the capture's label. "
                      f"Run Move Export with {side_char[s]} loaded for move names.", file=sys.stderr)
                best = None
            elif os.environ.get('SF6_TRUST_LABELS') or (best and cov[best] < cov[side_char[s]] + 0.05):
                # capture v3.1+ re-reads character ids every frame, so its labels can be trusted
                best = side_char[s]
            if best and best != side_char[s]:
                print(f"note: {s} labelled {side_char[s]} in the capture, but its moves match {best} "
                      f"({cov[best]:.0%} vs {cov.get(side_char[s], 0):.0%}); using {best}", file=sys.stderr)
            if best:
                side_char[s] = best
                names[s] = {k: v['name'] for k, v in lists[best].items()}
    # Move names come from animation (motion) names, and the game reuses one motion for several strengths
    # (every Cammy Cannon Spike, OD included, plays SPA_CANNONSPIKE_H). So:
    #  1. OD: a special whose starts take 2 Drive bars (drive drops >= 15000 within 12 frames) is OD, whatever its name says.
    #     Per action id, so an OD id named like L (Yasmine's ATK_SPA_236P_01_L) becomes OD (T-112).
    #  2. A strength (L/M/H) is kept only when the move list has more than one strength for that special.
    # A special is any name in SPECIAL_STYLES (special_split; SPA_ only before T-109 / T-112).
    remap = {}   # (side, frame i) -> (game action id, strength-labelled id), for the hit list
    for s in ('p1', 'p2'):
        nm = names.get(s) or {}
        ch = side_char.get(s)
        if nm: MV.rename(ch, nm, patch_)   # again: the side's character or its move list can have changed above
        if kimberly_stocks.is_kimberly(ch): kimberly_stocks.rename(nm)   # double cans and the refill by id (T-136)
        if ch == 'Ed': label_ed_5hp(d, fr, s, nm)   # his 5HP starts in SPA_SP5_START, tapped or held (T-196)
        strengths = name_strengths(nm.values())   # from the names before step 2
        starts = C.defaultdict(lambda: [0, 0])
        is_od = lambda i: i in MV.OD_IDS.get(ch, ()) or ((_pa and _pa.entry(ch, i, patch_)) or {}).get('status') == 'od'
        for k in range(1, len(fr)):
            a, b = fr[k].get(s), fr[k - 1].get(s)
            if not a or not b or a['action_id'] == b['action_id']: continue
            n_ = nm.get('%04d' % a['action_id'], '')
            if special_split(n_)[0]:
                late = b.get('act_st_name') == 'SPECIAL'   # started out of another special (Alex's OD Power Bomb from Flash Chop,
                # Cammy's OD Cannon Strike when the kick changes on the next frame): counts only as an OD the id map knows (T-219)
                known = is_od(a['action_id'])
                if late and not known: continue
                low = min(x[s]['drive'] for x in fr[k:k + 12] if x.get(s)); drop = b['drive'] - low
                paid = drop >= 15000 or known and drop > 0 == low   # an OD done with under 2 bars takes the last of them: burnout (T-219)
                if paid and not known and became_od(fr, s, k, is_od): continue   # the OD id it became pays: this one is no OD (T-290)
                if paid or not late: starts[a['action_id']][0 if paid else 1] += 1
        for aid, (od, no) in starts.items():
            key = '%04d' % aid
            if od and od >= no and not od_name(nm[key], ch) and not MV.id_strength(ch, aid, patch_) and not (_pa and _pa.settled(ch, aid, patch_)):
                nm[key] = list_name(nm[key], strengths, True, ch)
        for key, v in list(nm.items()):
            nm[key] = list_name(v, strengths)
        # An OD special's later phases (e.g. Cannon Spike's rise and landing) are separate actions that reuse the
        # plain animation names; give them the OD label too, by remapping their ids for the rest of this capture.
        base = lambda n: special_base(n, letters=True) or special_base(n)   # a token that starts with a digit too (SPA_623K_, SPA_03; T-219)
        # T-219: the second button of an OD often comes a frame later: the special starts in its L / M / H id (sometimes another
        # special's: Juri's Ankensatsu before Saihasho OD) and is the OD id on the next frame. Those first frames are the OD move
        # too; left alone, the id's own strength would name them and the use would count twice, once without its OD.
        for k in range(1, len(fr)):
            a = fr[k].get(s)
            if not a or a.get('action_id') is None: continue
            was_ = (fr[k - 1].get(s) or {}).get('action_id')
            if was_ is None or was_ == a['action_id'] or a.get('act_st_name') != 'SPECIAL' or fr[k - 1][s].get('act_st_name') != 'SPECIAL': continue
            n_, was = nm.get('%04d' % a['action_id'], ''), nm.get('%04d' % was_, '')
            fam, fam_was = special_family(n_, ch), special_family(was, ch)
            if not fam or not fam_was or not (od_name(n_, ch) or OD_EX.search(n_)) or od_name(was, ch) or OD_EX.search(was): continue
            j = k
            while j and k - j <= OD_SWITCH and (fr[j - 1].get(s) or {}).get('action_id') == was_ and fr[j - 1].get('round') == fr[k].get('round'): j -= 1
            before = (fr[j - 1].get(s) or {}) if j else {}
            if k - j > OD_SWITCH or (before.get('act_st_name') == 'SPECIAL'   # the move itself, or a later part of one
                                     and special_family(nm.get('%04d' % before.get('action_id', -1), ''), ch) == fam_was): continue
            paid = [x[s].get('drive') for x in fr[max(0, j - 2):k + 12] if x.get(s) and x[s].get('drive') is not None]
            if not paid or not (paid[0] - min(paid) >= 15000 or paid[0] > min(paid) == 0): continue   # no Drive spent (2 bars or the last of it)
            for i in range(j, k): fr[i][s]['action_id'] = a['action_id']
        chain, prev_id = None, None
        for f in fr:
            a = f.get(s)
            if not a or a.get('action_id') is None: continue
            aid = a['action_id']; n_ = nm.get('%04d' % aid, '')
            b_ = base(n_)
            if aid != prev_id:
                if b_ and od_name(n_, ch): chain = b_
                elif not (b_ and b_ == chain): chain = None
                elif aid in MV.PLAIN_STARTS.get(ch, ()): chain = None   # T-294
                elif aid in MV.OD_IDS.get(ch, ()): pass   # T-315: only the OD move goes on into it, whatever button the votes have
                elif _pa and _pa.settled(ch, aid, patch_) and not (MV.is_follow_up(pretty(n_, ch)) or ': ' in pretty(n_, ch)):
                    chain = None   # a plain one done right after it (Ryu's fireballs, Blanka's rolls): the id is a start of its own, not
                    # a later part or follow-up of the OD move (T-219)
            if chain and b_ == chain and not od_name(n_, ch):
                new = 900000 + aid
                nm.setdefault('%04d' % new, MV.OD_PARTS.get((ch, aid)) or strip_strength(n_) + '_OD')   # OD_PARTS: T-294
                a['action_id'] = new; remap[(s, f['i'])] = (aid, new)   # the hit list too (T-311)
            prev_id = aid
        # Strength from inputs (2026-12-09): animation names often carry no strength, or the wrong one (every Cammy Cannon Spike
        # plays SPA_CANNONSPIKE_H; Spiral Arrow's name matched the button about half the time). The capture's per-frame input
        # bitmask does: 0x10 LP, 0x20 MP, 0x40 HP, 0x80 LK, 0x100 MK, 0x200 HK (checked on thousands of normals, Classic controls).
        # The strength is the last new button press in the 10 frames before the special starts (so a normal cancelled into the
        # special doesn't count). Only for specials that come in strengths; OD-remapped actions keep their OD label; the
        # strength carries through the special's later phases. Which specials come in strengths (T-192, 2026-12-23;
        # strength_rule's in_strengths, both control types): those the move id map shows with separate ids pinned to 2+ strengths
        # (map_strength_names: per character and special, the same in every capture), and, for specials the map doesn't
        # decide, the capture's own sign (has_str: the move list names an L / M / H version, or this capture played the
        # special's OD version). A special the map knows as one version whatever the button never takes that fallback
        # (map_one_version: A.K.I.'s Sinister Slide, Blanka's Electric Thunder, Kimberly's Sprint). A follow-up its own button
        # picks never takes the starter's strength (button_followup). Before T-192 only has_str counted,
        # so a special whose animation name carries no strength (Elena SPA_00_SPIN_SYTHE / SPA_01_RHINO_HORN, Luke Sand
        # Blast, Ryu Tatsumaki) got a strength only in the captures where its OD version was also played.
        # T-219 (shog 2026-12-24): on both control types the id decides first where the votes settle it (actionids.settled), or
        # movelabels names it as one version; what follows is for the ids they don't.
        # T-117 (folded into T-114 Q3, shog 2026-12-17): on Modern controls the input disagreed with the id on about half of
        # special starts (Modern's special button sets the M bit whatever the strength). Classic sides read the input as
        # before (unchanged: on 300 sampled captures the map disagreed with the Classic input on 2.3% of special starts,
        # mostly on ids one strength dominates but others share, e.g. Blanka's Electric Thunder, so the map doesn't
        # override a Classic input). Modern sides never read the input: the strength comes from (1) the per-patch move id
        # map (shotokan/actionids.py, tools\frame_data\action_ids.json: the id's Classic input vote) where it pins the id,
        # else (2) the name's own _L / _M / _H (the label the move list gives), else no strength.
        if os.environ.get('SF6_NO_INPUT_STRENGTH'): names[s] = nm; continue
        legacy = bool(os.environ.get('SF6_STRENGTH_LEGACY'))   # the rule before T-117 (input on every side, no map): `cli.py frames verify-labels` only
        modern = info.get(f'{s}_control') == 1 and not legacy
        _AID = None if legacy else _actionids()
        rp = patch_ if _AID else None
        BIT = ((0x10, 'L'), (0x20, 'M'), (0x40, 'H'), (0x80, 'L'), (0x100, 'M'), (0x200, 'H'))
        sbase = special_base
        in_strengths = strength_rule(ch, strengths, list(nm.values()), _AID)
        chain, prev_id, prev_base, prev_od = None, None, None, False   # prev_od: the OD pass left this one plain, so it is a new use (T-219)
        for k, f in enumerate(fr):
            a = f.get(s)
            if not a or a.get('action_id') is None: continue
            aid = a['action_id']; n_ = nm.get('%04d' % aid, ''); b_ = sbase(n_)
            if aid != prev_id:
                # T-219 (shog 2026-12-24): the id decides on Classic sides too where the votes settle it (actionids.settled: 20+
                # votes, or fewer that agree with the raw name's own letter); before, a stray press named the version
                st_map = MV.id_strength(ch, aid, patch_) if aid < 900000 and not legacy else None
                new_ = b_ and (b_ != prev_base or prev_od and not od_name(n_, ch))
                if not st_map and _AID and new_ and aid < 900000 and in_strengths(n_, b_):
                    st_map = _AID.strength(ch, aid, rp) if modern else _AID.settled(ch, aid, rp, n_)
                if st_map:
                    chain = (b_, st_map)
                elif (new_ and aid < 900000 and in_strengths(n_, b_)
                      and a.get('input') is not None and not modern):
                    st = None
                    for j in range(k, max(0, k - 10), -1):
                        x, y = fr[j].get(s), fr[j - 1].get(s)
                        if not x or not y or x.get('input') is None or y.get('input') is None: break
                        new = x['input'] & ~y['input'] & ~0xF
                        if new:
                            got = {lab for bit, lab in BIT if new & bit}
                            st = got.pop() if len(got) == 1 else None
                            break
                    chain = (b_, st) if st else None
                elif not (chain and b_ == chain[0]) or aid >= 900000:
                    chain = None
                prev_base, prev_od = b_, bool(b_) and od_name(n_, ch)
            if chain and b_ == chain[0] and aid < 900000 and takes_strength(n_, chain[1], ch):
                new_id = 7000000 + {'L': 100000, 'M': 200000, 'H': 300000}[chain[1]] + aid
                nm.setdefault('%04d' % new_id, with_strength_name(n_, chain[1]))
                a['action_id'] = new_id; remap[(s, f['i'])] = (aid, new_id)
            prev_id = aid
        for h in d.get('hits', []):   # the hit list keeps the game's action ids; point them at the strength-labelled ones
            for role in ('attacker', 'victim'):
                r = remap.get((s, h.get('frame'))) if h.get(role) == s else None
                if r and h.get(role + '_action_id') == r[0]: h[role + '_action_id'] = r[1]
        names[s] = nm
    for s in ('p1', 'p2'):
        if side_char.get(s) == 'Ed' and names.get(s): label_ed_flicker(fr, d.get('hits') or [], s, names[s])   # by move id, over both passes (T-214)
        if names.get(s): label_holds(fr, d.get('hits') or [], s, names[s], side_char.get(s))   # tap or hold, boom or cross: by what follows (T-219)
        if names.get(s): label_rolls(fr, s, names[s], side_char.get(s))   # one roll straight after another (T-274)
    mark_super_jumps(fr, names)
    return side_char, names


# C. Viper's 1-bar follow-ups (FAT / SuperCombo: Tracer Combination 214P > 6PP, Knuckled Pursuit 236K > PP, Double Burn
# 236K > KK; free during SA1 Limit Decoupler): a Drive drop on them is a Drive-enhanced special ('OD specials' in the resource
# log; 'other' before 2026-12-16). Tracer's ids are renamed SPA_TRACER (movelabels.py, T-219).
ONE_BAR = re.compile(r'^SPA_(THN_([LMH]_)?AD|TRACER|Burning_[Pp]unch|Burning_Kick)')
SUPER_JUMP = 'BAS_Hi_JUMP'   # C. Viper's High Jump (super jump), the only one in the game's move lists (2026-12-16: all 32 checked)


def is_super_jump(name):
    return bool(name) and name.startswith(SUPER_JUMP)


def is_super_jump_start(name):
    return is_super_jump(name) and name.endswith('_START')


def mark_super_jumps(fr, names):
    """C. Viper's High Jump runs in the game's SPECIAL state (it is special-cancelable on prejump frames 2-6 and costs a Drive
    bar), so every reader took it for a special move: a press in strings, a wake-up 'reversal', the jump-in's 'jump attack',
    'special: BAS_Hi_JUMP_F_START' in timings. From 2026-12-16 its frames read as the super-jump state SJUMP (in every
    JUMP_STATES set) for every reader of a labelled capture; the name keeps it apart from a normal jump (BAS_JUMP_*)."""
    for s in ('p1', 'p2'):
        nm = names.get(s) or {}
        ids = {int(k) for k, v in nm.items() if is_super_jump(v) and k.isdigit()}
        if not ids: continue
        for f in fr:
            a = f.get(s)
            if a and a.get('action_id') in ids and a.get('act_st_name') == 'SPECIAL': a['act_st_name'] = 'SJUMP'


HOLD_END = 3   # a throw's damage can land on the frame that lets go: this many frames after the hold still belong to it (T-224)
HOLD_LIM = 800   # the longest hold: Zangief's Critical Art 768 frames; a throw's or command grab's up to 286 (T-224, 2,514 captures)


def hold_end(fr, v, k):
    """The first frame index after player v's hold (HOLD) that covers frame index k: up to there the damage is the grab's. None when
    v isn't held at k."""
    e = k
    while e < len(fr) and e - k < HOLD_LIM and fr[e]['round'] == fr[k]['round'] and fr[e][v].get('act_st_name') == 'HOLD': e += 1
    return e if e > k else None


STUN_ST = {'DAMAGE', 'DEF', 'GETUP', 'NOKI', 'UKEMI', 'HOLD', 'DOWN'}   # being hit, blocking or down: Drive that goes here isn't spent


SUPER_LABEL = re.compile(r'SA\d|Critical Art')


def grab_start(fr, a, v, k, raw):
    """(first frame index of the hold, first of the attacker's grab) for the grab whose damage lands at frame index k, or None when victim v
    isn't held there (T-309). A grab is paid for as it starts and connects well before its damage: Screw Piledriver (OD) takes its 2
    bars 3 frames before the hold and lands 125 frames into it. raw(j): the attacker's raw move name at j. The grab goes back over every
    part of the same move (action_family): Cammy's Fatal Leg Twister to the start of the Hooligan, not to another special before it, nor
    into the last grab's hold. A follow-up that shows for OD_SWITCH frames before it becomes the grab (a Hooligan's kick, then the throw)
    doesn't end it."""
    held = next((j for j in range(k, max(-1, k - HOLD_END - 1), -1) if fr[j]['round'] == fr[k]['round'] and fr[j][v].get('act_st_name') == 'HOLD'), None)
    if held is None: return None
    while held > 0 and fr[held - 1]['round'] == fr[k]['round'] and fr[held - 1][v].get('act_st_name') == 'HOLD': held -= 1
    return held, use_begin(fr, a, held, lambda j: action_family(raw(j)), lambda j, s: fr[j][v].get('act_st_name') == 'HOLD')


def use_begin(fr, a, s, fam, stop=lambda j, s: False):
    """The first frame index of the use of a move that runs at frame index s: back over every part of the same move (fam(j): the move at j),
    not past a use_start, the round or a frame j where stop(j, s)."""
    me = fam(s)
    while me and not fr[s][a].get('use_start'):
        j = s - 1
        while j >= 0 and s - 1 - j < OD_SWITCH and fr[j][a].get('act_st_name') == 'SPECIAL' and fam(j) != me: j -= 1
        if j < 0 or fr[j]['round'] != fr[s]['round'] or stop(j, s) or fam(j) != me: break
        s = j
    return s


def starter_paid(fr, a, k, raw, label, starter, char=None):
    """{'drive': {j: units}, 'super': {j: units}}: every gauge drop (frame index j) of the special or super that starts a combo, from the
    move's first frame to the first hit at frame index k (T-310). Both gauges are paid as a move begins, and a combo's window opens 20
    frames before its first hit: a super's bars go on its first frame and it hits 54 to 250 frames later, behind the screen freeze; a slow
    OD special (Gladius) or a fireball that has to travel hits over 20 frames after its 2 bars. raw(j) / label(j): the attacker's raw move
    name and its label at j; starter: the combo's label. Only the use that hit counts: the one that runs at k, or for a projectile the
    last one with the starter's label. A plain (M) straight after an OD one is a use of its own; a follow-up without a strength is the OD's."""
    out = dict(drive={}, super={})
    sup = lambda l: bool(SUPER_LABEL.match(l or ''))
    def fam(j):
        st = fr[j][a].get('act_st_name')
        if st in STUN_ST: return None   # held or hit: the other player's move
        if st == 'SUPER' or sup(label(j)): return 'super'   # by state too: Cammy's SA2 dives as a Cannon Strike
        return special_family(raw(j), char)   # with the specials whose names have no SPA_ (E. Honda's Sumo Headbutt; T-316)
    same = lambda j: label(j)[:3] == starter[:3] and sup(label(j)) if sup(starter) else label(j) == starter
    e = k
    if same(k) and fam(k) is None: return out   # a button
    if not (same(k) or fam(k) == 'super' and sup(starter)):
        while e >= 0 and fr[e]['round'] == fr[k]['round'] and not (fam(e) and same(e)): e -= 1
        if e < 0 or fr[e]['round'] != fr[k]['round']: return out
    begin = use_begin(fr, a, e, fam, lambda j, s: label(j).endswith('(OD)') and re.search(r'\([LMH]\)$', label(s)))
    for j in range(max(1, begin), e + 1):
        x, px = fr[j][a], fr[j - 1][a]
        if fr[j]['round'] != fr[j - 1]['round']: continue
        ds, dd = ((px.get(g) or 0) - (x.get(g) or 0) for g in ('super', 'drive'))
        if ds > 0: out['super'][j] = ds
        if dd > 0 and not px.get('burnout') and not x.get('blockstun') and not x.get('hitstun'): out['drive'][j] = dd
    return out


def grab_spend(fr, a, k, g):
    """The Drive drops ({frame index: units}) of a grab (g: its grab_start) before the 20 frames that a combo's window opens with (T-309): from
    20 frames before the hold (a raw Drive Rush in, as for a strike), or from the start of the grab when that is earlier (Wild Hunt, Embrace), to
    20 frames before its damage at frame index k. Drive lost while blocking or being hit isn't spent."""
    out = {}
    for j in range(max(1, min(g[0] - 20, g[1])), max(1, k - 20)):
        x, px = fr[j][a], fr[j - 1][a]
        if fr[j]['round'] != fr[k]['round'] or px.get('burnout') or x.get('act_st_name') in STUN_ST or x.get('blockstun') or x.get('hitstun'): continue
        u = (px.get('drive') or 0) - (x.get('drive') or 0)
        if u > 0: out[j] = u
    return out


def share_spending(fr, combos):
    """[{'drive': units, 'super': units}] per combo: what each one cost, every gauge drop counted for one combo only (T-310, T-316).
    combos: dicts a (attacker), absorbed (a hit the other player's armor took: no combo), first / last (frame index of its first and last
    hit), end (the attacker free again), paid (starter_paid's drops), grab (None or (its first frame, grab_spend's drops)). A drop belongs to
    the combo it falls inside of (first to last hit), else the one whose starting move it paid for, else the first one whose window holds it: from
    20 frames before its first hit (a raw Drive Rush or Drive Impact in) to its end. An absorbed hit gets what no combo has: an OD move whose
    first hit meets armor and whose next one starts a combo is paid by that combo."""
    def lost(a, g, j):
        u = (fr[j - 1][a].get(g) or 0) - (fr[j][a].get(g) or 0)
        return u if u > 0 and not (g == 'drive' and fr[j - 1][a].get('burnout')) else 0
    owner, out = {}, [dict(drive=0, super=0) for _ in combos]
    def give(n, g, j, u):
        if u and (combos[n]['a'], g, j) not in owner:
            owner[combos[n]['a'], g, j] = n; out[n][g] += u
    for absorbed in (False, True):
        some = [(n, c) for n, c in enumerate(combos) if c['absorbed'] == absorbed]
        for n, c in some:
            for j in range(max(1, c['first']), c['last'] + 1):
                for g in out[n]: give(n, g, j, lost(c['a'], g, j))
        for n, c in some:
            for g, drops in c['paid'].items():
                for j, u in drops.items(): give(n, g, j, u)
            if c['grab']:
                start, early = c['grab']
                for j in range(max(1, start), c['first'] + 1):
                    give(n, 'drive', j, early.get(j, 0) if j < c['first'] - 20 else lost(c['a'], 'drive', j))
        for n, c in some:
            if c['grab']:
                for j, u in c['grab'][1].items(): give(n, 'drive', j, u)
            for j in range(max(1, c['first'] - 20), c['end'] + 1):
                for g in out[n]: give(n, g, j, lost(c['a'], g, j))
    return out


def capture_combos(d, fr, fidx, names):
    """The game's combos from one labelled capture (2026-12-16: split out of analyze() so the punish backfill links block
    punish windows to the same combos the hits rows came from). Each combo: attacker / victim side, round (0-based), first
    hit (its capture frame 'i' in ['first']['frame']), hits, damage, recoverable, white_cashed; landed throws found from
    the Throw stat are added; sorted by first frame, so the n-th combo is the n-th hits row of the game (hit_id order).
    Also returns the stat events analyze() reads: throw_frames, tech_events, perfect_events, dr_events, throw_parry_frames."""
    # ---- combos from hits (first hit starts a combo)
    hits = sorted(d['hits'], key=lambda h: h['frame'])
    combos = []
    for i, h in enumerate(hits):
        if h['attacker_combo_count'] is None: continue
        # a Drive Impact logs a count-0 hit 2 frames before its real (count 1) hit; before 2026-12-16 the count-0 one joined the
        # attacker's previous combo in the round (routes like "5HP > Drive Impact", damage and kd_adv taken across the gap)
        if h['attacker_combo_count'] == 0 and any(x['attacker'] == h['attacker'] and 0 < x['frame'] - h['frame'] <= 3 for x in hits[i + 1:i + 4]):
            continue
        armor = is_armor_absorb(fr, fidx, h)
        # an armor absorb is a combo of its own, and the attacker's next hit starts a new one (the game counts on from the
        # absorb: A.K.I.'s 2LP into Drive Impact armor, then her Critical Art as hits 2-4)
        if armor or h['attacker_combo_count'] == 1 or not combos or combos[-1]['attacker'] != h['attacker'] or combos[-1]['round'] != h['round'] \
                or combos[-1].get('armor'):
            combos.append({'attacker': h['attacker'], 'victim': h['victim'], 'round': h['round'], 'first': h, 'hits': [h], 'armor': armor})
        else:
            combos[-1]['hits'].append(h)
    # damage = victim HP drop over the combo (combo damage counter as fallback)
    # Life has two parts: hp (what is left now) and hp_recoverable_cap (the top of the white / recoverable part). Recoverable damage
    # (Arjun's blocked pressure and stance counter, Drive Reversal, chip on some moves) drops hp but not the cap, and regenerates;
    # the next clean hit takes the cap down to hp, so that white health is lost for good. damage = permanent life lost
    # (cap drop over the combo, which includes the white health it cashed); recoverable = white health the combo added;
    # white_cashed = white health that was there before the combo and was lost to it.
    def life_change(v, k0, k1, floor=0, ceil=10 ** 9):
        """(damage, recoverable, white_cashed, hp_drop) for victim v between frame index k0 (first hit) and k1 (last hit).
        floor: never look back before this frame index (the previous combo on the same victim), so two combos don't share damage."""
        j = k0 - 1   # last frame before the combo: walk back past any hitstun / damage state (late-detected first hits)
        while j > max(0, k0 - 30, floor) and ((fr[j][v].get('hitstun') or 0) > 0 or fr[j][v].get('act_st_name') == 'DAMAGE'): j -= 1
        j = max(0, j, floor)
        hp0 = fr[j][v]['hp']; cap0 = fr[j][v].get('hp_recoverable_cap') or hp0
        e = k1   # run on while the victim is still being hit or held (cinematic supers log their last hits late), up to ceil
        while e + 1 < min(len(fr), k1 + 240, ceil) and (fr[e + 1][v].get('act_st_name') in ('DAMAGE', 'HOLD') or (fr[e + 1][v].get('hitstun') or 0) > 0): e += 1
        span = range(k0, min(len(fr), e + 3, ceil))
        hp1 = min(fr[x][v]['hp'] for x in span); cap1 = min((fr[x][v].get('hp_recoverable_cap') or fr[x][v]['hp']) for x in span)
        cap1 = max(cap1, hp1)
        white0, white1 = max(0, cap0 - hp0), max(0, cap1 - hp1)
        return max(0, cap0 - cap1), max(0, white1 - white0), max(0, white0 - white1), max(0, hp0 - hp1)
    # ---- throws from stats (Throw counter increments)
    throw_frames = {'p1': [], 'p2': []}
    tech_events = []
    perfect_events, dr_events, throw_parry_frames = [], [], []
    prev = {'p1': {}, 'p2': {}}
    for s in d['stats']:
        p = s['player']
        for k, v in s['changed'].items():
            old = prev[p].get(k)
            if old is not None and v is not None and v > old:
                if k == 'Throw': throw_frames[p].append(s['frame'])
                if k == 'ThrowTech': tech_events.append((p, s['frame'], s['round'] + 1))
                if k == 'ParryJust': perfect_events.append((p, s['frame'], s['round'] + 1))
                if k == 'DrvRev': dr_events.append((p, s['frame'], s['round'] + 1))
            prev[p][k] = v
            if k == 'ThrowParry' and old is not None and v is not None and v > old:
                throw_parry_frames.append(s['frame'])

    # Each grab (a Throw stat tick with the victim held; T-224): (attacker, victim, tick, first and last + 1 frame index of the hold,
    # the logged combo that carries its damage or None). Some grabs' damage is a logged hit, others' never is (JP's back throw,
    # Sagat's, Lily's H / OD Mexican Typhoon: it lands as the hold ends, 103 to 116 frames after the grab).
    grabs = []
    for a, lst in throw_frames.items():
        v = 'p2' if a == 'p1' else 'p1'
        for t in lst:
            k = fidx.get(t); e = hold_end(fr, v, k) if k is not None else None
            if e is None or any(tp == v and abs(tf - t) <= 12 for tp, tf, _ in tech_events): continue
            own = next((c for c in combos if c['attacker'] == a and any(k - 10 <= fidx.get(h['frame'], -99) < e + HOLD_END for h in c['hits'])), None)
            grabs.append((a, v, t, k, e, own))
            # the log has only the last hit of some (A.K.I.'s Entrapment): what the hold took before it is that combo's damage too
            k0 = fidx.get(own['first']['frame'], 0) if own else 0
            if own and k < k0 and fr[k0 - 1][v]['hp'] < fr[max(0, k - 1)][v]['hp']: own['grab'] = k
            # the logged hit can be in a later part whose name doesn't say OD any more (JP's Embrace). Where such a grab had a second row
            # from the stat until T-224, that row said it: the one row left keeps the OD
            twice = own and k0 - k > (240 if 'Throw' in mname(names, a, own['first']['attacker_action_id']) else 90) \
                and min(f[v]['hp'] for f in fr[k:k + 100] if f['round'] == fr[k]['round']) < fr[k][v]['hp']
            if twice and od_name(mname(names, a, fr[k][a]['action_id'])) and not od_name(mname(names, a, own['first']['attacker_action_id'])):
                own['first'] = dict(own['first'], attacker_action_id=fr[k][a]['action_id'])
    last_end = {}
    for n_, c in enumerate(combos):
        v = c['victim']
        k0 = c.get('grab', fidx.get(c['first']['frame'], 0)); k1 = fidx.get(c['hits'][-1]['frame'], k0)
        for g in grabs:   # a grab of its own ends here: its damage isn't the next combo's
            if g[1] == v and g[5] is None and g[3] < k0: last_end[(v, c['round'])] = max(last_end.get((v, c['round']), 0), g[4] + HOLD_END - 1)
        nxt = next((c2.get('grab', fidx.get(c2['first']['frame'], 10 ** 9)) for c2 in combos[n_ + 1:] if c2['victim'] == v), 10 ** 9)
        nxt = min([nxt] + [g[3] for g in grabs if g[1] == v and g[5] is None and g[3] > k1])   # a grab right after it takes its own (T-224)
        dmg, rec, cashed, hpd = life_change(v, k0, k1, last_end.get((v, c['round']), 0), nxt)
        last_end[(v, c['round'])] = k1
        c['damage'] = dmg if (dmg or rec) else max(h['attacker_combo_damage'] or 0 for h in c['hits'])
        c['recoverable'], c['white_cashed'] = rec, cashed

    # landed throws are not always in d['hits']: build them from the Throw stat and the victim's HP drop
    for a, lst in throw_frames.items():
        v = 'p2' if a == 'p1' else 'p1'
        for t in lst:
            g = next((x for x in grabs if x[:3] == (a, v, t)), None)
            if g and g[5] is not None: continue   # its damage is a logged hit
            # a command grab's hits can land well after the Throw stat ticks (Arjun's Ghastly Interrogation: ~145 frames)
            if not g and any(c['attacker'] == a and -10 <= c['first']['frame'] - t <= (240 if 'Throw' in mname(names, a, c['first']['attacker_action_id']) else 90) for c in combos): continue
            if any(tp == v and abs(tf - t) <= 12 for tp, tf, _ in tech_events): continue  # teched
            k = fidx.get(t)
            if k is None: continue
            # what the victim lost until the hold ended, however long the throw is (T-224; before, within 100 frames of the grab)
            hp0 = fr[k][v]['hp']; hp1 = min(fr[j][v]['hp'] for j in range(k, min(len(fr), g[4] + HOLD_END if g else k + 100)) if fr[j]['round'] == fr[k]['round'])
            if hp0 - hp1 <= 0: continue
            if g:   # not the damage of the combo before the grab or after it
                ends = [fidx.get(c['hits'][-1]['frame'], 0) for c in combos if c['victim'] == v and c['round'] == fr[k]['round']]
                nxt = [fidx.get(c['first']['frame'], 0) for c in combos if c['victim'] == v and fidx.get(c['first']['frame'], 0) >= g[4]]
                dmg, rec, cashed, _ = life_change(v, k, g[4] - 1, max([x for x in ends if x < k], default=0), min(nxt, default=10 ** 9))
            else: dmg, rec, cashed, _ = life_change(v, k, min(len(fr) - 1, k + 97))
            first = dict(frame=t, attacker=a, victim=v, attacker_action_id=fr[k][a]['action_id'], attacker_combo_damage=hp0 - hp1,
                         victim_damage_info=None, victim_hp=hp1, victim_posY=fr[k][v]['posY'], round=fr[k]['round'])
            combos.append({'attacker': a, 'victim': v, 'round': fr[k]['round'], 'first': first, 'hits': [first],
                           'damage': dmg if (dmg or rec) else hp0 - hp1, 'recoverable': rec, 'white_cashed': cashed,
                           'vs_parry': any(abs(t - x) <= 2 for x in throw_parry_frames)})
    combos.sort(key=lambda c: c['first']['frame'])
    return combos, dict(throw_frames=throw_frames, tech_events=tech_events, perfect_events=perfect_events, dr_events=dr_events,
                        throw_parry_frames=throw_parry_frames)


def capture_timings(fr, names, side_char, side_name, rid):
    """What each player does after blockstun ends and on wake-up: the first action within 30 frames and the frames until it.
    2026-12-16 (shog): a backdash (state NOKI, BAS_DASH_B; it was missed before and read as the next action or 'nothing')
    is 'dash: BAS_DASH_B' with its recovery (margin_frame) and the throw-invulnerable frames the capture shows; a wake-up
    jump into one of the four approved air options (shotokan/wakeup.py AIR_OPTIONS) is 'air: <Character> <move>' with
    air_delay (frames from leaving the ground to the air special). Split out of analyze() so the wake-up backfill reads
    a capture the same way."""
    from shotokan import wakeup as W
    nm = lambda s, k: mname(names, s, fr[k][s].get('action_id'))
    timings = []
    for side in ('p1', 'p2'):
        k = 1
        while k < len(fr):
            was, now = fr[k - 1][side], fr[k][side]
            ev = None
            if (was.get('blockstun') or 0) > 0 and (now.get('blockstun') or 0) == 0 and now.get('act_st_name') not in ('DAMAGE',): ev = 'after block'
            elif was.get('act_st_name') == 'GETUP' and now.get('act_st_name') != 'GETUP': ev = 'wake-up'
            if ev:
                act, wait, extra = 'nothing (30f)', None, {}
                for j in range(k, min(len(fr), k + 30)):
                    st = fr[j][side].get('act_st_name')
                    if (fr[j][side].get('blockstun') or 0) > 0 or st == 'DAMAGE':
                        act, wait = 'blocked/hit again', j - k; break
                    n = nm(side, j)
                    if W.is_backdash(st, n):
                        rec, ti = W.backdash_info(fr, side, j)
                        act, wait, extra = 'dash: BAS_DASH_B', j - k, dict(recovery=rec, throw_inv=ti); break
                    if st in ATTACK_STATES | JUMP_STATES | {'PARRY', 'DASH', 'KDASH'}:
                        mv = pretty(n, side_char[side])
                        act, wait = (('jump' if st == 'SJUMP' else st.lower()) + ': ' + mv), j - k   # a super jump: 'jump: BAS_Hi_JUMP_F_START' (2026-12-16)
                        if ev == 'wake-up' and st in JUMP_STATES:
                            ao = W.air_option(fr, side, j, nm, side_char[side], pretty)
                            if ao: act, extra = 'air: ' + ao['move'], dict(air_delay=ao['delay'])
                        break
                timings.append(dict(game_id=rid, round=fr[k]['round'] + 1, round_timer=fr[k]['round_timer'], player=side_name[side],
                                    event=ev, action=act, frames_until=wait, **extra))
            k += 1
    return timings


def cancel_drop(before, after):
    """True when a one-frame Drive drop is a Drive Rush cancel's: 3 bars at once (>= 2.5 bars), or, with less than 3 bars
    left, a drop of more than half a bar that empties the gauge (the cancel takes what is left and burns out; 2026-12-16:
    a 2.44-bar 5HP~Drive Rush at G2 R3 @69 of P76QD9WHF was called raw). Drive Parry > Drive Rush drops 0.5 bars a step."""
    dd = (before or 0) - (after or 0)
    return dd >= 25000 or (dd > 5000 and (after or 0) <= 0)


PRESS_MOVE_ST = ('ATCK', 'SPECIAL', 'SUPER', 'THROW')
HELD_ST = ('HOLD', 'CATCH', 'DAMAGE')   # a grabbed player's states between the grab and the throw's damage
HELD_LIM = 400   # frames from the grab to its damage: throws 11-185 (T-149 probe), grab supers run long cinematics


def held_damage_row(fr, j, victim, rows_at):
    """The hit row (rows_at: first hit frame -> row, the thrower's) that carries the damage of the grab that held `victim`
    from fr[j]: a throw's or command grab's damage lands well after the grab (median 49 frames, up to 185), so the row
    comes later. Scans while the victim stays held (HOLD / CATCH / DAMAGE) in the same round, up to HELD_LIM frames;
    None when no damage lands (e.g. a teched throw)."""
    rnd = fr[j]['round']
    for jj in range(j, min(len(fr), j + HELD_LIM)):
        if fr[jj]['round'] != rnd or (jj > j and fr[jj][victim].get('act_st_name') not in HELD_ST): return None
        r = rows_at.get(fr[jj]['i'])
        if r: return r
    return None


def press_outcome(fr, k, side, o, by_att, side_name):
    """The first thing a decision press at frame index k led to, and its net damage (+ dealt, - taken), within about 70
    frames (stretched by the presser's SUPER frames): the press's own hit (its hit kind and combo damage), the opponent's
    hit ('got ...', 'whiff punished', 'got hit after'), 'throw' / 'got throw' when someone is grabbed, 'blocked', 'parried',
    or 'whiffed / nothing'. by_att: player name -> {first hit frame: hits row}.
    T-149 (2026-12-20): a grab ends the window at once, but its damage lands later (median 49 frames after the grab), so
    the throw's damage is read from the thrower's hit row while the victim stays held (held_damage_row). Before, 'throw'
    kept damage 0 unless the row landed on the grab frame itself (about 222 per landed throw against about 1,235), and a
    presser who was grabbed read 'whiffed / nothing' once 25 frames had passed without the damage."""
    out_, dmg = 'whiffed / nothing', 0
    done = None
    # the ~70-frame window starts after any super flash / cinematic startup: frames the presser spends in
    # SUPER (Cammy SA3 holds it ~117 frames before the hit) don't count, or every long super reads as a whiff (2026-12-08)
    lim, j = 70, k - 1
    while True:
        j += 1
        if j >= len(fr) or j - k >= lim: break
        if fr[j][side].get('act_st_name') == 'SUPER' and lim < 400: lim += 1
        fi = fr[j]['i']
        if fr[j]['round'] != fr[k]['round']: break
        r1 = by_att[side_name[side]].get(fi)
        if r1: out_, dmg = r1['hit_kind'], r1['damage']; break
        r2 = by_att[side_name[o]].get(fi)
        if r2:
            out_ = ('got ' + r2['hit_kind']) if done is None else ('whiff punished' if r2['hit_kind'] in ('counter hit', 'punish counter') else 'got hit after')
            dmg = -r2['damage']; break
        if fr[j][o].get('act_st_name') == 'HOLD':   # the opponent is being thrown: the damage lands later in the throw
            r = held_damage_row(fr, j, o, by_att[side_name[side]])
            out_, dmg = 'throw', (r['damage'] if r else 0); break
        if fr[j][side].get('act_st_name') == 'HOLD':   # the presser was grabbed (T-149: read 'whiffed / nothing' before)
            r = held_damage_row(fr, j, side, by_att[side_name[o]])
            if r:
                out_ = ('got ' + r['hit_kind']) if done is None else ('whiff punished' if r['hit_kind'] in ('counter hit', 'punish counter') else 'got hit after')
                dmg = -r['damage']
            break
        if (fr[j][o].get('blockstun') or 0) > 0 and fr[j][o].get('act_st_name') != 'DAMAGE': out_ = 'blocked'; break
        if fr[j][o].get('act_st_name') == 'PARRY' and j > k: out_ = 'parried'; break
        if done is None and fr[j][side].get('act_st_name') not in PRESS_MOVE_ST: done = j
        if done is not None and j - done > 25: break
    return out_, dmg




def analyze(path, game_no, focus):
    from shotokan import revlens, gamestate   # T-146: the reversal lens split; gamestate.fight_stop: where a round's lengths end (T-195)
    d = load_capture(path)
    side_char, names = label_capture(d)
    info, fr = d['info'], d['frames']
    side_name = {'p1': info['p1_name'], 'p2': info['p2_name']}
    fidx = {f['i']: k for k, f in enumerate(fr)}
    rid = info['replay_id']

    def frame(i):
        return fr[fidx[i]] if i in fidx else None

    def lookback(i, side, n):
        k = fidx.get(i, 0)
        return [fr[j][side] for j in range(max(0, k - n), k)]

    def roll_origin(i, side, nm):
        """Blanka: a roll loop / bounce / landing (SPA_ROLLING_8_PART...) -> the roll that started it (its _START, OD included), so the
        hit is credited to the roll as it was done (2026-12-09; Backstep Rolling's own parts too since T-274)"""
        if side_char.get(side) != 'Blanka' or not nm or not nm.startswith(('SPA_ROLLING', 'SPA_BST_ROLLING')) or 'START' in nm:
            return nm
        for x in reversed(lookback(i, side, 150)):
            raw = mname(names, side, x.get('action_id')) or ''
            if raw.startswith(('SPA_ROLLING', 'SPA_BST_ROLLING')) and 'START' in raw:
                return raw
        return nm

    combos, _ev = capture_combos(d, fr, fidx, names)
    # Kimberly's cans (T-136, K3): the hit log names the action she is in when a can lands (the next button), so a hit on a can's
    # contact frame is the can's: CAN[(side, hit frame)] = (the throw's name, the throw's first frame index)
    CANS = {s_: kimberly_stocks.capture_throws(d, fr, fidx, s_) for s_ in ('p1', 'p2') if kimberly_stocks.is_kimberly(side_char[s_])}
    CAN = {(s_, fr[t['kc']]['i']): (mname(names, s_, fr[t['k']][s_].get('action_id')), t['k']) for s_, ts in CANS.items() for t in ts if t['outcome'] == 'hit'}
    throw_frames, tech_events, perfect_events, dr_events, throw_parry_frames = (_ev[k] for k in ('throw_frames', 'tech_events', 'perfect_events', 'dr_events', 'throw_parry_frames'))

    BASIC_STATE = [('JUMP', 'jumping / landing'), ('FORWARD', 'walking forward'), ('BACKWARD', 'walking back'), ('DASH_F', 'dashing forward'),
                   ('DASH_B', 'back dashing'), ('CRH', 'crouching'), ('STD', 'standing'), ('TECH', 'getting up'), ('DN_', 'getting up')]
    # guard (block) reactions, every character (2026-12-15, the Cheez bundle): act_st_name DEF / JDEF with blockstun, named
    # <id>_DRD_<pose>_<strength>_START / _Loop / _END (5060_DRD_STD_L_START, 5090_DRD_CRH_H_START) and short forms
    # (5360_DRD_CL_ST, 5430_DRD_DL_ST, DRD_CM). A victim in one of them is blocking. GRD_ (2026-12-16): the guard poses
    # (GRD_MH, GRD_CM, 5000_GRD_STD_START proximity guard, 5500_GRD_STD_ZUSA) showed as raw names in victim_move.
    GUARD_RX = re.compile(r'(^|_)(DRD|GRD)_')
    vname = lambda x, raw: 'blocking' if x.get('act_st_name') in ('DEF', 'JDEF') or GUARD_RX.search(raw or '') else None
    rows = []
    for n, c in enumerate(combos, 1):
        a, v, h = c['attacker'], c['victim'], c['first']
        f = frame(h['frame']) or {}
        rnd = c['round'] + 1
        timer = f.get('round_timer')
        move = roll_origin(h['frame'], a, mname(names, a, h['attacker_action_id']))
        if (a, h['frame']) in CAN: move = CAN[(a, h['frame'])][0]   # a Kimberly can landed (T-136)
        label = pretty(move, side_char[a])
        trade = not is_move(move, side_char[a])
        char = side_char[a]
        vst = (f.get(v) or {}).get('act_st_name')
        vmove_before = ''
        for x in reversed(lookback(h['frame'], v, 15)):
            if x.get('act_st_name') not in ('DAMAGE',):
                raw = mname(names, v, x.get('action_id'))
                vst = x.get('act_st_name'); vmove_before = vname(x, raw) or pretty(raw, side_char[v]); break
        v_guard_grab = False   # thrown straight out of a guard state (a throw after a blockstring), 2026-12-15
        # the frame the situation is read from: the hit, or for a throw the grab itself. A throw's damage lands well into the
        # throw (Ryu's about 60 frames after the grab), past the 40-frame wake-up and 25-frame blockstun windows, so wake-up
        # and blockstring throws were stored as 'neutral' (2026-12-16: 19,000 of 26,000 throws; Ryu 99%, Cammy 29%).
        sit_frame = h['frame']
        if vst in ('HOLD', 'CATCH'):
            k_ = fidx.get(h['frame'])
            if k_ is not None:   # back through the throw's damage frames, then its HOLD / CATCH frames, to the grab
                held = False
                while k_ > 0 and h['frame'] - fr[k_ - 1]['i'] <= 300:
                    st_ = fr[k_ - 1][v].get('act_st_name')
                    if st_ in ('HOLD', 'CATCH'): held = True
                    elif not (st_ == 'DAMAGE' and not held): break   # hitstun before the grab is an earlier combo
                    k_ -= 1
                sit_frame = fr[k_]['i']
        if vst in ('HOLD', 'CATCH'):
            # thrown: while held, the victim runs the thrower's animation IDs, which the victim's move table misnames
            # (Manon's command grab showed Cammy "in Cannon Spike"). Report what the victim was doing before the grab.
            vmove_before = ''
            for x in reversed(lookback(h['frame'], v, 300)):   # supers that grab run long cinematics
                if x.get('act_st_name') not in ('DAMAGE', 'HOLD', 'CATCH'):
                    raw = mname(names, v, x.get('action_id'))
                    v_guard_grab = vname(x, raw) is not None
                    vmove_before = vname(x, raw) or (next((w for k, w in BASIC_STATE if k in raw), None) if raw.startswith('BAS_') else None)
                    vmove_before = vmove_before or pretty(raw, side_char[v]); break
        if trade:
            found = False
            for x in reversed(lookback(h['frame'], a, 20)):
                mv2 = mname(names, a, x.get('action_id'))
                if is_move(mv2, side_char[a]):
                    move, label = mv2, pretty(mv2, side_char[a]); found = True; break
            # lingering hitboxes set up earlier (Arjun's Divine Pillar and Breathing Ring hit while he walks or jumps)
            if not found and side_char[a] in LINGER:
                for x in reversed(lookback(h['frame'], a, 600)):
                    mv2 = mname(names, a, x.get('action_id'))
                    if mv2.startswith(LINGER[side_char[a]]):
                        move, label = mv2, pretty(mv2, side_char[a]); trade = False; break
        ast_prev = [x.get('act_st_name') for x in lookback(sit_frame, a, 40)]
        vst_prev = [x.get('act_st_name') for x in lookback(sit_frame, v, 40)]
        vhist_prev = [x.get('blockstun') or 0 for x in lookback(sit_frame, v, 25)]
        ahist_prev = [x.get('blockstun') or 0 for x in lookback(sit_frame, a, 35)]
        # a throw pressed while defending (just out of blockstun or getting up) is a throw tech attempt, not an offensive throw.
        # Measured from the throw's first frame, as shared_core_whiffs does (blockstun in the 25 frames before it, or getting up
        # in the 30 before it; 2026-12-16, set GRXRUW4TJ: the hit row said "Throw attempt" while set_stats counted the same
        # whiffed throw as a throw tech); from the hit frame when the throw's start isn't in the last 90 frames
        if vmove_before == 'Throw attempt':
            V_t = lookback(sit_frame, v, 90)
            js = [j for j, x in enumerate(V_t) if (mname(names, v, x.get('action_id')) or '').startswith('NGS')]
            if js:
                j0 = js[-1]
                while j0 > 0 and (mname(names, v, V_t[j0 - 1].get('action_id')) or '').startswith('NGS'): j0 -= 1
                back_ = V_t[max(0, j0 - 30):j0]
                tech_ = any((x.get('blockstun') or 0) > 0 for x in back_[-25:]) or any(x.get('act_st_name') == 'GETUP' for x in back_)
            else:
                tech_ = any(bb > 0 for bb in vhist_prev) or 'GETUP' in vst_prev[-30:]
            if tech_: vmove_before = 'Throw tech attempt'
        # kind
        is_throw = move.startswith(('NGA', 'NGS')) or any(abs(t - h['frame']) <= 8 for t in throw_frames[a]) \
            or ('Throw' in move and any(0 <= h['frame'] - t <= 240 for t in throw_frames[a])) \
            or ('command grab' in label and 'whiffed' not in label) \
            or is_grab_hold(vst, label)   # command grabs (Manège Doré, Embrace, Wild Hunt)
        kind = 'throw' if is_throw else 'clean hit'
        base = base_damage(char, label)
        first_dmg = h['attacker_combo_damage'] or 0
        hstun = (h['victim_damage_info'] or {}).get('time')
        # counter hit / punish counter: read from the game when the capture has it (capture_replay v3.6+: the victim's
        # counter_dm_flag = counter hit, counter_fw_flag = punish counter, probe 2026-12-04); older captures fall back
        # to the estimate (first hit x1.15+ base damage, punish counters from hitstun below)
        flags = h.get('victim_counter')
        hit_src = 'capture' if isinstance(flags, dict) else None
        if hit_src:
            if not is_throw and flags.get('fw'): kind = 'punish counter'
            elif not is_throw and flags.get('dm'): kind = 'counter hit'
        elif not is_throw and base and first_dmg >= base * 1.15:
            kind = 'counter hit'
            c['hitstun'] = hstun
        # reversal: attacker was getting up (or in blockstun) just before starting this move
        a_frame_in_move = (f.get(a) or {}).get('action_frame') or 0
        recent_a = [x.get('act_st_name') for x in lookback(h['frame'], a, a_frame_in_move + 4)]
        reversal = 'GETUP' in recent_a[: 6] if recent_a else False
        # also a reversal: a special / super started on reversal timing straight out of blockstun
        if not reversal and move.startswith(('SPA_', 'SA', 'CAA')):
            pre = lookback(h['frame'], a, a_frame_in_move + 4)[: 6]
            reversal = any((x.get('blockstun') or 0) > 0 for x in pre[:3])
        # a wake-up hit that punish-counters a move in its recovery is a punish of that move (2026-12-16, set A65P8U5K5: a Ryu
        # Shoryuken whiffed on Akuma's wake-up, then Akuma 2MP straight out of the wake-up read "Own offense beaten by a reversal")
        woke = bool(hit_src and flags.get('fw') and not is_throw) and out_of_wakeup(fr, fidx.get(h['frame'], 0), a)   # T-255
        wake_punish = bool(reversal and hit_src and flags.get('fw') and not is_throw and vst in ATTACK_STATES)
        if wake_punish:
            reversal, kind = False, 'punish counter'
        if reversal and not is_throw:
            kind = 'reversal'
        # counter hit on a victim shown in a guard pose with no blockstun (proximity guard, 5120_DRD_CRH_L_START): a counter hit
        # needs the victim to be pressing, so the victim pressed out of the guard pose on the hit frame (2026-12-16, sets
        # 65MXMJBX7 and others: 2,800 such hits were filed "Blocking, opened up")
        pressed_from_guard = bool(hit_src and kind in ('counter hit', 'punish counter') and vst in ('DEF', 'JDEF') and not is_throw
                                  and not any(b > 0 for b in vhist_prev[-3:]))
        if pressed_from_guard:
            vmove_before = 'pressed out of guard (likely)'
        # situation
        v_recent_getup = 'GETUP' in vst_prev[-40:]
        v_recent_block = any(b > 0 for b in vhist_prev)
        a_recent_block = any(b > 0 for b in ahist_prev)
        # was the move that got hit the one that was blocked (unsafe), or a new press after the attacker was free again?
        new_press_after_block = whiff_after_block = False
        if a_recent_block:
            A_, V_ = lookback(sit_frame, a, 35), lookback(sit_frame, v, 35)
            last_bs = max(j for j, x in enumerate(A_) if (x.get('blockstun') or 0) > 0)
            v_now = next((x for x in reversed(V_) if x.get('act_st_name') != 'DAMAGE'), None)
            if v_now is not None and last_bs < len(V_):
                k_now = len(V_) - 1 - next(j for j, x in enumerate(reversed(V_)) if x is v_now)
                # a new action started after the attacker left blockstun
                # (a special or super changing action id mid-move, e.g. its landing phase, is the same move)
                def _new(j):
                    cur, prv = V_[j].get('act_st_name'), V_[j - 1].get('act_st_name')
                    if cur in ATTACK_STATES and V_[j].get('use_start'): return True   # the same special again (T-214)
                    if cur not in ATTACK_STATES or V_[j].get('action_id') == V_[j - 1].get('action_id'): return False
                    return prv not in ATTACK_STATES or prv != cur or cur == 'ATCK'
                new_press_after_block = any(_new(j) for j in range(last_bs + 1, k_now + 1))
                # the victim's move that got hit was never blocked: it started in the attacker's last blockstun frames and
                # whiffed (the attacker backdashed out; 2026-12-16, set UMAXP9WYE: a Ryu 6HP frame trap whiffed on a backdash
                # read "Unsafe move punished")
                if not new_press_after_block and V_[k_now].get('act_st_name') in ATTACK_STATES:
                    j0 = k_now
                    while j0 > 0 and V_[j0 - 1].get('act_st_name') in ATTACK_STATES and not _new(j0): j0 -= 1
                    if j0 > 0:   # its first frame is inside the 35-frame window
                        blocked_now = any((A_[j].get('blockstun') or 0) > (A_[j - 1].get('blockstun') or 0)
                                          for j in range(max(1, j0), min(len(A_), k_now + 1)))
                        whiff_after_block = not blocked_now
        if reversal: situation = 'defense'
        elif v_recent_getup: situation = 'oki'
        elif v_recent_block or (is_throw and v_guard_grab): situation = 'pressure'
        elif wake_punish: situation = 'punish'
        elif kind == 'counter hit' and vst in ATTACK_STATES and a_recent_block: situation = 'punish'
        else: situation = 'neutral'
        airborne = vst in JUMP_STATES or (h.get('victim_posY') or 0) > 0.3
        attacker_air = ((f.get(a) or {}).get('posY') or 0) > 0.3
        anti_air = bool(airborne and not attacker_air and not is_throw)
        # set up by a neutral skip (teleport, Dragonlash Kick, Spin Knuckle, Hooligan...; shared_core_antiair.NEUTRAL_SKIP):
        # the attacker started one in the last 1.5 s, the victim wasn't hit and the attacker didn't block in between,
        # and the hit isn't a Drive Reversal (2026-12-01)
        skip_by = None
        A_s, V_s = lookback(h['frame'], a, 90), lookback(h['frame'], v, 90)
        for j_ in range(len(A_s) - 1, -1, -1):
            lab_ = pretty(mname(names, a, A_s[j_].get('action_id')) or '', side_char[a])
            if shared_core_antiair.is_neutral_skip(lab_):
                if (not any(x.get('act_st_name') == 'DAMAGE' for x in V_s[j_:])
                        and not any((x.get('blockstun') or 0) > 0 for x in A_s[j_:]) and 'Drive Reversal' not in (label or '')):
                    skip_by = lab_
                break
        if shared_core_antiair.is_neutral_skip(label): skip_by = label
        # what the victim was doing
        def v_motion():
            # the victim's movement just before the hit (2026-12-04, shog): the last free-state frame before it, within 20 frames
            # for a strike; a throw's damage lands well after the grab, so look back up to 150 frames to the frame before the grab
            for x in reversed(lookback(h['frame'], v, 150 if is_throw else 20)):
                if x.get('act_st_name') in MOVE_STATES:
                    n_ = mname(names, v, x.get('action_id'))
                    return 'forward' if n_.startswith(('BAS_FORWARD', 'BAS_DASH_F')) else 'back' if n_.startswith(('BAS_BACKWARD', 'BAS_DASH_B')) else 'still'
            return 'still'
        # T-146 (shog, 2026-12-19): a move out of wake-up / blockstun is split by sf6-coach-shog's wake-up classes: invincible
        # reversal (Drive Reversal; invincible, armor or counter from frame 1 by frame data) vs wake-up button (the rest,
        # lights included: one lens counted both before, 54 of 81 in one player's sets were lights). shotokan/revlens.py
        if reversal: lens = revlens.lens_for(side_char[a], label)
        elif airborne and not is_throw: lens = 'Jumped'
        elif skip_by: lens = 'Neutral skip'
        elif attacker_air and not is_throw: lens = 'Jumped in on (no anti-air)'
        elif is_throw: lens = 'Blocking, opened up' if (v_recent_block or v_recent_getup or v_guard_grab) else WALK_LENS['throw'][v_motion()]
        elif vst in ATTACK_STATES or vst == 'PARRY' or pressed_from_guard:
            vmove = mname(names, v, (f.get(v) or {}).get('action_id'))
            v_recent_hit = pressed_from_guard and any((x.get('hitstun') or 0) > 0 for x in lookback(sit_frame, v, 25))
            # the victim's move just before the hit (vmove_before): on the hit frame a checked Drive Impact already shows hitstun, so
            # the old test on vmove only caught armor-absorbed hits (now 'Armor absorbed', 2026-12-16)
            # 2026-12-17, T-87 (shog): a hit on a Drive Rush gets this lens too (the 'Drive Rush' label was never matched: 1,933
            # hits read "Counter-hit at mid range" and the like); a hit on a Drive Reversal (ATK_CTA_4) does not, it takes the
            # lenses below (a baited reversal is whiff / unsafe move punished). Raw names and labels as in pretty(); T-90 brings
            # one move vocabulary.
            dr_di = ((vmove.startswith(('ATK_CTA', 'DRIVE_RUSH')) and not vmove.startswith('ATK_CTA_4'))
                     or (vmove_before or '').startswith(('Drive Impact', 'Drive Rush')))
            if dr_di: lens = 'Drive Rush / Impact checked'
            elif wake_punish: lens = 'Unsafe move punished' if a_recent_block and not whiff_after_block else revlens.punish_lens(side_char[a], label, woke)   # T-255
            elif a_recent_block and new_press_after_block: lens = 'Pressed after turn ended'   # their move was blocked, then they pressed again once the attacker was free
            elif a_recent_block and whiff_after_block: lens = 'Whiff punished'   # pressed as the attacker left blockstun, whiffed (backdash)
            elif a_recent_block: lens = 'Unsafe move punished'            # their move was blocked, then punished in its recovery
            elif v_recent_getup: lens = 'Challenging okizeme'             # pressed on wake-up into the oki
            elif v_recent_block or v_recent_hit: lens = 'Challenging pressure'   # pressed in their blockstring / pressure (or a frame trap after a hit)
            elif kind == 'punish counter': lens = revlens.punish_lens(side_char[a], label, woke)   # caught in the recovery of a whiffed move, or a meaty beaten by a wake-up reversal
            else: lens = 'Counter-hit at mid range'                       # pressed in neutral, counter-hit on startup
        elif vst in ('DEF', 'JDEF') or v_recent_block: lens = 'Blocking, opened up'
        elif vst in MOVE_STATES: lens = WALK_LENS['strike'][v_motion()]
        else: lens = 'Unclear / super'
        if c.get('armor'):   # absorbed by armor (is_armor_absorb, 2026-12-16): not a clean hit, a combo starter or a lethal chance
            kind, lens, anti_air, reversal = 'armor', 'Armor absorbed', False, False
            vst = (f.get(v) or {}).get('act_st_name')
            vmove_before = pretty(mname(names, v, (f.get(v) or {}).get('action_id')), side_char[v])
        rows.append(dict(hit_id=f'{rid[:3]}-{n:02d}', set_id='Set 1', game_id=rid, game_no=game_no, round=rnd,
                         round_timer=timer, frame=h['frame'], attacker=side_name[a], victim=side_name[v],
                         damage=c['damage'], recoverable=c.get('recoverable') or 0, white_cashed=c.get('white_cashed') or 0, hits_in_combo=len(c['hits']), starter=label, starter_raw=move,
                         first_hit_type=hit_src, hit_kind=kind, first_hit_damage=first_dmg, first_hitstun=hstun,
                         anti_air=anti_air, situation=situation, lens=lens,   # both players (2026-11-28; was the focus player only)
                         victim_state=vst, victim_move=vmove_before, note='reversal' if reversal else ('throw vs Drive Parry' if c.get('vs_parry') else ('trade' if trade else None))))

    # punish counter = counter hit with +2 hitstun over that move's counter-hit hitstun
    by = C.defaultdict(list)
    # (estimate only: hits whose kind came from the capture, first_hit_type 'capture', are left as read)
    for r in rows:
        if r['hit_kind'] == 'counter hit' and r['first_hitstun'] and r['first_hit_type'] != 'capture': by[(r['attacker'], r['starter'])].append(r['first_hitstun'])
    for r in rows:
        if r['first_hit_type'] == 'capture':
            pc = r['hit_kind'] == 'punish counter'
        elif r['hit_kind'] == 'counter hit' and r['first_hitstun']:
            lo = min(by[(r['attacker'], r['starter'])])
            pc = r['first_hitstun'] >= lo + 2 and len(set(by[(r['attacker'], r['starter'])])) > 1
            if pc: r['hit_kind'] = 'punish counter'
        else:
            pc = False
        if pc:
            if r['situation'] == 'neutral': r['situation'] = 'punish'
            if r['lens'] == 'Counter-hit at mid range': r['lens'] = 'Whiff punished'
        r['lens'] = revlens.throw_lens(r['lens'], r['victim_move'])   # whiff punishes exclude throws (shog, 2026-12-12)

    # ---- events
    events = []

    def burnout_event(side, sn, n):
        """The burnout whose flag is set from frame index sn to n (excluded; len(fr): still set when the capture ends). Its length
        ends with the round's last fight frame, not in the frames after the K.O. or the wait for the next round (T-195)."""
        lethal = lethal_burnout_at(fr, side, sn)   # module level since 2026-12-16 (shared with shotokan/burnout.py)
        start, stop = fr[sn], gamestate.fight_stop(fr, sn, n)
        last = stop == len(fr) or (gamestate.fight_over(fr[stop]) and not any(f.get('fight_st') == 4 for f in fr[stop:]))   # no fight after it
        note = f"{(fr[min(stop, len(fr) - 1)]['i'] - start['i']) / 60:.1f}s" + (', to the end of the game' if last else '')
        return dict(game_id=rid, round=start['round'] + 1, round_timer=start['round_timer'], frame=start['i'],
                    player=side_name[side], type='lethal burnout' if lethal else 'burnout',
                    note=note + (' (spent for a combo that killed; not counted as a burnout)' if lethal else ''))
    for side in ('p1', 'p2'):
        start = None
        for n, f in enumerate(fr):
            b = bool(f[side]['burnout'])
            if b and start is None: start = n
            if not b and start is not None:
                events.append(burnout_event(side, start, n)); start = None
        if start is not None: events.append(burnout_event(side, start, len(fr)))   # still burnt out when the capture ends
    for typ, lst in (('perfect parry', perfect_events), ('throw tech', tech_events), ('drive reversal', dr_events)):
        for p, fi, rnd in lst:
            ff = frame(fi) or {}
            events.append(dict(game_id=rid, round=rnd, round_timer=ff.get('round_timer'), frame=fi, player=side_name[p], type=typ, note=None))

    # ---- Drive Rush types, from the opponent's state on the frame the Drive Rush starts:
    #   'combo drive rush cancel'    - opponent getting hit (DAMAGE state), i.e. cancelled from a confirmed hit
    #   'pressure drive rush cancel' - opponent blocking (DEF state or blockstun), i.e. in a blockstring
    #   'whiff drive rush cancel'    - a 3-bar cancel with the opponent neither hit nor blocking (cancelled from a whiffed button)
    #   'raw drive rush'             - not a cancel (Drive Parry > Drive Rush, 1 bar in all), wherever the opponent is
    # note = the move it came out of, plus damage the opponent took in the next 90 frames
    for side, opp in (('p1', 'p2'), ('p2', 'p1')):
        prev = None
        for k, f in enumerate(fr):
            n = mname(names, side, f[side]['action_id'])
            if n != prev and n.startswith(('ATK_CTA_RUSH', 'ATK_CTA_DASH', 'DRIVE_RUSH')):   # Chun-Li / C. Viper carry a bare DRIVE_RUSH
                o = f[opp]
                st = o.get('act_st_name')
                # a cancel costs 3 bars in one drop (about 10 frames in), or all that is left when under 3 bars (cancel_drop);
                # Drive Parry > Drive Rush costs 0.5 + 0.5, even in a blockstring
                cancel = any(cancel_drop(fr[j - 1][side].get('drive'), fr[j][side].get('drive')) for j in range(max(1, k - 5), min(len(fr), k + 25)))
                typ = ('raw drive rush' if not cancel else 'combo drive rush cancel' if st == 'DAMAGE' else
                       'pressure drive rush cancel' if st == 'DEF' or (o.get('blockstun') or 0) > 0 else 'whiff drive rush cancel')
                came = next((mname(names, side, fr[j][side]['action_id']) for j in range(k - 1, max(0, k - 40), -1)
                             if mname(names, side, fr[j][side]['action_id']) != n), None)
                dmg = o['hp'] - min(fr[j][opp]['hp'] for j in range(k, min(len(fr), k + 90)))
                events.append(dict(game_id=rid, round=f['round'] + 1, round_timer=f['round_timer'], frame=f['i'], player=side_name[side], type=typ,
                                   note=f"from {pretty(came, side_char[side]) if came else '?'}; {dmg} damage in the next 1.5s"))
            prev = n

    # ---- rounds & game result
    played = sorted(set(f['round'] for f in fr))
    rr = [r for r in info.get('round_results', []) if r['round'] - 1 in played and r['finish_type']]
    winners = [side_name['p1'] if r['win_player'] == 0 else side_name['p2'] for r in rr]
    if not info.get('round_results'):
        # local / offline captures carry no round results: the first player to reach 0 HP loses the round; on a timeout, more HP wins
        winners = []
        for r_ in played:
            fs = [f for f in fr if f['round'] == r_]
            ko = next((f for f in fs if f['p1']['hp'] <= 0 or f['p2']['hp'] <= 0), None)
            if ko: winners.append(side_name['p2'] if ko['p1']['hp'] <= 0 and ko['p2']['hp'] > 0 else side_name['p1'] if ko['p2']['hp'] <= 0 and ko['p1']['hp'] > 0 else None)
            elif fs and fs[-1]['round_timer'] <= 0 and fs[-1]['p1']['hp'] != fs[-1]['p2']['hp']: winners.append(side_name['p1'] if fs[-1]['p1']['hp'] > fs[-1]['p2']['hp'] else side_name['p2'])
            else: winners.append(None)
        winners = [w for w in winners if w]

    # ---- timings: what each player does after blockstun ends and on wake-up (frames until first action)
    timings = capture_timings(fr, names, side_char, side_name, rid)

    # ---- move usage
    usage = {}
    for side in ('p1', 'p2'):
        cnt, prev, plab = C.Counter(), None, None
        for f in fr:
            a = f[side]['action_id']
            if (a != prev or f[side].get('use_start')) and not (plab and MV.is_part(mname(names, side, a))):   # a later part is no use (T-219)
                lab = pretty(mname(names, side, a), side_char[side])
                core = re.sub(r' \((L|M|H|OD)\)$', '', lab).split(' > ')[0]
                # count a move once per use: its later phases (another action id, same move) don't count again.
                # Not while being thrown or hit (2026-12-15): a held player runs the thrower's animation IDs, which their
                # move table misnames (a held player read as a "Throw attempt", NGS)
                if (f[side]['action_frame'] or 0) <= 1 and (core != plab or f[side].get('use_start')) and f[side].get('act_st_name') not in ('HOLD', 'DAMAGE'):
                    n = mname(names, side, a)
                    # DRIVE_RUSH: Chun-Li's and C. Viper's Drive Rush (no ATK_ prefix; not counted before 2026-12-16)
                    if n.startswith(('ATK_', 'SPA_', 'SA', 'CAA', 'NGS', 'DPA', 'DRIVE_RUSH')) or 'JUMP_F_START' in n or 'JUMP_B_START' in n or 'JUMP_N' in n or any(n.startswith(k) for k, _ in CHAR_SPECIALS.get(side_char[side], [])):
                        cnt[lab] += 1
                plab = core
            prev = a
        usage[side_name[side]] = cnt.most_common()

    # ---- resource log: Drive and super spent per round, by what it was spent on
    #   Drive drops are counted while the player isn't being hit or blocking (so chip and Drive Impact on block don't count);
    #   super spends are each drop of the super gauge (1 bar = 10,000), labelled with the move being performed.
    resources = []
    def drive_cat(lab, raw=''):
        for k in ('Drive Rush', 'Drive Parry', 'Drive Impact', 'Drive Reversal'):
            if lab.startswith(k): return k
        if is_super_jump(raw): return 'Super Jump'   # C. Viper's High Jump: 1 bar (2026-12-16; 'other' before)
        if '(OD)' in lab or lab.endswith('_OD') or '_EX' in lab or ONE_BAR.match(raw or ''): return 'OD specials'
        return 'other'
    for side in ('p1', 'p2'):
        per = {}
        for k in range(1, len(fr)):
            a, pa = fr[k][side], fr[k - 1][side]
            rnd = fr[k]['round'] + 1
            R = per.setdefault(rnd, dict(game_id=rid, round=rnd, player=side_name[side], drive={c: 0 for c in ('Drive Rush', 'Drive Parry', 'Drive Impact', 'Drive Reversal', 'OD specials', 'Super Jump', 'other')},
                                          supers=[], burnouts=0, drive_end=None, super_end=None, drc=0))
            st_ = a.get('act_st_name')
            stunned = st_ in STUN_ST or (a.get('blockstun') or 0) > 0 or (a.get('hitstun') or 0) > 0
            dd = (pa.get('drive') or 0) - (a.get('drive') or 0)
            if dd > 0 and not stunned and not pa.get('burnout'):   # (the drop that empties the gauge starts burnout on the same frame)
                raw_ = mname(names, side, a.get('action_id')); lab = pretty(raw_, side_char[side])
                cat = drive_cat(lab, raw_)
                if cat == 'other' and dd >= 15000: cat = 'OD specials'   # a 2-bar drop at once is an OD move
                R['drive'][cat] += dd
                if cat == 'Drive Rush' and cancel_drop(pa.get('drive'), a.get('drive')): R['drc'] += dd      # a Drive Rush cancel's drop (3 bars, or the rest of the gauge)
            ds = (pa.get('super') or 0) - (a.get('super') or 0)
            in_super = st_ == 'SUPER'
            if ds >= 5000:
                raw_ = mname(names, side, a.get('action_id')); lab = pretty(raw_, side_char[side])
                last = R['supers'][-1] if R['supers'] else None
                # one super, not two, when the player never left the super animation since the last drain and this drain isn't
                # a fresh super start: e.g. Terry's SA2 takes a 3rd bar after it starts (and a 3rd hit for 1 Drive bar)
                cont = last is not None and all(fr[j][side].get('act_st_name') == 'SUPER' for j in range(last['_k'], k + 1))
                if cont and not re.search(r'_start$', raw_, re.I):
                    last['bars'] = round(last['bars'] + ds / 10000, 1); last['_k'] = k
                    if last['bars'] > last['level']: last['extended'] = True
                else:
                    R['supers'].append(dict(round_timer=fr[k]['round_timer'], bars=round(ds / 10000, 1), move=lab, _k=k,
                                            level=min(3, max(1, round(ds / 10000))), extended=False, drive=0))
            # Drive spent while a super is running (Terry's SA2 3rd hit) goes on that super too
            if in_super and dd > 0 and not pa.get('burnout') and R['supers'] and all(fr[j][side].get('act_st_name') == 'SUPER' for j in range(R['supers'][-1]['_k'], k + 1)):
                R['supers'][-1]['drive'] = round(R['supers'][-1]['drive'] + dd / 10000, 2)
            R['drive_end'] = a.get('drive'); R['super_end'] = a.get('super')
        burn_ev = C.Counter(e['round'] for e in events if e['player'] == side_name[side] and e['type'] == 'burnout')
        for R in per.values():
            for x in R['supers']:
                x.pop('_k', None)
                if x['extended']: x['move'] += ' extended'
            R['burnouts'] = burn_ev.get(R['round'], 0)
            R['drive_bars'] = {c: round(v / 10000, 2) for c, v in R['drive'].items()}; del R['drive']
            R['drive_total_bars'] = round(sum(R['drive_bars'].values()), 2)
            R['drive_rush_cancel_bars'] = round(R.pop('drc') / 10000, 2)   # part of drive_bars['Drive Rush'] spent on cancels (rest = raw)
            R['super_bars'] = round(sum(x['bars'] for x in R['supers']), 1)
            resources.append(R)

    # ---- Drive efficiency: per-combo spend / gain, knockdown advantage, contact gains and losses, parries
    STAGE_EDGE = 7.65            # |posX| at the corner (largest seen in captures ~7.70)

    def stun_at(fr, k0, v):
        """1 when the victim was stunned (dizzy) as the combo started (2026-12-02): the capture's dizzy flag (piyo_now_flag, recorded
        since 2026-12-02) in the 5 frames up to the first hit, or, for older captures, the victim in the dizzy loop (action 353,
        after the 293 / 294 guard break) just before it."""
        win = [fr[j][v] for j in range(max(0, k0 - 5), k0 + 1) if fr[j]['round'] == fr[k0]['round']]
        if any('dizzy' in p for p in win):
            return int(any(p.get('dizzy') for p in win))
        return int(any(p.get('action_id') == 353 for p in win[:-1]))   # the dizzy loop (after the 293 / 294 guard break)

    def back_dist(vx, ax):       # victim's distance to the wall behind them (away from the attacker); nearest wall if level
        if vx is None: return None
        if ax is None or ax == vx: return round(STAGE_EDGE - abs(vx), 2)
        return round(max(0.0, STAGE_EDGE - vx if vx > ax else STAGE_EDGE + vx), 2)
    REGEN = 60                   # per-frame rises up to this are passive regen (40, or 60-100 walking forward)
    VICTIM_BUSY = {'DAMAGE', 'DOWN', 'NOKI', 'GETUP', 'UKEMI', 'HOLD'}
    other = {'p1': 'p2', 'p2': 'p1'}
    k_of = lambda fi: fidx.get(fi, 0)
    def fam(n):                  # move family, so a special's _LAND / _END recovery isn't read as a new action
        return re.sub(r'_(START|END|LAND|LAND_EX|Loop|HIT|MISS|AIR|PART|\d+)$', '', re.sub(r'_PART_(L|M|H|OD)$', '_PART', n or ''))
    ROUTE_SKIP = re.compile(r'^(BAS_|DMG|\d{4}_|DRD|GRD|NGD|DEM|COM|WIN|LOSE|_\d+)|_LAND$|LAND$|Landing')
    # Mai's flame stocks per frame (2026-12-01, tools/mai_stocks.py); powered specials are tagged "(Homura)" in combo routes
    STK = {s_: mai_stocks.timeline(fr, s_, 'p2' if s_ == 'p1' else 'p1') for s_ in ('p1', 'p2') if mai_stocks.is_mai(side_char[s_])}
    CANSTK = {s_: kimberly_stocks.timeline(fr, s_) for s_ in CANS}   # Kimberly's spray cans (T-136): route steps 'Spray can' / 'Double Spray Cans'

    DENJIN = {s_: denjin_charge.timeline(fr, s_) for s_ in ('p1', 'p2') if denjin_charge.is_ryu(side_char[s_])}   # Ryu's charge (T-242)

    def combo_route(a, ks, ke_, starter, hit_ks=(), cans=()):
        """Route steps between frames ks..ke_: move labels, DR (1-bar Drive Rush from a Drive Parry) / DRC (Drive Rush cancel,
        3 bars; 'DRC (burnout)' when it drains the gauge), SJC (C. Viper's super jump cancel, 1 bar; 2026-12-16), the Drive
        Parry tap dropped. A move named again is a step only when it is a new use, not a later part or hit of the same one
        (comboroutes.new_use, T-267). cans: [(frame index, label, throw frame)] of Kimberly's spray cans that hit in the combo, a step
        each where it landed (thrown earlier, so not a step of its own; T-136).
        With hit_ks (frame indexes of the combo's hits), a move step is kept only if one of those hits lands between its start and
        the next step's start (2026-11-30: drops moves that whiffed inside the combo window); Drive Rush steps are always kept."""
        steps, prev, prev_raw, first = [], None, '', {}   # first: label -> the action id its last use began with

        def raw_at(j):           # Blanka's roll loop -> the roll that started it
            nm = mname(names, a, fr[j][a].get('action_id'))
            if side_char[a] == 'Blanka' and nm and nm.startswith(('SPA_ROLLING', 'SPA_BST_ROLLING')) and 'START' not in nm:
                for k_ in range(j - 1, max(-1, j - 150), -1):
                    raw_ = mname(names, a, fr[k_][a].get('action_id')) or ''
                    if raw_.startswith(('SPA_ROLLING', 'SPA_BST_ROLLING')) and 'START' in raw_: return raw_
            return nm

        def began(j, nm):        # the action id a use already running at frame j began with
            lab, q = pretty(nm, side_char[a]), j
            while q > 0 and j - q < 120 and not CR.restarted(fr[q][a], fr[q - 1][a]) and not fr[q][a].get('use_start'):
                n_ = raw_at(q - 1)
                if not n_ or ROUTE_SKIP.search(n_) or pretty(n_, side_char[a]) != lab: break
                q -= 1
            return fr[q][a].get('action_id')
        for j in range(ks, min(len(fr), ke_ + 1)):
            aid = fr[j][a].get('action_id')
            if aid is None: continue
            over = aid == prev and (fr[j][a].get('use_start') or CR.restarted(fr[j][a], fr[j - 1][a]))
            if aid == prev and not over: continue
            prev = aid
            nm = mname(names, a, aid)
            if is_super_jump_start(nm):   # C. Viper's super jump cancel (SJC, 1 bar; 2026-12-16: skipped as BAS_ before)
                prev_raw = nm
                if not (steps and steps[-1][1] == 'SJC'): steps.append((j, 'SJC', False))
                continue
            if not nm or ROUTE_SKIP.search(nm): continue
            if steps and MV.is_part(nm): prev_raw = nm; continue   # the last step's own later part (T-219)
            nm = raw_at(j)
            lab = pretty(nm, side_char[a])
            if a in STK and mai_stocks.is_powered(aid, fr[j - 1][a].get('action_id') if j else None, fr[j][a].get('act_st_name')): lab += ' (Homura)'
            if over and (not steps or steps[-1][1] != lab): continue   # an action starting over is only ever a repeat of the last step
            if lab == 'Drive Rush':
                lab = 'DR' if prev_raw.startswith('DPA') else 'DRC'
                if lab == 'DRC' and not fr[j - 1][a].get('burnout') and any(fr[x][a].get('burnout') for x in range(j, min(len(fr), j + 20))):
                    lab = 'DRC (burnout)'
            prev_raw = nm
            if lab == 'Drive Parry': continue
            again = False
            if lab in first and not lab.startswith('DR'):
                k_, start = first[lab]
                again = CR.new_use(fr[j][a], fr[j - 1][a], start, lab, MV.is_part(nm), between=steps[-1][1] != lab,
                                   free=any(fr[x][a].get('act_st_name') in MOVE_STATES and fr[x][a].get('action_id') != aid for x in range(max(k_, steps[-1][0]), j)))
            if steps and steps[-1][1] == lab and not again: continue
            if again or lab not in first: first[lab] = (j, aid if steps or j > ks else began(j, nm))
            steps.append((j, lab, again))
        thrown = {}
        for j, lab, t_ in sorted(cans):   # one can is one step however often it hits; another throw is a new one
            steps.append((j, lab, thrown.get(lab) not in (None, t_))); thrown[lab] = t_
        steps.sort(key=lambda x: x[0])
        if hit_ks or cans:
            kept, at_ = [], {(j, lab) for j, lab, _ in cans}
            for n_, (j, lab, again) in enumerate(steps):
                end = steps[n_ + 1][0] if n_ + 1 < len(steps) else ke_ + 1
                if lab.startswith(('DR', 'DRC', 'SJC')) or (j, lab) in at_ or any(j <= h < end for h in hit_ks): kept.append((lab, again))
            out = [lab for i, (lab, again) in enumerate(kept) if not i or kept[i - 1][0] != lab or again]
            while out and out[-1].startswith(('DR', 'DRC', 'SJC')): out.pop()   # a rush (or super jump) after the last hit isn't part of the combo
        else:
            out = [x[1] for x in steps]
        idx = next((i for i, x in enumerate(out) if x == starter or x == starter + ' (Homura)'), None)
        if idx is not None: out = out[idx:]
        return ' > '.join(out)
    objects_ = []   # the capture's projectiles, read once when a route needs them

    def projectile_step(a, hit_ks):
        """The route of a combo with no move step of the attacker's (T-219): the projectile that touched the opponent on one of
        its hits, thrown before the window while the player walked, dashed or rushed in behind it. '' without one in the log."""
        if not d.get('projectiles'): return ''
        if not objects_:
            import shared_core_projectiles as PR
            objects_.append(PR.instances(d.get('projectiles'), fidx, d.get('projectile_pos')))
        for x in objects_[0]:
            if x['side'] != a or x['kc'] is None or not any(abs(x['kc'] - k) <= 2 for k in hit_ks): continue
            p = next((fr[j][a] for j in range(x['k0'], max(-1, x['k0'] - 40), -1) if fr[j][a].get('raw_action_id') == x['master']), None)
            raw_ = mname(names, a, p['action_id'] if p else x['master'])   # the thrower's own frame has the strength label
            if is_move(raw_, side_char[a]): return pretty(raw_, side_char[a])
        return ''
    labels_ = {}
    def label_of(a, j):
        i = fr[j][a].get('action_id')
        if (a, i) not in labels_: labels_[a, i] = pretty(mname(names, a, i), side_char[a])
        return labels_[a, i]
    costs, paid_grabs = [], set()   # paid_grabs: (attacker, first frame index of the hold) of the grabs whose cost a row has (T-309)
    for r, c in zip(rows, combos):   # what each combo cost (share_spending)
        a, v = c['attacker'], c['victim']; raw_ = lambda j: mname(names, a, fr[j][a].get('action_id'))
        k0 = k_of(c['first']['frame']); kl = k_of(max(h['frame'] for h in c['hits'])); throw = r['hit_kind'] == 'throw'
        # attacker free: first frame after the last hit in a movement state, or starting a new action they chose that is not
        # the move's own recovery part and not a cancel (attacker_free, shared with shotokan/safejump.py; 2026-12-16)
        ka = None if r['hit_kind'] == 'armor' else attacker_free(fr, a, kl, raw_, char=side_char[a])
        paid = starter_paid(fr, a, k0, raw_, lambda j: label_of(a, j), r['starter'] or '', side_char[a])
        if throw: paid['drive'] = {}   # grab_spend has it
        grab = grab_start(fr, a, v, k0, raw_) if throw else None
        if grab and (a, grab[0]) in paid_grabs: grab = None   # Jamie's Tenshin (OD) has two rows in one hold: the first one has the cost
        if grab: paid_grabs.add((a, grab[0]))
        costs.append(dict(a=a, absorbed=r['hit_kind'] == 'armor', first=k0, last=kl, free=ka, end=ka or min(len(fr) - 1, kl + 60), paid=paid,
                          grab=(grab[1], grab_spend(fr, a, k0, grab)) if grab else None))
    spent = share_spending(fr, costs)
    for n_row, (r, c) in enumerate(zip(rows, combos)):
        a, v = c['attacker'], c['victim']
        k0 = k_of(c['first']['frame']); kl = k_of(max(h['frame'] for h in c['hits']))
        # victim actionable again: first frame after the last hit out of hitstun / knockdown / wake-up
        # (a knocked-down victim is free on the first frame out of the knockdown / wake-up states, even if that frame
        #  blocks a meaty or gets hit by one; otherwise on the first frame out of hitstun)
        kv, knocked = None, False
        for j in range(kl + 1, min(len(fr), kl + 400)):
            if fr[j]['round'] != fr[kl]['round']: break
            st_ = fr[j][v].get('act_st_name')
            if st_ in ('DOWN', 'NOKI', 'GETUP', 'UKEMI'): knocked = True; continue
            if knocked or (st_ not in ('DAMAGE', 'HOLD') and not (fr[j][v].get('hitstun') or 0)): kv = j; break
        rise = None
        if knocked:
            for j in range(kl, kv or kl):
                n_ = mname(names, v, fr[j][v].get('action_id'))
                if 'TECH_BR' in n_: rise = 'back recovery'; break
                if 'TECH_FN' in n_: rise = 'normal recovery'; break
                if 'DN_STD' in n_: rise = 'hard knockdown'
        ka = costs[n_row]['free']
        r['kd_adv'] = (kv - ka) if (kv is not None and ka is not None) else None
        if r['kd_adv'] is not None and kv > ka: r['kd_adv'] -= flash_frames(fr, a, ka, kv, lambda j: mname(names, a, fr[j][a].get('action_id')))   # T-248
        # a player who was only free after the round's end: how long that took is up to the frames the recording kept (T-195)
        if r['kd_adv'] is not None and gamestate.fight_over(fr[max(ka, kv)]): r['kd_adv'] = None
        # the victim never got free before the attacker hit again (a split combo / juggle reset): no advantage to measure
        nxt = [k_of(c2['first']['frame']) for c2 in combos if c2['attacker'] == a and k_of(c2['first']['frame']) > kl]
        if nxt and kv is not None and min(nxt) <= kv: r['kd_adv'] = None
        # outside knockdowns this is plain frame advantage after the combo; very large values come from crumples / Drive Impact
        # clashes the rules above don't model, so they're left out
        if r['kd_adv'] is not None and not knocked and abs(r['kd_adv']) > 60: r['kd_adv'] = None
        # the combo was cancelled into a move the victim blocked, or the exchange went on (2026-12-16): the frame advantage
        # belongs to that blockstring, not to the combo (Ryu 5HP > Hashogeki blocked read +28, then -56 from the cancel rule)
        if r['kd_adv'] is not None and not knocked and ka > kv and any((fr[j][v].get('blockstun') or 0) > 0
                                                                       or fr[j][a].get('act_st_name') in ('DAMAGE', 'HOLD') for j in range(kv, ka)):
            r['kd_adv'] = None
        if r['kd_adv'] is not None and hit_before_free(fr, a, kl, ka): r['kd_adv'] = None
        r['kd_busy'] = None if r['kd_adv'] is None else int(kept_busy(fr, a, kl, ka, lambda j: mname(names, a, fr[j][a].get('action_id')), side_char[a]))
        r['knockdown'] = rise or ('knockdown' if knocked else None)
        # the Drive gained and taken from 20 frames before the first hit to the attacker being free; what it cost: share_spending
        ke = costs[n_row]['end']; gain = vdd = 0
        for j in range(max(1, k0 - 20), ke + 1):
            x, px, y, py = fr[j][a], fr[j - 1][a], fr[j][v], fr[j - 1][v]
            dd = (x.get('drive') or 0) - (px.get('drive') or 0)
            if dd > REGEN: gain += dd
            if j >= k0 - 1:
                vd = (y.get('drive') or 0) - (py.get('drive') or 0)
                if vd < 0 and not py.get('burnout'): vdd -= vd
        r['drive_spent'] = round(spent[n_row]['drive'] / 10000, 2); r['drive_gained'] = round(gain / 10000, 2)
        r['drive_damage'] = round(vdd / 10000, 2); r['super_spent'] = round(spent[n_row]['super'] / 10000, 2)
        px_ = fr[min(len(fr) - 1, kv or ke)][v].get('posX')
        r['corner_dist'] = round(STAGE_EDGE - abs(px_), 2) if px_ is not None else None
        r['victim_drive_after'] = round((fr[min(len(fr) - 1, kv or ke)][v].get('drive') or 0) / 10000, 2)
        # combo route (2026-11-30): the attacker's moves from the starter to the last hit, in review notation; resources and
        # life before / after, so the database can hold every combo and a route library can be checked for missed lethals
        # Kimberly's cans that hit in the combo (T-136): a step where each one landed, and their hits aren't the button's she was in
        cans_ = [(k_of(h['frame']), pretty(CAN[(a, h['frame'])][0], side_char[a]), CAN[(a, h['frame'])][1]) for h in c['hits'] if (a, h['frame']) in CAN]
        r['route'] = combo_route(a, max(0, k0 - 25), kl, r['starter'], sorted(k_of(h['frame']) for h in c['hits'] if (a, h['frame']) not in CAN), cans_)
        if not r['route']: r['route'] = projectile_step(a, [k_of(h['frame']) for h in c['hits']])   # T-219
        if r['hit_kind'] == 'armor':   # no combo: no combo_routes row (route library, lethal check, combo efficiency), no knockdown
            r['route'], r['knockdown'], r['kd_adv'], r['kd_busy'] = None, None, None, None
        before = fr[max(0, c.get('grab', k0) - 1)]   # a grab whose hold took life before its logged hit: from the grab on (T-224)
        r['drive_before'] = round((before[a].get('drive') or 0) / 10000, 2)
        r['super_before'] = round((before[a].get('super') or 0) / 10000, 2)
        r['victim_hp_before'] = before[v].get('hp')
        r['attacker_hp_before'] = before[a].get('hp')   # Critical Art needs the attacker at 25% life or less (lethal check, 2026-12-01)
        if a in STK or a in CANSTK or a in DENJIN:   # stocks in hand when the starter began: walk back through an opening special so its own stock counts
            js = max(0, k0 - 1)
            while js > 0 and k0 - js < 90 and fr[js][a].get('act_st_name') in ('SPECIAL', 'SUPER') and fr[js - 1]['round'] == fr[js]['round']:
                js -= 1
            if cans_: js = min([js] + [x[2] for x in cans_])   # before the throw of a can that hit in it, so that can counts (T-136)
            if a in DENJIN:   # no walk back: it would pass a Denjin Charge the starter came right out of; before() knows a starter that used it
                r['stocks_before'] = denjin_charge.before(r['route'] or r['starter'], DENJIN[a][max(0, k0 - 1)])
            else: r['stocks_before'] = (STK.get(a) or CANSTK.get(a))[js]
        else:
            r['stocks_before'] = None
        end_ = fr[min(len(fr) - 1, kv or ke)]
        r['victim_hp_after'] = end_[v].get('hp')
        r['killed'] = int(any((fr[j][v].get('hp') or 0) <= 0 for j in range(k0, min(len(fr), (kv or ke) + 1)) if fr[j]['round'] == fr[k0]['round']))
        cs = fr[k0][v].get('posX')
        r['corner_dist_start'] = round(STAGE_EDGE - abs(cs), 2) if cs is not None else None
        ax_ = fr[k0][a].get('posX')
        r['dist_start'] = round(abs(ax_ - cs), 2) if (ax_ is not None and cs is not None) else None   # players' distance at the first hit
        # carry (2026-12-01): the victim's distance to the wall behind them (the side away from the attacker), at the first hit
        # and when the combo ends. corner_dist is to the nearest wall, so a side switch read as negative carry; this doesn't.
        # A victim pushed to the far side of the attacker ends with the whole stage behind them (a big back_dist_end).
        r['back_dist_start'] = back_dist(cs, ax_)
        r['back_dist_end'] = back_dist(end_[v].get('posX'), end_[a].get('posX'))
        r['carry'] = round(r['back_dist_start'] - r['back_dist_end'], 2) if None not in (r['back_dist_start'], r['back_dist_end']) else None
        vx1, ax1 = end_[v].get('posX'), end_[a].get('posX')   # side switch: the players swapped sides (a corner escape, or giving the corner up)
        r['side_switch'] = int((cs > ax_) != (vx1 > ax1)) if None not in (cs, ax_, vx1, ax1) and cs != ax_ and vx1 != ax1 else None
        r['stun'] = stun_at(fr, k0, v)
        r['kill_rush_frame'], r['kill_rush_height'] = CR.kill_rush(fr, a, v, sorted(k_of(h['frame']) for h in c['hits'])) if side_char[a] == 'Ed' else (None, None)   # T-265
        r['install'] = int((fr[k0][a].get('buff') or 0) > 0)   # level 2 install / mode running at the first hit (buff = style_timer; 2026-12-02)

    # contact gains / losses and parry regain, per player per round (added to the resource rows)
    contact = {}
    for side in ('p1', 'p2'):
        o = other[side]
        for k in range(1, len(fr)):
            x, px, y = fr[k][side], fr[k - 1][side], fr[k][o]
            if px.get('burnout') or fr[k]['round'] != fr[k - 1]['round']: continue   # (the drop that empties the gauge still counts)
            dd = (x.get('drive') or 0) - (px.get('drive') or 0)
            if not dd: continue
            Rr = contact.setdefault((side, fr[k]['round'] + 1), C.Counter())
            st_ = x.get('act_st_name')
            if st_ == 'PARRY' or px.get('act_st_name') == 'PARRY':
                if dd > REGEN: Rr['parry_regain'] += dd
            elif dd > REGEN:
                if y.get('act_st_name') == 'DEF' or (y.get('blockstun') or 0) > 0: Rr['gain_block'] += dd
                elif y.get('act_st_name') == 'DAMAGE' or (y.get('hitstun') or 0) > 0: Rr['gain_hit'] += dd
            elif dd < 0:
                if st_ == 'DEF' or (x.get('blockstun') or 0) > 0: Rr['loss_block'] -= dd
                elif st_ in ('DAMAGE', 'HOLD') or (x.get('hitstun') or 0) > 0: Rr['loss_hit'] -= dd
    for R in resources:
        side = 'p1' if R['player'] == side_name['p1'] else 'p2'
        cc = contact.get((side, R['round']), C.Counter())
        for kk in ('gain_hit', 'gain_block', 'parry_regain', 'loss_block', 'loss_hit'):
            R[kk] = round(cc.get(kk, 0) / 10000, 2)
        # Drive lost to Drive Impact hits and punish counters (from this round's combos against this player)
        mine = [r for r in rows if r['round'] == R['round'] and r['victim'] == R['player'] and r['hit_kind'] != 'armor']
        R['loss_hit_drive_impact'] = round(sum(r['drive_damage'] or 0 for r in mine if (r['starter'] or '').startswith('Drive Impact')), 2)
        R['loss_hit_punish_counter'] = round(sum(r['drive_damage'] or 0 for r in mine if r['hit_kind'] == 'punish counter'), 2)

    # parry episodes: cost, hits parried, Drive regained, perfect parry, what happened next
    parries = []
    for side in ('p1', 'p2'):
        o = other[side]; k = 1
        while k < len(fr):
            if fr[k][side].get('act_st_name') == 'PARRY' and fr[k - 1][side].get('act_st_name') != 'PARRY':
                k0 = k; d0 = fr[k - 1][side].get('drive') or 0
                while k < len(fr) and fr[k][side].get('act_st_name') == 'PARRY': k += 1
                k1 = min(k, len(fr) - 1)
                ups = [(fr[j][side].get('drive') or 0) - (fr[j - 1][side].get('drive') or 0) for j in range(k0, k1 + 1)]
                regain = sum(u for u in ups if u > REGEN); cost = -sum(u for u in ups if u < 0)
                fi0, fi1 = fr[k0]['i'], fr[k1]['i']
                perfect = any(p_ == side and fi0 - 2 <= f_ <= fi1 + 2 for p_, f_, _ in perfect_events)
                nxt = 'nothing'
                for j in range(k0, min(len(fr), k1 + 40)):
                    st_ = fr[j][side].get('act_st_name')
                    if st_ == 'HOLD': nxt = 'thrown'; break
                    if st_ == 'DAMAGE': nxt = 'hit'; break
                    n_ = mname(names, side, fr[j][side].get('action_id'))
                    if j > k1 and n_.startswith(('ATK_CTA_RUSH', 'DRIVE_RUSH')): nxt = 'raw drive rush'; break
                    if j > k1 and fr[j][o].get('act_st_name') == 'DAMAGE': nxt = 'punished them'; break
                parries.append(dict(game_id=rid, round=fr[k0]['round'] + 1, round_timer=fr[k0]['round_timer'], player=side_name[side],
                                    frames=gamestate.fight_stop(fr, k0, k1) - k0, drive_before=round(d0 / 10000, 2), cost=round(cost / 10000, 2), hits_parried=sum(1 for u in ups if u > REGEN),
                                    regained=round(regain / 10000, 2), net=round((regain - cost) / 10000, 2), perfect=perfect, next=nxt))
            k += 1

    punish_windows = block_punish_windows(fr, names, side_name, side_char, other, rid)
    # hits that landed: armor absorbs (hit_kind 'armor') are no outcome for a press, string or punish window (2026-12-16)
    hit_rows = [r for r in rows if r['hit_kind'] != 'armor']
    # each punished window -> the combo that punished it (frame-exact: the combo's first hit on the frame the attacker was hit, 2026-12-16)
    for w, r in link_punish_windows(punish_windows, [(r['frame'], r['attacker'], r) for r in hit_rows], fidx):
        w['punish_hit'], w['punish_frame'], w['punish_starter'], w['punish_damage'] = r['hit_id'], r['frame'], r['starter'], r['damage']

    # ---- whiff-punish windows (shared_core_whiffs.py): whiffed ground normals and throws (throws tagged tech / throw, counted apart since 2026-12-12), their recovery window
    # (wiki startup + active, frame_data "frames") and whether the other player punished them, in reach and >= 15 frames
    import shared_core_whiffs
    whiffs = shared_core_whiffs.whiff_windows(fr, names, side_name, side_char, other, frame_data, mname, pretty, rid)
    # ---- jump-ins (shared_core_antiair.py): every forward / neutral jump at the opponent, how it ended (anti-aired, hit,
    # blocked, empty...) and whether the defender was free to anti-air it
    pass   # shared_core_antiair is imported at the top (2026-12-01)
    jumpins = shared_core_antiair.jump_ins(fr, names, side_name, side_char, other, mname, pretty, rid, shared_core_antiair.perfect_parries(d),
                                           modern=shared_core_antiair.modern_sides(info), fbs=shared_core_antiair.fireballs(d, side_char))
    import shared_core_doll   # Blanka-chan dolls from the projectile log (2026-12-12)
    dolls = shared_core_doll.dolls(fr, names, side_name, other, mname, rid, d.get('projectiles'))
    import shared_core_projectiles   # every projectile / object from the projectile log: outcome, response, reward (2026-12-13)
    projs = shared_core_projectiles.projectiles(fr, names, side_name, side_char, other, mname, pretty, rid, d.get('projectiles'), _same_move, d.get('projectile_pos'))
    import shared_core_turns   # oki strings and after-block decisions (2026-12-13)
    _taken = {}
    wake_ups = []
    oki_strings = shared_core_turns.oki_strings(fr, names, side_name, side_char, other, mname, pretty, rid, hit_rows, frame_data, _same_move, block_adv, _taken, wake_ups, cans=CANS)
    pressure_strings = shared_core_turns.pressure_strings(fr, names, side_name, side_char, other, mname, pretty, rid, hit_rows, frame_data, _same_move, block_adv, _taken, cans=CANS)
    pokes = shared_core_turns.pokes(fr, names, side_name, side_char, other, mname, pretty, rid, hit_rows, frame_data, _same_move, _taken, cans=CANS)   # CANS: Kimberly's spray cans (T-136)
    after_block = shared_core_turns.after_block(fr, names, side_name, side_char, other, mname, pretty, rid, hit_rows, _same_move, block_adv)
    skips = shared_core_antiair.neutral_skips(fr, names, side_name, side_char, other, mname, pretty, rid)   # neutral skips (2026-12-01)

    # button economy (Theory #4): new attack / special / super / throw states per player per round. A press is a
    # "decision press" when the opponent isn't being hit, knocked down or getting up, so combo and oki presses
    # (which the winning player gets more of) don't inflate the count. Chained buttons in one combo count once.
    ACT_ST, BUSY_ST = ('ATCK', 'SPECIAL', 'SUPER', 'THROW'), ('DAMAGE', 'GETUP', 'DOWN', 'NOKI')
    pc = C.defaultdict(C.Counter)
    for side in ('p1', 'p2'):
        o = other[side]
        for k in range(1, len(fr)):
            st_, pst = fr[k][side].get('act_st_name'), fr[k - 1][side].get('act_st_name')
            if st_ in ACT_ST and pst not in ACT_ST and fr[k]['round'] == fr[k - 1]['round']:
                key_ = (side_name[side], fr[k]['round'] + 1)
                pc[key_]['presses'] += 1
                if fr[k][o].get('act_st_name') not in BUSY_ST: pc[key_]['decision_presses'] += 1
    presses = [dict(game_id=rid, round=r_, player=p_, presses=c_['presses'], decision_presses=c_['decision_presses']) for (p_, r_), c_ in sorted(pc.items(), key=lambda x: (x[0][1], x[0][0]))]

    # ---- decision presses in detail (tools/full_review_decision_presses.py): for each decision press, the situation (from the
    # 20 frames before: air button, vs a jump, wake-up, after blocking, own pressure, oki, after a hit, or neutral by
    # distance), what the opponent was doing, and the first thing that happened within ~70 frames.
    decisions = []
    MOVE_ST = ('ATCK', 'SPECIAL', 'SUPER', 'THROW')
    by_att = C.defaultdict(dict)
    for r_ in hit_rows: by_att[r_['attacker']].setdefault(r_['frame'], r_)
    for side in ('p1', 'p2'):
        o = other[side]
        for k in range(1, len(fr)):
            a_, pa_ = fr[k][side], fr[k - 1][side]
            if not (a_.get('act_st_name') in MOVE_ST and pa_.get('act_st_name') not in MOVE_ST and fr[k]['round'] == fr[k - 1]['round']): continue
            ob = fr[k][o]
            if ob.get('act_st_name') in BUSY_ST: continue
            mv = pretty(mname(names, side, a_.get('action_id')), side_char[side])
            dist = abs((a_.get('posX') or 0) - (ob.get('posX') or 0))
            prev = [fr[j][side] for j in range(max(0, k - 20), k)]
            oprev = [fr[j][o] for j in range(max(0, k - 20), k)]
            if (a_.get('posY') or 0) > 0.3 or a_.get('act_st_name') in JUMP_STATES: ctx = 'air button'
            elif (ob.get('posY') or 0) > 0.3 or ob.get('act_st_name') in JUMP_STATES: ctx = 'vs a jump'
            elif any(x.get('act_st_name') == 'GETUP' for x in prev): ctx = 'wake-up'
            elif any((x.get('blockstun') or 0) > 0 for x in prev): ctx = 'after blocking'
            elif any((x.get('blockstun') or 0) > 0 for x in oprev): ctx = 'own pressure'
            elif any(x.get('act_st_name') == 'GETUP' for x in oprev): ctx = 'oki'
            elif any(x.get('act_st_name') == 'DAMAGE' for x in oprev): ctx = 'after a hit'
            elif dist < 1.3: ctx = 'neutral close'
            elif dist < 2.6: ctx = 'neutral mid'
            else: ctx = 'neutral far'
            ost = ob.get('act_st_name')
            opp_doing = 'pressing' if ost in MOVE_ST else ('blocking' if ost == 'DEF' or (ob.get('blockstun') or 0) > 0 else ('parrying' if ost == 'PARRY' else ('rushing/dashing' if ost in ('DASH', 'KDASH') or 'RUSH' in mname(names, o, ob.get('action_id')) else 'other')))
            out_, dmg = press_outcome(fr, k, side, o, by_att, side_name)   # the outcome window (T-149: grabs read their damage)
            decisions.append(dict(game_id=rid, round=fr[k]['round'] + 1, round_timer=fr[k]['round_timer'], side=side, player=side_name[side],
                                  move=mv, ctx=ctx, dist=round(dist, 2), opp=opp_doing, outcome=out_, damage=dmg))
    import corner_time   # time each player spends cornered, per round (corner.json)
    corner = [dict(r, game_id=rid, set_id='Set 1') for r in corner_time.corner_rows(fr, side_name)]
    return dict(decisions=decisions, info=info, rows=rows, events=events, winners=winners, timings=timings, usage=usage, side_name=side_name, side_char=side_char, resources=resources, parries=parries, presses=presses, punish_windows=punish_windows, whiffs=whiffs, jump_ins=jumpins, neutral_skips=skips, corner=corner, dolls=dolls, oki_strings=oki_strings, wake_ups=wake_ups, pressure_strings=pressure_strings, pokes=pokes, after_block=after_block, projectiles=projs, projectile_short_rounds=shared_core_projectiles.short_rounds(d))


def main():
    out, focus, fmt, paths = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    os.makedirs(out, exist_ok=True)
    games, hits, events, timings, report, resources, parries, presses, pwin, corner, whf, jin = [], [], [], [], [], [], [], [], [], [], [], []
    skp = []; dol = []; oks = []; wku = []; abl = []; prs = []; pks = []; prj = []
    score = C.Counter(); opp = None
    for g, p in enumerate(paths, 1):
        A = analyze(p, g, focus)
        names = list(A['side_name'].values()); opp = [n for n in names if n != focus][0]
        rs = C.Counter(A['winners']); winner = max(rs, key=rs.get)
        score[winner] += 1
        games.append(dict(game_id=A['info']['replay_id'], set_id='Set 1', game_no=g, winner=winner,
                          round_score=f"{rs[focus]}-{rs[opp]}", round_winners=', '.join(A['winners']),
                          set_score_after=f"{score[focus]}-{score[opp]}", projectile_log=A.get('projectiles') is not None,
                          projectile_short_rounds=A.get('projectile_short_rounds') or 0,   # T-197: rounds that ran out of slots
                          counter_flags=any(r.get('first_hit_type') == 'capture' for r in A['rows'])))   # T-61: capture v3.6+ victim counter flags (shotokan/counterflags.py)
        hits += A['rows']; events += A['events']; timings += A['timings']; resources += [dict(r, set_id='Set 1') for r in A['resources']]; parries += [dict(x, set_id='Set 1') for x in A['parries']]; presses += [dict(x, set_id='Set 1') for x in A['presses']]; pwin += [dict(x, set_id='Set 1') for x in A['punish_windows']]; whf += A['whiffs']; jin += A['jump_ins']; skp += A['neutral_skips']; corner += A['corner']; dol += A.get('dolls', []); oks += A.get('oki_strings', []); wku += A.get('wake_ups', []); abl += A.get('after_block', []); prs += A.get('pressure_strings', []); pks += A.get('pokes', []); prj += A.get('projectiles') or []
        report.append((A, g))
    key = lambda n: re.sub(r'[^a-z0-9]', '', n.lower())
    winner = max(score, key=score.get)
    sets = [dict(set_id='Set 1', order=1, format=fmt, games=', '.join(x['game_id'] for x in games),
                 **{key(focus) + '_games': score[focus], key(opp) + '_games': score[opp]}, winner=winner,
                 progression=', '.join(x['set_score_after'] for x in games), max_deficit_overcome=None, note=None)]
    for i, e in enumerate(events, 1): e['event_id'] = f'E{i:02d}'; e['set_id'] = 'Set 1'
    for n, obj in (('sets', sets), ('games', games), ('hits', hits), ('events', events), ('timings', timings), ('resources', resources), ('parries', parries), ('presses', presses), ('punish_windows', pwin), ('whiffs', whf), ('jump_ins', jin), ('neutral_skips', skp), ('corner', corner), ('dolls', dol), ('oki_strings', oks), ('wake_ups', wku), ('pressure_strings', prs), ('pokes', pks), ('after_block', abl), ('projectiles', prj)):
        json.dump(obj, open(f'{out}/{n}.json', 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    # ---- report for writing the story
    L = []
    for A, g in report:
        L.append(f"# Game {g} {A['info']['replay_id']}: {A['side_name']['p1']} ({A['side_char']['p1']}) vs {A['side_name']['p2']} ({A['side_char']['p2']}); round winners {A['winners']}")
        for e in A['events']: L.append(f"  event R{e['round']} @{e['round_timer']}: {e['player']} {e['type']} {e['note'] or ''}")
        for c in A['corner']: L.append(f"  corner R{c['round']} {c['player']}: cornered {c['cornered_frames'] / 60:.1f}s of {c['active_frames'] / 60:.1f}s ({c['cornered_entries']} times, longest {c['longest_cornered'] / 60:.1f}s)")
        for r in A['rows']:
            L.append(f"  {r['hit_id']} R{r['round']} @{r['round_timer']} {r['attacker']:>7} {r['damage']:>5} {r['starter']:<22} {r['hit_kind']:<14} {r['situation']:<8} aa={int(r['anti_air'])} victim:{r['victim_state']} lens={r['lens']} | victim was: {r['victim_move']}")
        for p, u in A['usage'].items(): L.append(f"  usage {p}: {u}")   # every move (was the top 30 until 2026-12-10: rarely used moves such as Drive Impact fell off)
        for r in A['resources']:
            spent = ', '.join(f"{k} {v}" for k, v in r['drive_bars'].items() if v)
            sup = '; '.join(f"L{x.get('level') or min(3, max(1, round(x['bars'])))} {x['move']} ({x['bars']:g} bars{', +%g Drive' % x['drive'] if x.get('drive') else ''}) @{x['round_timer']}" for x in r['supers'])
            L.append(f"  resources R{r['round']} {r['player']}: Drive {r['drive_total_bars']} bars ({spent or 'none'}); super {r['super_bars']} bars ({sup or 'none'}); burnouts {r['burnouts']}; ended with {round((r['drive_end'] or 0) / 10000, 1)} Drive, {round((r['super_end'] or 0) / 10000, 1)} super")
            L.append(f"    contact R{r['round']} {r['player']}: gained {r['gain_hit']} on hit, {r['gain_block']} on block, {r['parry_regain']} from parries; lost {r['loss_block']} blocking, {r['loss_hit']} getting hit (Drive Impact {r['loss_hit_drive_impact']}, punish counters {r['loss_hit_punish_counter']})")
    L.append('# Drive efficiency: combos that spent Drive or super, knockdown advantage (+ = attacker free first)')
    for r in hits:
        if r.get('drive_spent') or r.get('super_spent') or r.get('knockdown'):
            L.append(f"  {r['hit_id']} R{r['round']} @{r['round_timer']} {r['attacker']:>7} {r['damage']:>5} {r['starter']:<22} spent Drive {r['drive_spent']} super {r['super_spent']}, gained {r['drive_gained']}, Drive damage {r['drive_damage']}; "
                     f"{r['knockdown'] or 'no knockdown'} kd_adv={r['kd_adv']} corner_dist={sq(r['corner_dist'])}")
    # 2MK Drive Rush cancels (2026-12-04): how often the cancel became a combo, against the character's break-even rate
    # (drc_breakeven.json; only characters with a cancellable 2MK are listed there)
    try: _be = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'drc_breakeven.json'), encoding='utf-8'))
    except FileNotFoundError: _be = {}
    pchar = {A['side_name'][s_]: A['side_char'][s_] for A, _ in report for s_ in ('p1', 'p2')}
    # T-105: the break-even of the set's patch (game 1's, from its sidecar), the newest earlier one when the character has
    # too few cancels since the patch (marked: might have changed); no patch known: the pooled entry
    try:
        from shotokan import drc as _DRC, actionids as _ACT
        _bp = _ACT.patch_of_replay(report[0][0]['info'].get('replay_id')) if report else None
    except Exception:
        _DRC, _bp = None, None
    for p_, c_ in pchar.items():
        b_, _bbasis, _bstale = _DRC.for_patch(_be, c_, _bp) if _DRC else (_be.get(c_), None, False)
        if not b_: continue
        xs = [e for e in events if e['player'] == p_ and (e.get('note') or '').startswith('from 2MK;') and e['type'] in ('combo drive rush cancel', 'pressure drive rush cancel', 'whiff drive rush cancel')]
        if not xs: continue
        k_ = C.Counter(e['type'].split()[0] for e in xs); rt = k_['combo'] / len(xs)
        verdict = 'efficient' if rt >= b_['be_margin'] else 'efficient at full Drive only' if rt >= b_['be_damage'] else 'below break-even'
        L.append(f"  2MK Drive Rush cancels {p_} ({c_}): {len(xs)}, combo {k_['combo']}, pressure {k_['pressure']}, whiff {k_['whiff']}; combo rate {rt:.0%} "
                 f"(break-even {b_['be_damage']:.0%}, {b_['be_margin']:.0%} with a Drive margin; {c_} average {b_['rate']:.0%}) -> {verdict}{' (small sample)' if len(xs) < 5 else ''}"
                 + (f"; break-even from patch {_bbasis}, not enough cancels since the patch: might have changed" if _bstale else ''))
    L.append('# Drive Parries (cost, hits parried, Drive regained, net, what happened next)')
    for x in parries:
        L.append(f"  {x['game_id'][:3]} R{x['round']} @{x['round_timer']} {x['player']}: {x['frames']}f, cost {x['cost']}, parried {x['hits_parried']} (+{x['regained']}), net {x['net']}{' PERFECT' if x['perfect'] else ''} -> {x['next']}")
    L.append('# Block punish windows (attacker -5 or worse when the defender left blockstun; range close <= %g, mid <= %g training-room squares)' % (PUNISH_CLOSE / 2, PUNISH_MID / 2))
    # an unpunished window no starter of the defender's reaches in time is "out of reach", not missed (2026-12-16, punish.window_reach)
    from shotokan.punish import window_reach
    for x in pwin:
        x['reach'] = 'yes' if x['result'] == 'punished' else window_reach(x)
        x['reach_mv'] = 'yes' if x['result'] == 'punished' else window_reach(x, moving=True)   # T-106: after walking / dashing / Drive Rushing in
    for p in sorted(set(x['defender'] for x in pwin)):
        xs = [x for x in pwin if x['defender'] == p]
        for rg in ('close', 'mid', 'far'):
            ys = [x for x in xs if x['range'] == rg]
            ys = [x for x in ys if not x['check'].startswith('wiki disagrees')]
            oor = [x for x in ys if x['reach'] == 'no']; ys = [x for x in ys if x['reach'] != 'no']
            if ys or oor: L.append(f"  {p} {rg}: {len(ys)} windows, punished {sum(x['result'] == 'punished' for x in ys)}, missed {sum(x['result'] != 'punished' for x in ys)} ({dict(C.Counter(x['result'] for x in ys if x['result'] != 'punished'))})"
                                   + (f"; {len(oor)} more out of every fast-enough starter's reach (not counted)" if oor else '')
                                   + (f"; with movement {len(ys) + sum(x['reach_mv'] != 'no' for x in oor)} windows" if oor else ''))
    for x in pwin:
        if x['range'] != 'far':
            pun = (f" with {x.get('defender_char')} {x['punish_starter']} ({x['punish_damage']})" if x.get('punish_starter') else '')
            L.append(f"  {x['game_id'][:3]} R{x['round']} @{x['round_timer']} {x['defender']} blocked {x['attacker']}'s {x.get('attacker_char') or ''} {x['move']}: "
                     f"{'hit before recovering' if x['adv'] is None else '%d' % x['adv'] + (' (from margin_frame)' if x.get('adv_src') == 'margin' else '')} at {sq(x['distance'])} ({x['range']}) -> {x['result']}{pun}{' ' + x['action'] if x['action'] else ''}"
                     f"{(' (out of reach' + (', in reach after moving in)' if x['reach_mv'] != 'no' else ')')) if x['reach'] == 'no' else ''} [{x['check']}]")
    import shared_core_whiffs as WH
    L.append('# Whiff punishes (whiffed ground normals; whiffed throws and throw techs counted apart; a chance = recovery window >= %d frames, punisher free and in reach, or punished (T-137), likely; edge = in reach after a %.2f-square step)' % (WH.MIN_WINDOW, WH.EDGE / 2))
    for p in sorted(set(x['punisher'] for x in whf)):
        xs = [x for x in whf if x['punisher'] == p and x['move'] != 'LPLK']; ch = [x for x in xs if x['chance']]
        th = [x for x in whf if x['punisher'] == p and x['move'] == 'LPLK']
        L.append(f"  {p}: whiffed throw techs punished {sum(x['result'] == 'punished' for x in th if x.get('throw_kind') == 'tech')} of {sum(1 for x in th if x.get('throw_kind') == 'tech')}, "
                 f"whiffed throws punished {sum(x['result'] == 'punished' for x in th if x.get('throw_kind') != 'tech')} of {sum(1 for x in th if x.get('throw_kind') != 'tech')} (counted apart from the buttons below)")
        L.append(f"  {p}: {len(ch)} chances, punished {sum(x['result'] == 'punished' for x in ch)}, missed {sum(x['result'] == 'missed' for x in ch)}, "
                 f"pressed without a hit {sum(x['result'] == 'pressed' for x in ch)}; also punished outside a chance {sum(x['result'] == 'punished' and not x['chance'] for x in xs)}; not chances {dict(C.Counter(x['why'] for x in xs if not x['chance']))}")
    for x in whf:
        if x['chance'] or x['why'] == 'edge of reach' or x['result'] == 'punished':
            L.append(f"  {x['game_id'][:3]} R{x['round']} @{x['round_timer']} {x['whiffer']} whiffed {('a throw tech' if x.get('throw_kind') == 'tech' else 'a throw') if x['move'] == 'LPLK' else x['move']} ({x['window']}f) at {sq(x['distance'])}: {x['punisher']} "
                     f"{x['result'] if x['chance'] else 'punished (' + x['why'] + ')' if x['result'] == 'punished' else 'edge of reach (a step forward needed)'}{' with ' + x['punish'] if x['punish'] else ''}{' (' + x['pressed'] + ')' if x['pressed'] else ''}"
                     f"{'; fastest in reach ' + x['best'] if x['best'] and x['result'] != 'punished' else ''} [was {x['punisher_state']}]")
    import shared_core_antiair as AA
    L.append('# Jump-ins (forward / neutral jumps at the defender; free = could have anti-aired; busy = in their own move, stun or knockdown)')
    for p in sorted(set(x['defender'] for x in jin)):
        m = AA.summary([x for x in jin if AA.default(x)], p)   # arc specials and super jump cancels apart (T-56, 2026-12-16)
        rate = lambda a, b: f"{a}/{b} ({100 * a / b:.0f}%)" if b else '0/0'
        ac = AA.arc_counts(jin, p)
        if ac['arc_faced']:
            L.append(f"  {p}: arc specials faced (Sumo Smash, Devil Reverse, Burn Kick ...; not in the jump-ins below) {ac['arc_faced']}, free for {ac['arc_faced_free']}: "
                     f"anti-aired {rate(ac['arc_faced_aa'], ac['arc_faced_free'])}, stopped {rate(ac['arc_faced_stopped'], ac['arc_faced_free'])}")
        L.append(f"  {p}: faced {m['jump_ins']}, free for {m['jump_ins_free']}: anti-aired {rate(m['jump_ins_anti_aired'], m['jump_ins_free'])}, stopped {rate(m['jump_ins_stopped'], m['jump_ins_free'])}; "
                 f"hit {m['jump_ins_hit']}, blocked {m['jump_ins_blocked']} (opened afterwards {m['jump_ins_blocked_opened']}), empty {m['jump_ins_empty']}; busy {m['jump_ins_busy']} (hit {m['jump_ins_busy_hit']}, blocked {m['jump_ins_busy_blocked']})"
                 + (f"; stopped by their own fireball {m['jump_ins_by_fireball']} (no anti-air needed, so neither free nor busy)" if m['jump_ins_by_fireball'] else ''))
        if 'jump_ins_ctx_n' in m:   # by context (2026-12-15): what came right before the jump (jumper's view)
            L.append('    by context: ' + '; '.join(f"{lab} {m['jump_ins_' + c]} (anti-aired {rate(m['jump_ins_' + c + '_aa'], m['jump_ins_' + c + '_free'])} when free)"
                                                   for c, lab in (('outpress', 'out of their pressure'), ('inpress', "in the jumper's pressure"), ('kd', 'knockdown'), ('throw', 'throw / tech'), ('neutral', 'neutral'))
                                                   if m['jump_ins_' + c]))
        if m.get('jump_ins_ans_n'):   # what they did about the free ones (T-321); 'no anti-air came out' says what the frames show, not why
            L.append(f"    when free: {rate(m['jump_ins_ready'], m['jump_ins_ans_n'])} ready (any answer), pressed in time {m['jump_ins_went']} and stopped {m['jump_ins_went_stopped']}, parried {m['jump_ins_parry']}, "
                     f"misinputs {rate(m['jump_ins_misinput'], m['jump_ins_aa_special'])} of anti-air specials, anti-air special too late {rate(m['jump_ins_late'], m['jump_ins_late_n']) if m.get('jump_ins_late_n') else 'not readable'}, throw input (throw or tech) {m['jump_ins_threw']}; not ready by situation: "
                     + (', '.join(f"{lab} {m[f'jump_ins_{c}_none']}/{m[f'jump_ins_{c}_ans']}" for c, lab in AA.SITUATIONS if m[f'jump_ins_{c}_ans']) or 'none'))
        if any(m.get(f'jump_ins_{z[0]}') for z in AA.ZONES):   # T-326: jumps during their own button or throw
            L.append('    during their own button or throw, by frames left before the jump arrives: ' + ', '.join(f"{w} {m[f'jump_ins_{c}']} " + ('(still in that move when the jump arrives: an answer would take inhuman reaction time, not a missed anti-air)' if c == 'nt' else f"(not ready {m[f'jump_ins_{c}_none']}/{m[f'jump_ins_{c}_ans']} when free)") for c, w, _, _ in AA.ZONES if m[f'jump_ins_{c}']))
        for c, _, w in AA.FB_KINDS:   # T-329: jumps at their own fireball
            if m.get(f'jump_ins_fb{c}'):
                L.append(f"    after their own fireball ({w}), by frames left from being free of it to the jump's arrival: " + ', '.join(f"{z[1]} {m[f'jump_ins_fb{c}_{z[0]}']}" + (' (an answer would take inhuman reaction time, not a missed anti-air)' if z[0] == 'nt' else '') for z in AA.FB_ZONES if m[f'jump_ins_fb{c}_{z[0]}'])
                         + f"; anti-aired {rate(m[f'jump_ins_fb{c}_aa'], m[f'jump_ins_fb{c}_time'])} with time")
    CTXW = dict(out_of_pressure='out of pressure', own_pressure='own pressure', knockdown='knockdown', throw='throw / tech')

    def ctx_note(x):   # ", own pressure -3f" / ", knockdown -40f (defender)"; nothing for neutral or rows without a context
        if x.get('context') not in CTXW: return ''
        gap = '' if x.get('context_gap') is None else f" {x['context_gap']:+d}f"
        side = '' if x.get('context_side') in (None, 'both') else f" ({x['context_side']})"
        return f", {CTXW[x['context']]}{gap}{side}"

    def aa_note(x):   # T-321: " misinput: Spiral Arrow (L)", " not ready", and a whiffed button just before the jump
        a = {'misinput': f"misinput: {x.get('answer_move') or 'nothing came out'}", 'anti-air lost': 'anti-air lost', 'none': 'not ready', 'late': 'anti-air special too late', 'throw': 'throw input (throw or tech)'}.get(x.get('answer'))
        w = {'defender': "after the defender's whiff", 'jumper': "after the jumper's whiff"}.get(x.get('after_whiff'))
        n = x.get('frames_left'); left = None if n is None else f"{n}f left after the defender's own button" if n > 0 else "no frames left after the defender's own button (an answer would take inhuman reaction time)"
        q = x.get('fireball_left'); ball = None if q is None or x.get('fireball_hit') else f"{'fireball trap, ' if x['fireball_situation'] == 'trap' else ''}" + (f"{q}f left after {x['fireball_move']}" if q > 0 else f"no frames left after {x['fireball_move']} (an answer would take inhuman reaction time)")
        return ''.join(f', {t}' for t in (a, w, left, ball) if t)
    for x in jin:
        L.append(f"  {x['game_id'][:3]} R{x['round']} @{x['round_timer']} {x['jumper']} {x['direction']} jump{' ' + x['jump_attack'] if x['jump_attack'] else ''} at {x['defender']}: {x['result']}"
                 f"{' with ' + x['anti_air_with'] if x['anti_air_with'] else ''}{' (pressed ' + x['pressed'] + ')' if x['pressed'] and not x['anti_air_with'] else ''}"
                 f"{', opened up after' if x['opened'] else ''} [{'free' if x['defender_free'] else 'no answer needed' if x['result'] == AA.BY_FIREBALL else 'busy'}{aa_note(x)}, from {sq(x['distance'])}{ctx_note(x)}]")
    L.append('# Neutral skips (teleport, Dragonlash Kick, Spin Knuckle, Hooligan...: one move that skips footsies; not counted as jump-ins)')
    for p in sorted(set(x['user'] for x in skp)):
        xs = [x for x in skp if x['user'] == p]
        L.append(f"  {p}: {len(xs)} uses {dict(C.Counter(x['result'] for x in xs))}")
    for x in skp:
        L.append(f"  {x['game_id'][:3]} R{x['round']} @{x['round_timer']} {x['user']} {x['move']} at {x['against']} from {sq(x['distance'])}: {x['result']}")
    L.append('# Timings (frames until first action after blockstun ends / on wake-up)')
    for p in set(t['player'] for t in timings):
        for ev in ('after block', 'wake-up'):
            xs = [t for t in timings if t['player'] == p and t['event'] == ev]
            acts = C.Counter(t['action'].split(':')[0] for t in xs)
            waits = sorted(t['frames_until'] for t in xs if t['frames_until'] is not None and not t['action'].startswith('blocked'))
            L.append(f"  {p} {ev}: n={len(xs)} actions={dict(acts)} frames={waits}")
            L.append('     detail: ' + '; '.join(f"{t['game_id'][:3]} R{t['round']}@{t['round_timer']} {t['action']} ({t['frames_until']})" for t in xs[:60]))
    open(f'{out}/report.md', 'w', encoding='utf-8').write('\n'.join(L))
    print('\n'.join(L[:400]))


if __name__ == '__main__':
    main()
