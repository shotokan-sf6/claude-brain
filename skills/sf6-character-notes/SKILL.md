---
name: "sf6-character-notes"
description: "Character-specific SF6 notes and baselines (how often each character jumps, Drive Rushes, parries, throws) so replay reviews judge a player's habits against what is normal for their character. Load during every SF6 replay review."
---

# SF6 character notes

What is a habit for one character is a game plan for another. A Ryu jumping 5 times a round is probably a weakness; a Cammy jumping 5 times a round is close to normal, because her dive kick gives her a strong aerial game. Before calling a rate high or low, compare it with what that character usually does.

The player adds and corrects notes here by hand. Claude suggests new ones when a review shows something character-specific, marked **(suggested)** until the player confirms or edits them. Kit facts (frame data, what's unsafe) still come from the SuperCombo wiki at review time; these notes are about how characters are played.

## How to use it in a review
1. For each player, compare their per-round rates (jumps, Drive Rushes, Drive Parries, Drive Impacts, throws, specials) with **both** the all-character average and their character's baseline below.
2. Only call something a habit or leak when it is unusual **for that character**, or when it is normal for the character but is being punished in this set.
3. Say which baseline you used and how big its sample is. Small samples (under about 20 rounds, or one player) are a hint, not a norm.
4. When a review shows a new character-specific pattern, suggest a note for this file.

## Baselines from sf6.db (2026-12-10, without the player)
Per round, every player of that character in the database **except the configured player **, so a character they play isn't described by their own habits: 19,890 rounds. Recompute with `tools\character_baselines.py DB` (`--include-player` to include them). **Caveats:** characters with under about 300 rounds or 25 players (Lily, Dhalsim, JP, Zangief) are a hint, not a norm; E. Honda, Rashid and Marisa are dominated by one notable player each (Hamad, JBJB, Lazyboredom; overnight queue 2026-12-10). Throw presses include throw techs and whiffed throws. C.Viper and Chun-Li rows updated 2026-12-16 (super-jump build): Drive Rush is now counted for both; C.Viper's jumps exclude super jumps, which are listed separately under C. Viper.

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

## Character notes

### Cammy
- **Buttons by use case (2026-12-04):**
  - **Oki and pressure:** 2HP is plus on block and leads to big reward, but it's slow and not cancelable, so it's better in oki and pressure than in neutral. 4MP is cancelable but short range, so it's mostly a pressure button.
  - **2HP frame advantage decides the follow-up (2026-12-10):** +1 on block normally, about +4 when it hits very meaty, +5 from Drive Rush. At +1 it frame traps with 5LP. At +3 it frame traps with 5MP or trades with 2MP. At +4 it frame traps with 5MP or 2MP, or trades with 5HP. 4MP can get an extra turn in, and 2HP > 2HP is a stagger (2026-12-17). Data (every Cammy's oki and pressure strings, next exchange after a blocked 2HP, 2026-12-17; +3 / +4 samples small): +3 5MP +773 (n=3), 2HP +513 (16), 2MP +103 (7), throw +304 (33), 5HP -365 (got hit 35%, 17); +4 5MP +451 (7), 5HP +471 (9), throw +866 (26); +5 2HP +770 (65); whole strings 2HP > 2HP +439 (241), 2HP > 4MP +267 (131, 4MP blocked 97%). The 5HP trade at +3 loses on average; at +4 it pays. More plus also opens shimmies (walk back, back dash, jump shimmy) and Drive Rush oki that baits a reversal. When judging Cammy oki, check how meaty the 2HP was before judging the follow-up. What each follow-up beats (2026-12-17): the 5MP / 2MP frame trap ends the turn if blocked but beats reversal-timing presses, jumps and back dashes; 2HP > 2HP (stagger) steals a new turn if the defender just blocks and beats some delayed timings, but can lose to jumps; the throw beats blocking. Pick by the defender's timing (`sf6-coach-shog`, oki buttons).
  - **Meaty setups off Spiral Arrow (2026-12-15):** heavy Spiral Arrow > forward dash > 2HP is +3 on block; in the corner, heavy Spiral Arrow > 5LK frame kill > 2HP is +4. Medium Spiral Arrow > forward dash > 5MP is +2, but not when the medium Spiral Arrow came after the target combo. Captures (all Cammys, measured block advantage on the first oki button, 2026-12-15): heavy Spiral Arrow > 2HP was +3 in 74 of 197 blocks (+1 in 98: the dash was likely late or replaced by a walk); heavy Spiral Arrow > 5LK frame kill > 2HP +4 in 26 of 47; medium Spiral Arrow > 5MP +2 in 36 of 109; medium Spiral Arrow > 2HP is +1 (91 of 109), so 2HP is the wrong meaty there. The capture doesn't log the forward dash or split out the target combo, so in a review check the setup before calling the timing late.
  - **Throws after 2HP (2026-12-15):** blocked 2HP pushes the opponent out of throw range, so Cammy has to walk up a few steps to throw. Even at +2 or more (where a throw would normally beat a jab) the walk-up can let a jab win. A throw at +1 or worse loses to a jab for any character. Judge 2HP > throw as a mixup that depends on the walk-up, not as a frame-safe throw; a shimmy or frame trap after 2HP covers the jab.
- **Pokes (2026-12-13):** 5MP, 5MK and 5HK are her pokes; 2HP fits the poke rule (can't be cancelled) but isn't used that way. SHOTOKAN's `pokes` uses this split (`frame_data\cammy.json` `poke_class`).
- **Range control (long pokes):** 5MK and 5HK. They don't get much damage reward, but they let Cammy dictate space.
  - **Defensive / whiff punish:** 2MP keeps people from walking in, and its long reach makes it a whiff punish.
  - **Offense starter:** 2MK starts pressure through pressure Drive Rush cancels and catches people standing or walking.
  - **Counter-hit checks and offense:** 5LP and 2LP counter-hit the opponent's slower buttons and are used in oki, pressure and offense.
  - **Anti-air:** Cannon Spike (DP) is the main one. 4HK is weak on anti-air invulnerability but leads to large conversions (SA3, or medium into light Cannon Spike in the corner).
- **Strong aerial game:** Cannon Strike (dive kick) from forward jumps makes jumping part of her neutral, not a leak by itself. Baseline is about 2.1 forward jumps a round (other Cammys, 2026-12-10; the player about 2.7). Judge her jumps by what they were meant to land on and the dive kick's height and spacing, not by the count.
- (suggested) Her dive kick works as a whiff punish over mid-range buttons (see coach DoctaAfrikan's "scam artist" notes). A defender who keeps pressing 2MK at her jump range is the leak, not her jumping.
- (suggested) Spiral Arrow is very minus on block: on wake-up it's almost always an input error (coach the player's wake-up rule).
- **Against Chun-Li** (2026-12-04; adjust as more data comes in; full notes under Chun-Li): Cammy's mid-range pokes (5HK, 2MP, 5MK) lose to Chun-Li's long 5LP, 6MP and 2MK, and Cammy comes out behind just outside poke range. Get in with dive kicks (Chun-Li has no reliable DP answer; watch for 6MP and air-to-air), then stay in: Chun-Li gets opened up once Cammy's offense starts, and oki throws land often. Up close, 5LP and 5MP work, and 2MK is the best starter.
- **Low Drive Parry count:** about 1.5 a round for other Cammys (the player about 1.1), against about 2.3 across all characters. Cammy's raw Drive Rush is on the weaker side of the cast, so fewer raw Drive Rushes start with a Drive Parry tap; the player's lower number is partly their own habit.

### Juri
- (suggested) Fuha stocks (Fuhajin) are a resource: judge where and when she stocks (full screen or after a knockdown vs inside the opponent's range), not just how many.
- **Fast Drive Rush:** Juri's Drive Rush is very fast, so raw Drive Rush is an effective tool for her and Juri players use it a lot. Her high Drive Parry count (about 2.5 a round) mostly comes from this: a raw Drive Rush is started with a Drive Parry tap, so many of those "parries" are really Drive Rush starts, not defensive parries.
- **Tensenrin is Juri's DP (2026-12-15):** treat Tensenrin (623P, every strength and OD) as an anti-air special in the same class as Shoryuken, Cannon Spike and Ryuuenjin, both as an anti-air and on wake-up. Don't write that Juri "has no DP".

### Mai
- **Japanese Mai guides (added 2026-11-26)**, paraphrased from auto-captions (three auto-translated to English, three read from the Japanese captions; raw text in `work\mai-transcripts\`). Auto-captions garble move names, so the inputs below are the most likely reading, checked against `tools\frame_data\mai.json`; treat anything marked *likely* as unconfirmed until checked in training mode. Name key: 花蝶扇 Kachousen = fan (236P, hold to charge); 龍炎舞 Ryuuenbu = 214P; 必殺忍蜂 Hissatsu Shinobi Bachi = 236K; Ryuuenjin = her DP (an air-invulnerable anti-air special; the analyzer's "Ryuuenjin (DP)" label is right, the player 2026-11-27); ムササビの舞 Musasabi no Mai = air dive; 焔 Homura = her SA1 flame stocks (Japanese players call the stocks she gets from SA1 "Homura"; they power up her specials), so "with Homura up" means she has SA1 flame stocks. The English auto-translation sometimes renders it "home run". Sources:
  - Moke (もけあそび!), Mai lecture parts 1 and 2: basic offense (https://www.youtube.com/watch?v=F-1aeE0mRys) and corner and Homura offense (https://www.youtube.com/watch?v=x5wjN8aJC-o). Moke is very likely **ll Moke ll** (CFN 1764931801), whose 100 ranked replays were batch-recorded on 2026-11-26.
  - yamazakiDDD (山崎だだだ, whose video title calls them the world #4 Mai): 5 easy set plays (https://www.youtube.com/watch?v=edTbZnTjPRM), Kachousen guide (https://www.youtube.com/watch?v=op_tbCSgAPo), 4 strongest corner oki (https://www.youtube.com/watch?v=QkJD4arUso0).
  - pugera (ぷげら), MR 1900 Mai replay coaching #75, "why her 5HP is her best move" (https://www.youtube.com/watch?v=AjtPqnpDtaU).
  - **Game plan: Mai wins by attacking.** She has high damage but a weak way to get Drive back on defense, so she gets more out of hitting than of absorbing (don't sit and block fireballs on low Drive; go hit something). Round 1 without super, the goal is the corner, where her damage is; anything that carries there (strike or throw, Drive Rush cancels, OD) is worth spending on (Moke, pugera).
  - **5HP is her best button.** Long reach, fairly fast, moves her forward, and -3 on block (wiki). Blocked 5HP keeps her close enough for throws, and the threat of a fan cancel stops the opponent pressing after it: 8-frame or slower buttons lose to her 5LP, faster ones usually don't reach. 5HP > fan on hit is about 1,300 for a poke (the English auto-translation calls the fan "Hooligan"). pugera's main advice to a 1900 Mai who poked with 2MP and 2HP: those need a deep step-in, so replace most of them with 5HP and 5MP. 5MP is the compact check against an opponent walking forward; Ryuuenbu is the other.
  - **5HP > charged vs uncharged fan:** from the blocking side, the uncharged and charged fan look alike, so a blocked 5HP becomes a two-way guess. Uncharged fan sets up charged fan and vice versa. Basic damage routes: 5HP > light fan > Drive Rush 2LP throw (or 2LP into a combo), 5HP > Drive Rush (pressure cancel, also drains the opponent's Drive), and OD fan > Drive Rush 2MP > throw (a true blockstring up to the throw, 3 bars) (Moke).
  - **Forward throw is underrated:** it gives Mai much more corner carry than most characters' throws, so 5HP at round start into a throw is a real path to the corner. Moke's corner template: forward throw, forward throw, forward dash throw; when they start teching, shimmy with Drive Rush, dash or back dash.
  - **Drive recovery loop in the corner:** 5HP (at its max range) > light fan is about +5 on block, and the next 5HP can't be interrupted. The loop is for **rebuilding her own Drive**, not draining theirs (they can parry the fan); skip it when already at 6 bars. Spend the recovered Drive on OD fan, then dash throw or dash neutral jump HP. Opponents who parry after the OD fan get a Punish Counter forward throw. If they stand-block 5HP, the next 5HP isn't a true blockstring, so a low can land (Moke).
  - **Homura in the corner:** cashing it in near the corner doesn't change how many hits she needs for lethal, so Moke says always use it (unless saving 3 bars for SA3 lethal). With Homura up, use medium or heavy charged fans, not light; charged heavy fan works as a delayed overhead and is about +11 on block (*likely*; the wiki lists 236[PP] at +12).
  - **OD fan / charged fan reads (yamazakiDDD):** below Master, OD fan > Drive Rush 2MK > 5HP > fan is the core combo, and safe-ish on block. At Master, opponents OD DP the Drive Rush on reaction, so use OD fan mainly when **her Drive is 5+ and theirs is 2.5 or less**. Drive Rush in as the fan lands on their guard so the screen freeze makes perfect parry harder. After a blocked charged fan, defenders: DP escape (beaten by a Drive Rush 2MK with no gap over 4 frames), OD DP on seeing the rush (fine when the trade leaves her ahead on Drive, e.g. 4 vs 3 bars becomes 3 vs 1), back dash (the most common; answer with a delayed Drive Rush HP or 2MP), and walking back to crouch-block on seeing the rush (answer with a Drive Rush overhead). Charge fans when the opponent is in poke range, where they can't jump on reaction. Two OD fans back to back beat a single OD fan > rush. Corner charged fan: once a game, as a trump card.
  - **2MP > slightly charged (delayed) OD fan:** 2MP cancelled into an OD Kachousen held for a moment before release. The patch nerf only took it from strongest to strong. It's -5 on block, but few players punish it, even at Legend, and some only press one light after it, so she can keep acting afterwards (e.g. 2MP > HP fan to drain Drive, or 2MP again to stuff mashing). Midscreen the opponent's throw doesn't reach after it; **don't use it in the corner**, where it gets Punish Counter back-thrown. The player confirmed the button is 2MP. They think the same delayed OD fan likely works from 5HP too (not tested). Source: yamazakiDDD's Kachousen guide, 14:06 (https://www.youtube.com/watch?v=op_tbCSgAPo&t=846s); corner caveat about 15:03 (https://www.youtube.com/watch?v=op_tbCSgAPo&t=903s).
  - **Set plays and corner oki (yamazakiDDD):**
    - After a jump-in into Musasabi, a frame kill into meaty light Ryuuenbu: +9 on hit, +2 on block (*likely* numbers). Loses to a fastest throw only if they're ready for a 2MP-style counter; against delay techs, shimmy.
    - After a Shinobi Bachi combo reaches the corner, a meaty 5LP: +6, and it beats slow-startup supers (useful against M. Bison).
    - After SA1 (delay the SA slightly to get 26 frames), or after a Drive Impact combo, a meaty 4HK: very high damage on hit, about +6 on block and +10 on hit (*likely*).
    - With Homura up, their favourite: a heavy and medium Ryuuenbu combo > frame kill with 2LP > meaty overhead, which they say almost no one blocks even at Legend. Mixing 2LP 2LP > low with the overhead's start-up look makes it a real high/low.
    - Corner oki menu: OD fan oki when the opponent is at 2 Drive bars or less (the point is the throw when they parry to recover Drive); Drive Rush oki options (throw, delayed 4HK, 2LP stop > delayed throw, delayed overhead) where 4HK beats back dash and neutral jump; Drive Rush 2LK meaty after a back throw (can't stop, so OD reversals get through); forward walk throw mixed with a delayed 2MP that catches invincible reversals, techs and back dash.
  - **Elena matchup (pugera):** Elena often ends a turn at -3 or -4 with a little distance; the Mai player then steps forward and gets hit by a button Elena left out. Wait and whiff punish (or Kachousen) instead of stepping in, and carry her to the corner.
  - **Review checks for a Mai:** how often she lands 5HP on block versus 2MP / 2HP step-in pokes; whether she spends Drive to carry to the corner; whether OD fan use matches the Drive gap (her 5+, theirs 2.5 or less); whether she uses the Homura and corner set plays; how opponents answer blocked charged fans.
  - **Against Mai (from the same guides):** don't let blocked 5HP > charged fan freeze you; back dash and parry are her opponents' usual answers, so watch for her delayed rush follow-ups. Watch the corner meaty overhead after a 2LP frame kill when Homura is up, and punish a blocked 2MP > delayed OD fan (-5).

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
- **Safe jumps need +44 (the player, confirmed 2026-12-16),** not the usual +42 (`sf6-coach-shog`, "Safe jumps").
Added 2026-11-26 from 20 Broski sets (about 2,000 MR) and 15 Zastorial sets (about 1,530 MR). Marked (suggested) until the player confirms.
- **Move names (checked against SuperCombo inputs, 2026-11-26):**
    - 2PP Sinister Slide (the analyzer's old "Snake Step (Akidako)"), with these follow-ups: ~P Venomous Fang (fireball skip), ~K Heel Strike (kicks), ~LPLK Entrapment (command grab). She can also cancel the stance without a follow-up (2026-11-27).
    - **Rule (2026-11-27):** when a review suggests Sinister Slide for an A.K.I., always say which ending to use (Venomous Fang, Heel Strike, Entrapment or the stance cancel) and why, e.g. Venomous Fang to go under a fireball or Entrapment against someone crouch-blocking. Never write just "use Sinister Slide".
    - 236K Snake Step (the old "Cruel Fate (Jakeiko)").
    - 214K Cruel Fate (Kyosyutotu).
    - 214LP Nightshade Pulse, ~6P Nightshade Chaser; 214MP Orchid Spring; 214HP Toxic Wreath.
    - j.2HP Gong Fu; 3MP Pu Lao.
    - Supers: SA1 Deadly Implication, SA2 Tainted Talons, SA3 Claws of Ya Zi.
    - Treat "Snake Step" in reviews before this date as Sinister Slide.
- **Serpent Lash is a zoning tool and poke (2026-12-07).** Serpent Lash (L) is meant to land as one hit (Zastorial leaves it single 98% of the time, Broski 96%), so don't coach "follow up every Serpent Lash"; the follow-up (Drive Rush > 5HK > Venomous Fang) is for counter-hit M / H. Judge it by what it makes the opponent do. After a neutral Serpent Lash, opponents most often hold or walk, or jump (Broski 15%, Zastorial 25%, Rackle 36% within 3 s); a jump that answers it nets the opponent +150 to +500. Broski and Zastorial anti-air the jump that follows a Lash more often than other jumps (50% vs 40%, 53% vs 45%): that's the harvest (5HK, 2HK, Cruel Fate, Serpent Lash (H) as the anti-air). Against players who hold or block it, walk in behind it for throws and Sinister Slide. Serpent Lash (L) is -8 on block (wiki), so it's a spaced poke, not a close-range button.
- **2MK can't be Drive Rush cancelled (2026-12-07).** A.K.I.'s 2MK is +1 on block and isn't cancelable; on hit it links into 5HK. Never suggest "2MK > Drive Rush" for an A.K.I. Her Drive Rush in combos comes after a juggle, from Serpent Lash or Toxic Wreath: Serpent Lash (M) > Drive Rush > 5HK > Venomous Fang (2,321); 2MK > 5HK > Serpent Lash (M) > Drive Rush > 5MP > Serpent Lash (H) (2,583); the 3-bar Drive Rush cancel is off 5MP, 3MP or 5HK (`tools\combos\aki.json`). The analyzer counts these juggle Drive Rushes as raw Drive Rush, not as combo Drive Rush cancels, so a low combo Drive Rush cancel count doesn't mean A.K.I. isn't using Drive in combos.
- (suggested) **Throws are the win condition at high level.** Broski: throws 24.6% of their damage, 1.6 a round. They threw again right after a throw 80 times in 20 sets (Zastorial: 0.7 throws a round, 8.9% of damage, 13 repeats). The shimmy (a delayed 5HK / 2LP / 5LP / 2MK on the tech or throw attempt) made 538 damage a round. Count throw-after-throw and shimmy counter-hits when reviewing an A.K.I.
- **Her fireball is not a standard fireball (2026-11-27).** A.K.I. has only two fireballs: light Nightshade Pulse (214LP) and OD (214PP). The medium and heavy versions (214MP Orchid Spring, 214HP Toxic Wreath) aren't traditional fireballs, so the usual light / medium / heavy fireball rules (`sf6-fireball-101-exdojo`: light to react, heavy to force a commitment and end your turn) don't apply to her.
    - **Slow startup:** the light fireball takes 52f to come out and the OD one 44f. That makes them easier than most fireballs to perfect parry or jump over on reaction (Structure note #2: well past the 12-15f reaction window), so a defender who just blocks them is giving up an answer.
    - **What it's for:** starting offense. She uses it for fireball Drive Rush, or walks or dashes in behind it to start pressure. Judge her fireballs by what she does behind them, not as zoning.
- (suggested) **Fireball volume:** high-level A.K.I. throws about 4 Nightshade Pulses a round (Broski 4.3, Zastorial 1.9). Fireball Drive Rush nets about +280 to +330 per use. Its follow-up after the first blocked button should be a low or a throw; a second mid strike lost 470 on average (Zastorial).
- (suggested) **Pressure Drive Rush off blocked 5HK / 5MP** into a throw, 3MP or delayed 5LK: Broski 0.39 a round, Zastorial 0.03. 3MP opened crouch-blockers in the captures (*likely* an overhead; check the wiki's Guard column).
- (suggested) **Sinister Slide goes under projectiles:** Hadoken, Tiger Shot, Breathing Ring, Sun Shot (Broski: 14,366 vs Arjun). Entrapment beats crouch-blocking (Zastorial 6.5% of their damage; the A.K.I. mirror took 12,896 off Broski with it). Drive Rush and Drive Impact catch a predictable slide.
- **Serpent Lash (H) is the top A.K.I. anti-air (2026-12-09).** A.K.I. players who are notable or at 1,900+ MR (8 players, 37 sets, 231 rounds) anti-aired with Serpent Lash (H) 31 times, then 2HK 27 and 5HK 20, and stopped 42% of free jump-ins. Rackle (about 1,420 MR) used 5HK and 2HK and stopped 33%. Opponents jump most right after A.K.I.'s own Serpent Lash (39% of Rackle's, 14% of the top players'), so be ready there.
- **Snake Step (236K) from far is rare at high level (2026-12-09).** The top A.K.I. group used it 0.10 times a round, at -549 a use; Rackle used it about once a round (67 from far, -215 a use). In reviews, treat frequent far-range Snake Step as a leak unless it's landing; mid-range 5MK, 5MP and 5HK (+128, +342, +721 a press for the top group) are what they use instead.
- (suggested) **Weaknesses opponents exploited:**
    - Serpent Lash used as a poke gets jumped (Sagat, Manon, Alex, the mirror) or counter-hit by long pokes. It works as a whiff punish.
    - Jumping into dedicated anti-airs: Bison 2HP, Tiger Uppercut, Modern Ken Shoryuken.
    - Pressing after the turn ends (Asahi's Mai swept Broski this way).
    - Walk-in throws.
    - Neutral jumps: Zastorial 2.2 a round vs Broski 1.2.
- (suggested) **Baselines per round** (Broski / Zastorial): raw Drive Rush 3.2 / 2.4, Drive Parry 4.0 / 3.1, Drive Impact 0.17 / 0.40, counter hits 1.65 / 2.12, anti-airs 0.8 / 0.8, burnouts 0.20 / 0.13, super bars spent 0.79 / 0.46.

### C. Viper
- **Aerial character, like Cammy:** her Burn Kick gives her a strong air game, so frequent jumps are part of her game plan rather than a leak by themselves. Judge the jumps by what they were meant to land on and how the Burn Kicks were spaced.
- **Super jump (High Jump) is her Drive spend, not Drive Rush (2026-12-16, sf6.db 1,156 rounds, 75 players, without the player).** It costs 1 Drive bar: about 2.96 bars a round go to super jumps, against 0.70 to Drive Rush and 0.26 to Drive Rush cancels. Super jump cancels (1.23 a round) take the place of Drive Rush cancels in her combos and pressure: her pressure Drive Rush cancels are 0.03 a round and combo cancels 0.05, against 0.39 and 0.49 for everyone. So a low Drive Rush count is normal for her; count super jump cancels instead. Super jump starts: 1.95 forward and 1.30 neutral a round; 0.25 super jumps from neutral (not cancels).
- **Her jumps get anti-aired less:** opponents anti-air 29% of her free jump-ins (440 of 1,510), against 36% for everyone. Her own anti-air rate is normal (35% vs 36%). Super jump cancels are left out of the jump-in counts.

### Terry
- (suggested) Few jumps (about 0.6 forward a round): Terry players stay grounded.
- **Buttons by use case (2026-12-04; evidence from RiddlesMK's and other Terrys' captured presses and wiki frame data):**
  - **Counter-hit checks, oki and pressure:** 5LP, 2LP (4f, chain-cancelable, -1), 2LK (5f low).
  - **Range control / probing:** 5LK (5f, -2, Terry's longest light), 5MK (9f, -2; Terry's main mid-range poke, its raised front leg beats low pokes).
  - **Range control and big whiff punish:** 5HK (12f, -4): a long poke that chips Drive and catches early jumps at range, and a big whiff punish button (Punish Counter crumple).
  - **Mid-range poke that also works in pressure:** 5MP (7f, -3, three target combos, low pushback): mostly a mid-range poke, but it also sets up good spacing in pressure.
  - **Pressure and frame traps:** plus buttons such as 5HP (9f, +1 on block, cancelable) set up the frame trap; short-range pressure and frame traps overlap, so they're one group.
  - **Counter-poke / anti walk-in:** 2MP (6f, -1, +5 on hit, cancelable): beats buttons the opponent sticks out; RiddlesMK cancels it into Burning Knuckle routes (up to about 3,450).
  - **Offense starter:** 2MK (8f, -6; long low, Drive Rush cancel); its reward is the cancel.
  - **Safe approach:** Power Charge (214K; M -3, H -1 on block).
  - **Neutral control:** Power Wave (236LP; slow ground fireball to walk behind).
  - **Anti-air:** Rising Tackle (623P; light 5f for close jumps, heavy reaches furthest forward), 2HP (8f) as the normal backup.
  - **Whiff punish for a knockdown:** 2HK (10f, -11 on block).
- (suggested) Burning Knuckle, Power Charge, Crack Shoot and Quick Burn are committal; many are punishable on block. Count blocked specials as a separate leak from neutral pressing.
- (suggested) Rising Tackle (charge) is their invincible reversal; Buster Wolf is a super reversal option.

### Chun-Li
- **Safe jumps need +46 (satorha, confirmed by the player 2026-12-16),** not the usual +42: longer active jump time (`sf6-coach-shog`, "Safe jumps").
- **Buttons by use case (2026-12-04; evidence from wiki frame data, reach measured in captures and Haitani's presses):**
  - **Counter-hit checks, oki and pressure:** 5LP (4f, -3; unusually long jab, up to about 1.5, so it doubles as a poke), 2LP (4f, -2), 2LK (4f low).
  - **Pressure and frame traps:** 5MP (5f, +1 on block, very short range), 4HP (8f, -1, +5 on hit, cancelable).
  - **Poke and offense starter:** 4MP / 6MP (the same move: 7f, -3, +2 on hit, cancelable; her longest normal, up to about 2.07). A poke, but also good for getting offense going; hit-confirm it before spending on the follow-up.
  - **Range control and anti-air:** 5MK (7f, -2, cancelable) and 5HK (14f, 0 on block, big whiff punish). Both also anti-air, and **both whiff on crouching opponents** (added to `tools/frame_data/chunli.json` whiffs_crouch).
  - **Offense starter:** 2MK (7f, -6 on block, -2 on hit, cancelable); can't be hit-confirmed, so its reward is the buffered cancel.
  - **Counter-poke:** 2MP (6f, -2, +4 on hit, cancelable).
  - **Low crush:** 6HK, a hop kick (16f, -4): hops over lows for a counter hit or punish.
  - **Overhead:** 3HP (21f, -3).
  - **Side switch:** 3HK (37f, +3), a bit of a gimmick.
  - **Anti-air:** Tensho Kicks (DP-style), 2HP (11f, long active frames, forces stand), plus 5MK and 5HK above.
  - **Whiff punish for a knockdown:** 2HK (9f, -9).
  - **Neutral control:** Kikoken.
- **Against Cammy** (2026-12-04: keep, and adjust as more data comes in. 17 sets, 106 rounds a side; 13 of the sets are Haitani at about 2300 MR, so the Chun-Li side is mostly one player):
  - Chun-Li zones less and fights at poke range: Kikoken 0.58 a round against Cammy vs 1.46 against others, thrown from closer (median 2.42 vs 2.99) and landing more (34% vs 15%); poke-range presses 3.24 a round vs 2.13. A full-screen Kikoken feeds Cammy's dive kick.
  - Her poke-range winners: 5LP (about 2 a round), 6MP, and 2MK (45% landed, 6% got hit, net +766 a press).
  - Cammy's mid-range pokes lose: 5HK (net -119), 2MP (-96), 5MK (-72) and the just-outside band (-127, against +115 vs other characters). Cammy leans on 5LK (1.2 a round, about even). What works for Cammy: 5LP and 5MP up close, and 2MK as a starter (1,984 average).
  - Dive kicks: Cammy jumps about 2.7 times a round, half of them dive kicks. Chun-Li anti-airs only 17% of free jump-ins but wins many air-to-airs (12% vs 7% for other defenders), so the overall stop rate is normal (34%). Answers: 6MP, Kikoken early, 5LP, 2HP; Tensho Kicks and 5HK when pressed against a jump.
  - Chun-Li rarely jumps at Cammy; Cammy anti-airs about half of those with Cannon Spike (small sample).
  - Chun-Li gets opened up while blocking more than usual (22% of damage taken, vs 17%), and Cammy's oki throws land 88%: once Cammy's offense starts it gets through.

### Guile
- (suggested) Neutral and back jumps are high (about 1.8 and 1.2 a round) because they keep charge; they are not a leak by themselves. Forward jumps are low.
- (suggested) Special counts are naturally high (Sonic Booms). Judge boom spacing and recovery, not count.
### Dhalsim
- **No standard safe-jump number (satorha, confirmed by the player 2026-12-16):** Dhalsim's safe jumps come from specific setups, not general frame data; judge them per setup (`sf6-coach-shog`, "Safe jumps").
- (suggested) Back jumps and floating are part of their zoning (about 4 back jumps a round). High special counts are normal.
### Blanka
- **Blanka-chan doll oki (2026-12-12; tracked from 2026-12-12):** much of Blanka's oki is the doll (Blanka-chan Bomb), placed on a knockdown, and it never shows up as an oki press. sf6.db `doll_setups` (shared_core_doll.py, 373 dolls in 188 sets): 70% of dolls go out on a knockdown. Doll oki netted about +400 to +900 damage per setup across groups (opponent hit first in 44-50%, Blanka hit first in 33-39%), against about -100 to -70 per oki button press for the same players. The 1800+ and notable Blankas put a doll out on about 1 knockdown in 14. Judge Blanka oki as presses plus dolls. The specific doll setups and mixups haven't been taught to SHOTOKAN yet (the player to add); until then, count them and their outcomes, don't judge them.
- (suggested) Blanka Balls are unsafe at many spacings. Back jumps are higher than most. (Until 2026-12-09 the analyzer labelled the roll's backward bounce "Backstep Rolling"; it was Vertical Rolling. Fixed and all Blanka sets re-ingested.)

Button and special notes from Merlin (Blanka player, 2026-12-09), fact-checked against sf6.db: 188 Blanka games, only 8 from a notable player (big mo dilly), so the check uses all Blanka players; block advantage from `tools\frame_data\blanka.json` (wiki). **Data:** marks what the captures say; "not measurable" means the analyzer can't split it.

**Neutral and pokes**
- **2MP:** reaches further than 2MK, but the longest hitbox only comes out on frame 11, so treat it as an 11-frame neutral button. Hit-confirmable, especially when Drive Rush cancelling. Follow-ups: 5HK on hit, 4MK or 5LK on block. Data: second most common starter (139 hits, 70 counter hits, 25 punish counters); -5 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches, and it's their main neutral button: 1.35 presses a round (+189 a press; Merlin 0.50, -99). 2MP > DRC > 5HK > 4HP > Coward Crouch > Vertical Rolling (M) 26 times.
- **5MP:** good poke, hit-confirms into super, a good round ender. Data: -4 on block; 60 hits, mostly counter hits.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** used as a plain poke (0.68 a round, +21); 55 of 57 hits left as one hit, only 2 into a super. The super confirm is rare at their level.
- **2HP:** long-range poke, oki on counter hit. -5 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches; their second button (1.01 a round, about even at -34; Merlin 0.14).
- **6HP:** long-range poke, use at tip range; cancel into coward crouch > lift > hop for oki. -15 on block, so only at tip range.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** not checkable: no Blanka press in sf6.db is labelled 6HP (likely named something else by the analyzer).
- **5MK:** spacing traps and plus-on-block pressure (often after OD Electric Thunder). Option select into coward crouch > lift on counter hit for meterless reward. -2 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** rarely raw (0.10 a round); mostly the link after 4MK and 6MK (4MK > 5MK > Electric Thunder 11 times).

**Counter-hit and punish-counter starters**
- **4MK:** counter hits, punish counters, and Drive Rush hit-confirm into 5HP. Good range against standing opponents, but risky. Drive Rush 4MK on block frame-traps into 4MK. Data: +2 on block (+6 after Drive Rush, which fits the frame trap); 131 hits, 91 counter hits.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: +291 a press, got them hit only 7% (Merlin 29%); their main anti-air. Their 4MK routes continue with 4HP, not 5HP (see the open question below).
- **6MK:** the usual punish-counter starter for spaced punishes like shimmies (it moves forward, which steadies the spacing). Punish counter links into 5HP; counter hit links into 5MK, which cancels into OD Backstep Rolling. Data: 52 hits, 14 punish counters; whiff punished 10 times, so it isn't free in neutral.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: +530 a press, into 4HP > Coward Crouch > Vertical Rolling (Merlin +43, usually left as one hit).
- **5HK:** situational anti-air. It doesn't combo well without a punish counter and loses to many jump-ins. Punish counters only work well up close; spaced counter hit 5HK > SA1, punish counter 5HK > SA3 or OD Electric Thunder. Data: 137 hits, 54 of them punish counters, which supports the reward claim; -4 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: +686 a press, often against jumps; routes through 4HP > Coward Crouch (Merlin the same rate, +685).
- **5HP:** rarely a raw starter; used in setups, usually cancelled into SA2 or OD Electric Thunder. Drive Impact combo starter.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: raw 0.09 a round; Drive Impact > 4HP > Coward Crouch > Vertical Rolling is their Drive Impact route.

**Anti-airs**
- **4MK is the default anti-air.** Cancel into hop for pressure.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: 4MK is their main anti-air (32), then 5HK (15) and OD Vertical Rolling (10). The Blanka average leans on 5HK and Vertical Rolling instead. 5HK by opponent character not split yet.
- **5HK anti-air** for Dhalsim, Dee Jay, Cammy, Jamie and Kimberly; **air-to-air** against Akuma, C. Viper and M. Bison.
- Data (recounted 2026-12-09 after the roll relabel): Blanka players' anti-airs in sf6.db were Vertical Rolling 32 (21 plus 11 OD), 5HK 25, Blanka Ball 20, 4MK 15. So players use 5HK more than 4MK, and Vertical Rolling most of all. Merlin's warning that 5HK loses to many jump-ins means a review should check 5HK anti-airs that traded or lost, and suggest 4MK when they do.

**Other normals**
- **3HP:** juggle ender, and a fireball punish (slides under fireballs if timed right). Data: -18 on block and punished 37 times (the second most punished Blanka move), so on block or whiff it's a big punish.
  - **Neutral skip (2026-12-09):** 3HP can work as a bit of a neutral skip (it slides in under things). It's risky, since -18 on block makes a blocked or whiffed one a big punish, but it pays off on a read. In a review, judge a neutral 3HP as a read (what had the opponent been doing at that range: pressing, throwing fireballs, walking?), not as a poke, and count the blocked ones against the hits. Data: Blanka players pressed 3HP in neutral 135 times (104 from far): 67 hit, 32 blocked, 24 got them hit, net +304 a press. So the read pays more often than not, mostly from far. **Watch (2026-12-09): it may work better at lower levels.** Recount by MR band as higher-ranked Blanka games come in. First split (2026-12-09): below Master / no MR 98 presses, net +329; 1500-1799 12, net -206; 1800+ 21 (mostly JoKeRJoKeZ PC and big mo dilly), net +442. Too few at 1500+ to say yet. **Recount 2026-12-09 with notable JP Blankas (Shigematsu, ACQUA): it doesn't look like a low-level trick.** 1800+ now 90 presses, net +603 a press (63 hit, 12 blocked, 12 got them hit); Shigematsu and ACQUA alone 67 presses, 51 hit, 7 blocked, 7 got them hit, net +717. Below Master 106 presses, net +355; 1500-1799 still only 14 (net -105). The top players press it about as often and land more of it, so the gap is in where they use it (check ranges and what the opponent was doing before calling it a read).
- **6MP:** overhead, mostly from Drive Rush or in doll (Blanka-chan Bomb) mixups. -3 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** almost never (0.01 a round).

**Blanka Ball ([4]6P)**
- **Heavy:** goes full screen and does good Drive damage on block. Punish counter combos into Drive Rush slide, with big corner carry. A pressure tool from range, but reactable and punishable by anti-airs, disjointed normals, perfect parry and jumps. Against an opponent looking for the parry, light ball > throw is a gimmick mixup. Drive Impact only beats it with precise timing; a badly timed Drive Impact can get punish countered.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** they hardly use Blanka Ball in neutral (all strengths 0.21 a round, -110 a press; Merlin 1.44). At about 2,000 MR it gets blocked or Drive Parried too often to be a pressure tool.
  - Data disagrees on "safe on block": the wiki lists heavy ball -15 on block. It's likely safe only from far enough that the pushback keeps the punisher out of reach. Judge it by spacing in a review, not as always safe.
- **Medium:** combo filler, good for cancelling into SA3. Without the super it leaves bad oki. Very unsafe on block (-23).
- **Light:** mostly for stopping short and throwing. Very unsafe on block (-23).
- **OD:** fast, good Drive damage, reactable only at long range. Good for some whiff punishes, and for punishing unsafe power-ups (Jamie's drink, Ryu's Denjin charge). The only ball that leads into proper combos; juggle follow-ups: SA3, SA1, Vertical Rolling, OD Backstep Rolling, or j.MP > heavy air ball. It can also be cancelled on contact (block or hit), commonly into SA2, then forward hop, Vertical Rolling or the 3SA2 follow-up.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** 0.11 a round; their main follow-up is OD Blanka Ball > OD Vertical Rolling (10 of 16 combos). No SA2 cancel in 1,897 of their combos.
  - Data disagrees on "safe on block": the wiki lists -7, and OD Blanka Ball was the most punished Blanka move in sf6.db ("Unsafe move punished" 46 times out of 61 blocked). Treat it as punishable on block unless cancelled into SA2.
- The analyzer doesn't split normal balls by strength ("Blanka Ball" is light, medium and heavy together: 605 presses; blocked 166, parried 93, got counter hit 68). Not measurable per strength.

**Electric Thunder (214P)**
- **Held version:** doesn't work after a blocked normal, so it isn't a pressure tool: oki, or some combos only (wiki +2 on block).
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: raw Electric Thunder 0.02 a round; a combo ender in 229 of their routes.
- **OD Electric Thunder:** good for pressure (wiki +4 on block).

**Backstep Rolling / Rainbow Ball (63214K)**
- Mostly a combo tool and a tricky neutral tool. It makes air approaches that are hard to anti-air and can cross up. Mix light, medium and heavy at different distances to make them hard to answer, or to bait anti-airs and punish. OD is a launcher.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: Rainbow Rolling 0.15 a round, hits 52%, +542 a press (Merlin +170).
- **Not for pressure** (too slow). Any use inside a blockstring was likely a misinput. Data: of 75 Backstep Rolling presses (labelled BST_ROLLING before 2026-12-09), 8 were in the Blanka player's own pressure. The analyzer labels the air version "Rainbow Rolling (63214K)" (146 presses). Hits and anti-airs once labelled "Backstep Rolling" were Vertical Rolling (fixed 2026-12-09).
- Wiki block advantage is +1 to +6 by strength (+6 OD).

**Coward crouch (2PP)**
- The analyzer label `2MPK_START` is likely the coward crouch input (Merlin). It's a stance with several follow-ups that low-profiles moves like Marisa's Gladius or Ryu's fireballs, and a core part of Blanka's heavy combos with its lift follow-up. Data: 10 uses, 9 with no outcome logged, as expected for a stance.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: Coward Crouch is in 193 of their combo routes.

**Light confirms**
- Hit-confirm with lights into Electric Thunder: 5LK, 5LK; 5LK, 2LP; 2LP, 2LP, then Electric Thunder.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: 5LK > Electric Thunder 23, 2LK > 2LP > Vertical Rolling (M) 16.
- Light combos can also end in medium ball or light Vertical Rolling if the player confirms standing vs crouching, which allows longer light strings. Example: 2LK, 2LP, 2LP xx [2]8LK.
- Data: matches what Blanka players do. 5LK > Electric Thunder (48), 2LP > Electric Thunder (18), 5LK > 2LP > Electric Thunder (12), and 2LK > 2LP > Vertical Rolling (M) (9; labelled Backstep Rolling before the 2026-12-09 fix).

**Open question for Merlin (2026-12-09):** the notes say punish counter 6MK links into 5HP and Drive Rush 4MK confirms into 5HP, but every Blanka route in sf6.db shows 4HP there (4MK > 4HP, 6MK > 4HP, Drive Impact > 4HP > Coward Crouch), never 5HP. Either the analyzer labels that button 4HP, or the players use a different route. Likely answer (2026-12-09): it's 5HP input while holding back to keep the charge; the wiki lists no 4HP for Blanka, so the capture's "4HP" is likely 5HP with back held. The player to confirm with Merlin; if confirmed, add a Blanka alias so the analyzer names it 5HP (charge held).

**Review checks for Blanka players**
- Balls blocked up close: heavy and OD balls count as punishable unless spaced or cancelled.
- Anti-airs: 4MK by default; 5HK only against the listed characters.
- Rolling inside blockstrings: likely a misinput, not a decision.
- 3HP on block or whiff: a punish window for the opponent.

### Ken
- **Pokes (2026-12-13):** standing HK (5HK) and standing MK (5MK). SHOTOKAN's `pokes` uses this split (`frame_data\ken.json` `poke_class`).
- **Aggressive by design:** Ken has a strong fireball Drive Rush (an OD fireball with a Drive Rush behind it starts offense safely) and a good raw Drive Rush (Drive Rush jab is a frequent tool). A high Drive Rush rate (about 2.8 a round) is normal for them; judge whether the rushes are checked.
- Their Drive Impact rate in the data (about 0.4 a round, among the highest) is more likely the habits of the few Ken players reviewed than something about the character. Don't treat it as a Ken norm.
### JP
- (suggested) Zoner: high neutral jumps, Drive Impact use above average, high special counts.

### Marisa
- (suggested) High Drive Parry rate (about 2.9 a round across 6 players). BadTango (2026-11-24) parried far less (about 1.6 a round), so it varies by player.
- **Gladius (236P) armor loses to lows**, in every version: L/M/H, OD (236PP) and charged (SuperCombo notes, checked 2026-11-24). Answer it with a low (Cammy's 2MK or 2LK), not a mid button or a dive kick, which the armor absorbs. Uncharged Gladius is -5 on block (punishable); charged is +4. In the BadTango set Gladius started 12 hits for 23,480 and its armor absorbed 11 of the player's hits (4 dive kicks, a j.HP, 6 mids). The replay had no low into an OD Gladius, so the OD case rests on the wiki.
- **Scutum (214K) counter-throw** (214K~LPLK: 8+5f, 2,500, 2,875 on Punish Counter) catches anything that lands in front of her without attacking. Cammy's Hooligan > Silent Step was grabbed 4 times out of 4 (video-checked). Scutum's armor doesn't cover the lower body, so against it end Hooligan with Razor's Edge Slicer (a low, +2 on block) or don't follow up.
- Charged normals are plus on block (5[HP] +5, 4[HP] +4, 6[HK] +3): block after the long glow instead of pressing.
### Jamie
- (suggested) Jumps a lot (about 2.3 forward a round) and has a dive kick; treat jumps like Cammy's.
- **Drink level and damage scaling (2026-12-16, confirmed from the game's `style_hosei_atk`):** Jamie's attack scaling is 90% at drink level 0, 95% at 1, 100% at 2, 105% at 3 and 110% at 4. With the Level 2 install (SA2 The Devil's Song) running, Jamie has every level 4 move but the scaling stays at 105% (like 3 drinks). So the same route does about 22% more damage at level 4 than at level 0, and moves locked behind a drink level only exist at that level or during the install. The captures don't carry the drink level yet (spec: `work\proposals\jamie-drink-level.md`), so a Jamie route or damage number can't be tied to a level: say "likely drink level N" only when the moves used prove it, and treat a Jamie lethal-check miss as unclear when it depends on the level.

### Ryu
- (suggested) A grounded fireball and Shoryuken character: around 1.0 forward jumps a round in limited data. A Ryu jumping far more than that is probably a weakness.
- **Buttons by use case (2026-12-04; evidence from Paladin's and Shuto's captured presses and wiki frame data):**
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
- **5MK is a fine poke on block (2026-12-04).** It's -4 on block (wiki), but spaced out at its tip it isn't punishable. Don't call a blocked 5MK at poke range a leak; only a 5MK blocked up close is a problem.
- **5LK is a good poke button, not Ryu's longest (2026-12-04).** Fast (5f, wiki), and the notable Ryu Paladin's most-used neutral button (about 0.5 a round at poke range, rarely punished; also pressed just outside reach to stake out space). Recommend it as a poke, but don't describe it as Ryu's longest-range normal.
### M. Bison
- Scissor Kicks are about -3 to -5 on block depending on spacing, but the Bison player usually knows the spacing better than the defender (coach the player Theory #3).

### Grapplers (Zangief, Manon, Lily)
- **Zangief's safe jumps need +43 (satorha, confirmed by the player 2026-12-16):** one frame longer jump squat (`sf6-coach-shog`, "Safe jumps").
- (suggested) Their threat is the command grab; count command grabs separately from normal throws when judging throw habits.

### E. Honda
### Manon
### Arjun
### Elena
(suggested, 2026-12-09) **How notable Elenas use their buttons**, from 23 notable sets (110 rounds) in sf6.db, 20 of them LeviHakai. (about 2,060 MR), so read it as LeviHakai.'s habits until more notable Elenas come in.
- **Mid-range medium character:** 4.6 presses a round at mid range, against 0.8 from far and 0.5 up close.
- **5MP is the best neutral button** (1.06 a round, +490 a press, +617 at mid range); confirms into 5MP > MP target combo > Rhino Horn (or OD Spinning Scythe > Rhino Horn).
- **2MK is the most-pressed button** (1.35 a round, +205) and the top combo starter; confirm 2MK > HK target combo > Rhino Horn, often left as one hit.
- **5HK** is a mid-range poke (blocked 46%, +195) and an after-block button (+276). **6HP** at mid range counter-hits 18% (+182). Mid-range lights (5LK, 5LP) are range checks worth about nothing (+8, +57).
- **From far:** OD Lynx Song (hits 55%, +1,105 a use) and raw Drive Rush; few far presses, so Elena walks in rather than zoning.
- **Pressure and oki:** 5MK is the main button (+211 in pressure, +664 on oki); 2MK mixes in (+512). Throws aren't the opener: throw attempts net -310 (-597 on oki), 26% got hit.
- **After blocking:** 5HK, 5LK, 2LP, all positive; 2HK is the standout punish (hits 83%, +822).
- **Wake-up:** 2LP most; OD Scratch Wheel as the reversal (+1,408, 6 uses).
- **Anti-airs:** Scratch Wheel and 2HP (both hit 83% against jumps); 5HP against jumps +2,478 (7 uses); air-to-air j.MP common (11 of 60 free jump-ins faced).
- **Combo ender:** Rhino Horn almost always, sometimes > Scratch Wheel; Drive Rush cancel routes off 5MK and 5HK.
- Analyzer labels 5MP_MP and 2MK_HK are likely the 5MP > MP and 2MK > HK target combos.

### Ed
- **Safe jumps off +42** (the general rule, `sf6-coach-shog` "Safe jumps: +42 for every character", the player 2026-12-16): +42 is Ed's common knockdown (138 in sf6.db on 2026-12-16), so Ed gets the safe jump often when in range. Nothing Ed-specific about the number.
- **How Eds use it (2026-12-16, all Ed sets, by hand, not frame-checked):** after +42, notables jump in on the wake-up 28% of the time (102 knockdowns), non-notables 50% (36). LeShar jumps in 31% of 42 (empty jump 21%, no oki press logged 45%). On Ed knockdowns of +30 or more, LeShar jumps in only 9% of 190 (other notable Eds 8%, non-notables 20%), almost all of it off +42: notables mostly take ground oki and save the safe jump. Whether a given jump was frame-perfect isn't in the data yet (jump timing vs the defender's wake-up frame), so say "likely safe jump".
