r"""0034 (2026-12-22, T-173): how each combo's starter must be blocked.

New column hits.starter_guard (schema.sql; `ensure()` adds it before this runs): low / mid / overhead / throw / none /
unblockable, the starter's first hit, from the internal frame_data `guard` key (shotokan/guard.py; FAT atkLvl), NULL when the
starter isn't matched. This fills it for every stored hits row and writes the gd_* counters (combos started by a low or a
ground overhead and their damage) into set_stats / game_stats, from sf6.db alone (no captures). It needs the frame data first:
`py tools\cli.py guard build work\fat-framedata-2026-12-16\SF6FrameData.json`; without it every row stays NULL and
`py tools\cli.py guard backfill` fills them later. Sets ingested from now on get both from the ingest step `guard`.
Safe to run again.
"""


def up(con):
    from shotokan import guard
    cov = guard.fill_all(con)
    print(f"  0034: hits.starter_guard matched {cov['matched']} of {cov['hits']} hits rows; unmatched {cov['unmatched']}")
    if cov['hits'] and not cov['matched']:
        print(r"  0034: no guard data in frame_data yet: run py tools\cli.py guard build <FAT_JSON>, then py tools\cli.py guard backfill")
