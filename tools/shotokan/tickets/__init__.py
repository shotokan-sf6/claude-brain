r"""The ticket tracker (2026-12-16): every open question, to-do and unresolved suggestion as a numbered ticket (T-<n>)
in its own SQLite file, history\tickets.db (paths.TICKETS, SHOTOKAN_TICKETS), not sf6.db, so it never waits on the
sf6.db writer lock. The player reads the details in a local web app (Docker\shotokan-tickets, http://127.0.0.1:8200)
and approves by number there or in chat; the sessions approve through `py tools\cli.py ticket approve N`.

  schema.sql    tables tickets + ticket_events (append-only log); the only place tickets.db's tables are defined
  migrations\   numbered data fixes for tickets.db (PRAGMA user_version), as store\migrations does for sf6.db
  store.py      ensure / backup / add / get / listing / act / note / decided (stdlib only; the app's container mounts
                this folder and calls it)
  client.py     open_backend(): the app's HTTP API while the app serves this tickets.db, else the file (one writer at a
                time: SQLite locking doesn't cross the Docker bind mount)
  importer.py   `ticket import todo`: TODO-sean.md unchecked items and concept-ideas.md open statuses -> tickets
  cli.py        `py tools\cli.py ticket ...`

docs\ARCHITECTURE.md, "Ticket tracker", has the rules.
"""
