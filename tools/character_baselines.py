"""Per-character baselines for sf6-character-notes: how often each character jumps, Drive Rushes, parries and throws.

  python character_baselines.py DB [--include-player] [--min-rounds 9]

Rates are per round over every game-side of that character in sf6.db, leaving out the configured player (settings
'me', else shotokan.json) so a character the player mains isn't described by the player's own habits. Prints the
markdown table used in the skill, then the column notes (NOTES). Throw presses include throw techs and whiffed throws.

Drive Rush has two columns (T-141, 2026-12-20): 'Raw Drive Rush' is game_stats raw_drive_rush (the registry count: from
neutral, 1 bar, Drive Parry > Drive Rush included), the number a reviewer compares a player's raw Drive Rushes with;
'All Drive Rushes' is every Drive Rush start in move usage, raw plus pressure, combo and whiff cancels. The single
'Drive Rush' column before T-141 was the second one under the first one's name.
"""
import collections as C, os, sqlite3, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import spectra_calibrate as CAL

# (column label, source, key): source 'usage' sums usage.n for move == key ('Throw' takes every move starting with
# 'Throw'); source 'stat' sums game_stats.value for metric == key
COLS = [('Forward jumps', 'usage', 'BAS_JUMP_F_START'), ('Neutral jumps', 'usage', 'BAS_JUMP_N_START'),
        ('Back jumps', 'usage', 'BAS_JUMP_B_START'),
        ('Raw Drive Rush', 'stat', 'raw_drive_rush'), ('All Drive Rushes', 'usage', 'Drive Rush'),
        ('Drive Impact', 'usage', 'Drive Impact'), ('Drive Parry', 'usage', 'Drive Parry'), ('Throw presses', 'usage', 'Throw')]

NOTES = ("Raw Drive Rush: game_stats raw_drive_rush per round (from neutral, 1 bar; Drive Parry > Drive Rush counts as raw). "
         "All Drive Rushes: every Drive Rush start in move usage per round, raw plus pressure, combo and whiff Drive Rush "
         "cancels. Compare a player's raw Drive Rushes with the Raw column.")


def rates(con, include_player=False):
    """(rounds, players, counts, me): per character the rounds played (games.round_score), the set of player ids and a
    Counter of column label -> total over every game-side of that character, the configured player left out unless
    include_player."""
    me = None if include_player else CAL.me_id(con)
    rounds, players, counts = C.Counter(), C.defaultdict(set), C.defaultdict(C.Counter)
    side = {}
    for rid, p1, p2, c1, c2, rs in con.execute('select replay_id, p1_player_id, p2_player_id, p1_char, p2_char, round_score from games'):
        try: r = sum(int(x) for x in str(rs).split('-'))
        except Exception: continue
        for pid, ch in ((p1, c1), (p2, c2)):
            if pid == me or not ch: continue
            rounds[ch] += r; players[ch].add(pid); side[(rid, pid)] = ch
    use = [(label, key) for label, src, key in COLS if src == 'usage']
    for rid, pid, move, n in con.execute('select replay_id, player_id, move, n from usage'):
        ch = side.get((rid, pid))
        if not ch: continue
        for label, key in use:
            if move == key or (key == 'Throw' and move.startswith('Throw')):
                counts[ch][label] += n
    stat = {key: label for label, src, key in COLS if src == 'stat'}
    if stat:
        q = ','.join('?' * len(stat))
        for rid, pid, metric, v in con.execute(f'select replay_id, player_id, metric, value from game_stats where metric in ({q})', list(stat)):
            ch = side.get((rid, pid))
            if ch: counts[ch][stat[metric]] += v or 0
    return rounds, players, counts, me


def table(db, include_player=False, min_rounds=9):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)   # read-only (T-97)
    try:
        rounds, players, counts, me = rates(con, include_player)
    finally:
        con.close()
    rows = sorted((ch for ch in rounds if rounds[ch] >= min_rounds), key=lambda c: -rounds[c])
    out = ['| Character | Rounds | Players | ' + ' | '.join(l for l, _, _ in COLS) + ' |', '|' + '---|' * (3 + len(COLS))]
    for ch in rows:
        out.append(f'| {ch} | {rounds[ch]} | {len(players[ch])} | ' + ' | '.join(f'{counts[ch][l] / rounds[ch]:.2f}' for l, _, _ in COLS) + ' |')
    small = sorted(ch for ch in rounds if rounds[ch] < min_rounds)
    return '\n'.join(out), small, me


if __name__ == '__main__':
    mr = int(sys.argv[sys.argv.index('--min-rounds') + 1]) if '--min-rounds' in sys.argv else 9
    t, small, me = table(sys.argv[1], '--include-player' in sys.argv, mr)
    print(t)
    print('\n' + NOTES)
    print(f'\nFewer than {mr} rounds: {", ".join(small)}' + ('' if me is None else '\n(configured player left out)'))
