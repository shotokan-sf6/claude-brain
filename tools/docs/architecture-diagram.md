# SHOTOKAN architecture diagram

Hand-maintained with ARCHITECTURE.md (rule 10: a structural change updates both). Mermaid renders on GitHub; edit the
text, not an image. Last updated 2026-12-31 (hit confirms: confirm.py, T-313; before that a finish run's lock renewed and lent to short jobs, set_key indexes: T-303; before that Blanka's rolls and their landings named by move id: movelabels.IDS, T-274; before that the neutral drill: --dr-button, the extra normal with --normal, every attack recorded as move, attack, move, walks balanced so the dummy keeps its distance (frame_data/fat/walk_speeds.json, TRAVEL), the answers in the description, T-278 / T-189; before that when the attacker is free after a hit, whatever they do next, and `hits backfill`: T-266; before that whiffed normals measured to their own let-go: whiff windows, 2MK not cancelled, lengths by result; the turns backfill recounts them, T-264; before that measured startups: a projectile's contact isn't the next button's, a startup far from Capcom's leaves the export with a mark, Capcom rows by name before input, T-251; before that Ryu's Denjin Charge: denjin_charge.py, charged moves labelled by id, stocks_before 0 / 1, T-242; before that okizeme hits give links +4, not cancels: combo_efficiency.start_cond / Links.works, T-239; before that opening links: combo_efficiency.Links times cancels and counts the uses, combo_library writes them as `links`, a follow-up of the first move is natural (movelabels.parents), T-238; before that move names by the game's move ids: movelabels.py, T-219; before that batch_record.py --start menu: an optional local add-on starts replays from the main menu, T-207; before that batch_record.py --hands-off: hands_off.py switches the recording scripts on, starts and closes SF6, switches them off, T-201; before that recording modes: batch_record.py --no-obs reads every battle frame and fast-forwards, T-193, capture_check.py compares every capture with the match, capture_replay.lua v4.1, which logs every projectile slot since v4.0, T-197; before that Buckler phase MR: the ingest step phasemr queues every set's players, cli.py buckler phase-mr pulls recent and highest MR per phase into player_phase_mr, T-190; before that neutral drill layout v2: fixed slots 1-4 with crouch block, extras by --extras / --on, T-189c; before that the neutral / whiff-punish drill and slot names on every drill: drill neutral, T-189; before that the analyzer reads its frame values through framedata.lookup, measured > Capcom > wiki: block_adv, startup / active, whiff windows, punish starters, jab startup, link_need; T-188; before that Capcom official frame data as an internal source: capcom.py, frame_data/capcom/<char>.json from a Chrome scrape, cli.py framedata, guard type Capcom first, lookup order measured > Capcom > wiki, T-186; before that the economy counters: economy.py, ingest step economy, econ_* / set_decision_presses, migration 0035; metric_defs.internal; the site and MCP pool by registry key, T-181; oki section frame values measured, T-180; before that queue planner per player pair, queue regroup, battle_log_times subfolders, T-175 / T-176; before that guard type per move: guard.py, the internal frame_data `guard` key from FAT atkLvl, hits.starter_guard, ingest step guard, gd_* counters and the low / ground-overhead starter metrics, migration 0034, T-173); before that 2026-12-21 (oki strings: the first press and its meaty timing, the 12-frame oki window, T-167; corner carry from stage positions and side switches (corner escape built, off until T-166), ingest step carry, internal carry_flags, the Full review finding per flagged combo, T-157; safe jumps against the defender's fastest usable reversal: wakerev.py, columns def_drive_w / def_super_w / def_burnout_w / def_stock_w / rev_move / rev_startup / sj_magic on knockdowns, armored reversals flagged, migration 0032, T-164; the back dash is not a hit state in the timeline and the knockdown hit search, T-163; Drive Impact context and outcome: driveimpact.py, ingest step driveimpact, table drive_impact_events, per-context / near-free / poker-chance metrics, T-162); before that 2026-12-20 (findings recount --by-patch: winner vs loser per patch era and the measures that moved between consecutive eras, T-161; safe by spacing: the attacker's side of the block punish windows, punish.attacker_counts, internal unsafe_* metrics, T-159; lights thrown on wake-up / after blocking: lightsthrown.py, ingest step lightsthrown, Quick reads habit, T-160; migration 0030; the reversal lens split: invincible reversal vs wake-up button, revlens.py, migration 0028, T-146; combo route libraries per patch: routes kept and marked stale until seen on the new patch, the lethal check and punish starter check on each game's patch, break-evens per patch, T-105; code gate: 3-way land merge, ticket-named migration numbering, code try / clean / stages / finish / ship, T-138; frozen report specs and the exclude_sets / played_before / ingested_before group keys, T-145; single-set writers queue by themselves as short jobs, T-151; before that 2026-12-19: cli.py reads regen: re-write the generated Quick reads of stored sets, readsregen.py, T-154; before that chunked writer lock with a wait list, short holds, one backup per lock window, backup retention with a 30 GB budget, publish builds from a VACUUM INTO copy, T-150; before that 2026-12-18 (whiff-punish chances: punished windows count, a button pressed into the whiff is not busy, learned limb reach for whiffers without boxes, whiffs.py, T-137; Kimberly's spray cans: kimberly_stocks.py, can-aware routes and lethal check, cans in strings, T-136; punish windows after moving first: approach.py movement table, with-movement counters, T-106; frame data: inputs in one notation, missing inputs filled from the cache's move names, the frame data tab's order and hover names, T-132; damage by formula, counter hit / punish counter 1.2 times, the per-state damage internal and its check in frames-formula.txt, T-130; one normal value per move, the state formula, varies with height / spacing, X(Y) totals and recovery, active frames from the meaty spread, T-128; rekka chains keep the defender's real choice with its outcome and damage, and Yasmine's Daloy ng Tubig joins as rekka-like with its own counters, T-125; our own move property reference: move ids, the ingest step moveframes, tables move_obs / move_frames, cli.py frames build / check, move_frames.json and the id map action_ids.json, special strengths from the id map on Modern sides, T-114 / T-117; frame data out of public places: code sync and the snapshot ship only our own fields, T-118; rekka chains: the ingest step rekka, table rekka_chains, and one special-name rule for the analyzer's OD / strength passes, T-109 / T-110 / T-112; punish reach from frame data, raw starters dropped, the window recount and the reach audit, T-104; frozen code for long runs and the code version per set, T-84; ingest steps all or nothing, T-85; earlier: combo link learning from flagged captures only, T-63; light confirms per player, T-66; SF6 patches: the patches table, the ingest step patch and the recorder check, T-65; the game-state timeline, T-36; slides as their own move class, T-37, and arc specials as their own jump type, T-56; counter flags per game, T-61, and the lone punish-counter light in the lethal check, T-53; the 2MK~Drive Rush per-set counters and MR-band split, T-47; the ticket tracker; the 2MK~Drive Rush break-even recount; sweeps and C. Viper's super jumps; safe jumps on oki; install tracking; burnout events and the shared game state; earlier: the manual; the Discord bot; the capture queue on the MCP; the hourly publish; jump-in context)). How a round is split into neutral, pokes, pressure and oki (with its own diagrams): situations.md.

## Pipeline: capture to site

```mermaid
flowchart LR
  subgraph CAP["Capture PCs (any number)"]
    BK["Buckler battle log<br/>buckler_replays.py"] --> WQ["cli.py wanted add / next<br/>capture_queue"]
    WQ --> BR["batch_record.py<br/>SF6 + REFramework + OBS: normal speed<br/>--no-obs: fast, every battle frame,<br/>both checked by capture_check.py:<br/>is it the match? (T-193)<br/>--hands-off: hands_off.py starts and<br/>closes SF6 around the batch (T-201)<br/>--start menu: optional local add-on (T-207)"]
    BR -. "sync at end of run" .-> WQ
    BR --> F["ID.json capture<br/>ID.meta.json sidecar<br/>ID.mp4 video"]
    F --> BX["cli.py bundle export"]
  end
  BX -- "bundle zip" --> IN["cli.py inbox import<br/>hash check, gzip, file"]
  F -- "shared folder, read-only (T-244)" --> PL["cli.py inbox pull (intake/pull.py)<br/>every 10 min, Task Scheduler: pc2_import.ps1<br/>finished = sidecar + matching hash; .part, check, rename;<br/>never over a capture that is here"]
  PL -- "one short job, no full backup" --> CT
  PL --> RP
  RLS["cli.py review-lists approve<br/>review_lists, review_list_ids:<br/>a yes, stored with the list"] --> ARV{"approved list complete,<br/>or 2 quiet hours?"}
  PL --> ARV
  ARV -- "yes: queue plan + queue run<br/>(blind prediction first)" --> MF
  ARV -. "no approval, own games, a missing game,<br/>a set to split: wait for a person" .-> RLS
  F -. "same PC" .-> RP
  BX -. "recorded again" .-> RE["cli.py captures replace (T-197)<br/>same fight as the old capture?<br/>old files kept as .bak"]
  RE --> RP
  RE --> CT
  IN --> RP[("replays/<br/>captures + sidecars + videos")]
  IN --> CT["captures table"]
  IN -. "patch check on what it imported (T-65)" .-> PTC["cli.py patches check<br/>Buckler time vs recording time across a go-live,<br/>clocks, untagged / mixed, battle_version per patch,<br/>wanted replays from an older patch"]
  IN -. "wanted sync at import<br/>and at cli.py publish<br/>(another PC's captures -> recorded)" .-> WQ

  subgraph REV["Review one set (review/folder.py)"]
    MF["manifest<br/>first game only"] --> PR["predict<br/>stored before analysis"]
    PR --> AN["analyze<br/>shared_core_analyze.py<br/>label_capture: move names by id (movelabels.py, T-219), OD from the Drive drain, strength from inputs,<br/>for every special-name style (special_split: SPA_, SPA + digit, ATK_SPA_, SP_; T-109 / T-112)<br/>+ shared_core_* passes: whiffs, anti-air + jump context,<br/>dolls, projectiles, oki / pressure strings + wake-ups, after-block<br/>(oki: first press + meaty timing vs the wake-up, 12-frame window; T-167)<br/>+ mai_stocks / kimberly_stocks / denjin_charge: Mai's flame stocks, Kimberly's spray cans, Ryu's Denjin Charge (T-242)<br/>(can count, can hits credited to the can, cans in strings; T-136)"]
    AN --> MT["meta.json<br/>+ graded prediction"]
    MT --> FR["full review (Full sets)<br/>hand-written review_docs"]
  end
  RP --> MF
  RP -. "every capture" .-> DBF["defense_backfill.py [--jumps | --whiffs] [--workers N]<br/>whiff_windows, jump_ins + jump context (jump_context),<br/>their set / game counters; no full re-analysis<br/>(cli.py whiffs backfill = --whiffs, T-137)"]
  DBF --> DB
  RP -. "every capture" .-> BOB["cli.py burnout backfill [--workers N]<br/>burnout_events + bo_* counters; no re-analysis"]
  BOB --> DB
  RP -. "every capture" .-> TLB["cli.py timeline backfill [--workers N]<br/>round_states (events + a 1 s tick over the whole round, T-12);<br/>no re-analysis"]
  TLB --> DB
  RP -. "every capture" .-> DIB["cli.py driveimpact backfill [--workers N]<br/>drive_impact_events + dix_* / dinf_* / dic_* counters (T-162);<br/>no re-analysis"]
  DIB --> DB
  DB -- "round_states, games, sets (read-only)" --> WCF["cli.py winchance fit [--since DATE] (winchance.py, T-12)<br/>logistic round win chance: mirrored rows, 1 / rows per round,<br/>5-fold CV by set; ECE + log loss vs health only"]
  WCF -- "new version" --> WCW["tools/winchance_weights.json<br/>(versioned weights, current)"]
  WCW -. "P at read time (no column)" .-> WCS["cli.py winchance show SET_KEY<br/>per-round line + 3 biggest swings per game<br/>(state only, with the caption)"]
  DB -- "round_states (read-only)" --> WCS
  WCW -. "corner_value (T-155): corner_d / health slope @50" .-> CAC["cli.py carry check / routes / backfill (carry.py, T-155 / T-157)<br/>damage route taken when a route from the same starter that reaches the corner<br/>was worth 300+ more (damage + corner value); ingest step carry, Full review finding"]
  DB -- "combo_routes, hits (read-only)" --> CAC
  RP -. "install characters' captures" .-> INB["cli.py install backfill [--workers N]<br/>install_activations, install flag on strings / pokes /<br/>press_outcomes, inst_* counters; no re-analysis"]
  INB --> DB
  RP -. "rekka characters' captures (Jamie, Yasmine)" .-> RKB["cli.py rekka backfill [--workers N]<br/>rekka_chains + rk_* / rkd_* (rekka) and rkl_* / rkld_* (rekka-like) counters; no re-analysis"]
  RKB --> DB
  RP -. "every capture (T-114)" .-> MFB["cli.py frames backfill [--workers N]<br/>move_obs (per set, player, move id); no re-analysis"]
  MFB --> DB
  DB -. "move_obs + sets.patch" .-> MFU["cli.py frames build<br/>move_frames (per patch, character, move id, field; few / carried / changed),<br/>frame_data/move_frames.json (ours, ships), frame_data/action_ids.json (the id map),<br/>wiki / FAT check -> history/frames-check.txt (internal) and the 85% publish gate;<br/>T-128: one normal value per move, state formula check -> history/frames-formula.txt (internal),<br/>T-130: damage formula (x 1.2), damage_ch / damage_pc internal, their check in the same file,<br/>varies (height / spacing), X(Y) totals, active from the meaty spread;<br/>T-132: inputs in one notation (236[HK], 236P > 2K, 4MP~4HK), filled from the cache's move names,<br/>the frame data tab's order, the check still on the old notation;<br/>T-251: startup_doubts: a startup over 2 frames from Capcom's stays in the table, out of the export"]
  MFU --> DB
  MFU -. "action_ids.json: special strengths (T-117)" .-> AN
  RP -. "every capture" .-> SJB["cli.py safejump backfill [--workers N]<br/>knockdowns + sj_* / sjd_* counters, remeasures<br/>safejump_calibration.json; no re-analysis"]
  SJB --> DB
  RP -. "C. Viper + Chun-Li captures" .-> SJX["cli.py superjump backfill [--workers N]<br/>analyzer pass on 723 games: resources Drive (super jump),<br/>usage Drive Rush, SJC route steps; then their sets' strings,<br/>wake-ups, burnouts, safe jumps, extras, jump_ins ..."]
  SJX --> DB
  RP -. "every stored set (2026-12-16)" .-> RAN["cli.py reanalyze [--workers N] [--resume] [--dry]<br/>from a frozen copy of the code in OUT/code (T-84; not --dry),<br/>analyzer + capture facts in N processes,<br/>the normal ingest STEPS serially (review layer kept),<br/>then --post [--steps a,b]: combos, spectra_calibrate, archetypes,<br/>recount bands, findings, report rebuild, recount drc"]
  RAN --> DB
  DB -. "sets whose reads were all generated (T-154)" .-> RRG["cli.py reads regen [--sets K,...] [--dry]<br/>quick_review_reads per set, source label kept,<br/>hand-written reads / Full sets / review_docs untouched;<br/>session lock, one backup, chunk per set;<br/>rows changed / added / removed per habit"]
  RRG --> DB
  RP -. "all captures" .-> PS["projectile_speeds.py<br/>flight fit per move -> frame_data/projectile_speeds.json"]
  PS -.-> AN
  Q["cli.py queue plan / run<br/>(batches, Quick; run from a frozen copy<br/>of the code in OUT/code, T-84;<br/>plan groups per player pair: gap 5 min, custom 30,<br/>ranked cap 3, untimed marked, T-175)"] -.-> REV
  DB -. "sets of an ingested run (T-175)" .-> RGP["cli.py queue regroup RUN_DIR [--apply] | --scan<br/>dry run: regroup.json (changed groups, no results);<br/>--apply: session lock, one backup, review export to deleted/,<br/>store.delete_set, folders _superseded,<br/>RUN_DIR/regroup/sets.json"]
  RGP -. "regroup/sets.json" .-> Q

  subgraph ING["Ingest pipeline (review/ingest.py STEPS; each step in its own SAVEPOINT, a failed optional step rolled back and logged, T-85)"]
    direction TB
    S1["set: sets, games, facts, set_stats, sets.code_version (T-84)<br/>(+ counter flags per game: cf_games / cf_rounds / cf_counter_hits / cf_punish_counters, T-61)<br/>sets.focus_char / opp_char = most-played character, warning on a mid-set switch (chars.py, T-152)"] --> S2["MR changes<br/>(per character: start / end on the set's character, no observed change across a switch, T-152)"] --> S3["prediction link"] --> S3p["patch (patches.py: games.patch / patch_source, sets.patch from the Buckler time; T-65)"] --> S4["lethal check<br/>(lone punish-counter light counts on flagged games, T-53;<br/>light confirms per player: set_stats / game_stats lcf_*, T-66;<br/>the game's patch view of the library: route_patch / route_stale, T-105)"] --> S4b["structure and conditioning (set_stats sc_*)"]
    S4b --> S4c["reversal economy + wake-up options and EV (reversal.py + wakeup.py: wake_ups def_* / ev_*, rev_*, wev_*, burnout exposure)"]
    S4c --> S4bo["burnout events (burnout.py + gamestate.state_at: burnout_events, set_stats / game_stats bo_*)"]
    S4bo --> S4tl["game-state timeline (timeline.py + gamestate.state_at: round_states; T-36)"]
    S4tl --> S4di["Drive Impact context and outcome (driveimpact.py + gamestate.state_at: drive_impact_events, set_stats / game_stats dix_* / dinf_* / dic_*; T-162)"]
    S4di --> S4sj["safe jumps on oki (safejump.py + gamestate.state_at: knockdowns, set_stats / game_stats sj_* / sjd_*; joins wake_ups)"]
    S4sj --> S4rk["rekka chains (rekka.py, REKKAS per character and kind, Jamie rekka, Yasmine rekka-like: rekka_chains with the defender's real choice and its outcome, set_stats / game_stats rk_* / rkd_* and rkl_* / rkld_*; T-110, T-125)"]
    S4rk --> S4mf["move observations (moveframes.py: move_obs per player and move id, kd_adv joined from knockdowns; T-114;<br/>whiff totals, spacing / air samples, hit effects: T-128)"]
    S4mf --> S4d["tick-throw economy + throw share of turns (tickthrow.py: set_stats tt_* / ts_*)"]
    S4d --> S4e["punish starters (punish.py: punish_windows verdict, reach_still / reach_moving, set_stats pst_*)"]
    S4e --> S4f["coaching spots (spots.py: set_stats glp_* / kr_* / mlt_*)"]
    S4f --> S7s["sweeps (sweeps.py: set_stats / game_stats wp_hits / wp_sweep / wp_slide)"] --> S7gd["starter guard (guard.py store: hits.starter_guard, set_stats / game_stats gd_*; T-173)"] --> S7hc["hit confirms (confirm.py store: confirm_obs, confirm_chances, set_stats / game_stats hc_*; T-313)"] --> S7ca["corner carry (carry.py store: set_stats / game_stats carry_flags / carry_rounds; Cammy; T-157)"] --> S7ec["economy counters (economy.py store: set_stats / game_stats econ_* + set_decision_presses from resources, games.round_winners, hits, game_stats; T-181)"] --> S7pm["phase MR queue (phasemr.py queue_set: phase_mr_pulls, the set's players for the current and previous phase; no network call; T-190)"] --> S5["spectra (spectra.store: spectra, spectra_raw incl. qualifiers,<br/>style_labels; 14 visible + 2 internal axes, T-71;<br/>behaviour counts v2 in history/beh_cache.json,<br/>behcache.py: atomic write under its own file lock, T-86)"] --> S5u["uncancelled 2MK (uncancelled.py: set_stats / game_stats neutral_2mk / uncancelled_2mk)"] --> S6["player baseline"] --> S7["capture extras (cli.py extras [--force | --old-super-labels];<br/>redone on a VERSION bump or a relabel: label signature per game, T-140)"] --> S7r["round starts (roundstart.py: set_stats rs_*)"] --> S7i["install tracking (install.py + gamestate.state_at: install_activations, install flag, set_stats / game_stats inst_*)"] --> S7d["2MK Drive Rush cancels (drc.py store: set_stats / game_stats drc_*; needs press_outcomes)"] --> S7sl["slides (slides.py: set_stats / game_stats sl_*; press_outcomes + punish_windows)"] --> S7lt["lights thrown (lightsthrown.py: set_stats / game_stats lights_thrown; press_outcomes, events, parries; T-160)"] --> S7ac["active on wake-up / under pressure (activity.py: set_stats / game_stats act_*; wake_ups, oki_strings, after_block, round_states, press_outcomes; T-250)"] --> S7b["combo sheets (character_combos, the set's characters)"] --> S8["player archetypes"] --> S9["export review layer"]
  end
  MT --> S1
  FR --> S1

  DB[("history/sf6.db")]
  ING --> DB
  S9 --> RX["history/review-export/<br/>files"]
  CT --> DB

  WQ -. "capture_queue table" .-> DB
  DB --> PB["publish.py<br/>snapshot + indexes + metric_defs<br/>+ capture_queue (column allowlist,<br/>replays already games -> recorded)<br/>wiki / FAT columns left out, adv_used measured only (T-118 / T-173 / T-179)"]
  PB --> WEB["Site + MCP<br/>shotokan.hogberg.dev<br/>(MCP tool capture_queue)"]
  PB -. "style_labels; common.profile_line -> player_character.profile_line_json (schema 1.10, T-75)" .-> PPL["player page: archetype + trait line,<br/>labels held in most sets, scores in a fold"]
  HP["cli.py publish auto (publishing.py)<br/>hourly, Task Scheduler: publish_auto.ps1<br/>defer if code not approved (codegate, T-83)<br/>or on a publish hold (T-223);<br/>builds from a VACUUM INTO copy in temp (T-150);<br/>skips while a long job holds the lock (a short hold doesn't block);<br/>fingerprint of inputs; notables on new sets (skipped while locked);<br/>prepare + build + upload (BatchMode)<br/>healthz; prune publish/out (newest 3 + 1 a day, 7 days)"]
  DB -. "fingerprint (read-only)" .-> HP
  HP -- "only when the inputs changed" --> PB
  HP -. "one line per run" .-> HPL["tools/batch/publish_auto.log<br/>+ failures log"]
  WEB -- "/mcp via Anthropic's MCP connector<br/>(bearer token discord-bot)" --> BOT["Discord bot<br/>shotokan-bot container<br/>(Claude, limits, usage log)"]
  BOT --> DSC["Discord server<br/>allowed channels and roles"]
  DB --> RPT["cli.py report build / rebuild / evidence<br/>formats + data sections + groups<br/>(frozen specs skipped by rebuild, T-145)"]
  RSK["shotokan-report skill<br/>format guides"] -.-> SPEC["reports/specs/*.json"] --> RPT
  RPT --> RD["reports/*.html"] --> PB
  DB --> SK["skills and recounts<br/>mr_band_gaps, history, ..."]
  DB -- "set_stats, game_stats, games / sets.patch<br/>(read-only)" --> FBP["cli.py findings recount [--by-patch] (findings.py)<br/>winner vs loser per metric, notables, spectra, labels;<br/>--by-patch: per patch era (mixed sets split by games.patch),<br/>measures moved 8+ points between consecutive eras (T-161)"]
  DB -. "archetypes, set styles, spectra, labels (read)" .-> PSK["shotokan-player-styles skill (T-101)<br/>how to read and write a player read"]
  subgraph FBK["feedback/ (2026-12-15, one player's data, not in the repos)"]
    FJ["focus.json<br/>tracked fixes, targets"]
    CRX["corrections.md<br/>shog's corrections, where routed"]
  end
  FJ --> FOC["cli.py focus (focus.py)<br/>per set vs earlier sets + target<br/>(targets per character; default player from the set)"]
  DB -- "combos, burnout exposure, wake_ups,<br/>burnout_events (insurance: matched round loss)" --> RCAL["cli.py reversal calibrate<br/>tools/reversal_calibration.json<br/>(file backed up first)"]
  FD["frame_data/&lt;char&gt;.json invuln<br/>(invincible supers)"] -.-> RCAL
  RCAL -- "bar / burnout / insurance / oki values<br/>(reversal rescore)" --> S4c
  DB -- "2MK cancels (events), hits, blocked 2MKs<br/>(read-only)" --> DRCR["cli.py recount drc [--write] [--bands] (drc.py)<br/>2MK~Drive Rush break-even per character,<br/>win split, per-player split,<br/>combo rate by MR band / notables (stored drc_*)"]
  DB -. "events, hits, press_outcomes (T-47)" .-> DRCB["cli.py drc backfill [--set KEY]<br/>set_stats / game_stats drc_* for stored sets,<br/>no captures (the ingest step drc does the same per set)"]
  DRCB --> DB
  DRCR -- "--write (file backed up first)" --> DRCJ["tools/drc_breakeven.json<br/>rate, be_damage, be_margin, attempts,<br/>bar, d_hit, d_block, _note;<br/>_patches / _patch_order per patch (T-105)"]
  DRCJ -. "read on every review:<br/>2MK cancel combo rate vs break-even" .-> AN
  DB -- "read-only" --> FOC
  DB -- "oki_strings, after_block, wake_ups,<br/>knockdowns, hits, pressure_strings (read-only)" --> OKF["cli.py focus 2hp-flow (okiflow.py, T-115)<br/>Cammy oki 2HP: setup, advantage, choice,<br/>defender response, EV, mix + pick, followed"]
  RCAL -. "oki_value, drive_bar" .-> OKF
  FOC -- "review_check: this set vs previous 5" --> FR
  OKF -- "2HP flow section (Cammy players)" --> FR
  CRX -. "read before writing" .-> FR
  subgraph MAN["The manual (2026-12-15, manual.py)"]
    MSRC["web docs/ (overview, pages, data model,<br/>architecture, analysis methods, situations)<br/>+ tools docs/ + metrics.py + CHANGELOGs"] --> MB["cli.py manual build<br/>anonymize, leak check (a leak stops publish)"]
    MB --> MST[("manual/<br/>versions.json, blobs/sha.gz, timeline.json<br/>one version a day at most")]
  end
  MST -- "publish.json manual_dir<br/>manual_versions / manual_blobs / manual_timeline" --> PB
  PB -- "/manual, /manual/history" --> WEB
  FDL["tools/frame_data/&lt;char&gt;.json<br/>(local: wiki + FAT + our own fields)"] -. "derive/reference.py: own fields only<br/>(measured reach, reach_vs_move, startup, cancel, poke_class, aliases; T-118)" .-> PB
  BRK["Buckler rankings pull<br/>rankings_hourly.ps1, every 12 h"] -- "rankings.json<br/>(not in the snapshot)" --> WEB
  BRK -. "shotokan-local volume" .-> LMCP["local MCP<br/>(Docker, stdio)"]
  PMR["Buckler phase MR pull (T-190)<br/>cli.py buckler phase-mr pull: batch/buckler_phase_mr.py,<br/>leagueinfo (recent) + highest/master_rating_info (highest),<br/>2 requests per player per phase, rankings pacing"] -- "player_phase_mr, phase_mr_pulls<br/>(short job every 10 players; not in the snapshot)" --> DB
  S7pm -. "review ingest / queue run: after_ingest()<br/>detached pull --queued --limit 40 (once a pull by hand succeeded)" .-> PMR
  PB -. "local snapshot" .-> LMCP
```

## Package: what defines what

```mermaid
flowchart TB
  subgraph PKG["tools/shotokan"]
    SC["store/schema.sql<br/>every table, view, index<br/>(set_key on every per-set table, T-303)"]
    LY["store/layers.py<br/>layer, writer, rebuild source"]
    MG["store/migrations/<br/>NNNN data fixes, user_version"]
    MX["metrics.py<br/>every stat, defined once"]
    EXP["store/export.py<br/>review layer as files"]
    INT["intake/captures.py<br/>sidecars, bundles, played order,<br/>battle_log_times (battle logs + ids_*.txt in batch subfolders, T-176)"]
    WNT["intake/wanted.py<br/>capture queue"]
    PLM["intake/pull.py, intake/review_lists.py<br/>import over the network, approved lists (T-244)"]
    RV["review/<br/>folder, ingest, queue, regroup (T-175)"]
    RE["reports/<br/>templates, sections, coaching, strings,<br/>winrate (won vs MR expected),<br/>drc (2MK~Drive Rush break-even),<br/>profile (archetype + spectra.profile_line), render"]
    DOC["docs.py<br/>generates metrics.md, data-model.md"]
    SKL["skills.py<br/>shared vs local skills, export, check"]
    AGT["agents.py<br/>shotokan agents, export, check"]
    MAN2["manual.py<br/>site manual: collect, anonymize, leak check, versions"]
    FOC["focus.py<br/>focus tracker (feedback/focus.json)"]
    OKF["okiflow.py<br/>Cammy oki 2HP flow + EV model<br/>(read-only v1, T-115)"]
    CHR["chars.py (T-152)<br/>characters per game and per set: main_char (most played, ties first),<br/>label 'Elena (G1 Chun-Li)', game_records (games per matchup),<br/>game_char_sql (a row's game character), switches; migration 0027"]
    RST["roundstart.py<br/>round starts: first hit, opening exchange,<br/>carry (victim cornered), opener repeats"]
    REC["reversal.py<br/>wake_ups, reversal economy, calibration"]
    WKE["wakeup.py<br/>wake-up options (backdash, air options),<br/>option x oki choice EV, wev_* counters, backfill"]
    INV["invuln.py<br/>move invincibility from frame data<br/>(FAT / SuperCombo notes)"]
    DRL["drill.py (T-178, T-178b, T-189, T-189c, T-278)<br/>drill wakeup: a player's wake-up options<br/>as 10 repeated reversal entries: native specials<br/>(NATIVE_SPECIALS) or recording slots (read-only)<br/>drill neutral (T-189, layout v2 T-189c): plain looping playback,<br/>fixed slots 1-4 on (walks ended by a crouch block,<br/>crouch block, the whiffed button),<br/>extras 5-8 (button2, jump-in, raw DR > --dr-button,<br/>--normal, NEUTRAL_SKIPS, DI) off unless --on,<br/>every attack move - attack - move (STEPS),<br/>walks balanced over the picks (balance),<br/>distance to hold from slot 4's reach;<br/>slot names (32 chars) on every drill"]
    RVL["revlens.py (T-146)<br/>reversal lens split: invincible reversal<br/>vs wake-up button; relabel (migration 0028)"]
    BOE["burnout.py<br/>burnout events: cause, state at the burnout,<br/>recovery, damage / chip / Drive Impact stuns, round result"]
    INS["install.py<br/>install tracking: Juri / Guile / Blanka / Jamie / Yasmine SA2,<br/>C.Viper SA1: activations, context, start / end frames,<br/>install flag, relabel (migration 0011)"]
    SJM["safejump.py + wakerev.py<br/>safe-jump check: every knockdown's advantage vs the jumper's number<br/>(Chun-Li 46, Zangief 43, A.K.I. 44, others 42, Dhalsim setup)<br/>minus the defender's fastest usable reversal startup - 5 (frame data, resources),<br/>armored reversals flagged, first oki choice, oki jump class,<br/>perfect vs regular parry, landing advantage, Drive lost"]
    GST["gamestate.py<br/>state_at(frames, i): health + white health, Drive,<br/>burnout, super, wall distance, cornered, timer<br/>(shared with the game-state timeline)"]
    DIM["driveimpact.py (T-162)<br/>one row per Drive Impact: context (combo / answer / wake-up /<br/>committed / cold read), state flags, the opponent's action and<br/>frames in (read / likely reaction), outcome, block advantage,<br/>net damage; near-free and poker chances; local only"]
    TLM["timeline.py (T-36)<br/>game-state timeline: round_states rows at events<br/>(round start / end, combo end, knockdown, wake-up, burnout,<br/>super, Drive Impact, Drive spend, neutral reset)<br/>+ a tick every 60 frames over the whole round (TICK_UNDER 100, T-12); local only"]
    WCM["winchance.py (T-12)<br/>round win chance from a round_states row: features, p(), swings,<br/>contexts (rounds to win, game point), fit (IRLS, mirrored, grouped CV),<br/>weights in tools/winchance_weights.json;<br/>corner_value: the corner in health (T-155)"]
    CAR["carry.py (T-155 / T-157)<br/>corner carry priced in damage: carry from stage positions (side switches, censored),<br/>the damage-over-carry check (corner escape off until T-166), carry_flags / carry_rounds"]
    TTE["tickthrow.py<br/>tick-throw economy: plant and harvest;<br/>throw share of turns"]
    PUN["punish.py<br/>punish starter chosen vs best available:<br/>capture facts backfill, startup calibration, verdicts,<br/>window_reach (missed windows out of reach; reach_source:<br/>frame_data reach, not route max_dist, T-104),<br/>rescore recounts punish_windows_* and the _mv twins<br/>(with movement: reaches_moving, T-106), audit file<br/>attacker side (unsafe_*, T-159)"]
    WFR["whiffs.py (T-137)<br/>learned hurtbox fronts of whiffed moves without boxes:<br/>20th pct of distance - punisher box reach over punished whiffs,<br/>floor 0.40; whiffs learn / whiffs backfill<br/>[--char A,B --without C,D: only those sets, T-306]"]
    APR["approach.py (T-106)<br/>approach movement per character from the captures:<br/>walk speed, forward dash, raw Drive Rush (lead, first attack, travel);<br/>options() = press frame + units gained"]
    GRD["guard.py (T-173)<br/>guard type per move: Capcom Properties first (T-186), then FAT atkLvl<br/>(first hit; jump flag), lookup(char, label), hits.starter_guard, gd_* counters,<br/>coverage, cross_check / capcom_effect; migration 0034"]
    CPC["capcom.py (T-186)<br/>Capcom official frame data (Chrome scrape, internal):<br/>build -> frame_data/capcom/&lt;char&gt;.json, match to our moves,<br/>diff vs measured (history/capcom-diff.txt), guard_rows"]
    SWP["sweeps.py<br/>sweep marks in frame_data (2HK + approved extras, slides),<br/>sweep share of whiff punishes (wp_*), migration 0013"]
    SLP["slides.py (T-37)<br/>slide marks in frame_data (independent of sweep),<br/>uses / outcomes / punished (sl_*), wp_slide list"]
    PMM["phasemr.py (T-190)<br/>Buckler recent / highest MR per phase and character:<br/>parse / merge, queue (stale rules), store, run (chunks of 10, short jobs),<br/>after_ingest (detached pull), for_prediction (blind-safe rows),<br/>phases from publish.json or 3-month anchor; migration 0036"]
    ECO["economy.py (T-181)<br/>Drive / OD / super bars spent, Drive lost / gained on block,<br/>rounds lost and lost holding 3 super bars (round results, reversal.round_losers),<br/>damage dealt by situation, both players' decision presses;<br/>econ_* / set_decision_presses, migration 0035 backfill"]
    LTH["lightsthrown.py (T-160)<br/>lights thrown on wake-up / after blocking<br/>(press_outcomes 'got throw', Drive Rush / Parry grabs out),<br/>lights_thrown, rows() for the Quick reads habit"]
    ACT["activity.py (T-250)<br/>active on wake-up / under pressure by kind of choice,<br/>own turns after blocking counted apart;<br/>act_*, internal, taken out of the publish copy;<br/>after_block gap / next_contact"]
    HCF["confirm.py (T-313)<br/>hit confirm windows per button and link,<br/>measured or by formula from our own frames (confirm_windows.json),<br/>chances to confirm by hit and block (confirm_obs, confirm_chances);<br/>hc_* counters, metrics confirm_* (shares and gaps);<br/>on the site: windows per character, numbers per player"]
    RFL["comboroutes.py, routesfill.py (T-265, T-267)<br/>what a route step is (a second use, not a later part or hit),<br/>Ed's Kill Rush frame and height; cli.py routes backfill puts<br/>the repeats back into combo_routes, then the lethal step"]
    TFL["turnsfill.py (T-263, T-264)<br/>recount oki / pressure strings, pokes, after_block, whiff_windows,<br/>move_obs and the behaviour counts from the captures:<br/>read (no lock, cache.db, resumes), then write (one commit per set)<br/>and the ingest steps that read them; cli.py turns backfill"]
    HFL["hitsfill.py (T-266)<br/>recount the stored combos' kd_adv, kd_busy, Drive / super spend and Drive damage<br/>from the captures (rows, routes and labels stay), then safejump,<br/>moveframes, punish, drc; cli.py hits backfill"]
    JTP["jumptypes.py (T-56)<br/>arc specials (shared_core_antiair.ARC_SPECIALS):<br/>jump_ins.jump_type from labels, jump-in counters recounted"]
    JAN["jumpanswers.py (T-321, T-326, T-329)<br/>what the defender did about each free jump<br/>(shared_core_antiair.answer_of), a whiff just before it, the frames<br/>left after their own button and the DP input time, jumps at their own<br/>fireball (time left, trap, jumper hit by it) and projectiles' block advantage,<br/>from the captures: read (no lock, cache.db, resumes), then write;<br/>cli.py jumps backfill / answers / fireballs"]
    PTM["patches.py (T-65)<br/>patches table (seed from Buckler battle_change, go-lives by hand),<br/>games.patch / sets.patch from the Buckler / played / recording time,<br/>recorder sanity check, migration 0016"]
    CFL["counterflags.py (T-61)<br/>per-game counter-flags fact (capture v3.6+),<br/>cf_* counters, flagged_sql(), backfill,<br/>CH / PC share table; CLI lights / lights-backfill<br/>(lethal_check.light_confirm, T-53 / T-66)"]
    RAN2["reanalyze.py<br/>full re-analysis + re-ingest of every set:<br/>meta from the stored rows, session lock, one backup,<br/>progress / resume, --post, summary.json"]
    RRG2["readsregen.py (T-154)<br/>re-write generated Quick reads:<br/>plan (SQL of generated_reads), regen_reads per set,<br/>per-habit diff, --dry on a VACUUM INTO copy"]
    SJP["superjump.py<br/>C. Viper super jumps (SJUMP state, SJC steps,<br/>jump_ins jump_type / cancel_from, Drive 'Super Jump'),<br/>targeted backfill, migration 0014"]
    SPT["spots.py<br/>coaching spots: gapped light pairs,<br/>keypoint reversal cover, minus-light throws"]
    DRC["drc.py<br/>2MK~Drive Rush break-even (recount drc):<br/>per character, win split, per player, by MR band;<br/>per-set counters drc_* (ingest step drc, backfill);<br/>writes drc_breakeven.json"]
    PUBL["publishing.py<br/>publish prepare, fingerprint,<br/>hourly publish, build retention"]
    CGT["codegate.py (T-80 / T-83)<br/>code land / approve / status,<br/>3-way merge vs orig, migration numbering (T-138),<br/>code fingerprint (is_code: *.py, shotokan *.sql),<br/>gates for publish auto, publish, ensure();<br/>version() per set, db code-versions (T-84)"]
    FRZ["freeze.py (T-84)<br/>one fixed copy of the code per long run:<br/>code copied, data hard-linked to live tools/,<br/>rerun from the copy, runs.jsonl"]
    BHC["behcache.py (T-86)<br/>history/beh_cache.json: load / update / migrate,<br/>atomic write under beh_cache.json.lock,<br/>moved once from tools/"]
    TST["testing.py (T-89)<br/>cli.py test [-k] [--local] [--stage DIR];<br/>gate(): suite on a temp copy of tools/ + the stage<br/>(stdlib only, loaded by path)"]
    CLI["cli.py<br/>one entry point"]
  end
  SC -- "store.ensure()" --> DB[("sf6.db")]
  LCK["store/lock.py<br/>writer lock: sf6.db.lock<br/>(process / session / short (10 min cap); realpath + normcase path,<br/>unreadable lock retried, T-97;<br/>wait list + hand-over: short, resume, long;<br/>chunk(): batches yield every 25 sets / 10 min, T-150;<br/>short_job(): review ingest / re-store / prediction store /<br/>shared_core_db ingest queue by themselves, 15 min wait, T-151;<br/>renewing(): code finish keeps its lock while a step runs,<br/>and its steps lend it at a clean point, T-303)"] -. "one writer: every writer via store.connect / ensure<br/>(old scripts too, T-97; test_sqlite_writers), publish auto,<br/>db restore-backup (alone, no open readers), restore-review" .-> DB
  DB -. "store.backup: .tmp / .gz.part, renamed to .gz when whole;<br/>backup_recent reuses one only while marker() is unchanged (T-97);<br/>one full backup per lock window, none for short jobs (T-150)" .-> BAK[("history/sf6.db.bak-*.gz<br/>+ sf6.db.backups.json (markers)")]
  BAK -. "db prune-backups: today all, 3 a day x3, 1 a day x14, first of month,<br/>30 GB budget; publish prunes only after the first --apply (T-150)" .-> BAK
  BHC -- "behaviour counts (spectra.BEH, uncancelled)" --> BCF[("history/beh_cache.json")]
  MG --> DB
  LY -- "schema_tables" --> DB
  MX -- "metric_defs (+ internal flag, T-181)" --> DB
  DB -- "snapshot copy" --> API["web api/app/metrics.py"]
  MX --> RE
  MX --> MBG["mr_band_gaps.py"]
  SC --> DOC
  LY --> DOC
  MX --> DOC
  CLI --> INT
  CLI --> RV
  CLI --> RE
  CLI --> EXP
  CLI --> SKL
  CLI --> AGT
  SKL -- "anonymize rules, leak list" --> AGT
  CLI --> MAN2
  SKL -- "anonymize rules, leak list" --> MAN2
  MX -- "metrics.json" --> MAN2
  MAN2 -- "manual/ store" --> MSTORE[("manual/")]
  CLI --> PUBL
  MAN2 -- "manual build before each build" --> PUBL
  CLI --> FOC
  CLI --> OKF
  FOC -- "flow_check / flow_text" --> OKF
  CLI --> REC
  RV -- "ingest step reversal" --> REC
  AN -. "label_capture (same move names;<br/>also defense_backfill.py)" .-> REC
  CLI --> TTE
  CLI --> BOE
  RV -- "ingest step burnout" --> BOE
  CLI --> INS
  RV -- "ingest step install (after extras)" --> INS
  INS -- "state_at, health_lead" --> GST
  AN -. "label_capture, shared_core_turns._string_counts<br/>(same move names, same string counts)" .-> INS
  MG -- "0011: install.relabel()" --> INS
  BOE -- "state_at, health_lead" --> GST
  CLI --> SJM
  RV -- "ingest step safejump (after timeline)" --> SJM
  CLI --> TLM
  CLI --> DIM
  RV -- "ingest step driveimpact (after timeline)" --> DIM
  DIM -- "state_at, back_wall, cornered" --> GST
  AN -. "label_capture, is_armor_absorb, move_family" .-> DIM
  CLI --> WCM
  WCM -- "reads round_states rows" --> TLM
  CLI --> CAR
  CAR -- "corner_value" --> WCM
  RV -- "ingest step timeline (after burnout)" --> TLM
  TLM -- "state_at; burnout.round_winners, _drive_cat" --> GST
  AN -. "label_capture (move names for Drive kinds, supers)" .-> TLM
  SJM -- "state_at (corner at the wake-up)" --> GST
  SJM -- "wake_ups def_option / def_move / ev_*" --> REC
  AN -. "label_capture, shared_core_turns._presses<br/>(same move names, same press rule)" .-> SJM
  AN -. "label_capture, lethal_burnout_at<br/>(same move names, same lethal rule as events)" .-> BOE
  RV -- "ingest step tickthrow" --> TTE
  TTE -- "block_adv (throw_after_blocked)" --> FOC
  TTE -- "block_adv (turn value openers)" --> OKF
  MX -- "ratio items mirror registry num / den" --> FOC
  RE -- "reports/strings.load" --> FOC
  RV -- "ingest step roundstart" --> RST
  CLI --> PUN
  RV -- "ingest step punish" --> PUN
  AN -. "block_punish_windows, capture_combos,<br/>link_punish_windows (punish backfill)" .-> PUN
  PUN -. "window_reach (report.md out of reach;<br/>set_stats punish_windows_*)" .-> AN
  PUN -. "frame_data/startup_measured.json;<br/>reads combos/<char>.json via lethal_check" .-> FDJ["frame_data, combo libraries"]
  PTM -. "games.patch: each game's view of combos/<char>.json<br/>(patches, by_patch, patch_order; stale = not seen since the patch, T-105)" .-> FDJ
  PUN -- "samples (backfill), options (window_reach moving)" --> APR
  APR -. "frame_data/movement_measured.json" .-> FDJ
  CLI --> WFR
  WFR -. "frame_data/whiff_front.json<br/>(read by shared_core_whiffs.learned_front)" .-> FDJ
  WFR -- "whiffs backfill" --> DBF
  RST -- "rs_* counters (registry metrics)" --> FOC
  CLI --> SPT
  RV -- "ingest step spots" --> SPT
  CLI --> SWP
  RV -- "ingest step sweeps" --> SWP
  RV -- "ingest step drc (after install)" --> DRC
  CLI --> SLP
  RV -- "ingest step slides (after drc)" --> SLP
  SLP -. "slide / slide_note" .-> FDJ
  RV -- "ingest step lightsthrown (after slides)" --> LTH
  RV -- "ingest step activity (after lightsthrown)" --> ACT
  RV -- "ingest step confirm" --> HCF
  HCF -- "cache and worker loop" --> TFL
  TFL -- "the same step functions" --> RV
  HFL -- "cache, plan and worker loop" --> TFL
  RV -- "ingest step economy (after carry)" --> ECO
  RV -- "ingest step phasemr (after economy)" --> PMM
  CLI --> RFL
  RFL -- "its reading loop and cache" --> TFL
  CLI -- "buckler phase-mr pull / queue / show / status" --> PMM
  MG -- "0035: economy.fill_all" --> ECO
  RRG2 -. "quick_review_reads.lights_thrown_habit (rows)" .-> LTH
  SWP -. "wp_slide: is_slide" .-> SLP
  CLI --> JTP
  CLI --> JAN
  JAN -. "jump_ins.answer .. dp_input, answer_counts, zone_counts" .-> DB
  JTP -. "defense_metrics (same counters as the ingest)" .-> DB
  SWP -. "sweep / sweep_note" .-> FDJ
  MG -- "0013: sweeps.store" --> SWP
  CLI --> CFL
  CLI --> PTM
  RV -- "ingest step patch (after prediction)" --> PTM
  RV -- "ingest step guard (after sweeps)" --> GRD
  GRD -. "frame_data/<char>.json guard, guard_note<br/>(cli.py guard build FAT_JSON; internal, T-118)" .-> FDJ
  CLI -- "framedata capcom-build / capcom-match / capcom-diff / capcom-guard / lookup" --> CPC
  CSCR["work/t186/scrape.js in shog's Chrome<br/>(javascript_tool; raw list checked by check_raw.py)"] -. "raw/&lt;slug&gt;.json" .-> CPC
  CPC -. "frame_data/capcom/&lt;char&gt;.json<br/>(internal: never synced or published, T-186)" .-> FDJ
  CPC -- "guard_rows: Capcom first" --> GRD
  FDJ -. "framedata.lookup: measured move_frames.json > Capcom > wiki" .-> CPC
  AN -. "every frame value via framedata.lookup (T-188):<br/>block_adv, startup / active, whiff windows, poke rule;<br/>punish.startup, spots.jab_startup, combo_efficiency.link_frames too" .-> FDJ
  MG -- "0034: guard.fill_all" --> GRD
  RV -- "ingest step carry (after guard)" --> CAR
  MG -- "0016: seed + tag every game" --> PTM
  INT -. "inbox import: patch check" .-> PTM
  AN -. "games.json counter_flags<br/>(hits first_hit_type 'capture')" .-> CFL
  CFL -- "cf_* in set_stats / game_stats<br/>(ingest step set, shared_core_db.set_stats)" --> RV
  CFL -. "flagged games: lone-light rule and light confirms (lethal_check),<br/>whiff punishes (sweeps), counter metrics' base cf_rounds,<br/>combo link learning (combo_efficiency link_uses, combo_library links, no Drive Rush starts, okizeme only for cancels, T-63 / T-238 / T-239)" .-> SWP
  CLI --> SJP
  CLI --> RAN2
  RAN2 -- "ingest(facts, capture_infos, backup=False)" --> RV
  RAN2 -- "freeze + rerun from OUT/code" --> FRZ
  RV -- "queue run: freeze + rerun" --> FRZ
  RV -- "queue run: skip baseline / combos / archetypes per set,<br/>run them once at the end; review ingest, publish auto and<br/>queue finish do a stopped run's (T-245)" --> GST["globalsteps.py<br/>GLOBAL_STEPS, begin / run / settle"]
  RV -- "queue run --workers N: hand over a set once its prediction is stored;<br/>infos + facts back, ingested in set order (T-245)" --> CFX["capturefacts.py (T-245)<br/>of_set: each capture read once;<br/>quick_set: refuses without a stored prediction"]
  RAN2 -- "of_set in its workers" --> CFX
  CFX -- "facts_from_capture (reversal, burnout, timeline, safejump, install,<br/>rekka, moveframes, driveimpact, extras), behavior.counts" --> RV
  GST -- "before the first ingest .. all three ran" --> GPN[("history/sf6.db.global-pending")]
  GPN -. "publish auto waits or rebuilds first,<br/>publish needs --force" .-> PUBL
  FRZ -- "fingerprint, version()" --> CGT
  RV -- "sets.code_version = version()" --> CGT
  RAN2 -- "facts_from_capture (one load per game)" --> REC
  RAN2 -. "session lock, renewed hourly" .-> LCK
  CLI --> RRG2
  RRG2 -- "generated_reads, regen_reads" --> RAN2
  RRG2 -. "session lock, backup_recent, chunk" .-> LCK
  MG -- "0014: jump_type, drive_super_jump" --> SJP
  AN -. "mark_super_jumps, drive_cat 'Super Jump', SJC route step" .-> SJP
  REC -- "wake_ups (keypoint cover)" --> SPT
  CLI --> WKE
  CLI --> DRL
  DRL -- "wake_ups def_option / def_move / def_frames (read-only)" --> REC
  DRL -- "lookup: special / super inputs" --> INV
  DRL -- "pokes, jump_ins, pressure_strings, whiff_windows (read-only; T-189)" --> DB
  DRL -. "box libraries, reach / reach_vs_move, whiff_front.json,<br/>movement_measured.json, fat/walk_speeds.json,<br/>framedata.lookup (T-189), guard.guard_of (T-278)" .-> FDJ
  DRL -. "drill JSON + notes .txt + manifest.json (paths.DRILLS;<br/>local only, third-party mod, never in a repo)" .-> MODD["SF6 reframework/data/<br/>sf6_training_share/drills"]
  CLI --> INV
  REC -- "defender_option, score, write_counters" --> WKE
  WKE -- "reversal_class (invincible / armor / none)" --> INV
  INV -. "frame_data/<char>.json invuln, invuln_moves,<br/>move_names (T-132: normals' names for the hover)" .-> FDJ
  INV -. "reversal_class (frame data)" .-> RVL
  RVL -. "lens_for: hit kind reversal -> lens<br/>(split_rows in shared_core_db.ingest_set)" .-> AN
  FDJ -. "invuln_moves, move_names: inputs and names only (T-132)" .-> MFU
  AN -. "capture_timings, after_block_exits<br/>(wakeup backfill: backdash / air rows)" .-> WKE
  SPT -- "glp_* / kr_* / mlt_* counters (registry metrics)" --> FOC
  CLI --> RST
  RE -- "sections peers group (--peers)" --> FOC
  CLI --> DRC
  RE -- "section drc (model cached per report)" --> DRC
  CLI --> CGT
  STG["work/&lt;ticket&gt;/stage + orig<br/>(engineer; a test with each fix, Rule 13)"] -- "code land T-NN (coordinator):<br/>orig check / 3-way merge, compile, tests (T-89, T-138)" --> CGT
  CLI --> TST
  CGT -- "run_tests: gate(tools, stage)<br/>(the stage's testing.py first);<br/>a failing suite refuses the land" --> TST
  TST -- "pytest, temp data paths (conftest)" --> TSU["tools/tests<br/>(synthetic: hand-built capture,<br/>tiny sf6.db from schema.sql)"]
  TST -. "--local" .-> TSL["work/tests-local<br/>(real captures, skip when missing;<br/>not in any repo)"]
  CGT -- "fingerprint of approved code" --> CAP[("history/code-approved.json")]
  CLI --> CTRY["codetry.py (T-138)<br/>code try: work/&lt;ticket&gt;/try/tools,<br/>hardlinks to work/_try-base (never tools/);<br/>code clean; code stages (landed / open / drifted)"]
  STG -- "code try T-NN [--test]" --> CTRY
  CTRY -- "prepare(): merged + numbered stage" --> CGT
  CLI --> CFIN["codefinish.py (T-138)<br/>code finish T-NN: work/&lt;ticket&gt;/after.json,<br/>lock steps in one window (finish-tNNN), one backup,<br/>finish.log, resumes; stops on a step's exit code,<br/>lists its WARNING lines (T-223);<br/>renews its lock, lends it to a waiting short job (T-303)"]
  CFIN -- "on before the first lock step,<br/>off when every step ran" --> PHLD[("history/sf6.db.publish-hold<br/>publishhold.py (T-223)<br/>publish hold --clear")]
  PHLD -. "publish auto skips,<br/>publish needs --force" .-> PUBL
  CFIN -- "session lock via the wait list" --> LCK
  CLI --> CSHP["codeship.py (T-138)<br/>code ship: changelog.md -> repo CHANGELOGs,<br/>plugin version bump, leak scan, skills / agents check,<br/>commit with trailer (no push)"]
  CSHP -- "state + trailer" --> CSJ[("history/code-ship.json")]
  CGT -. "after landing: code sync" .-> RPOS
  CGT -. "code sync: frame_data through framedata.public<br/>(no block_adv / frames / hit / stand / invuln / guard; T-118, T-173;<br/>nothing under frame_data/capcom or frame_data/fat, T-186, T-189)" .-> RFD["tools repo / claude-brain<br/>tools/frame_data (own fields)"]
  PUBL -. "publish auto defers / publish needs --force<br/>on unapproved code" .-> CGT
  MG -. "ensure(): pending migrations on the live sf6.db<br/>only on approved code" .-> CGT
  SKL -- "anonymized copies" --> RPOS["tools repo skills/<br/>claude-brain skills/"]
  AGT -- "anonymized copies (agents export)" --> APOS["claude-brain agents/<br/>(docs/agents.md explains them)"]
```

## Agents (2026-12-15)

```mermaid
flowchart LR
  SEAN["shog"] <--> CO["Coordinator<br/>(main session)"]
  CO --> REC["shotokan-recorder<br/>replays/"]
  REC -- "captures (no results)" --> REV["shotokan-reviewer<br/>prediction first, ingest"]
  REV --> CHK["shotokan-checker<br/>read-only"]
  CO --> AN["shotokan-analyst<br/>reports/, observations/"]
  AN -. "new observations" .-> RES
  AN --> CHK
  CO --> ENG["shotokan-engineer<br/>work/&lt;ticket&gt;/stage + orig,<br/>tests on a temp copy"]
  ENG -- "staged change" --> CO
  CO -- "code land T-NN / code approve<br/>(only the coordinator)" --> TLS["tools/<br/>(approved code)"]
  CO --> RES["shotokan-researcher<br/>work/proposals/"]
  CHK --> CO
  CO -- "publish, commit on request" --> SITE["site / repos"]
  REV -. "one writer at a time" .- DB[("sf6.db")]
  ENG -.- DB
  AN -. "read-only" .- DB
  CO -- "logs shog's corrections, routes each fix" --> CRX["feedback/corrections.md"]
  CRX -. "read before writing" .-> REV
  CRX -. "check new reviews against" .-> CHK
  FOC["cli.py focus<br/>feedback/focus.json"] -. "last session's fixes" .-> REV
  OKF["cli.py focus 2hp-flow"] -. "2HP flow section (Cammy, Full reviews)" .-> REV
  LOC[".claude/agents/shotokan-*.md<br/>(local, private)"] -- "agents export / check" --> PLG["claude-brain agents/<br/>(public, anonymized)"]
```

## Ticket tracker (2026-12-16)

Its own database, `history/tickets/tickets.db`, never sf6.db. One writer at a time: while the app serves the file, the CLI goes
through the app's API (SQLite locking doesn't cross the Docker bind mount).

```mermaid
flowchart LR
  SES["sessions / agents<br/>(shog says &quot;approve T-12&quot;)"] --> CLI["cli.py ticket<br/>add / list / show / approve / reject / defer /<br/>start / done / reopen / note / decided"]
  PLAN["TODO-<owner>.md<br/>work/proposals/concept-ideas.md"] -- "ticket import todo [--dry]<br/>(importer.py, dedupe keys)" --> CLI
  CLI --> OB{"client.open_backend<br/>healthz instance ==<br/>tickets.db.id ?"}
  OB -- "yes: app serves the file" --> API["ticket app /api<br/>Docker/shotokan-tickets<br/>127.0.0.1:8200"]
  OB -- "no: app down<br/>(or serves another file)" --> ST["tickets/store.py<br/>(stdlib, schema.sql, migrations/)"]
  SEAN["shog's browser<br/>list + detail pages"] -- "Approve / Reject / Defer / note<br/>(who = app; same-origin only)" --> API
  API --> ST2["tickets/store.py<br/>(mounted read-only)"]
  ST --> TDB[("history/tickets/tickets.db<br/>tickets, ticket_events (append-only)<br/>WAL, busy timeout")]
  ST2 --> TDB
  TDB -- "ticket decided [--since]" --> SES
```

## sf6.db layers

| Layer | Holds | Rebuilt from |
|---|---|---|
| meta | schema_tables, metric_defs | layers.py, metrics.py |
| identity | players, names, flags, settings | captures (flags are hand-set and exported with the review layer) |
| record | sets, games, captures | re-ingesting meta.json + captures |
| review | review_docs, predictions, matchup notes, archetype overrides, capture_queue, review_lists, review_list_ids, patches (go-lives; seed in patches.py) | **not rebuildable**: history/review-export/ |
| facts | hits, events, timings, windows, combo routes | captures |
| aggregates | set_stats, spectra, baselines, archetypes | facts |
