# SHOTOKAN architecture diagram

Hand-maintained with ARCHITECTURE.md (rule 10: a structural change updates both). Mermaid renders on GitHub; edit the
text, not an image. Last updated 2026-12-14. How a round is split into neutral, pokes, pressure and oki (with its own diagrams): situations.md.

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

  subgraph REV["Review one set (review/folder.py)"]
    MF["manifest<br/>first game only"] --> PR["predict<br/>stored before analysis"]
    PR --> AN["analyze<br/>shared_core_analyze.py<br/>+ shared_core_* passes: whiffs, anti-air,<br/>dolls, projectiles, oki / pressure strings + wake-ups, after-block"]
    AN --> MT["meta.json<br/>+ graded prediction"]
    MT --> FR["full review (Full sets)<br/>hand-written review_docs"]
  end
  RP --> MF
  RP -. "all captures" .-> PS["projectile_speeds.py<br/>flight fit per move -> frame_data/projectile_speeds.json"]
  PS -.-> AN
  Q["cli.py queue plan / run<br/>(batches, Quick)"] -.-> REV

  subgraph ING["Ingest pipeline (review/ingest.py STEPS)"]
    direction TB
    S1["set: sets, games, facts, set_stats"] --> S2["MR changes"] --> S3["prediction link"] --> S4["lethal check"] --> S4b["structure and conditioning (set_stats sc_*)"]
    S4b --> S5["spectra"] --> S6["player baseline"] --> S7["capture extras"] --> S7b["combo sheets (character_combos, the set's characters)"] --> S8["player archetypes"] --> S9["export review layer"]
  end
  MT --> S1
  FR --> S1

  DB[("history/sf6.db")]
  ING --> DB
  S9 --> RX["history/review-export/<br/>files"]
  CT --> DB

  DB --> PB["publish.py<br/>snapshot + indexes + metric_defs"]
  PB --> WEB["Site + MCP<br/>shotokan.hogberg.dev"]
  DB --> RPT["cli.py report build / rebuild / evidence<br/>formats + data sections + groups"]
  RSK["shotokan-report skill<br/>format guides"] -.-> SPEC["reports/specs/*.json"] --> RPT
  RPT --> RD["reports/*.html"] --> PB
  DB --> SK["skills and recounts<br/>mr_band_gaps, history, ..."]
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
    RE["reports/<br/>templates, sections, coaching, render"]
    DOC["docs.py<br/>generates metrics.md, data-model.md"]
    SKL["skills.py<br/>shared vs local skills, export, check"]
    CLI["cli.py<br/>one entry point"]
  end
  SC -- "store.ensure()" --> DB[("sf6.db")]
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
  SKL -- "anonymized copies" --> RPOS["tools repo skills/<br/>claude-brain skills/"]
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
