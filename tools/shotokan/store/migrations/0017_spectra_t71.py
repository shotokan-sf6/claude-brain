r"""0017 (2026-12-17): spectra after the T-71 audit (shog approved T-73, T-74, T-76, T-77; tools/spectra.py).

- Dropped: Composure and Adaptability (T-73). Press value and Cash-in are no longer spectra of their own: they qualify
  Button economy and Drive spending (T-74). Their spectra rows go; spectra_raw keeps pressvalue / cashin (qualifiers) and
  loses composure / elasticity.
- Renamed: Neutral -> Jumping, Resource use -> Drive spending (T-74 / T-77). Rows are renamed in place, so a set the next
  recompute can't reach keeps its score under the new name.
- New table style_labels (schema.sql; `ensure()` creates it), filled by the spectra step.
The scores themselves (new Temperament ends, Risk tolerance without forward jumps, Poke volume, Variety scored against the
character) need the recompute: `py tools\cli.py reanalyze --post --live --steps spectra,archetypes`. Safe to run again.
"""

DROP_AXES = ('Composure', 'Adaptability', 'Press value', 'Cash-in')
RENAME = (('Neutral', 'Jumping'), ('Resource use', 'Drive spending'))
DROP_RAW = ('composure', 'elasticity')


def up(con):
    q = ','.join('?' * len(DROP_AXES))
    n_drop = con.execute(f'DELETE FROM spectra WHERE axis IN ({q})', DROP_AXES).rowcount
    n_ren = 0
    for old, new in RENAME:
        con.execute('DELETE FROM spectra WHERE axis=? AND EXISTS (SELECT 1 FROM spectra s2 WHERE s2.set_key=spectra.set_key '
                    'AND s2.player_id=spectra.player_id AND s2.axis=?)', (old, new))
        n_ren += con.execute('UPDATE spectra SET axis=? WHERE axis=?', (new, old)).rowcount
    q = ','.join('?' * len(DROP_RAW))
    n_raw = con.execute(f'DELETE FROM spectra_raw WHERE axis_key IN ({q})', DROP_RAW).rowcount
    print(f'  0017: {n_drop} spectra rows of dropped axes removed, {n_ren} renamed, {n_raw} spectra_raw rows removed')
