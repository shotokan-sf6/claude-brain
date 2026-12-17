---
name: "shotokan-player-styles"
description: "How SHOTOKAN describes a player's style: player archetypes (pooled, 10+ sets on a character), set styles (one set), spectra with qualifiers, style labels and the profile line. Use to read or write a player read in a prediction, Full review or report, or to answer 'what kind of player is X'."
---

# SHOTOKAN player styles

How to read and write what a set, or a run of sets, says about a player. Names and one-line meanings are in `tools\docs\GLOSSARY.md` ("Player style"); how each piece is measured, the cut points and the override keys are in the reference file `player-styles-measures.md` (`skill-refs\shotokan-player-styles\`; tools repo mirror `skills/shotokan-player-styles/references/`). This skill doesn't repeat either. The four set-style names follow E.X. Dojo's archetype seminar; the measures and the rest of this skill are SHOTOKAN's.

## 1. The pieces and their unit
| Piece | Unit | Stored in | Computed by | Minimum |
|---|---|---|---|---|
| Set style (Aggressive, Defensive, Fundamentalist, Balanced) + up to 2 lean tags | one player, one set | `reads.archetype`, `reads.lean` | `quick_review_reads.py` with `archetype_calibrate.py` cuts; hand-written in a Full review | none (confidence carries it) |
| Spectrum (1-5, visible or internal) | one player, one set | `spectra`, `spectra_raw` | `spectra.py` at ingest | per spectrum (e.g. Offense mix 6+ openers, Defense method 10+ situations, movement 15+ s of neutral) |
| Qualifier (Cash-in, Press value) | one player, one set | `spectra_raw` | `spectra.py` | 3+ bars / 20+ presses |
| Style label | one player, one set | `style_labels` | `spectra.style_labels()` | both spectra at 1-2 or 4-5 |
| Player archetype, "A / B" | player x character, pooled | `player_archetypes` (+ `player_archetype_override`) | `player_archetype.py` at ingest | 10+ sets |
| Profile line + labels held in most sets | player x character, pooled | computed on read | `spectra.profile_line()` (site: `publish/common.py`) | 10+ sets |
| Personal baseline | the configured player, one set vs their last 7 days | `player_baseline` | `player_baseline.py` | 7-day history |

## 2. How they relate
- A set gives a set style, the spectra and the style labels. 10+ sets on one character give the player archetype and the profile line. Pooled pieces come only from sets, never from one set.
- **A set style describes the set, not the player.** Players with 4+ sets match their own usual style in only about half of them.
- **A style label goes on a profile only when it held in more than half the sets** ("Herder in 7 of 12 sets"). Labels from averaged scores agreed between halves of a player's sets in only 19-47% of players.
- The archetype and the set style are separate calls. Write both, and say when the set departs from the archetype.
- **The set-style field holds a set style only:** one of the four names, never a player archetype ("Rushdown", "Counter-puncher (pooled)") or a composite. Put the archetype in the evidence or the story.

## 3. Confidence: one scale, High / Medium / Low
- **Set style, hand-written:** High = clear signs across 2+ rounds and little against them. Medium = a mixed picture, or one game. Low = a short or one-sided set where one side of the player never showed (e.g. never had to defend).
- **Player archetype:** from the bootstrap share `player_archetypes.score`: 0.7+ High, 0.5-0.69 Medium, under 0.5 Low (`player_archetype.confidence()`; the stored evidence ends with the word). "A / B" is already the hedge, so it doesn't lower the confidence further.
- **Spectrum:** a score exists only above its evidence minimum ("Not enough evidence" otherwise). A reviewer's call replaces it and says so.
- One word, no blends: never "Medium-High" or "Medium (one set)". Old rows with those spellings stay as written.

## 4. Writing a read (one per player per set)
- **Set style** and **lean:** the four names; lean tags reuse the generated words where they fit (Drive Rush pressure / rarely Drive Rushes, presses on defense / holds block, jumps a lot for the character / stays grounded, counter-pokes and punishes, throw-heavy, anti-airs a lot, Drive Parry-heavy), so the Archetypes page can count them together.
- **Confidence:** section 3. **Evidence:** 2-4 timestamped moments (G1 R2 @77) that drove the call, plus anything against it.
- **Risk tolerance and temperament fields:** copy the spectrum labels and scores in the current words, as the generated read has them: `Low (2/5)`, `Leans to reversal timing (2/5 toward delay timing)`. When the video says the number is wrong, set the `spectra_override` (reference, "Reviewer's call") and write `Reviewer's call: Delay timing (5/5 toward delay timing; computed 3/5)`. Never the retired words (Impulsive / Mindful, Presses at once / Waits, Keeps pressing / Pauses).
- **Counter note:** what to test first against this player (section 7), made specific to the characters.

## 5. Describing a player in words
One sentence: the archetype (with sets, and the confidence when it's under High), then the set style, then the strongest 1-2 style labels, then the departure. Example: "Paladin, a Rushdown Ryu (24 sets), played this set as Defensive, a Holder and a Turn-Taker: far quieter than usual." For a player page or a report, use the profile line as `profile_line()` writes it.
- Name the players; never "they", "she" or "it".
- Internal spectra (Space, Drive spending) appear only in the set's story, never as a trait.
- Dropped spectra (Composure, Adaptability, Variety) are never named. Describe tilt or adjusting in words, from the evidence. Elastic vs Inelastic is the reviewer's judgement, not a stored score.
- Numbers go in the evidence line, not the description.

## 6. By task
- **Prediction** (`replay-review-prediction`): load this skill only when the opponent has a player archetype or 3+ earlier sets in the `history` output; with no history it adds nothing to a blind prediction. Name the likely set style and say whether the archetype predicts it.
- **Quick review:** nothing to write; `quick_review_reads.py` writes the reads and the ingest the spectra and labels. Read them with this skill when the Quick reply describes a player.
- **Full review:** write the read (section 4) in the `archetypes` dataset; load the local add-on `sf6-player-archetypes-exdojo` where it's installed for the counter families. Override an archetype only from 10+ sets of evidence, never from one set.
- **Reports** (`shotokan-report`): when hand-written text describes a player's style (player, progress, head-to-head, character formats), follow section 5; the `profile` section is generated.
- **Questions ("what kind of player is X")**: the SHOTOKAN MCP tools `get_player`, `archetypes`, `get_player_set_styles`, `spectra_trend` and `similar_players`, answered in section 5's words.

## 7. What to test first against each archetype
Pointers to SHOTOKAN's own rules and metrics, not a counter list:
- **Counter-puncher:** their timing spread (sf6-coach-shog, Structure note #5), then frame traps or shimmies at the timing they use most.
- **Observer:** don't hand over free initiative (Theory #4, step 3); take the buttons they leave.
- **Rushdown:** the Drive war (Theory #4, step 4): Drive spent on pressure cancels against Drive lost blocking. Treat their raw Drive Rush as low risk unless it keeps getting checked and they don't adjust.
- **Maniac:** Theory #1 (take as little risk as you need when favourite) and the reversal rule ("Reversals against our oki: bait them when it matters").
- **Wall** and **Throw-heavy / Grappler:** the throw and shimmy numbers (throws landed and teched, shimmy punishes, Offense mix) and whether they hold block on wake-up.
- **Space controller** and **Zoner:** Poke volume, Uncancelled 2MK and the projectile metrics; where they stand when they throw a fireball.
- **Footsies Enjoyer:** whiff-punish distances, and whether they whiff-punish only at one range.
- **Balanced:** play the set; use their strongest lean and their style labels as the guide.
Check each against the sets: what actually worked on this player beats the pointer.

## 8. Rules for the system itself
- Never build a label on an outcome metric (counter hits, damage, Press value or Cash-in on its own).
- Check MR-band effects before calling a low-MR habit a trait.
- Suggest a new behaviour spectrum to the player; never add one silently.
- Read the reference before overriding a spectrum or an archetype: the override commands and internal keys live there.
