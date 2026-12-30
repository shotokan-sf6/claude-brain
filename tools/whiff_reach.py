"""Measure each character's ground-normal reach from the captures, for the whiff-punish step (shared_core_whiffs.py).

  python whiff_reach.py [REPLAYS_DIR]

For every ground normal (ATK_<numpad><button>) that made contact (the opponent went into hitstun or blockstun while it was
out), the distance between the two players (posX, centre to centre) on the contact frame. Stored per character in
frame_data/<char>.json under "reach": {input: [p90 distance, max distance, contacts]}; the input comes from
shared_core_analyze.normal_input (the character's label table wins over the motion name, T-148). The 90th percentile is used as the
button's reach so one odd spacing (a hurtbox stretched by the opponent's own move) doesn't set it.
"""
import collections as C, glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import shared_core_analyze as A
from shotokan import movelabels as MV   # noqa: E402

FD_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'frame_data')


def contacts(path):
    d = A.load_capture(path); fr = d['frames']; names = d.get('move_names', {}); info = d['info']
    pa = A._actionids(); patch = (pa.patch_of_replay(info.get('replay_id')) or A.OLD_PATCH) if pa else None
    for s in names: MV.rename(info.get(s + '_char'), names[s], patch)   # names by id, as label_capture does (T-305: Blanka's 5HP and 6HP)
    out = []
    for side, o in (('p1', 'p2'), ('p2', 'p1')):
        ch = A._norm(info.get(side + '_char') or ''); ch = A._CHAR_ALIAS.get(ch, ch)
        for k in range(1, len(fr)):
            v, pv = fr[k][o], fr[k - 1][o]
            hit = (v.get('hitstun') or 0) > 0 and not (pv.get('hitstun') or 0) > 0
            blk = (v.get('blockstun') or 0) > 0 and not (pv.get('blockstun') or 0) > 0
            if not (hit or blk): continue
            # the input through the character's label table (T-148): A.K.I.'s ATK_4HK is 6HK, so her reach keys match the wiki frames
            b = A.normal_input(A.mname(names, side, fr[k][side].get('action_id')), info.get(side + '_char'))
            if b and fr[k][side].get('posX') is not None and v.get('posX') is not None:
                vs_move = hit and pv.get('act_st_name') in ('ATCK', 'THROW')   # hit them out of an attack: their limb was out, as in a whiff punish
                out.append((ch, b, abs(fr[k][side]['posX'] - v['posX']), vs_move))
    return out


def main(rep):
    by = C.defaultdict(list); bym = C.defaultdict(list)
    files = sorted(glob.glob(os.path.join(rep, '*.json.gz')) + glob.glob(os.path.join(rep, '*.json')))
    for i, p in enumerate(files, 1):
        try:
            for ch, b, dx, vm in contacts(p):
                by[(ch, b)].append(dx)
                if vm: bym[(ch, b)].append(dx)
        except Exception as e:
            print('skip', os.path.basename(p), e)
        if i % 100 == 0: print(i, 'of', len(files))
    q = lambda v: [round(v[min(len(v) - 1, int(0.9 * len(v)))], 2), round(v[-1], 2), len(v)]
    chars = C.defaultdict(dict); charm = C.defaultdict(dict)
    for (ch, b), v in by.items(): v.sort(); chars[ch][b] = q(v)
    for (ch, b), v in bym.items(): v.sort(); charm[ch][b] = q(v)
    for ch, r in chars.items():
        p = os.path.join(FD_DIR, ch + '.json')
        if not os.path.exists(p): print('no frame data file for', ch); continue
        d = json.load(open(p, encoding='utf-8'))
        d['reach'] = dict(sorted(r.items()))
        d['reach_vs_move'] = dict(sorted(charm.get(ch, {}).items()))
        d['reach_note'] = ('reach: posX distance (centre to centre) when the normal made contact (hit or block), '
                           '[90th percentile, max, contacts], measured by whiff_reach.py from %d captures. reach_vs_move: the same, only hits on an '
                           'opponent who was attacking (their limb out, as when whiff punishing)' % len(files))
        json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('reach stored for', len(chars), 'characters')


if __name__ == '__main__':
    import paths
    main(sys.argv[1] if len(sys.argv) > 1 else paths.REPLAYS)
