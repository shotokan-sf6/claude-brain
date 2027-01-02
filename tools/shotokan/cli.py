"""SHOTOKAN command line: one entry point for the pipeline (2026-12-10).

  py tools\\cli.py <command> ...        (or, from tools\\:  py -m shotokan <command> ...)

Capture intake
  inbox import <zip|folder>               captures (+ sidecars) from another PC -> replays\\ + captures table
  inbox pull [--dry | --status | --differs] [--share DIR]   finished captures from the other PC's shared folder (shotokan.json
                                          capture_shares) -> replays\\ + captures table, then Quick reviews of approved lists
                                          (T-244; every 10 minutes by Task Scheduler, tools\\batch\\pc2_import.ps1); never writes there
  inbox pull --off | --on | --reviews-off | --reviews-on    stop / start everything, or only the automatic reviews
  inbox pull --videos ID,ID ...           also fetch these videos (never by itself)
  review-lists approve IDS_FILE --note "who said yes, when, ticket" (--focus CFN,CFN | --focus-char CHAR)
                                          let inbox pull start the Quick reviews of this list by itself (coordinator, after shog's yes)
  review-lists status | hold LIST | release LIST | cancel LIST    release: a held list goes on; an approved one is
                                          reviewed without its missing games
  bundle export --out DIR [--since DATE] [--ids A,B] [--videos] [--folder DIR]   on the capture PC: zip captures + sidecars
                                          (--folder: where they are, when that isn't this command's replays folder; T-230)
  captures replace <zip|folder> [--apply]  replays recorded again: checked against the old capture, old files kept;
                                          dry run without --apply; prints the sets to analyze again (T-197).
                                          --apply is refused while a long job holds or waits for sf6.db.
                                          --without-sidecar takes captures that came without their .meta.json
  captures backfill                       captures-table rows for captures recorded before sidecars
  captures order ID [ID ...]              played order (Buckler time, else recording time)
  wanted add IDS_FILE [--priority N]      queue an IDs file for capture (the capture queue: replays still to record)
  wanted status                           what's waiting, by list (syncs first: recorded / failed / expired)
  wanted next N [--list NAME] [--out F]   the next N wanted IDs -> an IDs file for batch_record.py --file
  wanted sync | wanted drop LIST|ID ...   refresh statuses from replays\\ + batch_record.log | stop wanting a list or IDs

Buckler phase MR (T-190; shotokan\\phasemr.py, Buckler calls by tools\\batch\\buckler_phase_mr.py with the rankings pull's cookie and pacing)
  buckler phase-mr pull CFN ... [--phase N ...] [--dry] [--json RAW]   recent (end of phase) and highest MR per character for
                                          the current and previous phase (or --phase), 2 requests per player per phase, into
                                          player_phase_mr; written every 10 players in a short job, no lock while calling
  buckler phase-mr pull --queued [--limit N] | --notable | --from RAW   the queue (the ingest step phasemr queues every new
                                          set's players; review ingest / queue run start this in the background once a pull
                                          by hand has succeeded; SHOTOKAN_PHASE_MR_AUTO=0 turns it off) | queue every notable,
                                          then pull | store a saved --json file, no Buckler calls
  buckler phase-mr queue (CFN ... | --notable | --all) [--phase N ...] | show CFN | status   queue pairs | a player's rows |
                                          queue and table counts

One set (in this order; see docs\\ARCHITECTURE.md "Review a set")
  review folder DATE KIND OPPONENT        create reviews\\<YYYY-MM>\\<date>_<kind>_<opponent> and print it
  review manifest DIR FIRST_ID            blind manifest from the first game played only
  review predict DIR PREDICTION.json      write prediction.json + store it (refused once the games are ingested)
  review analyze DIR FOCUS FORMAT ID ...  analyzer -> DIR\\review (IDs in played order)
  review meta DIR --ids A,B --focus NAME --date D --format F --mr N [--ranked] [--times T1,T2] [--review Quick|Full]
              [--happened TEXT] [--lessons TEXT] [--source TEXT] [--note TEXT]
  review ingest DIR                       ingest DIR\\review + DIR\\meta.json (every derived step)
  review digest DIR                       quick read of the analyzer output for writing the review
  review full DIR SPEC.json [--dry]       hand-written Full review (story, turns, habits, arch, plan, fixes, training);
                                          --dry: print what it would write, read-only (players matched by player_id)

Batches
  queue plan OUT (--ids-file F | --ids A,B | --zip Z | --since DATE) [--focus CFN|NAME | --focus-char CHAR] [--before "YYYY-MM-DD HH:MM"]
  queue run SETS.json [FIRST [LAST]] [--workers N]   Quick-review each set in order (from a frozen copy of the code in the
                                          SETS.json folder's code\\, T-84; runs.jsonl there records its version); the
                                          personal baseline, combo sheets and archetypes are rebuilt once, at its end (T-245);
                                          N (3) processes analyze predicted sets ahead, sets are still predicted and
                                          stored in order by one process; --workers 0: one set at a time
  queue finish                            that rebuild by hand, when a killed run left it due (sf6.db.global-pending; the next
                                          queue run, review ingest or publish auto does it too)
  queue regroup RUN_DIR [--apply] | --scan [RUN_DIR ...] [--held-out FILE]
                                          (T-175) re-plan an ingested run with the per-pair rule: the dry run lists the
                                          sets whose grouping changes (RUN_DIR\\regroup.json); --scan: the runs given
                                          (patterns allowed; default every work\\queue-* run), --held-out FILE: every held group in one file; --apply (under the sf6.db
                                          lock) exports + deletes the old sets and writes RUN_DIR\\regroup\\sets.json for
                                          queue run (fresh blind predictions)

Database and outputs
  db delete-set SET_KEY                   remove a set from every table (backup first; its prediction kept, unlinked)
  db restore-backup FILE                  put a backup (.gz or plain) back as sf6.db (backs up the current one first)
  db prune-backups [--apply] [--list]     backup retention (T-150): all from today, the last 3 a day for 3 days, 1 a day for 14 days,
                                          the first of each month forever, then a 30 GB budget (oldest first, never the newest 3);
                                          dry run without --apply (--list: every file it would delete); the first --apply turns on
                                          the publish's automatic prune
  db check | db migrate | db backup LABEL | db sql "SELECT ..."
  db code-versions [VERSION] [--limit N]  sets per code version (sets.code_version, T-84: the approved code fingerprint or
                                          unapproved:<fingerprint> at ingest); VERSION (a fingerprint prefix, 'unapproved' or
                                          'none') lists that version's sets, newest first (read-only)
  db lock [status | acquire LABEL [--hours H] [--short] [--wait] [--timeout MIN] | release [LABEL] [--force]]
                                          the sf6.db writer lock (one writer at a time): every writer takes it for its process;
                                          acquire = a session claim (writers in it set SHOTOKAN_SESSION=LABEL). T-150: --short = a
                                          short job (prediction store, one ingest, a re-store), capped at 10 min, no full backup;
                                          --wait joins the wait list and blocks until handed over (a batch yields every 25 sets /
                                          10 min; default timeout 30 min); status shows the holder and the wait list
  db export-review [OUT]                  hand-written data -> history\\review-export (ingest does this per set)
  db restore-review SRC [--replace]       load an export back into sf6.db (missing rows only by default)
  report build SPEC.json [--force]        modular report -> reports\\<out>.html (template + data sections + your text);
                                          a frozen spec ("frozen": true, T-145) only with --force
  report rebuild [NAME...]                rebuild reports from reports\\specs\\*.json (after a data fix; all, or names containing NAME);
                                          skips and lists frozen specs
  report sections                         list the data sections and formats (templates) a spec can use
  findings recount [--out FILE] [--min-sets 5]  winners vs losers, spectra, higher MR, notables vs others, per notable (publish stage 1b)
  findings recount --by-patch [--out FILE]  (T-161) winner vs loser per patch era (sets.patch; a set spanning two patches split by
                                          games.patch), then the measures whose winner-higher share moved 8+ points between eras
                                          (100+ sets on both sides); with three or more eras each is compared with the one before it
                                          (go-live order)
  focus [--player CFN|NAME] [--char C|all] [--last N] [--since DATE] [--set SET_KEY] [--json] [--peers [KEY,...]]
                                          focus tracker: the coaching fixes in feedback\\focus.json per set, the earlier sets and the
                                          target; --set: one set against its previous 5 sets and the baseline (for the review step);
                                          --peers: each item pooled over the character's notable / 1,900+ peers (provisional targets);
                                          --json: any of the three as data (num, den, value and text of every cell)
  focus 2hp-flow SET_KEY | --player CFN|NAME [--since DATE] | --all  [--json] [--no-table]
                                          Cammy oki 2HP flow + EV model (T-115, read-only; shotokan/okiflow.py): each blocked oki 2HP's
                                          setup, advantage, choice, defender response, result, EV, the model's mix and pick, followed
                                          the flow; then mix vs model, option EV by advantage, misses (default: the last session)
  report evidence CFN CHAR [--from D --to D --ranked --vs C ...]  coaching evidence (neutral distances, oki, hardest matchups, matchups vs higher MR) as text
  recount bands [args...]                 MR-band gaps (mr_band_gaps.py)
  recount drc [--write] [--exclude-player CFN|NAME ...] [--min N] [--players [MIN]] [--bands [CHAR|all]] [--out FILE]
                                          2MK~Drive Rush break-even per character + the win split (shotokan/drc.py); --write backs
                                          up and rewrites tools\\drc_breakeven.json (read by the analyzer on every review);
                                          --players: the per-player cancel split; --bands: combo rate by MR band / notables from
                                          the stored drc_* counters against each character's break-even (all = pooled); read-only
  drc backfill [--set KEY]                the per-set 2MK Drive Rush counters (set_stats / game_stats drc_*, ingest step `drc`)
                                          from the stored events / hits / press_outcomes, no captures (backs up first)
  reversal backfill [--set KEY] [--workers N]   wake_ups + reversal economy / burnout exposure counters from the captures (backs up first)
  reversal backfill --low-drive [--workers N]   only the stored wake-ups that can be an OD paid with under 2 Drive bars (T-286; about 1 min)
  reversal backfill --missed [--workers N]      only the stored wake-ups whose special or super wasn't counted as a reversal (T-289; about 1 min)
  reversal calibrate [--dry]              bar / burnout / insurance / oki values from sf6.db -> tools\\reversal_calibration.json (backed up first)
  reversal rescore                        recompute wake-up scores and rev_* counters with the current calibration (DB only)
  reversal show SET_KEY [--player NAME]   one set's scored wake-ups from the attacker's side (examples for a review)
  wakeup backfill [--set KEY] [--workers N]  wake-up options + EV (wake_ups def_* / ev_*, set_stats wev_*), backdash and air-option rows in
                                          timings / after_block and their counters, from the captures without a re-analysis (backs up first)
  wakeup show SET_KEY [--player NAME]     one set's wake-ups from the defender's side: option, the attacker's choice, the 3 s net
  wakeup table [--player CFN|NAME] [--char C] [--min N]  defender option x attacker oki choice -> net per wake-up (all sets, or one player)
  drill wakeup --player CFN [--vs CHAR] [--trigger down|guard|damage] [--count N] [--out DIR] [--title T] [--dry]
                                          (T-178) one player's wake-up options against one character (default: shotokan.json
                                          main_character) as a drill for the SF6 Drill Share mod: the trigger's 10 reversal
                                          entries split by how often each option was chosen (largest remainder, each at least 1;
                                          under 5% dropped, 15+ wake-ups), each a native special (known skill index) or a
                                          recording slot built from the move's Classic input; dummy guard None; a short
                                          description, the long notes printed and in <drill>.txt; written to the mod's drills
                                          folder (paths.DRILLS or --out) + its manifest.json; read-only on sf6.db; drill files
                                          stay local (shotokan/drill.py)
  drill neutral (--player CFN [--vs CHAR] | --char CHAR) [--button B] [--button2 B] [--dr-button B] [--normal B] [--extras LIST] [--on LIST] [--out DIR] [--title T] [--dry]
                                          (T-189, layout v2) a neutral / whiff-punish drill: plain looping recording playback,
                                          8 named slots: 1-4 always on (walk forward / back, each ended by a crouch block, and
                                          crouch block 16f, weight 3;
                                          the whiffed button weight 2: --button, else the most whiffed against --vs or the
                                          character's); 5-8 the --extras in order (button2 weight 2; jump, dr, normal, skip, di
                                          weight 1; --dr-button: the button after the Drive Rush, --normal: the ground normal of
                                          `normal`, for a slow overhead such as Kimberly 4HK; T-278;
                                          default button2,jump,dr,skip, di for skip when no skip is listed), recorded but off
                                          unless --on names them; every attack is recorded as move, attack, move and the
                                          walks are balanced so the dummy keeps its distance; the
                                          description names the button, how to answer the extras on (anti-air, block
                                          crouching / standing) and the
                                          distance to hold in squares, centre to centre (from the box libraries / measured
                                          reach) with the punish button, played in a running loop; read-only on sf6.db
  burnout backfill [--set KEY] [--workers N]  burnout_events + bo_* counters from the captures without a re-analysis (backs up first)
  burnout show SET_KEY [--player NAME]    one set's burnouts: cause, both players' state, recovery, damage / chip / stuns, round result
  burnout table [--player CFN|NAME] [--char C] [--control] [--workers N]  round loss after a burnout by health lead (+ causes);
                                          --control adds the not-burnt-out health leaders from every capture (reads captures)
  rekka backfill [--set KEY] [--workers N]  rekka_chains + rk_* / rkd_* (rekka) and rkl_* / rkld_* (rekka-like) counters for the sets with a rekka character (Jamie, Yasmine) from the
                                          captures without a re-analysis (backs up first; T-110, T-125)
  rekka show SET_KEY [--player NAME|CFN]   one set's rekka chains: strength, branch, per stage result / advantage / the defender's choice and what came of it
  rekka table [--char C] [--player CFN|NAME] [--kind rekka|rekka-like]  stop shares per stage, then per blocked stage continued / stopped x the defender's choice with outcomes, pooled per kind (rekka / rekka-like apart)
  frames backfill [--set KEY] [--workers N]  move_obs (T-114: per set, player and move id, what the captures showed of each move)
                                          from the captures, no re-analysis (backs up first)
  frames build [--patch P,...] [--fat FAT_JSON] [--no-files]  roll move_obs up per patch, character and move id: table move_frames,
                                          tools\\frame_data\\move_frames.json (ours, ships) and the move id map frame_data\\action_ids.json
                                          (the analyzer's special strengths, T-117); the wiki / FAT check report to history\\frames-check.txt
                                          and its publish gate (P4: a checked field exports at 85%+ agreement); backs up first
                                          and the state formula's check to history\\frames-formula.txt (T-128); T-132: inputs in one
                                          notation (236[HK] held, 236P > 2K follow-up, 4MP~4HK target combo), missing ones filled from
                                          the cache's move names, the frame data tab's order, normals named for the hover
  frames relabel [--dry]                  the labels the analyzer writes and the no-hitbox rule on the move_frames.json already built
                                          (T-192): no new values, the id map as it is, sf6.db only read; seconds
  frames check [--fat FAT_JSON]           the check report alone, from the current move_frames.json (internal, never published)
  frames formula [--fat FAT_JSON]         the state formula's internal check from move_obs, read-only (T-128): moves whose measured
                                          counter-hit / punish-counter / Drive Rush value breaks the formula or whose counter hit
                                          has another hit effect, the damage bonus (counter hit / punish counter x 1.2,
                                          the multipliers seen and the moves off it, T-130) and the spacing specials with their
                                          fits -> history\\frames-formula.txt
  frames show CHAR [--patch P]            a character's measured moves as text (input, label, id, startup, active, recovery X(Y), total X(Y),
                                          block / hit normal value with the varies marks, damage)
  frames modern-sets                      set keys with a Modern-control side (re-analyze them after landing T-117), read-only
  frames patchmap NOTES.json --patch P [--out FILE]  draft frame_data\\patch_moves_<P>.json from a saved Buckler battle_change JSON:
                                          each patch-notes move matched to move ids by input, uncertain matches marked for a hand check
  frames verify-labels [--limit N] [--seed S]  T-117 check on a sample of captures: special strengths with the id map vs the
                                          input rule, Classic and Modern sides apart (read-only)
  driveimpact backfill [--set KEY] [--workers N] [--limit N]  drive_impact_events + dix_* / dinf_* / dic_* counters from the captures
                                          without a re-analysis (T-162; backs up first; --limit: the first N sets, for a timing run on a copy)
  driveimpact show SET_KEY                one set's Drive Impacts: context, read or likely reaction, outcome, net damage, flags
  driveimpact table [--player CFN|NAME] [--char C]  Drive Impacts by context and outcome: share, landed %, net per Drive Impact
  timeline backfill [--set KEY] [--workers N]  round_states (the game-state timeline: events + a 1 s tick over the whole round (T-12), both
                                          players' state) from the captures without a re-analysis (backs up first)
  timeline show SET_KEY [--game G] [--round R] [--trigger T]  one set's timeline rows (@timer, health %, Drive, super, wall in squares)
  timeline size                           round_states rows, rows per round and per trigger, MB on disk
  winchance fit [--since DATE] [--dry]    refit the round win-chance model on round_states (T-12; shotokan/winchance.py, read-only on
                                          sf6.db): mirrored rows, each round weighted once, 5-fold CV grouped by set; prints log loss,
                                          Brier and calibration (ECE) against the health-only baseline and appends a new version to
                                          tools\\winchance_weights.json (--dry: print only)
  winchance show SET_KEY [--game N] [--step S] [--version V]  per round the win-chance line at about S s (default 5; timer, each
                                          player's P) and each game's 3 biggest swings (combo, burnout, super, wake-up); state only
  winchance corner [--char C] [--version V]  the corner's worth in health (T-155): the cornered coefficient over the health slope
                                          at @50, even state; % of max health and damage for C (10,000 unless MAX_HEALTH lists C)
  carry check --char C [--player NAME|CFN] [--set KEY] [--gap 300] [--any-budget] [--examples N]  T-155 / T-157 read-only check:
                                          combos that took the damage route when a route from the same starter that reaches
                                          the corner from that spot (carry against the wall behind the victim at the end, side
                                          switches included) or escapes it by a side switch was worth 300+ more with the corner
                                          value added, for no more Drive / super (--any-budget: any the attacker had); counts,
                                          by kind and player, examples (G/R/@); --set: one set's combos (routes stay pooled)
  carry routes --char C [--starter S]     the route comparison with carry value (median damage + corner value when the route
                                          reaches the corner from 3 / 5 / 7 squares out); carry '+' = a lower bound, swap = side switches
  carry backfill [--set KEY]              set_stats / game_stats carry_flags / carry_rounds for every set (or KEY prefix) against
                                          the current route pool (T-157; the ingest step `carry` does one set; backs up first)
  safejump backfill [--set KEY] [--workers N]  knockdowns + sj_* / sjd_* counters from the captures, no re-analysis; all sets also
                                          remeasure tools\\safejump_calibration.json (air-attack windows, oki-jump reach, walk speed) (backs up first)
  safejump rescore [--set KEY]            reclassify stored knockdowns with the current calibration and rewrite the counters (DB only; backs up first)
  safejump show SET_KEY [--player NAME]   one set's knockdowns: advantage vs the safe-jump number against the defender's fastest usable reversal, oki choice, jump frames, contact, defender's answer
  safejump reversals [--char C]           the fastest-reversal table per character (frame data; free / stock / OD / SA1-3, armored ones, no free reversal) (T-164)
  safejump table [--player CFN|NAME] [--char C] [--vs C] [--notable | --others]  oki choices, safe jumps when available, outcome mix, empty-jump baits
  install backfill [--set KEY] [--workers N]  install_activations, the install flag (pressure_strings, oki_strings, pokes, press_outcomes) and
                                          inst_* counters from the captures of the six install characters, no re-analysis (backs up first)
  install show SET_KEY [--player NAME]    one set's install activations: context, the super's result, time installed, damage, pressure
  install table [--char C] [--notable | --others]  activations by context, and pressure / pokes / presses in vs out of the install
  install relabel                         name the generic install supers in the stored rows (Blanka SA2, C.Viper SA1, Jamie SA2; migration 0011 runs it)
  invuln build FAT_JSON [--dry] | show CHAR  move invincibility into frame_data\\<char>.json (invuln, invuln_moves) from the wiki notes,
                                          and every normal's name (move_names, T-132: the frame data tab's hover; internal)
  guard build FAT_JSON [--dry] | show CHAR  guard type per move (low / mid / overhead / throw / none) into frame_data\\<char>.json
                                          `guard` from FAT atkLvl (internal, never shipped; T-173)
  guard backfill [--set KEY] [--dry]      hits.starter_guard and the gd_* counters for every set (or KEY prefix) from the database,
                                          then the coverage (backs up first; --dry runs on a copy and writes nothing)
  guard coverage                          matched / unmatched combo starters, top unmatched labels per character (read-only)
  framedata capcom-build RAW_DIR [--dry] [--patch P]  Capcom's official frame data (a Chrome scrape, T-186) into
                                          frame_data\\capcom\\<char>.json (internal, never shipped); re-run per patch
  framedata capcom-match                  Capcom moves matched to our measured moves (move_frames.json), per character
  framedata capcom-diff [--top N]         moves where Capcom and our measured startup / block advantage differ
                                          (also history\\capcom-diff.txt; internal)
  framedata capcom-guard                  guard type: Capcom vs FAT disagreements and how many hits.starter_guard rows
                                          Capcom first would change (read-only; the change lands with guard backfill)
  framedata lookup CHAR MOVE FIELD        one value in the lookup order measured > Capcom > wiki, with its source
  tickthrow backfill [--set KEY]          tick-throw economy and throw share of turns counters (set_stats tt_*, ts_*) from the database (backs up first; after turns_backfill.py)
  tickthrow show SET_KEY [--player NAME]  one set's tick throws, frame traps / delayed buttons and their exchange values (for a review)
  punish backfill [--set KEY] [--workers N]  punish windows from the captures (measured advantage, reach, frame-exact punish link), startup calibration, then rescore (backs up first)
  punish rescore [--set KEY | --sets KEY,...] punish starter verdicts and set_stats pst_*, and the window counters punish_windows_* / punishes_landed_* recounted
                                          from the stored punish_windows rows, from the database (after a combo library or frame data change; backs up first; T-104)
  punish audit                            library routes landed past their starter's reach (suspect max_dist) and starters with no startup -> history\\punish-reach-audit.txt
  punish show SET_KEY [--player NAME]     one set's punishes: whose move, the advantage, the starter used vs the best available, the damage gap
  spots backfill [--set KEY]              coaching-spot counters (set_stats glp_* gapped light pairs, kr_* keypoint reversal cover, mlt_* minus-light throws taken) from the database (backs up first; after reversal backfill / turns_backfill.py)
  spots show SET_KEY [--player NAME]      one set's gapped light pairs, keypoint wake-ups and minus-light throws (for a review)
  extras (--sets KEY ... | --all | --old-super-labels) [--force] [--limit N]  press_outcomes / fireball_rushes from the captures
                                          (capture_extras.py; backs up first). A relabel needs no --force (T-140); --force redoes games done at the current version;
                                          --old-super-labels picks the games still carrying pre-T-78 super labels (implies --force)
  turns backfill [--read | --set KEY] [--workers N] [--again]  recount the oki / pressure string, poke, after-block and whiff-window rows, their
                                          counters and the ingest steps that read them (move_obs and the 2MK count too), from the captures (T-263, T-264,
                                          shotokan/turnsfill.py); `frames build` afterwards.
                                          Resumable: --read fills work\\turns-backfill\\cache.db with no lock; without it, the write (needs the lock)
  hits backfill [--read] [--set KEY | --sets A,B|@FILE] [--workers N] [--again]  recount the numbers of the stored combos that depend on when both players were free
                                          again (knockdown advantage; Drive, super and Drive damage of a combo) and what reads them (knockdowns and safe
                                          jumps, knockdown advantage per move, punish starters, 2MK Drive Rush cancels), from the captures: routes, labels
                                          and hit_id stay (T-266, shotokan/hitsfill.py). Resumable: --read fills work\\hits-backfill\\cache.db with no lock;
                                          without it, the write (needs the lock); `frames build` afterwards
  confirm backfill [--read] [--set KEY | --sets A,B|@FILE] [--workers N]  hit confirms (T-313, shotokan/confirm.py): confirm_obs and confirm_chances from the
                                          captures. --read fills work\\confirm-backfill\\cache.db with no lock (resumable); without it, the write (needs the lock)
  confirm build                           the hit confirm windows from confirm_obs and move_frames.json: table confirm_windows and frame_data\\confirm_windows.json
                                          (after `frames build`), then `confirm rescore`
  confirm rescore                         the hc_* counters again from the stored chances (backs up first; no captures)
  confirm windows [--char C]              the windows as text (reads only)
  confirm moves [--char C]                what counts as committing per character, with its advantage on block (reads only)
  confirm show [--player CFN|NAME] [--char C]  a player's three numbers, by button, beside everyone's (reads only)
  activity backfill [--set KEY]           Active on wake-up / Active under pressure counters (T-250; set_stats / game_stats act_*) from the
                                          database (backs up first; again after a reversal / wakeup / extras backfill)
  activity show [--player CFN|NAME] [--char C]  both rates by kind of choice beside everyone's (internal, reads only)
  routes backfill [--read | --set KEY] [--workers N] [--again]  put a move used twice in a row back into the stored combo routes, and redo the
                                          lethal step of the sets that changed, from the captures (T-267, shotokan/routesfill.py).
                                          --read fills work\\routes-backfill\\cache.db with no lock (from the reading of `hits backfill` when that is current);
                                          without it, the write (needs the lock);
                                          then `carry backfill`, the combo sheets and the route libraries
  uncancelled backfill [--set KEY]        set_stats / game_stats neutral_2mk, uncancelled_2mk (Uncancelled 2MK) from the behaviour
                                          counts, recounting stale ones from the captures first (backs up first)
  sweeps mark [--dry] | backfill [--set KEY] | table  sweeps: write the sweep marks into frame_data\\<char>.json (and list the
                                          approved ones that don't knock down), the wp_* counters from the database (backs up first),
                                          the sweep share of whiff punishes by MR band
  whiffs learn [--dry]                    T-137: the learned hurtbox fronts of whiffed moves without a box library (per character
                                          and move, from the punished whiffs in sf6.db) -> tools\\frame_data\\whiff_front.json (reads sf6.db only)
  whiffs backfill [--set KEY | --char A,B [--without C,D]] [--workers N]  whiff_windows and the whiff counters (whiff_chances, whiff_punishes, ...) from the
                                          captures, jump_ins untouched, no re-analysis (backs up first; after whiffs learn). --char: the
                                          sets with one of these characters, --without: but none of those (after new box files, T-306);
                                          whole sets are written 25 at a time, a waiting short job gets in between
  slides mark [--dry] | backfill [--set KEY] | table  slides (T-37): write the slide marks into frame_data\\<char>.json, the
                                          sl_* counters (and the sweeps step's wp_slide) from the database (backs up first), slides by character
  jumps retype [--set KEY] | table        jump types (T-56): jump_ins.jump_type 'arc special' from the stored labels
  jumps backfill [--read] [--set KEY | --sets A,B|@FILE] [--workers N] [--again]   what the defender did about each stored jump, from
                                          the captures (T-321); --read fills the cache without the lock, goes on where it stopped
  jumps answers [--player CFN|NAME] [--char C] [--since DATE] [--ranked]   the answers by MR band, 'not ready' by situation and by frames left, DP input time (T-326; reads only)
  jumps fireballs [--player CFN|NAME] [--char C] [--since DATE] [--ranked]   jumps at a player's own fireball by the time left, one fireball and a trap apart (T-329; reads only)
                                          (shared_core_antiair.ARC_SPECIALS) and the jump-in counters recounted, no re-analysis (backs up
                                          first); arc specials by character and the anti-air rate with / without them by MR band
  counterflags backfill [--set KEY] [--workers N] [--no-backup]  the per-game counter-flags fact (set_stats / game_stats cf_games,
                                          cf_rounds, cf_counter_hits, cf_punish_counters) from the captures and hits, then the sweeps
                                          and lethal steps of those sets (backs up first; T-61)
  patches [list]                          SF6 patches (T-65): version, title, go-live (UTC; approx = the default hour), games and sets per patch
  patches set VERSION --live ISO [--note T]  correct a go-live by hand (e.g. 2026-12-16T19:52-07:00) and retag every game (backs up first)
  patches add VERSION [--title T] [--live ISO] | import PAGE.html   a new patch by hand, or the new versions of a saved Buckler
                                          battle_change page (approximate go-lives until set); both retag (backs up first)
  patches backfill                        seed the table if needed and retag every game (games.patch / patch_source, sets.patch; backs up first)
  patches check [--ids A,B] [--hours N] [--json]  recorder sanity check, read-only: Buckler time vs recording time across a go-live
                                          (a replay plays only on its own patch), clocks, untagged / date-only / mixed sets, Buckler
                                          battle_version per patch, wanted replays from before the newest go-live
  counterflags table                      counter-hit / punish-counter shares of hits with and without the counter flags, by group
  counterflags lights                     lights turned into a combo by kind and group (T-53: the counter-hit light rule in lethal_check)
  counterflags lights-backfill [--set KEY]  the per-player light-confirm counters (set_stats / game_stats lcf_*: counter-hit,
                                          punish-counter and clean ground lights converted when the library had a combo, counter-hit-only
                                          routes taken; T-66) from the database, without the rest of the lethal check (backs up first)
  superjump backfill [--workers N] [--steps a,b]  C. Viper's super jumps and the bare DRIVE_RUSH (Chun-Li, C. Viper): analyzer pass on
                                          their games only (resources Drive, usage Drive Rush, SJC route steps), then their sets'
                                          derived tables in rebuild order, jump_ins and reversal rescore (backs up first)
  superjump show SET_KEY [--player NAME]  one set's super jumps, SJC routes and Drive by category
  superjump table                         C. Viper's jumps, anti-airs and Drive per round (as and against her; for sf6-character-notes)
  reanalyze --live [--limit N] [--sets KEY,... | --char NAME,...] [--workers N] [--resume] [--skip-post] [--max-errors N] [--strict] [--out DIR]
                                          full re-analysis of every stored set (shotokan/reanalyze.py, T-51): the analyzer in N
                                          processes, the normal ingest serially (one writer) keeping the review layer as stored,
                                          then --post; one session lock (waits, never forces), one backup, progress in
                                          work\\reanalyze-<date> (--resume continues; a STOP file there stops it); summary.json;
                                          --strict: exits 5 after the last set when any set failed;
                                          --live is required on the real sf6.db (to test, SHOTOKAN_DB=<a copy>); runs from a
                                          frozen copy of the code in OUT\\code (T-84; --dry runs unfrozen)
  reanalyze --post --live [--out DIR] [--steps a,b]  only the whole-database steps after it: combos, spectra_calibrate, archetypes, recount
                                          bands, findings recount, report rebuild, recount drc --write (backs up first)
  reanalyze --dry [--limit N] [--sets K] [--workers N]  analyze into a temp folder and diff key counts per set; writes nothing
  reads regen [--sets KEY,...] [--dry]    re-write the generated Quick reads and habits of every stored set whose rows were all
                                          generated (shotokan/readsregen.py, T-154): quick_review_reads per set, source label kept,
                                          hand-written reads / habits, Full / Tournament sets and review_docs untouched; a long
                                          job (session lock, waits, never forces; one backup; yields to short jobs every 25 sets);
                                          prints rows changed / added / removed per habit; --dry runs on a temp copy of sf6.db
  roundstart backfill [--set KEY]         round-start counters (set_stats rs_*: first hit, opening exchange, carry, opener repeats; backs up first)
  roundstart show SET_KEY [--player NAME] one set's round starts round by round (first hit, opener, exchange, cornered, repeats)
  ticket add --title T --kind K [--body TEXT|--body-file F] [--options-json JSON|@FILE] [--owner O] [--source S] [--key K]
              [--tags a,b] [--priority high|normal|low]   a ticket in history\\tickets.db (T-<n>; same --key = no duplicate)
  ticket list [--status S,S|all] [--kind K] [--owner O] [--tag T] [--q TEXT] [--json] | show N [--json]
  ticket approve N [--option KEY] [--note T] | reject N | defer N | start N | done N | reopen N [--note T] | note N TEXT
  ticket decided [--since 24h|7d|ISO] [--json]   tickets decided since then (no --since: approved, not started yet)
  ticket import todo [--dry]              TODO-sean.md unchecked items + concept-ideas.md open statuses -> tickets
  ticket backup [LABEL] | where | help    the ticket tracker (shotokan/tickets; app Docker\\shotokan-tickets on 127.0.0.1:8200):
                                          while the app serves tickets.db every command goes through its API (one writer);
                                          --by NAME sets who for the event log, --db PATH another file
  skills check | export [--dry]           shared skills vs the tools / claude-brain repo copies (anonymized)
  agents check | export [--dry]           SHOTOKAN agents (.claude\\agents) vs the claude-brain plugin's agents/ (anonymized)
  code changed | sync [FILES] | check    tool code vs the repo copies: list, write anonymized copies, scan for private strings
  code land T-NN [--dry] [--stage DIR] [--note T]   coordinator only (T-80): copy work\\<ticket>\\stage\\ into tools\\;
                                          refuses when a live file changed since staging (vs orig\\), a staged .py doesn't
                                          compile, the tests fail (T-89: tools\\tests on tools\\ + the stage) or tools\\ has
                                          other unapproved changes; then records the approval (history\\code-approved.json)
                                          and runs code sync
  test [-k EXPR] [-v] [-x] [--local] [--stage DIR] [--root DIR]   the test suite (T-89, pytest; shotokan/testing.py): tools\\tests
                                          (synthetic fixtures, temp data paths); --local adds work\\tests-local (real captures,
                                          skips missing ones); --stage DIR tests tools\\ with a stage laid over it (as code land)
  code try T-NN [--stage DIR] [--test] [-k EXPR]   (T-138 A1) build / refresh work\\<ticket>\\try\\tools as land would
                                          leave tools\\ (merged with live changes, migrations numbered), hardlinked to one
                                          shared base (work\\_try-base); --test runs the suite in it; code land deletes it
  code clean [--days N] [--dry]           (T-138 A1) remove code-try trees of landed stages last used N (3) days ago or
                                          more; never an open / drifted stage's, never a hand-built one (listed)
  code stages [--archive] [--days N]      (T-138 A8) every work\\<folder>\\stage: landed / open / drifted (mergeable or
                                          conflict); --archive zips stages landed over N (7) days ago into stage-archive.zip
  code finish T-NN [--dry] [--from N]     (T-138 A5) run work\\<ticket>\\after.json: the lock steps in one sf6.db window
                                          (session finish-tNNN, waits in the wait list, one backup), log in finish.log;
                                          a second run resumes at the step that failed; no publish until every step ran
                                          (publish hold, T-223); the steps' WARNING lines are listed again at the end
  code ship [--title T] [--commit] [--trailer-file F] | ship --set-trailer-file F   (T-138 A6) landed tickets'
                                          changelog.md -> the tools / claude-brain / web CHANGELOGs, plugin version bump,
                                          leak scan, code copies / skills / agents checks, one commit per repo (dry run
                                          without --commit); never pushes
  code approve [--note T] [--ticket T-NN] | status   record tools\\' code fingerprint as approved by hand (coordinator
                                          one-line fixes) | say whether tools\\ matches it (exit 1 when not). Unapproved code:
                                          publish auto defers, pending migrations are refused, a manual publish needs --force
  docs                                    regenerate docs\\metrics.md and docs\\data-model.md from the registry
  manual check | build [--note T] [--milestone T] [--dry] | status | tag DATE TEXT | restore SNAPSHOT.db
                                          the site's /manual: docs collected, anonymized, leak-checked and versioned (at most
                                          one version a day, content-addressed) in manual\\ (shotokan/manual.py)
  publish [args...]                       the web repo's publish.py (dry run unless --upload / --target given); first runs
                                          wanted sync and manual build (a leak stops it); adds the manual store to the snapshot;
                                          prunes publish\\out (below); an upload records the build's fingerprint for publish auto;
                                          on unapproved code (code status) or under a publish hold it warns and needs --force
  publish auto [--check] [--force] [--combos]   hourly data-only publish (shotokan/publishing.py; Task Scheduler runs
                                          tools\\batch\\publish_auto.ps1): only when the inputs changed since the last upload; defers
                                          while sf6.db was written in the last 10 min or the code is not approved (--force
                                          doesn't skip that); first does the rebuild a stopped queue run left due; build, validate, upload, health check, prune;
                                          one line per run in tools\\batch\\publish_auto.log. --check: say what changed, do nothing
  publish hold [--clear [LABEL]]          show the publish hold, or take it away by hand (T-223, shotokan/publishhold.py):
                                          `code finish` sets it before its first lock step and clears it when all steps ran;
                                          publish auto skips while it is there
  publish prune [--dry]                   local builds in publish\\out: keep the newest 3 + the newest of each of the last 7 days
"""
import argparse, json, os, subprocess, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)


def _ids(v):
    """The keys in 'A,B' or in a file, one a line: '@work\\t310\\sets.txt' (T-310: a command line holds about 1,200 set keys)."""
    if (v or '').startswith('@'):
        with open(v[1:], encoding='utf-8') as fh: v = ','.join(fh.read().split())
    return [x.strip().upper() for x in (v or '').replace(' ', ',').split(',') if x.strip()]


PUBLISH_USAGE = """usage: py tools\\cli.py publish [options]            build and check a snapshot, upload nothing (dry run)
       py tools\\cli.py publish --upload PATH --target HOST:DIR   upload a snapshot that was already built
       py tools\\cli.py publish --target HOST:DIR    build, check and upload in one go
         --force          go on although the code in tools\\ isn't landed or approved, or a publish hold is set
         other options go to the web repo's publish\\publish.py (--source, --config, --no-compress)
       py tools\\cli.py publish auto [--check] [--force] [--combos]   the hourly run: publishes only when the data changed
         --check          say what changed, do nothing
         --force          publish although nothing changed
         --combos         rebuild the combo sheets first
       py tools\\cli.py publish hold [--clear [LABEL]]   show why publishing is on hold, or take the hold away
       py tools\\cli.py publish prune [--dry]        delete old local builds (newest 3 and one a day for 7 days stay)
         --dry            list them, delete nothing"""


def main(argv=None):
    from shotokan.store import lock as DBL
    from shotokan.codegate import CodeNotApproved
    try:
        return _main(argv)
    except DBL.Locked as e:   # another writer holds sf6.db (store/lock.py): say who, no traceback
        sys.exit(f'refused: {e}')
    except CodeNotApproved as e:   # T-83: pending migrations on unapproved code (the message says what to do)
        sys.exit(str(e))


def _main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if (sys.stdout.encoding or '').lower().replace('-', '') != 'utf8':
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')   # player names in any script (e.g. full-width @), Windows console / pipes
    if not argv or argv[0] in ('-h', '--help', 'help'):
        print(__doc__); return
    cmd, sub, rest = argv[0], (argv[1] if len(argv) > 1 else None), argv[2:]
    if cmd == 'test':   # T-89 (2026-12-17): the test suite (shotokan/testing.py; tools\tests, --local work\tests-local)
        from shotokan import testing
        sys.exit(testing.main(argv[1:]))
    if cmd == 'ticket':   # 2026-12-16: the ticket tracker (shotokan/tickets; its own tickets.db, never sf6.db)
        from shotokan.tickets import cli as TK
        sys.exit(TK.main(argv[1:]))
    if cmd == 'buckler':   # T-190 (2026-12-23): recent and highest MR per phase and character from Buckler (shotokan/phasemr.py)
        if sub != 'phase-mr':
            sys.exit('buckler phase-mr pull | queue | show | status (py tools\\cli.py help)')
        from shotokan import phasemr
        sys.exit(phasemr.main(rest))
    import paths
    from shotokan import store

    if cmd == 'db':
        if sub == 'check':
            con = store.connect(readonly=True); d = store.check(con); print(json.dumps(d, indent=1) if d else 'in step')
        elif sub == 'migrate':
            con = store.connect(); print(f'user_version {con.execute("PRAGMA user_version").fetchone()[0]}'); print(store.check(con) or 'in step')
        elif sub == 'delete-set':
            con = store.connect(); print(json.dumps(store.delete_set(con, rest[0], store.default_db()))); con.close()
        elif sub == 'restore-backup':
            print('safety backup:', store.restore_backup(store.default_db(), rest[0]), '; restored', rest[0])
        elif sub == 'prune-backups':   # T-150 Q5: the retention rule + 30 GB budget; dry run unless --apply
            import glob as _glob   # main() imports glob locally elsewhere: a module-level name would be shadowed
            db = store.default_db(); ap_ = '--apply' in rest
            size = {f: os.path.getsize(f) for f in store.finished_backups(db) + _glob.glob(db + '.bak-*') if os.path.exists(f)}
            keep, drop = store.prune_backups(db, apply=False)
            if '--list' in rest or not ap_:
                for f in drop: print(f'  delete  {os.path.basename(f)}  {size.get(f, 0) / 1e9:.2f} GB')
            if ap_:
                keep, drop = store.prune_backups(db, apply=True)
            print(f"keep {len(keep)} backups ({sum(size.get(f, 0) for f in keep) / 1e9:.1f} GB); {'deleted' if ap_ else 'would delete'} {len(drop)} "
                  f"({sum(size.get(f, 0) for f in drop) / 1e9:.1f} GB)" + ('' if ap_ else '; --apply to delete')
                  + ('' if store.prune_applied(db) else '; the publish prunes automatically only after the first --apply'))
        elif sub == 'backup':
            print(store.backup(store.default_db(), rest[0] if rest else 'manual'))
        elif sub == 'export-review':
            from shotokan.store import export as E
            out, n = E.export_review(store.default_db(), rest[0] if rest else None); print(f'{n} sets -> {out}')
        elif sub == 'restore-review':
            from shotokan.store import export as E
            db = store.default_db(); print('backup', store.backup(db, 'restore-review'))
            print(E.restore_review(db, rest[0], replace='--replace' in rest))
        elif sub == 'lock':   # 2026-12-15: the writer lock (store/lock.py): one sf6.db writer at a time
            from shotokan.store import lock as DBL
            ap = argparse.ArgumentParser(prog='cli.py db lock'); ap.add_argument('action', nargs='?', default='status', choices=['status', 'acquire', 'release'])
            ap.add_argument('label', nargs='?'); ap.add_argument('--hours', type=float, default=DBL.SESSION_HOURS); ap.add_argument('--force', action='store_true')
            ap.add_argument('--short', action='store_true'); ap.add_argument('--wait', action='store_true')   # T-150
            ap.add_argument('--timeout', type=float, default=30, help='minutes to wait with --wait (default 30)')
            a = ap.parse_args(rest)
            try:
                if a.action == 'status':
                    print(DBL.describe(DBL.status()))
                elif a.action == 'acquire':
                    if not a.label: sys.exit('db lock acquire LABEL [--hours H] [--short] [--wait] [--timeout MIN]')
                    info = DBL.acquire(a.label, kind='session', hours=a.hours, session=a.label, short=a.short, wait=a.wait,
                                       timeout=a.timeout * 60 if a.wait else None, say=lambda m: print(m, flush=True))
                    print(DBL.describe(dict(info, live=True)))
                    print(f'writers in this session: set {DBL.SESSION_ENV}={a.label} (PowerShell: $env:{DBL.SESSION_ENV}="{a.label}"; '
                          f'bash: export {DBL.SESSION_ENV}={a.label}); release with: py tools\\cli.py db lock release {a.label}')
                else:
                    info = DBL.release(force=a.force, session=a.label or (None if a.force else os.environ.get(DBL.SESSION_ENV)))
                    print('released: ' + DBL.describe(info) if info else 'no lock to release')
            except DBL.Locked as e:
                sys.exit(str(e))
        elif sub == 'code-versions':   # T-84 (2026-12-17): which code ingested which sets
            from shotokan import codegate as CG
            ap = argparse.ArgumentParser(prog='cli.py db code-versions'); ap.add_argument('version', nargs='?'); ap.add_argument('--limit', type=int, default=50)
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(CG.versions_text(con, a.version, a.limit)); con.close()
        elif sub == 'sql':
            con = store.connect(readonly=True); cur = con.execute(rest[0]); print(' | '.join(d[0] for d in cur.description))
            for r in cur.fetchall(): print(' | '.join('' if v is None else str(v) for v in r))
        else:
            sys.exit('db check | migrate | backup LABEL | code-versions [VERSION] | lock [status|acquire LABEL|release [LABEL]] | sql "..."')
        return

    if cmd in ('inbox', 'bundle', 'captures'):
        from shotokan.intake import captures as K
        if cmd == 'inbox' and sub == 'import':
            if K.inbox_import(rest[0])['bad']: sys.exit(1)
        elif cmd == 'inbox' and sub == 'pull':   # T-244 (2026-12-26): over the network, by itself every 10 minutes
            from shotokan.intake import pull as PL
            sys.exit(PL.main(rest))
        elif cmd == 'bundle' and sub == 'export':
            ap = argparse.ArgumentParser(prog='bundle export'); ap.add_argument('--out', required=True); ap.add_argument('--since')
            ap.add_argument('--ids'); ap.add_argument('--videos', action='store_true'); ap.add_argument('--folder'); a = ap.parse_args(rest)
            K.bundle_export(a.out, ids=_ids(a.ids) or None, since=a.since, videos=a.videos, folder=a.folder)
        elif cmd == 'captures' and sub == 'replace':
            from shotokan.intake import replace as RP
            ap = argparse.ArgumentParser(prog='cli.py captures replace'); ap.add_argument('source'); ap.add_argument('--apply', action='store_true')
            ap.add_argument('--without-sidecar', action='store_true'); a = ap.parse_args(rest)
            r = RP.replace(a.source, apply=a.apply, without_sidecar=a.without_sidecar)
            if r['refused']: sys.exit(1)
        elif cmd == 'captures' and sub == 'backfill':
            print(f'{K.backfill()} captures registered')
        elif cmd == 'captures' and sub == 'order':
            print(' '.join(K.played_order(_ids(','.join(rest)))))
        else:
            sys.exit(__doc__)
        return

    if cmd == 'review':
        from shotokan.review import folder as FD
        if sub == 'folder':
            print(FD.folder(*rest[:3]))
        elif sub == 'manifest':
            print(json.dumps(FD.manifest(rest[0], rest[1].upper()), indent=1, ensure_ascii=False))
        elif sub == 'predict':
            print('stored prediction', FD.predict(rest[0], json.load(open(rest[1], encoding='utf-8'))))
        elif sub == 'analyze':
            print(FD.analyze(rest[0], rest[1], rest[2], [x.upper() for x in rest[3:]]))
        elif sub == 'meta':
            ap = argparse.ArgumentParser(prog='review meta'); ap.add_argument('dir'); ap.add_argument('--ids', required=True)
            ap.add_argument('--focus', default=paths.PLAYER); ap.add_argument('--date', required=True); ap.add_argument('--format', required=True)
            ap.add_argument('--mr', type=int, default=0); ap.add_argument('--ranked', action='store_true'); ap.add_argument('--times', default='')
            ap.add_argument('--review', default='Quick'); ap.add_argument('--happened', default=''); ap.add_argument('--lessons', default='')
            ap.add_argument('--source', default=''); ap.add_argument('--note', default=''); a = ap.parse_args(rest)
            times = [t.strip() for t in a.times.split(',') if t.strip()]
            m = FD.write_meta(a.dir, _ids(a.ids), times, a.focus, a.date, a.ranked, a.format, a.mr, a.review, a.source, a.happened, a.lessons, a.note)
            print(m['review_docs']['prediction'][0]['verdict'], '|', m['review_docs']['prediction'][0]['actual'])
        elif sub == 'ingest':
            print(FD.ingest(rest[0]))
            from shotokan import phasemr
            phasemr.after_ingest()   # T-190: background Buckler pull of the players the ingest queued (never raises)
        elif sub == 'digest':
            print(FD.digest(rest[0]))
        elif sub == 'full':
            sp = json.load(open(rest[1], encoding='utf-8')); dry = '--dry' in rest
            r = FD.full_review(rest[0], sp['story'], {int(k): v for k, v in (sp.get('turns') or {}).items()}, sp['habits'], sp['arch'],
                               sp['plan'], sp['fixes'], sp['training'], sp.get('findings'), dry=dry)
            if dry:   # read-only: what would be written (story_games and the summary finding in full; counts for the rest)
                print(json.dumps({'story_games': r['story_games'], 'findings[0]': r['findings'][0],
                                  'counts': {k: len(v) for k, v in r.items()}}, indent=1, ensure_ascii=False))
            else:
                print(r)
        else:
            sys.exit(__doc__)
        return

    if cmd == 'skills':
        from shotokan import skills as SK
        if sub == 'check':
            sys.exit(1 if SK.check() else 0)
        elif sub == 'export':
            SK.export(dry='--dry' in rest)
        else:
            sys.exit('skills check | export [--dry]')
        return

    if cmd == 'agents':   # agent definitions to the claude-brain plugin's agents/, anonymized (2026-12-15)
        from shotokan import agents as AG
        if sub == 'check':
            sys.exit(1 if AG.check() else 0)
        elif sub == 'export':
            AG.export(dry='--dry' in rest)
        else:
            sys.exit('agents check | export [--dry]')
        return

    if cmd == 'code':   # tool code to the tools / claude-brain repo copies, anonymized (2026-12-12)
        from shotokan import codesync as CS
        if sub in ('changed', 'sync', 'check') and any(r in ('-h', '--help') for r in rest):   # T-302: help never syncs
            print(CS.__doc__); return
        if sub == 'changed':
            print(chr(10).join(CS.changed()) or 'code copies in step')
        elif sub == 'sync':
            CS.sync([r for r in rest if not r.startswith('-')] or None)
        elif sub == 'check':
            sys.exit(1 if CS.check() else 0)
        elif sub in ('land', 'approve', 'status'):   # T-80 / T-83 (2026-12-17): stage, land, approve; shotokan/codegate.py
            from shotokan import codegate as CG
            ap = argparse.ArgumentParser(prog=f'cli.py code {sub}')
            if sub == 'land':
                ap.add_argument('ticket'); ap.add_argument('--dry', action='store_true'); ap.add_argument('--stage')
            if sub == 'approve':
                ap.add_argument('--ticket')
            if sub != 'status':
                ap.add_argument('--note')
            a = ap.parse_args(rest)
            if sub == 'land':
                sys.exit(CG.land(a.ticket, stage=a.stage, dry=a.dry, note=a.note))
            if sub == 'approve':
                before = CG.status()
                if before['approved']:
                    print(CG.describe(before)); return
                rec = CG.record('approve', ticket=a.ticket, note=a.note)
                d = rec.get('changed')
                print(f"approved fingerprint {rec['fingerprint']} ({len(rec['files'])} code files) in {CG.APPROVED}"
                      + ('' if d is None else f"; since the last approval: {len(d['changed'])} changed, {len(d['new'])} new, {len(d['gone'])} gone"))
                for k in ('changed', 'new', 'gone'):
                    for f in (d or {}).get(k, []):
                        print(f'  {k:7} {CG._show(f)}')
                return
            st = CG.status(); print(CG.describe(st)); sys.exit(0 if st['approved'] else 1)
        elif sub in ('try', 'clean', 'stages'):   # T-138 A1 / A8 (2026-12-18): try trees, the stage list; shotokan/codetry.py
            from shotokan import codetry as CT
            ap = argparse.ArgumentParser(prog=f'cli.py code {sub}')
            if sub == 'try':
                ap.add_argument('ticket'); ap.add_argument('--stage'); ap.add_argument('--test', action='store_true'); ap.add_argument('-k')
            else:
                ap.add_argument('--days', type=int, default=CT.CLEAN_DAYS if sub == 'clean' else CT.ARCHIVE_DAYS)
                ap.add_argument('--dry' if sub == 'clean' else '--archive', action='store_true')
            a = ap.parse_args(rest)
            if sub == 'try':
                r = CT.build(a.ticket, stage=a.stage)
                print(CT.describe_build(r).replace('T-NN', a.ticket))
                if a.test:
                    from shotokan import testing as TS
                    sys.exit(TS.run(r['dir'], a.k, home=os.path.dirname(CT.WORK)))
            elif sub == 'clean':
                out, kept = CT.clean(days=a.days, dry=a.dry)
                for d, why, own in kept:
                    print(f'  kept {d} ({why}; {own / 1e6:.0f} MB)')
                for d, why, own in out:
                    print(f"  {'would remove' if a.dry else 'removed'} {d} ({why}; {own / 1e6:.0f} MB of its own)")
                print(f"{len(out)} {'would be ' if a.dry else ''}removed, {sum(o[2] for o in out) / 1e6:.0f} MB" if out else 'no try tree to remove')
            else:
                rows = CT.stages()
                print(CT.describe_stages(rows))
                if a.archive:
                    for f in CT.archive(rows, days=a.days):
                        print(f'  archived {f}: stage, orig -> stage-archive.zip')
        elif sub == 'finish':   # T-138 A5: after.json steps under one sf6.db lock window; shotokan/codefinish.py
            from shotokan import codefinish as CF
            ap = argparse.ArgumentParser(prog='cli.py code finish'); ap.add_argument('ticket'); ap.add_argument('--dry', action='store_true')
            ap.add_argument('--from', dest='start', type=int)
            a = ap.parse_args(rest)
            sys.exit(CF.finish(a.ticket, dry=a.dry, start=a.start))
        elif sub == 'ship':   # T-138 A6: changelog.md -> repo CHANGELOGs, version bump, checks, commits (no push); shotokan/codeship.py
            from shotokan import codeship as SH
            ap = argparse.ArgumentParser(prog='cli.py code ship'); ap.add_argument('--title'); ap.add_argument('--commit', action='store_true')
            ap.add_argument('--trailer-file'); ap.add_argument('--set-trailer-file')
            a = ap.parse_args(rest)
            if a.set_trailer_file:
                SH.set_trailer(a.set_trailer_file); print(f'trailer stored in {SH.STATE}'); return
            sys.exit(SH.ship(commit=a.commit, title=a.title, trailer_file=a.trailer_file))
        else:
            sys.exit('code changed | sync [FILES...] | check | land T-NN [--dry] | approve [--note T] | status | try T-NN [--test] '
                     '| clean [--dry] | stages [--archive] | finish T-NN [--dry] | ship [--commit]')
        return

    if cmd == 'review-lists':   # T-244: the lists inbox pull may review by itself
        from shotokan.intake import review_lists as RL
        sys.exit(RL.main(argv[1:]))

    if cmd == 'wanted':
        from shotokan.intake import wanted as W
        if sub == 'add':
            ap = argparse.ArgumentParser(prog='wanted add'); ap.add_argument('files', nargs='+'); ap.add_argument('--priority', type=int, default=5)
            a = ap.parse_args(rest)
            for f in a.files:
                W.add(f, a.priority)
        elif sub == 'status':
            W.status()
        elif sub == 'next':
            ap = argparse.ArgumentParser(prog='wanted next'); ap.add_argument('n', type=int); ap.add_argument('--list'); ap.add_argument('--out')
            a = ap.parse_args(rest); W.next_ids(a.n, a.out, a.list)
        elif sub == 'sync':
            print(dict(W.sync()) or 'no changes')
        elif sub == 'drop':
            W.drop(rest)
        else:
            sys.exit(__doc__)
        return

    if cmd == 'queue':
        from shotokan.review import queue as Q
        if sub == 'plan':
            ap = argparse.ArgumentParser(prog='queue plan'); ap.add_argument('out'); ap.add_argument('--ids-file'); ap.add_argument('--ids')
            ap.add_argument('--focus-char')   # 2026-12-14: focus = whoever plays this character (a batch of many players)
            ap.add_argument('--zip'); ap.add_argument('--since'); ap.add_argument('--focus'); ap.add_argument('--before'); a = ap.parse_args(rest)
            ids = _ids(a.ids)
            if a.ids_file:
                ids += [l.split('#')[0].strip().upper() for l in open(a.ids_file, encoding='utf-8-sig') if l.split('#')[0].strip()]
            if a.zip:
                import zipfile
                # captures only: not the sidecars or a transfer bundle's own bundle.json (2026-12-14)
                ents = [e for e in zipfile.ZipFile(a.zip).infolist() if e.filename.endswith(('.json', '.json.gz'))
                        and not e.filename.endswith('.meta.json') and os.path.basename(e.filename) != 'bundle.json']
                # newest entry first = played order for batch-recorded zips (the recorder plays newest first); sidecar or
                # Buckler times, where every game has one, override it in plan()
                ids += [os.path.basename(e.filename).split('.')[0] for e in sorted(ents, key=lambda e: e.date_time, reverse=True)]
            if a.since:
                import datetime, glob
                for p in glob.glob(os.path.join(paths.REPLAYS, '*.json')) + glob.glob(os.path.join(paths.REPLAYS, '*.json.gz')):
                    if not p.endswith('.meta.json') and datetime.datetime.fromtimestamp(os.path.getmtime(p)).date().isoformat() >= a.since:
                        ids.append(os.path.basename(p).split('.')[0])
            Q.plan(list(dict.fromkeys(ids)), a.out, focus=a.focus, before=a.before, focus_char=a.focus_char, ids_file=a.ids_file)   # T-176: its comments' times
        elif sub == 'run':
            ap = argparse.ArgumentParser(prog='queue run'); ap.add_argument('sets'); ap.add_argument('first', nargs='?', type=int, default=1)
            ap.add_argument('last', nargs='?', type=int); ap.add_argument('--workers', type=int, default=Q.WORKERS, choices=range(0, 9), metavar='N')   # T-245
            a = ap.parse_args(rest); Q.run(a.sets, a.first, a.last, workers=a.workers)
        elif sub == 'finish':   # T-245: a stopped run's once-per-batch steps
            sys.exit(0 if Q.finish() else 1)
        elif sub == 'regroup':   # T-175 (shog 2026-12-22, Q5 / Q7): runs split by the old planner
            from shotokan.review import regroup as RG
            ap = argparse.ArgumentParser(prog='queue regroup'); ap.add_argument('runs', nargs='*'); ap.add_argument('--apply', action='store_true')
            ap.add_argument('--scan', action='store_true'); ap.add_argument('--held-out'); a = ap.parse_args(rest)
            if a.scan:
                if a.apply:
                    sys.exit('--apply takes one run folder, not --scan')
                import glob as _glob   # run folders may be patterns (work\\queue-*): no shell expands them on Windows
                runs = [x for r in a.runs for x in (sorted(d for d in _glob.glob(r) if os.path.isdir(d)) or [r])]
                RG.scan(runs or RG.default_runs(), held_out=a.held_out)   # Q9: every held group in one file
            elif len(a.runs) != 1:
                sys.exit('queue regroup RUN_DIR [--apply] | queue regroup --scan [RUN_DIR ...]')
            elif a.apply:
                print(RG.describe(RG.apply(a.runs[0], say=lambda m: print(m, flush=True))))
            else:
                print(RG.describe(RG.dry_run(a.runs[0])))
        else:
            sys.exit(__doc__)
        return

    if cmd == 'report':
        from shotokan import reports
        if sub == 'build':   # T-145: a frozen spec is refused unless --force
            for sp in [r for r in rest if r != '--force']:
                try: print('wrote %s (%d bytes)' % reports.build(sp, force='--force' in rest))
                except reports.Frozen as e: sys.exit(f'refused: {e}')
        elif sub == 'rebuild':   # T-145: frozen specs are skipped and listed
            built, skipped = reports.rebuild(rest)
            for o in built: print('wrote %s (%d bytes)' % o)
            for sp in skipped: print(f'skipped (frozen) {sp}')
        elif sub == 'evidence':   # coaching evidence for the mr-band format: report evidence CFN CHAR [--from D] [--to D] [--ranked] [--vs C ...]
            ap = argparse.ArgumentParser(prog='cli.py report evidence')
            ap.add_argument('player'); ap.add_argument('char'); ap.add_argument('--from', dest='date_from'); ap.add_argument('--to', dest='date_to')
            ap.add_argument('--ranked', action='store_true', default=None); ap.add_argument('--vs', nargs='*', default=[])
            ap.add_argument('--only', help='comma list of sections (default neutral,oki,hardest_matchups)')
            a = ap.parse_args(rest)
            print(reports.evidence(a.player, a.char, a.date_from, a.date_to, a.ranked, a.vs, tuple(a.only.split(',')) if a.only else ('neutral', 'oki', 'hardest_matchups')))
        elif sub == 'sections':
            from shotokan.reports import sections as SC
            for k, f in SC.SECTIONS.items(): print(k)
            print('templates:', ', '.join(reports.TEMPLATES))
        else:
            sys.exit(__doc__)
        return
    if cmd == 'recount' and sub == 'bands':
        sys.exit(subprocess.call([sys.executable, os.path.join(TOOLS, 'mr_band_gaps.py'), paths.DB] + rest))
    if cmd == 'recount' and sub == 'drc':   # 2026-12-16: 2MK~Drive Rush break-even (shotokan/drc.py; was work\drc-2026-12-04)
        from shotokan import store, drc as DRC
        ap = argparse.ArgumentParser(prog='cli.py recount drc'); ap.add_argument('--write', action='store_true')
        ap.add_argument('--exclude-player', nargs='*', default=[]); ap.add_argument('--min', type=int, default=DRC.MIN_CANCELS)
        ap.add_argument('--players', nargs='?', type=int, const=DRC.MIN_CANCELS, default=None); ap.add_argument('--out')
        ap.add_argument('--bands', nargs='?', const='', default=None)
        a = ap.parse_args(rest)
        if (a.write or a.out) and (a.exclude_player or a.min != DRC.MIN_CANCELS):
            sys.exit('--write / --out only for the full recount (no --exclude-player, default --min): the analyzer reads that file')
        con = store.connect(readonly=True)
        ex = []
        for w in a.exclude_player:
            r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR lower(name) = lower(?) ORDER BY player_id LIMIT 1', (w, w)).fetchone()
            if not r: sys.exit(f'no player {w}')
            ex.append(r[0])
        res = DRC.model(con, ex, a.min); ws = DRC.win_split(con, res)
        pl = DRC.player_split(con, res, min_cancels=a.players) if a.players is not None else None
        try: old = json.load(open(DRC.BE_FILE, encoding='utf-8'))
        except FileNotFoundError: old = None
        bs = DRC.band_split(con, res, char=a.bands if a.bands not in ('', 'all') else None, pooled=a.bands == 'all') if a.bands is not None else None
        con.close()
        print(DRC.text(res, ws, pl, old, bs))
        if a.write or a.out:
            bak, p = DRC.write(res, a.out or DRC.BE_FILE)
            print(f'backup: {bak}' if bak else 'no earlier file'); print('wrote', p)
        return
    if cmd == 'docs':
        from shotokan import docs
        for p in docs.write(): print('wrote', p)
        return
    if cmd == 'findings':   # 2026-12-13: replaces the work\ meta scripts the publish skill ran
        from shotokan import store, findings
        ap = argparse.ArgumentParser(prog='cli.py findings recount'); ap.add_argument('--out'); ap.add_argument('--min-sets', type=int, default=5)
        ap.add_argument('--by-patch', action='store_true',   # T-161 (2026-12-20)
                        help='instead of the full recount: the winner-vs-loser table per patch era (sets.patch; a set whose games '
                             'span two patches is split by games.patch), then the measures whose winner-higher share moved 8+ points '
                             'between eras, counting measures with 100+ sets on both sides. With three or more eras, consecutive eras '
                             'are compared (each with the one before it, in go-live order).')
        a = ap.parse_args(rest)
        con = store.connect(readonly=True)
        txt = findings.by_patch(con) if a.by_patch else findings.recount(con, a.min_sets)
        con.close()
        if a.out: open(a.out, 'w', encoding='utf-8').write(txt); print('wrote', a.out)
        else: print(txt)
        return
    if cmd == 'focus':   # 2026-12-15: the feedback loop's focus tracker (feedback\focus.json), read-only
        if sub == '2hp-flow':   # T-115 (2026-12-17): Cammy oki 2HP flow + EV model, read-only (shotokan/okiflow.py)
            from shotokan import okiflow
            okiflow.main(rest); return
        from shotokan import store, focus as FO
        ap = argparse.ArgumentParser(prog='cli.py focus'); ap.add_argument('--player'); ap.add_argument('--char'); ap.add_argument('--last', type=int)
        ap.add_argument('--since'); ap.add_argument('--set', dest='set_key'); ap.add_argument('--json', action='store_true'); ap.add_argument('--file')
        ap.add_argument('--peers', nargs='?', const='', default=None)   # 2026-12-15: items vs the notable / 1,900+ peers (provisional targets)
        a = ap.parse_args(([sub] if sub else []) + rest)
        con = store.connect(readonly=True)
        if a.peers is not None:
            ks = [k for k in a.peers.split(',') if k] or None
            if a.json: print(json.dumps(FO.peers_data(con, a.player, a.char, path=a.file, keys=ks), indent=1, ensure_ascii=False))   # T-276: only --set read --json
            else: print(FO.peers(con, a.player, a.char, path=a.file, keys=ks))
        elif a.set_key:
            c = FO.review_check(con, a.set_key, a.player, a.char, path=a.file)
            print(json.dumps(c, indent=1, ensure_ascii=False) if a.json else FO.check_text(c))
        else:
            if a.json: print(json.dumps(FO.table_data(con, a.player, a.char, a.last, a.since, path=a.file), indent=1, ensure_ascii=False))
            else: print(FO.table(con, a.player, a.char, a.last, a.since, path=a.file))
        con.close()
        return
    if cmd == 'reversal':   # 2026-12-15: reversal economy (shotokan/reversal.py): wake_ups, calibration, scores
        from shotokan import store, reversal as RV
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py reversal backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            ap.add_argument('--low-drive', action='store_true', help='only the wake-ups that can be an OD paid with the last Drive (T-286)')
            ap.add_argument('--missed', action='store_true', help="only the wake-ups whose special or super wasn't counted as a reversal (T-289)")
            a = ap.parse_args(rest)
            if sum(map(bool, (a.set, a.low_drive, a.missed))) > 1: ap.error('--set, --low-drive or --missed: one at a time (the last two cover every set)')
            print('backup:', store.backup_recent(db, 'reversal-backfill'))
            print(RV.backfill_low_drive(db, a.workers) if a.low_drive else RV.backfill_missed(db, a.workers) if a.missed else RV.backfill(db, a.set, a.workers))
        elif sub == 'calibrate':
            con = store.connect(readonly=True); cal = RV.calibrate(con); con.close()
            if '--dry' in rest:
                print(json.dumps(cal, indent=1))
            else:
                bak, p = RV.write_calibration(cal); print(f'backup: {bak}' if bak else 'no earlier file'); print('wrote', p)
        elif sub == 'rescore':
            print('backup:', store.backup_recent(db, 'reversal-rescore'))
            con = store.connect(db); n = RV.rescore(con); con.close(); print(f'rescored {n} sets')
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py reversal show'); ap.add_argument('set_key'); ap.add_argument('--player'); ap.add_argument('--limit', type=int)
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(RV.show(con, a.set_key, a.player, a.limit)); con.close()
        else:
            sys.exit('reversal backfill [--set KEY | --low-drive | --missed] [--workers N] | calibrate [--dry] | rescore | show SET_KEY [--player NAME] [--limit N]')
        return
    if cmd == 'wakeup':   # 2026-12-16: wake-up options, backdash / air options, option EV (shotokan/wakeup.py)
        from shotokan import store, wakeup as WK
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py wakeup backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'wakeup-backfill'))
            print(WK.backfill(db, a.set, a.workers))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py wakeup show'); ap.add_argument('set_key'); ap.add_argument('--player')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(WK.show(con, a.set_key, a.player)); con.close()
        elif sub == 'table':
            ap = argparse.ArgumentParser(prog='cli.py wakeup table'); ap.add_argument('--player'); ap.add_argument('--char'); ap.add_argument('--min', type=int, default=1)
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); where, args = '', []
            if a.player:
                r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ?', (a.player, a.player)).fetchone()
                if not r: sys.exit(f'no player {a.player}')
                where += ' AND w.defender_id = ?'; args.append(r[0])
            if a.char:
                where += ' AND w.defender_char = ?'; args.append(a.char)
            print(WK.table(con, where, tuple(args), a.min)); con.close()
        else:
            sys.exit('wakeup backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME] | table [--player CFN|NAME] [--char C] [--min N]')
        return
    if cmd == 'drill':   # T-178 (2026-12-23): training drills for the SF6 Drill Share mod (shotokan/drill.py), read-only on sf6.db
        from shotokan import store, drill as DR
        if sub == 'neutral':   # T-189 (2026-12-23): the neutral / whiff-punish drill (plain playback)
            ap = argparse.ArgumentParser(prog='cli.py drill neutral')
            who = ap.add_mutually_exclusive_group(required=True); who.add_argument('--player'); who.add_argument('--char')
            ap.add_argument('--vs'); ap.add_argument('--button'); ap.add_argument('--button2')
            ap.add_argument('--dr-button', help='the button after the raw Drive Rush, else the most pressed')
            ap.add_argument('--normal', help='the ground normal of the extra `normal`')
            ap.add_argument('--extras', help='comma list for slots 5-8: ' + ','.join(DR.EXTRAS)); ap.add_argument('--on')
            ap.add_argument('--out'); ap.add_argument('--title'); ap.add_argument('--dry', action='store_true')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True)
            try:
                text, _ = DR.neutral(con, a.player, a.char, a.vs, a.button, a.button2, a.extras, a.on, a.out, a.title, a.dry,
                                     dr_button=a.dr_button, normal=a.normal)
            except DR.DrillError as e:
                sys.exit(f'refused: {e}')
            finally:
                con.close()
            print(text)
            return
        if sub != 'wakeup':
            sys.exit('drill wakeup --player CFN [--vs CHAR] [--trigger down|guard|damage] [--count N] [--out DIR] [--title T] [--dry]\n'
                     'drill neutral (--player CFN [--vs CHAR] | --char CHAR) [--button B] [--button2 B] [--dr-button B] [--normal B] [--extras LIST] [--on LIST] [--out DIR] [--title T] [--dry]')
        ap = argparse.ArgumentParser(prog='cli.py drill wakeup'); ap.add_argument('--player', required=True); ap.add_argument('--vs')
        ap.add_argument('--trigger', choices=DR.TRIGGERS, default='down'); ap.add_argument('--count', type=int)
        ap.add_argument('--out'); ap.add_argument('--title')
        ap.add_argument('--dry', action='store_true')
        a = ap.parse_args(rest)
        con = store.connect(readonly=True)
        try:
            text, _ = DR.wakeup(con, a.player, a.vs, a.trigger, a.out, a.title, a.count, a.dry)
        except DR.DrillError as e:
            sys.exit(f'refused: {e}')
        finally:
            con.close()
        print(text)
        return
    if cmd == 'rekka':   # T-110 (2026-12-17): rekka chains (shotokan/rekka.py, table rekka_chains)
        from shotokan import store, rekka as RK
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py rekka backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'rekka-backfill'))
            print(RK.backfill(db, a.set, a.workers))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py rekka show'); ap.add_argument('set_key'); ap.add_argument('--player'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(RK.show(con, a.set_key, a.player)); con.close()
        elif sub == 'table':
            ap = argparse.ArgumentParser(prog='cli.py rekka table'); ap.add_argument('--char'); ap.add_argument('--player'); ap.add_argument('--kind', choices=sorted(RK.KINDS)); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(RK.table(con, a.char, a.player, a.kind)); con.close()
        else:
            sys.exit('rekka backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME|CFN] | table [--char C] [--player CFN|NAME] [--kind K]')
        return
    if cmd == 'frames':   # T-114 (2026-12-17): our own move property reference (shotokan/moveframes.py, shotokan/actionids.py)
        from shotokan import store, moveframes as MF
        db = store.default_db()
        report_path = os.path.join(os.path.dirname(os.path.abspath(db)), 'frames-check.txt')
        formula_path = os.path.join(os.path.dirname(os.path.abspath(db)), 'frames-formula.txt')   # T-128, internal
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py frames backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'frames-backfill'))
            print(MF.backfill(db, a.set, a.workers))
        elif sub == 'build':
            ap = argparse.ArgumentParser(prog='cli.py frames build'); ap.add_argument('--patch'); ap.add_argument('--fat')
            ap.add_argument('--no-files', action='store_true'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'frames-build'))
            con = store.connect()
            ex = MF.build(con, patches=a.patch.split(',') if a.patch else None, write_files=not a.no_files, fat=a.fat or MF.default_fat())
            con.commit(); con.close()
            open(report_path, 'w', encoding='utf-8').write('\n'.join(ex['_check']['lines']) + '\n')
            open(formula_path, 'w', encoding='utf-8').write('\n'.join(ex['_formula']['lines']) + '\n')
            n = sum(len(m) for by in ex['characters'].values() for m in by.values())
            print(f"move_frames: {len(ex['characters'])} characters, {n} moves over patches {', '.join(ex['patches'])}; "
                  f"withheld fields: {', '.join(k for k, v in ex['gate'].items() if v == 'withheld') or 'none'}; check report: {report_path}; "
                  f"formula check: {formula_path}")
        elif sub == 'relabel':
            ap = argparse.ArgumentParser(prog='cli.py frames relabel'); ap.add_argument('--dry', action='store_true'); a = ap.parse_args(rest)
            if not MF.load_export(): sys.exit('no move_frames.json yet: run cli.py frames build')
            if not a.dry:   # the table as it was, beside it: .bak files never reach the repos, a try tree or a freeze
                import shutil, time
                src = os.path.join(MF.FRAME_DATA, MF.EXPORT)
                bak = f"{src}.bak-{time.strftime('%Y%m%d-%H%M%S')}-relabel"
                shutil.copy2(src, bak)
            con = store.connect(readonly=True); n, bare = MF.relabel(con, dry=a.dry); con.close()
            for ch, patch, mv in bare: print(f"  no hitbox: {ch} {patch} {mv['id']} {mv['label']} {mv['input'] or ''}")
            if not a.dry:
                if n or bare: print('kept the old table:', bak)
                else: os.remove(bak)   # nothing changed
            print(f"{'would change' if a.dry else 'changed'} {n} labels; {len(bare)} rows (move and patch) without a hitbox lose their contact values")
        elif sub == 'formula':
            ap = argparse.ArgumentParser(prog='cli.py frames formula'); ap.add_argument('--fat'); a = ap.parse_args(rest)
            con = store.connect(readonly=True)
            ex = MF.build(con, write_files=False, write_table=False, fat=a.fat or MF.default_fat())
            con.close()
            open(formula_path, 'w', encoding='utf-8').write('\n'.join(ex['_formula']['lines']) + '\n')
            print('\n'.join(ex['_formula']['lines'][:40])); print(f'... full report: {formula_path}')
        elif sub == 'check':
            ap = argparse.ArgumentParser(prog='cli.py frames check'); ap.add_argument('--fat'); a = ap.parse_args(rest)
            ex = MF.load_export()
            if not ex: sys.exit('no move_frames.json yet: run cli.py frames build')
            rep = MF.check(ex, fat=a.fat or MF.default_fat())
            open(report_path, 'w', encoding='utf-8').write('\n'.join(rep['lines']) + '\n')
            print('\n'.join(rep['lines'][:60])); print(f'... full report: {report_path}')
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py frames show'); ap.add_argument('char'); ap.add_argument('--patch'); a = ap.parse_args(rest)
            print(MF.show(MF.load_export(), a.char, a.patch))
        elif sub == 'modern-sets':
            con = store.connect(readonly=True)
            for (k,) in con.execute('SELECT DISTINCT set_key FROM games WHERE p1_control = 1 OR p2_control = 1 ORDER BY set_key'):
                print(k)
            con.close()
        elif sub == 'patchmap':
            ap = argparse.ArgumentParser(prog='cli.py frames patchmap'); ap.add_argument('notes'); ap.add_argument('--patch', required=True)
            ap.add_argument('--out'); a = ap.parse_args(rest)
            out = a.out or os.path.join(MF.FRAME_DATA, MF.PATCH_MOVES.format(patch=a.patch))
            d = MF.draft_patch_moves(a.notes, a.patch, MF.load_export())
            MF._write_json(out, d)
            print(f"{len(d['moves'])} patch-notes moves -> {out}; {sum(1 for m in d['moves'] if m.get('uncertain'))} marked uncertain for a hand check")
        elif sub == 'verify-labels':
            ap = argparse.ArgumentParser(prog='cli.py frames verify-labels'); ap.add_argument('--limit', type=int, default=300)
            ap.add_argument('--seed', type=int, default=17); a = ap.parse_args(rest)
            print(MF.verify_labels(a.limit, a.seed))
        else:
            sys.exit('frames backfill [--set KEY] [--workers N] | build [--patch P] [--fat F] [--no-files] | check [--fat F] | formula [--fat F] | show CHAR [--patch P] '
                     '| modern-sets | patchmap NOTES.json --patch P [--out F] | verify-labels [--limit N] [--seed S]')
        return
    if cmd == 'burnout':   # 2026-12-16: burnout events (shotokan/burnout.py, shared state in shotokan/gamestate.py)
        from shotokan import store, burnout as BO
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py burnout backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'burnout-backfill'))
            print(BO.backfill(db, a.set, a.workers))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py burnout show'); ap.add_argument('set_key'); ap.add_argument('--player')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(BO.show(con, a.set_key, a.player)); con.close()
        elif sub == 'table':
            ap = argparse.ArgumentParser(prog='cli.py burnout table'); ap.add_argument('--player'); ap.add_argument('--char')
            ap.add_argument('--control', action='store_true'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); where, args = '', []
            if a.player:
                r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ?', (a.player, a.player)).fetchone()
                if not r: sys.exit(f'no player {a.player}')
                where += ' AND b.player_id = ?'; args.append(r[0])
            if a.char:
                where += ' AND b.char = ?'; args.append(a.char)
            ctl = None
            if a.control:
                ctl, n = BO.control(db, a.workers); print(f'control: {n:,} captures read')
            print(BO.table(con, where, tuple(args), ctl)); print('Causes (non-lethal burnouts):'); print(BO.causes(con, where, tuple(args))); con.close()
        else:
            sys.exit('burnout backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME] | table [--player CFN|NAME] [--char C] [--control] [--workers N]')
        return
    if cmd == 'driveimpact':   # 2026-12-21: Drive Impact context and outcome (T-162; shotokan/driveimpact.py)
        from shotokan import store, driveimpact as DI
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py driveimpact backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            ap.add_argument('--limit', type=int, help='only the first N sets (a timing run on a copy)')
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'driveimpact-backfill'))
            print(DI.backfill(db, a.set, a.workers, limit=a.limit))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py driveimpact show'); ap.add_argument('set_key')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(DI.show(con, a.set_key)); con.close()
        elif sub == 'table':
            ap = argparse.ArgumentParser(prog='cli.py driveimpact table'); ap.add_argument('--player'); ap.add_argument('--char')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); where, args = '', []
            if a.player:
                r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ?', (a.player, a.player)).fetchone()
                if not r: sys.exit(f'no player {a.player}')
                where += ' AND e.player_id = ?'; args.append(r[0])
            if a.char:
                where += ' AND e.char = ?'; args.append(a.char)
            print(DI.table(con, where, tuple(args))); con.close()
        else:
            sys.exit('driveimpact backfill [--set KEY] [--workers N] [--limit N] | show SET_KEY | table [--player CFN|NAME] [--char C]')
        return
    if cmd == 'timeline':   # 2026-12-16: the game-state timeline (T-36; shotokan/timeline.py, state from shotokan/gamestate.py)
        from shotokan import store, timeline as TL
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py timeline backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'timeline-backfill'))
            print(TL.backfill(db, a.set, a.workers))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py timeline show'); ap.add_argument('set_key')
            ap.add_argument('--game', type=int); ap.add_argument('--round', type=int); ap.add_argument('--trigger', choices=TL.TRIGGERS)
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(TL.show(con, a.set_key, a.game, a.round, a.trigger)); con.close()
        elif sub == 'size':
            con = store.connect(readonly=True); print(TL.size(con)); con.close()
        else:
            sys.exit('timeline backfill [--set KEY] [--workers N] | show SET_KEY [--game G] [--round R] [--trigger T] | size')
        return
    if cmd == 'winchance':   # 2026-12-19: the round win-chance model (T-12 step 2; shotokan/winchance.py), read-only on sf6.db
        from shotokan import store, winchance as WC
        if sub == 'fit':
            ap = argparse.ArgumentParser(prog='cli.py winchance fit'); ap.add_argument('--since'); ap.add_argument('--dry', action='store_true')
            ap.add_argument('--folds', type=int, default=5); ap.add_argument('--note'); ap.add_argument('--weights', help='weights file (default tools\\winchance_weights.json)')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True)
            res = WC.fit(con, a.since, a.folds); con.close()
            try:
                old = WC.load(a.weights)
            except (OSError, KeyError, ValueError):
                old = None
            print(WC.fit_text(res, old))
            if a.dry:
                print('dry run: weights file not written')
            else:
                n = WC.write_version(res, a.weights, a.note)
                print(f"weights v{n} written to {a.weights or WC.WEIGHTS_FILE} (now current)")
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py winchance show'); ap.add_argument('set_key'); ap.add_argument('--game', type=int)
            ap.add_argument('--step', type=int, default=5); ap.add_argument('--version', type=int); ap.add_argument('--weights')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True)
            try:
                print(WC.show_text(con, a.set_key, a.game, a.step, WC.load(a.weights, a.version)))
            except KeyError as e:
                sys.exit(str(e))
            finally:
                con.close()
        elif sub == 'corner':   # T-155 C1: the corner's worth in health from the current (or given) weights
            ap = argparse.ArgumentParser(prog='cli.py winchance corner'); ap.add_argument('--char'); ap.add_argument('--version', type=int)
            ap.add_argument('--weights')
            a = ap.parse_args(rest)
            print(WC.corner_text(a.char, a.version, path=a.weights))
        else:
            sys.exit('winchance fit [--since DATE] [--dry] [--folds N] [--note T] | show SET_KEY [--game N] [--step S] [--version V] | corner [--char C] [--version V]')
        return
    if cmd == 'carry':   # T-155 C3: corner carry priced in damage, the damage-over-carry route check (shotokan/carry.py), read-only
        from shotokan import store, carry as CA, winchance as WC
        ap = argparse.ArgumentParser(prog=f'cli.py carry {sub}'); ap.add_argument('--char', required=True)
        ap.add_argument('--player'); ap.add_argument('--gap', type=int, default=CA.GAP); ap.add_argument('--examples', type=int, default=10)
        ap.add_argument('--starter'); ap.add_argument('--version', type=int); ap.add_argument('--any-budget', action='store_true')
        ap.add_argument('--set')
        if sub == 'backfill':   # T-157 Q4: carry_flags / carry_rounds for every set against the current route pool (writes sf6.db)
            bp = argparse.ArgumentParser(prog='cli.py carry backfill'); bp.add_argument('--set'); b = bp.parse_args(rest)
            import sqlite3
            from shotokan.store import chunk as _chunk
            db = store.default_db()
            print('backup:', store.backup_recent(db, 'carry-backfill'))
            con = sqlite3.connect(db); store.ensure(con, db)
            try:
                n_sets, n_flags = CA.fill_all(con, b.set)
                con.commit(); _chunk(con, sets=n_sets)
            finally:
                con.close()
            print(f'carry backfill: {n_flags} flagged combos in {n_sets} sets')
            return
        if sub not in ('check', 'routes'):
            sys.exit('carry check --char C [--player NAME|CFN] [--set KEY] [--gap 300] [--examples N] [--version V] | routes --char C [--starter S] | backfill [--set KEY]')
        a = ap.parse_args(rest)
        con = store.connect(readonly=True)
        try:
            w = WC.load(None, a.version)
            if sub == 'routes':
                print(CA.routes_text(con, a.char, a.starter, w))
            else:
                pid = None
                if a.player:
                    r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ? ORDER BY cfn_id = ? DESC LIMIT 1',
                                    (a.player, a.player, a.player)).fetchone()
                    if not r:
                        sys.exit(f'no player {a.player}')
                    pid = r[0]
                print(CA.check_text(CA.check(con, a.char, a.gap, pid, w, 'any' if a.any_budget else 'same', set_key=a.set), a.examples))
        finally:
            con.close()
        return
    if cmd == 'safejump':   # 2026-12-16: safe-jump check on oki (shotokan/safejump.py)
        from shotokan import store, safejump as SJ
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py safejump backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'safejump-backfill'))
            print(SJ.backfill(db, a.set, a.workers))
        elif sub == 'rescore':
            ap = argparse.ArgumentParser(prog='cli.py safejump rescore'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'safejump-rescore'))
            con = store.connect(db); print(SJ.rescore(con, [a.set] if a.set else None), 'sets rescored'); con.close()
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py safejump show'); ap.add_argument('set_key'); ap.add_argument('--player')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(SJ.show(con, a.set_key, a.player)); con.close()
        elif sub == 'reversals':   # T-164: the defender's fastest usable reversal per character (shotokan/wakerev.py)
            from shotokan import wakerev as WR
            ap = argparse.ArgumentParser(prog='cli.py safejump reversals'); ap.add_argument('--char'); a = ap.parse_args(rest)
            print(WR.table_text(a.char))
        elif sub == 'table':
            ap = argparse.ArgumentParser(prog='cli.py safejump table'); ap.add_argument('--player'); ap.add_argument('--char')
            ap.add_argument('--vs'); ap.add_argument('--notable', action='store_true'); ap.add_argument('--others', action='store_true')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); where, args = '', []
            if a.player:
                r = con.execute('SELECT player_id FROM players WHERE cfn_id = ? OR name = ?', (a.player, a.player)).fetchone()
                if not r: sys.exit(f'no player {a.player}')
                where += ' AND k.attacker_id = ?'; args.append(r[0])
            if a.char:
                where += ' AND k.attacker_char = ?'; args.append(a.char)
            if a.vs:
                where += ' AND k.defender_char = ?'; args.append(a.vs)
            if a.notable or a.others:
                where += f" AND {'' if a.notable else 'NOT '}EXISTS (SELECT 1 FROM player_flags f WHERE f.player_id = k.attacker_id AND f.flag = 'notable')"
            print(SJ.table(con, where, tuple(args))); con.close()
        else:
            sys.exit('safejump backfill [--set KEY] [--workers N] | rescore [--set KEY] | show SET_KEY [--player NAME] | reversals [--char C] | table [--player CFN|NAME] [--char C] [--vs C] [--notable | --others]')
        return
    if cmd == 'install':   # 2026-12-16: install tracking (shotokan/install.py)
        from shotokan import store, install as IN
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py install backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'install-backfill'))
            print(IN.backfill(db, a.set, a.workers))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py install show'); ap.add_argument('set_key'); ap.add_argument('--player')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(IN.show(con, a.set_key, a.player)); con.close()
        elif sub == 'table':
            ap = argparse.ArgumentParser(prog='cli.py install table'); ap.add_argument('--char')
            ap.add_argument('--notable', action='store_true'); ap.add_argument('--others', action='store_true')
            a = ap.parse_args(rest)
            con = store.connect(readonly=True)
            print(IN.table(con, a.char, True if a.notable else False if a.others else None)); con.close()
        elif sub == 'relabel':
            print('backup:', store.backup_recent(db, 'install-relabel'))
            con = store.connect(db); print(IN.relabel(con)); con.commit(); con.close()
        else:
            sys.exit('install backfill [--set KEY] [--workers N] | show SET_KEY [--player NAME] | table [--char C] [--notable | --others] | relabel')
        return
    if cmd == 'invuln':   # 2026-12-16: move invincibility from frame data (shotokan/invuln.py)
        from shotokan import invuln as IV
        if sub == 'build' and rest:
            s_ = IV.build(rest[0], dry='--dry' in rest)
            for ch, v in s_.items():
                print(ch, v if isinstance(v, str) else f"supers {v['levels']}, {v['moves']} moves, reversals: {', '.join(v['reversals'])}")
        elif sub == 'show' and rest:
            print(IV.show(' '.join(rest)))
        else:
            sys.exit('invuln build FAT_JSON [--dry] | show CHAR')
        return
    if cmd == 'guard':   # T-173 (2026-12-22): guard type per move from frame data (shotokan/guard.py)
        from shotokan import guard as GD
        if sub == 'build' and rest:
            s_ = GD.build(rest[0], dry='--dry' in rest)
            for ch, v in s_.items():
                print(ch, v if isinstance(v, str) else f"{v['moves']} moves: " + ', '.join(f'{g} {n}' for g, n in sorted(v['by_guard'].items(), key=lambda x: -x[1]))
                      + (f"; unknown codes: {', '.join(v['unknown_codes'])}" if v['unknown_codes'] else ''))
            if '--dry' in rest: print('(dry run: nothing written)')
        elif sub == 'show' and rest:
            print(GD.show(' '.join(rest)))
        elif sub == 'backfill':
            from shotokan import store
            ap = argparse.ArgumentParser(prog='cli.py guard backfill'); ap.add_argument('--set'); ap.add_argument('--dry', action='store_true')
            a = ap.parse_args(rest)
            print(GD.coverage_text(GD.backfill(store.default_db(), a.set, dry=a.dry)))
        elif sub == 'coverage':
            from shotokan import store
            con = store.connect(readonly=True); print(GD.coverage_text(GD.coverage(con))); con.close()
        else:
            sys.exit('guard build FAT_JSON [--dry] | show CHAR | backfill [--set KEY] [--dry] | coverage')
        return
    if cmd == 'framedata':   # T-186 (2026-12-22): Capcom's official frame data as an internal source (shotokan/capcom.py)
        from shotokan import capcom as CC
        if sub == 'capcom-build' and rest:
            ap = argparse.ArgumentParser(prog='cli.py framedata capcom-build'); ap.add_argument('raw_dir')
            ap.add_argument('--dry', action='store_true'); ap.add_argument('--patch'); a = ap.parse_args(rest)
            for cs, v in CC.build(a.raw_dir, patch=a.patch, dry=a.dry).items():
                print(cs, v if isinstance(v, str) else f"-> capcom\\{v['slug']}.json: {v['moves']} moves, modern {v['modern']} "
                      f"({v['modern_only']} Modern-only), guards " + ', '.join(f'{g} {n}' for g, n in sorted(v['guards'].items(), key=lambda x: -x[1]))
                      + (f"; no input read: {', '.join(v['no_input'])}" if v['no_input'] else ''))
            if a.dry: print('(dry run: nothing written)')
        elif sub == 'capcom-match':
            print(CC.match_text(CC.match_report()))
        elif sub == 'capcom-diff':
            ap = argparse.ArgumentParser(prog='cli.py framedata capcom-diff'); ap.add_argument('--top', type=int, default=40); a = ap.parse_args(rest)
            rows = CC.diff()
            out = os.path.join(paths.HOME, 'history', 'capcom-diff.txt')
            with open(out, 'w', encoding='utf-8') as f: f.write(CC.diff_text(rows) + '\n')
            print(CC.diff_text(rows, a.top)); print(f'(all {len(rows)} in {out})')
        elif sub == 'capcom-guard':
            from shotokan import guard as GD
            import glob as _g
            for p_ in sorted(_g.glob(os.path.join(CC.FRAME_DATA, CC.CAPCOM_DIR, '*.json'))):
                ch = os.path.splitext(os.path.basename(p_))[0]
                for inp, name, cg, fg in GD.cross_check(ch):
                    print(f'  {ch} {inp} ({name}): capcom {cg}, FAT {fg}')
            con = store.connect(readonly=True); print(GD.capcom_effect_text(GD.capcom_effect(con))); con.close()
        elif sub == 'lookup' and len(rest) >= 3:
            from shotokan import framedata as FD
            v, src = FD.lookup(rest[0], ' '.join(rest[1:-1]), rest[-1])
            print(f'{v} ({src or "no source"})')
        else:
            sys.exit('framedata capcom-build RAW_DIR [--dry] [--patch P] | capcom-match | capcom-diff [--top N] | capcom-guard | lookup CHAR MOVE FIELD')
        return
    if cmd == 'tickthrow':   # 2026-12-15: tick-throw economy (shotokan/tickthrow.py): set_stats tt_*, from the database
        from shotokan import store, tickthrow as TT
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py tickthrow backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'tickthrow-backfill'))
            print(TT.backfill(db, a.set))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py tickthrow show'); ap.add_argument('set_key'); ap.add_argument('--player'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(TT.show(con, a.set_key, a.player)); con.close()
        else:
            sys.exit('tickthrow backfill [--set KEY] | show SET_KEY [--player NAME|CFN]')
        return
    if cmd == 'punish':   # 2026-12-16: punish starter chosen vs best available (shotokan/punish.py)
        from shotokan import store, punish as PU
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py punish backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'punish-backfill'))
            print(PU.backfill(db, a.set, a.workers))
        elif sub == 'rescore':
            ap = argparse.ArgumentParser(prog='cli.py punish rescore'); ap.add_argument('--set'); ap.add_argument('--sets'); a = ap.parse_args(rest)   # --sets: T-242
            print('backup:', store.backup_recent(db, 'punish-rescore'))
            print(PU.rescore(db, a.set, sets=_ids(a.sets) if a.sets else None))
        elif sub == 'audit':   # T-104: suspect route max_dist and starters with no startup (no database write)
            print(PU.audit())
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py punish show'); ap.add_argument('set_key'); ap.add_argument('--player'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(PU.show(con, a.set_key, a.player)); con.close()
        else:
            sys.exit('punish backfill [--set KEY] [--workers N] | rescore [--set KEY | --sets KEY,...] | audit | show SET_KEY [--player NAME|CFN]')
        return
    if cmd == 'spots':   # 2026-12-16: coaching spots (shotokan/spots.py): set_stats glp_* / kr_* / mlt_*, from the database
        from shotokan import store, spots as SP
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py spots backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'spots-backfill'))
            print(SP.backfill(db, a.set))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py spots show'); ap.add_argument('set_key'); ap.add_argument('--player'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(SP.show(con, a.set_key, a.player)); con.close()
        else:
            sys.exit('spots backfill [--set KEY] | show SET_KEY [--player NAME|CFN]')
        return
    if cmd == 'drc':   # T-47, 2026-12-16: per-set 2MK Drive Rush counters (shotokan/drc.py store / backfill; ingest step drc)
        from shotokan import store, drc as DRC
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py drc backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'drc-backfill'))
            print(DRC.backfill(db, a.set))
        else:
            sys.exit('drc backfill [--set KEY]   (the break-even itself: recount drc)')
        return
    if cmd == 'extras':   # 2026-12-17: capture_extras.py (press_outcomes, fireball_rushes) through the CLI, --force for a relabel
        from shotokan import store
        import capture_extras as X, sqlite3
        db = store.default_db()
        ap = argparse.ArgumentParser(prog='cli.py extras'); ap.add_argument('--sets', nargs='*'); ap.add_argument('--all', action='store_true')
        ap.add_argument('--old-super-labels', action='store_true'); ap.add_argument('--force', action='store_true'); ap.add_argument('--limit', type=int)
        a = ap.parse_args([sub] + rest if sub else rest)
        if not a.all and not a.sets and not a.old_super_labels: sys.exit('extras (--sets KEY ... | --all | --old-super-labels) [--force] [--limit N]')
        rids = None
        if a.old_super_labels:
            c = sqlite3.connect(db); rids = X.old_super_games(c); c.close(); a.force = True
            print(f'{len(rids)} games still carry pre-T-78 super labels')
        print('backup:', store.backup_recent(db, 'capture-extras'))
        n, sk, tot = X.process(db, a.sets, a.all or (a.old_super_labels and not a.sets), a.limit, force=a.force, replay_ids=rids)
        print(f'capture extras: {n} games processed, {sk} skipped (no capture or error), {tot} pending at start')
        return
    if cmd == 'uncancelled':   # 2026-12-17: Uncancelled 2MK counters (shotokan/uncancelled.py)
        from shotokan import store, uncancelled as UC
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py uncancelled backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'uncancelled-backfill'))
            print(UC.backfill(db, a.set))
        else:
            sys.exit('uncancelled backfill [--set KEY]')
        return
    if cmd == 'whiffs':   # T-137, 2026-12-18: whiff-punish reach for whiffers without a box library (shotokan/whiffs.py)
        from shotokan import store, whiffs as WF
        if sub == 'learn':
            ap = argparse.ArgumentParser(prog='cli.py whiffs learn'); ap.add_argument('--dry', action='store_true'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); t = WF.learn(con); con.close()
            print('\n'.join(WF.check(t)))
            print(f"{sum(len(v) for v in t['fronts'].values())} moves over {len(t['fronts'])} characters"
                  + ('' if a.dry else ' -> ' + WF.write(t)))
        elif sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py whiffs backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
            ap.add_argument('--char'); ap.add_argument('--without'); a = ap.parse_args(rest)
            if a.set and a.char or a.without and not a.char: sys.exit('--char goes without --set, --without with --char')
            db = store.default_db(); keys = None
            if a.char:
                con = store.connect(readonly=True); keys = store.sets_with(con, a.char.split(','), (a.without or '').split(',')); con.close()
                print(len(keys), 'sets')
                if not keys: sys.exit(f'no set with {a.char}')
            print('backup:', store.backup_recent(db, 'whiffs-backfill'))
            print(WF.backfill(db, a.set, a.workers, keys))
        else:
            sys.exit('whiffs learn [--dry] | backfill [--set KEY | --char A,B [--without C,D]] [--workers N]')
        return
    if cmd == 'turns':   # 2026-12-26: the press-by-press tables from the captures, without a re-analysis (T-263, shotokan/turnsfill.py)
        from shotokan import store, turnsfill as TF
        if sub != 'backfill': sys.exit('turns backfill [--read | --set KEY] [--workers N] [--again]')
        ap = argparse.ArgumentParser(prog='cli.py turns backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
        ap.add_argument('--read', action='store_true', help='read the captures into the cache only: no lock, nothing written to sf6.db')
        ap.add_argument('--again', action='store_true', help='write sets already written from the same reading too')
        a = ap.parse_args(rest); db = store.default_db()
        if a.read:
            print(TF.read(db, a.set, a.workers)); return
        print('backup:', store.backup_recent(db, 'turns-backfill'))
        r = TF.write(db, a.set, a.workers, again=a.again)
        for w in ('skipped', 'failed'):
            print(f"{w}: {len(r[w])}" + (' ' + ', '.join(r[w]) if r[w] else ''))
        print(f"{r['sets']} sets, {r['games']} games written; {r['written_before']} sets were already done")
        if r['failed']: sys.exit(1)
        return
    if cmd == 'hits':   # 2026-12-27: the stored combos' numbers from the captures, without a re-analysis (T-266, shotokan/hitsfill.py)
        from shotokan import store, hitsfill as HF
        if sub != 'backfill': sys.exit('hits backfill [--read] [--set KEY | --sets A,B | --sets @FILE] [--workers N] [--again]')
        ap = argparse.ArgumentParser(prog='cli.py hits backfill'); ap.add_argument('--set'); ap.add_argument('--sets'); ap.add_argument('--workers', type=int)
        ap.add_argument('--read', action='store_true', help='read the captures into the cache only: no lock, nothing written to sf6.db')
        ap.add_argument('--again', action='store_true', help='write sets already written from the same reading too')
        a = ap.parse_args(rest); db = store.default_db()
        only = _ids(a.sets) if a.sets else a.set
        if a.sets is not None and not only: sys.exit('--sets names no set')
        if a.read:
            print(HF.read(db, only, a.workers)); return
        print('backup:', store.backup_recent(db, 'hits-backfill'))
        r = HF.write(db, only, a.workers, again=a.again)
        for w in ('skipped', 'failed'):
            print(f"{w}: {len(r[w])}" + (' ' + ', '.join(r[w]) if r[w] else ''))
        print(f"{r['sets']} sets, {r['games']} games written, {r['hits']} combos and {r['knockdowns']} knockdowns changed; {r['written_before']} sets were already done")
        if r['failed'] or r['unmatched']: print('unmatched:', ', '.join(r['unmatched']) or 'none'); sys.exit(1)
        return
    if cmd == 'confirm':   # 2026-12-31: hit confirm windows and the three confirm numbers (T-313, shotokan/confirm.py)
        from shotokan import store, confirm as CO
        ap = argparse.ArgumentParser(prog=f'cli.py confirm {sub}'); db = store.default_db()
        if sub == 'backfill':
            ap.add_argument('--set'); ap.add_argument('--sets'); ap.add_argument('--workers', type=int)
            ap.add_argument('--read', action='store_true', help='read the captures into the cache only: no lock, nothing written to sf6.db')
            a = ap.parse_args(rest); only = _ids(a.sets) if a.sets else a.set
            if a.read: print(CO.read(db, only, a.workers)); return
            print('backup:', store.backup_recent(db, 'confirm-backfill'))
            r = CO.write(db, only, a.workers)
            for w in ('skipped', 'failed'): print(f"{w}: {len(r[w])}" + (' ' + ', '.join(r[w]) if r[w] else ''))
            print(f"{r['sets']} sets, {r['games']} games written")
            if r['failed']: sys.exit(1)
        elif sub in ('build', 'rescore'):
            ap.parse_args(rest); print('backup:', store.backup_recent(db, f'confirm-{sub}')); con = store.connect(db)
            if sub == 'build':
                doc = CO.build(con); con.commit()
                n = [w['cancel'] for d in doc['characters'].values() for w in d.values() if 'cancel' in w]
                print(f"{len(n)} cancelable buttons: {sum(c['source'] == 'measured' for c in n)} measured, {sum(c['source'] == 'calculated' for c in n)} calculated, "
                      f"{sum(c['window'] is None for c in n)} without a window; {sum(len(w.get('links', ())) for d in doc['characters'].values() for w in d.values())} links -> {CO.windows_path()}")
            else:
                print(f'{CO.rescore(con, tick=lambda: store.chunk(con))} sets'); con.commit()
            con.close()
        elif sub in ('windows', 'moves', 'show'):
            ap.add_argument('--char')
            if sub == 'show': ap.add_argument('--player')
            a = ap.parse_args(rest)
            if sub == 'windows': print(CO.windows_text(a.char)); return
            con = store.connect(readonly=True); pid = None
            if sub == 'moves': print(CO.moves_text(con, a.char)); con.close(); return
            if a.player:
                r = (con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (a.player,)).fetchall()
                     or con.execute('SELECT player_id FROM players WHERE name = ?', (a.player,)).fetchall())
                if len(r) != 1: sys.exit(f'{len(r)} players match {a.player}: use the CFN ID')
                pid = r[0][0]
            print(CO.text(con, pid, a.char)); con.close()
        else:
            sys.exit('confirm backfill [--read] [--set KEY | --sets A,B | --sets @FILE] [--workers N] | build | rescore | windows [--char C] | moves [--char C] | show [--player CFN|NAME] [--char C]')
        return
    if cmd == 'activity':   # 2026-12-26: active on wake-up / under pressure (T-250, shotokan/activity.py)
        from shotokan import store, activity as AC
        ap = argparse.ArgumentParser(prog=f'cli.py activity {sub}')
        if sub == 'backfill':
            ap.add_argument('--set'); a = ap.parse_args(rest); db = store.default_db()
            print('backup:', store.backup_recent(db, 'activity-backfill'))
            con = store.connect(db)
            if a.set: AC.store(con, a.set); print('1 set')
            else: print('%d sets, %d rows' % AC.fill_all(con))
            con.commit(); con.close()
        elif sub == 'show':
            ap.add_argument('--player'); ap.add_argument('--char'); a = ap.parse_args(rest); con = store.connect(readonly=True); pid = None
            if a.player:
                r = (con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (a.player,)).fetchall()
                     or con.execute('SELECT player_id FROM players WHERE name = ?', (a.player,)).fetchall())
                if len(r) != 1: sys.exit(f'{len(r)} players match {a.player}: use the CFN ID')
                pid = r[0][0]
            print(AC.text(con, pid, a.char)); con.close()
        else:
            sys.exit('activity backfill [--set KEY] | show [--player CFN|NAME] [--char C]')
        return
    if cmd == 'routes':   # 2026-12-27: repeated steps in the stored combo routes, without a re-analysis (T-267, shotokan/routesfill.py)
        from shotokan import store, routesfill as RF
        if sub != 'backfill': sys.exit('routes backfill [--read | --set KEY] [--workers N] [--again]')
        ap = argparse.ArgumentParser(prog='cli.py routes backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int)
        ap.add_argument('--read', action='store_true', help='read the captures into the cache only: no lock, nothing written to sf6.db')
        ap.add_argument('--again', action='store_true', help='write sets already written from the same reading too')
        a = ap.parse_args(rest); db = store.default_db()
        if a.read:
            print(RF.read(db, a.set, a.workers)); return
        print('backup:', store.backup_recent(db, 'routes-backfill'))
        r = RF.write(db, a.set, a.workers, again=a.again)
        for w in ('skipped', 'failed'):
            print(f"{w}: {len(r[w])}" + (' ' + ', '.join(r[w]) if r[w] else ''))
        print(f"{r['routes']} routes in {r['changed']} of {r['sets']} sets changed; {r['written_before']} sets were already done; {r['unmatched']} combos not found again")
        if r['other']: print(f"{r['other']} routes in {len(r['other_sets'])} sets differ in more than a repeat, left alone: " + ', '.join(r['other_sets'][:20]))
        if r['failed']: sys.exit(1)
        return
    if cmd == 'sweeps':   # 2026-12-16: sweep marks in frame_data and the sweep share of whiff punishes (shotokan/sweeps.py)
        from shotokan import store, sweeps as SW
        db = store.default_db()
        if sub == 'mark':
            dry = '--dry' in rest
            m = SW.mark(dry=dry)
            print(f"{'would mark' if dry else 'marked'}: {sum(len(v) for v in m.values())} sweeps in {len(m)} frame_data files")
            for ch, mv, why in SW.non_knockdown(m): print(f'  not a knockdown: {ch} {mv} ({why})')
        elif sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py sweeps backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'sweeps-backfill'))
            print(SW.backfill(db, a.set))
        elif sub == 'table':
            con = store.connect(readonly=True); print(SW.table(con)); con.close()
        else:
            sys.exit('sweeps mark [--dry] | backfill [--set KEY] | table')
        return
    if cmd == 'patches':   # T-65 (2026-12-16): SF6 patches and each game's patch (shotokan/patches.py)
        from shotokan import store, patches as PT
        db = store.default_db()

        def _ro():
            con = store.connect(readonly=True)
            if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'patches'").fetchone():
                sys.exit('no patches table yet: py tools' + os.sep + 'cli.py db migrate')
            return con

        def _writer(label):
            print('backup:', store.backup_recent(db, label)); return store.connect(db)

        def _retag(con):
            n = PT.tag(con); con.commit()
            print('retagged: ' + ', '.join(f"{p or 'none'} ({s or '-'}) {k}" for (p, s), k in sorted(n.items(), key=lambda x: (str(x[0][0]), str(x[0][1])))))

        if sub in (None, 'list'):
            con = _ro()
            for v, title, live, approx, g, n_sets, src in PT.summary(con):
                print(f"{v or 'untagged':10} {title or '':20} {live or '':22} {'approx' if approx else ('' if approx is None else 'set')!s:7} "
                      f"{g:5} games {n_sets:5} sets" + (f"  ({', '.join(f'{k}: {n}' for k, n in sorted(src.items(), key=lambda x: str(x[0])))})" if src else ''))
        elif sub == 'set':
            ap = argparse.ArgumentParser(prog='cli.py patches set'); ap.add_argument('version'); ap.add_argument('--live', required=True)
            ap.add_argument('--note'); a = ap.parse_args(rest)
            con = _writer('patches-set'); print(f'{a.version} goes live {PT.set_live(con, a.version, a.live, a.note)}'); _retag(con)
        elif sub == 'add':
            ap = argparse.ArgumentParser(prog='cli.py patches add'); ap.add_argument('version'); ap.add_argument('--title')
            ap.add_argument('--live'); ap.add_argument('--note'); a = ap.parse_args(rest)
            con = _writer('patches-add'); PT.add(con, a.version, a.title, a.live, a.note); print(f'added {a.version}'); _retag(con)
        elif sub == 'import':
            vs = PT.page_versions(rest[0]); con = _writer('patches-import')
            print(f'{PT.seed(con, vs, source="page")} new versions of {len(vs)} on the page'); _retag(con)
        elif sub == 'backfill':
            con = _writer('patches-backfill'); print(f'{PT.seed(con)} seeded'); _retag(con)
        elif sub == 'check':
            ap = argparse.ArgumentParser(prog='cli.py patches check'); ap.add_argument('--ids'); ap.add_argument('--hours', type=float, default=24)
            ap.add_argument('--json', action='store_true'); a = ap.parse_args(rest)
            res = PT.check(_ro(), _ids(a.ids) or None, a.hours)
            print(json.dumps(res, indent=1, default=str) if a.json else PT.format_check(res))
        else:
            sys.exit('patches [list] | set VERSION --live ISO [--note T] | add VERSION [--title T] [--live ISO] | import PAGE.html | backfill | check [--ids A,B] [--hours N] [--json]')
        return
    if cmd == 'counterflags':   # T-61 (2026-12-16): counter metrics only over captures with the counter flags (shotokan/counterflags.py)
        from shotokan import store, counterflags as CF
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py counterflags backfill'); ap.add_argument('--set'); ap.add_argument('--workers', type=int, default=8)
            ap.add_argument('--no-backup', action='store_true'); a = ap.parse_args(rest)
            if not a.no_backup: print('backup:', store.backup_recent(db, 'counterflags-backfill'))
            print(CF.backfill(db, a.set, workers=a.workers))
        elif sub == 'table':
            con = store.connect(readonly=True); print(CF.table(con)); con.close()
        elif sub == 'lights':   # T-53: the counter-hit light confirm rates behind lethal_check.LONE_LIGHT_CH
            import lethal_check
            con = store.connect(readonly=True); print(lethal_check.counter_hit_light_table(con)); con.close()
        elif sub == 'lights-backfill':   # T-66 (2026-12-16): the per-player light-confirm counters lcf_* (written by the lethal step)
            import lethal_check
            ap = argparse.ArgumentParser(prog='cli.py counterflags lights-backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'lights-backfill'))
            print(lethal_check.backfill_light_confirms(db, a.set))
        else:
            sys.exit('counterflags backfill [--set KEY] [--workers N] [--no-backup] | table | lights | lights-backfill [--set KEY]')
        return
    if cmd == 'slides':   # 2026-12-16 (T-37): slide marks in frame_data and the slide counters (shotokan/slides.py)
        from shotokan import store, slides as SL
        db = store.default_db()
        if sub == 'mark':
            dry = '--dry' in rest
            m = SL.mark(dry=dry)
            print(f"{'would mark' if dry else 'marked'}: {sum(len(v) for v in m.values())} slide labels in {len(m)} frame_data files")
            for st, mv in sorted(SL.PENDING.items()):
                for k, why in mv.items(): print(f'  pending shog: {SL.char_name(st)} {k} ({why})')
        elif sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py slides backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'slides-backfill'))
            print(SL.backfill(db, a.set))
        elif sub == 'table':
            con = store.connect(readonly=True); print(SL.table(con)); con.close()
        else:
            sys.exit('slides mark [--dry] | backfill [--set KEY] | table')
        return
    if cmd == 'jumps':   # 2026-12-16 (T-56): arc specials as their own jump type, from the database (shotokan/jumptypes.py)
        from shotokan import store, jumptypes as JT
        db = store.default_db()
        if sub == 'retype':
            ap = argparse.ArgumentParser(prog='cli.py jumps retype'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'jumps-retype'))
            print(JT.backfill(db, a.set))
        elif sub == 'table':
            con = store.connect(readonly=True); print(JT.table(con)); con.close()
        elif sub == 'backfill':   # 2026-12-31 (T-321): the answer to each free jump, from the captures (shotokan/jumpanswers.py)
            from shotokan import jumpanswers as JA
            ap = argparse.ArgumentParser(prog='cli.py jumps backfill'); ap.add_argument('--set'); ap.add_argument('--sets'); ap.add_argument('--workers', type=int)
            ap.add_argument('--read', action='store_true', help='read the captures into the cache only: no lock, nothing written to sf6.db')
            ap.add_argument('--again', action='store_true', help='write sets already written from the same reading too')
            a = ap.parse_args(rest); only = _ids(a.sets) if a.sets else a.set
            if a.sets is not None and not only: sys.exit('--sets names no set')
            if a.read:
                print(JA.read(db, only, a.workers)); return
            print('backup:', store.backup_recent(db, 'jumps-backfill'))
            r = JA.write(db, only, a.workers, again=a.again)
            for w in ('skipped', 'unmatched', 'failed'): print(f"{w}: {len(r[w])}" + (' ' + ', '.join(r[w]) if r[w] else ''))
            print(f"{r['sets']} sets, {r['games']} games, {r['rows']} jumps written; {r['written_before']} sets were already done")
            if r['failed'] or r['unmatched'] or r['skipped']: sys.exit(1)   # T-329: sets left as they were, so `code finish` stops here; a full run has none
        elif sub in ('answers', 'fireballs'):
            from shotokan import jumpanswers as JA, focus as FO
            ap = argparse.ArgumentParser(prog=f'cli.py jumps {sub}'); ap.add_argument('--player'); ap.add_argument('--char'); ap.add_argument('--since'); ap.add_argument('--ranked', action='store_true')
            a = ap.parse_args(rest); con = store.connect(db, readonly=True)
            pid = FO.resolve_player(con, a.player) if a.player else None
            print((JA.table if sub == 'answers' else JA.fireball_table)(con, pid, a.char, a.since, a.ranked)); con.close()
        else:
            sys.exit('jumps retype [--set KEY] | table | backfill [--read] [--set KEY | --sets A,B] [--workers N] [--again] | answers | fireballs [--player CFN|NAME]')
        return
    if cmd == 'superjump':   # 2026-12-16: C. Viper's super jumps, DRIVE_RUSH in usage (shotokan/superjump.py)
        from shotokan import store, superjump as SJ
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py superjump backfill'); ap.add_argument('--workers', type=int); ap.add_argument('--steps')
            a = ap.parse_args(rest)
            steps = tuple(a.steps.split(',')) if a.steps else None
            if steps and set(steps) - set(SJ.STEPS): sys.exit(f'steps: {", ".join(SJ.STEPS)}')
            print('backup:', store.backup_recent(db, 'superjump-backfill'))
            for k, v in SJ.backfill(db, a.workers, steps).items(): print(f'{k}: {v}')
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py superjump show'); ap.add_argument('set_key'); ap.add_argument('--player'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(SJ.show(con, a.set_key, a.player)); con.close()
        elif sub == 'table':
            con = store.connect(readonly=True)
            import paths
            me = con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (paths.PLAYER_CFN,)).fetchone() if paths.PLAYER_CFN else None
            print(SJ.table(con, me[0] if me else None)); con.close()
        else:
            sys.exit('superjump backfill [--workers N] [--steps a,b] | show SET_KEY [--player NAME] | table')
        return
    if cmd == 'reanalyze':   # 2026-12-16: full re-analysis + re-ingest of every stored set (shotokan/reanalyze.py; T-51 / T-7)
        from shotokan import reanalyze as RA
        ap = argparse.ArgumentParser(prog='cli.py reanalyze'); ap.add_argument('--limit', type=int); ap.add_argument('--sets')
        ap.add_argument('--workers', type=int); ap.add_argument('--dry', action='store_true'); ap.add_argument('--resume', action='store_true')
        ap.add_argument('--post', action='store_true'); ap.add_argument('--skip-post', action='store_true')
        ap.add_argument('--max-errors', type=int); ap.add_argument('--strict', action='store_true'); ap.add_argument('--out'); ap.add_argument('--live', action='store_true')
        ap.add_argument('--steps')   # 2026-12-17: --post --steps spectra,archetypes
        ap.add_argument('--char')   # 2026-12-27 (T-265): every set with this character (T-306: or one of these, A,B), after a change to its move names
        a = ap.parse_args(argv[1:])
        if a.post and (a.dry or a.resume or a.limit or a.sets or a.skip_post):
            sys.exit('--post runs alone (with --live / --out DIR / --steps at most)')
        if a.steps and not a.post:
            sys.exit('--steps goes with --post')
        keys = _ids(a.sets) if a.sets else None
        if a.char:
            if a.post or a.resume or a.sets: sys.exit('--char goes with a new run, without --sets')
            from shotokan import store
            con = store.connect(readonly=True)
            keys = store.sets_with(con, a.char.split(',')); con.close()
            if not keys: sys.exit(f'no set with {a.char}')
        RA.main(sets=keys, limit=a.limit, dry=a.dry, workers=a.workers, resume=a.resume,
                post_only=a.post, skip_post=a.skip_post, max_errors=a.max_errors, out=a.out, live=a.live, strict=a.strict,
                steps=[x.strip() for x in a.steps.split(',') if x.strip()] if a.steps else None)
        return
    if cmd == 'reads':   # T-154 (2026-12-19): re-write the generated Quick reads of stored sets (shotokan/readsregen.py)
        from shotokan import readsregen as RR
        if sub != 'regen':
            sys.exit('reads regen [--sets KEY,...] [--dry]')
        ap = argparse.ArgumentParser(prog='cli.py reads regen'); ap.add_argument('--sets'); ap.add_argument('--dry', action='store_true')
        a = ap.parse_args(rest)
        res = RR.main(sets=_ids(a.sets) if a.sets else None, dry=a.dry)   # main() turns a lock refusal into 'refused: ...'
        print('\n'.join(RR.report(res)))
        if res.get('stopped'): sys.exit(3)   # T-223: a run that stopped early is no success (reanalyze.EXIT_STOPPED)
        return
    if cmd == 'roundstart':   # 2026-12-15: round starts (shotokan/roundstart.py): set_stats rs_*, from the database
        from shotokan import store, roundstart as RS
        db = store.default_db()
        if sub == 'backfill':
            ap = argparse.ArgumentParser(prog='cli.py roundstart backfill'); ap.add_argument('--set'); a = ap.parse_args(rest)
            print('backup:', store.backup_recent(db, 'roundstart-backfill'))
            print(RS.backfill(db, a.set))
        elif sub == 'show':
            ap = argparse.ArgumentParser(prog='cli.py roundstart show'); ap.add_argument('set_key'); ap.add_argument('--player'); a = ap.parse_args(rest)
            con = store.connect(readonly=True); print(RS.show(con, a.set_key, a.player)); con.close()
        else:
            sys.exit('roundstart backfill [--set KEY] | show SET_KEY [--player NAME|CFN]')
        return
    if cmd == 'manual':   # 2026-12-15: the site manual (shotokan/manual.py)
        from shotokan import manual as MN
        try:
            if sub == 'check':
                sys.exit(1 if MN.check() else 0)
            elif sub == 'build':
                ap = argparse.ArgumentParser(prog='cli.py manual build'); ap.add_argument('--note'); ap.add_argument('--milestone')
                ap.add_argument('--dry', action='store_true'); a = ap.parse_args(rest)
                MN.build(a.dry, a.note, a.milestone)
            elif sub == 'status':
                print(MN.status())
            elif sub == 'tag' and len(rest) >= 1:
                print(MN.tag(rest[0], ' '.join(rest[1:])))
            elif sub == 'restore' and rest:
                print('added %d versions, %d blobs' % MN.restore(rest[0]))
            else:
                sys.exit('manual check | build [--note T] [--milestone T] [--dry] | status | tag DATE TEXT | restore SNAPSHOT.db')
        except MN.Leak as e:
            sys.exit(str(e))
        return
    if cmd == 'publish':
        if any(x in ('-h', '--help') for x in [sub] + rest) or sub == 'help':   # before anything runs (2026-12-24)
            print(PUBLISH_USAGE); return
        if sub == 'hold':   # T-223: set by code finish, cleared by it when every step ran
            from shotokan import publishhold as PH
            if rest and (rest[0] != '--clear' or len(rest) > 2):
                sys.exit(f"publish hold doesn't know {' '.join(rest)}; nothing was done\n\n{PUBLISH_USAGE}")
            if not rest:
                print(PH.text(paths.DB) or 'no publish hold'); return
            gone = PH.clear(rest[1] if len(rest) > 1 else None, paths.DB)
            print('cleared: ' + ', '.join(gone) if gone else 'nothing to clear'); print('still held: ' + PH.text(paths.DB) if PH.read(paths.DB) else 'publishing is free')
            return
        known = {'auto': {'--check', '--force', '--combos'}, 'prune': {'--dry'}}.get(sub)
        if known is not None and set(rest) - known:   # a mistyped --check or --dry must not start the real thing
            sys.exit(f"publish {sub} doesn't know {' '.join(sorted(set(rest) - known))}; nothing was done\n\n{PUBLISH_USAGE}")
        from shotokan import publishing as P   # 2026-12-15: the pre-build steps, the hourly run and build retention live there
        if sub == 'auto':   # hourly data-only publish (tools\batch\publish_auto.ps1 via Task Scheduler)
            sys.exit(P.auto(force='--force' in rest, combos='--combos' in rest, check='--check' in rest))
        if sub == 'prune':  # local build retention in publish\out (newest 3 + newest per day for 7 days)
            keep, drop, lines = P.prune_report(apply='--dry' not in rest)
            print('\n'.join(lines))
            for f in keep: print('  keep  ', os.path.basename(f))
            if '--dry' in rest:
                for f in drop: print('  delete', os.path.basename(f))
            return
        web = paths.WEB
        a = ([sub] if sub else []) + rest
        from shotokan import codegate as CG   # T-83: a manual publish of unapproved code warns and needs --force
        gate = CG.short(CG.status())
        if gate:
            print(f'WARNING: {gate}')
            if '--force' not in a:
                sys.exit('refused: land or approve the code first (py tools\\cli.py code status), or rerun with --force')
        from shotokan import publishhold as PH   # T-223: sf6.db may be half updated
        held = PH.text(paths.DB)
        if held:
            print(f'WARNING: publish hold: {held}')
            if '--force' not in a:
                sys.exit('refused: finish that run first (or py tools\\cli.py publish hold --clear), or rerun with --force')
        from shotokan import globalsteps as GS   # T-245: a batch's sets are in, its once-per-batch tables aren't rebuilt yet
        due = GS.text(paths.DB)
        if due:
            print(f'WARNING: {due}')
            if '--force' not in a:
                sys.exit('refused: wait for that run, or py tools\\cli.py queue finish; or rerun with --force')
        a = [x for x in a if x != '--force']
        if not any(x in a for x in ('--upload', '--target', '--dry-run')):
            a.append('--dry-run')
        if '--config' not in a:
            a += ['--config', P.CONFIG]
        fp = None
        import contextlib
        snap = contextlib.nullcontext(None)
        if '--source' not in a and '--upload' not in a:
            from shotokan import manual as MN
            try: P.prepare()   # metric_defs, backup + build retention, capture queue sync, the manual (a leak stops the publish)
            except MN.Leak as e: sys.exit(str(e))
            fp = P.fingerprint()   # what this build is made from: an upload of it tells the hourly run the site has this data
            snap = P.snapshot_copy(paths.DB)   # T-150 Q6: the build reads a VACUUM INTO copy (temp folder, deleted after), no lock
        with snap as src:
            if src: a += ['--source', src]
            proc = subprocess.Popen([sys.executable, P.PUBLISH_PY] + a, env=P._env(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                    encoding='utf-8', errors='replace')
            out = []
            for line in proc.stdout:
                print(line, end=''); out.append(line)
            code = proc.wait()
        built = P._built_path(''.join(out))
        if code == 0 and fp and built:
            P.record_build(built, fp)
        if code == 0 and '--upload' in a and '--target' in a and 'live: ' in ''.join(out):
            P.record_upload(a[a.index('--upload') + 1])
        sys.exit(code)
    sys.exit(__doc__)


if __name__ == '__main__':
    main()
