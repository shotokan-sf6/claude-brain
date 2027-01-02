r"""T-331 (2027-01-01): a second blind prediction beside the MR one, stored for a later comparison only.

Close sets are near a coin flip on MR alone. This one adds three things known before the set: earlier games between the two players,
the characters' matchup, and each player's last games against what their MR expects. `second()` goes into the stored prediction's body as
`second`; nothing grades it, counts it or shows it. Only games uploaded before the set's first game are used.

The weights are fixed for version 1 (fitted once on the 5,019 sets in the database on 2027-01-01): don't refit them while the trial runs.
The comparison rule is on the ticket.
"""
import datetime as T
import math

VERSION = 1
MR_ONLY = (1.0065814775883215, -0.377173400093222)                                                   # mr, mr2
WEIGHTS = dict(mr=0.9862719743317354, mr2=-0.3438803314096906, h2h=0.05642735981650689, matchup=2.5704247591147777, form=1.3154584122794108)
FORM_DAYS, FORM_GAMES, FORM_K, MATCHUP_K = 3, 10, 5, 50

# a game's upload time: the latest of its capture's and its approved list's
_GAMES = """SELECT g.replay_id, g.p1_player_id, g.p2_player_id, g.p1_char, g.p2_char, g.p1_mr, g.p2_mr, g.winner_player_id, substr(replace(
 max(coalesce((SELECT max(uploaded_at) FROM captures c WHERE c.replay_id=g.replay_id), ''),
     coalesce((SELECT max(uploaded_at) FROM review_list_ids l WHERE l.replay_id=g.replay_id), '')), 'T', ' '), 1, 16) up, g.game_no
 FROM games g JOIN sets s USING (set_key) WHERE coalesce(s.excluded, 0) = 0 AND g.winner_player_id IN (g.p1_player_id, g.p2_player_id) AND """


def _over(y, m1, m2):
    """A result (1 / 0) minus what the two MRs expected of the game."""
    return y - 1 / (1 + 10 ** ((m2 - m1) / 400))


def _rows(con, where, args, before):
    return sorted((r for r in con.execute(_GAMES + where, args) if r[8] and r[8] < before), key=lambda r: (r[8], r[9] or 0))


def features(con, a, b, ca, cb, before):
    """(h2h, matchup, form, counts) for player a on ca against player b on cb (player ids; None = not in the database yet), from a's side."""
    before = before.replace('T', ' ')[:16]
    h = [1. if r[7] == a else 0. for r in _rows(con, '((g.p1_player_id=? AND g.p2_player_id=?) OR (g.p1_player_id=? AND g.p2_player_id=?))', (a, b, b, a), before)] if a and b else []
    m = []
    if ca != cb:
        for r in _rows(con, '((g.p1_char=? AND g.p2_char=?) OR (g.p1_char=? AND g.p2_char=?)) AND g.p1_mr>0 AND g.p2_mr>0', (ca, cb, cb, ca), before):
            e = _over(float(r[7] == r[1]), r[5], r[6]); m.append(e if r[3] == ca else -e)
    cut = (T.datetime.fromisoformat(before) - T.timedelta(days=FORM_DAYS)).strftime('%Y-%m-%d %H:%M')

    def form(p, c):
        if not p:
            return []
        out = []
        for r in _rows(con, '((g.p1_player_id=? AND g.p1_char=?) OR (g.p2_player_id=? AND g.p2_char=?)) AND g.p1_mr>0 AND g.p2_mr>0', (p, c, p, c), before):
            if r[8] >= cut:
                e = _over(float(r[7] == r[1]), r[5], r[6]); out.append(e if r[1] == p else -e)
        return out[-FORM_GAMES:]
    fa, fb = form(a, ca), form(b, cb); share = lambda v: sum(v) / (len(v) + FORM_K)
    return ((2 * sum(h) - len(h)) / (len(h) + 2), sum(m) / (len(m) + MATCHUP_K), share(fa) - share(fb),
            dict(h2h_games=len(h), matchup_games=len(m), form_games=[len(fa), len(fb)]))


def chances(gap, h2h=0., matchup=0., form=0.):
    """(MR-only chance, second chance) of the player who is `gap` MR ahead (negative = behind)."""
    x = gap / 100; x2 = math.copysign(min(abs(gap), 600) ** 2 / 1e5, gap); W = WEIGHTS; p = lambda z: 1 / (1 + math.exp(-z))
    return p(MR_ONLY[0] * x + MR_ONLY[1] * x2), p(W['mr'] * x + W['mr2'] * x2 + W['h2h'] * h2h + W['matchup'] * matchup + W['form'] * form)


def second(con, focus, opp, before):
    """The record to store. focus, opp: dict(name, cfn, char, mr). before: the set's first upload time, or None."""
    out = dict(version=VERSION, before=before)
    miss = [n for n, v in (('upload time', before), ('MR', (focus['mr'] or 0) > 0 and (opp['mr'] or 0) > 0)) if not v]
    if miss:
        return dict(out, skipped='no ' + ' and no '.join(miss))
    pid = lambda c: (con.execute('SELECT player_id FROM players WHERE cfn_id=?', (str(c),)).fetchone() or [None])[0] if c else None
    h, m, f, n = features(con, pid(focus['cfn']), pid(opp['cfn']), focus['char'], opp['char'], before)
    mr, p = chances(focus['mr'] - opp['mr'], h, m, f)
    return dict(out, winner=focus['name'] if p > .5 else opp['name'] if p < .5 else None, focus=focus['name'], focus_chance=round(p, 4),
                focus_chance_mr=round(mr, 4), h2h=round(h, 4), matchup=round(m, 4), form=round(f, 4), **n)


def safe(con, focus, opp, before):
    """second(), but a failure is stored as the reason and never stops a review."""
    try:
        return second(con, focus, opp, before)
    except Exception as e:
        return dict(version=VERSION, before=before, skipped=f'error: {type(e).__name__}: {e}'[:200])
