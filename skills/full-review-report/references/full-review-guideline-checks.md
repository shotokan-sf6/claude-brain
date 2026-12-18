# Full review loading map: which guideline skills load, and what each checks

Part of the full-review-report skill: the one source of truth for the guideline set (T-100 S2, 2026-12-18; plan confirmed by the player on T-82). Read it at the start of each Full review.

**How to use it.** Load the core and the dataset skills every time. Then load each topic group whose trigger shows in the Quick numbers (report.md, set_stats) or in what the story will say. **When in doubt, load the group.** Name the groups you loaded in the review's notes, so the checker can compare them with the set's numbers. The one-line checks below cover every skill, loaded or not: skim them all, so a rule from an unloaded group still gets noticed. `sf6-coach-shog` overrides the others where they conflict.

## Core: load every Full review
Plus **the reviewed player's own coach skill**: `sf6-coach-doctaafrikan` for the player (weight it heavily); a Juzzy student's set adds the Juzzy pair.

- `sf6-coach-shog`: the player's own coaching rules, which override the other skills where they conflict: cancelable 2MK can't be hit-confirmed (non-cancelable +4 on hit can), classify wake-up options (normal = read, invincible reversal = decision, unsafe non-invincible special = input error), and don't say "tech more" by default (only tech a shown pattern; a taken throw is often the safe choice).
- `sf6-character-notes`: character baselines (jumps, Drive Rush, parries, throws per round) and notes, so a habit is judged against what is normal for that character (a Cammy jumping a lot is expected; a Ryu jumping a lot is likely a leak). Read the core and the two characters' files only (split 2026-12-18). Suggest new notes when a review shows something character-specific.
- `sf6-drive-efficiency`: value every Drive and super spend against the best free route (damage, knockdown advantage, corner, Drive damage dealt, Drive gained back) on offense, and against blocking (chip, Drive lost blocking, the attacker's shown follow-up frequencies) on defense; each player's Drive economy (spent, lost blocking, lost to punish counters / Drive Impact, gained from hits, blocks and parries); parry net Drive and times thrown out of parry; what drained each player before a burnout.
- `sf6-replay-feedback`: every story moment and habit has round + timer (the player jumps there with the interaction buttons); missed punishes, dropped combos and missed anti-airs become replay-takeover drills; fixes and training are one line each, with a goal for the next replay session.

## Datasets: load every Full review (the review writes these fields)
- `shotokan-player-styles`: write each player's read (the player and the opponent): the set style (Aggressive, Defensive, Fundamentalist, Balanced, with a lean; never a player archetype in that field), one confidence word (High / Medium / Low) with timestamped evidence, the risk tolerance and temperament from the spectrum labels, and the player archetype with the departure when the player has one. Include this in every report; it's interpretive, so state the confidence rather than overclaiming.
- `sf6-player-archetypes-exdojo` (local add-on): the counter family for each player's archetype, made specific to the matchup, for the counter note.
- `sf6-mr-band-coaching`: the band check for each player by MR (view 1 under 1800, view 2 at 1800+): which two or three band priorities showed in the set, with evidence, in the character's terms.

## Coach skills
- `sf6-coach-doctaafrikan`: the player's own coaching from DoctaAfrikan; weight it heavily. Categorize the opponent by risk tolerance and temperament, pop-quiz their "definitely comes up" moves and two likely follow-ups (tier 1/2/3 Venn answers), flag boogeyman-fighting, check that the player's offense has an info-gathering default (exits when the string is done, throws enough, throws fuzzy-jabbers), check whether they play Cammy as a scam artist (dive kicks as whiff punishes at 2MK range), and list habits they could have cashed out on.
- `sf6-coach-juzzy-tips`: Juzzy's tips (1600 MR Ken coach). Check neutral skips before footsies, pressing with intention, cashing out meter, enforcing plus frames, delay timing, overextending in the corner, autopilot, turns and pushback, and minus buttons landed too close.
- `sf6-coach-juzzy-sessions`: Juzzy's session themes. Check playing grounded, space given up walking back, corner control, shimmy punishes and interactions-to-kill, blocking more on defense, and Drive discipline; set-review lessons for Zangief, Marisa, Cammy v JP, Akuma v Ken.

## Neutral, footsies and button economy
Load when: any neutral or button-economy finding goes in the story, a missed whiff punish, or a decision-press gap (in practice nearly every Full; coach-shog requires Maj in neutral sections).

- `sf6-footsies-101-exdojo`: for neutral exchanges, note the zone change before each hit (green/yellow/red, backdash, after a tech) and the button it triggered, classify it by the footsies triangle (poke, whiff punish, advance), and flag red-zone guesses, wasted movement and missed whiff punishes.
- `sf6-using-pokes-exdojo`: identify each player's main poke and range, whether it outranged the other's cancelable 2MK and pushed out of 2MK range, and what the opponent did after the player's pokes.
- `sf6-spacing-traps-exdojo`: after blocked strings and movement triggers, log each player's spacing responses (2MK, jump, Drive Rush, backdash, walk-in), the gap, and whether the other player had a counter ready. Treat failed traps as information.
- `sf6-footsies-handbook-maj`: Maj's Footsies Handbook (Elements 01-35, Rules #1-#4, projectiles), with SF6 translations. Check neutral baits, the corner, super/DI baiting, "what was this jump meant to land on?", walk-in strike/throw timing, crossup setups, predictability and tactic vs gimmick; cite elements by number. Its examples come from older games: when an SF6 translation proves wrong, update that line.
- `sf6-coach-dualkevin`: Dual Kevin's poke sequencing. For each main poke, check the follow-up against its advantage on hit / counter hit / punish counter (press when plus enough, wait when minus), whether waiting after a minus poke produced a whiff punish or anti-air, the defender's after-block timing and whether the attacker built pushback pressure (jab or pushback normal, walk back) to make it whiff, and whether a defender who started walking forward got caught by an immediate second poke with the confirm.
- `sf6-coach-christ`: Chris Tatarian's patient aggression. Check whiff punishes set up by stepping into the opponent's range and back out, advancing the moment the opponent doesn't press (walking them to the corner), movement patterns (repetitions, matching walks), oki decided with resources in mind (throw vs a reversal that costs Drive or super), forced 50/50s against a burnt-out defender, and commitment.
- `sf6-coach-coosco`: Coosco's replay breakdowns (two of the first three are Cammy). Check walk-forward vs stationary or jump approaches after the opponent "knocks on the door", turtling vs strategic patience, the clue log (what the opponent does after dropped combos, low-reward hits and missed whiff punishes, and what the player does after their own frustrating moments), turns given up (throws after minus lights midscreen, point-blank unsafe normals, Drive Rush 2LK after a throw), Cammy's walk-forward after drills and round-start Drive Rush, corner suffocation, and committal tools (DI, wake-up supers, round-start hard reads).

## Jumps and anti-air
Load when: a dive-kick character in the set (Cammy, Jamie, C. Viper: every Cammy set), any free jump-in that hit or was blocked, or 'jumped' in the top 3 damage lenses.

- `sf6-how-to-jump-exdojo`: log jumps by range and button timing, umbrella anti-air blind spots, jumps used as whiff punishes, offense-to-neutral jump traps, and delayed cross-ups.
- `sf6-air-footsies-exdojo`: log anti-air attempts by range and tool (umbrella vs far-range), flag green-zone jumps that went unanswered or were answered with the wrong tool, and spot habitual umbrella anti-airs that empty jumps or late air normals can whiff punish.
- `sf6-dps-and-divekicks-exdojo`: log every dive kick (height, advantage, instant vs apex) and the defender's answer; check the player's Cammy dive-kick spacing and follow-ups, missed punishes on minus dive kicks, and DPs baited by short dive kicks.

## Drive Rush, parry and Drive Reversal
Load when: 'Drive Rush checked' in the top 3 lenses, pressure Drive Rush cancels against the player, a parry thrown, a Drive Reversal, or a burnout.

- `sf6-dealing-with-drive-rush-exdojo`: for each opponent Drive Rush, log the range, the player's answer (light, medium, parry, block) and result; flag standing in the hot spot and checks that whiffed or lost where parry would have won.
- `sf6-drive-rush-blockstrings-exdojo`: for each button~Drive Rush, note true vs gapped follow-up and the defender's response (DPOS, mash, block, thrown); flag gapped strings the player could have DPOS'd and DPOS attempts into baiting enders.
- `sf6-drive-parry-mindgames-exdojo`: log every Drive Parry (situation, outcome, Drive before/after), flag parries that got thrown, note repeated target combos to perfect parry, and check the player's plan against very aggressive players.
- `sf6-drive-reversal-exdojo`: list blocked opponent moves that were Drive Reversal-able (~21+ frames after contact) and led to bad situations, flag baited wake-up Drive Reversals (-6), note refunded wake-up Drive Reversals vs throws, and resource trades.
- `highspeedwara-coaching`: highspeedwara's frame-and-Drive analysis of top JP players (81 note.com articles, members-only included). Check the Drive ledger (who led on Drive entering the corner and before oki, overspending while ahead, arriving at the corner with 2 bars or fewer, taking more guesses when the opponent was near 2 bars), the neutral / oki / defense damage split against Leshar's 50-69% from neutral, raw rushes that got checked (was the opponent made to stop pressing first; close vs far rush), walk length before stuffed pokes, fireballs thrown inside the perfect-parry danger band (about 18-21f to arrive), oki with only one follow-up per setup, and pressure that whiffs on walk-back. Cite as "highspeedwara #NN".

## Throws, shimmies and oki
Load when: throws landed plus throw techs of 3 or more, a throw tech punished, a tick throw, or oki damage at 20%+ of the total.

- `sf6-improving-shimmy-exdojo`: judging throw and shimmy offense (lab shimmies, react instead of autopiloting, commit, gather throw-tech info before shimmying, in-and-out shimmy and delay-jab checks), and the opponent's throw defence.
- `sf6-delayed-throw-offense-exdojo`: when the player shimmies or down-backs to bait a reversal, check whether a 7-9f delayed forward throw would have kept their turn; spot naturally delayed throws (beat supers, lose to ODP), back throws that gave up the corner, and delays punished by wake-up neutral jump or big buttons.
- `sf6-delay-option-selects-exdojo`: classify each oki/pressure setup as delay-tech territory (strike and throw both tight) or delay jump-back / delay jab territory (throw needs a walk-up), judge the player's timing, and flag option selects where blocking was better.
- `sf6-back-recovery-exdojo`: for each knockdown, note back roll vs normal recovery and what the attacker did next; flag throw loops a back roll would break and back rolls that helped zoners.

## Pressure and confirms
Load when: frame trap or stagger rows (the 2HP flow for Cammy), a dropped confirm, Drive dumped on block, or a missed lethal.

- `sf6-jab-strings-exdojo`: log light strings (chain gaps, enders, spacing), the defender's habits during and after strings (mash, delay tech, delay jab, after-string button), and whether the attacker adapted.
- `sf6-stagger-pressure-exdojo`: classify each player's defensive timing (reversal, quick ~3f, safe ~6f, reactive ~12f), and judge frame traps vs staggers, manual vs automatic staggers, checkpoints, out-of-range jab staggers and defence after a failed stagger.
- `sf6-hit-confirms-exdojo`: flag meter dumped on block and dropped confirms on hit (confirm off the Drive Rush normal, not off 2MK), Drive spent on unconfirmed cancels before burnout, and throw attempts made without holding forward.
- `sf6-structuring-offense-defense-exdojo`: tag oki/pressure options as immediate or delayed, identify each player's primary and panic defensive options and the message they send, and name the Venn-diagram answer to the opponent's shown option set.

## Defense decisions
Load when: any wake-up, reversal, taken-throw or chess / poker call written up (in practice nearly every Full).

- `sf6-the-defense-equation-exdojo`: judging defensive decisions (risk/reward vs the take-the-throw baseline, the six modifiers, frequency and conditioning, "could you have guessed better?").
- `sf6-defense-offense-101-exdojo`: default to blocking when ahead on health and Drive, look for manipulation chains (show an option, then switch once they adapt), check reversal baiting on offense and "play the player, not the character", and end the defense section with one focus for the player's next session.

## Game plan and game state
Load when: the set_gameplan dataset and key-decision rows (every Full writes set_gameplan).

- `sf6-simple-gameplan-exdojo`: write the player's Cammy plan as it showed (control tools, gap-checked Drive Rush string, combos, oki per knockdown, throw/shimmy spots), note what's missing, and label the opponent's reactions as habit vs choice.
- `sf6-holistic-lens-exdojo`: at key decisions, read screen position, both health bars, Drive and super together to say what each player likely wanted (corner escapes, wake-up DP or parry), and flag Drive spent for small damage.
- `sf6-matchups-gameplans-exdojo`: state each character's game plan from its kit, who controlled spacing relative to the key pokes, the punish relationships that mattered (and missed ones), and whether the player adjusted beyond layer 1.

## Opponent type and reactions
Load when: an opponent read Maniac or unstable, an unfamiliar matchup, or 30%+ of damage taken from Drive Rush, Drive Impact, jumps or whiffs.

- `sf6-beating-unstable-players-exdojo`: vs unstable or random opponents, check full punishes on unsafe options, the opponent's "inevitable tools" and the player's answers, round openers vs gambit characters, and skill/knowledge checks.
- `sf6-consistency-exdojo`: judge each player's game plan and win condition, round-start choices, and volatile decisions (fireballs in jump range, whiffed heavies, committal specials, random turn-steals), plus safe-jump use.
- `sf6-reactions-exdojo`: for hits from Drive Rush, Drive Impact, jumps and whiffs, separate reaction problems from positioning/anticipation problems; log patterns each player shows, judge answers by mental-stack cost and risk (super/perfect parry vs Drive Impact, down-back vs 2MK~Drive Rush), and flag defensive-option overuse.

## Fireballs
Load when: a fireball character in the set, or projectile rows.

- `sf6-fireball-101-exdojo`: for fireball characters, the loop range and light / heavy / OD mix (heavy ends the turn), whether the first fireball was hidden; for the defender, what they did after a heavy and whether they neutral jumped a low-Drive zoner; fireball Drive Rush value from `tools\full_review_fireball_drive_rush.py`.

## Terms
Load when: a term needs a definition.

- `sf6-fgc-glossary` (reference, load when needed): Infil's FGC glossary (General + Street Fighter terms) for consistent wording and quick definitions.

When the player adds a guideline skill, add it to one group here (with its one-line check); full-review-report section 1 points to this file.
