-- migrate_0057_drop_slot_index.sql
--
-- [[ADR-213 — Large Sends Run in Portions Through a Worker]] (task-127.7): the
-- index on the slot alone is covered by ix_decision_resolutions_slot_recipient.
-- Having both made large sends slow: while a send fills the table its
-- statistics are out of date, and PostgreSQL then may take the narrow one, which
-- reads everything the send has chosen so far, for every person.
--
-- SAFE ON EXISTING DATA: no row is touched, and every lookup by slot keeps an
-- index. Safe to re-run.
--     venv/bin/python scripts/migrate.py --apply

BEGIN;

DROP INDEX IF EXISTS ix_decision_resolutions_decision_slot_id;

COMMIT;
