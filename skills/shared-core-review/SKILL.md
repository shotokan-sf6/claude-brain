---
name: "shared-core-review"
description: "Shared core of every SF6 review: setup, played order, blind prediction, the analyzer, capture storage, the sf6.db ingest, grading, and the wording and data rules. Loaded by sf6-replay-analysis."
---

# Shared core: every SF6 review

The first tier of every review. `sf6-replay-analysis` loads it, then `quick-review-report`, then (for a Full review) `full-review-report`. The rules here apply to all three.

The player submits recorded SF6 replays (REFramework captures, OBS or console video, sometimes paused screenshots) and says which character they played. Their main is **Cammy**, but they play others, so always use the character they name for that replay.

**Reference files** live in `%SHOTOKAN_HOME%\skill-refs\shared-core-review\` (mirror in the tools repo under `skills/shared-core-review/references/`). Read one with the device tools (`device_bash cat` on `$HOME/mnt/<coaching folder>/skill-refs/shared-core-review/<file>`) before the step that names it, not from memory.

**Tools** live in `%SHOTOKAN_HOME%\tools\`. The review-step scripts are named by tier: `shared_core_*.py` here, `quick_review_*.py` and `full_review_*.py` in the other tiers.

## 1. Confirm the setup (ask only what's missing)
- **The player's character:** they state it. If they don't, ask; don't assume Cammy.
- **Opponent's character:** from the capture, the HUD name plates or the intro frames. Ask only if unclear.
- **Which side the player is on (P1/P2):** from their CFN ID (the player's CFN ID) or name. Ask if you can't tell.
- **Focus:** if the player names something to work on, weight the review toward it.
- **Control type:** Classic or Modern (it changes which moves exist).
- **Frame meter and input history** (video only): check whether they're on. If not, mention once that turning them on in replay display settings makes the analysis much more accurate, then carry on.
- **Depth:** note whether they asked for a "Quick Review", "Full Review" or "Tournament review". If not, it's decided in step 5.

## 2. Captures and storage
- `capture_replay.lua` (window "Replay Capture v3.3") autosaves `<ReplayID>.json` when a replay ends, with each player's CFN ID (`p1_cfn_id`/`p2_cfn_id`), MR and LP when the replay carries them. `export_moves.lua` writes `sf6_moves/<id>_<Name>.json`, `enums.json` and reads `char_names.json`. If a capture's CFN ID is missing, check its `player_fields` list and fix the script.
- When a capture exists it is the source of truth for hits, damage, hit kinds, anti-airs, burnouts, parries, throw techs, Drive Reversals, Drive Rushes, inputs and timings. Video is only for story moments.
- **Storage:** captures and videos `<ReplayID>.mp4` go in `%SHOTOKAN_HOME%\replays\`. Move captures there from the game's `reframework\data` and videos from `the OBS recordings folder`. After analysis, `gzip -k` each capture, check the .gz decompresses to the same bytes, then delete the .json. Every tool reads .json and .json.gz alike.
- **Review folder:** `%SHOTOKAN_HOME%\reviews\<YYYY-MM>\<date>_<type>_<opponent>\` (type: ranked, training, tournament or review) holds prediction.json, manifest.json, meta.json and the analyzer's `review\` outputs. One-off analyses go in `work\`.
- **Captures from another PC** (2026-12-10): each capture travels with a sidecar `<ReplayID>.meta.json` (machine, recording time, Buckler upload time and battle type; never results, so it's safe before the prediction). The capture PC runs `py tools\cli.py bundle export --out <folder> --since <date>`; here, `py tools\cli.py inbox import <zip>` checks hashes, gzips, files the captures in `replays\` and records them in sf6.db's `captures` table. Replays recorded **again** go in with `py tools\cli.py captures replace <zip or folder>` (T-197): a dry run first, `--apply` after it; it checks that it is the same fight, keeps the old files and prints the sets to analyze again, never a result.
- Capture details (resource log, per-combo fields, parries, report.md sections, rank thresholds, decoding raw files): `shared-core-capture-data.md`. Read it before interpreting resources, parries or per-combo fields.
- Replay IDs instead of files: `shared-core-recording-from-ids.md` (automatic playback of replay IDs through REFramework isn't set up yet).
- A game with no capture: `shared-core-video-processing.md` (video passes, event log). In a mixed set, say which numbers are measured and which are read from video.

## 3. Played order (from 2026-11-24)
Review and analyze games in the order they were played, not recorded, unless the player says otherwise. Captures carry no play time and the batch recorder records newest-first, so take the order from the Buckler battle log the recorder used (`tools\batch\<cfn_id>_replays.json`, field `uploaded_at`), reading only replay IDs and times before the prediction (never results). If no battle log covers the games, ask the player.
`py tools\cli.py captures order ID1 ID2 ...` returns the played order from the sidecars and battle logs (Buckler time, else recording time).

## 4. Prediction first (always)
Before opening any capture, analyzer output or video of a set, write the pre-set prediction with `replay-review-prediction`, even when the player doesn't ask:
1. `python tools\shared_core_blind_manifest.py <first game played> --out manifest.json` (first game's header only).
   - **Several sets: one manifest at a time.** Build each set's manifest right before writing its prediction, never a batch for the whole session: each manifest carries the player's MR before that set, so a later set's manifest gives away the result of every set before it (2026-11-24 ranked session). Process the sets in played order: manifest, prediction stored, analyzer, ingest, then the next set.
   - The number of games in a set is itself a hint (an FT2 that went 2 games was a sweep); say so in the prediction's `seen_before_writing`.
   - If a result was seen before the prediction anyway, still write it, mark `predicted` with "(known: ...)" so accuracy counts leave it out.
2. `python tools\shared_core_db.py history DB --opp CFN --opp-char C --my-char C --before <first game's time>` for pre-set history (only earlier sets). **Always the opponent's CFN ID from the manifest first**, not the name (players rename; the output's `opp_lookup` must say `cfn_id`); a name only when no CFN ID exists.
3. Write prediction.json and store it with `python tools\shared_core_db.py predict DB prediction.json` before the analyzer runs. It can't be changed once the set is ingested.

**One command per step (2026-12-10):** `py tools\cli.py review folder|manifest|predict|analyze|meta|ingest|digest DIR ...` runs these steps in order (`tools\docs\ARCHITECTURE.md`, "Review one set"). For a batch of Quick reviews: `py tools\cli.py queue plan OUT --zip|--ids-file|--ids ...` then `py tools\cli.py queue run OUT\sets.json` (one manifest at a time, prediction stored before the analyzer, ranked sets needing a split stop for a human).

## 5. Analyze and decide the depth
- Run `python3 tools/shared_core_analyze.py OUTDIR <focus player> <FT2|FT3|FT5> <game1> <game2> ...` with the games in played order. It writes `sets/games/hits/events/timings/resources/parries/presses.json` and `report.md`.
- **Depth:** what the player asked for; otherwise **Quick for sets the player won, Full for sets they lost** (from that player's side when reviewing someone else). Say which each set got. Tournament is the level above Full (tournament sets, or when asked).
- Before reviewing, query sf6.db for earlier sets against the same opponent (by CFN ID first; the name only when there's no CFN ID, since players rename) and the same character matchup, and say what changed.

## 6. Ingest
**Writer lock (2026-12-15):** every sf6.db write takes the writer lock (`history\sf6.db.lock`) for the length of the command: review predict, review ingest, db migrate, backfills, character_combos. A second writer is refused with "refused: sf6.db is locked by <owner>"; wait and retry, and never delete the lock file (a dead process's or expired session's lock is taken over automatically). `queue run` takes and passes on its own session lock (2026-12-16). For other work spanning many commands (a bundle review done step by step, backfills), hold a session lock: `py tools\cli.py db lock acquire LABEL [--hours N]`, set `SHOTOKAN_SESSION=LABEL` for those commands, and `py tools\cli.py db lock release LABEL` when done. The hourly publish waits while it is held.
Work on a `$HOME` copy of sf6.db (SQLite on the device mount fails), then copy it back. Backups: the CLI takes one full backup per lock window (a batch or chain at its start; a single-set ingest skips it); `py tools\cli.py db backup LABEL` takes an extra one by hand (`sf6.db.bak-<date>-<label>.gz`). sf6.db is in WAL mode: `-wal` / `-shm` files beside it are normal.
- `python tools\shared_core_db.py ingest DB OUTDIR META.json`. META: `set_key`, `focus`, `played_date`, `ranked`, `review` (Quick / Full / Tournament), `format`, `captures`, `captures_local` (paths on the machine running the ingest), `focus_mr` (a list), `game_times` (played order), `note`, `source`, and `review_docs` with at least the graded `prediction`. Re-ingesting a set replaces it; review_docs are kept.
- The ingest runs every derived step in one pipeline (`tools\shotokan\review\ingest.py STEPS`: set, MR, prediction link, lethal check, structure and conditioning, spectra, baseline, capture extras, combo sheets, archetypes). A single-set ingest takes no full backup: it writes the set's hand-written data to `history\review-export\`, which is its restore path; a batch backs up once at its start. `py tools\cli.py review ingest DIR` is the same.
- The ingest computes both players' spectra (16: 14 visible, 2 internal), style labels, set-style read and player archetypes (how each is measured: `player-styles-measures.md` in the `shotokan-player-styles` skill, which moved there from this skill on 2026-12-17; how to read and write them: that skill), adding the set's replays to `beh_cache.json` first (`--no-spectra` skips it; `tools\spectra_backfill.py DB` fills any set without spectra), and links the stored prediction.
- **Add every reviewed set**, including sets where neither player is the player.
- An incomplete set (e.g. a ranked FT2 left at 1-1) stays 1-1 with no winner and no prediction grade.
- **1v1me betting matches:** a set whose rounds open with about 30 seconds of warm-up (jumping, random buttons, no real exchange) is a 1v1me betting match (2026-11-26). Tell the player before reviewing it. If it's confirmed, ingest it with META `excluded: "1v1me"`: it stays in sf6.db but is left out of history, predictions and the published site. To exclude a set that's already in the database, run `shared_core_db.py exclude DB SETKEY 1v1me`. The CFN Good sets of 23-24 Nov 2026 are excluded this way.
- Grade the prediction (predicted vs actual, path, what happened, lessons) and store it in `review_docs.prediction`.
- The long-term views are the SHOTOKAN site, published from sf6.db with `shotokan-publish` (no tracker sheet; retired 2026-11-25).
- sf6.db also has the views `v_sets`, `v_player_matchups` (me vs an opponent) and `v_char_matchups` (my character vs theirs); the site is a view of it.

## 7. Rules every review follows
- **Name the players (2026-11-28):** in every written field (sets note, prediction, what happened, story, habits, gameplans, fixes), refer to players by their player name, never "they / she / their / her / they" and never the character standing in for the player. Write "Cancel threw the player 12 times", not "She threw Cammy 12 times". Character names stay for the character itself (moves, matchup notes: "Elena's Scratch Wheel").
- **Timestamps:** round + `round_timer`, written "@" (G1 R2 @77).
- **Rank labels:** below Master, the league only ("Diamond"); Master with an MR, "<MR> MR"; without, "MR unknown"; LP -1, "Unranked". Use `tools\rank.py`; keep the LP and MR themselves in the database.
- **Results:** don't write a match as a round score ("Lost 1-2"). Say won or lost, with rounds separately; a set of matches is in games ("lost 2 games to 1").
- **Throws vs throw techs:** a throw is offensive (trying to throw); a throw tech is defensive (pressing throw to avoid being thrown, on wake-up or after blocking). Never mix them. The analyzer labels `Throw tech attempt` when the throw started just out of blockstun or on wake-up and `Throw attempt` otherwise; check the situation (an offensive throw that whiffs because the opponent walked away is a shimmy, not a lost tech).
- **Block punishes vs whiff punishes (2026-12-20, T-158):** a block punish is punishing a move that was blocked and is unsafe on block (the defender is in blockstun next to the attacker); a whiff punish is punishing the recovery of a move that missed completely (15+ frame recovery). Say "block punishes", never "close punishes", "close block punishes" or "close punish windows". Block punishes are the close-range windows only. Ranged (mid-range) windows are internal and named only as a leak ("blocked N unsafe moves at range and punished none: a Drive Rush or long-button punish reaches them"), never added to block punishes.
- **Drive Rush classes:** raw drive rush (from neutral, 1 bar; Drive Parry > Drive Rush is raw even inside a blockstring), pressure drive rush cancel (in a blockstring, 3 bars), combo drive rush cancel (in a combo, 3 bars).
- **Burnouts:** a burnout spent on a combo that kills (lethal) isn't counted, including a combo that ends in a killing super; a burnout still running when the game ends counts (analyzer fixes 2026-11-30).
- **Lethals:** every combo is checked against the character's route library (`tools/combos/<char>.json`); report lethals converted and each missed lethal with the route that would have killed (quick-review-report).
- **Combo drills (2026-12-20):** before suggesting a combo or confirm drill, look up the starter in the character's route library (`mcp__shotokan__combo_routes`, `tools/combos/<char>.json`) for that hit type (normal hit, counter hit, punish counter). Suggest the best common route: the most-used route among notables, or the highest median damage for the resources the player had. Add an easier step-up route when the best one is hard. The route that would have killed in one missed lethal isn't automatically the drill; check it against the library first. Example: Sagat counter-hit 5MP > 4HP > Tiger Knee Crush > Tiger Uppercut (L) (~3,380) or 5MP > 2MP > Tiger Uppercut (H) (2,600, the notables' usual route), not 5MP > 5LP > Tiger Uppercut (M) (~2,340).
- **Inputs with move names (2026-12-24):** whenever the text names a special, a super or a combo, give the input with the move name, in numpad notation: "Psycho Blitz (M) (214MP)", "OD Psycho Flicker (236KK)". Normals written as inputs (5HP) need nothing more. This covers reviews, reports and answers. Take the input from `tools/frame_data/<char>.json` (`invuln_moves` for specials and supers, `move_names` for named normals and target combos). If an analyzer label has no input there, it may not be a real move (an internal animation name such as Ed's old "Psycho Anchor", the pull of a Psycho Flicker, was not one): check what it is before writing it, and never guess the input.
- **OD specials:** the analyzer marks a special OD when its start drains at least 15,000 Drive within 12 frames. Trust the OD label over the strength label.
- **Confidence:** never make up inputs or frame values; mark what the data can't prove "likely" or "unclear", and ask the player what they were going for when it matters.
- **Reviewing another player** (e.g. "Sayo, playing Ryu"): analyze from that player's side, keep it out of the player's own stats, confirm which in-game name is theirs, and deliver what the player asks for.

Then continue with `quick-review-report`.