"""Which layer each sf6.db table belongs to, who writes it, and what it can be rebuilt from.

The layer decides how a table is treated:
  identity    players and their names / flags. Written by ingest; flags are hand-set.
  record      what was played: sets and games, from the captures plus each set's meta.json. Rebuilt by re-ingesting.
  review      hand-written or blind data: written reviews, predictions, overrides. NOT rebuildable: the only copies are
              sf6.db and the per-set files (reviews\\...\\meta.json, exported by `cli.py db export-review`). Never drop.
  facts       what the analyzer saw in the captures (hits, timings, windows...). Rebuilt from replays\\ captures.
  aggregates  numbers computed from facts (set_stats, spectra, reads, archetypes...). Rebuilt from facts.
  meta        the database describing itself (table layers, metric definitions, schema version).

`rebuild` is the command that recreates a table's rows from its source; None means it can't be rebuilt.
Every table in schema.sql must be listed here (store.check() fails otherwise).
"""

LAYERS = {
    'meta': 'the database describing itself',
    'identity': 'players, names and flags',
    'record': 'what was played: sets and games',
    'review': 'hand-written and blind data; not rebuildable, never drop',
    'facts': 'what the analyzer saw in each capture; rebuilt from replays\\',
    'aggregates': 'numbers computed from the facts; rebuilt from facts',
}

# table: (layer, written by, rebuild from, description)
TABLES = {
    'schema_tables': ('meta', 'store', 'layers.py', 'this registry, copied into the database'),
    'metric_defs': ('meta', 'store', 'metrics.py', 'every metric: label, group, how it is computed and scaled'),
    'settings': ('identity', 'shared_core_db', None, 'key/value settings'),
    'players': ('identity', 'ingest', 'captures', 'one row per CFN ID'),
    'player_names': ('identity', 'ingest', 'captures', 'every name a player was seen with'),
    'player_flags': ('identity', 'flag_ranked_notables / by hand', None, 'notable, pro, merged players'),
    'player_phase_mr': ('identity', 'cli.py buckler phase-mr pull (shotokan/phasemr.py)', 'Buckler (cli.py buckler phase-mr queue --all, then pull --queued)',
                        "Buckler's recent (end of phase) and highest MR per player, ranked phase and character, with LP, league and MR ranking (T-190, 2026-12-23)"),
    'phase_mr_pulls': ('identity', "ingest step 'phasemr' (queues) / cli.py buckler phase-mr (pulls)", 'Buckler (re-pulled)',
                       'every phase MR pull per player and phase (done / failed, when, characters) and the queue of pulls still to make (T-190)'),
    'captures': ('record', 'intake (cli.py inbox import / inbox pull / batch_record sidecars)', 'sidecars <ID>.meta.json', 'every capture file: where and when it was recorded, Buckler time, source bundle'),
    'capture_queue': ('review', 'cli.py wanted (add / sync / drop)', None, 'replays wanted for capture: list, priority, status (wanted, recorded, failed, expired, dropped)'),
    'review_lists': ('review', 'cli.py review-lists (approve / hold / release / cancel) and inbox pull (held / done)', None,
                     'replay lists approved for automatic Quick reviews: the approval in words, the focus players, status (approved, held, done, cancelled) (T-244)'),
    'review_list_ids': ('review', 'cli.py review-lists approve', None, 'the games of each approved list: order, Buckler time, players, and why one is left to a person (T-244)'),
    'patches': ('review', 'shotokan/patches.py (seed, cli.py patches set / add / import)', None,
                "SF6 patches: version, title, go-live (UTC); games.patch / sets.patch come from these (T-65, 2026-12-16). Go-lives are hand-set; the seed is patches.SEED"),
    'sets': ('record', 'ingest', 'meta.json + captures', 'one row per set'),
    'games': ('record', 'ingest', 'captures', 'one row per game: rounds, MR, LP; patch from the patches table (ingest step patch)'),
    'dashboard_sets': ('record', 'ingest', 'meta.json', 'stable "Set N" numbering per dashboard'),
    'predictions': ('review', 'shared_core_db predict', None, 'blind pre-set predictions, stored before the analyzer runs'),
    'review_docs': ('review', 'ingest (meta.json review_docs)', 'meta.json', 'hand-written review content per set'),
    'matchup_notes': ('review', 'by hand', None, 'character / player matchup notes'),
    'player_archetype_override': ('review', 'by hand', None, 'archetype fixes'),
    'hits': ('facts', 'ingest', 'captures', 'every hit / combo'),
    'combo_routes': ('facts', 'ingest', 'captures', 'one row per combo: route, resources, life'),
    'events': ('facts', 'ingest', 'captures', 'burnouts, techs, Drive Rushes, parries...'),
    'timings': ('facts', 'ingest', 'captures', 'first action after block / on wake-up'),
    'resources': ('facts', 'ingest', 'captures', 'Drive / super spent per round'),
    'parries': ('facts', 'ingest', 'captures', 'each Drive Parry'),
    'punish_windows': ('facts', 'ingest + punish step', 'captures', 'block punish windows; the punish combo and the best starter available (2026-12-16)'),
    'whiff_windows': ('facts', 'ingest', 'captures', 'whiffs and whether they were punished'),
    'oki_strings': ('facts', 'ingest', 'captures', "The attacker's string on each wake-up, press by press: frame trap / gapped / throw follow-ups (2026-12-13); the first press's timing against the wake-up (wake_active, meaty) and the 12-frame oki window (T-167, 2026-12-21)"),
    'pressure_strings': ('facts', 'ingest', 'captures', "The attacker's string from a button blocked in neutral, press by press, judged like oki strings (2026-12-13)"),
    'pokes': ('facts', 'ingest', 'captures', 'Ground normals pressed in neutral: result, distance, reward (net damage in 2 s) and the follow-up (2026-12-13)'),
    'after_block': ('facts', 'ingest', 'captures', "Every exit from blockstun: the move blocked, its advantage and the defender's choice (Structure note #4, 2026-12-13)"),
    'doll_setups': ('facts', 'ingest', 'captures', 'Blanka-chan dolls: where each went out, what both players did, the outcome (2026-12-12)'),
    'projectiles': ('facts', 'ingest', 'captures', "Every projectile / object from the projectile log: move, kind, outcome, the defender's response, reward (2026-12-13)"),
    'jump_ins': ('facts', 'ingest', 'captures', 'jumps at the defender and how they ended'),
    'wake_ups': ('facts', "ingest step 'reversal' (shotokan/reversal.py)", 'captures + oki_strings / hits (cli.py reversal backfill; scores: reversal rescore)',
                 "Every defender wake-up from the attacker's side: gauges, the attacker's choice, the reversal and the reversal economy score (2026-12-15); the defender's wake-up option and its 3 s EV (def_*, ev_*; shotokan/wakeup.py, cli.py wakeup backfill, 2026-12-16)"),
    'burnout_events': ('facts', "ingest step 'burnout' (shotokan/burnout.py)", 'captures (cli.py burnout backfill)',
                       "Every burnout: the cause (block / spend / hit) from the Drive drop that emptied the gauge, both players' state at its start (gamestate.state_at), recovery, damage / chip / Drive Impact stuns during it, the round result (2026-12-16)"),
    'round_states': ('facts', "ingest step 'timeline' (shotokan/timeline.py)", 'captures (cli.py timeline backfill)',
                     "The game-state timeline (T-36): one row per event (round start / end, combo end, knockdown, wake-up, burnout start / end, super, Drive Impact, Drive spend, neutral reset) and a tick every 60 live frames (under 40 on the round timer until T-12; the whole round since, TICK_UNDER = 100), with both players' health, Drive, super, burnout, position, wall distance and cornered (gamestate.state_at), the score before the round and the round's winner; local only, not in the snapshot (2026-12-16)"),
    'drive_impact_events': ('facts', "ingest step 'driveimpact' (shotokan/driveimpact.py)", 'captures (cli.py driveimpact backfill)',
                            "Every Drive Impact (T-162): context (combo / answer to Drive Impact / wake-up / vs committed move / cold read), the game-state flags, both players' Drive and burnout, distance, the opponent's action and frames into it (read / likely reaction), the outcome (hit / crumple / wall stun / broke their armor / armor broken / blocked and plus / blocked / blocked and punished / perfect parried / whiffed), block advantage and net damage; local only, not in the snapshot (2026-12-21)"),
    'install_activations': ('facts', "ingest step 'install' (shotokan/install.py)", 'captures (cli.py install backfill)',
                            "Every install activation (Juri SA2 Feng Shui Engine, Guile SA2 Solid Puncher, Blanka SA2 Lightning Beast, C.Viper SA1 Limit Decoupler, Jamie SA2 The Devil's Song, Yasmine SA2 Nakatagong Lakas): context, the super's result, the install's start / end frames, state, damage and pressure during it; the install flag on pressure_strings / oki_strings / pokes / press_outcomes (2026-12-16)"),
    'rekka_chains': ('facts', "ingest step 'rekka' (shotokan/rekka.py)", 'captures (cli.py rekka backfill)',
                     "Every rekka attempt (T-110 / T-125; the definition per character in rekka.REKKAS): first-stage label, strength, enhanced, branch, the last stage reached, per stage the result and measured advantage, and after each blocked stage the defender's real choice (pressed / waited / walked forward / walked back ...), what came of it and its damage, and the kind (rekka / rekka-like) (2026-12-17; T-125: Yasmine's Daloy ng Tubig too, as rekka-like)"),
    'move_obs': ('facts', "ingest step 'moveframes' (shotokan/moveframes.py)", 'captures (cli.py frames backfill)',
                 "What each set's captures showed of every move, keyed by the game's action id of the move's root (T-114): starts, the Classic input vote and 2-bar drain (the id map), total frames, contacts, advantage samples by state (normal / Drive Rush / burnout), damage, Drive and super gauge changes, hitstop, projectile spawn, chain parts, cancels, knockdown advantage (2026-12-17)"),
    'move_frames': ('aggregates', 'cli.py frames build (shotokan/moveframes.py)', 'move_obs (cli.py frames build)',
                    "Our own move property reference per patch, character and move id, one row per field, with samples, agreement, range, few-samples, carried and changed marks (T-114), and varies (height / spacing: T-128; the state values, hit effects and best meaty values are internal, never exported); exported to tools/frame_data/move_frames.json for the site and the MCP (2026-12-17)"),
    'confirm_obs': ('facts', "ingest step 'confirm' (shotokan/confirm.py)", 'captures (cli.py confirm backfill)',
                    "Per set, player and ground button (by the game's action id): when its cancels started and which normals comboed after it, what the hit confirm windows are measured from (T-313)"),
    'confirm_chances': ('facts', "ingest step 'confirm' (shotokan/confirm.py)", 'captures + hits (cli.py confirm backfill)',
                        'Every chance to hit confirm: a first contact with a ground button, or a string of 2+ lights; what the player did next and when, by hit and block (T-313; games that mark every punish counter)'),
    'confirm_windows': ('aggregates', 'cli.py confirm build (shotokan/confirm.py)', 'confirm_obs + move_frames.json (cli.py confirm build)',
                        'Hit confirm and hit observation window per button for cancels, and per real follow-up for links, measured or calculated, from our own measurements only (T-313)'),
    'knockdowns': ('facts', "ingest step 'safejump' (shotokan/safejump.py)", 'captures + wake_ups (cli.py safejump backfill; classes: safejump rescore)',
                   "Every knockdown: knockdown advantage, the attacker's first oki choice, the oki jump frame by frame (safe / meaty / late / empty / setup jump), the defender's parry (perfect vs regular), the jump's contact, landing advantage, Drive lost, the attacker's next press (2026-12-16)"),
    'usage': ('facts', 'ingest', 'captures', 'move usage per game'),
    'press_outcomes': ('facts', 'capture_extras', 'captures', 'decision presses and what they led to'),
    'fireball_rushes': ('facts', 'capture_extras', 'captures', 'fireball > Drive Rush sequences'),
    'capture_extras_done': ('facts', 'capture_extras', 'captures', 'which captures capture_extras has processed'),
    'corner_time': ('facts', 'corner_time', 'captures', 'corner frames per round'),
    'lethal_chances': ('facts', 'lethal_check', 'facts', 'kill chances and the route that would have killed'),
    'set_stats': ('aggregates', 'ingest', 'facts', 'per set and player, one row per metric (see metric_defs)'),
    'game_stats': ('aggregates', 'ingest', 'facts', 'set_stats per game, with the character'),
    'spectra': ('aggregates', 'spectra_backfill / quick_review_reads', 'facts', 'behaviour spectra 1-5 per set and player'),
    'spectra_raw': ('aggregates', 'spectra_backfill', 'facts', 'raw spectrum inputs (axes and their qualifiers, 2026-12-17)'),
    'style_labels': ('aggregates', 'spectra_backfill / quick_review_reads (spectra.store)', 'facts', 'style labels per set and player from the spectra (2026-12-17)'),
    'reads': ('aggregates', 'ingest / quick_review_reads', 'facts + review_docs', 'player reads per set'),
    'habits': ('aggregates', 'ingest / quick_review_reads', 'facts + review_docs', 'habits per set'),
    'player_archetypes': ('aggregates', 'player_archetype', 'aggregates', 'pooled archetype per player and character'),
    'player_baseline': ('aggregates', 'player_baseline', 'aggregates', "the configured player's set vs their previous 7 days"),
    'character_combos': ('aggregates', 'character_combos', 'facts', 'combo sheets per character'),
}

PRECIOUS = [t for t, v in TABLES.items() if v[0] == 'review'] + ['player_flags']
