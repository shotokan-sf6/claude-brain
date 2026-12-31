r"""Hit confirms: how long each button gives to see the hit, and how well players use it (T-313, shog 2026-12-31; GLOSSARY.md,
"Hit confirms"; Theories #5 and #6 in sf6-coach-shog).

**The windows** (frame_data\confirm_windows.json, table confirm_windows; `cli.py confirm build`). Frames count from contact, a clean
hit on the first active frame:
  observation window   all the time there is to see the hit before the follow-up has to start
  confirm window       the number players quote. For a link: the observation window minus the first button's recovery. For a
                       cancel both windows are the same number
  link leniency        advantage on hit - the next button's startup + 1: how many frames the link itself allows
  press window         link leniency + INPUT_BUFFER: how many frames there are to press the next button. The buffer only opens the early
                       side: the last frame to press is the same, so the confirm and observation windows don't change
  cancel = hitstop + active + 1        link: observation = hitstop + hitstun - next startup
  A cancel's number counts the contact frame (the + 1), a link's doesn't: counted the cancel's way a link would be 1 more
  (Cammy 5MP 15-17f would be 16-18f). shog, 2026-12-31: keep both as players quote them.
'measured': the latest special or super seen starting out of that button, with MEASURED_N or more of them (every patch, unless the
patch notes changed the button). 'calculated': the formula. With both (shog, 2026-12-31): players mostly buffer, so a measured
window SHORT_MAX (1-2f) under the formula is a late cancel nobody made: the formula. 3f or more under it: the button closes early
(many 2HPs): measured. Over it: measured, those cancels were seen. The file keeps both numbers (`measured`, `formula`), which one
is used (`source`) and why (`basis`); `late` is how many cancels came after the first possible frame. Every input is our own:
move_frames.json (captures), the box libraries where the captures don't cover the active frames.
A button short of one has no window and says what is missing. Never FAT's, Capcom's or the wiki's number.
Under MIN_WINDOW (15f) a window can't be confirmed reliably; a cancelable 2MK can't whatever its window is.

**The numbers** (set_stats / game_stats hc_*; metrics confirm_*): how often the player commits on hit and on block, 3 separate numbers
and no combined one, each shown from 25 hits and 25 blocks (Metric.min_n). Light strings and links: the gap, hit minus block. Cancels
and Drive Rush cancels: the two shares side by side, no gap (shog, 2026-12-31: most confirms there go into a safe special or a rush):
  a chance       one use of a button (its first contact), whatever the player did next: nothing may drop one for that (T-313 check,
                 2026-12-31: buttons that hit twice only counted when they were cancelled on the first hit). A use the opponent cut
                 short (hit before the player was free) counts from the end of the cancel window on (they hadn't cancelled), before it
                 there was no choice. Hit once free again: they had the choice and did nothing
  cancels        a first contact with a button of 15f or more that hits once, cancelled into something that commits. A button that hits
                 more than once (MULTI) is left out entirely: the second hit gives more time, and it depends on spacing
  light strings  a string that opens with 2 or more lights, all hit or all blocked: its last contact cancelled into something that
                 commits. A 2MK at the end isn't judged (a 2MK isn't confirmed): the string ends at the contact before it. A string
                 is made by what the player goes on to do, so unlike a single contact it can drop out: with one light it is no string,
                 and one whose later contact went the other way (blocked, then hit; 1% of them) is left out
  links          a first contact with a button that links at 15f or more: linked on hit - a button pressed at the same time on block.
                 A button that is plus on block is left out: pressing there is pressure, not a failed confirm (by our own advantage,
                 published or not, or the typical one seen: `plus_on_block`). The 15f picks the button; once it is in, a shorter link out of it (Ken 2MP > 5MP, 14f) is a yes like any
                 other, on hit and on block (shog, 2026-12-31)
  commits        any super, or a special or target combo ender at COMMIT_ADV (-6) or worse on block, by our own numbers only: the
                 measured block advantage; where frames build measured one but doesn't publish it (it disagrees with a reference) that
                 one, for the yes or no; for a move without one (fireballs) the typical advantage seen after a blocked button was
                 cancelled into it (`follow_adv`). A DP-type move without any of our own commits by the list DP (move ids). Any other
                 unknown (stances, slides, runs) doesn't. build() settles it per move id and patch in confirm_windows.json 'commits'
  Drive Rush cancels (3 bars) are kept apart, by hit and block: buttons of 15f or more, and the 2MK (a buffer, not a confirm)
Left out: anything that starts with a punish counter or a punish (the player already knew), airborne opponents.
Only captures that mark every punish counter (counterflags, from 2026-12-04). Classic and Modern, assist combos included: the
player still has to press the button again.

  facts_from_capture(path, loaded)   one game -> {'p1' / 'p2': [contact, ...]} (FIELDS)
  store(con, set_key, dirs, facts)   the ingest step 'confirm': confirm_obs, confirm_chances and the hc_* counters
  read(db) / write(db)               every stored set from its captures: `cli.py confirm backfill --read`, then without it
  build(con)                         confirm_obs + move_frames.json -> confirm_windows.json and the table
  rescore(con)                       the hc_* counters again from confirm_chances (after a build or `frames build`; no captures)
"""
import collections as C
import datetime, functools, json, os, re, statistics, sys

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

OTHER = {'p1': 'p2', 'p2': 'p1'}
WINDOWS = 'confirm_windows.json'
MIN_WINDOW = 15      # shog, 2026-12-31: under this a hit confirm window can't be confirmed reliably
COMMIT_ADV = -6      # a special or target combo ender at this on block or worse commits
MEASURED_N = 100     # specials and supers out of a button before its latest one is its window
CANCEL_N = 10        # a button counts as cancelable from this many cancels seen (specials, supers, Drive Rush, target combos apart)
LATEST_N = 2         # the window ends at the latest frame with this many cancels on it or after it: one alone can be a misread frame
LINK_N = 5           # a real follow-up: seen comboing out of the button this often
SHORT_MAX = 2         # a measured window this much under the formula is an unseen late cancel; more: the button closes early
MULTI = 0.1          # a button that hit again in this share of the uses that weren't cancelled before a second hit hits more than once: no formula,
                     # not in the cancel and Drive Rush numbers. By button (2026-12-31): 461 of 489 never hit again, the other 28 in 28% or more
MULTI_N = 10         # from this many such uses
CUT = 'interrupted'  # next_kind of a contact whose button the opponent cut short, before the player was free
INPUT_BUFFER = 4     # a normal pressed up to this many frames before the first free frame still comes out. Measured 2026-12-31 in 2,400 captures
                     # (single presses during another normal's recovery): 0 to 4 early came out 98-99.5% of the time, 5 early 25%. Only for a
                     # normal after a normal: not measured for cancels, chains or specials
LINK_MAX = 45        # a normal started this long after contact or later isn't the link (or the press) any more
NEXT_CONTACT = 70    # the linked button connects within this many frames
ADV_N = 10            # a follow-up's typical advantage after a cancel from this many blocked ones
LATE_PRESS = 12      # a cancel pressed this many frames after contact or later could be a reaction (12-15f, Structure note #2)
BAR = 10000
LOW_BARS = 3         # Theory #6: at 3 bars or less a blocked Drive Rush cancel is a leak
LIGHT = re.compile(r'[25]L[PK]')
GROUND = re.compile(r'[1-6][LMH][PK]')
DRIVE_RUSH = re.compile(r'^(ATK_CTA_(RUSH|DASH)|DRIVE_RUSH)')   # DRIVE_RUSH: Chun-Li's and C. Viper's name for it
PRESS_BITS = 0x3F0
OD_LATE = 2          # an id that gives way to another within this many frames was the first of two buttons (moveframes.OD_LATE)
ACTS = ('SPECIAL', 'SUPER', 'ATCK')

# DP-type moves (Shoryuken-type anti-airs and invincible reversals) that commit without a block advantage of our own (shog, 2026-12-31),
# by the game's action id. The name guards the id: ids move between patches, so one only counts on a row whose label starts with it.
# A measured advantage always goes first; the versions left out here have one.
DP = {
    'Akuma': {963: 'Gou Shoryuken'},
    'Alex': {937: 'Air Knee Smash', 938: 'Air Knee Smash', 940: 'Air Knee Smash'},
    'Blanka': {975: 'Vertical Rolling', 984: 'Vertical Rolling'},
    'Chun-Li': {951: 'Tensho Kicks', 952: 'Tensho Kicks', 953: 'Tensho Kicks'},
    'Dee Jay': {955: 'Jackknife Maximum', 956: 'Jackknife Maximum'},
    'Elena': {911: 'Scratch Wheel', 912: 'Scratch Wheel'},
    'Guile': {989: 'Flash Kick', 991: 'Flash Kick', 993: 'Flash Kick'},
    'Jamie': {975: 'Arrow Kick', 976: 'Arrow Kick'},
    'Juri': {988: 'Tensenrin'},
    'Lily': {938: 'Tomahawk Buster', 939: 'Tomahawk Buster', 942: 'Tomahawk Buster', 943: 'Tomahawk Buster', 944: 'Tomahawk Buster'},
    'Mai': {1058: 'Ryuuenjin', 1059: 'Ryuuenjin'},
    'Rashid': {958: 'Spinning Mixer (OD)'},
    'Sagat': {922: 'Tiger Uppercut', 923: 'Tiger Uppercut'},
    'Yasmine': {983: 'Lipad ng Agila'},
}

FIELDS = ('frame', 'round', 'timer', 'root', 'button', 'hitstop', 'rel', 'hit', 'stun', 'chained', 'air', 'again', 'next_id', 'next_kind',
          'next_button', 'k', 'free', 'press', 'drive', 'burnout')
KEYS = tuple(f'hc_{n}_{s}_{c}' for n in ('cancel', 'light', 'link', 'drc', 'drc2mk') for s in ('hit', 'blk') for c in ('n', 'c')) + (
    'hc_drc_blk_low', 'hc_cancel_hit_late')


# ---- the measured move table, by move id
@functools.lru_cache(maxsize=2)
def _export(path, mtime):
    from . import moveframes as MF
    return MF.load_export(os.path.dirname(path))


def export():
    from . import framedata, moveframes as MF
    p = os.path.join(framedata.ref_dir(), MF.EXPORT)
    return _export(p, os.path.getmtime(p)) if os.path.exists(p) else {}


@functools.lru_cache(maxsize=256)
def _index(path, mtime, char, patch):
    by = (_export(path, mtime).get('characters') or {}).get(char) or {}
    use = patch if patch in by else max(by, default=None)
    return {r['id']: r for r in by.get(use, ())}


def index(char, patch=None):
    """{move id: its move_frames row} of one character on a patch (the newest when the patch has none)."""
    from . import framedata, moveframes as MF
    p = os.path.join(framedata.ref_dir(), MF.EXPORT)
    return _index(p, os.path.getmtime(p), char, patch) if os.path.exists(p) else {}


def button_of(row):
    """'5MP' for a ground normal's row, None for anything else (target combo parts, specials, air normals)."""
    i = (row or {}).get('input') or ''
    return i if (row or {}).get('kind') == 'normal' and GROUND.fullmatch(i) else None


def sibling(ix, mid, name):
    """(move id, its row) for an id move_frames has no row for: the one special that lists it among its parts under
    the same raw name (Ingrid 900 -> Sun Shot 904). The id as it is when none or several do."""
    r = ix.get(mid)
    if r or not name: return mid, r
    c = [x for x in ix.values() if x.get('kind') == 'special' and x.get('name') == name and mid in (x.get('parts') or ())]
    return (c[0]['id'], c[0]) if len(c) == 1 else (mid, r)


def value(row, field, few=False):
    """A measured value of a move_frames row; few=True takes one from few samples too."""
    f = ((row or {}).get('fields') or {}).get(field) or {}
    v = f.get('value')
    return v if isinstance(v, (int, float)) and (few or not f.get('few')) else None


def commits(kind, row, settled=None):
    """Does a cancel into this move commit? Any super; a special or target combo at COMMIT_ADV or worse on block, by our own
    measured advantage (its typical one when it varies with spacing). settled: the windows file's {move id: {'commits', ...}} for
    the character and patch (settle()), which goes first. None: we have no advantage for it."""
    if kind == 'super': return True
    if kind not in ('special', 'target combo'): return False
    x = (settled or {}).get(str((row or {}).get('id')))
    if x: return bool(x['commits'])
    v = value(row, 'block_adv', few=True)
    return None if v is None else v <= COMMIT_ADV


def follow_adv(con):
    """{(char, patch, move id): [advantage]} of specials and target combos a blocked button was cancelled into, as the opponent left
    blockstun (after_block.measured_adv, the first exit from that move within 3 seconds)."""
    exits = C.defaultdict(list)
    for rid, rnd, t, a, mv, adv in con.execute('SELECT replay_id, round, round_timer, attacker_id, move, measured_adv FROM after_block WHERE measured_adv BETWEEN -60 AND 40'):
        exits[(rid, rnd, a)].append((t, re.split(r' \([1-6][LMH][PK]', mv or '')[0], adv))   # 'Swing Combination (5HP~HK)' -> its name
    out = C.defaultdict(list)
    for ch, patch, rid, rnd, t, p, mid in con.execute("SELECT c.char, g.patch, c.replay_id, c.round, c.round_timer, c.player_id, c.next_id FROM confirm_chances c JOIN games g USING (replay_id) "
                                                     "WHERE c.kind = 'button' AND c.hit = 0 AND c.cancel = 1 AND c.next_kind IN ('special', 'target combo')"):
        lab = (index(ch, patch).get(mid) or {}).get('label')
        adv = next((a for u, mv, a in exits.get((rid, rnd, p), ()) if lab and mv == lab and t - 3 <= u <= t), None)
        if adv is not None: out[(ch, patch, mid)].append(adv)
    return out


def is_dp(char, row):
    """A DP-type move of the list DP: the id, and the name it had when it was listed."""
    name = DP.get(char, {}).get(row['id'])
    return bool(name and (row.get('label') or '').startswith(name))


def settle(con):
    """{char: {patch: {move id: {'commits': 0 / 1, 'by': measured / not published / DP list / after a cancel, 'adv', 'n'}}}} for every special
    and target combo. A value frames build keeps back is used for the yes or no and never written out."""
    kept = {(ch, p, m): v for ch, p, m, v in con.execute("SELECT char, patch, move_id, value FROM move_frames WHERE field = 'block_adv'") if isinstance(v, (int, float))}
    seen, out = follow_adv(con), {}
    for ch, by in (export().get('characters') or {}).items():
        for patch, rows in by.items():
            for r in rows:
                if r.get('kind') != 'special' and '~' not in (r.get('input') or ''): continue
                v, k = value(r, 'block_adv', few=True), (ch, patch, r['id'])
                f = ((r.get('fields') or {}).get('block_adv') or {})
                if v is not None: x = dict(commits=int(v <= COMMIT_ADV), by='measured', adv=v, n=f.get('n'))
                elif k in kept: x = dict(commits=int(kept[k] <= COMMIT_ADV), by='not published')
                elif is_dp(ch, r): x = dict(commits=1, by='DP list')
                elif len(seen.get(k, ())) >= ADV_N: m = statistics.median(seen[k]); x = dict(commits=int(m <= COMMIT_ADV), by='after a cancel', adv=m, n=len(seen[k]))
                else: continue
                out.setdefault(ch, {}).setdefault(patch, {})[str(r['id'])] = x
    return out


def settled(char, patch, doc=None):
    """The windows file's commits for one character on a patch (as index(): the newest when it has none for that patch)."""
    by = ((doc or load()).get('commits') or {}).get(char) or {}
    return by.get(patch if patch in by else max(by, default=None)) or {}


# ---- one capture
def _cmd(name):
    """'5HP' of ATK_5HP_PART."""
    t = (name or '').split('_')
    return t[1] if len(t) > 1 and t[0] == 'ATK' else None


def next_kind(name, row, act, char):
    """special / super / drive rush / drive impact / target combo / normal / throw / other / None (nothing, walking, a jump ...)."""
    import shared_core_analyze as A
    n = name or ''
    if DRIVE_RUSH.match(n): return 'drive rush'
    if n.startswith('ATK_CTA'): return 'drive impact'
    if act == 'SUPER' or n.startswith(('SA', 'CAA')): return 'super'
    if '~' in ((row or {}).get('input') or ''): return 'target combo'
    if button_of(row): return 'normal'
    if n.startswith('NG'): return 'throw'
    if act == 'SPECIAL' or A.special_split(n)[0]: return 'special'
    return 'other' if act == 'ATCK' else None


def facts_from_capture(path, loaded=None, patch=None):
    """{'p1': [contact], 'p2': [contact]}: every contact of a ground button, each as FIELDS says. frame: the capture's 'i';
    root / next_id: the game's own move ids; rel: the button's action frames up to the contact (hitstop left out); k: frames from
    contact to the next action; free: frames from contact to the button's let-go; press: frames from contact to the last attack button
    pressed before the next action; again: the button hit once more. A contact the opponent cut short (hit before the button let go, k < free) has next_kind CUT."""
    import shared_core_analyze as A
    from . import actionids as AID
    if loaded: d, char, _ = loaded
    else:
        d = A.load_capture(path); char, _ = A.label_capture(d)
    fr, N = d['frames'], len(d['frames'])
    info = d.get('info') or {}
    patch = patch or AID.patch_of_replay(info.get('replay_id'))
    names = d.get('raw_move_names') or d.get('move_names') or {}
    out = {}
    for s in ('p1', 'p2'):
        o, ix, nm = OTHER[s], index(char.get(s), patch), names.get(s) or {}
        out[s] = L = []

        def rid(k):
            v = fr[k][s].get('raw_action_id')
            v = fr[k][s].get('action_id') if v is None else v
            return v % 100000 if v is not None and v >= 900000 else v

        name = lambda k: nm.get('%04d' % rid(k), '') if rid(k) is not None else ''
        af = lambda k: fr[k][s].get('action_frame') or 0

        def later_part(k, root):
            """The id at k is a later part of the button `root` (Marisa's 4HP goes on as ATK_4HP_PART): it has no input of its own."""
            r = ix.get(rid(k)) or {}
            return not r.get('input') and _cmd(name(k)) is not None and _cmd(name(k)) in (_cmd(nm.get('%04d' % root, '')), button_of(ix.get(root)))

        for j in range(3, N - 2):
            p, q = fr[j][s], fr[j][o]
            if (p.get('hitstop') or 0) <= (fr[j - 1][s].get('hitstop') or 0) or (p.get('hitstop') or 0) < 5: continue
            hit, blk = ((q.get(x) or 0) > 0 and (q.get('hitstop') or 0) > 0 for x in ('hitstun', 'blockstun'))
            if hit == blk or (p.get('posY') or 0) > 0.01: continue
            if not name(j).startswith('ATK_') and not button_of(ix.get(rid(j))): continue
            rnd, same = fr[j]['round'], lambda k: 0 <= k < N and fr[k]['round'] == fr[j]['round']
            # back to where the button started, over its earlier parts
            a, root, rel = j, rid(j), 0
            while True:
                b = a
                while same(b - 1) and rid(b - 1) == rid(a) and af(b - 1) <= af(b): b -= 1
                rel += af(a) - af(b)
                if button_of(ix.get(rid(a))) or not same(b - 1) or rid(b - 1) == rid(a) or not later_part(a, rid(b - 1)): break
                a = b - 1; root = rid(a); rel += 1
            btn = button_of(ix.get(root))
            if not btn: continue
            # forward to the next action
            k = j + 1
            while k < N and k < j + 75 and same(k) and (rid(k) == rid(k - 1) and af(k) >= af(k - 1) or rid(k) != rid(k - 1) and later_part(k, root)): k += 1
            if k >= N or k >= j + 75 or not same(k): continue
            n, last = fr[k][s], fr[k - 1][s]
            free = (p.get('hitstop') or 0) + (last.get('margin_frame') or 0) - af(j) if rid(k - 1) == rid(j) else (k - 1 - j) + (last.get('margin_frame') or 0) - af(k - 1)
            hurt = bool(n.get('hitstun') or n.get('blockstun'))   # hit or made to block: before the button let go it was cut short, after it they had done nothing
            cut = hurt and k - j < free
            e = k
            for m in range(k + 1, min(N, k + OD_LATE + 1)):   # the second button of an OD a frame late: the move it became
                if hurt or not same(m) or rid(m) == rid(k) or fr[m][s].get('act_st_name') not in ACTS: continue
                x = next_kind(name(m), ix.get(rid(m)), fr[m][s].get('act_st_name'), char.get(s))
                if x in ('super', 'drive rush') or x == 'special' and rid(m) in ix:   # not a later part of the same move (Mai 900 goes on as 901)
                    e = m; break
            to, row = sibling(ix, rid(e), name(e))
            nk = CUT if cut else None if hurt else next_kind(name(e), row, fr[e][s].get('act_st_name'), char.get(s))
            more = 0
            for m in range(j + 1, k): more += fr[m][s].get('hitstop', 0) > (fr[m - 1][s].get('hitstop') or 0)
            press = [m - j for m in range(max(1, j - 14), k + 1) if (fr[m][s].get('input') or 0) & ~(fr[m - 1][s].get('input') or 0) & PRESS_BITS]
            q0 = fr[j - 1][o]
            L.append((fr[j].get('i', j), rnd, fr[j].get('round_timer'), root, btn, p['hitstop'], rel, int(hit), q.get('hitstun') if hit else q.get('blockstun'),
                      int((q0.get('hitstun') or 0) > 0 or (q0.get('blockstun') or 0) > 0), int((q.get('posY') or 0) > 0.01), int(more > 0), to if nk and not cut else None, nk,
                      None if hurt else button_of(row), k - j, free, press[-1] if press else None, p.get('drive') or 0, int(bool(p.get('burnout')))))
    return out


# ---- chances to confirm
def _rows(contacts):
    return [dict(zip(FIELDS, x)) for x in contacts]


def cancelled(x):
    """The next action started before the button let go: out of the button, not after it."""
    return x['next_kind'] not in (None, CUT) and x['k'] < x['free'] - 1


def uses(contacts):
    """One dict per use of a button, in order: its first contact, with what came next (and when) read at its last one. A second hit of
    the same use isn't a new chance and never makes the first one disappear."""
    out, prev = [], None
    for x in _rows(contacts):
        if prev and prev['again'] and prev['root'] == x['root'] and prev['round'] == x['round'] and x['frame'] - prev['frame'] < prev['k']:
            out[-1].update({k: x[k] for k in ('k', 'free', 'press', 'next_id', 'next_kind', 'next_button')}, hits=out[-1]['hits'] + 1, last_hit=x['hit'], end=x['frame'])
        else: out.append(dict(x, hits=1 + x['again'], last_hit=x['hit'], end=x['frame']))
        prev = x
    return out


def chances(contacts, known=lambda x: None):
    """[chance] of one player in one game, in order. known(contact) -> the hit kind of a combo that starts there and whether it is a
    punish: (kind, punish) or None. kind 'button': one first contact; 'lights': a string that opens with 2 or more lights, all hit or
    all blocked, read at its last contact (light, light, 5HP > special commits; a 2MK at the end is left off).
    What the player did next never decides whether a single contact is a chance. A string is made by it: one light is none, and one with a
    later contact that went the other way is left out."""
    xs = uses(contacts)
    for x, y in zip(xs, xs[1:] + [None]):
        x['next'] = y if y and y['round'] == x['round'] else None
        x['known'] = known(x) if x['hit'] else None
    strings, cur = [], []
    for x in xs:
        if not x['chained'] or not cur or x['round'] != cur[-1]['round'] or x['frame'] - cur[-1]['end'] > NEXT_CONTACT: cur = []; strings.append(cur)
        cur.append(x)

    def one(x, kind, n, start, punish):
        normal = x['next_kind'] == 'normal' and x['free'] - 1 <= x['k'] <= LINK_MAX
        y = x['next']
        return dict(kind=kind, lights=n, frame=x['frame'], round=x['round'] + 1, round_timer=x['timer'], move_id=x['root'], button=x['button'], hit=x['hit'],
                    start_kind=start, punish=int(bool(punish)), next_id=x['next_id'], next_kind=x['next_kind'], next_button=x['next_button'],
                    cancel=int(cancelled(x)), frames=x['k'], free=x['free'], press=x['press'], drive=x['drive'], burnout=x['burnout'],
                    pressed=int(normal), linked=int(bool(normal and x['hit'] and y and y['button'] == x['next_button'] and y['hit'] and y['chained']
                                                         and y['frame'] - x['end'] < NEXT_CONTACT)))

    out = []
    for st in strings:
        x = st[0]
        if x['chained'] or x['air']: continue   # the opponent was already in stun from something that isn't a button here
        start = x['known'][0] if x['known'] else None
        out.append(one(x, 'button', None, start, x['known'] and x['known'][1]))
        run = []
        for y in st:
            if not LIGHT.fullmatch(y['button']) or y['air'] or y['hit'] != x['hit']: break
            run.append(y)
        if len(run) < 2: continue
        while st[-1]['button'] == '2MK': st.pop()   # a 2MK isn't confirmed: the string ends at the contact before it
        if any({y['hit'], y['last_hit']} != {x['hit']} for y in st): continue   # a later contact went the other way
        out.append(one(st[-1], 'lights', len(run), start, any(y['known'] and y['known'][1] for y in st)))
    return out


def observations(contacts):
    """{move id: Counter} of one player's contacts, what the windows are measured from. Keys: 'c|kind|hitstop|rel|k' a cancel's
    start, 'a|ran' / 'a|again' uses that weren't cancelled before a second hit could come and the ones that did hit again, 'l|next id|frames of stun left|comboed' a normal started after
    the button (the stun its startup has to fit in), 'h|hitstop|rel' contacts by active frame."""
    out = C.defaultdict(C.Counter)
    for x in uses(contacts):
        two = x['hits'] > 1
        if two or not cancelled(x) and x['next_kind'] != CUT: out[x['root']]['a|ran'] += 1; out[x['root']]['a|again'] += two
    rows = _rows(contacts)
    for x, y in zip(rows, rows[1:] + [None]):
        o = out[x['root']]
        o[f"h|{x['hitstop']}|{x['rel']}"] += 1
        if x['again'] or x['next_kind'] in (None, CUT): continue
        if cancelled(x): o[f"c|{x['next_kind']}|{x['hitstop']}|{x['rel']}|{x['k']}"] += 1
        elif x['hit'] and not x['air'] and not x['chained'] and x['next_button'] and y and y['round'] == x['round'] and y['root'] == x['next_id'] and y['hit'] and y['frame'] - x['frame'] < NEXT_CONTACT:
            o[f"l|{x['next_id']}|{x['hitstop'] + (x['stun'] or 0) - x['k']}|{y['chained']}"] += 1
    return out


# ---- the windows
def windows_path():
    from . import framedata
    return os.path.join(framedata.ref_dir(), WINDOWS)


@functools.lru_cache(maxsize=2)
def _load(path, mtime):
    return json.load(open(path, encoding='utf-8'))


def load(path=None):
    p = path or windows_path()
    return _load(p, os.path.getmtime(p)) if os.path.exists(p) else {}


def window_of(char, button, doc=None):
    return (((doc or load()).get('characters') or {}).get(char) or {}).get(button)


def unconfirmable(button, window):
    """Why a window can't be confirmed reliably, None when it can."""
    if button == '2MK': return 'a cancelable 2MK is not confirmed on one hit'
    if window is not None and window < MIN_WINDOW: return f'under {MIN_WINDOW}f'
    return None


@functools.lru_cache(maxsize=64)
def _boxes(char):
    from . import framedata
    p = os.path.join(framedata.ref_dir(), re.sub(r'[^a-z]', '', char.lower()) + '_boxes.json')
    return json.load(open(p, encoding='utf-8')).get('moves') or {} if os.path.exists(p) else {}


def active_frames(char, row):
    """(active frames, source): measured from captures, else counted in the box library (frames with a hitbox, without a gap: a
    button that goes off and on again is multi-hit). (None, None) when neither has it."""
    v = value(row, 'active')
    if v: return v, 'captures'
    fr = sorted(int(k) for k, x in ((_boxes(char).get(str(row['id'])) or {}).get('per_frame') or {}).items() if x.get('hit'))
    return (len(fr), 'boxes') if fr and fr[-1] - fr[0] + 1 == len(fr) else (None, None)


def _pool(con, patch, char):
    """({root id: Counter} on the patch, on every patch) from confirm_obs, by the ids of `patch`: an id the patch moved (movelabels.MOVED,
    C. Viper's 6HK was 636 and is 637) counts for the move it was."""
    from . import movelabels as MV
    now, ever = C.defaultdict(C.Counter), C.defaultdict(C.Counter)
    for mid, obs, p in con.execute('SELECT o.move_id, o.obs, s.patch FROM confirm_obs o JOIN sets s USING (set_key) WHERE o.char = ?', (char,)):
        d = C.Counter(json.loads(obs))
        if char in MV.MOVED and p != patch:
            if not p or p == 'mixed': continue   # one set on both patches: its ids can be either
            mid = MV.move_id(char, mid, p, patch)
            if mid is None: continue
            t = C.Counter()
            for key, n in d.items():
                x = key.split('|')
                if x[0] == 'l': x[1] = str(MV.move_id(char, int(x[1]), p, patch))
                t['|'.join(x)] += n
            d = t
        ever[mid].update(d)
        if p == patch: now[mid].update(d)
    return now, ever


def latest_cancel(obs, hitstop, rel):
    """(the latest frame a special or super started, how many were seen, how many came after the first possible frame) for hits and
    blocks on the first active frame."""
    k = C.Counter()
    for key, n in obs.items():
        t = key.split('|')
        if t[0] == 'c' and t[1] in ('special', 'super') and int(t[2]) == hitstop and int(t[3]) == rel: k[int(t[4])] += n
    n, last = 0, None
    for x in sorted(k, reverse=True):
        n += k[x]
        if n >= LATEST_N: last = x; break
    return last, sum(k.values()), sum(k.values()) - (k[min(k)] if k else 0)


def choose(measured, formula):
    """(window, source, why that one) of a cancel's measured and calculated window, either of them None (shog, 2026-12-31)."""
    if measured is None: return formula, 'calculated' if formula is not None else None, f'under {MEASURED_N} cancels seen' if formula is not None else None
    if formula is None: return measured, 'measured', 'no formula: multi-hit, or a frame value is missing'
    d = formula - measured
    if d == 0: return measured, 'measured', 'both agree'
    if d < 0: return measured, 'measured', f'{-d}f over the formula: the late cancels were seen'
    if d <= SHORT_MAX: return formula, 'calculated', f'measured {d}f shorter: a late cancel nobody made'
    return measured, 'measured', f'{d}f under the formula: closes early'


def button_windows(char, rows, now, ever):
    """One button's windows. rows: its move_frames rows (the plain press and its chained versions); now / ever: _pool()."""
    main = max(rows, key=lambda r: (r['starts'], -r['id']))
    ids = {r['id'] for r in rows}
    out = dict(move_id=main['id'], label=main.get('label'))
    ran = sum(ever[i]['a|ran'] for i in ids)
    again = sum(ever[i]['a|again'] for i in ids)
    hs, st, tot = value(main, 'hitstop_hit') or value(main, 'hitstop_block'), value(main, 'startup'), value(main, 'total')
    if hs is None:   # the hitstop seen most
        c = C.Counter()
        for key, n in ever[main['id']].items():
            if key[0] == 'h': c[int(key.split('|')[1])] += n
        if sum(c.values()) >= 10 and c.most_common(1)[0][1] >= 0.8 * sum(c.values()): hs = c.most_common(1)[0][0]
    act, act_src = active_frames(char, main)
    multi = ran >= MULTI_N and again / ran > MULTI
    out.update(hitstop=hs, active=act, active_source=act_src, multi_hit=multi)
    kinds = C.Counter()
    for i in ids:
        for key, n in ever[i].items():
            if key[0] == 'c': kinds[key.split('|')[1]] += n
    if sum(kinds[k] for k in ('special', 'super', 'drive rush')) >= CANCEL_N:
        rel = None if st is None else st - 1
        calc = hs + act + 1 if hs is not None and act is not None and not multi else None
        seen = now if main.get('changed_in') else ever   # every patch, unless the patch notes changed the button
        k, n, late = latest_cancel(seen[main['id']], hs, rel) if hs is not None and rel is not None else (None, 0, 0)
        meas = k + 1 if k is not None and n >= MEASURED_N else None
        w, source, basis = choose(meas, calc)
        c = dict(window=w, source=source, basis=basis, measured=meas, formula=calc, n=n, late=late)
        if w is None: c['missing'] = 'multi-hit' if multi else ', '.join(x for x, v in (('hitstop', hs), ('active frames', act)) if v is None)
        why = unconfirmable(button_of(main), w)
        c.update(confirmable=int(w is not None and why is None), why=why or ('hits more than once: not in the numbers' if multi else None))
        out['cancel'] = c
    adv = value(main, 'hit_adv')
    out['block_adv'] = value(main, 'block_adv')
    if adv is not None and None not in (hs, st, tot) and not multi: out['_link'] = dict(adv=adv, stun=adv + tot - st + 1, hs=hs, recovery=tot - st - act + 1 if act else None)
    return out


def plus_on_block(con, patch):
    """{(char, move id): (1 / 0, by)}: is a ground button plus on block on the patch, by the value frames build measured but doesn't publish
    ('not published'), else by the median advantage as the opponent left blockstun ('seen', ADV_N or more). For the yes or no
    only: the numbers are never written out."""
    out, seen = {}, C.defaultdict(list)
    for ch, mv, adv in con.execute('SELECT CASE WHEN a.attacker_id = g.p1_player_id THEN g.p1_char ELSE g.p2_char END, a.move, a.measured_adv FROM after_block a JOIN games g USING (replay_id) '
                                   'WHERE a.measured_adv BETWEEN -60 AND 40 AND g.patch = ? AND length(a.move) = 3', (patch,)): seen[(ch, mv)].append(adv)
    for ch, by in (export().get('characters') or {}).items():
        for r in by.get(patch) or ():
            adv = seen.get((ch, button_of(r)), ())
            if len(adv) >= ADV_N: out[(ch, r['id'])] = int(statistics.median(adv) > 0), 'seen'
    for ch, mid, v in con.execute("SELECT char, move_id, value FROM move_frames WHERE field = 'block_adv' AND patch = ?", (patch,)):
        if isinstance(v, (int, float)): out[(ch, mid)] = int(v > 0), 'not published'
    return out


def link_windows(b, ids, by_button, ever):
    """The button's real follow-ups on a clean hit: normals whose startup fits its advantage and that were seen comboing LINK_N times."""
    x = b.pop('_link', None)
    if not x or x['recovery'] is None: return []
    seen = C.Counter()
    for i in ids:
        for key, n in ever[i].items():
            t = key.split('|')
            if t[0] == 'l' and t[3] == '1' and t[1].isdigit(): seen[int(t[1])] += n
    out = []
    for btn, (r, rids) in by_button.items():
        s = value(r, 'startup'); n = sum(seen[i] for i in rids)
        if s is None or s > x['adv'] or n < LINK_N: continue
        obs = x['hs'] + x['stun'] - s
        w = obs - x['recovery']
        out.append(dict(to=btn, move_id=r['id'], startup=s, observation=obs, window=w, leniency=x['adv'] - s + 1, press_window=x['adv'] - s + 1 + INPUT_BUFFER, n=n, confirmable=int(w >= MIN_WINDOW)))
    return sorted(out, key=lambda e: (-e['window'], e['to']))


def build(con, folder=None, write_file=True, write_table=True):
    """Every character's windows on the newest patch -> confirm_windows.json and the table. Returns the document."""
    from . import framedata
    ex = export()
    chars, plus = {}, {}
    for char, by in sorted((ex.get('characters') or {}).items()):
        patch = max(by)
        rows = C.defaultdict(list)
        for r in by[patch]:
            if button_of(r): rows[button_of(r)].append(r)
        now, ever = _pool(con, patch, char)
        main = {b: (max(rs, key=lambda r: (r['starts'], -r['id'])), {r['id'] for r in rs}) for b, rs in rows.items()}
        if patch not in plus: plus[patch] = plus_on_block(con, patch)
        chars[char] = d = {}
        for b, rs in sorted(rows.items(), key=lambda kv: button_order(kv[0])):
            w = button_windows(char, rs, now, ever)
            links = link_windows(w, main[b][1], main, ever)
            if links:
                w['links'] = links   # plus on block: 1 / 0, None when we don't know; by which of our numbers
                w['plus'], w['plus_by'] = (int(w['block_adv'] > 0), 'measured') if w['block_adv'] is not None else plus[patch].get((char, w['move_id']), (None, None))
            if 'cancel' in w or links: d[b] = w
    doc = dict(version=1, built=datetime.date.today().isoformat(), patch=max((max(by) for by in (ex.get('characters') or {}).values()), default=None),
               source='SHOTOKAN: measured from replay captures and our own box libraries (T-313).',
               note=('Frames from contact, a clean hit on the first active frame. cancel.window = the hit confirm window and the hit observation window of a '
                     'cancel (hitstop + active + 1, the contact frame included); links: observation = hitstop + hitstun - next startup, window = observation - '
                     "the first button's recovery (the contact frame not included: counted like a cancel, a link's window is 1 more); leniency = advantage on hit - next startup + 1, press_window = leniency + "
                     f'{INPUT_BUFFER} (a normal pressed up to {INPUT_BUFFER} frames early still comes out; the last frame to press stays the same, so window and observation do too). '
                     "source 'measured': the "
                     f'latest of {MEASURED_N}+ specials and supers seen; calculated: the formula on our own measured frames; measured 1-{SHORT_MAX}f under the formula: the formula '
                     f'is used, more: the measured one (basis says why). Under {MIN_WINDOW}f, and any '
                     'cancelable 2MK: not confirmable reliably. multi_hit: hits more than once, not in the cancel numbers. plus: is the button plus on block (then its links are not judged; null: not known). commits: does cancelling into this move id commit (-6 or worse on block; every super does).'),
               characters=chars, commits=settle(con))
    if write_file:
        p = os.path.join(folder or framedata.ref_dir(), WINDOWS)
        with open(p + '.tmp', 'w', encoding='utf-8') as fh: json.dump(doc, fh, indent=1, ensure_ascii=False)
        os.replace(p + '.tmp', p); _load.cache_clear()
    if write_table:
        con.execute('DELETE FROM confirm_windows')
        for char, d in chars.items():
            for b, w in d.items():
                c = w.get('cancel')
                if c: con.execute('INSERT INTO confirm_windows (patch, char, button, move_id, kind, follow_up, confirm_window, observation_window, leniency, source, measured_window, formula_window, basis, n, confirmable, why, block_adv) '
                                  "VALUES (?,?,?,?,'cancel','',?,?,NULL,?,?,?,?,?,?,?,?)", (doc['patch'], char, b, w['move_id'], c['window'], c['window'], c['source'], c['measured'], c['formula'], c['basis'], c['n'], c['confirmable'],
                                                                                   c['why'] or (f"no window: {c['missing']}" if c.get('missing') else None), w['block_adv']))
                con.executemany('INSERT INTO confirm_windows (patch, char, button, move_id, kind, follow_up, confirm_window, observation_window, leniency, press_window, source, n, confirmable, why, block_adv) '
                                "VALUES (?,?,?,?,'link',?,?,?,?,?,'calculated',?,?,?,?)", [(doc['patch'], char, b, w['move_id'], e['to'], e['window'], e['observation'], e['leniency'], e['press_window'], e['n'],
                                                                                          e['confirmable'], None if e['confirmable'] else f'under {MIN_WINDOW}f', w['block_adv']) for e in w.get('links', ())])
    return doc


def button_order(b):
    return ('5', '2', '6', '3', '4', '1').index(b[0]), 'LMH'.index(b[1]), b[2] == 'K'


# ---- the stat
def judged(char, doc=None):
    """(buttons that hit once and whose cancel can be confirmed, {button that links into something at 15f+ and isn't plus on block})."""
    by = ((doc or load()).get('characters') or {}).get(char) or {}
    cancels = {b for b, w in by.items() if (w.get('cancel') or {}).get('confirmable') and not w.get('multi_hit')}
    links = {b for b, w in by.items() if any(e['confirmable'] for e in w.get('links', ())) and w.get('plus') == 0}
    return cancels, links


def count(rows, char, patch, doc=None):
    """The hc_* counters of one player's chances (dicts with confirm_chances' columns) on one character and patch."""
    m = dict.fromkeys(KEYS, 0)
    cancels, links = judged(char, doc); ix, ok = index(char, patch), settled(char, patch, doc)

    def add(what, x, yes):
        s = 'hit' if x['hit'] else 'blk'
        m[f'hc_{what}_{s}_n'] += 1; m[f'hc_{what}_{s}_c'] += int(bool(yes))
    for x in rows:
        if x['punish']: continue
        cut = x['next_kind'] == CUT
        early = cut and x['frames'] < (((window_of(char, x['button'], doc) or {}).get('cancel') or {}).get('window') or 0)   # cut short while a cancel could still come
        go = bool(x['cancel'] and commits(x['next_kind'], ix.get(x['next_id']), ok))
        if x['kind'] == 'lights':
            if not early: add('light', x, go)
            continue
        b = x['button']
        if b in cancels and not early:
            add('cancel', x, go)
            m['hc_cancel_hit_late'] += int(go and x['hit'] and (x['press'] or 0) >= LATE_PRESS)
        if b in links and not cut: add('link', x, x['linked'] if x['hit'] else x['pressed'])   # any link of the button, the ones under 15f too
        if not early and (b in cancels or b == '2MK' and 'cancel' in (window_of(char, b, doc) or {})) and x['drive'] >= BAR and not x['burnout']:
            rush = x['cancel'] and x['next_kind'] == 'drive rush'
            add('drc2mk' if b == '2MK' else 'drc', x, rush)
            if rush and not x['hit'] and b != '2MK': m['hc_drc_blk_low'] += int(x['drive'] < (LOW_BARS + 1) * BAR)
    return m


COLS = ('kind', 'lights', 'frame', 'round', 'round_timer', 'move_id', 'button', 'hit', 'start_kind', 'punish', 'next_id', 'next_kind', 'next_button',
        'cancel', 'frames', 'free', 'press', 'drive', 'burnout', 'pressed', 'linked')


def _write(con, set_key, rids, per):
    """set_stats / game_stats from {(replay_id, player_id, char): counters}; the set's other games (rids) end up without any."""
    q = ','.join('?' * len(KEYS)); tot = C.defaultdict(C.Counter)
    con.execute(f'DELETE FROM set_stats WHERE set_key = ? AND metric IN ({q})', (set_key, *KEYS))
    con.executemany(f'DELETE FROM game_stats WHERE replay_id = ? AND metric IN ({q})', [(r, *KEYS) for r in rids])
    for (rid, p, ch), m in per.items():
        tot[p].update(m)
        con.executemany('INSERT INTO game_stats (set_key, replay_id, player_id, character, metric, value) VALUES (?,?,?,?,?,?)', [(set_key, rid, p, ch, k, v) for k, v in m.items()])
    con.executemany('INSERT INTO set_stats (set_key, player_id, metric, value) VALUES (?,?,?,?)', [(set_key, p, k, v) for p, m in tot.items() for k, v in m.items()])
    return {p: dict(m) for p, m in tot.items()}


def _games(con, set_key):
    return con.execute('SELECT replay_id, capture_file, p1_player_id, p2_player_id, p1_char, p2_char, patch FROM games WHERE set_key = ? ORDER BY game_no', (set_key,)).fetchall()


def recount(con, set_key):
    """The set's counters from its stored chances; games without every punish counter marked have none."""
    from . import counterflags
    ok = counterflags.flagged(con, set_key)
    rows = C.defaultdict(list)
    for r in con.execute(f"SELECT replay_id, player_id, {', '.join(COLS)} FROM confirm_chances WHERE set_key = ?", (set_key,)):
        rows[(r[0], r[1])].append(dict(zip(COLS, r[2:])))
    games = _games(con, set_key)
    per = {(rid, p, ch): count(rows.get((rid, p), ()), ch, patch) for rid, _, p1, p2, c1, c2, patch in games if rid in ok
           for p, ch in ((p1, c1), (p2, c2)) if p is not None}
    return _write(con, set_key, [g[0] for g in games], per)


def store(con, set_key, extra_dirs=(), facts=None):
    """The ingest step 'confirm' (after the hits are in): {player_id: counters}."""
    import paths
    from . import counterflags
    facts = facts or {}
    ok = counterflags.flagged(con, set_key)
    for t in ('confirm_obs', 'confirm_chances'): con.execute(f'DELETE FROM {t} WHERE set_key = ?', (set_key,))
    kind = C.defaultdict(list)
    for rid, rnd, t, p, k, sit in con.execute('SELECT replay_id, round, round_timer, attacker_id, hit_kind, situation FROM hits WHERE set_key = ?', (set_key,)):
        kind[(rid, rnd, t, p)].append((k, k == 'punish counter' or sit == 'punish'))
    obs = C.defaultdict(lambda: C.defaultdict(C.Counter))
    for rid, cap, p1, p2, c1, c2, patch in _games(con, set_key):
        f = facts.get(rid)
        if f is None:
            path = cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid, extra_dirs) or paths.find_capture(rid, extra_dirs)
            if not path: raise FileNotFoundError(f'no capture for {rid}')
            f = facts_from_capture(path, patch=patch)
        for s, p, o, ch in (('p1', p1, p2, c1), ('p2', p2, p1, c2)):
            if p is None: continue
            for mid, c in observations(f[s]).items(): obs[(p, ch)][mid].update(c)
            if rid not in ok: continue
            known = lambda x: max(kind.get((rid, x['round'] + 1, x['timer'], p), ()), key=lambda y: y[1], default=None)
            con.executemany(f"INSERT INTO confirm_chances (set_key, replay_id, player_id, opp_id, char, {', '.join(COLS)}) VALUES (?,?,?,?,?,{','.join('?' * len(COLS))})",
                            [(set_key, rid, p, o, ch, *(x[c] for c in COLS)) for x in chances(f[s], known)])
    con.executemany('INSERT INTO confirm_obs (set_key, player_id, char, move_id, obs) VALUES (?,?,?,?,?)',
                    [(set_key, p, ch, mid, json.dumps(dict(sorted(c.items())), separators=(',', ':'))) for (p, ch), by in obs.items() for mid, c in by.items()])
    return recount(con, set_key)


def rescore(con, only=None, tick=None):
    """Every set's hc_* counters from its stored chances (no captures); the caller commits unless tick does. Returns the number of sets."""
    keys = [r[0] for r in con.execute('SELECT DISTINCT set_key FROM confirm_chances')] if not only else [only] if isinstance(only, str) else list(only)
    for k in keys:
        recount(con, k)
        if tick: tick()
    return len(keys)


# ---- the stored sets
def cache_path():
    import paths
    return os.path.join(paths.HOME, 'work', 'confirm-backfill', 'cache.db')


def _job(a):
    import pickle, zlib
    rid, path, patch, sig, _ = a
    try:
        import paths  # noqa: F401  loads tools\.env (SF6_MOVES) before the analyzer reads it
        return rid, sig, zlib.compress(pickle.dumps(facts_from_capture(path, patch=patch), 4), 1), None
    except Exception as e:
        return rid, sig, None, f'{type(e).__name__}: {e}'


def plan(con, only=None):
    """{set_key: [(replay_id, capture path or None, the game's patch)]}: what turnsfill._read goes through (its third field reaches _job)."""
    import paths
    keys = {only} if isinstance(only, str) else set(only) if only else None
    out = {}
    for k, rid, cap, patch in con.execute('SELECT set_key, replay_id, capture_file, patch FROM games ORDER BY set_key, game_no').fetchall():
        if keys is not None and k not in keys: continue
        out.setdefault(k, []).append((rid, cap if cap and os.path.exists(cap) else paths.find_capture(cap or rid) or paths.find_capture(rid), patch))
    return out


def read(db, only=None, workers=None, cache=None, say=print):
    """The reading part: every capture once, into the cache (no lock, sf6.db read-only; goes on where it stopped)."""
    from . import store as ST, turnsfill as TF
    con = ST.connect(db, readonly=True); sets = plan(con, only); con.close()
    c = TF.open_cache(cache or cache_path())
    try:
        sigs, errs = TF._read(sets, c, workers, say, job=_job)
    finally:
        c.close()
    return dict(sets=len(sets), games=len(sigs), missing=sum(g[1] is None for gs in sets.values() for g in gs), failed=len(errs))


def write(db, only=None, workers=None, cache=None, say=print):
    """The writing part, under the writer lock, a commit per set: confirm_obs, confirm_chances and the counters by the windows file
    as it is (`build`, then `rescore`, once every set is in). Sets with a capture missing or unreadable stay as they were and are listed."""
    import pickle, zlib
    from . import store as ST, turnsfill as TF
    con = ST.connect(db); out = dict(sets=0, games=0, skipped=[], failed=[])
    c = TF.open_cache(cache or cache_path())
    try:
        sets = plan(con, only)
        sigs, errs = TF._read(sets, c, workers, say, lambda: ST.chunk(con), job=_job)
        bad = {r for r, _ in errs}
        for k, games in sets.items():
            if any(not g[1] or g[0] in bad for g in games): out['skipped'].append(k); continue
            got = {g[0]: pickle.loads(zlib.decompress(c.execute('SELECT body FROM games WHERE replay_id = ?', (g[0],)).fetchone()[0])) for g in games}
            try:
                store(con, k, facts=got); ST.lock.assert_held(db); con.commit()
            except Exception as e:
                con.rollback(); out['failed'].append(k); say(f'failed {k}: {type(e).__name__}: {e}')
                if isinstance(e, ST.lock.Locked): raise
                continue
            out['sets'] += 1; out['games'] += len(games); ST.chunk(con)
    finally:
        c.close(); con.close()
    return out


# ---- text
def windows_text(char=None, doc=None):
    doc = doc or load(); L = []
    for ch, by in (doc.get('characters') or {}).items():
        if char and ch != char: continue
        L.append(f"{ch} (patch {doc['patch']})")
        for b, w in by.items():
            c = w.get('cancel')
            if c: L.append(f"  {b:<5}cancel {'no window: ' + c['missing'] if c['window'] is None else str(c['window']) + 'f ' + c['source'] + (' (' + c['basis'] + (', ' + str(c['n']) + ' seen)' if c['measured'] is not None else ')'))}"
                           + ('' if not c['why'] or c['window'] is None else f" - {c['why']}" if c['confirmable'] else f" - can't be confirmed: {c['why']}"))
            ls = w.get('links') or []
            if ls:
                rng = lambda k: f'{min(e[k] for e in ls)}-{max(e[k] for e in ls)}f' if len({e[k] for e in ls}) > 1 else f'{ls[0][k]}f'
                L.append(f"  {b:<5}links  {rng('window')} to confirm, {rng('observation')} to see it, {rng('press_window')} to press: " + ', '.join(f"{e['to']} {e['window']}f" + ('' if e['confirmable'] else ' (under 15f)') for e in ls))
    return '\n'.join(L) or 'no windows yet: cli.py confirm build'


def follow_ups(con, char=None):
    """[{char, patch, move_id, label, input, kind, block_adv, few, varies, commits, n}]: every special, super and target combo ender seen out of a
    first contact or a light string, most used first."""
    out = []
    for ch, patch, mid, kind, n in con.execute('SELECT c.char, g.patch, c.next_id, c.next_kind, COUNT(*) FROM confirm_chances c JOIN games g USING (replay_id) WHERE c.cancel = 1 '
                                               "AND c.next_kind IN ('special', 'super', 'target combo')" + (' AND c.char = ?' if char else '') + ' GROUP BY 1, 2, 3, 4', (char,) if char else ()):
        r = index(ch, patch).get(mid) or {}; f = (r.get('fields') or {}).get('block_adv') or {}; s = settled(ch, patch); x = s.get(str(mid)) or {}
        out.append(dict(char=ch, patch=patch, move_id=mid, label=r.get('label') or f'id {mid}', input=r.get('input'), kind=kind, block_adv=x.get('adv', value(r, 'block_adv', few=True)), few=bool(f.get('few')),
                        varies=f.get('varies'), by=x.get('by'), commits=commits(kind, r, s), n=n))
    return sorted(out, key=lambda x: (x['char'], x['patch'] or '', -x['n']))


def moves_text(con, char=None):
    L, last = [], None
    for x in follow_ups(con, char):
        if (x['char'], x['patch']) != last: last = (x['char'], x['patch']); L.append(f"{x['char']} (patch {x['patch']})")
        adv = ('measured, not published' if x['by'] == 'not published' else 'not measured, DP type' if x['by'] == 'DP list' else 'not measured') if x['block_adv'] is None else f"{x['block_adv']:+g}" + (' typical after a cancel' if x['by'] == 'after a cancel' else '') + (' few samples' if x['few'] else '') + (' typical, varies with spacing' if x['varies'] else '')
        L.append(f"  {'commits' if x['commits'] else 'unknown' if x['commits'] is None else 'safe':<8} {x['label']}{' (' + x['input'] + ')' if x['input'] else ''}: {x['kind']}, on block {adv}, {x['n']} seen")
    return '\n'.join(L)


NAMES = (('cancel', 'Cancels'), ('light', 'Light strings'), ('link', 'Links'), ('drc', 'Drive Rush cancels (15f+ buttons)'), ('drc2mk', 'Drive Rush cancels (2MK)'))


def totals(con, player_id=None, char=None, where='', args=()):
    """Pooled hc_* counters of a player (None: everyone), excluded sets left out."""
    w, a = "COALESCE(s.excluded, '') = ''" + where, list(args)
    if player_id is not None: w += ' AND x.player_id = ?'; a.append(player_id)
    if char: w += ' AND x.character = ?'; a.append(char)
    return dict(con.execute(f"SELECT x.metric, SUM(x.value) FROM game_stats x JOIN sets s USING (set_key) WHERE x.metric IN ({','.join('?' * len(KEYS))}) AND {w} GROUP BY 1", (*KEYS, *a)))


def line(name, t):
    """'71% of 277 hits, 38% of 1380 blocks: +33 points'; cancels and Drive Rush cancels without the points, and 'too few' under 25 of either."""
    from . import metrics as M
    h, b = t.get(f'hc_{name}_hit_n') or 0, t.get(f'hc_{name}_blk_n') or 0
    p = lambda s, n: f"{100 * (t.get(f'hc_{name}_{s}_c') or 0) / n:.0f}%" if n else '-'
    s = f"{p('hit', h)} of {int(h)} hits, {p('blk', b)} of {int(b)} blocks"
    if min(h, b) < M.HC_MIN: return s + f': too few to say (needs {M.HC_MIN} of each)'
    return s + (f": {round(M.compute(f'confirm_{name}_gap', t)):+d} points" if name in M.HC_GAPS else '')


def by_button(con, player_id=None, char=None):
    """{(char, button): counters} from the stored chances."""
    w, a = "COALESCE(s.excluded, '') = '' AND c.kind = 'button'", []
    if player_id is not None: w += ' AND c.player_id = ?'; a.append(player_id)
    if char: w += ' AND c.char = ?'; a.append(char)
    rows = C.defaultdict(list)
    for r in con.execute(f"SELECT c.char, g.patch, {', '.join('c.' + x for x in COLS)} FROM confirm_chances c JOIN sets s USING (set_key) JOIN games g USING (replay_id) WHERE {w}", a):
        d = dict(zip(COLS, r[2:])); rows[(r[0], r[1], d['button'])].append(d)
    out = C.defaultdict(C.Counter)
    for (ch, patch, b), xs in rows.items(): out[(ch, b)].update(count(xs, ch, patch))
    return out


def text(con, player_id=None, char=None):
    """The three numbers and the Drive Rush cancels, then each button."""
    me, all_ = totals(con, player_id, char), totals(con, None, char)
    L = []
    for k, lab in NAMES:
        L.append(f'{lab}: {line(k, me)}')
        if player_id is not None: L.append(f'  everyone{" on " + char if char else ""}: {line(k, all_)}')
    for (ch, b), t in sorted(by_button(con, player_id, char).items(), key=lambda kv: (kv[0][0], button_order(kv[0][1]))):
        for k, lab in NAMES:
            if t.get(f'hc_{k}_hit_n') and t.get(f'hc_{k}_blk_n'): L.append(f'  {ch} {b} {lab.lower()}: {line(k, t)}')
    return '\n'.join(L)
