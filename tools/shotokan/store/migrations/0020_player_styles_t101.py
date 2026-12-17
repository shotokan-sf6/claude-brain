r"""0020 (2026-12-17, T-101, shog approved P5 / P6): player-style clean-up for the shotokan-player-styles skill.

1. Set-style field (reads.archetype). The field holds a set style only (Aggressive, Defensive, Fundamentalist, Balanced),
   never a player archetype. Rows whose text clearly names a set style are normalized to it: "Aggressive, provisional"
   -> Aggressive; "Counter-puncher (pooled); set style Defensive, provisional" -> Defensive. The old text is kept at the
   end of the row's evidence ("Set-style field was ..."), and the matching entry in review_docs 'archetypes' (same set,
   same player, same text) gets the same change. Rows that name only a player archetype ("Rushdown", "Observer /
   Counter-puncher", "Balanced / throw-heavy") stay as written.
2. Temperament (defense) labels in reads.temperament and in review_docs 'archetypes' doc_temperament. The measure never
   changed (tools/spectra.py: the same reversal-timing share, the same PRESS set and built-in cuts since 2026-11-18); only
   its end names did, twice on 2026-12-17: Impulsive / Mindful -> Presses at once / Waits -> Reversal timing / Delay
   timing. The generated strings ("Leans mindful (4/5 toward mindful)", "Waits (5/5 toward waiting)") are relabelled to
   the current words with the same score ("Leans to delay timing (4/5 toward delay timing)"). Only the exact generated
   form changes; hand-written temperament text (review_docs key 'temperament', free text in reads) stays as written.

Safe to run again (a second run finds nothing). No recompute needed. Afterwards: `py tools\cli.py db export-review`
(the review layer's file copy).
"""
import json
import re

SET_STYLES = ('Aggressive', 'Defensive', 'Fundamentalist', 'Balanced')
_SS = '|'.join(SET_STYLES)
_LEADS = re.compile(rf'^({_SS}),\s+\S')                 # "Aggressive, provisional", "Balanced, proactive (...)"
_NAMES = re.compile(rf'\bset style ({_SS})\b')          # "Counter-puncher (pooled); set style Defensive, provisional"

NEW_TEMP = ['Reversal timing', 'Leans to reversal timing', 'Mixed', 'Leans to delay timing', 'Delay timing']
OLD_TEMP = {   # suffix word -> the five labels, left (score 1) to right (score 5)
    'mindful': ['Very impulsive', 'Leans impulsive', 'In between', 'Leans mindful', 'Very mindful'],
    'waiting': ['Presses at once', 'Leans to pressing at once', 'Mixed', 'Leans to waiting', 'Waits'],
}
_TEMP = re.compile(r'^(.+) \(([1-5])/5 toward (mindful|waiting)\)$')
NOTE = ' Set-style field was "{old}" (normalized 2026-12-17, T-101).'


def set_style(text):
    """The set style a set-style field clearly names, or None (a player archetype, or already a plain set style)."""
    if not text or text in SET_STYLES:
        return None
    m = _NAMES.search(text) or _LEADS.match(text)
    return m.group(1) if m else None


def temperament(text):
    """The current-words form of a generated Temperament (defense) string with old end names, or None."""
    m = _TEMP.match(text or '')
    if not m or m.group(1) not in OLD_TEMP[m.group(3)]:
        return None
    return f'{NEW_TEMP[OLD_TEMP[m.group(3)].index(m.group(1))]} ({m.group(2)}/5 toward delay timing)'


def _note(evidence, old):
    return (evidence or '').rstrip() + NOTE.format(old=old)


def plan(con):
    """Every change as (table, key, field, old, new), read-only; up() applies the same list."""
    out = []
    for key, pid, arch, ev, temp in con.execute('SELECT set_key, player_id, archetype, evidence, temperament FROM reads'):
        ss = set_style(arch)
        if ss:
            out.append(('reads', (key, pid), 'archetype', arch, ss))
            out.append(('reads', (key, pid), 'evidence', ev, _note(ev, arch)))
        nt = temperament(temp)
        if nt:
            out.append(('reads', (key, pid), 'temperament', temp, nt))
    for key, rows in con.execute("SELECT set_key, rows FROM review_docs WHERE dataset = 'archetypes'"):
        try:
            data = json.loads(rows)
        except (TypeError, ValueError):
            continue
        if not isinstance(data, list):
            continue
        changed = False
        for r in data:
            if not isinstance(r, dict):
                continue
            ss = set_style(r.get('archetype'))
            if ss:
                r['evidence'] = _note(r.get('evidence'), r['archetype']); r['archetype'] = ss; changed = True
            nt = temperament(r.get('doc_temperament'))
            if nt:
                r['doc_temperament'] = nt; changed = True
        if changed:
            out.append(('review_docs', key, 'rows', rows, json.dumps(data, ensure_ascii=False)))
    return out


def counts(changes):
    c = {}
    for t, _, f, _, _ in changes:
        c[f'{t}.{f}'] = c.get(f'{t}.{f}', 0) + 1
    return c


def up(con):
    ch = plan(con)
    for t, k, f, _, new in ch:
        if t == 'reads':
            con.execute(f'UPDATE reads SET {f} = ? WHERE set_key = ? AND player_id = ?', (new, k[0], k[1]))
        else:
            con.execute("UPDATE review_docs SET rows = ? WHERE set_key = ? AND dataset = 'archetypes'", (new, k))
    c = counts(ch)
    print(f"  0020: {c.get('reads.archetype', 0)} set-style fields normalized, {c.get('reads.temperament', 0)} reads "
          f"temperament labels relabelled, {c.get('review_docs.rows', 0)} review_docs archetypes datasets updated")
