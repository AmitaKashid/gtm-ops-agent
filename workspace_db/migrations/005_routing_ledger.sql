-- Append-only routing decisions; raw lead facts are not stored.
ALTER TABLE workspace_workflow_runs
    ADD COLUMN event_key TEXT,
    ADD COLUMN input_fingerprint TEXT,
    ADD COLUMN routing_decision TEXT,
    ADD COLUMN routing_reason TEXT,
    ADD COLUMN policy_version TEXT,
    ADD CONSTRAINT workspace_routing_key_size CHECK (event_key IS NULL OR length(event_key) BETWEEN 1 AND 64),
    ADD CONSTRAINT workspace_routing_fingerprint_size CHECK (input_fingerprint IS NULL OR input_fingerprint ~ '^[0-9a-f]{64}$');

CREATE UNIQUE INDEX workspace_runs_unique_event_key
    ON workspace_workflow_runs (organization_id, workflow, event_key)
    WHERE event_key IS NOT NULL;
