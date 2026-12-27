r"""The reversal lens, split by what beat the offense (T-146, shog approved 2026-12-19).

A hit from a move its attacker started out of wake-up (or a special / super started straight out of blockstun: the
analyzer's hit kind 'reversal', situation 'defense') was one damage lens, "Own offense beaten by a reversal", whatever the
move was: in one player's sets 54 of 81 such hits were lights. It is two lenses now, sorted the way sf6-coach-shog
("Judging wake-up options") sorts a wake-up option:

  INVINCIBLE  'Own offense beaten by an invincible reversal'
              Drive Reversal, or a special / super that frame data marks fully or strike invincible from frame 1 (supers
              by level, SA1 / SA2 / SA3 / CA, from a label such as 'SA1 Shinku Hadoken' or 'SA2'), or one with armor or a
              counter from frame 1 (shotokan/invuln.reversal_class 'invincible' or 'armor'; armor and counters beat a meaty
              the same way, and wakeup.py keeps them apart only as an option, 'armrev'). A decision, judged as a gamble.
  BUTTON      'Own offense beaten by a wake-up button'
              everything else: normals (and throws), specials and supers frame data says are not invincible from frame 1,
              and moves frame data doesn't have (invincibility unknown counts as not shown: invuln never guesses from move
              names). Often a read (a wake-up normal beats delayed or offbeat offense and catches shimmies).

The hit kind 'reversal', the situation 'defense' and the turns' *_reversal_beaten counters (shared_core_turns, every press
hit by a hit kind 'reversal') are unchanged.

  move_class(char, label)   -> 'drive reversal' | 'invincible' | 'armor' | 'none' | 'unknown'
  lens_for(char, label)     -> INVINCIBLE or BUTTON (shared_core_analyze, for a hit kind 'reversal')
  punish_lens(char, label, woke) -> INVINCIBLE or 'Whiff punished', for a punish counter by a move out of wake-up / blockstun (T-255)
  throw_lens(lens, victim_move) -> 'Whiffed throw punished' / 'Throw tech punished' for a 'Whiff punished' throw / throw tech
  split(lens, char, label)  -> the lens, the old one (OLD) sorted into the two
  split_rows(hits, infos)   -> split() over analyzer hit rows in place: shared_core_db.ingest_set runs it, so analyzer
                               output written before T-146 (a review folder ingested again) comes in with the new lenses
                               (throw_lens too)
  relabel(con)              -> {lens: hits}: every stored hits row with the OLD lens gets its new lens, and the victims'
                               damage-taken rows for the old lens (set_stats / game_stats 'taken_share: <OLD>' and
                               'taken_dmg: <OLD>') become rows for the new lenses, recounted from the stored hits as the
                               ingest counts them. Migration 0028 runs it; safe to run again (no OLD rows left: no change).
"""
import collections as C
import re

OLD = 'Own offense beaten by a reversal'
INVINCIBLE = 'Own offense beaten by an invincible reversal'
BUTTON = 'Own offense beaten by a wake-up button'
LENSES = (INVINCIBLE, BUTTON)

# whiff punishes exclude throws (shog, 2026-12-12): the lens of a punished throw / throw tech, by the move that got hit
WHIFF = 'Whiff punished'
THROW_WHIFF = {'Throw attempt': 'Whiffed throw punished', 'Throw tech attempt': 'Throw tech punished'}

_LEVEL = re.compile(r'^(SA[123]|CA)\b')


def move_class(char, label):
    """The wake-up class of the attacker's move (its analyzer label, e.g. 'Shoryuken (OD)', 'SA1 Shinku Hadoken', '2LP')."""
    from . import invuln
    lab = (label or '').strip()
    if not lab: return 'unknown'
    if lab.startswith('Drive Reversal'): return 'drive reversal'
    m = _LEVEL.match(lab)
    cls = invuln.reversal_class(char, None, m.group(1)) if m else invuln.reversal_class(char, lab)
    return cls or 'unknown'


def lens_for(char, label):
    return INVINCIBLE if move_class(char, label) in ('drive reversal', 'invincible', 'armor') else BUTTON


def punish_lens(char, label, woke):
    """The lens of a hit that punish-countered a move that wasn't blocked, by an attacker just out of wake-up or blockstun
    (the analyzer's wake_punish). An invincible reversal out of wake-up (woke) through a meaty is a punish counter too, because
    the meaty is already active or recovering, but it is own offense beaten, not a whiff (T-255, shog 2026-12-26). Anything
    else is a whiff punish: a button out of wake-up on a whiffed move, a super or OD move out of blockstun."""
    return INVINCIBLE if woke and lens_for(char, label) == INVINCIBLE else WHIFF


def throw_lens(lens, victim_move):
    """'Whiff punished' on a normal throw or a throw tech -> its own lens; any other lens or move as it is. Command grabs stay
    whiff punishes, as in whiff_windows.throw_kind (T-254 follow-up, 2026-12-26)."""
    return THROW_WHIFF.get(victim_move, lens) if lens == WHIFF else lens


def split(lens, char, label):
    return lens_for(char, label) if lens == OLD else lens


def split_rows(hits, infos):
    """Analyzer hit rows (dicts: game_id, attacker = the attacker's name, starter, lens) -> the OLD lens sorted in place, the
    attacker's character from infos {game_id: capture info (p1_name, p1_char, p2_name, p2_char)}. Returns how many changed."""
    n = 0
    for h in hits:
        h['lens'] = throw_lens(h.get('lens'), h.get('victim_move'))   # output from before the throw lenses
        if h.get('lens') != OLD: continue
        i = infos.get(h.get('game_id')) or {}
        ch = i.get('p1_char') if i.get('p1_name') == h.get('attacker') else i.get('p2_char')
        h['lens'] = lens_for(ch, h.get('starter')); n += 1
    return n


def _shares(con, table, col, scope, player, cols):
    """Replace one scope's 'taken_share: <OLD>' / 'taken_dmg: <OLD>' rows with the new lenses' rows, from the stored hits:
    share = the lens's damage / all damage the player took in the scope, rounded to 4 places (shared_core_db.set_stats);
    a lens no hit in the scope carries gets no row, as at ingest."""
    if table == 'set_stats':
        hs = con.execute('SELECT damage, lens FROM hits WHERE set_key = ? AND victim_id = ?', (scope, player)).fetchall()
    else:   # the set key too, so the lookup uses ix_hits_set
        hs = con.execute('SELECT damage, lens FROM hits WHERE set_key = ? AND replay_id = ? AND victim_id = ?', (cols[0], scope, player)).fetchall()
    taken = sum(d or 0 for d, _ in hs)
    con.execute(f'DELETE FROM {table} WHERE {col} = ? AND player_id = ? AND metric IN (?, ?, ?, ?, ?, ?)',
                (scope, player, 'taken_share: ' + OLD, 'taken_dmg: ' + OLD,
                 *[p + L for L in LENSES for p in ('taken_share: ', 'taken_dmg: ')]))
    out = []
    for L in LENSES:
        mine = [d or 0 for d, l in hs if l == L]
        if not mine: continue
        d = sum(mine)
        out += [('taken_share: ' + L, round(d / taken, 4) if taken else 0), ('taken_dmg: ' + L, d)]
    if table == 'set_stats':
        con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?, ?, ?, ?)',
                        [(scope, player, k, v) for k, v in out])
    else:
        sk, ch = cols
        con.executemany('INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?, ?, ?, ?, ?, ?)',
                        [(sk, scope, player, ch, k, v) for k, v in out])
    return len(out)


def relabel(con, quiet=True):
    """The stored hits and damage-taken rows from the OLD lens to the two new ones (no commit: the caller's transaction)."""
    n = C.Counter()
    rows = con.execute('SELECT hit_id, attacker_char, starter FROM hits WHERE lens = ?', (OLD,)).fetchall()
    cache = {}
    upd = []
    for hid, ch, st in rows:
        if (ch, st) not in cache: cache[(ch, st)] = lens_for(ch, st)
        upd.append((cache[(ch, st)], hid)); n[cache[(ch, st)]] += 1
    con.executemany('UPDATE hits SET lens = ? WHERE hit_id = ?', upd)
    olds = ('taken_share: ' + OLD, 'taken_dmg: ' + OLD)
    for sk, p in con.execute('SELECT DISTINCT set_key, player_id FROM set_stats WHERE metric IN (?, ?)', olds).fetchall():
        _shares(con, 'set_stats', 'set_key', sk, p, None); n['set_stats scopes'] += 1
    for rid, p, sk, ch in con.execute('SELECT DISTINCT replay_id, player_id, set_key, character FROM game_stats WHERE metric IN (?, ?)',
                                      olds).fetchall():
        _shares(con, 'game_stats', 'replay_id', rid, p, (sk, ch)); n['game_stats scopes'] += 1
    if not quiet and (upd or n['set_stats scopes'] or n['game_stats scopes']):
        print(f"  T-146 reversal lens: {n[INVINCIBLE]} hits -> '{INVINCIBLE}', {n[BUTTON]} -> '{BUTTON}'; "
              f"damage-taken rows rewritten for {n['set_stats scopes']} set / player and {n['game_stats scopes']} game / player scopes")
    return dict(n)
