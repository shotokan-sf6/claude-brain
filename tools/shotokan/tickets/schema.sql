-- The ticket tracker (2026-12-16): history\tickets.db, its own SQLite file (not sf6.db: no writer-lock contention
-- with reviews). Every table, column and index of tickets.db is defined here and only here; tickets.store.ensure()
-- creates what's missing and adds missing columns; renames, drops and data fixes are numbered migrations in
-- tickets\migrations (PRAGMA user_version), with a backup first. Allowed values (kind, status, owner) are checked in
-- tickets\store.py, not by CHECK constraints, so a new value needs no table rebuild.

CREATE TABLE IF NOT EXISTS tickets (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,   -- shown as T-<id>; never reused (AUTOINCREMENT)
    title           TEXT NOT NULL,
    kind            TEXT NOT NULL,                       -- question / todo / suggestion / proposal / bug / decision-needed
    body            TEXT NOT NULL DEFAULT '',            -- markdown: context, numbers, what approving does
    options         TEXT,                                -- JSON list of {key, label, detail, recommended} or NULL
    status          TEXT NOT NULL DEFAULT 'open',        -- open / approved / rejected / deferred / in-progress / done
    priority        INTEGER NOT NULL DEFAULT 2,          -- 1 high, 2 normal, 3 low
    owner           TEXT NOT NULL DEFAULT 'shog',        -- shog / R&D / coaching
    source          TEXT,                                -- session name and file refs (work\proposals\x.md#heading)
    dedupe_key      TEXT UNIQUE,                         -- stable key so imports and re-adds don't duplicate
    tags            TEXT NOT NULL DEFAULT '[]',          -- JSON list of strings
    created_at      TEXT NOT NULL,                       -- UTC ISO 8601, 'YYYY-MM-DDTHH:MM:SSZ'
    updated_at      TEXT NOT NULL,
    decided_at      TEXT,                                -- last approve / reject / defer
    decision_option TEXT,                                -- the chosen option key (approve)
    decision_note   TEXT                                 -- the note given with the last decision
);
CREATE INDEX IF NOT EXISTS tickets_status ON tickets (status);
CREATE INDEX IF NOT EXISTS tickets_decided ON tickets (decided_at);

-- Append-only: every status change and note, with who did it (app / cli / a session name). Never updated or deleted.
CREATE TABLE IF NOT EXISTS ticket_events (
    event_id    INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id   INTEGER NOT NULL REFERENCES tickets (id),
    at          TEXT NOT NULL,                           -- UTC ISO 8601
    who         TEXT NOT NULL,
    action      TEXT NOT NULL,                           -- created / approve / reject / defer / start / done / reopen / note
    from_status TEXT,
    to_status   TEXT,
    option      TEXT,
    note        TEXT
);
CREATE INDEX IF NOT EXISTS ticket_events_ticket ON ticket_events (ticket_id, event_id);
