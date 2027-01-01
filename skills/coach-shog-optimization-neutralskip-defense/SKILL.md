---
name: coach-shog-optimization-neutralskip-defense
description: "Expected value of stopping the ways opponents get past neutral, from sf6.db: anti-airing jump-ins, checking raw Drive Rush, and stopping neutral skips (Cammy Quick Spin Knuckle, Terry Burning Knuckle, Ken Dragonlash Kick and others), a player's rates against each MR band and the notables. Use for 'how much is my anti-air worth', 'am I checking Drive Rush enough', 'what do neutral skips cost me', or which of the three to practise first."
---

# Neutral defense: what stopping jumps, Drive Rush and neutral skips is worth

A player who asks gets their own numbers. Don't publish a named player's numbers, or give them to someone else, without asking.

## Run
`py tools\optimize_neutral.py --player CFN --char Cammy [--bar 395] [--skips REGEX]` (read-only, a few seconds). `--split-test 20` is the null test.

## The model
**Worth a round = times faced a round x (the player's share of each answer less the group's) x what that answer is worth.**
- **What an answer is worth:** the defender's health and Drive gained on the attacker over the next 6 seconds, compared with the same defender's other answers. It is split into three parts:
  1. **Damage of stopping or punishing it:** the anti-air, the check, or the punish after blocking it.
  2. **Damage taken from it:** what getting hit costs. Stopping it saves this.
  3. **What follows:** pressure given up after a block (the opponent's plus frames), oki, corner and Drive.
- **Answers:** stopped (hit first, anti-aired, traded or punished on landing or whiff), blocked and punished, perfect parry, parried, blocked, nothing, got hit. **Perfect and normal parries stay apart:** a perfect one wins, a normal one loses.
- **Groups:** the player, 1600 and below, 1601-1799, 1800+, notables (kept out of 1800+). Each is weighted to what the player faced: the same jump situations, rushing characters and skip moves. Jumps and Drive Rush compare players on the same character; skips compare defenders on any character.

## What counts
- **Jump-ins:** only when the player was free to answer. Jumps after a knockdown, back jumps, and dive kicks and other moves that change the arc are out. Split by what led to the jump.
- **Raw Drive Rush:** started in neutral, not a cancel in a blockstring.
- **Neutral skips:** from mid range or farther: Burning Knuckle, Crack Shoot, Quick Spin Knuckle, Hooligan, Dragonlash Kick, Demon Raid, Scissor Kicks, Somersault Skull Diver, Hazanshu, Gladius, Tiger Knee Crush, Yoga Teleport, Kill Rush. Change the list with `--skips`.

## Reading it
1. Total gap against each group, then which of the three it comes from. "unclear" means the range includes zero.
2. For the biggest one: the three parts, then the situations, characters or moves behind it. Under 50 faced is a hint.
3. **"10 points more stopped"** says what practice pays: the first number takes the points from every other answer, the second only from getting hit. Compare the three threats on the first number to choose what to practise.
4. Turn it into advice with the move's frames on block: plus or safe means check it before it lands or block and respect the turn; -4 or worse means block and punish, if it ends in range (`sf6-coach-shog`, Safe by spacing). For jumps, split the advice by what led to them.

## Limits
- An average over the next 6 seconds, not pure cause: players pick their answers, and a strong position makes more than one of them work.
- Bands face their own level, so a skip stopped at 1800+ isn't the same skip as at 1600.
- Null test (2026-12-31): mean about 0, spread 39-74 a round, 95% held zero. Call a total gap under about 80 a round unclear, more for a player with few rounds.
- "nothing" includes jumps and rushes that ended out of range.
