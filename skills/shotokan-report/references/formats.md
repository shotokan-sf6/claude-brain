# Report formats (2026-12-10)

Each format: what it answers, its sections (D = data from sf6.db, W = written in the spec), what to write and the checks. Past reports built by hand that each format replaces are listed so their structure can be reused.

## player: one player on one character
Answers: what should this player practise, and how do they compare with strong players of the character? Past examples: the Elena, Juri, Akuma and A.K.I. training-group reports (2026-12-07 to 12-09).
| Section | | What to write |
|---|---|---|
| Top 3 things to practice | W | The three gaps that would change the most sets: gap with numbers, what the peers do instead and why it works, a drill, "See: <section>" |
| These sets | D | (subject line, sets table) add who the opponents were and the caveat if they're mostly the player |
| Profile | D | (2026-12-17, section `profile`: the player archetype, the trait line of the 2-3 kept-visible spectra furthest from 3 (10+ sets), the style labels that held in most sets, every kept-visible mean) one or two sentences on what the line means against this opponent pool; never call an internal spectrum (Space, Drive spending) a trait; a profile style label may use Space (Herder) |
| {char} at a glance | D | One paragraph: where the player already matches the peers, where the biggest gaps are |
| Neutral and footsies | D | Buttons by range and use case (`sf6-character-notes`), whiff punishes, walk-ins; Footsies Handbook elements used / missing |
| Anti-airs and jump-ins | D | Forward and neutral jumps together; which anti-air and its reward |
| Offense and oki | D | Plus frames used, throw / shimmy / meaty mix, corner |
| Defense | D | Wake-up and after-block choices, what they cost; Drive Reversal, parry; block punishes (close range; never "close punishes"; ranged windows only as a leak) |
| Economy of buttons | D | Damage per decision press; buttons that cost more than they win |
| Damage, Drive and lethals | D | Combo routes, missed lethals with the route, Drive spending and burnouts |
| What's working: keep it | W | 2-4 strengths with numbers |
| Practice plan | W | A week or two: blocks with focus, drills, minutes, something measurable |
Checks: sample per column; tone for training partners; every claim in Top 3 backed by a table.

## mr-band: MR band coaching for one player (format saved by 2026-12-12)
Answers: what takes this player to the next MR step, with evidence from their sets and higher-MR games? Uses `sf6-mr-band-coaching` (priorities, caveats, the set-winner splits; quote its band-gaps file date). Examples: the two week reports of 2026-12-12 in `reports\specs\` (`*-week-2026-12-12.json`; both a `session` week report with this format added; a standalone report uses the same sections).

**Target the next step, not the top (2026-12-12).** A player under 1,600 is coached toward 1,600 first: compare with the groups just above them, not 1800+. Columns (a `glance` section with `columns`): the player's window (give `player` as the CFN ID and `char`; `"@"` only works in top-level columns), then non-notable groups `1,201-1,400`, `1,401-1,600`, `1,601-1,800` (`mr_min` / `mr_max`, `notable: false`, `exclude_subject: true`), then the player's character at the target band (`char: "@"`). For a 1,600-1,800 player shift the groups up (1,601-1,800 / 1,801-2,000 / notables) and use view 2.

Sections, in order (W = written, D = data):
1. **The short version** (W): three points, each with the number, the fix and a drill, then "See: <section>".
2. **What gets <player> to <target>** (D + W): one line on the player's MR and the target; the band table; a note with the group definitions and caveats; "Already at <target> level or past it" (W, lead with it, numbers against the target groups); **Priority 1-3** (W): the rows where the player is behind even the group at their own level, each with the gap against every group, the set-winner split, two or three examples with round @ timer, the fix in the character's terms and a drill; a closing note naming the gaps that aren't priorities yet.
3. **Neutral: buttons and distances** (D `neutral` + W): where the player presses by distance band in squares (under 0.75, 0.75-1.25, 1.25-1.75, 1.75-2.5; share and net damage per press) next to the same character at 1800+ and notables; the player's top neutral buttons (a round, median distance, landed / got hit, net) with the notables' rate. Then the distances to play from, which buttons to use more or less and why (`sf6-coach-shog`: explain why a button works), and the Footsies Handbook elements that apply.
4. **Oki: after a knockdown** (D `oki` + W): knockdowns a round, the oki mix (mediums and heavies / lights / throws / specials) against the same character at 1800+ or notable, what the defenders did on wake-up (pressed %, reversal timing %) and what each oki choice netted, with each button's startup and block advantage and the share of oki that is plus on block. Default the plan to the character's plus-on-block button, and say what the player did after it was blocked (sf6-coach-shog: oki buttons, plus on block first). Then **How to structure it**: a numbered layer plan (default meaty button that beats the shown wake-up press, throw once they block, shimmy once they tech, block once a reversal is shown with the Drive / super condition), tied to Structure note #1 and the throw rule.
5. **The three hardest matchups** (D `hardest_matchups`, then per matchup an h3, D `matchup` and W): the section's rule picks them (most games lost net, then win rate, then damage taken; at least 2 sets and 4 games). For each: where the damage came from (opponent's top starters, damage-taken lenses, how the opponent's free jump-ins ended), the player's buttons that won or lost there, the same character at 1,601+ or notable in the matchup, and every character at 1,201-1,600 / 1,601-1,800 / 1800+ against that opponent character; then a plan. Say when the same-character sample is one or two sets.
6. **Next session** (W): one measurable item per priority, plus the oki plan.

Data sections (`reports\coaching.py`; see specs.md): `neutral` in section 3, `oki` in section 4, `hardest_matchups` and one `matchup` per matchup in section 5 (`matchup_buttons` when the buttons matter). Before writing, print the same evidence as text: `py tools\cli.py report evidence <CFN> <char> [--from D --to D --ranked] --vs <Opp1> <Opp2> <Opp3>` (use the window of the report's first column, so the text and the tables agree). Other evidence:
- Examples with timestamps: `lethal_chances` (missed confirms, by victim health), `whiff_windows` (`chance=1`, not punished: state, pressed, best), `jump_ins`; the `bands` numbers and set-winner splits from `tools\mr_band_gaps.py --player`.

Checks: every number in the text matches the band table or the script output for the same window (the week window and the all-sets window differ: say which); same-character groups are often under 100 rounds (hint); the matchup groups for "every character vs X" include the player's sets when X is Cammy; the oki counts are small (about 1 in 10 knockdowns has a timed oki press): compare mixes, not totals.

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
Spec: `columns` with date windows (`{"label": "Before <date>", "player": "@", "char": "@", "date_to": ...}`, `{"label": "Since <date>", ..., "date_from": ...}`) and `peers`; `date_from` for the sets table. A follow-up never re-counts the last report's sets: give its columns `exclude_sets` (the set keys already counted) or `ingested_before` / `played_before`, and set `"frozen": true` in the earlier report's spec once the follow-up is written.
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
