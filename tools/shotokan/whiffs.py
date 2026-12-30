r"""Whiff-punish reach for whiffers without a box library (T-137 W2, shog approved 2026-12-18).

shared_core_whiffs.py checks a whiff-punish chance with the box test when the punisher has a box library
(frame_data\<char>_boxes.json): the punisher's hitbox front plus the whiffer's hurtbox front covers the distance. The
whiffer's front comes from their own library, frame by frame; 11 characters have one, and Marisa's and E. Honda's hold only
idle and crouch. For every other whiffed move this module learns the front from the whiffs that actually got punished:

  sample   a whiff_windows row with result 'punished' (a ground normal whiffed, not a throw), punished with a ground normal
           (the stored punish label is an input, 5MK / 2HK) of a character whose library has that button's reach
           (box_lib _by_input: reach from where the move started): distance at the window start minus that reach. The
           punisher may have stepped in before pressing, so a sample can only overstate the front.
  front    per whiffer character and move, the PCT (20th) percentile of its samples, never below BODY (0.40 units, the
           standing hurtbox front in 8 of the 11 libraries: the body is there whatever the limb does), MIN_N+ samples;
           else no entry (the whiff keeps contact reach)
Checked on the 75 boxed moves with 5+ samples (2026-12-18, `whiffs learn` prints it): against the median hurtbox front
over the move's recovery frames in its library, the floored 20th percentile runs -0.07 units (median), 0.11 mean absolute;
unfloored it ran -0.43 (the punisher's hit seldom lands at full reach, so most samples sit under the real front), the
floored 80th percentile +0.00 / 0.15.

Stored in tools\frame_data\whiff_front.json (ours, ships whole: shotokan/framedata.OWN_FILES), rewritten only by
`cli.py whiffs learn`; shared_core_whiffs.learned_front() reads it. Characters with a library get an entry too (the check
line compares it with their boxes) but their own boxes win where they cover the move.

  samples(con) -> {(char, move): [front sample, ...]}       learn(con) -> the table       check(table) -> text lines
  write(table)                                              backfill(db, set_key, workers, sets) -> defense_backfill (whiffs only)
"""
import collections as C, json, os, re

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILE = os.path.join(TOOLS, 'frame_data', 'whiff_front.json')
PCT = 0.2       # a low percentile: steps in before the press only make samples larger
MIN_N = 5       # punished whiffs a move needs
BODY = 0.40     # units: the floor, the standing hurtbox front (8 of 11 box libraries)
NORMAL = re.compile(r'^([1-9][LMH][PK])$')


def _key(char):
    c = re.sub(r'[^a-z0-9]', '', (char or '').lower())
    return {'char33': 'yasmine'}.get(c, c)


def samples(con):
    """{(whiffer char key, move): [distance - punisher button box reach, ...]} from the stored whiff_windows rows."""
    import shared_core_whiffs as W
    out = C.defaultdict(list)
    q = """SELECT w.move, w.distance, w.punish,
                  CASE WHEN w.whiffer_id = g.p1_player_id THEN g.p1_char ELSE g.p2_char END,
                  CASE WHEN w.punisher_id = g.p1_player_id THEN g.p1_char ELSE g.p2_char END
           FROM whiff_windows w JOIN games g ON g.replay_id = w.replay_id AND g.set_key = w.set_key
           WHERE w.result = 'punished' AND w.move != 'LPLK' AND w.distance IS NOT NULL AND w.punish IS NOT NULL
             AND w.whiffer_id != w.punisher_id"""
    for move, dist, punish, wc, pc in con.execute(q):
        m = NORMAL.match(punish.strip())
        lib = W.box_lib(pc) if m else None
        r = lib['_by_input'].get(m.group(1)) if lib else None
        if r is None: continue
        out[(_key(wc), move)].append(dist - r)
    return out


def _pct(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * q))]


def learn(con):
    """The stored table: {'source', 'pct', 'min_n', 'fronts': {char: {move: [front, n]}}}."""
    fronts = C.defaultdict(dict)
    for (c, mv), xs in sorted(samples(con).items()):
        if len(xs) >= MIN_N:
            fronts[c][mv] = [round(max(BODY, _pct(xs, PCT)), 3), len(xs)]
    return {'source': 'cli.py whiffs learn (shotokan/whiffs.py, T-137): per whiffer character and move, the %d%% percentile of '
                      'distance at the window start minus the box reach of the punishing ground normal, over whiffs punished by a '
                      'character with a box library, never below %.2f (the standing body); %d+ punished whiffs' % (round(PCT * 100), BODY, MIN_N),
            'units': 'capture units from the character centre (2 units = 1 training-room square)',
            'pct': PCT, 'min_n': MIN_N, 'fronts': {c: dict(v) for c, v in sorted(fronts.items())}}


def check(table):
    """Text: entries per character, and for characters with a box library the learned front against the median hurtbox
    front over that move's recovery frames in the library (how far off the learned value runs where the boxes are known)."""
    import shared_core_analyze as A
    import shared_core_whiffs as W
    from . import framedata as FD
    lines, diffs = [], []
    for c, mv in sorted(table['fronts'].items()):
        lib = W.box_lib(c)
        lines.append(f"{c}: {len(mv)} moves" + (' (has a box library)' if lib else ''))
        if not lib: continue
        for k, (f, n) in mv.items():
            fd = A.frame_data(c) or {}
            if k not in (fd.get('frames') or {}): continue
            su, ac = W.startup_of(fd, k), FD.fd_value(fd, k, 'active')   # measured > Capcom > wiki (T-188)
            if su is None or not ac or ac <= 0: continue   # an active of 0 is no value
            rec0 = su + ac - 1
            hs = sorted(max(b[1] for b in v['hurt']) for m in lib['moves'].values() if W.move_key(m.get('name')) == k
                        for f_, v in m['per_frame'].items() if int(f_) >= rec0 and v['hurt'])
            if hs: diffs.append(f - hs[len(hs) // 2])
    if diffs:
        diffs.sort()
        lines.append(f"boxed moves: learned minus library recovery front, median {diffs[len(diffs) // 2]:+.2f}, "
                     f"p10 {diffs[int(len(diffs) * 0.1)]:+.2f}, p90 {diffs[min(len(diffs) - 1, int(len(diffs) * 0.9))]:+.2f} ({len(diffs)} moves)")
    return lines


def write(table, path=FILE):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(table, f, indent=1)
    import shared_core_whiffs as W
    W._LEARNED.clear()
    return path


def backfill(db, set_key=None, workers=1, sets=None):
    """whiff_windows and the whiff set / game counters rebuilt from the captures (defense_backfill, whiffs only). sets: only these set keys."""
    import defense_backfill as DB
    return DB.backfill(db, set_key, whiffs_only=True, workers=workers or 1, sets=sets)
