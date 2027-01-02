-- SHOTOKAN history database (sf6.db): the canonical schema. Generated from the live database on 2026-12-10,
-- then maintained by hand. Changes to an existing database go in migrations/NNNN_*.sql|py (see docs/data-model.md).
-- Every table belongs to one layer (shotokan/store/layers.py); the layer says who writes it and whether it can be rebuilt.

-- ===== meta: the database describing itself (written by store.ensure from layers.py and metrics.py)

CREATE TABLE IF NOT EXISTS schema_tables (    -- every table's layer, writer and rebuild source (shotokan/store/layers.py)
  name TEXT PRIMARY KEY, layer TEXT NOT NULL, written_by TEXT, rebuild_from TEXT, description TEXT);

CREATE TABLE IF NOT EXISTS metric_defs (      -- every metric shown anywhere: one definition (shotokan/metrics.py)
  key TEXT PRIMARY KEY, label TEXT NOT NULL, grp TEXT, kind TEXT NOT NULL,  -- kind: count | rate | ratio | gap | share | base | value
  num TEXT, den TEXT,                         -- stored set_stats metric(s): num alone for count/value/share, num/den for rate
  per TEXT,                                   -- count scaling: 'round' | 'game' | 'set' | NULL (rates and shares are pooled)
  better TEXT,                                -- 'higher' | 'lower' | NULL
  meaning TEXT, since TEXT,
  aliases TEXT,                               -- older keys for the same metric, comma-separated (pages keep their API keys)
  internal INTEGER DEFAULT 0,                 -- 1: metrics.INTERNAL (kept, left out of what readers see; the site and MCP read it, T-181)
  num2 TEXT, den2 TEXT,                       -- kind gap (T-313, 2026-12-31): the rate num / den minus the rate num2 / den2; a rate with den2 alone needs min_n of it too
  min_n INTEGER);                             -- no value under this many in den (and den2); NULL: always one

-- ===== identity: players, names and flags

CREATE TABLE IF NOT EXISTS player_flags (
  player_id INTEGER REFERENCES players, flag TEXT, note TEXT, added TEXT, PRIMARY KEY (player_id, flag));

CREATE TABLE IF NOT EXISTS player_names (
  player_id INTEGER REFERENCES players, name TEXT, first_seen TEXT, last_seen TEXT, PRIMARY KEY (player_id, name));

CREATE TABLE IF NOT EXISTS players (
  player_id INTEGER PRIMARY KEY, cfn_id TEXT UNIQUE, name TEXT NOT NULL, first_seen TEXT, last_seen TEXT);

CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);

CREATE TABLE IF NOT EXISTS player_phase_mr (  -- Buckler's recent and highest MR per ranked phase and character (T-190, 2026-12-23; shotokan/phasemr.py)
  cfn_id TEXT NOT NULL,                       -- the player (Rule 7: the CFN ID is the identity; a player not in sf6.db yet is kept too)
  phase INTEGER NOT NULL,                     -- Buckler's season id (Phase 14 = 14)
  character TEXT NOT NULL,                    -- sf6.db's character name (phasemr.CHAR_NAMES from Buckler's character_tool_name)
  player_id INTEGER,                          -- players.player_id when the CFN ID was in sf6.db at the pull
  buckler_char TEXT,                          -- Buckler's character_tool_name (e.g. 'gouki' for Akuma)
  recent_mr INTEGER,                          -- leagueinfo: MR at the end of the phase (at the pull, for the current phase); NULL below Master
  recent_lp INTEGER,                          -- leagueinfo: LP then (NULL when the character wasn't ranked that phase)
  recent_league_rank INTEGER,                 -- leagueinfo: Buckler's league rank id (36 = Master in the answers seen)
  recent_ranking INTEGER,                     -- leagueinfo: MR ranking then (NULL below Master)
  master_league INTEGER,                      -- leagueinfo: master_league as Buckler sends it (NULL below Master)
  highest_mr INTEGER,                         -- highest/master_rating_info: the highest MR in the phase; NULL below Master
  highest_ranking INTEGER,                    -- its MR ranking
  highest_master_league INTEGER,              -- its master_league
  fetched_at TEXT,                            -- local time of the pull (a blind prediction reads only rows pulled before the set: phasemr.for_prediction)
  PRIMARY KEY (cfn_id, phase, character));
CREATE INDEX IF NOT EXISTS ix_player_phase_mr_player ON player_phase_mr(player_id);

CREATE TABLE IF NOT EXISTS phase_mr_pulls (   -- every phase MR pull per player and phase, and the queue of pulls to make (T-190)
  cfn_id TEXT NOT NULL, phase INTEGER NOT NULL,
  status TEXT DEFAULT 'queued',               -- queued | done | failed
  queued_at TEXT, queued_by TEXT,             -- queued_by: the set_key (ingest step phasemr), 'notable', 'all' or 'cli'
  fetched_at TEXT,                            -- the last pull (done) or attempt (failed)
  characters INTEGER,                         -- rows the last done pull wrote (0: no character ranked that phase)
  tries INTEGER DEFAULT 0, error TEXT,        -- pulls made; the last failure's message
  PRIMARY KEY (cfn_id, phase));
CREATE INDEX IF NOT EXISTS ix_phase_mr_pulls_status ON phase_mr_pulls(status, queued_at);

-- ===== record: what was played: sets and games

CREATE TABLE IF NOT EXISTS captures (         -- every capture file and where it came from (2026-12-10, multi-machine intake)
  replay_id TEXT PRIMARY KEY, path TEXT,      -- path relative to replays\ (e.g. ABC123XYZ.json.gz)
  sha256 TEXT, bytes INTEGER,                 -- of the uncompressed capture JSON
  machine TEXT,                               -- the PC that recorded it (sidecar "machine")
  recorded_at TEXT,                           -- ISO time the capture was written
  uploaded_at TEXT,                           -- Buckler upload time ('YYYY-MM-DD HH:MM'), the played time when known
  played_order INTEGER,                       -- order within its source when no time is known (1 = played first)
  battle_type INTEGER,                        -- 1 ranked, 2 casual, 3 battle hub, 4 custom room
  source TEXT,                                -- ids file, zip or bundle it came from
  bundle_id TEXT, capture_version TEXT, video TEXT,
  imported_at TEXT, note TEXT);
CREATE INDEX IF NOT EXISTS ix_captures_bundle ON captures(bundle_id);
CREATE TABLE IF NOT EXISTS capture_queue (   -- replays wanted for capture, from IDs files (2026-12-11; cli.py wanted)
  replay_id TEXT PRIMARY KEY,
  list TEXT,                                  -- the IDs file it came from (file name)
  pos INTEGER,                                -- position in that file (record order)
  player TEXT,                                -- whose battle log the list is (most common name in the file)
  uploaded_at TEXT, battle_type TEXT,         -- from the IDs file comment ('YYYY-MM-DD HH:MM', ranked / casual ...)
  note TEXT,                                  -- the IDs file comment (players and characters; never results)
  priority INTEGER DEFAULT 5,                 -- lower is sooner
  status TEXT DEFAULT 'wanted',               -- wanted | recorded | failed | expired | dropped
  attempts INTEGER DEFAULT 0, last_error TEXT,  -- failed recorder attempts (batch_record.log)
  added_at TEXT, updated_at TEXT);
CREATE INDEX IF NOT EXISTS ix_capture_queue_status ON capture_queue(status, priority, list, pos);
CREATE TABLE IF NOT EXISTS review_lists (     -- replay lists approved for automatic Quick reviews (T-244, 2026-12-26; intake/review_lists.py, cli.py review-lists)
  list TEXT PRIMARY KEY,                      -- the IDs file's name
  note TEXT NOT NULL,                         -- the approval: who said yes, when, ticket
  focus TEXT, focus_char TEXT,                -- the players to review (CFN IDs, comma separated), or whoever plays this character
  status TEXT NOT NULL DEFAULT 'approved',    -- approved | held | done | cancelled; only 'approved' starts a review
  why TEXT,                                   -- why it is held
  released INTEGER DEFAULT 0,                 -- 1: review also the sets with a missing game (review-lists release)
  run_dir TEXT, run_started TEXT,             -- the last run's folder; run_started is empty again when the run was closed
  approved_at TEXT, updated_at TEXT);
CREATE TABLE IF NOT EXISTS review_list_ids (  -- the games of an approved list, from its IDs file (T-244); never results
  list TEXT, replay_id TEXT, pos INTEGER,     -- pos: position in the file
  uploaded_at TEXT, battle_type TEXT,         -- Buckler time ('YYYY-MM-DD HH:MM') and type
  note TEXT,                                  -- the file's comment (players and characters)
  left_out TEXT,                              -- why no automatic review takes it: own | nofocus | hand
  PRIMARY KEY (list, replay_id));
CREATE INDEX IF NOT EXISTS ix_review_list_ids_replay ON review_list_ids(replay_id);

CREATE TABLE IF NOT EXISTS patches (          -- SF6 patches (T-65, 2026-12-16; shotokan/patches.py, cli.py patches): games.patch comes from these
  version TEXT PRIMARY KEY,                   -- Buckler's battle_change version id (e.g. '20261217'; '202506' for month-only versions)
  title TEXT,                                 -- e.g. '12.17.2026 update'
  version_date TEXT,                          -- the date in the version id (YYYY-MM-DD; the 1st for a month-only id)
  go_live_utc TEXT,                           -- when it went live, UTC ('YYYY-MM-DDTHH:MM:SSZ'): games from then on are on it
  approx INTEGER DEFAULT 1,                   -- 1: the default (version date at 02:00 UTC), not a known time; 0: set by hand
  note TEXT,                                  -- where the go-live came from
  source TEXT,                                -- seed | page (patches import) | hand (patches set / add)
  updated_at TEXT);

CREATE TABLE IF NOT EXISTS dashboard_sets (   -- stable "Set N" numbering per dashboard
  dashboard TEXT, set_key TEXT, set_no INTEGER, PRIMARY KEY (dashboard, set_key));

CREATE TABLE IF NOT EXISTS games (
  replay_id TEXT PRIMARY KEY, set_key TEXT REFERENCES sets ON DELETE CASCADE, game_no INTEGER, played_time TEXT,
  p1_player_id INTEGER REFERENCES players, p2_player_id INTEGER REFERENCES players, p1_char TEXT, p2_char TEXT,
  p1_control INTEGER, p2_control INTEGER, p1_mr INTEGER, p2_mr INTEGER,
  winner_player_id INTEGER REFERENCES players, round_score TEXT, round_winners TEXT, capture_file TEXT,
  p1_lp INTEGER, p2_lp INTEGER, p1_rank TEXT, p2_rank TEXT, p1_mr_change INTEGER, p2_mr_change INTEGER, mr_change_source TEXT, battle_version INTEGER,
  patch TEXT,                                 -- the SF6 patch it was played on (patches.version; T-65, 2026-12-16), from patch_source's time
  patch_source TEXT);                         -- the time the tag came from: uploaded_at | queue_uploaded_at | played_time | recorded_at | played_date
CREATE INDEX IF NOT EXISTS ix_games_set ON games(set_key);

CREATE TABLE IF NOT EXISTS sets (
  set_key TEXT PRIMARY KEY, played_date TEXT, ranked INTEGER, format TEXT, review TEXT,
  focus_player_id INTEGER REFERENCES players, opp_player_id INTEGER REFERENCES players,
  focus_char TEXT, opp_char TEXT, focus_games INTEGER, opp_games INTEGER, winner_player_id INTEGER REFERENCES players,
  focus_mr_start INTEGER, games_missing INTEGER DEFAULT 0, note TEXT, dashboard TEXT, analyzer TEXT, ingested_at TEXT, opp_mr_start INTEGER, focus_mr_end INTEGER, opp_mr_end INTEGER, reviewed_at TEXT, excluded TEXT,
  patch TEXT,                                 -- its games' patch (T-65); 'mixed' if they differ (cli.py patches check lists those)
  code_version TEXT);                         -- the code that ingested it (T-84): the approved code fingerprint, or 'unapproved:<fingerprint>'; NULL before T-84
CREATE INDEX IF NOT EXISTS ix_sets_chars ON sets(focus_char, opp_char);
CREATE INDEX IF NOT EXISTS ix_sets_opp ON sets(opp_player_id);

-- ===== review: hand-written and blind data; not rebuildable, never drop

CREATE TABLE IF NOT EXISTS matchup_notes (        -- scope 'character' (my_char vs opp_char) or 'player' (me vs opp_player)
  note_id INTEGER PRIMARY KEY, scope TEXT, my_char TEXT, opp_char TEXT, opp_player_id INTEGER, kind TEXT, note TEXT,
  seen_in TEXT, status TEXT, created TEXT, updated TEXT);

CREATE TABLE IF NOT EXISTS player_archetype_override (player_id INTEGER, character TEXT, archetype TEXT, reason TEXT, added TEXT,
  PRIMARY KEY (player_id, character));

CREATE TABLE IF NOT EXISTS predictions (          -- blind pre-set predictions, stored before the analyzer runs (sf6db.py predict)
  prediction_id INTEGER PRIMARY KEY, replay_ids TEXT NOT NULL UNIQUE, set_key TEXT, written_at TEXT NOT NULL, stored_at TEXT NOT NULL,
  manifest TEXT, body TEXT NOT NULL, grade TEXT, graded_at TEXT);

CREATE TABLE IF NOT EXISTS review_docs (      -- hand-written Full-review content per set and dashboard dataset (kept across re-ingests)
  set_key TEXT, dataset TEXT, rows TEXT, updated TEXT, PRIMARY KEY (set_key, dataset));

-- ===== facts: what the analyzer saw in each capture; rebuilt from replays\

CREATE TABLE IF NOT EXISTS capture_extras_done (replay_id TEXT PRIMARY KEY, version INTEGER, presses INTEGER, rushes INTEGER, done_at TEXT,
  labels TEXT);   -- T-140 (2026-12-18): both characters' label signatures (shared_core_analyze.label_signature); another or NULL = redo

CREATE TABLE IF NOT EXISTS combo_routes (   -- 2026-11-30: one row per combo (hits row): the route in shog's notation (DR / DRC), resources and life around it
  hit_id INTEGER PRIMARY KEY REFERENCES hits ON DELETE CASCADE, set_key TEXT, replay_id TEXT, attacker_id INTEGER, attacker_char TEXT,
  route TEXT, drive_before REAL, super_before REAL, victim_hp_before INTEGER, victim_hp_after INTEGER, killed INTEGER, corner_dist_start REAL, dist_start REAL, stocks_before INTEGER, attacker_hp_before INTEGER, back_dist_start REAL, back_dist_end REAL, carry REAL, side_switch INTEGER, install INTEGER, stun INTEGER,
  kill_rush_frame INTEGER, kill_rush_height REAL);   -- T-265 (2026-12-27), Ed only: frames of Kill Rush before the combo's first Kill Switch that hit
CREATE INDEX IF NOT EXISTS ix_combo_routes_set ON combo_routes(set_key);
  -- (11 / 12 Break, 13+ Chaser) and the opponent's height in capture units at the hit before the rush (0 = grounded); comboroutes.kill_rush
CREATE INDEX IF NOT EXISTS ix_routes_char ON combo_routes(attacker_char);

CREATE TABLE IF NOT EXISTS corner_time (
  set_key TEXT, replay_id TEXT, round INTEGER, player_id INTEGER,
  active_frames INTEGER, cornered_frames INTEGER, cornered_entries INTEGER, longest_cornered INTEGER,
  PRIMARY KEY (replay_id, round, player_id));

CREATE TABLE IF NOT EXISTS events (
  event_id INTEGER PRIMARY KEY, set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  player_id INTEGER, type TEXT, note TEXT);
CREATE INDEX IF NOT EXISTS ix_events_set ON events(set_key);

CREATE TABLE IF NOT EXISTS fireball_rushes (set_key TEXT, replay_id TEXT, player_id INTEGER, character TEXT, kind TEXT, round INTEGER, round_timer INTEGER,
  fireball TEXT, od INTEGER, state TEXT, follow TEXT, follow_move TEXT, contact TEXT, guard TEXT, mix TEXT, mix_move TEXT, mix_result TEXT,
  dealt INTEGER, taken INTEGER, net INTEGER, first TEXT, drive_bars REAL, won_round INTEGER);
CREATE INDEX IF NOT EXISTS fireball_rushes_pk ON fireball_rushes (player_id, set_key);
CREATE INDEX IF NOT EXISTS fireball_rushes_rid ON fireball_rushes (replay_id);

CREATE TABLE IF NOT EXISTS hits (
  hit_id INTEGER PRIMARY KEY, set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  attacker_id INTEGER, victim_id INTEGER, attacker_char TEXT, victim_char TEXT, damage INTEGER, starter TEXT, hits_in_combo INTEGER,
  hit_kind TEXT, anti_air INTEGER, situation TEXT, lens TEXT, victim_state TEXT, victim_move TEXT, note TEXT,
  drive_spent REAL, super_spent REAL, drive_gained REAL, drive_damage REAL, knockdown TEXT, kd_adv INTEGER, corner_dist REAL, victim_drive_after REAL, recoverable INTEGER, white_cashed INTEGER,
  kd_busy INTEGER,         -- T-266 (2026-12-27): 1 = out of the last hit the attacker went into another move that kept them busy (a cancel, a follow-up): kd_adv is what they had,
                           -- not the combo's own number, and per-move / per-route values leave the row out; 0; NULL without kd_adv
  starter_guard TEXT);   -- T-173 (2026-12-22): how the starter must be blocked: low / mid / overhead / throw / none / unblockable (the first hit's;
  -- shotokan/guard.py from frame_data `guard`, FAT atkLvl; jump-ins read overhead, guard.is_jump tells them apart); NULL when the starter isn't matched. Ingest step `guard`
CREATE INDEX IF NOT EXISTS ix_hits_set ON hits(set_key);
CREATE INDEX IF NOT EXISTS ix_hits_victim ON hits(victim_id, lens);

CREATE TABLE IF NOT EXISTS jump_ins (             -- forward / neutral jumps at the defender, how they ended, and whether the defender was free to anti-air
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, jumper_id INTEGER, defender_id INTEGER,
  direction TEXT, jump_attack TEXT, result TEXT, defender_free INTEGER, pressed TEXT, anti_air_with TEXT, opened INTEGER, distance REAL, land_distance REAL,
  context TEXT, context_gap INTEGER, context_side TEXT,   -- what came right before the jump, frame-exact (2026-12-15; shared_core_antiair.jump_context):
  -- out_of_pressure / own_pressure / knockdown / throw / neutral; gap = jump start - the frame out of that state (negative = still in it); side = jumper / defender / both
  jump_type TEXT, cancel_from TEXT,   -- 2026-12-16: 'jump', 'super jump' (C. Viper's High Jump) or 'arc special' (T-56: shared_core_antiair.ARC_SPECIALS, e.g. Sumo Smash, Devil Reverse, Burn Kick; left out of the default jump-in counters); cancel_from = the move a super jump was cancelled from
  -- (a super jump cancel, SJC), NULL for a super jump from neutral; jump-in counters leave super jump cancels out
  answer TEXT, answer_move TEXT, aa_special INTEGER,   -- T-321 (2026-12-31): what a defender who was free did about the jump (shared_core_antiair.answer_of): stopped / stopped early / parried /
  -- anti-air lost / misinput / throw / other button / late / no move / moved / none (throw and late since T-326); NULL for a busy defender and for rows from before. answer_move = the move that came out. aa_special = they went for
  -- their anti-air special: 1 / 0, NULL when it can't be read (Modern controls, characters without a readable motion, a quarter circle where the motion is 623)
  after_whiff TEXT,   -- T-321: splits context neutral: 'defender' / 'jumper' = that player's ground normal whiffed and was still out or had ended at most 30 frames before the jump; NULL = neither
  frames_left INTEGER,   -- T-326 (2027-01-01): the defender's own ground normal or throw was out at the jump's start: frames from being free of it to the jump's usual arrival (negative = still in it); NULL = not in one, or not readable
  dp_input INTEGER,      -- T-326: frames the 623 special that answered the jump took to input, first direction to button, both counted; NULL = none, or begun out of a walk or a crouch
  -- T-329 (2027-01-01): result 'fireball' = the defender's fireball hit the jumper: not an anti-air, and defender_free 0 without being busy (nothing left to answer)
  fireball_situation TEXT,   -- the jump started with a fireball of the defender's on its way: neutral (one fireball) / trap (the jumper had blocked one, this is the next) / other; NULL = none
  fireball_move TEXT, fireball_left INTEGER,   -- that fireball, and the frames from being free of its throw (as seen) to the jump's usual arrival (0 or fewer = no time); apart from frames_left
  fireball_hit INTEGER);     -- 1 = the jumper was hit by a fireball of the defender's (also one thrown after the jump started), 0 = not by the one in fireball_move, NULL = no fireball
CREATE INDEX IF NOT EXISTS ix_jump_ins_set ON jump_ins(set_key);

CREATE TABLE IF NOT EXISTS lethal_chances (
  hit_id INTEGER PRIMARY KEY REFERENCES hits ON DELETE CASCADE, set_key TEXT, replay_id TEXT, attacker_id INTEGER, victim_id INTEGER,
  round INTEGER, round_timer INTEGER, starter TEXT, hit_kind TEXT, victim_hp INTEGER, drive_before REAL, super_before REAL, position TEXT,
  converted INTEGER, damage INTEGER, route_taken TEXT, lethal_route TEXT, lethal_route_damage INTEGER, confidence TEXT, lethal_route_oki INTEGER, miss_kind TEXT,
  super_unspent INTEGER,    -- missed lethal whose killing route spends a super while the route taken spent none (2026-12-13)
  route_patch TEXT,         -- missed lethal: the patch the suggested route's numbers come from (its newest patch at or before the game's; T-105, combo_library.route_view)
  route_stale INTEGER);     -- missed lethal: 1 = the route was last seen before the game's patch ("not seen since the patch": might have changed), 0 = seen on it, NULL = untagged game or no patch data

CREATE TABLE IF NOT EXISTS parries (              -- each Drive Parry: cost, hits parried, Drive regained, perfect, what happened next
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, player_id INTEGER,
  frames INTEGER, drive_before REAL, cost REAL, hits_parried INTEGER, regained REAL, net REAL, perfect INTEGER, next TEXT);
CREATE INDEX IF NOT EXISTS ix_parries_set ON parries(set_key);

CREATE TABLE IF NOT EXISTS press_outcomes (set_key TEXT, replay_id TEXT, player_id INTEGER, character TEXT, round INTEGER, round_timer INTEGER,
  ctx TEXT, move TEXT, opp TEXT, dist REAL, outcome TEXT, damage INTEGER,
  install INTEGER);   -- 1: the player's install was running (shotokan/install.py, 2026-12-16); 0; NULL = capture not read
CREATE INDEX IF NOT EXISTS ix_press_outcomes_set ON press_outcomes(set_key);
CREATE INDEX IF NOT EXISTS press_outcomes_pk ON press_outcomes (player_id, set_key);
CREATE INDEX IF NOT EXISTS press_outcomes_rid ON press_outcomes (replay_id);

CREATE TABLE IF NOT EXISTS punish_windows (       -- defender left blockstun with the attacker still recovering by 5+ frames
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, defender_id INTEGER, attacker_id INTEGER,
  move TEXT, adv INTEGER, distance REAL, range TEXT, result TEXT, action TEXT, wiki_adv INTEGER, check_note TEXT,
  -- 2026-12-16 (punish starter chosen vs best available; shotokan\punish.py). From the capture (analyzer / cli.py punish backfill):
  attacker_char TEXT, defender_char TEXT,   -- whose move was blocked (attacker) and who punished (defender): "Ryu 3HP (-18)", "Cammy 2HP"
  adv_src TEXT,       -- where adv came from: 'recovery' (the attacker was seen recovering), 'margin' (punished: margin_frame - action_frame on the move's last part), NULL
  reach_dist TEXT,    -- JSON list: per frame from the window start, centre distance defender (where they stood) -> attacker (units; NULL = attacker airborne); up to the hit when punished
  punish_hit_id INTEGER,   -- the hits row that punished it (frame-exact: its first hit is the frame the attacker was hit)
  punish_starter TEXT, punish_damage INTEGER,   -- that combo's starter and damage
  -- from the database by the ingest step 'punish' (cli.py punish rescore): the best starter the punisher had
  adv_used INTEGER,   -- adv, else wiki_adv; NULL = unknown
  adv_band TEXT,      -- '4-6', '7-10', '11+' (|adv_used|); NULL when unknown or under 4
  best_starter TEXT, best_route TEXT, best_damage INTEGER,   -- highest-value library route the punisher could start (startup <= |adv|, reaches, resources they had)
  best_meterless_starter TEXT, best_meterless_damage INTEGER,   -- the same with no Drive and no super
  used_damage INTEGER,   -- the best library route value from the starter actually used (same resources), NULL when the library hasn't that starter
  damage_gap INTEGER,    -- max(0, best_damage - punish_damage) on judged punishes
  starter_verdict TEXT,  -- optimal / suboptimal / unknown (punished windows only)
  verdict_note TEXT,     -- why unknown, or what decided it
  -- T-106 (2026-12-18, moving first): from the capture, and the punish step's reach check stand-still / after walking, dashing or Drive Rushing in
  defender_drive INTEGER,   -- the defender's Drive gauge on the first free frame (1 bar = 10,000; 0 in burnout); a raw Drive Rush in needs a bar. NULL = not read (before T-106)
  reach_still TEXT,         -- punish.window_reach: 'yes' / 'no' / 'unknown', from where the defender stood (the stand-still counters)
  reach_moving TEXT);       -- the same after moving first (walk, forward dash, raw Drive Rush with a bar; shotokan/approach.py): the _mv counters
CREATE INDEX IF NOT EXISTS ix_punish_windows_set ON punish_windows(set_key);

CREATE TABLE IF NOT EXISTS resources (            -- Drive / super spent per player per round, by category (bars; 1 bar = 10,000)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, player_id INTEGER,
  drive_rush REAL, drive_parry REAL, drive_impact REAL, drive_reversal REAL, od_specials REAL, drive_other REAL, drive_total REAL,
  super_bars REAL, supers TEXT, burnouts INTEGER, drive_end REAL, super_end REAL,
  gain_hit REAL, gain_block REAL, parry_regain REAL, loss_block REAL, loss_hit REAL, loss_hit_drive_impact REAL, loss_hit_punish_counter REAL, drive_rush_cancel REAL,
  drive_super_jump REAL,   -- 2026-12-16: C. Viper's High Jump (super jump, 1 bar; in drive_other before); her 1-bar follow-ups moved to od_specials
  PRIMARY KEY (replay_id, round, player_id));
CREATE INDEX IF NOT EXISTS ix_resources_set ON resources(set_key);

CREATE TABLE IF NOT EXISTS timings (
  timing_id INTEGER PRIMARY KEY, set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  player_id INTEGER, event TEXT, action TEXT, frames_until INTEGER,
  recovery INTEGER,        -- backdash ('dash: BAS_DASH_B', 2026-12-16): first frame it can act (capture margin_frame)
  throw_inv INTEGER,       -- backdash: frames from its start with the capture's throw_invuln counter above 0 (carried over from a wake-up / blockstun)
  air_delay INTEGER);      -- wake-up air option ('air: <Character> <move>', 2026-12-16): frames from leaving the ground to the air special
CREATE INDEX IF NOT EXISTS ix_timings_set ON timings(set_key);

CREATE TABLE IF NOT EXISTS usage (            -- move usage per game and player, from the analyzer report
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, player_id INTEGER, move TEXT, n INTEGER,
  PRIMARY KEY (replay_id, player_id, move));
CREATE INDEX IF NOT EXISTS ix_usage_set ON usage(set_key);

CREATE TABLE IF NOT EXISTS doll_setups (          -- Blanka-chan dolls (2026-12-12, shared_core_doll.py): where each went out, what both players did, the outcome
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, owner_id INTEGER, opponent_id INTEGER,
  placed_on TEXT, trigger TEXT, doll_end TEXT, opp_wake TEXT, owner_next TEXT, result TEXT, damage INTEGER, damage_taken INTEGER, frames INTEGER, strength TEXT, actions TEXT);
CREATE INDEX IF NOT EXISTS ix_doll_setups_set ON doll_setups(set_key);
CREATE TABLE IF NOT EXISTS projectiles (          -- every projectile / object from the capture's projectile log (2026-12-13, shared_core_projectiles.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, owner_id INTEGER, opponent_id INTEGER,
  move TEXT,          -- the throwing move's label (the owner's action when the object appeared)
  action_id INTEGER,  -- the game's action ID of that move (mMasterActId; key of frame_data\projectile_speeds.json)
  kind TEXT,          -- fireball (moves across the screen), object (placed or attached), super, unknown (from projectile_speeds.json)
  situation TEXT,     -- the defender when it appeared: neutral, combo (hitstun / thrown), blockstring, oki (knocked down / getting up)
  spawn_distance REAL,     -- centre to centre when it appeared, capture units (squares = units / 2)
  frames INTEGER,     -- from appearing to contact (or to its end when it touched nothing)
  outcome TEXT,       -- hit, blocked, parried, absorbed (Drive Impact / armor), clashed (with a projectile), jumped (defender airborne as it passed), whiffed
  contact_code INTEGER,    -- the object's hit_st on the contact frame (raw)
  contact_distance REAL,   -- from where the thrower stood when it appeared to the defender at contact, units
  defender_action TEXT,    -- first response from the throwing move's start: jump forward / neutral / back, drive impact, parry, drive rush, projectile, special, super, button, throw, dash forward / back, else walk forward / walk back / stayed (neutral) or none (not free)
  react_frames INTEGER,    -- frames from the object appearing to that response (negative: on the throwing move's startup)
  react_gap REAL,     -- estimated distance the object still had to travel to reach the defender at that response, units (fitted flight only)
  owner_next TEXT,    -- the thrower's first action after the throwing move, before contact (60 frames at most): drive rush, walk forward, projectile, button, jump ..., got hit, stayed
  first_hit TEXT,     -- who lost health first (outside blockstun) in the 2 s after it appeared: owner (the thrower hit), opponent, NULL
  reward INTEGER,     -- the thrower's net damage over those 2 s (dealt minus taken, chip included)
  speed REAL,         -- units per frame: measured (capture v3.7) or fitted
  flight TEXT,        -- measured, estimated (fit within 0.4 units), NULL
  perfect_parry INTEGER,   -- 1 when the parry was a perfect parry (contact_code 0x00400000, 2026-12-14), 0 for any other contact, NULL without contact
  block_adv INTEGER,       -- T-329 (2027-01-01): blocked fireballs thrown from the ground: frames from the thrower being free to the defender leaving blockstun, as seen; NULL in burnout or when it can't be read
  next_delay INTEGER);     -- T-329: frames from the thrower being free to the start of their next fireball, at most 60; NULL = none that soon
CREATE INDEX IF NOT EXISTS ix_projectiles_set ON projectiles(set_key);
CREATE TABLE IF NOT EXISTS oki_strings (          -- the attacker's whole string on the defender's wake-up, press by press (2026-12-13, shared_core_turns.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, attacker_id INTEGER, defender_id INTEGER,
  string_no INTEGER, idx INTEGER, move TEXT, startup INTEGER, wiki_adv INTEGER, measured_adv INTEGER,
  kind TEXT,          -- against the press before: first press (the string's first real press; 'meaty' until T-167, 2026-12-21, whatever its timing), blockstring, frame trap (gap <= 0), gapped, throw, unknown startup, frame kill, approach; can (a Kimberly spray can thrown before the string that landed in it, its own row; T-136)
  gap INTEGER,        -- frames between this press becoming active and a 4f button pressed on the defender's first free frame (<= 0 beats or trades)
  result TEXT,        -- blocked, hit (a strike landed), throw (a throw / command grab landed: its hit landed while the defender was held; damage = the throw's), teched (held but no throw hit: the defender teched it; 2026-12-15, 'throw' before), got hit, whiff, approach; a Kimberly spray can's row: the can's own outcome whenever it lands, hit / blocked / parried / whiff (T-136)
  hit_kind TEXT, damage INTEGER, ends_turn INTEGER,
  end_reason TEXT,    -- not plus, 3 lights, no follow-up, hit, got hit, throw, teched, whiff, shimmy hit, can hit (a Kimberly spray can hit after this press and ended the string; T-136), parried / blocked (a can row with no press after it)
  follow TEXT,        -- what the attacker did right after this press: blockstring, frame trap, gapped, throw, shimmy, walk forward, jump, drive rush, block / nothing, next press, can (a Kimberly spray can landed before the next press and kept the turn; T-136), end (the round moved on: hit, knockdown, landed or teched throw)
  install INTEGER,    -- 1: the string started while the attacker's install was running (one value per string; shotokan/install.py, 2026-12-16)
  wake_active INTEGER,  -- first press only (T-167): its first active frame (press start + startup - 1; startup from the wiki frames, else the measured move reference by move id) minus the defender's first free frame; <= 0 active on or before it; NULL on other rows and without a startup. Strings whose first press is later than shared_core_turns.OKI_WINDOW (12) frames aren't oki and aren't stored
  meaty INTEGER);       -- first press only (T-167): 1 active on or before the defender's first free frame and still active on it (active frames as the startup), 0 not; NULL for throws, unknown startup and other rows
CREATE INDEX IF NOT EXISTS ix_oki_strings_set ON oki_strings(set_key);
CREATE TABLE IF NOT EXISTS pressure_strings (     -- the attacker's string from a button blocked in neutral, press by press (same columns as oki_strings; 2026-12-13)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, attacker_id INTEGER, defender_id INTEGER,
  string_no INTEGER, idx INTEGER, move TEXT, startup INTEGER, wiki_adv INTEGER, measured_adv INTEGER,
  kind TEXT,          -- opener (the first blocked button), approach (Drive Rush / dash into it), blockstring, frame trap, gapped, throw, unknown startup, can (as oki_strings; T-136)
  gap INTEGER,
  result TEXT,        -- as oki_strings: blocked, hit, throw (landed), teched (held, no throw hit; 2026-12-15), got hit, whiff, approach; a spray can's own outcome (T-136)
  hit_kind TEXT, damage INTEGER, ends_turn INTEGER, end_reason TEXT, follow TEXT,   -- end_reason / follow as oki_strings (with can hit / can, T-136)
  install INTEGER);   -- as oki_strings: the string started during the attacker's install (2026-12-16)
CREATE INDEX IF NOT EXISTS ix_pressure_strings_set ON pressure_strings(set_key);
CREATE TABLE IF NOT EXISTS pokes (                -- ground normals pressed in neutral, not part of an oki or pressure string: pokes, neutral lights and cancellable normals by class (2026-12-13, shared_core_turns.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, attacker_id INTEGER, defender_id INTEGER,
  move TEXT, startup INTEGER,
  distance REAL,      -- centre to centre at the press, capture units (squares = units / 2)
  result TEXT,        -- hit, counter hit, punish counter, blocked (out of medium reach), whiff, got hit, got counter hit, got punish counter (teched only if a poke ever held the defender)
  reward INTEGER,     -- net damage in the next 2 s: dealt minus taken
  follow TEXT,        -- after a blocked / whiffed / parried poke: button, special, throw, walk forward, walk back, jump, drive rush, block / nothing
  next_move TEXT,
  class TEXT,         -- light (any light normal), cancellable (medium / heavy that cancels, frame_data 'cancel' from cancel_measure.py), poke (medium / heavy that doesn't), other (fits the poke rule but isn't used to poke); frame_data 'poke_class' overrides by hand; shog 2026-12-13
  install INTEGER);   -- 1: pressed during the attacker's install (shotokan/install.py, 2026-12-16)
CREATE INDEX IF NOT EXISTS ix_pokes_set ON pokes(set_key);
CREATE TABLE IF NOT EXISTS after_block (          -- every exit from blockstun: the move blocked, its advantage, what the defender did (Structure note #4; 2026-12-13)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, defender_id INTEGER, attacker_id INTEGER,
  move TEXT, wiki_adv INTEGER, measured_adv INTEGER, attacker_continued INTEGER,
  adv_sign TEXT,      -- plus / minus / even: attacker continued -> plus, else measured, else wiki
  action TEXT,        -- press, throw tech, jump, parry, drive rush, backdash (2026-12-16), held
  action_move TEXT, frames_until INTEGER,
  result TEXT,        -- next 45 frames: hit first, got hit / got counter hit / got punish counter, blocked again, thrown (the attacker's throw hit landed), teched (held, no throw hit; 2026-12-15, 'thrown' before), nothing
  recovery INTEGER, throw_inv INTEGER,   -- backdash: first frame it can act (margin_frame); frames with the capture's throw_invuln above 0 (2026-12-16)
  next_contact INTEGER,   -- frames until the attacker touched the defender again (strike or throw), within 45 (T-250)
  gap INTEGER);           -- free frames before the attacker's next strike: seen within 12 frames, else from the next press's startup; NULL: a throw, none or unknown (T-250; not in the site's snapshot)
CREATE INDEX IF NOT EXISTS ix_after_block_set ON after_block(set_key);
CREATE TABLE IF NOT EXISTS wake_ups (             -- every defender wake-up, from the attacker's side: gauges, choices, reversal and the reversal economy score (2026-12-15, shotokan/reversal.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  frame INTEGER,           -- capture frame index of the defender's first frame out of GETUP
  attacker_id INTEGER, defender_id INTEGER, attacker_char TEXT, defender_char TEXT,
  distance REAL,           -- centre to centre at the wake-up, capture units (squares = units / 2)
  def_cornered INTEGER, def_drive REAL, def_super REAL, def_burnout INTEGER,   -- the defender's gauges (bars) the frame before waking up
  att_hp INTEGER, def_hp INTEGER,
  eligible INTEGER,        -- 1 when the defender could reversal: 2+ Drive and not burnt out, super for a super frame_data marks invincible, or used one
  eligible_why TEXT,       -- drive / super / drive+super / used
  choice TEXT,             -- the attacker: meaty, throw, jump (pressed); bait, block, walk back, held (covered); far (no oki: not scored)
  covered INTEGER, string_no INTEGER,   -- string_no: the oki_strings string on this wake-up (same replay_id and attacker)
  reversal TEXT,           -- drive reversal, od, super, special (meterless special on reversal timing), NULL
  reversal_move TEXT, rev_level TEXT,   -- rev_level: SA1 / SA2 / SA3 / CA for supers (battle stats Super1/2/3/35)
  rev_drive REAL, rev_super REAL,       -- bars the reversal spent
  rev_result TEXT,         -- hit, traded, blocked, whiffed, beaten (hit during its startup)
  rev_damage INTEGER,      -- damage the attacker took from the reversal's combo
  punish INTEGER,          -- damage the attacker dealt punishing a reversal that didn't hit
  burnout_after INTEGER,   -- the reversal's spend put the defender into burnout
  insurance INTEGER,       -- a super reversal spent while burnt out: 1 invincible (insurance spent), 0 not, NULL unknown
  oki_damage INTEGER,      -- net damage of the attacker's oki string on this wake-up (dealt - taken)
  oki_expected INTEGER,    -- covered without a reversal: the oki given up (the attacker's usual oki value on this defender)
  resource_value INTEGER,  -- what the reversal's spend was worth (reversal_calibration.json), damage-equivalent
  score INTEGER,           -- the reversal economy score for the attacker, damage-equivalent (NULL when not scored)
  scored INTEGER, round_costing INTEGER,
  after_shown INTEGER,     -- the next scored wake-up after the defender showed a Drive / super reversal in this game (bait discipline)
  -- the defender's wake-up option and its EV (2026-12-16, shotokan/wakeup.py; first action within 12 frames of waking up)
  def_option TEXT,         -- block, tech, invrev, armrev, nonrev, unkrev, drev, parry, di, backdash, dash, fjump, njump, bjump, iair, dair, normal, other
  def_move TEXT,           -- '<Character> <move>' for presses, reversals and air options (invincibility from frame data, shotokan/invuln.py)
  def_frames INTEGER,      -- frames from waking up to the option
  air_delay INTEGER, air_result TEXT,      -- air option: frames from leaving the ground to the air special (instant <= 10); hit, traded, blocked, anti-aired, whiffed
  def_recovery INTEGER, def_throw_inv INTEGER,   -- backdash: first frame it can act; frames with the capture's throw_invuln above 0
  ev_dealt INTEGER, ev_taken INTEGER,      -- damage the defender dealt / took in the 3 s from the wake-up (per-frame life drops)
  ev_drive REAL, ev_super REAL, ev_burnout INTEGER,   -- bars the option spent; the spend burnt the defender out
  ev_cost INTEGER,         -- that spend in damage-equivalents (reversal_calibration.json)
  ev_net INTEGER);         -- ev_dealt - ev_taken - ev_cost: the option's net for the defender
CREATE INDEX IF NOT EXISTS ix_wake_ups_set ON wake_ups(set_key);
CREATE INDEX IF NOT EXISTS ix_wake_ups_att ON wake_ups(attacker_id, attacker_char);
CREATE INDEX IF NOT EXISTS ix_wake_ups_def ON wake_ups(defender_id, defender_char);   -- wake-up option EV by defender (2026-12-16)
CREATE TABLE IF NOT EXISTS burnout_events (       -- one row per burnout: cause, both players' state at its start, recovery, what happened during it (2026-12-16, shotokan/burnout.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  frame INTEGER,           -- capture frame number ('i') where the burnout flag starts (the frame of the drop that emptied the gauge)
  player_id INTEGER, opp_id INTEGER, char TEXT, opp_char TEXT,   -- player = the one who burnt out
  lethal INTEGER,          -- 1: started inside the player's own combo and that combo killed (events 'lethal burnout'; not counted as a burnout)
  cause TEXT,              -- block / spend / hit, from the Drive drop that emptied the gauge
  cause_detail TEXT,       -- spend: Drive Rush, OD, Drive Parry, Drive Reversal, Drive Impact, other; hit: Drive Impact, punish counter, throw, other; block: Drive Impact, special, super, normal
  cause_move TEXT,         -- the move, with its character ("Ryu Hadoken (H)"): the opponent's for hit / block, the player's own for spend
  cause_drive REAL,        -- bars of the drop that emptied the gauge
  own_hp INTEGER, own_hp_max INTEGER, own_hp_white INTEGER, own_super REAL, own_wall REAL, own_cornered INTEGER,   -- gamestate.state_at at the burnout frame (wall: units to the wall behind; squares = units / 2)
  opp_hp INTEGER, opp_hp_max INTEGER, opp_hp_white INTEGER, opp_drive REAL, opp_burnout INTEGER, opp_super REAL, opp_wall REAL, opp_cornered INTEGER,
  distance REAL,           -- centre to centre, units
  health_lead REAL,        -- own minus opponent health, percentage points of each player's own maximum (gamestate.health_lead)
  recovery_frame INTEGER,  -- capture frame the burnout flag clears in the same round; NULL when the round ended first
  duration INTEGER,        -- frames burnt out (to recovery, or to the round's last burnt-out frame)
  ended TEXT,              -- recovered / ko / time
  dmg_taken INTEGER, dmg_dealt INTEGER,   -- life drops after the burnout frame until recovery (recoverable damage included)
  chip INTEGER,            -- life lost while blocking (not hit) during the burnout
  chip_ko INTEGER,         -- 1: the player's life reached 0 on a chip frame
  di_stuns INTEGER,        -- the opponent's Drive Impacts during the burnout that stunned the player
  di_stun_kind TEXT,       -- wall splat / crumple / both
  round_won INTEGER);      -- 1 / 0 for the burnt-out player; NULL when the round has no winner
CREATE INDEX IF NOT EXISTS ix_burnout_events_set ON burnout_events(set_key);
CREATE INDEX IF NOT EXISTS ix_burnout_events_player ON burnout_events(player_id, char);
CREATE TABLE IF NOT EXISTS install_activations (  -- one row per install activation: Juri SA2 Feng Shui Engine, Guile SA2 Solid Puncher, Blanka SA2 Lightning Beast, C.Viper SA1 Limit Decoupler, Jamie SA2 The Devil's Song, Yasmine SA2 Nakatagong Lakas (2026-12-16, shotokan/install.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  frame INTEGER,           -- capture frame ('i') where the install super starts (a timer run with no activation found: its first frame, context 'unknown')
  player_id INTEGER, opp_id INTEGER, char TEXT, opp_char TEXT,
  install TEXT,            -- the install named with its character ("Juri SA2 Feng Shui Engine")
  variant TEXT,            -- Juri: 'dash' (the hold version); Jamie: 'no timer (likely drink level 4)'
  context TEXT,            -- combo / knockdown / wake-up / after block / blocked string / after hit / neutral / unknown
  act_result TEXT,         -- what the super's own move did: hit / blocked / got hit / none
  start_frame INTEGER,     -- capture frame the install timer (capture buff = style_timer) starts; NULL = no install ('no install')
  end_frame INTEGER,       -- first frame without it (or the next activation's start on a refresh)
  end_timer INTEGER,       -- round timer on the install's last frame
  install_frames INTEGER,  -- capture frames installed (the game's timer freezes in hitstop, so more than the nominal duration)
  ended TEXT,              -- timer / round end / refreshed / no install
  buff_start INTEGER,      -- the timer's first value (600 / 700 / 900 / 1500 frames)
  health_lead REAL, own_drive REAL, opp_drive REAL, own_super REAL, opp_super REAL,   -- gamestate.state_at at the activation (bars; super before the spend)
  distance REAL, own_cornered INTEGER, opp_cornered INTEGER, own_burnout INTEGER,       -- distance in units (squares = units / 2)
  dmg_dealt INTEGER, dmg_taken INTEGER,   -- life drops during the install (recoverable damage included)
  combos INTEGER, combos_taken INTEGER,   -- combos started (hits with combo count 1) by / on the player during the install
  drains INTEGER, drain_frames INTEGER,   -- timer drops beyond one a frame (Sonic Break, enhanced Blanka Balls / Rolling Cannon, Alon / Linya ng Liwanag) and frames they took
  round_won INTEGER,       -- 1 / 0 for the player; NULL when the round has no winner
  ps_strings INTEGER, ps_followups INTEGER, ps_frame_traps INTEGER, ps_throws INTEGER,   -- pressure strings started during the install and their follow-ups
  oki_strings INTEGER, pokes INTEGER, presses INTEGER);   -- oki strings, pokes and decision presses during the install
CREATE INDEX IF NOT EXISTS ix_install_activations_set ON install_activations(set_key);
CREATE INDEX IF NOT EXISTS ix_install_activations_player ON install_activations(player_id, char);
CREATE TABLE IF NOT EXISTS rekka_chains (         -- one row per rekka attempt: the stages reached, what each did, what the defender chose after each blocked stage and what came of it (T-110, 2026-12-17; T-125: the real choice, outcomes, Yasmine; shotokan/rekka.py; the definition per character in rekka.REKKAS: Jamie's Freeflow Strikes, Yasmine's Daloy ng Tubig)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,
  frame INTEGER,           -- capture frame ('i') where the first stage starts
  player_id INTEGER, opp_id INTEGER, char TEXT, opp_char TEXT,   -- player = the one doing the rekka
  move TEXT,               -- the first stage's analyzer label ("Freeflow Strikes (M)", "Freeflow Strikes (enhanced)")
  strength TEXT,           -- L / M / H / OD, from the first stage's action id
  enhanced INTEGER,        -- 1: the game's enhanced version (Jamie: from the move name, shared_core_analyze.ENHANCED_EX, drink level: T-111; Yasmine: the SA2 ids, rekka.REKKAS)
  branch TEXT,             -- punch / kick (from stage 2), none (stopped at stage 1); NULL for a rekka with one follow-up line (Yasmine)
  last_stage INTEGER,      -- 1-3
  last_blocked INTEGER,    -- the last stage that was blocked; NULL when none
  distance REAL,           -- centre to centre at the start, units (squares = units / 2)
  s1_result TEXT, s1_adv INTEGER, s1_def TEXT, s1_def_move TEXT, s1_def_won INTEGER,   -- per stage: result hit / blocked / parried / whiffed / interrupted (NULL: not reached); adv: measured, the chain's last stage only
  s2_result TEXT, s2_adv INTEGER, s2_def TEXT, s2_def_move TEXT, s2_def_won INTEGER,   -- def (after a blocked stage, the real choice, T-125): pressed / waited / walked forward / walked back / jumped / parried / backdashed / drive rush / no gap; def_move: the press; def_won: the press hit first within 30 frames
  s3_result TEXT, s3_adv INTEGER, s3_def TEXT, s3_def_move TEXT, s3_def_won INTEGER,
  kind TEXT,               -- T-125: rekka (Jamie, the only true rekka) / rekka-like (Yasmine: works like one, its counterplay differs); the two never pool (counters rk_* / rkd_* vs rkl_* / rkld_*)
  s1_def_wait INTEGER, s1_out TEXT, s1_out_dmg INTEGER, s1_next_lead INTEGER,   -- T-125. def_wait: frames from the defender's first free frame to the action (NULL: held, no gap)
  s2_def_wait INTEGER, s2_out TEXT, s2_out_dmg INTEGER, s2_next_lead INTEGER,   -- out: next stage hit / blocked / parried / whiffed / interrupted, beat next stage (continued); defender hit first / attacker hit first / attacker blocked / nothing (stopped, 30 frames); out_dmg: HP lost by the side hit
  s3_def_wait INTEGER, s3_out TEXT, s3_out_dmg INTEGER, s3_next_lead INTEGER);   -- next_lead: frames the next stage started before the defender was free (continued)
CREATE INDEX IF NOT EXISTS ix_rekka_chains_set ON rekka_chains(set_key);
CREATE INDEX IF NOT EXISTS ix_rekka_chains_player ON rekka_chains(player_id, char);
CREATE INDEX IF NOT EXISTS ix_rekka_chains_opp ON rekka_chains(opp_id, opp_char);
CREATE TABLE IF NOT EXISTS move_obs (             -- per set, player, character and move: what the captures showed of the move (T-114, 2026-12-17, shotokan/moveframes.py; ingest step 'moveframes'); rolled up per patch by cli.py frames build
  set_key TEXT REFERENCES sets ON DELETE CASCADE, player_id INTEGER, char TEXT,
  move_id INTEGER,         -- the game's action id of the move's root (the id the player started; raw_action_id, never the analyzer's label)
  name TEXT,               -- the game's animation name of that id (the capture's move names, before the analyzer renames)
  starts INTEGER,          -- times the move was started in the set
  modern_starts INTEGER,   -- of those, on Modern controls (never in the strength vote, T-117)
  obs TEXT,                -- JSON {kind: {"tag|v1|v2": n}}: start / vote / vote_m / motion / od, total, contact, block / hit / ch / pc (state|adv|first contact), onhit, dmg / dmg_total / scale2, drv, sup, hitstop, spawn, chain, cancel, kd, len / len_id (T-264: a normal's length by result) (moveframes.py module doc)
  PRIMARY KEY (set_key, player_id, char, move_id));
CREATE INDEX IF NOT EXISTS ix_move_obs_char ON move_obs(char, move_id);
CREATE TABLE IF NOT EXISTS move_frames (          -- our own move property reference per patch, character and move, one row per field (T-114, 2026-12-17; cli.py frames build from move_obs; exported to frame_data\move_frames.json)
  patch TEXT, char TEXT, move_id INTEGER,
  input TEXT,              -- input notation (5MP, 236LK, 623KK, LPLK; NULL when unknown)
  label TEXT,              -- the analyzer's label with the strength from the id map ("Spiral Arrow (M)")
  kind TEXT,               -- normal / special / super / throw / drive / unique / other
  strength TEXT,           -- L / M / H / OD from the id map (shotokan/actionids.py), NULL when not pinned
  field TEXT,              -- startup, active, total, total_whiff, len_whiff / len_hit / len_block (T-264: a normal's length by result), whiff_id (internal), recovery, recovery_whiff, block_adv, hit_adv (the normal value: a clean hit on the first active frame, T-128), ch_adv, pc_adv, *_dr, meaty_* (internal), effect_* (internal), damage, drive_*, super_*, hitstop_*, kd_adv*, reach, cancels ... (moveframes.FIELDS)
  value,                   -- the value (frames, damage, gauge units: 10,000 = one Drive bar; reach in units, squares = units / 2; text for on_hit / cancels)
  n INTEGER,               -- samples
  agree REAL,              -- share of samples at the value (constants)
  lo INTEGER, hi INTEGER,  -- advantage: the range seen among samples that agree on the stun (later active frames); knockdown: min / max; reach: hi = max
  few INTEGER,             -- 1: few samples (F3: constants n < 3 or under 80% agreement, distances n < 30)
  carried_from TEXT,       -- the older patch the value was carried from (F4: under 3 agreeing samples on this patch), else NULL
  changed_in TEXT,         -- the patch whose notes changed the move while the value is still carried ('changed, not re-measured', Q9)
  varies TEXT,             -- T-128 (2026-12-18): 'height' (an air normal: value = median, lo / hi = the range) or 'spacing' (a special: value = the typical (median), hi = the best case), else NULL
  PRIMARY KEY (patch, char, move_id, field));
CREATE TABLE IF NOT EXISTS confirm_obs (          -- per set, player, character and ground button: what its hit confirm window is measured from (T-313, 2026-12-31, shotokan/confirm.py; ingest step 'confirm'); rolled up by cli.py confirm build
  set_key TEXT REFERENCES sets ON DELETE CASCADE, player_id INTEGER, char TEXT,
  move_id INTEGER,         -- the game's action id of the button's start (as move_obs)
  obs TEXT,                -- JSON {key: n}: c|kind|hitstop|rel|k (a cancel started k frames after contact), l|next id|stun left|comboed (a normal started after it), h|hitstop|rel (contacts), a|ran and a|again (uses not cancelled before a second hit could come; the ones that hit once more)
  PRIMARY KEY (set_key, player_id, char, move_id));
CREATE INDEX IF NOT EXISTS ix_confirm_obs_char ON confirm_obs(char, move_id);
CREATE TABLE IF NOT EXISTS confirm_chances (      -- one row per chance to hit confirm (T-313, 2026-12-31, shotokan/confirm.py; ingest step 'confirm'): a first contact with a ground button, or a string that opens with 2+ lights; only games whose capture marks every punish counter
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, player_id INTEGER, opp_id INTEGER, char TEXT,
  kind TEXT,               -- button (one first contact) / lights (a string that opens with 2+ lights, all hit or all blocked, read at its last contact)
  lights INTEGER,          -- how many lights it opens with (kind lights)
  frame INTEGER, round INTEGER, round_timer INTEGER,   -- the contact: the capture's frame number ('i'), G R @timer
  move_id INTEGER, button TEXT,   -- the button by the game's action id, and its input (5MP)
  hit INTEGER,             -- 1 hit, 0 blocked
  start_kind TEXT, punish INTEGER,   -- hits.hit_kind of the combo it starts; punish 1: it starts with a punish counter or a punish (left out of the numbers)
  next_id INTEGER, next_kind TEXT, next_button TEXT,   -- the player's next action: its action id, special / super / drive rush / drive impact / target combo / normal / throw / other / interrupted (hit before the button let go; NULL: none, also when hit once free), its input when it is a ground normal
  cancel INTEGER,          -- 1: the next action started before the button let go
  frames INTEGER, free INTEGER,   -- frames from contact to the next action, and to the button's let-go
  press INTEGER,           -- frames from contact to the last attack button pressed before the next action (negative: before contact; NULL: none seen)
  drive INTEGER, burnout INTEGER,   -- the player's Drive (0-60,000) and burnout at the contact
  pressed INTEGER,         -- 1: a ground normal started after the let-go, within 45 frames of contact
  linked INTEGER);         -- 1: pressed, and it comboed
CREATE INDEX IF NOT EXISTS ix_confirm_chances_set ON confirm_chances(set_key);
CREATE INDEX IF NOT EXISTS ix_confirm_chances_player ON confirm_chances(player_id, char);
CREATE TABLE IF NOT EXISTS confirm_windows (      -- hit confirm and hit observation window per button (T-313, 2026-12-31; cli.py confirm build from confirm_obs and move_frames; exported to frame_data\confirm_windows.json)
  patch TEXT, char TEXT, button TEXT, move_id INTEGER,
  kind TEXT,               -- cancel / link
  follow_up TEXT,          -- link: the next button; '' for a cancel
  confirm_window INTEGER,  -- frames; NULL: can't be worked out from our own measurements (why says what is missing)
  observation_window INTEGER,   -- a cancel: the same number; a link: hitstop + hitstun - next startup
  leniency INTEGER,        -- link: advantage on hit - next startup + 1
  press_window INTEGER,    -- link: leniency + 4, the input buffer (confirm.INPUT_BUFFER): the frames there are to press the next button; the last one stays the same
  source TEXT,             -- the one used: measured (the latest of 100+ specials and supers seen) / calculated (the formula on our own measured frames)
  measured_window INTEGER, formula_window INTEGER,   -- a cancel: both numbers where we have them
  basis TEXT,              -- a cancel: why that one is used (measured 1-2f under the formula: the formula; 3f or more under it: measured)
  n INTEGER,               -- specials and supers seen out of it; link: times it was seen comboing
  confirmable INTEGER,     -- 1: 15f or more and not a cancelable 2MK
  why TEXT, block_adv INTEGER,
  PRIMARY KEY (patch, char, button, kind, follow_up));
CREATE TABLE IF NOT EXISTS knockdowns (           -- one row per knockdown: knockdown advantage, the attacker's first oki choice, the oki jump frame by frame (safe jump check), the defender's parry and what the attacker got (2026-12-16, shotokan/safejump.py)
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER,   -- round timer at the knockdown hit
  kd_frame INTEGER,        -- capture frame ('i') of the knockdown hit
  wake_frame INTEGER,      -- frame index of the defender's first frame out of GETUP (= wake_ups.frame; join on replay_id + frame for the defender's option, reversal and 3 s net); NULL: the round ended first
  attacker_id INTEGER, defender_id INTEGER, attacker_char TEXT, defender_char TEXT,
  kd_move TEXT,            -- the knockdown hit, with its character ("Ed Psycho Upper")
  kd_kind TEXT,            -- normal recovery / back recovery / hard knockdown / knockdown
  kd_adv INTEGER,          -- frames from the attacker's first free frame to the defender's first actionable frame (hits.kd_adv's rule)
  sj_need INTEGER,         -- the jumping character's standard safe-jump knockdown advantage (it assumes a 5-frame reversal): Chun-Li 46, Zangief 43, A.K.I. 44, others 42; NULL for Dhalsim (2026-12-16)
  def_cornered INTEGER,    -- the defender cornered at the wake-up (gamestate.state_at)
  dist_free REAL,          -- the attacker at their free frame to the defender at the wake-up, units (squares = units / 2)
  in_range INTEGER,        -- distance check: within the character's oki-jump reach after walking forward in the spare frames (safejump_calibration.json)
  sj_available INTEGER,    -- 1: kd_adv >= sj_magic and in range (a safe jump was available); 0 when the defender could use an armored reversal (T-164)
  choice TEXT,             -- safe jump, meaty jump, late jump, empty jump, setup jump, jump, ground meaty, throw, frame kill, walk back, shimmy, wait, round ended, nothing
  frame_kill TEXT,         -- what killed frames first: '<Char> <move>' (a whiffed button), forward dash, Drive Rush, jump (landed 12+ frames before the wake-up)
  press_move TEXT, press_rel INTEGER,      -- ground meaty / throw: the press, with its character, and its start - the wake-up frame
  jump_class TEXT,         -- the oki jump: safe / meaty (active on the wake-up, not safe) / late / empty / setup (Dhalsim) / unknown
  jump_dir TEXT,           -- forward / neutral
  jump_rel INTEGER,        -- jump start (first prejump frame) - the wake-up frame (negative = before; -42 is the safe-jump timing for most characters)
  land_rel INTEGER,        -- landing frame - the wake-up frame (hitstop on contact delays the landing)
  dist_jump REAL,          -- the attacker at the jump start to the defender at the wake-up, units
  air_move TEXT, air_rel INTEGER,   -- the air attack, with its character, and its press frame - the wake-up frame; NULL = empty
  air_active INTEGER,      -- 1: the air attack was active on the wake-up frame (contact within 1 frame, or the measured active window)
  contact TEXT,            -- block, hit, parry, perfect parry, anti-aired, traded; no contact in the air: attacker blocked, attacker hit, attacker thrown, whiff
  contact_rel INTEGER,     -- contact frame - the wake-up frame
  parry TEXT,              -- the defender's Drive Parry in the 30 frames from waking up: perfect (ParryJust) / regular; on an empty jump, a baited parry
  land_adv INTEGER,        -- blocked / parried oki jump: the defender's free frame - the attacker's first actionable frame after landing
  def_drive REAL,          -- the defender's Drive change from the contact to the end of its hitstop (bars; negative = lost)
  next_kind TEXT, next_move TEXT, next_result TEXT,   -- the attacker's first ground press within 60 frames of landing: throw / strike / drive rush; hit, punish counter, throw, teched, blocked, whiff, got hit
  exception TEXT,          -- 'safe jump beaten by armor (<Char> <move>)': the defender could use an armored reversal (E. Honda OD Sumo Headbutt) where a safe jump was otherwise available or the jump was safe (T-164; until then the Lily Condor Wind exception)
  def_drive_w INTEGER, def_super_w INTEGER, def_burnout_w INTEGER,   -- the defender's Drive (0-60,000), super (0-30,000) and burnout (0 / 1) on the wake-up frame (T-164)
  def_stock_w INTEGER,     -- Lily's counted Condor Wind stocks on the wake-up frame (shotokan/wakerev.lily_stocks); NULL for other characters (T-164)
  rev_move TEXT, rev_startup INTEGER,   -- the defender's fastest usable reversal against a jump-in there ('<Char> <move>', its startup; shotokan/wakerev.py; Lily's enhanced Tomahawk Buster from the counted stock alone ends '(likely: stock counted from her actions)'); NULL: none usable (T-164)
  sj_magic INTEGER,        -- the safe-jump number against this defender: sj_need - (rev_startup - 5); sj_need when no reversal was usable; NULL for Dhalsim (T-164)
  kd_busy INTEGER);        -- hits.kd_busy's rule: 1 = kd_adv belongs to the move they cancelled into, not to kd_move (T-266)
CREATE INDEX IF NOT EXISTS ix_knockdowns_set ON knockdowns(set_key);
CREATE INDEX IF NOT EXISTS ix_knockdowns_att ON knockdowns(attacker_id, attacker_char);
CREATE INDEX IF NOT EXISTS ix_knockdowns_def ON knockdowns(defender_id, defender_char);
CREATE INDEX IF NOT EXISTS ix_knockdowns_wake ON knockdowns(replay_id, wake_frame);
CREATE TABLE IF NOT EXISTS round_states (         -- the game-state timeline (T-36, 2026-12-16, shotokan/timeline.py): one row per event (round start / end, combo end, knockdown, wake-up, burnout start / end, super, Drive Impact, Drive spend, neutral reset) plus a tick every 60 live frames while the round timer is under timeline.TICK_UNDER (40 until T-12, 100 = the whole round since 2026-12-19); both players' state from gamestate.state_at
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT,
  round INTEGER, frame INTEGER, round_timer INTEGER,   -- frame: the capture's frame number ('i')
  trigger TEXT,            -- round_start, combo_end, knockdown, wakeup, burnout_start, burnout_end, super, drive_impact, drive_spend, neutral_reset, tick, round_end
  side TEXT,               -- p1 / p2: whose event (combo_end: the attacker; knockdown / wakeup / burnout: the player it happened to; super / Drive: the spender); NULL for round / neutral / tick rows
  detail TEXT,             -- combo_end 'N hits'; knockdown the down state; wakeup getup / down; super its name; drive_spend Drive Rush / OD / Drive Reversal / Super Jump; round_end ko / time
  value INTEGER,           -- combo_end damage; drive_spend / drive_impact Drive spent (10,000 = 1 bar); super gauge spent; wakeup frames down; burnout_end frames burnt out
  p1_hp INTEGER, p1_hp_max INTEGER, p1_hp_white INTEGER,   -- life, the round's starting life, recoverable (white) life
  p1_drive INTEGER, p1_burnout INTEGER, p1_super INTEGER,  -- Drive 0-60,000, burnout 0 / 1, super 0-30,000
  p1_x REAL, p1_wall REAL, p1_cornered INTEGER, p1_dizzy INTEGER,   -- posX, units to the wall behind (squares = units / 2), corner_time's cornered, stunned
  p2_hp INTEGER, p2_hp_max INTEGER, p2_hp_white INTEGER, p2_drive INTEGER, p2_burnout INTEGER, p2_super INTEGER,
  p2_x REAL, p2_wall REAL, p2_cornered INTEGER, p2_dizzy INTEGER,
  dist REAL,               -- centre to centre, units
  p1_rounds INTEGER, p2_rounds INTEGER,   -- rounds won in this game before this round
  winner TEXT);            -- p1 / p2: who won this round (capture round_results by side); NULL: no winner
CREATE INDEX IF NOT EXISTS ix_round_states_set ON round_states(set_key);
CREATE TABLE IF NOT EXISTS drive_impact_events (  -- one row per Drive Impact (T-162, 2026-12-21, shotokan/driveimpact.py): why it was thrown, the game state, the opponent's action (read or likely reaction), the outcome and the net damage; the patch: join games.patch on replay_id
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT,
  round INTEGER, round_timer INTEGER, frame INTEGER,   -- frame: the capture's frame number ('i') of the Drive Impact's first frame
  player_id INTEGER, opp_id INTEGER, char TEXT, opp_char TEXT,
  context TEXT,            -- combo / answer to Drive Impact / wake-up / vs committed move / cold read (driveimpact.CONTEXTS; the first that fits)
  opp_action TEXT,         -- the opponent's move label or state on the first frame: standing, crouching, walking forward / back, blocking, jump, dash, back dash, Drive Rush, Drive Parry, Drive Impact, getting up, in hitstun
  opp_action_class TEXT,   -- drive_impact / drive_rush / jump / move / wakeup (the poker chance classes), else parry / dash / walk / still / blocking / hitstun
  opp_frames_in INTEGER,   -- capture frames since the opponent's action began (freezes count: real time)
  read_kind TEXT,          -- combo / answer to Drive Impact / likely reaction (vs a committed move, 15+ frames in) / read
  opp_shown INTEGER,       -- chances of the row's class (opp_action_class) the player had faced earlier in the set; NULL for combo rows and classes without chances
  opp_burnout INTEGER, opp_cornered INTEGER, own_cornered INTEGER,   -- game-state flags at the first frame (corner_time.cornered); opponent cornered with Drive = opp_cornered AND NOT opp_burnout
  own_drive INTEGER, opp_drive INTEGER, own_burnout INTEGER,   -- Drive 0-60,000 (10,000 a bar), burnout 0 / 1
  distance REAL,           -- centre to centre, units (squares = units / 2)
  near_free TEXT,          -- burnout / cornered: taken in a near-free chance (the opponent burnt out, or cornered at 1 bar or less, the player holding a bar); NULL otherwise
  outcome TEXT,            -- hit / crumple / wall stun / broke their armor / armor broken / blocked and plus / blocked / blocked and punished / perfect parried / whiffed
  contact_frames INTEGER,  -- capture frames from the first frame to the contact (NULL: whiffed with no contact)
  block_adv INTEGER,       -- blocked: the opponent's first frame out of blockstun minus the player's first frame out of the Drive Impact (+ = the player is plus)
  net_di INTEGER,          -- permanent life lost, the opponent's minus the player's, to the Drive Impact's resolution (both players free again)
  dmg_dealt INTEGER, dmg_taken INTEGER, net INTEGER);   -- the same to the end of the next exchange (next neutral reset after a new exchange, or 3 s after the resolution)
CREATE INDEX IF NOT EXISTS ix_drive_impact_events_set ON drive_impact_events(set_key);
CREATE TABLE IF NOT EXISTS whiff_windows (        -- whiffed ground normals / throws and whether the other player punished them
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, round INTEGER, round_timer INTEGER, whiffer_id INTEGER, punisher_id INTEGER,
  move TEXT, window INTEGER, distance REAL, punisher_state TEXT, result TEXT, why TEXT, punish TEXT, pressed TEXT, best TEXT, chance INTEGER, in_reach INTEGER,
  throw_kind TEXT);   -- move LPLK only (2026-12-12): 'tech' = a throw tech attempt (pressed out of blockstun or on wake-up), 'throw' = an offensive throw
CREATE INDEX IF NOT EXISTS ix_whiff_windows_set ON whiff_windows(set_key);

-- ===== aggregates: numbers computed from the facts; rebuilt from facts

CREATE TABLE IF NOT EXISTS character_combos (   -- 2026-12-02: per-character combo sheets for the site (tools/character_combos.py)
                   char TEXT PRIMARY KEY, slug TEXT, built_at TEXT, combos INTEGER, data TEXT);

CREATE TABLE IF NOT EXISTS game_stats (           -- same metrics as set_stats, per game, with the character played in that game
  set_key TEXT REFERENCES sets ON DELETE CASCADE, replay_id TEXT, player_id INTEGER, character TEXT, metric TEXT, value REAL,
  PRIMARY KEY (replay_id, player_id, metric));
CREATE INDEX IF NOT EXISTS ix_game_stats_set ON game_stats(set_key);   -- T-303: per-set reads (punish rescore) and the delete cascade scanned 13 million rows for every set
CREATE INDEX IF NOT EXISTS ix_game_stats_char ON game_stats(player_id, character, metric);

CREATE TABLE IF NOT EXISTS habits (
  habit_row INTEGER PRIMARY KEY, set_key TEXT REFERENCES sets ON DELETE CASCADE, player_id INTEGER, kind TEXT, area TEXT, habit TEXT,
  seen TEXT, times INTEGER, fix TEXT, confidence TEXT, source TEXT);
CREATE INDEX IF NOT EXISTS ix_habits_set ON habits(set_key);

CREATE TABLE IF NOT EXISTS player_archetypes (player_id INTEGER, character TEXT, archetype TEXT, secondary TEXT, score REAL,
  sets INTEGER, sets_won INTEGER, sets_decided INTEGER, scores TEXT, evidence TEXT, computed_at TEXT, PRIMARY KEY (player_id, character));

CREATE TABLE IF NOT EXISTS player_baseline (set_key TEXT, player_id INTEGER, metric TEXT, label TEXT,
        value REAL, baseline REAL, n_sets INTEGER, delta REAL, delta_score INTEGER, window_days INTEGER,
        PRIMARY KEY (set_key, player_id, metric));

CREATE TABLE IF NOT EXISTS reads (
  set_key TEXT REFERENCES sets ON DELETE CASCADE, player_id INTEGER, character TEXT, archetype TEXT, lean TEXT, confidence TEXT,
  evidence TEXT, counter_note TEXT, risk_tolerance TEXT, temperament TEXT, source TEXT, PRIMARY KEY (set_key, player_id));

CREATE TABLE IF NOT EXISTS set_stats (            -- long format: one row per set, player and metric, for trends
  set_key TEXT REFERENCES sets ON DELETE CASCADE, player_id INTEGER, metric TEXT, value REAL, PRIMARY KEY (set_key, player_id, metric));
CREATE INDEX IF NOT EXISTS ix_stats_metric ON set_stats(metric, player_id);

CREATE TABLE IF NOT EXISTS spectra (set_key TEXT, player_id INTEGER, axis TEXT, score INTEGER, label TEXT, evidence TEXT, PRIMARY KEY (set_key, player_id, axis));

CREATE TABLE IF NOT EXISTS spectra_raw (set_key TEXT, player_id INTEGER, axis_key TEXT, raw REAL, PRIMARY KEY (set_key, player_id, axis_key));

-- style labels per set and player (2026-12-17, T-75): spectra.style_labels() as the spectra step computed them (Herder,
-- Holder, ... and the 'Rarely crouches' tell); profile = 1 when the pair may be counted on a profile ("Herder in 7 of 12 sets"),
-- rank = order on the set page (strongest first)
CREATE TABLE IF NOT EXISTS style_labels (set_key TEXT, player_id INTEGER, label TEXT, pair TEXT, strength REAL, tell INTEGER, profile INTEGER, rank INTEGER,
  PRIMARY KEY (set_key, player_id, label));

-- ===== views

CREATE VIEW IF NOT EXISTS v_char_matchups AS
  SELECT focus, focus_char, opp_char, COUNT(*) AS sets, SUM(result = 'W') AS sets_won, SUM(result = 'L') AS sets_lost,
         COUNT(DISTINCT opponent) AS opponents, MAX(played_date) AS last_played
  FROM v_sets GROUP BY focus, focus_char, opp_char;

CREATE VIEW IF NOT EXISTS v_player_matchups AS
  SELECT focus, opponent, opp_cfn_id, COUNT(*) AS sets, SUM(result = 'W') AS sets_won, SUM(result = 'L') AS sets_lost,
         GROUP_CONCAT(DISTINCT opp_char) AS their_chars, GROUP_CONCAT(DISTINCT focus_char) AS my_chars, MAX(played_date) AS last_played
  FROM v_sets GROUP BY focus, opponent;

CREATE VIEW IF NOT EXISTS v_sets AS
  SELECT s.set_key, s.played_date, s.played_date || ' ' || COALESCE((SELECT MIN(played_time) FROM games g WHERE g.set_key = s.set_key), '') AS played_at, s.ranked, s.review, f.name AS focus, s.focus_char, o.name AS opponent, o.cfn_id AS opp_cfn_id, s.opp_char,
         s.focus_games || '-' || s.opp_games AS score, CASE WHEN s.winner_player_id = s.focus_player_id THEN 'W' ELSE 'L' END AS result,
         s.focus_mr_start, s.games_missing, s.note
  FROM sets s JOIN players f ON f.player_id = s.focus_player_id JOIN players o ON o.player_id = s.opp_player_id;
