---
name: "sf6-character-notes"
description: "Character baselines (jumps, Drive Rush, parries, throws a round) and per-character notes, so habits are judged against the character's normal. Every review: read the core, then only the two characters' files."
---

# SF6 character notes

What is a habit for one character is a game plan for another. A Ryu jumping 5 times a round is probably a weakness; a Cammy jumping 5 times a round is close to normal, because her dive kick gives her a strong aerial game. Before calling a rate high or low, compare it with what that character usually does.

The player adds and corrects notes here by hand. Claude suggests new ones when a review shows something character-specific, marked **(suggested)** until the player confirms or edits them. Kit facts (frame data, what's unsafe) still come from the SuperCombo wiki at review time; these notes are about how characters are played.

## How to use it in a review
0. Read this core, then only the character files for the two characters in the set (list at the end; split 2026-12-18, T-100).
1. For each player, compare their per-round rates (jumps, raw Drive Rushes, Drive Parries, Drive Impacts, throws, specials) with **both** the all-character average and their character's baseline below. Compare raw Drive Rushes with the **Raw Drive Rush** column; **All Drive Rushes** adds pressure, combo and whiff Drive Rush cancels.
2. Only call something a habit or leak when it is unusual **for that character**, or when it is normal for the character but is being punished in this set.
3. Say which baseline you used and how big its sample is. Small samples (under about 20 rounds, or one player) are a hint, not a norm.
4. When a review shows a new character-specific pattern, suggest a note for this file.

## Baselines from sf6.db (2026-12-26, without the player)
Per round, every player of that character in the database **except the configured player **, so a character they play isn't described by their own habits: 51,016 rounds, 2,663 players. Recompute with `tools\character_baselines.py DB` (`--include-player` to include them). **Drive Rush has two columns (T-141):** **Raw Drive Rush** is sf6.db `game_stats.raw_drive_rush` (from neutral, 1 bar; Drive Parry > Drive Rush counts as raw), the one to compare a player's raw Drive Rushes with; **All Drive Rushes** is every Drive Rush start, raw plus pressure, combo and whiff cancels (the single "Drive Rush" column before 2026-12-20 was this one). **Caveats:** every character now has 900+ rounds and 41+ players, but one player has 47% of the rounds for Sagat and 43% for Blanka (27-30% for Lily, Dhalsim, Terry, Rashid and Juri), so their rows lean toward that player. Throw presses include throw techs and whiffed throws. Lily's Throw presses read 1.32 on 2026-12-20 and 0.58 now: likely Mexican Typhoon was counted as a throw then and has its own name now (since the 2026-12-24 move-name change), not a change in play. C.Viper's jumps exclude super jumps, which are listed separately under C. Viper; her low All Drive Rushes is real (she spends Drive on the High Jump instead).

| Character | Rounds | Players | Forward jumps | Neutral jumps | Back jumps | Raw Drive Rush | All Drive Rushes | Drive Impact | Drive Parry | Throw presses |
|---|---|---|---|---|---|---|---|---|---|---|
| Cammy | 4327 | 152 | 2.13 | 0.73 | 0.23 | 0.79 | 2.34 | 0.15 | 1.55 | 1.50 |
| Terry | 2799 | 105 | 1.02 | 0.34 | 0.20 | 1.61 | 2.70 | 0.26 | 2.72 | 1.52 |
| Ryu | 2651 | 174 | 1.38 | 0.71 | 0.24 | 1.20 | 2.15 | 0.32 | 2.23 | 1.21 |
| Ken | 2213 | 208 | 0.99 | 0.45 | 0.27 | 1.29 | 2.52 | 0.28 | 2.25 | 1.34 |
| Juri | 2184 | 89 | 1.41 | 0.38 | 0.12 | 1.40 | 2.47 | 0.19 | 2.84 | 1.47 |
| Sagat | 2084 | 75 | 0.72 | 0.39 | 0.21 | 1.43 | 2.34 | 0.23 | 2.56 | 1.10 |
| Luke | 2036 | 129 | 1.08 | 0.51 | 0.19 | 1.63 | 2.94 | 0.15 | 2.81 | 1.31 |
| Blanka | 1958 | 54 | 0.95 | 0.39 | 1.10 | 1.27 | 2.10 | 0.29 | 2.23 | 1.25 |
| Akuma | 1882 | 126 | 1.18 | 0.59 | 0.17 | 1.05 | 2.13 | 0.18 | 1.93 | 1.16 |
| C.Viper | 1771 | 99 | 1.48 | 0.53 | 0.14 | 0.85 | 0.95 | 0.12 | 1.75 | 1.32 |
| Arjun | 1686 | 109 | 1.14 | 0.33 | 0.30 | 1.50 | 2.14 | 0.25 | 2.47 | 0.72 |
| Elena | 1568 | 77 | 0.89 | 0.43 | 0.21 | 1.30 | 2.21 | 0.22 | 2.20 | 1.25 |
| AKI | 1441 | 71 | 1.36 | 0.54 | 0.29 | 2.45 | 2.95 | 0.37 | 3.42 | 1.29 |
| M Bison | 1440 | 101 | 1.01 | 0.65 | 0.48 | 1.42 | 2.37 | 0.18 | 2.50 | 1.54 |
| Mai | 1379 | 79 | 1.06 | 0.46 | 0.32 | 1.29 | 2.13 | 0.18 | 2.42 | 1.41 |
| Kimberly | 1361 | 80 | 1.60 | 0.45 | 0.25 | 1.18 | 2.39 | 0.16 | 2.02 | 1.68 |
| Yasmine | 1359 | 99 | 0.84 | 0.34 | 0.19 | 1.88 | 2.72 | 0.24 | 2.98 | 1.46 |
| Marisa | 1320 | 71 | 1.01 | 0.46 | 0.44 | 1.82 | 2.40 | 0.25 | 2.99 | 0.80 |
| Ingrid | 1318 | 100 | 0.87 | 0.68 | 0.22 | 1.33 | 2.14 | 0.23 | 2.28 | 1.27 |
| Chun-Li | 1197 | 82 | 1.31 | 0.38 | 0.00† | 0.83 | 2.24 | 0.22 | 1.75 | 1.20 |
| Jamie | 1194 | 99 | 2.36 | 0.64 | 0.20 | 1.27 | 2.46 | 0.20 | 2.43 | 1.23 |
| JP | 1161 | 76 | 1.26 | 0.78 | 0.56 | 1.37 | 1.98 | 0.28 | 2.41 | 0.99 |
| Ed | 1149 | 56 | 0.89 | 0.47 | 0.18 | 1.48 | 2.68 | 0.23 | 2.63 | 1.33 |
| Guile | 1142 | 70 | 0.92 | 0.56 | 0.63 | 2.13 | 2.84 | 0.16 | 3.15 | 1.06 |
| E Honda | 1130 | 58 | 0.90 | 1.40 | 0.32 | 1.44 | 2.29 | 0.16 | 2.69 | 0.68 |
| Dee Jay | 1116 | 92 | 1.02 | 0.71 | 0.41 | 1.60 | 2.26 | 0.19 | 2.77 | 1.33 |
| Zangief | 1111 | 86 | 1.79 | 0.49 | 0.29 | 1.70 | 2.69 | 0.32 | 2.94 | 0.52 |
| Dhalsim | 1071 | 62 | 1.02 | 0.89 | 3.72 | 0.87 | 2.01 | 0.22 | 1.88 | 1.14 |
| Alex | 1046 | 90 | 0.97 | 0.43 | 0.16 | 1.20 | 2.32 | 0.28 | 2.22 | 0.49 |
| Rashid | 1022 | 56 | 0.86 | 0.53 | 0.42 | 1.04 | 2.37 | 0.26 | 2.06 | 1.66 |
| Lily | 967 | 41 | 1.05 | 0.75 | 0.27 | 0.99 | 1.81 | 0.21 | 2.31 | 0.58 |
| Manon | 933 | 71 | 0.96 | 0.39 | 0.24 | 0.66 | 2.18 | 0.15 | 1.69 | 0.42 |

Characters with fewer than 9 rounds aren't listed (none on 2026-12-26).

†Chun-Li back jumps read 0.00: likely a usage-labelling gap (found 2026-12-16), not a real habit.

Across the database (without the player), players average about 1.2 forward jumps, 1.3 raw Drive Rushes (2.3 counting cancels) and 2.4 Drive Parries a round; Cammy (2.1) and Jamie (2.4) players jump about twice as often as average, Dhalsim back-jumps about 3.7 times a round. Raw Drive Rush runs highest for AKI (2.5), Guile (2.1), Yasmine (1.9) and Marisa (1.8), lowest for Manon (0.66), Cammy (0.79) and Chun-Li (0.83).

**The player against other Cammys** (the player's 2,202 rounds): about 2.6 forward jumps, 0.43 raw Drive Rushes (2.5 counting cancels) and 1.0 Drive Parries a round, against 2.1, 0.79 (2.3) and 1.55 for the other Cammys (152 players). The player jumps more and parries less than the Cammy norm, and raw Drive Rushes a little over half as often; the player's Drive Rushes counting cancels are about normal.

## Group notes
Notes that apply to several characters. They stay here so every review reads them.

### Fast Drive Rush characters (Juri, Yasmine, Mai, Dee Jay)
- These characters have very fast Drive Rushes, so raw Drive Rush tends to be effective for them and their players use it often. Expect high raw Drive Rush counts and high Drive Parry counts (each raw Drive Rush starts with a Drive Parry tap). Separate parries that went into a Drive Rush (the parries table's "raw drive rush" outcome, or the raw drive rush events) from defensive parries before judging Drive Parry habits.
- Baselines in the data (2026-12-26, raw / all Drive Rushes / Drive Parries a round): Yasmine 1.88 / 2.72 / 2.98, Dee Jay 1.60 / 2.26 / 2.77, Juri 1.40 / 2.47 / 2.84, Mai 1.29 / 2.13 / 2.42, against the cast average 1.33 / 2.33 / 2.37. Yasmine and Dee Jay raw Drive Rush more than average, Juri a little more; Mai players don't. AKI (2.45 raw), Guile (2.13), Yasmine (1.88), Marisa (1.82), Zangief (1.70), Luke (1.63) and Terry (1.61) raw Drive Rush the most.

### Aerial / dive kick characters (Cammy, Jamie, C. Viper)
- **Short dive kick bait:** they can deliberately whiff a dive kick (or Viper's Burn Kick) short, landing in front of the opponent to bait an anti-air attempt (DP, anti-air normal), then punish the whiffed anti-air. A dive kick that lands short and doesn't hit is not automatically a mistake: check what the opponent did next. If they whiffed an anti-air and got punished, it was a bait; if they just walked up and pressed, it was a miss.
- For the defender, the answer to the bait is to block or step back instead of throwing the anti-air early, and to anti-air only dive kicks that will actually reach (see `sf6-dps-and-divekicks-exdojo`).

### Fireball Drive Rush characters (Ken, AKI, Mai, Guile, Ingrid, Chun-Li)
- These characters can throw a fireball (often OD) and Drive Rush behind it to start offense safely. Expect fireball > Drive Rush sequences as a normal way in, not a reckless one; judge whether the opponent had an answer (parry the fireball, Drive Impact, jump) and whether the follow-up was gapped.
- **Juri, to a lesser degree:** with a stocked Fuhajin she can start offense behind the fireball, but she usually walks behind it rather than Drive Rushing.

### Grapplers (Zangief, Manon, Lily)
- **Zangief's safe jumps need +43 (satorha, confirmed by the player 2026-12-16):** one frame longer jump squat (`sf6-coach-shog`, "Safe jumps").
- (suggested) Their threat is the command grab; count command grabs separately from normal throws when judging throw habits.

## Character files
One file per character in `skill-refs\sf6-character-notes\` (mirror: the skill's `references/` folder). In a review read only the files for the two characters in the set; in a report or answer, only the subject's. Characters without a file have no notes yet beyond the baselines and group notes.

- **A.K.I.**: `aki.md`
- **Arjun**: `arjun.md`
- **Blanka**: `blanka.md`
- **C. Viper**: `c-viper.md`
- **Cammy**: `cammy.md`
- **Chun-Li**: `chun-li.md`
- **Dhalsim**: `dhalsim.md`
- **E. Honda**: `e-honda.md`
- **Ed**: `ed.md`
- **Elena**: `elena.md`
- **Guile**: `guile.md`
- **Jamie**: `jamie.md`
- **Juri**: `juri.md`
- **Ken**: `ken.md`
- **Mai**: `mai.md`
- **Manon**: `manon.md`
- **Marisa**: `marisa.md`
- **Rekkas and rekka-like follow-ups** (cross-character: Jamie, Yasmine, E. Honda, Arjun, Sagat, Ken): `rekkas.md`
- **Meaty links** (cross-character: Cammy, Luke, Rashid, Elena, Chun-Li, M. Bison, Ryu): `meaty-links.md`
- **Meaty links** (cross-character: Cammy, Luke, Rashid, Elena, Chun-Li, M. Bison, Ryu): `meaty-links.md`
- **Ryu**: `ryu.md`
- **Terry**: `terry.md`
- **JP**: no file. (suggested) Zoner: high neutral jumps, Drive Impact use above average, high special counts.
- **M. Bison**: no file. Scissor Kicks are about -3 to -5 on block depending on spacing, but the Bison player usually knows the spacing better than the defender (coach the player Theory #3).
- **Yasmine, Sagat**: no file; their rekka-like moves are in `rekkas.md`.
