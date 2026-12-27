-- migrate_0058_consent_reason.sql
--
-- task-246, [[ADR-163 — Per-Channel Consent and Addressability]] addendum of
-- 2026-12-25: a consent event carries a reason code from ADR-208's list and no
-- free text. The wording a push visitor accepted, and when, get columns of
-- their own (ADR-205 point 7).
--
-- DELETES TEXT FOR GOOD. Carried over: the push wording with its time, and what
-- a provider reported (bounced, complained, else other). An unsubscribe link's opt-out gets
-- `unsubscribed`. Every other note is dropped, in the consent events and in the
-- consent sync log, which held a second copy. Back up first if you need them.
-- Safe to re-run.
--     venv/bin/python scripts/migrate.py --apply

BEGIN;

ALTER TABLE consent_events ADD COLUMN IF NOT EXISTS reason VARCHAR(30);
ALTER TABLE consent_events ADD COLUMN IF NOT EXISTS wording VARCHAR(200);
ALTER TABLE consent_events ADD COLUMN IF NOT EXISTS wording_accepted_at TIMESTAMPTZ;

DO $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = 'consent_events' AND column_name = 'note'
    ) THEN
        UPDATE consent_events
        SET wording = substring(note FROM '^web push subscription; soft ask accepted(?: at \S+)?: (.*)$'),
            wording_accepted_at =
                substring(note FROM '^web push subscription; soft ask accepted at (\S+): ')::timestamptz
        WHERE source = 'web_push' AND note LIKE 'web push subscription; soft ask accepted%';

        UPDATE consent_events
        SET reason = CASE
            WHEN source = 'provider' AND note = 'bounce' THEN 'bounced'
            WHEN source = 'provider' AND note = 'complaint' THEN 'complained'
            WHEN source = 'provider' AND note IS NOT NULL THEN 'other'
            WHEN source = 'unsubscribe' THEN 'unsubscribed'
        END
        WHERE status = 'opted_out' AND source IN ('provider', 'unsubscribe');
    END IF;
END $$;

ALTER TABLE consent_events DROP COLUMN IF EXISTS note;
ALTER TABLE consent_sync_logs DROP COLUMN IF EXISTS note;

COMMIT;
