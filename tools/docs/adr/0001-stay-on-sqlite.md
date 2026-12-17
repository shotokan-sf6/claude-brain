# Stay on SQLite

sf6.db is one SQLite file with one writer (this PC), and the site serves a read-only snapshot copied from it. Postgres or MySQL would add a server to run and back up, and would lose the one-file snapshot, for no gain at a few thousand sets. The slow publishes of 2026-12 were caused by missing indexes, not by the engine (decided 2026-12-10, confirmed in the 2026-12-13 audit). If analytics outgrow SQLite, DuckDB can read sf6.db directly as a side engine without changing the store.
