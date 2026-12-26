r"""0037 (2026-12-26, T-244): review_lists and review_list_ids, the replay lists approved for automatic Quick reviews.

Two new tables in schema.sql; `ensure()` creates them before this runs. They start empty and nothing fills them by itself:
`py tools\cli.py review-lists approve FILE --note ... --focus CFN` does, after a yes. Safe to run again.
"""


def up(con):
    n = con.execute("SELECT COUNT(*) FROM review_lists WHERE status = 'approved'").fetchone()[0]
    print(f'  T-244: {n} lists approved for automatic reviews (none start without one)')
