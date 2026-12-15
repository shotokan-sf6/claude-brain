"""0004 (2026-12-14): perfect parries of projectiles get their own flag (shog, 2026-12-14).

projectiles.perfect_parry (new column, schema.sql) is 1 when the parry was a perfect parry: the object's hit_st on the
contact frame has 0x00400000 (checked against the battle stats' ParryJust counter: 309 of 309 on 600 captures), 0 for any
other contact, NULL without contact. The counters fireball_perfect_parried / fireballs_faced_perfect_parried go into
set_stats and game_stats wherever the fireball counters are (games with a projectile log), counted like the others in
shared_core_projectiles.metrics: kind fireball, thrown while the defender was free. Ingest and projectile_backfill.py write
both from now on. Safe to run again: it recomputes everything from contact_code.
"""
PERFECT = 0x00400000


def up(con):
    con.execute(f"""UPDATE projectiles SET perfect_parry = CASE WHEN contact_code IS NULL THEN NULL
                    WHEN outcome = 'parried' AND (contact_code & {PERFECT}) != 0 THEN 1 ELSE 0 END""")
    fb = "kind = 'fireball' AND situation = 'neutral' AND perfect_parry = 1"
    for metric, side in (('fireball_perfect_parried', 'owner_id'), ('fireballs_faced_perfect_parried', 'opponent_id')):
        con.execute(f"""INSERT OR REPLACE INTO set_stats (set_key, player_id, metric, value)
                        SELECT s.set_key, s.player_id, '{metric}',
                               (SELECT COUNT(*) FROM projectiles p WHERE p.set_key = s.set_key AND p.{side} = s.player_id AND {fb})
                        FROM set_stats s WHERE s.metric = 'fireballs'""")
        con.execute(f"""INSERT OR REPLACE INTO game_stats (set_key, replay_id, player_id, character, metric, value)
                        SELECT g.set_key, g.replay_id, g.player_id, g.character, '{metric}',
                               (SELECT COUNT(*) FROM projectiles p WHERE p.set_key = g.set_key AND p.replay_id = g.replay_id
                                AND p.{side} = g.player_id AND {fb})
                        FROM game_stats g WHERE g.metric = 'fireballs'""")
