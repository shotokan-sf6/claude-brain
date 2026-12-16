# SHOTOKAN architecture diagram

Hand-maintained with ARCHITECTURE.md (rule 10: a structural change updates both). Mermaid renders on GitHub; edit the
text, not an image. Last updated 2026-12-15 (the manual; the Discord bot; the capture queue on the MCP; the hourly publish; jump-in context). How a round is split into neutral, pokes, pressure and oki (with its own diagrams): situations.md.

## Pipeline: capture to site

```mermaid
flowchart LR
  subgraph CAP["Capture PCs (any number)"]
    BK["Buckler battle log<br/>buckler_replays.py"] --> WQ["cli.py wanted add / next<br/>capture_queue"]
    WQ --> BR["batch_record.py<br/>SF6 + REFramework + OBS"]
    BR -. "sync at end of run" .-> WQ
    BR --> F["ID.json capture<br/>ID.meta.json sidecar<br/>ID.mp4 video"]
    F --> BX["cli.py bundle export"]
  end
  BX -- "bundle zip" --> IN["cli.py inbox import<br/>hash check, gzip, file"]
  F -. "same PC" .-> RP
  IN --> RP[("replays/<br/>captures + sidecars + videos")]
  IN --> CT["captures table"]
  IN -. "wanted sync at import<br/>and at cli.py publish<br/>(another PC's captures -> recorded)" .-> WQ

  subgraph REV["Review one set (review/folder.py)"]
    MF["manifest<br/>first game only"] --> PR["predict<br/>stored before analysis"]
    PR --> AN["analyze<br/>shared_core_analyze.py<br/>label_capture: move names, OD, strength from inputs<br/>+ shared_core_* passes: whiffs, anti-air + jump context,<br/>dolls, projectiles, oki / pressure strings + wake-ups, after-block"]
    AN --> MT["meta.json<br/>+ graded prediction"]
    MT --> FR["full review (Full sets)<br/>hand-written review_docs"]
  end
  RP --> MF
  RP -. "every capture" .-> DBF["defense_backfill.py [--jumps] [--workers N]<br/>whiff_windows, jump_ins + jump context (jump_context),<br/>their set / game counters; no full re-analysis"]
  DBF --> DB
  RP -. "all captures" .-> PS["projectile_speeds.py<br/>flight fit per move -> frame_data/projectile_speeds.json"]
  PS -.-> AN
  Q["cli.py queue plan / run<br/>(batches, Quick)"] -.-> REV

  subgraph ING["Ingest pipeline (review/ingest.py STEPS)"]
    direction TB
    S1["set: sets, games, facts, set_stats"] --> S2["MR changes"] --> S3["prediction link"] --> S4["lethal check"] --> S4b["structure and conditioning (set_stats sc_*)"]
    S4b --> S4c["reversal economy (reversal.py: wake_ups, rev_*, burnout exposure)"]
    S4c --> S4d["tick-throw economy + throw share of turns (tickthrow.py: set_stats tt_* / ts_*)"]
    S4d --> S4e["punish starters (punish.py: punish_windows verdict, set_stats pst_*)"]
    S4e --> S4f["coaching spots (spots.py: set_stats glp_* / kr_* / mlt_*)"]
    S4f --> S5["spectra"] --> S6["player baseline"] --> S7["capture extras"] --> S7r["round starts (roundstart.py: set_stats rs_*)"] --> S7b["combo sheets (character_combos, the set's characters)"] --> S8["player archetypes"] --> S9["export review layer"]
  end
  MT --> S1
  FR --> S1

  DB[("history/sf6.db")]
  ING --> DB
  S9 --> RX["history/review-export/<br/>files"]
  CT --> DB

  WQ -. "capture_queue table" .-> DB
  DB --> PB["publish.py<br/>snapshot + indexes + metric_defs<br/>+ capture_queue (column allowlist,<br/>replays already games -> recorded)"]
  PB --> WEB["Site + MCP<br/>shotokan.hogberg.dev<br/>(MCP tool capture_queue)"]
  HP["cli.py publish auto (publishing.py)<br/>hourly, Task Scheduler: publish_auto.ps1<br/>defer if sf6.db written in 10 min; fingerprint of inputs;<br/>notables on new sets; prepare + build + upload (BatchMode)<br/>healthz; prune publish/out (newest 3 + 1 a day, 7 days)"]
  DB -. "fingerprint (read-only)" .-> HP
  HP -- "only when the inputs changed" --> PB
  HP -. "one line per run" .-> HPL["tools/batch/publish_auto.log<br/>+ failures log"]
  WEB -- "/mcp via Anthropic's MCP connector<br/>(bearer token discord-bot)" --> BOT["Discord bot<br/>shotokan-bot container<br/>(Claude, limits, usage log)"]
  BOT --> DSC["Discord server<br/>allowed channels and roles"]
  DB --> RPT["cli.py report build / rebuild / evidence<br/>formats + data sections + groups"]
  RSK["shotokan-report skill<br/>format guides"] -.-> SPEC["reports/specs/*.json"] --> RPT
  RPT --> RD["reports/*.html"] --> PB
  DB --> SK["skills and recounts<br/>mr_band_gaps, history, ..."]
  subgraph FBK["feedback/ (2026-12-15, one player's data, not in the repos)"]
    FJ["focus.json<br/>tracked fixes, targets"]
    CRX["corrections.md<br/>shog's corrections, where routed"]
  end
  FJ --> FOC["cli.py focus (focus.py)<br/>per set vs earlier sets + target"]
  DB -- "combos, burnout exposure, wake_ups" --> RCAL["cli.py reversal calibrate<br/>tools/reversal_calibration.json"]
  FD["frame_data/&lt;char&gt;.json invuln<br/>(invincible supers, when filled)"] -.-> RCAL
  RCAL -- "bar / burnout / insurance / oki values<br/>(reversal rescore)" --> S4c
  DB -- "read-only" --> FOC
  FOC -- "review_check: this set vs previous 5" --> FR
  CRX -. "read before writing" .-> FR
  subgraph MAN["The manual (2026-12-15, manual.py)"]
    MSRC["web docs/ (overview, pages, data model,<br/>architecture, analysis methods, situations)<br/>+ tools docs/ + metrics.py + CHANGELOGs"] --> MB["cli.py manual build<br/>anonymize, leak check (a leak stops publish)"]
    MB --> MST[("manual/<br/>versions.json, blobs/sha.gz, timeline.json<br/>one version a day at most")]
  end
  MST -- "publish.json manual_dir<br/>manual_versions / manual_blobs / manual_timeline" --> PB
  PB -- "/manual, /manual/history" --> WEB
  BRK["Buckler rankings pull<br/>rankings_hourly.ps1, every 12 h"] -- "rankings.json<br/>(not in the snapshot)" --> WEB
  BRK -. "shotokan-local volume" .-> LMCP["local MCP<br/>(Docker, stdio)"]
  PB -. "local snapshot" .-> LMCP
```

## Package: what defines what

```mermaid
flowchart TB
  subgraph PKG["tools/shotokan"]
    SC["store/schema.sql<br/>every table, view, index"]
    LY["store/layers.py<br/>layer, writer, rebuild source"]
    MG["store/migrations/<br/>NNNN data fixes, user_version"]
    MX["metrics.py<br/>every stat, defined once"]
    EXP["store/export.py<br/>review layer as files"]
    INT["intake/captures.py<br/>sidecars, bundles, played order"]
    WNT["intake/wanted.py<br/>capture queue"]
    RV["review/<br/>folder, ingest, queue"]
    RE["reports/<br/>templates, sections, coaching, strings,<br/>winrate (won vs MR expected), render"]
    DOC["docs.py<br/>generates metrics.md, data-model.md"]
    SKL["skills.py<br/>shared vs local skills, export, check"]
    AGT["agents.py<br/>shotokan agents, export, check"]
    MAN2["manual.py<br/>site manual: collect, anonymize, leak check, versions"]
    FOC["focus.py<br/>focus tracker (feedback/focus.json)"]
    RST["roundstart.py<br/>round starts: first hit, opening exchange,<br/>carry (victim cornered), opener repeats"]
    REC["reversal.py<br/>wake_ups, reversal economy, calibration"]
    TTE["tickthrow.py<br/>tick-throw economy: plant and harvest;<br/>throw share of turns"]
    PUN["punish.py<br/>punish starter chosen vs best available:<br/>capture facts backfill, startup calibration, verdicts"]
    SPT["spots.py<br/>coaching spots: gapped light pairs,<br/>keypoint reversal cover, minus-light throws"]
    PUBL["publishing.py<br/>publish prepare, fingerprint,<br/>hourly publish, build retention"]
    CLI["cli.py<br/>one entry point"]
  end
  SC -- "store.ensure()" --> DB[("sf6.db")]
  LCK["store/lock.py<br/>writer lock: sf6.db.lock<br/>(process / session)"] -. "one writer: connect / ensure / publish auto" .-> DB
  MG --> DB
  LY -- "schema_tables" --> DB
  MX -- "metric_defs" --> DB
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
  CLI --> REC
  RV -- "ingest step reversal" --> REC
  AN -. "label_capture (same move names;<br/>also defense_backfill.py)" .-> REC
  CLI --> TTE
  RV -- "ingest step tickthrow" --> TTE
  TTE -- "block_adv (throw_after_blocked)" --> FOC
  MX -- "ratio items mirror registry num / den" --> FOC
  RE -- "reports/strings.load" --> FOC
  RV -- "ingest step roundstart" --> RST
  CLI --> PUN
  RV -- "ingest step punish" --> PUN
  AN -. "block_punish_windows, capture_combos,<br/>link_punish_windows (punish backfill)" .-> PUN
  PUN -. "frame_data/startup_measured.json;<br/>reads combos/<char>.json via lethal_check" .-> FDJ["frame_data, combo libraries"]
  RST -- "rs_* counters (registry metrics)" --> FOC
  CLI --> SPT
  RV -- "ingest step spots" --> SPT
  REC -- "wake_ups (keypoint cover)" --> SPT
  SPT -- "glp_* / kr_* / mlt_* counters (registry metrics)" --> FOC
  CLI --> RST
  RE -- "sections peers group (--peers)" --> FOC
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
  CO --> ENG["shotokan-engineer<br/>tools/, docs, migrate"]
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
  LOC[".claude/agents/shotokan-*.md<br/>(local, private)"] -- "agents export / check" --> PLG["claude-brain agents/<br/>(public, anonymized)"]
```

## sf6.db layers

| Layer | Holds | Rebuilt from |
|---|---|---|
| meta | schema_tables, metric_defs | layers.py, metrics.py |
| identity | players, names, flags, settings | captures (flags are hand-set and exported with the review layer) |
| record | sets, games, captures | re-ingesting meta.json + captures |
| review | review_docs, predictions, matchup notes, archetype overrides, capture_queue | **not rebuildable**: history/review-export/ |
| facts | hits, events, timings, windows, combo routes | captures |
| aggregates | set_stats, spectra, baselines, archetypes | facts |
