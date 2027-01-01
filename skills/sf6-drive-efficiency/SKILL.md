---
name: "sf6-drive-efficiency"
description: "Value Drive and super spending: resource vs meterless routes on offense, reversal / parry / Drive Reversal vs blocking on defense, burnout causes. Use in every Full review, the Quick reversal check and Drive questions."
---

# SF6 Drive efficiency

Use this in every Full replay review (sf6-replay-analysis's full-review-report tier loads it) and whenever the player asks whether a Drive or super spend was worth it. The question is always: **what did the spend buy, compared with the best route that didn't spend?** And on defense: **what did the choice cost in Drive, compared with blocking?**

Drive moves in both directions all the time, not only when a player spends it:
- **Hitting gives Drive back**: the attacker gains Drive when an attack connects, on hit **and on block**.
- **Blocking costs Drive**: every blocked attack drains the blocker's gauge (Drive damage on block).
- **Getting hit can cost Drive**: punish counters and **Drive Impact hits** drain the victim's gauge on top of the damage.
- **Parrying gives Drive back**: each parried hit refunds part of the parry's cost.
So a player's Drive economy = what they spend + what they lose (blocking, punish counters, Drive Impact) - what they gain (hitting, blocks, parries, regen). Burnout usually comes from the losses as much as from the spending.

## 1. Gauge facts (measured, not remembered)
Measured from the player's REFramework captures (Nov 2026 patch). Re-measure after a patch with `tools\drive_measure.py "replays\*.json"` (Drive changes by state) and `tools\drive_contact.py "replays\*.json"` (gains and losses on contact by move type), and cross-check the SuperCombo `Street_Fighter_6/Gauges` page. Drive gauge max 60,000 = 6 bars; super max 30,000 = 3 bars.

| Item | Measured |
|---|---|
| Passive regen | +40 per frame (about 0.24 bar/s); +20 while being hit or held in a throw; +60-100 while walking forward |
| Raw Drive Rush (from neutral) | 1 bar |
| Drive Rush cancel (pressure / combo) | 3 bars, taken about 10 frames into the rush |
| Drive Rush button bonus | the first button out of a Drive Rush is **+4 frames** on block and on hit (a -1 button becomes +3), so it starts pressure and leads to bigger combos than the same button without Drive Rush |
| Last bar spent | the drop that empties the gauge starts burnout on the same frame; it still counts as spending (or as Drive lost blocking) |
| Extended supers | some supers take more after they start: Terry's SA2 takes a 3rd super bar if available and a 3rd hit for 1 Drive bar. They count as one super at their own level, tagged "extended" |
| Raw Drive Rush from parry | 0.5 bar for the parry + 0.5 when the rush starts = 1 bar. This is a raw Drive Rush even when the opponent is still in blockstun: only the 3-bar drop makes it a cancel. The resource log's `drive_rush_cancel` is the 3-bar part of Drive Rush spend; the Drive economy chart shows it as its own Spent slice |
| Drive Impact | 1 bar |
| Drive Reversal | 2 bars |
| OD special | 2 bars |
| Drive Parry | 0.5 bar to start, then 0.3 bar/s held |
| Successful parry | usually +0.5 bar per parried hit; some refunded +1 bar (likely perfect parries; check) |
| Attacker gain on contact (hit or block) | about +0.03 for lights up to +0.15-0.2 for heavier hits and specials, per hit; adds up to ~1-2 bars a round for an active attacker |
| Drive damage to a blocker | about -0.05 for lights, -0.2 to -0.5 for mediums, heavies and specials, per blocked hit; a Drive Impact on block takes more |
| Drive damage to a player getting hit | most hits take none; punish counters about -0.2 to -1 bar; a Drive Impact hit -1 bar or more |

Drive lost while blocking or getting hit is **not** spending (the resource log excludes it from the spending categories), but it is part of the cost of the situation that caused it (section 4).

## 2. What a bar is worth
There's no fixed exchange rate; value a resource by what else it could have bought and what losing it risks.
- **Damage equivalent:** for each character, the median extra damage a bar bought in the player's history (route comparison in section 3, from the database). Use that as the base value of 1 Drive bar and 1 super bar, per character. With fewer than ~5 comparable routes, say the value is uncalibrated rather than inventing one.
- **Scarcity:** the bars that take a player below 2 are worth more, because they sit next to burnout (no Drive Rush, no parry, no Drive Reversal, chip damage, a blocked Drive Impact can stun in the corner). Flag every spend that left the spender at 2 bars or fewer, and every burnout, with what drained them (spending vs blocking vs getting punish-countered).
- **Burnout and super insurance (2026-12-15):** burnout is a large cost, not one bar's worth: no Drive Rush, Drive Parry or Drive Reversal, chip damage, and a Drive Impact can stun. Once burnt out, an invincible super is the player's only reliable way out of a Drive Impact into stun or out of pressure, so a super bar is worth more when its holder is burnt out or close to it. Spending the last invincible super while burnt out (e.g. on a wake-up reversal that gets baited) gives up that insurance; a burnt-out player with no invincible super is open to everything. Check which of the character's supers are invincible in the frame data.
- **Measured values (2026-12-16 calibration, `tools\reversal_calibration.json`, `py tools\cli.py reversal calibrate`):** a Drive bar is worth about 395 damage pooled (Cammy 381), a super bar about 794 (Cammy 695); use the character's row, and say "uncalibrated, pooled value" where the file falls back to pooled. Burnout costs about 200 damage on top of the bars (198: burnt-out players take about 41 more damage per second while the opponent is free to act, over about 5 such seconds; partly the losing position that caused it). **Super insurance** (matched round loss, invincible supers from the frame data's Invuln column): burnt-out players holding one lost 3.7 points fewer burnout rounds than matched players without (SE 1.3), worth about 465 damage pooled (SE 158). The raw any-super comparison is bigger but unmatched (stunned 0.49 vs 0.73 a minute; burnout rounds lost 32.5% vs 51.3%), so quote the matched value.
- **Lethal:** a spend that kills or wins the round is worth it (chess, full-review-report "Chess or poker?"). A spend that adds damage to an opponent who dies anyway is waste.
- **Opportunity:** super bars kept for a Level 3 / CA threat or a reversal have value unspent; note when a spend gave up a later kill threat.
- **Time:** at +40/frame, one bar regenerates in about 4 s of neutral. Early-round spends recover; late-round or low-Drive spends often don't.

## 3. Offense: resource route vs free route
For each combo or pressure sequence that spent Drive or super, compare it with the best route from the **same starter** that spent nothing (or less). Per combo the analyzer records (hits rows, `hits` table in sf6.db):
- `damage`;
- `drive_spent`, `super_spent`: what the attacker spent from 20 frames before the first hit (raw Drive Rush / Drive Impact in) until they were free; for a throw or command grab `drive_spent` counts from 20 frames before the grab connects, or from its start when that is earlier (T-309); the bars of the super or OD special that starts the combo count even when they went long before its first hit (T-310); each bar counts for one row: when an OD move first absorbs a hit with armor, the combo it then starts has its bars, and when a hit is cancelled into an OD move that is absorbed and starts nothing, the hit has them (T-316);
- `drive_gained`: what the attacker got back from hitting during the combo;
- `drive_damage`: the victim's Drive lost during the combo (punish counter, Drive Impact, throws);
- `knockdown` (hard knockdown / back recovery / normal recovery) and `kd_adv`: frames between the attacker being free and the victim being free. On a knockdown, the victim counts as free on their first frame out of the wake-up, even if that frame blocks or gets hit by a meaty; whatever the attacker does next (a special with its own movement included), the number is the same (T-266, 2026-12-27). Without a knockdown, it's plain frame advantage after the combo (left empty after a trade, or when the combo was cancelled into a move the victim blocked). The attacker isn't free during a move cancelled from the last hit (a whiffed juggle follow-up, a fireball or stance set-up), only once that move recovers, so `kd_adv` is the advantage the attacker actually had when the victim woke up (since 2026-12-16; a Ryu 2HP > whiffed Hashogeki read +73 before, +19 now). A cancel into Drive Rush, Drive Parry, a jump or a dash still counts as free;
- `corner_dist`: the victim's distance to the corner afterwards (0 = in the corner);
- `victim_drive_after`: the victim's Drive afterwards.

Then:
- **Gain** = (damage difference) + (Drive damage difference and Drive gained, at bar value) + (corner difference, at the corner value) + (oki difference, judged in words until the thresholds in section 5 exist).
- **Corner value** (T-155, from the win-chance model): a route that leaves the victim cornered (`corner_dist` within 1.5 units, 0.75 squares, the wall behind them) when the other route doesn't is worth about 7% of the victim's max health, about 710 damage at 10,000 (being cornered costs about 7.3 win-% at an even state, mid-round). `py tools\cli.py winchance corner [--char C]` gives the current value (it refits with each weights version, and is larger early in the round, smaller late). A route that gives the corner up (the attacker ends cornered) costs the same.
- **Net cost** = Drive spent - Drive gained back by the route's hits.
- **Efficiency** = gain per net bar. Compare it with the bar's value from section 2.
- Verdicts: **worth it** (gain clearly above cost, or it killed or burnt them out; reaching the corner counts through its value in the gain, not again here), **marginal**, **waste** (the free route got nearly the same, or the spend left the spender burnt out or at ≤2 bars for little gain).
- Where to get the free route: first from the same player's history in sf6.db (same character and starter, `drive_spent = 0 AND super_spent = 0`); otherwise from the character's SuperCombo combo page, and say it's theoretical.
- **Drive Rush value (from the player):** the reward is generally large (the +4 on block and on hit). A **raw drive rush** (1 bar) is generally Drive-efficient and fairly low risk: the downside is the bar plus a clean or counter hit if it's checked, and it's a safe, easy way to start pressure. Only flag it when the opponent keeps checking it and the player doesn't adjust. A **drive rush cancel** (3 bars) is relatively expensive, so it needs a real payoff (a confirmed combo, the corner, burnout pressure). Don't weigh character-specific Drive Rush strength for now.
- **Pressure spends** (pressure drive rush cancel, OD specials on block, raw drive rush): judge by what came next (hit, throw, blocked and safe, blocked and punished, checked), and count the Drive they took off the blocker plus what the attacker gained from the blocked hits. Report hit rate and average damage per 3-bar Drive Rush over the set.
- **Drive Impact**: what it bought per bar (hit, punish counter, blocked into corner stun, Drive-Impacted back), including the Drive it took off the victim. Per Drive Impact (T-162, 2026-12-21): `drive_impact_events` gives the context (combo, answer to Drive Impact, wake-up, vs committed move, cold read), likely reaction vs read, the outcome and the net; `py tools\cli.py driveimpact show SET_KEY`.
- `kd_adv` values above ~60 on knockdowns are rare and worth checking on video (long juggles, Drive Impact crumples and supers can confuse the rule).
- `hit_kind` 'armor' (2026-12-16): a hit absorbed by armor (Drive Impact, E. Honda's OD Sumo Headbutt, Alex's Heavy Lariat), lens 'Armor absorbed', `victim_move` the armored move. It did no damage and started no combo: leave it out of hits, combo starters and lethal chances.

## 4. Defense: spending to get out vs blocking
At each defensive spend (wake-up reversal, Drive Reversal, Drive Parry, OD reversal, super reversal), compare it with **blocking / taking the throw** (the baseline in sf6-the-defense-equation-exdojo).

**Expected loss from blocking** the situation:
- the **Drive the blocker loses** on each blocked hit, and the Drive the attacker gains from them, plus chip;
- the attacker's likely follow-ups, weighted by **this attacker's shown frequencies** (set and database): throw ~1,200 x their throw rate, shimmy into punish counter x shimmy rate (punish counters also drain Drive), frame-trap counter hit x rate, and a reset of their pressure;
- what staying in the corner / under pressure costs over the next exchange, and how close the blocking Drive drain puts the defender to burnout.

**Expected value of the spend**:
- **Reversal / OD reversal / super:** success x (damage + position + turn back + Drive gained from the hit) minus baited x (punish-counter combo damage + its Drive damage) minus the bars at their value. Use the attacker's bait rate (how often they blocked or shimmied wake-ups).
- **Drive Reversal:** 2 bars to end pressure with recoverable damage and space; worth it when the blocking loss it avoids (including the Drive the rest of the string would have drained) is bigger than 2 bars plus the risk of being baited (-6) (sf6-drive-reversal-exdojo). Flag ones that left the defender at ≤2 bars.
- **Drive Parry:** cost 0.5 bar + 0.3 bar/s held; refunds about **+0.5 bar per parried hit** (sometimes +1), which can make it cheaper than blocking the same string, and a perfect parry gives a punish. Main risk: being **thrown out of parry** (punish-counter throw damage plus Drive lost). Per player the analyzer logs every parry (`parries.json`, `parries` table): frames held, cost, hits parried, Drive regained, net, perfect, and what happened next (nothing, raw drive rush, punished them, hit, thrown). A parry habit with positive or small negative net Drive and few throws is efficient; one that keeps getting thrown or hit is expensive defense.
- **Getting thrown or punish-countered** after a defensive choice is part of that choice's cost (damage and Drive).

Verdict per spend: better than blocking, about even, or worse, with the numbers. Defensive calls are usually poker (full-review-report "Chess or poker?"): judge them against the attacker's shown frequencies, not the single outcome.

**Wake-up reversals from the attacker's side (2026-12-15):** use the reversal economy (`py tools\cli.py reversal show SET_KEY --player NAME`): every wake-up where the defender could reversal, the attacker's choice (meaty / throw / jump vs bait / block / walk back / held), the reversal and the score (punish or damage taken, plus the defender's spent bars at their value and burnout cost). Judge a set's reversals by economy per wake-up and round-costing reversals, not by count: a few reversals that don't cost the round are fine, a baited reversal pays about 3,300, and covering a wake-up against someone who rarely reversals costs the usual oki value each time. A Drive Reversal that hits is scored as +2 bars for the attacker; the turn and space it wins back aren't valued yet, so say so when it matters. Compare with the focus item `reversal_economy`.

## 5. Oki thresholds (to be added)
The player plans to add **knockdown-advantage thresholds** that say which okizeme options a given plus frame allows (e.g. meaty a 5f button, safe jump, strike/throw without a dash, dash-up meaty, needs Drive Rush), per character. When the table exists, turn each `kd_adv` into named oki options and include them in the offense gain. Until then, report `kd_adv` and the recovery type, and describe the oki in words. First known value (2026-12-16): +42 allows a safe jump for every character, if the attacker is close enough for the jump attack to connect (usually the corner, not always); exceptions such as Lily's stocked DP (4f) beat it; per-character numbers: A.K.I. +44, Chun-Li +46, Zangief +43; Dhalsim's come from specific setups, not a standard number. Rule and exceptions list: `sf6-coach-shog`, "Safe jumps: +42 for every character".

## 6. Where the numbers are
- **Per combo** (hits rows / `hits` table): `drive_spent`, `super_spent`, `drive_gained`, `drive_damage`, `knockdown`, `kd_adv`, `corner_dist`, `victim_drive_after`.
- **Per player per round** (`resources.json` / `resources` table): Drive spent by category (Drive Rush, Drive Parry, Drive Impact, Drive Reversal, OD specials, other), super bars spent with each super (as `L<level> <move>[ extended] (<bars> bars[, +<n> Drive]) @<timer>`: the level is the bars its first drain used, and later drains while the player never left the super animation, unless a fresh super start, are added to it), burnouts, gauges left at round end, plus `gain_hit`, `gain_block` (Drive gained by hitting), `parry_regain`, `loss_block` (Drive lost blocking), `loss_hit` (lost getting hit), `loss_hit_drive_impact`, `loss_hit_punish_counter`.
- **Per parry** (`parries.json` / `parries` table): as in section 4.
- report.md has `resources`, `contact`, `Drive efficiency` and `Drive Parries` sections.
- On the dashboards: separate Drive and super spending charts (super by level), the Drive economy section (Out vs In, Drive Parry summary, combos that spent resources), and a Drive economy trend on the Overview. Knockdown advantage is recorded but left off the dashboards until the player adds their oki thresholds.

## 7. Reporting
- **2MK Drive Rush cancel combo rate (2026-12-04), only for characters with a cancellable 2MK:** report.md's `2MK Drive Rush cancels` line gives each player's cancels (combo / pressure / whiff), the share that became a combo, and the character's break-even rate from `tools\drc_breakeven.json` (at the damage a Drive bar buys, and with a 1.5x Drive margin). A cancellable 2MK can't be hit-confirmed, so the combo rate is really how often 2MK hits where the player uses it. Below break-even: use it where 2MK is likely to hit (a walk-forward, after a plus frame, against a presser) and less against someone crouch-blocking; at low Drive (3 bars or less) hold it to the margin rate. Recompute with `py tools\cli.py recount drc` (prints the table against the current file; `--write` backs it up and rewrites `tools\drc_breakeven.json`) when the database grows. Characters under 20 cancels aren't listed (C. Viper's Drive goes to super jump cancels). Report tables come from the `drc` report section; findings in obs-0058 / obs-0059.
- In the Resources part of the report, add **Drive efficiency** for each player: the Drive economy per round (spent, lost blocking, lost to punish counters / Drive Impact, gained from hits, blocks and parries), damage bought per net Drive bar and per super bar, the 2-3 best and worst spends (round + timer, route used vs free route, gain, verdict), parry net Drive and times thrown out of parry, and what drained them before each burnout.
- Defensive spends go in the defense section, with the blocking baseline (including the Drive blocking would have cost) beside them.
- Say what's measured vs estimated. Expected-loss figures rest on frequency estimates from small samples: say how many instances they rest on.
- Feed the Drive spending spectrum (Saves ↔ Spends, with its Cash-in qualifier; it was Resource use, Conservative ↔ Spendthrift, until 2026-12-17) in player reads: efficiency shows *whether* a heavy spender is wasting it or cashing in. Drive spending is internal (set pages only), since it mostly tracks who won.