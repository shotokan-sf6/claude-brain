# tickets.db migrations

Numbered data fixes for `history\tickets.db`, the same way `store\migrations` works for sf6.db: `NNNN_name.py` with
`up(con)`, or `NNNN_name.sql`. `tickets.store.ensure()` runs the ones above the database's `PRAGMA user_version`, after a
backup (`tickets.db.bak-<date>-migrate-NNNN`). New tables and columns need no migration: add them to `..\schema.sql`
and `ensure()` creates them. None yet (2026-12-16).
