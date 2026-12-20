r"""0028 (2026-12-20, T-146): the damage lens "Own offense beaten by a reversal" split in two.

The lens counted every hit whose attacker started the move out of wake-up (hit kind 'reversal'), lights included. It is
now 'Own offense beaten by an invincible reversal' (Drive Reversal; a special / super frame data marks invincible, or
armor / a counter, from frame 1) and 'Own offense beaten by a wake-up button' (everything else), sorted by the attacker's
character and the hit's starter label (shotokan/revlens.py, frame data through shotokan/invuln.py). This rewrites the
stored hits rows that carry the old lens and turns each victim's damage-taken rows for it (set_stats and game_stats
'taken_share: ...' / 'taken_dmg: ...') into rows for the two new lenses, recounted from the stored hits. No schema change;
sets ingested from now on get the new lenses from the analyzer (or, for analyzer output written before, from
shared_core_db.ingest_set). The generated Quick reads keep the old habit title until `py tools\cli.py reads regen`.
Safe to run again.
"""


def up(con):
    from shotokan import revlens
    n = revlens.relabel(con, quiet=False)
    return n.get(revlens.INVINCIBLE, 0) + n.get(revlens.BUTTON, 0)
