---
name: "shotokan-report"
description: "Build a SHOTOKAN report for the site's Reports page from a JSON spec (player, mr-band, character, head-to-head, progress, session, matchups, free). Use for any report, write-up, comparison or overview, or a rebuild after a data fix."
---

# SHOTOKAN reports

A report is a **spec** (`reports\specs\<name>.json`) built by `py tools\cli.py report build SPEC.json` into `reports\<name>.html`, which every publish puts on the site's Reports page (`shotokan-publish`). The data tables come from sf6.db through the metrics registry; the text is hand-written into the spec. Never write a one-off script that builds HTML by hand: if a report needs a table the package can't make, add a data section to `tools\shotokan\reports\sections.py` (and the docs, `tools\docs\ARCHITECTURE.md`), then use it.

**Reference files** in `skill-refs\shotokan-report\` (tools repo mirror under `skills/shotokan-report/references/`): `specs.md` (spec fields, blocks, data sections, comparison groups) and `formats.md` (each format: what it answers, its sections, what to write in each, its checks). Read both before writing a spec.

## 1. Pick the format
| Ask | Format | Subject | Default columns |
|---|---|---|---|
| "a report for <player>" (training partner, coaching) | `player` | player + character | player, notable / 1,900+ peers of the character, all notables |
| "what gets <player> to a higher MR", MR band coaching | `mr-band` | player + character | player, the three MR groups just above them (e.g. 1,201-1,400 / 1,401-1,600 / 1,601-1,800 for a sub-1,600 player), the character at the target band; plus neutral distances, oki structure and the three hardest matchups (formats.md) |
| "the top <character> players", "how notables play <character>" | `character` | character | one column per player named, then peers |
| "<A> vs <B>", "how does <A> compare with <B>" | `head-to-head` | player + `opponent` | one column per player |
| "how has <player> changed", a follow-up to an earlier report | `progress` | player + character + date windows | before, after, peers |
| "today's sets", "this session" | `session` | player + character + `date_from`/`date_to` | the session, `self_before` |
| "<player>'s matchups" | `matchups` | player + character | the matchup table |
| a question about the data (Drive Reversal rates, 2MK > Drive Rush...) | `free` | none or any | as the spec says |

Several formats can be combined: a `player` report can add a `bands` section, a `character` report a `matchups` section. Any section title in the spec that the format doesn't have is added before its last section.

## 2. Gather, then write
1. Check the sample first (`py tools\cli.py db sql` or the SHOTOKAN MCP tools): sets and rounds per column. Under 100 rounds is a hint, not a norm (the tables say so by themselves); under about 5 sets, say the report is a first look.
2. Build the spec with no text (`"sections": {}`) into a scratch folder to read the tables: `py -c "import sys; sys.path.insert(0, r'%SHOTOKAN_HOME%\tools'); from shotokan import reports; print(reports.build(r'SPEC.json', out_dir=r'<scratch>'))"`. (Building with `out_dir` doesn't save the spec.)
3. Pull the evidence the tables can't show (decision presses, punish windows, hits by victim state, combo routes) with `tools\full_review_decision_presses.py`, the MCP tools or sql, and write it into the hand-written sections as `p`, `ul`, `table` and `note` blocks.
4. Write the text (rules below), build for real (`py tools\cli.py report build reports\specs\<name>.json`), and read the page once in a browser or by its text before publishing.

## 3. Writing rules (all formats)
- The top section answers the question: "Top 3 things", "The short version". Each point gives the gap with numbers, what better players do instead and why it works, and a drill; then "See: <section>".
- Lead with what already works (`What's working: keep it`). For training partners (sets against the player, custom room): no won-lost records or round counts won, frame weaknesses as what to practise next, and keep the caveat that every game is against the player with the player's other opponents as the fair baseline. Results are fine in ranked, tournament and head-to-head reports where they matter.
- Name players, never pronouns; character names only for the character. Distances in training-room squares (units / 2). Timestamps G1 R2 @77. Rank labels per CLAUDE.md. Anti-airs: forward and neutral jumps together.
- Explain why a button or habit works, with evidence (`sf6-coach-shog`), and check the Footsies Handbook in neutral and button-economy sections. Per-character judgement through `sf6-character-notes`; MR advice through `sf6-mr-band-coaching`. When hand-written text describes a player's style (player, progress, head-to-head and character formats), load `shotokan-player-styles` and follow its section 5 (archetype, set style, labels, departure; the `profile` section itself is generated).
- Mark anything the data can't prove "likely" or "unclear". Quote sample sizes for every comparison group. Never put numbers in the text that the tables don't back.
- A revision keeps the file name and adds a `note` block at the top of the intro: "Revised <date>: <what changed>".
- Metadata: `title` (long, for the Reports list), `heading` (short), `byline` (date and who it's for), `players` (comma-separated names: the site links them), `summary` (two or three sentences: who, which sets, what it covers). `out`: `<subject>-<topic>-<date>.html`.

## 4. After a data fix
Every build saves its spec in `reports\specs\`, so a fix to the analyzer or the database flows into the reports with `py tools\cli.py report rebuild` (or `report rebuild <name>`). Hand-written text doesn't update by itself: after a rebuild, check the text still agrees with the tables and add a revision note where it changed. Reports written before 2026-12-10 were built by one-off scripts (`work\nfc-2026-12-08\` and others) and have no spec; convert one to a spec when it's next revised. A report whose text belongs to its day (a progress report a later one follows up, a report already sent) gets `"frozen": true` in its spec: `report rebuild` and `reanalyze --post` skip it and list it, and `report build` refuses it unless `--force`. A follow-up report's columns leave out sets the earlier report counted with group keys: `"exclude_sets": [set keys]`, `"played_before": "YYYY-MM-DD"`, or `"ingested_before": "YYYY-MM-DD HH:MM"` (when the set first came into sf6.db; a re-ingest doesn't move it).

## 5. Publish
Reports stay out of every repo (they name real players). They go up with the next `shotokan-publish`; tell the player the report is ready and offer to publish.
