-- migrate_0056_send_pace.sql
--
-- [[ADR-213 — Large Sends Run in Portions Through a Worker]] (task-127.6): all
-- workers share one highest speed. This table has one row, saying when mails were
-- last handed over and how many.
--
-- SAFE ON EXISTING DATA: one new, empty table. Without a speed in Settings it is
-- not used. Safe to re-run.
--     venv/bin/python scripts/migrate.py --apply

BEGIN;

CREATE TABLE IF NOT EXISTS send_pace (
    id INTEGER PRIMARY KEY,
    handed_over_at TIMESTAMPTZ,
    mails INTEGER NOT NULL
);

COMMIT;
