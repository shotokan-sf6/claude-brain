# SHOTOKAN architecture

How replays become reviews, stats, the site and reports, and the rules that keep the parts working as one system.
Hand-written; `metrics.md` and `data-model.md` next to it are generated (`py tools\cli.py docs`). Started 2026-12-10.
Diagrams (Mermaid, render on GitHub): [architecture-diagram.md](architecture-diagram.md).

## The flow

```
 capture PC(s)                         main PC (coaching folder)  
 ─────────────                         ─────────────────────────────────────────────────────────────────────────
 wanted next N ─► IDs file              wanted add <IDs file> ─► capture_queue (wanted / recorded / failed / expired) ─► snapshot ─► MCP capture_queue
 batch_record.py ─► <ID>.json(.gz)     inbox import ─► replays\  (+ captures table: machine, times, bundle)
                    <ID>.meta.json  ──►                    │
                    <ID>.mp4          bundle zip           ▼
                                       review folder  reviews\<YYYY-MM>\<date>_<kind>_<opponent>\
                                         manifest ─► prediction (stored) ─► analyzer ─► meta.json (+ graded prediction)
                                                                                   │
                                                                                   ▼
                                       ingest pipeline (shotokan\review\ingest.py STEPS)
                                         set ─► MR ─► prediction link ─► lethal ─► structure ─► reversal ─► tickthrow ─► punish ─► spots ─► spectra ─► baseline ─► extras ─► roundstart ─► combos ─► archetypes ─► export
                                                                                   │
                                                                                   ▼
                                       history\sf6.db  (layers: meta · identity · record · review · facts · aggregates)
                                         │                 │                         │
                                         ▼                 ▼                         ▼
                                       publish snapshot   reports (template +       skills / coaching
                                       ─► site + MCP      data sections + text)     (mr_band_gaps, history, ...)
                                         ▲  ▲
                                         │  hourly: cli.py publish auto (only when the inputs changed; Task Scheduler)
                                       manual\  (docs anonymized, leak-checked, one version a day) ◄─ cli.py manual build ◄─ docs + CHANGELOGs
                                                                                     focus tracker (feedback\focus.json)
                                                                                     ◄─► reviews · corrections.md
```

Everything reads the same definitions: one schema (`store\schema.sql`), one layer map (`store\layers.py`), one metrics
registry (`metrics.py`, copied into sf6.db `metric_defs` and the site snapshot), one set of paths (`paths.py`).

## Where things live

| Path | What |
|---|---|
| `tools\cli.py` | the one entry point: `py tools\cli.py help` (same as `py -m shotokan` from `tools\`) |
| `tools\shotokan\store\` | `schema.sql` (every table, view, index), `layers.py` (each table's layer, writer, rebuild source), `migrations\` (numbered data fixes), `export.py` (review layer as files), `lock.py` (the sf6.db writer lock, 2026-12-15: see "Agent workflow"), `ensure()` / `check()` / `backup()` |
| `tools\shotokan\metrics.py` | the metrics registry: every number shown anywhere, with label, group, numerator / denominator and scaling |
| `tools\shotokan\intake\captures.py` | sidecars, bundle export / inbox import (which syncs the capture queue, 2026-12-15), the `captures` table, played order |
| `tools\shotokan\intake\wanted.py` | the capture queue (`capture_queue`, `cli.py wanted`): which replays are still to record, from the IDs files added to it; synced from `replays\` and `batch_record.log`, by `batch_record.py` at the end of each run, by `inbox import` and by `cli.py publish` before the snapshot (2026-12-15); copied into the snapshot for the MCP tool `capture_queue` |
| `tools\shotokan\review\folder.py` | one review folder: manifest, predict, analyze, meta.json + grade, ingest, digest, Full review |
| `tools\shotokan\findings.py` | `cli.py findings recount` (2026-12-13): the publish findings recount (winners vs losers, spectra, higher MR, predictions, notables, per notable) from the registry; replaced the work\ meta scripts |
| `tools\shotokan\review\ingest.py` | the ingest pipeline (`STEPS`): the only way a set gets into sf6.db |
| `tools\shotokan\review\queue.py` | batches: group captures into sets, Quick-review them one at a time |
| `tools\shotokan\reports\` | modular reports: `TEMPLATES` (formats: player, mr-band, character, head-to-head, progress, session, matchups, free), data `sections.py` (sections and comparison groups), `coaching.py` (2026-12-12: the mr-band coaching sections `neutral`, `oki`, `hardest_matchups`, `matchup`, `matchup_buttons`, also printed as text by `cli.py report evidence`), `strings.py` (2026-12-13: section `strings`, pressure / oki string tables by comparison group), `winrate.py` (2026-12-16: section `win_vs_expected`, actual win rate against the MR-expected win rate binned by any registry metric), `render.py`, shared `style.css`; how to write each format: the `shotokan-report` skill |
| `tools\shotokan\focus.py` | `cli.py focus` (2026-12-15): the focus tracker, the coaching fixes in `feedback\focus.json` per set against the earlier sets and a target; `review_check()` for the review step (see "Feedback loop") |
| `tools\shotokan\roundstart.py` | round starts (2026-12-15): the ingest step `roundstart` (after `extras`; set_stats `rs_*`, no table): the opening window (round timer 95+), who lands the first hit, the opening exchange's net damage (hits within 6 s of the first hit), whether it left the victim cornered (carry) and whether an opponent's opener lands again later in the set; `cli.py roundstart backfill / show` (see "Round starts") |
| `tools\shotokan\reversal.py` | the reversal economy (2026-12-15): the ingest step `reversal` (table `wake_ups`, counters `rev_*` and the burnout exposure), `cli.py reversal backfill / calibrate / rescore / show`; calibration in `tools\reversal_calibration.json` (see "Reversal economy") |
| `tools\shotokan\tickthrow.py` | the tick-throw economy (2026-12-15): the ingest step `tickthrow` (set_stats `tt_*`, from the strings, `after_block`, `hits` and `events`; no table; since 2026-12-16 also the throw share of turns, set_stats `ts_*`, see "Throw share of turns"), `cli.py tickthrow backfill / show`, and `block_adv` (the block-advantage rule the focus item `throw_after_blocked` shares) (see "Tick-throw economy") |
| `tools\shotokan\punish.py` | punish starter chosen vs best available (2026-12-16): the ingest step `punish` (after `tickthrow`; the verdict columns of `punish_windows`, set_stats `pst_*`), `cli.py punish backfill / rescore / show`; the startup calibration `tools\frame_data\startup_measured.json` (see "Punish starters") |
| `tools\shotokan\spots.py` | coaching spots (2026-12-16): the ingest step `spots` (after `punish`, database only; set_stats `glp_*` gapped light > non-light pairs, `kr_*` keypoint reversal cover, `mlt_*` minus-light throws taken; no table), `cli.py spots backfill / show` (see "Coaching spots") |
| `tools\shotokan\skills.py` | which skills are shared (`SHARED`) or local-only (`LOCAL`), anonymized export to the tools repo and claude-brain, and the drift / leak check |
| `tools\shotokan\agents.py` | `cli.py agents export / check` (2026-12-15): the SHOTOKAN agents (`.claude\agents\shotokan-*.md`, `SHARED`; other local agents by `LOCAL_PREFIX`) exported anonymized to the claude-brain plugin's `agents\`, with per-agent `OVERRIDES` for hand wording, and the drift / leak check (see "Agent workflow") |
| `tools\docs\agents.md` | the agent setup for others (roles, models, what each writes, rules, hand-offs, feedback loop, install); synced to the repos by `code sync` |
| `tools\shotokan\docs.py` | generates `docs\metrics.md` and `docs\data-model.md` |
| `tools\shotokan\publishing.py` | `cli.py publish` / `publish auto` / `publish prune` (2026-12-15): the steps run before the web repo's `publish.py` builds (`prepare`), the input fingerprint, the hourly data-only publish and the local build retention (see "Hourly publish") |
| `tools\shotokan\manual.py` | `cli.py manual check / build / status / tag / restore` (2026-12-15): the site's `/manual`, collected from the web repo's `docs\` and this folder's docs, anonymized, leak-checked and versioned by content in `manual\` (see "The manual") |
| `tools\*.py` | the analyzer (`shared_core_analyze.py` + `shared_core_*` helpers), the steps the pipeline calls (`shared_core_db.py`, `lethal_check.py`, `shared_core_structure.py`, `spectra_backfill.py`, `player_baseline.py`, `capture_extras.py`, `player_archetype.py`), recounts (`mr_band_gaps.py`, `character_baselines.py`, ...), and older backfills (`*_backfill.py`, kept for rebuilding old sets) |
| `tools\batch\` | Buckler pulls (`buckler_replays.py`), recording (`batch_record.py`, writes sidecars), and the 12-hour rankings pull (`buckler_ranking.py` via `rankings_hourly.ps1`: `rankings.json` to the site and the `shotokan-local` Docker volume, read by the Rankings page and the MCP tool `buckler_rankings`; not part of sf6.db or the snapshot); `publish_auto.ps1` (2026-12-15) runs `cli.py publish auto` for the scheduled task "SHOTOKAN hourly publish", with its state `publish_auto.json` and logs `publish_auto.log` / `publish_auto_last.log` / `publish_auto_failures.log` |
| `history\sf6.db` | the database; `history\review-export\` the review layer as files |
| `replays\` | captures, sidecars, videos |
| `reviews\` | one folder per reviewed set |
| `reports\` | report HTML (published to the site's Reports page); `reports\specs\` the spec each one was built from (`report rebuild` redoes them after a data fix; publish reads only `*.html`) |
| `feedback\` | the review feedback loop (2026-12-15; `paths.FEEDBACK`): `focus.json` (tracked coaching fixes, read by `cli.py focus`) and `corrections.md` (shog's corrections to reviews and where each was routed); one player's data, not synced to the repos |
| `manual\` | the site manual's version store (2026-12-15; `paths.MANUAL`, `SHOTOKAN_MANUAL`): `versions.json` (at most one manifest a day: date, note, milestone, file -> sha256, what changed), `blobs\<sha256>.gz` (each file body once), `timeline.json` (the repos' CHANGELOG entries); anonymized text, outside the repos, not rebuildable (it is history), copied into every snapshot |
| `work\` | one-off analyses; nothing in the pipeline depends on it |
| `Docker\SF6-SHOTOKAN-WEB` | the site (`paths.WEB`, `SHOTOKAN_WEB`): `publish\publish.py` builds the snapshot (copies `metric_defs` + `schema_tables`; since schema 1.9 the manual store from `publish.json` `manual_dir` into `manual_*` tables; since 2026-12-15 `capture_queue` by a column allowlist, `SOURCE_ONLY`), `api\app\metrics.py` reads it |
| `Docker\SF6-SHOTOKAN-WEB\bot\` | the Discord bot (2026-12-15; web repo `docs/discord-bot.md`): container `shotokan-bot` on the EC2 box next to `shotokan`. A consumer of the MCP server, not of sf6.db or the snapshot: Claude (Anthropic Messages API, MCP connector) calls `/mcp` with the bot's own bearer token. Its state (daily limits, usage and cost log) is `bot.sqlite` in `/srv/shotokan/bot/state`; nothing in this folder feeds it |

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
   then the last one of each week; `py tools\cli.py db prune-backups [--apply]` (`store.prune_backups`), run by `cli.py publish` and `publish auto`.
9. **One-offs graduate.** Work in `work\` is fine; the second time a script is copied to a new session folder, move it
   into the package and give it a CLI command.
10. **Document as you change, in the same piece of work.** New metric -> registry + `cli.py docs`. New table ->
   schema.sql + layers.py + docs. New step, command, component or rule -> this file and `architecture-diagram.md`.
   A change the site sees (snapshot tables, API scaling) -> the web repo's `docs/` too. Then sync the tools repo and
   claude-brain (bump its version) with CHANGELOG entries. These docs are also the site's manual (2026-12-15): the next
   publish stores the change as that day's manual version, so a new page or doc goes into `manual.sources()`.
11. **Skills are classified and exported, never copied by hand.** Every skill in `.claude\skills` is in `skills.py`
   `SHARED` or `LOCAL` (E.X. Dojo, Coosco, DoctaAfrikan, Dual Kevin, members-only and private-host skills stay local).
   After editing a shared skill, `py tools\cli.py skills export` writes both repos' anonymized copies (private names,
   CFN, paths and the Windows user come from `shotokan.json`: `player_name`, `cfn_id`, `export`); `skills check` must say
   `skills in step` before a commit (it flags unlisted, missing, behind, local-only-in-repo and leaked text).
   Tool code goes the same way (2026-12-12): `py tools\cli.py code changed` lists files that differ from the tools repo copy,
   `code sync [FILES]` writes anonymized copies to both repos (`shotokan\codesync.py`), `code check` scans them for private strings.
   New files under `shotokan\` and `docs\` (2026-12-15) and the review scripts sync without being named.
   **Agents too (2026-12-15): never copy an agent by hand.** Every agent in `.claude\agents` is in `agents.py` `SHARED` or
   `LOCAL_PREFIX`. After editing a shared agent, `py tools\cli.py agents export` writes the claude-brain plugin's
   anonymized copy (`agents\<name>.md`); `agents check` must say `agents in step` before a commit (it flags unlisted,
   missing, behind, stale-override, plugin-ignored frontmatter and leaked text).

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
A set is done only when its games are in sf6.db (never because `meta.json` exists; `meta.json` is written whole, via a temp
file). Rerunning after a failed set picks it up again and reuses the blind prediction already stored for exactly those
replay IDs (`review\folder.py stored_prediction`): it was stored before the analyzer ran, so it stays blind and is never
replaced (2026-12-16). Every review script reads and writes its JSON and text as UTF-8 (`shared_core_db.read_json` for the
analyzer output), so nothing depends on `PYTHONUTF8=1` (2026-12-16).

**Captures from the second PC:** on that PC, `py tools\cli.py bundle export --out <folder> --since 2026-12-10`
(add `--videos` to carry the mp4s); move the zip; on the main PC, `py tools\cli.py inbox import <zip>`. The import
checks hashes, gzips, files the captures, records machine / times / bundle in `captures` and syncs the capture queue
(2026-12-15: the imported replays become `recorded`). Set `SHOTOKAN_MACHINE` on
each PC to name it (default: the computer name).

**Queue replays for capture (2026-12-11):** `py tools\cli.py wanted add tools\batch\ids_<...>.txt` puts a pulled list in
the capture queue; `wanted next 40` writes the next 40 still wanted to `tools\batch\ids_next_<date>.txt` for
`batch_record.py --file`; `wanted status` shows what's left per list. Only lists added are queued (not every Buckler
pull is meant to be recorded); failures from the game being on the wrong screen leave a replay wanted, "No such
replays" marks it expired.
The queue is on the MCP (2026-12-15, shog): `publish.py` copies `capture_queue` into the snapshot with a column allowlist
(`SOURCE_ONLY`: replay ID, list, position, player, Buckler upload time, battle type, priority, status, attempts, added /
updated; never the IDs-file comment or the recorder's error line, and `validate()` refuses any other column), leaves out
lists for local-only coaching material (`QUEUE_PRIVATE_LISTS` plus `publish.json` `capture_queue_private`, substrings of
the list name), numbers the lists and drops the player on an anonymized build, and the MCP tool `capture_queue` summarises
it per list (web repo `docs/mcp.md`). Replays recorded on another PC come in through `inbox import`, which syncs the
queue when it's done (under its own `inbox` backup), so they show as recorded at once; `cli.py publish` runs `wanted sync`
again first (after a backup when anything is open; `sync()` marks recorded any open replay found in `replays\`,
`captures` or `games`), and `publish.py` marks recorded every queued replay that is a game
in sf6.db whatever its status (`mark_queue_recorded`), so a replay on the site never shows as wanted even when the sync was
skipped (a dry run from another source, `publish.py` run by hand). The MCP shows the queue as of the last publish, not live.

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

**Change how whiff windows or jump-ins are counted:** edit `shared_core_whiffs.py` / `shared_core_antiair.py` and `defense_metrics` in `shared_core_db.py`, register any new stat in `metrics.py`, then `py tools\defense_backfill.py history\sf6.db [--jumps] [--workers N]` (backup first) rebuilds `whiff_windows`, `jump_ins` and their stats from the captures without a full re-ingest (about 15 minutes for every set in one process; `--jumps` rebuilds only `jump_ins` and the jump-in counters; `--workers` reads captures in N processes, 2026-12-15). Example (2026-12-12): whiffed throws got `throw_kind` (tech / throw) and left the whiff-punish stats for their own throw-group stats. Fix (2026-12-15, shog's correction in `feedback\corrections.md`): a player being thrown runs the thrower's animation IDs, which their move table names `NGS` (the throw), so every held victim read as "whiffed a throw tech (104f)" punished by the throw holding them (3,000+ rows, mostly inflating `tech_whiff_punishes` and `own_tech_whiffs(_punished)`); `whiff_windows` now skips a segment that starts with the whiffer in HOLD or DAMAGE (`THROWN`), and move usage skips those frames too. Recompute: `defense_backfill.py` (windows and their set / game stats), then `cli.py recount bands`, `findings recount` and `report rebuild`, which read those stats. Fix (2026-12-15, shog's correction "Tensenrin is Juri's DP"): `defense_backfill.py` read the capture's raw `move_names`, so the rows it rebuilt lost the analyzer's naming (strength from inputs, OD, the move list): 21 of one Juri player's 33 Tensenrin anti-airs read plain "Tensenrin", and every Cannon Spike read "Cannon Spike (H)". The naming pass is now `shared_core_analyze.label_capture(d)` (move list from `SF6_MOVES`, OD from the 2-bar drain, strength from the input bitmask; remaps action ids in the frames and hits), called by `analyze()`, `defense_backfill.py` and `reversal.facts_from_capture`, so every reader of a capture names moves the same way (analyzer output byte-identical before and after; backfill rows now equal the ingest's). Migration `0006_jump_in_aa_labels` copied the strength from the matching `hits` row into `jump_ins.anti_air_with` (2,188 rows; 0 wrong against a fresh analysis of 220 games); `pressed`, `jump_attack` and the `whiff_windows` move labels keep the raw names until `defense_backfill.py` runs again or the sets are re-analyzed. No metric reads those labels. **DP class:** the only DP / invincible-reversal list is the web API's `REVERSAL_SPECIALS` (`api\app\queries\stats.py`, used by the MCP `defense_choices`: an OD version of one of those specials, or a super, is `invincible_reversal`); Tensenrin is in it. The tools sort reversals by what they spend (`reversal.py`: od / super / Drive Reversal / meterless special), not by move.

**Jump-in context (2026-12-15, shog via Discord; idea in `work\proposals\concept-ideas.md`):** every `jump_ins` row says what came right before the jump, decided frame by frame from the capture by `shared_core_antiair.jump_context` (no round-timer seconds). Columns `context`, `context_gap`, `context_side`. Classes (names are the jumper's view): `out_of_pressure` (the jumper left blockstun from the defender's button), `own_pressure` (the defender left blockstun from the jumper's button, or was still in it: the jumper was plus), `knockdown` (the defender was still knocked down at the jump start, an oki jump, side `defender`; or either player left GETUP just before, side `jumper` = a wake-up jump), `throw` (the same after a landed throw's knockdown, HOLD before the getup, or after a throw tech, both in UKEMI, side `both`), `neutral`. Window: a release at most `CTX_WINDOW` = `REACT` = 12 frames before the jump started (the jump was decided before the jumper could react to anything after the release; in 2,500 sampled games the jumps right after a release stand above the steady rate up to about 10 frames: out of blockstun about 58 a frame at 6-10 frames, against a flat 36 from 11 frames on). A defender still in blockstun or knocked down at the jump start decides it; otherwise the most recent release wins. `context_gap` = jump start frame minus the first frame out of that state (blockstun, GETUP, UKEMI), negative when still in it; for own pressure it is the gap shog asked for (negative = a jump from plus). The analyzer computes it for new sets (`jump_ins.json`; report.md adds a "by context" line per defender and the context on each jump), ingest stores it, and `defense_metrics` adds per-player counters to set_stats / game_stats: jumps faced `jump_ins_<code>`, `_free`, `_aa` and own jumps `jumps_in_<code>`, `_free`, `_aa` (code `outpress`, `inpress`, `kd`, `throw`, `neutral`), plus `jump_ins_ctx_n` / `jumps_in_ctx_n` (jumps with a context, the share denominator). Rows from analyzer output written before 2026-12-15 have no context and add no context counters (unknown, not zero). Registry: `jump_faced_<code>_pct` and `anti_air_<code>_pct` (group Defense), `own_jump_<code>_pct` and `own_jump_<code>_aa_pct` (group Neutral; own jumps anti-aired out of those the opponent was free for). Migration `0007_jump_in_context` adds nothing itself (the context needs the frames); `py tools\defense_backfill.py history\sf6.db --jumps --workers 8` fills every set from the captures (2026-12-15: 6,200 games, about 3 minutes with 8 workers; `--jumps` leaves `whiff_windows` alone; jump-in results, freedom and every existing counter came out identical, only the context and the move labels in `pressed` / `jump_attack`, now the analyzer's names, changed). The MCP `anti_airs` takes `by_context=true` (web repo `docs/mcp.md`).

**Oki strings and after-block decisions (2026-12-13):** `shared_core_turns.py` runs in the analyzer per game (`oki_strings.json`, `after_block.json`) and ingest stores two fact tables. `oki_strings` is the attacker's whole string on each wake-up, one row per press: startup (wiki `frames`), block advantage (wiki and measured), how it relates to the press before (`kind`: meaty, blockstring, frame trap, gapped, throw; `gap` = frames past a 4f button pressed on the defender's first free frame, so `gap <= 0` beats or trades: shog's rule startup <= 4 + advantage) and what came after it (`follow`). `result` per press: `blocked`, `hit` (a strike landed), `throw` (a throw or command grab landed: the attacker's hit landed while the defender was held, or within 10 frames after; the row carries the throw's damage), `teched` (the defender was held but no throw hit followed: a throw tech, matching the game's ThrowTech counter in about 98% of a 300-game check; 2026-12-15, shog: before then the hold alone made a `throw`, so about a quarter of the `throw` rows (2,962 oki, 996 pressure, 2,232 `after_block` `thrown`) were teched throws counted as landed in `*_landed_throw`, `sc_*` and the strings report, and landed throws found from the hold carried no damage), `got hit`, `whiff`, `approach`. `after_block.result` splits the same way: `thrown` only when the attacker's throw hit lands, else `teched`. The turn ends (provisional, shog 2026-12-13) on a blocked press that isn't plus on block, on the third light, or when a press isn't blocked. A Drive Rush or dash (Quick Dash, run) that leads into the next press within 60 frames is an `approach` row, not a turn end; the button after it is the meaty (kind `meaty`, not a follow-up) and gets +4 block advantage after a Drive Rush (2026-12-13, after the CNQ12.EX review showed Ken's Drive Rush 5MP > throw oki read as one-press strings). `after_block` is every exit from blockstun (Structure note #4): the move blocked, measured advantage (only when the move simply recovered; a chain, cancel or Drive Rush before the defender is free sets `attacker_continued` and counts as plus), `adv_sign`, and the defender's action and result. Metrics: `oki_frame_trap_pct`, `oki_gapped_pct`, `oki_frame_trap_hit_pct`, `oki_string_damage_per`, `press_into_plus_pct`, `press_into_plus_hit_pct`, `press_after_minus_pct`, `press_after_minus_won_pct`. `py tools\turns_backfill.py history\sf6.db [--workers N]` rebuilds both from the captures. The steps that read the strings run after it, in pipeline order: `py tools\shared_core_structure.py history\sf6.db` (`sc_*`), `py tools\cli.py reversal backfill` (it copies each oki string's net damage into `wake_ups.oki_damage`), then `reversal calibrate` + `reversal rescore` (the oki value per attacker character comes from that damage), then `py tools\cli.py tickthrow backfill`, then `py tools\cli.py spots backfill` (it reads the strings, `wake_ups` and `after_block`); focus items read the tables when asked.

**Pressure strings (2026-12-13, shog: "treat pressure similar to oki, it just doesn't start from a knockdown"):** `shared_core_turns.pressure_strings` walks the same press-by-press strings with the same turn-end rules (shared helper `_walk`), starting from a button the defender blocks while free (not in blockstun, hitstun, a throw or a knockdown), or from the Drive Rush / dash right before it, and only when the attacker's longest medium (5MP / 2MP / 5MK / 2MK reach from `frame_data`) would reach when the defender leaves blockstun; a blocked button out of that reach is a neutral poke (shog, 2026-12-13) (`kind` = `opener`, `approach`). Presses already in an oki string are skipped. A button after a Drive Rush cancel is judged against the blocked press before it, with +4. Table `pressure_strings` (same columns as `oki_strings`), metrics `pressure_frame_trap_pct`, `pressure_gapped_pct`, `pressure_frame_trap_hit_pct`, `pressure_string_damage_per`; `turns_backfill.py` fills it. Pokes (`shared_core_turns.pokes`, table `pokes`): ground normals pressed in neutral that aren't part of an oki or pressure string, with result, distance, reward (net damage in the next 2 s) and the follow-up, split by `class` into pokes (mediums and heavies that can't be cancelled and are safe on block: sweeps and -10 or worse are `other`), lights and cancellable normals (measured from combo routes by `cancel_measure.py` into `frame_data\<char>.json` `cancel`; rerun it after big batches; hand overrides per character in `frame_data\<char>.json` `poke_class`, e.g. Cammy 2HP = other); stats `poke_*`, `neutral_light_*`, `neutral_cancellable_*`. Definitions and diagrams of neutral, pokes, pressure and oki: `docs\situations.md`.

**How strings turn out, and respecting a reversal (2026-12-14, shog):** `shared_core_turns._string_counts` adds, per attacker, which press landed a string (`*_landed_first`, `_landed_followup`, `_landed_throw`, `_landed_shimmy`: a hit within 45 frames after a string that ended walking back; the last row gets `end_reason` `shimmy hit` and the hit's damage), presses beaten by an invincible reversal apart from other got-hits (`*_reversal_beaten`, `*_got_hit`), and damage dealt and taken beside the net (`*_damage_dealt`, `*_damage_taken`). `oki_strings` also lists every opponent wake-up, pressed on or not (analyzer output `wake_ups.json`, read at ingest for metrics only, no table), for `oki_held` and the after-a-reversal split (`oki_after_reversal_*`, sf6-coach-shog Structure note #10). The set page's Offense tab shows the split. Definitions: `docs\situations.md`; `turns_backfill.py` rebuilds them.

**Reversal economy (2026-12-15, shog; design in `work\proposals\reversal-economy.md`):** wake-up reversals judged from the attacker's side by their impact, in damage-equivalents, with the defender's spent Drive and super counted as value for the attacker. `shotokan\reversal.py` runs as the ingest step `reversal` (after `structure`): it reads each game's capture for every defender wake-up (the defender's Drive, super and burnout the frame before, distance, cornered; the defender's first action within 6 frames: `drive reversal` from the battle stat DrvRev / ATK_CTA_4, `super` from Super1/2/3/35 or the super drain, `od` from a 2-bar drain on a special, `special` for a meterless special; how it went: hit, traded, blocked, whiffed, beaten; the attacker's punish), pairs it with the attacker's `oki_strings` string (same replay, round and attacker, first press within 1 s) for the choice (meaty / throw / jump pressed; bait / block / walk back / held covered) and `hits` for damage, and writes one `wake_ups` row per wake-up. Scored wake-ups are the ones where the defender could reversal (2+ Drive and not burnt out, super for a super `frame_data\<char>.json` `invuln` marks invincible, or a reversal that spent Drive or super). Score: reversal = punish - damage taken + resource value; no reversal = the oki string's net damage when pressed, or that minus the attacker's usual oki value on that defender when covered (the set's own meaty / throw wake-ups when 5+, else the calibration's character value). Resource value: Drive bars x the defender character's Drive bar value + super bars x the super bar value, + the burnout cost when the spend burnt them out, + the insurance value for an invincible super spent while burnt out. Counters per attacker in `set_stats` / `game_stats` (`rev_*`; metrics `reversal_economy`, `rev_covered_pct`, `rev_hit_pct`, `rev_bait_payoff_per`, `rev_round_costing`, `rev_after_shown_cover_pct`; the reversal counters count only reversals that spent Drive or super), plus each player's burnout exposure (seconds and damage taken burnt out vs not, cornered vs midscreen, only frames where the opponent is free to act; burnout by super bars held; rounds with a burnout and lost; stuns; group Drive). **Calibration:** `py tools\cli.py reversal calibrate` writes `tools\reversal_calibration.json` from sf6.db: Drive / super bar values per character (damage one more bar adds to a combo from the same starter and hit kind, a within-group regression like `work\combo_efficiency.py`; pooled under 100 Drive / 50 super combos), the burnout cost (extra damage taken per exposed second burnt out, weighted by corner / midscreen time, x the exposed seconds per burnout), super insurance (burnout with an invincible super available vs without; uncalibrated where `frame_data` has no `invuln`, which is every character as of 2026-12-15), the oki value per attacker character, and `one_hit` (median combo damage, the round-costing line: a reversal is round-costing when it hit, left the attacker at or below `one_hit`, and the attacker lost that round, from `games.round_winners` matched to the players' current or past names; a round whose winner can't be matched keeps the life rule alone; the round-loss condition added 2026-12-15 after an OD Flash Kick was marked round-costing in a round the attacker won). Then `reversal rescore` recomputes every score and `rev_*` counter from the stored rows (database only, seconds). `reversal backfill [--set KEY]` rebuilds `wake_ups` and the counters from the captures (about 7 minutes for every set; backs up first); `reversal show SET_KEY [--player NAME]` prints a set's wake-ups with their scores for a review. It doesn't read `whiff_windows`, so `defense_backfill.py` and it can run in either order.

**Tick-throw economy (2026-12-15, shog; design in `work\proposals\tick-throw-economy.md`):** a Structure and conditioning pair for throws that lose to a jab. `shotokan\tickthrow.py` runs as the ingest step `tickthrow` (after `reversal`) from the database only (the set's `pressure_strings` / `oki_strings`, `after_block`, `hits`, `events`) and writes per-player counters into `set_stats` (`tt_*`, set-level only). **Plant:** tick throws = the player's throw recorded as the next row of their string right after their own blocked button (any button, not a throw) at block advantage +1 or worse (`block_adv`: measured, else the wiki's; a measured value below -10 is a mismeasure and the wiki's is used; sf6-coach-shog "Throw timing against jabs"); how each went: landed (a throw hit by the player in the string's window: from its start for 5 s, not past the next string's start), teched (the string's result `teched`, or a `throw tech` event by the opponent there and no hit), got hit, whiffed (minus a `Whiff punished` hit there), unclear. A throw after a press that ended the string (a minus medium / heavy, the third light) has no row and isn't seen. **Harvest:** before vs after the set's first tick throw (round-timer order, whole seconds; an `after_block` exit belongs to the latest string that started at or before it), the opponent's press rate after the player's blocked lights at +1 or worse (`after_block`, not chained / cancelled, action `press` = a strike) and the player's frame traps and delayed (`gapped`) buttons right after such a light (hit, got hit, exchange value; gapped mixes deliberate delays with sloppy gaps). Sets with no tick throw by the player give a control: the same counts for the first vs second half of the set's strings. **Exchange value** (the whole exchange the data sees): the press's own result (its combo from the `hits` row, a landed throw's damage, a whiff punish) plus, when that press ended the string with a hit that knocked down (`hits.knockdown`), the next string in the round if it is an oki string by whoever landed the hit within 6 s. **Headline:** per set `tt_econ` = the tick throws' exchange value + harvest uplift ((value per trap / delayed press after - before) x the presses after; 0 when either side has none, which is most sets); registry `tick_throw_economy` = `tt_econ` / `tt_n`, plus `tick_throws` (per round), `tick_throw_share_pct`, `tick_throw_landed_pct` / `got_hit` / `teched` / `whiffed`, `tick_throw_value_per`, the harvest rates `tt_*_pre` / `_post` and the control `tt_ctl_*` (group Offense). `py tools\cli.py tickthrow backfill [--set KEY]` rebuilds the counters for every set from the database (about 30 s; backs up first); rerun it after `turns_backfill.py`, which rebuilds the strings and `after_block`. `tickthrow show SET_KEY [--player NAME]` lists a set's tick throws and trap / delayed presses with their values for a review. Focus items `throw_at_disadvantage` (ratio `tt_got_hit` / `tt_n`), `throw_after_2hp` and `tick_throw_economy` read it.

**Throw share of turns (2026-12-16, the throw-aversion report, requested by shotokan-coaching; idea in `work\proposals\concept-ideas.md`):** throws per opportunity rather than per round (a per-round count mostly measures winning: winners get more knockdowns and so more turns). `tickthrow.turn_share` runs inside the `tickthrow` step (after `reversal`, which writes `wake_ups`) from the database only and writes per-player set_stats counters for both players of every set (0 = none, not unknown): `ts_wk` (the opponent's wake-ups, `wake_ups` rows with the player attacking, pressed on or not), `ts_wk_throw` (of those, the oki choice was a throw, `wake_ups.choice` 'throw', and the oki string's first real press, not an approach or frame kill, was a normal throw `Throw attempt`; a throw set up with a whiffed button or a Drive Rush first counts), `ts_prs` / `ts_prs_throw` (the player's pressure strings / those with a normal throw on any press), `ts_turns` = `ts_wk` + `ts_prs`, `ts_throw_turns` = `ts_wk_throw` + `ts_prs_throw`; command grabs apart: `ts_wk_cg` (choice 'throw' whose first real press was a landed command grab: result 'throw' on a move that isn't `Throw...`), `ts_prs_cg` (a landed command grab and no normal throw), `ts_cg_turns` (a whiffed command grab has no common name and isn't seen, so these are floors; Cammy's Hooligan > Fatal Leg Twister and similar grabs count here); `ts_thr_landed` (normal throws landed, `hits` starter 'Throw') and `ts_thr_connected` (+ the opponent's `throw_techs`). Registry (group Offense): `throw_turn_share_pct`, `oki_throw_share_pct`, `pressure_throw_share_pct`, `cmd_grab_turn_share_pct`, `knockdowns_scored` (per round), `throw_connected_landed_pct`; bases `ts_turns`, `ts_wk`, `ts_prs`. `py tools\cli.py tickthrow backfill` fills every set (about 50 s; the `tt_*` counters come out identical). The report section `win_vs_expected` (`reports\winrate.py`) bins player-sets by any registry metric's per-set value (a rate's num / den in that set, a count per round; no value when the denominator is 0) against the MR-expected win rate 1 / (1 + 10^((opp MR - MR) / 400)) over decided, non-excluded sets with both MRs known and `min_rounds`+ rounds (default 4), in any comparison group; won - expected carries a 95% range (1.96 x sqrt(sum p (1 - p)) / n), and extra columns are registry metrics pooled per bin. Checked against the analyst's `work\throw-aversion-2026-12-16\build_data.py`: every counter equal on all 4,508 player-sets once command grabs are added back; the analyst's oki share counted command grabs on wake-ups (421) but not in pressure strings, so 223 player-sets (Alex, Zangief, Manon, Arjun, E. Honda, Cammy, Blanka, Jamie, Akuma, AKI) change bin, 106 of them to no throw at all.

**Punish starters (2026-12-16, shog via Discord):** for every block punish window the defender punished, the starter they chose against the best one they had. Before, `punish_windows` had no link to the punish combo and `adv` was NULL on every punished row (the punish cuts the recovery short, so the free frame is never seen); a timer join matched 245 of 377 of the player's windows. **From the capture** (`shared_core_analyze.block_punish_windows`, analyzer and `cli.py punish backfill`): `adv` on punished windows from `margin_frame - action_frame` on the attacker's last move part (the first frame from the window start with `margin_frame < end_frame`; a DP's rising part runs into its landing with `margin_frame == end_frame`), `adv_src` (`recovery` / `margin`); on 248 completed windows in 150 captures the margin count equals the measured advantage in 236. `reach_dist`: per frame from the window start, the centre distance from where the defender stood to the attacker, NULL while airborne, up to the hit. The link is frame-exact: `capture_combos()` (split out of `analyze()`, output byte-identical) builds the game's combos, and `link_punish_windows()` pairs the window with the defender's combo whose first hit is within 3 frames of the frame the attacker was hit; ingest maps it to the `hits` row by (replay, first-hit frame) and stores `punish_hit_id`, `punish_starter`, `punish_damage`; the backfill maps it by combo index (the n-th combo is the game's n-th `hits` row, checked against round, timer and attacker), else by round + timer + attacker when the stored hits came from an older analyzer and that is unique. `attacker_char` / `defender_char` name whose move it is (shog, 2026-12-16: every move shown says its character, "Ryu 3HP (-18)", "Cammy 2HP"). **The judgement** (`shotokan\punish.py`, ingest step `punish` after `tickthrow`, database only): `adv_used` = `adv`, else `wiki_adv`; bands `adv_band` 4-6, 7-10, 11+. Candidates are the punisher's library routes (`tools\combos\<char>.json` through `lethal_check.library`) from a ground starter (no jump-ins, Drive Impact / Reversal / Rush, dive kicks, throws or "X > Y" follow-ups), same position (corner within 2.5 units), links a punish counter allows (`lethal_check.route_need` <= PC), Critical Art only at 25% life or less, Mai's stocks, and **the Drive and super the player spent on the punish they did** (decision: the question is the starter, so a meterless punish is compared with meterless routes and a punish into a super with routes up to that super; `best_meterless_*` keep the no-resource answer). Value = the route's median damage from punish-counter uses, else counter-hit (the same 1.2x first-hit scaling), else clean hits, 2+ uses; a starter's value is its best route. A starter is available when its startup <= |adv| (the wiki's `frames` / `hit` for ground normals and target combos, else `tools\frame_data\startup_measured.json`: the 10th percentile of `action_frame + 1` at the first hit of the combos it opened, 3+ combos, written by the backfill; on normals it equals the wiki startup exactly) and it reaches on some frame startup-1 .. |adv|-1 with the attacker grounded: `yes` within its confirmed reach + 0.1 (the larger of `frame_data` reach p90 and the library's farthest landed distance `max_dist`, the lethal check's rule), `no` past its farthest contact + 0.3, else unknown. Verdict (`starter_verdict`): `suboptimal` when a `yes` starter beats max(damage dealt, the used starter's value) by 15% of its value and 300 damage; `unknown` when only an unknown-reach / unknown-startup starter would, or the advantage, link, route row or library is missing (`verdict_note`); else `optimal`. `damage_gap` = max(0, best value - damage dealt) on judged punishes (starter and execution together). Counters per defender in set_stats (set-level): `pst_n`, `pst_opt`, `pst_gap`, `pst_unknown` and per band `pst_n_46` / `_opt_` / `_gap_` (`46`, `710`, `11`); registry `punish_starter_optimal_pct`, `punish_damage_gap` and `punish_starter_optimal_<band>_pct` / `punish_damage_gap_<band>` (group Defense). Migration `0008_punish_starter` fills the characters from `games`; `py tools\cli.py punish backfill --workers 8` reads every capture once (no full re-analysis), rebuilds `punish_windows` (and `punish_windows_*` / `punishes_landed_*`), rewrites the startup calibration and scores every set (2026-12-16, about 5 minutes with 10 workers, 6,416 captures, 11 old-layout captures skipped: the windows and punishes came out the same as before (15,261 / 3,074); all 3,074 punishes linked by combo index; advantage known on punished windows 3,064 of 3,074, 3,052 from margin_frame, against 1,094 of 3,062 (wiki only) before; on all windows 15,251 of 15,261 against 13,262 of 15,230; where the wiki has the move, the margin count is within 2 frames of it on 934 of 1,084 (86%), within 5 on 1,024 (94%): multi-hit and late-blocked moves; verdicts 1,966 optimal, 990 suboptimal, 118 unknown); `punish rescore [--set KEY]` rescores from the database alone (after a combo library rebuild or a frame data change); `punish show SET_KEY [--player NAME]` lists a set's punishes for a review. The MCP `block_punishes` returns `punish_starters` and names every move with its character (web repo `docs/mcp.md`). `punish_backfill.py` is now a wrapper around `punish backfill`.

**Coaching spots (2026-12-16, shog approved three tracked fixes proposed by the Full review of the 2026-12-16 Grozznuy training set):** `shotokan\spots.py` runs as the ingest step `spots` (after `punish`; it needs `wake_ups` from the `reversal` step) from the database only and writes per-player counters into `set_stats` (set-level only). General: any player, any character. **Gapped light pairs** (`glp_n`, `glp_gapped`; registry `gapped_light_pairs_pct`, Offense): in the player's own `pressure_strings` / `oki_strings`, every adjacent pair (idx, idx + 1) of a blocked light (5LP, 2LP, 5LK, 2LK, `tickthrow.LIGHT`) and a strike that isn't a light, not a throw, not a Drive Rush / dash (`approach`) or frame kill, judged against the light (kind `blockstring` = chained or cancelled before the defender was free, `frame trap` = gap <= 0, `gapped` = gap > 0); jumps and air moves have kind `unknown startup` and are left out. Gapped = gap 1-15 frames; pairs with a gap of 16+ frames (`DELAY`) leave both counts (shog, 2026-12-16: likely deliberate delays, not links; they were 27-29% of the Cammy pairs). **Keypoint reversal cover** (`kr_n`, `kr_covered`, `kr_rev`, `kr_rev_hit`; registry `keypoint_rev_cover_pct`, `keypoint_rev_hit_pct`, Offense): the opponent's wake-ups (`wake_ups`, the player attacking) at a keypoint while the opponent has a reversal ready (`def_super` >= 3, or `def_drive` >= 2 and not `def_burnout`; whether the character's OD special is invincible isn't checked). Keypoint, decided 2026-12-16 from results only, never from life: **round point** = winning this round wins the game (the player has won rounds-to-win - 1 rounds of this game; `games.round_winners` matched to the players' current or past names by `reversal.round_losers`; rounds to win = the most rounds either player won in the game, at least 2); **game point** = winning this game wins the set (`sets.format` names a target FTn, e.g. Ranked FT2, and the player has won n - 1 games by `games.winner_player_id` in game order; every round of that game). Training and custom blocks counted in games have no game point; a round whose winner can't be matched counts as not won (a keypoint may be missed, never added). **Lethal** (added 2026-12-16, shog) = a reversal the opponent can afford would kill the player, whatever the score and gauges above: `wake_ups.att_hp` <= its likely damage. Affordable: SA1 with 1+ super bar, SA2 2+, SA3 3, CA 3 with the opponent at 25% life or less, OD with 2+ Drive and no burnout; only levels the opponent's character has used as a wake-up reversal somewhere in sf6.db (`frame_data` marks no invincibility). Likely damage (`spots.reversal_damage`, cached per process): the median `wake_ups.rev_damage` (the reversal combo's damage from its hits row) of that character's reversals of that level that hit or traded, 3+ of them (`MIN_SAMPLES`), else that level's median over every character (SA1 2,000, SA2 2,800, SA3 4,000, CA 4,500, OD 1,680 on 2026-12-16); `frame_data` has no damage column. The lethal rule added 4,690 keypoint wake-ups that were neither round nor game point (4,978 more were both). Covered = `wake_ups.covered` (bait, block, walk back, held), built on the 2026-12-16 `reversal.py` fix (a meaty beaten by a reversal that hit is `meaty`, not `bait`). **Minus-light throws** (`mlt_n`, `mlt_throws`, `mlt_taken`, `mlt_teched`, `mlt_beaten`; registry `minus_light_throw_taken_pct`, `minus_light_throws_taken`, Defense): `after_block` rows where the player left blockstun from the opponent's light, not chained or cancelled, measured at -1 or worse for the opponent (measured advantage only: no measured value or a mismeasure below -10 = left out, since the wiki's value can't see a meaty or a Drive Rush) and the player's fastest light (`frame_data` `frames`) starts by 5 - advantage (a throw is 5 frames and wins no tie, sf6-coach-shog "Throw timing against jabs"; every character has a 4-frame light). Throw attempts: `thrown` matched to a hits row with starter `Throw` up to `LOOKBACK` = 2 round-timer seconds after the exit (the hold runs before the damage; command grabs left out), `teched`, `hit first` with a hits row by the player on the opponent's `Throw attempt`, or a whiffed throw (`whiff_windows` `throw_kind` `throw`, result `nothing` / `hit first`). Taken = thrown. A walk-up throw inside the 45 frames counts; jab range after pushback isn't measurable. Backfill (2026-12-16, 2,660 sets in about 35 s; after the 16+ gap and lethal changes): 12,985 judged pairs (5,408 gapped), 50,408 keypoint wake-ups (13,732 covered), 24,385 minus-light exits with 1,665 throw attempts (1,086 taken). `py tools\cli.py spots backfill [--set KEY]` (backs up first; rerun after `turns_backfill.py` or `reversal backfill`), `spots show SET_KEY [--player NAME]` for a review. Focus items `gapped_light_pairs`, `keypoint_rev_covered`, `minus_light_throw_taken` (ratios of these counters).
**Round starts (2026-12-15, shog after the Exous set; carry approved from `work\proposals\concept-ideas.md`):** `shotokan\roundstart.py` runs as the ingest step `roundstart` (after `extras`, which writes `press_outcomes`) from the database only (`hits`, `combo_routes`, `press_outcomes`, `games`, set_stats `rounds`) and writes per-player counters into `set_stats` (`rs_*`, set-level only: the repeats need the whole set). **Opening window:** round timer 95+ (99..95, the first 5 timer seconds): decision presses per timer second fall from 17.3k at 99 to a flat ~8.9k by 95, and 84% of rounds' first hits land in it; the site's `round_openers` (first decision press) uses the same cut. **First hit:** the round's first `hits` row in the window (`hit_id` order is frame order); a same-second mutual hit is a trade (`rs_trades`), no first hit; opener = its starter. **Opening exchange:** every hit starting within 6 s of the first hit (the combo and the oki after its knockdown: 99% of the opening hitter's next oki hits start within 6 s); `rs_net` = the player's damage minus the opponent's (a round with no hit in the window = 0). **Carry:** the hitter's last hit in the exchange left the victim within 1.5 raw units (0.75 squares; the `corner_time` zone) of the wall behind them (`combo_routes.back_dist_end`) and the victim landed nothing after it (`rs_carry` / `rs_carry_n` for the player's opening hits, `rs_opp_carry` / `rs_opp_carry_n` for the opponent's); the opening hitter wins 73.5% of rounds when the victim ends cornered, 51.3% when not (11,642 decided rounds). **Repeats (adjustment):** once an opener has landed first on the player in a set, each later round of the set in which the opponent tried it again in the window (a `press_outcomes` press, 'Throw attempt' = Throw, or a hit) is an opportunity (`rs_repeat_opps`); a repeat (`rs_repeat`) = it landed in the window again; sets with no `press_outcomes` have none. Registry (groups Neutral / Position): `round_start_first_pct`, `round_start_opp_first_pct` (over `rounds`), `round_start_net` (per round), `opener_repeat_pct`, `round_start_carry_pct`, `round_start_cornered_pct`. `py tools\cli.py roundstart backfill [--set KEY]` rebuilds every set (about a minute; backs up first; rerun after `capture_extras` rebuilds `press_outcomes` or `turns_backfill` / a re-ingest changes `hits`); `roundstart show SET_KEY [--player NAME]` lists a set's round starts round by round. The focus items R1st, OppR1st, RSnet, RSrep, RSCarry and RSCorn read it.

**Structure and conditioning (2026-12-13; sf6-coach-shog Theory #2, first called Plant and Harvest):** `shared_core_structure.py` reads a set's `pressure_strings` / `oki_strings` and writes per-player counters into `set_stats` (`sc_p_*`, `sc_o_*` for the first and last third of the set's strings, sets with 6+ strings of that kind; `sc_cond_*` / `sc_nocond_*` for the second half after 2+ oki throws landed in the first half, or none). The rates are registry metrics `sc_*` (group Offense). Set-level only, so nothing goes into game_stats. It runs as the ingest step `structure`; rebuild every set with `py tools\shared_core_structure.py history\sf6.db`.

**Missed lethals with the super unspent (2026-12-13):** `lethal_check.py` sets `lethal_chances.super_unspent` when the killing route spends a super and the route taken spent none, and counts `lethal_super_unspent` and `lethal_missed_burnout` per player. It runs from the database: `py tools\lethal_check.py history\sf6.db --all`.

**Character objects from the projectile log (Blanka-chan dolls, 2026-12-12):** `shared_core_doll.py` reads the capture's experimental `projectiles` log (game work slots), finds the doll by its `mMasterActId` (935 / 936 / 937) and writes one `doll_setups` row per doll (placed on a knockdown or not, trigger, what both players did, outcome while it was out). The analyzer runs it per game (`dolls.json`), ingest stores it with `doll_*` metrics, and `py tools\doll_backfill.py history\sf6.db` rebuilds Blanka games from the captures. Another character's set-play object (a stock, a trap) follows the same pattern: a module, a table in schema.sql and layers.py, metrics, a backfill.

**Projectiles (2026-12-13):** `shared_core_projectiles.py` turns the capture's `projectiles` log into one `projectiles` row per object: the throwing move (the object's `mMasterActId` is the owner's action ID on the frame it appears), `kind` (fireball / object / super / unknown), situation, outcome from the object's own contact frame and `hit_st` (hit, blocked, parried, absorbed, clashed; jumped / whiffed without contact; `perfect_parry` flags a parry that was perfect, `hit_st` 0x00400000, 2026-12-14, migration 0004 filled the older rows and counters), the defender's response and how early (`react_frames`, `react_gap`), the thrower's next action, who was hit first in 2 s and the net damage. Kind and flight for captures without positions come from `frame_data\projectile_speeds.json`, fitted from every capture by `py tools\projectile_speeds.py` (distance at contact = offset + speed x frames, per character and action ID; `overrides` in the file are hand fixes a refit keeps; `--cache` / `--from-cache` refit without rereading captures). Rerun it after big batches or a patch, then `py tools\projectile_backfill.py history\sf6.db [--workers N]` (backup first). Capture v3.7 (mods repo) logs each live slot's position (`projectile_pos`), which the fit uses directly as it arrives. Fireball metrics (`fireball_*`, `fireball_faced_*`, including the perfect-parry rates) count kind fireball thrown while the defender was free, only from games with a projectile log (games.json `projectile_log`; an empty log is unknown, not zero). The doll module reads the same log for Blanka set play.

**The manual (2026-12-15, shog):** the site's `/manual` explains the features, pages, metrics and architecture and keeps
track of them over time. `shotokan\manual.py` collects (in `sources()` order) the web repo's `docs\overview.md`,
`docs\pages\*.md`, `docs\data-model.md`, `architecture.md`, `analysis-methods.md` and `situations.md`, and this folder's
`docs\data-model.md`, `ARCHITECTURE.md` (its "Feedback loop" section also as a page of its own), `architecture-diagram.md`
and `agents.md`; plus `metrics.json` (the registry) and `index.json` (sections, titles, sources). Links between the docs
become manual links. **Anonymizing** (`sanitize`): `OVERRIDES` (exact text -> hand wording) first, then the real name and
in-game name -> "the site owner" (`<player>` inside code), the CFN ID -> `<CFN ID>`, the site host -> "the site",
local-only skills dropped or "a local skill", `skills.anonymize(..., 'plugin', pronouns=False)` (coaching folder ->
`%SHOTOKAN_HOME%`), and every sf6.db player name (4+ characters, minus `NAME_OK` words such as Mermaid keywords) ->
"[player]"; the build lists the names it redacted, so a word that is also a player name can go into `NAME_OK`. **Leak
check** (`leak_check`): the agents check's patterns (private strings, CFN-like numbers, drive paths, replay IDs / set keys,
review folders, the host, local skills, the real name, sf6.db player names), with the site's own stack words (nginx, SSH,
EC2) allowed, over every file, every CHANGELOG entry and every metric meaning as the site shows it (`attribution`: dated
"(Name, date)" tags -> the date, the same rule `api\app\queries\manual.py` applies to `metric_defs`). A leak stops `manual
build` and `cli.py publish`; `manual check` also flags a stale override. **Versions:** content-addressed in `manual\`
(`paths.MANUAL`): a version is stored only when a file changed, at most one a day (local date; later changes that day roll
into it, and a day that ends where the day before was drops its version); blobs no version uses are deleted. `cli.py
publish` runs `manual build` before `publish.py`, and `publish.json` `manual_dir` makes `publish\derive\manual.py` copy the
whole store into the snapshot (`manual_versions`, `manual_blobs`, `manual_timeline`), where `validate()` checks every hash
and refuses CFN-like numbers or drive paths. The live `/manual/metrics` page reads the snapshot's `metric_defs`, so it never
drifts; older versions show their `metrics.json`. The timeline (`timeline.json`) is rebuilt each time from the web, tools
and claude-brain CHANGELOGs. Every uploaded snapshot holds the whole history: `cli.py manual restore SNAPSHOT.db` adds back
what the store lacks. `manual status` prints versions, sizes and the growth per version; `manual tag DATE TEXT` sets a
milestone; `manual check` is the read-only dry run. A new doc for the manual: add it to `sources()`, then `manual check`.

**Hourly publish (2026-12-15, shog):** data-only, so new sets reach the site and the MCP without a manual publish. The
scheduled task "SHOTOKAN hourly publish" (runs as shog only while he is logged on, so Windows OpenSSH reaches his ssh-agent;
hidden; no second instance) runs `tools\batch\publish_auto.ps1`, which runs `py tools\cli.py publish auto`
(`shotokan\publishing.py`). One run, under an OS lock on `tools\batch\publish_auto.lock` (overlapping runs skip):
1. **Defer** (exit 0, log `deferred`) when `sf6.db` or `sf6.db-wal` was written in the last 10 minutes (an ingest, a queue,
   a backfill; no tool keeps a lock file, so the file times are the marker) or a `shotokan_web-*` file in `publish\out` is
   that new (a manual publish building or uploading; builds the state already knows, such as the last upload, don't count).
2. **Change detection.** `fingerprint()` hashes what a snapshot is built from: every sf6.db table `publish.py` copies (its
   `SOURCE` / `SOURCE_ONLY`, read from its source; only the kept columns, `settings` only the kept keys), read-only so the
   WAL isn't touched; the folders `publish.json` names (observations `*.md`, reports `*.html`, frame data and combo library
   `*.json`, the manual store's `versions.json` / `timeline.json`); the manual's sources and the three CHANGELOGs;
   `publish.json`; the publisher's code (`publish.py`, `common.py`, `schema.sql`, `derive\*.py`); `metrics.py`,
   `store\schema.sql`, `store\layers.py` (about 11 s). A quick digest of file times and sizes skips the hashing when
   nothing was touched. Equal to the fingerprint of the last upload: log `no changes`, exit 0.
3. **New sets** (count or newest `ingested_at` differ): back up (`backup_recent`), then `flag_ranked_notables.update`. The
   full combo-sheet rebuild (`character_combos.py DB`) runs only with `--combos` (rule 4: the ingest's `combos` step already
   rebuilt the set's characters).
4. **The manual publish's path:** `prepare()` (metric_defs, backup retention, build retention, `wanted sync`, `manual build`;
   a leak stops the run), `publish.py --dry-run` (stops on `VALIDATION FAILED`), then `publish.py --upload <that build>
   --target <publish.json upload_target>` (compressed per `compress_upload`). `publish.py` runs scp / ssh with
   `BatchMode=yes`, `ConnectTimeout`, keepalives and hard timeouts (a locked agent fails at once), with Windows OpenSSH first
   on PATH. A build that failed to upload is reused next hour if the inputs haven't changed since.
5. **Health check:** `ssh -o BatchMode=yes <admin_host> curl -s 127.0.0.1:8100/healthz` must say ok with the uploaded
   snapshot's id (3 tries). It also notes when the server checkout is behind origin/main; server code updates and container
   rebuilds stay manual (the publish skill's Stage 3).
6. **Prune** `publish\out` (below), then one log line in `tools\batch\publish_auto.log`: time, `no changes` / `deferred (why)`
   / `published <id> sets N newest DATE (what changed)` / `failed <reason>`, seconds, and `N sets since obs-NNNN (time)` (sets
   ingested after the newest observation, i.e. the last findings recount, which stays with manual publishes). A failing run's
   whole output goes to `publish_auto_failures.log` (rotated at 2 MB, 3 kept); the latest run's to `publish_auto_last.log`.
`publish auto --check` says what the fingerprint sees and does nothing; `--force` publishes unchanged inputs. Manual publishes
keep the state too: `cli.py publish` (the dry-run build) records the build's fingerprint, and `cli.py publish --upload SNAP
--target ...` marks it uploaded, so the next hourly run doesn't send the same data again (`publish.py` run directly doesn't).
**Local build retention** (shog, 2026-12-15): `publish\out` keeps the newest 3 builds plus the newest build of each of the last
7 days (dates from the file name); stray `shotokan_web-*.db.gz` / `*.part` over 2 hours old go too; nothing else in the folder
is touched. `cli.py publish prune [--dry]`, also run by `cli.py publish` and after every hourly upload. (348 builds, 57 GB
before the first prune.) The server keeps its last 5 snapshots (`swap_snapshot.sh`); `publish.py --out` keeps 5 locally.
The hosts come from `publish.json` (`upload_target`, `admin_host`), never from package code.

**Add or change a skill:** edit `.claude\skills\<name>\SKILL.md` (references in `skill-refs\<name>\`); a new one goes
into `skills.py` `SHARED` or `LOCAL`; then `py tools\cli.py skills export` and `skills check`, and add a row to the tools
repo's `skills/README.md` when it's shared.

**Add or change an agent:** edit `.claude\agents\<name>.md`; a new one goes into `agents.py` `SHARED` (or matches
`LOCAL_PREFIX`); then `py tools\cli.py agents export` and `agents check`, and update the role table here and in `agents.md`.

**Rebuild after a loss:** sf6.db backups are `history\sf6.db.bak-*`. Without one: re-ingest every `reviews\*\meta.json`
(record + facts + aggregates), then `py tools\cli.py db restore-review history\review-export` (review layer).

## Agent workflow (2026-12-15)

The main session is the coordinator: it talks to shog, plans, hands work to agents (`.claude\agents\shotokan-*.md`),
publishes, and commits or pushes when shog asks. The local agents name shog, his paths and real opponents; the public
copies are generated (2026-12-15): `py tools\cli.py agents export` writes anonymized copies to the claude-brain plugin's
`agents\` (Claude Code loads them as `shotokan:shotokan-reviewer` etc.), and `agents check` must say `agents in step` before
a commit. How others install and run them, with no personal data: [agents.md](agents.md).

Export (`shotokan\agents.py`): per-agent `OVERRIDES` (exact local text -> hand wording) first, then the rules: dated
"(shog, date)" tags and "(e.g. obs-NNNN ...)" examples dropped, `skill-refs\<skill>\<file>` -> "the <skill> reference <file>",
local-only skills (`skills.LOCAL`, `*-exdojo`) dropped with their parenthetical or replaced by "a local skill", the CFN ID ->
`<player CFN ID>`, the in-game name -> `<player>`, then `skills.anonymize(..., 'plugin', pronouns=False)` (real name -> "the
player", coaching folder -> `%SHOTOKAN_HOME%`). Frontmatter keys plugins ignore (`permissionMode`, `hooks`, `mcpServers`,
`initialPrompt`) are dropped. The leak check: the skills leak list, the real name in any case, CFN-like 9-10 digit numbers,
drive paths, replay IDs and set keys, review folder names, server hosts, local skill names, and every sf6.db player name
(`players` + `player_names`, 4+ characters, whole word, minus `NAME_OK`, plus `shotokan.json` `export.private_names`). A local agent reworded so
an override no longer matches shows as a stale override: fix the override in the same piece of work.

| Agent | Does | Writes | Model |
|---|---|---|---|
| shotokan-recorder | Buckler IDs, capture queue, batch_record.py (OBS), file checks, gzip | `replays\` | haiku |
| shotokan-reviewer | one set: manifest, blind prediction, analyzer, ingest, Quick / Full review docs | sf6.db (that set), `reviews\` | opus (sonnet for Quick) |
| shotokan-analyst | report specs and builds, coaching and data questions, observations at publish | `reports\`, `work\`, `observations\`, meta-docs drafts | opus |
| shotokan-engineer | analyzer, package, metrics, migrations, web code, the docs | `tools\`, docs, repo clones, sf6.db via `db migrate` | opus |
| shotokan-checker | read-only check of reviews, reports and new observations against the rules and the data | nothing | sonnet |
| shotokan-researcher | proposes skills, concepts, metrics, features, sources; follow-ups to new observations | `work\proposals\` | opus |

Rules: one sf6.db writer at a time, enforced by the writer lock (below; ingests, migrations, backfills, publish run one
after another; reads can overlap under WAL);
one recording at a time, only while shog isn't playing; hand-offs go recorder → reviewer → checker → coordinator →
publish, and nobody opens a set's results before the reviewer has stored its prediction (the reviewer's fresh context
keeps the prediction blind); the engineer tests on a backup and never publishes; agents report summaries, not output
dumps. Small jobs (one Quick set through `queue run`, a single query) stay with the coordinator: each agent starts cold.

**The sf6.db writer lock (shog, 2026-12-15; `shotokan\store\lock.py`).** Rule: one writer. A lock file next to the
database (`history\sf6.db.lock`, JSON: kind, owner, pid, session, host, started, expiry) says who is writing. Taking it
is atomic (O_CREAT | O_EXCL), so two writers can't both have it.
- **Process lock, automatic.** `store.connect()` (writable) and `store.ensure()` take it for the rest of the process, so
  every package writer holds it: `review ingest` (the whole pipeline, all steps), `db migrate`,
  `db delete-set`, the `reversal` / `tickthrow` / `roundstart` / `punish` backfills, `inbox import`, `wanted` and `publish auto`;
  `character_combos.py` takes it in its `__main__`. Re-entrant in one process; released when the process exits; a lock
  whose pid is no longer running is stale and is taken over (moved to `sf6.db.lock.stale`).
- **Session lock taken by `queue run` (2026-12-16).** `queue run` starts child processes (quick_review_reads), which can't share
  the parent's process lock, so unless the caller already holds a session (`SHOTOKAN_SESSION` set) it takes a session lock
  `queue-run-<pid>` (12 h, `bind_pid`: it also goes stale as soon as that process dies), passes it to its children through
  `SHOTOKAN_SESSION`, and releases it at the end. The hourly publish waits while a queue run is going.
- **Session lock, by hand.** `py tools\cli.py db lock acquire LABEL [--hours H]` claims sf6.db for a whole piece of work
  (a bundle review, a set of backfills) across many commands; default expiry 6 h, `db lock release LABEL` ends it,
  `db lock status` shows the holder. While it is held, only processes started with `SHOTOKAN_SESSION=LABEL` in their
  environment write (under the session, no file of their own); any other writer is refused with the holder's details
  (`Locked`; the CLI prints `refused: ...` and exits).
- **publish auto** defers while a live lock is held (`publishing.busy`), and takes the process lock itself before it
  writes (backup, notables, metric_defs). Readers (`readonly=True` connections, the snapshot build) never lock.
- Scripts that open sf6.db with plain `sqlite3.connect` and write without going through `store` aren't covered (the
  ingest's own steps run inside the ingest's lock); new writers call `store.connect()` or `lock.hold()`.

Observations at publish (shog, 2026-12-15; shotokan-publish Stage 1b): coordinator runs the recounts → analyst runs
`findings recount`, drafts `observations\obs-NNNN.md` and the meta-docs edits → checker verifies the numbers →
coordinator decides, publishes, commits and pushes meta-docs → researcher reads the new notes and proposes follow-ups.

## Feedback loop (2026-12-15)

shog approved a loop that makes reviews improve over time: each review shows whether last session's fixes worked, and
each correction shog makes to a review changes the skill or file that caused it. Both halves live in `feedback\`
(`paths.FEEDBACK`, outside `tools\` because they are one player's data; not synced to the repos).

**Focus tracker: `feedback\focus.json` + `py tools\cli.py focus`** (`shotokan\focus.py`). `focus.json` names the player
(CFN ID), the character and the tracked items. Each item has a key, label, short column name, how it is computed, a
target (`better`: higher / lower / null = closer is better; `target_note` marks a provisional one), the date added and why:
- `ratio`: `num` / `den` set_stats counters summed over the sets (pooled, never a mean of per-set rates). `metric` names
  the registry metric it mirrors (e.g. `anti_air_pct`, `oki_reversal_beaten_pct`, `lethal_pct`, `burnouts` with den
  `rounds`); `focus.load()` refuses an item whose num / den disagree with it.
- `query`: a function in `focus.QUERIES`, called with the item's `params`, returning (num, den) per set. `oki_after_combo`:
  the player's oki string right after a combo whose route ends in a given move (same game and round, first string that
  starts after the combo's first hit and within 6 s, the combo being the player's latest before it), its first real press
  (not an approach or frame kill), a frame-kill condition, and either the share of blocked presses measured at a given
  advantage (`measure: adv`, measured advantage below -10 left out as a mismeasure; a press the attacker chained or
  cancelled from has no measured advantage and isn't counted) or how often that press was chosen (`measure: count`).
  `oki_string_share`: a field of the report's oki string classification (`reports\strings.load`, the `strings` profile
  rows "Opens with a throw" and "Frame kill before the string"), so the two never disagree.
  Added 2026-12-15 (from a set review): `tech_attempts_struck` (hits labelled 'Throw tech attempt' over every tech
  attempt: `events` 'throw tech' + `whiff_windows` throw_kind 'tech' without punisher_state 'CATCH', the rows the
  2026-12-15 analyzer fix removed, + struck attempts with no whiff row; wake-up and blockstun attempts pooled);
  `oki_followup_kept` (after a blocked oki press, e.g. 2HP, whether the next action keeps the turn: throw, shimmy, Drive
  Rush, or a tight press that is a light, not minus on block, or chained / cancelled; judged by the choice, not the
  outcome); `moves_punished` (hits on the player with given victim_move prefixes and lenses, per round from set_stats
  `rounds`); `throw_after_blocked` (the player's throw recorded right after their own blocked button matching a regex at
  or below a block advantage, `max_adv` null = any advantage; in oki and pressure strings, and how often it got hit; block advantage
  by `tickthrow.block_adv`). 2026-12-15 (tick-throw proposal): `throw_after_minus_light_beaten` became `throw_at_disadvantage`
  (any own blocked button at +1 or worse, the registry `tick_throw_got_hit_pct`, target 0) and `throw_after_2hp` (any advantage,
  judged against Cammy peers), and `tick_throw_economy` was added without a target (small per-set samples). An item with no
  target shows `no target` under Moved.
  Round starts (2026-12-15, shog after the Exous set): six `ratio` items on the registry's round-start metrics (R1st
  `round_start_first_pct`, OppR1st `round_start_opp_first_pct`, RSnet `round_start_net`, RSrep `opener_repeat_pct`,
  RSCarry `round_start_carry_pct`, RSCorn `round_start_cornered_pct`; see "Round starts"). Built first as a focus query
  and moved to the ingest step `roundstart` the same day; not keyed to any opponent's move.
  Coaching spots (2026-12-16, shog approved three fixes proposed by a Full review): three `ratio` items on the ingest step
  `spots` (GapLt `gapped_light_pairs_pct`, KeyCov `keypoint_rev_cover_pct`, MinLtThr `minus_light_throw_taken_pct`; see
  "Coaching spots"). shog set the targets to the Cammy peers' values the same day; the same day GapLt dropped gaps of
  16+ frames and KeyCov gained the lethal keypoint. Their notes carry the player's and the peers' pooled values.
`py tools\cli.py focus [--player CFN|NAME] [--char C|all] [--last N] [--since DATE]` prints one row per set (date,
opponent, ranked / custom / training / tournament, rounds, a "num/den value" cell per item), the shown sets pooled, all
earlier sets pooled (the baseline) and the targets. `--set SET_KEY` (prefix is enough; `--json` for machines) is the
review step's view, `focus.review_check(con, set_key)`: this set, the previous 5 sets of the same player and character,
all earlier sets, and whether the item moved toward its target (`met` / `toward` / `away` / `same` / `no sample` / `no earlier` / `no target`).
`--peers [KEY,...]` (2026-12-15) pools each item over the character's notable / 1,900+ MR peers (`reports.sections` group
`peers`: other players who are notable or started the set at 1,900+) next to the player's own sets: how provisional targets
are set. Sets are ordered by their first game's `played_time`; a time-only value (15 older sets store e.g. '16:55') is read
with the set's date.
Excluded sets are left out. It only reads sf6.db: no table, no stored counter, no ingest step. These are coaching checks
for one player; a number the site or a report shows still becomes a registry metric (rule 3). A new kind of item is a new
function in `QUERIES`, not a script. Add, retire or retarget items by editing `focus.json` (keep `added` and `why`).

**Corrections log: `feedback\corrections.md`.** A dated log of shog's corrections to reviews: what was wrong, the rule or
fact behind it, and the skill or file each one was routed to (a skill's rule, `sf6-coach-shog`, a reference file, the
analyzer). The coordinator writes it when shog corrects a review and makes the routed change; the reviewer reads it before
writing a review; the checker checks new reviews against it, so a correction made once isn't needed twice.

## Discord bot (2026-12-15)

The bot answers questions in one Discord server. It sits after the MCP server and changes nothing upstream:
sf6.db -> publish snapshot -> `/mcp` (read-only tools) -> Anthropic's MCP connector -> Claude -> `shotokan-bot` -> Discord.
- It has no database access and no query code: a new metric or tool reaches it through the MCP server, like any invited
  client, so rule 3 (every stat a registry metric) and the publish step cover it. Don't give the bot its own queries.
- Access: one server, listed channels (and their threads), listed roles; per-user daily limit and an optional monthly
  budget; a usage log of tokens and estimated cost. Thread history is in memory, append-only and capped (never trimmed).
- Its system prompt carries the review wording rules (names not pronouns, squares, G1 R2 @77, throws vs throw techs,
  won or lost with rounds apart, rank labels, likely / unclear) and the invite-only note. When those rules change in
  CLAUDE.md or the skills, update `bot/shotokan_bot/prompt.py` too.
- Revoking its MCP token (`deploy/mcp_token.py revoke discord-bot`) cuts it off at once.

## Database choice (2026-12-10)

Staying on SQLite. One writer (this PC), a read-only snapshot on the site, about 1,900 sets: the heaviest site queries
take 1.1-1.6 s (traits, MR bands) and a full publish 45 s. The slow publish before (about 10 minutes) was missing
indexes in the snapshot, fixed in `publish.py copy_indexes`, not the engine. Postgres / MySQL would add a server to run
and back up and lose the one-file snapshot, for no gain at this size. If analytics outgrow it, DuckDB can read sf6.db
directly as a side engine without changing the store.
