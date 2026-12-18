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

## Throw timing against jabs (2026-12-15)
A throw at +1 or worse still loses to the opponent's jab; at +2 or better it beats a jab, as long as the throw is in range on that frame. Any walk-up or dash needed to reach throw range uses up advantage, so a throw that has to walk in can lose to a jab even from +2 or more. When judging a throw after a blocked button, check the advantage and whether the player had to walk up before calling it a good or bad tick throw. Character examples go in `sf6-character-notes` (Cammy: 2HP pushes back far enough that the throw needs a few steps).
The tick-throw economy (registry `tick_throw_economy`, focus item `tick_throw_economy`) measures whether throws at +1 or worse pay back through what they open (Structure and Conditioning): the throws' own exchange value plus the change in frame-trap and delayed-button payoff after the set's first tick throw. Read it pooled over many sets; per set it is a small sample.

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

## Oki buttons: plus on block first (2026-12-12)
On oki, prefer a button that is plus on block (e.g. Sagat 5MP: 6f startup, +2 on block). The point is the number of decisions the defender has to make:
1. On wake-up the defender already has to decide (block, tech, press, reversal, jump).
2. If they block a plus button, they have to decide again: will the attacker strike, throw, shimmy or bait? A minus button hands the turn back; a plus button keeps the defender guessing.
- **The frame trap after a plus button (2026-12-12).** After a blocked plus button, any follow-up whose startup is at most 4 + the advantage beats or trades with the defender's 4f button: at +2, a 4-5f button wins and a 6f button trades. So a 6f +2 button (Sagat 5MP) can be pressed back to back, and a slow plus button still works: Blanka 4MK (9f, +2) into 5LK (4f), 5LP or 2LK (5f) wins, into 2LP (6f) trades. The plus button's own startup only matters for landing it meaty; after it's blocked, judge the follow-up's startup. This applies to every button, so check the gap (follow-up startup minus 1 minus the advantage: the 2HP flow's gap, T-115; the `oki_*` and `pressure_*` stats count gap differently, see `measurement.md`) before calling a sequence a frame trap or a gap. It works from minus too: at -2, if the defender takes the turn back with a 9f button, a 6f or faster button frame traps it (the defender's button needs 9 frames, the attacker's 6 + 2). Plus buttons just make it work against the defender's fastest buttons, so it's more common off them.
- **Lights chain.** Lights are minus on block, but chaining lights (5LP > 5LP, 2LK > 2LP...) leaves gaps small enough to frame trap, which is why minus lights work in pressure and oki. Don't call a light 'minus, gives the turn back' on oki when it's the start of a chain; judge the chain and what the player does at its end.
- **Meaty timing changes the number.** Block advantage on the wiki is for a hit on the first active frame; each later active frame it hits on adds a frame (Sagat 5MP has 4 active frames: up to +5; Sagat 2MP, 7f / -1 with 3 active, can be +1 meaty). Some meaty setups turn a negative button plus, so check the setup's timing before calling a button minus on oki.
- In reviews and reports: give each oki button's startup and block advantage (the `oki` report section shows them), the share of oki that is plus on block, and what the player did after the plus button was blocked (strike, throw, shimmy, wait, or let the opponent press first). Recommend the character's plus-on-block button as the oki default, and judge a player's oki by whether the blocked plus button led to the next decision, not only by what it landed.
- **Oki strings, measured:** how sf6.db tracks every oki press and when the turn ends: `measurement.md` (this skill's references).
- **Frame trap, stagger or throw: match the defender's timing (2026-12-17).** After a blocked plus button there are three different jobs. Judge each by the defender timing it beats, not only by whether it keeps the turn:
  - **Frame trap** (a tight minus button, e.g. Cammy 2HP > 5MP): ends the attacker's turn if blocked, but beats a defender who presses at reversal timing, and also jumps, back dashes and other early escapes.
  - **Stagger** (a tight plus button or a light, e.g. Cammy 2HP > 2HP at +1): steals a new turn if the defender just blocks, and beats some delayed defensive timings (Delay timing presses, delay tech). It can lose to jumps.
  - **Throw:** beats a defender who blocks.
  - **Low risk first, then exploit (2026-12-17).** Early in a set, take the low-risk options to gather information, even though they pay the least: the tight frame trap (a reversal or parry against it costs the defender more than Cammy, unless it kills) and the throw (a teched throw is free information; a jump can be anti-aired, and a back dash loses hard to the frame trap). As the defender shows a habit (the same response 2 of the last 3 times), move to the higher-value option that beats it. It's poker, not chess: judge the mix over many decisions, not single outcomes. In kill range, lower the shares of the options the killing counter beats, but don't drop them to zero, since never being aggressive would be exploitable too. The Cammy 2HP version, with the EV model, is in `work\proposals\2hp-flow-ev-model.md`.
  So a frame trap that gets blocked isn't a mistake; it's the answer to a defender who presses early. In reviews, read the defender's timing first (reversal-timing presses, delayed presses, holds block, jumps), then judge the follow-up choice against it. The focus item "Blocked oki 2HP: next action keeps the turn" measures only the stagger / throw / shimmy share, so a low number with many frame traps can be right against a defender who presses early.
- **Pressure strings and pokes, measured:** how they're tracked: `measurement.md`. In reviews, compare each player's main pokes by reward per poke and range, not by count, and name the gapped pairs a player repeats (e.g. 5LP > 2MP) and what the defender did in the gap.

## Safe jumps: +42 for every character (2026-12-16)
A knockdown of **+42 or more allows a safe jump for every character**: the jump-in hits meaty and the attacker lands in time to block a wake-up reversal. Not character-specific; two conditions decide it:
- **Distance:** the attacker has to be close enough for the jump attack to connect on the wake-up, so it's usually a corner setup, but not always (midscreen knockdowns that leave the attacker close enough work too).
- **Exceptions:** a few reversals beat it anyway. Known so far: Lily's stocked DP (4f). Add others here as they're confirmed.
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