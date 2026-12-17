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
