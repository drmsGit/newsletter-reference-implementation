-- migrate_0059_consent_written_time.sql
--
-- task-457, [[ADR-163 — Per-Channel Consent and Addressability]] addendum of
-- 2026-12-27: a consent event carries the time it was written, not the time its
-- transaction began. The newest event decides who gets a mail, so an unsubscribe
-- written after a CRM sync must not look older because its request began first.
--
-- SAFE ON EXISTING DATA: only the default for new rows changes, and every row
-- already there keeps its time. Safe to re-run.
--     venv/bin/python scripts/migrate.py --apply

BEGIN;

ALTER TABLE consent_events ALTER COLUMN created_at SET DEFAULT clock_timestamp();

COMMIT;
