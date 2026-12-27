# SHOTOKAN

The words SHOTOKAN's code, data and reports use for what a reviewed SF6 set shows about a player. Fighting-game vocabulary lives in the `sf6-fgc-glossary` skill, and stat labels live in the metrics registry.

## Player style

**Player archetype**:
How a player plays one character, pooled over 10+ sets on it (Rushdown, Observer, Counter-puncher, Wall, Maniac, Footsies Enjoyer, Space controller, Zoner, Grappler, Throw-heavy, Balanced). Written "A / B" when the player sits between two.
_Avoid_: putting it in the set-style field

**Set style**:
How a player played one set: Aggressive, Defensive, Fundamentalist or Balanced. It describes the set, not the player.
_Avoid_: archetype (for one set), Footsies Enjoyer (a player archetype)

**Lean**:
Up to two tags beside a set style for where the player sits in the pool's top or bottom 20% (for example "holds block", "throw-heavy"). No numbers.

**Confidence**:
One word, High, Medium or Low, on every read. For a player archetype it comes from the label's share of resamples: 0.7+ High, 0.5-0.69 Medium, under 0.5 Low.
_Avoid_: Medium-High and other blends

**Reviewer's call**:
A Full review's override of a computed spectrum or player archetype, shown with the computed value beside it.

**Personal baseline**:
The configured player's set compared with the median of their own sets in the previous 7 days.

**Spectrum**:
A 1-5 score for one behavior between two named opposite ends, measured against the player's character.
_Avoid_: trait score, axis (in prose)

**Visible spectrum**:
A spectrum shown on player profiles and in comparisons.

**Internal spectrum**:
A spectrum shown on set pages only. It is kept off profiles because it mostly tracks who won, or adds little to telling players apart.

**Qualifier**:
A second measure that adds a phrase to a spectrum's label and feeds style labels, without being a spectrum of its own.

**Temperament (defense)**:
After blocking or on wake-up, whether the player presses on reversal timing or waits. Its ends are Reversal timing and Delay timing.
_Avoid_: Impulsive / Mindful, Presses at once / Waits

**Active on wake-up**:
How often a player does something other than block or wait when waking up with the opponent near: a reversal, button, throw tech, Drive Parry, back dash, jump or Drive Impact. It describes the player, not whether the choice was good.
_Avoid_: gambles on defense, wake-up risk

**Active under pressure**:
The same after blocking, while it is still the opponent's turn: a gap in the string, the opponent even or plus, or the opponent at -1 or -2 after a light that chains. Taking the own turn back after the opponent is minus isn't part of it, a true blockstring gives no choice, and a gap of 1 or 2 frames is a chance for an invincible reversal only (a rate of its own).
_Avoid_: gambles on defense, mashing

**Drive spending**:
How much Drive and super a player spends per round. Its ends are Saves and Spends. Whether the spend paid off is its qualifier.
_Avoid_: Resource use, Cash-in (as separate spectra)

**Button economy**:
How many decision presses a player makes per round. Its qualifier is whether each press paid off: observant (high damage per press) or passive (low).
_Avoid_: Press value (as a spectrum)

**Poke volume**:
How many pokes a player throws per round in neutral, measured against the character. A poke is a medium or heavy normal that can't be cancelled. Cancellable mediums such as 2MK are not pokes.

**Uncancelled 2MK**:
A cancellable 2MK pressed in neutral and not cancelled, counted on its own next to Poke volume. Its cancel can't be hit-confirmed, so a single 2MK is a poke-like use of a button that is normally an offense starter. Other mediums count only when named as unconfirmable.
_Avoid_: counting it inside Poke volume

**Style label**:
A name for one combination of two spectra (for example Herder, Footsie player). A profile shows it only when it held in most of the player's sets.

**Profile line**:
The archetype, then the player's 2-3 most extreme visible spectra in words.

**Temperament (offense)**:
After their own attack is blocked, whether the player presses again right away while minus or respects the minus. Its ends are Presses when minus and Respects minus.
_Avoid_: Keeps pressing / Pauses, Impulsive / Mindful

**Reversal-happy**:
A style label for a player who waits for the opponent to start (reactive Initiative) and takes high-risk options, on defense most of all.
_Avoid_: Reversal gambler (its name until 2026-12-26; choices on defense are active, not gambles)

**Tick-thrower**:
A style label for a player who throws a lot and throws while minus.
_Avoid_: confusing it with the measured tick-throw count, which counts actual throws after a blocked light

**Judoka**:
A style label for a player who throws a lot, but only from plus frames and oki, never while minus.

**Turn-Stealer**:
A style label for a player who mostly strikes, and strikes while minus.

**Turn-Taker**:
A style label for a player who mostly strikes, and waits for their turn instead of pressing while minus.
_Avoid_: Counter-puncher (an archetype), Stagger player, Boxer

## Moves

**Rekka chain**:
One attempt at a rekka, a special with follow-up presses: the first hit and the follow-ups the player pressed after it. A first hit pressed again starts a new chain.
_Avoid_: rekka string, rekka combo (it can be blocked or whiff)

**Rekka stage**:
One press in a rekka chain, numbered from the first hit: stage 1, stage 2, stage 3. Each stage can hit, be blocked, be parried, whiff or be interrupted, and a chain stops at the stage where the player stopped pressing.
_Avoid_: hit 2 / hit 3 (a stage can whiff), follow-up number

**Rekka branch**:
Which follow-up a rekka chain took after stage 1 when the rekka offers more than one, named by its button: punch or kick (Jamie's Freeflow Strikes 2 / 3 or Freeflow Kicks 2 / 3). A chain that stopped at stage 1 has no branch, and neither does a chain with one follow-up line (the rekka-like Daloy ng Tubig > Alon > Alon 2).

**Rekka-like special**:
A special with follow-up presses that works like a rekka but whose counterplay changes the rules, so it is counted apart from rekkas and never pooled with them (Yasmine's Daloy ng Tubig > Alon > Alon 2). Jamie's Freeflow Strikes is the only true rekka (shog, 2026-12-17).
_Avoid_: rekka (for these), Yasmine's rekka

**Rekka gap choice**:
What the defender did after blocking a rekka stage, from their first free frame: pressed, waited, walked forward, walked back, jumped, parried, backdashed or Drive Rushed; "no gap" when the next stage came before they were free. It is the choice, kept apart from what came of it (the next stage hit, the press hit first, ...): a press the next stage beat is still a press.
_Avoid_: hit by next stage (that is an outcome, not a choice)

**Rekka stop**:
The rekka player pressing no further stage after a blocked one. With the defender's gap choice it makes the simultaneous guess at each blocked stage: the attacker continues or stops, the defender presses or holds; the next stage usually starts before the defender is free, so neither sees the other's choice first.
_Avoid_: rekka ender (the stage can be any of them), reset

**Move id**:
The game's own number for an action (its action id), the key of our move property reference. A move is the id the player started with a button (the root); a Modern and a Classic player doing the same move start the same id. Never the analyzer's label, which can be wrong.
_Avoid_: move label (as the key), animation id

**Chain** (of a move):
The ids a move runs through by itself after its root, with no new button: a DP's rise and landing, a super's cinematic, a throw attempt into the throw. A button pressed in between starts a new move (a cancel, a target combo, a follow-up), not a chain part. Totals and advantage cover the whole chain.
_Avoid_: combo, string, rekka chain (that is the player's follow-up presses)

**Carried value**:
A measured value shown on a new patch that still comes from an older patch, because the new patch has fewer than 3 agreeing samples of it yet. Marked carried (from that patch); a move the patch notes changed is also marked changed, not re-measured.
_Avoid_: old value, stale value

**Few samples**:
A measured value seen too rarely to trust: fewer than 3 samples or under 80% of them agreeing (frame counts, damage, gauges), fewer than 30 contacts (distances). Shown, but marked. For an advantage (T-128) the count is of clean samples on the move's first active frame; a meaty's value never stands in, so with none the move reads "few samples" with no number.

**Normal value**:
A move's frame advantage on a clean hit (or block) on its first active frame: not a meaty, counter hit, punish counter, out of a Drive Rush or against a burnt-out opponent. One number for block and one for hit; the other states come from it by the state formula.
_Avoid_: base advantage, the advantage range

**State formula**:
How the other states follow from the normal value: counter hit +2 and punish counter +4, on hit only (a blocked move can't counter hit); out of a Drive Rush +4, on block and on hit; they add up (punish counter out of a Drive Rush = +8); a meaty on active frame k adds k - 1 and the states add on top. It holds while the hit leaves the opponent standing; a counter hit that knocks down, crumples, launches, spins or wall splats is its own result.
Damage follows the same way (T-130): a counter hit and a punish counter both do 1.2 times the normal damage (Cammy 2HP: 700, 840 on both); on most multi-hit moves only the first hit is raised. Only the normal damage is published; the measured counter-hit and punish-counter damage are stored as the formula's check, and the moves that break it are listed internally.

**Meaty value**:
The advantage of a move that connects on a later active frame k: the normal value + (k - 1); the best meaty is the normal value + (active - 1). Stored for back-end analysis (oki setups), not shown on the moves page or in the public MCP.
_Avoid_: normal value (that is the first active frame)

**X(Y)**:
Recovery and total frames written on contact, with the whiff value in brackets when a whiff takes longer: Cammy 2MP recovery 14(17), total 23(26).

**Varies with height / varies with spacing**:
Marks on an advantage that has no one value. Height: an air normal, shown as the range its hits gave with the typical value. Spacing: a special whose advantage depends on the distance it connected from (Cammy Spiral Arrow), shown as the typical (median) value with the best case.

**Follow-up name**:
A move that only exists out of another one is written with its starter and the key in brackets: Shadow Slide (Sprint~MK), Reverse Edge (Hooligan~2K). It is one move in a route or a count, not two. A target combo is written the same way with all its buttons: Bitter Strikes (5LP~LK) (T-219).

**Held version**:
A move charged by holding the button, a move of its own beside the tapped one: 4[HP] (charged), 5[HP] (hold), Gladius (charged). The game starts both the same way; a use counts as held only when it went on into the held part (T-219).

**Drink mark**:
On Jamie's moves: "(1+ drink)" on the 5LP Jamie has after a drink, a different move from the plain 5LP (-3 instead of +4 on block), and "(requires 1+ drink)" on a target combo that needs drinks. Shown for the reader; the move's input and frame data are those of the name without it.

**Denjin mark**:
"(Denjin)" in the name of a Ryu move done with a Denjin Charge, as in "Hashogeki (Denjin) (H)". It is a different move from the plain one, with its own startup and block advantage. Only Hadoken and Hashogeki (H and OD), SA1 and SA2 have one.
_Avoid_: "(charged)", which is a held button (see Held version)

**Throw landed**:
A throw that connected: a normal throw or a command grab, Marisa's Enfold (Scutum~LPLK) included. A command grab can't be teched, so it is never a throw attempt or a throw tech; Scutum's other endings are hits.
_Avoid_: reading "throws landed" as normal throws only

**Input notation**:
How a move's input is written everywhere (shog, T-132): numpad direction, then strength and button (5MP, 2HK, j.HP, 236LK); the OD version doubles the button (236KK, 214PP); a charge puts the held direction in brackets ([4]6P, [2]8K); a held button is in brackets (236[HK]: Cammy's held heavy Spiral Arrow); a move with strength versions shows the strength on every one (236LP, not 236P beside 236MP / 236HP; only a move without strengths is written without one); a follow-up comes after its starter with `>` (236P > 2K: Hooligan Combination into Reverse Edge); a target combo joins its parts with `~`, each part with its direction (4MP~4HK, 5HP~5HK). A move with no known input shows its name, marked "input unknown".
_Avoid_: `~` for a follow-up, `>` for a target combo, 236HK (hold), 4MP~HK (the direction left off)

**Input source**:
Where a move's input came from: ours (the move's own name or label, our aliases), the cache (the internal frame data cache's list of move names and inputs, matched by the move's name), guessed (built from the cache's other versions of the move: a strength filled in or dropped, a hold put in brackets) or the captures (the motion and button players used). When the captures and a name match disagree, the captures win: a label can be wrong.

**Enhanced version**:
The stronger version of a special that a character state unlocks (Jamie's drink level), as the game names it. Not an OD move: it spends no Drive, and an enhanced move can be OD as well.
_Avoid_: OD, EX (for the enhanced version)

**Block punish window**:
A move the player blocked at -5 or worse, at close or mid range, counted as a chance to punish. Two counts (T-106): stand-still, where a starter fast enough reaches from where the player stood, and with movement, where it still reaches after walking, forward dashing or (with a Drive bar) Drive Rushing in first, the movement and the startup inside the window. Unknown reach stays counted in both. Always say which one a rate uses.
_Avoid_: missed punish (for a window no starter could reach), a punish rate without saying stand-still or with movement

**Spray can** (Kimberly):
One of Kimberly's can bombs: 22P throws one (Spray Can, L / M / H by distance), 22PP throws two at once (Double Spray Cans), 22K refills one (Refill Spray Cans) and 22KK fills them (OD Refill Spray Cans). She starts a game with 2, holds at most 3 and keeps them between rounds. The count is inferred from her moves (likely): the game shows it but the capture has no field for it (T-136).
_Avoid_: Spray can (smoke) (that was Hidden Variable, her teleport), Spray can (L) for a refill

**Can in a string**:
A spray can that is part of a pressure or oki string: thrown in it (a press whose result is the can's, whenever it lands) or thrown before and landing in it (its own row, kind can). A blocked can is the block the next press is judged against; a can that hits ends the string (end reason can hit) (T-136).

## Offense

**2HP flow**:
The order in which a Cammy player picks the follow-up after their oki 2HP is blocked: the cheap check first (a frame trap), then the option that beats what the defender has shown (stagger, throw or shimmy), switching once the same response shows 2 of the last 3 times. Reviews judge the mix over many blocked 2HPs, not each choice.
_Avoid_: 2HP pressure (also neutral), 2HP mixup

**Possible advantage**:
The frame advantage a setup gives when it is executed properly (heavy Spiral Arrow > forward dash > 2HP is +3, with a 5LK frame kill +4, after a Drive Rush about +5, otherwise +1). When the capture didn't measure the advantage, the possible advantage stands in for it, marked likely. A lower measured value means the dash or the button came out late: an execution note, not a weaker setup.
_Avoid_: setup advantage taken from the most common measured value, "+1 setup" (for a late +3 setup)

**Typical execution**:
The advantage a setup most often measures in the captures, next to how often it was done right (measured at or above the possible advantage). A coaching stat about execution; it never replaces the possible advantage.
_Avoid_: setup value, real advantage

**Stagger**:
A follow-up pressed with a gap the defender could act in, so it steals a new turn from a defender who keeps holding block and beats delayed presses, but loses to an early press or a jump. After a blocked oki 2HP, every 2HP > 2HP is a stagger, pressed at once or late; the more advantage, the smaller the defender's gap.
_Avoid_: frame trap (a tight follow-up that beats an early press)

**Gap 0**:
A follow-up that connects exactly on the defender's first free frame: the defender is out of blockstun but has had no frame to act before it lands. Its own class, neither a true blockstring nor a frame trap.
_Avoid_: 0-frame gap frame trap, true blockstring (for gap 0)

**True blockstring**:
A follow-up that connects while the defender is still in blockstun, so the defender can't act in between; it shows nothing about the defender. A light chained from a light still counts as a frame trap.
_Avoid_: frame trap (a follow-up that leaves the defender a gap of 1 or more), gap 0 (it lands on the first free frame), tight string

**Turn value**:
What having the turn is worth to a character, in damage: the average net damage of the character's pressure strings that start from a button blocked at even or better. Used in the EV of a choice when a string ends with one side holding the turn; a knockdown is worth the knockdown value instead.
_Avoid_: oki value (after a knockdown), pressure value
