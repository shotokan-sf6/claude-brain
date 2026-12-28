# Batch replay recording

Records SF6 replays by replay ID with no clicking: `batch_replays.lua` (inside SF6) searches and plays
each replay, `capture_replay.lua` saves the frame capture, and `batch_record.py` drives OBS and files
the results as `<ID>.mp4` + `<ID>.json` in your replays folder (`SHOTOKAN_REPLAYS`, or `SHOTOKAN_HOME\replays`, set in `batch/.env`; e.g. `D:\Coaching\replays`).

## Setup (once)
1. Needs REFramework ([REFramework for SF6 (Nexus Mods)](https://www.nexusmods.com/streetfighter6/mods/73)). Copy `batch_replays.lua` (from the REFramework mods repo) into `Street Fighter 6\reframework\autorun\` (next to `capture_replay.lua`).
2. OBS: Tools > WebSocket Server Settings > Enable WebSocket server (port 4455, authentication on).
3. Install the Python packages. On Windows, if `pip` isn't recognised, use the launcher:
   `py -m pip install obsws-python python-dotenv`
4. Copy `.env.example` to `.env` (next to `batch_record.py`) and fill it in: the OBS password
   (OBS > Tools > WebSocket Server Settings > Show Connect Info) and your SF6 `reframework\data` path.

## Use
1. In SF6 go to CFN > Replays > Search > Keyword Search, with the cursor on "Search by player name".
   A search result screen, or the Replay ID box already open, also works.
2. Move the mouse off the game window. SF6 menus follow the mouse pointer, and a pointer resting over
   a menu moves the cursor to a different row.
3. Run:

       py batch_record.py ID1 ID2 ID3
       py batch_record.py --file ids.txt          (one ID per line, # comments allowed)
       py batch_record.py --no-obs ID1 ID2        (play and capture only, no video: fast, about a minute a match)
       py batch_record.py --no-obs --normal-speed ID1    (the same at the game's normal speed)

Already-recorded IDs are skipped; a failed ID is retried once, then skipped. A replay that drifted waits for a fresh game (below). Progress is in `batch_record.log`.
Stop at any time with Ctrl+C, or the Stop button under "Batch replays" in the REFramework menu.

## Fast and regular recording
- **With OBS: regular.** The replay plays at its normal speed and the capture script reads every drawn frame.
- **With `--no-obs`: fast, by default.** The script reads every battle frame inside the game and the game runs up to 15 of them per
  drawn frame during the fight, the intro and the round call. The end of a round (longer when it ends on a super) and everything
  after a K.O. play at normal speed, except for the parts below. In-game tests gave the same data during the fight as regular captures.
- `--normal-speed` turns fast off for a `--no-obs` run.
- **Round endings are fast too (script v4.2):** the pause after a round plays at 3 battle frames per drawn frame and 80 frames of the K.O.
  at up to 15, about 4 seconds saved a round. Not after the last round or a round won by a super. The game makes the pause longer that way
  (372 to 432 battle frames instead of 301); nothing in the analysis reads it, and the fight and the K.O. are the same. `--normal-round-ends`
  turns this off, `--wait-pace N` sets another pace (1 to 15). With an older script round endings play at normal speed and the run says so.
  From script v4.4 on the pause keeps its length also when the game draws more than 60 frames a second.
- **Three more parts are fast from script v4.3 on.** With an older script they play as before, and the run says so in one line.

  | Name | What |
  |---|---|
  | `super-live` | A round that ends on a super stays fast until that super starts, then plays at normal speed to its end. Without it: the last 600 battle frames at normal speed. |
  | `last-ko` | The 80 frames of the K.O. also after the last round, when no super ended it. |
  | `after-match` | From the end of the match to the result menu, only once the capture is saved. |

  `--without NAME` leaves one out (more than once, or `--without super-live,last-ko`). Use it when two captures of a replay differ, to find out
  which part it comes from. `--normal-round-ends` turns `last-ko` off too. The capture says which were on (`info.capture`), and `capture_check.py` prints it.
- The mode is set in `reframework\data\capture_mode.json` for the length of the run and put back to regular at the end, also after an
  error or Ctrl+C. If the run is killed it ends by itself within 5 minutes.
- Every fast capture is also checked for frames missing during a fight and readings that failed. One that fails goes to
  `reframework\data\capture_rejected\`, and the last lines of the run name the IDs to record again with `--normal-speed`.
- Fast needs `capture_replay.lua` v3.9 or newer in the game and `capture_check.py` next to `batch_record.py`. Without them the run says so and
  records at normal speed.
- Each `<ID>.meta.json` says how the capture was made (`capture_mode`: fast or regular; `capture_version`: the script), and the capture
  itself does too (`info.capture`).

## Drift: when the playback isn't the match
Now and then the game plays a replay's inputs into another fight than the real one. It has been seen after 25 or more replays in one
game session, and the same replay was right at once in a fresh game. The capture looks normal, so `capture_check.py` compares every
capture, fast or with OBS, with the replay's own data before it is filed:
- both super gauges at the end of each round (needs `capture_replay.lua` v4.1; captures from older scripts only get a note),
- who has health left: after a K.O. the loser has none and the winner has some; when the time ran out the winner has more,
- in fast captures, the round's length.

A drifted capture goes to `reframework\data\capture_rejected\`, its video to `rejected\` in the replays folder (nothing is deleted), and
the ID to `ids_retry.txt` next to the script. The batch goes on, but doesn't play that replay again before SF6 has been restarted.
Two in a row, or three in a run, stop the batch. Then restart the game, go back to the search screen and run:

    py batch_record.py --file ids_retry.txt [--no-obs]

An ID leaves the list once it is recorded. The log says how many replays this game session has played, and
`py capture_check.py <file>` checks a capture by hand. Nothing it prints gives a result away.

## Another way to start a replay
`--start search` is the default: each replay is found with the search in CFN. `--start menu` starts them from the main menu, but only with an optional
add-on that isn't part of this package (`local-addons\menu-start\` in your coaching folder). Without it `--start menu` says so and stops; everything else works the same.

## Hands-off: start and close SF6 around a batch
    py batch_record.py --file ids.txt --no-obs --hands-off

This switches the recording scripts on, starts SF6 through Steam, waits for the search screen, records, closes SF6 and switches the
scripts off again, also after an error or Ctrl+C. Close SF6 before you start it.

**With the search (the default), someone still has to go through the menus:** once SF6 is up, go to CFN > Replays > Keyword Search, with the cursor on "Search by player name",
and leave it there (not on "Search by Replay ID": the script moves up to that row itself). The recording starts by itself. You have 7 minutes (`HANDS_OFF_START_TIMEOUT`, in seconds).

**With `--start menu`** (the optional add-on) nobody has to: it goes on to the main menu by itself. After a drift SF6 is started once more, by itself, for
the replays that drifted or weren't tried. The add-on's scripts in SF6 are switched on and off together with ours, also with `--mods`.

What is switched off afterwards is a setting of each PC: `"after_batch"` in `shotokan.json` in your coaching folder.

| `"after_batch"` | What is switched off | Good for |
|---|---|---|
| `"scripts"`, or not set | only `capture_replay.lua` and `batch_replays.lua` (they move to `reframework\autorun-shotokan-off\`) | a PC where you play and use other scripts |
| `"reframework"` | all of REFramework (`dinput8.dll` is renamed) | a PC that only records |

It stops, with the reason, when SF6 is already running, Steam has an update for the game waiting, a window comes up that it doesn't
know, or it isn't clear which file is the right one. It presses no key on the way. The first time, and after every SF6 update, it wants
`--new-build-ok`: check first that the recording scripts still work.

By hand, with SF6 closed:

    py batch_record.py --mods status      what is on and off, and what else is in the folders
    py batch_record.py --mods off         switch off what the setting says
    py batch_record.py --mods on          switch on everything recording needs
    py batch_record.py --restore          after a crash or power cut: put back what was there before the run

**When SF6 stays open.** The run only closes the SF6 it started itself, and only on the main menu, CFN or a search screen. During a replay,
after a window it doesn't know, or when SF6 was restarted by someone else, it leaves the game open and the scripts as they are, and says
so. Look at the game, close it yourself, then run `--restore`. The same after a crash or a killed run: until `--restore` has run, the next
hands-off run refuses.

The last line always says how things are and what to do next. The exit code is 0 only when every replay was recorded and SF6 was closed.

A normal run (without `--hands-off`) stops at once when the scripts are switched off or don't answer, and names the command. It never
switches them on by itself.

## Updating a PC that already records
Close or finish any run first. Copy files over the old ones and delete nothing: `.env`, `shotokan.json`, ID lists, `not_found.txt` and logs stay.
If the scripts are switched off (`py batch_record.py --mods status`), run `--mods on` first: a new copy next to a switched-off one makes the next run refuse.
1. Copy `batch_record.py`, `capture_check.py`, `hands_off.py` and this README into your `tools\batch\` folder.
2. Copy `capture_replay.lua` and `batch_replays.lua` into `Street Fighter 6\reframework\autorun\`. Keep a copy of the old ones outside
   `autorun` (every `.lua` in there is loaded).
3. In the game's REFramework menu (Insert): ScriptRunner > Reset scripts, or restart the game. Script Generated UI must show **Replay Capture v4.1**.

Only the game script updated: everything records as before (regular), unchecked. Only `batch_record.py` updated: `--no-obs` runs say the game's script is
older and record at normal speed. To go back, copy the old files back and reset the scripts.

## How it moves through the menus
The script reads which screen is on top (`app.UIFlowManager`) and only presses keys on screens it knows.
On any other screen it waits, then stops with an error rather than guessing.

| Screen | What it does |
|---|---|
| Keyword Search | waits for the fade-in, then W (wraps from "Search by player name" to "Search by Replay ID") and F |
| Replay ID box | submits the ID directly (`TextInputDialogWidget:InvokeResultEvent`) |
| Search result | F to open the result |
| Replay info | F to start the replay |
| Play Again / End Replay menu | S once to End Replay, then F (a retry presses F only) |
| Search result again (after a replay) | Escape back to Keyword Search |
| A dialog (e.g. "No such replays found") | records its text; the ID fails with `search failed: ...` |

After a replay SF6 rebuilds CFN top > search result > replay info by itself, so the script waits for
each screen to settle before pressing anything.

Timing details that matter:
- **One press = one frame.** As in rkaganda's `flow_control.lua`, a key is reported down for a single
  rendered frame. The game counts a press on every frame a key is down, so at high frame rates
  (menus run around 120 fps) a key held for a few frames moved the cursor several rows.
- **Waits are in real time.** Waits are counted in 1/60 s of the game's clock, not in rendered frames,
  so they don't shrink when the frame rate goes up. The REFramework panel shows the current frame time.
- **Screens fade in.** Keys pressed while a screen is still fading in are dropped, so each screen has a
  settle time before its first key (longer for Keyword Search and the replay info screen).

## If a step goes wrong
1. `py batch_record.py --probe` prints each screen change (also saved to
   `reframework\data\sf6_batch\flows.json`) while you navigate by hand.
2. Override any sequence in `reframework\data\sf6_batch\config.json`, then use Reset scripts in REFramework.
   Each step is `[key, wait]`: the key is pressed once, then the script waits that many 1/60 s ("" only waits).
   Keys are `via.hid.KeyboardKey` names (`F` confirm, `Escape` back, `W`/`S` up/down). Examples:

       {"nav": {"app.UICFNReplayTopTabSearchChildSearchId.FlowParam": [["",30],["W",3],["",20],["F",3],["",40]]},
        "on_end": [["",30],["S",3],["",15],["F",3],["",60]],
        "settle_screen": {"app.UICFNReplayTopTabSearchChildSearchId.FlowParam": 120}}

   `nav` is per screen while looking for the search box; `on_results`, `on_info` and `on_end` run on the
   result, info and end-of-replay screens; `settle_frames` / `settle_screen` set how long a screen must stay
   on top before keys are pressed.
3. When a search fails, the log shows the game's dialog text after `dialog=`.

## Pull replay IDs from Buckler
`buckler_replays.py` gets a player's newest replay IDs (up to 100, Buckler's limit) from their Buckler Battle Log, in the same format `batch_record.py --file` reads. It uses the same method as [sfbuff](https://github.com/alanoliveira/sfbuff): the Buckler site's Next.js data files, with your own logged-in session.
1. Sign in at streetfighter.com/6/buckler in your browser, open DevTools > Network, click any Buckler request and copy its `cookie` request header.
2. Paste it after `BUCKLER_COOKIE=` in `.env` (see `.env.example`). Cookies expire; a 403 means paste a fresh one.
3. Run it, then record:

       python buckler_replays.py <CFN ID>                     100 newest -> ids_<CFN ID>.txt
       python buckler_replays.py <CFN ID> -n 30 --type ranked 30 newest ranked only (read from the Ranked tab, which keeps its own last 100)
       python buckler_replays.py <CFN ID> --json replays.json also save players, characters, MR/LP and round results
       python batch_record.py --file ids_<CFN ID>.txt
The IDs file can hold any names (UTF-8); `batch_record.py` reads it as UTF-8, with or without a BOM.
It waits between pages and stops at a rate limit (405), maintenance (503) or an expired cookie (403) with a message saying which.
