---
name: "sf6-mr-band-coaching"
description: "What separates MR bands in sf6.db (to 1800+, then toward notables), with priorities, drills and a per-player check, through the character and matchup. Use for climbing advice, MR-band reports and the Full review band check."
---

# MR band coaching

Two views, built from what sf6.db shows separates the bands:
- **View 1, ≤1600 to 1800+:** for players at or below about 1600 MR. Players at 1601-1799 use it too, for the rows where they still sit near ≤1600.
- **View 2, 1800+ to notables:** for players at 1800+ who want to play like the notable players.

Either way, run the advice through the player's character and matchup (section *Character and matchup*) before giving it. This is a living skill: the numbers come from `tools\mr_band_gaps.py`, and the advice changes when a recount changes them (2026-12-07). The player's own rules in `sf6-coach-shog` still override anything here.

## Data behind it
- Current numbers: `skill-refs\sf6-mr-band-coaching\band-gaps-2026-12-26.md` (view 1) and `band-gaps-high-2026-12-26.md` (view 2); the priorities below were written on 2026-12-07 and their numbers are from the 2026-12-26 recount unless dated otherwise. Read the file before quoting a number; quote its date.
- Groups (MR at the start of the set; excluded sets left out): ≤1600, 1601-1799, 1800+ (notables kept out), Notables (flagged `notable`, any MR). On 2026-12-26: 845 / 659 / 523 / 574 players; 10,695 / 10,436 / 4,272 / 25,858 rounds.
- Two kinds of evidence, and the advice uses both:
  - **Band gap:** the lower band's rate differs from the higher band's.
  - **Set-winner:** in sets between players of the lower level, the winner does more of it: what wins *now*, at their level. View 1 pool: both players ≤1600, neither notable (613 decided sets on 2026-12-26). View 2 pool: both players 1800+ or notable (2,142 decided sets on 2026-12-26).
- **Caveats to repeat when quoting:** each band mostly plays its own level, so hit rates and damage per press are measured against different opponents; many ≤1600 players are opponents from the player's and the training group's sets, not a random sample; characters differ (next sections).

## View 1 priorities: ≤1600 to 1800+ (2026-12-07, numbers 2026-12-26), in order
Each has the evidence, what to tell the player, and a drill. Pick the two or three a player is furthest behind on, not all of them.

1. **Punish what's free.** A band gap on how often and on how much.
   - **Stays first (2026-12-26), though it isn't the biggest gap:** it's free damage and advantage, and in most cases it doesn't need a difficult reaction. A blocked unsafe move is known in advance; a whiff punish does need more reaction, so start with block punishes.
   - (2026-12-26; ≤1600 / 1601-1799 / 1800+ / notables.) Block punishes 66% / 76% / 77% / 80%. Whiffed buttons punished 36% / 39% / 38% / 43% (recounted 2026-12-27 with the full whiff length, obs-0090: a step to notables, no clear gap below them; 15f+ windows, ground normals only; since 2026-12-18 every punished whiff counts as a chance and whiffers without a box library get a learned reach (obs-0083), so don't compare with the 18-33% of earlier recounts); the ≤1600 winner converts more in 59% of 274 sets. The size of the punish is the bigger gap: the best starter available is used on 47% of punishes at ≤1400 and 56% at 1401-1600, against 75% at 1800+ and 77% for notables. Throw techs punished (shimmy punishes, counted apart) 0.06 / 0.08 / 0.06 / 0.08 a round: not a gap. Punish counters a round (flagged captures only, T-61) 1.34 / 1.30 / 1.11 / 1.23: not a band gap, but the ≤1600 winner has more in 68% of 502 sets. Ranged (mid) block punish windows stay internal (T-158): never quote them as a band figure.
   - Tell them: learn one punish for -4 to -6 and one for -7 or worse, and the two or three unsafe moves of their most common opponents. In neutral, wait for the whiff instead of pressing into it.
   - Drill: dummy records the opponent character's most common unsafe moves on block, random; punish each with the stock answer (`sf6-beating-unstable-players-exdojo`). Whiff punish: dummy walks in and out pressing a medium, punish the recovery with a medium or heavy (`sf6-footsies-101-exdojo`).
2. **Jump less, anti-air more.**
   - Own jumps at the opponent a round (2026-12-26): ≤1600 1.59, 1601-1799 1.19, 1800+ 1.01, notables 1.00; jump starts 2.79 against 2.06 / 2.08; jump attacks 1.56 against 1.02 / 0.97. Jumping is 8% of their damage taken and unanswered jump-ins another 8% (1800+: 8% and 7%). Jumping less isn't what wins their own sets (the ≤1600 winner jumps more in 52% of 588); it's what the next bands do.
   - Anti-air rate climbs with the band (2026-12-26; arc specials such as dive kicks counted apart since 2026-12-16): jump-ins anti-aired when free to 31% at ≤1600, 38% at 1601-1799, 42% at 1800+, 44% for notables. The big step is ≤1600 to 1601-1799; above that it barely moves.
   - Set-winner: the ≤1600 winner anti-airs more (higher in 60% of 514 sets, 2026-12-26).
   - **Consistency over rate (2026-12-10):** the band average climbs (31% to 44%), and a player's own rate also swings about 13-18 points set to set; the off sets are the lost ones. Won vs lost sets (2026-12-26): ≤1400 34% vs 26%, 1401-1600 35% vs 29%, 1601-1799 43% vs 37%, notables 47% vs 40%. Sets won when a player anti-aired below their own median and above it: ≤1400 33% / 56% (9 players), 1401-1600 37% / 45% (16), 1601-1799 40% / 54% (15; the 2026-12-17 count saw no split there on 6 players), notables 60% / 71% (101). Only the notables' split is solid; the lower bands are a hint, and 1800+ has 1 player. Coach both: a higher rate on the way to 1,600-1,800, and a steady rate every set (warm-up, watching for the jump once jump-ins start landing). Source: `reports\mr-band-growth-profile-2026-12-10.html`.
   - Tell them: jump over a button the opponent has committed to, not as the way in. Have one anti-air they do on reaction.
   - Drill: dummy random forward jumps at mid range, anti-air with one button only for 5 minutes (`sf6-how-to-jump-exdojo`; `sf6-dps-and-divekicks-exdojo` against dive-kick characters).
3. **Fewer cold Drive Impacts; spend Drive on Drive Rush.**
   - Drive Impact a round (2026-12-26): ≤1600 0.41, 1601-1799 0.19, 1800+ 0.14, notables 0.14. It hits 31-36% and gets hit 19-24% in every group. The gap is volume, and value only against the notables: net damage per Drive Impact 347 at ≤1600, 411 at 1601-1799, 339 at 1800+, 481 for notables. (The 2026-12-17 count had 1800+ at 435; that lead is gone.) How many are thrown doesn't pick the ≤1600 winner (52% of 495 sets); what each one nets does (60% of 392).
   - By context (2026-12-21, T-162 `drive_impact_events`, after the T-162b fixes; net = life dealt minus taken to the end of the next exchange; `py tools\cli.py driveimpact table [--player] [--char]`): share of the group's Drive Impacts and net each, ≤1600 / notables, recounted 2026-12-26: cold read 36% +544 / 30% +1,007; vs a committed move 44% +232 / 39% +659 (about half of those are likely reactions, 15+ frames into the move; 2026-12-21); in a combo 7% +1,135 / 15% +1,575; answer to their Drive Impact 10% +2,944 / 9% +3,377; on wake-up 3% +608 / 7% +1,291. Samples: ≤1600 4,430, 1601-1799 2,000, 1800+ 606, notables 3,647 Drive Impacts. Game state (2026-12-21): notables throw 41% of theirs at a burnt-out opponent against 20% at ≤1600, and every band nets most there (+971 to +1,523). The opponent cornered with Drive nets +937 across all bands; after the 17 Dec patch (no perfect parry on Drive Impact: 0 of 1,467) +1,007 against +910 before (378 vs 1,005), no clear change yet. Wall stuns on opponents who weren't burnt out still net about +2,000 (a combo follows). Samples for the game-state figures (2026-12-21): ≤1600 1,957, 1601-1799 1,256, 1800+ 489, notables 2,823 Drive Impacts. The old `drive_impact_hits` counted only combos the Drive Impact started; use the per-context metrics (`di_*`) instead.
   - Drive Rush (all kinds) a round, 2026-12-26: 2.11 against 2.23 / 2.44, a smaller gap than on 2026-12-07 (1.68 against 2.24 / 2.35). Raw Drive Rush is level (1.25 against 1.28). Burnouts: 0.32 against 0.25 / 0.20.
   - Tell them: the gap is where the Drive Impacts go, not how many hit. Fewer cold ones in neutral and fewer thrown into a committed move without reacting to it (the two lowest-value uses at ≤1600, 80% of theirs); more into combos, on a burnt-out opponent, and as an answer to the opponent's Drive Impact (the best use in every band). Against a committed move it's a read or a reaction; the reaction is the one to train. Put the bar saved into Drive Rush (raw from neutral, or in combos). Raw drive rush is low risk; it's only a problem when it keeps getting checked and the player doesn't adjust.
   - Drill: dummy random Drive Impact; counter-Drive Impact on reaction (`sf6-reactions-exdojo`).
4. **Turn hits into combos and finish rounds.**
   - Supers a round (2026-12-26): ≤1600 0.25, 1800+ 0.32, notables 0.40. Lethal conversion 60% against 76% / 80% (from before T-242's Ryu labels). Combo Drive Rush cancels: 0.45 against 0.53 / 0.65, and the ≤1600 winner does more (higher in 69% of 535 sets).
   - Damage per decision press is the strongest set-winner at this level (winner higher in 79% of 613 sets) and a small band gap against non-notable 1800+ (515 against 558; notables 637). Read it as "get more out of each hit", which is what wins their own sets.
   - Tell them: one confirm into Drive Rush and one corner route for their character; when the opponent is in kill range, spend everything (chess decision).
   - Check the character's route library before naming a Drive Rush route: not every button can Drive Rush cancel (e.g. A.K.I.'s 2MK can't; A.K.I.'s Drive Rush comes after Serpent Lash, see `sf6-character-notes`), and some characters' combo Drive Rushes are counted as raw Drive Rush.
   - Drill: the character's route library (`tools\combos\<char>.json`, `mcp__shotokan__combo_routes`): one midscreen and one corner route, 10 in a row each side. For each starter and hit type, pick the best common route (the most-used among notables, or the highest median damage for the resources), plus an easier step-up if it's hard (`shared-core-review`, Combo drills; 2026-12-20).
5. **Mediums at mid range, not far-range pokes.**
   - 21% of ≤1600 decision presses are neutral presses at mid range against 28% at every band above, and 14% at far range against 10-12%, where about 30% whiff at every band (2026-12-26). It's where they press, not how many mediums: mediums a round are no longer a gap (5.92 against 5.47 / 5.70; 4.7 against 5.8 / 6.2 on 2026-12-07).
   - Tell them: walk to the range where their best medium reaches, then press it or wait for the whiff. Fewer far-range buttons.
   - Drill: `sf6-footsies-101-exdojo` and `sf6-using-pokes-exdojo`.
6. **Take the corner; press less on wake-up.**
   - Set-winner: the ≤1600 winner holds the corner more (cornering share higher in 69% of 613 sets, 2026-12-26). Notables corner 19% of the round against 15%.
   - Pressing on wake-up: 33% at ≤1600, 27% at 1800+, 25% notables. Perfect parries double (0.12 to 0.24).
   - Tell them: walk forward after a knockdown, carry with combos and throws. On wake-up, block first unless they've seen the opponent's habit.

**What isn't holding them back at ≤1600 (don't coach it first):** lights (about the same in every band), throws as a band gap (0.68 a round against 0.62 at 1800+), pressing after blocking (36% against 33%), getting opened up while blocking (16% of damage taken against 17%), counter hits. Landing throws still wins their own sets: the ≤1600 winner lands more in 61% of 553 sets (2026-12-26), so encourage the throw as offense without calling it the gap. Don't default to "tech more" (`sf6-coach-shog` throw rule). OD specials are off the list too (2026-12-26): 1.03 a round against 1.04 at 1800+, hit after 12% in both, 451 damage each against 488; raise it only when the player's own OD use costs them.

## View 2 priorities: 1800+ to notables (2026-12-07, numbers 2026-12-26), in order
At 1800+ the view 1 fundamentals are mostly in place: anti-air rate (42% against 44%), lethal conversion (76% against 80%), wake-up and after-block pressing, burnouts and perfect parries are about the same as notables. What's left is getting more out of each interaction and losing less on defense. 1800+ players (not notable) won 134 and lost 465 sets against notables (2026-12-26).

1. **More damage per interaction.** Biggest gap and strongest set-winner.
   - Damage per decision press: 1800+ 558, notables 637; the winner is higher in 84% of 2,142 top-level sets.
   - Combo Drive Rush cancels: 0.53 against 0.65 a round (winner higher 74%). Supers 0.32 against 0.40. Heavies 3.8 against 4.3, mediums 5.5 against 5.7.
   - Tell them: the optimal route from every common starter, including counter-hit and punish-counter versions (the combo libraries split CH/PC routes). Spend Drive on combos rather than on pressure: pressure Drive Rush cancels are the same (0.40 against 0.41) and don't separate winners (51%).
   - Drill: from their top three starters in sf6.db (`hits` by starter), the max-damage route with and without Drive, both sides.
2. **Take less damage.** Notables take 6,978 a round against 7,984; the loser takes more in 92% of sets. No single lens explains it (the shares are about the same), so it's fewer bad interactions overall: fewer presses into counter hits, fewer whiffs, fewer opened-up guesses. Look at the player's own top lenses and the opponent's top starters.
3. **Counter hits and punish counters.**
   - 2026-12-26 recount (counter flags only, T-61): counter hits 1.72 against 1.78 a round (winner higher in 70% of 1,597 sets); punish counters 1.11 against 1.23 (73% of 1,598); whiff punish rate 38% against 43% (57% of 1,213; recounted 2026-12-27, obs-0090; since the 17 Dec patch the two are level, 43% against 44%, a hint); throw techs punished 0.06 against 0.08 a round (67% of 1,019). The band gaps are small; the set-winner splits carry this item.
   - Tell them: frame traps in pressure and buttons out where the opponent presses (`sf6-stagger-pressure-exdojo`, `sf6-spacing-traps-exdojo`, `sf6-coach-dualkevin` poke sequencing).
4. **Throw more, and take the corner.**
   - Throws 0.62 against 0.78 a round (winner higher 67%). Cornering share 15% against 19% (winner higher 70%).
   - Tell them: corner carry from throws and combos, then the strike / throw / shimmy loop there (`sf6-improving-shimmy-exdojo`, `sf6-delayed-throw-offense-exdojo`).

**Not a gap at this level:** anti-airs (42% against 44%, 2026-12-26), lethal conversion (76% against 80%), wake-up and after-block choices, burnouts, perfect parries, how many Drive Impacts. Notables jump as much (1.00 jump-ins a round against 1.01): at this level jumping isn't the problem, jumping at the wrong time is.

## Won vs lost sets: the in-set warning lights (2026-12-10, numbers 2026-12-26)
Some stats barely change between bands but swing hard between a player's won and lost sets at every band; coach them as things to keep steady, and as signals to reset during a set. Won / lost, per round unless %: time cornered 12-16% / 19-22%; combo Drive Rush cancels 0.52-0.78 / 0.34-0.47; damage per decision press 28-41% higher in wins; throws 0.74-0.89 / 0.54-0.66; whiff punish rate 6-8 points higher in wins at every band but 1800+ (1 point; 2026-12-27); own jumps anti-aired 19-24% / 25-33%; net damage per Drive Impact 568-698 / 114-193. Flat between wins and losses: pressure Drive Rush cancels, decision presses (1401+), after-block choices, burnouts, raw Drive Rush. Some are partly results of winning (combos, corner); read the direction, not cause. Full table: `reports\mr-band-growth-profile-2026-12-10.html`, section "What swings between won and lost sets".

## Character and matchup (both views)
The band numbers pool every character; the advice has to fit the player's character and the matchup before it's given (2026-12-07).
1. **Same character, same bands:** `python tools\mr_band_gaps.py history\sf6.db --char <Character> [--view high]`. Use it to check whether a gap holds for the character. Example: Cammy jump-ins (dive kicks counted apart since 2026-12-16) are 2.1 a round at ≤1600, 1.3 at 1800+ and 1.3 for notables (2026-12-26; 340 / 177 / 3,400 rounds), so a Cammy is coached toward about 1.3 a round, not the all-character 1.0; Cammy anti-air rate is 24% at ≤1600 against 39% at 1800+, a bigger gap than the pooled one. Groups under 100 rounds are a hint, not a norm. The `--player` mode prints these columns for the player's main character.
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

## Updating and change log
Recount every few hundred new rounds in a band, or when the player asks: the steps, the other-bands check and the dated change log are in `skill-refs\sf6-mr-band-coaching\updating.md`. Latest recount: 2026-12-26 (the pair named under Data behind it).
