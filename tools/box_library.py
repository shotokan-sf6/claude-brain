"""Turn box_probe.lua files into a per-character box library (2026-12-05).

  python box_library.py PROBE.json [PROBE.json ...] [--moves SF6_MOVES_DIR]
  python box_library.py --relabel BOXES.json [...] [--patch PATCH]     put today's names on box files that exist, in place

Box geometry (checked on Cammy's idle hurtboxes, 2026-12-05): Offset is the box centre and Size the half-size, in posX
units; the idle hurtboxes stack from the floor (0) up. Distances are stored in capture units and in training-room squares
(units / 2). "Forward" is the facing direction (probe `dir`, 1 = facing right), so values don't depend on the side or on where the opponent is.

Writes frame_data/<char>_boxes.json:
  patch: the patch the action ids are of (T-306: the 12.17 patch moved C.Viper's, Ken's and Yasmine's; the whiff step translates)
  moves: {action_id: {name, label, frames, active: [first, last], reach, reach_sq (from the centre on the same frame),
                      travel, reach_start(_sq) (from where the move started; only when frames 0..active are one attempt),
                      hit_y: [low, high],
                      hurt_front_active (furthest forward hurtbox edge while the hitbox is out: what a whiff punish hits),
                      hurt_front_max, throw_active / throw_reach(_sq) for throws,
                      per_frame: {f: {hit: [[x0, x1, y0, y1]...], hurt: [...], throw: [...]}}}}
  idle: {stand / crouch: hurtbox front edge}
"""
import collections as C, datetime as dt, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A
from shotokan import actionids as IDS, movelabels as MV   # noqa: E402

FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data')
MOVES = 'D:/Program Files (x86)/Steam/steamapps/common/Street Fighter 6/reframework/data/sf6_moves'
HURT = ('hurt', 'hurt_invuln')


def move_names(char_id, d):
    f = glob.glob(os.path.join(d, f'{int(char_id):02d}_*.json'))
    if not f: return None, {}
    j = json.load(open(f[0], encoding='utf-8'))
    return j.get('char_name'), {int(k): v.get('name') for k, v in j['moves'].items()}


def names_by_id(char, names, patch=None):
    """The move list {action id: name} with the names movelabels gives by id on that patch, as every labelled capture has them (T-305:
    the export calls Blanka's 5HP ATK_4HP and his 6HP ATK_5HP, so his 6HP's box answered for 5HP; T-306: C.Viper's list is from before
    the patch that moved her ids by one, so her 6MP's box was named 6HK)."""
    nm = MV.rename(char, {'%04d' % i: n for i, n in names.items()}, patch)
    return {int(i): n for i, n in nm.items()}


def patch_of_probe(path):
    """The patch live when a probe was saved: the date and time in its name (box_probe_<char>_<YYYYMMDD>_<HHMMSS>.json, this PC's
    clock), else the file's own time."""
    m = re.search(r'_(\d{8}_\d{6})\.json$', os.path.basename(path))
    when = dt.datetime.strptime(m.group(1), '%Y%m%d_%H%M%S') if m else dt.datetime.fromtimestamp(os.path.getmtime(path))
    return IDS.patch_when(when.astimezone()) or A.OLD_PATCH


def on_patch(moves, char, src, dst):
    """A box file's moves under the ids they have on patch dst (a move that patch doesn't have is dropped)."""
    if src == dst: return moves
    new = {MV.move_id(char, int(i), src, dst): m for i, m in moves.items()}
    return {str(i): m for i, m in new.items() if i is not None}


def relabel(out, names):
    """Today's name and label on every move of a box file, the ones kept from earlier probes too."""
    for i, m in out['moves'].items():
        m['name'] = names.get(int(i)) or i
        m['label'] = A.pretty(m['name'], out['character'])
    return out


def boxes(fr, kinds):
    fwd = 1 if fr.get('dir') == 1 else -1   # facing (BitValue 128): a move's boxes follow facing, not where the opponent is (cross-ups, side switches)
    out = []
    for r in fr.get('rects') or []:
        if r['k'] in kinds and (r['sx'] or r['sy']):   # zero-size rects are placeholders (a throw box after its active frames)
            x0, x1 = sorted(((r['ox'] - r['sx'] - fr['posX']) * fwd, (r['ox'] + r['sx'] - fr['posX']) * fwd))
            out.append([round(x0, 3), round(x1, 3), round(r['oy'] - r['sy'] - (fr.get('posY') or 0), 3), round(r['oy'] + r['sy'] - (fr.get('posY') or 0), 3)])
    return out


def travel(frames, f):
    """Forward travel from frame 0 to frame f, or None when frames 0..f don't look like one attempt (a frame missing, or a
    step over 0.15 units: the probe logs each frame once, so frames can come from different attempts)."""
    if any(k not in frames for k in range(f + 1)): return None
    fw = 1 if frames[0].get('dir') == 1 else -1; t = 0.0
    for k in range(1, f + 1):
        d = (frames[k]['posX'] - frames[k - 1]['posX']) * fw
        if abs(d) > 0.15 or frames[k].get('dir') != frames[0].get('dir'): return None
        t += d
    return t


def build(probes, moves_dir):
    by_char = C.defaultdict(lambda: C.defaultdict(dict))   # char_id -> action_id -> frame -> frame record
    pat = {p: patch_of_probe(p) for p in probes}; patch = max(pat.values(), default=A.OLD_PATCH)   # the file's ids are the newest probe's
    chars = {}
    for p in probes:
        d = json.load(open(p, encoding='utf-8'))
        cid = {0: d['players'][0].get('char_id'), 1: d['players'][1].get('char_id')}
        for fr in d['frames'].values():
            if fr.get('posY') not in (None, 0, 0.0) and not fr.get('rects'): continue
            c = fr.get('char_id', cid[fr['side']])   # v2 frames carry their character
            if c not in chars: chars[c] = move_names(c, moves_dir)[0]
            aid = MV.move_id(chars[c], fr['action_id'], pat[p], patch)
            if aid is not None: by_char[c][aid].setdefault(fr['action_frame'], fr)
    for cid, acts in by_char.items():
        cname, names = move_names(cid, moves_dir)
        if not cname: print('no move names for char', cid); continue
        names = names_by_id(cname, names, patch)
        key = A._norm(cname); key = A._CHAR_ALIAS.get(key, key)
        out = {'character': cname, 'source': 'box_probe.lua (training mode), ' + ', '.join(os.path.basename(p) for p in probes),
               'units': 'capture units from the character centre, forward = facing direction; *_sq = training-room squares (units / 2)',
               'patch': patch, 'moves': {}, 'idle': {}}
        for aid, frames in sorted(acts.items()):
            name = names.get(aid) or str(aid)
            pf = {}
            for f, fr in sorted(frames.items()):
                h, u, t = boxes(fr, ('hit',)), boxes(fr, HURT), boxes(fr, ('throw',))
                pf[f] = {'hit': h, 'hurt': u}
                if t: pf[f]['throw'] = t
            act = [f for f, v in pf.items() if v['hit']]
            rec = {'name': name, 'label': A.pretty(name, cname), 'frames': len(pf)}
            if act:
                reach = max(b[1] for f in act for b in pf[f]['hit'])
                tr = travel(frames, min(act))
                if tr is not None:   # reach from where the move started: what a whiff punish pressed from a standstill covers
                    rs = max(b[1] + travel(frames, f) for f in act for b in pf[f]['hit'] if travel(frames, f) is not None)
                    rec.update(travel=round(tr, 3), reach_start=round(rs, 3), reach_start_sq=round(rs / 2, 3))
                rec.update(active=[min(act), max(act)], reach=round(reach, 3), reach_sq=round(reach / 2, 3),
                           hit_y=[min(b[2] for f in act for b in pf[f]['hit']), max(b[3] for f in act for b in pf[f]['hit'])])
                fronts = [max(b[1] for b in pf[f]['hurt']) for f in act if pf[f]['hurt']]
                if fronts: rec['hurt_front_active'] = round(max(fronts), 3)
            tact = [f for f, v in pf.items() if v.get('throw')]
            if tact:
                tr = max(b[1] for f in tact for b in pf[f]['throw'])
                rec.update(throw_active=[min(tact), max(tact)], throw_reach=round(tr, 3), throw_reach_sq=round(tr / 2, 3))
            allf = [max(b[1] for b in v['hurt']) for v in pf.values() if v['hurt']]
            if allf: rec['hurt_front_max'] = round(max(allf), 3)
            rec['per_frame'] = pf
            out['moves'][str(aid)] = rec
            if name in ('BAS_STD_Loop', 'BAS_CRH_Loop') and allf:
                out['idle']['stand' if 'STD' in name else 'crouch'] = round(max(allf), 3)
        path = os.path.join(FD, f'{key}_boxes.json')
        old = json.load(open(path, encoding='utf-8')) if os.path.exists(path) else None
        if old:   # merge: keep moves from earlier probes that this one didn't log
            for k, v in on_patch(old['moves'], cname, old.get('patch') or patch, patch).items(): out['moves'].setdefault(k, v)
            relabel(out, names)
            for k, v in old.get('idle', {}).items(): out['idle'].setdefault(k, v)
        json.dump(out, open(path, 'w', encoding='utf-8'), indent=0)
        n = sum(1 for m in out['moves'].values() if 'reach' in m)
        print(f'{cname}: {len(out["moves"])} actions, {n} with hitboxes -> {path}')


if __name__ == '__main__':
    a = sys.argv[1:]
    md = a[a.index('--moves') + 1] if '--moves' in a else MOVES
    files = [x for x in a if x.endswith('.json') and x != md]
    if '--relabel' in a:
        for p in files:
            lib = json.load(open(p, encoding='utf-8'))
            lists = {j.get('char_name'): j for j in (json.load(open(f, encoding='utf-8')) for f in glob.glob(os.path.join(md, '[0-9][0-9]_*.json')))}
            patch = a[a.index('--patch') + 1] if '--patch' in a else lib.get('patch') or MV.NEW
            nm = names_by_id(lib['character'], {int(k): v.get('name') for k, v in lists[lib['character']]['moves'].items()}, patch)
            lib = {**{k: v for k, v in lib.items() if k not in ('patch', 'moves', 'idle')}, 'patch': patch, 'moves': lib['moves'], 'idle': lib['idle']}
            json.dump(relabel(lib, nm), open(p, 'w', encoding='utf-8'), indent=0); print('names renewed', p)
    else:
        build(files, md)
