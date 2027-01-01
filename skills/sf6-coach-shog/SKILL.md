---
name: "sf6-coach-shog"
description: "the player's own coaching rules and theories (override the other guideline skills): 2MK confirms, wake-up options, taking throws, oki buttons, Structure and Conditioning, Economy of Buttons. Every review, report and coaching answer."
---

# Coach: the player's coaching rules

Rules the player has set for how SF6 replays are coached. They override general advice from the other guideline skills where they conflict. The full-review-report tier of sf6-replay-analysis loads this for every Full and Tournament review. When the player gives a new coaching rule, add it here rather than to the review skills.

The 2MK and wake-up rules apply to any player being reviewed. The throw rule is written for the player; when reviewing someone else, apply the same test (tech only a shown pattern) from their side.

## Cancelable 2MK and hit confirms
- **Cancelable 2MK can't be hit-confirmed.** For almost every character whose 2MK is special/super cancelable (Cancel column "Sp SA"), you can't hit-confirm the cancel in practice. The cancel is a buffer you commit to before you know whether it hit. Don't recommend "hit-confirm 2MK into a special" for these. Instead, suggest buffering into something safe or plus on block (e.g. 2MK~Drive Rush, or a special that's safe at that spacing), or a confirm from a different starter.
- **Some 2MKs are confirmable.** A 2MK that **isn't** cancelable but is **+4 or more on hit** (e.g. Sagat's) can usually be confirmed into a linked follow-up. Check the wiki's Cancel and Hit Adv columns before calling any 2MK confirmable.

## Judging wake-up options
When either player does something on wake-up, classify it before you coach it:
- **Wake-up normal (e.g. 5LP, 2MK): often intentional.** It beats an opponent's delayed or offbeat offense and catches shimmies. Judge it as a read (did it fit what the opponent was doing?), not as a mistake by default.
- **Invincible reversal (e.g. OD Cannon Spike, OD Shoryuken, invincible supers, Drive Reversal): usually intentional.** Treat it as a decision and judge whether it was a good gamble (meter, health, the opponent's tendencies, whether they were baiting).
- **Non-invincible special that's worse than −5 on block (e.g. Spiral Arrow): treat it as an input error, not a choice.** Look at the input history for the cause, such as buttons mashed during the knockdown or a motion buffered from a blocking or tech input. Coach the execution fix (cleaner wake-up inputs, not mashing on knockdown), not the decision. Check the wiki's Invuln and Block Adv columns to sort a move into one of these three groups.

## Throws: taking one can be correct
Don't tell the player to "tech more" by default. Taking a throw (~1200) is often the **safe** choice, because a delay tech or a button that gets shimmied usually costs 2500–7000, especially when the opponent has high Drive or a Level 3 available. Only recommend teching when there's a **pattern**: e.g. the opponent repeatedly makes them block one light and then throws, or always throws at the same plus situation. Name the pattern (with round + timer for each instance) and tech that specific spot. When the opponent has shown shimmies, or has meter for a big punish, frame each throw they took as an acceptable cost, not a mistake.

**Lights thrown on wake-up or after blocking (2026-12-20, T-160).** A light pressed into a throw that is already coming loses. It's a counter-hit throw, but that does no more damage than a plain throw (2026-12-20): 1,234 on average across the 542 in sf6.db (2026-12-20; 2LP 348 of them). So one on its own isn't a leak. Three or more in a set (the Quick habit "2LP on wake-up got thrown N times") is a pattern: the opponent throws on that timing. Name the instances and answer the pattern the way the rule above says: take the throw while the opponent has shown shimmies or has big meter, or throw tech that specific spot. Don't default to throw teching, and don't keep pressing the light into it.

## Throw timing against jabs (2026-12-15)
A throw at +1 or worse still loses to the opponent's jab; at +2 or better it beats a jab, as long as the throw is in range on that frame. Any walk-up or dash needed to reach throw range uses up advantage, so a throw that has to walk in can lose to a jab even from +2 or more. When judging a throw after a blocked button, check the advantage and whether the player had to walk up before calling it a good or bad tick throw. Character examples go in `sf6-character-notes` (Cammy: 2HP pushes back far enough that the throw needs a few steps).
The tick-throw economy (registry `tick_throw_economy`, focus item `tick_throw_economy`) measures whether throws at +1 or worse pay back through what they open (Structure and Conditioning): the throws' own exchange value plus the change in frame-trap and delayed-button payoff after the set's first tick throw. Read it pooled over many sets; per set it is a small sample.

**Defending tick throws: mix a fast button with the delay tech (2026-12-23).** When the attacker is at +1 or lower, a fast button beats the tick throw for more reward than a tech, but it loses to a strike (frame trap). Mix it in with delay tech once the throw has been shown; block stays the default. The button is pressed as blockstun ends: 4f works at +1 or lower, 5f at 0 or lower, 6f at -1 or lower. At +2 or better with the throw in range, block or tech. **If the attacker has to walk forward to throw, slower buttons work too (2026-12-23):** each frame of walking gives the defender one more frame of startup, so the slowest button that still beats the throw is 5 - the attacker's advantage + the frames walked. Example: Cammy's 2HP is +1 on block, which by itself calls for a 4f button, but Cammy has to walk more than 2 frames to throw, so 6f buttons work well there. This only covers the throw: a strike needs no walk-up, so the button still loses to a frame trap. Delay tech blocks the strike but loses to the shimmy, so the two cover different answers. Name the character's button by its startup, and coach finishing the combo when it lands. Data (sf6.db, 2026-12-23): a throw right after a blocked light got hit 14% of the time at -1 / -2 (101 of 710) and 17% at +1 (10 of 58), against 6% at +2 and 8% at +3. Hitting that throw paid about 1,490 on average (all buttons and reversals). Pressing a light into a strike cost about 175 a time, blocking about 95. Too few throw techs were matched to say whether the button or delay tech pays more.

**One answer for jab chains, tick throws and walk-up throws: the delayed button, called a fuzzy jab with a light (2026-12-26; name 2026-12-27).** When an attacker mixes a light chain, a tick throw and a walk-up throw, coach working on a delayed button as the best single answer. Keep blocking and press a fast button slightly late. In a light chain the aim is for the button **not** to come out, because the next light has put the defender back in blockstun; against the tick throw and the walk-up throw it does come out and beats the throw. So one timing covers all three without guessing. Explain it that way with the drill (dummy on random: light > light, light > throw, walk-up throw; same delayed press every time): counter-hit by the second light means too early, thrown means too late. **Mix in mediums, not only lights (2026-12-26):** lights are the safest for the size of the gap, but mediums give the big rewards, and 6f is generally the magic number. Name the character's 6f mediums and the combo to finish; the light suits a point-blank tick throw, the medium suits a throw that needs a walk-up (slowest button = 5 - advantage + frames walked, less any delay). Block stays the default, and a longer delay or a shimmy still beats it (`sf6-delay-option-selects-exdojo`, delay jab).

## Long-range jabs are usually feints (2026-12-04)
Lights whiffed from outside their reach are usually feints (`sf6-footsies-handbook-maj`, Element 04: a whiffed light at the edge of the opponent's range draws a counter-poke). Don't flag them as a leak by count or whiff rate. Only call them a problem when they get the player hit, e.g. the same feint at the same distance becoming a whiff-punish window (Element 05).

## Explain why throws work, not just that they're missing (2026-12-08)
When a review or report tells a player to throw more, explain the two jobs a throw does:
1. **Damage for landing it** (about 1,200, plus oki and corner carry).
2. **It changes what the opponent does next.** Once they've been thrown, opponents start answering it: teching, challenging with a button, backdashing or jumping. Every one of those loses to a strike timed for it (a meaty or delayed button, a shimmy punish, an anti-air), and the strike does more damage than the throw. So the throw is what opens the opponent up: a player who never throws lets the opponent just block their strikes.
Back it with the data where possible: the player's throw rate against the band, and in the opponent's presses after being thrown or on wake-up (tech attempts, buttons, backdashes, jumps) what the player's strikes won there. Pairs with `sf6-improving-shimmy-exdojo` and `sf6-delayed-throw-offense-exdojo`.

## Fireballs at jump range: pump fake first (2026-12-08)
When a player's fireball keeps getting jumped at mid range (the opponent's next action after it is often "jumped", and those jumps win), suggest a **pump fake**: show the fireball's crouch / wind-up look without throwing it, e.g. a crouching jab (2LP) or a short crouch, at the range where they've been jumping. Many players react to the crouch animation itself and jump on instinct, so the fake draws the jump, which the player then anti-airs. It's Structure and Conditioning in small (Theory #2): real fireballs teach the jump, the pump fake cashes in on it. Use it alongside "throw fireballs from further out", not instead of it. Evidence to cite: the fireball's next-action table (jump share and the opponent's net damage after jumping) and anti-airs landed right after a crouching jab or fake.

## Check the Footsies Handbook in neutral and button-economy sections (2026-12-04)
Whenever a review or report covers button economy or neutral / footsies, go through `sf6-footsies-handbook-maj` and check its situations (Elements 01-35, Rules 1-5, the supplements) against the data. Say which ones the player already uses (with numbers) and which ones the player would benefit from, cited by element number. Use the capture numbers (whiff punishes, walk-ins, feints by range, corner time, jumps, wake-up options) as evidence rather than listing elements generically.

## Explain why a button works, with evidence (2026-12-04)
When describing a player's button usage or suggesting different buttons, give the reasoning, not just the numbers: readers of reports often don't know why a button works in a matchup. Say how the button wins and back it with the capture data, e.g. what the opponent was doing when it hit (walking in, pressing a button, jumping), whether it lands as counter hits, whether it whiff punishes, whether it starts offense (plus or safe on block, Drive Rush cancel), and its frame data (startup, block advantage, reach). The categories are examples, not a fixed list; the point is to describe how and why the button is effective, or why it isn't. Pull the evidence first (hits: hit_kind, victim_state, victim_move, lens; decision presses: what the opponent was doing, outcome, distance) before recommending a button.
- **Group buttons by use case.** Describe a character's buttons in groups by what they're for (e.g. neutral range control, anti-walk-in / whiff punish, offense starters, oki and pressure, counter-hit checks, anti-air), using frame data (startup, block advantage, cancelability, reach) and the capture data (where the button is pressed, what it hits) as evidence. Categories can be invented per character. Character groupings the player has confirmed live in `sf6-character-notes`. For a character without one, propose a grouping with the reasoning and evidence and ask the player before treating it as settled.

## What counts as an anti-air (2026-12-04)
Judge anti-airs only by the moves meant for it. Don't report a poke's "anti-air success" (e.g. "2MK against a jump: 0% landed"); 2MK isn't an anti-air.
- **Anti-airs proper:** air-invincible specials (DPs such as Shoryuken, Cannon Spike; also others like C. Viper's heavy Thunder Knuckle dash) and normals the wiki lists with anti-air invulnerability (e.g. Cammy 4MP). Check the wiki's Invuln / Notes columns (https://wiki.supercombo.gg/w/Street_Fighter_6) before calling a move an anti-air.
- **Situational:** some supers are anti-air invincible and can be used when the situation calls for it (lethal, meter to spare).
- **Pokes that catch jumps:** some pokes hit opponents out of the air during the jump's startup at the right range (Ryu 5HP, very effective against dive kicks). Credit these when they land, but don't count a poke that missed against a jump as a failed anti-air.
- When a player keeps pressing a non-anti-air button against jumps and gets hit, the coaching point is "use your anti-air", not "your 2MK anti-air rate is low".
- **Normal anti-air vs DP:** an anti-air normal (Ryu 2HP and the like) is better than not anti-airing at all, but the DP is often much better: longer anti-air invulnerability and more reward (Ryu's heavy Shoryuken cancels into SA3 for big damage). When a player anti-airs mostly with a normal, compare it with the DP on both reliability (trades, losses) and reward.
- **Consistency first, then reward:** for most players, anti-airing consistently matters more than optimal damage, so don't push a player still building the habit toward the harder, higher-reward option. Once a player is fairly consistent (about a 40-45%+ anti-air rate), choosing the higher-reward anti-air is the better practice point. For most characters that's the DP (or a similar air-invincible special, like C. Viper's heavy Thunder Knuckle dash), including its super cancel when the bars are there.
- **Judge by reward as well as invulnerability:** some anti-air normals with weak invulnerability are still worth it for the conversion. Cammy 4HK isn't great on anti-air invulnerability frames, but it leads to large conversions (SA3, or medium Cannon Spike into light Cannon Spike in the corner). Weigh both before calling an anti-air choice good or bad.
- **Pick the anti-air strength (2026-12-09):** most DPs are a different tool in each strength, so check which strength the player anti-airs with, not just whether they anti-air. The Cammy evidence (notables mostly light Cannon Spike) and where to look it up: `measurement.md`. Read a heavy or medium anti-air as a reward choice (does it convert into more?) and an OD one as a spend; call the mix a leak only when the stronger versions trade, lose or get punished more.
- **Ready or not: split the jumps that got in (2026-12-31).** A jump the player was free to anti-air but didn't stop is one of two things, and they need different coaching:
  1. **Went for it, and it went wrong:** the wrong move came out (a misinput), or the right one lost or came late. Coach the execution: the input, the button, its strength and the timing (the bullets above).
  2. **Free to anti-air, but just blocked:** the player wasn't ready for that jump, likely because their attention was somewhere else (mental stack, Structure notes #2 and #8). Don't coach inputs here. Break down when it happens (next bullet), then name the one or two situations where most of these jumps come, so the player knows when to be looking for a jump.
  - **Wording (still being tried out; the player):** never say the player "didn't try", "did nothing" or "pressed nothing". Say they "weren't ready for it", "weren't prepared" or "were focused on something else", and follow with the situation: "Most of the jumps that get in come right after your own pressure. That's the moment to expect one." The data shows that no anti-air came out, not why, so keep the reason a "likely". Note which wording lands with players.
  - **How much each matters:** the second is usually the bigger gap. From 1400-1599 to 1800+ the anti-air rate goes from 37% to 49%, and about 8 of those 12 points come from answering more jumps, about 3 from the answers working more often (ranked games since 2026-12-04). When an answer came out, DP-type specials stopped 90%, 2HP 77%, lights and other ground buttons under 40%. The stored split (T-321): `anti_air_ready_pct`, `anti_air_worked_pct`, `anti_air_misinput_pct` and `anti_air_not_ready_<situation>_pct`, or `cli.py jumps answers --player NAME` (columns `jump_ins.answer`, `answer_move`, `after_whiff`). Compare the player with their MR band: not ready is about 32% below 1600, 24% at 1600-1799 and 21% at 1800+ (17,027 games, 2027-01-01).
  - **A special that isn't the anti-air can still be a misinput:** the stored count leaves out quarter circles, because a real one looks the same. When a player keeps getting one against jumps, ask whether it was on purpose before counting it. Light Spiral Arrow against a jump is a missed Cannon Spike for the player (2027-01-01).
  - **A late DP is case 1, not "not ready" (2027-01-01).** A finished DP motion with the button 1-3 frames after the jump-in hit was a real answer, too slow: the fix is to start the motion sooner. It is stored as its own answer, `late` (`anti_air_late_pct`; no value for Modern players and characters whose motion can't be read). The player's Cammy 1.1% of free jumps, other Cammys 0.5%.
  - **A throw tech or a throw beaten by a jump is its own case (2027-01-01).** A tech beaten by a jump is a jump shimmy (Structure note #1): the tech lost, it isn't really a missed anti-air. A throw attempt the opponent jumps out of is a spot to watch for the jump: go for the throw, but be ready to anti-air. Stored as `throw` (a throw input: throw or tech).
- **Jumps during the player's own button: go by the frames left (2027-01-01).** Frames left = from the player recovering until the jump-in would land.
  - **0 or fewer: no time (2027-01-01).** Show these jumps to the player and say that answering them would take inhuman reaction time, so they know it wasn't a missed anti-air. The lesson, if there is one, is the button before it.
  - **1-6: parry or block.** A 5f DP is possible but tight: it has to come out within about 2 frames of recovering. Notables went for one on 31% of these jumps and it worked 27 of 40 times; players under 1800 on 8%. Suggest it only to a player whose DPs are already consistent.
  - **7-14: possible with practice.** The player has to expect the jump before the button ends. A good drill range: notables went for a DP on 30%, players under 1800 on 10%.
  - **15 or more: normal anti-air.** From about 20 frames left, 1800+ players stop as many jumps as with no button out.
  - **For the 8 frame input:** 8 or more left is time for the whole DP after recovering; 1-7 only if the motion starts while the button is still recovering. Stored as `jump_ins.frames_left`, own normals and throws only.
  - Say which button left the player there: a whiffed 2MK leaves about 12 frames, a whiffed 5HK about 5, a blocked button usually 30 or more.
- **Was there time for a DP? Count 8 frames to input it (2027-01-01).** This is the time to do the motion and press the button, separate from reaction time (Structure note #2) and from the DP's own startup.
  - **How fast people are:** 3 frames is the theoretical best, about 5 is for very high level players, and 8 is the goal. Most players take about 10 at every level, notables included (measured 2027-01-01 on DPs against jumps; most of those jumps left time to spare, so it's how long people take, not their limit).
  - **How to say it:** with enough time at 8 frames, say a DP was possible in theory. To a player who takes longer than average, gently say that drilling the input will help them react in time more often; never make it sound like a fault. Starting earlier matters as much: players begin the motion about 27 frames into the jump, which arrives around 38, so from there 8 frames makes it and 12 doesn't.
  - **Use the player's own average input time when it's known** (`dp_input_frames`, or `cli.py jumps answers --player`). If the DP needed a faster input than the player usually manages, it is an input speed goal, not a missed reaction.
- **Compare the situation that led to the jump (2026-12-29).** Whenever you give anti-air advice, split the jump-ins by what came just before them and compare the player with the group in each one, then coach the situation where the gap is:
  1. **Neutral.**
  2. **After blocking offense:** the jumper had just been blocking (`jump_ins.context` = `out_of_pressure`).
  3. **After running offense:** the jumper had just made the defender block (`own_pressure`).
  4. **After a previous jump that was blocked or regular parried:** the jumper jumps again. There is no stored label for this yet: look for the same jumper's earlier jump-in with result `blocked` or `parried` shortly before (use 120 frames, 2 seconds, and leave perfect parries out; see ticket T-293), count it here first, and keep it out of the other three.
  Give the number of jumps, the share stopped and what the player did instead for each, and call small samples a hint. Jumps after a knockdown or throw are oki: keep them on their own line.

## Oki buttons: plus on block first (2026-12-12)
On oki, prefer a button that is plus on block (e.g. Sagat 5MP: 6f startup, +2 on block). The point is the number of decisions the defender has to make:
1. On wake-up the defender already has to decide (block, tech, press, reversal, jump).
2. If they block a plus button, they have to decide again: will the attacker strike, throw, shimmy or bait? A minus button hands the turn back; a plus button keeps the defender guessing.
- **The frame trap after a plus button (2026-12-12).** After a blocked plus button, any follow-up whose startup is at most 4 + the advantage beats or trades with the defender's 4f button: at +2, a 4-5f button wins and a 6f button trades. So a 6f +2 button (Sagat 5MP) can be pressed back to back, and a slow plus button still works: Blanka 4MK (9f, +2) into 5LK (4f), 5LP or 2LK (5f) wins, into 2LP (6f) trades. The plus button's own startup only matters for landing it meaty; after it's blocked, judge the follow-up's startup. This applies to every button, so check the gap (follow-up startup minus 1 minus the advantage: the 2HP flow's gap, T-115; the `oki_*` and `pressure_*` stats count gap differently, see `measurement.md`) before calling a sequence a frame trap or a gap. It works from minus too: at -2, if the defender takes the turn back with a 9f button, a 6f or faster button frame traps it (the defender's button needs 9 frames, the attacker's 6 + 2). Plus buttons just make it work against the defender's fastest buttons, so it's more common off them.
- **Lights chain.** Lights are minus on block, but chaining lights (5LP > 5LP, 2LK > 2LP...) leaves gaps small enough to frame trap, which is why minus lights work in pressure and oki. Don't call a light 'minus, gives the turn back' on oki when it's the start of a chain; judge the chain and what the player does at its end.
- **Meaty timing changes the number.** Block advantage on the wiki is for a hit on the first active frame; each later active frame it hits on adds a frame (Sagat 5MP has 4 active frames: up to +5; Sagat 2MP, 7f / -1 with 3 active, can be +1 meaty). Some meaty setups turn a negative button plus, so check the setup's timing before calling a button minus on oki.
- **On hit, a meaty pays through links, not cancels (2026-12-25).** Those later active frames also add to the hit advantage, so a meaty button can link into something that's normally too slow (Cammy 2HP > 5HP, 5MP > 5HP). A cancel or a target combo starts at contact, so a meaty adds nothing: one that needs a counter hit or punish counter in neutral needs it on oki too. A raw Drive Rush is different: it helps both. So plan the bigger link after a meaty button, and don't call a missed cancel a dropped combo because the button was meaty. Data (clean hits from captures that mark punish counters, no rush first, 2026-12-25): links the frame data calls too slow opened 4.5% of oki hits (250 of 5,568) against 1.0% elsewhere (336 of 32,358); cancels too slow to combo 0.2% against 0.3%. The data doesn't show which active frame hit, so the timing is likely, not proven. Links seen this way, by character: `sf6-character-notes`, `meaty-links.md`.
- **On hit, a meaty pays through links, not cancels (2026-12-25).** Those later active frames also add to the hit advantage, so a meaty button can link into something that's normally too slow (Cammy 2HP > 5HP, 5MP > 5HP). A cancel or a target combo starts at contact, so a meaty adds nothing: one that needs a counter hit or punish counter in neutral needs it on oki too. A raw Drive Rush is different: it helps both. So plan the bigger link after a meaty button, and don't call a missed cancel a dropped combo because the button was meaty. Data (clean hits from captures that mark punish counters, no rush first, 2026-12-25): links the frame data calls too slow opened 4.5% of oki hits (250 of 5,568) against 1.0% elsewhere (336 of 32,358); cancels too slow to combo 0.2% against 0.3%. The data doesn't show which active frame hit, so the timing is likely, not proven. Links seen this way, by character: `sf6-character-notes`, `meaty-links.md`.
- In reviews and reports: give each oki button's startup and block advantage (the `oki` report section shows them), the share of oki that is plus on block, and what the player did after the plus button was blocked (strike, throw, shimmy, wait, or let the opponent press first). Recommend the character's plus-on-block button as the oki default, and judge a player's oki by whether the blocked plus button led to the next decision, not only by what it landed.
- **Oki strings, measured:** how sf6.db tracks every oki press and when the turn ends: `measurement.md` (this skill's references).
- **Frame trap, stagger or throw: match the defender's timing (2026-12-17).** After a blocked plus button there are three different jobs. Judge each by the defender timing it beats, not only by whether it keeps the turn:
  - **Frame trap** (a tight minus button, e.g. Cammy 2HP > 5MP): ends the attacker's turn if blocked, but beats a defender who presses at reversal timing, and also jumps, back dashes and other early escapes.
  - **Stagger** (a tight plus button or a light, e.g. Cammy 2HP > 2HP at +1): steals a new turn if the defender just blocks, and beats some delayed defensive timings (Delay timing presses, delay tech). It can lose to jumps.
  - **Throw:** beats a defender who blocks.
  - **Low risk first, then exploit (2026-12-17).** Early in a set, take the low-risk options to gather information, even though they pay the least: the tight frame trap (a reversal or parry against it costs the defender more than Cammy, unless it kills) and the throw (a teched throw is free information; a jump can be anti-aired, and a back dash loses hard to the frame trap). As the defender shows a habit, add the higher-value option that beats it to the mix (2026-12-30; it was a full switch before). The same response 2 of the last 3 times is only a nudge: it makes that option more likely, but something else still happens about 75-90% of the time. Make the counter the main option only when the count over the whole set backs it up, or when the payoff is big (a shimmy that kills). Count the set, not the streak: players repeat their last choice no more than a shuffle would. Bait a reversal for the stakes or a high count over the set, not for the last two (2 of the last 3 reversals: 11% next time, the same as usual). Data: every wake-up in sf6.db, `work\habit-read-2026-12-30\`. It's poker, not chess: judge the mix over many decisions, not single outcomes. In kill range, lower the shares of the options the killing counter beats, but don't drop them to zero, since never being aggressive would be exploitable too. The Cammy 2HP version, with the EV model, is in `work\proposals\2hp-flow-ev-model.md`.
  So a frame trap that gets blocked isn't a mistake; it's the answer to a defender who presses early. In reviews, read the defender's timing first (reversal-timing presses, delayed presses, holds block, jumps), then judge the follow-up choice against it. The focus item "Blocked oki 2HP: next action keeps the turn" measures only the stagger / throw / shimmy share, so a low number with many frame traps can be right against a defender who presses early.
- **Pressure strings and pokes, measured:** how they're tracked: `measurement.md`. In reviews, compare each player's main pokes by reward per poke and range, not by count, and name the gapped pairs a player repeats (e.g. 5LP > 2MP) and what the defender did in the gap.

## Safe by spacing (2026-12-20, T-159)
A move at -5 or worse on block is only unsafe up close. Of the 17,570 blocked unsafe moves in sf6.db (2026-12-20), 69% ended at range, and 5.7% of those were punished. Up close (within about 0.8 squares) it was 76.6%. So for an unsafe button, ask where it ends, not only what its frame data says: space the heavy buttons so they hit at the tip, and end close strings on a safe move. In reviews, two internal metrics show whether a player spaces them, compared with the band: `unsafe_at_range_pct` (the share of the player's blocked unsafe moves left at range) and `unsafe_at_range_punished_pct`. Some moves are meant for close range (a DP on wake-up), so a low share isn't a mistake by itself.

## Safe jumps: +42 for every character (2026-12-16)
A knockdown of **+42 or more allows a safe jump for every character**: the jump-in hits meaty and the attacker lands in time to block a wake-up reversal. Not character-specific; two conditions decide it:
- **Distance:** the attacker has to be close enough for the jump attack to connect on the wake-up, so it's usually a corner setup, but not always (midscreen knockdowns that leave the attacker close enough work too).
- **Exceptions:** a few reversals beat it anyway. Known so far: Lily's stocked DP (4f). Add others here as they're confirmed.
- **The number depends on the defender's fastest reversal (satorha, confirmed by the player 2026-12-21):** the standard numbers (+42, A.K.I. +44, Zangief +43, Chun-Li +46) are tuned to beat a 5f reversal. Against a slower reversal the attacker gets early leniency, against a faster one needs more: **magic number = jumper's standard number - (defender's fastest reversal startup - 5)**. Ed's fastest reversal is 10f (light Psycho Uppercut and SA3; the captures measure Psycho Uppercut (L) at 10f), so against Ed a +42 jumper safe jumps from **+37** (A.K.I. +39, Zangief +38, Chun-Li +41). Lily's stocked Tomahawk Buster (4f) needs +43 from a +42 jumper. Assume 5f for a defender until their fastest reversal is confirmed here.
- **E. Honda's OD Sumo Headbutt armors through a safe jump (E.X. Dojo; satorha, confirmed by the player 2026-12-21):** jump in with a light air button, which recovers sooner, to bait it and land in time to block.
- **Marisa's OD Scutum works the same way (satorha, confirmed by the player 2026-12-21):** on a standard safe jump, with the same numbers, a medium or heavy jump-in gets hit; a light jump-in lands in time to block.
- **A.K.I. is +44 (the player, confirmed 2026-12-16):** A.K.I.'s safe-jump knockdown advantage is +44, not +42.
- **Chun-Li +46, Zangief +43 (satorha, confirmed by the player 2026-12-16):** Chun-Li needs +46 for a true safe jump (longer active jump time); Zangief needs +43 (one frame longer jump squat).
- **Dhalsim is left out of the standard numbers (satorha, confirmed by the player 2026-12-16):** Dhalsim's safe jumps come from specific setups, not general frame data; judge them per setup.
- **How defenders answer it (2026-12-16):** the most common defense to a safe jump is a perfect parry. That opens the attacker's mind game: an empty jump to bait the perfect parry (the parry whiffs, then throw or punish). Blocking the safe jump costs the defender Drive and still leaves them in a mixup at plus frames after it.
- In reviews, judge a safe jump with what the defender showed against it (reversal, perfect parry, block) and whether the attacker mixed in empty jumps against a player who perfect parries.
- **In reviews:** say "safe jump" only for the measured safe class, call late jumps late (e.g. Cammy's instant dive kicks), and treat skipping an available safe jump (ground oki, throw, empty jump) as a strategy choice, not a missed setup. How each knockdown's jump is classed (safe / meaty / late / empty / setup, `py tools\cli.py safejump show SET`): `measurement.md`.

## Reversals against our oki: bait them when it matters (2026-12-12)
Getting hit by the opponent's wake-up reversal is usually not too bad, unless taking it loses the round or game. The other side of the trade is big: one blocked reversal into a punish does about as much damage as five OD DPs when the offense has Level 3. So don't tell a player to stop their oki or to block every wake-up because of a reversal. Bait it (block or walk back on wake-up, then punish):
- when the opponent has shown they reversal a lot (several in the set, not one), or
- in key interactions: a round or game point, or when the reversal would kill.
Otherwise keep the oki plan going and take the occasional reversal as a cost. In reviews, judge a player who got reversed once as fine; flag it when the same opponent reversed again and again without a bait, or when the reversal ended the game.

## Spending super when it doesn't kill (2026-12-25)
- **The rule:** with 3 bars, in a round that would end the game if lost, put SA3 on a solid confirm unless the player is well ahead.
- **Why:** measured on 9,657 games, same character and starting move with and without super, non-lethal combos only. SA3 added about 2,365 damage and 7.1 points of game win chance (+-2.7), 8.7 (+-3.9) in the deciding round. SA1 (+1.5 +-2.4) and SA2 (+3.0 +-3.2) made no clear difference, so don't call an unspent SA1 or SA2 a mistake when it wouldn't have killed.
- **Well ahead: spending or saving are both fine.** At 80%+ life against 35% or less, players who saved still won the round 94% of the time.
- **Far behind in a round that doesn't end the game: a judgement call.** The data doesn't show that saving is better, but doesn't rule it out (spending added about 8 points of round win chance, +-12). A bar carried into the next round is worth about 2.5 points.
- **Don't count leftover super as a leak.** Ending a lost game with 2+ bars is normal (74% of lost games at 1800+), and often there was no chance to spend. Point at the specific confirm that should have had SA3 (G2 R3 @91), not the bars left over. A missed kill with super unspent stays with the lethal check.
- **Limits:** averages from past games; players may have spent on better confirms than the matching could see. Check that the starter really leads to SA3 for that character first. Scripts: `work\super-spend-2026-12-25\`.

## Burnout in the corner: can level 1 answer Drive Impact? (2026-12-31)
A blocked Drive Impact in the corner stuns a burnt-out player. An invincible super is the main way out, so what one super bar protects depends on the character.
- **SA1 doesn't answer it: Mai, Dee Jay, Elena, Zangief** (Zangief's SA1 is invincible but only hits airborne opponents). They need 2 super bars to be as safe as other characters with 1.
- **Dhalsim's** SA1 is only throw invincible, so it likely belongs with them (19 cases at one bar, too few to tell).
- **Marisa is apart:** SA1 has armor and armor break since its rework, and Scutum's armor can also beat Drive Impact.
- **Data** (Drive Impacts on a cornered, burnt-out defender, combos left out; share that ended in a wall stun, the four / characters whose SA1 works): 0 bars 91% / 85%, **1 bar 83% / 67% (gap 15 points, +-9)**, 2 bars 61% / 65%, 3 bars 61% / 64%. At one bar a Drive Impact netted the attacker about 1,880 against the four and 1,400 against the others. 92 cases for the four at one bar, 32-56 at the other bar counts.
- **It is very likely, not guaranteed:** 83%. The rest mostly whiffed or had the armor broken.

How to apply it:
1. **Playing one of the four:** avoid burning out near the corner with under 2 super bars. A Drive bar is worth more there, so be stricter with blocked Drive Rush cancels (Theory #6) and OD spending, and think twice before spending down from 2 super bars at low Drive.
2. **Against one of the four:** burnt out, cornered and under 2 super bars is the time for Drive Impact. At 2 or more, expect the super.
3. **Everyone else at one bar:** a Drive Impact still stuns two times in three, so holding the bar only helps a player who is ready to use it.

Limits: no clear difference in rounds won (small samples). Scripts: `work\burnout-di-2026-12-31\`.

## Set expectations for improvement (2026-12-31)
Players often don't know how long a change takes, so say it whenever you give a fix, a training plan or a progress answer.
- **Most concepts take a week or longer of practice** before the results are noticeable. Don't judge one from a session or two.
- **Sometimes it's only a shift in focus**, and that can show right away (e.g. looking for the jump after blocking). Say which kind you think the fix is.
- **Progress often isn't linear.** A worse session doesn't mean the practice isn't working. Track it over a longer period and compare stretches of games, not single nights.
- **Four steps, all of them important.** Name the step the player is on and what comes next:
  1. **Identify** the situation.
  2. **Study** it: what happens, what the options are, what each one beats. SHOTOKAN helps most with these first two.
  3. **Practise** it in training mode, or in training sets against a real player.
  4. **Use it in sets with stakes:** ranked or a tournament.
- **How to apply it (suggested):** work on one thing at a time. Early on, look at whether the player goes for the new option in the right situation, before how often it works. A stat that hasn't moved after a few sessions is "too early to tell", not "no improvement". If it works in training sets but not in ranked, the next step is step 4, not more drills.
- **A, B and C game (the inchworm; credit: Jared Tendler, *The Mental Game of Poker*).** A player's level is a range, from their best nights (A game) to their worst (C game). Players often judge themselves by their A game nights, but the B and C game nights matter more: they show what holds up when tired, tilted or under pressure. Use it to explain consistency (2026-12-31).
  - Raising the worst nights is real progress, even when the best nights stay the same. Say so when the numbers show it.
  - Say which end a fix belongs to (suggested): something new to learn (A game), or an old mistake that comes back on bad nights (C game), which needs repetition more than new information.
  - One night is a small sample. Don't call it a player's C game from a single bad session: the opponents and luck move it too.
- To add later (the player): more on adult learning and the four stages of competence, from the same book.

## Practise the situation, not only the move (2026-12-31)
For training mode drills and for what to work on in training sets, describe a concrete situation the player struggles in. "Practise your DP" doesn't help much when the real problem is the opponent jumping after blocking the player's offense.
- **Name the whole situation:** what the player is doing just before, at what range, what the opponent does (and what else they might do instead), and the answer.
- **Keep the other options in.** If the opponent jumps every time, the player only practises the input. Mix in blocking and pressing, so the player has to notice the jump while thinking about something else.
- **Take it from the player's own games** where possible: the situation they're least ready in, with one or two replay moments.
- **For training sets,** ask the partner for the situation: "After you block my pressure, jump sometimes. I'll be looking for it." Name one thing to look for and what counts as a success.
- Practising the input alone is still right when the problem is execution (the anti-air was attempted and the wrong move came out).

# SF6 structure notes
The player's notes on how SF6 situations are decided. Add new ones here.

## Structure note #1: read or react, by situation
- **Okizeme is always a read (poker) for both players.** Neither side can generally react to what the other does on wake-up. Each predicts what the other will, or should, do from past behaviour. The exception: some reversals and actions can answer a slow-startup move on reaction.
- **Pressure is mostly reads too.** Actions come too fast to react to, so decisions are usually made in advance.
- **Shimmies and other passive actions are where reactions happen.** By stepping back or waiting, the player gives themselves time to see what the opponent shows and answer it: a whiffed throw tech, a wake-up Drive Parry, a jump.
  - **This only works while the player is uncommitted** (walking, blocking or standing still, all of which can be cancelled on any frame). Once they press a button, throw or Drive Rush, they're locked into its startup and recovery and can't react until it ends, so it's back to a read. A shimmy that steps back too late, or presses too early, has already committed before the opponent shows anything, so judge it as a read, not a missed reaction.
- **What can't be reacted to:**
  - The offensive player can't react to a wake-up invincible reversal; it has to be a read (bait it, or block).
  - The defensive player can't react to most meaty buttons or throws with a wake-up reversal; it has to be a read too.
  - **Jumping out of a throw is a read, never a reaction (2026-11-27).** A jump held on wake-up always beats a meaty throw, but there isn't time to see a throw coming and jump. When an attacker's throw loop rarely gets jumped, look at what the jump cost the defender (did a meaty strike or an anti-air catch it?), not at the throw's timing.
  - There are very specific situations where a wake-up super can be reacted to. The player will define these later; until then, treat wake-up supers as reads.
  - **Jump shimmy (2026-11-30).** Jumping (usually with a jump-in attack) over the defender's throw tech, often on wake-up, so the whiffed tech gets counter-hit. It works like a normal shimmy, but the attacker jumps instead of stepping back. The risk: a defender who doesn't tech (blocks, or watches for the jump) can anti-air it. In a review, call these jump shimmies; the defender's answer to a shown jump shimmy is to stop teching in that spot and anti-air instead (taking the occasional throw is fine, see the throw rule above).
  - **Against a reversal, a shimmy back and blocking at point blank are the same option.** The defender can't react to the difference, so both cover the reversal the same way. In a review, judge the choice between covering the reversal and going for a strike or throw, not how the cover was done (stepping back vs standing still).

How to apply it in a review:
1. **Tag each key decision** as oki, pressure, shimmy/passive or neutral, before judging it.
2. **Oki and pressure: judge it as a read, not a reaction.** Did it fit what the opponent had shown before (habits, timings, earlier knockdowns)? Never criticise a player for "not reacting" to a meaty, a throw or a wake-up reversal. Ask whether the read matched the evidence, and what the better read was (chess or poker?).
3. **Shimmy and passive: judge it as a reaction.** After a shimmy or a deliberate wait, did the player punish what the opponent showed (whiffed tech, wake-up parry, jump)? A missed answer here is an execution or attention leak, not a bad read.
4. **Wake-up supers:** treat them as reads on both sides until the player adds the reactable cases.

## Structure note #2: reaction time in frames
- **Average human reaction:** about 200-250 ms to something seen and about 170 ms to something heard. SF6 runs at 60 frames per second (1 frame is about 16.7 ms), so that is about **12-15 frames** for a visual cue and about **10 frames** for a sound cue.
- **Faster than average is possible** when the player has a read and is watching for one specific action, e.g. waiting for a Drive Rush or a jump they expect.
- **Slower than average is common** when the opponent stacks options or structures their offense so the player has to think about many things at once (see `sf6-reactions-exdojo` on mental stack).

How to apply it in a review:
1. Before calling something "reactable", compare its startup (from frame data or the capture) with about 12-15 frames, plus the startup of the answer. Something faster than the reaction window has to be a read or a pre-decision (Structure note #1).
2. A move in the 15-25 frame range, such as a Drive Impact, a slow overhead or a jump from far, is reactable only if the player was looking for it. Say whether they had reason to expect it (shown habit, situation) or were juggling several threats.
3. When a player misses a reactable answer, check how many options the opponent had shown in that situation. If they were stacked, judge it as a mental-stack problem: narrow what to look for, rather than "react faster".
4. Sound cues (e.g. a Drive Rush or Drive Impact sound) are about 2-5 frames faster than sight. Mention them when they would help.
5. **Whiff punishes need a recovery window of at least 15 frames** (2026-11-27). Players can't reliably whiff punish lights or fast mediums on reaction. When one gets punished anyway, it came from a spacing trap or a pre-pressed button, not a reaction, so never list a shorter window as a missed whiff punish. The analyzer's "Whiff punishes" section (`tools\shared_core_whiffs.py`) applies this.

## Structure note #3: conditioning, and whether the player knows they're doing it
Every repeated action teaches the opponent something. Most of it is involuntary: players react to cues they've been hit by before (classical conditioning: a walk-up after a knockdown starts to trigger a tech by itself), and they do more of what paid off and less of what got punished (operant conditioning). Conditioning fades when it stops being reinforced (an unpunished habit grows back) and returns under pressure even after it seemed gone.

The question for every review is not just what each player did, but **what each player taught the other, and whether they meant to**. A player who conditions on purpose has it in their gameplan: they repeat something early so a different option works later (Theory #2, Structure and Conditioning). A player who conditions by accident hands the opponent a free read.

How to track it in a review:
1. **Find the lessons.** For each player, list repeated situations where one side kept doing the same thing (same wake-up option, same tech timing, same follow-up after a blocked string, same poke at a range). Count how often, and in which games and rounds (early vs late).
2. **Check the response.** Did the opponent's behaviour in that situation change after the lesson? E.g. after two wake-up reversals, did they start blocking or baiting on oki? After several throws, did they start teching? Compare rates early and late in the set.
3. **Intentional or accidental.** Intentional: the player later used a different option in the same situation that beat the conditioned response (that's a cash-in), or the repeated option sits clearly in their gameplan. Accidental: the opponent cashed in on the conditioned behaviour, or the player never switched. Mark it as a read with a confidence, not a fact.
4. **Tie it to the gameplan.** In the Gameplan section, say what each player was conditioning, whether they cashed in on it, and what they could have set up on purpose given their character's tools.
5. **Name unreinforced habits.** When a player stops being punished for a habit, expect it to grow (extinction of the punishment); call it out even in sets they won.

## Structure note #4: frame-aware defense (pressing into plus) (2026-12-08)
A button pressed right after blocking means different things depending on the block advantage of the move just blocked:
- **After a minus move:** it's the defender's turn. A fast button there is turn-taking, not a gamble.
- **After a plus move:** the attacker still has the turn, so a button there is a challenge, which is a read. It loses to the attacker's frame trap and gets counter-hit.
How to apply it: split the after-block presses by the block advantage of the last blocked move. Measured since 2026-12-13 in sf6.db `after_block` (every exit from blockstun: the move, measured and wiki advantage, `adv_sign`, the defender's action and result; a chain or cancel before the defender is free counts as plus) and the stats `press_into_plus_pct`, `press_into_plus_hit_pct`, `press_after_minus_pct`, `press_after_minus_won_pct`. A high counter-hit rate on after-block presses (notables: about 12-14%; the player: 19-23% on 2026-12-08) usually means pressing into plus. Coach it as "know which strings leave you minus", not "press less".

## Structure note #5: timing fingerprint (2026-12-08)
When a player acts is a separate tell from what they do. A player who always presses on the first frame after block or on wake-up (or always delays by the same amount) gives the opponent one timing to beat: a meaty, a frame trap or a shimmy timed for it, even when the player's option mix is varied. Strong players spread their timings.
Use the four defensive timings from `sf6-stagger-pressure-exdojo` as the breakpoints (frames after the player can first act): reversal 0-1, quick 2-4 (about 3), safe 5-9 (about 6, where delayed tech lives), reactive 10-15 (about 12), plus late 16-29. Each one is beaten by something different (frame trap, a gap under 4 frames, a stagger, a hard call-out), so a player spread across them can't be covered by one plan.
How to apply it: from `timings.frames_until`, look at each player's spread over those timings in each situation, not only the option chosen. A narrow spread is a leak when the opponent has started timing around it (counter-hits or shimmy punishes at that timing). Coach it as adding a timing, not a different option. The player's Cammy, 2026-12-08 (last 30 days): after block 56% reversal / 16% quick / 8% safe / 4% reactive / 16% late, against notable Cammys' 46 / 10 / 14 / 13 / 17; on wake-up 47 / 10 / 18 / 6 / 20 against 41 / 7 / 23 / 14 / 15. The gap is the empty reactive window.

## Structure note #6: reputation (what opponents have learned about you) (2026-12-08)
How opponents play against a player, compared with how the same opponents play against everyone else, shows what the player has taught the field. It's conditioning (Structure note #3) across many sets instead of one. Example: opponents empty-jump at the player 28-31% of the time against 22% normally, so they've learned that jumping at the player is safe.
How to apply it: for a player with enough sets, compare their opponents' rates against them with those opponents' own baseline (jumps and empty jumps, after-block presses, throws, wake-up choices, Drive Rush). A gap names a reputation. Coach the player to punish the behaviour it invites (here, anti-air and punish the empty jumps), and expect it to fade only once it stops paying off.

## Structure note #7: committed windows (2026-12-08)
While a player is in a button's startup, active or recovery frames, they can't anti-air, block a jump-in in time or walk. Opponents jump on those windows, the same way they whiff-punish them (about 45% of the jumps at the player started while the player was pressing or recovering, 2026-12-08). So button economy and anti-air rate are linked: every needless neutral button is a window to jump into.
How to apply it: when a player's anti-air rate is low, check how many of the jumps at them started during their own button (jump_ins, defender busy vs free; the capture's state before the jump). If it's many, the fix sits partly in neutral (fewer buttons, or buttons at ranges where a jump can't reach them in time), not only in reactions.

## Structure note #8: anti-airing up close is a mental-stack problem (2026-12-08)
A jump is no faster when it starts close (dive kicks and other trajectory-changing air specials aside): its arc takes the same frames at any range. What changes up close is how much else the defender has to watch: walk-ins, throws, frame traps, Drive Rush and pokes all live at that range, so the jump is one more option in a crowded mental stack (Structure note #2). To anti-air reliably there, the defender usually has to anticipate the jump and be looking for it, not pick it out of everything else on reaction.
How to apply it: when the anti-air gap is at close range (jumps starting within about 1 square), coach anticipation: when this opponent tends to jump up close (after a blocked string, after being thrown, from a particular spacing, out of pressure), and narrowing what to watch for in those moments. Don't coach "react faster". The player's close-range rate was 22-27% against about 40-48% for notables, with mid range close to theirs (2026-12-08).

## Structure note #9: pressure exits (2026-12-08)
Every defender has a preferred way out of pressure: neutral jump, back jump, backdash, Drive Parry, Drive Reversal, a fast button, or teching. Which exit a player uses, and whether the attacker punishes it, decides who keeps the turn. An exit that goes unpunished becomes a habit (Structure note #3). Example: the player's Cammy answered close neutral jumps 17% of the time against 33% for notable Cammys (2026-12-08).
How to apply it: in a review, list each player's exits from the other's pressure (counts and where), what the attacker did against them, and which cover to show next (anti-air or air-to-air for jumps, a dash or a long button for backdashes, a throw for parries, block for a reversal). On defense, rotate exits so none becomes a free read.

## Structure note #10: respecting a reversal (2026-12-14)
After a player's meaty is beaten by an invincible reversal (DP, super, Drive Reversal), the next oki on that opponent shows whether they adjusted: hold (no press on wake-up), bait (a safe-jump, an empty or whiffed meaty, walking back or blocking after the first button), or press the same meaty again. Across sf6.db (2026-12-14, 3,952 cases) most players don't adjust: the next oki looks like any other, and the defender reversals again a little more often (7.9% against 6.6%). Strings only exist when the attacker pressed, so the held case comes from every wake-up (`oki_wakeups`, `oki_held`).
How to apply it: this measures the rule above ("Reversals against our oki: bait them when it matters"), it doesn't replace it. One reversal taken and the oki kept going is fine. Flag it when the opponent reversaled again on the next oki (`oki_after_reversal_beaten_again`), when it happened at a round or game point, or when the player's held-or-baited share after a reversal (`oki_after_reversal_respect_pct`) is no higher than their usual held share (`oki_held_pct`): that player isn't respecting the reversal at all. On the defending side, a reversal that keeps working is an unreinforced habit for the attacker to fix (Structure note #3) and a reputation the defender has earned (Structure note #6). Part of Elastic vs Inelastic.
- **Counting baits (2026-12-15):** the `oki_after_reversal_*` stats only look at the very next oki after a reversal hit, and a held or blocked wake-up counts there as "held". They are not the number of reversals baited. Before saying a player did or didn't bait, count every wake-up in sf6.db `wake_ups` (covered choice, reversal blocked or whiffed, punish) or run `py tools\cli.py reversal show SET_KEY`, and give the timeline by game: an adjustment late in a set (e.g. The player against Baol, 2026-12-15: 0 baits punished in G9-13, then 5 of the last 6 reversals punished from G14 R2) is Elastic, and it's the thing to point out.

## Structure note #11: the third reversal in a game (likely; 2026-12-27)
A wake-up reversal loses value as it's repeated. Across sf6.db (2026-12-27, OD and super reversals on wake-up, by their order in the game) the first hit 63% of 9,280 and the second 62% of 2,423, but the third hit 54% of 516, was blocked or whiffed more often, and cost more on average (net value -661, against -367 and -401). So treat reversals as a small budget: about two a game, then block, unless the attacker is clearly still pressing into them. Marked likely: third reversals come from fewer games and partly other players, and the cause is unclear, because attackers barely change how often they meaty (47% of wake-ups before any reversal, 45% after two). Past the third there is too little data.
How to apply it: count each player's wake-up reversals per game in `wake_ups` and compare the first two with the later ones. Flag it when a player passes two and the later ones lose; don't flag a third that the attacker's own habit invited (still pressing a meaty after two). It's the defender's side of Structure note #10, and it doesn't replace pricing each reversal (`sf6-drive-efficiency`). A reversal that kills or saves the round is judged on that, not on its number.

## Structure note #12: what your practice group never shows you (likely; 2026-12-28)
- **The idea:** a regular practice group gets a player used to that group's habits. Whatever nobody in it does is what the player meets cold in ranked, however strong the group is.
- **How to use it:** list what the player's ranked opponents do often and the practice partners rarely do (a round, at the same MR). Pick the two or three biggest gaps and drill the answers for about five minutes before a ranked session, e.g. anti-airing neutral jumps, or answering a Drive Impact in neutral. Asking a partner to add the missing habit on purpose works too.
- **Evidence (sf6.db, 2026-12-28, opponents in custom rooms against ranked, same MR):** neutral jumps a round were 0.17 / 0.21 / 0.18 in custom against 0.46 / 0.48 / 0.32 in ranked (below 1400 / 1400-1599 / 1600-1799). Buttons and specials on wake-up were 13 / 12 / 9% against 17 / 16 / 12%. Below 1600, Drive Impacts as a cold read were 0.10 / 0.08 a round against 0.21 / 0.14. From 1800 the neutral jump gap is small or gone.
- **Limits:** the custom side is few players (9 to 58 a band), and it's unclear whether people play differently in custom rooms or these are different people. It isn't shown that a habit costs more because the group lacks it, so say "likely", and check the player's own two groups of opponents before naming a gap.

# Theories
The player's numbered theories about how to approach a set. Apply them when judging risk, and add new ones here as Theory #2, #3...

## Theory #1: match your risk to the gap in skill
- **Favourite: take as little risk as you need.** If you feel you can beat someone without taking risks, do. Low-risk play (blocking, safe pokes, stock punishes and combos) is what keeps results consistent; gambles only give a weaker player a way back in.
- **Even match: expect more reads.** When players are close, both are looking for small edges, so the set turns into more poker: more reads, conditioning and calculated guesses.
- **Underdog: take more risk, in the right spots.** A weaker player has to take risks to win, but the risks have to be well chosen: a read on a shown habit, a spot where a hit swings the round (corner, low life, opponent burnt out or without meter). Random gambles don't count.

How to apply it in a review:
1. **Place the set** as favourite, even or underdog for the player being reviewed, from MR or league, earlier sets in sf6.db against this opponent, and how the first games went. Say which one and why. It can change mid-set (e.g. the opponent adapts and the gap closes).
2. **Judge risky decisions against that placement.** Risky decisions are wake-up reversals, Drive Impact, raw supers, hard-read round starts, jumps and committal specials.
   - **Favourite:** flag needless risk as a consistency leak, even when it worked. Name the safe option that would also have won.
   - **Even:** judge each read on whether it came from information the opponent had shown (chess or poker?).
   - **Underdog:** judge whether the risks were taken in the right spots. Flag playing too safe if that gives a stronger player a free set, and flag random gambles.
3. In the prediction (replay-review-prediction), use the placement to predict how much risk each player should take, then grade whether they did.

## Theory #2: Structure and Conditioning (credit: PortaJon, Arizona FGC)
Structure and Conditioning is a way of structuring a set over time, credited to PortaJon from the Arizona FGC (who first called it Plant and Harvest; the player renamed it 2026-12-13). Early in a set (or round), you **set up** an idea in the opponent's head by showing something, even when it isn't the analytically best choice in that moment (the structure). Later, you **cash in** on it: the opponent has adjusted to what you showed (the conditioning), and that adjustment opens up a bigger reward for you.

Examples:
- **Show reversals, cash in on breathing room.** Reversal on wake-up more often early than the analytics would say is wise. The opponent learns to bait it by blocking, or backs off their oki. Later that gives you more room on defense: fewer meaties, more free wake-ups.
- **What the reversal setup does and doesn't pay.** Once the opponent hesitates on their meaties, they are blocking or baiting, not striking, so a Level 3 or another reversal into that hesitation gets blocked. The payoff is the breathing room: getting out of oki, blocking, walking out or taking the turn back. A Level 3 reversal only pays off if the opponent has gone back to meatying, and it is still a big read with big risk, even after a proper setup. In reviews, **note it when a reversal cash-in works** (a set-up Level 3 that wins a round or the game is a very good read, so point out good spots for it), but don't suggest reversal cash-ins as a routine adjustment.
- **Spot a habit, cash in when it kills.** If the opponent techs throws in a situation, you don't have to shimmy right away. Wait until you have the resources to kill: with full Drive and 3 bars of super, a shimmy that catches a tech often converts into about 6,000 damage.
- **Accidental conditioning.** A player who mashes reversal-timing buttons on wake-up teaches the opponent to meaty them, because the meaty keeps working. That makes a wake-up reversal (e.g. a Level 3) more likely to land later at a critical moment. Mashing on wake-up isn't good, but understand how the behaviour shapes what the opponent does next.

**Risk and reward of timing the cash-in:** hold it too long and you can lose the round or the set before you use it; show it too early and you spend it on a small reward instead of closing out a round. The best cash-ins come when the payoff is largest: lethal, a round point, or the opponent at low Drive.

**Measured (2026-12-13):** each set's structure and conditioning stats (`tools\shared_core_structure.py`: set_stats counters and registry metrics `sc_*`, shown on the set page's Offense tab and in the MCP's player_stats) compare a player's pressure and oki strings in the first third of the set with the last third (shimmy share, throws inside strings, oki strings opened with a throw, landed rate) and the second half after 2+ oki throws landed in the first half. Notable Cammys shimmy less and throw more late (pressure shimmy 34% to 29%, throws in strings 8% to 12%); the player's Cammy mix stayed flat (report `cammy-mai-notable-pressure-oki-structure-2026-12-13`). A shift is a hint, not proof of intent: corner and life lead change the mix too.

How to apply it in a review:
1. For each player, list what they set up (repeated options early in the set or round) and whether it was deliberate (they cashed in later) or accidental (the opponent cashed in instead). Use Structure note #3 to track the response, and quote the set's structure and conditioning numbers.
2. **Judge the setup by the cash-in, not by itself.** An early reversal that lost can still be correct if it set up a later win; say so instead of flagging it as a bad gamble. If nothing was ever cashed in, it was just a loss.
3. **Judge the cash-in timing.** For a shown habit (e.g. a tech the player could shimmy), note when the cash-in came, what resources the player had, and what it was worth. Flag cash-ins spent for small damage when a kill was close, and habits never cashed in before the round or set ended.
4. **Coach structure on purpose.** Suggest what each player could set up with their character's tools, and when to cash in.

## Theory #3: The M. Bison Scissor Kicks Theory (credit: PortaJon, Arizona FGC)
Credited to PortaJon from the Arizona FGC. Put the opponent in a rock-paper-scissors (poker) situation that you understand better than they do. M. Bison's Scissor Kicks are about -3 to -5 on block depending on spacing, so by the numbers they're often punishable, or at least the defender should get their turn back. But the Bison player knows the spacing and the situation far better than the defender, so even though they're minus and their turn should be over, they often outplay the defender anyway: the defender doesn't know which spacing they're in, what reaches, or what Bison tends to do next, and hesitates to make the right read.

These situations are powerful when you find them, because the knowledge gap does the work: the opponent's correct answer exists, but they rarely pick it with confidence. The edge comes from understanding, not from frame advantage.

What makes a good one:
- **Technically minus or even**, so the opponent thinks it should be their turn.
- **Spacing- or timing-dependent**, so the right answer changes from case to case and is hard to learn mid-match.
- **Several plausible answers** for the defender (press, block, jump, parry), each beaten by something you have.
- **You know the follow-ups cold**: what is safe at each spacing, and which of your options beats each of their answers.

How to apply it in a review:
1. **Find each player's Scissor Kicks spots:** situations where they were minus (or not clearly ahead) but still won the next exchange more often than not. Log the move, the spacing, the advantage on block and what the opponent did next.
2. **Judge the defender** with Structure note #1 (it's a read, not a reaction) and coach the player's 2MK and throw rules: did they hesitate (hold block and give the turn back), guess randomly, or have a planned answer? Give the answer that frame data and spacing support, and say how they could learn it (lab the spacing, the attacker's top two follow-ups, as in Doc's pop quiz).
3. **Judge the attacker:** were these spots deliberate (part of the gameplan, repeated in good conditions) or lucky? Suggest situations the player's character could build into their own Scissor Kicks spots.
**The defender's call: punish or play safe (2026-12-23).** Well spaced, Scissor Kicks are a spacing trap: -5 says punish with a light, but the light whiffs and gives Bison the next hit. So whether to punish is a judgement of the spacing, not only of the frame data, and playing it safe is a fair answer when the spacing is unclear. Data (blocked M/H Scissor Kicks, every character, sf6.db 2026-12-23; small samples): lights pressed on the first or second free frame hit 5 of 5 under 0.7 squares, 19 of 21 at 0.7-0.8, 5 of 11 at 0.8-0.9, and 1 of 12 from 0.9 out; pressed later than that they hit 0 of 7 at any distance. So under about 0.8 squares it's a punish if it's on time, and from there out it's the trap. 7 of the 26 misses got the defender hit within about a second. In reviews, don't call an unpunished -5 at 0.8 squares or more a missed punish by default: check the distance and the character's light reach first (`sf6-spacing-traps-exdojo`).
4. Tie it to Theory #2: a defender who keeps losing these spots is being conditioned to hesitate, which the attacker can cash in on later (e.g. with a throw or a Drive Rush once the defender just blocks).

## Theory #4: The Economy of Buttons (credit: James Chen and PortaJon)
Credited to James Chen and PortaJon. In any round there is a finite number of opportunities to press buttons, and both players share them. Some players try to take every opportunity: very aggressive, often taking big risks on offense to run the opponent over. Others press very little: they can be patient, or they can be passive players who get run over. Working out which type the opponent is helps structure the gameplan.

- **Pressing gives information.** The more buttons a player presses, the more the opponent learns about their habits. Starting slow disguises your own plan while you see what the opponent wants to do, which is useful for adjusting your gameplan early.
- **Observant vs passive.** Both press little, but they are different players:
  - **Observant:** doesn't press a lot, but uses the information they gain to make adjustments.
  - **Passive:** doesn't press a lot and fails to take their turn back or challenge unsafe offense. They cede all initiative and let the opponent run them over.
- **Two ways to beat a player through the economy:**
  - **Starve them:** some players struggle when you take most of the buttons (stay active, keep the initiative), because they never get to play their game.
  - **Let them hang themselves:** others struggle when you give them all the buttons, because pressing constantly leaves predictable gaps, unsafe pressure and readable strings.
- **SF6 Drive economy:** a player who presses a lot and often uses pressure Drive Rush cancels on block is likely to lose the Drive economy war (3 bars per cancel, Drive spent into the opponent's block, burnout risk). Letting them take the buttons while you block and punish is often the better trade.

How to apply it in a review:
1. **Measure each player's share of the buttons:** use **decision presses** per round (set_stats `decision_presses` / `press_rounds`, from the analyzer's presses.json): new attacks, specials, supers and throws started while the opponent wasn't being hit, knocked down or getting up. Raw press counts are inflated for the winning player, who gets more presses from combos and oki, so don't compare raw counts. Also use neutral exchanges started (the Initiative spectrum), pressing after their own blocked attack (Temperament, offense), and pressure Drive Rush cancels per round. Compare with the character's baseline (`sf6-character-notes`). How to weight the winner further is still being tuned with the player. `tools\full_review_decision_presses.py` breaks decision presses down by situation, move and outcome; damage per decision press (damage dealt / decision presses) against the opponent's is the clearest measure of who used their share better (every player measured so far takes 45-50% of a set's presses).
2. **Label each player** as a button taker (aggressive), observant (presses little, adjusts from what they learn) or passive (presses little, doesn't take their turn back or challenge unsafe offense). To tell observant from passive, read the Button economy spectrum with its Press value qualifier (damage per decision press, against the character, in this theory's words: observant for high damage per press, passive for low; the style labels Observant and Passive, and Button taker for busy with presses that pay), and check whether they took their turn back after the opponent's minus moves and gaps and changed what got punished between games. (The Adaptability spectrum was dropped 2026-12-17: it was noise as a player trait.)
3. **Check the fit:** did each player pick the right economy against this opponent? Starving a player who needs buttons, or letting a reckless presser hang themselves, are both correct; letting an observant player have free initiative is not.
4. **Tie it to the Drive economy:** for heavy pressers, compare Drive spent on pressure Drive Rush cancels with Drive lost blocking and burnouts, and say who won the Drive war.
5. **Link to Structure note #3 and Theory #2:** what did each player learn from the other's presses early, and did the slower starter use that information later?

## Theory #5: Hit confirming: seeing it vs timing it (the player, started 2026-12-31)
On reaction alone, it is easier to link a button on hit than to cancel a button on hit. A link gives a long time to see the hit and then asks for tight timing. A cancel is easy to time but gives very little time to see the hit. Cancels still feel easier to most players, likely because a Drive Rush cancel can be pressed without knowing whether the button hit.

**Why the two differ (measured; 4% of the contacts were on Modern controls, and leaving them out changes nothing here):**
- **Cancel (special, super, Drive Rush):** the input has to be in by the button's last active frame. The hitstop freeze counts as part of that time, and the next move starts at the latest where recovery would have begun. Recovery itself can't be cancelled: 99.3% of 125,429 special and super cancels started by then. Window = hitstop + active + 1 (Cammy 5HP 13 + 3 + 1 = 17f, 2MK 9 + 3 + 1 = 13f).
  - Exceptions are set per move: many 2HPs close early (Akuma, Kimberly, Yasmine), a few buttons stay open longer (Zangief 3MP).
  - A hit on a later active frame leaves fewer active frames, so a meaty button gives less time to confirm a cancel.
- **Link (a button that isn't cancelled):** the next button can't start until recovery ends, so the player watches the result through hitstop, active frames and recovery. Last start = hitstop + hitstun - the next button's startup. A meaty or counter hit gives more time here, not less.

**Names:**
- **Hit observation window:** all the time there is to see the hit before the follow-up has to start (Cammy 5MP 28-30f, 2HP 32-35f).
- **Hit confirm window:** the number the FGC quotes. For a link, the observation window minus the first button's recovery (Cammy 5MP 15-17f, 2HP 17-20f). For a cancel both windows are the same number.
- **Link leniency:** how many frames the link itself allows (Cammy 5MP 1-3f).
- **Press window:** link leniency + 4f of input buffer (Cammy 5MP 5-7f). It makes the link easier to time, not easier to confirm. Measured for a normal pressed during another normal's recovery: up to 4f early still comes out (98-99.5%), 5f early mostly doesn't (25%).

**The 15f rule (2026-12-31): a hit confirm window under 15f can't be confirmed reliably; 15f or more can.**
- **A single light mostly can't be confirmed:** 53 of 55 lights measured are under 15f (Dhalsim 2LP and Marisa 2LP are at 15f). So are 21 of 65 mediums, and no heavies (cancel windows, buttons with 100+ special cancels).
- **Lights chain, so judge the string, not each light.** Running several on block is safe, and the player confirms on the last one.
- **Cancelable 2MKs stay out** whatever their window is.
- For a link, use the window for that follow-up: one button's links can fall on both sides of 15f.

**The Drive Rush cancel moves the confirm to later.** Players press it a median 4 frames after contact, on hit and on block alike, so for most players it is buffered, not confirmed (the exceptions: Theory #6). The confirm comes afterwards: the Drive Rush button connects about 37 frames after the first one did, and by then the player has seen the first result. That is why 2MK~Drive Rush works although 2MK can't be confirmed.
- **It isn't free.** It costs 3 bars on hit or block, some buttons aren't plus after it, and some strings leave a gap (`sf6-drive-rush-blockstrings-exdojo`). "Safe regardless of hit or block" is about the frames, not the Drive.

How to apply it in a review:
1. **Name the kind of confirm first:** link, cancel into something unsafe, Drive Rush cancel, or a light string (the first light already gives the information).
2. **Compare the observation window with reaction time (Structure note #2, 12-15f).** Then apply the 15f rule to the hit confirm window: 13f cancels (2MK, single lights) are a commitment, not a confirm. 17f cancels (Cammy 5HP, 4MP) can be done but are hard. Links and two-hit strings are realistic for everyone.
3. **Judge a confirm by hit minus block:** how often the player commits on hit, minus how often on block. Leave punishes out, since the player already knew. High on both is autopilot; low on both is a missed chance. Cammy after two connected lights: the player 69% / 1%, notables 77% / 2%. 5HP into something unsafe: the player 2% / 1%, notables 15% / 2% (games from 4 December 2026, punish starts out).
   - **Links: count the ones that landed, then the button pressed at the same time on block.** Cammy 5MP into a linked normal: notables landed it on 78% of hits and pressed on 21% of blocks, the player 71% and 38%, 1600 and under 68% and 50% (41 hits). Of the links tried, notables landed 89% and the player 80%, so a missed link and a missed confirm are separate leaks. Check the choice of link before blaming the timing: 5MP is +6 on a clean hit, so 2MP (7f) only links on a counter hit or a meaty. The player landed 5MP > 2MP on 89% of counter hits and 50% of clean hits, which explains most of the lower rate (`sf6-character-notes`, `cammy.md`). Some presses on block are meant (a meaty 5MP leaves Cammy plus).
4. **A button after a blocked plus button is pressure, not a failed confirm** (Cammy 2HP, +1).
5. **Coach the part that is failing.** Dropped links: practise the timing. Missed or unsafe cancels: practise seeing the hit (dummy on random block), or pick a target combo, a link or a string that gives more time.
6. **When a player leans on Drive Rush cancels to confirm,** check what they spend on block and whether a meterless confirm was there.

**Still open:** the "easier" part is reasoning plus timing data, not a measured success rate. Unsafe cancels are only listed for Cammy. The cancel windows agree between Classic and Modern, except that Modern players' last cancels often come a little earlier (R&D, 74 buttons). T-313 would add the windows and the confirm stat for every character. Data and scripts: `work\hit-confirm-2026-12-31\`.

## Theory #6: Confirmed vs pressure Drive Rush cancels (the player, started 2026-12-31)
A Drive Rush cancel (3 bars) pays most on hit. On block it wins a little damage and loses more in Drive, so a player who can confirm it reliably keeps the reward and saves the Drive. Most players don't confirm it. The player's idea; the same point was made about Cammy by @suigin_cammy on X (2026-12-29), who credits Punk's results to confirm accuracy and combo efficiency: single-hit confirms into Drive Rush and few rushes off a blocked normal.

**What the cancel is worth** (132,174 first contacts of cancelable normals in games from 4 December 2026, the first with every punish counter marked; anything started by a punish or punish counter left out; the cancel against anything else after the same character and button, at the same Drive and life lead; next 8 seconds; a bar counted as 395 damage, the calibrated value in `sf6-drive-efficiency`; with the lower 262 estimate in brackets):

| | Net damage | After counting Drive | New burnouts | Round won |
|---|---|---|---|---|
| On hit | +1,260 | **+545** (+786) | 19% vs 4% | 68% vs 60% |
| On block | +337 | **-191** (-14) | 14% vs 3% | 55% vs 55% |

- **On block it costs more than it wins at the calibrated bar value,** but it doesn't show in the rounds won (55% either way), so call it inefficient, not a blunder. The damage it wins only covers a bar worth about 250.
- **Own Drive decides it on block:** 6 bars -28 (about even), 5 bars -193, 4 bars -261, 3 bars -480 with 27% burning out, 2 bars 87% burning out.
- **No clear extra reason to rush on block:** it did no better against an opponent low on Drive or near the corner.

**Confirming beats autopilot at the calibrated bar value.** Gain per contact from rushing only on hit instead of always: 2MP +177 (+-64), 2MK +140 (+-46), 5HP +104 (+-83). With 262 a bar it is about even (+25, +28, -39, all within the error), so the case rests on what Drive is worth. Always rushing off 2MP is slightly worse than never rushing (-73 +-69); for 5HP it is unclear (-48 +-93). Missed hits still matter: a hit that isn't converted gives up about 490 on 2MP.
- **2MK: buffer it** when the Drive is there. It can't be confirmed (Theory #5), it hits often (36% of contacts), and the hits still pay for the blocks (+60 a contact against never rushing, +-59).
- **2MP, 5HP and other mediums and heavies: confirm.** They have 15-17f and are blocked about 4 times in 5.
- **At 3 bars or less: only on hit, or not at all.**

**Who does it** (share cancelled into Drive Rush, hit / block, first contacts):

| | 2MP | 5HP | 2MK |
|---|---|---|---|
| 1600 and under | 35 / 29 | 23 / 19 | 39 / 41 |
| 1800+ | 30 / 18 | 27 / 19 | 48 / 42 |
| Notables | 29 / 16 | 29 / 19 | 53 / 43 |
| Notable Cammys | 37 / 22 | 32 / 24 | 72 / 61 |
| The player, Cammy | 41 / 22 | 11 / 7 | 73 / 53 |

- Lower-rated players rush nearly as often on block as on hit: mostly autopilot. Of 28 players with enough mediums and heavies, 29% had a gap of 20 points or more.
- The best confirmers may press a little later (2MP median 7-8f after contact on hit, against 4-7f for the others); the difference is small.
- Punk: Terry 41 / 10 (98 hits). It fits the claim. Cammy has only 10 hits, too few to judge.
- A bigger gap goes with winning more, but weakly (rank correlation 0.25, 28 players). Don't sell it as the thing that wins sets.

How to apply it in a review:
1. **Split the player's Drive Rush cancels by button and by hit / block,** then look at the gap, not the count.
2. **High on both:** autopilot. Coach 2MP and 5HP first, and leave 2MK alone.
3. **Low on both:** too careful. The missed hits cost far more than blocked rushes (the player 5HP: 11% on hit against 32% for notable Cammys).
4. **Judge a blocked rush by the player's Drive:** about even at 6 bars, a cost at 4-5, a leak at 3 or less.
5. **When a player starts confirming, watch the hit side.** If the share on hit drops a lot, the gain goes with it. Drill: dummy on random block, 2MP into Drive Rush only on hit, counting missed hits as well as blocked rushes.
6. **Don't call pressure Drive Rush wrong by itself.** Some of it teaches the opponent to respect the rush (Theory #2); this study doesn't measure that.

**Limits:** past choices, not a test: a player may rush on block when the spacing or the read is better. The result depends on what a bar is worth (corrected the same day: the first version used 262, the older 2MK break-even value, and called blocked rushes about even). About 4% of the contacts were on Modern controls (first labelled Classic only by mistake); leaving them out moves the main shares by about a point. Recounted the same day on games from 4 December: older captures don't mark every punish counter, so some punishes had counted as confirms. Scripts: `work\drc-confirm-2026-12-31\` (`out.py`, `val4.py`, `who4.py`), `work\cammy-confirm-2026-12-31\`.
