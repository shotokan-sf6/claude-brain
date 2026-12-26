---
name: batch-record-replays
description: "Record SF6 replays by ID unattended with batch_record.py (SF6 plays, the capture script saves frames, OBS records; --no-obs records fast, without video) and file the .mp4 + .json. Use after pull-buckler-replays or when given replay IDs to record."
---

# Batch record replays

Records SF6 replays by replay ID with the player's script `%SHOTOKAN_HOME%\tools\batch\batch_record.py` (also in the shotokan-sf6/tools repo under `batch/`; details in `tools\batch\README.md`).

## Paths
Paths here are written from `%SHOTOKAN_HOME%`, the SHOTOKAN coaching folder (the one holding `tools\`, `replays\` and `history\`). If the variable isn't set, use that folder: on the player's PC it's `%SHOTOKAN_HOME%`. In PowerShell it's `$env:SHOTOKAN_HOME`, in bash `$SHOTOKAN_HOME`.
The script reads its own paths from the environment or `tools\batch\.env` (never open `.env`; ask the player to set values there):
- `REFRAMEWORK_DATA`: SF6's `reframework\data` folder (defaults to the standard Steam install path).
- Replays folder: `SHOTOKAN_REPLAYS`, else `REPLAYS_DIR`, else `%SHOTOKAN_HOME%\replays`. The script exits with a message if none is set. Below, "the replays folder" means this folder.

The script needs SF6 (and OBS, for videos) on the same PC, so it only runs where Claude has a shell on that PC (Claude Code, or a claude.ai session with the device bridge). Anywhere else, give the player the commands to run themselves.

## What it does
For each ID the script:
1. asks `batch_replays.lua` (inside SF6, through `reframework\data\sf6_batch\command.json` / `status.json`) to search for and play the replay,
2. starts OBS recording when the match starts and stops it when the match ends,
3. moves the video and the capture into the replays folder as `<ID>.mp4` and `<ID>.json`.

IDs that already have both files are skipped (with `--no-obs`, the capture alone counts). A failed ID is retried once (`--retries N` changes that), then skipped. A drifted one (below) waits for a restarted game. Progress goes to the output and `tools\batch\batch_record.log`: a `--- n/total: <ID>` line before each replay and, after each one, a progress bar (`[####----] n/total (pct%) - ok, skipped, failed; elapsed, time left`), with time left estimated from recorded replays only. When the player asks how a run is going, read the last progress line; it shows status counts only, no results.

## Fast or normal speed (2026-12-23)
- **With OBS:** normal speed, one reading per drawn frame ("regular"). A video needs this.
- **With `--no-obs`:** fast by default, about a minute a match. The capture script reads every battle frame while the game runs up to 15 of them per drawn frame, and the data during the fight is the same as in a regular capture. `--normal-speed` turns fast off.
- The run sets the mode in `reframework\data\capture_mode.json` and puts it back to regular at the end, also after an error or Ctrl+C. A killed run's mode ends by itself within 5 minutes. Don't edit that file during a run.
- Fast needs `capture_replay.lua` v3.9 or newer in the game and `capture_check.py` next to the script. Without them the log has a `NOTE recording at normal speed` line (or `capture_check.py is missing`) and the run goes on at normal speed: tell the player, then offer to update the files (`tools\batch\README.md`, "Updating a PC that already records").
- Every capture is checked before it is filed, with OBS too. One that fails goes to `reframework\data\capture_rejected\`, its video to `rejected\` in the replays folder. Never review or delete those.

## Drift: the playback isn't the match (2026-12-23)
Now and then the game plays a replay into another fight than the real one, mostly after 25 or more replays in one game session; a fresh game plays it right. The script compares both super gauges, the health and (fast) the length at each round's end with the replay's own data (gauges: `capture_replay.lua` v4.1). A drifted replay is logged as `DRIFTED`, written to `tools\batch\ids_retry.txt` and not played again before SF6 was restarted; the replay itself is fine and stays wanted. Two in a row or three in a run stop the batch.
- `<ID>.meta.json` says how a capture was made: `capture_mode` (fast or regular) and `capture_version` (the script's version).

## Hands-off: SF6 started and closed by the run (2026-12-23)
`py batch_record.py --file <list> --no-obs --hands-off` switches the recording scripts on, starts SF6, records, closes SF6 and switches the scripts off. Someone still has to go to CFN > Replays > Keyword Search, with the cursor on "Search by player name", once SF6 is up (not on "Search by Replay ID": the script moves there itself); the recording then starts by itself.
- Use it only when the player asks for hands-off, and only with SF6 closed. Don't use `--new-build-ok` without asking: the run wants it the first time and after an SF6 update.
- What is switched off is this PC's `"after_batch"` in `shotokan.json` (`"scripts"`, the default, or `"reframework"`). Don't change it without asking.
- `hands-off STOPPED: ...` says why; tell the player. `an earlier run didn't finish cleanly`: ask them to close SF6, then `py batch_record.py --restore`.
- `SF6 is left open`: the run closes SF6 only when that is certainly safe. Tell the player why (the line says it), let them look at the game and close it, then `--restore`.
- **Don't stop a hands-off run with TaskStop:** it ends the process without the clean-up, so SF6 stays open and the scripts stay on. If it happened: ask the player to close SF6, then run `py batch_record.py --restore` and `--mods status`.
- The exit code is 0 only when every replay was recorded and SF6 was closed. After a drift, `--file ids_retry.txt --no-obs --hands-off` starts a fresh game by itself.
- A normal run that says `The recording scripts are switched off` (usual after a hands-off run): tell the player, and with their OK and SF6 closed run `py batch_record.py --mods on`. SF6 has to be started again after it.
- `--mods status` shows what is on and off; `--mods on` / `--mods off` switch by hand (SF6 closed).

## Rules
- The script takes over the game (it presses keys in SF6). Run it only when the player asks to record.
- The OBS WebSocket password is in `tools\batch\.env`. Never open, read, print or copy `.env`. If OBS fails to connect, tell the player to check OBS is open, the WebSocket server is enabled (Tools > WebSocket Server Settings, port 4455), and the password in `.env` matches (Show Connect Info). Or offer `--no-obs` (capture only, no video, fast).
- Don't open any capture, video or log result line that shows who won before the set's blind prediction is written (shared-core-review). Report recording status only: recorded, skipped, failed.
- One run at a time; never start a second copy while one is running.

## Before running
The player needs to have:
- SF6 running with REFramework, `capture_replay.lua` and `batch_replays.lua` loaded,
- the game on CFN > Replays > Search > Keyword Search, cursor on "Search by player name" (a search result screen or the Replay ID box also works),
- the mouse pointer off the game window (SF6 menus follow the pointer),
- OBS open with the WebSocket server on (unless `--no-obs`).

If the script exits with "No status from batch_replays.lua", SF6 isn't running with the Lua script loaded, or `REFRAMEWORK_DATA` in `.env` is wrong: tell the player, don't retry.

## Steps
1. Get the IDs. Usually from the capture queue (2026-12-11): `py tools\cli.py wanted status` shows what's still to record per list, and `py tools\cli.py wanted next 40 [--list <name>]` writes the next 40 to `tools\batch\ids_next_<date>.txt` ("record the next 40" means this). A new list goes in with `wanted add <IDs file>`. Otherwise an IDs file from pull-buckler-replays (`%SHOTOKAN_HOME%\tools\batch\ids_<CFN ID>.txt`), or IDs the player gives.
2. Run from `%SHOTOKAN_HOME%\tools\batch`, in the background (a replay takes 2.5 to 3 minutes with OBS, about a minute with `--no-obs`):
   ```powershell
   py batch_record.py --file ids_<CFN ID>.txt
   py batch_record.py ID1 ID2            # IDs directly
   py batch_record.py --no-obs ID1       # capture only, no video: fast
   py batch_record.py --no-obs --normal-speed ID1   # the same at normal speed
   ```
3. When it finishes, read the last `done:` line of the output (the run then syncs the capture queue: recorded, failed, or expired on "No such replays"; failures from the game being on the wrong screen leave the replay wanted): each ID is `ok`, `skipped` or `failed: <reason>`.
4. Check the replays folder has `<ID>.mp4` and `<ID>.json` for each ok ID. A `WARNING no capture json` line means the video recorded but capture_replay.lua didn't write a capture.
   Each recorded capture also gets `<ID>.meta.json` (2026-12-10): the machine (`SHOTOKAN_MACHINE`, else the computer name), recording time, and the Buckler time and battle type from the IDs file comment. From a second PC whose replays folder is shared, the main PC fetches finished captures by itself every 10 minutes (`py tools\cli.py inbox pull --status` shows what came and what waits; T-244): nothing to carry. Without a shared folder: `py tools\cli.py bundle export --out <folder> --since <date>` there (`--folder <replays folder>` when it says 0 captures) and `py tools\cli.py inbox import <zip>` on the main PC. Its Quick reviews start by themselves only for a list approved with `py tools\cli.py review-lists approve <IDs file> --note "<who said yes, when, ticket>" --focus <CFN IDs>`: only after the player's yes.
5. Report in a few lines (per ID: recorded / skipped / failed and why), without results. Offer the next step: review with `/sf6-replay-analysis` (shared-core-review gzips and files the captures).

## If something goes wrong
- `capture refused (...)`: a fast capture failed its check twice. The last lines name the IDs: `record these again with --normal-speed: <IDs>`. Run those.
- `no new battle frame for 60 s: the game looks frozen` and `STOPPED: look at the game`: ask the player to look; if the game is frozen, restart it, record that ID with `--normal-speed`, then run the same command again.
- A `note:` line about a fast capture (e.g. an intro of another length) isn't an error. Report it.
- `drifted from the match: <IDs>` or `STOPPED: ... played another fight than the match`: ask the player to close and restart SF6 and put it on the search screen, then run `py batch_record.py --file ids_retry.txt` (with `--no-obs` if the run had it). After a STOPPED, run the same command again instead: it plays the drifted ones and the rest.
- `ConnectionRefusedError [WinError 10061]` from `obsws_python` at startup: OBS isn't open or its WebSocket server is off. Nothing was played or recorded. Ask the player to open OBS (or use `--no-obs`), then run again.
- **Many failures in a row, seconds apart** (e.g. `don't know how to reach Search by Replay ID from app.UIStartMenu`): the game fell back to its start menu, often after going offline. Stop the run (the rest would fail the same way); the replays stay wanted in the capture queue. Ask the player to put the game back on Keyword Search.
- `<ID>: not on CFN ("No such replays found")` (2026-12-14): the replay ID doesn't exist (wrong ID, or expired after a patch). The script skips it, adds it to `tools\batch\not_found.txt` and never tries it again; the capture queue marks it expired. Not a game problem, no retry.
- `STOPPED: 3 IDs in a row could not reach Search by Replay ID` (2026-12-14): the game is lost (title screen, communication error, an unknown menu); the run stops instead of failing every remaining ID. Put the game back on CFN > Replays > Search by Replay ID and run the same command again (captured IDs are skipped, a gzipped capture counts too). If the replay menu doesn't close after a match but the capture was saved, the script keeps the capture with a WARNING line.
- `search failed: <dialog text>`: the game's dialog, e.g. "No such replays found" (the ID is wrong, or the replay expired: replays stay playable by ID until a game patch, even after they drop off Buckler's list of a player's last 100).
- `timed out waiting for the replay to start`: the game was on an unexpected screen or the pointer moved the menu cursor. Ask the player to put the game back on Keyword Search and run again (recorded IDs are skipped).
- Menu steps misbehaving: `py batch_record.py --probe` prints screen changes while the player navigates by hand; sequences can be overridden in `reframework\data\sf6_batch\config.json` (see the README).
- The player can stop a run with Ctrl+C or the Stop button under "Batch replays" in the REFramework menu; Claude stops it with TaskStop.
