r"""T-329 (2027-01-01): jumps at the defender's fireballs, and a jumper the fireball hit as a result of its own.

New columns jump_ins.fireball_situation, fireball_move, fireball_left and fireball_hit, projectiles.block_adv and next_delay (schema.sql;
`ensure()` adds them), and a new value of jump_ins.result, 'fireball'. They need the captures, so the migration only says so:
`py tools\cli.py jumps backfill --read --workers 8`, then `jumps backfill` (work\t329\after.json). Safe to run again.
"""


def up(con):
    n = con.execute('SELECT COUNT(*) FROM jump_ins').fetchone()[0]
    done = con.execute('SELECT 1 FROM jump_ins WHERE fireball_hit IS NOT NULL LIMIT 1').fetchone()
    if n and not done:
        print(rf'  T-329: {n} jumps to read again (time left after a fireball, jumpers a fireball hit); py tools\cli.py jumps backfill (work\t329\after.json)')
