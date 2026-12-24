---
name: shotokan-setup
description: "Set up SHOTOKAN for a new player: coaching folder, player config (name, CFN ID, main character), the bundled Python tools, the history database and the REFramework capture scripts. Also updates an existing install. Use when the player says 'set up SHOTOKAN', 'install the replay tools', 'get started with replay reviews', 'update SHOTOKAN', or when another SHOTOKAN skill finds no shotokan.json."
---

# SHOTOKAN setup

If the coaching folder already has a `shotokan.json`, this is an update: go to "Update an existing install" at the end.

Set up everything a player needs before their first review. Keep the conversation plain: describe what each step does, not file paths, unless the player asks. Work on the player's computer through the device tools (the player must open this chat in the Claude desktop app and connect a folder).

## 1. Coaching folder
- Ask which folder to use as the coaching folder (suggest one, e.g. `D:\SF6-Coaching` or `Documents\SF6-Coaching`). Request access to it if it isn't connected.
- Create `replays\`, `history\`, `observations\` and `tools\` inside it if missing.

## 2. Player config
Ask, one short question at a time (AskUserQuestion where available):
- In-game name and any older names.
- CFN ID (the number on their Buckler profile URL, `streetfighter.com/6/buckler/profile/<ID>`).
- Main character and control type (Classic / Modern).
Write `<coaching folder>\shotokan.json`:
```json
{"player_name": "...", "other_names": [], "cfn_id": "...", "main_character": "...", "control": "Classic", "dashboards": {}}
```
Every other SHOTOKAN skill reads this file for "the player". It also holds settings of this PC (`"after_batch"`: what a hands-off recording batch switches off afterwards, `"scripts"` or `"reframework"`; see `tools\batch\README.md`). When you change the file later, keep every key that is there.

## 3. Tools
- Copy `${CLAUDE_PLUGIN_ROOT}/tools/` into `<coaching folder>\tools\` (keep `batch\` as a subfolder). Do not overwrite an existing `tools\.env` or `tools\batch\.env`.
- Write `<coaching folder>\tools\.env` with `SHOTOKAN_HOME=<coaching folder>` (see `tools\.env.example`).
- Check Python 3.10+ is available on the player's computer (`python --version` in the device shell, or ask them to run it). If missing, point them to python.org and stop this step until it's installed.
- Initialise the database: `python tools\shared_core_db.py init history\sf6.db`.

## 4. Capture scripts (REFramework)
- The player needs REFramework for SF6: https://www.nexusmods.com/streetfighter6/mods/73 (give the player this link; they download and install it themselves).
- Copy `${CLAUDE_PLUGIN_ROOT}/mods/autorun/*.lua` into the game's `reframework\autorun\` folder and `${CLAUDE_PLUGIN_ROOT}/mods/data/` into `reframework\data\` (the game folder is usually `...\steamapps\common\Street Fighter 6\`). Ask for access to that folder, or give the player the exact copy steps.
- Explain: watching a replay in-game saves `<ReplayID>.json` in `reframework\data`; move captures (and any OBS video `<ReplayID>.mp4`) into `<coaching folder>\replays\` before a review.

## 5. Optional
- Batch recording and pulling replay IDs from Buckler: see `tools\batch\README.md`. The Buckler cookie goes in `tools\batch\.env` and is set by the player; never ask for, read or store it.
- Video (OBS) is optional; reviews work from captures alone.

## 6. Check
- Run `python tools\shared_core_analyze.py` with no arguments to confirm it starts, and confirm `shotokan.json` and the database exist.
- Tell the player what to do next: watch a replay to capture it, then ask "review my last set".

## Update an existing install
For "update SHOTOKAN". Updating the plugin changes neither the coaching folder nor the game folder: the new files have to be copied there. **Copy over, never delete, never mirror a folder.** These always stay as they are: `tools\.env`, `tools\batch\.env`, `shotokan.json`, `history\`, `replays\`, `reviews\`, ID lists, `not_found.txt` and logs.

1. Check that no recording or review is running. Make sure the plugin itself is up to date (`/plugin`; in a clone of the repo, `git pull`). `${CLAUDE_PLUGIN_ROOT}/CHANGELOG.md` says what's new: tell the player in a few lines before changing anything.
2. Keep the old files. Copy the coaching folder's `tools\` code (`*.py`, `*.md`, `shotokan\`, `docs\`, `frame_data\`, `combos\`, the `*.json` files, `batch\*.py`), the game's `reframework\autorun\*.lua` and its `reframework\data\sf6_moves\` to a new `<coaching folder>\backup-<date>-<time>\` (never into an older backup). Never put a backup in `autorun\`: every script there is loaded. Don't open or copy an `.env`.
3. Tools: copy the code over the old code: `${CLAUDE_PLUGIN_ROOT}/tools/` `*.py`, `*.md`, `shotokan\`, `docs\`, `tests\` and `batch\` to `<coaching folder>\tools\`. **Data files can hold the player's own work** (combo routes built from their sets, frame data they added, calibrations): copy `combos\`, `frame_data\` and the `tools\*.json` files only where the player has no file of that name. Then list the data files that differ from the plugin's and ask before replacing any; "keep mine" is the default.
4. Game scripts: if `python tools\batch\batch_record.py --mods status` says the recording scripts are off, close SF6 and run it with `--mods on` first (a new copy next to a switched-off one stops the next hands-off run). Then copy `${CLAUDE_PLUGIN_ROOT}/mods/autorun/*.lua` into the game's `reframework\autorun\`. Copy `${CLAUDE_PLUGIN_ROOT}/mods/data/` into `reframework\data\` only where the file doesn't exist yet, and ask before replacing any that differ (move exports the player made). The game folder is the one in `REFRAMEWORK_DATA`; ask the player for it rather than opening `.env`.
5. Database: skip this step if `history\sf6.db` doesn't exist (a PC that only records). `python tools\cli.py db check` (read-only). `in step` = nothing to do. Otherwise tell the player that the new version changes the database's layout (it makes a backup first). Once they agree: `python tools\cli.py code approve --note "plugin <version>"`, then `python tools\cli.py db migrate`. Without the approval the migration is refused.
6. In the game: REFramework menu (Insert) > ScriptRunner > Reset scripts, or restart the game. Script Generated UI shows the version ("Replay Capture v4.1").
7. Check: `python tools\cli.py help` and `python -c "import sys; sys.path.insert(0, 'tools'); import shared_core_analyze"` run without an error, and the player's `.env` files and `shotokan.json` are still there with their old dates.

To go back, copy the files from `backup-<date>\` over the new ones and reset the scripts. A migrated database stays migrated: restore its backup too if the old tools refuse it.

**Recording only** (a PC that just records): copy `tools\batch\batch_record.py`, `capture_check.py`, `hands_off.py` and `README.md` to `<coaching folder>\tools\batch\`, and `capture_replay.lua` and `batch_replays.lua` to `autorun\`, then step 6. Since capture script 4.0, `batch_record.py --no-obs` records fast without a changed command (about a minute a match); `--normal-speed` gives the old speed. If only one of the two is updated, recording still works, at normal speed. Since 4.1 every capture is checked against the match before it is filed (`tools\batch\README.md`, "Drift").
