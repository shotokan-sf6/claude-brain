r"""The defender's fastest usable wake-up reversal against an oki jump (T-164, 2026-12-21; grill notes Q2-Q4 on T-163).

The coaching rule (2026-12-21, the coaching skill): magic number = the jumper's standard safe-jump number - (the defender's
fastest usable reversal startup - 5). The standard numbers (safejump.SJ_NEED: 42; Chun-Li 46, Zangief 43, A.K.I. 44)
assume a 5-frame reversal: a light DP, invincible to airborne attacks from frame 1 (Ryu, Ken, Cammy, Luke, ...). So Ed
(light Psycho Uppercut / SA3, 10f) makes a +42 jumper safe from +37, and Lily with a Condor Wind stock (enhanced light
Tomahawk Buster, 4f) needs +43.

The table, per character, from frame_data\<char>.json `invuln_moves` (the wiki's invincibility notes, shotokan/invuln.py):
every move that beats an air attack from frame 1.
  kind      invincible  fully or strike invincible from frame 1
            anti-air    invincible to airborne attacks from frame 1 (the light DPs the standard numbers assume)
            armor       armor from frame 1 with startup <= ARMOR_MAX (E. Honda's OD Sumo Headbutt, 9f): it armors through a
                        safe jump, so the knockdown is flagged 'safe jump beaten by armor' instead of safe
  res       free; od (2+ Drive bars and not burnt out); SA1 / SA2 / SA3 (1 / 2 / 3 super bars); stock (Lily's enhanced
            Tomahawk Buster: a Condor Wind stock)
  startup   the wiki startup as a number: '5+2' -> 7 (frames before + after the super freeze), '20(18)' -> 20
Left out: Drive Impact and Drive Reversal (not wake-up reversals against a jump-in), Critical Art (SA3's startup, needing low
health too), air, hold, charged, counter follow-up and Shin (boss) versions, stock variants with the plain move's startup,
Rashid's Wind OD Spinning Mixer (Rashid's wind isn't read from the capture), command-grab supers (GRABS: they can't take an
airborne jumper), counters (COUNTER_CMN: JP OD Amnesia, Ingrid Sun Veil; a question for the coaching side, see
work\t163-t164\after.md), moves without a startup, and moves whose invincibility ends before their first active frame.

Usable at the wake-up (Q3): a super only with its bars, an OD reversal only with 2+ Drive bars and not burnt out, Lily's
enhanced Tomahawk Buster only with a stock; otherwise the fastest free one. With nothing usable (no free reversal and no
resources, e.g. E. Honda burnt out with no super) the knockdown keeps the standard number (NO_REVERSAL: a question for the
coaching side). Resources unknown (rows stored before T-164): free reversals only.

Lily's stock (Q2): the capture has no stock counter (buff stays 0), so it is counted from her actions (lily_stocks): a
Condor Wind adds 1 (OD 2), every Wind-powered special (an action named *_Wind*_START) takes 1, at most 3, carried across
the game's rounds (not yet checked in training mode: a reversal that rests on the counted stock alone reads
'... (likely: stock counted from her actions)' in rev_move, so Lily's stocked numbers are marked likely). Checked on
the 2026-12-21 captures: 64 of 1,709 Wind specials (3.7%) started with no counted stock (per-round resets: 83; no cap: 52). A wake-up Wind Tomahawk Buster always counts as a stock.

  startup_of(text)                          the wiki startup as a number, or None
  entries(char)                             the character's table rows (dicts: move, kind, res, startup, inv)
  usable(char, drive, burnout, super_, stock, def_move)   {'move', 'startup', 'res', 'armor'} at one wake-up
  magic(need, startup)                      need - (startup - 5); need when startup is None
  lily_stocks(frames, side, raw)            Lily's counted Condor Wind stocks at every frame index
  table_text(char=None)                     the table for `cli.py safejump reversals [--char C]`
"""
import functools, json, os, re

from . import invuln as INV

STANDARD = 5              # the reversal startup the standard safe-jump numbers assume (a light DP)
ARMOR_MAX = 10            # an armored reversal faster than this beats a safe jump (E. Honda OD Sumo Headbutt, 9f)
OD_DRIVE = 20000          # Drive an OD move costs (2 bars; 10,000 a bar)
BAR = 10000               # one super bar
SUPER_BARS = {'SA1': 1, 'SA2': 2, 'SA3': 3}
NO_REVERSAL = 'standard'  # nothing usable: keep the jumper's standard number (the alternative, every meaty jump safe, is a question)
LILY_CAP = 3              # Condor Wind stocks Lily can hold (counted, see the docstring)
LILY_MERGE = 40           # frames: Condor Wind START > START_OD > L_START parts within this are one use
WIND_TOMAHAWK = re.compile(r'^Tomahawk Buster \(wind\)')
LIKELY = ' (likely: stock counted from her actions)'   # a stock reversal from the counted stock only (Q2 follow-up, 2026-12-21)
SKIP_CMN = ('Drive Impact', 'Drive Reversal', 'Critical Art', '(air', '(hold', '(Shin ', '(charged', '(counter')
COUNTER_CMN = 'Counter'   # counters (cmn 'Counter' / 'OD Counter', or a counter range): not in the table
GRABS = {('zangief', 'Bolshoi Storm Buster')}   # command-grab supers the wiki doesn't mark as grabs in cmn
SKIP_NAME = re.compile(r'\((?:[1-9] )?stock\)|\(Wind\)|\(charged\)|\(hold\)|\(counter\)|\(air|\(Critical Art\)', re.I)   # '(0 stock)' stays


def startup_of(text):
    """'5' -> 5, '5+2' -> 7, '20(18)' -> 20, '12(18/50)' -> 12, '6+0' -> 6; None when there is no leading number."""
    m = re.match(r'\s*(\d+)(?:\s*\+\s*(\d+))?', str(text or ''))
    if not m: return None
    return int(m.group(1)) + (int(m.group(2)) if m.group(2) else 0)


def _res(key, e, char):
    lvl = INV.level_of(e.get('cmn'))
    if lvl: return lvl
    name = e.get('name') or ''
    if '(enhanced)' in name: return 'stock'
    if re.match(r'^(?:OD|EX) ', name) or re.search(r'(?:PP|KK)\b', key.split(' ')[0]): return 'od'
    return 'free'


@functools.lru_cache(maxsize=None)
def _raw(char):
    p = os.path.join(INV.FRAME_DATA, INV._slug(char) + '.json')
    if not os.path.exists(p): return None
    return json.load(open(p, encoding='utf-8')).get('invuln_moves')


@functools.lru_cache(maxsize=None)
def entries(char):
    """The character's table rows, fastest first: dicts move ('<name>'), key (wiki input), kind, res, startup, inv ([a, b]).
    [] when the frame data has no invuln_moves (no table: the standard number stays)."""
    moves = _raw(char)
    if not moves: return ()
    slug = INV._slug(char)
    out, seen = [], set()
    for key, e in moves.items():
        cmn, name = e.get('cmn') or '', e.get('name') or ''
        if any(x in cmn for x in SKIP_CMN) or SKIP_NAME.search(name) or SKIP_NAME.search(key): continue
        if COUNTER_CMN in cmn or e.get('counter'): continue
        if 'Command Grab' in cmn or (slug, name) in GRABS: continue
        su = startup_of(e.get('startup'))
        if su is None: continue
        res = _res(key, e, char)
        if res == 'stock' and INV.level_of(cmn): continue
        kind = inv = None
        for k, kd in (('full', 'invincible'), ('strike', 'invincible'), ('air', 'anti-air')):
            r = e.get(k)
            if r and r[0] == 1 and (r[1] is None or r[1] >= su - 1):
                kind, inv = kd, r; break
        if kind is None:
            a = e.get('armor')
            if a and a[0] == 1 and su <= ARMOR_MAX:
                kind, inv = 'armor', a
        if kind is None: continue
        sig = (name, kind, res, su)
        if sig in seen: continue
        seen.add(sig)
        out.append(dict(move=name, key=key.split(' [')[0], kind=kind, res=res, startup=su, inv=inv))
    return tuple(sorted(out, key=lambda x: (x['startup'], x['res'] != 'free', x['move'])))


def _can(res, drive, burnout, super_, stock):
    if res == 'free': return True
    if res == 'od': return drive is not None and drive >= OD_DRIVE and not burnout
    if res in SUPER_BARS: return super_ is not None and super_ >= SUPER_BARS[res] * BAR
    if res == 'stock': return bool(stock)
    return False


def usable(char, drive=None, burnout=None, super_=None, stock=None, def_move=None):
    """The defender's fastest usable reversal against a jump-in at one wake-up: {'move': '<Char> <name>' or None, 'startup',
    'res', 'armor': '<Char> <name>' of a usable armored reversal or None}. drive / super_ raw (10,000 a bar), burnout 0 / 1,
    stock Lily's counted stocks (None: not tracked); def_move the wake-up move (wake_ups.def_move): a Wind Tomahawk Buster
    there means Lily held a stock. A stock reversal known only from the counted stock gets LIKELY on its move: whether
    stocks carry between rounds is still to be checked in training mode."""
    seen = bool(def_move and char and WIND_TOMAHAWK.search(def_move[len(char) + 1:] if def_move.startswith(char + ' ') else def_move))
    if seen:
        stock = max(1, stock or 0)
    best = armor = None
    for e in entries(char):
        if not _can(e['res'], drive, burnout, super_, stock): continue
        if e['kind'] == 'armor':
            armor = armor or e
        elif best is None:
            best = e
    mark = LIKELY if best and best['res'] == 'stock' and not seen else ''
    return dict(move=f"{char} {best['move']}{mark}" if best else None, startup=best['startup'] if best else None,
                res=best['res'] if best else None, armor=f"{char} {armor['move']}" if armor else None)


def magic(need, startup):
    """The jumper's number against this reversal: need - (startup - 5); need when there is no usable reversal (NO_REVERSAL)."""
    if need is None: return None
    if startup is None: return need
    return need - (startup - STANDARD)


# ---------------------------------------------------------------- Lily's Condor Wind stocks (counted from her actions)

def lily_stocks(frames, side, raw):
    """[stocks at each frame index] for Lily on `side`; raw(k) -> her raw action name at frame index k. A Condor Wind
    (SPA_CondorWind*_START*, parts within LILY_MERGE frames one use) adds 1, 2 for OD; a Wind-powered special (*_Wind*START*,
    not Condor Wind) takes 1; capped at LILY_CAP, floored at 0, carried across rounds."""
    out = [0] * len(frames)
    stocks, last, cw_at, use_at = 0, None, None, None
    for k, f in enumerate(frames):
        a = (f.get(side) or {}).get('action_id')
        if a != last and a is not None:
            n = raw(k) or ''
            if n.startswith('SPA_CondorWind') and 'START' in n:
                od = '_OD' in n
                if cw_at is not None and k - cw_at[0] < LILY_MERGE:
                    if od and not cw_at[1]:           # the OD part of the same use: one more
                        stocks = min(LILY_CAP, stocks + 1); cw_at = (cw_at[0], True)
                else:
                    stocks = min(LILY_CAP, stocks + (2 if od else 1)); cw_at = (k, od)
            elif '_Wind' in n and 'START' in n:
                if use_at is None or k - use_at >= 10:
                    stocks = max(0, stocks - 1)
                use_at = k
        last = a
        out[k] = stocks
    return out


# ---------------------------------------------------------------- reading it back

def _chars():
    import glob
    out = []
    for p in sorted(glob.glob(os.path.join(INV.FRAME_DATA, '*.json'))):
        b = os.path.basename(p)[:-5]
        if '_' in b or '.' in b: continue
        try:
            fd = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        if isinstance(fd, dict) and 'invuln_moves' in fd: out.append(b)
    return out


def table_text(char=None):
    """Text: per character the fastest reversal per resource, the armored ones and whether a free one exists."""
    names = [char] if char else _chars()
    L = []
    for c in names:
        es = entries(c)
        if not es:
            L.append(f'{c}: no invuln_moves in frame data (standard number)'); continue
        free = [e for e in es if e['res'] == 'free' and e['kind'] != 'armor']
        best = {}
        for e in es:
            if e['kind'] != 'armor': best.setdefault(e['res'], e)
        parts = [f"{r} {best[r]['startup']}f {best[r]['move']} ({best[r]['kind']}){LIKELY if r == 'stock' else ''}"
                 for r in ('free', 'stock', 'od', 'SA1', 'SA2', 'SA3') if r in best]
        arm = [f"{e['move']} ({e['res']}, {e['startup']}f)" for e in es if e['kind'] == 'armor']
        L.append(f"{c}: " + '; '.join(parts) + (f"; ARMOR {', '.join(arm)}" if arm else '') + ('' if free else '; NO FREE REVERSAL'))
    return '\n'.join(L)
