r"""SHOTOKAN: SF6 replay review pipeline as one package (2026-12-10).

  store     schema, layers, migrations, backups, review-layer export       (store/)
  metrics   the metrics registry                                           (metrics.py)
  intake    captures from any machine: sidecars, bundles, played order     (intake/)
  review    review folders, the ingest pipeline, batch queues              (review/)
  reports   modular reports: templates + data sections                     (reports/)
  cli       the command line: py tools\cli.py help

docs\ARCHITECTURE.md explains how the parts fit and the rules that keep them consistent.
"""
