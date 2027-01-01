r"""T-326 (2027-01-01): the frames a defender had left after their own button when a jump started, and how long their DP took to input.

New columns jump_ins.frames_left and dp_input (schema.sql; `ensure()` adds them), and two new values of `answer`, 'late' and 'throw'. They need
the captures, so the migration only says so: `py tools\cli.py jumps backfill --read --workers 8` (no lock), then `jumps backfill`
(work\t326\after.json). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM jump_ins WHERE answer IS NOT NULL').fetchone()[0]
    done = con.execute('SELECT 1 FROM jump_ins WHERE frames_left IS NOT NULL LIMIT 1').fetchone()
    if n and not done:
        print(rf'  T-326: {n} answered jumps to read again (late, throw, frames left, DP input); py tools\cli.py jumps backfill (work\t326\after.json)')
