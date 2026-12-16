r"""0014 (2026-12-16): C. Viper's super jumps and the bare DRIVE_RUSH (shog approved via Discord; spec in
work\proposals\concept-ideas.md, "C. Viper Drive Rush labels and super jumps"; shotokan/superjump.py).

Schema: resources.drive_super_jump (Drive bars on C. Viper's High Jump, 1 bar each; read as 'other' before), jump_ins.jump_type
('jump' / 'super jump') and jump_ins.cancel_from (the move a super jump cancel came out of). The columns are added by
store.ensure from schema.sql; this migration fills only what needs no capture: jump_type 'jump' for every stored jump-in.

The capture-based backfill is its own command (it re-reads the C. Viper and Chun-Li captures, about 720 games):
    py tools\cli.py superjump backfill --workers 8
New sets get everything at ingest (analyzer, defense metrics, turns). Safe to run again.
"""


def up(con):
    cols = {r[1] for r in con.execute('PRAGMA table_info(jump_ins)')}
    if 'jump_type' not in cols:
        con.execute('ALTER TABLE jump_ins ADD COLUMN jump_type TEXT')   # store.ensure normally adds it first
    if 'cancel_from' not in cols:
        con.execute('ALTER TABLE jump_ins ADD COLUMN cancel_from TEXT')
    rcols = {r[1] for r in con.execute('PRAGMA table_info(resources)')}
    if 'drive_super_jump' not in rcols:
        con.execute('ALTER TABLE resources ADD COLUMN drive_super_jump REAL')
    n = con.execute("UPDATE jump_ins SET jump_type = 'jump' WHERE jump_type IS NULL").rowcount
    print(f"  0014: jump_type 'jump' on {n} stored jump-ins; run `py tools\\cli.py superjump backfill --workers 8` for C. Viper's super jumps")
