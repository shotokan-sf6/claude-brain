"""Flag every player in the Buckler Master rankings as notable (shog, 2026-12-09): the overall top 500 and the top 20 per
character, matched to sf6.db players by CFN ID.

    python flag_ranked_notables.py DB [RANKINGS_JSON] [--dry]

RANKINGS_JSON defaults to tools/batch/rankings_latest.json (written by buckler_ranking.py --slim, every 12 hours).
Safe to rerun (at every publish): players already flagged keep their flag and note; a flag is never removed when a player
drops out of the rankings. Players not in sf6.db yet get flagged on a later run, once a set of theirs is ingested.
"""
import json, sys
from pathlib import Path


def ranked_ids(rk):
    """cfn_id -> list of where the player ranks, e.g. ['top 500 #4', 'top 20 Dhalsim #1']."""
    ids = {}
    for p in rk.get('overall', []):
        ids.setdefault(str(p['cfn_id']), []).append(f"top 500 #{p['rank']}")
    for lst in rk.get('per_character', {}).values():
        for i, p in enumerate(lst[:20], 1):
            ids.setdefault(str(p['cfn_id']), []).append(f"top 20 {p['character']} #{i}")
    return ids


def update(db, rankings=None, dry=False):
    rankings = rankings or Path(__file__).resolve().parent / 'batch' / 'rankings_latest.json'
    rk = json.load(open(rankings, encoding='utf-8'))
    when = (rk.get('pulled_at') or '')[:10]
    ids = ranked_ids(rk)
    from shotokan import store   # T-97: writes through the store (writer lock + ensure); a dry run only reads
    con = store.connect(db, readonly=dry)
    flagged = {r[0] for r in con.execute("SELECT player_id FROM player_flags WHERE flag = 'notable'")}
    new = []
    for cfn, where in ids.items():
        for pid, name in con.execute('SELECT player_id, name FROM players WHERE cfn_id = ?', (cfn,)).fetchall():
            if pid in flagged: continue
            note = f"Buckler {', '.join(where[:2])} ({when})"
            new.append((pid, name, note))
            if not dry:
                con.execute("INSERT INTO player_flags (player_id, flag, note, added) VALUES (?, 'notable', ?, date('now'))", (pid, note))
    if not dry: con.commit()
    con.close()
    in_db = len(flagged) + len(new)
    print(f"rankings {when}: {len(ids)} ranked players; {len(new)} newly flagged notable{' (dry run)' if dry else ''}; {len(flagged)} notables before")
    return new


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(__import__('sys').argv, 'flag_ranked_notables')   # Rule 8: back up before writing (2026-12-13)
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    if not a: raise SystemExit(__doc__)
    for pid, name, note in update(a[0], a[1] if len(a) > 1 else None, '--dry' in sys.argv)[:10]:
        print(f'  {pid} {name}: {note}')
