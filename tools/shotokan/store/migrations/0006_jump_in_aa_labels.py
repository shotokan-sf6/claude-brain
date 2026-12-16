"""0006 (2026-12-15): jump-in anti-air labels get their strength back from the hit rows.

`defense_backfill.py` read the capture's raw move names until 2026-12-15, so the `jump_ins` rows it rebuilt (every set
before the 2026-12-15 throw-tech fix) name a special anti-air by its animation alone: "Tensenrin" for "Tensenrin (M)",
"Shoryuken" for "Shoryuken (L)", and "Cannon Spike (H)" for every Cannon Spike (the game plays the H animation for all of
them). The analyzer takes the strength from the input bitmask (2026-12-09), and its `hits` rows have it. This copies the
label of the matching hit into `jump_ins.anti_air_with`: the defender's hit on the jumper in the same replay and round,
starting 0-3 round-timer seconds after the jump began, whose starter is the same special with a strength or OD
("<base> (L|M|H|OD)"); the nearest in time wins, and a row with two different candidates at that time is left alone.
Only rows the jump-in counts as anti-aired (anti-air, air-to-air, trade) with a label are read. `pressed` and the
`whiff_windows` labels keep the raw names until `defense_backfill.py` (fixed the same day) or a re-analysis rebuilds them.
No registry metric reads the label (the MCP tool `anti_airs` lists it); no counter changes. Safe to run again.
"""
import re

STRENGTH = re.compile(r'^(?P<base>.+?) \((?:L|M|H|OD)\)$')
ANTI_AIRED = ('anti-air', 'air-to-air', 'trade')
WINDOW = 3          # round-timer seconds from the jump's start to the hit


def _base(label):
    m = STRENGTH.match(label or '')
    return m.group('base') if m else label


def changes(con):
    """[(rowid, old label, new label)] for the jump_ins rows whose anti-air label differs from the matching hit's."""
    hits = {}
    for rid, rnd, t, a, v, starter in con.execute(
            'SELECT replay_id, round, round_timer, attacker_id, victim_id, starter FROM hits WHERE starter LIKE "% (%)"'):
        if STRENGTH.match(starter or ''):
            hits.setdefault((rid, rnd, a, v), []).append((t, starter))
    out = []
    q = ('SELECT rowid, replay_id, round, round_timer, defender_id, jumper_id, anti_air_with FROM jump_ins '
         f'WHERE anti_air_with IS NOT NULL AND result IN ({",".join("?" * len(ANTI_AIRED))})')
    for rowid, rid, rnd, t, d, j, lab in con.execute(q, ANTI_AIRED):
        base = _base(lab)
        cand = [(t - ht, s) for ht, s in hits.get((rid, rnd, d, j), ()) if 0 <= t - ht <= WINDOW and _base(s) == base]
        if not cand: continue
        best = min(c[0] for c in cand)
        labels = {s for dt, s in cand if dt == best}
        if len(labels) == 1:
            new = labels.pop()
            if new != lab: out.append((rowid, lab, new))
    return out


def up(con):
    rows = changes(con)
    con.executemany('UPDATE jump_ins SET anti_air_with = ? WHERE rowid = ?', [(new, rowid) for rowid, _, new in rows])
    return len(rows)
