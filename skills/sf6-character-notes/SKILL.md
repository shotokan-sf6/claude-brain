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

## Baselines from sf6.db (2026-12-20, without the player)
Per round, every player of that character in the database **except the configured player **, so a character they play isn't described by their own habits: 33,451 rounds, 1,791 players. Recompute with `tools\character_baselines.py DB` (`--include-player` to include them). **Drive Rush has two columns (T-141):** **Raw Drive Rush** is sf6.db `game_stats.raw_drive_rush` (from neutral, 1 bar; Drive Parry > Drive Rush counts as raw), the one to compare a player's raw Drive Rushes with; **All Drive Rushes** is every Drive Rush start, raw plus pressure, combo and whiff cancels (the single "Drive Rush" column before 2026-12-20 was this one). **Caveats:** every character now has 500+ rounds and 29+ players, but one player has 40% or more of the rounds for Lily, Blanka, Dhalsim and Rashid (about a third for Sagat, AKI, Dee Jay and Marisa), so their rows lean toward that player. Throw presses include throw techs and whiffed throws. C.Viper's jumps exclude super jumps, which are listed separately under C. Viper; her low All Drive Rushes is real (she spends Drive on the High Jump instead).

| Character | Rounds | Players | Forward jumps | Neutral jumps | Back jumps | Raw Drive Rush | All Drive Rushes | Drive Impact | Drive Parry | Throw presses |
|---|---|---|---|---|---|---|---|---|---|---|
| Cammy | 3215 | 110 | 2.12 | 0.75 | 0.19 | 0.77 | 2.31 | 0.14 | 1.50 | 1.57 |
| Ryu | 2059 | 113 | 1.30 | 0.63 | 0.22 | 1.25 | 2.22 | 0.26 | 2.34 | 1.17 |
| Luke | 1645 | 90 | 1.07 | 0.48 | 0.18 | 1.67 | 2.96 | 0.14 | 2.86 | 1.31 |
| Blanka | 1611 | 40 | 0.95 | 0.36 | 1.08 | 1.32 | 2.15 | 0.27 | 2.26 | 1.27 |
| Sagat | 1353 | 51 | 0.66 | 0.39 | 0.20 | 1.55 | 2.59 | 0.18 | 2.68 | 1.14 |
| Terry | 1352 | 68 | 0.92 | 0.34 | 0.22 | 1.71 | 2.77 | 0.15 | 2.48 | 1.36 |
| Juri | 1265 | 52 | 1.11 | 0.33 | 0.10 | 1.28 | 2.42 | 0.14 | 2.49 | 1.50 |
| Akuma | 1222 | 71 | 1.12 | 0.52 | 0.14 | 1.02 | 2.21 | 0.17 | 1.90 | 1.22 |
| C.Viper | 1207 | 83 | 1.52 | 0.45 | 0.15 | 0.86 | 0.96 | 0.13 | 1.82 | 1.31 |
| Ken | 1184 | 118 | 0.81 | 0.40 | 0.20 | 1.33 | 2.54 | 0.23 | 2.23 | 1.34 |
| Arjun | 1159 | 83 | 1.15 | 0.32 | 0.32 | 1.47 | 2.10 | 0.23 | 2.44 | 0.68 |
| Elena | 1140 | 47 | 0.83 | 0.30 | 0.19 | 1.22 | 2.19 | 0.17 | 2.10 | 1.18 |
| AKI | 1039 | 46 | 1.00 | 0.46 | 0.23 | 2.48 | 2.93 | 0.27 | 3.44 | 1.27 |
| Mai | 1015 | 57 | 0.94 | 0.39 | 0.26 | 1.29 | 2.15 | 0.15 | 2.35 | 1.39 |
| Marisa | 956 | 48 | 0.86 | 0.37 | 0.35 | 1.99 | 2.66 | 0.14 | 3.24 | 0.77 |
| M Bison | 923 | 65 | 0.92 | 0.51 | 0.41 | 1.45 | 2.46 | 0.17 | 2.43 | 1.57 |
| Kimberly | 853 | 55 | 1.59 | 0.44 | 0.22 | 1.19 | 2.45 | 0.14 | 1.94 | 1.69 |
| Chun-Li | 813 | 49 | 1.17 | 0.36 | 0.00† | 0.77 | 2.22 | 0.20 | 1.59 | 1.21 |
| Jamie | 764 | 65 | 2.40 | 0.47 | 0.18 | 1.19 | 2.39 | 0.13 | 2.30 | 1.26 |
| JP | 754 | 58 | 1.18 | 0.77 | 0.51 | 1.41 | 2.05 | 0.26 | 2.43 | 1.02 |
| Dee Jay | 751 | 59 | 0.90 | 0.66 | 0.43 | 1.61 | 2.26 | 0.14 | 2.84 | 1.42 |
| Ed | 720 | 36 | 0.78 | 0.38 | 0.16 | 1.39 | 2.67 | 0.16 | 2.67 | 1.38 |
| E Honda | 704 | 32 | 0.86 | 1.43 | 0.32 | 1.41 | 2.20 | 0.15 | 2.72 | 0.66 |
| Guile | 700 | 50 | 0.86 | 0.61 | 0.58 | 2.03 | 2.66 | 0.16 | 3.07 | 0.99 |
| Yasmine | 694 | 53 | 0.63 | 0.37 | 0.22 | 1.68 | 2.68 | 0.22 | 2.62 | 1.52 |
| Dhalsim | 680 | 47 | 1.01 | 0.74 | 3.59 | 0.87 | 2.01 | 0.14 | 1.86 | 1.09 |
| Alex | 662 | 58 | 0.82 | 0.31 | 0.15 | 1.14 | 2.32 | 0.23 | 2.25 | 0.47 |
| Zangief | 651 | 54 | 1.51 | 0.37 | 0.27 | 1.61 | 2.60 | 0.27 | 2.76 | 0.49 |
| Ingrid | 642 | 64 | 0.77 | 0.67 | 0.26 | 1.33 | 2.21 | 0.16 | 2.40 | 1.34 |
| Rashid | 631 | 38 | 0.77 | 0.58 | 0.35 | 1.05 | 2.39 | 0.31 | 2.06 | 1.68 |
| Lily | 551 | 29 | 1.07 | 0.76 | 0.26 | 1.03 | 1.85 | 0.22 | 2.28 | 1.32 |
| Manon | 536 | 53 | 1.02 | 0.41 | 0.27 | 0.73 | 2.12 | 0.16 | 1.75 | 0.46 |

Characters with fewer than 9 rounds aren't listed (none on 2026-12-20).

†Chun-Li back jumps read 0.00: likely a usage-labelling gap (found 2026-12-16), not a real habit.

Across the database (without the player), players average about 1.15 forward jumps, 1.3 raw Drive Rushes (2.3 counting cancels) and 2.3 Drive Parries a round; Cammy (2.1) and Jamie (2.4) players jump about twice as often as average, Dhalsim back-jumps about 3.6 times a round. Raw Drive Rush runs highest for AKI (2.5), Guile (2.0) and Marisa (2.0), lowest for Manon, Cammy and Chun-Li (about 0.75).

**The player against other Cammys** (their 1,773 rounds): about 2.6 forward jumps, 0.43 raw Drive Rushes (2.5 counting cancels) and 1.0 Drive Parries a round, against 2.1, 0.77 (2.3) and 1.5 for the other Cammys (110 players). They jump more and parries less than the Cammy norm, and raw Drive Rushes a little over half as often; their Drive Rushes counting cancels are about normal.

## Group notes
Notes that apply to several characters. They stay here so every review reads them.

### Fast Drive Rush characters (Juri, Yasmine, Mai, Dee Jay)
- These characters have very fast Drive Rushes, so raw Drive Rush tends to be effective for them and their players use it often. Expect high raw Drive Rush counts and high Drive Parry counts (each raw Drive Rush starts with a Drive Parry tap). Separate parries that went into a Drive Rush (the parries table's "raw drive rush" outcome, or the raw drive rush events) from defensive parries before judging Drive Parry habits.
- Baselines in the data (2026-12-20, raw / all Drive Rushes / Drive Parries a round): Yasmine 1.68 / 2.68 / 2.62, Dee Jay 1.61 / 2.26 / 2.84, Juri 1.28 / 2.42 / 2.49, Mai 1.29 / 2.15 / 2.35, against the cast average 1.32 / 2.34 / 2.33. Yasmine and Dee Jay raw Drive Rush more than average; Juri and Mai players don't, their high All count comes from cancels. AKI (2.48 raw), Guile (2.03), Marisa (1.99), Terry (1.71) and Luke (1.67) raw Drive Rush the most.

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
- **Ryu**: `ryu.md`
- **Terry**: `terry.md`
- **JP**: no file. (suggested) Zoner: high neutral jumps, Drive Impact use above average, high special counts.
- **M. Bison**: no file. Scissor Kicks are about -3 to -5 on block depending on spacing, but the Bison player usually knows the spacing better than the defender (coach the player Theory #3).
- **Yasmine, Sagat**: no file; their rekka-like moves are in `rekkas.md`.
