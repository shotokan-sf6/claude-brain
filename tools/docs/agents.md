# SHOTOKAN agents

SHOTOKAN can split its work across Claude Code subagents: one main session (the **coordinator**) talks to the player,
plans the work and hands each job to a specialist agent with its own context. This page covers the roles, the rules that
keep reviews blind and the database safe, the hand-offs, the feedback loop, and how to install the agents.
How the pipeline itself works: [ARCHITECTURE.md](ARCHITECTURE.md).

The agent files ship in the claude-brain plugin's `agents/` folder. Paths in them are relative to the coaching folder,
`%SHOTOKAN_HOME%` (the `SHOTOKAN_HOME` variable, see `tools/paths.py`). `<player>` is the player's in-game name and
`<player CFN ID>` their CFN ID, both from `shotokan.json`.

## Roles

| Agent | Does | May write | Model (effort, max turns) |
|---|---|---|---|
| `shotokan-recorder` | Pulls replay IDs from Buckler, queues them (`cli.py wanted add`), records them with `batch_record.py` (SF6 + OBS), checks the files and gzips the captures. Reports recorded / skipped / failed only, never a result. | `replays/`, IDs files in `tools/batch/` | haiku (low, 40) |
| `shotokan-reviewer` | Reviews one set end to end: review folder, blind manifest, history by CFN ID, prediction stored, then analyzer, meta, ingest and the Quick or Full review. | sf6.db (that set only), `reviews/` | opus (high, 150); sonnet is enough for Quick reviews |
| `shotokan-analyst` | Report specs and builds (`cli.py report build`), coaching and data questions from sf6.db, prediction calibration, and draft observations at publish. | `reports/`, `work/`, `observations/`, drafts for a findings repo | opus (high, 100) |
| `shotokan-engineer` | Code: the analyzer, the `tools/shotokan` package, metrics, schema migrations, the web code; keeps ARCHITECTURE.md, the diagram and the generated docs in step; a test with each fix (`tools/tests`, `cli.py test`). | `work/<ticket>/stage/` + `orig/` (never `tools/` itself: the coordinator lands the stage with `code land`), temp copies of `tools/` for tests, the web repo, sf6.db backups | opus (high, 150) |
| `shotokan-checker` | Read-only check of a finished review, report, doc change or observation against the workspace rules and the data. Returns a short list of fixes. | nothing (Write / Edit tools disabled) | sonnet (medium, 40) |
| `shotokan-researcher` | Finds what the system doesn't know yet and proposes it: skills, coaching concepts, metrics, analyzer or report features, outside sources; monthly review of the reviews; follow-ups to new observations. Only proposes. | `work/proposals/` | opus (high, 80) |

The **coordinator** is the main session, not an agent file. It talks to the player, plans, decides what goes to which
agent, relays the agents' reports, keeps the corrections log, and alone publishes, commits and pushes (only when the
player asks). Small jobs (one Quick set through `cli.py queue run`, a single query) stay with the coordinator: each agent
starts cold and re-reads its context.

## Rules

- **One sf6.db writer at a time.** Ingests, migrations, backfills and publishing run one after another; reads can overlap
  (sf6.db runs in WAL mode). Every write is preceded by a backup (`cli.py db backup LABEL`; the CLI does it for its own
  writes). Never copy sf6.db as a plain file.
- **One recording at a time**, and only while the player isn't using the game.
- **Blind hand-off.** Nobody opens a set's results (round results, later MR, analyzer output, the video, the recorder's
  log lines that show a winner) before the reviewer has stored its prediction (`cli.py review predict`). The recorder
  reports file status only; the reviewer's fresh context is what keeps the prediction blind. A prediction written after a
  result was seen is marked "(known: ...)" and left out of accuracy.
- **The engineer stages, the coordinator lands.** Running jobs import `tools/` from disk, so the engineer never edits it:
  changes go to `work/<ticket>/stage/` (same layout as `tools/`) with each replaced original in `work/<ticket>/orig/`, tested
  on a temp copy of `tools/` and a backup of sf6.db. Each fix brings a test in `stage/tests/` (synthetic data only; real
  captures only in the local suite `work/tests-local/`), and the engineer runs `cli.py test --stage work/<ticket>/stage`
  before reporting. Only the coordinator runs `cli.py code land T-NN [--dry]`, which runs the suite on `tools/` with the
  stage laid over it (a failing suite refuses the land), copies the stage in, records the approved code fingerprint and runs `code sync`; a coordinator's direct fix is followed by
  `cli.py code approve`. On unapproved code the hourly publish defers, pending migrations are refused and a manual publish
  needs `--force`. The engineer never publishes, commits, pushes or touches a server.
- **The coordinator owns publish, commit and push.** Agents report what to commit (files and CHANGELOG lines); they don't
  commit.
- **Agents report summaries**, not output dumps: the result, the paths written, and anything the coordinator must decide.
- **Structure rules apply to every agent** (ARCHITECTURE.md "Rules"): schema only in `schema.sql` plus a migration, every
  stat a registry metric, every derived step in the ingest pipeline, no loose scripts, skills / agents / code to the repos
  only through `skills export`, `agents export` and `code sync`.

## Hand-offs

Reviews:

```
coordinator --"record these games"--> recorder --IDs file + played order (no results)--> coordinator
coordinator --"review this set (IDs, opponent, depth, focus)"--> reviewer --set key, grade, reply--> coordinator
coordinator --"check this review"--> checker --fixes or "no fixes"--> coordinator --> publish (coordinator)
```

Observations at publish:

```
coordinator runs the recounts --> analyst: `cli.py findings recount`, drafts observations/obs-NNNN.md (+ findings-repo edits)
  --> checker verifies the numbers --> coordinator decides, publishes, commits --> researcher proposes follow-ups
```

Code: coordinator --> engineer (stages in `work/<ticket>/stage/` with a test for each fix, runs `cli.py test --stage`, tests on a temp copy and a backup, stages the doc updates,
runs `skills export` / `agents export` checks) --> checker for doc changes when useful --> coordinator lands it
(`code land T-NN --dry`, then `code land T-NN`: copy, approval, `code sync`) --> coordinator commits when the player asks.

## Feedback loop

Reviews should get better over time, not repeat the same mistakes. Two files in `feedback/` (`SHOTOKAN_FEEDBACK`; one
player's data, never synced to a repo) carry it:

- **Corrections log, `feedback/corrections.md`.** When the player corrects a review or an analysis, the coordinator adds a
  dated entry (what was wrong, the rule or fact behind it, a "Check:" line) and routes the fix to the skill, reference
  file or analyzer that caused it, in the same piece of work. The reviewer reads the log before writing; the checker checks
  new work against its "Check:" lines; the researcher reads the month's entries for patterns.
- **Focus tracker, `feedback/focus.json` + `cli.py focus`.** The tracked coaching fixes (pooled ratios or query items, each
  with a target). The reviewer runs `cli.py focus --set SET_KEY` in the lessons and proposes new measurable items; the
  researcher reviews them monthly (`cli.py focus --since <month start>`).

## Install

Agents are a Claude Code feature. In a client that doesn't run subagents, the coordinator does each role itself, using the
same skills.

1. **As plugin agents.** Install the claude-brain plugin (`shotokan`). Claude Code loads every file in the plugin's
   `agents/` folder; plugin agents are namespaced, so the reviewer is `shotokan:shotokan-reviewer` (invoke it with
   `@agent-shotokan:shotokan-reviewer`, or let the coordinator pick it by its description). Plugin agents ignore the
   frontmatter keys `permissionMode`, `hooks`, `mcpServers` and `initialPrompt`; the shipped files don't use them.
2. **As project agents.** Copy `agents/*.md` from the plugin into your coaching folder's `.claude/agents/` (names stay
   `shotokan-reviewer` etc.). Edit your copies freely: replace `%SHOTOKAN_HOME%` with your folder if you like, add your own
   guideline skills to the reviewer, change models.

Either way, the agents expect a coaching folder set up by the plugin's `shotokan-setup` skill: `shotokan.json` (player name,
CFN ID, main character), `history/sf6.db`, `replays/`, `reviews/`, `feedback/`, and a `CLAUDE.md` holding your standing
review rules (player names instead of pronouns, "G1 R2 @77" timestamps, distances in training-room squares, rank labels,
throws vs throw techs, Drive Rush classes). The agents read `CLAUDE.md` first.

Models: the table's choices balance cost and depth (haiku for mechanical recording, sonnet for checks and Quick reviews,
opus for Full reviews, analysis, code and research). Change `model` / `effort` in the frontmatter to suit your plan.

## Keeping the copies current (maintainers)

The plugin's agent files are generated, never edited by hand: the maintainer edits the local agents, runs
`py tools/cli.py agents export` (anonymized copies into the plugin's `agents/`) and `py tools/cli.py agents check`, which
must say `agents in step` before a commit. The check fails on an unlisted, missing or out-of-date agent, a stale per-agent
override, a frontmatter key plugins ignore, or any private detail left in a copy (names, CFN IDs, local paths, replay IDs
and set keys, server hosts, local-only skills). See ARCHITECTURE.md rule 11 and `tools/shotokan/agents.py`.
