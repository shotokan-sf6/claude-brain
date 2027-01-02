"""The metrics registry: every number SHOTOKAN shows, defined once.

Each Metric says what it is (label, group, meaning), how it is computed from the stored per-set counters in
set_stats / game_stats (num, den), and how it is scaled:
  count  a counter, shown per round by default (sum(num) / sum(rounds)); per='game' or per='set' when a page needs it.
         A count with `den` is per round over that base instead of all rounds (2026-12-16, T-61: the counter-hit and
         punish-counter counts are per round of the games whose capture has the counter flags, den 'cf_rounds')
  rate   a percentage: 100 * sum(num) / sum(den), pooled over sets (not a mean of per-set rates)
  ratio  a plain ratio: sum(num) / sum(den) (e.g. damage per decision press)
  gap    percentage points: the rate num / den minus the rate num2 / den2, each pooled over sets (hit confirms: the share on hit
         minus the share on block; T-313, 2026-12-31)
  share  a stored per-set share (0-1) of damage taken, shown as a percentage
  base   a denominator or exposure counter (rounds, chances, windows); shown as "n"
  min_n  (any rate or gap) no value under this many in den, and in den2 (a rate may name den2 for this alone: the hit share beside the
         block share needs enough of both)
  value  computed from other tables (resources, hits) by the code named in `source`; the registry holds its definition

ensure() copies this registry into sf6.db's metric_defs table and publish copies it into the snapshot, so the tools,
the site, MCP and reports all read one definition. metric_defs.internal (T-181, 2026-12-22) is 1 for the keys in INTERNAL
(kept in the registry and the band / findings work, left out of what readers see); the site and MCP read the flag instead of
keeping their own copy of the list. To add a metric: add it here (and compute its stored counter in
shared_core_db.set_stats if it is new), then `py cli.py db migrate` refreshes metric_defs. docs/metrics.md is generated
from this file (`py cli.py docs`).

Naming (2026-12-10): the stored counters keep their historical names. Two families are easy to confuse:
  jump_ins_*  jumps the player FACED (the opponent jumping at them): anti-air numbers
  jumps_in_*  the player's OWN jumps at the opponent
"""
from dataclasses import dataclass, field

KINDS = ('count', 'rate', 'ratio', 'gap', 'share', 'base', 'value')
GROUPS = ('Base', 'Button economy', 'Offense', 'Drive', 'Defense', 'Neutral', 'Damage taken', 'Position')


@dataclass(frozen=True)
class Metric:
    key: str
    label: str
    group: str
    kind: str
    num: str = None
    den: str = None
    per: str = None
    better: str = None          # 'higher' | 'lower' | None (neither is better by itself)
    meaning: str = ''
    since: str = '2026-12-10'
    aliases: tuple = field(default=())   # older keys used by pages / scripts for the same metric
    num2: str = None            # kind gap: the second rate, taken from the first
    den2: str = None
    min_n: int = None           # no value under this many in den (and den2)

    def __post_init__(self):
        assert self.kind in KINDS, self.key
        assert self.group in GROUPS, (self.key, self.group)
        assert (self.kind == 'gap') == bool(self.num2) and (self.den2 or not self.num2) and (not self.den2 or self.num2 or self.min_n), self.key
        if self.kind == 'count' and self.per is None:
            object.__setattr__(self, 'per', 'round')

    def row(self):
        """The metric_defs row; internal is 1 when the key is in INTERNAL (T-181)."""
        return (self.key, self.label, self.group, self.kind, self.num, self.den, self.per, self.better, self.meaning, self.since,
                ','.join(self.aliases) or None, int(self.key in INTERNAL), self.num2, self.den2, self.min_n)

    def stored(self):
        """The set_stats metric names this one reads."""
        return [x for x in (self.num, self.den, self.num2, self.den2) if x]


def C(key, label, group, better=None, meaning='', num=None, **kw):
    return Metric(key, label, group, 'count', num=num or key, better=better, meaning=meaning, **kw)


def R(key, num, den, label, group, better=None, meaning='', **kw):
    return Metric(key, label, group, 'rate', num=num, den=den, better=better, meaning=meaning, **kw)


def B(key, label, meaning=''):
    return Metric(key, label, 'Base', 'base', num=key, meaning=meaning)


# Install tracking (2026-12-16, shotokan/install.py, table install_activations; shog approved via Discord). Counters inst_* exist only
# for the six install characters' games, so the rates are theirs; per-round counts read 0 for everyone else.
INSTALLS_NAMED = ("Juri SA2 Feng Shui Engine, Guile SA2 Solid Puncher, Blanka SA2 Lightning Beast, C.Viper SA1 Limit Decoupler, "
                  "Jamie SA2 The Devil's Song, Yasmine SA2 Nakatagong Lakas")
_INST_CTX = (('combo', 'in a combo', 'cancelled from the player\'s own move on hit'),
             ('knockdown', 'on a knockdown', 'the opponent knocked down or falling into a knockdown, the player free (oki)'),
             ('wakeup', 'on wake-up', 'the player got up in the 20 frames before'),
             ('after_block', 'after blocking', 'the player left blockstun in the 20 frames before'),
             ('blocked_string', 'after a blocked string', "the opponent was blocking in the 20 frames before (the player's own string)"),
             ('after_hit', 'after a hit', 'the opponent was hit just before and no combo or knockdown followed'),
             ('neutral', 'in neutral', 'none of the above'))
INSTALL_METRICS = [
    C('install_activations', 'Install activations', 'Offense', None, num='inst_n', since='2026-12-16',
      meaning=f'Activations of the character\'s install super ({INSTALLS_NAMED}), from the capture\'s install timer. Per round.'),
] + [C(f'install_{_k}', f'Install activations {_lab}', 'Offense', None, num=f'inst_ctx_{_k}', since='2026-12-16',
       meaning=f'Install activations ({INSTALLS_NAMED}) {_lab}: {_what}. Per round.') for _k, _lab, _what in _INST_CTX] + [
    B('inst_decided', 'Install activations in decided rounds', 'Activations that started an install, in rounds with a winner: the base of Rounds won after an install.'),
    B('inst_ps_followups', 'Pressure follow-ups while installed', 'Follow-up presses in pressure strings that started during the install.'),
    B('inst_oki_followups', 'Oki follow-ups while installed', 'Follow-up presses in oki strings that started during the install.'),
    R('install_failed_pct', 'inst_failed', 'inst_n', 'Install supers that never started the install (%)', 'Offense', 'lower', since='2026-12-16',
      meaning=f'Of the install supers ({INSTALLS_NAMED}) started, the share whose install timer never ran: hit out of it, or Jamie at drink level 4 (no timer).'),
    C('install_secs', 'Seconds installed', 'Offense', None, num='inst_secs', since='2026-12-16',
      meaning="Seconds with the install running (capture frames; the game's install timer freezes in hitstop), per round."),
    Metric('install_secs_per', 'Seconds per install', 'Offense', 'ratio', num='inst_secs', den='inst_n', since='2026-12-16',
           meaning='Seconds installed per activation (from the timer start to its end, the round end or a refresh).'),
    Metric('install_dmg_dealt_per', 'Damage dealt per install', 'Offense', 'ratio', num='inst_dmg_dealt', den='inst_n', better='higher', since='2026-12-16',
           meaning="The opponent's life lost during the install (recoverable damage included), per activation."),
    Metric('install_dmg_taken_per', 'Damage taken per install', 'Offense', 'ratio', num='inst_dmg_taken', den='inst_n', better='lower', since='2026-12-16',
           meaning="The player's life lost during the install, per activation."),
    Metric('install_dps', 'Damage dealt per second installed', 'Offense', 'ratio', num='inst_dmg_dealt', den='inst_secs', better='higher', since='2026-12-16'),
    Metric('install_combos_per', 'Combos landed per install', 'Offense', 'ratio', num='inst_combos', den='inst_n', better='higher', since='2026-12-16',
           meaning='Combos the player started (first hits) during the install, per activation.'),
    R('install_round_won_pct', 'inst_won', 'inst_decided', 'Rounds won after an install (%)', 'Offense', 'higher', since='2026-12-16',
      meaning='Per activation that started an install, in a round with a winner: the player won the round.'),
    Metric('install_pressure_strings_per', 'Pressure strings per install', 'Offense', 'ratio', num='inst_ps_strings', den='inst_n', since='2026-12-16',
           meaning='Pressure strings (from a button blocked in neutral) that started during the install, per activation.'),
    R('install_pressure_frame_trap_pct', 'inst_ps_frame_traps', 'inst_ps_followups', 'Pressure follow-ups that frame trap, installed (%)', 'Offense', 'higher', since='2026-12-16',
      meaning='As Pressure follow-ups that frame trap, for strings that started during the install.'),
    R('install_pressure_gapped_pct', 'inst_ps_gapped', 'inst_ps_followups', 'Pressure follow-ups with a gap, installed (%)', 'Offense', None, since='2026-12-16'),
    R('install_pressure_throw_pct', 'inst_ps_throws', 'inst_ps_followups', 'Pressure follow-ups that throw, installed (%)', 'Offense', None, since='2026-12-16',
      meaning='Throws after a blocked press, in pressure strings that started during the install.'),
    R('install_pressure_frame_trap_hit_pct', 'inst_ps_ft_hits', 'inst_ps_frame_traps', 'Pressure frame traps that hit, installed (%)', 'Offense', 'higher', since='2026-12-16'),
    R('install_pressure_landed_pct', 'inst_ps_landed', 'inst_ps_strings', 'Pressure strings that landed, installed (%)', 'Offense', 'higher', since='2026-12-16',
      meaning='Pressure strings started during the install that landed a strike, a throw or a hit after a shimmy (as Pressure strings that landed).'),
    Metric('install_oki_strings_per', 'Oki strings per install', 'Offense', 'ratio', num='inst_oki_strings', den='inst_n', since='2026-12-16'),
    R('install_oki_frame_trap_pct', 'inst_oki_frame_traps', 'inst_oki_followups', 'Oki follow-ups that frame trap, installed (%)', 'Offense', 'higher', since='2026-12-16'),
    R('install_oki_throw_pct', 'inst_oki_throws', 'inst_oki_followups', 'Oki follow-ups that throw, installed (%)', 'Offense', None, since='2026-12-16'),
    Metric('install_pokes_per', 'Pokes per install', 'Offense', 'ratio', num='inst_pokes', den='inst_n', since='2026-12-16',
           meaning='Ground normals pressed in neutral (any class) during the install, per activation.'),
    R('install_poke_hit_pct', 'inst_poke_hits', 'inst_pokes', 'Pokes that hit, installed (%)', 'Offense', 'higher', since='2026-12-16'),
    R('install_poke_got_hit_pct', 'inst_poke_got_hit', 'inst_pokes', 'Pokes that got hit, installed (%)', 'Offense', 'lower', since='2026-12-16'),
    Metric('install_presses_per_sec', 'Decision presses per second installed', 'Offense', 'ratio', num='inst_presses', den='inst_secs', since='2026-12-16',
           meaning='Decision presses (the opponent not hit, knocked down or getting up) during the install, per second installed.'),
    R('install_press_landed_pct', 'inst_press_hits', 'inst_presses', 'Decision presses that landed, installed (%)', 'Offense', 'higher', since='2026-12-16'),
]

LENSES = ["Counter-hit at mid range", "Walked in", "Hit walking back", "Hit standing still", "Thrown walking forward",
          "Thrown walking back", "Thrown standing still", "Jumped in on (no anti-air)", "Jumped", "Blocking, opened up",
          "Challenging okizeme", "Challenging pressure", "Pressed after turn ended",
          # T-146 (2026-12-20): "Own offense beaten by a reversal" split by what beat the offense (shotokan/revlens.py)
          "Own offense beaten by an invincible reversal", "Own offense beaten by a wake-up button",
          "Unsafe move punished", "Drive Rush / Impact checked", "Whiff punished",
          "Whiffed throw punished", "Throw tech punished",   # 2026-12-26: whiff punishes exclude throws (shotokan/revlens.throw_lens)
          "Neutral skip", "Unclear / super"]
SITUATIONS = ["neutral", "pressure", "oki", "punish", "defense"]
# T-146 (shog, 2026-12-19): the two lenses that replaced "Own offense beaten by a reversal" (shotokan/revlens.py)
_LENS_NOTE = {
    "Whiff punished": " Whiffed throws and throw techs left it for their own lenses on 2026-12-26.",
    "Whiffed throw punished": " A normal throw that missed, punished in its recovery (part of \"Whiff punished\" until 2026-12-26).",
    "Throw tech punished": " A throw tech pressed after blocking or on wake-up that missed, punished in its recovery: likely a shimmy"
        " (part of \"Whiff punished\" until 2026-12-26).",
    "Own offense beaten by an invincible reversal":
        " The attacker's move came out of wake-up (or, a special / super, straight out of blockstun) and was a Drive Reversal or a"
        " special / super frame data marks fully or strike invincible, or armored / countering, from frame 1 (T-146, 2026-12-20;"
        " with the wake-up button lens it was one lens, \"Own offense beaten by a reversal\", until then).",
    "Own offense beaten by a wake-up button":
        " The attacker's move came out of wake-up (or, a special / super, straight out of blockstun) and was not invincible from"
        " frame 1: a normal (lights included), a throw, a special / super frame data says isn't invincible, or one frame data"
        " doesn't have (T-146, 2026-12-20; split from \"Own offense beaten by a reversal\").",
}

# the light-confirm rates' shared meaning (T-66, 2026-12-16); {how}: how the light landed
_LC = ("A chance is a ground light (5LP, 2LP, 5LK, 2LK) of the player's that landed {how}, in a game whose capture carries the "
       "counter flags (capture_replay v3.6, 2026-12-04, on), not on oki and not right after a raw Drive Rush or perfect parry, "
       "where the character's route library had a combo from that light (a step past lights) that the start allows "
       "(clean hit < counter hit < punish counter), the position, the distance and the player's Drive and super fit "
       "(lethal_check.light_confirm, the same rule as the T-53 measurement). Converted: the route taken has a step past lights.")

ALL = [
    # ---- base counters (denominators and exposure)
    B('rounds', 'Rounds played', 'Rounds in the set, from games.round_winners. The denominator for every per-round count.'),
    B('games', 'Games played'),
    B('cf_rounds', 'Rounds with counter flags', "Rounds in games whose capture carries the game's counter flags (capture_replay v3.6, 2026-12-04, on): the per-round base of Counter hits, Punish counters and Burnouts from being hit: punish counter (T-61, 2026-12-16)."),
    B('fireball_rounds_short', 'Rounds that ran out of projectile slots', "Rounds that used the last work slot the capture script read before v4.0 (slot 16): "
      "projectiles after it are missing, so these rounds' fireball counts are 'at least'; they stay in every metric (T-197, 2026-12-23)."),
    B('cf_games', 'Games with counter flags', "Games whose capture carries the game's counter flags (game_stats: 1 or 0 per game; shotokan/counterflags.py, T-61, 2026-12-16)."),
    B('press_rounds', 'Rounds with presses counted', 'Rounds the press counter covered (normally = rounds).'),
    B('after_block_n', 'Times out of blockstun', 'Each time the player left blockstun after a blocked string (timings, event "after block").'),
    B('wake_up_n', 'Wake-ups', 'Each knockdown the player woke up from (timings, event "wake-up").'),
    B('jump_ins_free', 'Jumps faced while free to anti-air', 'Opponent jumps (forward / neutral) at this player when the player was not busy. Arc specials left out since 2026-12-16 (arc_faced_free), and since 2027-01-01 the jumps the player\'s own fireball hit (jump_ins_by_fireball): there was nothing left to answer.'),
    B('jump_ins', 'Jumps faced', 'All opponent jumps at this player (arc specials left out since 2026-12-16: arc_faced).'),
    B('punish_windows_close', 'Block punish windows (stand-still)', 'A block punish: punishing a move that was blocked and is unsafe on block (the defender is in blockstun next to the attacker), as against a whiff punish (the recovery of a move that missed completely, 15+ frames). Blocked moves at -5 or worse within close range (T-158, 2026-12-20); unpunished windows no starter fast enough could reach from where the defender stood are left out (punish.window_reach, 2026-12-16). With movement: punish_windows_close_mv.'),
    B('punish_windows_mid', 'Mid block-punish windows (stand-still)', 'Blocked moves at -5 or worse at mid range; unpunished windows no starter fast enough could reach from where the defender stood are left out (punish.window_reach, 2026-12-16). With movement: punish_windows_mid_mv. Internal (T-158, 2026-12-20): readers see one figure, block punishes (close range only); ranged windows are named in reviews only as a leak.'),
    B('punish_windows_close_mv', 'Block punish windows (with movement)', 'The block punish windows again, an unpunished one left out only when no starter reaches even after the defender walks, forward dashes or (with a Drive bar) Drive Rushes in first, movement and startup inside the window (punish.window_reach moving=True, shotokan/approach.py; T-106, 2026-12-18).'),
    B('punish_windows_mid_mv', 'Mid block-punish windows (with movement)', 'The mid windows again, an unpunished one left out only when no starter reaches even after the defender walks, forward dashes or (with a Drive bar) Drive Rushes in first, movement and startup inside the window (punish.window_reach moving=True, shotokan/approach.py; T-106, 2026-12-18). Internal (T-158, 2026-12-20): readers see one figure, block punishes (close range only); ranged windows are named in reviews only as a leak.'),
    B('whiff_chances', 'Whiff-punish chances', 'Opponent whiffs with a window of 15+ frames, the player free and in reach, or punished '
      '(T-137, 2026-12-18: a landed punish counts whatever the reach estimate says; reach to the whiffed limb, from the box '
      'libraries or a learned front for whiffers without one).'),
    C('whiffs', 'Own whiffs', 'Neutral', 'lower', "The player's whiffed ground normals (throws counted apart since 2026-12-12)."),
    C('neutral_pokes', 'Neutral pokes', 'Neutral', None, "Medium and heavy normals that can't be cancelled, pressed in neutral outside an oki or pressure string, per round: the raw value of the Poke volume spectrum (scored there against the character's average; T-76, 2026-12-17).", num='pokes', since='2026-12-17'),
    C('uncancelled_2mk', 'Uncancelled 2MK', 'Neutral', None, "A cancellable 2MK (that character's 2MK has been seen cancelled in the captures) pressed in neutral and not cancelled, per round: its cancel can't be hit-confirmed, so a single 2MK is a poke-like use of an offense starter. Counted apart from Poke volume, which leaves cancellable mediums out. Other mediums count only when named as unconfirmable (behavior.UNCONFIRMABLE, empty so far). 2026-12-17.", since='2026-12-17'),
    B('neutral_2mk', 'Neutral cancellable 2MKs', "Cancellable 2MKs (and moves in behavior.UNCONFIRMABLE) pressed in neutral, cancelled or not: the base of Uncancelled 2MK (shotokan/uncancelled.py)."),
    B('tech_whiff_chances', 'Whiffed throw techs to punish', "Opponent throw tech attempts that whiffed (out of blockstun or on wake-up), window 15+ frames, the player free and in reach."),
    B('throw_whiff_chances', 'Whiffed throws to punish', 'Opponent offensive throws that whiffed, window 15+ frames, the player free and in reach.'),
    B('own_tech_whiffs', 'Own whiffed throw techs', "The player's throw tech attempts that whiffed."),
    B('own_throw_whiffs', 'Own whiffed throws', "The player's offensive throws that whiffed."),
    B('lethal_chances', 'Lethal chances', 'Hits after which a library route would have killed.'),
    B('active_frames', 'Active frames', 'Frames of play counted for corner time.'),
    B('oki_followups', 'Oki follow-up presses', 'Presses after the first in an oki string (the string ends on a non-plus button or the third light; 2026-12-13).'),
    B('oki_strings', 'Oki strings', "Wake-ups where the player pressed a button within the oki window (40f before to 30f after the wake-up) and the first press was active within 12 frames of the defender's first free frame (later is not oki; T-167, 2026-12-21)."),
    B('pressure_followups', 'Pressure follow-up presses', 'Presses after the opener in a pressure string (a string from a button blocked in neutral; 2026-12-13).'),
    B('pressure_strings', 'Pressure strings', 'Strings that started from a button the defender blocked while free (not on wake-up).'),
    B('sc_p_early_n', 'Pressure strings, first third of the set', 'Strings counted for structure and conditioning (sets with 6+ pressure strings; 2026-12-13).'),
    B('sc_p_late_n', 'Pressure strings, last third of the set', 'Strings counted for structure and conditioning (sets with 6+ pressure strings; 2026-12-13).'),
    B('sc_o_early_n', 'Oki strings, first third of the set', 'Strings counted for structure and conditioning (sets with 6+ oki strings; 2026-12-13).'),
    B('sc_o_late_n', 'Oki strings, last third of the set', 'Strings counted for structure and conditioning (sets with 6+ oki strings; 2026-12-13).'),
    B('sc_cond_n', 'Second-half oki strings after 2+ early oki throws', 'Oki strings in the second half of sets where 2+ oki throws landed in the first half (2026-12-13).'),
    B('sc_nocond_n', 'Second-half oki strings, no early oki throw', 'Oki strings in the second half of sets where no oki throw landed in the first half (2026-12-13).'),
    B('pokes', 'Pokes', "Medium and heavy normals that can't be cancelled, pressed in neutral outside an oki or pressure string (2026-12-13)."),
    B('neutral_lights', 'Lights in neutral', 'Light normals pressed in neutral outside an oki or pressure string (2026-12-13).'),
    B('neutral_cancellables', 'Cancellable normals in neutral', 'Medium and heavy normals that can be cancelled (cancel_measure.py), pressed in neutral outside an oki or pressure string (2026-12-13).'),
    B('blocks_vs_plus', 'Blocked a plus move', 'Exits from blockstun where the attacker was plus (measured, else wiki; a chain or cancel counts as plus).'),
    B('blocks_vs_minus', 'Blocked a minus move', 'Exits from blockstun where the attacker was minus.'),

    # ---- button economy
    C('decision_presses', 'Decision presses', 'Button economy', None,
      'Button presses while the opponent was not being hit or knocked down (Theory #4).', aliases=('decision_presses_pr', 'decision_presses_per_round')),
    C('jumps_in', 'Own jumps at the opponent', 'Neutral', None, "This player's forward / neutral jumps at the opponent (not jumps faced). Since 2026-12-16 C. Viper's super jump cancels are left out (her super jumps from neutral count), and so are arc specials (arc_own)."),
    C('super_jump_cancels', 'Super jump cancels', 'Neutral', None, since='2026-12-16',
      meaning="C. Viper's High Jump (super jump, 1 Drive bar) cancelled out of a normal or Seismic Hammer that left the ground: combo and "
              "blockstring extensions, not jump-ins (jump_ins.cancel_from). 0 for every other character (no super jump in the game's move lists)."),
    C('super_jumps_raw', 'Super jumps from neutral', 'Neutral', None, since='2026-12-16',
      meaning="C. Viper's super jumps at the opponent that weren't a cancel (counted in Own jumps at the opponent too)."),
    Metric('damage_per_press', 'Damage per decision press', 'Button economy', 'ratio', num='damage_dealt', den='decision_presses',
           better='higher', meaning='Damage dealt divided by decision presses.', aliases=('dmg_per_press',)),
    C('damage_dealt', 'Damage dealt', 'Button economy', 'higher', aliases=('damage_dealt_pr',)),
    C('damage_taken', 'Damage taken', 'Defense', 'lower', aliases=('damage_taken_pr',)),
    C('presses', 'All presses', 'Button economy'),

    # ---- offense
    C('counter_hits', 'Counter hits', 'Offense', 'higher', num='cf_counter_hits', den='cf_rounds',
      meaning="Hits that landed as a counter hit (the game's counter_dm_flag), per round (T-61, 2026-12-16): only games whose capture carries the game's counter flags (capture_replay v3.6, 2026-12-04, on); older captures' estimate is left out, so the base is Rounds with counter flags (cf_rounds)."),
    C('punish_counters', 'Punish counters', 'Offense', 'higher', num='cf_punish_counters', den='cf_rounds',
      meaning="Hits that landed as a punish counter (the game's counter_fw_flag: the victim caught in a move's recovery), per round (T-61, 2026-12-16): only games whose capture carries the game's counter flags (capture_replay v3.6, 2026-12-04, on); older captures' estimate is left out, so the base is Rounds with counter flags (cf_rounds)."),
    C('throws', 'Throws landed', 'Offense', 'higher', 'Throws that connected (offensive throws; not throw techs).'),
    C('tech_whiff_punishes', 'Throw techs punished', 'Offense', 'higher', "The opponent's whiffed throw tech attempts the player punished (shimmy punishes; any window).", since='2026-12-12'),
    R('throw_tech_punish_pct', 'tech_whiff_chance_punishes', 'tech_whiff_chances', 'Throw techs punished, when free to (%)', 'Offense', 'higher', since='2026-12-12'),
    C('dolls', 'Blanka-chan dolls', 'Offense', None, 'Dolls put out (Blanka; from the projectile log).', since='2026-12-12'),
    C('doll_oki', 'Doll oki setups', 'Offense', 'higher', 'Dolls put out while the opponent was knocked down.', since='2026-12-12'),
    R('doll_oki_hit_pct', 'doll_oki_hit', 'doll_oki', 'Doll oki setups that hit (%)', 'Offense', 'higher', since='2026-12-12',
      meaning='The opponent lost health (not chip while blocking) before the Blanka did, while the doll was out or within 30 frames of it ending.'),
    R('doll_oki_got_hit_pct', 'doll_oki_got_hit', 'doll_oki', 'Doll oki setups where the Blanka got hit first (%)', 'Offense', 'lower', since='2026-12-12'),
    Metric('doll_oki_net_per', 'Net damage per doll oki setup', 'Offense', 'ratio', num='doll_oki_net', den='doll_oki', better='higher', since='2026-12-12'),
    C('throw_whiff_punishes', 'Whiffed throws punished', 'Offense', 'higher', "The opponent's whiffed offensive throws the player punished.", since='2026-12-12'),
    R('throw_whiff_punish_pct', 'throw_whiff_chance_punishes', 'throw_whiff_chances', 'Whiffed throws punished, when free to (%)', 'Offense', 'higher', since='2026-12-12'),
    C('combo_drive_rush_cancel', 'Combo Drive Rush cancels (on hit)', 'Offense', 'higher', 'Drive Rush cancels inside a combo (3 bars, or the rest of the gauge under 3 bars: a cancel that burns out counts; 2026-12-16).'),
    R('lethal_pct', 'lethals_converted', 'lethal_chances', 'Lethal chances converted (%)', 'Offense', 'higher', aliases=('lethal_rate',)),
    C('lethal_super_unspent', 'Missed lethals: super left unspent', 'Offense', 'lower', 'Missed lethals whose killing route spends a super while the route taken spent none (may be a missed super input).', since='2026-12-13'),
    C('lethal_missed_burnout', 'Missed lethals that burned out', 'Offense', 'lower', 'Missed lethals whose route taken burned the player out.', since='2026-12-13'),
    C('lethal_missed_confirm', 'Missed lethals: no confirm', 'Offense', 'lower', 'Missed lethals where the hit was not confirmed into a combo (lethal_check.py miss_kind).', since='2026-12-13'),
    C('lethal_wrong_route', 'Missed lethals: wrong route', 'Offense', 'lower', 'Missed lethals where a combo was done but a library route would have killed.', since='2026-12-13'),
    # Light confirms (T-66, 2026-12-16; lethal_check.light_confirm, written with the lethal check): ground lights turned into a combo
    # when the library had one, by how the light landed. Flagged captures only.
    B('lcf_ch_n', 'Counter-hit light confirm chances', "Ground lights that landed as a counter hit with a combo available (the base of Counter-hit lights confirmed; T-66, 2026-12-16)."),
    B('lcf_pc_n', 'Punish-counter light confirm chances', "Ground lights that landed as a punish counter with a combo available (the base of Punish-counter lights confirmed; T-66, 2026-12-16)."),
    B('lcf_clean_n', 'Clean light confirm chances', "Ground lights that landed as a clean hit with a combo available (the base of Clean lights confirmed; T-66, 2026-12-16)."),
    B('lcf_ch_route_n', 'Counter-hit lights with a counter-hit-only route', "Counter-hit light confirm chances where the library had a route whose links need exactly a counter hit (the base of Counter-hit-only routes taken; T-66, 2026-12-16)."),
    R('ch_light_confirm_pct', 'lcf_ch_combo', 'lcf_ch_n', 'Counter-hit lights confirmed (%)', 'Offense', 'higher', since='2026-12-16',
      meaning=_LC.format(how='as a counter hit (the counter hit gives more hitstun than a clean hit, so a bigger confirm window)') +
              ' Notables convert about half; a skill gap even at the top.'),
    R('pc_light_confirm_pct', 'lcf_pc_combo', 'lcf_pc_n', 'Punish-counter lights confirmed (%)', 'Offense', 'higher', since='2026-12-16',
      meaning=_LC.format(how='as a punish counter (caught in a recovery: the biggest window, easy to see)')),
    R('clean_light_confirm_pct', 'lcf_clean_combo', 'lcf_clean_n', 'Clean lights confirmed (%)', 'Offense', 'higher', since='2026-12-16',
      meaning=_LC.format(how='as a clean hit') + ' For comparing with the counter-hit and punish-counter rates.'),
    R('ch_route_pct', 'lcf_ch_route_took', 'lcf_ch_route_n', 'Counter-hit-only routes taken (%)', 'Offense', 'higher', since='2026-12-16',
      meaning="Of the counter-hit light confirm chances where the library had a route whose links need exactly a counter hit "
              "(e.g. a light linking into a slower button only on counter hit), the share where the player's combo used a route "
              "that needs a counter hit (or more): the bigger route the counter hit opened, not the clean-hit route "
              "(lethal_check.route_need; T-66, 2026-12-16)."),
    R('oki_frame_trap_pct', 'oki_frame_traps', 'oki_followups', 'Oki follow-ups that frame trap (%)', 'Offense', 'higher', since='2026-12-13',
      meaning='Follow-up presses in an oki string that beat or trade with a 4f button (startup <= 4 + block advantage) or came as a blockstring.'),
    R('oki_gapped_pct', 'oki_gapped', 'oki_followups', 'Oki follow-ups with a gap (%)', 'Offense', None, since='2026-12-13',
      meaning='Follow-up presses a 4f button beats. Not always a mistake: a deliberate gap baits a press.'),
    R('oki_frame_trap_hit_pct', 'oki_frame_trap_hits', 'oki_frame_traps', 'Oki frame traps that hit (%)', 'Offense', 'higher', since='2026-12-13'),
    # Structure and conditioning (sf6-coach-shog Theory #2; shared_core_structure.py): the first third of a set's strings vs the last third
    # (sets with 6+ strings of that kind), and the second half after 2+ oki throws landed in the first half vs none. Set-level only.
    R('sc_pressure_shimmy_early_pct', 'sc_p_early_shimmy', 'sc_p_early_n', 'Structure: pressure shimmies, first third of the set (%)', 'Offense', None, since='2026-12-13',
      meaning='Pressure strings in the first third of the set that the attacker ended by walking back (shimmy).'),
    R('sc_pressure_shimmy_late_pct', 'sc_p_late_shimmy', 'sc_p_late_n', 'Structure: pressure shimmies, last third of the set (%)', 'Offense', None, since='2026-12-13'),
    R('sc_pressure_throw_early_pct', 'sc_p_early_throw', 'sc_p_early_n', 'Structure: throws inside pressure strings, first third (%)', 'Offense', None, since='2026-12-13',
      meaning='Pressure strings in the first third of the set with a throw after the first press.'),
    R('sc_pressure_throw_late_pct', 'sc_p_late_throw', 'sc_p_late_n', 'Structure: throws inside pressure strings, last third (%)', 'Offense', None, since='2026-12-13'),
    R('sc_pressure_landed_early_pct', 'sc_p_early_landed', 'sc_p_early_n', 'Structure: pressure strings that landed, first third (%)', 'Offense', 'higher', since='2026-12-13'),
    R('sc_pressure_landed_late_pct', 'sc_p_late_landed', 'sc_p_late_n', 'Structure: pressure strings that landed, last third (%)', 'Offense', 'higher', since='2026-12-13'),
    R('sc_oki_throw_early_pct', 'sc_o_early_throw', 'sc_o_early_n', 'Structure: oki strings opened with a throw, first third (%)', 'Offense', None, since='2026-12-13'),
    R('sc_oki_throw_late_pct', 'sc_o_late_throw', 'sc_o_late_n', 'Structure: oki strings opened with a throw, last third (%)', 'Offense', None, since='2026-12-13'),
    R('sc_oki_shimmy_early_pct', 'sc_o_early_shimmy', 'sc_o_early_n', 'Structure: oki shimmies, first third (%)', 'Offense', None, since='2026-12-13'),
    R('sc_oki_shimmy_late_pct', 'sc_o_late_shimmy', 'sc_o_late_n', 'Structure: oki shimmies, last third (%)', 'Offense', None, since='2026-12-13'),
    R('sc_oki_landed_early_pct', 'sc_o_early_landed', 'sc_o_early_n', 'Structure: oki strings that landed, first third (%)', 'Offense', 'higher', since='2026-12-13'),
    R('sc_oki_landed_late_pct', 'sc_o_late_landed', 'sc_o_late_n', 'Structure: oki strings that landed, last third (%)', 'Offense', 'higher', since='2026-12-13'),
    R('sc_conditioned_oki_landed_pct', 'sc_cond_landed', 'sc_cond_n', 'Conditioning: second-half oki landed after 2+ early oki throws (%)', 'Offense', 'higher', since='2026-12-13',
      meaning='Oki strings in the second half of sets where 2+ oki throws landed in the first half, that landed (strike or throw). A teched throw is not a landed throw (2026-12-15 fix; it counted before).'),
    R('sc_unconditioned_oki_landed_pct', 'sc_nocond_landed', 'sc_nocond_n', 'Conditioning: second-half oki landed, no early oki throw (%)', 'Offense', 'higher', since='2026-12-13'),
    Metric('sc_conditioned_oki_damage_per', 'Conditioning: second-half damage per oki string after 2+ early oki throws', 'Offense', 'ratio', num='sc_cond_damage', den='sc_cond_n', better='higher', since='2026-12-13'),
    Metric('sc_unconditioned_oki_damage_per', 'Conditioning: second-half damage per oki string, no early oki throw', 'Offense', 'ratio', num='sc_nocond_damage', den='sc_nocond_n', better='higher', since='2026-12-13'),
    # Tick-throw economy (shog, 2026-12-15; shotokan/tickthrow.py, ingest step 'tickthrow'): a Structure and Conditioning pair. Plant: tick
    # throws at +1 or worse (they lose to a jab); harvest: the opponent's presses after blocked lights and what frame traps / delayed
    # buttons earned there, after the set's first tick throw vs before (control: sets with no tick throw, first vs second half). Set-level only.
    C('tick_throws', 'Tick throws at +1 or worse', 'Offense', None, num='tt_n', since='2026-12-15',
      meaning="Throws right after the player's own blocked button (any button) at block advantage +1 or worse (measured, else the wiki's), recorded as the next press of an oki or pressure string. A throw at +1 or worse loses to a jab. A throw after a press that ended the string (a minus medium / heavy, the third light) isn't seen."),
    B('tt_lights', 'Own blocked lights at +1 or worse', "The player's blocked lights (5LP, 2LP, 5LK, 2LK) at +1 or worse inside oki and pressure strings (2026-12-15)."),
    R('tick_throw_share_pct', 'tt_light_throws', 'tt_lights', 'Throws right after an own blocked light at +1 or worse (%)', 'Offense', None, since='2026-12-15',
      meaning='How often the press after a blocked light at +1 or worse was a throw (the tick throw choice).'),
    R('tick_throw_landed_pct', 'tt_landed', 'tt_n', 'Tick throws at +1 or worse that landed (%)', 'Offense', 'higher', since='2026-12-15',
      meaning="Landed = a throw hit by the player in the string's window. A throw the opponent teched (the strings' result 'teched': held, no throw hit; or a throw tech event with no hit) counts as teched, not landed."),
    R('tick_throw_got_hit_pct', 'tt_got_hit', 'tt_n', 'Tick throws at +1 or worse that got hit (%)', 'Offense', 'lower', since='2026-12-15',
      meaning="The opponent's strike, usually a jab, beat the throw. Mirrors the focus item throw_at_disadvantage."),
    R('tick_throw_teched_pct', 'tt_teched', 'tt_n', 'Tick throws at +1 or worse that were teched (%)', 'Offense', None, since='2026-12-15'),
    R('tick_throw_whiffed_pct', 'tt_whiffed', 'tt_n', 'Tick throws at +1 or worse that whiffed (%)', 'Offense', 'lower', since='2026-12-15',
      meaning='Out of range (the blocked button pushed back), or the opponent backdashed or jumped; whiff punishes count in the exchange value.'),
    Metric('tick_throw_value_per', 'Exchange value per tick throw', 'Offense', 'ratio', num='tt_value', den='tt_n', better='higher', since='2026-12-15',
           meaning="Net damage of each tick throw's whole exchange: the throw's damage when it landed, minus the combo taken when it got hit or was whiff punished, plus the oki string that followed the knockdown (for whoever got it)."),
    Metric('tick_throw_economy', 'Tick-throw economy per tick throw', 'Offense', 'ratio', num='tt_econ', den='tt_n', better='higher', since='2026-12-15',
           meaning="Per set: the tick throws' exchange value + harvest uplift (exchange value per frame trap / delayed button after a blocked light, after the set's first tick throw minus before it, x the presses after; 0 when either side has none). Pooled per tick throw. Small samples per set: read it over many sets."),
    B('tt_uplift', 'Harvest uplift points', 'Per set: (exchange value per frame trap / delayed button after an own blocked light at +1 or worse, after the first tick throw - before it) x the presses after; 0 when either side has no press (2026-12-15).'),
    B('tt_pre_opp_n', 'Own blocked lights the opponent left, before the first tick throw', 'after_block rows: the player\'s blocked light at +1 or worse, not chained or cancelled, before the set\'s first tick throw (round timer order; 2026-12-15).'),
    B('tt_post_opp_n', 'Own blocked lights the opponent left, after the first tick throw', 'As tt_pre_opp_n, after the first tick throw (2026-12-15).'),
    R('tt_opp_press_pre_pct', 'tt_pre_opp_press', 'tt_pre_opp_n', 'Tick-throw harvest: opponent pressed after a blocked light, before the first tick throw (%)', 'Offense', None, since='2026-12-15',
      meaning="The opponent pressed a strike (not a throw tech, parry or jump) on leaving blockstun from the player's light at +1 or worse."),
    R('tt_opp_press_post_pct', 'tt_post_opp_press', 'tt_post_opp_n', 'Tick-throw harvest: opponent pressed after a blocked light, after the first tick throw (%)', 'Offense', None, since='2026-12-15'),
    B('tt_pre_trap_n', 'Frame traps / delayed buttons after a blocked light, before the first tick throw', "The player's next press after their own blocked light at +1 or worse, of kind frame trap or gapped (a deliberate delay or a sloppy gap: the data can't tell), before the set's first tick throw (2026-12-15)."),
    B('tt_post_trap_n', 'Frame traps / delayed buttons after a blocked light, after the first tick throw', 'As tt_pre_trap_n, after the first tick throw (2026-12-15).'),
    R('tt_trap_hit_pre_pct', 'tt_pre_trap_hit', 'tt_pre_trap_n', 'Tick-throw harvest: frame traps / delayed buttons that hit, before (%)', 'Offense', 'higher', since='2026-12-15'),
    R('tt_trap_hit_post_pct', 'tt_post_trap_hit', 'tt_post_trap_n', 'Tick-throw harvest: frame traps / delayed buttons that hit, after (%)', 'Offense', 'higher', since='2026-12-15'),
    R('tt_trap_got_hit_pre_pct', 'tt_pre_trap_got_hit', 'tt_pre_trap_n', 'Tick-throw harvest: frame traps / delayed buttons that got hit, before (%)', 'Offense', 'lower', since='2026-12-15'),
    R('tt_trap_got_hit_post_pct', 'tt_post_trap_got_hit', 'tt_post_trap_n', 'Tick-throw harvest: frame traps / delayed buttons that got hit, after (%)', 'Offense', 'lower', since='2026-12-15'),
    Metric('tt_trap_value_pre_per', 'Tick-throw harvest: exchange value per frame trap / delayed button, before', 'Offense', 'ratio', num='tt_pre_trap_value', den='tt_pre_trap_n', better='higher', since='2026-12-15',
           meaning='Net damage of the whole exchange per press (its combo or the combo taken, plus the oki after a knockdown).'),
    Metric('tt_trap_value_post_per', 'Tick-throw harvest: exchange value per frame trap / delayed button, after', 'Offense', 'ratio', num='tt_post_trap_value', den='tt_post_trap_n', better='higher', since='2026-12-15'),
    B('tt_ctl_early_opp_n', 'Control: own blocked lights the opponent left, first half (no tick throw)', 'Sets where the player threw no tick throw: as tt_pre_opp_n for the first half of the set\'s strings (2026-12-15).'),
    B('tt_ctl_late_opp_n', 'Control: own blocked lights the opponent left, second half (no tick throw)', 'As tt_ctl_early_opp_n, second half (2026-12-15).'),
    R('tt_ctl_opp_press_early_pct', 'tt_ctl_early_opp_press', 'tt_ctl_early_opp_n', 'Tick-throw control: opponent pressed after a blocked light, first half, no tick throw (%)', 'Offense', None, since='2026-12-15',
      meaning='How much the press rate drifts over a set without tick throws, to read the before / after split against.'),
    R('tt_ctl_opp_press_late_pct', 'tt_ctl_late_opp_press', 'tt_ctl_late_opp_n', 'Tick-throw control: opponent pressed after a blocked light, second half, no tick throw (%)', 'Offense', None, since='2026-12-15'),
    B('tt_ctl_early_trap_n', 'Control: frame traps / delayed buttons after a blocked light, first half (no tick throw)', 'As tt_pre_trap_n in sets with no tick throw by the player, first half of the set\'s strings (2026-12-15).'),
    B('tt_ctl_late_trap_n', 'Control: frame traps / delayed buttons after a blocked light, second half (no tick throw)', 'As tt_ctl_early_trap_n, second half (2026-12-15).'),
    R('tt_ctl_trap_hit_early_pct', 'tt_ctl_early_trap_hit', 'tt_ctl_early_trap_n', 'Tick-throw control: frame traps / delayed buttons that hit, first half (%)', 'Offense', 'higher', since='2026-12-15'),
    R('tt_ctl_trap_hit_late_pct', 'tt_ctl_late_trap_hit', 'tt_ctl_late_trap_n', 'Tick-throw control: frame traps / delayed buttons that hit, second half (%)', 'Offense', 'higher', since='2026-12-15'),
    Metric('tt_ctl_trap_value_early_per', 'Tick-throw control: exchange value per frame trap / delayed button, first half', 'Offense', 'ratio', num='tt_ctl_early_trap_value', den='tt_ctl_early_trap_n', better='higher', since='2026-12-15'),
    Metric('tt_ctl_trap_value_late_per', 'Tick-throw control: exchange value per frame trap / delayed button, second half', 'Offense', 'ratio', num='tt_ctl_late_trap_value', den='tt_ctl_late_trap_n', better='higher', since='2026-12-15'),
    # ---- round starts (shotokan/roundstart.py, ingest step roundstart; shog 2026-12-15). Opening window = round timer 95+
    #      (the first 5 s); first hit = the round's first hits row in it (a same-second mutual hit is a trade: no first hit);
    #      opening exchange = every hit within 6 s of the first hit. Set-level counters only.
    R('round_start_first_pct', 'rs_first', 'rounds', 'Round starts: landed the first hit in the first 5 s (%)', 'Neutral', 'higher', since='2026-12-15',
      meaning='Rounds where the player landed the first hit (combo) starting at round timer 95 or above, over rounds.'),
    R('round_start_opp_first_pct', 'rs_opp_first', 'rounds', 'Round starts: opponent landed the first hit in the first 5 s (%)', 'Neutral', 'lower', since='2026-12-15',
      meaning='Rounds where the opponent did. The rest of the rounds had no hit in the window or a trade (rs_trades).'),
    B('rs_trades', 'Round starts that opened with a trade', 'Both players\' first hits in the same second, each hitting the other\'s move: no first hit (2026-12-15).'),
    C('round_start_net', 'Round starts: net damage of the opening exchange per round', 'Neutral', 'higher', num='rs_net', since='2026-12-15',
      meaning='Player minus opponent damage over every hit starting within 6 s of the round\'s first hit in the first 5 s (the combo and its oki; a combo counts whole). A round with no hit in the window counts 0.'),
    B('rs_repeat_opps', 'Opponent openers tried again later in the set', 'Once an opener had landed first on the player in a set, each later round of the set in which the opponent tried that move again in the first 5 s (press_outcomes press or a hit); each opener counted on its own (2026-12-15).'),
    R('opener_repeat_pct', 'rs_repeat', 'rs_repeat_opps', "Round starts: opponent's opener landed again later in the set (%)", 'Neutral', 'lower', since='2026-12-15',
      meaning='Round-start adjustment (Elastic vs Inelastic on defense): of the rounds where the opponent tried an opener that had already landed first on the player in the set, the share where it landed again in the first 5 s.'),
    B('rs_carry_n', 'Own opening hits with a known position', 'Rounds where the player landed the first hit in the first 5 s and the exchange end position is known (combo_routes; 2026-12-15).'),
    R('round_start_carry_pct', 'rs_carry', 'rs_carry_n', 'Round starts: own opening hit left the opponent cornered (%)', 'Position', 'higher', since='2026-12-15',
      meaning='Cornered = the player\'s last hit in the opening exchange left the opponent within 0.75 squares (1.5 units) of the wall behind them and the opponent landed nothing after it. The opening hitter wins 74.0% of rounds when it does, 52.2% when not (11,647 rounds, 2026-12-16, obs-0077).'),
    B('rs_opp_carry_n', "Opponent's opening hits with a known position", 'Rounds where the opponent landed the first hit in the first 5 s and the exchange end position is known (2026-12-15).'),
    R('round_start_cornered_pct', 'rs_opp_carry', 'rs_opp_carry_n', "Round starts: opponent's opening hit left the player cornered (%)", 'Position', 'lower', since='2026-12-15',
      meaning='The mirror of round_start_carry_pct: the opponent landed the first hit and the player ended cornered after the exchange.'),
    Metric('oki_string_damage_per', 'Net damage per oki string', 'Offense', 'ratio', num='oki_string_damage', den='oki_strings', better='higher', since='2026-12-13'),
    B('oki_wakeups', 'Opponent wake-ups', 'Every time the opponent woke up from a knockdown, pressed on or not (2026-12-14).'),
    C('oki_held', 'Wake-ups not pressed on', 'Offense', None, 'Opponent wake-ups with no press in the oki window (40f before to 30f after): held, walked, or a setup that is not a button; since T-167 (2026-12-21) also a first press active more than 12 frames after the wake-up (not oki).', since='2026-12-14'),
    R('oki_held_pct', 'oki_held', 'oki_wakeups', 'Wake-ups not pressed on (%)', 'Offense', None, since='2026-12-14', meaning='The baseline for the after-a-reversal held rate.'),
    B('oki_after_reversal', 'Oki right after being reversaled', 'The next opponent wake-up in the same game after an oki string of the player was beaten by an invincible reversal (respecting a reversal; 2026-12-14).'),
    C('oki_after_reversal_held', 'After a reversal: held', 'Offense', None, 'The next oki after being reversaled had no press in the oki window.', since='2026-12-14'),
    C('oki_after_reversal_baited', 'After a reversal: baited', 'Offense', None, 'The next oki after being reversaled opened with a press that whiffed (a bait, safe-jump or frame kill), or a blocked press followed by walking back or blocking.', since='2026-12-14'),
    C('oki_after_reversal_beaten_again', 'After a reversal: beaten again', 'Offense', 'lower', 'The reversal beat the next oki string too.', since='2026-12-14'),
    C('oki_after_reversal_pressed', 'After a reversal: pressed again', 'Offense', None, 'The next oki after being reversaled was pressed on as usual and the reversal did not come.', since='2026-12-14'),
    Metric('oki_after_reversal_respect_pct', 'Respected a reversal (%)', 'Offense', 'rate', num='oki_after_reversal_respect', den='oki_after_reversal', better='higher', since='2026-12-14',
           meaning='Share of the oki right after being reversaled that was held or baited (held + baited). Compare with the held baseline: a player who respects the reversal holds or baits more than usual.'),
    R('oki_after_reversal_beaten_again_pct', 'oki_after_reversal_beaten_again', 'oki_after_reversal', 'Reversaled again on the next oki (%)', 'Offense', 'lower', since='2026-12-14'),
    C('oki_landed', 'Oki strings that landed', 'Offense', 'higher', 'Strings that landed a strike or throw on any press, or a hit right after the string ended in a shimmy (2026-12-14).', since='2026-12-14'),
    C('oki_landed_first', 'Oki strings landed by the first press', 'Offense', None, 'The first real press of the string hit (approach and frame-kill presses skipped), meaty or not (oki_meaty_pct has the timing).', since='2026-12-14'),
    # T-167 (2026-12-21): the first press's real timing against the defender's first free frame (oki_strings wake_active / meaty)
    B('oki_first_timed', 'Oki first presses with a meaty verdict', 'Oki first presses that are strikes with a known startup (the wiki frames, else the measured move reference), so their timing against the wake-up is known (T-167).'),
    C('oki_meaty', 'Meaty oki first presses', 'Offense', None, "Oki first presses active on or before the defender's first free frame and still active on it (first frame of the press + startup - 1; startup and active frames from the wiki, else the measured move reference), so they hit during the wake-up (T-167).", since='2026-12-21'),
    R('oki_meaty_pct', 'oki_meaty', 'oki_first_timed', 'Oki first presses that were meaty (%)', 'Offense', None, since='2026-12-21',
      meaning="Share of the timed oki first presses (strikes with a known startup) that were meaty: active on or before the defender's first free frame and still active on it; the rest were active only before it or became active 1 to 12 frames after it (later presses are not oki)."),
    C('oki_landed_followup', 'Oki strings landed by a later strike', 'Offense', None, 'A strike after the first press hit: a frame trap, a blockstring that connected, or a gapped button that won.', since='2026-12-14'),
    C('oki_landed_throw', 'Oki strings landed by a throw', 'Offense', None, 'A throw in the string landed (on any press): its throw hit landed. A throw the defender teched (result teched) is not landed (2026-12-15 fix; teched throws counted before).', since='2026-12-14'),
    C('oki_landed_shimmy', 'Oki strings landed after a shimmy', 'Offense', None, 'The string ended walking back and the attacker hit within 45 frames after the walk-back window, before the defender hit (shimmy punish).', since='2026-12-14'),
    C('oki_reversal_beaten', 'Oki presses beaten by a reversal', 'Offense', 'lower', 'Presses in the string hit by an invincible reversal (DP, super, Drive Reversal; hit kind reversal). Counted apart from frame-trap failures (2026-12-14).', since='2026-12-14'),
    C('oki_got_hit', 'Oki presses that got hit (not by a reversal)', 'Offense', 'lower', 'Presses in the string the defender hit first with a normal hit, counter hit, punish counter or throw; reversals counted apart.', since='2026-12-14'),
    R('oki_landed_pct', 'oki_landed', 'oki_strings', 'Oki strings that landed (%)', 'Offense', 'higher', since='2026-12-14'),
    R('oki_reversal_beaten_pct', 'oki_reversal_beaten', 'oki_strings', 'Oki strings beaten by a reversal (%)', 'Offense', 'lower', since='2026-12-14'),
    R('oki_got_hit_pct', 'oki_got_hit', 'oki_strings', 'Oki strings that got hit, reversals left out (%)', 'Offense', 'lower', since='2026-12-14'),
    Metric('oki_damage_dealt_per', 'Damage dealt per oki string', 'Offense', 'ratio', num='oki_damage_dealt', den='oki_strings', better='higher', since='2026-12-14'),
    Metric('oki_damage_taken_per', 'Damage taken per oki string', 'Offense', 'ratio', num='oki_damage_taken', den='oki_strings', better='lower', since='2026-12-14'),
    Metric('oki_damage_per_landed', 'Damage per landed oki string', 'Offense', 'ratio', num='oki_damage_dealt', den='oki_landed', better='higher', since='2026-12-14',
           meaning='Damage dealt per string that landed: how much each landed string converted into.'),
    # Reversal economy (shog, 2026-12-15; shotokan/reversal.py, table wake_ups): the attacker's side of every opponent wake-up where
    # the opponent could reversal (2+ Drive, or super for an invincible super), scored in damage-equivalents with the opponent's
    # spent Drive / super valued from tools\reversal_calibration.json.
    B('rev_wakeups', 'Opponent wake-ups where a reversal was possible', 'Scored wake-ups: the opponent had 2+ Drive bars (not burnt out), super for a super frame_data marks invincible, or reversaled with Drive or super; held wake-ups out of oki range (3+ squares, no string) left out (2026-12-15).'),
    B('rev_score', 'Reversal economy points', 'Sum of the wake-up scores (damage-equivalent): reversal = punish - damage taken + value of its spend; no reversal = the oki string\'s net damage when pressed (meaty / throw / jump), or that minus the usual oki value when covered (2026-12-15).'),
    Metric('reversal_economy', 'Reversal economy per wake-up', 'Offense', 'ratio', num='rev_score', den='rev_wakeups', better='higher', since='2026-12-15',
           meaning="Points per opponent wake-up where a reversal was possible: what pressing or covering earned against what the reversals took, the opponent's spent Drive and super counted as value for the attacker (burnout and insurance included)."),
    R('rev_covered_pct', 'rev_covered', 'rev_wakeups', 'Wake-ups covered when a reversal was possible (%)', 'Offense', None, since='2026-12-15',
      meaning='Bait (first press whiffed), blocked, walked back or held instead of a meaty, throw or jump.'),
    B('rev_faced', 'Drive / super reversals faced', 'Opponent wake-up reversals that spent Drive or super (OD special, Drive Reversal, super) on scored wake-ups (2026-12-15).'),
    R('rev_hit_pct', 'rev_hit', 'rev_faced', 'Drive / super reversals that hit (%)', 'Offense', 'lower', since='2026-12-15'),
    B('rev_baited', 'Drive / super reversals baited', 'Those that were blocked, whiffed or beaten (2026-12-15).'),
    Metric('rev_bait_payoff_per', 'Payoff per baited reversal', 'Offense', 'ratio', num='rev_bait_payoff', den='rev_baited', better='higher', since='2026-12-15',
           meaning='Punish damage plus the value of the Drive / super the reversal spent, per reversal that was blocked, whiffed or beaten.'),
    C('rev_round_costing', 'Round-costing reversals', 'Offense', 'lower', since='2026-12-15',
      meaning='Drive / super reversals that killed or left the attacker at or below one hit (the median combo damage, reversal_calibration.json one_hit) in a round the attacker then lost (games.round_winners; 2026-12-15).'),
    B('rev_after_shown', 'Wake-ups right after a shown reversal', 'The next scored wake-up in the same game after the opponent showed a Drive / super reversal, resources still there (2026-12-15).'),
    R('rev_after_shown_cover_pct', 'rev_after_shown_covered', 'rev_after_shown', 'Bait discipline: covered after a shown reversal (%)', 'Offense', None, since='2026-12-15',
      meaning='Share of those wake-ups covered (bait, block, walk back, held). Higher is not always better: covering every time gives up the oki.'),
    R('poke_hit_pct', 'poke_hits', 'pokes', 'Pokes that hit (%)', 'Neutral', 'higher', since='2026-12-13'),
    R('poke_got_hit_pct', 'poke_got_hit', 'pokes', 'Pokes that got hit (%)', 'Neutral', 'lower', since='2026-12-13'),
    R('poke_whiff_pct', 'poke_whiffs', 'pokes', 'Pokes that whiffed (%)', 'Neutral', None, since='2026-12-13'),
    R('neutral_light_hit_pct', 'neutral_light_hits', 'neutral_lights', 'Lights in neutral that hit (%)', 'Neutral', 'higher', since='2026-12-13'),
    R('neutral_light_got_hit_pct', 'neutral_light_got_hit', 'neutral_lights', 'Lights in neutral that got hit (%)', 'Neutral', 'lower', since='2026-12-13'),
    R('neutral_light_whiff_pct', 'neutral_light_whiffs', 'neutral_lights', 'Lights in neutral that whiffed (%)', 'Neutral', None, since='2026-12-13'),
    Metric('neutral_light_reward_per', 'Net damage per light in neutral (2 s)', 'Neutral', 'ratio', num='neutral_light_reward', den='neutral_lights', better='higher', since='2026-12-13'),
    R('neutral_cancellable_hit_pct', 'neutral_cancellable_hits', 'neutral_cancellables', 'Cancellable normals in neutral that hit (%)', 'Neutral', 'higher', since='2026-12-13'),
    R('neutral_cancellable_got_hit_pct', 'neutral_cancellable_got_hit', 'neutral_cancellables', 'Cancellable normals in neutral that got hit (%)', 'Neutral', 'lower', since='2026-12-13'),
    R('neutral_cancellable_whiff_pct', 'neutral_cancellable_whiffs', 'neutral_cancellables', 'Cancellable normals in neutral that whiffed (%)', 'Neutral', None, since='2026-12-13'),
    Metric('neutral_cancellable_reward_per', 'Net damage per cancellable normal in neutral (2 s)', 'Neutral', 'ratio', num='neutral_cancellable_reward', den='neutral_cancellables', better='higher', since='2026-12-13'),
    Metric('poke_reward_per', 'Net damage per poke (2 s)', 'Neutral', 'ratio', num='poke_reward', den='pokes', better='higher', since='2026-12-13'),
    # fireballs (2026-12-13, shared_core_projectiles.py): projectiles that travel (kind 'fireball', not supers) thrown while the opponent was free
    C('fireballs', 'Fireballs thrown', 'Neutral', None, 'Travelling projectiles (not supers) thrown while the opponent was free, from the projectile log.'
      ' At least: rounds in captures from capture_replay older than v4.0 that ran out of projectile slots lack the later ones (fireball_rounds_short; T-197).', since='2026-12-13'),
    R('fireball_hit_pct', 'fireball_hits', 'fireballs', 'Fireballs that hit (%)', 'Neutral', 'higher', since='2026-12-13'),
    R('fireball_blocked_pct', 'fireball_blocked', 'fireballs', 'Fireballs blocked (%)', 'Neutral', None, since='2026-12-13'),
    R('fireball_parried_pct', 'fireball_parried', 'fireballs', 'Fireballs parried (%)', 'Neutral', 'lower', since='2026-12-13'),
    R('fireball_perfect_parried_pct', 'fireball_perfect_parried', 'fireballs', 'Fireballs perfect parried (%)', 'Neutral', 'lower', since='2026-12-14',
      meaning='The opponent perfect parried the fireball (contact code 0x00400000; counted in Fireballs parried too).'),
    R('fireball_jumped_pct', 'fireball_jumped', 'fireballs', 'Fireballs the opponent jumped at (%)', 'Neutral', 'lower', since='2026-12-13',
      meaning="The opponent's first response was a forward or neutral jump (from the throwing move's start until the fireball touched something)."),
    R('fireball_got_hit_pct', 'fireball_got_hit', 'fireballs', 'Fireballs answered with a hit (%)', 'Neutral', 'lower', since='2026-12-13',
      meaning='The opponent hit the thrower first (outside blockstun) within 2 s of the fireball appearing.'),
    Metric('fireball_reward_per', 'Net damage per fireball (2 s)', 'Neutral', 'ratio', num='fireball_reward', den='fireballs', better='higher', since='2026-12-13',
           meaning='Damage dealt minus taken in the 2 s after the fireball appeared, chip included.'),
    C('fireballs_faced', 'Fireballs faced', 'Neutral', None, "The opponent's travelling projectiles (not supers) thrown while the player was free."
      ' At least: rounds in captures from capture_replay older than v4.0 that ran out of projectile slots lack the later ones (fireball_rounds_short; T-197).', since='2026-12-13'),
    R('fireball_faced_hit_pct', 'fireballs_faced_hit', 'fireballs_faced', 'Fireballs faced that hit (%)', 'Neutral', 'lower', since='2026-12-13'),
    R('fireball_faced_jump_pct', 'fireballs_faced_jumped', 'fireballs_faced', 'Fireballs faced: jumped at (%)', 'Neutral', None, since='2026-12-13'),
    R('fireball_faced_punish_pct', 'fireballs_faced_punished', 'fireballs_faced', 'Fireballs faced: hit the thrower first (%)', 'Neutral', 'higher', since='2026-12-13',
      meaning='The player hit the thrower first (outside blockstun) within 2 s of the fireball appearing.'),
    R('fireball_faced_parry_pct', 'fireballs_faced_parried', 'fireballs_faced', 'Fireballs faced: parried (%)', 'Neutral', None, since='2026-12-13'),
    R('fireball_faced_perfect_parry_pct', 'fireballs_faced_perfect_parried', 'fireballs_faced', 'Fireballs faced: perfect parried (%)', 'Neutral', 'higher', since='2026-12-14',
      meaning='The player perfect parried the fireball (contact code 0x00400000; counted in Fireballs faced: parried too).'),
    R('fireball_parry_perfect_pct', 'fireballs_faced_perfect_parried', 'fireballs_faced_parried', 'Fireball parries that were perfect (%)', 'Neutral', 'higher', since='2026-12-14',
      meaning="Of the player's parries of fireballs faced, the share that were perfect parries."),
    R('fireball_faced_di_pct', 'fireballs_faced_di', 'fireballs_faced', 'Fireballs faced: Drive Impact (%)', 'Neutral', None, since='2026-12-13'),
    Metric('fireball_faced_reward_per', 'Net damage per fireball faced (2 s)', 'Neutral', 'ratio', num='fireballs_faced_reward', den='fireballs_faced', better='higher', since='2026-12-13'),
    R('pressure_frame_trap_pct', 'pressure_frame_traps', 'pressure_followups', 'Pressure follow-ups that frame trap (%)', 'Offense', 'higher', since='2026-12-13',
      meaning='Follow-up presses in a pressure string that beat or trade with a 4f button, or came as a blockstring.'),
    R('pressure_gapped_pct', 'pressure_gapped', 'pressure_followups', 'Pressure follow-ups with a gap (%)', 'Offense', None, since='2026-12-13',
      meaning='Follow-up presses a 4f button beats. A deliberate gap can bait a press.'),
    R('pressure_frame_trap_hit_pct', 'pressure_frame_trap_hits', 'pressure_frame_traps', 'Pressure frame traps that hit (%)', 'Offense', 'higher', since='2026-12-13'),
    Metric('pressure_string_damage_per', 'Net damage per pressure string', 'Offense', 'ratio', num='pressure_string_damage', den='pressure_strings', better='higher', since='2026-12-13'),
    C('pressure_landed', 'Pressure strings that landed', 'Offense', 'higher', 'Strings that landed a strike or throw on any press, or a hit right after the string ended in a shimmy (2026-12-14).', since='2026-12-14'),
    C('pressure_landed_first', 'Pressure strings landed by the first press', 'Offense', None, 'The opener: the first real press of the string hit (approach and frame-kill presses skipped).', since='2026-12-14'),
    C('pressure_landed_followup', 'Pressure strings landed by a later strike', 'Offense', None, 'A strike after the first press hit: a frame trap, a blockstring that connected, or a gapped button that won.', since='2026-12-14'),
    C('pressure_landed_throw', 'Pressure strings landed by a throw', 'Offense', None, 'A throw in the string landed (on any press): its throw hit landed. A throw the defender teched (result teched) is not landed (2026-12-15 fix; teched throws counted before).', since='2026-12-14'),
    C('pressure_landed_shimmy', 'Pressure strings landed after a shimmy', 'Offense', None, 'The string ended walking back and the attacker hit within 45 frames after the walk-back window, before the defender hit (shimmy punish).', since='2026-12-14'),
    C('pressure_reversal_beaten', 'Pressure presses beaten by a reversal', 'Offense', 'lower', 'Presses in the string hit by an invincible reversal (DP, super, Drive Reversal; hit kind reversal). Counted apart from frame-trap failures (2026-12-14).', since='2026-12-14'),
    C('pressure_got_hit', 'Pressure presses that got hit (not by a reversal)', 'Offense', 'lower', 'Presses in the string the defender hit first with a normal hit, counter hit, punish counter or throw; reversals counted apart.', since='2026-12-14'),
    R('pressure_landed_pct', 'pressure_landed', 'pressure_strings', 'Pressure strings that landed (%)', 'Offense', 'higher', since='2026-12-14'),
    R('pressure_reversal_beaten_pct', 'pressure_reversal_beaten', 'pressure_strings', 'Pressure strings beaten by a reversal (%)', 'Offense', 'lower', since='2026-12-14'),
    R('pressure_got_hit_pct', 'pressure_got_hit', 'pressure_strings', 'Pressure strings that got hit, reversals left out (%)', 'Offense', 'lower', since='2026-12-14'),
    Metric('pressure_damage_dealt_per', 'Damage dealt per pressure string', 'Offense', 'ratio', num='pressure_damage_dealt', den='pressure_strings', better='higher', since='2026-12-14'),
    Metric('pressure_damage_taken_per', 'Damage taken per pressure string', 'Offense', 'ratio', num='pressure_damage_taken', den='pressure_strings', better='lower', since='2026-12-14'),
    Metric('pressure_damage_per_landed', 'Damage per landed pressure string', 'Offense', 'ratio', num='pressure_damage_dealt', den='pressure_landed', better='higher', since='2026-12-14',
           meaning='Damage dealt per string that landed: how much each landed string converted into.'),

    # ---- drive
    C('raw_drive_rush', 'Raw Drive Rushes', 'Drive', None, 'From neutral, 1 bar (Drive Parry > Drive Rush counts as raw).'),
    C('pressure_drive_rush_cancel', 'Pressure Drive Rush cancels (on block)', 'Drive', None, 'Drive Rush cancels in a blockstring (3 bars, or the rest of the gauge under 3 bars; 2026-12-16).'),
    C('whiff_drive_rush_cancel', 'Whiff Drive Rush cancels', 'Drive'),
    C('drive_reversals', 'Drive Reversals', 'Drive'),
    C('burnouts', 'Burnouts', 'Drive', 'lower', 'Burnouts, not counting Drive spent on a combo that kills.'),
    # Drive Impact (2026-12-10): pressed from the usage table, results from hits (shared_core_db.set_stats / drive_impact_counts)
    C('drive_impacts', 'Drive Impacts', 'Drive', None, 'Drive Impacts pressed (usage table), any situation.'),
    R('drive_impact_hit_pct', 'drive_impact_hits', 'drive_impacts', 'Drive Impacts that hit (%)', 'Drive', 'higher',
      "Combos started by the player's Drive Impact (armor hit, wall splat, crumple, or beating the opponent's Drive Impact) per Drive Impact pressed."),
    R('drive_impact_beaten_pct', 'drive_impact_beaten', 'drive_impacts', 'Drive Impacts that got hit (%)', 'Drive', 'lower',
      "Hits taken while the player was in a Drive Impact (countered by a Drive Impact, armor broken, punished on block) per Drive Impact pressed."),
    Metric('drive_impact_net', 'Net damage per Drive Impact', 'Drive', 'ratio', num='drive_impact_net_damage', den='drive_impacts', better='higher',
           meaning='Damage from combos started by Drive Impact minus damage taken while in a Drive Impact, per Drive Impact pressed.'),
    C('drive_impact_reactions', 'Drive Impacts answered with Drive Impact', 'Drive', 'higher',
      "The opponent's Drive Impact beaten by this player's own Drive Impact (usually on reaction)."),
    B('drive_impact_hits', 'Drive Impact hits', "Combos started by the player's Drive Impact."),
    B('drive_impact_beaten', 'Drive Impacts beaten', 'Hits taken while the player was in a Drive Impact.'),
    B('drive_impact_damage', 'Drive Impact damage', "Damage of combos started by the player's Drive Impact."),
    B('drive_impact_beaten_damage', 'Damage taken in Drive Impact', 'Damage taken while the player was in a Drive Impact.'),
    B('drive_impact_net_damage', 'Drive Impact net damage', 'drive_impact_damage minus drive_impact_beaten_damage.'),
    # Burnout exposure (2026-12-15, shotokan/reversal.py; inputs of the reversal economy calibration): live-play seconds and damage taken
    # (chip included) burnt out vs not, cornered (corner_time.cornered) vs midscreen; burnout by super bars held (s0-s3, for super insurance)
    Metric('burnout_dps_corner', 'Damage taken per second burnt out, cornered', 'Drive', 'ratio', num='burnout_dmg_corner', den='burnout_secs_corner', better='lower', since='2026-12-15'),
    Metric('burnout_dps_mid', 'Damage taken per second burnt out, midscreen', 'Drive', 'ratio', num='burnout_dmg_mid', den='burnout_secs_mid', better='lower', since='2026-12-15'),
    Metric('live_dps_corner', 'Damage taken per second not burnt out, cornered', 'Drive', 'ratio', num='live_dmg_corner', den='live_secs_corner', better='lower', since='2026-12-15'),
    Metric('live_dps_mid', 'Damage taken per second not burnt out, midscreen', 'Drive', 'ratio', num='live_dmg_mid', den='live_secs_mid', better='lower', since='2026-12-15'),
    C('burnout_stuns', 'Stunned (dizzy)', 'Drive', 'lower', since='2026-12-15', meaning='Times the player was stunned (dizzy), which in SF6 comes from a Drive Impact while burnt out.'),
    B('burnout_stints', 'Burnout stints', 'Every burnout in live play, lethal ones included (Burnouts leaves those out); the mean stint length for the burnout cost.'),
] + [B(f'{s}_{q}_{p}', f"{'Burnt out' if s == 'burnout' else 'Not burnt out'}, {'cornered' if p == 'corner' else 'midscreen'}: {'seconds' if q == 'secs' else 'damage taken'}")
     for s in ('live', 'burnout') for q in ('secs', 'dmg') for p in ('corner', 'mid')] + \
    [B(f'burnout_{q}_s{b}', f"Burnt out with {b}{'+' if b == 3 else ''} super bars: {dict(secs='seconds', dmg='damage taken', stuns='stuns')[q]}") for q in ('secs', 'dmg', 'stuns') for b in range(4)] + \
    [B(f'burnout_rounds{x}_s{b}', f"Rounds with a burnout{' lost' if x else ''}, {b}{'+' if b == 3 else ''} super bars at its start") for x in ('', '_lost') for b in range(4)] + [
    # Burnout events (2026-12-16, shotokan/burnout.py, table burnout_events): each burnout's cause from the Drive drop that emptied the
    # gauge, the round result and what happened during it; lethal burnouts (Drive spent on a combo that kills) left out, as in Burnouts
    B('bo_n', 'Burnouts (burnout events)', 'Burnouts from burnout_events, lethal ones left out; equals the Burnouts counter (events).'),
    C('burnouts_block', 'Burnouts from blocking', 'Drive', 'lower', num='bo_block', since='2026-12-16',
      meaning='Burnouts whose emptying Drive drop came while the player was blocking (chip on Drive from blocked moves, a blocked Drive Impact).'),
    C('burnouts_spend', 'Burnouts from own spending', 'Drive', 'lower', num='bo_spend', since='2026-12-16',
      meaning="Burnouts whose emptying Drive drop was the player's own Drive Rush, OD, Drive Parry, Drive Reversal or Drive Impact."),
    C('burnouts_hit', 'Burnouts from being hit', 'Drive', 'lower', num='bo_hit', since='2026-12-16',
      meaning='Burnouts whose emptying Drive drop came from a hit: a Drive Impact, a punish-counter combo, a throw or another hit.'),
] + [C(f'burnouts_spend_{_k}', f'Burnouts from own spending: {_lab}', 'Drive', 'lower', num=f'bo_spend_{_k}', since='2026-12-16',
       meaning=f"Burnouts whose emptying Drive drop was the player's own {_lab}.")
     for _k, _lab in (('rush', 'Drive Rush'), ('od', 'OD special'), ('parry', 'Drive Parry'), ('drev', 'Drive Reversal'), ('di', 'Drive Impact'),
                      ('sjump', "super jump (C. Viper's High Jump, 1 bar; 2026-12-16)"))] + [
    C(f'burnouts_hit_{_k}', f'Burnouts from being hit: {_lab}', 'Drive', 'lower', num=f'bo_hit_{_k}', since='2026-12-16',
       den='cf_rounds' if _k == 'pc' else None,   # T-61: per round of the games with counter flags
       meaning=f'Burnouts whose emptying Drive drop came from {_what}.')
     for _k, _lab, _what in (('di', 'Drive Impact', 'a Drive Impact hit (or a combo it started)'),
                             ('pc', 'punish counter', 'a punish-counter combo (counter flags from capture v3.6 on; older captures read "other", so per round of the games with counter flags, cf_rounds; T-61)'),
                             ('throw', 'throw', 'a throw'))] + [
    B('bo_decided', 'Burnouts in decided rounds', 'Burnouts (lethal left out) in rounds with a winner: the base of Rounds lost after a burnout.'),
    B('bo_lead', 'Burnouts with a health lead', 'Burnouts (lethal left out, decided rounds) with a health lead of 5+ percentage points at the burnout.'),
    R('burnout_round_lost_pct', 'bo_lost', 'bo_decided', 'Rounds lost after a burnout (%)', 'Drive', 'lower', since='2026-12-16',
      meaning='Per burnout (lethal left out, decided rounds): the burnt-out player lost the round.'),
    R('burnout_lead_lost_pct', 'bo_lead_lost', 'bo_lead', 'Rounds lost after burning out with a health lead (%)', 'Drive', 'lower', since='2026-12-16',
      meaning="Per burnout with a health lead of 5+ percentage points at its start (own share of max health minus the opponent's; "
              'lethal left out, decided rounds): the burnt-out player lost the round anyway.'),
    Metric('burnout_dmg_taken', 'Damage taken per burnout', 'Drive', 'ratio', num='bo_dmg_taken', den='bo_n', better='lower', since='2026-12-16',
           meaning='Life lost from the burnout frame to recovery (or the round end), recoverable damage included, per burnout (lethal left out).'),
    Metric('burnout_dmg_dealt', 'Damage dealt per burnout', 'Drive', 'ratio', num='bo_dmg_dealt', den='bo_n', better='higher', since='2026-12-16',
           meaning='Damage the burnt-out player dealt from the burnout frame to recovery, per burnout (lethal left out).'),
    Metric('burnout_chip_per', 'Chip damage taken per burnout', 'Drive', 'ratio', num='bo_chip', den='bo_n', better='lower', since='2026-12-16',
           meaning='Life lost while blocking (not hit) during the burnout, per burnout.'),
    C('burnout_chip_kos', 'Chip KOs while burnt out', 'Drive', 'lower', num='bo_chip_ko', since='2026-12-16',
      meaning="Rounds lost to chip damage while burnt out (the player's life reached 0 on a blocked hit)."),
    C('burnout_di_stuns', 'Drive Impact stuns while burnt out', 'Drive', 'lower', num='bo_di_stun', since='2026-12-16',
      meaning="Wall splats and crumples from the opponent's Drive Impact during a burnout (the capture's stun flag; older captures: a guard crush)."),
    Metric('burnout_secs_per', 'Seconds per burnout', 'Drive', 'ratio', num='bo_secs', den='bo_n', better='lower', since='2026-12-16',
           meaning='Seconds from the burnout to recovery (or to the round end when it ended first), per burnout.'),
] + INSTALL_METRICS + [

    # ---- defense
    C('anti_airs', 'Anti-airs', 'Defense', 'higher', 'Hits flagged anti-air by the analyzer.'),
    C('throw_techs', 'Throw techs', 'Defense', 'higher', 'Defensive throw presses that broke a throw.'),
    R('press_into_plus_pct', 'presses_into_plus', 'blocks_vs_plus', 'Pressed after blocking a plus move (%)', 'Defense', 'lower', since='2026-12-13',
      meaning='Structure note #4: after a plus move the attacker keeps the turn, so a button is a challenge (a read).'),
    R('press_into_plus_hit_pct', 'presses_into_plus_hit', 'presses_into_plus', 'Presses into plus that got hit (%)', 'Defense', 'lower', since='2026-12-13'),
    R('press_after_minus_pct', 'presses_after_minus', 'blocks_vs_minus', 'Pressed after blocking a minus move (%)', 'Defense', 'higher', since='2026-12-13',
      meaning="Structure note #4: after a minus move it is the defender's turn; a fast button there is turn-taking."),
    R('press_after_minus_won_pct', 'presses_after_minus_won', 'presses_after_minus', 'Presses after minus that hit first (%)', 'Defense', 'higher', since='2026-12-13'),
    C('own_tech_whiffs_punished', 'Own throw techs punished', 'Defense', 'lower', "The player's whiffed throw tech attempts that got punished (shimmied).", since='2026-12-12'),
    R('own_tech_punished_pct', 'own_tech_whiffs_punished', 'own_tech_whiffs', 'Own whiffed throw techs punished (%)', 'Defense', 'lower', since='2026-12-12'),
    C('perfect_parries', 'Perfect parries', 'Defense', 'higher'),
    C('jump_ins_hit', 'Jump-ins that hit while free to anti-air', 'Defense', 'lower'),
    C('jump_ins_blocked', 'Jump-ins blocked while free to anti-air', 'Defense'),
    C('jump_ins_blocked_opened', 'Jump-ins blocked, then opened up', 'Defense', 'lower', 'Blocked jump-ins (free to anti-air) after which the defender was hit within 2 s.', since='2026-12-13'),
    C('jump_ins_busy', 'Jump-ins faced while busy', 'Defense', None, 'Jumps at the player while they were in a move, blockstun, hitstun or a knockdown (not a failure to anti-air). Jumps the player\'s own fireball hit are neither free nor busy (since 2027-01-01).', since='2026-12-13'),
    R('anti_air_pct', 'jump_ins_anti_aired', 'jump_ins_free', 'Jump-ins anti-aired, when free to (%)', 'Defense', 'higher',
      'Opponent jumps this player anti-aired, out of the jumps they were free to anti-air. Not the same as jumps_in_anti_aired (own jumps that got anti-aired). '
      'Since 2026-12-16 arc specials (E. Honda Sumo Smash, M. Bison Devil Reverse, C. Viper Burn Kick ...) are left out: anti_air_arc_pct, anti_air_all_pct. '
      "Since 2027-01-01 a jumper hit by the player's own fireball counts on neither side of the rate (jump_ins_by_fireball).",
      aliases=('anti_air_rate', 'jump_ins_anti_aired')),
    R('jump_in_stopped_pct', 'jump_ins_stopped', 'jump_ins_free', 'Jump-ins stopped (anti-air, parry or landing punish), when free to (%)', 'Defense', 'higher',
      aliases=('jump_in_stopped', 'jump_ins_stopped')),
    R('close_punish_pct', 'punishes_landed_close', 'punish_windows_close', 'Block punishes: windows punished, stand-still (%)', 'Defense', 'higher',
      'A block punish: punishing a move that was blocked and is unsafe on block (the defender is in blockstun next to the attacker), as against a whiff punish (the recovery of a move that missed completely, 15+ frames). Windows counted where a starter reaches from where the defender stood (T-104). With movement: close_punish_mv_pct.', aliases=('punish_close',)),
    R('mid_punish_pct', 'punishes_landed_mid', 'punish_windows_mid', 'Mid punish windows punished, stand-still (%)', 'Defense', 'higher',
      'Windows counted where a starter reaches from where the defender stood (T-104). With movement: mid_punish_mv_pct. Internal (T-158, 2026-12-20): readers see one figure, block punishes (close range only); ranged windows are named in reviews only as a leak.'),
    R('close_punish_mv_pct', 'punishes_landed_close_mv', 'punish_windows_close_mv', 'Block punishes: windows punished, with movement (%)', 'Defense', 'higher',
      'Block punish windows counted where a starter reaches after the defender walks, forward dashes or (with a Drive bar) Drive Rushes in first (T-106). More windows than stand-still, the same punishes.', since='2026-12-18'),
    R('mid_punish_mv_pct', 'punishes_landed_mid_mv', 'punish_windows_mid_mv', 'Mid punish windows punished, with movement (%)', 'Defense', 'higher',
      'Windows counted where a starter reaches after the defender walks, forward dashes or (with a Drive bar) Drive Rushes in first (T-106). More windows than stand-still, the same punishes. Internal (T-158, 2026-12-20): readers see one figure, block punishes (close range only); ranged windows are named in reviews only as a leak.', since='2026-12-18'),
    R('own_jumps_anti_aired_pct', 'jumps_in_anti_aired', 'jumps_in', "Own jumps that got anti-aired (%)", 'Neutral', 'lower',
      "Since 2027-01-01 a jump hit by the opponent's fireball is not an anti-air: own_jumps_by_fireball_pct. The base is still all own jumps."),
]
# ---- safe by spacing (T-159, 2026-12-20; shotokan/punish.attacker_counts, written by the ingest's set_stats): the attacker's side
# of the block punish windows. "At range" is the line the mid punish windows use (range 'mid'), one classification for both sides.
_T159 = (' Internal (T-159, 2026-12-20): kept for the band / findings work and reviews, not on the site or in report group tables.')
ALL += [
    B('unsafe_blocked', 'Own unsafe moves blocked (close or mid range)',
      "The player's moves blocked at -5 or worse (the opponent's block punish windows) within close or mid range; windows the wiki "
      "disagrees with are left out. Every window counts, reachable or not (T-159, 2026-12-20)." + _T159),
    B('unsafe_at_range', 'Own unsafe moves blocked at range',
      "Of the player's unsafe moves blocked, those that ended at mid range (the line the mid block-punish windows use) (T-159, 2026-12-20)." + _T159),
    R('unsafe_at_range_pct', 'unsafe_at_range', 'unsafe_blocked', 'Own unsafe moves left at range (%)', 'Offense', None, since='2026-12-20',
      meaning="Safe by spacing: of the player's blocked moves at -5 or worse within close or mid range, the share that ended at mid range, "
              "where block punishes are rare. Neither end is better by itself: some moves are meant to be spaced, others to be used up close."
              + _T159),
    R('unsafe_at_range_punished_pct', 'unsafe_at_range_punished', 'unsafe_at_range', 'Own unsafe moves left at range: punished (%)', 'Offense', 'lower',
      since='2026-12-20',
      meaning="Of the player's unsafe moves blocked at mid range, the share the opponent punished; out-of-reach windows stay in the base "
              "(the spacing worked)." + _T159),
]
# ---- lights thrown (T-160, 2026-12-20; shotokan/lightsthrown.py, ingest step 'lightsthrown'): from press_outcomes
ALL += [
    C('lights_thrown', 'Lights thrown on wake-up / after blocking', 'Defense', 'lower', since='2026-12-20',
      meaning="The player's 5LP, 2LP, 5LK or 2LK pressed on wake-up or after blocking that got thrown (press outcome 'got throw'), per round. "
              "Left out as likely Drive Rush or Drive Parry grabs: the opponent Drive Rushing or parrying when the light started, or a "
              "Drive Rush / Drive Parry of theirs in the same or the previous second. Internal (T-160, 2026-12-20): for the Quick reads "
              "habit and coaching, not on the site or in report group tables."),
]
# ---- active on wake-up / under pressure (T-250, 2026-12-26; shotokan/activity.py, ingest step 'activity'): "active" describes the
# player, it doesn't say the choice pays or costs
ACTIVE_KINDS = (   # (code, label, what it is); shotokan/activity.py classifies them
    ('reversal', 'Reversal', 'a special or super that is invincible or armored from frame 1 (OD, super or meterless)'),
    ('drev', 'Drive Reversal', 'a Drive Reversal'),
    ('special', 'Other special or super', 'a special or super that is not a reversal'),
    ('button', 'Button', 'a normal button'),
    ('tech', 'Throw tech', 'a throw tech, whether or not there was a throw to tech'),
    ('parry', 'Drive Parry', 'a Drive Parry'),
    ('backdash', 'Back dash', 'a back dash'),
    ('jump', 'Jump', 'a jump in any direction'),
    ('di', 'Drive Impact', 'a Drive Impact'),
    ('other', 'Dash or Drive Rush', 'a forward dash or a Drive Rush'),
    ('unseen', 'Press beaten at once', "a press counter-hit before the capture shows which one it was"),
)
# sets before one player's rate is steady (reliability 0.7 over 242 player-characters on the 2026-12-26 database: 10 and 20 sets;
# one kind alone needs more: a reversal about 17 / 29, a throw tech 40+)
ACTIVE_MIN_SETS = {'wk': 10, 'pr': 16}
_ANW, _AN = (f" Internal (T-250): not on the site; needs {ACTIVE_MIN_SETS[_s]}+ sets for one player." for _s in ('wk', 'pr'))
_AW = "own wake-ups with the opponent within 1.25 squares"
_AP = ("own decisions under pressure (left blockstun within 1.25 squares of an opponent who had already started the next move, was even "
       "or plus, or was at -1 or -2 after a light that chains, or used a Drive Reversal in blockstun; true blockstrings and gaps of 1 or 2 "
       "frames are not decisions)")
ALL += [
    B('act_wk_n', 'Wake-up decisions', 'Own wake-ups with the opponent within 1.25 squares.' + _ANW),
    B('act_pr_n', 'Decisions under pressure', _AP[0].upper() + _AP[1:] + '.' + _AN),
    B('act_tg_n', 'Gaps of 1 or 2 frames', "Times out of blockstun within 1.25 squares with 1 or 2 free frames before the opponent's next strike." + _AN),
    B('act_turn_n', 'Own turns after blocking', 'Times out of blockstun within 1.25 squares with the opponent minus and not continuing (at -1 or -2 '
      'only when the blocked move was not a light that chains).' + _AN),
    R('active_wakeup_pct', 'act_wk_on', 'act_wk_n', 'Active on wake-up (%)', 'Defense', None, since='2026-12-26',
      meaning=f"Share of {_AW} where the first action within 12 frames was something other than blocking or waiting: a reversal, Drive "
              f"Reversal, button, throw tech, Drive Parry, back dash, jump or Drive Impact.{_ANW}"),
    R('active_pressure_pct', 'act_pr_on', 'act_pr_n', 'Active under pressure (%)', 'Defense', None, since='2026-12-26',
      meaning=f"Share of {_AP} where the first action within 12 frames was something other than blocking or waiting. The player's own "
              f"turn and gaps too short for a button are counted apart.{_AN}"),
    R('tight_gap_reversal_pct', 'act_tg_reversal', 'act_tg_n', 'Reversal through a gap of 1 or 2 frames (%)', 'Defense', None, since='2026-12-26',
      meaning="Share of the gaps of 1 or 2 free frames before the opponent's next strike where the player used an invincible or armored "
              f'reversal. A button cannot come out in time, so these gaps are not in Active under pressure.{_AN}'),
    R('own_turn_active_pct', 'act_turn_on', 'act_turn_n', 'Takes the own turn after blocking (%)', 'Defense', None, since='2026-12-26',
      meaning='Share of the own turns after blocking within 1.25 squares (the opponent minus and not continuing; at -1 or -2 only when '
              f'the blocked move was not a light that chains) where the player acted within 12 frames. Not Active under pressure.{_AN}'),
]
for _s, _k2, _lab2, _base, _n in (('wk', 'wakeup', 'Active on wake-up', _AW, _ANW), ('pr', 'pressure', 'Active under pressure', _AP, _AN)):
    ALL += [R(f'active_{_k2}_{_k}_pct', f'act_{_s}_{_k}', f'act_{_s}_n', f'{_lab2}: {_lab} (%)', 'Defense', None, since='2026-12-26',
              meaning=f'Share of {_base} where the choice was {_what}.{_n}') for _k, _lab, _what in ACTIVE_KINDS]
# ---- starters by guard type (T-173, 2026-12-22; shotokan/guard.py, ingest step 'guard'): hits.starter_guard from the internal
# frame_data `guard` key (FAT atkLvl: the starter's first hit). A combo here is a hits row (a combo or a single hit). Starters
# frame data doesn't match stay NULL and count in neither family (coverage: cli.py guard coverage).
_GD = ("The starter's guard type comes from frame data (the first hit's: low = must be blocked crouching, overhead = standing; "
       "jump-ins and other air attacks are not ground overheads); starters frame data doesn't cover are left out.")
ALL += [
    C('low_starts', 'Combos started by a low', 'Offense', None, num='gd_low_n', since='2026-12-22',
      meaning="The player's combos and single hits (hits rows) whose first hit was a low, per round. " + _GD),
    Metric('low_start_damage', 'Damage per low-started combo', 'Offense', 'ratio', num='gd_low_dmg', den='gd_low_n', better='higher',
           since='2026-12-22', meaning="The damage of the player's combos and single hits started by a low, per such combo. " + _GD),
    C('overhead_starts', 'Combos started by a ground overhead', 'Offense', None, num='gd_oh_n', since='2026-12-22',
      meaning="The player's combos and single hits whose first hit was an overhead done on the ground (Ryu 6MP, Cammy Reverse Edge; "
              "jump-ins left out), per round. " + _GD),
    Metric('overhead_start_damage', 'Damage per ground-overhead-started combo', 'Offense', 'ratio', num='gd_oh_dmg', den='gd_oh_n',
           better='higher', since='2026-12-22',
           meaning="The damage of the player's combos and single hits started by a ground overhead (jump-ins left out), per such combo. " + _GD),
    B('gd_low_n', 'Low-started combos', "The player's hits rows whose starter's first hit was a low (the base of Damage per low-started combo; T-173)."),
    B('gd_oh_n', 'Ground-overhead-started combos', "The player's hits rows whose starter was a ground overhead, jump-ins left out (the base of Damage per ground-overhead-started combo; T-173)."),
    B('gd_known', 'Combos with a known starter guard', "The player's hits rows whose starter frame data matched to a guard type (T-173): the coverage behind the low / overhead counts."),
]
# ---- corner carry check (T-157, 2026-12-21; shotokan/carry.py, ingest step 'carry'): combos that took the damage route when a
# route from the same starter that reaches the corner was worth 300+ more; checked characters only (escape credit off, T-166)
ALL += [
    B('carry_rounds', 'Rounds on a carry-checked character',
      "Rounds the player played on a character the corner carry check covers (shotokan/carry.CHARS: Cammy): the per-round base of "
      "Corner carry flags (T-157, 2026-12-21)."),
    C('carry_flags', 'Corner carry flags', 'Position', 'lower', den='carry_rounds', since='2026-12-21',
      meaning="Combos that took the damage route when a route from the same starter, seen 3+ times, would have been worth 300+ more "
              "with the corner priced in health (the win-chance model's corner value, about 7.4% of max health): it reaches the corner "
              "from that spot (carry measured against the wall behind the victim at the end, side switches included), for the "
              "same Drive, super and stocks or less; a side switch out of the attacker's own corner gets no extra credit. Per round on a checked "
              "character (Cammy). Internal (T-157, 2026-12-21): for the Full review line and coaching, not on the site or in report "
              "group tables."),
]
# ---- punish starter chosen vs best available (2026-12-16, shog via Discord; shotokan/punish.py, ingest step 'punish'):
# per punished block punish window, the starter used against the highest-value library route the punisher could start
# (startup <= the window, reaches, the Drive / super the player spent). Counters per defender, set-level (set_stats pst_*).
ALL += [
    B('pst_n', 'Punishes judged for the starter', "Punished block-punish windows with a starter verdict (optimal or suboptimal): the advantage known, the punish linked frame-exact to its combo, and a library route that reaches (2026-12-16)."),
    B('pst_unknown', 'Punishes the starter check could not judge', "Punished block-punish windows left unknown: advantage, link, route row or library missing, or only a starter whose reach or startup is unknown would have done clearly better (2026-12-16)."),
    R('punish_starter_optimal_pct', 'pst_opt', 'pst_n', 'Punishes with the best starter available (%)', 'Defense', 'higher', since='2026-12-16',
      meaning="Of the judged block punishes, those where no starter that started within the window and reached would have done clearly more (by 15% of its value and 300 damage) than the starter used, at the Drive / super the player spent. Starter values are library route medians (punish counter, else counter hit, else clean hit, 2+ uses)."),
    Metric('punish_damage_gap', 'Damage left per punish (vs the best starter available)', 'Defense', 'ratio', num='pst_gap', den='pst_n', better='lower', since='2026-12-16',
           meaning="Per judged block punish: the best available library route's value minus the damage dealt, 0 when the punish did as well. Starter choice and execution together."),
]
# ---- sweeps (shog approved 2026-12-16; shotokan/sweeps.py, ingest step 'sweeps'): the base of the sweep share of whiff punishes
ALL += [
    B('wp_hits', 'Whiff-punish hits', "The player's hits with the damage lens 'Whiff punished' (the opponent hit while recovering from a whiffed move, or a mid-range counter-hit that was a punish counter): the base of the sweep share (2026-12-16). Since T-61 (2026-12-16) only games whose capture has the counter flags. Punished throws and throw techs are left out since 2026-12-26."),
]
# ---- slides (T-37, shog approved 2026-12-16; shotokan/slides.py, ingest step 'slides'): decision presses of the character's slides
# (frame_data `slide`, independent of `sweep`) and their first outcome; the whiff punishes started with a slide come from the sweeps step
_SLIDES = ("Blanka 3HP, Dhalsim 2HK, Elena 3HK, Kimberly 3MK, M. Bison 3HK, Manon 3HK (frame_data `slide`, shotokan/slides.py; "
           "2026-12-16)")
_SL = '2026-12-16'
ALL += [
    C('slides', 'Slides', 'Neutral', None, num='sl_n', since=_SL,
      meaning=f"Decision presses (the opponent not being hit or knocked down) of the character's slides: {_SLIDES}. Per round; 0 for characters without a slide."),
    R('slide_hit_pct', 'sl_hit', 'sl_n', 'Slides that hit (%)', 'Neutral', 'higher', since=_SL,
      meaning='Of the slides pressed, those whose first outcome was a hit (clean hit, counter hit or punish counter).'),
    R('slide_blocked_pct', 'sl_blocked', 'sl_n', 'Slides blocked (%)', 'Neutral', None, since=_SL),
    R('slide_whiffed_pct', 'sl_whiffed', 'sl_n', 'Slides that whiffed (%)', 'Neutral', 'lower', since=_SL,
      meaning='Nothing connected either way before the slide ended (including whiffs that were then punished).'),
    R('slide_stuffed_pct', 'sl_stuffed', 'sl_n', 'Slides beaten (hit during the slide) (%)', 'Neutral', 'lower', since=_SL,
      meaning='The slide was hit before it ended: stuffed, checked or reversaled.'),
    R('slide_punished_pct', 'sl_punished', 'sl_n', 'Slides punished (%)', 'Neutral', 'lower', since=_SL,
      meaning='Whiffed and punished (hit within 25 frames after the slide ended) plus blocked and punished (a block-punish window the defender punished).'),
    R('slide_neutral_pct', 'sl_neutral', 'sl_n', 'Slides pressed in neutral (%)', 'Neutral', None, since=_SL,
      meaning='Slides pressed in neutral (close, mid or far), not after blocking, on oki, in own pressure or against a jump: slides as an approach tool.'),
    R('whiff_punish_slide_pct', 'wp_slide', 'wp_hits', 'Whiff punishes landed with a slide (%)', 'Neutral', None, since=_SL,
      meaning=f"Of the player's whiff-punish hits (damage lens 'Whiff punished'), the share whose starter is one of the character's slides: {_SLIDES}."),
]
# ---- arc specials (T-56, shog 2026-12-16, option C; shared_core_antiair.ARC_SPECIALS): jumps whose first air attack is a special
# that changes or replaces the jump arc (E. Honda Sumo Smash, M. Bison Shadow Rise > Devil Reverse, C. Viper Burn Kick, ...) have
# jump_type 'arc special'. The default jump-in / anti-air counters leave them out; arc_* counts them, *_all counts both.
_ARCS = ("E. Honda Sumo Smash, M. Bison Shadow Rise / Devil Reverse / Head Press, C. Viper Burn Kick, Guile Flash Kick, Blanka "
         "Vertical / Rainbow / Aerial Rolling, Dee Jay Jackknife Maximum, Chun-Li Spinning Bird Kick and Aerial Hundred Lightning Kicks, "
         "Zangief Borscht Dynamite, Rashid Arabian Skyhigh, Mai Ryuuenjin, Ingrid Sun Rise / Solar Burst, Ken / Ryu / Akuma air "
         "Tatsumaki, Kimberly Aerial Bushin Senpukyaku, Luke Air Flash Knuckle")
_ARC = '2026-12-16'
ALL += [
    C('arc_faced', 'Arc specials faced', 'Defense', None, since=_ARC,
      meaning=f"Opponent jumps at this player whose first air attack was an arc special ({_ARCS}); not in Jumps faced since 2026-12-16."),
    B('arc_faced_free', 'Arc specials faced while free to anti-air', 'Arc specials at this player while the player was not busy (T-56, 2026-12-16).'),
    R('anti_air_arc_pct', 'arc_faced_aa', 'arc_faced_free', 'Arc specials anti-aired, when free to (%)', 'Defense', 'higher', since=_ARC,
      meaning='Anti-air, air-to-air or trade against arc specials, out of the ones the player was free to anti-air.'),
    R('arc_stopped_pct', 'arc_faced_stopped', 'arc_faced_free', 'Arc specials stopped (anti-air, parry or landing punish), when free to (%)', 'Defense', 'higher', since=_ARC),
    C('arc_own', 'Own arc specials at the opponent', 'Neutral', None, since=_ARC,
      meaning="This player's jumps at the opponent that went into an arc special; not in Own jumps at the opponent since 2026-12-16."),
    R('own_arc_anti_aired_pct', 'arc_own_aa', 'arc_own', 'Own arc specials that got anti-aired (%)', 'Neutral', 'lower', since=_ARC),
    B('jump_ins_free_all', 'Jumps faced while free to anti-air, arc specials included', 'jump_ins_free + arc_faced_free (T-56, 2026-12-16): the old jump_ins_free.'),
    R('anti_air_all_pct', 'jump_ins_anti_aired_all', 'jump_ins_free_all', 'Jump-ins anti-aired, when free to, arc specials included (%)', 'Defense', 'higher', since=_ARC,
      meaning='The anti-air rate counted the way it was before 2026-12-16: arc specials count as jump-ins.'),
    R('jump_in_stopped_all_pct', 'jump_ins_stopped_all', 'jump_ins_free_all', 'Jump-ins stopped, when free to, arc specials included (%)', 'Defense', 'higher', since=_ARC),
    C('jumps_in_all', 'Own jumps at the opponent, arc specials included', 'Neutral', None, since=_ARC),
    R('own_jumps_anti_aired_all_pct', 'jumps_in_anti_aired_all', 'jumps_in_all', 'Own jumps that got anti-aired, arc specials included (%)', 'Neutral', 'lower', since=_ARC),
]
# ---- 2MK~Drive Rush cancels (T-47, shog approved 2026-12-16; shotokan/drc.py compute/store, ingest step 'drc'): the per-set
# counters of the break-even model (same samples as `cli.py recount drc`), so the combo rate splits by MR band and notables.
# The bar value and the break-even itself stay per character (drc_breakeven.json, report section drc).
_DRC = '2026-12-16'
ALL += [
    C('drc_2mk_cancels', '2MK Drive Rush cancels', 'Drive', None, num='drc_n', since=_DRC,
      meaning="The player's Drive Rush cancels from 2MK (events of type combo / pressure / whiff drive rush cancel with the note 'from 2MK'), per round. A cancellable 2MK can't be hit-confirmed, so the cancel is a 3-bar commitment made before the player knows whether 2MK hit."),
    R('drc_2mk_combo_pct', 'drc_combo', 'drc_n', '2MK Drive Rush cancels that comboed (%)', 'Drive', 'higher', since=_DRC,
      meaning="Of the 2MK Drive Rush cancels, the ones the analyzer classed as combo drive rush cancels (2MK hit). Compare with the character's break-even (cli.py recount drc, report section drc): below it, the 3 bars cost more than the cancel earns."),
    R('drc_2mk_pressure_pct', 'drc_pressure', 'drc_n', '2MK Drive Rush cancels into pressure (%)', 'Drive', None, since=_DRC,
      meaning='Of the 2MK Drive Rush cancels, the ones where 2MK was blocked (pressure drive rush cancel).'),
    R('drc_2mk_whiff_pct', 'drc_whiff', 'drc_n', '2MK Drive Rush cancels from a whiffed 2MK (%)', 'Drive', 'lower', since=_DRC,
      meaning='Of the 2MK Drive Rush cancels, the ones where 2MK whiffed (whiff drive rush cancel).'),
    B('drc_combo_n', '2MK combos with 3 bars of Drive', "The player's combos (hits rows) with starter 2MK, no super and 2.5+ Drive bars spent: the base of the 2MK Drive Rush combo value (2026-12-16)."),
    B('drc_press_n', '2MK Drive Rush cancels into pressure or a whiff', 'Pressure + whiff 2MK Drive Rush cancels: the base of the pressure value (2026-12-16).'),
    B('drc_plain_n', 'Plain blocked 2MKs', "The player's blocked 2MKs (press_outcomes) with no 2MK Drive Rush cancel at that second or the one before: the base of the plain blocked 2MK value (2026-12-16)."),
    Metric('drc_2mk_combo_value', 'Value per 2MK Drive Rush combo', 'Drive', 'ratio', num='drc_combo_value', den='drc_combo_n', better='higher', since=_DRC,
           meaning="Per combo with starter 2MK, no super and 2.5+ Drive bars spent: its damage plus damage dealt minus taken over the next 1-6 s (round timer seconds)."),
    Metric('drc_2mk_combo_damage', 'Damage per 2MK Drive Rush combo', 'Drive', 'ratio', num='drc_combo_dmg', den='drc_combo_n', better='higher', since=_DRC,
           meaning='The combo damage alone of the combos in Value per 2MK Drive Rush combo.'),
    Metric('drc_2mk_pressure_value', 'Net damage per 2MK Drive Rush cancel into pressure', 'Drive', 'ratio', num='drc_press_value', den='drc_press_n', better='higher', since=_DRC,
           meaning='Per pressure or whiff 2MK Drive Rush cancel: damage dealt minus taken over the next 0-4 s.'),
    Metric('drc_2mk_plain_block_value', 'Net damage per plain blocked 2MK', 'Drive', 'ratio', num='drc_plain_value', den='drc_plain_n', better='higher', since=_DRC,
           meaning="Per blocked 2MK with no Drive Rush cancel: damage dealt minus taken over the next 0-4 s (the break-even model's plain-block value)."),
]
# ---- coaching spots (shog approved 2026-12-16, from a Full review; shotokan/spots.py, ingest step 'spots'): gapped light >
# non-light pairs in the player's strings, covering wake-ups at a round / game point while the opponent has a reversal ready,
# and throws taken right after the opponent's light at -1 or worse (where a jab beats the throw). Set-level counters only.
ALL += [
    B('glp_n', 'Light > non-light follow-ups judged', "Pairs of adjacent presses in the player's oki and pressure strings: a blocked light (5LP, 2LP, 5LK, 2LK) then a strike that is not a light (no throw, Drive Rush, frame kill, jump or press of unknown startup), judged against the light (chained / cancelled, frame trap or gapped). Gaps of 16+ frames are left out (likely deliberate delays, not links; 2026-12-16)."),
    R('gapped_light_pairs_pct', 'glp_gapped', 'glp_n', 'Light > non-light follow-ups gapped (%)', 'Offense', 'lower', since='2026-12-16',
      meaning="Of the light > non-light pairs (e.g. 5LP > 2MP, 2LP > 2MK), those with a gap of 1-15 frames: a 4-frame button pressed on the defender's first free frame is active first. Gaps of 16+ frames are left out of both counts (likely deliberate delays); a shorter deliberate delay still counts as gapped."),
    B('kr_n', 'Keypoint wake-ups with a reversal ready', "The opponent's wake-ups (the player attacking) at the player's round point (this round wins the game, from games.round_winners) or game point (this game wins an FTn set, from the games won) while the opponent had 3 super bars or 2+ Drive and wasn't burnt out; or where a reversal the opponent could afford would kill the player (life <= its likely damage: the median damage of that character's wake-up reversals of that level, else of every character's; only levels the character has used as a wake-up reversal). 2026-12-16; lethal added the same day."),
    R('keypoint_rev_cover_pct', 'kr_covered', 'kr_n', 'Keypoint wake-ups covered with a reversal ready (%)', 'Offense', None, since='2026-12-16',
      meaning="Of kr_n, the wake-ups the player covered (bait, block, walk back or held: wake_ups.covered). sf6-coach-shog: bait the reversal in key interactions such as a round or game point; neither end is better by itself (covering every time gives up the oki)."),
    R('keypoint_rev_hit_pct', 'kr_rev_hit', 'kr_n', "Keypoint wake-ups where the opponent's reversal hit (%)", 'Offense', 'lower', since='2026-12-16',
      meaning='Of kr_n, the wake-ups where the opponent reversed with Drive or super (Drive Reversal, OD, super) and it hit or traded.'),
    B('mlt_n', "Opponent's blocked lights at -1 or worse", "Times the player left blockstun from the opponent's light (5LP, 2LP, 5LK, 2LK), not chained or cancelled, measured at -1 or worse for the opponent (a jab beats a throw there; rows without a measured value or with a mismeasure are left out; 2026-12-16)."),
    B('mlt_throws', "Opponent's throws right after a light at -1 or worse", "Of mlt_n, the opponent went for a normal throw: it landed (within 45 frames), was teched, was hit by the player, or whiffed (2026-12-16)."),
    R('minus_light_throw_taken_pct', 'mlt_taken', 'mlt_throws', "Throws taken right after the opponent's light at -1 or worse (%)", 'Defense', 'lower', since='2026-12-16',
      meaning="Of the opponent's throws right after their blocked light at -1 or worse, those that landed on the player. A jab beats the throw there (a throw is 5 frames and wins no tie). Taking a throw is often the right call elsewhere (sf6-coach-shog); this is the spot where it isn't."),
    C('minus_light_throws_taken', "Throws taken right after the opponent's light at -1 or worse", 'Defense', 'lower', num='mlt_taken', since='2026-12-16',
      meaning='The count of minus_light_throw_taken_pct, per round.'),
]
# ---- throw share of turns (2026-12-16, the throw-aversion report; shotokan/tickthrow.py turn_share, ingest step 'tickthrow'):
# throws per opportunity (per opponent wake-up and per own pressure string), not per round, so more knockdowns don't read as
# heavier throwing. Normal throws only; command grabs counted apart. Set-level counters only.
ALL += [
    B('ts_turns', 'Turns (opponent wake-ups + own pressure strings)', "Every opponent wake-up (wake_ups, the player attacking, pressed on or not) plus every pressure string by the player (2026-12-16)."),
    B('ts_wk', 'Opponent wake-ups (wake_ups rows)', "Every wake-up of the opponent from the player's knockdowns, from the reversal step's wake_ups table (2026-12-16)."),
    B('ts_prs', 'Own pressure strings', "The player's pressure strings (pressure_strings, one per string; 2026-12-16)."),
    R('throw_turn_share_pct', 'ts_throw_turns', 'ts_turns', 'Throw share of turns (%)', 'Offense', None, since='2026-12-16',
      meaning="Wake-ups where the player's oki choice was a normal throw (the first real press of the oki string; a throw set up with a whiffed button or a Drive Rush first counts) plus pressure strings with a normal throw on any press, over all opponent wake-ups and own pressure strings. Per opportunity, so more knockdowns don't read as heavier throwing. Command grabs are counted apart (cmd_grab_turn_share_pct). Read against MR-expected results in the throw-aversion report (2026-12-16)."),
    R('oki_throw_share_pct', 'ts_wk_throw', 'ts_wk', 'Wake-ups with a throw as the oki choice (%)', 'Offense', None, since='2026-12-16',
      meaning="The oki half of the throw share of turns: opponent wake-ups where the first real press of the player's oki string was a normal throw (command grabs apart)."),
    R('pressure_throw_share_pct', 'ts_prs_throw', 'ts_prs', 'Pressure strings with a throw (%)', 'Offense', None, since='2026-12-16',
      meaning="The pressure half of the throw share of turns: the player's pressure strings with a normal throw on any press."),
    R('cmd_grab_turn_share_pct', 'ts_cg_turns', 'ts_turns', 'Command-grab share of turns (%)', 'Offense', None, since='2026-12-16',
      meaning="Turns with a landed command grab and no normal throw: wake-ups whose first real oki press was a command grab that landed, plus pressure strings with a landed command grab and no normal throw. A whiffed command grab isn't seen (no common name), so this is a floor."),
    C('knockdowns_scored', 'Knockdowns scored (opponent wake-ups)', 'Offense', 'higher', num='ts_wk', since='2026-12-16',
      meaning="Opponent wake-ups from the player's knockdowns (throws included: every landed throw is a knockdown), per round."),
    R('throw_connected_landed_pct', 'ts_thr_landed', 'ts_thr_connected', 'Throws landed of those that connected (%)', 'Offense', None, since='2026-12-16',
      meaning="Normal throws landed over landed + teched by the opponent (the opponent's throw techs). Whiffed throws and throws hit by a strike are left out."),
]
PUNISH_BANDS = (('46', '-4 to -6'), ('710', '-7 to -10'), ('11', '-11 or worse'))
for _c, _w in PUNISH_BANDS:
    ALL += [
        B(f'pst_n_{_c}', f'Punishes judged for the starter, windows {_w}', f'pst_n for windows of {_w} (the measured advantage, else the wiki block advantage; 2026-12-16).'),
        R(f'punish_starter_optimal_{_c}_pct', f'pst_opt_{_c}', f'pst_n_{_c}', f'Punishes with the best starter available, windows {_w} (%)', 'Defense', 'higher', since='2026-12-16'),
        Metric(f'punish_damage_gap_{_c}', f'Damage left per punish, windows {_w}', 'Defense', 'ratio', num=f'pst_gap_{_c}', den=f'pst_n_{_c}', better='lower', since='2026-12-16'),
    ]
# ---- jump-in context (2026-12-15, shog via Discord): what came right before each jump, frame-exact from the capture
# (shared_core_antiair.jump_context; a release within 12 frames, the reaction time, before the jump started). Counters
# jump_ins_<code>[_free|_aa] (jumps faced) and jumps_in_<code>[_free|_aa] (own jumps); <code>_ctx_n = jumps with a context.
JUMP_CTX = (('outpress', "right out of the defender's pressure", "the jumper left blockstun from the defender's button at most 12 frames before jumping"),
            ('inpress', "in the jumper's own pressure", "the defender left blockstun from the jumper's button at most 12 frames before the jump, or was still in it (jumper plus)"),
            ('kd', 'around a knockdown', "the defender was still knocked down at the jump start (an oki jump), or either player got up at most 12 frames before it (a wake-up jump)"),
            ('throw', 'after a throw or throw tech', "the same as a knockdown after a landed throw, or at most 12 frames after a throw tech"),
            ('neutral', 'in neutral', 'none of the other contexts'))
ALL += [
    B('jump_ins_ctx_n', 'Jumps faced with a context', 'Jumps faced whose context is known (sets backfilled or analysed from 2026-12-15).'),
    B('jumps_in_ctx_n', 'Own jumps with a context', 'Own jumps whose context is known (sets backfilled or analysed from 2026-12-15).'),
]
for _c, _w, _m in JUMP_CTX:
    _who = {'outpress': "right out of the player's own pressure", 'inpress': "in the opponent's pressure"}.get(_c, _w)
    _own = {'outpress': "right out of the opponent's pressure", 'inpress': "in the player's own pressure"}.get(_c, _w)
    ALL += [
        R(f'jump_faced_{_c}_pct', f'jump_ins_{_c}', 'jump_ins_ctx_n', f'Jumps faced {_who} (%)', 'Defense', None,
          f'Share of the opponent jumps at this player that came {_w}: {_m}.', since='2026-12-15'),
        R(f'anti_air_{_c}_pct', f'jump_ins_{_c}_aa', f'jump_ins_{_c}_free', f'Anti-aired when free, jumps {_who} (%)', 'Defense', 'higher',
          f'Anti-air rate (anti-air, air-to-air, trade over the jumps the player was free to anti-air) for jumps {_w}: {_m}.', since='2026-12-15'),
        R(f'own_jump_{_c}_pct', f'jumps_in_{_c}', 'jumps_in_ctx_n', f'Own jumps {_own} (%)', 'Neutral', None,
          f"Share of this player's own jumps at the opponent that came {_w}: {_m}.", since='2026-12-15'),
        R(f'own_jump_{_c}_aa_pct', f'jumps_in_{_c}_aa', f'jumps_in_{_c}_free', f'Own jumps anti-aired when the opponent was free, {_own} (%)', 'Neutral', 'lower',
          f"Own jumps {_w} that got anti-aired, out of those the opponent was free to anti-air: {_m}.", since='2026-12-15'),
    ]
# ---- what the defender did about a jump they were free to anti-air (T-321, 2026-12-31; shared_core_antiair.answer_of / answer_counts).
# 'Not ready' = answer 'none': no anti-air, parry or button from the reaction time on, and no movement that differs from blocking; why, the inputs don't say, and no text here may.
NOT_READY = 'Not ready = they stood, crouched, blocked or walked back (the same input as blocking), or a button pressed too early was still out and missed. The inputs show that, not why: a focus on something else, a jump seen too late and a choice to block look the same.'
JUMP_SITUATIONS = (('outpress', "right out of the player's own pressure", "the jumper left blockstun from the player's button at most 12 frames before jumping"),
                   ('inpress', "in the opponent's pressure", "the player left blockstun from the jumper's button at most 12 frames before the jump, or was still in it"),
                   ('kd', 'around a knockdown', 'either player was knocked down, or got up at most 12 frames before the jump'),
                   ('throw', 'after a throw or throw tech', 'the same after a landed throw, or at most 12 frames after a throw tech'),
                   ('whiffd', "after the player's own whiffed normal", "from neutral, while the player's ground normal that touched nothing was still out, or within 30 frames after it ended"),
                   ('whiffj', "after the jumper's whiffed normal", "from neutral, within 30 frames after the jumper's ground normal that touched nothing had ended"),
                   ('plain', 'in neutral, no whiff before', 'from neutral, without a whiffed ground normal of either player in the 30 frames before'))
ALL += [
    B('jump_ins_ans_n', 'Free jumps faced with an answer', 'Jumps the player was free to anti-air whose inputs were read (sets backfilled or analysed from 2026-12-31).'),
    R('anti_air_ready_pct', 'jump_ins_ready', 'jump_ins_ans_n', 'Ready for a jump when free (%)', 'Defense', 'higher',
      'Jumps the player was free to anti-air that met an anti-air (also one too late), a parry, any other button or a movement (a jump, a dash or walking under it), whatever came of it, or that a button already out stopped. The rest were not ready. ' + NOT_READY, since='2026-12-31', min_n=20),
    R('anti_air_worked_pct', 'jump_ins_went_stopped', 'jump_ins_went', 'Jumps stopped when they pressed a button (%)', 'Defense', 'higher',
      'Of the jumps the player was free for and pressed a button against once they could react to it (parries apart), the share that was stopped: an anti-air, air-to-air, trade or a punish of the landing. Jumps stopped by a button that was already out are left out. '
      'The button may have been meant for something else.', since='2026-12-31', min_n=10),
    R('anti_air_misinput_pct', 'jump_ins_misinput', 'jump_ins_aa_special', 'Anti-air special misinputs (%)', 'Defense', 'lower',
      "Of the times the player went for the character's anti-air special against a jump they were free for, the share where its motion and button were there but another move came out, or none. "
      'Classic controls only, and only characters whose motion can be read (623, 236, 22, [2]8, and C. Viper). About 1 in 15 is a walk or a poke that looks like one.', since='2026-12-31', min_n=10),
]
JUMP_ZONES = (('nt', 'no time left', 'no time (0 frames or fewer)'), ('f1', '1-6 frames left', '1 to 6 frames'), ('f7', '7-14 frames left', '7 to 14 frames'), ('f15', '15 or more frames left', '15 frames or more'))   # T-326; shared_core_antiair.ZONES (shog)
NO_TIME = "The player is still in that move when the jump usually arrives: answering it would take inhuman reaction time, so these are not missed anti-airs."
ALL += [   # T-326 (2027-01-01)
    R('anti_air_late_pct', 'jump_ins_late', 'jump_ins_late_n', 'Anti-air special too late (%)', 'Defense', 'lower',
      "Jumps the player was free to anti-air that hit, with the motion of the character's anti-air special finished and its button 1 to 3 frames after the hit. They count as ready, not as a button pressed in time or a misinput. "
      'Only the jumps where a late one can be read: Classic controls, and characters with a 623, 22 or [2]8 anti-air special, and Ingrid. No value for the others.', since='2027-01-01', min_n=20),
    R('anti_air_threw_pct', 'jump_ins_threw', 'jump_ins_ans_n', 'Throw input at a jump, throw or tech (%)', 'Defense', None,
      'Jumps the player was free to anti-air where a throw input (a throw or a throw tech: the same buttons) came out first once they could react, and did not stop the jump. It may have been a tech against a jump (a jump shimmy).', since='2027-01-01', min_n=20),
    Metric('dp_input_frames', 'DP input time against a jump (frames)', 'Defense', 'ratio', num='jump_ins_dp_in_f', den='jump_ins_dp_in_n', better='lower', since='2027-01-01', min_n=10,
           meaning='Frames from the first direction of the 623 motion to its button, both counted (3 at best), on the DPs that came out against a jump. Late DPs (after the hit) and DPs out of a held walk or crouch (the first direction held 8 frames or more, where the start of the motion cannot be seen) are left out. '
                   'Most jumps leave time to spare, so this is how long the player takes, not the fastest they can do.'),
]
for _c, _w, _m in JUMP_ZONES:
    _z = f"when the jump started during the player's own ground normal or throw and left {_m} between being free of it and the jump's usual arrival"
    ALL.append(C(f'jump_faced_{_c}', f'Jumps faced during their own button or throw, {_w}', 'Defense', None, f'Jumps at the player {_z}. Free to anti-air or not. Per round.' + (' ' + NO_TIME if _c == 'nt' else ''), num=f'jump_ins_{_c}', since='2027-01-01'))
    if _c == 'nt':   # no rate: nothing to be ready for. The counts behind it, as 'Ready for a jump when free' still has them in its base
        ALL += [B('jump_ins_nt_ans', 'Jumps with no time left, seen as free', f'Jumps at the player {_z}, where the player was standing or walking for a moment before the jump landed, so they are among the jumps the player was free for. ' + NO_TIME),
                B('jump_ins_nt_none', 'Jumps with no time left, counted as not ready', 'Of those, the ones without an answer. They are still counted in the not-ready numbers.')]
        continue
    ALL += [R(f'anti_air_not_ready_{_c}_pct', f'jump_ins_{_c}_none', f'jump_ins_{_c}_ans', f'Not ready for the jump, {_w} after their own button (%)', 'Defense', 'lower',
              f'Jumps the player was free to anti-air they were not ready for, {_z}. ' + NOT_READY, since='2027-01-01', min_n=10)]
for _c, _w, _m in JUMP_SITUATIONS:
    ALL.append(R(f'anti_air_not_ready_{_c}_pct', f'jump_ins_{_c}_none', f'jump_ins_{_c}_ans', f'Not ready for the jump, {_w} (%)', 'Defense', 'lower',
                 f'Jumps the player was free to anti-air they were not ready for, when the jump came {_w}: {_m}. ' + NOT_READY, since='2026-12-31', min_n=10))
# ---- jumps at the player's own fireball (T-329, 2027-01-01; shared_core_antiair.fireball_counts, shared_core_projectiles.metrics): one fireball and a fireball trap apart
FB_NO_TIME = "The player is still in the throw when the jump usually arrives: answering it would take inhuman reaction time, so these are not missed anti-airs."
FB_LEFT = "Time left = from being free of the throw, as the capture shows it, to the jump's usual arrival. Jumps the fireball itself hit and jumps that landed out of range are left out."
ALL += [
    C('jump_ins_by_fireball', "Jumps stopped by the player's own fireball", 'Defense', None,
      "Opponent jumps that ended with the jumper being hit by the player's fireball, in the air or on landing. Not an anti-air: none was needed, so they are on neither side of the anti-air rate.", since='2027-01-01'),
    R('own_jumps_by_fireball_pct', 'jumps_in_by_fireball', 'jumps_in', "Own jumps hit by the opponent's fireball (%)", 'Neutral', 'lower',
      "This player's own jumps that ended with the opponent's fireball hitting them. Before 2027-01-01 they counted as anti-aired.", since='2027-01-01', min_n=20),
]
for _c, _w, _m, _n in (('n', 'one fireball', "the player had thrown one fireball on its own, and the opponent jumped while it was on its way", 10),
                       ('t', 'fireball trap', "the opponent had blocked a fireball, the player's next one was started at most 12 frames after that block, and the opponent jumped after the block (A.K.I. left out)", 20)):
    _b = f'jump_ins_fb{_c}'
    ALL += [
        R(f'jump_fireball_{_c}_nt_pct', f'{_b}_nt', _b, f'Jumps at their own fireball with no time left, {_w} (%)', 'Defense', None, f'Jumps at the player where {_m}: the share that left no time. {FB_NO_TIME} {FB_LEFT}', since='2027-01-01', min_n=_n),
        R(f'jump_fireball_{_c}_f1_pct', f'{_b}_f1', _b, f'Jumps at their own fireball with 1-7 frames left, {_w} (%)', 'Defense', None, f'Jumps at the player where {_m}: the share that left 1 to 7 frames, enough for a DP only when its motion begins during the throw. {FB_LEFT}', since='2027-01-01', min_n=_n),
        R(f'jump_fireball_{_c}_f8_pct', f'{_b}_f8', _b, f'Jumps at their own fireball with 8 or more frames left, {_w} (%)', 'Defense', None, f'Jumps at the player where {_m}: the share that left 8 frames or more, time for the whole input of a DP once free. {FB_LEFT}', since='2027-01-01', min_n=_n),
        R(f'anti_air_fireball_{_c}_pct', f'{_b}_aa', f'{_b}_time', f'Anti-aired when their own fireball left time, {_w} (%)', 'Defense', 'higher', f'Jumps at the player where {_m}, and 1 frame or more was left: the share the player anti-aired (anti-air, air-to-air, trade). {FB_LEFT}', since='2027-01-01', min_n=_n),
    ]
ALL += [
    B('fireball_trap_n', 'Blocked fireballs whose advantage was read', "The player's fireballs the opponent blocked from neutral, thrown from the ground, outside burnout and with the block advantage measured. A.K.I. left out."),
    R('fireball_trap_open_pct', 'fireball_trap_open', 'fireball_trap_n', 'Blocked fireballs from which a trap is open (%)', 'Neutral', None,
      "Blocked fireballs after which the same one again, thrown at once, leaves the player free before a jump on the first possible frame arrives (38 frames). Calculated from the measured advantage, not from real jumps. It grows with the distance: the longer a fireball flies, the sooner the player is free after it.", since='2027-01-01', min_n=20),
    R('fireball_trap_full_pct', 'fireball_trap_full', 'fireball_trap_n', 'Blocked fireballs from which a trap leaves time for a whole DP (%)', 'Neutral', None,
      'The same with 8 frames or more left: time for the whole input of a DP once free.', since='2027-01-01', min_n=20),
]
for ev, base, word in (('after_block', 'after_block_n', 'after blocking a string'), ('wake_up', 'wake_up_n', 'on wake-up')):
    ALL += [
        R(f'{ev}_hold_pct', f'{ev}_hold', base, f'Held block {word} (%)', 'Defense', None, aliases=(f'{ev}_hold',)),
        R(f'{ev}_attack_pct', f'{ev}_attack', base, f'Pressed a button {word} (%)', 'Defense', None, aliases=(f'{ev}_attack',)),
        R(f'{ev}_reversal_timing_pct', f'{ev}_attack_f0', base, f'Pressed on the first free frame {word} (%)', 'Defense', None,
          'An attack, special or super within 1 frame of being free (frames_until <= 1).', aliases=(f'{ev}_attack_f0',)),
        R(f'{ev}_parry_pct', f'{ev}_parry', base, f'Drive Parry {word} (%)', 'Defense'),
        R(f'{ev}_jump_pct', f'{ev}_jump', base, f'Jumped {word} (%)', 'Defense', aliases=(f'{ev}_jump',)),
        R(f'{ev}_backdash_pct', f'{ev}_backdash', base, f'Backdashed {word} (%)', 'Defense', None,
          'A backdash (capture state NOKI, BAS_DASH_B) as the first action; missed before 2026-12-16, when it read as the next action or as holding.',
          since='2026-12-16'),
    ]
ALL += [
    R('wake_up_air_pct', 'wake_up_air', 'wake_up_n', 'Air option on wake-up (%)', 'Defense', None,
      "A wake-up jump into one of the approved air options (Juri Shiku-sen, Chun-Li air Hundred Lightning Kicks, Cammy Cannon Strike, "
      "C. Viper air Burn Kick; shotokan/wakeup.py), counted apart from jumps.", since='2026-12-16'),
]
# ---- wake-up option EV (2026-12-16, shog; shotokan/wakeup.py): the defender's option on each wake-up x the attacker's oki choice,
# net damage over 3 s with the option's Drive / super spend valued (set_stats wev_*, set-level, sparse)
WAKEUP_OPTIONS = (   # (code, label, what it is); shotokan/wakeup.py classifies them and reads its labels from here
    ('block', 'Block', 'nothing (blocked, or was hit or thrown before acting)'),
    ('tech', 'Throw tech', 'a throw (a throw tech attempt)'),
    ('invrev', 'Invincible reversal', 'a special or super frame data marks fully or strike invincible from frame 1'),
    ('armrev', 'Armor / counter reversal', 'a special or super with armor or a counter from frame 1 (not invincible)'),
    ('nonrev', 'Special / super (not invincible)', 'a special or super frame data says is not invincible from frame 1'),
    ('unkrev', 'Reversal (invincibility unknown)', 'a special or super frame data does not have'),
    ('drev', 'Drive Reversal', 'a Drive Reversal'),
    ('parry', 'Drive Parry', 'a Drive Parry'),
    ('di', 'Drive Impact', 'a Drive Impact'),
    ('backdash', 'Backdash', 'a backdash'),
    ('dash', 'Forward dash', 'a forward dash'),
    ('fjump', 'Forward jump', 'a forward jump (not into an air option)'),
    ('njump', 'Neutral jump', 'a neutral jump (not into an air option)'),
    ('bjump', 'Back jump', 'a back jump (not into an air option)'),
    ('iair', 'Instant air option', 'a jump into an approved air option within 10 frames of leaving the ground'),
    ('dair', 'Delayed air option', 'a jump into an approved air option later than 10 frames after leaving the ground'),
    ('normal', 'Wake-up normal', 'a normal button (not a throw or Drive Impact)'),
    ('other', 'Other', 'anything else'),
)
_WOPT = WAKEUP_OPTIONS
ALL += [
    B('wev_n', 'Wake-ups with an option and an oki choice', 'Own wake-ups whose option is known and where the opponent made an oki choice '
      '(not far): the base of the wake-up option shares and EV (2026-12-16).'),
    Metric('wakeup_ev', 'Wake-up net per wake-up', 'Defense', 'ratio', num='wev_net', den='wev_n', better='higher', since='2026-12-16',
           meaning='Over own wake-ups (not far): damage dealt - damage taken in the 3 s from waking up, minus the Drive / super the wake-up '
                   'option spent (reversal_calibration.json bar values, + the burnout cost when it burnt the player out).'),
]
for _o, _lab, _what in _WOPT:
    ALL += [
        R(f'wakeup_opt_{_o}_pct', f'wev_{_o}_n', 'wev_n', f'Wake-up option: {_lab} (%)', 'Defense', None,
          f'Share of own wake-ups (not far) where the first action within 12 frames was {_what}.', since='2026-12-16'),
        Metric(f'wakeup_ev_{_o}', f'Wake-up EV: {_lab}', 'Defense', 'ratio', num=f'wev_{_o}_net', den=f'wev_{_o}_n', better='higher', since='2026-12-16',
               meaning=f'Net per wake-up when the option was {_what}: damage dealt - taken over 3 s - the spend (damage-equivalents), any oki choice.'),
        Metric(f'wakeup_ev_{_o}_vs_meaty', f'Wake-up EV: {_lab} vs a meaty', 'Defense', 'ratio', num=f'wev_{_o}_meaty_net', den=f'wev_{_o}_meaty_n',
               better='higher', since='2026-12-16', meaning=f'As Wake-up EV: {_lab}, when the opponent pressed a meaty strike.'),
        Metric(f'wakeup_ev_{_o}_vs_throw', f'Wake-up EV: {_lab} vs a throw', 'Defense', 'ratio', num=f'wev_{_o}_throw_net', den=f'wev_{_o}_throw_n',
               better='higher', since='2026-12-16', meaning=f'As Wake-up EV: {_lab}, when the opponent went for a throw.'),
        Metric(f'wakeup_ev_{_o}_vs_cov', f'Wake-up EV: {_lab} vs a covered wake-up', 'Defense', 'ratio', num=f'wev_{_o}_cov_net', den=f'wev_{_o}_cov_n',
               better='higher', since='2026-12-16', meaning=f'As Wake-up EV: {_lab}, when the opponent covered (bait, block, walk back, held).'),
    ]
# Safe jumps on oki (2026-12-16, shotokan/safejump.py, table knockdowns; shog approved via Discord). Safe-jump knockdown
# advantage by the jumping character: Chun-Li +46, Zangief +43, A.K.I. +44, everyone else +42; Dhalsim's oki jumps are
# 'setup jump' (no number). Counters sj_* are the attacker's, sjd_* the defender's. Since T-164 (2026-12-21) the number
# against each wake-up is the standard one - (the defender's fastest usable reversal startup - 5) (shotokan/wakerev.py).
_SJ = '2026-12-16'
SJ_CHOICES = (
    ('safe', 'Safe jump', 'a safe jump: the air attack active on the wake-up frame and the jump started at least the safe-jump number of frames before it (the character\'s standard number, which assumes a 5-frame reversal, minus the defender\'s fastest usable reversal startup - 5; since 2026-12-21)'),
    ('meaty', 'Meaty jump (not safe)', 'a meaty air attack on the wake-up frame from a jump started too late to land in time to block the defender\'s fastest usable reversal, or against a defender who could use an armored reversal (E. Honda OD Sumo Headbutt)'),
    ('late', 'Late jump', 'a jump whose air attack was active only after the wake-up (or an empty jump landing 10+ frames after it)'),
    ('empty', 'Empty jump', 'an oki jump with no air attack (or one that was over before the wake-up)'),
    ('setup', 'Setup jump (Dhalsim)', "a Dhalsim oki jump (no safe-jump number; recorded, not judged)"),
    ('jump', 'Oki jump, class unknown', 'an oki jump whose air attack made no contact and has no measured active window'),
    ('gmeaty', 'Ground meaty', 'a ground strike on the wake-up'),
    ('throw', 'Throw', 'a throw or command grab on the wake-up'),
    ('fkill', 'Frame kill only', 'a whiffed button to time the oki and nothing after it'),
    ('walkback', 'Walk back', 'walked or dashed back from outside throw range'),
    ('shimmy', 'Shimmy', 'walked back from throw range'),
    ('wait', 'Wait', 'stayed within 3 squares without pressing'),
    ('ended', 'Round ended', 'the round ended before the wake-up'),
    ('nothing', 'Nothing', 'far away (3+ squares) or never free before the wake-up'),
)
SJ_RES = (('blocked', 'blocked'), ('hit', 'hit'), ('pparry', 'perfect parried'), ('parry', 'parried (regular)'),
          ('revblocked', 'reversal blocked'), ('beaten', 'beaten (the jumper was hit)'), ('other', 'other (whiffed: backdash, jump, ...)'))
ALL += [
    B('sj_kd', 'Knockdowns (oki choice base)', 'Knockdowns the player scored (including rounds that ended first): the base of the oki-choice shares (2026-12-16).'),
    B('sj_avail', 'Knockdowns with a safe jump available', "Knockdowns at or above the player's safe-jump number against the defender (the standard "
      "Chun-Li +46, Zangief +43, A.K.I. +44, others +42, none for Dhalsim, minus the defender's fastest usable reversal startup - 5 since "
      '2026-12-21) with the defender within oki-jump reach after walking forward in the spare frames and no usable armored reversal (2026-12-16).'),
    B('sjd_safe', 'Safe jumps faced', "The opponent's safe jumps on the player's wake-up (2026-12-16)."),
    B('sjd_empty', 'Empty oki jumps faced', "The opponent's empty jumps on the player's wake-up (2026-12-16)."),
    R('safe_jump_available_pct', 'sj_avail_safe', 'sj_avail', 'Safe jumps when available (%)', 'Offense', None, since=_SJ,
      meaning="Knockdowns with a safe jump available (at or above the character's number, in range) where the player safe-jumped."),
    R('oki_jump_available_pct', 'sj_avail_jump', 'sj_avail', 'Oki jumps when a safe jump was available (%)', 'Offense', None, since=_SJ,
      meaning='Knockdowns with a safe jump available where the player jumped at all (safe, meaty, late, empty or unknown).'),
    C('safe_jumps', 'Safe jumps', 'Offense', None, num='sj_kd_safe', since=_SJ,
      meaning="Safe jumps on the opponent's wake-up (the air attack active on the wake-up frame, the jump started at least the "
              "safe-jump number against the defender's fastest usable reversal of frames before it)."),
] + [R(f'oki_choice_{_c}_pct', f'sj_kd_{_c}', 'sj_kd', f'Oki choice: {_lab} (%)', 'Offense', None, since=_SJ,
       meaning=f"Share of the player's knockdowns where the first oki choice was {_what} (knockdowns table).")
     for _c, _lab, _what in SJ_CHOICES] + [
    R(f'safe_jump_{_r}_pct', f'sj_safe_{_r}', 'sj_kd_safe', f'Safe jumps {_lab} (%)', 'Offense', None, since=_SJ,
      meaning=f"Share of the player's safe jumps that were {_lab}: the safe-jump outcome mix.")
    for _r, _lab in SJ_RES] + [
    Metric('safe_jump_land_adv', 'Frame advantage after a blocked safe jump', 'Offense', 'ratio', num='sj_safe_adv', den='sj_safe_adv_n',
           better='higher', since=_SJ, meaning="Blocked or parried safe jumps: the defender's first free frame minus the player's first actionable frame after landing."),
    Metric('safe_jump_drive_taken', 'Opponent Drive lost per blocked safe jump', 'Offense', 'ratio', num='sj_safe_drive', den='sj_safe_blocked',
           better='higher', since=_SJ, meaning='Bars of Drive the defender lost blocking the safe jump (to the end of its hitstop).'),
    Metric('safe_jump_net', 'Net damage per safe jump', 'Offense', 'ratio', num='sj_safe_net', den='sj_safe_net_n', better='higher', since=_SJ,
           meaning='Damage dealt minus damage taken in the 3 s from the wake-up (wake_ups ev_*), per safe jump.'),
    R('meaty_jump_beaten_pct', 'sj_meaty_beaten', 'sj_kd_meaty', 'Meaty (not safe) jumps beaten (%)', 'Offense', 'lower', since=_SJ,
      meaning='Meaty jumps that were not safe where the jumper was hit (anti-aired, traded or hit by a reversal).'),
    R('empty_jump_bait_pct', 'sj_empty_baited', 'sj_kd_empty', 'Empty oki jumps that baited a parry (%)', 'Offense', 'higher', since=_SJ,
      meaning="The player's empty oki jumps where the defender Drive Parried in the 30 frames from waking up (a baited parry)."),
    R('empty_jump_bait_paid_pct', 'sj_empty_bait_paid', 'sj_empty_baited', 'Baited parries punished (%)', 'Offense', 'higher', since=_SJ,
      meaning="After an empty oki jump baited a parry, the player's next press within 60 frames of landing hit, punish countered or threw."),
    R('empty_jump_throw_pct', 'sj_empty_throw', 'sj_kd_empty', 'Empty oki jumps into a throw (%)', 'Offense', None, since=_SJ,
      meaning="The player's empty oki jumps whose next press after landing was a throw."),
    Metric('empty_jump_net', 'Net damage per empty oki jump', 'Offense', 'ratio', num='sj_empty_net', den='sj_empty_net_n', better='higher', since=_SJ,
           meaning='Damage dealt minus damage taken in the 3 s from the wake-up (wake_ups ev_*), per empty oki jump.'),
    R('safe_jump_faced_pparry_pct', 'sjd_safe_pparry', 'sjd_safe', 'Safe jumps faced: perfect parried (%)', 'Defense', 'higher', since=_SJ,
      meaning="The opponent's safe jumps the player perfect parried (the capture's ParryJust stat on the contact)."),
    R('safe_jump_faced_parry_pct', 'sjd_safe_parry', 'sjd_safe', 'Safe jumps faced: parried, not perfect (%)', 'Defense', None, since=_SJ),
    R('safe_jump_faced_block_pct', 'sjd_safe_block', 'sjd_safe', 'Safe jumps faced: blocked (%)', 'Defense', None, since=_SJ,
      meaning='Blocking a safe jump costs Drive and leaves the attacker plus (2026-12-16).'),
    R('safe_jump_faced_hit_pct', 'sjd_safe_hit', 'sjd_safe', 'Safe jumps faced: got hit (%)', 'Defense', 'lower', since=_SJ),
    R('safe_jump_faced_rev_pct', 'sjd_safe_rev', 'sjd_safe', 'Safe jumps faced: reversal attempted (%)', 'Defense', 'lower', since=_SJ,
      meaning="The player reversaled into the opponent's safe jump (wake_ups def_option: invincible, armored, other special / super, Drive Reversal)."),
    R('safe_jump_faced_beat_pct', 'sjd_safe_beat', 'sjd_safe', 'Safe jumps faced: beaten (%)', 'Defense', 'higher', since=_SJ,
      meaning="The player hit the jumper (an anti-air, a reversal the jump wasn't timed for, or a mistimed jump)."),
    R('empty_jump_faced_parried_pct', 'sjd_empty_parried', 'sjd_empty', 'Empty oki jumps faced: parried (baited) (%)', 'Defense', 'lower', since=_SJ,
      meaning="The opponent's empty oki jumps where the player Drive Parried (baited)."),
    R('empty_jump_faced_punished_pct', 'sjd_empty_punished', 'sjd_empty', 'Empty oki jumps faced: baited and punished (%)', 'Defense', 'lower', since=_SJ,
      meaning="The opponent's empty oki jumps where the player parried and the opponent's next press hit, punish countered or threw."),
]
ALL += [
    # ---- neutral
    R('whiff_punish_pct', 'whiff_punishes', 'whiff_chances', 'Whiff-punish chances converted (%)', 'Neutral', 'higher', aliases=('whiff_punish_rate',),
      meaning='A whiff punish: punishing the recovery of a move that missed completely (15+ frame recovery), as against a block punish (a blocked move unsafe on block). Whiffed ground normals only; whiffed throws and throw techs are counted apart since 2026-12-12 (Throw techs punished, Whiffed throws punished). '
              'Since T-137 (2026-12-18) every punished 15f+ window the player was free for is a chance, and whiffers without a box '
              'library get a learned limb reach, so the chances went up (more reachable misses) and the rate moved with them.'),
    R('whiff_punish_sweep_pct', 'wp_sweep', 'wp_hits', 'Whiff punishes landed with a sweep (%)', 'Neutral', None, since='2026-12-16',
      meaning="Of the player's whiff-punish hits (hits with the damage lens 'Whiff punished'), the share whose starter is one of the "
              "character's sweeps: every 2HK but A.K.I.'s and Ed's, plus A.K.I. 2HP, Arjun 2MP, Blanka 3HP (slide), Dee Jay 2MK, Dhalsim "
              "1HK and 2HK (slide), Ed 2HP, Elena 3HK (slide), JP 3HP, M. Bison 3HK (slide), Manon 3HK (slide) (frame_data `sweep`, "
              "shotokan/sweeps.py; 2026-12-16)."),
    C('whiff_short_chances', 'Short whiffs in range', 'Neutral', None, 'Opponent whiffs recovering in under 15 frames, the player free and in reach: only a spacing trap converts these.', since='2026-12-13'),
    R('whiff_short_punish_pct', 'whiff_short_punishes', 'whiff_short_chances', 'Short whiffs (<15f) converted (%)', 'Neutral', 'higher', since='2026-12-13'),
    C('whiffs_punished', 'Own whiffs punished', 'Neutral', 'lower'),
    R('own_whiffs_punished_pct', 'whiffs_punished', 'whiffs', 'Own whiffs punished (%)', 'Neutral', 'lower'),
    # ---- position
    R('cornering_pct', 'cornering_frames', 'active_frames', 'Time cornering the opponent (%)', 'Position', 'higher'),
    R('cornered_pct', 'cornered_frames', 'active_frames', 'Time cornered (%)', 'Position', 'lower'),
    C('cornered_entries', 'Times cornered', 'Position', 'lower', 'Stints cornered (within 1.5 of the wall, opponent on the inner side; corner_time.py).', since='2026-12-13'),
    # ---- the economy counters (T-181, shog 2026-12-22, grill Q5; shotokan/economy.py, ingest step 'economy'). Were 'value'
    # metrics the MR bands page computed from other tables by itself (Rule 3); now stored counters, pooled like every metric.
    R('press_share', 'decision_presses', 'set_decision_presses', "Share of the set's decision presses (%)", 'Button economy', None,
      since='2026-12-22', aliases=('press_share_pct',),
      meaning="The player's decision presses out of both players' in the same sets (set_decision_presses), pooled."),
    C('drive_spent_pr', 'Drive bars spent', 'Drive', None, num='econ_drive_spent', since='2026-12-22', aliases=('drive_bars_spent',),
      meaning='Drive bars spent on everything (resources.drive_total: Drive Rush, Parry, Impact, Reversal, OD, the rest), per round.'),
    C('od_pr', 'Drive bars spent on OD specials', 'Drive', None, num='econ_od_bars', since='2026-12-22', aliases=('od_bars',),
      meaning='Drive bars spent on OD specials (resources.od_specials), per round.'),
    C('drive_lost_block_pr', 'Drive bars lost blocking', 'Drive', 'lower', num='econ_drive_lost_block', since='2026-12-22', aliases=('drive_lost_blocking',),
      meaning='Drive bars lost to blocked attacks (resources.loss_block), per round.'),
    C('drive_gain_block_pr', "Drive bars gained on the opponent's block", 'Drive', None, num='econ_drive_gain_block', since='2026-12-22',
      meaning="Drive bars gained when the opponent blocked the player's attacks (resources.gain_block), per round."),
    C('super_pr', 'Super bars spent', 'Drive', None, num='econ_super_spent', since='2026-12-22', aliases=('super_bars_spent',),
      meaning='Super Art bars spent (resources.super_bars), per round.'),
    R('lost_round_full_super', 'econ_lost_full_super', 'econ_rounds_lost', 'Lost rounds ended with 3 super bars (%)', 'Drive', 'lower', since='2026-12-22',
      meaning="Of the rounds the player lost, the share they ended holding 3 super bars (resources.super_end 2.95 or more). The round's "
              "loser comes from the game's round results (games.round_winners, matched to the game's two players by current or "
              "past name, reversal.round_losers); before T-181 the MR bands page took the player who took the round's last hit."),
    B('set_decision_presses', "Both players' decision presses in the set", "The player's and the opponent's decision presses in the same set: the base of Share of the set's decision presses (T-181)."),
    B('econ_rounds_lost', 'Rounds lost', "Rounds the player lost, from the game's round results (reversal.round_losers): the base of Lost rounds ended with 3 super bars (T-181)."),
    B('econ_dealt_all', 'Damage dealt by hits', "Damage of the player's hits (hits table, every situation): the base of the Damage dealt in <situation> shares (T-181)."),
] + [R(f'dealt_{s}', f'econ_dealt: {s}', 'econ_dealt_all', f'Damage dealt in {s} (%)', 'Offense', None, since='2026-12-22',
       meaning=f"Damage of the player's hits in the {s} situation (hits.situation) out of all their hits' damage (econ_dealt_all), pooled (T-181).")
     for s in ('neutral', 'pressure', 'oki', 'punish')] + [
    Metric(f'taken_share: {l}', f'Damage taken: {l} (%)', 'Damage taken', 'share', num=f'taken_share: {l}', better='lower',
           meaning=f'Share of damage taken through the "{l}" lens (hits.lens).{_LENS_NOTE.get(l, "")}') for l in LENSES] + [
    # T-107 (2026-12-18): the raw damage behind each share (stored since 2026-12-10 for weighting), per game as the findings
    # recount reports it ("Damage taken by lens: winner vs loser")
    Metric(f'taken_dmg: {l}', f'Damage taken per game: {l}', 'Damage taken', 'count', num=f'taken_dmg: {l}', per='game', better='lower',
           since='2026-12-18', meaning=f'Damage taken through the "{l}" lens (hits.lens; a hit with no lens counts as "Unclear / super"), per game.{_LENS_NOTE.get(l, "")}')
    for l in LENSES] + [
    Metric(f'taken_situation_share: {s}', f'Damage taken in {s} (%)', 'Damage taken', 'share', num=f'taken_situation_share: {s}',
           meaning=f'Share of damage taken in the {s} situation (hits.situation).') for s in SITUATIONS]

# ---- rekka chains (T-110, shog approved K1-K10 2026-12-17; shotokan/rekka.py, table rekka_chains, ingest step 'rekka'). The
# rekkas are defined per character in rekka.REKKAS, so the counters exist only in games with a rekka character: the
# attacker counters for the rekka player, the defender counters for the opponent. T-125 (shog approved K1-K3 2026-12-17):
# the defender's real choice is kept (a press the next stage hit used to be stored as 'hit by next stage' and left out of
# the press rate), every press counts, the split by whether the attacker continued or stopped, walks, and a 30-frame press
# win (90 before). Two kinds, never pooled (shog, 2026-12-17): 'rekka' (Jamie's Freeflow Strikes, the only true rekka:
# rk_* / rkd_*, metrics rekka_*) and 'rekka-like' (Yasmine's Daloy ng Tubig: works like a rekka but its counterplay changes
# the rules: rkl_* / rkld_*, metrics rekkalike_*). Same shape, one generator.
_RK = '2026-12-17'
_RK2 = '2026-12-17'   # T-125
_RK_KINDS = (
    # (metric prefix, attacker counters, defender counters, word, definition, since of the base metrics)
    ('rekka', 'rk', 'rkd', 'rekka',
     "Rekkas as defined in shotokan/rekka.py REKKAS, kind 'rekka' (Jamie's Freeflow Strikes: 236P, then ~6P~6P or ~6K~6K)", _RK),
    ('rekkalike', 'rkl', 'rkld', 'rekka-like',
     "Rekka-like specials as defined in shotokan/rekka.py REKKAS, kind 'rekka-like' (Yasmine's Daloy ng Tubig: 236P, then ~6P Alon, "
     "~6P Alon 2; it works like a rekka but its counterplay differs, so it is counted apart from rekkas, T-125)", _RK2),
)


def _rekka_metrics(mp, a, d, w, defn, since):
    W = w[0].upper() + w[1:]
    out = [C(f'{mp}_chains', f'{W} chains', 'Offense', None, num=f'{a}_n', since=since,
             meaning=f"{defn}: attempts started (a first stage pressed), per round. Only in games of such a character.")]
    out += [R(f'{mp}_stop_s{n}_pct', f'{a}_stop{n}', f'{a}_n', f'{W} chains stopped at stage {n} (%)', 'Offense', None, since=since,
              meaning=f"{defn}: of the player's chains, those whose last stage was stage {n}" +
                      (" (no follow-up pressed, whatever stage 1 did)." if n == 1 else " (the whole chain)." if n == 3 else "."))
            for n in (1, 2, 3)]
    for n in (1, 2, 3):
        p = f'{d}_s{n}_'; m = f'{mp}_def_s{n}_'
        out += [
            B(p + 'n', f"Opponent's {w} stage {n} blocked, with a gap",
              f"{defn}: the player blocked the opponent's stage {n} and was free before the next stage or move made contact "
              "(blocked stages with no gap are left out; 2026-12-17)."),
            B(p + 'stop', f"Opponent's {w} stage {n} blocked, with a gap, and the chain stopped there",
              f"Of {p}n, the times the opponent pressed no further stage (T-125)."),
            R(m + 'press_pct', p + 'press', p + 'n', f'Pressed after blocking {w} stage {n} (%)', 'Defense', None, since=since,
              meaning=f"Of {p}n, the times the player pressed (a button, special, super, throw or throw tech) in the gap, whether the "
                      "opponent stopped or continued (T-125, 2026-12-17: before, a press the next stage hit counted as hit by the "
                      "next stage, not as a press)."),
            R(m + 'press_stop_pct', p + 'press_stop', p + 'stop', f'Pressed when the {w} stopped at stage {n} (%)', 'Defense', 'higher', since=_RK2,
              meaning=f"Of {p}stop, the times the player pressed in the gap of a chain that stopped there (whether presses paid: "
                      f"{m}press_won_pct)."),
            R(m + 'press_won_pct', p + 'press_won', p + 'press', f'Press after blocking {w} stage {n} hit first (%)', 'Defense', 'higher', since=_RK2,
              meaning=f"Of {p}press, the times the press hit the opponent before the opponent hit the player, within 30 frames of "
                      "the player's first free frame (later hits are neutral, not the press)."),
            R(m + 'wait_pct', p + 'wait', p + 'n', f'Held after blocking {w} stage {n} (%)', 'Defense', None, since=since,
              meaning=f"Of {p}n, the times the player held: waited, walked forward or walked back for 30 frames with no button, jump, "
                      "parry, backdash or Drive Rush (blocking the next stage included). Jumps, parries, backdashes and Drive Rushes are the rest."),
            R(m + 'stop_wait_pct', p + 'stop_wait', p + 'stop', f'Held when the {w} stopped at stage {n} (%)', 'Defense', None, since=_RK2,
              meaning=f"Of {p}stop, the times the player held (waited or walked) instead of acting on the opponent's recovery."),
            R(m + 'walkf_pct', p + 'walkf', p + 'n', f'Walked forward after blocking {w} stage {n} (%)', 'Defense', None, since=_RK2,
              meaning=f"Of {p}n, the times the player held and walked forward in the 30 frames from their first free frame."),
            R(m + 'walkb_pct', p + 'walkb', p + 'n', f'Walked back after blocking {w} stage {n} (%)', 'Defense', None, since=_RK2,
              meaning=f"Of {p}n, the times the player held and walked back (holding back to block the next stage included), no forward walk."),
        ]
        if n < 3:
            out += [
                B(p + 'cont', f"Opponent's {w} stage {n} blocked, with a gap, and the chain continued",
                  f"Of {p}n, the times the opponent pressed a later stage (T-125)."),
                R(m + 'press_cont_pct', p + 'press_cont', p + 'cont', f'Pressed into {w} stage {n + 1} (%)', 'Defense', 'lower', since=_RK2,
                  meaning=f"Of {p}cont, the times the player pressed in the gap while the opponent continued: the press the next stage can beat."),
                R(m + 'hit_pct', p + 'hit', p + 'n', f'Hit by {w} stage {n + 1} after blocking stage {n} (%)', 'Defense', 'lower', since=since,
                  meaning=f"Of {p}n, the times the opponent's next stage hit the player, whatever they chose in the gap (most often a press it beat)."),
            ]
    return out


ALL += [m for k in _RK_KINDS for m in _rekka_metrics(*k)]

# ---- Drive Impact context and outcome (T-162, grilled and approved 2026-12-21, Q1-Q6; shotokan/driveimpact.py, table
# drive_impact_events, ingest step 'driveimpact'). Counters dix_* (per Drive Impact), dinf_* (near-free chances), dic_* (chances
# per class of the opponent's action, scored like poker: rate and net per chance against how often the opponent showed it).
_DI = '2026-12-21'
_DI_LANDED = 'hit, crumple, wall stun or broke their armor (shotokan/driveimpact.py LANDED)'
_DI_NET = ("permanent life lost, the opponent's minus the player's, from the Drive Impact's start to the end of the next exchange "
           "(the next neutral reset after a new exchange, or 3 s after both players are free again; a combo still running is followed to its end)")
_DI_CTX = (
    ('combo', 'in a combo', 'the opponent in hitstun, held, stunned or juggled when it started', None),
    ('answer', 'answering a Drive Impact', "the opponent already in their own Drive Impact", None),
    ('wakeup', 'on wake-up', 'the opponent falling into a knockdown, knocked down or getting up', None),
    ('committed', 'vs a committed move', 'the opponent in the startup, active or recovery frames of a move, in the air, in a Drive Rush, a dash or a Drive Parry', None),
    ('cold', 'as a cold read', "none of the above: the opponent standing, crouching, walking or blocking (neutral, or the player's own pressure)", None),
    ('cold_neutral', 'as a cold read in neutral', "a cold read with the opponent not blocking: the cold neutral Drive Impacts, the 'stop raw Drive Impact' target", 'lower'),
)
_DI_CLS = (
    ('drive_impact', 'Opponent Drive Impacts answered with a Drive Impact', 'opponent Drive Impact', 'a Drive Impact of theirs'),
    ('drive_rush', 'Opponent Drive Rushes met with a Drive Impact', 'opponent Drive Rush', 'a Drive Rush'),
    ('jump', 'Opponent jumps met with a Drive Impact', 'opponent jump', 'a jump (any airborne run)'),
    ('move', 'Opponent attacks met with a Drive Impact', 'opponent attack', 'an attack on the ground (a normal, special, super or throw; a string counts once)'),
    ('wakeup', 'Opponent knockdowns met with a wake-up Drive Impact', 'opponent knockdown', 'a knockdown (the fall, the time down and the wake-up)'),
)
ALL += [B('dix_n', 'Drive Impacts (per-Drive Impact table)', 'Drive Impacts in drive_impact_events (T-162): the base of the per-Drive Impact rates.')]
for _k, _lab, _what, _better in _DI_CTX:
    ALL += [
        C(f'di_{_k}', f'Drive Impacts {_lab}', 'Drive', _better, num=f'dix_{_k}_n', since=_DI,
          meaning=f'Drive Impacts started {_lab}: {_what}. Per round.'),
        R(f'di_{_k}_hit_pct', f'dix_{_k}_hit', f'dix_{_k}_n', f'Drive Impacts {_lab} that hit (%)', 'Drive', 'higher', since=_DI,
          meaning=f'Of the Drive Impacts started {_lab}, the share that landed: {_DI_LANDED}.'),
        Metric(f'di_{_k}_net', f'Net damage per Drive Impact {_lab}', 'Drive', 'ratio', num=f'dix_{_k}_net', den=f'dix_{_k}_n', better='higher', since=_DI,
               meaning=f'Per Drive Impact started {_lab}: {_DI_NET}.'),
    ]
ALL += [
    R('di_reaction_pct', 'dix_reaction_n', 'dix_committed_n', 'Drive Impacts vs a committed move that were likely reactions (%)', 'Drive', None, since=_DI,
      meaning='Of the Drive Impacts thrown at a committed move, the share started 15 or more frames into it: likely reactions '
              '(the timing allows one; never certain). The rest are reads.'),
    R('di_reaction_hit_pct', 'dix_reaction_hit', 'dix_reaction_n', 'Likely-reaction Drive Impacts that hit (%)', 'Drive', 'higher', since=_DI,
      meaning=f'Drive Impacts started 15 or more frames into a committed move (likely reactions) that landed: {_DI_LANDED}.'),
    Metric('di_reaction_net', 'Net damage per likely-reaction Drive Impact', 'Drive', 'ratio', num='dix_reaction_net', den='dix_reaction_n', better='higher', since=_DI,
           meaning=f'Per Drive Impact started 15 or more frames into a committed move (a likely reaction): {_DI_NET}.'),
    R('di_read_hit_pct', 'dix_read_hit', 'dix_read_n', 'Read Drive Impacts that hit (%)', 'Drive', 'higher', since=_DI,
      meaning=f'Drive Impacts that were reads (not in a combo, not answering a Drive Impact, not a likely reaction) that landed: {_DI_LANDED}.'),
    Metric('di_read_net', 'Net damage per read Drive Impact', 'Drive', 'ratio', num='dix_read_net', den='dix_read_n', better='higher', since=_DI,
           meaning=f'Per read Drive Impact (not in a combo, not answering a Drive Impact, not a likely reaction): {_DI_NET}.'),
    R('di_on_burnout_pct', 'dix_opp_burnout', 'dix_n', 'Drive Impacts on a burnt-out opponent (%)', 'Drive', None, since=_DI,
      meaning='The share of Drive Impacts started while the opponent was burnt out: the situation mix behind the Drive Impact rates.'),
    R('di_near_free_taken_pct', 'dinf_taken', 'dinf_chances', 'Near-free Drive Impact chances taken (%)', 'Drive', 'higher', since=_DI,
      meaning='A near-free chance: the opponent burnt out, or cornered with 1 bar of Drive or less, while the player holds a bar and '
              'is not burnt out; counted once per burnout and once per cornered spell, left out when that window is shorter than a '
              'Drive Impact\'s startup (26 frames) or the player spent all of it in hit- or blockstun. Taken: the player started a '
              'Drive Impact in it. Judged on taken only, not on the result.'),
    R('di_near_free_burnout_taken_pct', 'dinf_bo_taken', 'dinf_bo_chances', 'Near-free chances on a burnt-out opponent taken (%)', 'Drive', 'higher', since=_DI,
      meaning='Near-free chances (see Near-free Drive Impact chances taken) from an opponent burnout, taken with a Drive Impact.'),
    R('di_near_free_cornered_taken_pct', 'dinf_cn_taken', 'dinf_cn_chances', 'Near-free chances on a cornered opponent at 1 bar or less taken (%)', 'Drive', 'higher', since=_DI,
      meaning='Near-free chances (see Near-free Drive Impact chances taken) from the opponent cornered with 1 bar of Drive or less, not burnt out, taken with a Drive Impact.'),
    B('dinf_chances', 'Near-free Drive Impact chances', 'Opponent burnouts and cornered spells at 1 bar or less while the player held a bar (see Near-free Drive Impact chances taken).'),
    B('dinf_bo_chances', 'Near-free chances: opponent burnt out', 'Near-free chances from an opponent burnout.'),
    B('dinf_cn_chances', 'Near-free chances: opponent cornered at 1 bar or less', 'Near-free chances from the opponent cornered with 1 bar of Drive or less.'),
]
for _c, _lab, _word, _what in _DI_CLS:
    ALL += [
        R(f'di_vs_{_c}_pct', f'dic_{_c}_taken', f'dic_{_c}_chances', f'{_lab} (%)', 'Drive', None, since=_DI,
          meaning=f'Scored like poker: a chance is each time the opponent showed {_what} while the player could have started a '
                  f'Drive Impact (live, 1+ bar, not burnt out, free on the ground, on at least one frame of it); the rate is the '
                  f'share of those chances the player took. No range cut: a chance is the opponent showing the action, not a sure punish.'),
        Metric(f'di_vs_{_c}_net', f'Drive Impact net damage per {_word} shown', 'Drive', 'ratio', num=f'dic_{_c}_net', den=f'dic_{_c}_chances',
               better='higher', since=_DI,
               meaning=f'The net damage of the Drive Impacts taken against {_what}, per chance (taken or not): {_DI_NET}.'),
        B(f'dic_{_c}_chances', f'Chances: {_word} shown', f'Times the opponent showed {_what} while the player could have started a Drive Impact.'),
    ]

# ---- hit confirms (T-313, shog 2026-12-31; shotokan/confirm.py, tables confirm_chances / confirm_windows, ingest step 'confirm').
# Three separate numbers, never one combined, from 25 hits and 25 blocks: light strings and links as the share that commits on hit minus the
# share on block; cancels, and the Drive Rush cancels beside them, as the two shares side by side without a gap.
# On the site since its Hit confirms sections; the two extras at the end (pressed late, blocked at 3 bars or less) are not shown there and stay internal.
_HC = '2026-12-31'
HC_MIN = 25
HC_GAPS = ('light', 'link')
_HC_OUT = (' Left out: anything that starts with a punish counter or a punish (the player already knew), airborne opponents and buttons that hit more '
           'than once. Only captures that mark every punish counter (from 4 December 2026). Classic and Modern, assist combos included.')
_HC_COMMIT = 'a super, or a special or target combo ender that is -6 or worse on block'
_HC_KINDS = (
    ('cancel', 'cancels', 'Offense', 'higher', 'cancelled into something that commits', f'first contacts with a button that has a hit confirm window of 15 frames or more (never a 2MK), cancelled into {_HC_COMMIT}'),
    ('light', 'light strings', 'Offense', 'higher', 'ended in something that commits', f'strings that open with 2 or more lights, all hit or all blocked, with their last contact cancelled into {_HC_COMMIT}'),
    ('link', 'links', 'Offense', 'higher', 'linked, pressed again', 'first contacts with a button that links into a normal with a hit confirm window of 15 frames or more: linked on hit, a normal pressed '
     'at the same time on block. Every link out of such a button counts, the ones under 15 frames too. A button that is plus on block is left out: pressing after it is pressure, not a failed confirm'),
    ('drc', 'Drive Rush cancels', 'Drive', None, 'cancelled into Drive Rush', 'first contacts, with a Drive bar in hand, with a button that has a hit confirm window of 15 frames or more (never a 2MK), cancelled into Drive Rush'),
    ('drc2mk', '2MK Drive Rush cancels', 'Drive', None, 'cancelled into Drive Rush', "first contacts, with a Drive bar in hand, with a cancelable 2MK, cancelled into Drive Rush. A 2MK can't be confirmed, so this is a "
     'buffer: compare the two shares with that in mind'),
)
_HC_15 = 'that has a hit confirm window of 15 frames or more (never a 2MK)'
_HC_CHANCES = {   # what each hc_*_n base counts, the follow-up left out
    'cancel': f'first contacts with a button {_HC_15}',
    'light': 'strings that open with 2 or more lights, all hit or all blocked',
    'link': 'first contacts with a button that links into a normal with a hit confirm window of 15 frames or more and is not plus on block',
    'drc': f'first contacts, with a Drive bar in hand, with a button {_HC_15}',
    'drc2mk': 'first contacts, with a Drive bar in hand, with a cancelable 2MK'}
for _k, _lab, _g, _b, _did, _what in _HC_KINDS:
    if _k in HC_GAPS:
        ALL.append(Metric(f'confirm_{_k}_gap', f'Hit confirm: {_lab} (hit minus block, points)', _g, 'gap', num=f'hc_{_k}_hit_c', den=f'hc_{_k}_hit_n', num2=f'hc_{_k}_blk_c', den2=f'hc_{_k}_blk_n',
               better=_b, since=_HC, min_n=HC_MIN, meaning=f'The share on hit minus the share on block: {_what}. High on both sides is autopilot, low on both a missed chance.' + _HC_OUT))
    ALL += [
        R(f'confirm_{_k}_hit_pct', f'hc_{_k}_hit_c', f'hc_{_k}_hit_n', f'Hit confirm: {_lab} on hit (%)', _g, _b, since=_HC, min_n=HC_MIN, den2=f'hc_{_k}_blk_n', meaning=f'On hit, the share {_did.split(",")[0]}: {_what}.' + _HC_OUT),
        R(f'confirm_{_k}_block_pct', f'hc_{_k}_blk_c', f'hc_{_k}_blk_n', f'Hit confirm: {_lab} on block (%)', _g, 'lower' if _b else None, since=_HC, min_n=HC_MIN, den2=f'hc_{_k}_hit_n',
          meaning=f'On block, the share {_did.split(", ")[-1]}: {_what}.' + _HC_OUT),
        B(f'hc_{_k}_hit_n', f'Hit confirm chances: {_lab}, on hit', f'Every chance on hit, whether the follow-up came out or not: {_HC_CHANCES[_k]}.' + _HC_OUT),
        B(f'hc_{_k}_blk_n', f'Hit confirm chances: {_lab}, on block', f'Every chance on block, whether the follow-up came out or not: {_HC_CHANCES[_k]}.' + _HC_OUT),
    ]
ALL += [
    R('confirm_cancel_late_pct', 'hc_cancel_hit_late', 'hc_cancel_hit_c', 'Hit confirm: committing cancels pressed 12+ frames after contact (%)', 'Offense', None, since=_HC, min_n=HC_MIN,
      meaning='Of the committing cancels on hit, the share whose last button came 12 or more frames after contact: late enough to be a reaction. Earlier ones are buffered or guessed. '
              'It reads the last press, so mashing reads late.' + _HC_OUT),
    R('confirm_drc_low_drive_pct', 'hc_drc_blk_low', 'hc_drc_blk_c', 'Blocked Drive Rush cancels at 3 bars or less (%)', 'Drive', 'lower', since=_HC, min_n=HC_MIN,
      meaning='Of the Drive Rush cancels from a blocked button with a hit confirm window of 15 frames or more, the share made with 3 bars or less, where they cost the most.' + _HC_OUT),
]

BY_KEY = {m.key: m for m in ALL}
for m in ALL:
    for a in m.aliases:
        BY_KEY.setdefault(a, m)
assert len({m.key for m in ALL}) == len(ALL), 'duplicate metric key'

# T-158 (shog, 2026-12-20): readers see one figure, block punishes (close range: close_punish_pct and its windows). The ranged
# (mid) block punish metrics stay internal: kept in the registry, metric_defs, set_stats and the band / findings work, left out
# of the group-wide tables readers see (reports' metric tables by group; the web API's pooled outputs keep the same list), and
# named in the generated Quick reads only as a leak (quick_review_reads.mid_punish_leak).
# T-159 / T-160 (2026-12-20): the attacker's unsafe moves at range and the lights thrown stay internal the same way; T-157
# (2026-12-21) the corner carry flags too, until they hold for a few sessions.
INTERNAL = frozenset({'mid_punish_pct', 'mid_punish_mv_pct', 'punish_windows_mid', 'punish_windows_mid_mv',
                      'unsafe_blocked', 'unsafe_at_range', 'unsafe_at_range_pct', 'unsafe_at_range_punished_pct', 'lights_thrown',
                      'carry_flags', 'carry_rounds'}   # T-157 (2026-12-21): the corner carry check
                     | {m.key for m in ALL if any(x.startswith('act_') for x in m.stored())}   # T-250 (2026-12-26): active on wake-up / under pressure
                     | {'confirm_cancel_late_pct', 'confirm_drc_low_drive_pct'})   # T-313 (2026-12-31): the site shows hit shares, block shares and gaps, not these two
assert INTERNAL <= set(BY_KEY), 'INTERNAL names a metric the registry lacks'


def get(key):
    return BY_KEY[key]


def compute(m, totals):
    """The metric's value from pooled stored counters (a dict of sums over sets). None when the denominator is 0."""
    m = get(m) if isinstance(m, str) else m
    g = lambda k: totals.get(k) or 0
    if m.kind == 'count':
        d = g(m.den) if m.den else {'round': g('rounds'), 'game': g('games'), 'set': totals.get('_sets', 1)}[m.per or 'round']
        return g(m.num) / d if d else None
    if m.min_n and any(g(d) < m.min_n for d in (m.den, m.den2) if d):
        return None
    if m.kind == 'gap':
        return 100 * (g(m.num) / g(m.den) - g(m.num2) / g(m.den2)) if g(m.den) and g(m.den2) else None
    if m.kind in ('rate', 'ratio'):
        d = g(m.den)
        return (100 if m.kind == 'rate' else 1) * g(m.num) / d if d else None
    if m.kind == 'share':
        n = totals.get('_sets') or 1
        return 100 * g(m.num) / n
    if m.kind == 'base':
        return g(m.num)
    return None


def pooled(rows):
    """Sum stored counters over [(metric, value)] or [{metric: value}] per set; adds '_sets'."""
    out = {'_sets': 0}
    for r in rows:
        out['_sets'] += 1
        for k, v in (r.items() if isinstance(r, dict) else r):
            out[k] = out.get(k, 0) + (v or 0)
    return out
