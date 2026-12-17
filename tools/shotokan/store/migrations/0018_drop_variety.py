r"""0018 (2026-12-17): Variety dropped (shog, after the T-71 audit; tools/spectra.py), like Composure and Adaptability in 0017.

- Its spectra rows and spectra_raw 'variety' rows go.
- Style labels renamed with it (shog, 2026-12-17) go too, so no set keeps an old name the recompute can't reach:
  Button economy x Press value (Observer-sniper, Quiet, Bully -> Observant, Passive, Button taker) and Offense mix x
  Temperament (offense) (Throw-looper, Shimmy player, Plus-frame presser, Stagger player -> Tick-thrower, Judoka,
  Turn-Stealer, Turn-Taker; the offense measure changed to "presses when minus").
The new scores and labels need the recompute: `py tools\cli.py reanalyze --post --live --steps spectra,archetypes`. Safe to
run again.
"""

OLD_LABELS = ('Observer-sniper', 'Quiet', 'Bully', 'Throw-looper', 'Shimmy player', 'Plus-frame presser', 'Stagger player')


def up(con):
    n_sp = con.execute("DELETE FROM spectra WHERE axis = 'Variety'").rowcount
    n_raw = con.execute("DELETE FROM spectra_raw WHERE axis_key = 'variety'").rowcount
    q = ','.join('?' * len(OLD_LABELS))
    n_lab = con.execute(f'DELETE FROM style_labels WHERE label IN ({q})', OLD_LABELS).rowcount
    print(f'  0018: {n_sp} Variety spectra rows, {n_raw} spectra_raw rows and {n_lab} style labels with old names removed')
