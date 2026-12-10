---
name: "sf6-character-notes"
description: "Character-specific SF6 notes and baselines (how often each character jumps, Drive Rushes, parries, throws) so replay reviews judge a player's habits against what is normal for their character. Load during every SF6 replay review."
---

# SF6 character notes

> **Installed skills only.** This plugin ships the analysis, prediction, dashboard, glossary, character notes, Drive efficiency, Juzzy and Maj skills, and .shog's coaching rules as an example. Other coaching skills named in this text (E.X. Dojo, Coosco, DoctaAfrikan) aren't included: load them only if the player has installed them, otherwise skip those checks.


What is a habit for one character is a game plan for another. A Ryu jumping 5 times a round is probably a weakness; a Cammy jumping 5 times a round is close to normal, because her dive kick gives her a strong aerial game. Before calling a rate high or low, compare it with what that character usually does.

The player adds and corrects notes here by hand. Claude suggests new ones when a review shows something character-specific, marked **(suggested)** until the player confirms or edits them. Kit facts (frame data, what's unsafe) still come from the SuperCombo wiki at review time; these notes are about how characters are played.

## How to use it in a review
1. For each player, compare their per-round rates (jumps, Drive Rushes, Drive Parries, Drive Impacts, throws, specials) with **both** the all-character average and their character's baseline below.
2. Only call something a habit or leak when it is unusual **for that character**, or when it is normal for the character but is being punished in this set.
3. Say which baseline you used and how big its sample is. Small samples (under about 20 rounds, or one player) are a hint, not a norm.
4. When a review shows a new character-specific pattern, suggest a note for this file.

## Baselines from sf6.db (2026-12-10, without .shog)
Per round, every player of that character in the database **except the configured player (.shog)**, so a character he plays isn't described by his own habits: 19,890 rounds. Recompute with `tools\character_baselines.py DB` (`--include-player` to include him). **Caveats:** characters with under about 300 rounds or 25 players (Lily, Dhalsim, JP, Zangief) are a hint, not a norm; E. Honda, Rashid and Marisa are dominated by one notable player each (Hamad, JBJB, Lazyboredom; overnight queue 2026-12-10). Throw presses include throw techs and whiffed throws. *C.Viper and Chun-Li: Drive Rush isn't labelled for them yet (0.00), and C.Viper's jumps are mostly super jumps (not counted), so those cells are unreliable.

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
| C.Viper* | 874 | 55 | 1.43 | 0.39 | 0.13 | 0.00* | 0.13 | 1.84 | 1.47 |
| Blanka | 862 | 29 | 0.95 | 0.41 | 1.08 | 2.09 | 0.21 | 2.24 | 1.53 |
| Mai | 796 | 42 | 0.95 | 0.34 | 0.27 | 2.13 | 0.12 | 2.43 | 1.48 |
| Kimberly | 685 | 37 | 1.46 | 0.40 | 0.15 | 2.51 | 0.10 | 1.83 | 1.68 |
| Elena | 659 | 31 | 0.86 | 0.31 | 0.14 | 2.10 | 0.20 | 2.18 | 1.23 |
| Ken | 589 | 63 | 0.79 | 0.38 | 0.15 | 2.60 | 0.23 | 2.43 | 1.54 |
| Chun-Li* | 542 | 29 | 1.01 | 0.30 | 0.00 | 0.00* | 0.23 | 1.53 | 1.48 |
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

Across the database (without .shog), players average about 1.14 forward jumps, 2.2 Drive Rushes and 2.3 Drive Parries a round; Cammy (2.1) and Jamie (2.5) players jump about twice as often as average, Dhalsim back-jumps about 4 times a round.

**.shog against other Cammys** (his 1,041 rounds): about 2.7 forward jumps, 2.5 Drive Rushes and 1.1 Drive Parries a round, against 2.1, 2.2 and 1.5 for the other Cammys (71 players). He jumps more and parries less than the Cammy norm; his Drive Rush rate is now about normal.

## Character notes

### Cammy
- **Buttons by use case (the player, 2026-12-04):**
  - **Oki and pressure:** 2HP is plus on block and leads to big reward, but it's slow and not cancelable, so it's better in oki and pressure than in neutral. 4MP is cancelable but short range, so it's mostly a pressure button.
  - **Range control (long pokes):** 5MK and 5HK. They don't get much damage reward, but they let Cammy dictate space.
  - **Defensive / whiff punish:** 2MP keeps people from walking in, and its long reach makes it a whiff punish.
  - **Offense starter:** 2MK starts pressure through pressure Drive Rush cancels and catches people standing or walking.
  - **Counter-hit checks and offense:** 5LP and 2LP counter-hit the opponent's slower buttons and are used in oki, pressure and offense.
  - **Anti-air:** Cannon Spike (DP) is the main one. 4HK is weak on anti-air invulnerability but leads to large conversions (SA3, or medium into light Cannon Spike in the corner).
- **Strong aerial game:** Cannon Strike (dive kick) from forward jumps makes jumping part of her neutral, not a leak by itself. Baseline is about 2.1 forward jumps a round (other Cammys, 2026-12-10; .shog about 2.7). Judge her jumps by what they were meant to land on and the dive kick's height and spacing, not by the count.
- (suggested) Her dive kick works as a whiff punish over mid-range buttons (see coach DoctaAfrikan's "scam artist" notes). A defender who keeps pressing 2MK at her jump range is the leak, not her jumping.
- (suggested) Spiral Arrow is very minus on block: on wake-up it's almost always an input error (coach .shog's wake-up rule).
- **Low Drive Parry count:** about 1.5 a round for other Cammys (.shog about 1.1), against about 2.3 across all characters. Cammy's raw Drive Rush is on the weaker side of the cast, so fewer raw Drive Rushes start with a Drive Parry tap; .shog's lower number is partly his own habit.

### Juri
- (suggested) Fuha stocks (Fuhajin) are a resource: judge where and when she stocks (full screen or after a knockdown vs inside the opponent's range), not just how many.
- **Fast Drive Rush:** Juri's Drive Rush is very fast, so raw Drive Rush is an effective tool for her and Juri players use it a lot. Her high Drive Parry count (about 2.5 a round) mostly comes from this: a raw Drive Rush is started with a Drive Parry tap, so many of those "parries" are really Drive Rush starts, not defensive parries.

### Fast Drive Rush characters (Juri, Yasmine, Mai, Dee Jay)
- These characters have very fast Drive Rushes, so raw Drive Rush tends to be effective for them and their players use it often. Expect high raw Drive Rush counts and high Drive Parry counts (each raw Drive Rush starts with a Drive Parry tap). Separate parries that went into a Drive Rush (the parries table's "raw drive rush" outcome, or the raw drive rush events) from defensive parries before judging Drive Parry habits.
- Baselines in the data fit this (2026-12-10): Yasmine (about 2.7 Drive Rush and 2.6 Drive Parry a round), Juri (2.5 and 2.5), Dee Jay (2.2 and 2.8), Mai (2.1 and 2.4). With more data the gap to the cast average (2.2 and 2.3) is smaller than it first looked; Luke (3.0 and 3.0), Sagat (3.0 and 3.0) and A.K.I. (2.9 and 3.4) rush and parry as much or more.

### Aerial / dive kick characters (Cammy, Jamie, C. Viper)
- **Short dive kick bait:** they can deliberately whiff a dive kick (or Viper's Burn Kick) short, landing in front of the opponent to bait an anti-air attempt (DP, anti-air normal), then punish the whiffed anti-air. A dive kick that lands short and doesn't hit is not automatically a mistake: check what the opponent did next. If they whiffed an anti-air and got punished, it was a bait; if they just walked up and pressed, it was a miss.
- For the defender, the answer to the bait is to block or step back instead of throwing the anti-air early, and to anti-air only dive kicks that will actually reach (see `sf6-dps-and-divekicks-exdojo`).

### Fireball Drive Rush characters (Ken, AKI, Mai, Guile, Ingrid, Chun-Li)
- These characters can throw a fireball (often OD) and Drive Rush behind it to start offense safely. Expect fireball > Drive Rush sequences as a normal way in, not a reckless one; judge whether the opponent had an answer (parry the fireball, Drive Impact, jump) and whether the follow-up was gapped.
- **Juri, to a lesser degree:** with a stocked Fuhajin she can start offense behind the fireball, but she usually walks behind it rather than Drive Rushing.

### A.K.I.
Added 2026-11-26 from 20 Broski sets (about 2,000 MR) and 15 Zastorial sets (about 1,530 MR). Marked (suggested) until the player confirms.
- **Move names (checked against SuperCombo inputs, 2026-11-26):**
    - 2PP Sinister Slide (the analyzer's old "Snake Step (Akidako)"), with these follow-ups: ~P Venomous Fang (fireball skip), ~K Heel Strike (kicks), ~LPLK Entrapment (command grab). She can also cancel the stance without a follow-up (the player, 2026-11-27).
    - **Rule (the player, 2026-11-27):** when a review suggests Sinister Slide for an A.K.I., always say which ending to use (Venomous Fang, Heel Strike, Entrapment or the stance cancel) and why, e.g. Venomous Fang to go under a fireball or Entrapment against someone crouch-blocking. Never write just "use Sinister Slide".
    - 236K Snake Step (the old "Cruel Fate (Jakeiko)").
    - 214K Cruel Fate (Kyosyutotu).
    - 214LP Nightshade Pulse, ~6P Nightshade Chaser; 214MP Orchid Spring; 214HP Toxic Wreath.
    - j.2HP Gong Fu; 3MP Pu Lao.
    - Supers: SA1 Deadly Implication, SA2 Tainted Talons, SA3 Claws of Ya Zi.
    - Treat "Snake Step" in reviews before this date as Sinister Slide.
- (suggested) **Throws are the win condition at high level.** Broski: throws 24.6% of his damage, 1.6 a round. He threw again right after a throw 80 times in 20 sets (Zastorial: 0.7 throws a round, 8.9% of damage, 13 repeats). The shimmy (a delayed 5HK / 2LP / 5LP / 2MK on the tech or throw attempt) made 538 damage a round. Count throw-after-throw and shimmy counter-hits when reviewing an A.K.I.
- **Her fireball is not a standard fireball (the player, 2026-11-27).** A.K.I. has only two fireballs: light Nightshade Pulse (214LP) and OD (214PP). The medium and heavy versions (214MP Orchid Spring, 214HP Toxic Wreath) aren't traditional fireballs, so the usual light / medium / heavy fireball rules (`sf6-fireball-101-exdojo`: light to react, heavy to force a commitment and end your turn) don't apply to her.
    - **Slow startup:** the light fireball takes 52f to come out and the OD one 44f. That makes them easier than most fireballs to perfect parry or jump over on reaction (Structure note #2: well past the 12-15f reaction window), so a defender who just blocks them is giving up an answer.
    - **What it's for:** starting offense. She uses it for fireball Drive Rush, or walks or dashes in behind it to start pressure. Judge her fireballs by what she does behind them, not as zoning.
- (suggested) **Fireball volume:** high-level A.K.I. throws about 4 Nightshade Pulses a round (Broski 4.3, Zastorial 1.9). Fireball Drive Rush nets about +280 to +330 per use. Its follow-up after the first blocked button should be a low or a throw; a second mid strike lost 470 on average (Zastorial).
- (suggested) **Pressure Drive Rush off blocked 5HK / 5MP** into a throw, 3MP or delayed 5LK: Broski 0.39 a round, Zastorial 0.03. 3MP opened crouch-blockers in the captures (*likely* an overhead; check the wiki's Guard column).
- (suggested) **Sinister Slide goes under projectiles:** Hadoken, Tiger Shot, Breathing Ring, Sun Shot (Broski: 14,366 vs Arjun). Entrapment beats crouch-blocking (Zastorial 6.5% of his damage; the A.K.I. mirror took 12,896 off Broski with it). Drive Rush and Drive Impact catch a predictable slide.
- (suggested) **Weaknesses opponents exploited:**
    - Serpent Lash used as a poke gets jumped (Sagat, Manon, Alex, the mirror) or counter-hit by long pokes. It works as a whiff punish.
    - Jumping into dedicated anti-airs: Bison 2HP, Tiger Uppercut, Modern Ken Shoryuken.
    - Pressing after the turn ends (Asahi's Mai swept Broski this way).
    - Walk-in throws.
    - Neutral jumps: Zastorial 2.2 a round vs Broski 1.2.
- (suggested) **Baselines per round** (Broski / Zastorial): raw Drive Rush 3.2 / 2.4, Drive Parry 4.0 / 3.1, Drive Impact 0.17 / 0.40, counter hits 1.65 / 2.12, anti-airs 0.8 / 0.8, burnouts 0.20 / 0.13, super bars spent 0.79 / 0.46.

### C. Viper
- **Aerial character, like Cammy:** her Burn Kick gives her a strong air game, so frequent jumps are part of her game plan rather than a leak by themselves. Judge the jumps by what they were meant to land on and how the Burn Kicks were spaced. (Baseline: too few rounds in the database so far.)

### Terry
- (suggested) Few jumps (about 0.6 forward a round): Terry players stay grounded.
- (suggested) Burning Knuckle, Power Charge, Crack Shoot and Quick Burn are committal; many are punishable on block. Count blocked specials as a separate leak from neutral pressing.
- (suggested) Rising Tackle (charge) is his invincible reversal; Buster Wolf is a super reversal option.

### Guile
- (suggested) Neutral and back jumps are high (about 1.8 and 1.2 a round) because they keep charge; they are not a leak by themselves. Forward jumps are low.
- (suggested) Special counts are naturally high (Sonic Booms). Judge boom spacing and recovery, not count.

### Dhalsim
- (suggested) Back jumps and floating are part of his zoning (about 4 back jumps a round). High special counts are normal.

### Blanka
- (suggested) Blanka Balls are unsafe at many spacings; the analyzer labels the bounce "Backstep Rolling". Back jumps are higher than most.

### Ken
- **Aggressive by design:** Ken has a strong fireball Drive Rush (an OD fireball with a Drive Rush behind it starts offense safely) and a good raw Drive Rush (Drive Rush jab is a frequent tool). A high Drive Rush rate (about 2.8 a round) is normal for him; judge whether the rushes are checked.
- His Drive Impact rate in the data (about 0.4 a round, among the highest) is more likely the habits of the few Ken players reviewed than something about the character. Don't treat it as a Ken norm.

### JP
- (suggested) Zoner: high neutral jumps, Drive Impact use above average, high special counts.

### Marisa
- (suggested) High Drive Parry rate (about 2.9 a round across 6 players). BadTango (2026-11-24) parried far less (about 1.6 a round), so it varies by player.
- **Gladius (236P) armor loses to lows**, in every version: L/M/H, OD (236PP) and charged (SuperCombo notes, checked 2026-11-24). Answer it with a low (Cammy's 2MK or 2LK), not a mid button or a dive kick, which the armor absorbs. Uncharged Gladius is -5 on block (punishable); charged is +4. In the BadTango set Gladius started 12 hits for 23,480 and its armor absorbed 11 of .shog's hits (4 dive kicks, a j.HP, 6 mids). The replay had no low into an OD Gladius, so the OD case rests on the wiki.
- **Scutum (214K) counter-throw** (214K~LPLK: 8+5f, 2,500, 2,875 on Punish Counter) catches anything that lands in front of her without attacking. Cammy's Hooligan > Silent Step was grabbed 4 times out of 4 (video-checked). Scutum's armor doesn't cover the lower body, so against it end Hooligan with Razor's Edge Slicer (a low, +2 on block) or don't follow up.
- Charged normals are plus on block (5[HP] +5, 4[HP] +4, 6[HK] +3): block after the long glow instead of pressing.

### Jamie
- (suggested) Jumps a lot (about 2.3 forward a round) and has a dive kick; treat jumps like Cammy's.

### Ryu
- (suggested) A grounded fireball and Shoryuken character: around 1.0 forward jumps a round in limited data. A Ryu jumping far more than that is probably a weakness.
- **Buttons by use case (the player, 2026-12-04; evidence from Paladin's and Shuto's captured presses and wiki frame data):**
  - **Counter-hit checks, oki and pressure:** 5LP, 2LP, 2LK (4-5f, chain-cancelable). 5MP also belongs here: it's stubby, so it's a short-range pressure button (6f, +7 on hit, target combo), not an anti-walk-in tool.
  - **Range control / probing:** 5LK (5f, cancelable, -4, rarely punished) and 5MK (9f, -4; fine when spaced at the tip).
  - **Anti walk-in / whiff punish:** 2MP (6f, cancelable, 0 on block, +5 on hit; catches forward walks).
  - **Offense starter:** 2MK (8f, Drive Rush cancel; -6 on block, so the reward is the cancel).
  - **Counter-poke / punish starter:** 5HP (10f, -2 on block, cancelable with a target combo; beats walk-up throws and 2MK).
  - **Poke / space control with big reward:** 3HK. Every hit can be followed with Air Tatsumaki. "Launcher" is technically right, but players don't usually call it that.
  - **Whiff punish for a knockdown:** 2HK (9f, knockdown, -12 on block).
  - **High-damage punish starter:** 5HK, more than a frame trap.
  - **Frame trap / pressure:** 6HP is an excellent frame trap and pressure tool (+3 on block, wiki).
  - **Combo / punish filler:** 4HP (7f, cancelable, -13 on block).
  - **Anti-air:** Shoryuken (heavy Shoryuken > SA3 with bars) is the higher-reward choice; 2HP is the normal anti-air (9f, cancelable).
  - **Fireball / neutral control:** Hadoken, OD Hadoken.
- **5MK is a fine poke on block (the player, 2026-12-04).** It's -4 on block (wiki), but spaced out at its tip it isn't punishable. Don't call a blocked 5MK at poke range a leak; only a 5MK blocked up close is a problem.
- **5LK is a good poke button, not Ryu's longest (the player, 2026-12-04).** Fast (5f, wiki), and the notable Ryu Paladin's most-used neutral button (about 0.5 a round at poke range, rarely punished; also pressed just outside reach to stake out space). Recommend it as a poke, but don't describe it as Ryu's longest-range normal.

### M. Bison
- Scissor Kicks are about -3 to -5 on block depending on spacing, but the Bison player usually knows the spacing better than the defender (coach .shog Theory #3).

### E. Honda
- **Air throw over DP on the Butt Slam** (the player's note, 2026-11-27). A character with an air throw is probably better off air-throwing the Butt Slam (Sumo Smash) than using a DP or other anti-air special. When a review counts Butt Slams that weren't anti-aired, recommend the air throw first for those characters, and a DP or ground anti-air only for characters without one.

### Grapplers (Zangief, Manon, Lily)
- (suggested) Their threat is the command grab; count command grabs separately from normal throws when judging throw habits.