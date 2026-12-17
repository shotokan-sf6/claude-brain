r"""0019 (2026-12-17, T-84 H1): sets.code_version, the code that ingested each set.

The ingest writes codegate.version() into it: the approved code fingerprint (history\code-approved.json), or
'unapproved:<fingerprint>' when tools\ (or the run's frozen copy, shotokan\freeze.py) differs from it. ensure() adds the
column from schema.sql before migrations run; this only checks it is there and leaves every existing set NULL ("ingested
before T-84"): nothing records which code ingested them, and nothing is guessed. A re-ingest or `cli.py reanalyze` fills
it. Changes no rows, so it is harmless when a later migration has already moved user_version past 19 and it never runs.
List sets by it: `py tools\cli.py db code-versions [VERSION]`.
"""


def up(con):
    cols = [r[1] for r in con.execute('PRAGMA table_info(sets)')]
    if 'code_version' not in cols:   # ensure() adds it from schema.sql first; only an old caller of up() alone gets here
        con.execute('ALTER TABLE sets ADD COLUMN code_version TEXT')
    n = con.execute('SELECT COUNT(*) FROM sets WHERE code_version IS NULL').fetchone()[0]
    print(f'  0019: sets.code_version in place; {n} existing sets stay NULL (ingested before T-84) until re-ingested')
