"""Structure and conditioning (shog, 2026-12-13; sf6-coach-shog Theory #2, first called Plant and Harvest).

How a player's pressure and oki strings change over a set: the first third of the set's strings against the last third,
and the second half of the set after 2+ oki throws landed in the first half against sets where none landed. Reads the
set's pressure_strings / oki_strings rows (shared_core_turns.py) and writes per-player counters into set_stats; the
rates are metrics in shotokan/metrics.py (group Offense, keys sc_*). Set-level only: an arc needs the whole set, so
nothing goes into game_stats.

  compute(con, set_key)  -> {player_id: {counter: value}}
  store(con, set_key)    -> writes set_stats (replaces this module's counters for the set)
  backfill(db)           -> every set; py tools\\shared_core_structure.py DB

A string is one turn of offense (presses after an approach / frame kill). Per string: opened with a throw (oki), a throw
later in the string, a shimmy (the attacker walked back after a press), landed (a strike or throw hit; got hit wins),
damage. A teched throw (result 'teched', 2026-12-15) is neither a landed throw nor a landed string. Early / late thirds need MIN_STRINGS strings of that kind in the set; a shift is a hint, not proof of intent
(corner and life lead change the mix too).
"""
import sys

MIN_STRINGS = 6
NOT_PRESS = ('approach', 'frame kill')
KEYS = tuple(f'sc_{t}_{ph}_{s}' for t, stats in (('p', ('n', 'shimmy', 'throw', 'landed')), ('o', ('n', 'shimmy', 'throw', 'landed')))
             for ph in ('early', 'late') for s in stats) + \
       tuple(f'sc_{c}_{s}' for c in ('cond', 'nocond') for s in ('n', 'landed', 'damage'))


def _info(rows):
    p = [r for r in rows if r['kind'] not in NOT_PRESS]
    if not p:
        return None
    is_throw = lambda r: (r['move'] or '').startswith('Throw')
    res = [r['result'] for r in p]
    if 'got hit' in res:
        out = 'beaten'
    elif any(r['result'] == 'throw' or (r['result'] == 'hit' and is_throw(r)) for r in p):
        out = 'throw'
    elif 'hit' in res:
        out = 'strike'
    else:
        out = 'none'
    return dict(opens_throw=is_throw(p[0]), later_throw=any(r['idx'] > 1 and is_throw(r) for r in p),
                shimmy=any(r['follow'] == 'shimmy' for r in p), landed=out in ('throw', 'strike'), throw_landed=out == 'throw',
                damage=sum(r['damage'] or 0 for r in rows))


def _strings(con, set_key, table):
    q = f"""SELECT s.attacker_id, g.game_no, s.string_no, s.idx, s.move, s.kind, s.result, s.follow, s.damage
            FROM {table} s JOIN games g ON g.replay_id = s.replay_id
            WHERE s.set_key = ? ORDER BY s.attacker_id, g.game_no, s.string_no, s.idx"""
    by = {}
    for a, gn, no, idx, mv, kind, res, fol, dmg in con.execute(q, (set_key,)):
        by.setdefault(a, {}).setdefault((gn, no), []).append(dict(idx=idx, move=mv, kind=kind, result=res, follow=fol, damage=dmg))
    return {a: [i for i in (_info(v) for _, v in sorted(d.items())) if i] for a, d in by.items()}


def compute(con, set_key):
    out = {}
    for t, table in (('p', 'pressure_strings'), ('o', 'oki_strings')):
        for pid, q in _strings(con, set_key, table).items():
            m = out.setdefault(pid, dict.fromkeys(KEYS, 0))
            if len(q) >= MIN_STRINGS:
                k = len(q) // 3
                for ph, xs in (('early', q[:k]), ('late', q[-k:])):
                    m[f'sc_{t}_{ph}_n'] += len(xs)
                    m[f'sc_{t}_{ph}_shimmy'] += sum(x['shimmy'] for x in xs)
                    m[f'sc_{t}_{ph}_throw'] += sum(x['opens_throw'] if t == 'o' else x['later_throw'] for x in xs)
                    m[f'sc_{t}_{ph}_landed'] += sum(x['landed'] for x in xs)
                if t == 'o':
                    h = len(q) // 2
                    early = sum(x['throw_landed'] for x in q[:h])
                    c = 'cond' if early >= 2 else 'nocond' if early == 0 else None
                    if c:
                        m[f'sc_{c}_n'] += len(q) - h
                        m[f'sc_{c}_landed'] += sum(x['landed'] for x in q[h:])
                        m[f'sc_{c}_damage'] += sum(x['damage'] for x in q[h:])
    return out


def store(con, set_key):
    m = compute(con, set_key)
    con.execute(f"DELETE FROM set_stats WHERE set_key=? AND metric IN ({','.join('?' * len(KEYS))})", (set_key, *KEYS))
    con.executemany('INSERT INTO set_stats VALUES (?,?,?,?)', [(set_key, pid, k, v) for pid, d in m.items() for k, v in d.items()])
    return len(m)


def backfill(db):
    from shotokan import store as STORE   # not `store`: that name is this module's store(con, set_key)
    con = STORE.connect(db)   # T-97: writer lock + ensure
    keys = [r[0] for r in con.execute('SELECT set_key FROM sets')]
    for k in keys:
        store(con, k)
    con.commit(); con.close()
    return len(keys)


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'shared_core_structure')   # Rule 8: back up before writing (2026-12-13)
    print(f'structure and conditioning: {backfill(sys.argv[1])} sets')
