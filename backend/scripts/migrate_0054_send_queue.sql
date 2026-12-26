-- migrate_0054_send_queue.sql
--
-- [[ADR-213 — Large Sends Run in Portions Through a Worker]]
-- (task-127.2): starting a send queues it, and worker processes send it in portions.
--   * send_portions: the parts of a send, each worked through by one worker.
--   * send_instances: when it was queued and from which status, when a worker last
--     took a portion, the integration that fired it with its limit at that moment,
--     and why a send ended without going out.
--   * delivery_executions.address_key: a hash of the address, unique per send, so two
--     people sharing one inbox get one mail even in different portions.
--   * the index on the send becomes one on the send and the recipient.
--
-- SAFE ON EXISTING DATA: every new column starts empty, and a send without
-- queued_at is never touched by a worker. Safe to re-run.
--     venv/bin/python scripts/migrate.py --apply

BEGIN;

ALTER TABLE send_instances ADD COLUMN IF NOT EXISTS queued_at TIMESTAMPTZ;
ALTER TABLE send_instances ADD COLUMN IF NOT EXISTS queued_from VARCHAR(50);
ALTER TABLE send_instances ADD COLUMN IF NOT EXISTS last_served_at TIMESTAMPTZ;
ALTER TABLE send_instances ADD COLUMN IF NOT EXISTS fired_by_integration_id INTEGER
    REFERENCES integrations(id) ON DELETE SET NULL;
ALTER TABLE send_instances ADD COLUMN IF NOT EXISTS fired_ceiling INTEGER;
ALTER TABLE send_instances ADD COLUMN IF NOT EXISTS outcome_reason VARCHAR(500);

ALTER TABLE delivery_executions ADD COLUMN IF NOT EXISTS address_key VARCHAR(64);
CREATE UNIQUE INDEX IF NOT EXISTS ux_delivery_executions_send_address
    ON delivery_executions (send_instance_id, address_key) WHERE address_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_delivery_executions_send_recipient
    ON delivery_executions (send_instance_id, recipient_id);
DROP INDEX IF EXISTS ix_delivery_executions_send_instance_id;

CREATE TABLE IF NOT EXISTS send_portions (
    id SERIAL PRIMARY KEY,
    send_instance_id INTEGER NOT NULL REFERENCES send_instances(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    first_execution_id INTEGER NOT NULL,
    last_execution_id INTEGER NOT NULL,
    status VARCHAR(20) NOT NULL,
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);
CREATE INDEX IF NOT EXISTS ix_send_portions_send_status ON send_portions (send_instance_id, status);

COMMIT;
