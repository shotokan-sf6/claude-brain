# Every derived step runs in the one ingest pipeline

Every derived table is written by a step in `review/ingest.py STEPS`, which runs in a fixed order for every ingest, queue run and re-analysis. Before this, derived tables were filled by separate scripts someone had to remember to run, so a set could be ingested without its combos, spectra or lethal check. Backfills and full rebuilds (`reanalyze`, `character_combos.py DB`) reuse the same step functions instead of carrying their own logic.
