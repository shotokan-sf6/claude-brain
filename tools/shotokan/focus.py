"""Focus tracker (2026-12-15): did last session's coaching fixes improve?

The tracked items live in feedback\\focus.json (paths.FEEDBACK), outside the tools repo because they are one player's
fixes. Each item is either
  ratio  num / den: set_stats counters summed over the sets (pooled, as in the metrics registry); `metric` names the
         registry metric it mirrors, when there is one, and must agree with num / den
  query  a function in QUERIES below, called with the item's params, returning (num, den) per set
and has a target, a direction (better: higher / lower / null = closer to the target), the date added and why.
Reads sf6.db only; nothing is stored. Coaching checks for one player, not site stats: a number the site or a report
shows still goes into metrics.py.

  py tools\\cli.py focus [--player CFN|NAME] [--char C|all] [--last N] [--since DATE] [--set SET_KEY] [--json] [--peers [KEY,...]]

  table()          one row per set (date, opponent, ranked / custom, rounds, one cell per item: "num/den value"),
                   then the shown sets pooled, all earlier sets pooled (baseline) and the target
  review_check()   one set for the review step: this set, the previous 5 sets, the baseline (all earlier sets) and
                   whether the item moved toward its target (met / toward / away / same / no sample / no earlier / no target);
                   without --player: focus.json's player if they played the set, else the set's focus player
  Targets: an item's `target` is for focus.json's `char`; `targets: {character: value}` adds others; any other
  character gets no target ("no targets for Ryu"), never another character's peer target (2026-12-16).
  peers()          every item pooled over the character's notable / 1,900+ peers next to the player (how provisional
                   targets are set)
  flow_check() / flow_text()   the "2HP flow" section for Full reviews of a Cammy player (T-115, 2026-12-17; okiflow.py):
                   a mix / EV table per blocked oki 2HP, which doesn't fit the (num, den) shape of the items above
                   (`py tools\\cli.py focus 2hp-flow SET_KEY`); it refers to the items oki_2hp_turn_kept and throw_after_2hp
"""
import collections as C
import json, os, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)
import paths  # noqa: E402

from . import metrics as M  # noqa: E402

FOCUS_FILE = os.path.join(paths.FEEDBACK, 'focus.json')
NOT_PRESS = ('approach', 'frame kill')   # oki_strings rows that aren't a real press (as shared_core_structure.NOT_PRESS)
PREV = 5


def load(path=None):
    cfg = json.load(open(path or FOCUS_FILE, encoding='utf-8'))
    for it in cfg['items']:
        if it['kind'] == 'ratio':
            m = M.BY_KEY.get(it.get('metric')) if it.get('metric') else None
            if it.get('metric') and not m:
                raise ValueError(f"focus item {it['key']}: unknown registry metric {it['metric']!r}")
            if m and (m.num, m.den or 'rounds') != (it['num'], it['den']):
                raise ValueError(f"focus item {it['key']}: num / den {it['num']} / {it['den']} differ from registry {m.key} ({m.num} / {m.den or 'rounds'})")
        elif it['kind'] == 'query':
            if it['query'] not in QUERIES:
                raise ValueError(f"focus item {it['key']}: unknown query {it['query']!r} (have {', '.join(QUERIES)})")
        else:
            raise ValueError(f"focus item {it['key']}: kind must be ratio or query")
    return cfg


# ---------------------------------------------------------------- queries: (con, player_id, set_keys, **params) -> {set_key: (num, den)}

def oki_after_combo(con, pid, keys, combo_end, first, frame_kill=None, measure='adv', min_adv=0, window=6, min_measured=-10):
    """The player's oki string right after a combo whose route (combo_routes) ends in `combo_end`.

    Pairing: in the same game and round, the string is the first one that starts after the combo's first hit (round
    timer strictly lower; the timer counts down) and within `window` seconds of it, and the combo is the latest of the
    player's combos before that string (any route), so a later combo in between takes the string.
    The string's first real press (not an approach or frame kill) is `first`, with no approach (Drive Rush, dash) before
    it; frame_kill False = no frame kill row before it, a move name = a frame kill with that move before it, None = either.
      measure 'adv'    den: that press blocked with a measured advantage >= min_measured (lower is a mismeasure);
                       num: measured advantage >= min_adv
      measure 'count'  den: every paired string with a real press (and the frame-kill condition); num: first press is `first`
    """
    keys = set(keys)
    combos = C.defaultdict(list)   # (replay, round) -> [(timer, hit_id, last step, set_key)]
    for sk, rid, rd, t, hid, route in con.execute(
            """SELECT c.set_key, h.replay_id, h.round, h.round_timer, c.hit_id, c.route FROM combo_routes c JOIN hits h USING (hit_id)
               WHERE c.attacker_id = ?""", (pid,)):
        if sk in keys and t is not None:
            combos[(rid, rd)].append((t, hid, (route or '').split(' > ')[-1].strip(), sk))
    strings = C.defaultdict(dict)  # (replay, round) -> {string_no: [rows]}
    for rid, rd, t, no, idx, mv, kd, res, adv in con.execute(
            """SELECT replay_id, round, round_timer, string_no, idx, move, kind, result, measured_adv FROM oki_strings
               WHERE attacker_id = ? ORDER BY replay_id, round, string_no, idx""", (pid,)):
        if (rid, rd) in combos:
            strings[(rid, rd)].setdefault(no, []).append(dict(t=t, idx=idx, move=mv or '', kind=kd, result=res, adv=adv))
    out = {}
    for rr, cs in combos.items():
        ss = sorted(strings.get(rr, {}).items())
        for t, hid, last, sk in cs:
            if last != combo_end:
                continue
            nxt = next((rows for no, rows in ss if rows[0]['t'] is not None and rows[0]['t'] < t), None)
            if not nxt or t - nxt[0]['t'] > window:
                continue
            st = nxt[0]['t']
            if any(t2 > st and (t2, -h2) < (t, -hid) for t2, h2, _, _ in cs):   # a later combo before this string
                continue
            real = [r for r in nxt if r['kind'] not in NOT_PRESS]
            if not real:
                continue
            f = real[0]; before = [r for r in nxt if r['idx'] < f['idx']]
            fk = [r for r in before if r['kind'] == 'frame kill']
            if frame_kill is False and fk: continue
            if isinstance(frame_kill, str) and not any(r['move'] == frame_kill for r in fk): continue
            approach = any(r['kind'] == 'approach' for r in before)
            n, d = out.get(sk, (0, 0))
            if measure == 'count':
                out[sk] = (n + int(f['move'] == first and not approach), d + 1)
            elif f['move'] == first and not approach and f['result'] == 'blocked' and f['adv'] is not None and f['adv'] >= min_measured:
                out[sk] = (n + int(f['adv'] >= min_adv), d + 1)
    return out


def oki_string_share(con, pid, keys, field):
    """Share of the player's oki strings with `field` set, from the report's string classification (reports\\strings.py:
    opens_throw = 'Opens with a throw', frame_kill = 'Frame kill before the string')."""
    from .reports import strings as ST
    S = ST.load(con, 'oki', [(k, pid) for k in keys])
    return {k: (sum(bool(i[field]) for i in q), len(q)) for (k, _), q in S.items() if q}


def tech_attempts_struck(con, pid, keys, window=1):
    """The player's throw tech attempts that got hit by a strike (2026-12-15).

    num: hits on the player whose victim_move is 'Throw tech attempt' (the analyzer's label: a throw pressed within 25
         frames of blockstun or while getting up; lens e.g. 'Challenging okizeme' / 'Challenging pressure').
    den: every tech attempt = techs that broke a throw (events 'throw tech') + the player's whiffed tech attempts
         (whiff_windows throw_kind 'tech', which include the struck ones) + any struck attempt with no whiff row (matched
         on replay, round and round timer within `window` s). whiff_windows rows with punisher_state 'CATCH' are left
         out: before the 2026-12-15 analyzer fix a player being thrown (HOLD / DAMAGE) was read as a whiffed tech there,
         and sets not yet recomputed still carry those rows.
    Wake-up and out-of-blockstun attempts are pooled: the tech events and whiff rows don't record which one it was."""
    keys = set(keys)
    techs = C.Counter(sk for (sk,) in con.execute("SELECT set_key FROM events WHERE player_id = ? AND type = 'throw tech'", (pid,)) if sk in keys)
    whiffs = C.defaultdict(list)   # (set, replay, round) -> [timer]
    for sk, rid, rd, t in con.execute("""SELECT set_key, replay_id, round, round_timer FROM whiff_windows
                                         WHERE whiffer_id = ? AND throw_kind = 'tech' AND coalesce(punisher_state, '') != 'CATCH'""", (pid,)):
        if sk in keys: whiffs[(sk, rid, rd)].append(t)
    struck = C.defaultdict(list)
    for sk, rid, rd, t in con.execute("SELECT set_key, replay_id, round, round_timer FROM hits WHERE victim_id = ? AND victim_move = 'Throw tech attempt'", (pid,)):
        if sk in keys: struck[(sk, rid, rd)].append(t)
    nd = {sk: [0, v] for sk, v in techs.items()}
    for rr in set(whiffs) | set(struck):
        ws, ss = list(whiffs.get(rr, [])), struck.get(rr, [])
        extra = 0
        for t in ss:   # each struck attempt claims one whiff row at the same moment, else it is an attempt of its own
            m = next((w for w in ws if t is not None and w is not None and abs(w - t) <= window), None)
            if m is None: extra += 1
            else: ws.remove(m)
        x = nd.setdefault(rr[0], [0, 0]); x[0] += len(ss); x[1] += len(whiffs.get(rr, [])) + extra
    return {sk: tuple(v) for sk, v in nd.items() if v[1]}


TURN_KEPT_FOLLOW = ('throw', 'shimmy', 'drive rush')        # oki_strings.follow values that keep the turn without a press
TURN_NO_ACTION = (None, 'end', 'block / nothing')          # no follow-up action (the round moved on, or the attacker just stood)
LIGHT_BUTTON = r'^[25]?L[PK]( \(1\+ drink\))?$'                         # as shared_core_turns.LIGHT: lights chain, up to three keep the turn


def oki_followup_kept(con, pid, keys, move='2HP'):
    """After the player's blocked oki `move`, did the next action keep the turn? (2026-12-15) One count per blocked press.

    den: the player's oki_strings rows with move `move` and result 'blocked' whose follow is an action (not None / 'end' /
         'block / nothing').
    num: the follow-up keeps the turn, judged by what was chosen (frame data), not by how it turned out:
         a throw, a shimmy (walk back) or a Drive Rush (follow 'drive rush', or the next row an approach); or a next press
         pressed tight (follow 'blockstring' or 'frame trap': a 4-frame button can't beat it) that is a light (lights chain)
         or not minus on block (wiki block advantage >= 0, e.g. 2HP or 4MP at +1), or that the player chained / cancelled
         from before the defender was free (its own follow is 'blockstring', e.g. 2MP > Drive Rush cancel).
    Gives the turn back: a gapped press (a 4-frame button beats it), a tight press that is minus on block and not a light
    and wasn't cancelled (2MP -2, 5MP -1, 5HP -3, 2MK -5), walking forward, jumping, a press of unknown startup."""
    import re
    light = re.compile(LIGHT_BUTTON)
    keys = set(keys)
    strings = C.defaultdict(list)
    for sk, rid, no, idx, mv, kd, res, wadv, fol in con.execute(
            """SELECT set_key, replay_id, string_no, idx, move, kind, result, wiki_adv, follow FROM oki_strings
               WHERE attacker_id = ? ORDER BY replay_id, string_no, idx""", (pid,)):
        if sk in keys: strings[(sk, rid, no)].append(dict(move=mv or '', kind=kd, result=res, wadv=wadv, follow=fol))
    out = {}
    for (sk, _, _), rows in strings.items():
        for i, r in enumerate(rows):
            if r['move'] != move or r['result'] != 'blocked' or r['follow'] in TURN_NO_ACTION: continue
            nx = rows[i + 1] if i + 1 < len(rows) else None
            if r['follow'] in TURN_KEPT_FOLLOW or (nx and nx['kind'] == 'approach'):
                kept = True
            elif r['follow'] in ('blockstring', 'frame trap') and nx:
                kept = bool(light.match(nx['move'])) or (nx['wadv'] is not None and nx['wadv'] >= 0) or nx['follow'] == 'blockstring'
            else:
                kept = False
            n, d = out.get(sk, (0, 0)); out[sk] = (n + int(kept), d + 1)
    return out


def moves_punished(con, pid, keys, moves, lenses):
    """The player's moves (victim_move starting with one of `moves`) that the opponent punished (hits on the player with
    one of `lenses`), per round: (num = such hits, den = rounds from set_stats). 2026-12-15."""
    keys = set(keys)
    q = f"""SELECT set_key, victim_move FROM hits WHERE victim_id = ? AND lens IN ({','.join('?' * len(lenses))})"""
    n = C.Counter(sk for sk, vm in con.execute(q, [pid] + list(lenses)) if sk in keys and (vm or '').startswith(tuple(moves)))
    out = {}
    for sk, v in con.execute("SELECT set_key, value FROM set_stats WHERE player_id = ? AND metric = 'rounds'", (pid,)):
        if sk in keys and v: out[sk] = (n.get(sk, 0), v)
    return out


def throw_after_blocked(con, pid, keys, moves=LIGHT_BUTTON, max_adv=0, tables=('oki_strings', 'pressure_strings')):
    """The player's throw right after their own blocked button, and how often it got hit (2026-12-15).

    den: rows of the player's oki and pressure strings that were blocked, whose move matches the regex `moves` (a throw
         itself never counts as the blocked button), with block advantage <= max_adv (tickthrow.block_adv: measured from the
         capture, else the wiki's; a measured value below -10 is a mismeasure and the wiki's is used; max_adv None = any
         advantage, unknown included), followed by a throw (follow 'throw') that is recorded as the string's next row.
         A throw after a press that ended the string (a minus medium / heavy, the third light) has no row of its own and
         isn't counted.
    num: that throw's result is 'got hit' (the opponent's strike, usually a light, beat it)."""
    import re
    from .tickthrow import block_adv
    pat = re.compile(moves)
    keys = set(keys)
    out = {}
    for tb in tables:
        strings = C.defaultdict(list)
        for sk, rid, no, idx, mv, res, madv, wadv, fol in con.execute(
                f"""SELECT set_key, replay_id, string_no, idx, move, result, measured_adv, wiki_adv, follow FROM {tb}
                    WHERE attacker_id = ? ORDER BY replay_id, string_no, idx""", (pid,)):
            if sk in keys: strings[(sk, rid, no)].append(dict(move=mv or '', result=res, adv=block_adv(madv, wadv), follow=fol))
        for (sk, _, _), rows in strings.items():
            for i, r in enumerate(rows[:-1]):
                nx = rows[i + 1]
                if (r['result'] != 'blocked' or r['follow'] != 'throw' or not pat.match(r['move']) or r['move'].startswith('Throw')
                        or (max_adv is not None and (r['adv'] is None or r['adv'] > max_adv)) or not nx['move'].startswith('Throw')):
                    continue
                n, d = out.get(sk, (0, 0)); out[sk] = (n + int(nx['result'] == 'got hit'), d + 1)
    return out


QUERIES = {'oki_after_combo': oki_after_combo, 'oki_string_share': oki_string_share, 'tech_attempts_struck': tech_attempts_struck,
           'oki_followup_kept': oki_followup_kept, 'moves_punished': moves_punished, 'throw_after_blocked': throw_after_blocked}


# ---------------------------------------------------------------- sets and values

def resolve_player(con, who=None):
    if who is None:
        return paths.player_id(con)
    s = str(who).strip()
    if s.isdigit():
        r = con.execute('SELECT player_id FROM players WHERE cfn_id = ?', (s,)).fetchone()
        if r: return r[0]
    return paths.player_id(con, s)


def sets_for(con, pid, char=None, since=None):
    """The player's non-excluded sets in played order: [dict(set_key, date, at, ranked, kind, char, opponent, rounds)]."""
    rows = con.execute("""
        SELECT s.set_key, s.played_date, (SELECT MIN(played_time) FROM games g WHERE g.set_key = s.set_key), s.ranked, s.format,
               CASE WHEN s.focus_player_id = :p THEN s.focus_char ELSE s.opp_char END,
               (SELECT name FROM players WHERE player_id = CASE WHEN s.focus_player_id = :p THEN s.opp_player_id ELSE s.focus_player_id END),
               (SELECT value FROM set_stats t WHERE t.set_key = s.set_key AND t.player_id = :p AND t.metric = 'rounds')
        FROM sets s WHERE (s.focus_player_id = :p OR s.opp_player_id = :p) AND coalesce(s.excluded, '') = ''""", {'p': pid}).fetchall()
    out = []
    for k, d, at, rk, fmt, ch, opp, rounds in rows:
        if char and ch != char: continue
        if since and (d or '') < since: continue
        f = (fmt or '').lower()
        kind = 'ranked' if rk else 'training' if 'training' in f else 'tournament' if 'tournament' in f else 'custom'
        if d and at and not at.startswith(d[:4]):   # a time-only played_time ('16:55', 15 sets on 2026-12-15) sorts by its date
            at = f'{d} {at}'
        out.append(dict(set_key=k, date=d or '', at=at or d or '', ranked=bool(rk), kind=kind, char=ch, opponent=opp or '?', rounds=int(rounds or 0)))
    return sorted(out, key=lambda s: (s['at'], s['set_key']))


def values(con, pid, keys, items):
    """{item key: {set_key: (num, den)}} for the sets."""
    keys = list(keys)
    need = sorted({x for it in items if it['kind'] == 'ratio' for x in (it['num'], it['den'])})
    st = C.defaultdict(dict)
    if need:
        ks = set(keys)
        for k, m, v in con.execute(f"SELECT set_key, metric, value FROM set_stats WHERE player_id = ? AND metric IN ({','.join('?' * len(need))})",
                                   [pid] + need):
            if k in ks: st[k][m] = v or 0
    out = {}
    for it in items:
        if it['kind'] == 'ratio':
            out[it['key']] = {k: (st[k].get(it['num'], 0), st[k].get(it['den'], 0)) for k in keys if k in st}
        else:
            out[it['key']] = QUERIES[it['query']](con, pid, keys, **(it.get('params') or {}))
    return out


def pool(vals, keys):
    n = d = 0
    for k in keys:
        a, b = vals.get(k, (0, 0)); n += a; d += b
    return n, d


def value(it, nd):
    n, d = nd
    if not d: return None
    return 100 * n / d if it.get('show', 'pct') == 'pct' else n / d


def _num(x):
    return f'{x:.0f}' if float(x).is_integer() else f'{x:.1f}'


def cell(it, nd):
    v = value(it, nd)
    if v is None: return '-'
    return f"{_num(nd[0])}/{_num(nd[1])} " + (f'{v:.0f}%' if it.get('show', 'pct') == 'pct' else f'{v:.2f}')


def for_char(cfg, items, char):
    """The items with targets for this character (2026-12-16). An item's `target` is for focus.json's `char` (the
    character the targets were set from); `targets: {character: value}` adds others. Another character with no target
    gets target None (status 'no target'), never another character's peer target."""
    base = (cfg.get('char') or '').lower()
    out = []
    for it in items:
        it = dict(it)
        per = {k.lower(): v for k, v in (it.get('targets') or {}).items()}
        if char and char.lower() in per:
            it['target'] = per[char.lower()]; it.pop('target_note', None)
        elif char and base and char.lower() != base:
            it['target'] = None; it.pop('target_note', None)
        out.append(it)
    return out


def no_targets_note(cfg, items, char):
    """'no targets for Ryu (focus.json targets are for Cammy)' when none of the items has a target for this character."""
    if char and not any(it.get('target') is not None for it in items):
        return f"no targets for {char}" + (f" (focus.json targets are for {cfg['char']})" if cfg.get('char') else '')
    return None


def target_text(it):
    t = it.get('target')
    if t is None: return '-'
    arrow = {'higher': '>=', 'lower': '<='}.get(it.get('better'), '~')
    return f"{arrow}{t:g}" + ('%' if it.get('show', 'pct') == 'pct' else '') + ('*' if it.get('target_note') else '')


def status(it, v, ref):
    """met / toward / away / same / no sample / no earlier / no target: this set's value against the earlier one."""
    t, better = it.get('target'), it.get('better')
    if v is None: return 'no sample'
    if t is None: return 'no target'   # tracked without a target yet (e.g. tick_throw_economy, 2026-12-15)
    if (better == 'higher' and v >= t) or (better == 'lower' and v <= t): return 'met'
    if ref is None: return 'no earlier'
    eps = 1 if it.get('show', 'pct') == 'pct' else 0.01
    a, b = abs(v - t), abs(ref - t)
    return 'toward' if a < b - eps else 'away' if a > b + eps else 'same'


# ---------------------------------------------------------------- outputs

def _context(con, player=None, char=None, path=None):
    cfg = load(path)
    pid = resolve_player(con, player if player is not None else cfg.get('player'))
    if pid is None:
        raise SystemExit(f'focus: player {player or cfg.get("player")!r} not found')
    if char is None and (player is None or pid == resolve_player(con, cfg.get('player'))):
        char = cfg.get('char')
    if char and char.lower() == 'all':
        char = None
    return cfg, pid, char


def _part(it, nd):
    return dict(num=nd[0], den=nd[1], value=value(it, nd), text=cell(it, nd))


def _item(it):
    """An item as the JSON outputs name it."""
    return dict(key=it['key'], col=it.get('col') or it['key'], label=it['label'], target=it.get('target'), better=it.get('better'),
                show=it.get('show', 'pct'), target_text=target_text(it), target_note=it.get('target_note'))


def _name(con, pid):
    return (con.execute('SELECT name FROM players WHERE player_id = ?', (pid,)).fetchone() or [pid])[0]


def table_data(con, player=None, char=None, last=None, since=None, path=None):
    """The tracker as data (`focus --json`, T-276; `table` is its text): dict(player_id, player, char, items: [_item], sets: [dict(set_key,
    date, opponent, type, rounds, values: {item key: {num, den, value, text}})], these and earlier: dict(sets, rounds, values) pooled over
    the sets shown and over every set before the first of them, note). No sets: sets is [] and these / earlier are None."""
    cfg, pid, char = _context(con, player, char, path)
    items = for_char(cfg, cfg['items'], char)
    allsets = sets_for(con, pid, char)
    shown = [s for s in allsets if not since or s['date'] >= since]
    if last: shown = shown[-last:]
    out = dict(player_id=pid, player=_name(con, pid), char=char, items=[_item(it) for it in items], sets=[], these=None, earlier=None,
               note=no_targets_note(cfg, items, char))
    if not shown: return out
    before = allsets[:allsets.index(shown[0])]
    V = values(con, pid, [s['set_key'] for s in before + shown], items)
    out['sets'] = [dict(set_key=s['set_key'], date=s['date'], opponent=s['opponent'], type=s['kind'], rounds=s['rounds'],
                        values={it['key']: _part(it, V[it['key']].get(s['set_key'], (0, 0))) for it in items}) for s in shown]
    for k, ss in (('these', shown), ('earlier', before)):
        out[k] = dict(sets=len(ss), rounds=sum(s['rounds'] for s in ss),
                      values={it['key']: _part(it, pool(V[it['key']], [s['set_key'] for s in ss])) for it in items})
    return out


def table(con, player=None, char=None, last=None, since=None, path=None):
    d = table_data(con, player, char, last, since, path)
    items, char = d['items'], d['char']
    if not d['sets']:
        return f"focus: no sets for player {d['player_id']}" + (f' on {char}' if char else '')
    texts = lambda x: [x['values'][it['key']]['text'] for it in items]
    head = ['Date', 'Opponent', 'Type', 'Rds'] + [it['col'] for it in items]
    rows = [[s['date'], s['opponent'][:16], s['type'], str(s['rounds'])] + texts(s) for s in d['sets']]
    rows.append(['These sets', f"{d['these']['sets']} sets", '', str(d['these']['rounds'])] + texts(d['these']))
    rows.append(['All earlier', f"{d['earlier']['sets']} sets", '', ''] + texts(d['earlier']))
    rows.append(['Target', '', '', ''] + [it['target_text'] for it in items])
    w = [max(len(r[i]) for r in [head] + rows) for i in range(len(head))]
    line = lambda r: '  '.join(c.ljust(w[i]) if i < 3 else c.rjust(w[i]) for i, c in enumerate(r))
    out = [f"Focus tracker: {d['player']}" + (f' on {char}' if char else '') + f", {len(d['sets'])} sets (feedback\\focus.json)",
           line(head), line(['-' * x for x in w])] + [line(r) for r in rows[:-3]] + [line(['-' * x for x in w])] + [line(r) for r in rows[-3:]]
    out.append('')
    out += [f"  {it['col']}: {it['label']}" + (f" (target {it['target_note']})" if it['target_note'] else '') for it in items]
    out.append('  * provisional target. Cells: num/den value; earlier = every set before the first one shown.')
    if d['note']: out.append('  ' + d['note'])
    return '\n'.join(out)


def peers_data(con, player=None, char=None, path=None, keys=None):
    """Each item pooled over the comparison group the provisional targets come from (2026-12-15): the character's
    notable / 1,900+ MR players other than the player (reports.sections group 'peers': notable, or the set's starting MR
    1,900+), next to the player's own sets on the character. dict(player_id, player, char, items, player_sets, peer_sets, peer_players,
    player_values and peer_values: {item key: {num, den, value, text}}); `peers` is its text."""
    from .reports import sections as SE
    cfg, pid, char = _context(con, player, char, path)
    items = for_char(cfg, [it for it in cfg['items'] if not keys or it['key'] in keys], char)
    ctx = {'con': con, 'player_id': pid, 'char': char}
    by = C.defaultdict(list)
    for k, p in SE.select(ctx, 'peers'): by[p].append(k)
    tot = {it['key']: [0, 0] for it in items}
    for p, ks in by.items():
        V = values(con, p, ks, items)
        for it in items:
            n, d = pool(V[it['key']], ks); tot[it['key']][0] += n; tot[it['key']][1] += d
    mine = [s['set_key'] for s in sets_for(con, pid, char)]
    VM = values(con, pid, mine, items)
    return dict(player_id=pid, player=_name(con, pid), char=char, items=[_item(it) for it in items], player_sets=len(mine),
                peer_sets=sum(map(len, by.values())), peer_players=len(by),
                player_values={it['key']: _part(it, pool(VM[it['key']], mine)) for it in items},
                peer_values={it['key']: _part(it, tuple(tot[it['key']])) for it in items})


def peers(con, player=None, char=None, path=None, keys=None):
    d = peers_data(con, player, char, path, keys); char = d['char']
    head = ['Item', f"Player ({d['player_sets']} sets)", f"Peers ({d['peer_sets']} sets, {d['peer_players']} players)", 'Target']
    rows = [[it['col'], d['player_values'][it['key']]['text'], d['peer_values'][it['key']]['text'], it['target_text']] for it in d['items']]
    w = [max(len(r[i]) for r in [head] + rows) for i in range(len(head))]
    line = lambda r: '  '.join(c.ljust(w[i]) if i == 0 else c.rjust(w[i]) for i, c in enumerate(r))
    return '\n'.join([f"Focus items: the player vs {char or 'all'} notable / 1,900+ peers (pooled)", line(head), line(['-' * x for x in w])] + [line(r) for r in rows])


def review_check(con, set_key, player=None, char=None, prev=PREV, path=None):
    """One set for the review step: [dict(key, label, this, prev, baseline (each {num, den, value, text}), target, better,
    status, note)]. The player defaults to focus.json's when they played the set, else the set's focus player (2026-12-16:
    a set without them no longer fails); the character to the player's character in this set, and targets come from that
    character only (for_char). Sets matched by key prefix."""
    cfg = load(path)
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',))]
    if len(keys) != 1:
        raise SystemExit(f'focus: {len(keys)} sets match {set_key!r}')
    set_key = keys[0]
    if player is not None:
        pid = resolve_player(con, player)
        if pid is None:
            raise SystemExit(f'focus: player {player!r} not found')
    else:
        fp, op = con.execute('SELECT focus_player_id, opp_player_id FROM sets WHERE set_key = ?', (set_key,)).fetchone()
        me = resolve_player(con, cfg.get('player'))
        pid = me if me in (fp, op) else fp
    if char is None:
        r = con.execute('SELECT CASE WHEN focus_player_id = ? THEN focus_char ELSE opp_char END FROM sets WHERE set_key = ?', (pid, set_key)).fetchone()
        char = r and r[0]
    if char and char.lower() == 'all':
        char = None
    allsets = sets_for(con, pid, char)
    pos = next((i for i, s in enumerate(allsets) if s['set_key'] == set_key), None)
    if pos is None:
        raise SystemExit(f'focus: set {set_key} is not one of player {pid}\'s' + (f' {char}' if char else '') + ' sets (or it is excluded)')
    earlier = [s['set_key'] for s in allsets[:pos]]
    before = earlier[-prev:]
    items = for_char(cfg, cfg['items'], char)
    V = values(con, pid, earlier + [set_key], items)
    out = []
    for it in items:
        vs = V[it['key']]
        part = lambda nd: _part(it, nd)
        this, p5, base = part(vs.get(set_key, (0, 0))), part(pool(vs, before)), part(pool(vs, earlier))
        ref = p5['value'] if p5['value'] is not None else base['value']
        out.append(dict(key=it['key'], label=it['label'], this=this, prev=p5, baseline=base, target=it.get('target'), target_text=target_text(it),
                        better=it.get('better'), status=status(it, this['value'], ref), note=it.get('note') or it.get('target_note')))
    s = allsets[pos]
    name = (con.execute('SELECT name FROM players WHERE player_id = ?', (pid,)).fetchone() or [pid])[0]
    return dict(set_key=set_key, player=name, date=s['date'], opponent=s['opponent'], kind=s['kind'], rounds=s['rounds'], char=char, player_id=pid,
                prev_sets=len(before), earlier_sets=len(earlier), items=out, targets_note=no_targets_note(cfg, items, char))


def check_text(c):
    head = ['Item', 'This set', f"Previous {c['prev_sets']}", f"All earlier ({c['earlier_sets']})", 'Target', 'Moved']
    rows = [[i['label'], i['this']['text'], i['prev']['text'], i['baseline']['text'], i['target_text'], i['status']] for i in c['items']]
    w = [max(len(r[k]) for r in [head] + rows) for k in range(len(head))]
    line = lambda r: '  '.join(x.ljust(w[k]) if k == 0 else x.rjust(w[k]) for k, x in enumerate(r))
    out = [f"Focus check: {c['player']}, {c['date']} vs {c['opponent']} ({c['kind']}, {c['rounds']} rounds, {c['char'] or 'all characters'})",
           line(head), line(['-' * x for x in w])] + [line(r) for r in rows]
    notes = [f"  {i['label']}: {i['note']}" for i in c['items'] if i.get('note')]
    tail = ['  * provisional target. Moved: this set against the previous sets (met = at or past the target).']
    if c.get('targets_note'): tail.append('  ' + c['targets_note'])
    return '\n'.join(out + ([''] + notes if notes else []) + tail)


def flow_check(con, set_key, player=None):
    """The "2HP flow" section's data for one set (T-115): every blocked oki 2HP of the set's Cammy player (focus.json's
    player when both play Cammy) with the flow's pick and mix, the EV and the after_block response; none=True when nobody
    in the set plays Cammy. See okiflow.py."""
    from . import okiflow
    return okiflow.report(con, set_key=set_key, player=player)


def flow_text(c):
    from . import okiflow
    return okiflow.text(c)
