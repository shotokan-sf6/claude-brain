---
name: batch-record-replays
description: Record a list of SF6 replays by replay ID with no one at the controls, using tools\batch\batch_record.py (batch_replays.lua plays each replay in SF6, capture_replay.lua saves the frame capture, OBS records the video) and file them as <ID>.mp4 + <ID>.json in the replays folder. Use after pull-buckler-replays, or when the player gives replay IDs to record or capture.
---

# Batch record replays

Records SF6 replays by replay ID with the player's script `%SHOTOKAN_HOME%\tools\batch\batch_record.py` (also in the shotokan-sf6/tools repo under `batch/`; details in `tools\batch\README.md`).

## Paths
Paths here are written from `%SHOTOKAN_HOME%`, the SHOTOKAN coaching folder (the one holding `tools\`, `replays\` and `history\`). If the variable isn't set, use that folder: on the player's PC it's `%SHOTOKAN_HOME%`. In PowerShell it's `$env:SHOTOKAN_HOME`, in bash `$SHOTOKAN_HOME`.
The script reads its own paths from the environment or `tools\batch\.env` (never open `.env`; ask the player to set values there):
- `REFRAMEWORK_DATA`: SF6's `reframework\data` folder (defaults to the standard Steam install path).
- Replays folder: `SHOTOKAN_REPLAYS`, else `REPLAYS_DIR`, else `%SHOTOKAN_HOME%\replays`. The script exits with a message if none is set. Below, "the replays folder" means this folder.

The script needs SF6 and OBS on the same PC, so it only runs where Claude has a shell on that PC (Claude Code, or a claude.ai session with the device bridge). Anywhere else, give the player the commands to run themselves.

## What it does
For each ID the script:
1. asks `batch_replays.lua` (inside SF6, through `reframework\data\sf6_batch\command.json` / `status.json`) to search for and play the replay,
2. starts OBS recording when the match starts and stops it when the match ends,
3. moves the video and the capture into the replays folder as `<ID>.mp4` and `<ID>.json`.

IDs that already have both files are skipped. A failed ID is retried once (`--retries N` changes that), then skipped. Progress goes to the output and `tools\batch\batch_record.log`: a `--- n/total: <ID>` line before each replay and, after each one, a progress bar (`[####----] n/total (pct%) - ok, skipped, failed; elapsed, time left`), with time left estimated from recorded replays only. When the player asks how a run is going, read the last progress line; it shows status counts only, no results.

## Rules
- The script takes over the game (it presses keys in SF6). Run it only when the player asks to record.
- The OBS WebSocket password is in `tools\batch\.env`. Never open, read, print or copy `.env`. If OBS fails to connect, tell the player to check OBS is open, the WebSocket server is enabled (Tools > WebSocket Server Settings, port 4455), and the password in `.env` matches (Show Connect Info). Or offer `--no-obs` (capture only, no video).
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
2. Run from `%SHOTOKAN_HOME%\tools\batch`, in the background (each replay takes a few minutes):
   ```powershell
   py batch_record.py --file ids_<CFN ID>.txt
   py batch_record.py ID1 ID2            # IDs directly
   py batch_record.py --no-obs ID1       # capture only, no video
   ```
3. When it finishes, read the last `done:` line of the output (the run then syncs the capture queue: recorded, failed, or expired on "No such replays"; failures from the game being on the wrong screen leave the replay wanted): each ID is `ok`, `skipped` or `failed: <reason>`.
4. Check the replays folder has `<ID>.mp4` and `<ID>.json` for each ok ID. A `WARNING no capture json` line means the video recorded but capture_replay.lua didn't write a capture.
   Each recorded capture also gets `<ID>.meta.json` (2026-12-10): the machine (`SHOTOKAN_MACHINE`, else the computer name), recording time, and the Buckler time and battle type from the IDs file comment. On a second PC, carry captures to the main PC with `py tools\cli.py bundle export --out <folder> --since <date>` and import them there with `py tools\cli.py inbox import <zip>`.
5. Report in a few lines (per ID: recorded / skipped / failed and why), without results. Offer the next step: review with `/sf6-replay-analysis` (shared-core-review gzips and files the captures).

## If something goes wrong
- `ConnectionRefusedError [WinError 10061]` from `obsws_python` at startup: OBS isn't open or its WebSocket server is off. Nothing was played or recorded. Ask the player to open OBS (or use `--no-obs`), then run again.
- **Many failures in a row, seconds apart** (e.g. `don't know how to reach Search by Replay ID from app.UIStartMenu`): the game fell back to its start menu, often after going offline. Stop the run (the rest would fail the same way); the replays stay wanted in the capture queue. Ask the player to put the game back on Keyword Search.
- `<ID>: not on CFN ("No such replays found")` (2026-12-14): the replay ID doesn't exist (wrong ID, or expired after a patch). The script skips it, adds it to `toolsatch
ot_found.txt` and never tries it again; the capture queue marks it expired. Not a game problem, no retry.
- `STOPPED: 3 IDs in a row could not reach Search by Replay ID` (2026-12-14): the game is lost (title screen, communication error, an unknown menu); the run stops instead of failing every remaining ID. Put the game back on CFN > Replays > Search by Replay ID and run the same command again (captured IDs are skipped, a gzipped capture counts too). If the replay menu doesn't close after a match but the capture was saved, the script keeps the capture with a WARNING line.
- `search failed: <dialog text>`: the game's dialog, e.g. "No such replays found" (the ID is wrong, or the replay expired: replays stay playable by ID until a game patch, even after they drop off Buckler's list of a player's last 100).
- `timed out waiting for the replay to start`: the game was on an unexpected screen or the pointer moved the menu cursor. Ask the player to put the game back on Keyword Search and run again (recorded IDs are skipped).
- Menu steps misbehaving: `py batch_record.py --probe` prints screen changes while the player navigates by hand; sequences can be overridden in `reframework\data\sf6_batch\config.json` (see the README).
- The player can stop a run with Ctrl+C or the Stop button under "Batch replays" in the REFramework menu; Claude stops it with TaskStop.
