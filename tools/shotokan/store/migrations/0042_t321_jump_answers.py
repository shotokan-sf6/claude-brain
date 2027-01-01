r"""T-321 (2026-12-31): what the defender did about a jump they could anti-air, and a whiffed button just before the jump.

New columns jump_ins.answer, answer_move, aa_special and after_whiff (schema.sql; `ensure()` adds them). They need the captures, so
the migration only says what is left: `py tools\cli.py jumps backfill --read --workers 8` (no lock), then `jumps backfill`
(work\t321\after.json). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM jump_ins WHERE defender_free = 1 AND answer IS NULL').fetchone()[0]
    if n:
        print(rf'  T-321: {n} jump_ins rows have no answer yet; fill them with py tools\cli.py jumps backfill (work\t321\after.json)')
