# SHOTOKAN architecture

How replays become reviews, stats, the site and reports, and the rules that keep the parts working as one system.
Hand-written; `metrics.md` and `data-model.md` next to it are generated (`py tools\cli.py docs`). Started 2026-12-10.
Diagrams (Mermaid, render on GitHub): [architecture-diagram.md](architecture-diagram.md).

## The flow

```
 capture PC(s)                         main PC (coaching folder)  
 ─────────────                         ─────────────────────────────────────────────────────────────────────────
 wanted next N ─► IDs file              wanted add <IDs file> ─► capture_queue (wanted / recorded / failed / expired)
 batch_record.py ─► <ID>.json(.gz)     inbox import ─► replays\  (+ captures table: machine, times, bundle)
                    <ID>.meta.json  ──►                    │
                    <ID>.mp4          bundle zip           ▼
                                       review folder  reviews\<YYYY-MM>\<date>_<kind>_<opponent>\
                                         manifest ─► prediction (stored) ─► analyzer ─► meta.json (+ graded prediction)
                                                                                   │
                                                                                   ▼
                                       ingest pipeline (shotokan\review\ingest.py STEPS)
                                         set ─► MR ─► prediction link ─► lethal ─► structure ─► spectra ─► baseline ─► extras ─► combos ─► archetypes ─► export
                                                                                   │
                                                                                   ▼
                                       history\sf6.db  (layers: meta · identity · record · review · facts · aggregates)
                                         │                 │                         │
                                         ▼                 ▼                         ▼
                                       publish snapshot   reports (template +       skills / coaching
                                       ─► site + MCP      data sections + text)     (mr_band_gaps, history, ...)
```

Everything reads the same definitions: one schema (`store\schema.sql`), one layer map (`store\layers.py`), one metrics
registry (`metrics.py`, copied into sf6.db `metric_defs` and the site snapshot), one set of paths (`paths.py`).

## Where things live

| Path | What |
|---|---|
| `tools\cli.py` | the one entry point: `py tools\cli.py help` (same as `py -m shotokan` from `tools\`) |
| `tools\shotokan\store\` | `schema.sql` (every table, view, index), `layers.py` (each table's layer, writer, rebuild source), `migrations\` (numbered data fixes), `export.py` (review layer as files), `ensure()` / `check()` / `backup()` |
| `tools\shotokan\metrics.py` | the metrics registry: every number shown anywhere, with label, group, numerator / denominator and scaling |
| `tools\shotokan\intake\captures.py` | sidecars, bundle export / inbox import, the `captures` table, played order |
| `tools\shotokan\intake\wanted.py` | the capture queue (`capture_queue`, `cli.py wanted`): which replays are still to record, from the IDs files added to it; synced from `replays\` and `batch_record.log`, and by `batch_record.py` at the end of each run |
| `tools\shotokan\review\folder.py` | one review folder: manifest, predict, analyze, meta.json + grade, ingest, digest, Full review |
| `tools\shotokan\findings.py` | `cli.py findings recount` (2026-12-13): the publish findings recount (winners vs losers, spectra, higher MR, predictions, notables, per notable) from the registry; replaced the work\ meta scripts |
| `tools\shotokan\review\ingest.py` | the ingest pipeline (`STEPS`): the only way a set gets into sf6.db |
| `tools\shotokan\review\queue.py` | batches: group captures into sets, Quick-review them one at a time |
| `tools\shotokan\reports\` | modular reports: `TEMPLATES` (formats: player, mr-band, character, head-to-head, progress, session, matchups, free), data `sections.py` (sections and comparison groups), `coaching.py` (2026-12-12: the mr-band coaching sections `neutral`, `oki`, `hardest_matchups`, `matchup`, `matchup_buttons`, also printed as text by `cli.py report evidence`), `strings.py` (2026-12-13: section `strings`, pressure / oki string tables by comparison group), `render.py`, shared `style.css`; how to write each format: the `shotokan-report` skill |
| `tools\shotokan\skills.py` | which skills are shared (`SHARED`) or local-only (`LOCAL`), anonymized export to the tools repo and claude-brain, and the drift / leak check |
| `tools\shotokan\docs.py` | generates `docs\metrics.md` and `docs\data-model.md` |
| `tools\*.py` | the analyzer (`shared_core_analyze.py` + `shared_core_*` helpers), the steps the pipeline calls (`shared_core_db.py`, `lethal_check.py`, `shared_core_structure.py`, `spectra_backfill.py`, `player_baseline.py`, `capture_extras.py`, `player_archetype.py`), recounts (`mr_band_gaps.py`, `character_baselines.py`, ...), and older backfills (`*_backfill.py`, kept for rebuilding old sets) |
| `tools\batch\` | Buckler pulls (`buckler_replays.py`), recording (`batch_record.py`, writes sidecars), and the 12-hour rankings pull (`buckler_ranking.py` via `rankings_hourly.ps1`: `rankings.json` to the site and the `shotokan-local` Docker volume, read by the Rankings page and the MCP tool `buckler_rankings`; not part of sf6.db or the snapshot) |
| `history\sf6.db` | the database; `history\review-export\` the review layer as files |
| `replays\` | captures, sidecars, videos |
| `reviews\` | one folder per reviewed set |
| `reports\` | report HTML (published to the site's Reports page); `reports\specs\` the spec each one was built from (`report rebuild` redoes them after a data fix; publish reads only `*.html`) |
| `work\` | one-off analyses; nothing in the pipeline depends on it |
| `Docker\SF6-SHOTOKAN-WEB` | the site: `publish\publish.py` builds the snapshot (copies `metric_defs` + `schema_tables`), `api\app\metrics.py` reads it |

## Rules

1. **Schema lives in one file.** Tables, columns, views and indexes are defined only in `store\schema.sql`. Scripts call
   `store.connect()` / `store.ensure(con)`; they never `CREATE` or `ALTER`. A new column: add it to schema.sql and run
   `py tools\cli.py db migrate`. If existing rows need filling, add `store\migrations\NNNN_name.py` with `up(con)`
   (runs once, tracked by `PRAGMA user_version`, with a backup first).
2. **Every table has a layer** in `layers.py`, saying who writes it and what it is rebuilt from:
   - `review` (hand-written, blind predictions, flags) is precious: never dropped, exported to files on every ingest.
   - `facts` are rebuilt from captures, `aggregates` from facts, `record` by re-ingesting.
   `py tools\cli.py docs` lists any table without a layer.
3. **Every number is a registry metric.** A stat shown on the site, in a report or in a skill is defined once in
   `metrics.py` (key, label, group, num / den, kind). Counts are **per round** (stored `rounds` counter); rates are pooled
   (100 x sum(num) / sum(den)), never a mean of per-set rates. Pages keep their API keys through `aliases`. Read labels
   and scaling from the registry (`metric_defs` in the database / snapshot), not from local copies. A page or MCP tool may
   pick which metrics to show (a curated list of keys), but kind, num / den and label come from `metric_defs` (2026-12-13:
   the MCP pooled stats, MR bands and winning-traits rates read it; the demo snapshot carries a copy in `publish\demo\metric_defs.json`).
   `db check` reports a `metric_defs` older than `metrics.py`, and `cli.py publish` refreshes it before building.
4. **One ingest path.** `review\ingest.py STEPS` runs every derived step in a fixed order; `shared_core_db.py ingest`,
   `cli.py review ingest` and the queue all call it. A new derived table gets a step there (name, function, required,
   tables written), not a separate script someone has to remember to run. (2026-12-13: `character_combos` became the
   `combos` step, rebuilding the set's characters; a full rebuild, `character_combos.py DB`, only after a combo-model change.)
5. **Paths come from `paths.py`** (`SHOTOKAN_HOME`, `SHOTOKAN_REPLAYS`, `SHOTOKAN_DB`, `tools\.env`, `shotokan.json`).
   No hard-coded `D:\` in package code.
6. **Blind first.** Nothing that shows a result (round results, later MR, analyzer output) is read before a set's
   prediction is stored. Sidecars carry times and battle type only. The queue builds each manifest right before its
   own prediction.
7. **Players are their CFN ID.** `players.cfn_id` is the identity; names change (ingest renames a player to the newest name,
   earlier names go to `player_names`). Every lookup of a player, history for a prediction included, uses the CFN ID first
   (from the blind manifest); a name only when no CFN ID exists. `shared_core_db.py history` reports `opp_lookup`
   (`cfn_id` / `name` / `not found`). The player in focus: `paths.player_id(con)` (shotokan.json `cfn_id` first).
8. **Back up before writing.** `store.backup(db, label)` -> `sf6.db.bak-<date>-<label>.gz` (2026-12-14: `VACUUM INTO` + gzip, about
   170 MB against 850 MB; restore with `cli.py db restore-backup FILE`, which backs up the current database first).
   sf6.db runs in WAL mode (2026-12-14): readers aren't blocked while an ingest writes; `sf6.db-wal` / `sf6.db-shm` next to it
   are normal (never copy sf6.db as a plain file; use `store.backup`). A set grouped wrong: `cli.py db delete-set KEY`.
   Every script that writes sf6.db calls `store.backup_cli(sys.argv, label)` in its `__main__` (skipped with `--dry` /
   `--dry-run` / `--no-backup`), and the ingest calls `store.backup_recent(db, 'ingest')`. Both reuse a backup under
   2 hours old (sf6.db is ~800 MB; a queue ingests many sets).
   Retention (shog, 2026-12-14): every backup from the last 3 days, the last one of each day for the 7 days before that,
   then the last one of each week; `py tools\cli.py db prune-backups [--apply]` (`store.prune_backups`), run by `cli.py publish`.
9. **One-offs graduate.** Work in `work\` is fine; the second time a script is copied to a new session folder, move it
   into the package and give it a CLI command.
10. **Document as you change, in the same piece of work.** New metric -> registry + `cli.py docs`. New table ->
   schema.sql + layers.py + docs. New step, command, component or rule -> this file and `architecture-diagram.md`.
   A change the site sees (snapshot tables, API scaling) -> the web repo's `docs/` too. Then sync the tools repo and
   claude-brain (bump its version) with CHANGELOG entries.
11. **Skills are classified and exported, never copied by hand.** Every skill in `.claude\skills` is in `skills.py`
   `SHARED` or `LOCAL` (E.X. Dojo, Coosco, DoctaAfrikan, Dual Kevin, members-only and private-host skills stay local).
   After editing a shared skill, `py tools\cli.py skills export` writes both repos' anonymized copies (private names,
   CFN, paths and the Windows user come from `shotokan.json`: `player_name`, `cfn_id`, `export`); `skills check` must say
   `skills in step` before a commit (it flags unlisted, missing, behind, local-only-in-repo and leaked text).
   Tool code goes the same way (2026-12-12): `py tools\cli.py code changed` lists files that differ from the tools repo copy,
   `code sync [FILES]` writes anonymized copies to both repos (`shotokan\codesync.py`), `code check` scans them for private strings.

## How to

**Review one set** (shared-core-review order; each step refuses to run out of order where it can):
```
py tools\cli.py review folder 2026-12-10 ranked opponent
py tools\cli.py review manifest DIR FIRST_ID                      # first game played only
py tools\cli.py review predict DIR prediction.json                # stored before the analyzer
py tools\cli.py review analyze DIR <player> FT2 ID1 ID2 ID3          # played order
py tools\cli.py review meta DIR --ids ID1,ID2,ID3 --date 2026-12-10 --format "Ranked FT2" --ranked --mr 1780 --times "2026-12-10 16:08,..."
py tools\cli.py review ingest DIR
py tools\cli.py review digest DIR                                 # notes for writing the review
py tools\cli.py review full DIR full.json                         # Full review: story, turns, habits, arch, plan, fixes, training
```
**Quick-review a batch:** `queue plan OUT --zip replays\X.zip` (or `--ids-file`, `--ids`, `--since`) then `queue run OUT\sets.json`.

**Captures from the second PC:** on that PC, `py tools\cli.py bundle export --out <folder> --since 2026-12-10`
(add `--videos` to carry the mp4s); move the zip; on the main PC, `py tools\cli.py inbox import <zip>`. The import
checks hashes, gzips, files the captures and records machine / times / bundle in `captures`. Set `SHOTOKAN_MACHINE` on
each PC to name it (default: the computer name).

**Queue replays for capture (2026-12-11):** `py tools\cli.py wanted add tools\batch\ids_<...>.txt` puts a pulled list in
the capture queue; `wanted next 40` writes the next 40 still wanted to `tools\batch\ids_next_<date>.txt` for
`batch_record.py --file`; `wanted status` shows what's left per list. Only lists added are queued (not every Buckler
pull is meant to be recorded); failures from the game being on the wrong screen leave a replay wanted, "No such
replays" marks it expired.

**Add a metric:** add it to `metrics.py` (and its stored counter in `shared_core_db.set_stats` if new; re-ingest or a
migration fills old sets), `py tools\cli.py db migrate`, `py tools\cli.py docs`. The site picks it up at the next publish.
Example (2026-12-10): the Drive Impact metrics. Counters `drive_impact_*` come from hit rows in `set_stats`
(`shared_core_db.drive_impact_stats`), `drive_impacts` (pressed) from `usage` or the Drive spent in `resources`
(`drive_impact_counts`, run at the end of the set step); migration `0003_drive_impact` filled every older set with the
same functions; `metrics.py` group Drive has the count, landed %, got-hit %, net damage per Drive Impact and reactions.

**Add a report section:** a function `(ctx, **args) -> blocks` in `reports\sections.py`, registered in `SECTIONS`;
use it in a template (`reports\__init__.py TEMPLATES`) or a spec (`["section", "key", {args}]`).
`py tools\cli.py report build spec.json` writes `reports\<out>.html`. Evidence a report's hand-written text needs goes into the
package the same way (sections that return blocks, printable with `report evidence`), not into scripts in `work\` (2026-12-12: the
neutral / oki / matchup scripts of the first mr-band coaching reports became `reports\coaching.py`; 2026-12-13: the pressure /
oki string tables became `reports\strings.py`, section `strings` with parts profile, openings, phase, after, harvest).

**Add a report format:** a template in `TEMPLATES` (ordered `(title, default blocks)`; hand-written sections start empty)
and its entry in `skill-refs\shotokan-report\formats.md` (what it answers, sections, what to write, checks), then
`skills export`. A comparison column is a group (`sections.select`): a preset (`player`, `peers`, `notable`,
`self_before`) or a dict of filters (player, char, band, MR range, dates, ranked, opponent); add a new filter there,
not in a one-off script. Every report is built from a spec, never hand-built HTML; after an analyzer or data fix,
`py tools\cli.py report rebuild`.

**Change how whiff windows or jump-ins are counted:** edit `shared_core_whiffs.py` / `shared_core_antiair.py` and `defense_metrics` in `shared_core_db.py`, register any new stat in `metrics.py`, then `py tools\defense_backfill.py history\sf6.db` (backup first) rebuilds `whiff_windows`, `jump_ins` and their stats from the captures without a full re-ingest (about 15 minutes for every set). Example (2026-12-12): whiffed throws got `throw_kind` (tech / throw) and left the whiff-punish stats for their own throw-group stats.

**Oki strings and after-block decisions (2026-12-13):** `shared_core_turns.py` runs in the analyzer per game (`oki_strings.json`, `after_block.json`) and ingest stores two fact tables. `oki_strings` is the attacker's whole string on each wake-up, one row per press: startup (wiki `frames`), block advantage (wiki and measured), how it relates to the press before (`kind`: meaty, blockstring, frame trap, gapped, throw; `gap` = frames past a 4f button pressed on the defender's first free frame, so `gap <= 0` beats or trades: shog's rule startup <= 4 + advantage) and what came after it (`follow`). The turn ends (provisional, shog 2026-12-13) on a blocked press that isn't plus on block, on the third light, or when a press isn't blocked. A Drive Rush or dash (Quick Dash, run) that leads into the next press within 60 frames is an `approach` row, not a turn end; the button after it is the meaty (kind `meaty`, not a follow-up) and gets +4 block advantage after a Drive Rush (2026-12-13, after the CNQ12.EX review showed Ken's Drive Rush 5MP > throw oki read as one-press strings). `after_block` is every exit from blockstun (Structure note #4): the move blocked, measured advantage (only when the move simply recovered; a chain, cancel or Drive Rush before the defender is free sets `attacker_continued` and counts as plus), `adv_sign`, and the defender's action and result. Metrics: `oki_frame_trap_pct`, `oki_gapped_pct`, `oki_frame_trap_hit_pct`, `oki_string_damage_per`, `press_into_plus_pct`, `press_into_plus_hit_pct`, `press_after_minus_pct`, `press_after_minus_won_pct`. `py tools	urns_backfill.py history\sf6.db [--workers N]` rebuilds both from the captures.

**Pressure strings (2026-12-13, shog: "treat pressure similar to oki, it just doesn't start from a knockdown"):** `shared_core_turns.pressure_strings` walks the same press-by-press strings with the same turn-end rules (shared helper `_walk`), starting from a button the defender blocks while free (not in blockstun, hitstun, a throw or a knockdown), or from the Drive Rush / dash right before it, and only when the attacker's longest medium (5MP / 2MP / 5MK / 2MK reach from `frame_data`) would reach when the defender leaves blockstun; a blocked button out of that reach is a neutral poke (shog, 2026-12-13) (`kind` = `opener`, `approach`). Presses already in an oki string are skipped. A button after a Drive Rush cancel is judged against the blocked press before it, with +4. Table `pressure_strings` (same columns as `oki_strings`), metrics `pressure_frame_trap_pct`, `pressure_gapped_pct`, `pressure_frame_trap_hit_pct`, `pressure_string_damage_per`; `turns_backfill.py` fills it. Pokes (`shared_core_turns.pokes`, table `pokes`): ground normals pressed in neutral that aren't part of an oki or pressure string, with result, distance, reward (net damage in the next 2 s) and the follow-up, split by `class` into pokes (mediums and heavies that can't be cancelled and are safe on block: sweeps and -10 or worse are `other`), lights and cancellable normals (measured from combo routes by `cancel_measure.py` into `frame_data\<char>.json` `cancel`; rerun it after big batches; hand overrides per character in `frame_data\<char>.json` `poke_class`, e.g. Cammy 2HP = other); stats `poke_*`, `neutral_light_*`, `neutral_cancellable_*`. Definitions and diagrams of neutral, pokes, pressure and oki: `docs\situations.md`.

**How strings turn out, and respecting a reversal (2026-12-14, shog):** `shared_core_turns._string_counts` adds, per attacker, which press landed a string (`*_landed_first`, `_landed_followup`, `_landed_throw`, `_landed_shimmy`: a hit within 45 frames after a string that ended walking back; the last row gets `end_reason` `shimmy hit` and the hit's damage), presses beaten by an invincible reversal apart from other got-hits (`*_reversal_beaten`, `*_got_hit`), and damage dealt and taken beside the net (`*_damage_dealt`, `*_damage_taken`). `oki_strings` also lists every opponent wake-up, pressed on or not (analyzer output `wake_ups.json`, read at ingest for metrics only, no table), for `oki_held` and the after-a-reversal split (`oki_after_reversal_*`, sf6-coach-shog Structure note #10). The set page's Offense tab shows the split. Definitions: `docs\situations.md`; `turns_backfill.py` rebuilds them.

**Structure and conditioning (2026-12-13; sf6-coach-shog Theory #2, first called Plant and Harvest):** `shared_core_structure.py` reads a set's `pressure_strings` / `oki_strings` and writes per-player counters into `set_stats` (`sc_p_*`, `sc_o_*` for the first and last third of the set's strings, sets with 6+ strings of that kind; `sc_cond_*` / `sc_nocond_*` for the second half after 2+ oki throws landed in the first half, or none). The rates are registry metrics `sc_*` (group Offense). Set-level only, so nothing goes into game_stats. It runs as the ingest step `structure`; rebuild every set with `py tools\shared_core_structure.py history\sf6.db`.

**Missed lethals with the super unspent (2026-12-13):** `lethal_check.py` sets `lethal_chances.super_unspent` when the killing route spends a super and the route taken spent none, and counts `lethal_super_unspent` and `lethal_missed_burnout` per player. It runs from the database: `py tools\lethal_check.py history\sf6.db --all`.

**Character objects from the projectile log (Blanka-chan dolls, 2026-12-12):** `shared_core_doll.py` reads the capture's experimental `projectiles` log (game work slots), finds the doll by its `mMasterActId` (935 / 936 / 937) and writes one `doll_setups` row per doll (placed on a knockdown or not, trigger, what both players did, outcome while it was out). The analyzer runs it per game (`dolls.json`), ingest stores it with `doll_*` metrics, and `py tools\doll_backfill.py history\sf6.db` rebuilds Blanka games from the captures. Another character's set-play object (a stock, a trap) follows the same pattern: a module, a table in schema.sql and layers.py, metrics, a backfill.

**Projectiles (2026-12-13):** `shared_core_projectiles.py` turns the capture's `projectiles` log into one `projectiles` row per object: the throwing move (the object's `mMasterActId` is the owner's action ID on the frame it appears), `kind` (fireball / object / super / unknown), situation, outcome from the object's own contact frame and `hit_st` (hit, blocked, parried, absorbed, clashed; jumped / whiffed without contact; `perfect_parry` flags a parry that was perfect, `hit_st` 0x00400000, 2026-12-14, migration 0004 filled the older rows and counters), the defender's response and how early (`react_frames`, `react_gap`), the thrower's next action, who was hit first in 2 s and the net damage. Kind and flight for captures without positions come from `frame_data\projectile_speeds.json`, fitted from every capture by `py tools\projectile_speeds.py` (distance at contact = offset + speed x frames, per character and action ID; `overrides` in the file are hand fixes a refit keeps; `--cache` / `--from-cache` refit without rereading captures). Rerun it after big batches or a patch, then `py tools\projectile_backfill.py history\sf6.db [--workers N]` (backup first). Capture v3.7 (mods repo) logs each live slot's position (`projectile_pos`), which the fit uses directly as it arrives. Fireball metrics (`fireball_*`, `fireball_faced_*`, including the perfect-parry rates) count kind fireball thrown while the defender was free, only from games with a projectile log (games.json `projectile_log`; an empty log is unknown, not zero). The doll module reads the same log for Blanka set play.

**Add or change a skill:** edit `.claude\skills\<name>\SKILL.md` (references in `skill-refs\<name>\`); a new one goes
into `skills.py` `SHARED` or `LOCAL`; then `py tools\cli.py skills export` and `skills check`, and add a row to the tools
repo's `skills/README.md` when it's shared.

**Rebuild after a loss:** sf6.db backups are `history\sf6.db.bak-*`. Without one: re-ingest every `reviews\*\meta.json`
(record + facts + aggregates), then `py tools\cli.py db restore-review history\review-export` (review layer).

## Database choice (2026-12-10)

Staying on SQLite. One writer (this PC), a read-only snapshot on the site, about 1,900 sets: the heaviest site queries
take 1.1-1.6 s (traits, MR bands) and a full publish 45 s. The slow publish before (about 10 minutes) was missing
indexes in the snapshot, fixed in `publish.py copy_indexes`, not the engine. Postgres / MySQL would add a server to run
and back up and lose the one-file snapshot, for no gain at this size. If analytics outgrow it, DuckDB can read sf6.db
directly as a side engine without changing the store.
