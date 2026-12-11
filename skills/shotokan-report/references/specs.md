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

## Data sections
| Key | Args | What it shows |
|---|---|---|
| `subject` | | One line: sets, rounds and MR median on the character |
| `sets` | | The subject's sets on the character (within date_from / date_to): date, opponent, type, games, top damage starter each side |
| `glance` | `keys`, `columns` | 18 headline metrics against the columns |
| `metrics` | `group` (Neutral, Offense, Defense, Button economy, Drive, Damage taken, Position) or `keys`, `columns` | A registry group or a list of metrics against the columns |
| `bands` | `keys`, `same_char` | The subject against ≤1600 / 1601-1799 / 1800+ / notables (notables kept out of the bands, like mr_band_gaps.py) |
| `roster` | `char`, `notable_only`, `min_sets` (5), `keys`, `limit` (20) | The players of a character: sets, MR median, archetype, a few metrics |
| `h2h` | `a`, `b` (default the subject and `opponent`) | Every set between two players, with set winners |
| `matchups` | `min_sets` (2) | The subject's sets by opponent character: sets, games won-lost, damage per press both ways |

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
