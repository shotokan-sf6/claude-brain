"""Which ground normals each character can cancel, measured from sf6.db combo_routes (2026-12-13).

The wiki frame data cached in frame_data/<char>.json has no cancel column, so this counts, per character and button,
how often the button was followed in a combo route by a Drive Rush cancel (DRC), a special or a super (a cancel), out of
all the times something followed it. Writes frame_data/<char>.json 'cancel': {button: [followed, cancelled]}.
shared_core_turns.cancellable() reads it: a button counts as cancellable with at least CANCEL_MIN cancels making up
CANCEL_SHARE of its follow-ups (measured, so a button rarely cancelled in combos can be missed; check against the wiki).

    py tools/cancel_measure.py history/sf6.db
"""
import collections, json, os, re, sqlite3, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shotokan import movelabels as MV   # noqa: E402

N = re.compile(r'^[1-9][LMH][PK]$')
HERE = os.path.dirname(os.path.abspath(__file__))


def is_cancel(nxt):
    if nxt == 'DRC' or nxt.startswith('DRC '): return True
    # a target combo's next step carries its inputs ('Hun Dun (5LP~LP)'); a special's follow-up its parent ('Reverse Edge (Hooligan~MK)', T-219)
    return not (N.match(nxt) or nxt.startswith(('DR', 'Throw', 'Drive', 'j.', '(', 'Target combo')) or '~' in nxt and not MV.is_follow_up(nxt))


def measure(db):
    cnt = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))
    for ch, route in sqlite3.connect(f'file:{db}?mode=ro', uri=True).execute('select attacker_char, route from combo_routes'):
        t = [x.strip() for x in (route or '').split('>')]
        for a, b in zip(t, t[1:]):
            if N.match(a):
                cnt[ch][a][0] += 1; cnt[ch][a][1] += is_cancel(b)
    return cnt


def main():
    db = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, '..', 'history', 'sf6.db')
    for ch, by in sorted(measure(db).items()):
        c = re.sub(r'[^a-z0-9]', '', (ch or '').lower()); p = os.path.join(HERE, 'frame_data', c + '.json')
        if not os.path.exists(p): print('no frame data for', ch); continue
        d = json.load(open(p, encoding='utf-8'))
        d['cancel'] = {b: v for b, v in sorted(by.items())}
        d['cancel_note'] = ('cancel: [times something followed the button in a combo route, times it was a Drive Rush cancel, '
                            'special or super] from sf6.db combo_routes (cancel_measure.py, 2026-12-13)')
        json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(ch, ' '.join(f'{b}:{v[1]}/{v[0]}' for b, v in sorted(by.items())))


if __name__ == '__main__':
    main()
