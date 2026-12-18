# Chun-Li

Part of `sf6-character-notes` (split out 2026-12-18, T-100): the notes on Chun-Li. Read the core SKILL.md first (how to use the notes, the baselines table, the group notes); this file adds the character.

- **Safe jumps need +46 (satorha, confirmed by the player 2026-12-16),** not the usual +42: longer active jump time (`sf6-coach-shog`, "Safe jumps").
- **Buttons by use case (2026-12-04; evidence from wiki frame data, reach measured in captures and Haitani's presses):**
  - **Counter-hit checks, oki and pressure:** 5LP (4f, -3; unusually long jab, up to about 1.5, so it doubles as a poke), 2LP (4f, -2), 2LK (4f low).
  - **Pressure and frame traps:** 5MP (5f, +1 on block, very short range), 4HP (8f, -1, +5 on hit, cancelable).
  - **Poke and offense starter:** 4MP / 6MP (the same move: 7f, -3, +2 on hit, cancelable; her longest normal, up to about 2.07). A poke, but also good for getting offense going; hit-confirm it before spending on the follow-up.
  - **Range control and anti-air:** 5MK (7f, -2, cancelable) and 5HK (14f, 0 on block, big whiff punish). Both also anti-air, and **both whiff on crouching opponents** (added to `tools/frame_data/chunli.json` whiffs_crouch).
  - **Offense starter:** 2MK (7f, -6 on block, -2 on hit, cancelable); can't be hit-confirmed, so its reward is the buffered cancel.
  - **Counter-poke:** 2MP (6f, -2, +4 on hit, cancelable).
  - **Low crush:** 6HK, a hop kick (16f, -4): hops over lows for a counter hit or punish.
  - **Overhead:** 3HP (21f, -3).
  - **Side switch:** 3HK (37f, +3), a bit of a gimmick.
  - **Anti-air:** Tensho Kicks (DP-style), 2HP (11f, long active frames, forces stand), plus 5MK and 5HK above.
  - **Whiff punish for a knockdown:** 2HK (9f, -9).
  - **Neutral control:** Kikoken.
- **Against Cammy** (2026-12-04: keep, and adjust as more data comes in. 17 sets, 106 rounds a side; 13 of the sets are Haitani at about 2300 MR, so the Chun-Li side is mostly one player):
  - Chun-Li zones less and fights at poke range: Kikoken 0.58 a round against Cammy vs 1.46 against others, thrown from closer (median 2.42 vs 2.99) and landing more (34% vs 15%); poke-range presses 3.24 a round vs 2.13. A full-screen Kikoken feeds Cammy's dive kick.
  - Her poke-range winners: 5LP (about 2 a round), 6MP, and 2MK (45% landed, 6% got hit, net +766 a press).
  - Cammy's mid-range pokes lose: 5HK (net -119), 2MP (-96), 5MK (-72) and the just-outside band (-127, against +115 vs other characters). Cammy leans on 5LK (1.2 a round, about even). What works for Cammy: 5LP and 5MP up close, and 2MK as a starter (1,984 average).
  - Dive kicks: Cammy jumps about 2.7 times a round, half of them dive kicks. Chun-Li anti-airs only 17% of free jump-ins but wins many air-to-airs (12% vs 7% for other defenders), so the overall stop rate is normal (34%). Answers: 6MP, Kikoken early, 5LP, 2HP; Tensho Kicks and 5HK when pressed against a jump.
  - Chun-Li rarely jumps at Cammy; Cammy anti-airs about half of those with Cannon Spike (small sample).
  - Chun-Li gets opened up while blocking more than usual (22% of damage taken, vs 17%), and Cammy's oki throws land 88%: once Cammy's offense starts it gets through.
