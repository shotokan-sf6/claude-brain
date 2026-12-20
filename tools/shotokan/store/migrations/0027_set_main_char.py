r"""0027 (2026-12-19, T-152): sets.focus_char / opp_char become each player's most-played character in the set.

The ingest used to store game 1's character for the whole set, so a player who switched after game 1 (Chun-Li in game 1,
Elena in games 2-7) showed as Chun-Li on the set page and was pooled under Chun-Li. Since T-152 the ingest stores the
character the player played most games on, ties to the one played first (`shotokan.chars.main_char`, shog's Q1), and warns
on a switch. This recomputes the stored value from `games` for every set whose games disagree with it; a set with no games
rows, or whose stored character matches no game (a hand META override), is left alone. Prints each set it changes and
every set with a mid-set switch. Recomputable: `games` keeps each game's character.
"""
import collections as C


def _main(chars):
    """As shotokan.chars.main_char (a migration doesn't import the package's newer modules)."""
    chars = [c for c in chars if c]
    if not chars:
        return None
    n = C.Counter(chars)
    top = max(n.values())
    return next(c for c in chars if n[c] == top)


def up(con):
    played = C.defaultdict(list)
    for k, a, b, ca, cb in con.execute('SELECT set_key, p1_player_id, p2_player_id, p1_char, p2_char FROM games ORDER BY set_key, game_no, replay_id'):
        played[(k, a)].append(ca); played[(k, b)].append(cb)
    changed = switched = 0
    for k, fp, op, fc, oc in con.execute('SELECT set_key, focus_player_id, opp_player_id, focus_char, opp_char FROM sets').fetchall():
        new = {}
        for col, pid, cur in (('focus_char', fp, fc), ('opp_char', op, oc)):
            cs = played.get((k, pid)) or []
            if len({c for c in cs if c}) > 1:
                switched += 1
                print(f'  0027: {k} player {pid} switched mid-set: {", ".join(c or "?" for c in cs)}')
            m = _main(cs)
            if m and cur != m and (cur is None or cur in cs):   # a stored character no game has is a hand override: keep it
                new[col] = m
        if new:
            con.execute(f"UPDATE sets SET {', '.join(f'{c} = ?' for c in new)} WHERE set_key = ?", (*new.values(), k))
            changed += 1
            print(f'  0027: {k}: ' + ', '.join(f'{c} -> {v}' for c, v in new.items()))
    print(f'  0027: {changed} sets changed; {switched} player-sets with a mid-set character switch')
