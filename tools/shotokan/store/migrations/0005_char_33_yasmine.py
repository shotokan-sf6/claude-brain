"""0005 (2026-12-15): character id 33 is Yasmine.

One set (UUNE6LNK7_9P6YVNSTK_CRVAMNK4S, 2026-11-16, <player> vs Kuro1123, 3 games) was ingested before the game named
character 33, so its opponent's character was stored as the placeholder 'char_33'. Move Export's char_names.json maps 33 to
Yasmine (the 130 later Yasmine games came in under that name), and the set's OD 623K (Yasmine's OD Lipad ng Agila is her
most used special in the database) fits. This renames the placeholder in every character column; the set's move names stay
the capture's raw ids (623K_START_OD, ...) until it is analyzed again. Safe to run again.
"""
COLUMNS = (('sets', 'focus_char'), ('sets', 'opp_char'), ('games', 'p1_char'), ('games', 'p2_char'),
           ('hits', 'attacker_char'), ('hits', 'victim_char'), ('combo_routes', 'attacker_char'), ('game_stats', 'character'),
           ('press_outcomes', 'character'), ('fireball_rushes', 'character'), ('wake_ups', 'attacker_char'),
           ('wake_ups', 'defender_char'), ('reads', 'character'), ('usage', 'character'), ('character_combos', 'char'))


def up(con):
    have = {t: {r[1] for r in con.execute(f'PRAGMA table_info("{t}")')} for t in {t for t, _ in COLUMNS}}
    for t, c in COLUMNS:
        if c in have.get(t, ()):
            con.execute(f'UPDATE "{t}" SET "{c}" = ? WHERE "{c}" = ?', ('Yasmine', 'char_33'))
