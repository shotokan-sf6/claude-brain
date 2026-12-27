"""Wrapper (T-263): the oki / pressure string, poke and after-block rows of the stored sets, rebuilt from their captures by
shotokan/turnsfill.py fill(), with their set_stats / game_stats totals and nothing else.

  python turns_backfill.py DB [--set KEY] [--workers N]

`py tools\\cli.py turns backfill` is the whole job: it also reruns the ingest steps that read these tables, and it resumes.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def backfill(db, only=None, workers=None):
    from shotokan import turnsfill
    r = turnsfill.fill(db, only, workers)
    print(f"{r['games']} games recomputed, {r['sets']} sets, {len(r['skipped'])} without every capture, {len(r['failed'])} failed")
    return r


if __name__ == '__main__':
    from shotokan import store as _store; _store.backup_cli(sys.argv, 'turns_backfill')   # Rule 8: back up before writing (2026-12-13)
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, int(a[a.index('--workers') + 1]) if '--workers' in a else None)
