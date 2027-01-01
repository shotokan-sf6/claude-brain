r"""Move names by the game's own move ids, and the names the site shows (T-219, shog 2026-12-24).

The analyzer names a move from its animation (motion) name, and the game reuses one motion name for different moves: Kimberly's
5MP and the MP of 5LP~MP are both ATK_5MP, Guile's Sonic Cross plays SPA_SONICBOOM. This module holds, per character:

  IDS       {action id: the raw name to use}. label_capture swaps these in first (rename), so every reader of a labelled
            capture tells the moves apart. A name keeps the game's prefix (ATK_ / SPA_ ...), and
              ..._PART     a later part of the move before it (its landing, its second animation): never a press of its own
              ..._L / _M / _H / _OD at the end: this id is that version, whatever button the input shows
  ROWS      [(raw name, label)], read before the analyzer's own tables (label): the longest raw name wins. A strength or OD in
            the rest of the raw name goes last, 'Shadow Slide (Sprint~MK) (OD)'. A follow-up or a name with its input in it
            shows OD only, since its strength would be its starter's; a trailing * says it does come in strengths.
  HOLDS     ids that several versions of a move share (every Marisa 4HP winds up in 686, tapped or held; a Sonic Boom thrown
            with a Sonic Blade out starts like any other): what the use goes on into tells them apart, so label_capture's
            label_holds names each use, not the id
  MOVED     the ids a patch moved. The captures carry the move list exported before the patch, so after it their names sit
            on the wrong ids (C. Viper's 2HK is 0617 since, not 0616). rename() puts each name on its new id.

A follow-up is written 'Name (Parent~K)', target combos 'Name (5LP~LK)'. The parts of a label:
  split_follow(label)   ('Shadow Slide', 'Sprint', 'MK') for a follow-up of a named move, else None
  plain(label)          the label without the marks that only inform the reader ('(1+ drink)', '(requires 2+ drinks)'): what
                        matching, folding and the frame-data lookups compare. Jamie's '5LP (1+ drink)' keeps it there:
                        it is a different move from 5LP (-3 / +4 on block)
  charged / uncharged   Ryu's moves done with a Denjin Charge, 'Hashogeki (Denjin) (H)': a move of its own (T-242)
  ref_label(label)      as Capcom's and FAT's rows are matched ('Sprint > Shadow Slide'); alias_label: as frame_data aliases are keyed
  input_of(label)       the input written in it ('5LP~LK'), drink mark or not
  parents(char, label)  the specials a follow-up comes out of, named in its label or in FOLLOWS (T-238)
"""
import hashlib
import re

PART = '_PART'

# ---------------------------------------------------------------- ids
_S = lambda base, ids: {i: f'{base}_{st}' if st else base for i, st in ids.items()}


def _many(name, *ids):
    return {i: name for i in ids}


IDS = {
    'Akuma': {645: 'ATK_2HK_PART', 982: 'SPA_SHAKKA2_L', 983: 'SPA_SHAKKA2_L', 984: 'SPA_SHAKKA2_M', 985: 'SPA_SHAKKA2_H',
              986: 'SPA_SHAKKA2_OD', 987: 'SPA_SHAKKA2_OD', **_many('SPA_HYAKKI_GOZIN_OD', 1005, 1006, 1007), 1008: 'SPA_HYAKKI_GOSHO_OD'},
    'Alex': {606: 'ATK_5MP_HP', 672: 'ATK_4MK_BACK', 673: 'ATK_4MK_BACK_PART', 902: 'SPA_SP0_H', 960: 'ATK_S_STD_CRH_PART', 961: 'BAS_STANCE_OUT', 1242: 'START_HIT_CA'},
    'Arjun': {1244: 'START_CA', 1245: 'START_CA'},
    # T-305: the game's own list calls his 5HP ATK_4HP and his 6HP (Wild Nail) ATK_5HP; what the player pressed says which is which. By id
    # and never by name: 'ATK_5HP' is the one button before this and the other after it
    'Blanka': {**_many('ATK_5HP', 604, 605), **_many('ATK_6HP', 644, 645),
               **_S('SPA_AERIAL_START', {900: 'L', 904: 'M', 907: 'H', 910: 'OD'}),
               **_S('SPA_AERIAL_Loop', {901: 'L', 905: 'M', 908: 'H', 911: 'OD', 912: 'OD', 913: 'OD', 914: 'OD'}), 915: 'SPA_AERIAL_LAND_OD',
               999: 'ATK_2MPK_PART', 1003: 'ATK_2MPK_PART', 1007: 'ATK_2MPK_PART', 1008: 'ATK_2MPK_PART', 1006: 'ATK_2MPK_K_PART',
               # his rolls share the names of their later parts (loop, bounce, blocked, landing): only the id says whose they are (T-274).
               # 978 / 982 are the landings all Vertical Rolling strengths share; the start's strength and OD carry over to every part
               **_many('SPA_ROLLING_PART', 860, 861, 862, 863, 864, 865, 868, 869, 870, 871, 874, 875, 876, 877, 878, 881, 886, 887, 888,
                       890, 891, 892, 893, 894, 895, 896),
               **_many('SPA_BST_ROLLING_PART', 955, 956, 959, 960, 963, 964, 967, 968, 969),
               **_many('SPA_ROLLING_8_PART', 972, 973, 976, 977, 978, 979, 980, 981, 982, 985, 986, 988, 991, 992, 993, 994, 996, 997),
               1023: 'SPA_WILDHUNT_START_H',   # Wild Hunt (H)'s start plays SPA_ROLLING_LAND
               # T-309: the grab that connects is named _EX by the game at every strength, but each one has its own ids (the second is the one
               # after a punish counter): 1012 -> 1015 / 1017, 1018 -> 1021 / 1022, 1023 -> 1026 / 1027, OD 1028 -> 1031 / 1032
               **_S('SPA_WILDHUNT_HIT', {1015: 'L', 1017: 'L', 1021: 'M', 1022: 'M', 1026: 'H', 1027: 'H', 1031: 'OD', 1032: 'OD'})},
    'C.Viper': {617: 'ATK_2HK_PART', **_S('SPA_TRACER', {912: 'L', 913: 'L', 914: 'M', 915: 'M', 916: 'H', 917: 'H', 918: 'H'}),
                **_many('SPA_Armor_OD', 993, 994, 995, 996, 997, 998, 999, 1000), 907: 'SPA_SDN_feint', 1222: 'START_HIT_CA'},
    # T-294: named _EX by the game, but later parts of the plain move, no Drive spent (906 the end of a Spiral Arrow, 920 / 928 the rise
    # and landing of a Cannon Spike, 992 the landing every Reverse Edge shares). The OD ones have other ids (910, 923). T-309: 976 / 977 are
    # the Fatal Leg Twister out of a charged Hooligan (H), named _EX too and free (16 of 16; the OD one is 980 / 981)
    'Cammy': {906: 'SPA_SPIRALARROW_PART', 920: 'SPA_CANNONSPIKE_PART', 928: 'SPA_CANNONSPIKE_LAND', 992: 'SPA_REVEDGE_LAND',
              976: 'SPA_FC_THROW_HIT_H', 977: 'SPA_FC_THROW_HIT_H'},
    'Chun-Li': {621: 'ATK_88HK', 622: 'ATK_8HK', 47: 'BAS_JUMP_WALL', 48: 'BAS_JUMP_WALL', 660: 'ATK_S_STD_CRH_PART', 661: 'BAS_STANCE_OUT', 671: 'BAS_STANCE_OUT', 630: 'ATK_3HK_KICK_PART', 631: 'ATK_3HK_KICK_PART', 680: 'ATK_5HP_PART', 681: 'ATK_5HK_PART',
                682: 'ATK_2HP_PART', 683: 'ATK_2HK_PART', 684: 'ATK_4HP_PART', 685: 'ATK_3HP_PART', 686: 'ATK_6HK_PART'},
    # Dee Jay's Machine Gun Upper: the letter in the raw name is wrong from the second part on; the start id has it
    'Dee Jay': {661: 'ATK_6MK', 677: 'ATK_5MP_HP', 678: 'ATK_5MP_HP_HK', 681: 'ATK_8MP_HP', 921: 'SPA_MGUPPER_L', **_many('SPA_MGUPPER_PART_L', 922, 923), 925: 'SPA_MGUPPER_M',
                **_many('SPA_MGUPPER_PART_M', 926, 927), 929: 'SPA_MGUPPER_H', **_many('SPA_MGUPPER_PART_H', 930, 931), 935: 'SPA_MGUPPER_OD',
                **_many('SPA_MGUPPER_PART_OD', 936, 937, 938)},
    # Honda's OD Sumo Smash and OD Oicho Throw have ids of their own under the plain names (T-290: 159 and 107 starts, all paid)
    'E Honda': {**_many('S_Headbutt_PART', 905, 907, 908), 913: 'S_Headbutt_PART_OD', 914: 'S_Headbutt_PART_OD', 650: 'ATK_8HP',
                **_many('Hyakkan_START_OD', 949, 950, 951, 952), 957: 'Hyakkan_END_OD', 998: 'OICHO_Throw_NGS_OD',
                **_many('ATK_88HP', 651, 652, 653)},
    # T-306, by id and never by name, as Blanka's above: buttons the game's own list calls by another direction than the one that is
    # held (Capcom's input list agrees; shog, 2026-12-30). Guile 653 is 3HK, JP 639 6MK and 641 6HK (645 its second part, 646 its
    # end), Rashid 666 (698 its later part) and Ryu 670 6HK, Dee Jay 661 6MK. Dhalsim's down-back kicks (618-622) carry the names of his slides, and the
    # slides (657-659) those of down-forward kicks he doesn't have
    'Dhalsim': {618: 'ATK_1LK', 619: 'ATK_1LK_B', 620: 'ATK_1LK_C', 621: 'ATK_1MK', 622: 'ATK_1HK', 657: 'ATK_2LK', 658: 'ATK_2MK', 659: 'ATK_2HK'},
    'Guile': {653: 'ATK_3HK', **_many('SPA_SONICCROSS', 939, 940, 941, 942, 943, 944, 945, 947, 948, 949, 950, 951, 952, 955, 956, 957, 958, 959, 960, 961, 962),
              639: 'ATK_2MK_6MP', 654: 'ATK_2HK_3HK'},
    'Ingrid': {656: 'ATK_8HK_HK', 962: 'SPA_KKK_BACK', 963: 'SPA_KKK_FORWARD', 964: 'SPA_KKK_UP', 965: 'SPA_KKK_UP_PART'},
    'Jamie': {615: 'ATK_5LK', 660: 'ATK_6MK', 666: 'ATK_2KK', 674: 'ATK_4HP', 680: 'ATK_6HK', 606: 'ATK_5LP_DRK_TC2', 643: 'ATK_2HK_HK_P'},
    'JP': {637: 'ATK_4MP_1HIT', 638: 'ATK_4MP_MP', 639: 'ATK_6MK', **_many('ATK_6HK', 641, 645, 646),
           1000: 'SPA_SP4_ATE_OD', 1001: 'SPA_SP4_OUT_OD', 1002: 'SPA_SP4_OUT_OD'},   # OD Amnesia (T-294: 507 starts, all paid)
    'Juri': {**_many('SPA_SAIHASHO', 921, 926, 927, 928, 938), **_many('SPA_SAIHASHO_OD', 922, 923, 924, 925), **_many('SPA_ANKENSATSU', 931, 937, 939, 940),
             **_many('SPA_ANKENSATSU_OD', 932, 933, 934, 935, 936), **_many('SPA_GOOHSATSU', 942, 955, 956, 957), **_many('SPA_GOOHSATSU_OD', 943, 944, 945, 946),
             **_many('SAA_SAKKAIFUHAJIN', 1211, 1212), 660: 'ATK_8HK', 661: 'ATK_8HK', 662: 'ATK_88HK'},
    'Ken': {639: 'ATK_2HK_PART', 930: 'SPA_JINRAI_KAZEKAMA_OD', 931: 'SPA_JINRAI_GORAI_OD', 932: 'SPA_JINRAI_SENKA_OD',
            655: 'ATK_8HK', 656: 'ATK_88HK',
            983: 'SPA_FUNJIN_RYUBIKYAKU', 984: 'SPA_FUNJIN_RYUBIKYAKU',   # out of Quick Dash, no Drive spent (T-294; the OD one is 985). A family of its own, so a Dragonlash Kick (L) done right after it is a new use
            1005: 'SPA_TATSUMAKI_EX_START'},   # OD Tatsumaki, named SPA_RYUBIKYAKU by the game (T-294: 214KK in 262 uses, never 623KK)
    'Kimberly': {634: 'ATK_6HK_PART', 635: 'ATK_6HK_PART', 640: 'ATK_82HP_PART', 641: 'ATK_5LP_MP', 642: 'ATK_5LP_MP_HP', 643: 'ATK_5LP_MP_HP_HK', 644: 'ATK_5LP_MP_HP_HK_PART', 646: 'ATK_5MP_HP'},
    # Lily's Mexican Typhoon: a command grab whose animations are named like a throw (NGS_ / NGA_), so it counted as one
    'Lily': {636: 'ATK_8MP_MP', 997: 'SPA_MEXICANTYPHOON_START_L', 998: 'SPA_MEXICANTYPHOON_HIT_L', 1000: 'SPA_MEXICANTYPHOON_HIT_L',
             1002: 'SPA_MEXICANTYPHOON_START_M', 1003: 'SPA_MEXICANTYPHOON_HIT_M', 1005: 'SPA_MEXICANTYPHOON_HIT_M',
             1007: 'SPA_MEXICANTYPHOON_START_H', 1008: 'SPA_MEXICANTYPHOON_HIT_H', 1010: 'SPA_MEXICANTYPHOON_HIT_H',
             1012: 'SPA_MEXICANTYPHOON_START_OD', 1013: 'SPA_MEXICANTYPHOON_HIT_OD', 1015: 'SPA_MEXICANTYPHOON_HIT_OD'},
    # Luke's DDT (Flash Knuckle~PP) plays a motion named like the Drive Reversal; the air Flash Knuckle's _EX spends no Drive
    'Luke': {639: 'ATK_2HK_PART', 671: 'ATK_4HK_PART', 674: 'ATK_5LP_MP', 675: 'ATK_5LP_MP_HP', 936: 'SPA_DDT', 946: 'SPA_FlashKnuckle_Air', 967: 'SPA_SLAMDUNK'},
    'M Bison': {943: 'HEADPRESS_START_OD', 944: 'HEADPRESS_AIR_OD',   # OD Shadow Rise (T-290: 37 starts, all paid)
                947: 'SPA_HEADPRESS_K_OD', 954: 'SPA_HEADPRESS_K_OD'},   # the Head Press out of it, and the part every OD Head Press ends in (T-294)
    'Mai': {1069: 'SPA_8PP_LAND', 1076: 'SPA_8PP_LAND'},
    'Marisa': {601: 'ATK_5LP_LP', 605: 'ATK_5MP_MP', 611: 'ATK_5HP_HP', 612: 'ATK_5HP_HP', 674: 'ATK_6HK_HK', 647: 'ATK_8MP_MP',
               **_S('SPA_DIMACH2', {924: 'L', 927: 'M', 930: 'H', 933: 'OD'}), 657: 'ATK_82HP', 658: 'ATK_82HP_PART',
               659: 'ATK_82HP_PART', 685: 'ATK_4HP_PART'},
    'Rashid': {**_many('ATK_6HK', 666, 698), **_many('ATK_8HK', 659, 660, 673, 687), 678: 'ATK_88HK', 967: 'SPA_SPINING_MIXER_M_START', 963: 'SPA_SPINING_MIXER_LAND', 47: 'BAS_JUMP_WALL', 48: 'BAS_JUMP_WALL', 639: 'ATK_2HK_PART', 996: 'SPA_BACKUP_G_PART', 1015: 'SPA_TEMPEST_MOON_PART', **_many('ATK_82HP_PART', 675, 676, 680, 681),
               701: 'ATK_6KK_PART', 702: 'ATK_6KK_PART', 703: 'ATK_6KK_PART'},
    'Ryu': {670: 'ATK_6HK', 645: 'ATK_2HK_PART', 618: 'ATK_5HK_PART', 663: 'ATK_4HP', 664: 'ATK_4HP_PART', 630: 'ATK_2HP', 632: 'ATK_2HP_PART',
            685: 'ATK_5HP_HK', 687: 'ATK_5MP_LK', 689: 'ATK_5MP_LK_HK',
            # with a Denjin Charge (T-242): the H / OD versions, SA1 and SA2 are moves of their own (denjin_charge.py)
            # HADODENJIN is one token on purpose: the strength and OD passes group a special's parts by it (special_base), so a plain
            # one done right after a charged one is a new move and takes its own strength
            1052: 'SPA_HADODENJIN_H', 1053: 'SPA_HADODENJIN_OD', **_many('SPA_HADOSHODENJIN_H', 1061, 1062), 1066: 'SPA_HADOSHODENJIN_OD',
            1201: 'SAA_HADOUKEN_DENJIN', 1214: 'SAA_HADOSHO_DENJIN_START', **_many('SAA_HADOSHO_DENJIN_END', 1220, 1221, 1222)},
    'Sagat': {615: 'ATK_5MK_HK'},
    'Terry': {627: 'ATK_2HP', 628: 'ATK_2HP_PART', 607: 'ATK_5HP_PART', 608: 'ATK_5HP_PART'},
    # Lipad ng Agila: 989-991 are the OD one (start, rise, hit), 992 / 995 the landing every strength shares
    'Yasmine': {989: 'SPA_623K_START_OD', 990: 'SPA_623K_START_OD', 991: 'SPA_623K_HIT_OD', 992: 'SPA_623K_END_PART', 995: 'SPA_623K_END_PART'},
    'Zangief': {610: 'ATK_5HP_PART'},
}

# {char: [(start id, tap's next ids, hold's next ids, frames in the start on a tap, name, hold's name, version)]}. Counted on 1,029 captures (2026-12-24): a
# tap leaves the start as soon as the button is up, a hold after a fixed time (Marisa's 686: 5 against 17 frames). A use
# cut off before either is the plain move. An empty hold list: the hold stays in the start id, past HOLD_STAY frames. Name None: the start keeps
# its own name when the use is the plain one.
HOLDS = {
    'Alex': [(608, (609,), (610,), 3, 'ATK_5HP', 'ATK_5HP_MAX', None), (616, (617,), (618,), 3, 'ATK_5HK', 'ATK_5HK_MAX', None),
             (976, (977,), (), 1, 'ATK_S_HP', 'ATK_S_HP_MAX', None)],
    # a Sonic Boom started while a Sonic Blade is out goes on into the Cross after 9 frames (24 of 24, the blade 43 to 120 frames before)
    'Guile': [(i, (), (955, 956, 957, 958, 959, 960, 961, 962), None, None, 'SPA_SONICCROSS', 'OD' if i in (898, 906) else None) for i in range(898, 907)],
    'Marisa': [(607, (608,), (609, 610), 7, 'ATK_5HP', 'ATK_5HP_MAX', None), (617, (618,), (619,), 5, 'ATK_5HK', 'ATK_5HK_MAX', None),
               (627, (628,), (629,), 5, 'ATK_2HP', 'ATK_2HP_MAX', None), (639, (640,), (641, 642), 7, 'ATK_2HK', 'ATK_2HK_MAX', None),
               (671, (672,), (673,), 4, 'ATK_6HK', 'ATK_6HK_MAX', None), (678, (679,), (680,), 7, 'ATK_3HP', 'ATK_3HP_MAX', None),
               (686, (684,), (687, 688, 689), 5, 'ATK_4HP', 'ATK_4HP_MAX', None),
               (900, (905,), (910, 915, 916), None, 'SPA_Gradius', 'SPA_Gradius_MAX', 'L'), (901, (906,), (911, 915, 916), None, 'SPA_Gradius', 'SPA_Gradius_MAX', 'M'),
               (902, (907,), (912, 915, 916), None, 'SPA_Gradius', 'SPA_Gradius_MAX', 'H'), (903, (908,), (913, 919, 920), None, 'SPA_Gradius', 'SPA_Gradius_MAX', 'OD')],
    'Zangief': [(637, (609,), (638, 639), 5, 'ATK_5HP', 'ATK_5HP_MAX', None)],
}
HOLD_STAY = 10
# the ids a plain special starts on that the votes can't settle (any button starts it): right after its own OD version it is a new use, not
# more of that one (T-294: Kimberly's Sprint out of an OD Bushin Hojin Kick or Neck Hunter read OD, and so did what came out of it)
PLAIN_STARTS = {'Kimberly': (900, 901)}
# ids only the OD move uses that the vote map has as something else (T-315, counted on every stored game of the two): OD Siberian Express starts on
# 923 / 924 (148 uses, all paid; the plain one on 917 / 918), which the map has as later parts, so a use that came out of another special read
# plain; E. Honda's follow-ups of Sumo Step (OD) are 968-972 (never out of the plain one, 963-966), which the map has as punches of a strength
OD_IDS = {'Zangief': (923, 924), 'E Honda': (968, 969, 970, 971, 972)}
# a later part both versions share, renamed above as the plain one's: inside an OD use it keeps the game's own name, so the landing still
# reads as part of the move (T-294: as SPA_SPINING_MIXER_LAND_OD the block punish window ended there and a punish on the landing was lost)
OD_PARTS = {('Rashid', 963): 'SPA_SPINING_MIXER_EX_LAND'}
# the ids Blanka's rolls start on (T-274): Blanka Ball L / M / H / OD, Backstep Rolling, Vertical Rolling
ROLL_STARTS = {'Blanka': {859: 'L', 867: 'M', 873: 'H', 885: 'OD', 954: 'L', 958: 'M', 962: 'H', 966: 'OD', 971: 'L', 975: 'M', 984: 'H', 990: 'OD'}}


def _named(base, st, part=False):
    return base + (PART if part else '') + (f'_{st}' if st else '')


for _ch, _rows in HOLDS.items():   # what each id is by itself: the start the plain move, the rest its later parts
    _d = IDS.setdefault(_ch, {})
    for _i, _tap, _held, _n, _plain, _max, _st in _rows:
        if _plain: _d.setdefault(_i, _named(_plain, _st))
        if _held and _plain:
            for _p in _tap: _d.setdefault(_p, _named(_plain, _st, True))
            for _p in _held: _d.setdefault(_p, _named(_max, None if _p in (915, 916) else _st, True))

# ---------------------------------------------------------------- the ids a patch moved
NEW = '20261217'   # the 12.17.2026 update put new actions in the middle of three characters' lists


def _shift(*blocks):
    """{new id: old id} from (first old id, last old id, moved by)."""
    return {o + d: o for a, b, d in blocks for o in range(a, b + 1)}


# Read off the captures: per id, its frames (margin, end) and the button that starts it, before and after the patch (454 captures,
# 2026-12-24). The other 29 characters' ids didn't move. probe: an old id and its old name: a list exported after the patch
# has another name there and is left alone.
MOVED = {
    'C.Viper': (NEW, (616, 'ATK_2HK'), _shift((616, 646, 1))),
    'Ken': (NEW, (930, 'SPA_JINRAI_L'), _shift((930, 932, 1), (1215, 1218, 1), (1220, 1220, 2), (1222, 1222, 2))),
    'Yasmine': (NEW, (980, 'SPA_623K_START'), _shift(
        (952, 958, 1), (959, 959, 1), (960, 962, 2),
        (964, 964, 2), (965, 967, 3), (968, 972, 4), (974, 974, 4), (975, 977, 5),
        (980, 992, 4), (995, 995, 2), (998, 1004, 1), (1044, 1050, 1), (1052, 1064, 1))),
}
# an id new with the patch: what plays there (None: no name)
ADDED = {'C.Viper': {616: 'ATK_2MK_PART'}, 'Ken': {930: None}, 'Yasmine': {1044: 'SPA_214K_START', 945: 'ATK_SPA_236P_01_L', 952: 'ATK_SPA_236P_01_M', 961: 'ATK_SPA_236P_01_L', 979: 'ATK_SPA_236P_01_L'}}

# ---------------------------------------------------------------- labels
# (raw name, label). Read longest name first. A label with its input in brackets, or ending in '!', shows OD only; one ending in '*'
# shows L / M / H too.
ROWS = {
    'AKI': [('ATK_5LPTC', 'Hun Dun (5LP~LP)'), ('ATK_5HP_TC', 'Qiong Qi (5HP~HP)')],
    'Akuma': [('SPA_SHAKKA2_L', 'Adamant Flame follow-up (214P~6P) (L)'), ('SPA_SHAKKA2_M', 'Adamant Flame follow-up (214P~6P) (M)'),
              ('SPA_SHAKKA2_H', 'Adamant Flame follow-up (214P~6P) (H)'), ('SPA_SHAKKA2_OD', 'Adamant Flame follow-up (214P~6P) (OD)'),
              ('SPA_HYAKKI_GOSHO', 'Demon Guillotine (Demon Raid~P)'), ('SPA_HYAKKI_GOZIN', 'Demon Blade Kick (Demon Raid~K)'),
              ('SPA_HYAKKI_CANCEL', 'Demon Swoop (Demon Raid~2)'), ('SPA_HYAKKI_GORASEN', 'Demon Gou Rasen (Demon Raid~214K)'),
              ('SPA_ASURA_NGS', 'Oboro Throw (Ashura Senku~LPLK)'), ('SPA_ASURA_NGA', 'Oboro Throw (Ashura Senku~LPLK)')],
    'Alex': [('ATK_2LK_HK', 'Twisted Drop (2LK~HK)'), ('ATK_4MK_BACK', '4MK (back turned)'), ('START_HIT', 'SA3 The Final Prison'),
             ('START_HIT_CA', 'Critical Art (The Final Prison)'), ('ATK_5MP_HP', 'Palm Strikes (5MP~HP)'), ('SPA_SP0_H', 'Flash Chop!'),
             ('SPA_SP2_NGA', 'Power Drop!'), ('SPA_SP2_OD_NGA_4', 'Power Drop (OD)'), ('SPA_SP2_OD_NGA_6', 'Hyper Bomb (Power Drop~6)'),
             ('ATK_S_LP', 'Palm Jab (Prowler~LP)'), ('ATK_S_MP', 'Shoulder Launcher (Prowler~MP)'), ('ATK_S_HP', 'Heavy Lariat (Prowler~HP)'),
             ('ATK_S_HP_MAX', 'Heavy Lariat (hold) (Prowler~[HP])'), ('ATK_S_LK', 'Tactical Hop (Prowler~LK)'), ('ATK_S_MK', 'Air Stampede (Prowler~MK)'),
             ('ATK_S_HK', 'Sweep Combination (Prowler~HK)'), ('ATK_S_DASH_ATTACK', 'Slashing Elbow (Prowler~6~P)'),
             ('ATK_S_DASH_F', 'Low Rush (Prowler~6)'), ('ATK_S_DASH_B', 'Low Retreat (Prowler~4)')],
    'Arjun': [('ATK_5MK_TC', 'Impose Order (5MK~HK)'), ('ATK_5HK_TC', 'Penitent Fist (5HK~HP)'), ('ATK_5HP_TC_P', 'Loose Cannon (5HP~HP)'),
              ('ATK_5HP_TC_P_P', 'Suppression (5HP~HP~HP)'), ('ATK_5HP_TC_P_K', 'Hot Pursuit (5HP~HP~HK)'), ('START', "SA3 Yaksha's Order"),
              ('START_CA', "Critical Art (Yaksha's Order)"), ('CA_HIT', "Critical Art (Yaksha's Order)")],
    'Blanka': [('ATK_2MPK', 'Coward Crouch (2PP)'), ('ATK_2MPK_P', 'Wild Lift (2PP~P)'), ('ATK_2MPK_K', 'Raid Jump (2PP~K)'),
               ('ATK_6HK', 'Surprise Forward Hop (6KKK)'), ('ATK_4HK', 'Surprise Back Hop (4KKK)'), ('SPA_AERIAL', 'Aerial Rolling Attack')],
    'C.Viper': [('SPA_Armor', 'Focus Force (214K)'), ('SPA_SDN', 'Thunder Knuckle!'), ('SPA_SDN_feint', 'Thunder Knuckle (feint)'),
                ('ATK_Aerial_J', 'j.HK (neutral)'), ('SPA_TRACER', 'Tracer Combination (214P~6PP)*'), ('SPA_Burning_punch', 'Knuckled Pursuit (236K~PP)'),
                ('SPA_Burning_Punch', 'Knuckled Pursuit (236K~PP)'), ('SPA_Burning_Kick', 'Double Burn (236K~KK)'), ('START_HIT', 'SA3'), ('START_HIT_CA', 'Critical Art')],
    'Cammy': [('ATK_TC_5HP_5HK', 'Swing Combination (5HP~HK)'), ('SPA_REVEDGE', 'Reverse Edge (Hooligan~2K)*'),
              ('SPA_FC_THROW', 'Fatal Leg Twister (Hooligan~LPLK)*'), ('SPA_RAZEREDGE', "Razor's Edge Slicer (Hooligan)"), ('SPA_S_STEP', 'Silent Step (Hooligan~P)')],
    'Chun-Li': [('ATK_82MK', 'Yoso Kick (j.2MK)'), ('ATK_82MKK', 'Yoso Kick (j.2MK~MK)'), ('ATK_82MKKK', 'Yoso Kick (j.2MK~MK~MK)'),
                ('ATK_S_STD_CRH', 'Serenity Stream (214P)'), ('SPA_HYAKUREN', 'Lightning Kick Barrage (236KK~KK)'), ('ATK_3HK_KICK', 'Falling Crane (3HK)'),
                ('ATK_8HP_HP', 'Soaring Eagle Punches (j.HP~HP)'), ('ATK_S_LP', 'Orchid Palm (Serenity Stream~LP)'), ('ATK_S_MP', 'Snake Strike (Serenity Stream~MP)'),
                ('ATK_S_HP', 'Lotus Fist (Serenity Stream~HP)'), ('ATK_S_LK', 'Forward Strike (Serenity Stream~LK)'), ('ATK_S_MK', 'Senpu Kick (Serenity Stream~MK)'),
                ('ATK_S_HK', 'Tenku Kick (Serenity Stream~HK)')],
    'Dee Jay': [('ATK_LP_MK', 'Threebeat Combo (5LP~MK)'), ('ATK_LP_MK_MK', 'Threebeat Combo (5LP~MK~MK)'), ('ATK_MP_MP', 'Funky Dance (5MP~MP)'),
                ('ATK_MP_MP_HP', 'Funky Dance (5MP~MP~HP)'), ('ATK_MP_MP_4HP_fake', 'Funky Dance Feint (5MP~MP~4HP)'), ('SPA_MGUPPER', 'Machine Gun Upper'),
                ('ATK_5MP_HP', 'Dee Jay Special (5MP~HP)'), ('ATK_5MP_HP_HK', 'Dee Jay Special (5MP~HP~HK)'), ('ATK_8MP_HP', 'Party in the Air (j.MP~HP)'),
                ('ATK_82LK', 'Knee Shot (j.2LK)'), ('SPA_5_Joschool_1_funkeyslycer', 'Funky Slicer (Jus Cool~LK)'), ('SPA_5_Joschool_2_wanningmoon', 'Waning Moon (Jus Cool~MK)'),
                ('SPA_5_Joschool_3_maximamstrike', 'Maximum Strike (Jus Cool~HK)'), ('SPA_5_Joschool_4_juglinstep', 'Juggling Dash (Jus Cool~6P)'),
                ('SPA_5_Joschool_5_juglinsway', 'Juggling Sway (Jus Cool~4P)'), ('SPA_3_L_FakeRollingstep', 'Roll Through Feint (236LK)'),
                ('SPA_3_M_RollingSobat', 'Quick Rolling Sobat (236MK)'), ('SPA_3_EX_DowbleRollingSobat', 'Double Rolling Sobat (OD)')],
    'E Honda': [('ATK_5LP_5MP', 'Double Slaps (5LP~MP)'), ('ATK_5MP_3HK', 'Toko Shizume (5MP~3HK)'), ('ATK_92MK', 'Flying Sumo Press (j.2MK)')],
    'Ed': [('ATK_5MP_TC', 'Body Blow Combination (5MP~HP)'), ('ATK_2HK_TC', 'Low Smash Combination (2HK~HP)'), ('ATK_5LK_TC_1', 'Flicker Combination (5LK~LK)'),
           ('ATK_5LK_TC_2', 'Flicker Combination (5LK~LK~LK)'), ('ATK_5MK_TC_1', 'Hitman Combination (5MK~MK)'), ('ATK_5MK_TC_2', 'Hitman Combination (5MK~MK~HP)'),
           ('KILLSTEP_P_L', 'Kill Switch Break (Kill Rush~6P)'), ('KILLSTEP_P_R', 'Kill Switch Chaser (Kill Rush~6P)')],   # the early 6P (11-12 frames of rush, -4) and the late one (13+, -6; T-265)
    'Elena': [('ATK_8MP_HP', 'Raptor Range (j.MP~HP)'), ('ATK_5MP_MP', 'Starling Beak (5MP~MP)'), ('ATK_5HP_6HP', 'Turning Tail (5HP~HP)'),
              ('ATK_2MK_HK', 'Fluttering Lark (2MK~HK)'), ('ATK_5MK_HP', 'Hind Kick (5MK~HK)'), ('ATK_6MK_MK', 'Handstand Whip (6MK~MK)'),
              ('ATK_6HP_HP', 'Trunk Slap (6HP~HP)'), ('ATK_6HP_HP_HP', 'Trunk Slap (6HP~HP~HP)'), ('CA_HIT', 'Critical Art'),
              ('SPA_03_LP', 'Leopard Snap (Lynx Song~6LK)'), ('SPA_03_LP2', 'Leopard Snap (Lynx Song~6LK)'), ('SPA_03_MP', 'Harvest Circle (Lynx Song~6MK)'),
              ('SPA_03_HP', 'Mallet Smash (Lynx Song~6HK)'), ('SPA_03_HP2', 'Mallet Smash (Lynx Song~6HK)')],
    'Guile': [('SPA_SONICCROSS', 'Sonic Cross (Sonic Blade~6P)'), ('ATK_2MP_TC', 'Double Shot (2MP~MP)'), ('ATK_5MP_TC', 'Recoil Cannon (5MP~4HP)'),
              ('ATK_2MK_6MP', 'Drake Fang (2MK~6MP)'), ('ATK_2HK_3HK', 'Phantom Cutter (2HK~3HK)')],
    'Ingrid': [('ATK_8HK_HK', 'Satellite Leap (j.HK~HK)'), ('SPA_KKK_FORWARD', 'Vanishing Sun (forward)'), ('SPA_KKK_UP', 'Vanishing Sun (up)'), ('SPA_KKK_BACK', 'Vanishing Sun (back)')],
    'JP': [('ATK_4MP_1HIT', 'Grom Strelka (4MP)'), ('ATK_4MP_MP', 'Grom Strelka (4MP~MP)'), ('ATK_5HK_HP', 'Zilant (5HK~HP)'),
           ('ATK_5HK_HP_5HP', 'Zilant Mid (5HK~HP~HP)'), ('ATK_5HK_HP_2HP', 'Zilant Low (5HK~HP~HK)')],
    # Jamie's drink marks (shog, 2026-12-24): the counts are Capcom's, and no use in 406 captures is under them (drinks counted from the round start)
    'Jamie': [('ATK_5LP_DRK', '5LP (1+ drink)'), ('ATK_5LP_DRK_TC1', 'Bitter Strikes (5LP~LK) (requires 1+ drink)'),
              ('ATK_5LP_DRK_TC2', 'Bitter Strikes (5LP~LK~MP) (requires 1+ drink)'), ('ATK_2HK_HK', 'Phantom Sway (2HK~HK)'), ('ATK_2HK_HK_P', 'Phantom Sway (2HK~HK~P)'),
              ('SPA1_2ND', 'Swagger Hermit Punch (214P~6P)'), ('ATK_6MK_MK', 'Full Moon Kick (6MK~MK) (requires 2+ drinks)'),
              ('ATK_6MK_MK_P', 'Full Moon Kick (6MK~MK~P) (requires 2+ drinks)'), ('ATK_4HP_HP', 'Intoxicated Assault (4HP~HP) (requires 3+ drinks)'),
              ('ATK_4HP_HP_HK', 'Intoxicated Assault (4HP~HP~HK) (requires 3+ drinks)'), ('ATK_6HK_WALK', 'Ransui Haze (6HK~4HK) (requires 4 drinks)'),
              ('ATK_6HK_2ND', 'Ransui Haze (6HK~4HK~P) (requires 4 drinks)'), ('ATK_2KK', 'Tensei Kick (2KK)')],
    'Juri': [('ATK_5MP_TC1', 'Death Crest (5MP~4HP)'), ('ATK_5MP_TC2', 'Death Crest (5MP~4HP~HP)'), ('SPA_FUHA', 'Fuhajin'), ('SPA_FUHA_S', 'Fuhajin'),
             ('SPA_SAIHASHO_OD', 'Saihasho (OD)'), ('SPA_SAIHASHO', 'Saihasho (236LK)'), ('SPA_ANKENSATSU_OD', 'Ankensatsu (OD)'), ('SPA_ANKENSATSU', 'Ankensatsu (236MK)'),
             ('SPA_GOOHSATSU_OD', 'Go Ohsatsu (OD)'), ('SPA_GOOHSATSU', 'Go Ohsatsu (236HK)'), ('SPA_SHIKKUSEN_2', 'Shiren-sen (Shiku-sen~K)')],
    'Ken': [('SPA_jinrai_M_EX', 'Kasai Thrust Kick!'), ('SPA_jinrai_EX', 'Kasai Thrust Kick!'), ('SPA_JINRAI_KAZEKAMA', 'Kazekama Shin Kick!'), ('SPA_JINRAI_GORAI', 'Gorai Axe Kick!'), ('SPA_JINRAI_SENKA', 'Senka Snap Kick!'),
            ('ATK_HK_SHIDEN', 'Thunder Kick (Quick Dash~MK)'), ('ATK_MK_FUMIKOMI', 'Forward Step Kick (Quick Dash~HK)'), ('KK_LK_FUNJIN_STOP', 'Emergency Stop (Quick Dash~LK)'),
            ('SPA_FUNJIN_RYUBIKYAKU', 'Dragonlash Kick (Quick Dash)!')],   # its name as shog gave it (T-294)
    'Kimberly': [('ATK_5LP_MP', 'Bushin Prism Strikes (5LP~MP)'), ('ATK_5LP_MP_HP', 'Bushin Prism Strikes (5LP~MP~HP)'), ('ATK_5LP_MP_HP_HK', 'Bushin Prism Strikes (5LP~MP~HP~HK)'),
                 ('ATK_5MP_HP', 'Bushin Tiger Fangs (5MP~HP)'), ('ATK_GOKUSA_Guy_5MP_5HP_TC', 'Bushin Hellchain (5LP~MP~2HP)'),
                 ('ATK_GOKUSA_Guy_5MP_5HP_5HK_TC', 'Bushin Hellchain (5LP~MP~2HP~HK)'), ('ATK_GOKUSA_Guy_NGS', 'Bushin Hellchain Throw (5LP~MP~2HP~2HK)'),
                 ('ATK_GOKUSA_Guy_NGA', 'Bushin Hellchain Throw (5LP~MP~2HP~2HK)'), ('ATK_82HP', 'Elbow Drop (j.2MP)'), ('SPA_Hayagake_LP', 'Emergency Stop (Sprint~P)'),
                 ('SPA_Hayagake_LK', 'Torso Cleaver (Sprint~LK)'), ('SPA_Hayagake_MK', 'Shadow Slide (Sprint~MK)'), ('SPA_Hayagake_HK', 'Neck Hunter (Sprint~HK)'),
                 ('SPA_Hayagake_Jump', 'Arc Step (Sprint)'), ('SPA_Hayagake_Jump_Kick', 'Bushin Hojin Kick (Arc Step~K)'), ('SPA_Hayagake_IZUNA', 'Bushin Izuna Otoshi (Arc Step~P)')],
    'Lily': [('ATK_4MP', 'Ridge Thrust (3HP)'), ('ATK_6MP', 'Desert Storm (6HP)'), ('ATK_8MP_MP', 'Double Arrow (j.MP~MP)'), ('SPA_MEXICANTYPHOON', 'Mexican Typhoon'), ('ATK_82HP', 'j.2HP')],
    'Luke': [('ATK_5MP_TC1', 'Snapback Combo (5MP~MP)'), ('ATK_5MP_TC2', 'Snapback Combo (5MP~MP~MP)'), ('ATK_5MP_TC3', 'Snapback Combo (5MP~MP~MP~MP)'),
             ('ATK_6HP_2nd', 'Double Impact (6HP~HP)'), ('ATK_2MK_TC', 'Nose Breaker (2MK~2HP)'), ('SPA_SLAMDUNK', 'Slam Dunk (Rising Uppercut~PP)'),
             ('ATK_5LP_MP', 'Triple Impact (5LP~MP)'), ('ATK_5LP_MP_HP', 'Triple Impact (5LP~MP~HP)'), ('SPA_FlashKnuckle_Air', 'Air Flash Knuckle!'),
             ('SPA_FlashKnuckle_Air_EX', 'Air Flash Knuckle (OD)'), ('SPA_DDT', 'DDT (Flash Knuckle~PP)'), ('SPA_AvengerNoChaser', 'No Chaser (Avenger~P)'), ('SPA_AvengerImpalar', 'Impaler (Avenger~K)')],
    'M Bison': [('ATK_5MPTC_P', 'Shadow Hammer (5MP~6HP)'), ('ATK_5MPTC_K', 'Shadow Spear (5MP~2HK)'), ('ATK_8MPTC', 'Hell Attack (j.MP~MP)')],
    'Mai': [('SPA_8PP', 'Musasabi no Mai!'), ('ATK_5LK_TC', 'Hien Ren Kyaku (5LK~LK)'), ('ATK_5LK_TC_TC', 'Hien Ren Kyaku (5LK~LK~LK)'), ('ATK_4HK_TC', 'Hoshi Kujaku (4HK~HK)')],
    'Manon': [('ATK_5HP_TC', 'Temps Lié (5HP~HP)'), ('ATK_4MK_TC', 'En Haut (4MK~MK)'), ('ATK_2HP_TC', 'Allongé (2HP~HP)'), ('ATK_5MP_MK', 'À Terre (5MP~MK)'),
              ('SPA_04_GF', 'Grand Fouetté (Renversé~K)'), ('SPA_02_LOW', 'Dégagé (L)'), ('SPA_02_MIDDLE', 'Dégagé (M)'),
              ('SPA_02_HIGH', 'Dégagé (HK, overhead)')],
    'Marisa': [('SPA_DIMACH2_L', 'Dimachaerus follow-up (214P~6P) (L)'), ('SPA_DIMACH2_M', 'Dimachaerus follow-up (214P~6P) (M)'),
               ('SPA_DIMACH2_H', 'Dimachaerus follow-up (214P~6P) (H)'), ('SPA_DIMACH2_OD', 'Dimachaerus follow-up (214P~6P) (OD)'),
               ('ATK_6MP_HP', 'Novacula Swipe (6MP~HP)'), ('ATK_6MP_HK', 'Novacula Thrust (6MP~HK)'), ('ATK_3HP_B_Ver2', 'Malleus Breaker (3HP~HP)'),
               ('ATK_5LP_LP', 'Light Two Hitter (5LP~LP)'), ('ATK_5MP_MP', 'Medium Two Hitter (5MP~MP)'), ('ATK_5HP_HP', 'Heavy Two Hitter (5HP~HP)'),
               ('ATK_6HK_HK', 'Falx Crusher (6HK~HK)'), ('ATK_8MP_MP', 'Volare Combo (j.MP~MP)'), ('ATK_82HP', 'Caelum Arc (j.2HP)'), ('ATK_2HP_MAX', '2[HP] (charged)'),
               ('SPA_Scutum_Step', 'Scutum step!'), ('SPA_Scutum_P', 'Tonitrus (Scutum~P)'), ('SPA_Scutum_K', 'Procella (Scutum~K)'), ('SPA_Scutum_NGA', 'Enfold (Scutum~LPLK)')],
    'Rashid': [('SPA_ASSAULT_ROLE', 'Rolling Assault (Arabian Cyclone~6K)'), ('SPA_ASSAULT_NAIL', 'Nail Assault (Rolling Assault~K)'), ('SPA_BACKUP', 'Backup (66~6P)'),
               ('SPA_TEMPEST_MOON', 'Tempest Moon (66~6K)'), ('ATK_6KK', 'Side Flip (6KK)'), ('ATK_82HP', 'Blitz Strike (j.2HP)'), ('ATK_MPHK', 'Rising Kick (5MP~HK)')],
    'Ryu': [('ATK_5MP_LK', 'Fuwa Triple Strike (5MP~LK)'), ('ATK_5MP_LK_HK', 'Fuwa Triple Strike (5MP~LK~HK)'), ('ATK_5HP_HK', 'High Double Strike (5HP~HK)'),
            ('SPA_HADODENJIN', 'Hadoken (Denjin)*'), ('SPA_HADOSHODENJIN', 'Hashogeki (Denjin)*'),   # T-242: input as the plain one, 236HP / 214HP
            ('SAA_HADOUKEN_DENJIN', 'SA1 Shinku Hadoken (Denjin)'), ('SAA_HADOSHO_DENJIN', 'SA2 Shin Hashogeki (Denjin)')],
    'Sagat': [('ATK_5MK_HK', 'Middle Step Kick (5MK~HK)'), ('SPA_3_L_HIT', 'Mighty Tiger (Tiger Nexus~6LK)'), ('SPA_3_HIT_L', 'Mighty Tiger (Tiger Nexus~6LK)'),
              ('SPA_3_M_HIT', 'Greedy Tiger (Tiger Nexus~6MK)'), ('SPA_3_HIT_M', 'Greedy Tiger (Tiger Nexus~6MK)'), ('SPA_3_H_HIT', 'Nova Tiger (Tiger Nexus~6HK)'),
              ('SPA_3_HIT_H', 'Nova Tiger (Tiger Nexus~6HK)')],
    'Terry': [('ATK_2MK_TC', 'Fire Kick (2MK~HK)'), ('ATK_5MP_TC_MP', 'Power Drive (5MP~HP)'), ('ATK_5MP_TC_HK', 'Power Shoot (5MP~HK)'), ('ATK_5MP_TC_HK_HK', 'Power Dunk (5MP~HK~HK)'),
              ('ATK_5MP_TC_MK', 'Passing Sway (5MP~MK)'), ('ATK_5MP_TC_MK_MP', 'Jumping Lariat (5MP~MK~MP)'), ('ATK_5MP_TC_MK_MK', 'Jumping Knee (5MP~MK~MK)'), ('ATK_6MP', '6HP')],
    'Yasmine': [('ATK_5LP_LP', 'Kidlat na Hiwa (5LP~LP)'), ('ATK_5MP_MP', 'Tatlong Hiwa (5MP~MP)'), ('ATK_5MK_MK', 'Sunod-sunod na Sipa (5MK~MK)'),
                ('ATK_5MK_MK_HK', 'Sunod-sunod na Sipa (5MK~MK~HK)'), ('ATK_2MK_HK', 'Kumbinasyong Pampabagsak (2MK~HK)'), ('SPA_236K_ATK_P', 'Ulan (Mukha ng Langit~P)'),
                ('SPA_236K_ATK', 'Kulog (Mukha ng Langit~K)'), ('SPA_236K_ATK2', 'Kulog (Mukha ng Langit~K)')],
    'Zangief': [('ATK_5MP_TC', 'Machine Gun Chops (5MP~MP)'), ('ATK_5MP_END', 'Machine Gun Chops (5MP~MP~MP)'), ('ATK_22MK', 'Power Stomps (22MK)'),
                ('ATK_5HP_MAX', '5[HP] (hold)'), ('ATK_22MK_TC', 'Power Stomps (22MK~MK)'), ('ATK_22MK_END', 'Power Stomps (22MK~MK~MK)'), ('ATK_82HP', 'Flying Body Press (j.2HP)')],
}
_ROWS = {ch: sorted(rows, key=lambda r: -len(r[0])) for ch, rows in ROWS.items()}
_TAIL = re.compile(r'_(L|M|H|OD|EX)(?=_|$)')
_NEUTRAL = re.compile(r'ATK_88([LMH][PK])(_|$)')


def is_part(name):
    """The raw name is a later part of the move before it, never a press of its own."""
    return bool(re.search(r'_PART(_|$)', name or ''))


def label(name, char):
    """This module's label for a raw name, or None when the analyzer's own tables name it."""
    n = re.sub(r'_PART(?=_|$)', '', name or '')
    for k, lab in _ROWS.get(char, ()):
        if n != k and not n.startswith(k + '_'): continue
        mark, lab = (lab[-1], lab[:-1]) if lab[-1] in '!*' else ('', lab)
        m = _TAIL.search(n[len(k):])
        st = 'OD' if m and m.group(1) == 'EX' else m.group(1) if m else None
        if not st or lab.endswith(f'({st})') or (st == 'OD' and re.search(r'\(\d+(PP|KK)', lab)) or k.startswith('ATK_') or (st != 'OD' and mark != '*' and (mark == '!' or '(' in lab)): return lab
        return f'{lab} ({st})'
    m = _NEUTRAL.match(n)
    return f'j.{m.group(1)} (neutral)' if m else None


# ---------------------------------------------------------------- raw names by id
def _moved(char, patch):
    m = MOVED.get(char)
    return m[2] if m and patch and str(patch) >= m[0] else {}


def move_id(char, aid, src, dst):
    """The id the move `aid` (on patch src) has on patch dst; None when that patch has no such move."""
    a, b = _moved(char, src), _moved(char, dst)
    if a is b or a == b: return aid
    if a: return a.get(aid, None if aid in ADDED.get(char, {}) or aid in a.values() else aid)
    back = {o: n for n, o in b.items()}
    return back.get(aid, None if aid in b or aid in ADDED.get(char, {}) else aid)


def name_of(char, aid, raw, patch=None):
    """The raw name to use for one id: IDS (by the id the move had before a patch moved it), else the name given."""
    if patch and _moved(char, patch):
        if ADDED.get(char, {}).get(aid): return ADDED[char][aid]
        aid = move_id(char, aid, patch, '0')
    return IDS.get(char, {}).get(aid, raw)


def stale(char, nm):
    """The move list nm ({'%04d': name}) was exported before the patch that moved char's ids."""
    m = MOVED.get(char)
    return bool(m) and nm.get('%04d' % m[1][0]) == m[1][1]


def rename(char, nm, patch=None):
    """Swap the names of IDS into one side's move list, in place, after putting a list from before the patch on the patch's own
    ids. Safe to run twice. An id the patch left without a known name loses the one it can't have."""
    mv = _moved(char, patch)
    if mv and stale(char, nm):
        old = dict(nm)
        for i in set(mv) | set(mv.values()) | set(ADDED.get(char, {})):
            src = move_id(char, i, patch, '0')
            nm.pop('%04d' % i, None)
            if src is not None and '%04d' % src in old: nm['%04d' % i] = old['%04d' % src]
    todo = set(ADDED.get(char, {})) | {k for k in ({o: n for n, o in mv.items()}.get(i, i) for i in IDS.get(char, {}))} if mv else IDS.get(char, {})
    for i in todo:
        n = name_of(char, i, None, patch)
        if n: nm['%04d' % i] = n
    return nm


def id_version(char, aid, patch=None):
    """'L' / 'M' / 'H' / 'OD' when IDS (or ADDED) names this id as that version, or it starts a roll of Blanka's, else None."""
    n = name_of(char, aid, '', patch) or ''
    m = re.search(r'_(L|M|H|OD)$', n) if n.startswith(('SPA_', 'S_')) else None
    return m.group(1) if m else ROLL_STARTS.get(char, {}).get(aid)   # a roll straight after another took that one's strength (T-274)


def id_strength(char, aid, patch=None):
    """The same for L / M / H only."""
    v = id_version(char, aid, patch)
    return v if v != 'OD' else None


# ---------------------------------------------------------------- reading a label
_MARK = re.compile(r' \((?:requires )?\d\+? drinks?\)')
_FOLLOW = re.compile(r'^(?P<name>.+?) \((?P<parent>[^()~]*[A-Za-zé][^()~]*)~(?P<key>[^()]+)\)(?P<rest>.*)$')
_BTN = r'\[?(?:[LMH]?[PK]|PP|KK|PK|LPLK)\]?'
_ONE = rf'(?:j\.|\[?[1-9]*\]?)?[1-9]*{_BTN}'   # one press: 5LP, j.2MK, 214PP, [HP], 236LK
_INPUT = re.compile(_ONE)


def plain(lab):
    """The label without its drink mark: 'Bitter Strikes (5LP~LK) (requires 1+ drink)' -> 'Bitter Strikes (5LP~LK)'. A bare normal
    keeps it: '5LP (1+ drink)' is another move than 5LP."""
    out = _MARK.sub('', lab or '')
    return lab if out != lab and re.fullmatch(r'(j\.)?[1-9]?[LMH][PK]', out) else out


def drink_mark(lab):
    """True for a label that says how many drinks its move needs."""
    return bool(_MARK.search(lab or ''))


def charged(lab):
    """True for the version of a move Ryu does with a Denjin Charge: 'Hashogeki (Denjin) (H)' (T-242)."""
    return ' (Denjin)' in (lab or '')


def uncharged(lab):
    """The plain version's label: another move with the same input, so never its frame data."""
    return (lab or '').replace(' (Denjin)', '')


def bare(lab):
    """The bare normal input a label is ('5LP', 'j.HK' for 'j.HK (neutral)'), else None. '5LP (1+ drink)' is no bare 5LP: its frames differ."""
    n = re.sub(r' \(neutral\)$', '', lab or '')
    return n if re.fullmatch(r'(j\.)?[1-9]?[LMH][PK]', n) else None


def button(lab):
    """The button a single normal is pressed with, whatever its label adds: '5HP' for '5HP' and '5[HP] (charged)', '6HP' for
    'Desert Storm (6HP)', '5LP' for '5LP (1+ drink)', 'j.HK' for 'j.HK (neutral)'. None for a target combo's step, a special, or
    Ed's 5[HP] (the flicker, a move of its own). For code that asks which button it was; frame data goes by the label itself."""
    n = re.sub(r' \(neutral\)$', '', _MARK.sub('', lab or ''))
    m = re.fullmatch(r'((?:j\.)?[1-9]?[LMH][PK])', n) or re.fullmatch(r'[^()~]+ \(((?:j\.)?[1-9]?[LMH][PK])\)', n)
    if m: return m.group(1)
    m = re.fullmatch(r'((?:j\.)?[1-9]?)\[([LMH][PK])\] \((?:charged|hold)\)', n)
    return m.group(1) + m.group(2) if m else None


def split_follow(lab):
    """(name, parent, key) of a follow-up of a named move: 'Shadow Slide (Sprint~MK) (OD)' -> ('Shadow Slide (OD)', 'Sprint', 'MK').
    None for a target combo ('Fire Kick (2MK~HK)') or a follow-up written with its starter's input ('(214P~6PP)')."""
    m = _FOLLOW.match(plain(lab))
    if not m or _INPUT.fullmatch(m.group('parent')) or re.fullmatch(r'\d+', m.group('parent')): return None
    return m.group('name') + m.group('rest'), m.group('parent'), m.group('key')


def ref_label(lab):
    """A label as the reference tables (Capcom, FAT) are matched: no drink mark, a follow-up of a named move as 'Parent > Name'."""
    lab = plain(lab) if lab else lab
    f = split_follow(lab)
    if not f:   # the two that come out by themselves, so there is no key: "Razor's Edge Slicer (Hooligan)", 'Arc Step (Sprint)'
        m = re.match(r'^(?P<name>.+?) \((?P<parent>Hooligan|Sprint)\)(?P<rest>.*)$', lab or '')
        f = (m.group('name') + m.group('rest'), m.group('parent')) if m else None
    return f'{f[1]} > {f[0]}' if f else lab


def alias_label(lab):
    """The key a label has in a character file's aliases: no drink mark, no strength, no charge (the same input: 214P)."""
    return uncharged(re.sub(r' \((L|M|H|OD)\)$', '', plain(lab) or ''))


def input_of(lab):
    """The input written in a label: '5LP~LK' for 'Bitter Strikes (5LP~LK) (requires 1+ drink)', '6KKK' for 'Surprise Forward Hop
    (6KKK)', '5LP' for '5LP (1+ drink)', '214PP~6P' for an OD 'X (214P~6P) (OD)' and '214LP~6P' for its (L); None when it has none (or
    only its parent's name)."""
    if not lab: return None
    raw = _MARK.sub('', lab)
    if bare(raw): return bare(raw)
    held = re.match(r'(j\.)?[1-9]?\[[LMH][PK]\](?= \(|$)', raw)   # '5[HP] (charged)'
    if held: return held.group(0)
    od = raw.endswith(' (OD)'); st = re.search(r' \(([LMH])\)$', raw)
    for x in reversed(re.findall(r'\(([^()]+)\)', raw)):
        steps = x.split('~')
        if not re.match(r'(j\.|\[|[1-9])', x) or not all(_INPUT.fullmatch(p) or re.fullmatch(r'[1-9]{1,2}|6KKK|4KKK', p) for p in steps): continue
        if od and '[' not in steps[0]: steps[0] = re.sub(r'(?<![LMHPK])([PK])$', r'\1\1', steps[0])
        if st: steps[0] = re.sub(r'^(\d+)([PK])$', rf'\g<1>{st.group(1)}\2', steps[0])   # the label shows it once, after the input
        return '~'.join(steps)
    return None


# follow-ups whose label doesn't name what they come out of (T-238); an input that starts with the starter's ('5MP~MP~MP') says it itself
FOLLOWS = {'AKI': {'Nightshade Chaser': ('Nightshade Pulse',)},
           'Arjun': {'Breathing Shockwave': ('Breathing Ring',), 'Justice Beyond': ('Cruel Shoulder',)},
           'C.Viper': {'Double Burn': ('Burn Kick',), 'Knuckled Pursuit': ('Burn Kick',), 'Tracer Combination': ('Thunder Knuckle',)},
           'Chun-Li': {'Lightning Kick Barrage': ('Hundred Lightning Kicks',)}, 'Jamie': {'Swagger Hermit Punch': ('Swagger Step',)},
           'Ken': {'Kazekama Shin Kick': ('Jinrai Kick',), 'Gorai Axe Kick': ('Jinrai Kick',), 'Senka Snap Kick': ('Jinrai Kick',),
                   'Kasai Thrust Kick': ('Kazekama Shin Kick', 'Gorai Axe Kick', 'Senka Snap Kick')},
           'Yasmine': {'Alon': ('Daloy ng Tubig',), 'Alon 2': ('Alon', 'Daloy ng Tubig')}}   # stage 2 is sometimes skipped (rekka.py)


def move_name(lab):
    """The label's name alone: 'Justice Beyond (pillar strike) (L)' -> 'Justice Beyond'."""
    return (lab or '').split(' (')[0]


def parents(char, lab):
    """The names of the specials a follow-up comes out of, from its label ('Slam Dunk (Rising Uppercut~PP)', 'Misogi (Gou Shoryuken
    follow-up)', 'Arm of Justice follow-up (L)') or FOLLOWS; () when neither says (a target combo's step, a move of its own)."""
    f, name = split_follow(lab), move_name(lab)
    if f: return (f[1],)
    if (lab or '').endswith(' (Quick Dash)'): return ('Quick Dash',)   # T-294
    m = re.search(r'\((.+) follow-up\)', lab or '') or re.match(r'(.+) follow-up$', name)
    return (m.group(1),) if m else FOLLOWS.get(char, {}).get(name, ())


def is_follow_up(lab):
    """The label is a move that only comes out of a special or stance: 'Shadow Slide (Sprint~MK)', 'Tracer Combination (214P~6PP) (L)',
    or the older 'Hooligan > Reverse Edge'. A target combo's step ('Hun Dun (5LP~LP)') isn't one."""
    if ' > ' in (lab or '') or split_follow(lab) or (lab or '').endswith(' (Quick Dash)'): return True
    return bool(re.match(r'(j\.)?(\[\d\])?\d{2,}\[?[LMH]?[PK].*~', input_of(lab) or ''))


def signature(char):
    """What label_signature adds for this module: char's rows and ids."""
    return hashlib.sha1(repr((ROWS.get(char), sorted(IDS.get(char, {}).items()), HOLDS.get(char), MOVED.get(char), ADDED.get(char), *([PLAIN_STARTS[char]] if char in PLAIN_STARTS else []), *([OD_IDS[char]] if char in OD_IDS else []), *[v for k, v in sorted(OD_PARTS.items()) if k[0] == char])).encode('utf-8')).hexdigest()[:10]
