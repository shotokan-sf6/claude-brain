r"""0026 (2026-12-18, T-140): capture_extras_done.labels, the label signature of each game's two characters.

capture_extras.py stores shared_core_analyze.label_signature(p1_char) + ',' + label_signature(p2_char) with each processed
game and redoes a game whose signature differs, so a relabel (Terry's Burning Knuckle (Quick Burn), T-140; before it T-78's
super names and T-127's Terry / Sagat / E. Honda names) reaches press_outcomes / fireball_rushes at the next ingest,
re-analysis or `extras --all` without a VERSION bump or --force. ensure() adds the column from schema.sql before migrations
run; this only checks it is there. Existing rows stay NULL: nothing records which labels they were made with, so they count
as stale and are redone when their set is next ingested or by `py tools\cli.py extras --all` (every game with a capture on
disk; slow). Changes no rows.
"""


def up(con):
    cols = [r[1] for r in con.execute('PRAGMA table_info(capture_extras_done)')]
    if 'labels' not in cols:   # ensure() adds it from schema.sql first; only an old caller of up() alone gets here
        con.execute('ALTER TABLE capture_extras_done ADD COLUMN labels TEXT')
    n = con.execute('SELECT COUNT(*) FROM capture_extras_done WHERE labels IS NULL').fetchone()[0]
    print(f'  0026: capture_extras_done.labels in place; {n} games stay NULL (redone at their next ingest or extras --all)')
