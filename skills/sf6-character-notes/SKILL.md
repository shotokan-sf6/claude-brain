---
name: "sf6-character-notes"
description: "Character baselines (jumps, Drive Rush, parries, throws a round) and per-character notes, so habits are judged against the character's normal. Every review: read the core, then only the two characters' files."
---

# SF6 character notes

What is a habit for one character is a game plan for another. A Ryu jumping 5 times a round is probably a weakness; a Cammy jumping 5 times a round is close to normal, because her dive kick gives her a strong aerial game. Before calling a rate high or low, compare it with what that character usually does.

The player adds and corrects notes here by hand. Claude suggests new ones when a review shows something character-specific, marked **(suggested)** until the player confirms or edits them. Kit facts (frame data, what's unsafe) still come from the SuperCombo wiki at review time; these notes are about how characters are played.

## How to use it in a review
0. Read this core, then only the character files for the two characters in the set (list at the end; split 2026-12-18, T-100).
1. For each player, compare their per-round rates (jumps, Drive Rushes, Drive Parries, Drive Impacts, throws, specials) with **both** the all-character average and their character's baseline below.
2. Only call something a habit or leak when it is unusual **for that character**, or when it is normal for the character but is being punished in this set.
3. Say which baseline you used and how big its sample is. Small samples (under about 20 rounds, or one player) are a hint, not a norm.
4. When a review shows a new character-specific pattern, suggest a note for this file.

## Baselines from sf6.db (2026-12-10, without the player)
Per round, every player of that character in the database **except the configured player **, so a character they play isn't described by their own habits: 19,890 rounds. Recompute with `tools\character_baselines.py DB` (`--include-player` to include them). **Caveats:** characters with under about 300 rounds or 25 players (Lily, Dhalsim, JP, Zangief) are a hint, not a norm; E. Honda, Rashid and Marisa are dominated by one notable player each (Hamad, JBJB, Lazyboredom; overnight queue 2026-12-10). Throw presses include throw techs and whiffed throws. C.Viper and Chun-Li rows updated 2026-12-16 (super-jump build): Drive Rush is now counted for both; C.Viper's jumps exclude super jumps, which are listed separately under C. Viper. **Drive Rush column (2026-12-18, T-141 open):** it doesn't match raw Drive Rush (Terry 2.7 here against 1.71 raw a round in game_stats, Sagat 2.95 against 1.81); it likely counts every Drive Rush, cancels included. Until T-141 fixes it, compare a player's raw Drive Rushes with sf6.db `game_stats.raw_drive_rush` per round for the character, not this column.

| Character | Rounds | Players | Forward jumps | Neutral jumps | Back jumps | Drive Rush | Drive Impact | Drive Parry | Throw presses |
|---|---|---|---|---|---|---|---|---|---|
| Cammy | 1602 | 71 | 2.12 | 0.60 | 0.21 | 2.24 | 0.13 | 1.46 | 1.74 |
| Ryu | 1473 | 78 | 1.38 | 0.66 | 0.22 | 2.15 | 0.24 | 2.37 | 1.19 |
| Luke | 1291 | 48 | 1.12 | 0.46 | 0.17 | 3.01 | 0.14 | 2.96 | 1.36 |
| Akuma | 985 | 48 | 1.06 | 0.50 | 0.10 | 2.21 | 0.14 | 1.85 | 1.32 |
| Juri | 978 | 39 | 1.02 | 0.27 | 0.08 | 2.45 | 0.13 | 2.49 | 1.71 |
| Arjun | 970 | 63 | 1.12 | 0.29 | 0.27 | 2.05 | 0.21 | 2.40 | 0.75 |
| Terry | 909 | 49 | 0.87 | 0.31 | 0.17 | 2.70 | 0.15 | 2.30 | 1.58 |
| AKI | 893 | 33 | 0.98 | 0.41 | 0.17 | 2.89 | 0.25 | 3.43 | 1.43 |
| C.Viper | 1,156 | 75 | 1.54 | 0.43 | 0.14 | 0.96 | 0.12 | 1.82 | 1.43 |
| Blanka | 862 | 29 | 0.95 | 0.41 | 1.08 | 2.09 | 0.21 | 2.24 | 1.53 |
| Mai | 796 | 42 | 0.95 | 0.34 | 0.27 | 2.13 | 0.12 | 2.43 | 1.48 |
| Kimberly | 685 | 37 | 1.46 | 0.40 | 0.15 | 2.51 | 0.10 | 1.83 | 1.68 |
| Elena | 659 | 31 | 0.86 | 0.31 | 0.14 | 2.10 | 0.20 | 2.18 | 1.23 |
| Ken | 589 | 63 | 0.79 | 0.38 | 0.15 | 2.60 | 0.23 | 2.43 | 1.54 |
| Chun-Li | 542 | 29 | 1.01 | 0.30 | 0.00† | 2.19 | 0.23 | 1.53 | 1.48 |
| Alex | 534 | 41 | 0.77 | 0.24 | 0.12 | 2.33 | 0.18 | 2.29 | 0.59 |
| Sagat | 510 | 33 | 0.71 | 0.40 | 0.16 | 2.95 | 0.14 | 2.97 | 1.34 |
| Yasmine | 471 | 36 | 0.54 | 0.31 | 0.16 | 2.67 | 0.20 | 2.61 | 1.66 |
| Ingrid | 361 | 44 | 0.76 | 0.59 | 0.22 | 2.29 | 0.13 | 2.59 | 1.65 |
| Marisa | 350 | 24 | 0.81 | 0.26 | 0.33 | 2.53 | 0.16 | 3.02 | 1.07 |
| M Bison | 349 | 38 | 0.81 | 0.53 | 0.46 | 2.21 | 0.15 | 2.15 | 1.57 |
| Guile | 342 | 32 | 0.72 | 0.73 | 0.62 | 2.80 | 0.14 | 3.23 | 0.90 |
| Jamie | 339 | 41 | 2.52 | 0.40 | 0.14 | 2.20 | 0.13 | 2.38 | 1.47 |
| Ed | 333 | 23 | 0.95 | 0.36 | 0.13 | 2.45 | 0.12 | 2.78 | 1.28 |
| Manon | 328 | 37 | 1.12 | 0.36 | 0.20 | 2.07 | 0.20 | 1.66 | 0.80 |
| E Honda | 327 | 18 | 1.02 | 1.14 | 0.38 | 1.67 | 0.17 | 2.20 | 0.77 |
| Dee Jay | 324 | 41 | 0.78 | 0.48 | 0.25 | 2.18 | 0.15 | 2.76 | 1.25 |
| Rashid | 288 | 23 | 0.80 | 0.45 | 0.31 | 2.66 | 0.19 | 2.66 | 1.81 |
| Zangief | 263 | 39 | 1.56 | 0.38 | 0.25 | 2.24 | 0.41 | 2.63 | 0.76 |
| JP | 254 | 37 | 1.20 | 0.66 | 0.27 | 2.05 | 0.25 | 2.27 | 1.27 |
| Dhalsim | 222 | 31 | 0.88 | 0.84 | 4.08 | 1.96 | 0.09 | 2.10 | 1.28 |
| Lily | 187 | 24 | 0.98 | 0.83 | 0.22 | 1.71 | 0.23 | 2.33 | 1.33 |

Characters with fewer than 9 rounds aren't listed (the newest character, char_33, isn't named in the analyzer yet).

†Chun-Li back jumps read 0.00: likely a usage-labelling gap (found 2026-12-16), not a real habit.

Across the database (without the player), players average about 1.14 forward jumps, 2.2 Drive Rushes and 2.3 Drive Parries a round; Cammy (2.1) and Jamie (2.5) players jump about twice as often as average, Dhalsim back-jumps about 4 times a round.

**The player against other Cammys** (their 1,041 rounds): about 2.7 forward jumps, 2.5 Drive Rushes and 1.1 Drive Parries a round, against 2.1, 2.2 and 1.5 for the other Cammys (71 players). They jump more and parries less than the Cammy norm; their Drive Rush rate is now about normal.

## Group notes
Notes that apply to several characters. They stay here so every review reads them.

### Fast Drive Rush characters (Juri, Yasmine, Mai, Dee Jay)
- These characters have very fast Drive Rushes, so raw Drive Rush tends to be effective for them and their players use it often. Expect high raw Drive Rush counts and high Drive Parry counts (each raw Drive Rush starts with a Drive Parry tap). Separate parries that went into a Drive Rush (the parries table's "raw drive rush" outcome, or the raw drive rush events) from defensive parries before judging Drive Parry habits.
- Baselines in the data fit this (2026-12-10): Yasmine (about 2.7 Drive Rush and 2.6 Drive Parry a round), Juri (2.5 and 2.5), Dee Jay (2.2 and 2.8), Mai (2.1 and 2.4). With more data the gap to the cast average (2.2 and 2.3) is smaller than it first looked; Luke (3.0 and 3.0), Sagat (3.0 and 3.0) and A.K.I. (2.9 and 3.4) rush and parry as much or more.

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
- **Ryu**: `ryu.md`
- **Terry**: `terry.md`
- **JP**: no file. (suggested) Zoner: high neutral jumps, Drive Impact use above average, high special counts.
- **M. Bison**: no file. Scissor Kicks are about -3 to -5 on block depending on spacing, but the Bison player usually knows the spacing better than the defender (coach the player Theory #3).
- **Yasmine, Sagat**: no file; their rekka-like moves are in `rekkas.md`.
