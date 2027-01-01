---
name: coach-shog-optimization-confirm-efficiency
description: "Expected value of confirming more hits for a player, from sf6.db: Drive Rush cancels, special and super cancels, and links, on hit and on block, by button, against notables or an MR band. Shows what every confirmable starter is worth a round against each MR band and the notables. Includes the break-even against learning a better combo. Use for 'should I work on confirms or combos', 'which button should I confirm', 'what are my confirms worth'."
---

# Confirm efficiency: what confirming more hits is worth

A player who asks gets their own numbers. Don't publish a named player's numbers, or give them to someone else, without asking.

## Run
`py tools\optimize_confirms.py ...` (read-only, a few seconds; shares `optimize_core.py` with the combo script)
- **`bands --player CFN --char Terry`: start here.** Every confirmable starter (cancel and link), worth a round for the player, each MR band and the notables of the character, and where the gap comes from.
- `gap --player CFN --char Terry [--ref notable|1800|1600-1799] [--bar 395]`: matching the reference, shares on hit and block, and what 10 points more is worth by button and route.
- `even --q 45 --e 777 --upgrade 706 [--blocks 2.2] [--block-cost 290]`: confirms against a better combo for one button. `--e` = the worth of the player's usual combo less a single hit, `--upgrade` = the better route's worth less the usual one (both from `optimize_combos.py route`); `--blocks` = blocks per hit.
- `--split-test 20`: null test.

## The `bands` report
Worth a round = hits x (single hit + share converted x what the combo adds) + blocks x the cost of cancelling into them. Clean and counter hits only.
1. Give the totals for the player, 1600 and below, 1601-1799, 1800+ and the notables.
2. Explain the gap by its four parts: landing the starter more or less often, converting hits, worth of the combo, and cancels into block. **Only "converting hits" and "cancels into block" are confirming.** A gap in landing is neutral, and a gap in combo worth goes to `coach-shog-optimization-combo-efficiency`.
3. Then the starters behind it, each with hits a round, share converted (Drive Rush, special, link) and share on block. Close shares on hit and block mean no confirming.
4. Each band faces its own level, so landing rates aren't like for like. "unclear" means the range includes zero; "(a hint)" means under 25 hits.

## The model
- **On hit:** hits a round x points gained x what the combo adds over a single hit (damage, Drive, oki, corner carry; the player's own average).
- **On block:** blocks a round x points x what the cancel costs, measured as health and Drive 6 seconds later against doing nothing, same player.
- **Three ways to gain 10 points:** `hit` = on hit only, a real confirm. `block` = 10 fewer on block. `buffer` = 10 more on both, which is what pressing it more without looking gives. The distance between `hit` and `buffer` is what the confirming itself is worth.
- **Break-even with combos:** a better route is worth conversion rate x upgrade. Confirms match it at conversion rate x upgrade / E points. So a low conversion rate with a good combo means confirms, a high rate with a weak combo means the combo.

## What counts (T-313, `sf6-coach-shog` Theories #5 and #6)
- Punish counters, burnout and airborne hits are out: the player already knew, or couldn't.
- `confirm` only where the button has a 15f+ window for that route. **A cancelable 2MK is always a buffer**, and `under 15f` links are pre-pressed: say "convert more", never "confirm more".
- Links have no cost on block here: the button pressed there is pressure.

## Reading it
1. Rank buttons by `hit` + `block` for the `confirm` rows; give the 2MK's `buffer` number apart.
2. Show both bar values. **The price of Drive decides the block side:** a Drive Rush into block costs about 290-470 at 395 a bar and gains about 150-300 at 83. Where it flips, say so, and don't tell a player to stop pressure Drive Rush on this number alone.
3. Equal shares on hit and block mean no confirming, whatever the size.
4. To answer "confirms or combos", run both skills with the same player, reference and bar, then compare totals; use `even` for a single button.

## Limits
- Null test (2026-12-31): mean 0, spread 22-40 a round, 98% held zero. Call a gap under about 80 a round unclear.
- Players choose when to cancel, so the block cost is an average over those choices, not a pure cause.
- "(everyone)" on a row means the player had under 8 such combos.
- Buttons that hit twice aren't in the confirm data.

## Example
Terry 2MP, normal hit, midscreen (2026-12-31, 395 a bar, 8 and 5 examples): the usual Drive Rush route is worth 777 over a single hit, the better one 1,483. At 45% converted, learning it matches 41 more points of confirms, or 22 if the cancels into block drop by as much.
