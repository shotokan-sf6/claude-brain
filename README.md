# SHOTOKAN plugin

Street Fighter 6 replay reviews from your own capture files. Play a replay in SF6 with the bundled REFramework scripts, then ask Claude to review the set.

SHOTOKAN stands for **S**trategic **H**it-confirm **O**racle for **T**actics, **O**kizeme, **K**nockdowns **A**nd **N**eutral. The capture scripts save both players' state from the running game (moves, health, Drive, super, positions, inputs), so a review rests on what happened rather than on what the video seems to show.

## What it does

**Get replays in**
- **Setup** (`shotokan-setup`): coaching folder, your name, CFN ID and main character, the Python tools, the history database and the capture scripts.
- **Find replays** (`pull-buckler-replays`): a player's latest replay IDs (up to 100) from Buckler.
- **Record them** (`batch-record-replays`): SF6 plays a list of replays with no one at the controls while the capture script saves the data and OBS records the video.

**Review sets**
- **Blind prediction** (`replay-review-prediction`): both gameplans, the winner and the score, written before any result is opened and graded afterwards.
- **Reviews** (`sf6-replay-analysis`, the entry point), in three depths:
  - **Quick:** the numbers, the generated reads and habits, and what to work on.
  - **Full:** adds the hand-written part: the story of the set, key decisions, matchup checks, fixes and training.
  - **Tournament:** a Full review from both players' sides, with the key exchanges checked on video when there is one.
- **What gets measured:** damage and where it came from, combo routes, missed lethals, oki and safe jumps, pressure and frame traps, whiff and block punishes, anti-airs, throws, corner time, projectiles, Drive Impacts, and Drive and super spending.

**Understand players**
- **Playing style** (`shotokan-player-styles`): archetypes, set styles and spectra, always from behavior in the captures.
- **MR bands** (`sf6-mr-band-coaching`): what separates one Master Rate band from the next, and what to practice first.
- **Reports** (`shotokan-report`): player, character, matchup, head-to-head, progress and session reports built from your database.
- **History database:** every reviewed set in one SQLite file, so a player can be compared with their own past, with others on the same character and with their MR band.

**Practice**
- **Training drills** (`py tools/cli.py drill wakeup` and `drill neutral`): turn an opponent's real habits into dummy recordings for the SF6 Drill Share training mod. These are new and still being tested in the game.

**Reference and coaching**
- `sf6-character-notes` (baselines and notes per character), `sf6-drive-efficiency` (what a Drive bar should buy) and `sf6-fgc-glossary` (terms).
- `sf6-coach-juzzy-sessions`, `sf6-coach-juzzy-tips` and `sf6-footsies-handbook-maj`: Juzzy's lessons and Maj's Footsies Handbook, paraphrased and credited.
- `sf6-coach-shog`: .shog's own coaching rules, as an example to keep, edit or replace.

**Agents** (Claude Code, `agents/`)
- A recorder, reviewer, analyst, engineer, checker and researcher that a main session can hand work to. Roles, rules and install: `tools/docs/agents.md`.

## Requirements
- Claude with access to a folder on your PC (the coaching folder): the Claude desktop app or Claude Code. The agents need Claude Code.
- Python 3.10 or newer.
- SF6 on PC with [REFramework (Nexus Mods)](https://www.nexusmods.com/streetfighter6/mods/73).
- Optional: OBS for video, and a Buckler login for pulling replay IDs.

## Install
1. Add this repo as a plugin marketplace (`shotokan-sf6/claude-brain`) and install `shotokan`, or upload a `.plugin` file built by zipping the repo contents.
2. Say "set up SHOTOKAN".
3. Watch a replay in SF6 to capture it, then say "review my last set".

New to Claude? The tools repo has a [step-by-step guide](https://github.com/shotokan-sf6/tools/blob/main/GETTING-STARTED.md).

## What's bundled
- `tools/`: the analyzer, the history database and the command line, from [shotokan-sf6/tools](https://github.com/shotokan-sf6/tools). Start with `py tools/cli.py help`.
- `mods/`: the REFramework capture and move-export scripts and the move-name data, from [shotokan-sf6/mods](https://github.com/shotokan-sf6/mods).
- How it fits together, and the rules for changing it: `tools/docs/ARCHITECTURE.md` and `tools/docs/architecture-diagram.md`.
- Don't edit the bundled copies here. Refresh them with `scripts/sync_bundled.sh <tools checkout> <mods checkout>`.

## Not included
- **Some coaching skills:** lessons from other coaches (such as E.X. Dojo, Coosco and DoctaAfrikan) stay private. Skills that mention them skip those checks.
- **Official and wiki frame data:** only values measured from replays are bundled. Without the rest, some checks find less; whiff-punish windows aren't found at all. Details: `tools/frame_data/README.md`.
- **Replays and results:** no captures, videos or database. Yours stay on your PC.

## Good to know
- Replays only play until the next game patch, so capture the ones you care about first.
- Comparisons with other players and MR bands need sets in your database. A new install starts empty.

## Related
- [SHOTOKAN Web](https://shotokan.hogberg.dev): the site built from .shog's database.
- [shotokan-sf6/meta-docs](https://github.com/shotokan-sf6/meta-docs): written findings about how SF6 is played.
- What changed in each version: [CHANGELOG.md](CHANGELOG.md).

## Thanks
A note from .shog, who made SHOTOKAN:
- Wael, for his technical support and resources, and his work in helping speed up replay capture. Check out his project, [SF6 Overdrive Edition](https://www.nexusmods.com/streetfighter6/mods/4523).
- My training partners in the AZFGC (Arizona FGC).
- The Newbie Fight Club players, for helping beta test SHOTOKAN.
- Satorha, Schmiddy, DoYouWannaTaste, Cheez and Exous, for their feedback and help testing SHOTOKAN.
- E.X. Dojo, for data gathering, discussion and training.
