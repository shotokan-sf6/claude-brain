---
name: coach-shog-optimization-combo-efficiency
description: "Expected value of better combo routing for a player, from sf6.db: damage, Drive spent, resulting oki and corner carry, by starter and by route, against notables or an MR band. Use for 'which combo is worth learning', 'is this route better', 'what do my combos leave on the table', the player's most common combos and what to swap them for, or confirms vs combos (with coach-shog-optimization-confirm-efficiency)."
---

# Combo efficiency: what better routing is worth

A player who asks gets their own numbers. Don't publish a named player's numbers, or give them to someone else, without asking.

## Run
`py tools\optimize_combos.py ...` (read-only, a few seconds)
- **`improve --player CFN --char Terry [--top 6] [--checker SCRIPT]`: start here.** The player's most common combos, and for each one the best overall, most damage, best oki and most corner carry, with the reason.
- `gap --player CFN --char Terry [--ref notable|1800|1600-1799] [--bar 395]`: what the reference's routing would add a round, in parts, then by starter.
- `route --char Terry --button 2MP --kind clean|counter|punish [--zone midscreen|corner|"back to the corner"] [--player CFN]`: every route seen, best first. Always give `--zone`: corner and midscreen routes don't compare.
- `gap ... --split-test 20`: null test (the player's own sets in random halves). Use it after changing the script.

## The `improve` report
For each of the player's most common combos, give: how often it's used, what it does, then the picks.
- **Best overall** = highest worth (below). Explain it with the parts printed after it: more damage, less Drive, better oki or more carry. Then **most damage**, **best oki** and **most corner carry**, each with what it gives up.
- **Same spot only:** a route is compared within the same starter, hit type and place (midscreen, corner, or the attacker's own back to the corner), so it has landed from there.
- **Seen routes:** suggested only when common at 1800+ and among notables: landed 5+ times by 2+ of them, and 5% or more of their combos there or 10+ times by 3+. Quote that share. A better route outside that is listed as "Seen, but not common": mention it as an option, not the advice.
- **BUILT routes:** two real routes joined at a pair of moves they share, kept only when a route checker (`--checker`) says every step connects. **Always say it was built and nobody in the data has landed it from that spot**, that its oki and carry are borrowed from a real route with the same ending, and to try it in training mode first. Without a checker, suggest none; never make one up by hand.
- **Left out:** better on hit, but the starter can't be confirmed and the move is worse than -3 on block. Don't advise these from a clean or counter hit.
- The total at the end assumes every swap lands. Pick one or two to practise: the biggest gain a round first, then the easier one.

## What one combo is worth
damage - Drive bars x the bar value + oki + position
- **Drive bar:** 395 (calibrated). The win-chance model says 83, so both are always shown. If the answer changes between them, say so.
- **Oki:** the attacker's average net on the next wake-up by knockdown advantage, opponent not cornered; the character's own number from 150 cases.
- **Position (corner carry):** 712 health for a cornered opponent x the chance of being cornered over the next 3 seconds at that distance, less the same for the attacker's own corner; end of the combo minus its start. The corner is counted here only, never in oki too.
- Left out: combos after a perfect parry (half damage), combos that kill (`sf6-drive-efficiency`, the lethal check) and combos that used super (from the average, not from the conversion count).

**Expected value of a better route = hits a round x the player's own conversion rate x the gain in worth.** The conversion rate is held still; raising it is `coach-shog-optimization-confirm-efficiency`.

## Reading it
1. Total first, at both bar values. Ranges run a little narrow (null test 2026-12-31: 85-88% held zero, spread 31-42 a round), so **call a total gap under about 80 a round unclear**, whatever its range says.
2. Then the parts: is it damage, Drive, oki or carry? A gap made only of Drive means the player spends more for the same damage: advise the cheaper ender, not a harder combo.
3. Then the top 2-3 starters, and `route` on each for the actual combo. Under 5 examples is a hint.
4. Check the route is possible there: Drive, corner distance, character's hurtbox, and the combo library (`tools\combos\<char>.json`).

## Limits
- The reference lands hits in other situations too (meaty, Drive Rush first, more Drive in hand), so part of a gap isn't routing.
- Dropped combos count as what they did, so a gap mixes execution and route choice. `route` tells them apart: same start, cut short.
- Oki value barely changes with advantage (Terry 318 at +20-29, 326 at +40 or more): it is an average of what players did, not what a setup could do. Don't use it to dismiss a known setup.
- Many starters are listed, so a few `*` come up by chance.
