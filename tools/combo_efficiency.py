"""Combo efficiency (2026-12-01): score every combo on damage, corner carry and oki, in damage-equivalents calibrated from
sf6.db, charge the Drive and super it spent, and rank routes so reviews can suggest better routing.

Calibration (from the database, recomputed every run):
  OKI value      mean damage the attacker lands in "oki" in the 6 s after a combo, by knockdown and kd_adv bucket
  POSITION value net damage (dealt - taken) in the 10 s after a combo, by the victim's distance to the wall behind them
  EXCHANGE rate  damage one Drive bar and one super bar add to a combo from the same character / starter / hit kind,
                 per character, blended toward the all-character value when the character has few samples (2026-12-02)
Per combo:
  damage     the combo's damage
  carry      combo_routes.carry: how far the victim moved toward the wall behind them (away from the attacker); a side
             switch counts against the wall the victim ends with behind them (back_dist, 2026-12-01)
  oki        OKI[knockdown, kd_adv]
  value      damage + (POSITION[back_dist_end] - POSITION[back_dist_start]) + oki
  cost       (drive_spent - drive_gained) * DRIVE_BAR + super_spent * SUPER_BAR   (damage-equivalents)
  net        value - cost (the aggregate)
Start condition of each combo (what made the route possible; start_cond + Links.cond, the one rule, T-239):
  natural    clean hit, no raw Drive Rush / perfect parry by the attacker in the 2 s before and not a meaty link
  CH         counter hit (+2 on the starter)        PC   punish counter (+4)
  DR/meaty   raw Drive Rush starter (+4 on hit), or a hit in oki (likely meaty) whose opening is a link: the button recovers
             sooner after a late contact. A cancel (a Drive Rush cancel too) or a target combo's second hit starts at contact, so
             in oki it only gets what the hit type gives      jump-in  starter is a jump attack
Route requirement: the weakest condition the route has been seen to work from (natural needs 2+ natural uses and 10%+ of
its uses), raised by what the opening link needs (Links.need, T-238: the frame data, a button's hit advantage or the hitstun
left at the cancel vs the next move's startup, measured > Capcom > wiki, T-188, checked against where the link has been landed)
and REQUIRES (known links, from shog). Link learning uses the counter flags (T-63, 2026-12-16): a natural or counter-hit use counts as
such only in a game whose capture has them (shotokan/counterflags.py); in an older capture it proves at most a punish counter
(the estimate there misses most punish counters), so link_cond() counts it as PC. standing_only: a move in the route
whiffs on crouching opponents and nothing before it forces stand (wiki Notes, frame_data "stand").
Utility the score doesn't measure is flagged instead: side_switch (% of uses where the players swapped sides: a corner escape,
or giving the corner up) and low_starter (2LK / 2MK / 2HK, which hit players who stand or walk back).
Route table: combos of MIN_HITS (3) or more hits only (DR / DRC steps don't count); 2-hit routes are often dropped combos.
Kills, throws and reversals are left out: a combo that kills is worth the round (lethal_check.py covers those).

usage: python tools/combo_efficiency.py [DB] [--char Mai] [--starter 2MK] [--json out.json]
"""
import bisect, collections as C, json, os, re, sqlite3, statistics as S, sys
import os as _os_, sys as _sys_; _sys_.path.insert(0, _os_.path.dirname(_os_.path.abspath(__file__)))
from shotokan import counterflags as CF   # noqa: E402  counter flags per game (T-63, 2026-12-16)

CORNERED = 1.5; CORNER = 2.5; STAGE = 15.3   # stage width (2 x STAGE_EDGE in the analyzer)
MIN_USES = 3   # uses before a route is ranked (character_combos.py lowers it and flags the small samples)
K_DRIVE, K_SUPER = 150, 30   # per-character Drive / super values: combos before the character's own fit counts half
MIN_HITS = 3   # route table: combos of 3+ hits (DR / DRC steps don't count); 2-hit routes are often dropped combos (shog, 2026-12-01)
COND_ORDER = ['natural', 'CH', 'PC', 'DR/meaty']
# known links (shog, 2026-12-01): route prefixes that need more than a clean hit, whatever the data shows
FRAME_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data')
_HIT = {}


def hit_table(ch):   # wiki startup / hit advantage / cancel for ground normals (frame_data/<char>.json "hit", 2026-12-01)
    k = re.sub(r'[^a-z]', '', (ch or '').lower())
    if k not in _HIT:
        try: _HIT[k] = json.load(open(os.path.join(FRAME_DIR, k + '.json'), encoding='utf-8')).get('hit', {})
        except OSError: _HIT[k] = {}
    return _HIT[k]


_FD = {}


def frame_file(ch):   # the whole frame_data/<char>.json (cached)
    k = re.sub(r'[^a-z]', '', (ch or '').lower())
    if k not in _FD:
        try: _FD[k] = json.load(open(os.path.join(FRAME_DIR, k + '.json'), encoding='utf-8'))
        except OSError: _FD[k] = {}
    return _FD[k]


def step_input(ch, step):
    """A route step's input as the wiki writes it: normals as is, target combos from their parentheses ("Target combo
    (5HP~HK)" -> 5HP~HK), specials through frame_data aliases ("Ryuuenbu (H)" -> 214HP, OD doubles the button)."""
    from shotokan import movelabels as MV
    step = step.strip()
    if re.match(r'^(j\.)?[1-9]?[LMH][PK]$', step): return step
    al = frame_file(ch).get('aliases', {})
    # the input a label carries (T-219: "Hun Dun (5LP~LP)", "Saihasho (236LK)"), else the alias under the whole label ("Mighty
    # Tiger (Tiger Nexus~6LK)") or the name alone
    m = re.search(r'\(([1-9j][^()]*~[^()]*)\)', step)
    inp = MV.input_of(step) or (m.group(1) if m else None)   # with the strength the label shows after it: '(214P~6P) (L)' is 214LP~6P
    if inp: return inp
    a = al.get(MV.alias_label(step)) or al.get(step.split(' (')[0])
    if not a: return step
    if '(OD)' in step: return re.sub(r'\?([PK])', lambda x: x.group(1) * 2, a)
    sm = re.search(r'\((L|M|H)\)', step)
    return a.replace('?', sm.group(1)) if sm else a


def standing_only(ch, route):
    """True when the route has a move that whiffs on a crouching opponent (wiki Notes, frame_data "stand") with nothing earlier
    in the route that forces stand (shog, 2026-12-02: Mai 4HK > H Ryuuenbu and Cammy 2HP > 4HK work on crouchers)."""
    sd = frame_file(ch).get('stand')
    if not sd: return False
    ws, fs = set(sd.get('whiffs_crouch', [])), set(sd.get('forces_stand', []))
    forced = False
    for step in route.split(' > '):
        inp = step_input(ch, step)
        if inp in ws and not forced: return True
        if inp in fs: forced = True
    return False


def _cancel_short(ch, a, b, wiki):
    """How many frames b's startup is over the hitstun left when a is cancelled on its first active frame (None: a value is missing)."""
    from shotokan import framedata as FD
    v = [FD.lookup(ch, a, 'hit_adv', fd=wiki)[0], FD.lookup(ch, a, 'active')[0], FD.lookup(ch, a, 'recovery')[0], FD.lookup(ch, b, 'startup')[0]]
    return None if None in v else v[3] - (v[0] + v[1] - 1 + v[2])


def continues(ch, a, b):
    """True when b only comes out of a: a special's own follow-up ("Rising Uppercut (OD)" > "Slam Dunk (Rising Uppercut~PP)",
    movelabels.parents) or the next hit of a target combo already started ("(5MP~MP)" > "(5MP~MP~MP)"). An input is compared without
    its hold and, for a motion, its strength ("214PP" goes on into "214P~6P")."""
    from shotokan import movelabels as MV
    if MV.move_name(a) in MV.parents(ch, b): return True
    ia, ib = (re.sub(r'^(j\.)?(\d\d+)(?:[LMH]([PK])|([PK])\4)', lambda m: f"{m[1] or ''}{m[2]}{m[3] or m[4]}", re.sub(r'[\[\]]', '', step_input(ch, x))) for x in (a, b))
    return ib.startswith(ia + '~')


def link_frames(ch, route):
    """(kind, short) of the route's first link from the frame data (T-238; measured > Capcom > wiki through framedata.lookup):
      'sure', None    a chain (lights), C. Viper's super jump cancel or a cancel into a super: works on any hit (a super's startup
                      counts its freeze, which stops the opponent too, so it says nothing about the link); a special's own
                      follow-up and a target combo's later hits (continues)
      'link', n       a button into a button: the second one's startup is n frames longer than the first one's hit advantage
      'special', n    the same for a button into a special when the button can't be cancelled into one
      'cancel', n     a button cancelled into a special: its startup is n frames longer than the hitstun left when the cancel
                      starts, which is the button's hit advantage + the frames the cancel skips (active - 1 + recovery)
      'target', n     the same for a target combo's second button (it can come out later than a cancel, so there may be less room);
                      'sure' when a value is missing
      None, None      the data can't tell (a special or command move first, a missing value, a button that knocks down, a
                      special out of a stance: its startup leaves out the stance; a Drive Rush: how early it's cancelled)"""
    from combo_library import super_level
    from shotokan import framedata as FD
    H = hit_table(ch)
    steps = route.split(' > ')
    if len(steps) < 2: return None, None
    a, b = steps[0], steps[1]
    if b.startswith(('DR', 'Drive Rush')): return None, None
    if a not in H and super_level(b): return 'sure', None
    if b == 'SJC': return 'sure', None   # C. Viper's super jump cancel: from any grounded normal (but sweep, overhead, 6HK) or her Seismic Hammer, on hit or block
    if continues(ch, a, b):
        short = _cancel_short(ch, a, b, {'hit': H}) if a in H and not H[a][2] else None   # only a target combo's second hit is timed
        return ('sure', None) if short is None else ('target', short)
    tc = re.search(r'\(([1-9][A-Z]+)~', b)   # "Target combo (5HP~HK)": the link is into its 5HP
    if tc: b = tc.group(1)
    if a not in H: return None, None
    # T-188: the hit advantage and the startup through framedata.lookup (measured > Capcom > this wiki table); the knockdown
    # mark, the cancel column and which buttons are ground normals stay the wiki's
    wiki = {'hit': H}
    kd, can = H[a][2], H[a][3] or ''
    look = lambda mv, field: FD.lookup(ch, mv, field, fd=wiki)[0]
    adv = look(a, 'hit_adv')
    if b in H:   # button > button
        sb = look(b, 'startup')
        if kd or adv is None or sb is None: return None, None
        if 'Chn' in can and b[-2:] in ('LP', 'LK'): return 'sure', None
        return 'link', sb - adv
    if super_level(b): return ('sure', None) if re.search(r'\b(Sp|SA)\b', can) else (None, None)
    sb = FD.lookup(ch, b, 'startup')[0]
    if kd or adv is None or sb is None or '~' in b: return None, None
    if re.search(r'\bSp\b', can):
        short = _cancel_short(ch, a, b, wiki)
        return (None, None) if short is None else ('cancel', short)
    return ('special', sb - adv) if can.strip() in ('-', '', 'SA') else (None, None)   # any other column: a cancel we can't time


HIT_COND = {'clean hit': 'natural', 'counter hit': 'CH', 'punish counter': 'PC'}
CONTACT = ('cancel', 'target')   # link_frames kinds that start when the first move makes contact


def at_contact(ch, route):
    """True when the route's opening starts at contact (a cancel into a special, a target combo's second hit, a Drive Rush cancel),
    so a meaty hit gives it nothing. Links need the first move to recover; what link_frames can't tell keeps the meaty."""
    return (link_key(route) or '').split(' > ')[1:2] == ['DRC'] or link_frames(ch, route)[0] in CONTACT


def start_cond(starter, kind, situation, rush):
    """(condition, meaty) a hit gives whatever the route: 'jump-in', 'DR/meaty' after a raw Drive Rush or perfect parry (rush),
    else the hit type's. meaty: an okizeme hit without a rush, which gives links more (Links.cond; T-239)."""
    if (starter or '').startswith('j.'): return 'jump-in', False
    if rush: return 'DR/meaty', False
    return HIT_COND.get(kind, 'DR/meaty'), situation == 'oki'


def link_need(ch, route):
    """What the route's first link needs, from frame data alone (shog, 2026-12-01; measured > Capcom > wiki since T-188; cancels
    timed since T-238, link_frames): fits as it is: natural; 1-2 frames short needs a counter hit (+2), 3-4 a punish counter
    or Drive Rush (+4). Later links can't use the starter's counter hit, so only the first link is checked. None when the
    data can't tell or the link is more than 4 frames short (Links.need then goes by the uses)."""
    kind, short = link_frames(ch, route)
    if kind == 'sure': return 'natural'
    if kind is None: return None
    return 'natural' if short <= 0 else 'CH' if short <= 2 else 'PC' if short <= 4 else None


# What an opening link needs, learned from where it has been landed and checked against the frame data (T-238, 2026-12-25)
LINK_KINDS = ('clean hit', 'counter hit', 'punish counter')
LINK_PROOF = 2      # a start is proved by this many uses on it (or a weaker one)
LINK_SHARE = 0.1    # and this share of the uses: links the frame data puts 3+ frames short still show a counter hit in up to 10%
LINK_CLEAN = (3, 0.05)   # a clean hit from this many uses at this share too: such links show one in up to 5%, and links known to be
                    # natural are often landed on one only 8% of the time (Cammy 5HP > DRC > 2HP); 2 uses at 5-10% are too thin
LINK_MIN = 8        # uses before "only ever seen on a counter hit / punish counter" counts where the frame data can't tell
LINK_EXPECT = 3     # frame data says it just fits: uses to expect on that start, going by the button's other combos, before
                    # "never seen on it" counts instead (3 expected and none seen: about 1 in 20 by chance)
LINK_TIGHT = 1      # "just fits": at most this many frames to spare (the values' own margin)
# timer ticks after which a hit may still come out of the event. The database has whole seconds: a rush's button lands 20 to 50
# frames after the rush starts, so within a tick. Checked on the analyzer's frames (T-238): of 1,046 starts out of a pressure or
# whiff rush 1,044 are caught, with 808 that came later in the string. A combo's own Drive Rush cancel never comes before its first
# hit's tick, so one from the tick before belongs to a combo that dropped.
RUSH_TICKS = {'raw drive rush': (0, 1, 2), 'perfect parry': (0, 1, 2), 'pressure drive rush cancel': (0, 1), 'whiff drive rush cancel': (0, 1), 'combo drive rush cancel': (1,)}
AIRBORNE = ('JUMP', 'JUMP_NORM', 'SJUMP', 'TJUMP', 'DAMAGE')   # victim states whose hit starts a juggle, not a grounded link


def link_key(route):
    """A route's opening as the uses are counted: 'X > Y', or 'X > DRC > Y' ('X > DR > Y') when a Drive Rush is between."""
    steps = [re.sub(r'^DRC.*', 'DRC', x) for x in route.split(' > ')]
    return None if len(steps) < 2 else ' > '.join(steps[:3] if steps[1] in ('DRC', 'DR') else steps[:2])


def link_uses(con, char=None):
    """{character: {link_key: {hit kind: uses}}}: where each opening link has been landed, counting only uses that say something
    about it on that hit: a grounded opponent, in a game whose capture has the counter flags (an older capture's hit type is an
    estimate, shotokan/counterflags.py), not in oki or within 2 timer ticks of the attacker's raw Drive Rush or perfect parry (more
    frames; a cancel in oki gets none, T-239, but the opponent there is often still getting up or jumping, so it proves nothing
    either) or out of a Drive Rush cancelled from an earlier button (+4 too),
    not with an install running and not on a stunned opponent. Combos that killed count (T-238)."""
    rush = {(rid, rnd, p, t - i) for rid, rnd, p, t, typ in con.execute("""SELECT replay_id, round, player_id, round_timer, type FROM events
                WHERE round_timer IS NOT NULL AND (type IN ('raw drive rush', 'perfect parry')
                      OR type LIKE '%drive rush cancel' AND COALESCE(note, '') NOT LIKE '%; 0 damage in %')""")   # led to no hit
            for i in RUSH_TICKS.get(typ, ())}
    out = C.defaultdict(lambda: C.defaultdict(C.Counter))
    q = f"""SELECT r.attacker_char, r.route, h.hit_kind, h.replay_id, h.round, h.attacker_id, h.round_timer
            FROM combo_routes r JOIN hits h USING (hit_id) JOIN sets s ON s.set_key = h.set_key
            WHERE {X} AND h.hit_kind IN ('clean hit', 'counter hit', 'punish counter') AND r.route LIKE '% > %' AND r.route NOT LIKE 'j.%'
              AND COALESCE(h.situation, '') != 'oki' AND COALESCE(r.install, 0) = 0 AND COALESCE(r.stun, 0) = 0
              AND COALESCE(h.victim_state, '') NOT IN ({','.join('?' * len(AIRBORNE))}) AND {CF.flagged_sql('h.replay_id')}"""
    for ch, route, kind, rid, rnd, att, t in con.execute(q + (' AND r.attacker_char = ?' if char else ''), (*AIRBORNE, *([char] if char else []))):
        if (rid, rnd, att, t) in rush: continue
        out[ch][link_key(route)][kind] += 1
    return {ch: {k: dict(v) for k, v in d.items()} for ch, d in out.items()}


class Links:
    """What each opening link of one character needs, from its uses (link_uses) and the frame data. need(route) is the one rule
    behind the lethal check, the light confirms, the efficiency table and the combo sheets (T-238):
      1. shog's known links (REQUIRES) and, for button > button, the frame data stand as they are.
      2. 'sure' links (chains, supers, a special's own follow-up, a target combo's later hits) are natural however they've been
         landed.
      3. A button into a special (cancelled or linked) or a target combo: the frame data; lowered to the weakest start its uses
         prove (proved: a held or powered-up version the label doesn't show); raised when it only just fits (LINK_TIGHT) and
         was never landed on that start where LINK_EXPECT uses were to be expected. A cancel that fits with room to spare
         stays natural however often it's been landed on a punish counter: players may just confirm it there. A target combo's
         room isn't known (its second button can come out late), so LINK_EXPECT alone decides there.
      4. More than 4 frames short: the weakest start its uses prove, else a punish counter.
      5. The frame data can't tell: the weakest start its uses prove once there are LINK_MIN, natural below that.
      6. Button > Drive Rush cancel > button: the weakest start seen, else a punish counter (T-63); one counter hit is enough."""

    def __init__(self, char, uses=None):
        self.char, self.uses, self._need, self._contact = char, uses or {}, {}, {}
        self.opener = C.defaultdict(C.Counter)   # the first move's uses over all its combos
        for k, c in self.uses.items(): self.opener[k.split(' > ')[0]].update(c)

    def _counts(self, key):
        c = self.uses.get(key) or {}
        return tuple(c.get(k, 0) for k in LINK_KINDS)

    def proved(self, key, ch_min=LINK_PROOF):
        """The weakest start the uses prove: 'natural', 'CH', or None (punish counters only, or too few)."""
        cl, ch, pc = self._counts(key)
        tot = cl + ch + pc
        if any(cl >= n and cl >= share * tot for n, share in ((LINK_PROOF, LINK_SHARE), LINK_CLEAN)): return 'natural'
        return 'CH' if cl + ch >= ch_min and cl + ch >= LINK_SHARE * tot else None

    def _absent(self, key, need):
        """Never landed on `need` (or weaker) although LINK_EXPECT uses were to be expected from how the button's other combos start."""
        c = self._counts(key)
        o = tuple(self.opener[key.split(' > ')[0]][k] - n for k, n in zip(LINK_KINDS, c))
        if need == 'natural': return not c[0] and sum(o) and sum(c) * o[0] / sum(o) >= LINK_EXPECT
        return not c[0] + c[1] and o[1] + o[2] and c[2] * o[1] / (o[1] + o[2]) >= LINK_EXPECT

    def _first(self, route):
        key = link_key(route)
        if not key: return None
        steps = key.split(' > ')
        if steps[1] == 'DRC': return (self.proved(key, 1) or 'PC') if len(steps) > 2 else None
        kind, short = link_frames(self.char, route)
        if kind is None: return (self.proved(key) or 'PC') if sum(self._counts(key)) >= LINK_MIN else None
        need = link_need(self.char, route)
        if need is None: return self.proved(key) or 'PC'
        if kind in ('sure', 'link'): return need
        seen = self.proved(key)
        if seen and COND_ORDER.index(seen) < COND_ORDER.index(need): return seen
        for at, spare in (('natural', -short), ('CH', 2 - short)):
            if need == at and (spare <= LINK_TIGHT or kind == 'target') and self._absent(key, at): need = COND_ORDER[COND_ORDER.index(at) + 1]
        return need

    def need(self, route):
        """The weakest start the route's links work from (COND_ORDER); 'natural' when nothing says otherwise."""
        if route not in self._need:
            known = [n for pat, n in REQUIRES.get(self.char, []) if re.search(pat, route)]
            self._need[route] = max([n for n in known + [self._first(route)] if n] or ['natural'], key=COND_ORDER.index)
        return self._need[route]

    def cond(self, route, cond, meaty=False):
        """What a hit (start_cond) gives this route's opening: DR/meaty on a meaty hit, unless the opening starts at contact."""
        if not meaty: return cond
        if route not in self._contact: self._contact[route] = at_contact(self.char, route)
        return cond if self._contact[route] else 'DR/meaty'

    def works(self, route, cond, meaty=False):
        """Whether the opening works from this hit (start_cond's condition and meaty; a jump-in counts as a clean hit)."""
        need = COND_ORDER.index(self.need(route))
        if need <= COND_ORDER.index('natural' if cond == 'jump-in' else cond): return True
        return meaty and need <= COND_ORDER.index(self.cond(route, cond, meaty))


REQUIRES = {'Cammy': [(r'^2HP > 4HK', 'CH'),      # 2HP is +7 on hit, 4HK starts on frame 9: needs +2 (CH), +4 (PC) or Drive Rush
                      (r'^5LP > 2MP', 'CH')],     # on a clean 5LP: 5LP > 5LP > 5LK or similar instead
            'Mai': [(r'^2MP > 5HP', 'PC')]}       # 2MP is +5 on hit: 5HP only links on a punish counter, meaty or Drive Rush 2MP
LOW = re.compile(r'^2(\[HK\]|(LK|MK|HK)\b)')   # low starters: utility the score doesn't measure (they hit players who stand or walk back; shog, 2026-12-01)
X = "COALESCE(s.excluded,'')=''"


def position(bs, dst):   # corner: the victim's back to the wall; own corner: the attacker's (its back distance = stage - victim's - gap)
    if bs <= CORNER: return 'corner'
    if dst is not None and STAGE - bs - dst <= CORNER: return 'own corner'
    return 'midscreen'


def route_hits(route):
    return sum(1 for s in route.split(' > ') if not s.startswith(('DR', 'Drive Rush', 'SJC')))


def pos_bucket(d):
    return None if d is None else 0 if d <= CORNERED else 1 if d <= 3 else 2 if d <= 5 else 3 if d <= 10 else 4


# the advantage as the combo's own number: empty when the attacker went into another move out of its last hit (hits.kd_busy, T-266)
OWN_KD = 'CASE WHEN h.kd_busy = 1 THEN NULL ELSE h.kd_adv END'


def kd_bucket(kn, kd):
    return None if kd is None else ('KD' if kn else 'noKD', min(50, max(-10, (kd // 10) * 10)))


def calibrate(con):
    hits = C.defaultdict(list)
    for r in con.execute(f"SELECT h.replay_id, h.round, h.round_timer, h.attacker_id, h.damage, h.situation FROM hits h JOIN sets s USING (set_key) WHERE {X}"):
        hits[(r[0], r[1])].append(r[2:])

    def after(rid, rnd, t, a, win):
        g = l = o = 0
        for tt, att, dmg, sit in hits[(rid, rnd)]:
            if tt < t and t - tt <= win:   # the round timer counts down
                if att == a: g += dmg; o += dmg if sit == 'oki' else 0
                else: l += dmg
        return g, l, o
    oki = C.defaultdict(list); pos = C.defaultdict(list)
    for rid, rnd, t, a, kd, kn, be in con.execute(f"""SELECT h.replay_id, h.round, h.round_timer, h.attacker_id, {OWN_KD}, h.knockdown, r.back_dist_end
            FROM hits h JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key WHERE {X} AND h.hit_kind != 'throw' AND r.killed = 0"""):
        b = kd_bucket(kn, kd)
        if b: oki[b].append(after(rid, rnd, t, a, 6)[2])
        p = pos_bucket(be)
        if p is not None: g, l, _ = after(rid, rnd, t, a, 10); pos[p].append(g - l)
    OKI = {b: S.mean(v) for b, v in oki.items() if len(v) >= 20}
    POS = {b: S.mean(v) for b, v in pos.items()}
    g = C.defaultdict(list)
    for ch, st, k, d, dr, sp in con.execute(f"""SELECT h.attacker_char, h.starter, h.hit_kind, h.damage, h.drive_spent, h.super_spent FROM hits h
            JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key WHERE {X} AND h.hit_kind NOT IN ('throw','reversal') AND r.killed = 0"""):
        g[(ch, st, k)].append((d, dr or 0, sp or 0))
    def fit(keys):   # damage one Drive / super bar adds, within groups of the same character, starter and hit kind
        Y, X1, X2 = [], [], []
        for key in keys:
            xs = g[key]
            if len(xs) < 5: continue
            md, m1, m2 = (S.mean(x[i] for x in xs) for i in range(3))
            for d, dr, sp in xs: Y.append(d - md); X1.append(dr - m1); X2.append(sp - m2)
        s11 = sum(a * a for a in X1); s22 = sum(b * b for b in X2); s12 = sum(a * b for a, b in zip(X1, X2))
        s1y = sum(a * y for a, y in zip(X1, Y)); s2y = sum(b * y for b, y in zip(X2, Y)); det = s11 * s22 - s12 * s12
        if det <= 0: return None
        return (s1y * s22 - s2y * s12) / det, (s2y * s11 - s1y * s12) / det, sum(abs(a) > .5 for a in X1), sum(abs(b) > .3 for b in X2)
    DRIVE_BAR, SUPER_BAR, *_ = fit(list(g))
    # per character (2026-12-02, shog: characters convert Drive differently): the character's own fit, blended toward the
    # overall value by how many combos varied in Drive (K_DRIVE) or super (K_SUPER) spent, so a thin sample can't swing it
    PER = {}
    for ch in {k[0] for k in g}:
        f = fit([k for k in g if k[0] == ch])
        if not f: PER[ch] = (DRIVE_BAR, SUPER_BAR); continue
        wd, ws = f[2] / (f[2] + K_DRIVE), f[3] / (f[3] + K_SUPER)
        PER[ch] = (wd * f[0] + (1 - wd) * DRIVE_BAR, ws * f[1] + (1 - ws) * SUPER_BAR)
    return OKI, POS, DRIVE_BAR, SUPER_BAR, PER


def link_cond(r):
    """The start a combo proves for link learning (2026-12-16, T-63): clean-hit and counter-hit labels count only in games
    whose capture has the counter flags; in an older capture the hit may have been a punish counter, so it proves PC at most.
    Jump-in and DR/meaty don't depend on the flags. Used by the route requirement here (the opening link has its own count,
    link_uses: T-238)."""
    return r['cond'] if r.get('flagged') or r['cond'] not in ('natural', 'CH') else 'PC'


def build(con):
    OKI, POS, DRIVE_BAR, SUPER_BAR, PER = calibrate(con)

    def oki_value(kn, kd):
        b = kd_bucket(kn, kd)
        if b is None: return OKI.get(('noKD', 0), 0)
        return OKI.get(b, OKI.get((b[0], 0), 0))
    rush = set()   # (replay, round, player, timer): raw Drive Rush or perfect parry (Drive Rush from parry is raw too)
    for rid, rnd, pid, t in con.execute("SELECT replay_id, round, player_id, round_timer FROM events WHERE type IN ('raw drive rush', 'perfect parry')"):
        rush.add((rid, rnd, pid, t))
    lu = link_uses(con)
    links = {ch: Links(ch, lu.get(ch)) for ch, in con.execute('SELECT DISTINCT attacker_char FROM hits')}
    rows, own = [], C.defaultdict(list)   # own: the route's own advantage, for the uses that were cancelled into another move
    found = con.execute(f"""
            SELECT h.hit_id, h.replay_id, h.round, h.round_timer, h.attacker_id, h.attacker_char, h.starter, h.hit_kind, h.situation, h.damage,
                   h.drive_spent, h.drive_gained, h.super_spent, h.knockdown, {OWN_KD}, h.kd_busy, r.back_dist_start, r.back_dist_end, r.carry, r.route, r.side_switch, r.dist_start, r.install, r.stun, h.victim_state,
                   {CF.flagged_sql('h.replay_id')}
            FROM hits h JOIN combo_routes r USING (hit_id) JOIN sets s ON s.set_key = h.set_key
            WHERE {X} AND h.hit_kind NOT IN ('throw', 'reversal') AND r.killed = 0 AND r.carry IS NOT NULL""").fetchall()
    for x in found:
        if x[14] is not None: own[(x[5], x[19], bool(x[13]))].append(x[14])
    for hid, rid, rnd, t, aid, ch, st, kind, sit, dmg, ds, dg, ss, kn, kd, busy, bs, be, carry, route, sw, dst, inst, stn, vstate, flg in found:
        ds, dg, ss = ds or 0, dg or 0, ss or 0
        cond = links[ch].cond(route, *start_cond(st, kind, sit, any((rid, rnd, aid, t + i) in rush for i in range(3))))
        oki = oki_value(kn, S.median(own[(ch, route, bool(kn))]) if busy and own.get((ch, route, bool(kn))) else kd)
        value = dmg + POS[pos_bucket(be)] - POS[pos_bucket(bs)] + oki
        db, sb = PER.get(ch, (DRIVE_BAR, SUPER_BAR))
        cost = max(0, ds - dg) * db + ss * sb
        rows.append(dict(hit_id=hid, char=ch, starter=st, kind=kind, cond=cond, flagged=bool(flg), install=bool(inst), stun=bool(stn), victim_state=vstate, position=position(bs, dst), route=route,
                         damage=dmg, carry=carry, side_switch=bool(sw), ends_cornered=be <= CORNERED, knockdown=kn, kd_adv=kd, oki=round(oki),
                         drive=ds, super=ss, value=round(value), cost=round(cost), net=round(value - cost)))
    # percentile scores among combos with the same character, starter, condition and start position
    peers = C.defaultdict(list)
    for r in rows: peers[(r['char'], r['starter'], r['cond'], r['position'])].append(r)
    for grp in peers.values():
        for m in ('damage', 'carry', 'oki', 'net'):
            vals = sorted(x[m] for x in grp)
            for x in grp: x[m + '_score'] = round(100 * bisect.bisect_left(vals, x[m]) / max(1, len(vals) - 1)) if len(vals) > 1 else 50
    # route requirement: weakest condition seen to work (natural: 2+ uses and 10%+ of them), then the known-link overrides;
    # natural / CH only from captures with the counter flags (2026-12-16, T-63: link_cond)
    uses = C.defaultdict(C.Counter)
    for r in rows: uses[(r['char'], r['route'])][link_cond(r)] += 1
    req = {}
    for (ch, route), cnt in uses.items():
        tot = sum(cnt.values())
        if cnt['jump-in'] == tot: rq = 'jump-in'
        elif cnt['natural'] >= 2 and cnt['natural'] >= 0.1 * tot: rq = 'natural'
        else: rq = next((c for c in COND_ORDER[1:] if cnt[c] >= 2), 'DR/meaty')
        need = links[ch].need(route)   # the opening link (T-238)
        if COND_ORDER.index(need) > COND_ORDER.index(rq if rq in COND_ORDER else 'natural'): rq = need
        req[(ch, route)] = rq
    # route table: per character, condition of use, start position and route (3+ uses)
    groups = C.defaultdict(list)
    for r in rows: groups[(r['char'], r['cond'], r['position'], r['route'])].append(r)
    table = []
    for (ch, cond, pos, route), xs in groups.items():
        if len(xs) < MIN_USES or route_hits(route) < MIN_HITS: continue
        md = lambda k: S.median(x[k] for x in xs)
        table.append(dict(char=ch, starter=xs[0]['starter'], cond=cond, requires=req[(ch, route)], standing_only=standing_only(ch, route),
                          position=pos, route=route, n=len(xs), low_starter=bool(LOW.match(xs[0]['starter'] or '')),
                          side_switch=round(100 * sum(x['side_switch'] for x in xs) / len(xs)), damage=md('damage'), carry=round(md('carry'), 2),
                          cornered=round(100 * sum(x['ends_cornered'] for x in xs) / len(xs)), kd=round(100 * sum(bool(x['knockdown']) for x in xs) / len(xs)),
                          kd_adv=S.median(kds) if (kds := [x['kd_adv'] for x in xs if x['kd_adv'] is not None]) else None, oki=md('oki'), drive=md('drive'), super=md('super'),
                          value=md('value'), cost=md('cost'), net=md('net')))
    by = C.defaultdict(list)
    for t in table: by[(t['char'], t['starter'], t['cond'], t['position'])].append(t)
    for grp in by.values():
        free = [t['value'] for t in grp if t['cost'] < 50]
        base = max(free) if free else None   # best meterless route from this starter, same condition and position
        for t in grp: t['spend_eff'] = round((t['value'] - base) / t['cost'], 2) if base is not None and t['cost'] >= 50 else None
    cal = dict(drive_bar=DRIVE_BAR, super_bar=SUPER_BAR, per_char={c: dict(drive_bar=round(d), super_bar=round(u)) for c, (d, u) in PER.items()}, position={str(k): v for k, v in POS.items()}, oki={f'{k[0]} {k[1]}': v for k, v in OKI.items()})
    return cal, rows, table


def main():
    db = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith('--') else 'history/sf6.db'
    arg = lambda k: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else None
    cal, rows, table = build(sqlite3.connect(f'file:{db}?mode=ro', uri=True))
    P = cal['position']
    print(f"calibration: Drive bar = {cal['drive_bar']:.0f} damage, super bar = {cal['super_bar']:.0f}; position value by wall-behind distance "
          + ', '.join(f'{P[k]:.0f}' for k in sorted(P)) + f"; {len(rows)} combos, {len(table)} route rows")
    want_c, want_s = arg('--char'), arg('--starter')
    if want_c or want_s:
        for t in sorted(table, key=lambda t: (t['cond'], t['position'], -t['net'])):
            if (want_c and t['char'] != want_c) or (want_s and t['starter'] != want_s): continue
            print(f"{t['cond']:<8} {t['position']:<9} {t['route'][:64]:<64} n={t['n']:<3} dmg {t['damage']:>5.0f} carry {t['carry']:>5.2f} "
                  f"kd {'' if t['kd_adv'] is None else format(t['kd_adv'], '+.0f'):>4} net {t['net']:>5.0f} eff {t['spend_eff']} req {t['requires']}{' standing' if t['standing_only'] else ''}")
    if arg('--json'):
        json.dump(dict(calibration=cal, routes=table), open(arg('--json'), 'w', encoding='utf-8'), indent=1)


if __name__ == '__main__':
    main()
