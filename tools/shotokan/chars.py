"""Characters per game and per set (2026-12-19, T-152).

A player can switch character between the games of a set (the first one in sf6.db: Chun-Li in game 1, Elena in games 2-7).
`games.p1_char` / `p2_char` and `game_stats.character` are right per game; `sets.focus_char` / `opp_char` hold one character
per player for the whole set. Decisions (shog, 2026-12-19, T-152 Q1-Q4):

- Q1: the set's character is the one the player played most games on, ties to the one played first (`main_char`).
- Q2: pooling by character uses each game's character wherever the data has a game (`games`, `game_stats`, rows with a
  `replay_id`: `game_char_sql`); set-level stats (set_stats, spectra, reads) stay under the set's character.
- Q3: matchup records count games under the matchup each game was played in (`game_records`).
- Q4: the ingest prints a warning when a player switches mid-set (`switch_note`).

Pure helpers plus read-only queries; nothing here writes sf6.db (migration 0027 recomputes the stored set characters)."""
import collections as C


def main_char(chars):
    """The most-played character in a played-order list, ties to the one played first; None for an empty list."""
    chars = [c for c in chars if c]
    if not chars:
        return None
    n = C.Counter(chars)
    top = max(n.values())
    return next(c for c in chars if n[c] == top)


def ordered(chars):
    """[main character, then the others in the order first played] (distinct)."""
    m = main_char(chars)
    return ([m] if m else []) + [c for c in dict.fromkeys(x for x in chars if x) if c != m]


def switch_note(chars):
    """'G1 Chun-Li, G2-7 Elena' for a played-order list with more than one character, else None."""
    if len({c for c in chars if c}) < 2:
        return None
    runs = []
    for i, c in enumerate(chars, 1):
        if runs and runs[-1][2] == c:
            runs[-1][1] = i
        else:
            runs.append([i, i, c])
    return ', '.join(f"G{a}{'' if a == b else f'-{b}'} {c or '?'}" for a, b, c in runs)


def label(chars):
    """The header label: 'Elena' for one character, 'Elena (G1 Chun-Li)' when the player switched (Q1)."""
    m = main_char(chars)
    if m is None:
        return None
    other = [(i, c) for i, c in enumerate(chars, 1) if c and c != m]
    if not other:
        return m
    by = C.OrderedDict()
    for i, c in other:
        by.setdefault(c, []).append(i)
    return f"{m} ({'; '.join(f'G{_games(ns)} {c}' for c, ns in by.items())})"


def _games(ns):
    """[1, 2, 3, 5] -> '1-3, 5'."""
    out, a = [], ns[0]
    for x, y in zip(ns, ns[1:] + [None]):
        if y != x + 1:
            out.append(str(a) if a == x else f'{a}-{x}')
            a = y
    return ', G'.join(out)


def per_set(con, keys=None):
    """{(set_key, player_id): [character per game, in game order]} from `games`."""
    sql = 'SELECT set_key, p1_player_id, p2_player_id, p1_char, p2_char FROM games'
    args = []
    if keys is not None:
        keys = list(keys)
        if not keys:
            return {}
        sql += f" WHERE set_key IN ({','.join('?' * len(keys))})"
        args = keys
    out = C.defaultdict(list)
    for k, a, b, ca, cb in con.execute(sql + ' ORDER BY set_key, game_no, replay_id', args):
        if a is not None: out[(k, a)].append(ca)
        if b is not None: out[(k, b)].append(cb)
    return dict(out)


def mixed(played):
    """{set_key} where a player switched character, from per_set()'s result."""
    return {k for (k, p), cs in played.items() if len({c for c in cs if c}) > 1}


def switches(con):
    """[(set_key, player_id, [characters per game])] for every set where a player switched character mid-set."""
    return sorted((k, p, cs) for (k, p), cs in per_set(con).items() if len({c for c in cs if c}) > 1)


def game_records(con, keys=None):
    """{(set_key, player_id): {(char, opp_char): [games won, games lost]}} over decided games (Q3: a mixed set counts each
    game under the matchup it was played in)."""
    sql = 'SELECT set_key, p1_player_id, p2_player_id, p1_char, p2_char, winner_player_id FROM games WHERE winner_player_id IS NOT NULL'
    args = []
    if keys is not None:
        keys = list(keys)
        if not keys:
            return {}
        sql += f" AND set_key IN ({','.join('?' * len(keys))})"
        args = keys
    out = C.defaultdict(lambda: C.defaultdict(lambda: [0, 0]))
    for k, a, b, ca, cb, w in con.execute(sql, args):
        for me, c, oc in ((a, ca, cb), (b, cb, ca)):
            if me is None:
                continue
            out[(k, me)][(c, oc)][0 if w == me else 1] += 1
    return {key: dict(v) for key, v in out.items()}


def game_char_sql(pid, g='g', s='s'):
    """SQL for the character `pid` (a column expression) played in the joined game row `g` (LEFT JOIN games g ON
    g.replay_id = <table>.replay_id), falling back to the set's character from `s` (JOIN sets s) when there is no game row."""
    return (f"COALESCE(CASE WHEN {pid} = {g}.p1_player_id THEN {g}.p1_char WHEN {pid} = {g}.p2_player_id THEN {g}.p2_char END, "
            f"CASE WHEN {pid} = {s}.focus_player_id THEN {s}.focus_char ELSE {s}.opp_char END)")
