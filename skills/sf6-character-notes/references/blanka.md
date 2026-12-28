# Blanka

Part of `sf6-character-notes` (split out 2026-12-18, T-100): the notes on Blanka. Read the core SKILL.md first (how to use the notes, the baselines table, the group notes); this file adds the character.

- **Blanka-chan doll oki (2026-12-12; tracked from 2026-12-12):** much of Blanka's oki is the doll (Blanka-chan Bomb), placed on a knockdown, and it never shows up as an oki press. sf6.db `doll_setups` (shared_core_doll.py, 373 dolls in 188 sets): 70% of dolls go out on a knockdown. Doll oki netted about +400 to +900 damage per setup across groups (opponent hit first in 44-50%, Blanka hit first in 33-39%), against about -100 to -70 per oki button press for the same players. The 1800+ and notable Blankas put a doll out on about 1 knockdown in 14. Judge Blanka oki as presses plus dolls. The specific doll setups and mixups haven't been taught to SHOTOKAN yet (the player to add); until then, count them and their outcomes, don't judge them.
- (suggested) Light and medium Blanka Balls are unsafe on block; heavy and OD usually end out of reach (see Blanka Ball below). Back jumps are higher than most. (Until 2026-12-09 the analyzer labelled the roll's backward bounce "Backstep Rolling"; it was Vertical Rolling. Fixed and all Blanka sets re-ingested.)

Button and special notes from Merlin (Blanka player, 2026-12-09), fact-checked against sf6.db: 188 Blanka games, only 8 from a notable player (big mo dilly), so the check uses all Blanka players; block advantage from `tools\frame_data\blanka.json` (wiki). **Data:** marks what the captures say; "not measurable" means the analyzer can't split it.

**Neutral and pokes**
- **2MP:** reaches further than 2MK, but the longest hitbox only comes out on frame 11, so treat it as an 11-frame neutral button. Hit-confirmable, especially when Drive Rush cancelling. Follow-ups: 5HK on hit, 4MK or 5LK on block. Data: second most common starter (139 hits, 70 counter hits, 25 punish counters); -5 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches, and it's their main neutral button: 1.35 presses a round (+189 a press; Merlin 0.50, -99). 2MP > DRC > 5HK > 4HP > Coward Crouch > Vertical Rolling (M) 26 times.
- **5MP:** good poke, hit-confirms into super, a good round ender. Data: -4 on block; 60 hits, mostly counter hits.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** used as a plain poke (0.68 a round, +21); 55 of 57 hits left as one hit, only 2 into a super. The super confirm is rare at their level.
- **2HP:** long-range poke, oki on counter hit. -5 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches; their second button (1.01 a round, about even at -34; Merlin 0.14).
- **6HP:** long-range poke, use at tip range; cancel into coward crouch > lift > hop for oki. -15 on block, so only at tip range.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** not checkable: no Blanka press in sf6.db is labelled 6HP (likely named something else by the analyzer).
- **5MK:** spacing traps and plus-on-block pressure (often after OD Electric Thunder). Option select into coward crouch > lift on counter hit for meterless reward. -2 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** rarely raw (0.10 a round); mostly the link after 4MK and 6MK (4MK > 5MK > Electric Thunder 11 times).

**Counter-hit and punish-counter starters**
- **4MK:** counter hits, punish counters, and Drive Rush hit-confirm into 5HP. Good range against standing opponents, but risky. Drive Rush 4MK on block frame-traps into 4MK. Data: +2 on block (+6 after Drive Rush, which fits the frame trap); 131 hits, 91 counter hits.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: +291 a press, got them hit only 7% (Merlin 29%); their main anti-air. Their 4MK routes continue with 4HP, not 5HP (see the open question below).
- **6MK:** the usual punish-counter starter for spaced punishes like shimmies (it moves forward, which steadies the spacing). Punish counter links into 5HP; counter hit links into 5MK, which cancels into OD Backstep Rolling. Data: 52 hits, 14 punish counters; whiff punished 10 times, so it isn't free in neutral.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: +530 a press, into 4HP > Coward Crouch > Vertical Rolling (Merlin +43, usually left as one hit).
- **5HK:** situational anti-air. It doesn't combo well without a punish counter and loses to many jump-ins. Punish counters only work well up close; spaced counter hit 5HK > SA1, punish counter 5HK > SA3 or OD Electric Thunder. Data: 137 hits, 54 of them punish counters, which supports the reward claim; -4 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: +686 a press, often against jumps; routes through 4HP > Coward Crouch (Merlin the same rate, +685).
- **5HP:** rarely a raw starter; used in setups, usually cancelled into SA2 or OD Electric Thunder. Drive Impact combo starter.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: raw 0.09 a round; Drive Impact > 4HP > Coward Crouch > Vertical Rolling is their Drive Impact route.

**Anti-airs**
- **4MK is the default anti-air.** Cancel into hop for pressure.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: 4MK is their main anti-air (32), then 5HK (15) and OD Vertical Rolling (10). The Blanka average leans on 5HK and Vertical Rolling instead. 5HK by opponent character not split yet.
- **5HK anti-air** for Dhalsim, Dee Jay, Cammy, Jamie and Kimberly; **air-to-air** against Akuma, C. Viper and M. Bison.
- Data (recounted 2026-12-09 after the roll relabel): Blanka players' anti-airs in sf6.db were Vertical Rolling 32 (21 plus 11 OD), 5HK 25, Blanka Ball 20, 4MK 15. So players use 5HK more than 4MK, and Vertical Rolling most of all. Merlin's warning that 5HK loses to many jump-ins means a review should check 5HK anti-airs that traded or lost, and suggest 4MK when they do.

**Other normals**
- **3HP:** juggle ender, and a fireball punish (slides under fireballs if timed right). Data: -18 on block and punished 37 times (count of 2026-12-09), so on block or whiff it's a big punish.
  - **Neutral skip (2026-12-09):** 3HP can work as a bit of a neutral skip (it slides in under things). It's risky, since -18 on block makes a blocked or whiffed one a big punish, but it pays off on a read. In a review, judge a neutral 3HP as a read (what had the opponent been doing at that range: pressing, throwing fireballs, walking?), not as a poke, and count the blocked ones against the hits. Data: Blanka players pressed 3HP in neutral 135 times (104 from far): 67 hit, 32 blocked, 24 got them hit, net +304 a press. So the read pays more often than not, mostly from far. **Watch (2026-12-09): it may work better at lower levels.** Recount by MR band as higher-ranked Blanka games come in. First split (2026-12-09): below Master / no MR 98 presses, net +329; 1500-1799 12, net -206; 1800+ 21 (mostly JoKeRJoKeZ PC and big mo dilly), net +442. Too few at 1500+ to say yet. **Recount 2026-12-09 with notable JP Blankas (Shigematsu, ACQUA): it doesn't look like a low-level trick.** 1800+ now 90 presses, net +603 a press (63 hit, 12 blocked, 12 got them hit); Shigematsu and ACQUA alone 67 presses, 51 hit, 7 blocked, 7 got them hit, net +717. Below Master 106 presses, net +355; 1500-1799 still only 14 (net -105). The top players press it about as often and land more of it, so the gap is in where they use it (check ranges and what the opponent was doing before calling it a read).
- **6MP:** overhead, mostly from Drive Rush or in doll (Blanka-chan Bomb) mixups. -3 on block.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** almost never (0.01 a round).

**Blanka Ball ([4]6P)**
- **Heavy:** goes full screen and does good Drive damage on block. Punish counter combos into Drive Rush slide, with big corner carry. A pressure tool from range, but reactable and punishable by anti-airs, disjointed normals, perfect parry and jumps. Against an opponent looking for the parry, light ball > throw is a gimmick mixup. Drive Impact only beats it with precise timing; a badly timed Drive Impact can get punish countered.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** they hardly use Blanka Ball in neutral (all strengths 0.21 a round, -110 a press; Merlin 1.44). At about 2,000 MR it gets blocked or Drive Parried too often to be a pressure tool.
  - **On block it's rarely punished (corrected 2026-12-28):** the wiki lists -15, but a blocked heavy ball usually ends about 1.6 squares away, out of reach of most normals. All players in sf6.db: 2 of 839 blocked heavy balls punished. Cammy players blocked it from there 168 times and never punished it with a normal; SA3 reached twice. So don't call an unpunished heavy ball a missed punish: walk forward and take the space, or use a super that reaches when it kills.
- **Medium:** combo filler, good for cancelling into SA3. Without the super it leaves bad oki. Very unsafe on block (-23): 20 of 65 blocked were punished.
- **Light:** mostly for stopping short and throwing. Very unsafe on block (-23): 7 of 17 blocked were punished.
- **OD:** fast, good Drive damage, reactable only at long range. Good for some whiff punishes, and for punishing unsafe power-ups (Jamie's drink, Ryu's Denjin charge). The only ball that leads into proper combos; juggle follow-ups: SA3, SA1, Vertical Rolling, OD Backstep Rolling, or j.MP > heavy air ball. It can also be cancelled on contact (block or hit), commonly into SA2, then forward hop, Vertical Rolling or the 3SA2 follow-up.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** 0.11 a round; their main follow-up is OD Blanka Ball > OD Vertical Rolling (10 of 16 combos). No SA2 cancel in 1,897 of their combos.
  - **On block it's almost never punished (corrected 2026-12-28):** the wiki lists -7, and 1 of 207 blocked OD balls was punished. The earlier note here (46 of 61 punished) was a label mistake: those were blocked **OD Vertical Rollings** ([2]8KK), the Blanka special to punish: 181 of 200 blocked were. Vertical Rolling (L): 16 of 31.
- The analyzer names the strength of each ball (2026-12-09) and tells balls from rolls by move id (2026-12-27). Reviews and counts from before then can have an OD Vertical Rolling listed as OD Blanka Ball.

**Electric Thunder (214P)**
- **Held version:** doesn't work after a blocked normal, so it isn't a pressure tool: oki, or some combos only (wiki +2 on block).
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: raw Electric Thunder 0.02 a round; a combo ender in 229 of their routes.
- **OD Electric Thunder:** good for pressure (wiki +4 on block).

**Backstep Rolling / Rainbow Ball (63214K)**
- Mostly a combo tool and a tricky neutral tool. It makes air approaches that are hard to anti-air and can cross up. Mix light, medium and heavy at different distances to make them hard to answer, or to bait anti-airs and punish. OD is a launcher.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: Aerial Rolling Attack (labelled Rainbow Rolling before 2026-12-25) 0.15 a round, hits 52%, +542 a press (Merlin +170).
- **Not for pressure** (too slow). Any use inside a blockstring was likely a misinput. Data: of 75 Backstep Rolling presses (labelled BST_ROLLING before 2026-12-09), 8 were in the Blanka player's own pressure. The analyzer labels the air version "Aerial Rolling Attack" ("Rainbow Rolling (63214K)" before 2026-12-25) (146 presses). Hits and anti-airs once labelled "Backstep Rolling" were Vertical Rolling (fixed 2026-12-09).
- Wiki block advantage is +1 to +6 by strength (+6 OD).

**Coward crouch (2PP)**
- The analyzer label `2MPK_START` is likely the coward crouch input (Merlin). It's a stance with several follow-ups that low-profiles moves like Marisa's Gladius or Ryu's fireballs, and a core part of Blanka's heavy combos with its lift follow-up. Data: 10 uses, 9 with no outcome logged, as expected for a stance.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: Coward Crouch is in 193 of their combo routes.

**Light confirms**
- Hit-confirm with lights into Electric Thunder: 5LK, 5LK; 5LK, 2LP; 2LP, 2LP, then Electric Thunder.
  - **Notables (Shigematsu, ACQUA, 2026-12-09):** matches: 5LK > Electric Thunder 23, 2LK > 2LP > Vertical Rolling (M) 16.
- Light combos can also end in medium ball or light Vertical Rolling if the player confirms standing vs crouching, which allows longer light strings. Example: 2LK, 2LP, 2LP xx [2]8LK.
- Data: matches what Blanka players do. 5LK > Electric Thunder (48), 2LP > Electric Thunder (18), 5LK > 2LP > Electric Thunder (12), and 2LK > 2LP > Vertical Rolling (M) (9; labelled Backstep Rolling before the 2026-12-09 fix).

**Open question for Merlin (2026-12-09):** the notes say punish counter 6MK links into 5HP and Drive Rush 4MK confirms into 5HP, but every Blanka route in sf6.db shows 4HP there (4MK > 4HP, 6MK > 4HP, Drive Impact > 4HP > Coward Crouch), never 5HP. Either the analyzer labels that button 4HP, or the players use a different route. Likely answer (2026-12-09): it's 5HP input while holding back to keep the charge; the wiki lists no 4HP for Blanka, so the capture's "4HP" is likely 5HP with back held. The player to confirm with Merlin; if confirmed, add a Blanka alias so the analyzer names it 5HP (charge held).

**Review checks for Blanka players**
- Blocked balls: light and medium are punishable. Heavy and OD usually end out of reach, so don't count them as missed punishes.
- Blocked OD Vertical Rolling: always a punish. Check that the opponent took it.
- Anti-airs: 4MK by default; 5HK only against the listed characters.
- Rolling inside blockstrings: likely a misinput, not a decision.
- 3HP on block or whiff: a punish window for the opponent.
