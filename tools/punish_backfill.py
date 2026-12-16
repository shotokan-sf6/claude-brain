r"""Recompute block punish windows (punish_windows) for sets already in sf6.db, straight from their captures. Since
2026-12-16 this is `py tools\cli.py punish backfill` (shotokan/punish.py backfill): it reads each capture once (no full
analyzer run), rebuilds the windows with the measured advantage on punished windows, the reach profile and the
frame-exact punish link, updates punish_windows_close / _mid and punishes_landed_close / _mid in set_stats / game_stats,
refreshes frame_data\startup_measured.json and scores the punish starters. This wrapper is kept for old notes.

  python punish_backfill.py DB [--set KEY] [--workers N]

History: 2026-12-10 the window followed the move into its own landing part (_same_move); 2026-12-11 case-insensitive parts
and supers' _MISS recovery (49 close punishes had been logged as misses).
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

if __name__ == '__main__':
    from shotokan import store as _store, punish as _punish
    _store.backup_cli(sys.argv, 'punish_backfill')   # Rule 8: back up before writing
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    print(_punish.backfill(a[0], a[a.index('--set') + 1] if '--set' in a else None, int(a[a.index('--workers') + 1]) if '--workers' in a else None))
