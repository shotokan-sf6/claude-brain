# SHOTOKAN plugin

SF6 replay reviews from your own capture files. Watch a replay in SF6 with the bundled REFramework scripts, then ask Claude to review the set.

## What it does
- **Setup** (`shotokan-setup`): coaching folder, your name / CFN ID / main character, the Python tools, the history database and the capture scripts.
- **Batch recording** (`batch-record-replays`): records a list of replays by ID with no one at the controls (SF6 plays each one, OBS records it, the capture and video are filed in your replays folder), with a progress bar and time left after each replay.
- **Reviews** (`sf6-replay-analysis`, the entry point, loading three tiers: `shared-core-review` for every review, `quick-review-report` for the stats layer, `full-review-report` for the hand-written layer): runs the analyzer on capture files, writes a Full or Quick review (damage sources, Drive economy, decision presses, player reads and spectra, habits, fixes) and adds the set to your history database.
- **Blind predictions** (`replay-review-prediction`): predicts each set before it's analysed, from pre-set facts only, and grades the prediction afterwards.
- **Dashboards** (`sf6-review-dashboard`): an optional review dashboard per set.
- **Reference** (`sf6-fgc-glossary`, `sf6-character-notes`, `sf6-drive-efficiency`): terms, character baselines and notes (including an A.K.I. section from a high-level vs intermediate comparison), and Drive valuation.
- **History database extras:** mark notable / pro players (`shared_core_db.py flag`), keep a set but leave it out of stats (`shared_core_db.py exclude`, e.g. betting matches), measure fireball Drive Rush value (`full_review_fireball_drive_rush.py`), and corner time: seconds each player spends cornered per round, stored at ingest (`corner_time.py --backfill` for older sets). Combo routes for every combo, per-character route libraries (`combo_library.py`) and a lethal check run at ingest (`lethal_check.py`: lethals converted, and the route that would have killed when one is missed).
- **Agents** (Claude Code, `agents/`): recorder, reviewer, analyst, engineer, checker and researcher subagents for a coordinator session (`shotokan:shotokan-reviewer` and so on); roles, rules, hand-offs and install in `tools/docs/agents.md`.
- **Coaching sources**: Juzzy's sessions and tips, and Maj's Footsies Handbook (paraphrased, credited).
- **Example personal rules** (`sf6-coach-shog`): .shog's own coaching rules and theories, as an example of rules you can keep, edit or replace.

## Requirements
- Claude desktop app with a connected folder (the coaching folder).
- Python 3.10+ on your computer.
- SF6 on PC with REFramework: [REFramework for SF6 (Nexus Mods)](https://www.nexusmods.com/streetfighter6/mods/73).
- Optional: OBS for video, a Buckler login for pulling replay IDs.

## Install
- In Claude: upload a `.plugin` file built from this repo (zip the repo contents), or add this repo as a plugin marketplace (`shotokan-sf6/claude-brain`) and install `shotokan`.
- Then say "set up SHOTOKAN".

## Bundled
- `tools/`: the analyzer, history database, decision presses, blind manifest and other tools from github.com/shotokan-sf6/tools.
- `mods/`: the REFramework capture and move-export scripts and move-name data from github.com/shotokan-sf6/mods.
- How the bundled tools fit together and the rules for changing them: `tools/docs/ARCHITECTURE.md` and `tools/docs/architecture-diagram.md`; the command line is `tools/cli.py` (`py tools/cli.py help`).
- Refresh both with `scripts/sync_bundled.sh <tools checkout> <mods checkout>`; don't edit the bundled copies here.

## Not included
Third-party coaching skills (Coosco, DoctaAfrikan and others). Skills that mention them skip those checks unless you install them yourself.

## Known gaps (0.1.0)
- Named dashboards are .shog's; other players set their own links in `shotokan.json`.

## Thanks
A note from .shog, who made SHOTOKAN:
- My training partners in the AZFGC (Arizona FGC).
- The Newbie Fight Club players, for helping beta test SHOTOKAN.
- E.X. Dojo, for data gathering, discussion and training.
