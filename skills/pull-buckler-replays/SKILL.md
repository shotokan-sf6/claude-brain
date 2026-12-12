---
name: "pull-buckler-replays"
description: "Pull a player's most recent SF6 replay IDs (up to 100) from Buckler by CFN ID with tools\\batch\\buckler_replays.py, optionally filtered by battle type, ready for batch_record.py."
---

# Pull Buckler replays

Gets a player's newest replay IDs from Buckler's Battle Log (streetfighter.com/6/buckler) with the player's script `%SHOTOKAN_HOME%\tools\batch\buckler_replays.py` (also in the shotokan-sf6/tools repo under `batch/`). Its output is an IDs file in the `batch_record.py --file` format, so the replays can then be recorded and captured.

## What the script does
- Same method as sfbuff (github.com/alanoliveira/sfbuff): reads the Buckler site's Next.js `buildId` from `/6/buckler`, then pages `/6/buckler/_next/data/<buildId>/en/profile/<CFN ID>/battlelog.json?page=1..10` (10 replays a page; Buckler lists only the last 100; older replays stay playable in-game by ID until a game patch, so keep the IDs files). Waits 1.5 s between pages. With one `--type` that has its own tab it reads that tab instead, which keeps its own last 100 matches: `ranked` (`.../battlelog/rank.json`, 2026-11-28), `custom_room` (`.../battlelog/custom.json`) and `battle_hub` (`.../battlelog/hub.json`, 2026-12-04). Pass `--out` / `--json` per type when pulling several tabs, or each run overwrites `ids_<cfn>.txt`.
- Battle types: 1 ranked, 2 casual, 3 battle_hub, 4 custom_room.
- Errors: 403 = not logged in or cookie expired; 405 with the firewall header = rate limited (wait a few minutes); 503 = maintenance; 404 HTML = site redeployed (the script refetches the buildId once).

## Rules
- Buckler needs the player's logged-in session cookie, kept in `BUCKLER_COOKIE` in `tools\batch\.env` (or a file passed with `--cookie-file`). Never ask for, read, print, copy or store the cookie, and never open `.env`. If the script reports a missing or expired cookie, tell the player how to refresh it: sign in to streetfighter.com/6/buckler in their browser, DevTools > Network > any Buckler request > copy the `cookie` request header > paste it after `BUCKLER_COOKIE=` in `tools\batch\.env`.
- Claude's shells usually can't reach streetfighter.com. If the run fails on the network (name resolution, connection refused, a proxy 403 that isn't Buckler's), don't retry another way: give the player the PowerShell command to run and wait for their output.
- Don't hammer Buckler: one run per request, no loops over many players without the player asking; on a rate limit, stop and say to wait.
- Ask for the CFN ID (Buckler short_id, e.g. The player's CFN ID) if the player gives only a name; check sf6.db's `players` table (and `player_names`, earlier names) for it first. Players are identified by CFN ID everywhere: a name match is only a hint, because players rename.

## Steps
1. Work out the inputs: CFN ID, how many (default 100, max 100), battle types if the player names any (`--type ranked`, repeatable), and whether they want details (`--json <file>`).
2. Run, from `%SHOTOKAN_HOME%\tools\batch`:
   ```powershell
   py buckler_replays.py <CFN ID> [-n N] [--type ranked] [--json <cfn>_replays.json]
   ```
   Output: `ids_<CFN ID>.txt` next to the script (or `--out <file>`), one ID per line with a `# date type: P1 (char) vs P2 (char)` comment, newest first.
3. Report in a few lines: how many IDs, the date range, the battle-type split, and the opponents and characters if they help. If character names come back empty (only IDs), map them with `reframework\data\sf6_moves\char_names.json`.
4. Mark which IDs already have captures in `%SHOTOKAN_HOME%\replays` (`<ID>.json` or `<ID>.json.gz`) so the player knows what's new.
5. If the player wants the list recorded (now or later), queue it: `py tools\cli.py wanted add tools\batch\ids_<CFN ID>.txt` (capture queue, 2026-12-11). Only queued lists are tracked; `wanted status` shows what's still to record.
6. Offer the next step: record them with `py batch_record.py --file ids_<CFN ID>.txt` (already-recorded IDs are skipped), then review with sf6-replay-analysis. Group the new IDs into sets by opponent and time when they want a review.
## Rankings (top players by MR)
`tools\batch\buckler_ranking.py` (2026-12-09) pulls the Master ranking with the same cookie and _next/data route: `py buckler_ranking.py [--top 500] [--per-char 20] [--chars luke,jamie] [--out ranking_<date>]`. `--top` is the overall list, one row per player at their highest-MR character (`character_filter=2`); `--per-char` is each character's top K (`character_filter=4&character_id=<slug>`, the slug is the row's `character_tool_name`: gouki = Akuma, vega = M. Bison, cviper, jp, chunli, honda, deejay). 20 rows a page, 1.5 s between pages; the default run is about 60 requests. Writes `<out>.json` (all Buckler fields per row) and `<out>.tsv`, marking players already in sf6.db and their flags. When a new character is released, add its slug to `DEFAULT_CHARS` (rows of another character are dropped and reported, so a wrong slug shows up).
- **Site feed (2026-12-09, every 12 hours at 7:07 AM and PM; the player changed it from hourly):** the Windows scheduled task "SHOTOKAN Buckler rankings" runs `tools\batch\rankings_hourly.ps1` while the player is logged on: `buckler_ranking.py --slim rankings_latest.json --slim-only`, then scp + atomic mv to `/srv/shotokan/data/rankings.json`, which the site's Library > Buckler rankings page (`/rankings`) reads. Log: `tools\batch\rankings_hourly.log`. The page warns when the data is over 26 hours old; the usual causes are an expired cookie (log shows 403), a locked ssh-agent (scp failed) or Buckler maintenance (503). Stop it with `Unregister-ScheduledTask -TaskName 'SHOTOKAN Buckler rankings' -Confirm:$false`.
