-- migrate_0055_send_notices.sql
--
-- [[ADR-213 — Large Sends Run in Portions Through a Worker]] and
-- [[ADR-204 — System Mail Is Written in Code, Sent by the Platform and Kept on Its Own Sender]]
-- (task-127.10): a send that needs a person is noted here, and the app mails it.
--
-- SAFE ON EXISTING DATA: one new, empty table. Nothing that happened before is
-- reported. Safe to re-run.
--     venv/bin/python scripts/migrate.py --apply

BEGIN;

CREATE TABLE IF NOT EXISTS send_notices (
    id SERIAL PRIMARY KEY,
    event VARCHAR(20) NOT NULL,
    send_instance_id INTEGER NOT NULL REFERENCES send_instances(id) ON DELETE CASCADE,
    pending_action_id INTEGER REFERENCES pending_actions(id) ON DELETE CASCADE,
    reason VARCHAR(500),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    mailed_to JSON,
    tries INTEGER NOT NULL DEFAULT 0,
    try_again_at TIMESTAMPTZ,
    done_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_send_notices_send ON send_notices (send_instance_id, event);
CREATE INDEX IF NOT EXISTS ix_send_notices_open ON send_notices (id) WHERE done_at IS NULL;

COMMIT;
