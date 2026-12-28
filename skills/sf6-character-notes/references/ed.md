# Ed

Part of `sf6-character-notes` (split out 2026-12-18, T-100): the notes on Ed. Read the core SKILL.md first (how to use the notes, the baselines table, the group notes); this file adds the character.

- **Safe jumps off +42** (the general rule, `sf6-coach-shog` "Safe jumps: +42 for every character", the player 2026-12-16): +42 is Ed's common knockdown (138 in sf6.db on 2026-12-16), so Ed gets the safe jump often when in range. Nothing Ed-specific about the number.
- **How Eds use it (2026-12-16, all Ed sets, by hand, not frame-checked):** after +42, notables jump in on the wake-up 28% of the time (102 knockdowns), non-notables 50% (36). LeShar jumps in 31% of 42 (empty jump 21%, no oki press logged 45%). On Ed knockdowns of +30 or more, LeShar jumps in only 9% of 190 (other notable Eds 8%, non-notables 20%), almost all of it off +42: notables mostly take ground oki and save the safe jump. Whether a given jump was frame-perfect isn't in the data yet (jump timing vs the defender's wake-up frame), so say "likely safe jump".

## Max damage with full resources (6 Drive bars, 3 super bars)

From satorha, an Ed player; damage checked hit by hit on two training mode clips against JP, approved by 2026-12-27. It ends in burnout with no super, so use it when it kills.

Punish counter j.HP, 5HK, 5MP > Drive Rush cancel > 5HK, **walk forward 2f**, 5HK > Drive Rush cancel > 5HK, 5HP (or 5HK, same damage) > Drive Rush cancel > 5HK, 2HK~HP > Kill Rush > 6P (KK > 6P), Psycho Blitz (H) (214HP) > SA3 Psycho Chamber (236236P).

| Version | Kill Rush follow-up | Frame perfect checks |
|---|---|---|
| Corner only | KRL: Kill Switch Chaser, 6P on frame 13 or later | the 2f walk |
| Midscreen | KRE: Kill Switch Break, 6P on frame 12 exactly | the 2f walk and the frame 12 KRE |

- **Damage, both versions:** 4,256 up to Psycho Blitz (H), 6,506 with Critical Art (both seen in the clips), 6,256 with normal SA3 (calculated).
- **Why the follow-up changes:** KRL knocks the opponent too far for Psycho Blitz (H) unless the wall stops them. On a grounded 2HK~HP the frame 12 KRE landed Psycho Blitz (H) 17 of 17 times in replays, the frame 11 one 0 of 4. On an opponent already in the air (after a Drive Impact crumple) frame 11 worked too, 4 of 4.
- **Why the walk is exactly 2f:** Drive Rush 5HK is +12 on hit and the next 5HK hits on frame 10, so a 3f walk is one frame too late (from frame data, no replay of it). A 0-1f walk earns no Drive, so the second Drive Rush cancel burns Ed out and there is no third. 2f earns 20 Drive (0.002 of a bar), enough to start the third (one replay each: 1f earned none, 2f earned 20).
- **In a review (suggested):** a third Drive Rush cancel that never came out points to a walk that was too short; a dropped second 5HK points to one that was too long. The stored routes tell KRE (Kill Switch Break) from KRL (Kill Switch Chaser) and give the frame of the 6P (`kill_rush_frame`).

## Dream Combos (Ed combos off SA2)

Explained by satorha, an Ed player, who gave permission to use it; checked in captures and approved by 2026-12-27. Three routes that carry about wall to wall, all from Psycho Blitz (OD) (214PP) into Psycho Cannon (SA2, 214214LP), juggling off the ball SA2 leaves on screen. Frames count from when Ed can act; steps without a number are pressed at once.

- **Dream** (popularized by Momochi; learn this first): 214PP xx 214214LP on the first cancel frame, wait 7-8f, Psycho Blitz (H) (214HP), wait 6-9f until the opponent is low, Psycho Uppercut (H) (623HP), Kill Rush > late 6P (KK > 6P, 13f or later), 66, 623HP, KK, 623HP.
- **Double DP** (slightly more damage): same start, 214HP after 7-8f, 623HP usually after 6-7f, walk forward about 5f, 623HP, KK > late 6P, 66, 623HP.
- **Shin Dream** (hardest, most damage, ends +42 at the wall): 214PP xx 214214LP on cancel frame 2 or 3, don't move, 214HP after 6-7f (frame 2) or 5-6f (frame 3), 623HP, walk forward 5f, 623HP, 66, 6HP, 623HP, 66 66, 623HP.
- **Damage**, one example each off the same starter: 3,490 / 3,550 / 3,715.
- **Reading a drop by the ball bounces:** in a Shin, two bounces after 214HP = SA2 cancelled on frame 1; no bounce, stuck on the ball = 214HP too early; two bounces in a row (about 11f apart) after the second 623HP = pressed or walked too little (under 0.08 squares 3 of 11 double bounced; 0.10 or more, 0 of 27). Two touches 33-38f apart near the end are normal.
- **How often the Shin fails:** about 27% (13 of 49 attempts; five of those are likely attempts, read from the inputs). With 214HP inside the window 36 of 39 got through the 6HP; 1f outside it, 0 of 5.
- **Big bodies** (Marisa, Blanka, Alex, Sagat, Arjun, E. Honda): the Shin also works off the first cancel frame and is easier than on standard bodies: 214HP after 7-8f like a normal Dream, moving before it is fine, and the walk before the second 623HP is slightly longer than usual (about 6f instead of 5f, from satorha's experience and clip). The rest is the same. Landed in replays against Blanka, Arjun, E. Honda and Marisa, and against Sagat in satorha's training mode clip (5,100 off 5HP, +42 on the frame meter); Alex is on satorha's word. **Zangief** has their own rules, not covered: don't recommend these routes against them.
- **Shin Dream started too far from the starting corner:** the ball leaves the screen before the combo ends. Fix from satorha (the player approved 2026-12-27), chosen on reaction when the ball will be gone during the second dash: 6HP, 623HP, 66, Psycho Blitz (L) (214LP). It keeps +42 and the corner safe jump. Checked in satorha's training mode clip vs JP: 4,980 off 5HP, +42 on the frame meter, with JP about 3 squares from the starting corner when SA2 started (judged by eye). Not seen in a replay yet. The drop itself was seen once, at 3.8 squares; the furthest finished full Shin started at 2.45, so the limit is likely between about 2.5 and 3 squares. (An earlier second fix, 214LP right after the 6HP, was dropped by satorha the same day.)
- **Midscreen desync** (from satorha, the player approved 2026-12-27; opponent about at the middle of the stage): 214PP xx 214214LP on the first cancel frame, 214HP after 7f, 623HP after 5-6f, whiff 2LP at once, 6HP, 6HP, KK > late 6P (Kill Switch Chaser), 623HP. Aim for 6f before the 623HP: under 5f or over 6f usually double bounces on the first 6HP (satorha's experience; both examples we have used 5f). Checked in satorha's training mode clip vs JP: 4,890 off 5HP, +40 on the frame meter. A later 623HP (9f) worked once in a replay with a 6f walk forward in place of the 2LP.
- **Dream with an SA1 ender** (from satorha, the player approved 2026-12-27; an impractical round ender, for fun): 214PP xx 214214LP on the first cancel frame, 214HP after 7f, 623HP after 8f, KK > 6P very late (18f after KK), 66, 623HP, 66, Psycho Uppercut (M) (623MP) xx SA1. The late 623HP and first Kill Rush punch keep the opponent as low as possible, so the 623MP hits late enough in the juggle for SA1. Checked in satorha's training mode clip vs JP: 5,420 off 5HP (4,820 before SA1), 3 bars, opponent about 25-33% of the stage from the starting corner. Don't suggest it as a standard route or judge its oki.
- **In a review (suggested):** suggest the Dream to an Ed who isn't using it, and the Shin only to one who already lands the Dream. `combo_routes` names each Psycho Uppercut and tells Kill Switch Break from Chaser; `kill_rush_frame` is the frame of the 6P and `kill_rush_height` the opponent's height before the rush (0 = grounded).
