---
name: "sf6-mr-band-coaching"
description: "Data-backed SF6 coaching by MR band from sf6.db: what takes a 1600-and-below player to 1800+ (punishing, jumping, Drive Impact and OD habits, combo conversion, corner, wake-up) and what takes an 1800+ player closer to notable players (damage per hit, combo Drive Rush, counter hits, throws, corner, defense), always checked against the player's character and matchup. Includes a per-player check against the bands, priority lists with drills, and how to recount and adjust as data grows. Use when coaching, reviewing or writing a report for a player by MR, when asked what someone should work on to climb, or when refreshing the band numbers."
---

# MR band coaching

Two views, built from what sf6.db shows separates the bands:
- **View 1, ≤1600 to 1800+:** for players at or below about 1600 MR. Players at 1601-1799 use it too, for the rows where they still sit near ≤1600.
- **View 2, 1800+ to notables:** for players at 1800+ who want to play like the notable players.

Either way, run the advice through the player's character and matchup (section *Character and matchup*) before giving it. This is a living skill: the numbers come from `tools\mr_band_gaps.py`, and the advice changes when a recount changes them (2026-12-07). The player's own rules in `sf6-coach-shog` still override anything here.

## Data behind it
- Current numbers: `skill-refs\sf6-mr-band-coaching\band-gaps-2026-12-17.md` (view 1) and `band-gaps-high-2026-12-17.md` (view 2); the priorities below were written from the 2026-12-07 files, with items 1-3 and view 2 item 3 updated to the 2026-12-17 recount. Read the file before quoting a number; quote its date.
- Groups (MR at the start of the set; excluded sets left out): ≤1600, 1601-1799, 1800+ (notables kept out), Notables (flagged `notable`, any MR). On 2026-12-07: 140 / 267 / 366 / 72 players; 1,327 / 3,248 / 3,055 / 6,566 rounds.
- Two kinds of evidence, and the advice uses both:
  - **Band gap:** the lower band's rate differs from the higher band's.
  - **Set-winner:** in sets between players of the lower level, the winner does more of it: what wins *now*, at their level. View 1 pool: both players ≤1600, neither notable (74 decided sets on 2026-12-07). View 2 pool: both players 1800+ or notable (664 decided sets).
- **Caveats to repeat when quoting:** each band mostly plays its own level, so hit rates and damage per press are measured against different opponents; many ≤1600 players are opponents from the player's and the training group's sets, not a random sample; characters differ (next sections).

## View 1 priorities: ≤1600 to 1800+ (2026-12-07), in order
Each has the evidence, what to tell the player, and a drill. Pick the two or three a player is furthest behind on, not all of them.

1. **Punish what's free.** Biggest band gap.
   - Whiffed buttons punished (15f+ windows, ground normals only since 2026-12-12): ≤1600 19%, 1601-1799 27%, 1800+ 26%, notables 33% (2026-12-12 recount). Throw techs punished (shimmy punishes, counted apart): 0.07 a round at ≤1600 against 0.19 at 1601-1799, 0.12 at 1800+ and 0.17 for notables: a gap to 1,600 in its own right. Close block punishes: 66%, 71%, 80%, 76% (2026-12-10 recount, after the punish fix in obs-0068; most blocked DPs do get punished, so the bigger gap is how much the punish does). Punish counters a round (2026-12-17, flagged captures only since T-61): 1.20, 1.30, 1.06, 1.24: not a band gap, but the ≤1600 winner has more in 66% of sets. 2026-12-17 recount: whiffed buttons punished 18% / 28% / 26% / 31%; close block punishes 70% / 78% / 78% / 81%; mid punish rates count stand-still windows only (T-104).
   - Tell them: learn one punish for -4 to -6 and one for -7 or worse, and the two or three unsafe moves of their most common opponents. In neutral, wait for the whiff instead of pressing into it.
   - Drill: dummy records the opponent character's most common unsafe moves on block, random; punish each with the stock answer (`sf6-beating-unstable-players-exdojo`). Whiff punish: dummy walks in and out pressing a medium, punish the recovery with a medium or heavy (`sf6-footsies-101-exdojo`).
2. **Jump less, anti-air more.**
   - Own jumps at the opponent a round (2026-12-17): ≤1600 1.52, 1601-1799 1.08, 1800+ 1.01, notables 1.00; jump starts 2.59 against 2.06 / 2.07; jump attacks 1.38 against 0.92 / 0.90. Damage-share figures below are from the 2026-12-07 count: Jumping is 10% of their damage taken and unanswered jump-ins another 11% (1800+: 7% and 7%).
   - Anti-air rate climbs with the band (2026-12-17; arc specials such as dive kicks counted apart since 2026-12-16): jump-ins anti-aired when free to 32% at ≤1600, 38% at 1601-1799, 41% at 1800+, 44% for notables. The big step is ≤1600 to 1601-1799; above that it barely moves.
   - Set-winner: the ≤1600 winner anti-airs more (higher in 60% of 156 sets).
   - **Consistency over rate (2026-12-10):** the band average climbs (32% to 44%), and a player's own rate also swings about 14-18 points set to set; the off sets are the lost ones. Won vs lost sets: ≤1400 41% vs 31%, 1401-1600 34% vs 28%, notables 41% vs 34%. Players at ≤1600 won 32-36% of the sets where they anti-aired below their own median and 49-50% above it (2026-12-17 recount; at 1601-1799 there is no split, 55% both ways on 6 players). Coach both: a higher rate on the way to 1,600-1,800, and a steady rate every set (warm-up, watching for the jump once jump-ins start landing). Source: `reports\mr-band-growth-profile-2026-12-10.html`.
   - Tell them: jump over a button the opponent has committed to, not as the way in. Have one anti-air they do on reaction.
   - Drill: dummy random forward jumps at mid range, anti-air with one button only for 5 minutes (`sf6-how-to-jump-exdojo`; `sf6-dps-and-divekicks-exdojo` against dive-kick characters).
3. **Stop raw Drive Impact; spend Drive on Drive Rush.**
   - Drive Impact a round (2026-12-17): ≤1600 0.34, 1601-1799 0.17, 1800+ 0.14, notables 0.14. Since the armor fix (2026-12-16) it's no longer the worst button: it hits 33-35% and gets hit 19-22% in every group (the old 55-60% got-hit counted armor absorbs as hits). The gap is volume and value: net damage per Drive Impact 359 at ≤1600 against 435 at 1800+ and 470 for notables.
   - Drive Rush a round: 1.68 against 2.24 / 2.35. Burnouts: 0.31 against 0.22 / 0.21.
   - Tell them: Drive Impact is a read on a slow or committed button, or a reaction to the opponent's Drive Impact, not a neutral tool. Put the bar into Drive Rush (raw from neutral, or in combos) instead. Raw drive rush is low risk; it's only a problem when it keeps getting checked and the player doesn't adjust.
   - Drill: dummy random Drive Impact; counter-Drive Impact on reaction (`sf6-reactions-exdojo`).
4. **Turn hits into combos and finish rounds.**
   - Supers a round: ≤1600 0.24, 1800+ 0.33, notables 0.38. Lethal conversion 82% against 93% / 91%. Combo Drive Rush cancels: the ≤1600 winner does more (higher in 64% of sets).
   - Damage per decision press is the strongest set-winner at this level (winner higher in 84% of sets) but not a band gap against non-notable 1800+ (535 against 528; notables 666). Read it as "get more out of each hit", which is what wins their own sets.
   - Tell them: one confirm into Drive Rush and one corner route for their character; when the opponent is in kill range, spend everything (chess decision).
   - Check the character's route library before naming a Drive Rush route: not every button can Drive Rush cancel (e.g. A.K.I.'s 2MK can't; A.K.I.'s Drive Rush comes after Serpent Lash, see `sf6-character-notes`), and some characters' combo Drive Rushes are counted as raw Drive Rush.
   - Drill: the character's route library (`tools\combos\<char>.json`, `mcp__shotokan__combo_routes`): one midscreen and one corner route, 10 in a row each side.
5. **Mediums at mid range, not far-range pokes.**
   - Mediums a round: ≤1600 4.7, 1800+ 5.8, notables 6.2. Only 18% of ≤1600 presses happen at mid range against 30%, and 15% at far range, where about a third whiff.
   - Tell them: walk to the range where their best medium reaches, then press it or wait for the whiff. Fewer far-range buttons.
   - Drill: `sf6-footsies-101-exdojo` and `sf6-using-pokes-exdojo`.
6. **OD for combos and set plays, not cold.**
   - OD specials a round: ≤1600 1.04, 1800+ 0.79. ≤1600 players get hit after 13% of them against 7% for notables, and net about 325 damage each against 760.
   - Tell them: OD reversals are a read (`sf6-coach-shog` wake-up rules); OD in a combo or set play is the payoff.
7. **Take the corner; press less on wake-up.**
   - Set-winner: the ≤1600 winner holds the corner more (cornering share higher in 73% of sets). Notables corner 21% of the round against 14%.
   - Pressing on wake-up: 32% at ≤1600, 26% at 1800+, 25% notables. Perfect parries double (0.13 to 0.26).
   - Tell them: walk forward after a knockdown, carry with combos and throws. On wake-up, block first unless they've seen the opponent's habit.

**What isn't holding them back at ≤1600 (don't coach it first):** lights (about the same in every band), throws (0.68 a round against 0.68 at 1800+), pressing after blocking (37% against 35%), getting opened up while blocking (10% of damage taken against 12%), counter hits. Don't default to "tech more" (`sf6-coach-shog` throw rule).

## View 2 priorities: 1800+ to notables (2026-12-07), in order
At 1800+ the view 1 fundamentals are mostly in place: anti-air rate (37% against 38%), lethal conversion (93% against 91%), wake-up and after-block pressing, burnouts and perfect parries are about the same as notables. What's left is getting more out of each interaction and losing less on defense. 1800+ players (not notable) won 149 and lost 342 sets against notables.

1. **More damage per interaction.** Biggest gap and strongest set-winner.
   - Damage per decision press: 1800+ 528, notables 666; the winner is higher in 84% of top-level sets.
   - Combo Drive Rush cancels: 0.42 against 0.61 a round (winner higher 70%). Supers 0.33 against 0.38. Heavies 3.7 against 4.4, mediums 5.8 against 6.2.
   - Tell them: the optimal route from every common starter, including counter-hit and punish-counter versions (the combo libraries split CH/PC routes). Spend Drive on combos rather than on pressure: pressure Drive Rush cancels are the same (0.44 against 0.43) and don't separate winners (50%).
   - Drill: from their top three starters in sf6.db (`hits` by starter), the max-damage route with and without Drive, both sides.
2. **Take less damage.** Notables take 6,626 a round against 7,943; the loser takes more in 91% of sets. No single lens explains it (the shares are about the same), so it's fewer bad interactions overall: fewer presses into counter hits, fewer whiffs, fewer opened-up guesses. Look at the player's own top lenses and the opponent's top starters.
3. **Counter hits and punish counters.**
   - 2026-12-17 recount (counter flags only, T-61): counter hits 1.70 against 1.77 a round (winner higher in 70% of 848 sets); punish counters 1.06 against 1.24 (75% of 853); whiff punish rate 26% against 31% (61% of 259); throw techs punished 0.07 against 0.08 a round (66% of 656). The band gaps are small now; the set-winner splits carry this item.
   - Tell them: frame traps in pressure and buttons out where the opponent presses (`sf6-stagger-pressure-exdojo`, `sf6-spacing-traps-exdojo`, `sf6-coach-dualkevin` poke sequencing).
4. **Throw more, and take the corner.**
   - Throws 0.68 against 0.83 a round (winner higher 66%). Cornering share 15% against 21% (winner higher 73%).
   - Tell them: corner carry from throws and combos, then the strike / throw / shimmy loop there (`sf6-improving-shimmy-exdojo`, `sf6-delayed-throw-offense-exdojo`).

**Not a gap at this level:** anti-airs (41% against 44%, 2026-12-17), lethal conversion (77% against 81%), wake-up and after-block choices, burnouts, perfect parries, Drive Impact. Notables jump a little *more* (1.31 jump-ins a round against 1.03): at this level jumping isn't the problem, jumping at the wrong time is.

## Won vs lost sets: the in-set warning lights (2026-12-10)
Some stats barely change between bands but swing hard between a player's won and lost sets at every band; coach them as things to keep steady, and as signals to reset during a set. Won / lost, per round unless %: time cornered 13-17% / 19-23%; combo Drive Rush cancels 0.44-0.66 / 0.26-0.43; damage per decision press about 30% higher in wins; whiff punish rate 10-14 points higher in wins from 1401 up; own jumps anti-aired 20-22% / 26-29%; net damage per Drive Impact 400-800 / 40-290. Flat between wins and losses: pressure Drive Rush cancels, decision presses (1401+), after-block choices, burnouts, raw Drive Rush. Some are partly results of winning (combos, corner); read the direction, not cause. Full table: `reports\mr-band-growth-profile-2026-12-10.html`, section "What swings between won and lost sets".

## Character and matchup (both views)
The band numbers pool every character; the advice has to fit the player's character and the matchup before it's given (2026-12-07).
1. **Same character, same bands:** `python tools\mr_band_gaps.py history\sf6.db --char <Character> [--view high]`. Use it to check whether a gap holds for the character. Example: Cammy jump-ins are 3.5 a round at ≤1600, 1.9 at 1800+ and 2.2 for notables, so a Cammy is coached toward about 2 a round, not the all-character 1.0; Cammy anti-air rate is 16% at ≤1600 against 33% at 1800+, a bigger gap than the pooled one. Groups under 100 rounds are a hint, not a norm. The `--player` mode prints these columns for the player's main character.
2. **Character notes:** `sf6-character-notes` (baselines and how the character is played) and the character's coach or player skills where they exist (e.g. the Mai and A.K.I. notes, `sf6-coach-dualkevin` for Rashid). Translate each priority into the character's tools: which anti-air, which medium at mid range, which confirm into Drive Rush, which corner route (`tools\combos\<char>.json`).
3. **Notables on the same character:** for view 2 especially, compare with the notables who play it (`mcp__shotokan__notables_comparison`, `player_stats`, `move_usage`, `get_player_set_styles`) and say what they do differently, with numbers.
4. **Matchup:** when the advice is for a specific opponent or character, run `--player <name> --vs <OppCharacter>` and `--char <Character> --vs <OppCharacter>`, and use the matchup sources: the E.X. Dojo matchup notes in `sf6-character-notes`, `mcp__shotokan__character_matchup(s)` and sf6.db `v_char_matchups`, the opponent's frame data (`tools\frame_data\<char>.json`, SuperCombo) for punishes, and sf6.db `matchup_notes` (empty so far; add notes there when a matchup point is confirmed). Priorities shift by matchup: anti-air matters most against jump-heavy characters (Cammy, Juri, Jamie, Kimberly), Drive Impact reactions against Drive Impact-heavy players, fireball answers against zoners.
5. When a character or matchup point comes out of this that isn't written down yet, suggest it for `sf6-character-notes`, marked (suggested).

## Coaching one player
1. Run `python tools\mr_band_gaps.py history\sf6.db --player <name or CFN> [--vs <OppCharacter>]`. It picks the view from the player's median MR (under 1800: ≤1600 against 1800+; 1800+ or notable: 1800+ against notables). It prints the player's pooled numbers next to both bands, the same two bands for the player's main character, and which band each row is closer to ("above both" / "below both" when outside; whether that's good depends on the stat).
2. Pick the two or three priorities of that view where the player sits nearest the lower band. Check each against the character columns and `sf6-character-notes` before calling it a leak.
3. For each one: the number, two or three examples from their sets with round @ timer (sf6.db `hits`, `whiff_windows`, `punish_windows`, `jump_ins`, `press_outcomes`), what to do instead in the character's terms, and the drill.
4. Name what they already do like the higher band. Lead with it.
5. Tone: learning-focused and encouraging, no won-lost callouts (memory: encouraging player reports); name players, never pronouns.

Example, view 1 (Zastorial, 48 sets, MR median about 1560, 2026-12-07): closer to 1800+ on jumps (1.2 a round), anti-air (46%), raw Drive Rush and corner time; closer to ≤1600 on punish counters (0.25), whiff punishes (30%), combo Drive Rush cancels (0.14), supers (0.09) and Drive Impact (0.47). View 1 priorities 1, 4 and 3.

## Written reports (2026-12-12)
- **Next step first.** Coach a player toward the next MR step before the top: a player under 1,600 is compared with 1,201-1,400 / 1,401-1,600 / 1,601-1,800 and coached to 1,600 ("let's get these players to 1600 before we worry about 1800"). The view 1 priorities still apply; pick the ones where the player is behind even the group at their own level.
- A report uses the `mr-band` format of `shotokan-report` (skill-refs\shotokan-report\formats.md): the band table, Priority 1-3 with examples and drills, neutral buttons and distances, oki structure, and the three hardest matchups against higher-MR games.

## In reviews
In a Full review, add the band check for each player (view by MR): which two or three priorities showed up in this set, with evidence, as story rows or fixes, in the character's terms. Quick reviews don't need it.

## Updating (every few hundred new rounds in a band, or when the player asks)
1. `python tools\mr_band_gaps.py history\sf6.db --out skill-refs\sf6-mr-band-coaching\band-gaps-<date>.md`, and the same with `--view high --out ...\band-gaps-high-<date>.md`. Keep the old files.
2. Compare with the last files. A priority stays when its band gap and set-winner split still point the same way; reorder by size of gap; drop or demote one that flips; add one that opens up (check the lens table and button mix).
3. Edit the priorities and the group counts above, and add a line to the log below (date, sample, what changed).
4. **Other bands (checked 2026-12-07):**
   - ≤1400: 28 players, 423 rounds. Same direction as ≤1600, only steeper: jump attacks 2.2 a round (1401-1600: 1.5), Drive Impact 0.59 (0.34), whiff punish rate 17% (32%), Drive Rush 1.1 (2.0), perfect parries 0.06 (0.16). Same priority list, with jumping, Drive Impact and punishing weighted more. Split it into its own band at about 1,000 rounds, or sooner if its priorities start to differ.
   - Below Master (no MR): 11 players, 181 rounds; too few, and replays below Master are rarely captured. Revisit when the Newbie Fight Club batches add more.
   - To add a band: add it to `GROUPS` and `band()` in the script and give it its own priority list here.

**Metrics registry (2026-12-10):** `mr_band_gaps.py` reads its stats from the metrics registry (`tools\shotokan\metrics.py`, `tools\docs\metrics.md`) and the stored per-set `rounds` counter. The numbers didn't change (checked against the 2026-12-09 output); some labels did (e.g. "Jumps in" is now "Own jumps at the opponent"; `jump_ins_*` are jumps faced, `jumps_in_*` the player's own). `py tools\cli.py recount bands ...` runs it.

## Change log
- 2026-12-17: recount after the 12-16 re-analysis, the counter-flag fix (T-61), Drive Impact armor, arc specials out of anti-airs, T-87 and T-104 (`band-gaps-2026-12-17.md`, `band-gaps-high-2026-12-17.md`; <=1600 340 players / 3,921 rounds, 1601-1799 427 / 6,168, 1800+ 340 / 2,667, notables 445 / 17,230; 192 low and 1,336 high decided sets). Anti-air now climbs with the band (32 / 38 / 41 / 44%), so 'the band average barely climbs' is dropped (the player asked for the recount). Punish counters are no longer a band gap (1.20 / 1.30 / 1.06 / 1.24). Drive Impact gets hit 19-22%, not 55-60%. Lethal conversion 61 / 71 / 77 / 81%, combo Drive Rush 0.41 / 0.84 / 0.52 / 0.66.
- 2026-12-15: recount after two analyzer fixes (`band-gaps-2026-12-15.md`, `band-gaps-high-2026-12-15.md`; <=1600 331 players / 3,851 rounds, 1601-1799 5,560, 1800+ 2,646, notables 413 players / 16,177; 192 low-vs-low and 1,262 high decided sets). (1) A player being thrown was read as a whiffed throw tech punished by the throw: about half of "throw techs punished" and "own throw techs punished" were false. Now 0.05 / 0.08 / 0.07 / 0.08 and 0.07 / 0.08 / 0.09 / 0.07 a round, so the 2026-12-12 jump from 0.07 to 0.19 between <=1600 and 1601-1799 was the bug, not a band gap; don't coach it. (2) Teched throws in oki and pressure strings were counted as landed; landed-throw and string-damage numbers changed.
- 2026-12-12: whiff punishes exclude throws (the player): whiffed throw techs punished (shimmies) and whiffed throws punished are their own stats with the throw stats. Recount `band-gaps-2026-12-12.md` / `band-gaps-high-2026-12-12.md` (≤1600 324 players / 3,786 rounds; 192 low-vs-low and 1,095 top-level decided sets). Whiff rates drop by about a third in every band; the low-vs-low whiff set-winner split is now only 30 sets (43%), so don't quote it. Throw techs punished jump from 0.07 to 0.19 a round between ≤1600 and 1601-1799.
- 2026-12-10: anti-air consistency (the player: consistency matters even though the band rate barely climbs) and the won vs lost section; Drive Impact metrics now in the registry (drive_impacts, drive_impact_hit_pct, drive_impact_beaten_pct, drive_impact_net, drive_impact_reactions).
- 2026-12-10: recount (`band-gaps-2026-12-10.md`, `band-gaps-high-2026-12-10.md`; ≤1600 241 players / 2,868 rounds, 1601-1799 4,811, 1800+ 2,985, notables 254 players / 10,917; 121 low-vs-low and 947 high decided sets). Two changes behind the numbers: (1) the punish fix (obs-0068): close block punishes are now 66 / 71 / 80 / 76%, not 43-56%; (2) notables now include the Buckler top 500 / top 20 per character (254 players, was 74), which moves many players out of 1800+. Priorities hold: damage per decision press is the strongest low-level set-winner (89% of 121), whiff punishes climb 26 / 39 / 41 / 47%, cornering 74% of 121. Also fixed: a re-ingest had erased the opponent's MR on custom-room and casual sets since 2026-12-09 (migration 0002 refilled it from game 1), which had emptied the ≤1600 band in a first recount that day.
- 2026-12-09: recount (`band-gaps-2026-12-09.md`; ≤1600 179 players / 1,614 rounds, 1601-1799 4,096, 1800+ 3,618, notables 7,517; 87 low-vs-low decided sets). Priorities hold. Lethal conversion is counted more strictly since 2026-12-08: ≤1600 63%, 1601-1799 74%, 1800+ 83%, notables 81%, now the steadiest climb between bands (the numbers in View 1 item 4 are from the old count). Close block punishes 43 / 49 / 54%, whiff punishes 27 / 43 / 41%, jumps 2.03 / 1.43 / 1.06 a round, Drive Impact 0.38 / 0.15 / 0.11. Damage per decision press is the strongest low-level set-winner (86% of 87 sets).
- 2026-12-07: Drive Rush advice must come from the character's route library (A.K.I. 2MK correction, the player).
- 2026-12-07: view 2 (1800+ to notables) and the character and matchup step added; ≤1400 and below Master checked, not split yet.
- 2026-12-07: created from 1,327 ≤1600 rounds (140 players) and 74 low-vs-low decided sets. Notables separated from 1800+; with them separated, damage per decision press is a set-winner at ≤1600 but not a band gap against non-notable 1800+.
