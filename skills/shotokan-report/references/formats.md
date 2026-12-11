# Report formats (2026-12-10)

Each format: what it answers, its sections (D = data from sf6.db, W = written in the spec), what to write and the checks. Past reports built by hand that each format replaces are listed so their structure can be reused.

## player: one player on one character
Answers: what should this player practise, and how do they compare with strong players of the character? Past examples: the Elena, Juri, Akuma and A.K.I. training-group reports (2026-12-07 to 12-09).
| Section | | What to write |
|---|---|---|
| Top 3 things to practice | W | The three gaps that would change the most sets: gap with numbers, what the peers do instead and why it works, a drill, "See: <section>" |
| These sets | D | (subject line, sets table) add who the opponents were and the caveat if they're mostly the player |
| {char} at a glance | D | One paragraph: where the player already matches the peers, where the biggest gaps are |
| Neutral and footsies | D | Buttons by range and use case (`sf6-character-notes`), whiff punishes, walk-ins; Footsies Handbook elements used / missing |
| Anti-airs and jump-ins | D | Forward and neutral jumps together; which anti-air and its reward |
| Offense and oki | D | Plus frames used, throw / shimmy / meaty mix, corner |
| Defense | D | Wake-up and after-block choices, what they cost; Drive Reversal, parry |
| Economy of buttons | D | Damage per decision press; buttons that cost more than they win |
| Damage, Drive and lethals | D | Combo routes, missed lethals with the route, Drive spending and burnouts |
| What's working: keep it | W | 2-4 strengths with numbers |
| Practice plan | W | A week or two: blocks with focus, drills, minutes, something measurable |
Checks: sample per column; tone for training partners; every claim in Top 3 backed by a table.

## mr-band: a player against the MR bands
Answers: what takes this player to the next band? Uses `sf6-mr-band-coaching` (its priorities and caveats; quote its band-gaps file date). Past example: the Blanka report of 2026-12-08.
Sections: Top 3 things for a higher MR (W), These sets (D), What separates the MR bands (D: all characters), The same on {char} only (D), the five metric groups (D + W), What's working (W), Practice plan (W).
Write: for each gap, both kinds of evidence (band gap, and what set winners at the player's level do more). Use `columns` to add notable players of the character next to the bands when they exist.
Checks: the same-character band columns are often under 100 rounds: say so; the player's own sets are mostly against their own band.

## character: the players of one character
Answers: who plays this character well and what do they share? Past examples: notable Cammy / Mai players (2026-11-30).
Sections: At a glance (D: roster), How they compare (D: glance; `columns` one per player), one W section per player (title "<player>: <what stands out>"), What they share (W), What a {char} player can take from each (W).
Write: each player's section names the one or two habits that set them apart, with the evidence (decision presses, hits by victim state).
Checks: `roster` `notable_only` for notables; ranked opponents differ by MR, so compare like with like.

## head-to-head: two players
Answers: how did these two do against each other and how do they differ? Past example: the Ryu comparison of 2026-11-30.
Spec: `player`, `opponent`, `columns` one per player (add `"char"` per column if they play several). Sections: The short version (W), Results (D: h2h), Side by side (D), the five metric groups (D + W), Practice plan (W, for each player or the one it's for).
Checks: if every set is between the two, the numbers are against each other only; say so. Training-partner tone when it's the player's training sets.

## progress: one player over time
Answers: did the last report's advice land? Past example: the A.K.I. progress report of 2026-12-03.
Spec: `columns` with date windows (`{"label": "Before <date>", "player": "@", "char": "@", "date_to": ...}`, `{"label": "Since <date>", ..., "date_from": ...}`) and `peers`; `date_from` for the sets table.
Sections: This stretch (D), The last report's feedback, point by point (W: each earlier point, the before / after numbers, kept / improved / not yet), At a glance (D), the metric groups (D + W), What's working (W), Practice plan (W).
Checks: the two windows' opponents may differ (ranked vs custom room, MR): say so.

## session: one day's sets
Answers: how did today go against the usual? Spec: `date_from` / `date_to` = the day, `columns` `[{"label": "Today", "player": "@", "char": "@", "date_from": ...}, "self_before"]`.
Sections: The short version (W), These sets (D), Against the usual (D), What cost the most (W), What worked (W), Next session (W: one or two things to try, measured on the next session).
Checks: a session is usually under 100 rounds: hints only; tie points to the set reviews' fixes.

## matchups: one player's matchups on one character
Answers: which matchups go well or badly and why? Past example: the Cammy / Mai matchups of 2026-12-06.
Sections: Across all matchups (D: matchups table), Patterns (W), then one W section per matchup worth discussing (add `["section", "metrics", {"keys": [...], "columns": [{"label": "vs Ryu", "player": "@", "char": "@", "vs_char": "Ryu"}, {"label": "Other matchups", "player": "@", "char": "@"}]}]` blocks).
Checks: matchups with 1-2 sets are anecdotes.

## free: a topic study
Answers: a question about the data (Drive Reversal rates, 2MK > Drive Rush efficiency, oki of notable players). No default sections; build it from data sections (`metrics` with `keys` and custom `columns`) and tables pulled for the question. Past examples: Drive Reversals and reversals (2026-12-06), 2MK Drive Rush efficiency (2026-12-04).
Sections usually: The short version, one section per part of the question, What this means for <player>.
