# Situations: neutral, pokes, pressure and oki

How SHOTOKAN splits a round into situations, and the exact rules the analyzer uses for each. Hand-maintained with
ARCHITECTURE.md (rule 10). Defined by shog, 2026-12-13; the code is `tools\shared_core_turns.py` (strings) and
`tools\shared_core_analyze.py` (the situation on each hit). Distances are in training-room squares (capture units / 2).

## The four situations

| Situation | Starts when | Measured in |
|---|---|---|
| **Neutral** | Neither player has a turn: nobody is plus, nobody is waking up, and no string is running. | Decision presses, whiff windows, jump-ins, round openers; hits with `situation = 'neutral'` |
| **Poke, light or cancellable** | A ground normal pressed in neutral while the defender is free, that isn't part of an oki or pressure string: it hit, whiffed, got hit, or was blocked out of medium reach (a blocked button in medium reach opens pressure instead). Split three ways (shog, 2026-12-13, may be revised): a **poke** is a medium or heavy that can't be cancelled; a **light** is any light normal; a **cancellable** normal is a medium or heavy that cancels into a special, super or Drive Rush. A neutral action, not a turn. | `pokes` (column `class`: poke / light / cancellable / other), one row per press: result, distance, reward (net damage in the next 2 s) and the follow-up; `poke_*`, `neutral_light_*`, `neutral_cancellable_*` stats |
| **Pressure** | A button is blocked while the defender was free (not in blockstun, hitstun, a throw or a knockdown) **and** the attacker's longest medium **would reach** when the defender leaves blockstun. A Drive Rush or dash straight into that button starts the string. | `pressure_strings`, one row per press; `pressure_*` stats |
| **Oki** | The defender wakes up from a knockdown (`GETUP` ends: the defender's first free frame) and the attacker presses within 40 frames before to 30 frames after, with the first press active no later than 12 frames after the first free frame (T-167, 2026-12-21; a later first press isn't oki). A Drive Rush or dash into the first button is part of it. | `oki_strings`, one row per press; `oki_*` stats |

"Longest medium" is the farthest of the attacker's 5MP, 2MP, 5MK and 2MK, centre to centre, measured from the
captures (`frame_data\<char>.json` `reach`, p90 of contact distances; `whiff_reach.py`). Without data it's 1.4 squares.
Examples (2026-12-13): Cammy 0.82 squares, Ken 0.85.

```mermaid
flowchart TD
  A["A button starts"] --> W{"Defender just woke up?<br/>(GETUP ended 40f before to 30f after)"}
  W -- yes --> OKI["OKI string"]
  W -- no --> F{"Defender free?<br/>(no blockstun, hitstun,<br/>throw or knockdown)"}
  F -- no --> CONT["Part of a running string or combo"]
  F -- yes --> B{"Blocked?"}
  B -- "no: hit, whiff, got hit" --> N{"Ground normal?"}
  N -- yes --> CL{"Light?<br/>Cancellable?"}
  CL -- light --> LT["LIGHT in neutral"]
  CL -- "medium / heavy, cancels" --> CN["CANCELLABLE normal"]
  CL -- "medium / heavy, no cancel" --> SAFE{"Safe on block?<br/>(not a sweep, better than -10)"}
  SAFE -- yes --> POKE
  SAFE -- no --> OTH["OTHER<br/>(not shown)"]
  N -- "no (special, jump, throw)" --> NEU["Neutral action<br/>(fireball, jump-in, throw...)"]
  B -- yes --> R{"Longest medium reaches<br/>when the defender is free?"}
  R -- no --> N
  R -- yes --> PR["PRESSURE string"]
```

## Pokes, lights and cancellable normals

One row per press in `pokes` (`shared_core_turns.pokes`, 2026-12-13), with its `class`:
- **poke:** a medium or heavy normal that can't be cancelled and is safe on block, at least when spaced (Cammy: 5MP, 5MK, 5HK; Ken: 5HK, 5MK). Sweeps (2HK) and anything at -10 or worse on block (wiki block advantage) are **other**, not pokes (shog, 2026-12-13);
- **light:** any light normal (5LP, 2LP, 5LK, 2LK);
- **cancellable:** a medium or heavy that cancels into a special, super or Drive Rush (e.g. Cammy's 2MK, 2MP, 4MP, 5HP).

Whether a button cancels is measured, not read from the wiki: `cancel_measure.py` counts how often each character's
button was followed in a combo route by a Drive Rush cancel, a special or a super (`frame_data\<char>.json` `cancel`),
and a button is cancellable with 10+ cancels making 5%+ of its follow-ups. A cancellable button rarely cancelled in
combos can be missed, and a button can fit the rule without being used that way. So the rule can be overridden by hand
per character (`frame_data\<char>.json` `poke_class`, shog 2026-12-13): Cammy's 5MP, 5MK and 5HK are pokes and her
2HP is **other** (can't be cancelled and safe enough, but it's an oki and pressure button, not a poke). Other rows aren't shown in any section;
Ken's 5HK and 5MK are pokes. Add characters as their pokes are agreed. Each row records:
- **result:** hit, counter hit, punish counter, blocked (out of medium reach), whiff, parried, got hit, got counter hit,
  got punish counter.
- **distance:** centre to centre at the press (stored in capture units; squares = units / 2).
- **reward:** net damage in the next 2 seconds, dealt minus taken, so a hit's combo counts for the poke and so does the
  opponent's whiff punish of it.
- **follow:** after a blocked, whiffed or parried poke, what the attacker did once free (within 30 frames): another button
  (`next_move`), a special, a throw, walk forward, walk back, jump, Drive Rush, or block / nothing.
Stats, one family per class: `poke_*`, `neutral_light_*`, `neutral_cancellable_*` (hit, got hit and whiff shares, net damage per press). A whiffed light at range is often a feint
(shog's rule), so the whiff rate isn't judged on its own: read it with the reward.

```mermaid
flowchart LR
  P["Poke"] --> R1{"Result"}
  R1 -- hit / counter hit --> C["Combo or single hit<br/>reward = its damage"]
  R1 -- got hit --> L["Opponent's whiff punish<br/>or counter hit: reward < 0"]
  R1 -- blocked / whiff / parried --> FU["Follow-up within 30f:<br/>button, special, throw,<br/>walk forward / back, jump,<br/>Drive Rush, nothing"]
  FU --> RW["reward = net damage<br/>over the 2 s window"]
```

## A string, press by press

Oki and pressure strings follow the same rules (`shared_core_turns._walk`); only the start differs.

- **First row:** `first press` (oki) or `opener` (pressure). A Drive Rush or dash (Quick Dash, run) that leads into the next press
  within 60 frames is an `approach` row before it; the button after a Drive Rush gets +4 on block. Until T-167 (2026-12-21)
  the oki kind was `meaty`, though it marked the first press whatever its timing.
- **The first press's timing (oki, T-167, 2026-12-21):** `wake_active` = the press's first active frame minus the defender's
  first free frame (the first frame out of `GETUP`); first active = the press's first frame + startup - 1, so 0 or less
  is active on or before the wake-up. Startup and active frames come from the wiki (`frame_data\<char>.json` `frames`, the
  same startup as the gap: ground normals, throws 5), else from SHOTOKAN's measured move reference by move id
  (`frame_data/move_frames.json`, the newest patch whose startup isn't marked few: specials, air attacks, Drive Impact);
  checked on 60 captures, a blocked first press's block started on exactly that frame (or on the wake-up frame for a meaty)
  in 229 of 240. `meaty` = 1 when the press is active on or before the first free frame and still active on it (first
  active + active frames - 1 >= first free frame; without an active count, active on or before it): it hits during the
  wake-up. Projectiles, stances and moves neither source has stay untimed (and stay oki). Throws keep
  `wake_active` with `meaty` empty (meaty is a strike's timing); without a startup both are empty. Only a first press active
  within 12 frames after the first free frame is oki (`shared_core_turns.OKI_WINDOW`): a later one (a late dive kick, a
  button after a long walk) drops the whole string from `oki_strings`, the wake-up counts as not pressed on, and its presses
  can be a pressure string or pokes like any press in neutral.
- **One move, one press:** a move's landing or recovery part, and a special's next state under the same name (Cammy's
  dive kick switches action ID near the ground, Cannon Spike runs through 2-3 IDs), belong to the press that started it
  (fixed 2026-12-13; before that a dive kick showed as `Cannon Strike > Cannon Strike (whiff)`).
- **Frame kill** (oki, shog 2026-12-13): a button that whiffs while the defender is still down, with another press within
  60 frames, is a `frame kill` row (whiffed to time the first press). It doesn't end the string or count as a press; the next
  press is the first press.
- **Each later press** is judged against the last blocked press:
  - pressed before the defender left blockstun: `blockstring`;
  - otherwise the gap = (press frame + startup - 1) - (defender's first free frame + 3): the frames past a 4-frame button the
    defender pressed on the first free frame. Gap <= 0 is a `frame trap` (beats or trades with a 4f button; shog's rule:
    startup <= 4 + block advantage); gap > 0 is `gapped` (a 4f button wins; can be a deliberate stagger);
  - a throw is `throw`.
  - After a Drive Rush cancel the button is still judged against the blocked press before it, with +4.
- **The turn ends** (provisional, shog 2026-12-13) on:
  - a blocked press that isn't plus on block (wiki Block Adv <= 0, else the measured advantage; on an oki first press the
    measured advantage wins, since a meaty hits on later active frames), unless it's a light and fewer than three lights have been
    pressed, or the next press came before the defender left blockstun (a chain, special cancel or Drive Rush cancel keeps
    the turn whatever the button's block advantage; fixed 2026-12-13, before that these strings were cut at the minus button),
    or the next press is a frame trap (beats a 4f button pressed on the first free frame; e.g. an H dive kick that was 0 on block
    at that height; fixed 2026-12-13, about 520 strings had been cut there);
  - the third light (lights chain, so two minus lights keep the turn);
  - a press that isn't blocked (hit, got hit, throw, teched, whiff), or no press within 30 frames of the defender getting free. A landed throw is always result `throw` (before 2026-12-13 some were `hit` with hit kind `throw`): the throw's hit landed while the defender was held, and the row carries its damage. A throw the defender teched is result `teched` (held, no throw hit; since 2026-12-15: before then the hold alone made a `throw`, so about a quarter of `throw` rows were teched throws, counted as landed on the Offense tab and in Structure and conditioning).
- **`follow`** says what the attacker did right after each press: blockstring, frame trap, gapped, throw, shimmy, walk
  forward, jump, drive rush, block / nothing.
- **How a string turned out (shog, 2026-12-14).** Per attacker, `oki_*` and `pressure_*` in set_stats:
  - **landed** (`_landed`, rate `_landed_pct`): the string landed, split by which press did it: the **first press**
    (`_landed_first`: the first press on oki, the opener in pressure; approach and frame-kill presses skipped; `oki_meaty_pct`
    is the share of timed oki first presses that were meaty), a **later strike**
    (`_landed_followup`: a frame trap, a blockstring that connected or a gapped button that won), a **throw**
    (`_landed_throw`), or **after a shimmy** (`_landed_shimmy`: the string ended walking back and the attacker hit within
    45 frames after the walk-back window, before the defender hit; the last press's row gets `end_reason` `shimmy hit` and the hit's
    damage).
  - **beaten by a reversal** (`_reversal_beaten`, rate `_reversal_beaten_pct`): a press hit by an invincible reversal (DP, super,
    Drive Reversal; `hit_kind` reversal). Counted apart from **got hit** (`_got_hit`, rate `_got_hit_pct`: normal hits,
    counter hits, punish counters and throws on the attacker), because a first press beaten by an invincible reversal isn't a frame trap that lost.
  - **respecting a reversal** (oki only; Structure note #10): every opponent wake-up is listed (analyzer output `wake_ups`, not a
    table), so `oki_wakeups` and `oki_held` (no press in the oki window) give the baseline. The wake-up right after an oki string
    the reversal beat, same opponent and game, is `oki_after_reversal`, split into held, baited (first real press whiffed, or a
    blocked press then walking back or blocking), beaten again, and pressed again; `oki_after_reversal_respect_pct` = held + baited.
  - **damage:** dealt (`_damage_dealt`), taken (`_damage_taken`) and net (`_string_damage`, dealt minus taken), each per
    string; plus damage per landed string (`_damage_per_landed`), how much each landed string converted into.

```mermaid
stateDiagram-v2
  [*] --> First: wake-up (oki) or blocked opener in medium reach (pressure)
  First --> First: frame kill (whiffed before wake-up)
  First --> Next: blocked and plus, a light (fewer than 3), cancelled / chained before the defender is free, or a frame trap next
  First --> End: blocked and not plus / hit / whiff / throw / teched
  Next --> Next: blocked and plus, a light (fewer than 3), cancelled / chained before the defender is free, or a frame trap next
  Next --> End: blocked and not plus / 3rd light / hit / whiff / throw / teched / no press in 30f
  End --> [*]: back to neutral
  note right of Next
    each press: blockstring, frame trap (gap <= 0),
    gapped (gap > 0) or throw
  end note
```

### Example (CNQ12.EX vs <player>, 2026-12-13)

```mermaid
timeline
  title Ken pressure string, read row by row
  5LK : opener, blocked (Ken's 2MK would reach)
  Drive Rush : approach (cancel from the blocked 5LK)
  5MP : blockstring (pressed before <player> was free), +4 after the rush, keeps the turn
  2LK : hit, string ends
```

## The situation on each hit

Every hit in `hits` also carries a `situation`, decided from the frames before it (`shared_core_analyze.py`). This is a
label for damage tables; the strings above are the press-by-press view.

| `situation` | Rule |
|---|---|
| `defense` | The hit was a reversal (invincible move or super out of blockstun or on wake-up). |
| `oki` | The victim was in `GETUP` in the last 40 frames. |
| `pressure` | The victim was in blockstun in the last 25 frames. |
| `punish` | A counter hit on a move the victim started right after leaving blockstun, or a punish counter in neutral. |
| `neutral` | Anything else. |

The hit label's `pressure` is broader than a pressure string: any hit within 25 frames of blockstun counts, including
the follow-up to a blocked poke. Use `pressure_strings` when the question is about turns.

## Other neutral tools

- **Neutral skips:** one move that skips footsies (teleport, Dragonlash Kick, Spin Knuckle, Hooligan...;
  `shared_core_antiair.NEUTRAL_SKIP`), tracked on their own, not as jump-ins.
- **Jump-ins:** forward / neutral jumps at the defender (`jump_ins`), split by whether the defender was free to anti-air. Since 2026-12-15 each also has a context, frame-exact: out of pressure (the jumper had just left blockstun), own pressure (the defender had, or was still in it), knockdown, throw / throw tech, neutral (`jump_ins.context`; a release at most 12 frames before the jump).
- **Whiff windows:** whiffed ground normals with a recovery window of 15+ frames while the opponent was free and in
  reach (`whiff_windows`).
- **After block:** every exit from blockstun (`after_block`): the move blocked, plus or minus, and what the defender did
  (Structure note #4).
