"""Kimberly's spray cans from the capture's action IDs (T-136, shog 2026-12-18; modelled on mai_stocks.py).

The game shows the cans on screen but the capture has no counter for them (no per-player field changes with them), so the
count is inferred from her moves and is "likely" everywhere. Her can moves (the cached move list, tools\\frame_data\\kimberly.json):
  - 22K  Genius at Play, "Refill Spray Cans": action 973 (SPA_SprayBomb_R, kick inputs); +1 can.
  - 22KK OD Genius at Play, "OD Refill Spray Cans": 974 (2 Drive bars); fills the cans to MAX_CANS.
  - 22P  Shuriken Bomb, "Spray Can": 975 / 977 / 979 (L / M / H, how far it is thrown; 976 / 978 / 980 their second
    parts); 1 can. The can leaves her hand on the throw's 17th-18th frame (449 of 452 objects in the projectile log).
  - 22PP Shuriken Bomb Spread, "Double Spray Cans": 981 / 982 / 983 (LP+MP / LP+HP / MP+HP; no Drive); 2 cans, two objects.
  SPA_SpraySmoke (965 / 966 / 970, labelled "Spray can (smoke)" before T-136) is not a can move: its input is 214P and it is
  Hidden Variable, her teleport (970 the OD one).
Rules, checked on all 327 Kimberly games in sf6.db on 2026-12-18 (patches 2026-10-13 and 2026-12-17, the ids unchanged):
  - She starts the game with START_CANS (2), and the cans carry over between rounds: in no game did she use more than 2
    before her first refill (112 used exactly 2), while a reset each round would let a game use 2 per round.
  - A refill adds one can, an OD refill fills to MAX_CANS (3), and a can is never thrown with fewer cans than it needs under
    these rules (0 of 457 throws). The cap is the lowest that fits: with MAX_CANS 3 a refill comes at full 3 times; nothing
    seen needs 4. With an OD refill of +2 instead of a fill, 2 throws would have had too few cans.
  - A throw interrupted before the can leaves (THROW_AT) uses none; a refill interrupted before REFILL_AT adds none (all
    completed refills ran 35+ frames, one interrupted after 2).
`audit()` re-runs the rules on a capture and lists anything that breaks them (a throw with too few cans, a refill at full).
"""

REFILL = 973          # 22K Genius at Play (Refill Spray Cans): +1
OD_REFILL = 974       # 22KK: fills to MAX_CANS
SINGLE = frozenset({975, 976, 977, 978, 979, 980})   # 22P Shuriken Bomb (Spray Can) L / M / H and their second parts
DOUBLE = frozenset({981, 982, 983})                  # 22PP Shuriken Bomb Spread (Double Spray Cans)
THROWS = SINGLE | DOUBLE
REFILLS = frozenset({REFILL, OD_REFILL})
CAN_MOVES = THROWS | REFILLS
START_CANS = 2
MAX_CANS = 3
THROW_AT = 17         # frames into the throw when the can leaves her hand
REFILL_AT = 30        # frames into the refill after which it counts
# raw names the analyzer gives these ids (label_capture, via rename): the game names a double throw like a single one
# (SPA_SprayBomb_H for 979 and 983) and the refill SPA_SprayBomb_R, which would take a strength from its kick input
RENAME = {REFILL: 'SPA_SprayRefill', OD_REFILL: 'SPA_SprayRefillOD_OD',   # its own base, so the refill takes no strength from an OD version
          981: 'SPA_SprayBombSpread_L', 982: 'SPA_SprayBombSpread_M', 983: 'SPA_SprayBombSpread_H'}
CAN_LABEL = ('Spray can', 'Double Spray Cans')   # route step labels (with a strength in brackets): 1 and 2 cans


def is_kimberly(char):
    return (char or '').strip().lower() == 'kimberly'


def rename(nm):
    """Give the double throws and the refill their own raw names in a side's move-name map ('%04d' id -> name), where the
    game's name is the one RENAME replaces (so a later patch that moves the ids leaves other moves alone)."""
    for aid, new in RENAME.items():
        key = '%04d' % aid
        if (nm.get(key) or '').startswith(('SPA_SprayBomb_', 'SPA_SprayRefill', 'SPA_SprayBombSpread')):
            nm[key] = new
    return nm


def _aid(x):
    return x.get('raw_action_id', x.get('action_id'))


def _walk(frames, side):
    """(counts, events): the can count at every frame, and every throw / refill as dict(k, kind, cost, before, after)."""
    out = [0] * len(frames)
    events = []
    cans = START_CANS
    run = None   # the can move in progress: dict(k0, kind, double, od, done)
    prev = (None, None)   # (action id, action_frame) on the frame before
    for j, f in enumerate(frames):
        me = f.get(side) or {}
        a = _aid(me)
        own = me.get('act_st_name') == 'SPECIAL' and a in CAN_MOVES   # a player held by a grab runs the thrower's ids (HOLD)
        again = a == prev[0] and None not in (me.get('action_frame'), prev[1]) and me['action_frame'] < prev[1]   # the same move again
        prev = (a, me.get('action_frame'))
        if own:
            kind = 'refill' if a in REFILLS else 'throw'
            if run is None or run['kind'] != kind or again:
                run = dict(k0=j, kind=kind, double=False, od=False, done=False, ev=None)
            run['double'] |= a in DOUBLE
            run['od'] |= a == OD_REFILL
            n = j - run['k0'] + 1
            if run['kind'] == 'throw':
                cost = 2 if run['double'] else 1
                if not run['done'] and n >= THROW_AT:
                    run['ev'] = dict(k=run['k0'], kind='double' if run['double'] else 'single', cost=cost, before=cans)
                    cans = max(0, cans - cost); run['done'] = True
                    run['ev']['after'] = cans; events.append(run['ev'])
                elif run['done'] and run['double'] and run['ev']['cost'] == 1:   # a single that turned into a double (979 > 983)
                    run['ev'].update(kind='double', cost=2); cans = max(0, cans - 1); run['ev']['after'] = cans
            else:
                if not run['done'] and n >= REFILL_AT:
                    before = cans
                    cans = MAX_CANS if run['od'] else min(MAX_CANS, cans + 1)
                    run['ev'] = dict(k=run['k0'], kind='od refill' if run['od'] else 'refill', cost=0, before=before, after=cans)
                    events.append(run['ev']); run['done'] = True
                elif run['done'] and run['od'] and run['ev']['kind'] == 'refill':   # 973 > 974: the OD refill
                    run['ev']['kind'] = 'od refill'; cans = MAX_CANS; run['ev']['after'] = cans
        else:
            run = None
        out[j] = cans
    return out, events


def timeline(frames, side):
    """Kimberly's can count at every frame (list aligned with frames; likely, see the module notes)."""
    return _walk(frames, side)[0]


def events(frames, side):
    """Her throws and refills in order: dict(k = first frame index of the move, kind = single / double / refill / od refill,
    cost, before, after)."""
    return _walk(frames, side)[1]


def audit(frames, side):
    """What breaks the rules on this capture: [dict(k, problem)], problem 'too few cans' (a throw needing more than the
    count; the count was wrong) or 'refill at full'."""
    bad = []
    for e in events(frames, side):
        if e['kind'] in ('single', 'double') and e['before'] < e['cost']: bad.append(dict(k=e['k'], problem='too few cans'))
        if e['kind'] in ('refill', 'od refill') and e['before'] >= MAX_CANS: bad.append(dict(k=e['k'], problem='refill at full'))
    return bad


def cans_in(route):
    """Cans a combo route spends: 1 per 'Spray can' step, 2 per 'Double Spray Cans' step (for combo_library stocks)."""
    n = 0
    for s in (route or '').split(' > '):
        s = s.strip()
        if s.startswith(CAN_LABEL[1]): n += 2
        elif s.startswith(CAN_LABEL[0]): n += 1
    return n


def capture_throws(d, frames, fidx, side):
    """throws() for a loaded capture (d['projectiles'], the frame index map fidx: capture frame i -> index); [] without a
    projectile log."""
    import shared_core_projectiles as P
    if not d.get('projectiles'): return []
    return throws(frames, side, P.instances(d.get('projectiles'), fidx, d.get('projectile_pos')), P.contact_kind)


def throws(frames, side, objects, contact_kind):
    """Every can that left Kimberly's hand and was logged in the projectile log: dict(k = the throw's first frame index,
    k_obj, kc = contact frame index or None, outcome = hit / blocked / parried / absorbed / clashed / whiffed). `objects`
    are shared_core_projectiles.instances() for the capture, `contact_kind` that module's contact_kind. A double throw
    gives two rows with the same k."""
    other = 'p2' if side == 'p1' else 'p1'
    out = []
    for x in objects or []:
        if x.get('side') != side or x.get('master') not in THROWS or x.get('k0') is None: continue
        k = x['k0']
        while k > 0 and _aid(frames[k - 1].get(side) or {}) in THROWS and frames[k - 1].get('round') == frames[x['k0']].get('round'):
            k -= 1
        kc = x.get('kc')
        outcome = contact_kind(x.get('code'), (frames[kc].get(other) or {}).get('act_st_name')) if kc is not None else 'whiffed'
        out.append(dict(k=k, k_obj=x['k0'], kc=kc, outcome=outcome))
    return out
