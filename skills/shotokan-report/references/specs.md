# Report specs: fields, blocks, data sections, comparison groups (2026-12-10)

Code: `tools\shotokan\reports\` (`__init__.py` formats and build, `sections.py` data sections and groups, `render.py` blocks and page). `py tools\cli.py report sections` lists the sections and formats.

## Spec fields
```json
{
 "template": "player",                      // the format: player, mr-band, character, head-to-head, progress, session, matchups, free
 "player": "SomePlayer",                        // name, past name or CFN ID (optional for character / free)
 "char": "Blanka",                          // the subject's character (sf6.db spelling: "M Bison", "E Honda", "C.Viper", "A.K.I.")
 "opponent": "the player",                       // head-to-head only
 "date_from": "2026-12-01", "date_to": "2026-12-10",   // limits the sets table; self_before compares with sets before date_from
 "exclude": ["punish_counters"],   // optional: drops these metrics from every metric table (glance, bands, metrics), template sections included
 "columns": ["player", "peers", "notable"],            // comparison groups for every data table (default shown)
 "out": "someplayer-blanka-report-2026-12-10.html",
 "date": "2026-12-10", "title": "...", "heading": "...", "byline": "...", "players": "SomePlayer, Shigematsu", "summary": "...",
 "intro": [blocks],
 "sections": {"Top 3 things to practice": [blocks], "Neutral and footsies": [blocks], "A new section": [blocks]}
}
```
- A format's section gets its data blocks first, then the spec's blocks for the same title. A title the format doesn't have is added before the format's last section. Hand-written sections left empty are dropped.
- Titles may use `{char}` and `{player}`.

## Blocks
`["p", text]`, `["note", text]` (small grey caveat), `["h3", text]`, `["ul", [item, [item, [subitems]]]]`, `["ol", [...]]`, `["table", [headers], [[cells]...]]`, `["section", key, {args}]` (a data section, anywhere). Text is escaped; `**bold**` works.
`["flow", {"cols": 3, "nodes": [[id, label, row, col, kind]], "edges": [[from, to, label]]}]` (2026-12-17): a flow chart drawn as inline SVG. Nodes sit on a row / column grid; kind is `start` (dark), `option` (outlined: a choice), `outcome` (grey) or `exploit` (gold). An edge to a later row runs down; an edge back to an earlier row runs up the side (leave its label empty). Edges from one box to several boxes in the next row share a horizontal line, so don't cross two fans between the same rows. First used by `cammy-2hp-flow-2026-12-17`.

## Data sections
| Key | Args | What it shows |
|---|---|---|
| `subject` | | One line: sets, rounds and MR median on the character |
| `sets` | | The subject's sets on the character (within date_from / date_to): date, opponent, type, games, top damage starter each side |
| `glance` | `keys`, `columns`, `exclude` | 18 headline metrics against the columns; `exclude` drops listed metrics (e.g. `["punish_counters"]` while T-61 is open) |
| `metrics` | `group` (Neutral, Offense, Defense, Button economy, Drive, Damage taken, Position) or `keys`, `columns` | A registry group or a list of metrics against the columns |
| `bands` | `keys`, `same_char`, `exclude` | The subject against ≤1600 / 1601-1799 / 1800+ / notables (notables kept out of the bands, like mr_band_gaps.py) |
| `roster` | `char`, `notable_only`, `min_sets` (5), `keys`, `limit` (20) | The players of a character: sets, MR median, archetype, a few metrics |
| `h2h` | `a`, `b` (default the subject and `opponent`) | Every set between two players, with set winners |
| `matchups` | `min_sets` (2) | The subject's sets by opponent character: sets, games won-lost, damage per press both ways |
| `profile` | `min_sets` (10) | The subject on the character as the player page shows it (2026-12-17, T-75): player archetype, the trait line (2-3 kept-visible spectra furthest from 3, at least 0.75 away), style labels that held in more than half of the sets, and a table of every kept-visible spectrum's mean |
| `neutral` | `who` (default the first column), `groups` (default the character at 1,401-1,600 / 1,601-1,800 / 1,801+ and its notables), `top` (8), `min_rounds` (20) | Neutral presses by distance in squares (share, net per press) and the subject's top buttons (a round, median distance, landed / got hit, net) with each group's rate (`reports\coaching.py`) |
| `oki` | `who`, `groups` (default the character at 1,201-1,600 / 1,601-1,800 / 1800+ or notable), `top` (6) | Knockdowns, the oki mix (mediums and heavies, lights, throws, specials...), net per oki press, the defenders' wake-up choices, the top oki buttons |
| `hardest_matchups` | `n` (3), `min_sets` (2), `min_games` (4), `ranked` (true) | The subject's ranked record by opponent character, hardest first (most games lost net, then win rate, then damage taken), the n hardest marked |
| `matchup` | `vs` (opponent character) | The subject's ranked sets against `vs` next to the character at 1,601+ or notable and every character at 1,201-1,600 / 1,601-1,800 / 1800+ against `vs`: metrics, the opponent's top starters, how its free jump-ins ended |
| `matchup_buttons` | `vs` | The subject's neutral buttons against `vs` next to the character at 1,601+ or notable |
| `strings` | `part` (profile, openings, phase, after, harvest), `kind` (pressure / oki), `columns`, `top` (5, openings) | Pressure or oki strings per column (2026-12-13, `reports\strings.py`, same string rules as the `sc_*` metrics): profile (presses, throws, shimmies, frame kills, landed, got hit, damage per string), the most common opening sequences, first third against last third of each set, the next string after each outcome, and the second half after 2+ throws landed in the first half (structure and conditioning) |
| `win_vs_expected` | `stat` (a registry metric key), `edges` (cut points, e.g. [5, 10, 15, 20, 30]), `zero` (an exact-0 bin first), `group` (any comparison group; default every player), `min_rounds` (4), `label` (first column header), `rounds` (true), `extra` (registry metrics pooled per bin, `KEY` or `[KEY, "header"]`), `note` (true) | Actual win rate against the MR-expected win rate (1 / (1 + 10^((opp MR - MR) / 400)) at the set's start), with player-sets binned by the metric's value in each set: player-sets, rounds, won, MR expected, won - expected in points with a 95% range, and the extra columns. Decided, non-excluded sets with both MRs known (2026-12-16, `reports\winrate.py`; first used by the throw-aversion report with `throw_turn_share_pct` and `oki_throw_share_pct`) |

Metric keys are the registry's (`tools\docs\metrics.md`). Counts are per round, rates pooled over every chance.

## Comparison groups (columns)
Presets: `player` (the subject on the character), `peers` (other notable or 1,900+ MR players of the character), `notable` (all notables), `self_before` (the subject's own sets before `date_from`).
A dict builds any other group; every key is optional:
```json
{"label": "Shigematsu", "player": "Shigematsu", "char": "@"}             // one player ("@" char = the report's character)
{"label": "Top 3", "player": ["Shigematsu", "ACQUA"]}           // several players pooled
{"label": "1800+ Blanka", "band": "high", "char": "@", "exclude_subject": true}
{"label": "Since 1 Dec", "player": "@", "char": "@", "date_from": "2026-12-01"}   // "@" player = the report's player
{"label": "vs Ryu", "player": "@", "vs_char": "Ryu"}   {"label": "vs the player", "player": "@", "vs_player": "the player"}
{"label": "Ranked 1,700-1,900", "ranked": true, "mr_min": 1700, "mr_max": 1900, "char": "@"}
{"label": "1601-1799", "mr_min": 1601, "mr_max": 1799, "notable": false, "exclude_player": "the player"}   // non-notables only, one player left out
```
MR is the player's MR at the start of the set. Bands: low ≤1600, mid 1601-1799, high 1800+; `band` keeps notables out.
