"""Cammy oki 2HP flow and EV model (T-115, shog 2026-12-17; read-only v1, spec work\\proposals\\2hp-flow-ev-model.md).

After a blocked oki 2HP, start with the cheap checks (frame trap) and move to the option that beats what the defender has
shown. Every blocked oki 2HP of a Cammy player gets: its setup and advantage, the follow-up chosen, what the defender showed,
the result, an approximate EV, the model's mix and pick, and whether the choice followed the flow. Reads sf6.db only: no
table, no stored counter, no ingest step (a number the site shows would still become a registry metric, Rule 3).

  py tools\\cli.py focus 2hp-flow SET_KEY | --player CFN|NAME [--since DATE] | --all  [--json]

The rows
  2HP       oki_strings move '2HP', result 'blocked', attacker playing Cammy in the set; excluded sets left out.
  setup     the string's earlier rows (a Drive Rush approach, a 5LK frame kill, an earlier 2HP) or, for the first press,
            the knockdown (wake_ups -> knockdowns: kd_move, frame_kill).
  advantage measured_adv when plausible (ADV_OK: 2HP is +1 on block, a meaty adds up to +3 over its 4 active frames, a Drive
            Rush +4, so +1..+8; anything else is a mismeasure): what the defender faced, so it decides the class and the
            gap. Otherwise the setup's possible advantage (SETUP_ADV, the properly executed value from the spec: heavy
            Spiral Arrow > dash +3, 5LK frame kill +4, Drive Rush about +5, else the wiki's +1), marked "likely" (T-121,
            shog 2026-12-17: H arrow > dash > 2HP is +3 done right; a lower measured value is a late dash or 2HP).
  execution a measured value below the setup's possible one is an execution note on the row ("late dash or 2HP: +1
            measured, +3 possible"), not another setup. Typical execution per setup = the most common measured value
            and how often it was done right (measured >= possible): a coaching stat in the summary only (execution_stats).
  choice    the next row of the string, by move + kind: frame trap (FRAME_TRAP buttons pressed tight), frame trap + Drive
            Rush (2MP then a Drive Rush approach: 2MP~DRC), true blockstring (either of those with a gap below 0: it
            connects while the defender is still in blockstun), gap 0 (a gap of exactly 0: it connects on the defender's
            first free frame; shog's T9, its own class). True blockstring and gap 0 are reported apart, aren't flow
            options and show nothing (NO_READ); a light chained from a light is always a frame trap (is_chain); stagger
            (any 2HP > 2HP), throw, shimmy (follow 'shimmy'), other (a gapped button, 2MK, walk forward, jump, nothing).
  gap       the frames the defender is free before the follow-up is active (gap_of): startup - 1 - advantage when it was
            pressed on the attacker's first free frame, the stored gap + 3 when the capture measured it (a later press).
            Both are the same quantity; checked against capture frames (T-115, work\\t115\\validate).
  shown     what the follow-up's own result showed (always there): pressed early, no early press (a blocked frame trap,
            E4), held, delayed press, tech, moved (jumped / backed off / walked). The flow reads these.
  response  the defender's after_block row, joined by time window (replay, round, players, move '2HP', round timer in
            [wake-up - 8, wake-up + 1]) and kept only when the string has one blocked 2HP and the window one row (E2).
            A tight frame trap that was blocked reads "no early press shown" (E4). Shown with the coverage.
The flow (per opponent within a set, in played order)
  update    once the same shown response appears 2 of the last 3 times, pick the option that beats it (EXPLOIT).
  steps     otherwise the spec's flow: first 2HP frame trap; frame trap counter-hit -> frame trap (throw once they stop
            pressing); frame trap blocked -> stagger; stagger hits -> stagger; stagger blocked -> throw; stagger or throw
            beaten by an early press, or a jump / back dash -> frame trap; throw lands -> throw; throw teched -> stagger or
            shimmy. Frame trap + Drive Rush counts as a frame trap for the flow.
  mix       w on the pick (0.5, 0.6 after an update) + the rest spread by how often each option beats the defender's
            responses in the prior (BEATS). Risky by life state (Cammy's life at the wake-up at or below the opponent
            character's average punish counter on Cammy): throw and stagger drop to the 10% floor and the pick becomes the
            frame trap (a 4f press or a back dash would kill).
  prior     how defenders respond after blocking a Cammy 2HP when free (after_block, attacker_continued 0), by the
            defender's band (<=1600, 1601-1799, 1800+, notable); a cell under MIN_PRIOR pools with the next band, then all
            bands, then all blocked moves (E3). Computed live, n shown.
EV of a choice (approximate, E5; the spec's frame-exact window is v2)
  net damage from the 2HP to the end of the string (dealt - taken, oki_strings.damage)
  + the end: knockdown for Cammy +knockdown value(Cammy), turn kept +turn value(Cammy), knockdown against -knockdown value
    (opponent), turn lost -turn value(opponent), neutral (teched, stopped while plus) 0. Knockdown from the string's last
    hit (hits, same damage, same moment); a throw knocks down.
  - Drive spent at the drive_bar rate, where known: a Drive Rush cancel 3 bars, a raw Drive Rush 1.
  turn value(char)      = mean net damage of the character's turns: pressure strings (pressure_strings) whose opener was
                          blocked at even or better, so the attacker had the turn; pooled over every character under
                          MIN_TURN turns. Defined here only (turn_values).
  knockdown value(char) = reversal_calibration.json oki_value (mean net oki damage per wake-up; Cammy about 550).
  drive_bar             = reversal_calibration.json drive_bar (damage one more bar adds to a combo; Cammy about 381).
  An EV with fewer than EARLY cases reads "early read".
"""
import collections as C
import re
import statistics as S

from .chars import game_char_sql as GC   # each game's character, not the set's (T-152)

CHAR, MOVE = 'Cammy', '2HP'
ADV_OK = (1, 8)
# The blocked 2HP's advantage when the setup is executed properly (the spec's Situations line, shog; T-121) and what a lower
# measured value means. Inferred advantages use it ("likely", ?); any other setup is the wiki's +1 (NORMAL_ADV).
SETUP_ADV = {'H arrow > dash': (3, 'late dash or 2HP'), '5LK frame kill': (4, 'late 5LK or 2HP'),
             'Drive Rush': (5, 'late 2HP out of the Drive Rush')}
NORMAL_ADV = 1
FRAME_TRAP = ('5LP', '2LP', '4MP', '5MP', '2MP', '5HP')   # tight buttons after a blocked 2HP (2LP: same 4f, -2 as 5LP)
STARTUP = {'5LP': 4, '2LP': 4, '4MP': 5, '5MP': 6, '2MP': 7, '5HP': 8, '2HP': 10}   # frame_data/cammy.json, when a row has none
LIGHT = re.compile(r'^[25]?L[PK]$')   # as shared_core_turns.LIGHT: lights chain into lights
# gap < 0: true blockstring (5LP / 2LP at +4 and more, 5MP at +6); gap 0: its own class (5LP at +3, 5MP at +5; shog's T9);
# gap >= 1: frame trap (shog's T4)
NO_READ = ('true blockstring', 'gap 0')   # reported apart: not flow options, show nothing, no step, no 2-of-3 update
NOT_PRESS = ('approach', 'frame kill')
NO_CANCEL = ('2HP',)   # Cammy buttons that can't be cancelled into Drive Rush (the spec: 2HP can't, 2MP can)
OPTIONS = ('frame trap', 'stagger', 'throw', 'shimmy')
SHORT = {'frame trap': 'FT', 'frame trap + DR': 'FT+DR', 'true blockstring': 'TB', 'gap 0': 'G0', 'stagger': 'St', 'throw': 'Th', 'shimmy': 'Sh',
         'other': 'other'}
EXPLOIT = {'pressed early': 'frame trap', 'moved': 'frame trap', 'no early press': 'stagger', 'delayed press': 'stagger',
           'held': 'throw', 'tech': 'shimmy'}
BEATS = {'frame trap': ('press 0-2f', 'jump', 'backdash', 'drive rush'), 'stagger': ('held', 'press 3f+'),
         'throw': ('held', 'parry'), 'shimmy': ('tech', 'press 3f+')}
STEPS = {('frame trap', 'pressed early'): ('frame trap',), ('frame trap', 'moved'): ('frame trap',),
         ('stagger', 'delayed press'): ('stagger',), ('stagger', 'held'): ('throw',), ('stagger', 'pressed early'): ('frame trap',),
         ('stagger', 'moved'): ('frame trap',), ('throw', 'held'): ('throw',), ('throw', 'tech'): ('stagger', 'shimmy'),
         ('throw', 'pressed early'): ('frame trap',), ('throw', 'moved'): ('frame trap',), ('shimmy', 'tech'): ('shimmy',),
         ('shimmy', 'held'): ('throw',)}
BANDS = ('<=1600', '1601-1799', '1800+', 'notable')
POOL = {'<=1600': ('<=1600', '1601-1799'), '1601-1799': ('<=1600', '1601-1799', '1800+'), '1800+': ('1800+', 'notable'),
        'notable': ('1800+', 'notable')}
MIN_PRIOR, MIN_TURN, MIN_PUNISH, EARLY, FLOOR = 100, 100, 20, 20, 0.10
WINDOW = (8, 1)   # after_block link: round timer in [wake-up - 8, wake-up + 1]
X = "COALESCE(s.excluded, '') = ''"


# ---------------------------------------------------------------- pure rules (the seams the tests pin)

def band(mr, notable):
    if notable: return 'notable'
    if not mr: return None
    return '<=1600' if mr <= 1600 else '1601-1799' if mr < 1800 else '1800+'


def setup_of(rows, i, kd_move=None, frame_kill=None):
    """(key, label) of the setup before rows[i]: key picks the inferred advantage, label is shown."""
    before = rows[:i]
    prev = before[-1] if before else None
    if prev and prev['move'] == 'Drive Rush' and prev['kind'] == 'approach':
        p2 = before[-2] if len(before) > 1 else None
        return 'Drive Rush', (f"{p2['move']}~Drive Rush" if p2 and p2['kind'] not in NOT_PRESS else 'Drive Rush')
    if any(r['kind'] not in NOT_PRESS for r in before):
        return 'later press', f"after {prev['move']}" if prev['kind'] not in NOT_PRESS else f"after {prev['move']} ({prev['kind']})"
    kd = (kd_move or '').replace('Cammy ', '')
    short = {'Spiral Arrow (H)': 'H arrow', 'Spiral Arrow (M)': 'M arrow', 'Spiral Arrow (L)': 'L arrow'}.get(kd, kd) or 'knockdown?'
    if any(r['kind'] == 'frame kill' and r['move'] == '5LK' for r in before):
        return '5LK frame kill', f'{short} > 5LK frame kill'
    if frame_kill == 'forward dash':
        return (f'{short} > dash' if short in ('H arrow', 'M arrow') else 'other > dash'), f'{short} > dash'
    return 'first press', short + (f" > {frame_kill.replace('Cammy ', '')}" if frame_kill else '')


def plausible(m):
    return m is not None and ADV_OK[0] <= m <= ADV_OK[1]


def possible_adv(setup_key, wiki_adv=None):
    """The setup's properly executed advantage (SETUP_ADV), else the wiki's (+1)."""
    s = SETUP_ADV.get(setup_key)
    return s[0] if s else (wiki_adv or NORMAL_ADV)


def advantage(row, setup_key):
    """(adv, source): measured when plausible (what the defender faced), else the setup's possible advantage ('likely').
    Never the measured mode: that is execution (T-121)."""
    m = row.get('measured_adv')
    if plausible(m):
        return m, 'measured'
    return possible_adv(setup_key, row.get('wiki_adv')), 'likely'


def execution_note(adv, src, setup_key, possible):
    """'late dash or 2HP: +1 measured, +3 possible' when the capture measured less than the setup's possible advantage;
    None when it was done right or the advantage is inferred (the slip isn't guessed)."""
    if src != 'measured' or adv >= possible:
        return None
    what = (SETUP_ADV.get(setup_key) or (None, 'late 2HP'))[1]
    return f'{what}: +{adv} measured, +{possible} possible'


def execution_stats(rows):
    """{setup_key: dict(possible, typical, n, right)} over rows on a SETUP_ADV setup with a measured advantage: typical =
    the most common measured value (ties: the higher), right = measured >= possible. A coaching stat, never an input."""
    by = C.defaultdict(C.Counter)
    for x in rows:
        if x['setup_key'] in SETUP_ADV and x.get('adv_src') == 'measured':
            by[x['setup_key']][x['adv']] += 1
    out = {}
    for k, c in by.items():
        p = SETUP_ADV[k][0]
        out[k] = dict(possible=p, typical=max(c, key=lambda v: (c[v], v)), n=sum(c.values()),
                      right=sum(n for v, n in c.items() if v >= p))
    return out


def gap_of(nx, adv):
    """(gap, measured) of the follow-up nx after a blocked press at advantage adv: the frames the defender is free before
    nx is active = nx's first active frame - the defender's first free frame. Stored gap + 3 when the capture measured it
    (nx pressed on or after the defender's first free frame: oki_strings.gap is counted against a 4f button, active 3
    frames after the free frame); else startup - 1 - adv, exact when nx was pressed on the attacker's first free frame
    (T-115 capture check, 2026-12-17: 250 of 252 buffered follow-ups exact, 74 of 75 late ones stored gap + 3 exact)."""
    if nx.get('gap') is not None:
        return nx['gap'] + 3, True
    return (nx.get('startup') or STARTUP.get(nx['move'], 10)) - 1 - adv, False


def is_chain(prev, nx):
    """A light chained from a light (shog, 2026-12-17): always a frame trap, whatever the gap. The analyzer has no chain
    flag, so a chain is a light pressed before the defender left blockstun ('blockstring') right after a blocked light
    (the window lights chain in). Buttons cancelled into specials can frame trap too: v2."""
    return bool(LIGHT.match(prev.get('move') or '') and LIGHT.match(nx.get('move') or '') and prev.get('result') == 'blocked'
                and nx.get('kind') == 'blockstring')


def classify(rows, i, adv, adv_src='measured'):
    """(option, label, gap) of the follow-up after the blocked 2HP rows[i]. A tight frame-trap button (or 2MP~DRC) whose
    gap is below 0 is a true blockstring (it connects while the defender is still in blockstun; shog's T4), a gap of 0 is
    its own class 'gap 0' (it connects on the defender's first free frame; shog's T9), 1 or more a frame trap."""
    r = rows[i]
    nx = rows[i + 1] if i + 1 < len(rows) else None
    if r.get('follow') == 'shimmy':
        return 'shimmy', 'shimmy', None
    if nx is None:
        return 'other', r.get('follow') or 'nothing', None
    mv = nx['move'] or ''
    if mv.startswith('Throw'):
        return 'throw', 'throw', None
    gap, sure = gap_of(nx, adv) if mv in FRAME_TRAP + (MOVE,) else (None, False)
    gtxt = f"gap {gap}f" + ('' if sure or adv_src == 'measured' else '?')
    if mv == MOVE:
        return 'stagger', f'2HP ({gtxt})', gap
    drc = mv == '2MP' and i + 2 < len(rows) and rows[i + 2]['move'] == 'Drive Rush' and rows[i + 2]['kind'] == 'approach'
    if drc or (mv in FRAME_TRAP and nx['kind'] in ('blockstring', 'frame trap')):
        lab = f"{'2MP~DRC' if drc else mv} ({gtxt})"
        if is_chain(r, nx):
            return 'frame trap', f'{mv} (chain)', gap
        if gap < 0:
            return 'true blockstring', lab, gap
        if gap == 0:
            return 'gap 0', lab, gap
        return ('frame trap + DR' if drc else 'frame trap'), lab, gap
    if nx['kind'] == 'gapped':   # by kind, not gap (shog's ruling): a late button is not the frame trap
        return 'other', f"{mv} (gapped" + (f", {gtxt})" if gap is not None else ')'), gap
    if mv == 'Drive Rush' and nx['kind'] == 'approach':
        return 'other', 'raw Drive Rush', None
    return 'other', mv, None


def shown_of(option, row, nx):
    """What the follow-up's result showed about the defender (None: nothing to read)."""
    if option == 'shimmy':
        return 'tech' if row.get('end_reason') == 'shimmy hit' else 'held'
    if option == 'other' or option in NO_READ or nx is None:   # true blockstring / gap 0: nothing to read (shog's T4 / T9)
        return None
    res, hk, ft = nx['result'], nx.get('hit_kind') or '', option.startswith('frame trap')
    if res == 'got hit': return 'pressed early'
    if res == 'whiff': return 'moved'
    if option == 'throw': return {'throw': 'held', 'teched': 'tech'}.get(res)
    if res == 'hit': return ('pressed early' if ft else 'delayed press') if 'counter' in hk else 'moved'
    if res == 'blocked': return 'no early press' if ft else 'held'
    return None


def step_pick(hist):
    """(pick options, reason, updated) from this opponent's earlier (option, shown) pairs in the set."""
    hist = [(('frame trap' if o.startswith('frame trap') else o), s) for o, s in hist if o != 'other' and s]
    if not hist:
        return ('frame trap',), 'first 2HP', False
    last3 = [s for _, s in hist[-3:]]
    for s in reversed(last3):
        if last3.count(s) >= 2:
            return (EXPLOIT[s],), f'{s} shown {last3.count(s)} of the last {len(last3)}', True
    o, s = hist[-1]
    if (o, s) == ('frame trap', 'no early press'):
        if any(x == 'pressed early' for _, x in hist[:-1]):
            return ('throw',), 'frame trap blocked after early presses', False
        return ('stagger',), 'after frame trap -> no early press', False
    return STEPS.get((o, s), ('frame trap',)), f'after {o} -> {s}', False


def mix(pick, prior_share, updated=False, risky=False):
    """{option: share} over OPTIONS and the final pick."""
    w = 0.6 if updated else 0.5
    score = {o: sum(prior_share.get(x, 0) for x in BEATS[o]) for o in OPTIONS}
    tot = sum(score.values())
    m = {o: (1 - w) * (score[o] / tot if tot else 1 / len(OPTIONS)) for o in OPTIONS}
    for o in pick:
        m[o] += w / len(pick)
    if risky:
        for o in ('throw', 'stagger'):
            if m[o] > FLOOR:
                m['frame trap'] += m[o] - FLOOR; m[o] = FLOOR
        if any(o in ('throw', 'stagger') for o in pick):
            pick = tuple(o for o in pick if o not in ('throw', 'stagger')) or ('frame trap',)
    return m, pick


def followed(option, pick):
    if option == 'other' or option in NO_READ: return False   # not one of the flow's options
    return ('frame trap' if option.startswith('frame trap') else option) in pick


def end_state(last, knockdown):
    """('kd for' | 'turn for' | 'kd against' | 'turn against' | 'neutral') from the string's last row."""
    res, why = last['result'], last.get('end_reason')
    if res == 'throw' or res == 'hit' or why == 'shimmy hit':
        kd = knockdown if knockdown is not None else res == 'throw'
        return 'kd for' if kd else 'turn for'
    if res == 'got hit':
        return 'kd against' if knockdown else 'turn against'
    if res == 'whiff' or why in ('not plus', '3 lights'):
        return 'turn against'
    return 'neutral'


def drive_bars(rows, i):
    """Drive bars spent after rows[i] in the string, where known: a Drive Rush cancelled from a press 3 (2MP~DRC), a raw one
    1 (after a whiff, an approach, or a 2HP, which can't be cancelled: Drive Parry > Drive Rush)."""
    n = 0
    for k in range(i + 1, len(rows)):
        if rows[k]['move'] == 'Drive Rush' and rows[k]['kind'] == 'approach':
            p = rows[k - 1]
            n += 3 if p['kind'] not in NOT_PRESS and p['result'] in ('blocked', 'hit') and p['move'] not in NO_CANCEL else 1
    return n


def ab_class(action, frames_until, continued):
    if action == 'press': return 'press 0-2f' if (frames_until or 0) <= 2 else 'press 3f+'
    if action == 'throw tech': return 'tech'
    if action == 'held': return 'no early press shown' if continued else 'held'
    return action


# ---------------------------------------------------------------- the data (all read-only)

def _cal_val(cal, part, char):
    blk = cal.get(part) or {}
    c = (blk.get('chars') or {}).get(char) or {}
    if c.get('value') is not None and c.get('source', 'char') == 'char': return c['value']
    return (blk.get('pooled') or {}).get('value') or 0


def turn_values(con, min_n=MIN_TURN):
    """{char: (value, n, source)}: the turn value, '_pooled' for every character. A turn = a pressure string whose opener
    (its first row that isn't an approach) was blocked at even or better (block advantage measured, else the wiki's; a
    measured value below -10 is a mismeasure): the attacker had the turn. Its value = the string's net damage (dealt -
    taken). Openers at minus are left out: a blocked -12 special starts a 'string' that is really the defender's punish."""
    from .tickthrow import block_adv
    strings = C.defaultdict(list)
    for ch, k1, k2, k3, k4, kind, madv, wadv, d in con.execute(f"""
            SELECT {GC('p.attacker_id')}, p.set_key, p.replay_id,
                   p.attacker_id, p.string_no, p.kind, p.measured_adv, p.wiki_adv, p.damage
            FROM pressure_strings p JOIN sets s ON s.set_key = p.set_key LEFT JOIN games g ON g.replay_id = p.replay_id WHERE {X}
            ORDER BY p.set_key, p.replay_id, p.attacker_id, p.string_no, p.idx"""):
        strings[(k1, k2, k3, k4)].append((ch, kind, block_adv(madv, wadv), d or 0))
    by = C.defaultdict(list)
    for rs in strings.values():
        op = next((r for r in rs if r[1] != 'approach'), None)
        if op is None or op[2] is None or op[2] < 0:
            continue
        d = sum(r[3] for r in rs)
        by[rs[0][0]].append(d); by['_pooled'].append(d)
    pooled = (round(S.mean(by['_pooled'])) if by['_pooled'] else 0, len(by['_pooled']), 'pooled')
    out = {'_pooled': pooled}
    for ch, xs in by.items():
        if ch and ch != '_pooled':
            out[ch] = (round(S.mean(xs)), len(xs), 'char') if len(xs) >= min_n else (pooled[0], len(xs), 'pooled')
    return out


def punish_values(con, victim=CHAR, min_n=MIN_PUNISH):
    """{attacker char: average punish counter damage on `victim`}, '_pooled' for all; characters under min_n use it."""
    by = C.defaultdict(list)
    for ch, d in con.execute("SELECT attacker_char, damage FROM hits WHERE victim_char = ? AND hit_kind = 'punish counter'", (victim,)):
        by[ch].append(d or 0); by['_pooled'].append(d or 0)
    pooled = round(S.mean(by['_pooled'])) if by['_pooled'] else None
    return {ch: (round(S.mean(xs)) if len(xs) >= min_n else pooled) for ch, xs in by.items()} | {'_pooled': pooled}


def priors(con, char=CHAR, min_n=MIN_PRIOR):
    """{band or None: dict(share, n, bands, source)}: defenders' responses after blocking `char`'s 2HP while free."""
    notable = {p for (p,) in con.execute("SELECT player_id FROM player_flags WHERE flag = 'notable'")}
    cells = {'2HP': C.defaultdict(C.Counter), 'all': C.defaultdict(C.Counter)}
    for mv, act, fu, dfn, mr in con.execute(f"""
            SELECT a.move, a.action, a.frames_until, a.defender_id,
                   CASE WHEN a.defender_id = s.focus_player_id THEN s.focus_mr_start ELSE s.opp_mr_start END
            FROM after_block a JOIN sets s ON s.set_key = a.set_key LEFT JOIN games g ON g.replay_id = a.replay_id
            WHERE {X} AND a.attacker_continued = 0
              AND {GC('a.attacker_id')} = ?""", (char,)):
        b = band(mr, dfn in notable)
        cl = ab_class(act, fu, 0)
        cells['all'][b][cl] += 1
        if mv == MOVE: cells['2HP'][b][cl] += 1

    def pooled(kind, bands):
        c = C.Counter()
        for b in bands: c.update(cells[kind].get(b, {}))
        return c
    out = {}
    for b in BANDS + (None,):
        tries = ([(b,)] if b else []) + ([POOL[b]] if b else []) + [BANDS + (None,)]
        for bs in tries:
            c = pooled('2HP', bs)
            if sum(c.values()) >= min_n: src = 'blocked 2HP'; break
        else:
            bs = (b,) if b else BANDS + (None,)
            c, src = pooled('all', bs), 'all blocked moves'
            if not sum(c.values()): c, src = pooled('2HP', BANDS + (None,)), 'blocked 2HP'
        n = sum(c.values())
        out[b] = dict(share={k: v / n for k, v in c.items()} if n else {}, n=n, bands=[x or 'MR unknown' for x in bs], source=src)
    return out


def _strings(con, char):
    """{(set_key, replay_id, attacker_id, string_no): [row dicts]} for every oki string of a `char` attacker, plus set info."""
    strings = C.defaultdict(list)
    for r in con.execute(f"""
            SELECT o.set_key, o.replay_id, o.round, o.round_timer, o.attacker_id, o.defender_id, o.string_no, o.idx, o.move, o.startup,
                   o.wiki_adv, o.measured_adv, o.kind, o.gap, o.result, o.hit_kind, o.damage, o.end_reason, o.follow, g.game_no,
                   {GC('o.defender_id')},
                   CASE WHEN o.defender_id = s.focus_player_id THEN s.focus_mr_start ELSE s.opp_mr_start END
            FROM oki_strings o JOIN sets s ON s.set_key = o.set_key LEFT JOIN games g ON g.replay_id = o.replay_id
            WHERE {X} AND {GC('o.attacker_id')} = ?
            ORDER BY o.set_key, o.replay_id, o.attacker_id, o.string_no, o.idx""", (char,)):
        d = dict(zip(('set_key', 'replay_id', 'round', 'round_timer', 'attacker_id', 'defender_id', 'string_no', 'idx', 'move', 'startup',
                      'wiki_adv', 'measured_adv', 'kind', 'gap', 'result', 'hit_kind', 'damage', 'end_reason', 'follow', 'game_no',
                      'def_char', 'def_mr'), r))
        d['move'] = d['move'] or ''
        strings[(d['set_key'], d['replay_id'], d['attacker_id'], d['string_no'])].append(d)
    return {k: v for k, v in strings.items() if any(r['move'] == MOVE and r['result'] == 'blocked' for r in v)}


def build(con, char=CHAR, cal=None):
    """Every blocked oki 2HP of a `char` attacker with its setup, advantage, choice, shown response, after_block response,
    life state and EV, the flow's pick / mix / followed per set and attacker; and the context the numbers came from."""
    if cal is None:
        from . import reversal
        cal = reversal.load_calibration()
    strings = _strings(con, char)
    replays = {k[1] for k in strings}
    wake = {}
    for rid, no, att, frame, hp in con.execute('SELECT replay_id, string_no, attacker_id, frame, att_hp FROM wake_ups WHERE string_no IS NOT NULL'):
        if rid in replays: wake[(rid, no, att)] = (frame, hp)
    kds = {}
    for rid, wf, att, mv, fk in con.execute('SELECT replay_id, wake_frame, attacker_id, kd_move, frame_kill FROM knockdowns WHERE wake_frame IS NOT NULL'):
        if rid in replays: kds[(rid, wf, att)] = (mv, fk)
    hits = C.defaultdict(list)
    for rid, rd, t, a, v, d, kd in con.execute('SELECT replay_id, round, round_timer, attacker_id, victim_id, damage, knockdown FROM hits'):
        if rid in replays: hits[(rid, rd)].append((t, a, v, d, kd))
    ab = C.defaultdict(list)
    for rid, rd, t, a, dfn, act, fu, cont, res in con.execute(
            "SELECT replay_id, round, round_timer, attacker_id, defender_id, action, frames_until, attacker_continued, result FROM after_block WHERE move = ?", (MOVE,)):
        if rid in replays: ab[(rid, rd, a, dfn)].append((t, act, fu, cont, res))
    notable = {p for (p,) in con.execute("SELECT player_id FROM player_flags WHERE flag = 'notable'")}
    ctx = dict(turn=turn_values(con), punish=punish_values(con, char), prior=priors(con, char),
               kv={}, drive_bar=_cal_val(cal, 'drive_bar', char))
    tv = lambda ch: ctx['turn'].get(ch, ctx['turn']['_pooled'])[0]
    kv = lambda ch: ctx['kv'].setdefault(ch, _cal_val(cal, 'oki_value', ch))

    rows = []
    for (sk, rid, att, no), rs in strings.items():
        w = wake.get((rid, no, att))
        kd_move, fk = kds.get((rid, w[0], att), (None, None)) if w else (None, None)
        n2hp = sum(r['move'] == MOVE and r['result'] == 'blocked' for r in rs)
        last = rs[-1]
        kd = None
        if last['result'] in ('hit', 'throw', 'got hit') or last.get('end_reason') == 'shimmy hit':
            who = att if (last['damage'] or 0) >= 0 else last['defender_id']
            m = [h for h in hits.get((rid, last['round']), []) if h[1] == who and h[3] == abs(last['damage'] or 0)
                 and h[0] is not None and last['round_timer'] - 12 <= h[0] <= last['round_timer'] + 1]
            if m: kd = bool(max(m)[4])
        state = end_state(last, kd)
        endv = {'kd for': kv(char), 'turn for': tv(char), 'kd against': -kv(last['def_char']),
                'turn against': -tv(last['def_char']), 'neutral': 0}[state]
        for i, r in enumerate(rs):
            if r['move'] != MOVE or r['result'] != 'blocked':
                continue
            skey, slabel = setup_of(rs, i, kd_move, fk)
            nx = rs[i + 1] if i + 1 < len(rs) else None
            link = None
            if n2hp == 1:
                t = r['round_timer']
                m = [x for x in ab.get((rid, r['round'], att, r['defender_id']), []) if x[0] is not None and t - WINDOW[0] <= x[0] <= t + WINDOW[1]]
                if len(m) == 1:
                    _, act, fu, cont, res = m[0]
                    link = dict(cls=ab_class(act, fu, cont), action=act, frames_until=fu, continued=cont, result=res)
            net = sum(x['damage'] or 0 for x in rs[i:])
            bars = drive_bars(rs, i)
            rows.append(dict(set_key=sk, replay_id=rid, game_no=r['game_no'], round=r['round'], round_timer=r['round_timer'],
                             attacker_id=att, defender_id=r['defender_id'], def_char=r['def_char'],
                             def_band=band(r['def_mr'], r['defender_id'] in notable), string_no=no, idx=r['idx'],
                             setup_key=skey, setup=slabel, measured_adv=r['measured_adv'], wiki_adv=r['wiki_adv'],
                             _rows=rs, _i=i, nx=nx, att_hp=w[1] if w else None, link=link, net=net, end=state,
                             end_value=endv, bars=bars, ev=net + endv - bars * ctx['drive_bar']))
    for x in rows:
        x['adv'], x['adv_src'] = advantage(x, x['setup_key'])   # measured, else the properly executed value (T-121)
        x['possible'] = possible_adv(x['setup_key'], x['wiki_adv'])
        x['exec_note'] = execution_note(x['adv'], x['adv_src'], x['setup_key'], x['possible'])
        x['option'], x['choice'], x['gap'] = classify(x['_rows'], x['_i'], x['adv'], x['adv_src'])
        x['shown'] = shown_of(x['option'], x['_rows'][x['_i']], x['nx'])
        x['result'] = _result_text(x)
        punish = ctx['punish'].get(x['def_char'], ctx['punish'].get('_pooled'))
        x['risky'] = bool(x['att_hp'] is not None and punish and x['att_hp'] <= punish)
    ctx['execution'] = execution_stats(rows)   # typical execution per setup, every Cammy: a coaching stat only
    _flow(rows, ctx)
    for x in rows:
        del x['_rows'], x['_i'], x['nx']
    return rows, ctx


def _result_text(x):
    nx = x['nx']; r = x['_rows'][x['_i']]
    if x['option'] == 'shimmy':
        head = f"shimmy hit {r['damage']}" if r.get('end_reason') == 'shimmy hit' else 'shimmy, nothing'
    elif nx is None:
        head = 'no follow-up'
    else:
        head = nx['result'] + (f" {nx['damage']}" if nx['damage'] else '')
    return head + {'kd for': ', KD', 'turn for': ', turn kept', 'kd against': ', KD against', 'turn against': ', their turn', 'neutral': ''}[x['end']]


def _order(x):
    return (x['set_key'], x['attacker_id'], x['game_no'] or 0, x['round'] or 0, -(x['round_timer'] or 0), x['string_no'] or 0, x['idx'] or 0)


def _flow(rows, ctx):
    rows.sort(key=_order)
    hist = C.defaultdict(list)
    for x in rows:
        h = hist[(x['set_key'], x['attacker_id'])]
        pick, reason, updated = step_pick(h)
        pr = ctx['prior'].get(x['def_band']) or ctx['prior'][None]
        m, pick2 = mix(pick, pr['share'], updated, x['risky'])
        if pick2 != pick: reason += '; risky by life state'
        x.update(pick=pick2, reason=reason, updated=updated, mix=m, followed=followed(x['option'], pick2))
        h.append((x['option'], x['shown']))


# ---------------------------------------------------------------- reports

def _sets(con, set_key=None, player=None, since=None, everyone=False):
    """(rows filter, title): which 2HPs the report covers."""
    from . import focus as FO
    if everyone:
        return (lambda x: True), f'every {CHAR}'
    if set_key:
        keys = [r[0] for r in con.execute('SELECT set_key FROM sets WHERE set_key LIKE ?', (set_key + '%',))]
        if len(keys) != 1:
            raise SystemExit(f'2hp-flow: {len(keys)} sets match {set_key!r}')
        k = keys[0]
        fp, op, fc, oc = con.execute('SELECT focus_player_id, opp_player_id, focus_char, opp_char FROM sets WHERE set_key = ?', (k,)).fetchone()
        from .chars import per_set
        played = per_set(con, [k])   # a player who played CHAR in any game of the set (T-152), else the set's character
        cam = [p for p, c in ((fp, fc), (op, oc)) if CHAR in ([x for x in played.get((k, p), []) if x] or [c])]
        if player is not None:
            pid = FO.resolve_player(con, player)
            cam = [p for p in cam if p == pid]
        elif len(cam) > 1:
            me = FO.resolve_player(con, None)
            cam = [me] if me in cam else cam[:1]
        if not cam:
            return None, f'set {k}: no {CHAR} player' + (f' {player}' if player else '')
        return (lambda x: x['set_key'] == k and x['attacker_id'] == cam[0]), f"{_name(con, cam[0])}, set {k}"
    pid = FO.resolve_player(con, player)
    if pid is None:
        raise SystemExit(f'2hp-flow: player {player!r} not found')
    ss = FO.sets_for(con, pid, CHAR)
    if not ss:
        return None, f'{_name(con, pid)}: no {CHAR} sets'
    since = since or ss[-1]['date']
    keys = {s['set_key'] for s in ss if s['date'] >= since}
    return (lambda x: x['set_key'] in keys and x['attacker_id'] == pid), f"{_name(con, pid)} on {CHAR}, since {since} ({len(keys)} sets)"


def _name(con, pid):
    return (con.execute('SELECT name FROM players WHERE player_id = ?', (pid,)).fetchone() or [pid])[0]


def report(con, set_key=None, player=None, since=None, everyone=False, cal=None):
    """dict(title, rows, ctx, ...) for text() / --json. rows = the covered 2HPs; ctx['all'] = every Cammy's rows (EV base)."""
    keep, title = _sets(con, set_key, player, since, everyone)
    if keep is None:
        return dict(title=title, rows=[], none=True)
    rows, ctx = build(con, CHAR, cal)
    at = {k: (d or '', t or '') for k, d, t in con.execute('SELECT s.set_key, s.played_date, MIN(g.played_time) FROM sets s JOIN games g USING (set_key) GROUP BY s.set_key')}
    mine = sorted((x for x in rows if keep(x)), key=lambda x: (at.get(x['set_key'], ('', '')), _order(x)))
    names = {p: n for p, n in con.execute('SELECT player_id, name FROM players')}
    for x in mine: x['opponent'] = names.get(x['defender_id'], '?')
    return dict(title=title, rows=mine, all=rows, ctx=ctx, everyone=everyone)


def _ev_table(rows):
    t = C.defaultdict(list)
    for x in rows:
        t[(_adv_bucket(x['adv']), x['option'])].append(x['ev'])
    return t


def _adv_bucket(a):
    return f'+{a}' if a <= 4 else '+5..8'


def _fmt(v):
    return f'{v:+.0f}'


def _cols(head, rows, right=()):
    w = [max(len(str(r[i])) for r in [head] + rows) for i in range(len(head))]
    line = lambda r: '  '.join(str(c).rjust(w[i]) if i in right else str(c).ljust(w[i]) for i, c in enumerate(r)).rstrip()
    return [line(head), line(['-' * x for x in w])] + [line(r) for r in rows]


def execution_text(rows, base, everyone=False):
    """The summary's setup execution lines: per SETUP_ADV setup the possible advantage, the typical execution over every
    Cammy (base = execution_stats of all rows) and done right N of M, these rows' count beside it; then the execution line:
    how many of these rows' measured 2HPs after a timed setup lost frames."""
    mine = execution_stats(rows)
    out = [f'Setup execution (possible = properly executed; typical = most common measured, every {CHAR}; '
           'done right = measured >= possible)']
    for k in SETUP_ADV:
        b = base.get(k)
        if not b:
            continue
        m = mine.get(k)
        line = f"  {k}: possible +{b['possible']}, typical +{b['typical']} ({b['n']} measured), done right {b['right']} of {b['n']}"
        if not everyone:
            line += f"; these: done right {m['right']} of {m['n']}" if m else '; these: none measured'
        out.append(line)
    if len(out) == 1:
        out.append('  no measured 2HP after a timed setup')
    n = sum(s['n'] for s in mine.values())
    lost = sum(s['n'] - s['right'] for s in mine.values())
    parts = ', '.join(f"{k} {mine[k]['n'] - mine[k]['right']} of {mine[k]['n']}" for k in SETUP_ADV if k in mine)
    out.append(f"  Execution: {lost} of {n} measured 2HPs after a timed setup lost frames" + (f" ({parts})" if parts else '')
               + '; inferred rows (?) carry the possible value, the slip isn\'t guessed')
    return out


def _mixcell(m, pick):
    return '/'.join(f"{round(100 * m[o])}" for o in OPTIONS) + ' > ' + '|'.join(SHORT[o] for o in pick)


def text(rep, table=None):
    if rep.get('none'):
        return f"2HP flow: {rep['title']} (no 2HP flow section)"
    rows, ctx = rep['rows'], rep['ctx']
    table = (not rep.get('everyone')) if table is None else table
    out = [f"2HP flow: {rep['title']}: {len(rows)} blocked oki 2HP (read-only v1, T-115)"]
    if not rows:
        return '\n'.join(out + ['  no blocked oki 2HP'])
    meas = sum(x['adv_src'] == 'measured' for x in rows)
    linked = sum(x['link'] is not None for x in rows)
    out.append(f"  Advantage measured {meas}, inferred from the setup {len(rows) - meas} (its properly executed value, \"likely\", marked ?). "
               f"Defender response linked (after_block, unambiguous only) {linked} of {len(rows)} ({100 * linked / len(rows):.0f}%).")
    by_opp = C.OrderedDict()
    for x in rows: by_opp.setdefault((x['set_key'], x['defender_id']), []).append(x)
    if table:
        for (sk, _), xs in by_opp.items():
            x0 = xs[0]; pr = ctx['prior'].get(x0['def_band']) or ctx['prior'][None]
            share = ', '.join(f"{k} {100 * v:.0f}%" for k, v in sorted(pr['share'].items(), key=lambda kv: -kv[1]) if v >= 0.01)
            out += ['', f"vs {x0['opponent']} ({x0['def_char']}, {x0['def_band'] or 'MR unknown'}), set {sk}",
                    f"  prior ({pr['source']}, {' + '.join(pr['bands'])}, n {pr['n']}): {share}"]
            body = []
            notes = any(x['exec_note'] for x in xs)
            for x in xs:
                adv = f"+{x['adv']}" + ('' if x['adv_src'] == 'measured' else '?')
                resp = x['link']['cls'] + (f", {x['link']['result']}" if x['link'].get('result') else '') if x['link'] else '-'
                body.append([f"G{x['game_no'] or '?'} R{x['round']} @{x['round_timer']}", x['setup'], adv,
                             f"{SHORT[x['option']]} {x['choice']}".strip(), resp, x['result'], _fmt(x['ev']),
                             _mixcell(x['mix'], x['pick']) + (' (risky by life state)' if x['risky'] else ''),
                             'yes' if x['followed'] else 'no'] + ([x['exec_note'] or ''] if notes else []))
            out += ['  ' + l for l in _cols(['Time', 'Setup', 'Adv', 'Choice', 'Defender response', 'Result', 'EV',
                                             'Mix FT/St/Th/Sh > pick', 'Flow'] + (['Execution'] if notes else []), body, right=(2, 6))]
    # the session's mix against the model's, per opponent
    out += ['', 'Mix: chosen vs the model (mean of the rows\' mixes); shown = what the follow-ups showed; linked = after_block']
    groups = by_opp.items() if not rep.get('everyone') else [(('all', None), rows)]
    for (sk, _), xs in groups:
        n = len(xs); ch = C.Counter(x['option'] for x in xs)
        model = {o: sum(x['mix'][o] for x in xs) / n for o in OPTIONS}
        ft = ch['frame trap'] + ch['frame trap + DR']
        parts = [f"FT {100 * ft / n:.0f}% (model {100 * model['frame trap']:.0f}%)" + (f" incl. FT+DR {ch['frame trap + DR']}" if ch['frame trap + DR'] else '')]
        parts += [f"{SHORT[o]} {100 * ch[o] / n:.0f}% ({100 * model[o]:.0f}%)" for o in OPTIONS[1:]]
        parts += [f"{o} {100 * ch[o] / n:.0f}%" for o in NO_READ if ch[o]]
        if ch['other']: parts.append(f"other {100 * ch['other'] / n:.0f}%")
        who = 'all' if sk == 'all' else xs[0]['opponent']
        shown = C.Counter(x['shown'] for x in xs if x['shown'])
        link = C.Counter(x['link']['cls'] for x in xs if x['link'])
        out.append(f"  {who} ({n}): " + ', '.join(parts) + f"; followed the flow {sum(x['followed'] for x in xs)} of {n}")
        out.append('    shown: ' + (', '.join(f'{k} {v}' for k, v in shown.most_common()) or '-')
                   + ' | linked: ' + (', '.join(f'{k} {v}' for k, v in link.most_common()) or '-'))
    out += ['', *execution_text(rows, ctx['execution'], everyone=rep.get('everyone'))]
    # option EVs by advantage
    mine, base = _ev_table(rows), _ev_table(rep['all'])
    cell = lambda xs: (f"{len(xs)}", _fmt(S.mean(xs)) + (' early read' if len(xs) < EARLY else '')) if xs else ('0', '-')
    order = lambda k: (k[0], list(SHORT).index(k[1]))
    if rep.get('everyone'):
        body = [[k[0], k[1], *cell(base[k])] for k in sorted(base, key=order)]
        head = ['Adv', 'Option', f'n all {CHAR}', f'EV all {CHAR}']
    else:
        body = [[k[0], k[1], *cell(mine.get(k, [])), *cell(base.get(k, []))] for k in sorted(set(mine) | set(base), key=order)
                if mine.get(k) or len(base.get(k, [])) >= EARLY]
        head = ['Adv', 'Option', 'n', 'EV (these)', f'n all {CHAR}', f'EV all {CHAR}']
    out += ['', f'Option EV by advantage (damage-equivalent; under {EARLY} cases = early read)']
    out += ['  ' + l for l in _cols(head, body, right=tuple(range(2, len(head))))]
    # misses
    miss = C.Counter(); tot = C.Counter()
    for x in rows:
        k = ('|'.join(x['pick']), x['reason'])
        tot[k] += 1
        if not x['followed']: miss[(k, x['option'])] += 1
    lines = [f"  {o} {c} of {tot[k]} when the flow said {k[0]} ({k[1]})" for (k, o), c in miss.most_common(8)]
    out += ['', 'Misses (choices off the flow, most common first)'] + (lines or ['  none'])
    risky = [x for x in rows if x['risky']]
    if risky:
        out.append(f"  risky by life state: {len(risky)} (chose " + ', '.join(f'{SHORT[o]} {c}' for o, c in C.Counter(x['option'] for x in risky).most_common()) + ')')
    t = ctx['turn']; tc = t.get(CHAR, t['_pooled'])
    out += ['', f"EV = net damage from the 2HP to the end of the string + the end (knockdown value, turn value; neutral 0) - Drive bars x {ctx['drive_bar']}. "
                f"Turn value = mean net damage of a pressure string opened at even or better ({CHAR} {tc[0]}, n {tc[1]}; pooled {t['_pooled'][0]}). "
                f"Knockdown value = reversal_calibration oki_value ({CHAR} {ctx['kv'].get(CHAR, '?')}). "
                "Approximate: the spec's frame-exact window is v2. Tracked focus items oki_2hp_turn_kept and throw_after_2hp still apply (cli.py focus --set)."]
    return '\n'.join(out)


def as_json(rep):
    keep = ('set_key', 'replay_id', 'game_no', 'round', 'round_timer', 'opponent', 'def_char', 'def_band', 'setup', 'adv', 'adv_src',
            'possible', 'exec_note', 'option', 'choice', 'gap', 'shown', 'link', 'result', 'net', 'end', 'end_value', 'bars', 'ev', 'mix', 'pick', 'reason',
            'updated', 'risky', 'att_hp', 'followed')
    if rep.get('none'): return dict(title=rep['title'], rows=[])
    c = rep['ctx']
    return dict(title=rep['title'], rows=[{k: x.get(k) for k in keep} for x in rep['rows']],
                context=dict(turn=c['turn'], punish=c['punish'], prior={str(k): v for k, v in c['prior'].items()}, kv=c['kv'],
                             drive_bar=c['drive_bar'], setup_adv={k: v[0] for k, v in SETUP_ADV.items()},
                             execution=c['execution']))


def main(argv):
    """py tools\\cli.py focus 2hp-flow SET_KEY | --player CFN|NAME [--since DATE] | --all  [--json] [--no-table]"""
    import argparse, json
    from . import store
    ap = argparse.ArgumentParser(prog='cli.py focus 2hp-flow')
    ap.add_argument('set_key', nargs='?'); ap.add_argument('--player'); ap.add_argument('--since')
    ap.add_argument('--all', action='store_true', help=f'every {CHAR} player: the summary, no per-2HP table')
    ap.add_argument('--json', action='store_true'); ap.add_argument('--no-table', action='store_true')
    a = ap.parse_args(argv)
    con = store.connect(readonly=True)
    try:
        rep = report(con, a.set_key, a.player, a.since, a.all)
        print(json.dumps(as_json(rep), indent=1, ensure_ascii=False, default=str) if a.json else text(rep, False if a.no_table else None))
    finally:
        con.close()
