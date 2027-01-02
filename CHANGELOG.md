# Changelog

Notable changes to the SHOTOKAN Claude plugin, newest first. Every push adds its changes here.

## 0.5.66 (2027-01-02, Fireballs that hit a jumper, and jumps at your own fireball)
- Bundled tools: a jumper hit by the player's own fireball is no longer an anti-air; the time left after an own fireball, one fireball and a fireball trap apart; the measured block advantage of fireballs. (T-329)
- `quick-review-report`: the list of jump-in results has `fireball`. (T-329)

## 0.5.65 (2027-01-01, Coaching rule: notice, don't judge)
- `sf6-coach-shog`: "Notice, don't judge", from W. Timothy Gallwey's *The Inner Game of Tennis*. When a player is tilted or upset with themselves, bring their attention back to the current game and stay positive; describe instead of grading, one thing to notice per session, mechanics in training mode. With when it fits and when it doesn't.

## 0.5.64 (2027-01-01, Second prediction for comparison, and buffer the DP after a throw)
- Ranked sets store a second prediction beside the MR one, for a later comparison only (T-331).
- Coaching rule: buffer the DP motion after every throw attempt and press the button on a jump, with the numbers behind it.

## 0.5.63 (2027-01-01, Review lists read labelled comments; DP during recovery)
- Bundled tools: automatic reviews read a list's player names when a label follows them, and say when they can't. (T-330)
- `sf6-coach-shog`: start the DP while your own button is still recovering, with how often each MR band does it. (T-330)

## 0.5.62 (2027-01-01, Late anti-airs, throws at a jump and time left)
- Bundled tools: late anti-airs and throws at a jump as their own answers, the frames left after the player's own button, and how long a DP takes to input. (T-326)
- `sf6-coach-shog`: a late DP and a throw or tech beaten by a jump are their own cases; was there time for a DP (8 frames to input it, most players take about 10); jumps with no time left would take inhuman reaction time. (T-326)

## 0.5.61 (2027-01-01, What the defender did about a jump)
- Bundled tools: what the defender did about a jump (misinput, another button, not ready ...), a whiffed normal just before it, and the metrics and `cli.py jumps backfill` / `jumps answers` behind them. (T-321)
- `sf6-coach-shog`: where the stored anti-air split is and how the MR bands compare; what to do about a jump during your own button, by frames left (under 7 / 7-14 / 15 or more); judging yourself by B and C game nights; practising the situation, not only the move. (T-321)
- Bundled tools: `cli.py jumps answers --player` compares a player with the others, not with a group they are in. (T-327)

## 0.5.60 (2026-12-31, expectations for improvement)
- Coaching rules: set realistic expectations with every fix, plan or progress answer. Most concepts need a week or more of practice, a shift in focus can show right away, and progress often isn't linear. Name the step the player is on: identify, study, practise, or use it in sets with stakes.

## 0.5.59 (2026-12-31, anti-air wording)
- Coaching rules: the anti-air rule now separates "went for it and it went wrong" (a misinput, or the move lost) from "free to anti-air, but wasn't ready". For the second, name the situations where those jumps come, so the player knows when to look for them. Never tell a player they didn't try.

## 0.5.58 (2026-12-31, OD names and Drive cost, second part)
- Bundled tools synced with T-315: (OD) on E. Honda's Sumo Step follow-ups and Zangief's Siberian Express.
- Bundled tools synced with T-315 and T-316: every Drive bar counts for one combo.
- Coaching rules: split a low anti-air rate into how often the player tried something and how often it worked before giving advice. Trying more is most of the gap between 1400-1599 and 1800+ MR. The Drive efficiency skill says which combo each bar counts for (T-315).
- Bundled tools synced with T-319: seven more ordinary words allowed in the site's manual.

## 0.5.57 (2026-12-31, Hit confirms on the site, and three optimization skills)
- Bundled tools: the hit confirm metrics are public. (T-313)
- `sf6-coach-shog`: a "press window" term for links, the link's own frames plus 4 of input buffer. (T-313)
- Two new skills, `coach-shog-optimization-combo-efficiency` and `coach-shog-optimization-confirm-efficiency`, with their scripts: would better combos or more hit confirms help a player more? (T-317)
- The combo and confirm efficiency skills also suggest swaps for a player's most common combos and compare confirms with each MR band. (T-318)
- New skill `coach-shog-optimization-neutralskip-defense`: what stopping jump-ins, raw Drive Rush and neutral skips is worth. (T-318)

## 0.5.56 (2026-12-31, Combo cost, OD names and hit confirms)
- Bundled tools synced with T-310: the super and Drive cost of the move that starts a combo.
- Bundled tools synced with T-311: (OD) on hits and knockdowns from the later parts of an OD special. (T-310)
- Bundled tools synced with T-313: hit confirm windows per button and the hit confirm numbers.

## 0.5.55 (2026-12-31, Coaching: which link after Cammy 5MP)
- Cammy notes: which link to use after 5MP, by the kind of hit. On a clean hit that isn't meaty, 5MP, 5LK or 5LP; on a counter hit or a meaty, 2MP, 5HP or 2MK.
- Hit confirm theory: check the choice of link before blaming the timing of a dropped one, with Cammy 5MP > 2MP as the example.
- Removed a duplicated line about meaty links from the Cammy notes.

## 0.5.54 (2026-12-31, Coaching: Drive Rush cancel confirms recounted without punishes)
- Hit confirm and Drive Rush cancel theories recounted on games from 4 December 2026, the first with every punish counter marked. Older games had let some punishes count as confirms. On hit the cancel is worth about +545 after counting Drive, on block about -191.
- Confirming beats always rushing at the calibrated bar value (2MP +177, 2MK +140, 5HP +104 a contact), but only breaks even if a Drive bar is worth as little as 262 damage. The earlier text said it won at either value.
- Added how to judge a confirm into a link, with Cammy 5MP as the example: links landed on hit against buttons pressed on block.

## 0.5.53 (2026-12-31, Coaching: hit confirming, Drive Rush cancel confirms, corner burnout)
- Two new theories in the coaching skill. Hit confirming: a cancel has to be in by the button's last active frame, a link waits for recovery, and the hit confirm window and the hit observation window are kept apart. A confirm window under 15f counts as not reliable to confirm; light strings are judged as a string.
- Confirmed against pressure Drive Rush cancels: what the cancel is worth on hit and on block, by the player's own Drive, and which buttons to confirm (2MP, 5HP) or buffer (2MK).
- New rule for burnout in the corner: Mai, Dee Jay, Elena and Zangief have no level 1 that answers a Drive Impact, so they need 2 super bars to be as safe as other characters with 1. In the data a Drive Impact stunned them 83% of the time at one bar, against 67% for characters whose level 1 works.

## 0.5.52 (2026-12-31, Oki: a shown habit is a nudge, not a full switch)
- Coaching rule for oki follow-ups changed: when the defender gives the same wake-up response 2 of the last 3 times, add the option that beats it to the mix instead of switching to it. Something else still happens about 75-90% of the time, and players repeat their last choice no more than a shuffle would. The counter becomes the main option only when the count over the whole set backs it up, or when the payoff is big.

## 0.5.51 (2026-12-31, Landed command grabs: real strength and Drive cost (T-309))
- Bundled tools synced with T-309: the strength of landed command grabs, and the Drive they cost.

## 0.5.50 (2026-12-30, MR band coaching: full recount)
- MR band coaching skill recounted on 30 December (1,282 / 988 / 696 / 632 players at 1600 or below, 1601-1799, 1800+ and notables; 947 and 3,006 decided sets in the two winner splits). The priorities and their order stay the same.
- Whiff punishes now read 24 / 29 / 30 / 31% by band. Every character has a hitbox file since 30 December, so more whiffs count as missed chances: don't compare with earlier rates. Between two players at 1600 or below, the rate no longer separates the winner (51% of 567 sets).
- Anti-airs read 32 / 38 / 40 / 44% by band, and a steady rate goes with winning below 1800 too when those bands are taken together.
- A few figures were not recounted and keep their earlier date in the text, such as Drive Impact by situation.

## 0.5.49 (2026-12-30, Block and hit advantage without cancelled presses (T-307))
- Bundled tools synced with T-307.

## 0.5.48 (2026-12-30, Button names by move id, hitboxes for every character, style ratings of renamed players)
- Bundled tools synced with T-305 and T-306.
- Character notes: Blanka's 5HP and 6HP and Ryu's 6HK named right (T-305, T-306).
- Bundled tools synced with T-308.

## 0.5.47 (2026-12-29, Move names (Ken's OD Tatsumaki, Quick Dash Dragonlash), missing denjin_charge.py, faster rescores and re-ingests)
- Bundled tools synced with T-294.
- Added the missing `denjin_charge.py` (Ryu's Denjin Charge). Without it the analyzer, the combo libraries and the lethal check stopped with "No module named 'denjin_charge'" in the copies from 2026-12-26 on (T-294, T-302).
- Bundled tools synced with T-303: faster re-ingests and `punish rescore` (migration 0040 runs by itself at the next write to sf6.db, about a minute, +0.7 GB on a 5 GB database), and `code finish` keeps its lock.
- Bundled tools synced with T-302 (T-303).

## 0.5.46 (2026-12-29, Hitbox libraries for eight more characters; target-combo reach fix (T-297, T-298))
- Bundled tools synced with T-297 and T-298.

## 0.5.45 (2026-12-29, Perfect parried jump-ins are their own result (T-292))
- Bundled tools synced with T-292.

## 0.5.44 (2026-12-29, Hitbox libraries for Ken, Sagat, Akuma and M. Bison (T-295, T-296))
- Bundled tools synced with T-295.
- Bundled tools synced with T-296.

## 0.5.43 (2026-12-29, Wake-up reversals and OD labels corrected)
- Bundled tools synced with T-289.
- Bundled tools synced with T-290.
- Coaching rules: anti-air advice now compares the situation that led to the jump (neutral, after blocking, after attacking, or a repeat jump). (T-290)
- Juri notes: how the 236K follow-ups are entered, and that a link resets the chain (from Cheez, not checked against captures yet). (T-290)

## 0.5.42 (2026-12-29, Round win chance refitted; Juri notes from Cheez)
- Bundled tools synced: round win chance weights v3, where burnout costs more than before (T-12).
- `sf6-drive-efficiency`: the corner is worth about 7% of max health, about 710 damage (T-12).
- `sf6-character-notes`, Juri: Fuha stocks, how the 236K specials chain, and Feng Shui Engine routes, credit Cheez. Not checked against captures yet. In these notes `,` is a link and `>` a cancel. (T-12)

## 0.5.41 (2026-12-28, T-286: OD wake-up reversals paid with the last Drive count as ODs; practice group rule)
- Bundled tools synced with T-286.
- `sf6-coach-shog`: Structure note #12 (likely), what a practice group never shows its players: list what ranked opponents do often and the group rarely does, and drill the answers before a session. (T-286)

## 0.5.40 (2026-12-28, Lethal check: scale borrowed super damage to the route's length)
- Bundled tools synced with T-285.

## 0.5.39 (2026-12-28, Findings recount: count every wording of a right prediction)
- Bundled tools synced with T-284.

## 0.5.38 (2026-12-28, Manual: ordinary words that are also player names)
- Bundled tools synced with T-282.

## 0.5.37 (2026-12-28, Blanka notes: which blocked specials to punish)
- Blanka notes in `sf6-character-notes` corrected: blocked heavy and OD Blanka Balls are rarely punished (3 of 1,046), and the move once listed as the most punished ball is OD Vertical Rolling (181 of 200 blocked).

## 0.5.36 (2026-12-27, Blanka's rolls by move id, and more drill options)
- Bundled tools: Blanka's rolls and their landings carry the right name, one use each (back to back too), and blocked rolls have block punish windows (T-274); `focus --json` works for the table and `--peers` (T-276).
- Bundled tools: `cli.py drill neutral` gets `--dr-button`, the extra `normal` with `--normal`, move-attack-move recordings with balanced walks and the answers in the description (T-278, T-189).

## 0.5.35 (2026-12-27, The pause after a round when the game draws faster (T-227))
- T-227: capture_replay.lua v4.4: the pause after a round is paced by time above 60 drawn frames a second; version bump.

## 0.5.34 (2026-12-27, Faster recording without OBS (T-227))
- T-227: capture_replay.lua v4.3 and the bundled batch scripts: fast until a finishing super starts, in the last K.O. and on the way to the result menu; `--without NAME` leaves a part out; version bump.

## 0.5.33 (2026-12-27, Whiff lengths, knockdown advantage, repeated moves in combos)
- Bundled tools: the press count fix and `turns backfill` (T-263).
- Bundled tools: whiff lengths in the whiff windows, the 2MK count and the frame data (T-264).
- Bundled tools: repeated moves in combo routes, Ed's two Kill Switches (T-265, T-267).
- Bundled tools: knockdown advantage is the same whatever the attacker does next, `hits backfill`, and knockdown advantage per move and route without the uses that were cancelled into another move (T-266).

## 0.5.32 (2026-12-27, Metric descriptions without a personal name)
- T-268: bundled tools: metric descriptions without a personal name.

## 0.5.31 (2026-12-27, Full re-read: throw techs on wake-up, knockdown advantage without freezes, measured startups)
- Bundled tools: Active on wake-up / Active under pressure and gap lengths after a block (T-250), internal metrics.
- T-251: bundled tools: measured startups without stray contacts, and Capcom's rows matched by the move's name.
- Bundled tools: T-254 wake-up throw techs, T-248 knockdown advantage without screen freezes, T-255 wake-up reversals apart from whiff punishes, "Reversal-happy", punished throws apart from whiff punishes.

## 0.5.30 (2026-12-26, Automatic import from a second PC, faster reviews, Ryu's Denjin Charge)
- T-242: bundled tools: Ryu's Denjin moves have their own names, frame data and routes, and the lethal check knows whether Ryu had the charge.
- T-244: bundled tools: import from a second PC over the network, and reviews of approved lists.
- T-244: batch-record-replays: how captures from a second PC arrive.
- Bundled tools: the faster `queue run` and `queue finish` (T-245).
- Bundled tools: `queue run --workers` (T-245).

## 0.5.29 (2026-12-26, Lethal check: okizeme helps links, not cancels; two coaching rules)
- T-239: skills: `sf6-coach-shog` gets two rules (meaty buttons pay through links, not cancels; when to spend super that doesn't kill); `sf6-character-notes` gets `meaty-links.md`.
- T-239: bundled tools: the lethal check and combo sheets don't give cancels extra frames on an okizeme hit; super left unspent counts only routes without a super.

## 0.5.28 (2026-12-25, Lethal check: combos only on the hits they work from)
- T-238: bundled tools: the lethal check and combo sheets only offer an opening link on the hit it works from (clean hit, counter hit, punish counter).

## 0.5.27 (2026-12-25, Every move by its own name, landed throws counted once, a stopped re-analysis counts as a failure)
- T-219: bundled tools updated (move names by the game's move ids for all characters; Jamie's drink marks; Mexican Typhoon and DDT out of the throw and Drive Reversal counts); version bump.
- T-221: bundled tools updated (Yasmine's rekka stages on patch 20261217); version bump.
- T-223: bundled tools updated (a stopped re-analysis counts as a failure; the publish hold); version bump.
- T-224: bundled tools updated (landed throws with a long animation counted, none counted twice); version bump.

## 0.5.26 (2026-12-24, Replays from the main menu with an optional add-on, check of hand-made copies)
- T-207: `batch_record.py --start search|menu`. The search stays the default; `menu` needs an optional local add-on that isn't part of the plugin, and says so when it isn't there. `hands_off.py` switches an add-on's scripts together with ours.
- `buckler_replays.py` brought up to date (the POST route for phase MR, T-190). (T-207)

## 0.5.25 (2026-12-24, README thanks)
- README: one more thank-you, for technical support and resources.

## 0.5.24 (2026-12-24, README thanks)
- README: thanks to Satorha, Schmiddy, DoYouWannaTaste, Cheez and Exous for their feedback and help testing SHOTOKAN.

## 0.5.23 (2026-12-24, Hands-off batches, faster round endings, Ed's Flicker, players who changed name, lengths end with the round)
- T-192: bundled tools updated (special strengths from the move id map's strength families, not only from the capture's own OD); version bump.
- T-192 (second part): bundled tools updated (one strength gate for Classic and Modern, no strength on one-version specials and button-picked follow-ups); version bump.
- T-192 (third part): bundled tools updated (measured frame values follow the analyzer's labels; no frame values for moves without a hitbox); version bump.
- T-192 (fourth part): bundled tools updated (a press's own move id answers when its label can't); version bump.
- T-195: bundled tools updated (lengths such as a burnout's end with the round); version bump.
- T-196: bundled tools updated (Ed's 5HP and 5[HP] labels); version bump.
- T-197: bundled tools updated (`captures replace`, `fireball_rounds_short`); shared-core-review names the new command; version bump.
- T-201: bundled `batch_record.py --hands-off` and `hands_off.py`; batch-record-replays skill and shotokan-setup know the new setting; version bump.
- T-207: capture_replay.lua v4.2 and the bundled batch scripts with faster round endings (on by default without OBS); version bump.
- T-214: bundled tools updated (Ed's Psycho Flicker labels: OD, charged and quick; "Psycho Anchor" is gone); version bump.
- T-215: bundled `shared_core_db.py` and `reanalyze.py`: a re-ingest keeps a renamed player's sets together; version bump.
- T-220: the same in the bundled tools.

## 0.5.22 (2026-12-23, T-193, T-197, T-199, T-200: fast recording, captures checked against the match, "update SHOTOKAN", missing analyzer file)
- T-193 / T-197: bundled capture_replay.lua v4.1 (fast reading mode, every projectile slot, the match's super gauges), batch_record.py (`--no-obs` is fast by default, `--normal-speed`; replays that drift from the match are set aside and listed for a retry), capture_check.py. The bundled batch_replays.lua was from 2026-11-24 and is now the mods repo's current one (dead replay-ID box fix, Play Again recovery); version bump.
- shotokan-setup: "update SHOTOKAN" (what to copy from the plugin into the coaching folder and the game, what never to touch, the database step, going back); batch-record-replays skill: fast and normal speed, drift; its control characters in `tools\batch\not_found.txt` fixed.
- T-199: `kimberly_stocks.py` added. It was missing since 2026-12-18, and without it `shared_core_analyze.py` and `combo_library.py` stopped with ModuleNotFoundError.

## 0.5.21 (2026-12-23, README rewritten)
- README: describes the plugin as it is now (replay intake, the three review depths, player styles, MR bands, reports, training drills, agents), with clearer requirements and install steps, what isn't included, and links to the site and the other repos. The retired dashboard skill and the 0.1.0 known gaps are gone.
- Thanks: Wael, for helping speed up replay capture, with a link to SF6 Overdrive Edition.

## 0.5.20 (2026-12-23, T-178, T-188, T-189, T-190: training drill generators, analyzer frame-data lookup order, Buckler phase MR)
- Bundled tools: `cli.py drill wakeup` (T-178), the wake-up drill generator for the SF6 Drill Share training mod: repeated reversal entries for the option mix, native special reversals, no dummy block, short description plus a notes sidecar.
- T-188: bundled tools updated (the analyzer reads frame values measured > Capcom > wiki through framedata.lookup); version bump.
- Bundled tools: `cli.py drill neutral` (T-189): a neutral / whiff-punish training drill with fixed walk / crouch block / button slots plus chosen extras (second button, jump-in, Drive Rush, neutral skip, Drive Impact), and the distance to hold in squares. Every drill's slots now have names.
- Bundled tools: Buckler phase MR per player, phase and character (T-190): `cli.py buckler phase-mr`, tables `player_phase_mr` / `phase_mr_pulls` (migration 0036), ingest step `phasemr`.

## 0.5.19 (2026-12-23, T-179, T-180, T-181, T-186: wiki values out of the snapshot, economy counters, Capcom frame data)
- T-181 / T-180: bundled tools updated (economy counters and ingest step, metric_defs.internal, measured frame values in report oki tables).
- Bundled tools: Capcom frame data support (T-186; the data itself is not bundled).

## 0.5.18 (2026-12-22, Queue planner groups sets per player pair; queue regroup; subfolder IDs and logs (T-175, T-176))
- Bundled tools: the queue planner per player pair, `queue regroup`, the delete_set fix and the IDs-file times (T-175 / T-176).

## 0.5.17 (2026-12-22, Guard type per move and low / overhead starter metrics (T-173))
- Bundled tools: guard type per move and the low / ground-overhead starter metrics (T-173).

## 0.5.16 (2026-12-22, Prompt audit fixes: backup and routing text follow T-150; schmiddy skill local)
- shared-core-review: backup text follows the one-backup-per-lock-window rule (a batch backs up once at its start; a single-set ingest takes no full backup; `cli.py db backup LABEL` for an extra one).
- Agents: the engineer's backup rule follows the same rule; the reviewer, checker and recorder reports drop fixed line caps for a statement of what the report is for.
- Bundled tools synced (one more player-preference skill listed as LOCAL).

## 0.5.15 (2026-12-22, T-167: oki first press, real meaty timing, 12-frame oki window)
- Bundled tools: oki strings' `first press` kind, first-press meaty timing (`wake_active`, `meaty`) and the 12-frame oki window (T-167).

## 0.5.14 (2026-12-21, T-157, T-162, T-163, T-164: corner carry fix, Drive Impact context, defender-aware safe jumps)
- Bundled tools: the T-157 corner carry check changes (carry.py, ingest step `carry`, internal carry_flags metric, Full review finding).
- Bundled tools: Drive Impact context and outcome per Drive Impact (T-162), `cli.py driveimpact`, and the new Drive metrics.
- Bundled tools: Drive Impact outcome fixes (T-162b: back dash, crumple and wall splat read from the capture's reactions). (T-162)
- Bundled tools: defender-aware safe-jump numbers (T-164: fastest usable reversal per character, armored reversals flagged) and the back-dash fix in the timeline and safe-jump steps (T-163).

## 0.5.13 (2026-12-20, T-159, T-160, T-161: safe by spacing, lights thrown, findings by patch)
- Bundled tools: the T-159 attacker counters and the T-160 lights-thrown step, metric and Quick reads habit.
- Bundled tools: `findings recount --by-patch` (T-161).

## 0.5.12 (2026-12-20, T-158: block punishes wording; mid-range punish windows internal)
- Skills say "block punishes", never "close punishes"; ranged block punish windows only as a leak (quick-review-report, full-review-report, shared-core-review, sf6-mr-band-coaching, shotokan-report formats); tools as above (T-158).

## 0.5.11 (2026-12-20, Overnight batch 2026-12-20: T-105, T-138, T-141, T-145, T-146, T-148, T-149, T-151, T-155)
- Bundled tools: the T-105 per-patch combo route libraries, lethal check and break-even (same files as tools; no skill or agent text changed).
- Bundled tools: the T-138 code gate commands (`code try / clean / stages / finish / ship`, 3-way land merge, migration numbering). No skill text changed. The shotokan-engineer agent gets the after.json and `code try` lines (see after.md step 5).
- shotokan-report: frozen specs and the new group keys (`exclude_sets`, `played_before`, `ingested_before`) documented (T-145).
- Bundled tools: the reversal damage lens split into invincible reversal vs wake-up button (`shotokan/revlens.py`, migration 0028; T-146).
- (bundled tools) Same A.K.I. 6HK / 6HP label fix as tools. (T-148)
- Bundled tools: the throw damage fix in decision-press outcomes (T-149).
- Bundled tools: single-set ingest / prediction store queue as a short job while a batch holds the database (T-151); reviewer agent no longer needs `db lock acquire --short --wait` for a single write.
- sf6-drive-efficiency section 3: the corner is priced at the win-chance corner value (about 7.5% of max health, about 750 damage) instead of judged in words. Oki stays in words. (T-155)

## 0.5.10 (2026-12-19, DB lock wait list and backup retention, mid-set character switch, round win chance, Quick reads fixes)
- Bundled tools: the neutral / oki report column headers fix (T-142).
- Bundled tools: the T-150 writer-lock wait list, short holds, per-window backups and backup retention (no skill text changes).
- Bundled tools synced with T-152 (set character = most-played; per-game matchup counts; migration 0027). No skill or agent text changed.
- tools/ synced: round win chance (`shotokan/winchance.py`, `winchance_weights.json`, `cli.py winchance fit / show`) and full-round ticks in the game-state timeline (T-12 step 2).
- Bundled tools: quick_review_reads T-153 fixes (see tools).
- Bundled tools: `reads regen` command, the Drive Rush / Drive Impact leak fix in quick_review_reads, `ranked_build.py` removed.

## 0.5.9 (2026-12-18, Terry Burning Knuckle labels, relabel-aware capture extras)
- Terry: 214LP (Quick Burn) is now labelled 'Burning Knuckle (Quick Burn) (L)' / '(OD)', beside Burning Knuckle (M) / (H) / (OD) (T-140, shog). The frame data aliases and `invuln.NAME_ALIASES` follow.
- capture_extras redoes a game when either character's labels change. Migration 0026 adds `capture_extras_done.labels`, the per-character `label_signature`, so a relabel no longer needs `extras --force` (T-140).
- Frame data: an id with too few post-patch starts to decide (status 'unknown') keeps the previous patch's OD / strength (`status_carried`), so Terry's OD Power Charge / OD Quick Burn / OD Burning Knuckle no longer show as extra 236LK / 214LP rows. An OD alias that already names two buttons is no longer doubled ('214LPHPP') (T-140).
- sf6-character-notes: Terry's label form (strength last); temporary warning that the baseline Drive Rush column counts cancels (T-141).

## 0.5.8 (2026-12-18, move labels, punish reach after moving, Kimberly cans, whiff reach, findings recount, skills audit)
- Analyzer labels (T-127 / T-135): Terry's Power Charge (236K), Burning Knuckle (214MP/HP) and Quick Burn (214LP / OD) were mixed up; the LP Quick Burn no longer reads as OD (`NAME_EX_NOT_OD`). Sagat's Tiger Nexus follow-ups are named Mighty / Greedy / Nova Tiger (LK / MK / HK); E. Honda's Sumo Step slaps are Teppo Double Slap / Teppo Triple Slap. Frame-data aliases for the new labels.
- Block punish windows after moving first (T-106): per-character walk speed, forward dash and raw Drive Rush measured from the captures (`shotokan/approach.py`, `frame_data/movement_measured.json`). New with-movement window counters and metrics `close_punish_mv_pct` / `mid_punish_mv_pct` sit beside the unchanged stand-still ones; `punish_windows` gains `defender_drive`, `reach_still`, `reach_moving` (migration 0025).
- Kimberly's spray cans (T-136): `kimberly_stocks.py` tracks the can count from her action IDs (likely: starts at 2, carries over rounds, refill +1, OD refill to 3, cap 3). Refill and Double Spray Cans named from the move list; the old "Spray can (smoke)" is Hidden Variable. A can's hit is credited to the can; in oki and pressure strings a can is a press with its own result (new kind `can`, end reason `can hit`). Combo libraries and the lethal check count cans like Mai's flame stocks.
- Whiff punishes (T-137): a punished whiff with 15+ frames of recovery counts as a chance whatever the reach estimate says; the box test runs whenever the punisher has a box library, and whiffers without one use a learned hurtbox front (`frame_data/whiff_front.json`, `cli.py whiffs learn`). A button already out counts as free when it is the one that hits and started after the whiff. Fixed: moves whose action ID changes partway (Sagat 2MP, Cammy 2MP / 5HK) were read as a second whiff or dropped. New `cli.py whiffs backfill`.
- Findings recount (T-107): notables against same-set opponents, spectra by MR band, damage taken by lens, style labels, player archetypes and set styles are now parts of `findings recount`, which runs about 20 times faster with the same numbers. Metrics `taken_dmg: <lens>`.
- Skills audit (T-100): sf6-character-notes split into a core plus one reference per character; one loading map for Full reviews; shorter skill descriptions; Maj handbook and MR-band skills trimmed into references; sf6-review-dashboard retired (its datasets moved to full-review-report).
- Agents: the engineer sends an interim report at about 100 turns, writes `changelog.md` / `after.md` hand-off files and lists work beyond the brief; the checker gains a code-stage review mode.
- Skills: quick-review-report notes the 'in reach after moving in' marker; sf6-character-notes per-character references; Sagat / Honda / Terry names in the character notes.

## 0.5.7 (2026-12-18, frame data inputs and order)
- Frame data inputs in one notation (236[HP] held, 236P > 2K follow-up, 4MP~4HK target combo, [4]6P charge); missing inputs filled from the cached move names (specials, follow-ups, holds, supers by level), the captures winning a disagreement; every strength version shows its strength (236LP / 236MP / 236HP, j.214LK); a strength-less row beside its strength versions takes its voted strength, the missing one, or becomes a variant; a move that is one whatever the button is listed once (Ryu's Denjin Charge: 22P; moveframes.ONE_MOVE); export in the frame data tab's order; normals named for the hover (`invuln build` writes `move_names`); the cross-check keeps the old keys so the publish gate doesn't move (T-132).

## 0.5.6 (2026-12-18, damage formula)
- Frame data: counter-hit / punish-counter damage by formula (1.2x; on most multi-hit moves the first hit only; 610 of 612 moves on counter hit, 519 of 521 on punish counter); damage_ch / damage_pc / drive_damage_pc stay internal, the export carries damage_formula; the formula report lists damage exceptions (T-130).

## 0.5.5 (2026-12-18, frame data: one normal value per move)
- T-128: frame data, one normal value per move (a clean hit on the first active frame; few samples, never a meaty fallback). Counter hit / punish counter / Drive Rush by formula (+2 / +4 on hit, +4 on block and hit, additive), with the measured values kept as an internal check and `frames formula` listing exceptions and hit effects (crumple, wall splat, spin, launch, knockdown from the victim's reaction id). Air normals and dive kicks vary with height; specials vary with spacing (typical + best; distance fit proposed only). Total and recovery shown X(Y), on contact (whiff); active frames from the meaty spread for ground normals (94.5% agreement with references). Best meaty value stored internally only. `move_frames.varies`, migration 0024.

## 0.5.4 (2026-12-18, rekka outcomes, Yasmine rekka-like)
- Rekka chains (T-125): the defender's real choice after each blocked stage is kept ('hit by next stage' is now an outcome); walked forward / walked back split from waited; per-stage outcome and damage columns (`s<n>_out`, `s<n>_out_dmg`, `s<n>_def_wait`, `s<n>_next_lead`); a press wins within 30 frames (was 90); every press counts, with continued / stopped counters and metrics; `rekka table` prints continued / stopped x choice with outcomes; migration 0023.
- Yasmine's Daloy ng Tubig > Alon > Alon 2 is stored as a rekka-like chain (`rekka_chains.kind`) with its own counters `rkl_*` / `rkld_*` and metrics `rekkalike_*`, never pooled with Jamie's rekka; per-character rekka definition (branched, enhanced, kind).
- Analyzer: Yasmine's second Daloy ng Tubig follow-up (`ATK_SPA_236P_03`) is labelled "Alon 2" (it read "Alon", merging rekka stages 2 and 3).

## 0.5.3 (2026-12-17, move property reference)
- Move property reference (T-114 Phase 1): every move measured from the captures, keyed by the game's action id: startup, total, block / hit / counter-hit / punish-counter advantage (Drive Rush and vs-burnout cases kept separate), damage, Drive and super gauges, hitstop, knockdown advantage, reach and cancels, each with its sample count and few-samples / carried / changed marks. New ingest step `moveframes`, tables `move_obs` and `move_frames` (migration 0022), `cli.py frames backfill|build|check|show|modern-sets|patchmap|verify-labels`, `frame_data/move_frames.json` and the move id map `frame_data/action_ids.json`. An internal reference check sets the publish gate (every field 85%+).
- T-117: Modern-control specials take their strength from the move id map instead of the Modern input (97% agreement, was 42%); Classic labels unchanged.

## 0.5.2 (2026-12-17, report flow block)
- Reports: new block `["flow", {cols, nodes, edges}]` in `shotokan/reports/render.py` draws a flow chart as inline SVG (fl-* classes in `reports/style.css`); used by the Cammy 2HP flow report. Test: `test_report_flow.py`. Documented in the shotokan-report specs reference.

## 0.5.1 (2026-12-17, frame data: our own fields only; 2HP flow executed advantage)
- Frame data out of public places (T-118): `code sync` copies `frame_data/` through `shotokan/framedata.py`. Character files keep only SHOTOKAN's own fields (measured `reach` / `reach_vs_move`, `cancel`, hand marks `poke_class` / `sweep` / `slide`, `aliases`). The SuperCombo wiki's `block_adv`, `frames`, `hit` and `stand`, and FAT's `invuln` / `invuln_moves`, are no longer shipped; punish, whiff-punish and frame-trap checks are thinner from a public copy until measured values arrive (T-114). Adds `frame_data/startup_measured.json` and `frame_data/README.md` (what ships, how to add your own values). `code check` flags wiki fields left in a repo copy. Tests: `test_framedata_public.py`.
- 2HP flow (T-121): an unmeasured blocked 2HP takes its setup's properly executed advantage (heavy Spiral Arrow > dash +3, 5LK frame kill +4, Drive Rush about +5; marked likely), not the measured mode. The measured value still sets the class and gap; when it's lower the row gets an execution note ("late dash or 2HP: +1 measured, +3 possible"). New "Setup execution" summary: possible vs typical advantage and done right N of M per setup. GLOSSARY: Possible advantage, Typical execution. full-review-report reads the execution note.

## 0.5.0 (2026-12-17, special-name labels, rekka chains, writer lock everywhere, 2HP flow, test suite)
- Analyzer: one special-name rule for the OD (2-bar Drive drain) and strength-from-input labels across every name style (`SPA_`, `SPA<n>`, `ATK_SPA_`, `SP_`). Jamie's specials get strengths and real OD; Yasmine's Daloy ng Tubig and Alon, Terry's Rising Tackle / Crack Shoot and Ed's Psycho Flicker get strengths and OD (T-109, T-112). Jamie's rekka stage names: Freeflow Strikes 2/3, Freeflow Kicks 2/3, Freeflow Strikes (enhanced) (T-109). 500 Jamie / Yasmine / Terry / Ed sets re-analyzed; their route libraries rebuilt.
- Rekka chains (T-110): `shotokan/rekka.py`, ingest step `rekka`, table `rekka_chains` (migration 0021), metrics `rekka_chains`, `rekka_stop_s1-3_pct`, `rekka_def_s1-3_press/wait/hit_pct`; `cli.py rekka backfill|show|table`. Jamie defined.
- Writer lock everywhere (T-97): every sf6.db writer opens it through `store.connect` (writer lock + ensure): `flag_ranked_notables`, `archetype_calibrate`, `spectra_calibrate`, `projectile_backfill`, `turns_backfill`, `shared_core_structure.backfill`, `lethal_check`. Read-only scripts open `mode=ro`; a test fails on any writable `sqlite3.connect` outside the store. Backups are atomic (`.tmp` / `.gz.part`, renamed when whole); `backup_recent` reuses one only while sf6.db's content marker is unchanged (`sf6.db.backups.json`). `queue run` backs up once per run. Lock path is realpath + normcase; an unreadable lock file is retried before refusing.
- `publish auto --combos` rebuilds the combo sheets in-process through the new `character_combos.rebuild()`; the child process it used to start was refused by publish auto's own lock (T-119). `character_combos.py --dry-run` opens sf6.db read-only. Ticket tracker backups are atomic.
- 2HP flow (T-115): `cli.py focus 2hp-flow SET_KEY|--player NAME [--since DATE]`, a read-only Cammy oki 2HP flow and EV model (`shotokan/okiflow.py`; `focus.flow_check` / `flow_text`). Per blocked oki 2HP: setup, advantage (measured, or inferred "likely"), choice (frame trap, frame trap + Drive Rush, stagger, throw, shimmy; true blockstring for gap < 0 and gap 0 as its own class; gap = startup - 1 - advantage, checked against capture frames), defender response, approximate EV, the model's mix and pick, followed the flow; then the session mix vs the model, option EVs by advantage with case counts, and misses. GLOSSARY: 2HP flow, Gap 0, Stagger, True blockstring, Turn value.
- Test suite (T-89): `cli.py test [-k] [--stage DIR]` runs `tools/tests/` (pytest, added to requirements.txt); `code land` runs it before landing (Rule 13: a code change brings a test).
- Removed one-off scripts (T-88, T-97): `attacker_hp_backfill.py`, `burnout_backfill.py`, `carry_backfill.py`, `doll_backfill.py`, `game_stats_backfill.py`, `install_backfill.py`, `lens_backfill.py`, `lethal_backfill.py`, `stun_backfill.py`, `relabel_moves.py`, `relabel_resolve.py`, `_bak_analyze_capture_1122.py`; `cli.py reanalyze` covers them.
- Agents: shotokan-engineer reports the tests it added and the `cli.py test --stage` result.
- Skills: full-review-report adds a "2HP flow" section for Cammy players; sf6-coach-shog 2HP flow rules; sf6-fgc-glossary "Rekka"; character-notes and capture-data reference touch-ups.

## 0.4.9 (2026-12-17, punish reach rule, re-measured reach, MR-band skill)
- Punish windows (T-104): a starter's reach now comes from frame_data (`reach_vs_move` with 5+ contacts, else `reach` with 3+); "yes" within its 90th percentile + 0.1, "no" past the midpoint of the 90th percentile and the max + 0.3 (R6). Library route `max_dist` no longer extends it. Raw action names are not starters (punish and `combo_library`); starters with no startup are skipped instead of making windows unknown. `punish rescore` also recounts `punish_windows_*` / `punishes_landed_*`; new `punish audit` lists suspect routes and starters without startup. `combo_library`: a route's starter is its most common named starter, `max_dist` only from the uses it opened, raw-only routes left out. Mid punish windows across all sets 7,518 -> 6,791. Mid punish rates count stand-still windows only (moving-forward punishes: T-106).
- `frame_data/*.json` reach re-measured with `whiff_reach.py` on all 6,469 captures (was 720); combo route libraries rebuilt.
- `sf6-mr-band-coaching` updated from the 2026-12-17 band recount.

## 0.4.8 (2026-12-17, code approval gate, frozen runs, ingest savepoints, Drive Rush lens, player-styles skill)
- Agents: shotokan-engineer stages in `work/<ticket>/stage` and never edits `tools/` (code land is coordinator-only); shotokan-checker checks player reads (set style only in the set-style field, one confidence word, current spectrum words).
- Code approval gate (T-80 / T-83, ADR 0007, ARCHITECTURE.md Rule 12): engineers stage changes in `work/<ticket>/stage/`; the coordinator lands them with `cli.py code land T-NN [--dry]` (refuses stale, non-compiling or drifting stages, records the approved code fingerprint in `history/code-approved.json`, runs `code sync`). New `code approve` and `code status`. On unapproved code `publish auto` defers, `store.ensure()` refuses pending migrations on the live sf6.db, and a manual publish needs `--force`. New `shotokan/codegate.py`.
- Code version per set and frozen runs (T-84): every ingested set records its code in `sets.code_version` (migration 0019; `cli.py db code-versions`). `reanalyze` and `queue run` run from a frozen copy of the code in the run folder (`shotokan/freeze.py`), so edits during a run can't split it across versions.
- Ingest steps all or nothing (T-85): each step runs in its own SAVEPOINT; a failed optional step is rolled back, logged to `history/ingest-failures.log`, and the set continues. Steps can no longer commit on their own (`lethal_check.check`, `ingest_set`, `link_prediction` take `commit=False`; `corner_time.store` no longer calls `ensure()`).
- Behaviour cache moved to `history/beh_cache.json` (T-86; `paths.BEH_CACHE`, `shotokan/behcache.py`: atomic write under its own file lock, moved once automatically). `db restore-backup` takes the writer lock alone and refuses while sf6.db is open elsewhere; `db restore-review` writes under the lock.
- Analyzer (T-87): a hit on a player in a Drive Rush now gets the damage lens "Drive Rush / Impact checked", like a Drive Impact; a hit on a Drive Reversal never does.
- New shared skill `shotokan-player-styles` (T-101): archetypes, set styles, spectra, style labels and the profile line; one High / Medium / Low confidence scale; what to test first per archetype. The spectra reference moved to it as `player-styles-measures.md` (10+ sets; history in a Changes list). `player_archetype.confidence()` (bootstrap share 0.7 / 0.5) shown in the archetype evidence. Migration 0020 normalizes set-style fields that named a set style and relabels old Temperament (defense) strings to Reversal timing / Delay timing. Stale "eight spectra" fixed.
- Docs: `tools/docs/GLOSSARY.md` player-style terms; ADRs 0001-0007 in `tools/docs/adr/` (SQLite, one writer, registry metrics, one ingest path, spectra against the character, test fixtures, stage and land).

## 0.4.7 (2026-12-17, spectra after the T-71 audit, super names, Uncancelled 2MK)
- Spectra settled after the T-71 audit (T-73 / T-74 / T-76 / T-77, design settled in a grilling session; terms in `tools/docs/GLOSSARY.md`, new):
  - Temperament (defense): ends Reversal timing <-> Delay timing.
  - Temperament (offense): counts only blocked attacks that leave the player minus. Ends Presses when minus <-> Respects minus. `behavior.py` `offm_*`, `beh_cache` v2.
  - Button economy: Press value is now its qualifier, worded observant / passive. Labels Observant, Passive, Button taker, Volume presser.
  - Offense mix x Temperament (offense): labels Tick-thrower, Judoka, Turn-Stealer, Turn-Taker.
  - Drive spending: Resource use with Cash-in as its qualifier; internal.
  - Poke volume added.
  - Neutral renamed Jumping; forward jumps taken out of Risk tolerance.
  - Composure, Adaptability and Variety dropped (migrations 0017, 0018; table `style_labels`).
  - Profile labels only when they held in most of a player's sets; `spectra.profile_line` and report section `profile` (T-75).
- New metric Uncancelled 2MK: `shotokan/uncancelled.py`, ingest step `uncancelled`, `cli.py uncancelled backfill`. Hand list `behavior.UNCONFIRMABLE` for other mediums that can't be confirmed.
- Supers named (T-78), from SuperCombo frame data:
  - JP: SA1 Chornobog, SA2 Lovushka, SA3 Interdiction.
  - Dee Jay: SA1 The Greatest Sobat, SA2 Sunrise Festival, SA3 Weekend Pleasure.
  - Marisa: SA3 Goddess of the Hunt; SA2 Meteorite (was "SA2 Phalanx").
  - Alex: SA1 Raging Spear, SA2 Sledgecross Hammer, Omega Wing Buster, SA3 The Final Prison.
  - Critical Arts of AKI, Dhalsim, Jamie, Kimberly and Rashid.
  - Route libraries rebuilt for 10 characters.
- New commands: `cli.py extras [--force | --old-super-labels]`; `reanalyze --post --steps a,b`. Reanalyze now runs inside a held session lock.
- Skills: spectra reference, Theory #4 (observant / passive) and report formats updated for the new spectra and labels.

## 0.4.6 (2026-12-16 night: full re-analysis, arc specials, slides, counter-hit confirms, route libraries)
- Full live re-analysis of every set (2,701 sets, 0 failed) with the day's analyzer changes; post phase rebuilt spectra cut points, archetypes, MR bands, findings, reports and `drc_breakeven.json`.
- Throw situations read from the grab, not the damage frame (T-7): neutral throws 17,484 -> 7,212, oki 3,522 -> 8,921, pressure 2,145 -> 7,012. Sub-3-bar combo Drive Rush cancels counted.
- Arc specials (`jump_ins.jump_type = 'arc special'`, kept out of the default anti-air counters; `*_all` / `arc_*` counters): dive kicks and jump-arc changers only (Cammy Cannon Strike, Jamie Luminous Dive Kick, Lily Condor Dive, C. Viper aerial Burn Kick, Mai Musasabi no Mai, Dhalsim Yoga Float / Comet / drills, Blanka Rainbow Rolling, ...); rising DP-like specials are never arc specials.
- Slides (`shotokan/slides.py`, `cli.py slides mark`): Blanka 3HP, Dhalsim slides, Elena / M. Bison / Manon 3HK, Kimberly 3MK. A.K.I. Sinister Slide and JP 3HP are not slides.
- Kimberly's air command grab is named Nue Twister (was Tengu Stone).
- Damage lens 'Drive Rush / Impact checked' reads the victim's move before the hit (it had only caught armor-absorbed hits since the armor fix).
- Counter-hit confirm rates for ground lights (T-66): `lethal_check.light_confirm`, `lcf_*` metrics, `cli.py counterflags lights-backfill | lights`. Notables convert 47% of counter-hit lights, 80% of punish-counter lights.
- Combo link learning only from captures with counter flags (T-63): `combo_efficiency.link_cond`, `character_combos.learn_drc_links`, `lethal_check.drc_needs`; `combo_library` writes a per-route `flagged` count. Route libraries rebuilt (7,925 seen routes) and the lethal check re-run on every set (T-60).
- Patch tagging (migration 0016 `patches`), round states (0015), report spec `exclude` option, counter metrics only from flagged captures (T-61), safe-jump classes, T-36 / T-37 / T-56 / T-29 / T-53 / T-65 changes (ARCHITECTURE.md).
- Skills: sf6-character-notes (Cammy 2HP frame advantage follow-ups, 2026-12-17 rules), sf6-coach-shog safe-jump classes, shotokan-report `exclude`. Web checkout path is `Docker\web`.

## 0.4.5 (2026-12-16, ticket tracker, reanalyze, review and analyzer fixes, 2MK counters)
- Ticket tracker (`shotokan/tickets`, own `history/tickets/tickets.db`, append-only event log): `cli.py ticket add/list/show/approve/reject/defer/start/done/reopen/note/decided/import todo/backup`; goes through the local ticket app's API while it serves the file (SQLite locking doesn't cross Docker bind mounts). The app lives in its own private repo (ticket-tracker).
- `cli.py reanalyze` (`shotokan/reanalyze.py`): re-analyzes and re-ingests every stored set through the normal ingest, keeping the review layer; one session lock (waits, renews), one backup, `--resume` / STOP file, error limit, `--dry`, `--workers`, `--limit`, `--sets`, a `--post` phase (combos, spectra_calibrate, archetypes, recount bands, findings, report rebuild, recount drc --write) and summary.json. Writing the live sf6.db needs `--live`. `review.ingest` takes precomputed capture facts; `store.lock.renew()`.
- 2MK~Drive Rush per-set counters (T-47): ingest step `drc` (set_stats / game_stats `drc_*`), registry `drc_2mk_*`, `cli.py drc backfill`, `recount drc --bands`, report section `drc` part `bands` plus `group` / `by: "band"`.
- Review: players matched by player_id / CFN, not by sf6.db name (renamed players' round results were wrong); `review full --dry`; digest, ingest focus and quick reads resolve focus and round winners by capture name, CFN ID or past name. `focus --set` defaults to the set's focus player; targets per character.
- Analyzer: throw situation read from the grab, not the damage frame (wake-up and blockstring throws were stored as neutral); a Drive Rush cancel under 3 bars that empties the gauge is a cancel (`cancel_drop`); hits on armor are hit_kind 'armor' (no route, kd_adv, lethal chance or outcome); Drive Impact's duplicate count-0 hit no longer joins the previous combo; one knockdown-advantage rule (`attacker_free`) shared with safejump (a cancel off the last hit or a move's own `_End` part no longer counts as free); frozen attacker frames no longer count in measured punish-window advantage; unpunished windows out of every fast-enough starter's reach aren't counted as missed (`punish.window_reach`).
- Analyzer (Ryu Full reviews batch): prefix-less specials are moves (`is_move`: E. Honda Sumo Headbutt / Sumo Smash ...); names for E. Honda SA1 / Sumo Spirit, Manon supers, Akuma Misogi (no super); GRD_ poses are blocking; a counter hit on a proximity-guard victim is "pressed out of guard (likely)"; whiff-punish vs unsafe-move and wake-up punish vs reversal labels; throw-tech window from the throw's start; punish windows keep moves whose action id changes under one name; burnout cause on the emptying frame.
- Spectra: 0 throws scores Strikes; at or below the character mean never scores past the middle. Fixed: per-game focus MR after a side swap.
- shared_core_db.py history / odds / sql / flags: read-only, no backup or writer lock.
- Skills: sf6-coach-shog (safe-jump classes, T-42), sf6-drive-efficiency (kd_adv rule, armor), full-review-report / quick-review-report (`review full --dry`, CFN matching, `focus --set`), player-spectra reference.
- Docs: ARCHITECTURE.md, architecture diagram, metrics.md, data-model.md.

## 0.4.4 (2026-12-16, 2MK~Drive Rush break-even recount, super insurance)
- `cli.py recount drc` (`shotokan/drc.py`): the 2MK~Drive Rush break-even per character, win split by player-set and per-player cancel split, with `--exclude-player` for the bias check; `--write` backs up and rewrites `drc_breakeven.json` (same keys; now about 8,470 cancels, from 3,273). Characters under 20 cancels are left out; C. Viper's Drive goes to super jump cancels. Replaces work/drc-2026-12-04. Report section `drc` (parts characters / winsplit / players, `exclude_player`).
- Super insurance from matched round loss: burnout_events, invincible super available vs not, matched on health-lead band x corner x timer band (Mantel-Haenszel), converted with the win-% per health point from the same burnouts; lethal burnouts left out. Pooled 452 damage-equivalents; a character's own value needs 50+ matched burnouts per side and SE of 4 points or less (Mai, Ryu). Replaces the damage-per-second comparison. `reversal calibrate` backs the file up before writing.
- Skills: sf6-drive-efficiency (recount drc).
- Docs: ARCHITECTURE.md, architecture diagram.

## 0.4.3 (2026-12-16, wake-up options, burnout, installs, safe jumps, sweeps, C. Viper super jumps)
- Wake-up options (`shotokan/wakeup.py`, migration 0009): every wake-up gets the defender's option (block, reversal by kind, jump, back dash, parry, throw tech, button) and its expected value; invincibility ranges per move in `shotokan/invuln.py` (`cli.py invuln build`, reads the FAT app's copy of the wiki notes; the downloaded file and frame_data stay local).
- Burnout events (`shotokan/burnout.py`, migration 0010, ingest step `burnout`): each burnout with its cause (spending vs blocking vs getting hit), health lead, corner, length and outcome; `shotokan/gamestate.py` (`state_at`) gives health / Drive / super / corner at any frame.
- Install tracking (`shotokan/install.py`, migration 0011, ingest step `install`): Juri Fuha stocks, Guile, Blanka, C. Viper Lv1, Jamie drinks and Yasmine; the `install` column on oki / pressure strings, pokes and press outcomes.
- Safe jumps on oki (`shotokan/safejump.py`, migration 0012, ingest step `safejump`, table `knockdowns`): every knockdown's advantage vs the jumper's number (Chun-Li 46, Zangief 43, A.K.I. 44, others 42, Dhalsim setup jumps), the first oki choice, jump class (safe / meaty / late / empty / setup), distance check, perfect vs regular parry, landing advantage, Drive lost and follow-up; `safejump_calibration.json`; 40 metrics (`safe_jump_*`, `oki_choice_*`, `empty_jump_*`, `safe_jump_faced_*`); `cli.py safejump backfill / rescore / show / table`.
- Sweeps (`shotokan/sweeps.py`, migration 0013, ingest step `sweeps`): frame_data sweep marks (2HK except A.K.I. / Ed, plus approved extras and slides, shog 2026-12-16), metric `whiff_punish_sweep_pct` (wp_hits / wp_sweep / wp_slide), `cli.py sweeps mark / backfill / table`.
- C. Viper super jumps (`shotokan/superjump.py`, migration 0014): High Jump read as a jump (SJUMP), Drive category Super Jump (`resources.drive_super_jump`) with her 1-bar follow-ups counted as OD, an SJC step in combo routes and strings, `jump_ins.jump_type` / `cancel_from` (super jump cancels left out of jump-in counts; metrics `super_jump_cancels`, `super_jumps_raw`), burnout spend 'Super Jump'. Usage now counts the bare DRIVE_RUSH action (Chun-Li, C. Viper). `cli.py superjump backfill / show / table`.
- Fix: string, poke and press rows are inserted by column name (`shared_core_db.STRING_COLS` / `POKE_COLS`); ingest broke after the install column.
- Fix: install tracking no longer reads a grabbed player as installed (55 false activations removed).
- Skills: sf6-coach-shog (safe jumps: +42, A.K.I. 44, Chun-Li 46, Zangief 43, Dhalsim setups, perfect-parry mind game), sf6-character-notes (C. Viper super jumps and Drive, C. Viper / Chun-Li Drive Rush baselines), sf6-drive-efficiency, capture-data reference.
- Docs: ARCHITECTURE.md, architecture diagram, metrics.md, data-model.md.

## 0.4.2 (2026-12-16, punish starters, coaching spots, throw share, fixes)
- Punish starter chosen vs best available: punished block-punish windows are linked frame-exact to their punish combo and get their advantage from the capture's margin_frame (99.7% known, from 36%); new `shotokan/punish.py` (ingest step `punish`, `cli.py punish backfill / rescore / show`), migration 0008, metrics `punish_starter_optimal_pct`, `punish_damage_gap` and their -4..-6 / -7..-10 / -11+ splits; measured startups (`frame_data/startup_measured.json`, local); `capture_combos()` split out of `analyze()` (output unchanged); punish windows name both characters (every move named with its character, shog 2026-12-16); `punish_backfill.py` wraps `punish backfill`.
- Coaching spots (`shotokan/spots.py`, ingest step `spots`, `cli.py spots backfill / show`): `gapped_light_pairs_pct` (light > non-light follow-ups gapped 1-15 frames; 16+ frame delays left out), `keypoint_rev_cover_pct` / `keypoint_rev_hit_pct` (opponent wake-ups at round point, FTn game point, or where an affordable reversal would kill), `minus_light_throw_taken_pct` / `minus_light_throws_taken` (measured advantage only). Three focus items, targets at the Cammy notable / 1,900+ peer values.
- Throw share of turns (`tickthrow.turn_share`, in the `tickthrow` step): set_stats `ts_*`; metrics `throw_turn_share_pct`, `oki_throw_share_pct`, `pressure_throw_share_pct`, `cmd_grab_turn_share_pct`, `knockdowns_scored`, `throw_connected_landed_pct`. New report section `win_vs_expected` (`reports/winrate.py`): actual vs MR-expected win rate binned by any registry metric.
- Wake-up reversals: a meaty that "whiffs" through a reversal that hit or traded is now `meaty` (beaten), not `bait` (332 rows fixed by `reversal backfill`).
- Writer lock: `queue run` takes a session lock (`queue-run-<pid>`, `bind_pid`: stale as soon as its process dies) and passes it to its child steps through `SHOTOKAN_SESSION`.
- queue run: a set counts as done only when its games are in sf6.db; meta.json written in one step; a rerun after a failed ingest reuses the stored blind prediction (never replaced). New `review.folder.stored_prediction`.
- Encoding: ingest, analyzer, blind manifest, quick_review_reads and the spectra cache read and write UTF-8 explicitly (`shared_core_db.read_json`), so Japanese player names no longer need PYTHONUTF8=1.
- Metric text: round-start carry quotes the 2026-12-16 recount (74.0% vs 52.2%, 11,647 rounds).
- Skills: quick-review-report / full-review-report (punish starter check, moves named with their character), shared-core-review (queue run lock), shotokan-report specs.md (`win_vs_expected`).
- Docs: ARCHITECTURE.md, architecture diagram, metrics.md, data-model.md.

## 0.4.1 (2026-12-15, jump-in context, move labels)
- Jump-in context (shog's request): `jump_ins.context` / `context_gap` / `context_side`, decided frame by frame by `shared_core_antiair.jump_context`: out_of_pressure, own_pressure (gap in frames, negative = from plus), knockdown (side defender / jumper), throw (landed throw or tech), neutral; a release counts when it ends at most 12 frames (the reaction time) before the jump. Counters `jump_ins_<code>[_free|_aa]` / `jumps_in_<code>[_free|_aa]` and `*_ctx_n`; metrics `jump_faced_*_pct`, `anti_air_*_pct`, `own_jump_*_pct`, `own_jump_*_aa_pct`; analyzer report shows the context. Migration 0007; `defense_backfill.py --jumps --workers N` (jump-ins only, parallel, takes the writer lock); all sets backfilled, existing counters unchanged.
- Move labels: the analyzer's naming pass is now `shared_core_analyze.label_capture` (move list, OD, strength from inputs), shared by `analyze()`, `defense_backfill.py` and `reversal.py`; the backfill had stored raw names, so jump-in anti-air labels lost their strength ("Tensenrin" for "Tensenrin (M)", every Cannon Spike as H). Migration 0006 copies the strength from the matching hit into `jump_ins.anti_air_with` (2,188 rows). Quick-review default anti-air for Juri: Tensenrin.
- Skills: sf6-character-notes (Tensenrin is Juri's DP, shog 2026-12-15); sf6-coach-shog (counting baits: oki_after_reversal stats are not a bait count).
- Docs: ARCHITECTURE.md, architecture diagram, situations.md, metrics.md, data-model.md.

## 0.4.0 (2026-12-15, round starts, writer lock, guard-state throws)
- Round starts (`shotokan/roundstart.py`, ingest step `roundstart`): set_stats `rs_*` counters per player for the opening 5 s of each round: first hit, trades, net damage of the opening exchange (hits within 6 s of the first), opener repeats within a set (an opener that already landed first lands again when retried), and carry to the corner (the opening exchange leaves the victim within 0.75 squares of the wall behind them). Metrics `round_start_first_pct`, `round_start_opp_first_pct`, `round_start_net`, `opener_repeat_pct`, `round_start_carry_pct`, `round_start_cornered_pct`; `cli roundstart backfill|show`. Six focus items read them; `focus --peers` pools any item over the character's notable / 1,900+ peers; focus orders sets with a time-only played_time by their date.
- sf6.db writer lock (`shotokan/store/lock.py`, `history/sf6.db.lock`): taken automatically by writable connections, migrate, backfills, character_combos and publish auto; `cli db lock status|acquire|release` (session locks across commands with `SHOTOKAN_SESSION`); a dead process's or expired session's lock is taken over; publish auto defers while it is held.
- Migration 0005: character id 33 named Yasmine.
- Analyzer: guard states (`DRD_*`, every character's block reactions) read as "blocking"; throws out of blockstun get lens "Blocking, opened up" / situation pressure instead of "Thrown standing still". Old sets keep the old label until re-analysed.
- Reversal economy: a round-costing reversal now also requires that the attacker lost the round (rescored: 400 to 362 rows).
- Skills: shared-core-review (writer lock), capture-data reference (what `DRD_*` states are).
- Docs: ARCHITECTURE.md, architecture diagram, metrics.md.

## 0.3.9 (2026-12-15, capture queue sync)
- `cli.py publish` and `inbox import` sync the capture queue, so replays recorded on another PC show as recorded; ARCHITECTURE.md and diagram updated.

## 0.3.8 (2026-12-15, hourly publish)
- `cli.py publish auto`, an hourly data-only publish (`shotokan/publishing.py`: a fingerprint of the snapshot's inputs, defers while sf6.db is being written, notables on new sets, build + validate + upload, healthz, one log line per run, single-instance lock; `--check`, `--force`, `--combos`) and `cli.py publish prune [--dry]` (publish/out keeps the newest 3 builds plus the newest of each of the last 7 days; `cli.py publish` prunes too). Manual uploads through `cli.py publish --upload` record their fingerprint so the hourly run doesn't resend them.
- Docs: ARCHITECTURE.md (Hourly publish), architecture diagram.

## 0.3.7 (2026-12-15, Discord bot docs, UTF-8 output)
- Discord bot (docs): `docs/ARCHITECTURE.md` and `architecture-diagram.md` show the SHOTOKAN Discord bot as a consumer of the MCP server (no database access; keep its system prompt in step with the review wording rules).
- `cli.py` switches stdout to UTF-8 once at the start of `main()` (errors replaced), so every command prints player names outside the console codepage (e.g. a full-width @) instead of crashing; the four per-command copies are gone.
- quick-review-report: proposed tracked items stay general (a situation met against any opponent); opponent-specific patterns go in the set's lessons.

## 0.3.6 (2026-12-15, feedback loop, reversal economy, tick throws, throw fixes, agents, manual)
- Feedback loop: `feedback/corrections.md` (every correction to a review and where it was routed) and `feedback/focus.json` (tracked coaching fixes with baseline and target); `shotokan/focus.py` and `cli.py focus [--set KEY] [--last N] [--since] [--player] [--char] [--json]` report each item for a set, the previous 5 sets, the baseline and a status. Quick and Full reviews read corrections first and report tracked items.
- Reversal economy (`shotokan/reversal.py`, `wake_ups` table, ingest step `reversal`, `cli.py reversal backfill|calibrate|rescore|show`): every opponent wake-up valued from the attacker's side, weighting the defender's Drive and super spend (calibrated bar values in `reversal_calibration.json`, burnout cost, oki value) and the damage of baited or landed reversals. Metrics `reversal_economy`, `rev_covered_pct`, `rev_hit_pct`, `rev_bait_payoff_per`, `rev_round_costing`, `rev_after_shown_cover_pct`, `burnout_dps_*`, `live_dps_*`, `burnout_stuns`. Set winners have the better reversal economy per wake-up in 69% of 2,166 sets (obs-0076).
- Tick-throw economy (`shotokan/tickthrow.py`, ingest step `tickthrow`, `cli.py tickthrow backfill|show`): throws after a blocked light at +1 or worse, what the defender pressed and what the frame traps that follow won. Metrics `tick_throws`, `tick_throw_*`, `tt_*`, `tick_throw_economy`.
- Throw fixes: a held victim's NGS animation was read as a whiffed throw, so throws were counted as beating throw techs (`shared_core_whiffs.py` `THROWN`, move usage skips held frames; `defense_backfill.py` recomputed every set). Teched throws get their own result `teched` (`shared_core_turns`); `throw` now means a landed throw with its damage, after-block splits `thrown` / `teched` (`turns_backfill.py`, structure, reversal and tick-throw recomputed).
- Agents: `shotokan/agents.py`, `cli.py agents export|check` writes anonymized copies of the SHOTOKAN agents (recorder, reviewer, analyst, engineer, checker, researcher) with a leak scan; roles and rules in `docs/agents.md`. `codesync` now syncs new docs files.
- Manual: `shotokan/manual.py`, `cli.py manual check|build|status|tag|restore` collect the site manual from the web and tools docs, anonymize and leak-check it (a leak stops `cli.py publish`), and version it by content (at most one version a day, each file body stored once); `cli.py publish` runs `manual build`; `paths.WEB` / `paths.MANUAL`.
- Skills: quick- and full-review-report (corrections and tracked items), sf6-drive-efficiency (burnout and super insurance), sf6-coach-shog (throw timing against jabs, tick throws), sf6-character-notes (Cammy Spiral Arrow meaties, throws after 2HP), sf6-mr-band-coaching (2026-12-15 band gaps).
- Docs: ARCHITECTURE.md, architecture diagram, agents.md, metrics.md and data-model.md regenerated.

## 0.3.5 (2026-12-14, how strings turn out; respecting a reversal)
- Pressure and oki strings (shog's rule): per attacker, which press landed the string (`*_landed_first`: the meaty or opener; `_landed_followup`: a later strike; `_landed_throw`; `_landed_shimmy`: a hit within 45 frames after a string that ended walking back, recorded on the last row as `end_reason` `shimmy hit` with its damage), presses beaten by an invincible reversal counted apart (`*_reversal_beaten`) from other got-hits (`*_got_hit`), and damage dealt and taken beside the net (`*_damage_dealt`, `*_damage_taken`, `*_damage_per_landed`). 26 registry metrics, incl. `*_landed_pct`, `*_reversal_beaten_pct`, `*_got_hit_pct`, `*_damage_dealt_per`, `*_damage_taken_per`.
- Respecting a reversal (sf6-coach-shog Structure note #10): the analyzer lists every opponent wake-up (`wake_ups.json`, metrics only) for `oki_wakeups`, `oki_held(_pct)` and the oki right after a reversal (`oki_after_reversal_held / _baited / _beaten_again / _pressed`, `oki_after_reversal_respect_pct`, `oki_after_reversal_beaten_again_pct`).
- Review queue: the configured player's own sets get review folders named after the opponent; other players' batches stay named after the focus player.
- Docs: ARCHITECTURE.md, architecture diagram, situations.md, metrics.md.

## 0.3.4 (2026-12-14, perfect parries of projectiles)
- Perfect parries of projectiles get their own flag: `projectiles.perfect_parry` (1 when the parried contact had `hit_st` 0x00400000, 0 for any other contact, NULL without contact). The code is in every capture with a projectile log, not only v3.7: on 600 captures all 309 such contacts ticked the battle stats' ParryJust counter and none of the 944 regular parries did. A perfect parry keeps outcome `parried`.
- New counters `fireball_perfect_parried` / `fireballs_faced_perfect_parried` (`shared_core_projectiles.metrics`) and registry rates `fireball_perfect_parried_pct`, `fireball_faced_perfect_parry_pct` and `fireball_parry_perfect_pct` (of a player's fireball parries, the share that were perfect).
- Migration `0004_projectile_perfect_parry` fills the flag and counters for stored sets from `contact_code` (no capture reread).
- Docs: ARCHITECTURE.md, metrics.md and data-model.md regenerated, shared-core-review capture-data reference.

## 0.3.3 (2026-12-14, capture v3.7 check, projectile fixes)
- Capture v3.7 checked on its first 26 captures: measured fireball speeds match the contact fit within about 0.003 squares a frame (Chun-Li, Juri, Ken, Ryu, Rashid). Projectile contact codes pinned down against the battle stats and the hit log: 0x00200000 parried, 0x00400000 perfect parried, 0x00800000 counter hit, 0x01000000 punish counter (small samples; clash and armor still likely).
- `shared_core_projectiles.measured_speed` skips still frames: an object freezes where it made contact, and some stop without one (Luke's light Sand Blast travels 5 frames, then stands), so the old median over every frame read a moving fireball as almost still. Returns 0.0 for an object that never moves.
- `frame_data/projectile_speeds.json` refit on 5,991 captures. Rashid's Whirlwind Shot versions 911 / 922 / 923 are hand-set to fireball (a charged projectile; the contact fit had called them objects because the tornado hits several times). JP, M. Bison, Arjun and Ingrid moves with enough contacts now sort as object instead of unknown.
- `cli.py queue plan --zip` skips a transfer bundle's own `bundle.json` (it was read as a capture).
- `cli.py review meta` marks a ranked set that never reached 2 game wins incomplete (no winner, no grade), as `queue run` already did.
- Docs: shared-core-review capture-data reference (contact codes, measured flight).

## 0.3.2 (2026-12-14, backups and storage)
- Backups: `store.backup` writes a consistent copy with `VACUUM INTO`, gzipped (`<db>.bak-<date>-<label>.gz`, about a fifth of the database; safe in WAL mode). New `cli.py db restore-backup FILE` puts a backup (`.gz` or plain) back after backing up the current database and checking integrity.
- Retention: `cli.py db prune-backups [--apply]` (`store.prune_backups`) keeps every backup from the last 3 days, the last one of each day for the 7 days before that, then the last one of each week; `cli.py publish` applies it.
- `cli.py db delete-set SET_KEY` (`store.delete_set`): removes a set from every table that has a set key (e.g. a ranked set grouped wrong, to be re-ingested with other games). Backs up first; its blind prediction stays, unlinked.
- WAL mode recommended for the database (readers aren't blocked while an ingest writes); docs say `-wal` / `-shm` files are normal and the database should never be copied as a plain file.
- `findings recount`: blind prediction accuracy leaves out sets with no winner.
- Docs: ARCHITECTURE.md rule 8; shared-core-review (backups, WAL).

## 0.3.1 (2026-12-14, batch recorder)
- `batch_record.py`: a replay CFN reports as "No such replays found" is skipped right away and added to `batch/not_found.txt`, which later runs read and skip; such replays count with the skipped. A gzipped capture counts as already recorded, and with `--no-obs` a capture alone does. Errors from an earlier job's sequence number are ignored. The replay-close wait restarts while the Lua script is waiting out a restarted replay, and a capture saved before the close times out is kept (with a warning). The run stops after 3 IDs in a row fail to reach Search by Replay ID, instead of failing every remaining ID. `MATCH_TIMEOUT` stays at 900 s.
- Capture queue (`shotokan/intake/wanted.py`): `sync()` marks IDs in `not_found.txt` expired.
- batch-record-replays skill: the two new messages and what to do about them.

## 0.3.0 (2026-12-14, architecture audit)
- Audit of every script, report format and the site's API against ARCHITECTURE.md; every gap fixed:
  - Registry: `cornered_entries`, `jump_ins_blocked_opened`, `jump_ins_busy`, `lethal_missed_confirm`, `lethal_wrong_route`, `whiff_short_chances` and the rate `whiff_short_punish_pct` registered (the site showed them without entries); `whiffs` is a count. `db check` now flags a `metric_defs` table older than `metrics.py`, and `cli.py publish` refreshes it before building (the sc_* metrics had never reached the snapshot's definitions).
  - Ingest: new step `combos` rebuilds `character_combos` for the characters in the set (about 3 s; `character_combos.build()`), so combo sheets no longer wait for a publish. The ingest backs sf6.db up first (`store.backup_recent`, reusing a backup under 2 hours old).
  - Backups: every script that writes sf6.db calls `store.backup_cli(sys.argv, label)` in its `__main__` (skipped with `--dry` / `--dry-run` / `--no-backup`).
  - Players by CFN ID: `paths.player_id(con)` (CFN ID first, then name, then earlier names) in `overview_from_db.py`, `sf6db_export.py` and `quick_review_reads.py`.
  - Reports: data section `strings` (`shotokan/reports/strings.py`): pressure / oki string profile, opening sequences, first third against last third, the next string after each outcome, and the second half after early throws, per comparison group, with the same rules as the sc_* metrics.
  - `cli.py findings recount` (`shotokan/findings.py`): winners vs losers on every registry metric, spectra, higher-MR win rate, blind prediction accuracy, notables vs everyone else and per-notable consistency, for each publish's findings (replaces one-off scripts).
  - `cli.py queue plan --focus-char CHAR`: focus on whoever plays a character, for batches of many players.
  - Removed one-off leftovers (`check_page.py` and others).
- Docs: ARCHITECTURE.md (rules 3, 4, 7, 8, new modules), architecture-diagram.md (combos step), metrics.md / data-model.md regenerated; shotokan-report specs reference (strings section), shared-core-review (ingest steps).

## 0.2.99 (2026-12-13, structure and conditioning, string fixes)
- **Structure and Conditioning** (the coaching theory (Theory #2); first called Plant and Harvest, renamed everywhere): new `shared_core_structure.py` reads a set's pressure and oki strings and writes per-player `set_stats` counters for the first third of the set's strings against the last third (shimmies, throws inside pressure strings, oki strings opened with a throw, landed; sets with 6+ strings of that kind) and the second half after 2+ oki throws landed in the first half (or none). 16 Offense metrics `sc_*` in the registry; ingest step `structure`; backfill `py tools/shared_core_structure.py DB`. Set-level only (no game_stats). Notable Cammys: pressure shimmies 34% to 29%, throws in strings 8% to 12%; second-half oki lands 48% after early throws against 41%.
- Strings (`shared_core_turns.py`): one move = one press (a special's or super's later states aren't new presses); a chain, special cancel or Drive Rush cancel before the defender is free keeps the turn; frame kills (a whiff while the defender is still down, then another press within 60 frames) are kind `frame kill` and don't end oki strings; meaties use the measured block advantage; a follow-up that frame traps keeps the turn even after an even or minus button (about 520 strings had been cut there, mostly H dive kicks 0 on block at that height); a landed throw is always result `throw`. Pokes, lights and cancellables name the next move as the follow-up. Every set recomputed.
- Docs: situations.md (turn rules, frame kills, Mermaid), ARCHITECTURE.md and the diagram (structure step), metrics.md / data-model.md regenerated. Hardcoded coaching-folder paths removed from code and docs (`whiff_reach.py` defaults to `paths.REPLAYS`); `paths.py`'s example config no longer carries the player's name and CFN ID.
- Skills: the coaching theory (Theory #2) renamed Structure and Conditioning (set up / cash in) with a "Measured" paragraph; full-review-report and sf6-coach-dualkevin follow.

## 0.2.98 (2026-12-13, projectiles and fireball metrics)
- New analyzer pass `shared_core_projectiles.py`: every object in the capture's projectile log becomes one `projectiles` row: the throwing move (the object's `mMasterActId` is the owner's action ID on the frame it appears), kind (fireball / object / super / unknown), situation, distance, outcome from the object's own contact frame and `hit_st` (hit, blocked, parried, absorbed by Drive Impact / armor, clashed; jumped or whiffed without contact), the defender's first response and how early (`react_frames`, `react_gap`), the thrower's next action, who was hit first in 2 s and the net damage.
- `projectile_speeds.py` fits flight per character and action ID from every capture (distance at contact = offset + speed x frames) into `frame_data/projectile_speeds.json`; it sorts travelling fireballs from placed / attached objects and supers (sibling IDs of one move share the kind; hand fixes in the file's `overrides`). Most fireball fits are within 0.03-0.08 squares. `--cache` / `--from-cache` refit without rereading captures.
- 14 Neutral metrics: `fireballs`, `fireball_hit_pct`, `fireball_blocked_pct`, `fireball_parried_pct`, `fireball_jumped_pct`, `fireball_got_hit_pct`, `fireball_reward_per`, and the defender's side `fireballs_faced`, `fireball_faced_hit_pct` / `_jump_pct` / `_punish_pct` / `_parry_pct` / `_di_pct`, `fireball_faced_reward_per`. Only fireballs thrown while the defender was free, only games whose capture has a projectile log.
- `projectile_backfill.py` rebuilds the table and stats from the captures (2026-12-13: 76,087 objects in 5,412 games).
- Reads `projectile_pos` (capture v3.7, mods repo) for measured flight when present.
- ARCHITECTURE.md, the architecture diagram, metrics.md, data-model.md and the shared-core capture-data reference updated.
- Bundled `mods/autorun/capture_replay.lua` updated to v3.7 (projectile positions; empty work slots skipped, field names cached).

## 0.2.97 (2026-12-13, pokes safe on block, hand-set pokes)
- Pokes must be safe on block: a sweep (2HK) or an uncancellable medium / heavy at -10 or worse on block (wiki) is class `other`, not a poke (`shared_core_turns.UNSAFE_POKE`).
- Hand overrides per character in `frame_data/<char>.json` `poke_class` win over the rule: Cammy 5MP / 5MK / 5HK poke, 2HP other; Ken 5HK / 5MK poke. sf6-character-notes lists their pokes.
- situations.md (diagram and definitions), ARCHITECTURE.md and sf6-coach-shog updated.

## 0.2.96 (2026-12-13, lights and cancellable normals split from pokes)
- Neutral presses split by class (`pokes.class`): pokes are mediums and heavies that can't be cancelled; lights and cancellable normals are their own classes, with metric families `neutral_light_*` and `neutral_cancellable_*`.
- `cancel_measure.py`: measures which normals each character cancels from combo routes (Drive Rush cancel, special or super after the button) into `frame_data/<char>.json` `cancel`; `shared_core_turns.cancellable()` reads it (10+ cancels, 5%+ of follow-ups).
- situations.md, ARCHITECTURE.md, sf6-coach-shog and the capture-data reference updated; metrics.md and data-model.md regenerated.

## 0.2.95 (2026-12-13, pokes, pressure in medium reach, situations doc)
- Pokes: `shared_core_turns.pokes` records every ground normal pressed in neutral outside an oki or pressure string, with result, distance, reward (net damage in the next 2 s) and the follow-up after a blocked / whiffed poke. Table `pokes`; metrics `poke_hit_pct`, `poke_got_hit_pct`, `poke_whiff_pct`, `poke_reward_per`; `turns_backfill.py` fills it.
- Pressure strings only start when the attacker's longest medium (5MP / 2MP / 5MK / 2MK reach from `frame_data`) would reach as the defender leaves blockstun; further out, the blocked button is a neutral poke.
- New `docs/situations.md`: definitions and Mermaid diagrams of neutral, pokes, pressure and oki, the string rules and the hit situation label; linked from ARCHITECTURE.md, the diagram, sf6-coach-shog and the capture-data reference. metrics.md and data-model.md regenerated.

## 0.2.94 (2026-12-13, pressure strings, oki approach fix)
- Pressure strings: `shared_core_turns.pressure_strings` walks the attacker's string from a button blocked in neutral (or the Drive Rush / dash into it), press by press, with the same turn-end rules as oki (shared helper `_walk`). Table `pressure_strings`; metrics `pressure_frame_trap_pct`, `pressure_gapped_pct`, `pressure_frame_trap_hit_pct`, `pressure_string_damage_per`; `turns_backfill.py` fills it.
- Oki strings: a Drive Rush or dash into the next press is an `approach` row instead of ending the string; a button after a Drive Rush gets +4 and, after a Drive Rush cancel, is judged against the blocked press before it.
- sf6-coach-shog: pressure strings and the approach rule. ARCHITECTURE.md, the diagram, metrics.md and data-model.md updated.

## 0.2.93 (2026-12-13, oki strings, frame-aware defense, super unspent)
- New `shared_core_turns.py`: oki strings (the attacker's whole string on each wake-up, press by press; the turn ends on a blocked non-plus button or the third light; each follow-up judged as frame trap / blockstring / gapped / throw, with what came after) and after-block decisions (every exit from blockstun: the move blocked, measured and wiki advantage, plus / minus, the defender's action and result; Structure note #4). Tables `oki_strings`, `after_block`; metrics `oki_frame_trap_pct`, `oki_gapped_pct`, `oki_frame_trap_hit_pct`, `oki_string_damage_per`, `press_into_plus_pct`, `press_into_plus_hit_pct`, `press_after_minus_pct`, `press_after_minus_won_pct`. Backfill: `turns_backfill.py`.
- `lethal_check.py`: `lethal_chances.super_unspent` (the killing route spends a super, the route taken spent none) and metrics `lethal_super_unspent`, `lethal_missed_burnout`.
- sf6-coach-shog: the oki string definition; Structure note #4 points at the new stats. ARCHITECTURE.md, the diagram, metrics.md and data-model.md updated.

## 0.2.92 (2026-12-12, cli fix)
- cli.py: removed a local `import argparse` in `report evidence` that made `review meta` and other argparse commands fail with UnboundLocalError.

## 0.2.91 (2026-12-12, name scrub)
- Replaced the player's real name with "shog" everywhere in the repo (comments, docs, changelog).

## 0.2.90 (2026-12-12, code sync command)
- Bundled tools: `cli.py code changed | sync | check` for copying tool code to the repos anonymized.

## 0.2.89 (2026-12-12, reversals against oki)
- sf6-coach-shog: bait wake-up reversals when they're a habit or the moment matters; otherwise keep the oki going.

## 0.2.88 (2026-12-12, Blanka-chan dolls and oki frame data)
- Bundled tools: Blanka-chan doll setups from the projectile log (`shared_core_doll.py`, `doll_setups`, `doll_backfill.py`; run `db migrate`). Oki report section shows startup / block advantage and doll rows. Skills: oki plus-on-block and frame-trap rules, Blanka doll note.

## 0.2.87 (2026-12-12, whiff punishes without throws)
- Skills and bundled tools: whiff punishes count ground normals only; whiffed throw techs punished (shimmies) and whiffed throws punished are their own stats next to the throw stats (`throw_kind`, run `db migrate` then `defense_backfill.py`). mr-band report format and coaching sections (`report evidence`). New band-gaps files.

## 0.2.86 (2026-12-11, CFN-first lookups)
- Skills and bundled tools: opponents are looked up by CFN ID first; `history` reports `opp_lookup`. ARCHITECTURE.md rule 7. quick-review-report path fix.

## 0.2.85 (2026-12-11, punish windows fix)
- Bundled tools: block punish windows follow a move into mixed-case recovery parts (Guile's Flash Kick) and a super's `MISS` recovery; rerun `punish_backfill.py` on existing sets.

## 0.2.84 (2026-12-11, capture queue)
- Bundled tools: capture queue (`capture_queue` table, `cli.py wanted add | status | next | sync | drop`); `batch_record.py` syncs it after each run.
- pull-buckler-replays, batch-record-replays: queue lists and record from the queue.

## 0.2.83 (2026-12-10, Drive Impact metrics)
- Bundled tools: Drive Impact metrics (pressed, landed %, got-hit %, net damage per Drive Impact, reactions), migration `0003_drive_impact`, full move usage in the analyzer report, report group filters `exclude_player` / `notable: false`.
- sf6-mr-band-coaching: anti-air consistency and the won vs lost section.

## 0.2.82 (2026-12-10, set start MR fix)
- Bundled tools: `shared_core_db.mr_changes` fills the opponent's start MR for every set; migration `0002_set_start_mr` refills it.
- sf6-mr-band-coaching: 2026-12-10 recount and numbers.

## 0.2.81 (2026-12-10, band note)
- sf6-mr-band-coaching: close punish rates before the punish fix are too low; band recount pending.

## 0.2.80 (2026-12-10, punish windows, report formats)
- New skill `shotokan-report`: reusable report formats (player, mr-band, character, head-to-head, progress, session, matchups, free) built from a JSON spec; references `specs.md` and `formats.md`.
- Bundled tools: report formats, comparison groups and the `bands` / `roster` / `h2h` / `matchups` sections in `shotokan/reports`; `cli.py report rebuild`; the analyzer's block punish windows now follow a move into its landing (punishes on a DP's landing count); `punish_backfill.py`; ARCHITECTURE.md and diagram.

## 0.2.79 (2026-12-10, rankings feed in the docs)
- Bundled ARCHITECTURE.md and diagram show the Buckler rankings feed and the `buckler_rankings` MCP tool.

## 0.2.78 (2026-12-10, skills sync)
- Every bundled skill brought up to date (sf6-coach-shog structure notes #4-#9, sf6-character-notes, shared-core-review's naming rule and more), anonymized the same way throughout.
- New skills: `sf6-mr-band-coaching` (with its band tables) and `pull-buckler-replays`.
- Bundled tools: `shotokan/skills.py` and `cli.py skills check|export`; ARCHITECTURE.md rule 10 and the diagram.

## 0.2.77 (2026-12-10, architecture docs)
- Bundled `tools/docs/architecture-diagram.md` (Mermaid diagrams) and the updated ARCHITECTURE.md (rule 9: docs and diagram change with every addition).
- `scripts/sync_bundled.sh` now copies `tools/shotokan/` and `tools/docs/` (it copied only top-level scripts, so a sync would have dropped the package).
- README points to the architecture docs and `cli.py`.

## 0.2.76 (2026-12-10, one shotokan package)
- Bundled tools gain the `shotokan` package and one command line, `tools/cli.py` (`py tools/cli.py help`); how the parts fit: `tools/docs/ARCHITECTURE.md`.
- One schema (`shotokan/store/schema.sql`) with table layers and numbered migrations (0001: stored per-set `rounds` counter); scripts call `store.ensure()` instead of creating tables.
- Metrics registry (`shotokan/metrics.py`), copied into sf6.db `metric_defs`; counts per round, rates pooled; `mr_band_gaps.py` reads it.
- One ingest pipeline; review-folder steps and batch Quick reviews as commands; review layer exported to files on every ingest.
- Captures from more than one PC: `batch_record.py` writes `<ID>.meta.json` sidecars (no results), `bundle export` / `inbox import`.
- Modular reports (`report build spec.json`).
- Skills: shared-core-review, full-review-report and batch-record-replays point to the new commands.

## 0.2.75 (2026-12-10, box libraries)
- Box libraries (`frame_data/<char>_boxes.json`, from box_probe.lua in Training Mode) for Manon, Kimberly, Juri, Ryu (now complete, was dummy hurtboxes only), Terry and Chun-Li, plus dummy hurtboxes for Marisa and E. Honda. The whiff step uses them when both characters have one; rerunning it moved punished whiffs that contact reach called out of reach back into reach (e.g. Ryu 138 to 69, Terry 105 to 46). Juri and Chun-Li have separate neutral- and forward-jump HK animations (ATK_8HK / ATK_9HK).

## 0.2.74 (2026-12-10, character baselines recount)
- sf6-character-notes: per-character baselines recounted over 19,890 rounds; E. Honda, Rashid and Marisa now have real samples; fast Drive Rush numbers updated.

## 0.2.73 (2026-12-09, anti-air strength, round openers)
- sf6-coach-shog: "Pick the anti-air strength" rule. replay-review-prediction: round starts as a prediction input (the MCP's `round_openers`).

## 0.2.72 (2026-12-09, special strength from inputs, Blanka rolls)
- `shared_core_analyze.py`: special strengths (L / M / H) come from the capture's input log: the last new button press in the 10 frames before the special starts. Animation names reuse one animation for several strengths, so name-based strengths were often wrong or missing. OD still comes from the 2-bar Drive drop. `SF6_NO_INPUT_STRENGTH=1` turns it off.
- `shared_core_analyze.py`: Blanka roll loops take the name of the roll that started them; `BST_ROLLING` is the real Backstep Rolling.
- `shared-core-capture-data.md`: input bits rechecked, special strength rules, counting anti-airs by strength.
- `shared_core_db.py`: a player's name only follows the newest set ingested, so re-ingesting an old set no longer brings back a name the player has since changed.
- `quick_review_reads.py --set` with several sets: each set uses its own focus player (it used the first set's for the whole batch, which wrote reads, habits and spectra under the wrong player or failed the batch), and players' earlier names map to their ids (captures can carry a renamed player's old name).

## 0.2.71 (2026-12-08, style labels, lone fireball / Drive Impact)
- `lethal_check.py`: a lone fireball or a lone Drive Impact is never a missed lethal.
- Style labels renamed (spectra.py and the spectra reference): Loose spender, Volume presser, Quiet, Cautious, Early parrier, Early presser, Cornered advancer, Pushed back.

## 0.2.70 (2026-12-08, thanks)
- README: a thank-you note from .shog, who made SHOTOKAN (AZFGC training partners, Newbie Fight Club beta testers, E.X. Dojo).

## 0.2.69 (2026-12-08, lethal check: super routes, missed confirms)
- Lethal check offers super routes: super-ending routes rarely repeat exactly, so `combo_library.py` adds a `composed` section: each seen route without a super plus a super the character has gone into from its last move 2+ times, its damage the route's median plus the super's measured added damage (from the same combos with and without it, by combo length). `lethal_check.py` reads it.
- Super levels read for every analyzer label (`super_level()`): SA1-3, Critical Art / CA_HIT / CAA, Super Lv1 / Super 01 / Super 2_KATAYOKU / Super LV3 and "(level 2 super)". Before, the odd labels counted as needing no super, and CA_HIT / CAA skipped the 25%-life Critical Art rule (shared `CA_RE`).
- Missed lethals split (`lethal_chances.miss_kind`, set_stats `lethal_missed_confirm` / `lethal_wrong_route`): a **missed confirm** is one button (not a light or 2MK) that hit with nothing after it; a **wrong route** is a combo that went another way. A lone light, like a lone 2MK, is never a missed lethal.
- Combo libraries (`combos/*.json`) rebuilt from every reviewed set.

## 0.2.68 (2026-12-08, archetypes v2)
- `player_archetype.py` v2: 10+ sets per player + character; each behaviour measured against the character's and the MR band's average (band offset shrunk n / (n + 10) pools); signatures on reliable, non-overlapping behaviours (Rushdown / Observer and Counter-puncher / Wall as the two ends of one axis each; Wall drops throw techs); Grappler only for characters with a command grab, **Throw-heavy** otherwise; the label is the winner across 100 resamples of the player's sets, with a runner-up that wins 20%+ kept as `secondary` ("A / B"). Fixes forward jumps, which never matched a capture move name and were 0 for everyone.
- Set styles v2 (`quick_review_reads.py`, `archetype_calibrate.py`): Fundamentalist now comes from few whiffs per decision press and the anti-air rate (with aggression between the 30th and 60th percentile) instead of counter hits, which mostly recorded who won; Defensive is checked before Fundamentalist. Calibration adds `whiff_rate` / `aa_rate` deciles and a `fundamentals` cut.
- `shared-core-player-spectra.md`: set style and player archetype definitions for v2.

## 0.2.67 (2026-12-08, coaching rules: throws, pump fake)
- `sf6-coach-shog`: two new coaching rules.
    - **Explain why throws work:** when telling a player to throw more, explain both jobs of the throw: the damage, and that it makes opponents tech, challenge, backdash or jump, each beaten by a timed strike that does more than the throw. That is how the throw opens them up.
    - **Fireballs at jump range, pump fake first:** when a fireball keeps getting jumped at mid range, suggest showing its crouch (a crouching jab or a short crouch) without throwing it, to draw the jump and anti-air it.

## 0.2.66 (2026-12-06, thrown-victim labels)
- Thrown victims: while a character is held or thrown, the capture runs the thrower's animation IDs on them, which the victim's move table misnamed (Manon's command grab showed Cammy "in Cannon Spike"). The analyzer now looks back up to 300 frames to before the grab and reports what the victim was doing (`victim_move`, report.md "victim was"), with basic states in plain words (crouching, standing, walking forward / back, dashing forward, back dashing, jumping / landing, getting up). Earlier sets keep the old label until they are re-analyzed.

## 0.2.65 (2026-12-05, hitbox and hurtbox libraries)
- New `tools/box_library.py`: turns `box_probe.lua` training-mode logs into per-character box libraries, `tools/frame_data/<char>_boxes.json`: for every action ID and action frame, the hitboxes, hurtboxes and throw boxes relative to the character's centre (forward = facing), plus per move the active frames, reach, forward travel and reach from where the move started (when the probe's frames 0..active are one attempt), and the hurtbox front while active. Libraries included: Cammy, Mai, Luke (Ryu: idle and crouch hurtboxes only).
- Whiff punishes (`shared_core_whiffs.py`): when both characters have a box library, a button reaches when its hitbox front (from where it started) plus the whiffer's hurtbox front on the frame the hit would arrive covers the distance, for any press from 15 frames after the whiffed move started (a reaction) to the end of the window. A limb still out early in recovery counts, a retracted one doesn't. Other matchups keep the contact-based reach. On 42 stored Cammy / Mai / Luke sets, whiffs that were punished but called out of reach went from 36 to 3, and chances from 171 to 307.
- Box reach checked against contact distances in replays: within 0.05 units on 10 of 12 ground normals for Cammy and Mai.

## 0.2.64 (2026-12-05, distances in training-room squares)
- report.md states every distance in training-room squares (capture units / 2; 1.5 units = 0.75 squares): block punish windows and their close / mid cut-offs, whiff punishes and the edge step, jump-ins, neutral skips and knockdown corner distance. Stored data stays in capture units.
- Corner zone described as within 0.75 training-room squares of the wall (quick-review-report, shared-core-player-spectra).

## 0.2.63 (2026-12-05, README)
- README: removed the reference to E.X. Dojo.

## 0.2.62 (2026-12-04, walking-direction damage lenses)
- Damage lens "Walked in" split by the victim's movement just before the hit: Walked in (forward only), Hit walking back, Hit standing still, Thrown walking forward (likely a mistimed shimmy or walk-up), Thrown walking back, Thrown standing still. For throws the analyzer looks back to the frame before the grab.
- lens_backfill.py: new `--from LENS` option (with `--overwrite`, only replaces hits whose stored lens is LENS).
- Habit wording and labels for the new lenses in quick_review_reads.py, ranked_build.py, profiles_from_db.py and overview_from_db.py.

## 0.2.61 (2026-12-04)
- Bundled shared_core_db.py: `rename` command for display names that ingests keep. Bundled drc_breakeven.json rerun on 3,273 cancels.

## 0.2.60 (2026-12-04)
- Bundled capture_replay.lua v3.6 records counter hit / punish counter flags per hit; the bundled analyzer reads them (falls back to the estimate on older captures).

## 2026-12-04 (0.2.59: 2MK Drive Rush cancel efficiency, Buckler tabs)
- 2MK Drive Rush cancel combo rate (2026-12-04): the analyzer's Drive efficiency section prints each player's 2MK Drive Rush cancels (combo / pressure / whiff), the share that became a combo, and the character's break-even rate from the new tools/drc_breakeven.json (15 characters with a cancellable 2MK; break-even at the damage a Drive bar buys for that character, and with a 1.5x Drive margin). sf6-drive-efficiency and quick-review-report read it.
- buckler_replays.py: --type custom_room and --type battle_hub read Buckler's Custom Room and Battle Hub tabs (each keeps its own last 100), like --type ranked.

## 2026-12-04 (0.2.58: movement spectra, style labels)
- Movement spectra (shog, 2026-12-04): shared_core_movement.py counts neutral movement in each capture (steps, direction changes, long stretches, forward / back walking, crouching, forward and back dashes, raw Drive Rushes, space gained); behavior.py adds the counts to beh_cache.json (keys mv_*). spectra.py adds five movement spectra (Footwork rhythm: Stutter-stepper / Glider; Direction: Advancer / Retreater; Neutral posture: Crouched / Upright; Gap-closing: Walks in / Dashes or rushes in; Escape: Holds ground / Back-dasher; 15+ s of neutral needed) and Press value (damage per decision press). Initiative now counts only the share of neutral exchanges started (forward walking moved to Direction). All calibrated against character averages; every set re-scored.
- Style labels: spectra.style_labels() names pairs of spectra when both lean clearly (1-2 or 4-5): Converter / Leaky spender / Banker / Hoarder, Bully / Spammer / Observer-sniper / Passive, Gambler / Grinder / Reversal gambler / Gun-shy, Parry-masher / Masher / Reader / Holder, Throw-looper / Shimmy player / Plus-frame presser / Stagger player, Herder / Walks into trouble / Controller / Pushed, Neutral skipper / Air-skipper / Rusher / Footsie player, Slippery / Fencer / Bailer / Planted; Balanced with the strongest lean when none; the tell "Rarely crouches" at Neutral posture 5. Player reads carry them as style_labels.
- shared_core_analyze.py: removed the hand-entered base-damage table (base_damage.json has the full roster and replaced it anyway); a missing base_damage.json now prints a warning, since counter hits can't be detected without it.
- shared-core-player-spectra.md: the new spectra, the Initiative change, style labels and the new reviewer-override keys.

## 2026-12-04 (0.2.57: coaching rules, button groupings)
- sf6-coach-shog: new coaching rules. Long-range jabs are usually feints (Footsies Handbook Element 04) and only a problem when they get the player hit. Neutral and button-economy sections check the Footsies Handbook situations against the data. Button advice explains how and why a button works, with capture evidence, and groups buttons by use case. Anti-airs are judged only on real anti-air moves (DPs, air-invincible specials, anti-air normals; pokes that catch jumps get credit but aren't failed anti-airs). Consistency comes first, then the higher-reward anti-air (usually the DP and its super cancel) from about a 40-45% anti-air rate.
- sf6-character-notes: confirmed button groupings by use case for Cammy and Ryu; Ryu notes that spaced 5MK is fine at -4 and that 5LK is a good poke but not Ryu's longest normal.

## 2026-12-03 (0.2.56: lethal links)
- lethal_check.py: a suggested lethal route must have links the combo's start allows. Each route needs a clean hit, a counter hit (+2), a punish counter (+4) or a Drive Rush / meaty start, from the first link's frame data, the known links and what the library has seen button > DRC > button openings land from; a hit right after a raw Drive Rush or perfect parry, or on okizeme, counts as Drive Rush / meaty. Cammy 5LP > 5HP (punish counter only) is no longer offered on counter hits. Across 766 sets: 719 missed lethals (from 741), 22 suggestions dropped and 21 swapped for a route that links.

## 2026-12-03 (0.2.55: spectra v2)
- Spectra v2 (Phase 2 of archetypes v2): four new spectra, Neutral (Grounded / Airborne, jumps), Offense mix (Strikes / Throws), Defense method (Blocks / Parries) and Button economy (Patient / Busy, decision presses); every spectrum except the set-only ones is scored against the player's character (spectra_calibrate.py stores character means in settings spectra_char_means); Variety now measures spread within a kind of choice (which button after blocking, which non-risky wake-up option); Composure, Adaptability and Variety are set-only. spectra_backfill.py always refreshes the computed spectra in hand-written reads.
- Set styles keep the name Fundamentalist (the player archetype is Footsies Enjoyer); quick_review_reads.py and archetype_calibrate.py.
- shared-core-player-spectra.md: the new spectra, character baselines, set-only axes, override keys and set-style naming.

## 2026-12-03 (0.2.54: story defaults)
- Bundled shared_core_db.py: story rows missing `scope`, `rank` or `confidence` get defaults at ingest, so the site's Top highs / lows can't come up empty.

## 2026-12-03 (capture extras)
- capture_extras.py (new): per-press outcomes (press_outcomes) and fireball Drive Rushes (fireball_rushes) stored in sf6.db from the captures, incremental (capture_extras_done), so the site and its MCP server can use them without the captures. Runs for the set at every ingest (shared_core_db.py); --all backfills.
- Plugin 0.2.53.

## 2026-12-03 (player archetypes)
- player_archetype.py (new): one archetype per player per character from 5+ sets (Rushdown, Footsies Enjoyer, Space controller, Counter-puncher, Observer, Wall, Maniac, Zoner, Grappler, Balanced), each behaviour measured against the character's own average; table player_archetypes, reviewer's call in player_archetype_override (--override). Runs at every ingest (shared_core_db.py).
- Set styles: the per-set read's Fundamentalist is now Footsies Enjoyer (quick_review_reads.py, archetype_calibrate.py).
- shared-core-player-spectra.md: set styles vs player archetypes, the override command, and Composure / Adaptability read per set.
- Plugin 0.2.52.

## 2026-12-03 (REFramework link)
- README, shotokan-setup skill and batch/README link REFramework for SF6 on Nexus Mods (https://www.nexusmods.com/streetfighter6/mods/73). Plugin 0.2.51.

## 2026-12-02 (stuns and wall splats at the wall)
- character_combos.py: stun and wall-splat Drive Impact combos are one list (`at_wall`), with no midscreen / corner split: a stun needs a wall splat with no Drive left.

## 2026-12-02 (stuns, Drive Impact section, DRC links)
- capture_replay.lua (claude-brain mods): records `dizzy` per player (the game's stun flag, piyo_now_flag).
- shared_core_analyze.py / shared_core_db.py / combo_routes_backfill.py: combo_routes.stun, the victim dizzy at the first hit (the dizzy flag, or in older captures the dizzy-loop action 353 after the 293 / 294 guard break); stun_backfill.py fills it.
- combo_efficiency.py: rows carry `stun` and `victim_state`.
- character_combos.py: a `drive_impact` section (after a stun / crumple / wall splat / other Drive Impact hits), kept out of the main and jump-in lists; button > DRC > button openings need what they've been landed on (DRC_REQ: natural only with clean-hit uses), e.g. Cammy 5LK > DRC > 5MP needs a counter hit.

## 2026-12-02 (jump-in combos)
- character_combos.py: combos that start with a jump attack (jump normals, air specials such as dive kicks) get their own `jump` section (most-used lists and the lethal grid, with jump buttons as light / medium / heavy starters) and stay out of the main lists; lethal_source keeps jump-ins (flagged `jump`).

## 2026-12-02 (lethal: spend everything)
- character_combos.py: `lethal` is now a grid of super level (SA1, SA2, SA3 / CA) x Drive spend (2 DRCs, 5 Drive, 6 Drive): the most damaging route from a light, a medium and a heavy ground normal, with normal-hit and punish-counter damage; routes needing a punish counter or Drive Rush are tagged, counter-hit-only routes left out; corner entries only when they beat midscreen. Same grid for the install and flame stock sections. The earlier per-budget tables are kept as `lethal_budget` for reports.

## 2026-12-02 (most-used combos, install routes)
- shared_core_analyze.py / shared_core_db.py / combo_routes_backfill.py: combo_routes.install, the attacker's level 2 install or mode (capture buff = style_timer) running at the first hit; install_backfill.py fills it from the captures.
- combo_efficiency.py: rows carry `install`.
- character_combos.py: `common` lists for the site: per position (midscreen / corner only) and category (clean hit, counter hit, punish counter / Drive Rush), the 5 most-used starters and their 2-3 most-used routes (3+ hits, 2+ uses, first link workable), special L / M / H starters merged, a crouch-safe route added when everything shown is standing only. Install combos get their own `install` section (common + lethal) and stay out of the main lists; Mai's stock section gets `common` too. Lethal building moved into lethal_from(). Efficiency data is still built for reports.

## 2026-12-02 (flame stock routes apart)
- character_combos.py: routes that spend Mai's flame stocks (Homura) go in their own `stocks` section (efficient and lethal, midscreen and corner only), shown only when they beat the starter's best route without stocks; lethal stock rows are split by stock count and each extra stock has to add damage. The main tables use routes without stocks. Rows carry `stocks`. Built to take other character states (Denjin, drinks, poison...) once captured.

## 2026-12-02 (corner only routes, lethal rows)
- character_combos.py: corner tables keep only routes that differ from the same starter's midscreen route (efficient, Drive Rush) or, for lethal, do more damage than the midscreen route in the same budget and super row. Lethal rows keep the most damaging route per starter for each budget (not the cheapest); a counter-hit or punish-counter route is dropped when a clean-hit route in the same row does as much on that hit.

## 2026-12-02 (crouch alternatives, corner-only out of midscreen)
- character_combos.py: when a starter's best route is standing only, its best route that also works on crouchers is listed too (`crouch_alt`); rows are split by standing-only, so a starter that forces stand gets its own row; corner-only routes never show in midscreen or own-corner tables.

## 2026-12-02 (standing only from the wiki)
- frame_data/<char>.json: new `stand` table for all 32 characters from the wiki Notes: moves that whiff on crouching opponents (`whiffs_crouch`, and `whiffs_crouch_partly` when only some active frames or a later hit do) and moves that force stand on hit (`forces_stand`). Mai gets the Ryuuenbu alias.
- combo_efficiency.py: `standing_only` is worked out per route: a move that whiffs on crouchers with nothing earlier in the route forcing stand (replaces the hand-written STANDING list; Mai 5HK doesn't whiff on crouchers, H Ryuuenbu does; Cammy 2HP > 4HK works on crouchers). New helpers `step_input` (route step -> wiki input) and `frame_file`.

## 2026-12-02 (corner-only enders)
- character_combos.py: CORNER_ONLY marks enders that need the opponent at the wall (Cammy 4HK > Spiral Arrow (L) > Cannon Spike); routes with one are tagged `corner_only`, kept in midscreen tables only when they reached the wall in half or more of their uses, and left out of the midscreen lethal tables.

## 2026-12-02 (Drive Rush combos)
- character_combos.py: new `drive_rush` section, the best button > DRC route per starter (one DRC, no super or OD; often the easiest combo to land), pooled over every use with counter-hit uses converted back to clean-hit damage, and `vs_free` against the best meterless route. Routes with a DRC after a normal the wiki lists as not special-cancelable (e.g. Cammy 5HK) are dropped as analyzer mislabels.

## 2026-12-02 (game version)
- buckler_replays.py: the --json battle log keeps each replay's `battle_version` (Buckler's battle/balance version, e.g. 20005000).
- shared_core_db.py: games get `battle_version`, filled at ingest from META `battle_versions`, else the saved battle logs (batch/*_replays.json), else the game's earlier value; lets stats be split by patch.

## 2026-12-02 (lethal start types, per-character Drive value)
- character_combos.py: lethal routes come from clean hits, counter hits and punish counters, split by what the start needs (clean-hit, counter-hit or punish counter / Drive Rush starts, from the first link's frame data); clean-hit routes also carry their counter / punish-counter damage, using +20% of the starter's wiki damage (sf6.db: identical routes do 1.2x on both). Efficient routes fall back to 2 uses, then 1, when a starter has none with 3 (flagged few_uses).
- combo_efficiency.py: Drive and super are priced per character (each character's own fit, blended toward the all-character value by sample size; calibration per_char); MIN_USES is a setting.

## 2026-12-02 (character combo sheets)
- character_combos.py (new): per-character combo sheets for the site's Characters section, written to sf6.db `character_combos`: the most efficient route per common starter by position and start condition (clean hit, counter hit, punish counter / Drive Rush), side-switch utility routes, and lethal routes by Drive budget with and without super; starters that share a route are grouped.

## 2026-12-02 (combo link check from wiki frame data)
- frame_data/<char>.json: new `hit` table for all 32 characters (wiki startup, hit advantage, knockdown, cancel for ground normals; pulled 2026-12-01).
- combo_efficiency.py: `link_need` checks each route's first link: hit advantage at least the next button's startup is natural, 1-2 frames short needs a counter hit, 3-4 a punish counter or Drive Rush. Chains, target combos and special / super cancels count as natural. REQUIRES still holds hand overrides.

## 2026-12-01 (Mai 2MP link)
- combo_efficiency.py: Mai 2MP > 5HP needs a punish counter, meaty or Drive Rush 2MP (2MP is +5 on hit).

## 2026-12-01 (combo utility flags)
- shared_core_analyze.py: combos also store `side_switch` (the players swapped sides); `carry_backfill.py` fills it.
- combo_efficiency.py: a third position, "own corner" (the attacker within 2.5 of their own wall), so corner-escape routes are ranked where they matter; route rows carry `side_switch` (% of uses) and `low_starter` (2LK / 2MK / 2HK): utility the score doesn't measure, flagged instead (a low hits players who stand or walk back).

## 2026-12-01 (combo carry and efficiency; command grabs are throws)
- shared_core_analyze.py: each combo stores `back_dist_start` / `back_dist_end` (the victim's distance to the wall behind them, away from the attacker) and `carry` (start minus end). `corner_dist` measures to the nearest wall, so a combo that switched sides read as negative carry. New sf6.db combo_routes columns (added on connect); `carry_backfill.py DB` fills them for older sets by re-running the analyzer.
- combo_efficiency.py (new): scores every non-lethal combo on damage, corner carry and oki in damage-equivalents calibrated from sf6.db (Drive bar, super bar, position and knockdown values), charges the Drive and super spent, and builds a route table per character, start condition (natural clean hit, counter hit, punish counter, Drive Rush / meaty, jump-in), position and route, with each route's requirement (weakest condition it works from, plus known links) and a standing-only flag, and `spend_eff` against the best meterless route. Routes need 3+ hits (DR / DRC steps don't count): 2-hit routes are often dropped combos.
- shared_core_analyze.py: a hit whose victim is held (state HOLD) counts as a throw (`is_grab_hold`): Screw Piledriver, Siberian Express, Bolshoi Storm Buster, Power Bomb and other command grabs were filed as clean hits. Counter-throws and cinematic strike supers stay as they were.
- lens_backfill.py `--overwrite`: also updates `hit_kind` to throw for command grabs and recounts the `throws` stat.

## 2026-12-01 (story rows)
- full-review-report: the `story` dataset spells out the fields the set page needs (`scope`, `rank`, `confidence`, `change`) and the allowed categories (Neutral, Offense, Defense, Resources, Player reads / profile). Full reviews from 2026-11-30 on were written without them, so Top highs / Top lows and All findings by category came up empty for those sets.

## 2026-12-01 (neutral skips, Critical Art in the lethal check, Mai stock fix)
- Neutral skips (new): shared_core_antiair.py `NEUTRAL_SKIP` lists moves that cover the distance in one go and skip footsies (Yoga Teleport, Dragonlash Kick, Quick Spin Knuckle, Hooligan Combination, Demon Raid, Somersault Skull Diver, Kill Rush). A jump that turns into an air teleport is no longer a jump-in. shared_core_analyze.py gives hits set up by one (within 1.5 s, nothing in between) the lens "Neutral skip" and lists every use in report.md ("Neutral skips": hit / blocked / punished / nothing). The new lens is mapped in quick_review_reads.py, ranked_build.py, sf6db_export.py, overview_from_db.py, profiles_from_db.py and the sf6-review-dashboard lens list.
- lens_backfill.py: `--overwrite` re-reads games and replaces lenses that changed (not only missing ones).
- Lethal check: routes labelled "Critical Art" (not only "CA") are recognised; combo_library.py now charges them 3 super bars (they were free). Critical Art routes are offered only when the attacker was at 25% life or less (2,500) before the combo: the analyzer stores `attacker_hp_before` (combo_routes, added to existing databases on the next connect); attacker_hp_backfill.py (new) fills it for older sets. combo_routes_backfill.py writes the new column. Libraries rebuilt.
- mai_stocks.py: `is_powered(a, prev, state)` needs the action state SPECIAL; the same IDs show up as HOLD when Mai is grabbed (1018-1021, 1057-1061), which were counted as powered uses at 0 stocks. 829 powered uses on 343 Mai sides, none at 0 stocks.

## 2026-12-01 (0.2.30: Mai flame stock fixes)
- Bundled mai_stocks.py: OD fan counted, missing powered Ryuuenjin (1058 / 1060) and Shinobi Bachi (1018 / 1019 / 1021) IDs added, 1056 > 1058 / 1060 treated as plain; `is_powered`. Analyzer: "(Homura)" tags use it, and `stocks_before` counts the stock of an opening powered special.

## 2026-12-01 (0.2.29: Mai flame stocks)
- Bundled mai_stocks.py (new): Mai's flame stocks from action IDs. Analyzer tags powered specials "(Homura)" in combo routes and stores `combo_routes.stocks_before`; combo_library.py adds `stocks` per route; lethal_check.py only offers stock routes when Mai had the stocks.

## 2026-11-30 (0.2.28: route oki)
- Bundled combo_library.py: each route carries `oki` (the advantage it leaves when it doesn't kill). lethal_check.py: `lethal_chances.lethal_route_oki`.

## 0.2.27 (2026-11-30): docs for combo routes, lethal check, burnouts
- README: combo routes, route libraries and the lethal check; the burnout and routes backfills.
- shared-core-review: burnout rule (killing super, end of game) and the lethals rule; `shared-core-capture-data.md`: the per-combo route fields and the burnout rule.

## 0.2.26 (2026-11-30): lethal check
- Bundled tools: New `lethal_check.py` (also run at ingest): for each combo, the cheapest route from the character's library (`tools/combos/<char>.json`) that would have killed with the attacker's Drive, super, position and range at the first hit. Writes table `lethal_chances` (missed lethals with the route that would have killed, confidence 'seen killing' or 'likely') and set_stats `lethal_chances` / `lethals_converted`. A lone cancelable 2MK isn't counted; Critical Art routes are left out.
- Bundled tools: `combo_routes.dist_start` (players' distance at the first hit); the libraries record each route's `max_dist`, and the lethal check only offers routes inside that range.
- quick-review-report: report "lethals converted N of M" and each missed lethal.

## 0.2.25 (2026-11-30): combo route filter
- Bundled tools: Combo routes keep a move only if one of the combo's hits lands during it (moves that whiffed inside the combo window are dropped); a Drive Rush after the last hit is dropped. `combo_library.py --all` builds every character.

## 0.2.24 (2026-11-30): burnouts, combo routes
- Bundled tools: Analyzer: a burnout still running when the capture ends is now recorded (it was dropped before, so many burnouts in a game's last round went uncounted).
- Bundled tools: Analyzer: the lethal-burnout rule counts a super's cinematic hold (HOLD) as still in the combo and waits up to 15 s, so combos ending in a super that killed are no longer counted as burnouts.
- Analyzer + `shared_core_db.py`: new `combo_routes` table, one row per combo: the route (DR = 1-bar Drive Rush from a Drive Parry, DRC = Drive Rush cancel, "DRC (burnout)" when it drains the gauge), Drive and super before, the victim's life before and after, whether it killed, and the starting corner distance.
- Bundled tools: New `burnout_backfill.py` (adds missed end-of-game burnouts; `--relabel` re-judges existing ones with the new lethal rule), `combo_routes_backfill.py` (routes for sets ingested earlier) and `combo_library.py` (builds `tools/combos/<char>.json`, a per-character route library with the Drive and super each route needs, for missed-lethal checks).

## 0.2.23 (2026-11-30): jump shimmy
- `sf6-coach-shog` (example coaching rules): the **jump shimmy**, a jump-in over the defender's throw tech that counter-hits the whiffed tech, and its answer (stop teching there, anti-air).

## 0.2.22 (2026-11-30): move names, character spellings
- Bundled tools: wiki names for moves that read as raw codes (E. Honda, Zangief, Lily, C. Viper, Chun-Li, Ed, Kimberly, Marisa, Guile, Yasmine, plus JP and Manon); `_Ex` read as OD; `shared_core_db.py char_key()` so history lookups accept Buckler's spellings ("Edmond Honda", "A.K.I.", "C. Viper", "M. Bison").

## 0.2.21 (2026-11-28): Buckler Ranked tab, UTF-8 IDs files
- Bundled tools: `buckler_replays.py --type ranked` reads Buckler's Ranked tab (its own last 100 ranked matches); `batch_record.py` reads IDs files as UTF-8 (BOM allowed).

## 0.2.20 (2026-11-28): short whiffs
- Bundled tools: whiffs record whether they were in reach; new `whiff_short_chances` / `whiff_short_punishes` stats (opponent whiffs too quick to react to, in range, and how many were converted); `defense_backfill.py` fills them.

## 0.2.19 (2026-11-28): lenses for both players
- Bundled tools: the analyzer keeps the damage lens for both players; new `lens_backfill.py` fills it in for sets already in the database.

## 0.2.18 (2026-11-28): E. Honda note
- `sf6-character-notes`: new E. Honda note: with an air throw, air-throw the Butt Slam rather than DP it.
- `shared_core_db.py flag`: `admin` (the site admin) is a flag in use; the site shows it as a "Boss Hog" badge.

## 0.2.17 (2026-11-27): jump-ins and anti-air rate
- Bundled tools: new analyzer step `shared_core_antiair.py` (every jump-in, how it ended, and whether the defender was free to anti-air it; anti-air rate over the free ones), `jump_ins` table and stats in `shared_core_db.py`, new `defense_backfill.py` for sets already in the database.
- quick-review-report: jump-ins and the anti-air rate.
- `shared_core_whiffs.py`: a whiff-punish chance is now strict (15+ frames, punisher free, in reach) even when the whiff was punished, so whiff_punishes / whiff_chances is a real rate; punishes outside a chance keep their reason and are still listed in report.md.

## 0.2.16 (2026-11-27): whiff punishes
- Bundled tools: new analyzer step `shared_core_whiffs.py` (whiffed ground normals and throws, recovery window, distance, punished or missed; a chance needs 15+ frames, the punisher free and in reach), `whiff_windows` table and whiff stats in `shared_core_db.py`, new `whiff_reach.py`; frame data gains startup / active / recovery for all 32 characters and measured button reach.
- quick-review-report, full-review-report: whiff punishes. sf6-coach-shog: whiff punishes need a 15-frame window.

## 0.2.15 (2026-11-27): lean tags
- Bundled tools: generated reads' lean is up to two number-free tags from pool percentiles (Drive Rush pressure, stays grounded, counter-pokes and punishes, throw-heavy and so on).

## 0.2.14 (2026-11-27): Cash-in spectrum, Adaptability redefined
- Bundled tools: Adaptability now measures whether the opponent's best first-half weapon still worked in the second half; new Cash-in spectrum (share of Drive and super spent inside combos that landed); generated counter-notes use semicolons between points.
- shared-core-player-spectra reference updated (ten spectra).
- full-review-report: story polarity must be exactly `Worked well` or `To improve`.

## 0.2.13 (2026-11-27): Space spectrum, archetype calibration
- Bundled tools: ninth spectrum Space (Gives ground ↔ Takes ground, from corner time); `spectra_calibrate.py --axes`; new `archetype_calibrate.py` (generated archetypes from pool-calibrated cut points: Aggressive / Fundamentalist / Defensive / Balanced, characters' jump norms factored in).
- shared-core-player-spectra reference and quick-review-report updated.

## 0.2.12 (2026-11-27): jumping out of a throw
- sf6-coach-shog: jumping out of a throw is a read, never a reaction (a held wake-up jump always beats a meaty throw).

## 0.2.11 (2026-11-27): skills synced
- sf6-character-notes: A.K.I. fireballs (light 52f and OD 44f only; no light / heavy rules), Sinister Slide follow-up names and the rule to name the ending.
- sf6-fgc-glossary: Homura (Mai's SA1 flame stocks).
- quick-review-report: corner time among the numbers to pull.
- shared-core-review: one manifest at a time for several sets; game count as a hint; "(known: ...)" predictions.
- batch-record-replays: the progress bar and how to read it.

## 0.2.10 (2026-11-27): corner time, batch progress bar
- Bundled tools from shotokan-sf6/tools (2026-11-27):
    - New `corner_time.py`: seconds each player spends cornered per round (within 1.5 of the wall, opponent on the inner side, live play only). The analyzer writes `corner.json` and report.md lines; ingest stores `corner_time` and `cornered_frames` / `cornering_frames` / `active_frames` / `cornered_entries` in `set_stats` and `game_stats`; `--backfill DB` fills older sets.
    - `batch/batch_record.py`: a progress bar after each replay, with time left.
- README: corner time and the progress bar.

## 0.2.9 (2026-11-26): notable players, excluded sets
- `shared_core_db.py`:
    - New `player_flags` table and `flag` / `flags` commands, to mark notable / pro players.
    - New `sets.excluded` and an `exclude` command: a set stays in the database but is left out of prediction history and the published site. META `excluded` sets it at ingest.
- shared-core-review: a set whose rounds open with about 30 s of warm-up is a 1v1me betting match. Ask before reviewing it, and ingest it with `excluded: "1v1me"`.
- README: database extras.

## 0.2.8 (2026-11-26): reviewed date
- `shared_core_db.py`: new `sets.reviewed_at`, the time a set was first reviewed. It's set on the first ingest and kept on re-ingest (unlike `ingested_at`), or taken from META `reviewed_at`. Existing databases are backfilled from `ingested_at` (else 2026-11-26) when they're opened. SHOTOKAN Web sorts its latest reviewed sets by it.

## 0.2.7 (2026-11-26): wiki move names, fireball Drive Rush, A.K.I. notes
- Move names checked against the SuperCombo move lists and matched to each capture's inputs, in `shared_core_analyze.py`. A.K.I. had three wrong labels. 2PP is Sinister Slide (was "Snake Step (Akidako)"), with its follow-ups Venomous Fang, Heel Strike and Entrapment (grab). 236K is Snake Step (was "Cruel Fate (Jakeiko)"), and 214K is Cruel Fate. Also named: Orchid Spring, Toxic Wreath, Nightshade Chaser, j.2HP Gong Fu, and SA1-SA3. Jamie: Swagger Step, Arrow Kick, Luminous Dive Kick, Tenshin, Bakkai, The Devil Inside. Alex: Flash Axe / Chop, Power Bomb (attempt / hit), Prowler Stance and its follow-ups, held 5HK / 5HP, j.2HP. Elena: Scratch Wheel, Spinning Scythe, Rhino Horn, the Lynx Song family, Moon Glider, SA1-SA3. Earlier in the day: more supers / specials for A.K.I., C. Viper, Dhalsim, Yasmine, Alex, Ingrid, Chun-Li and Kimberly, and bare `DRIVE_RUSH` counted as Drive Rush (Chun-Li, C. Viper). Use `relabel_moves.py` / `relabel_resolve.py` to bring an existing database up to date.
- `frame_data`: block-advantage aliases for Arrow Kick, Air Knee Smash and Scratch Wheel.
- New `full_review_fireball_drive_rush.py`: fireball Drive Rush value per character and player (damage either way in the next 30 frames, Drive cost, what the first button met, the mixup after a blocked button, round win rates when it netted positive or negative), with raw Drive Rush as the comparison.
- `shared_core_db.py ingest`: META `incomplete: true` stores no winner (a ranked FT2 left at 1-0 or 1-1).
- `profiles_from_db.py`: Entrapment label.
- Skills: full-review-report lists `sf6-fireball-101-exdojo` and `sf6-replay-feedback` (not bundled). sf6-character-notes adds an A.K.I. section from a high-level vs intermediate comparison: throw loops and shimmies, fireball volume, pressure Drive Rush, Sinister Slide / Entrapment, weaknesses and per-round baselines.

## 2026-11-25 (0.2.6)
- MR per game, from sfbuff's formula (github.com/alanoliveira/sfbuff, `app/models/master_rating_calculator.rb`: Elo with K = 16). `shared_core_db.py` stores `games.p1/p2_mr_change` (observed from the same player's MR in the set's next game, calculated for a set's last game) with `mr_change_source`, and `sets.opp_mr_start`, `focus_mr_end`, `opp_mr_end`; ingest fills them and warns when an observed change disagrees with the formula (usually games stored out of played order). New commands `mr DB [SETKEY ...]` (backfill) and `odds DB MY_MR OPP_MR`. On the author's database the formula matched the next game's MR in 314 of 316 game sides; the other two were one set stored in the wrong order.
- `shared_core_blind_manifest.py` adds `mr_odds` when both players have an MR: each player's MR at stake (win / loss) and game, FT2 and FT3 win chances. Every game has 16 MR at stake, so the MR a player would lose is 16 x their game win chance. replay-review-prediction says to start from it and how far to trust it (small gaps played like coin flips; bigger gaps favoured the higher MR more than the formula says).
- `buckler_replays.py --raw FILE` saves Buckler's raw pageProps for each page fetched, to look for fields the script doesn't read yet. (Checked 2026-11-25: neither the battle log nor the Master ranking page says which ranked phase is current.)

## 2026-11-25 (0.2.5)
- Move names for Akuma, Sagat and Ingrid in the bundled `tools/shared_core_analyze.py`, checked against SuperCombo: Akuma's Gou Shoryuken (was labelled "Rising Uppercut"), Gou Hadoken, Zanku Hadoken, Adamant Flame, Demon Raid and its follow-ups, Tatsumaki Zanku-Kyaku, Ashura Senku / Oboro Throw, his supers and the alternate Critical Art Shun Goku Satsu (Raging Demon); Sagat's Low / High Tiger Shot, Tiger Uppercut, Tiger Knee Crush, Tiger Nexus, SA1-SA3 and target combos; Ingrid's Sun Shot, Sun Rise, Sun Flare / Solar Burst, Vanishing Sun, SA1-SA3 and target combos. Ingrid's `22P_DAGEKI` / `22P_Tama` are read as Sun Veil (her counter) catching a strike / projectile: inferred, the wiki lists no 22P. A few guesses are marked in the code comments.
- `frame_data`: block-advantage aliases for Adamant Flame, Tatsumaki Zanku-Kyaku, Tiger Knee Crush, Tiger Nexus, Sun Rise, Sun Shot, Sun Flare and Juri's Tensenrin.
- `shared_core_db.py history`: same-day sets now count as earlier by their first game's played time (to the minute), not their ingest time; `--before` accepts a `T` or a space; same-day sets are sorted in played order, so the recent-habits list picks the right sets. Before this, earlier sets from the same day were always left out of a prediction's history.
- `quick_review_reads.py`: Akuma's anti-air wording says Gou Shoryuken.

## 2026-11-25 (0.2.4)
- Replay Tracker sheet retired: shared-core-review no longer refreshes a tracker sheet or dashboard after ingest, `shared-core-tracking.md` is removed, and the skills and README no longer mention the tracker. The history database (and the SHOTOKAN site, for .shog) is the long-term view. Bundled `tools/sf6db_export.py` docstring updated to match shotokan-sf6/tools.

## 2026-11-25 (0.2.3)
- New skill `batch-record-replays`: records replays by ID with the bundled `tools/batch/batch_record.py` (SF6 + batch_replays.lua + OBS), checks each `<ID>.mp4` / `<ID>.json` landed, reports recorded / skipped / failed without results so the blind prediction stays blind, and lists fixes for common failures (OBS not running, search dialogs, wrong screen).

## 2026-11-24 (0.2.2)
- Block punish windows: the bundled analyzer measures every blocked move the attacker is still recovering from by 5+ frames, with range and what the defender did, checked against wiki block advantage in the new `tools/frame_data/` (32 characters). Stored in sf6.db (`punish_windows`, set and game stats). quick-review-report reports block punishes; full-review-report checks missed punishes and keeps the `frame_data` aliases up to date.

## 2026-11-24 (0.2.1)
- Bundled tools: spectra scored against everyone except the configured player (`spectra_calibrate.py`), the 7-day personal baseline (`player_baseline.py`, run by ingest) and `character_baselines.py`. shared-core-player-spectra reference updated. sf6-character-notes: Marisa notes and baselines without the player.

## 2026-11-24 (0.2.0)
- Reviews run in tiers: `sf6-replay-analysis` loads `shared-core-review`, then `quick-review-report`, then (Full and Tournament) `full-review-report`, each with its own `references/` (files renamed `shared-core-*` and `full-review-*`).
- quick-review-report loads `sf6-character-notes` for character baselines; the guideline skills (and `sf6-coach-shog`) load in full-review-report.
- Bundled tools from shotokan-sf6/tools with the review-step scripts renamed: `shared_core_analyze.py`, `shared_core_blind_manifest.py`, `shared_core_db.py`, `quick_review_reads.py`, `full_review_decision_presses.py` (the old names are gone; update any scripts or notes that call them).

## 2026-11-24 (0.1.5)
- Bundled tools from shotokan-sf6/tools (evening): Luke's move names (Flash Knuckle L/M/H/OD, Avenger follow-ups, SA1 Vulcan Blast, SA2 Eraser, SA3 Pale Rider), the `relabel_moves.py` fix for labels that partly stay the same, new `relabel_resolve.py`, and `quick_dashboard_from_db.py --set` so Quick reviews get their reads and habits.
- sf6-replay-analysis: review games in the order played unless told otherwise; the Quick-review step uses `--write-reads --set SET_KEY`.

## 2026-11-24 (0.1.4)
- Bundled mods from shotokan-sf6/mods c757834: character names come only from `char_names.json`, which now lists every character. When updating, copy it into `reframework\data\sf6_moves\` with the scripts.

## 2026-11-24 (0.1.3)
- Bundled tools from shotokan-sf6/tools daf2319: M. Bison and Cammy move names, `relabel_moves.py` (replaces `ken_relabel.py`).

## 2026-11-24 (0.1.2)
- Bundled tools from shotokan-sf6/tools 28c333a.
- Bundled tools: Ken's move names (Jinrai follow-ups, Quick Dash moves, supers), and Full-review spectrum overrides now apply. The player-spectra reference names the internal keys an override needs.
- The quick-dashboard step is gone from sf6-replay-analysis; reviews end at the database (Quick reviews still run `quick_dashboard_from_db.py --write-reads` for their reads and habits).
- New reviews go in `<coaching folder>\reviews\<YYYY-MM>\<date>_<type>_<opponent>\`, one-off analyses in `work\`.
- sf6-replay-analysis and sf6-review-dashboard split into a short core plus `references/` files, read only when a step needs them. Analysis: about 7,900 words down to 3,200, with capture data, guideline checks, report checks, player spectra, recording from IDs, video processing and tracking moved out. Dashboard: about 6,900 down to 1,400, with datasets, lens and story, page layout, and the CSS (`page-css.html`) and script helpers (`helpers.js`) as real files copied straight into each page. Every line of the old skills is still in one of the files. Removed from Known gaps.

## 2026-11-24 (0.1.1)
- Bundled tools no longer default to `.shog`: they read the player from `shotokan.json` (or `SHOTOKAN_PLAYER` / `SHOTOKAN_CFN_ID`) and stop with a clear message when it's missing. `buckler_replays.py` takes the CFN ID from it too. Removed from Known gaps. (tools e96a044)

## 2026-11-24 (0.1.0)
- First version. Skills: shotokan-setup (new), sf6-replay-analysis, replay-review-prediction, sf6-review-dashboard, sf6-fgc-glossary, sf6-character-notes, sf6-drive-efficiency, sf6-coach-juzzy-sessions, sf6-coach-juzzy-tips, sf6-footsies-handbook-maj, and sf6-coach-shog as an example of personal rules.
- Skill copies made general: the player comes from shotokan.json (name, CFN ID, main character); personal paths and dashboard links removed; E.X. Dojo, Coosco and DoctaAfrikan checks skipped unless those skills are installed.
- Bundled: tools from shotokan-sf6/tools (894462f) and REFramework scripts and move data from shotokan-sf6/mods (64abfd7); scripts/sync_bundled.sh refreshes them.
- marketplace.json (with a description) so the plugin can be installed from this repo.
