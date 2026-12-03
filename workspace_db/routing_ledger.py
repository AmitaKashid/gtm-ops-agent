"""Append-only, organization-scoped routing decisions for fictional inputs."""
import hashlib
import hmac
import json
from datetime import datetime, timezone
from uuid import uuid4

from gtm_engine.routing import route
from workspace_security.authorization import Permission, require_membership

WORKFLOW = 'inbound_routing_preview'
POLICY_VERSION = 'preview-v1'
MAX_EVENTS_PER_ORGANIZATION = 1000


class EventConflict(Exception):
    """The same event key was previously used for different input."""


class LedgerFull(Exception):
    """The organization has reached the preview storage cap."""


def fingerprint(event):
    """Hash normalized supplied facts; this is pseudonymous, not anonymized."""
    payload = event.model_dump(mode='json', exclude={'event_id'})
    payload['occurred_at'] = event.occurred_at.astimezone(timezone.utc).isoformat()
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


async def record_decision(connection, identity, organization_id, event):
    """Record once per org/key; a replay returns the first stored decision.

    This transaction proposes no external action. A per-org transaction lock
    serializes creation and enforces the cap in addition to the unique index.
    """
    digest = fingerprint(event)
    async with connection.transaction():
        await require_membership(connection, identity, organization_id, Permission.WRITE)
        await connection.execute("SELECT set_config('app.organization_id', $1, true)", str(organization_id))
        await connection.execute("SELECT pg_advisory_xact_lock(hashtextextended('routing_ledger:' || $1::text, 0))", str(organization_id))
        row = await connection.fetchrow('''
            SELECT id, input_fingerprint, routing_decision, routing_reason, policy_version, completed_at
            FROM workspace_workflow_runs
            WHERE organization_id=$1 AND workflow=$2 AND event_key=$3
        ''', organization_id, WORKFLOW, event.event_id)
        if row:
            if not isinstance(row['input_fingerprint'], str) or not hmac.compare_digest(row['input_fingerprint'], digest):
                raise EventConflict()
            return {'run_id': str(row['id']), 'event_id': event.event_id,
                    'decision': row['routing_decision'], 'reason': row['routing_reason'],
                    'policy_version': row['policy_version'], 'evaluated_at': row['completed_at'], 'replayed': True}
        count = await connection.fetchval('''
            SELECT count(*) FROM workspace_workflow_runs WHERE organization_id=$1 AND workflow=$2
        ''', organization_id, WORKFLOW)
        if count >= MAX_EVENTS_PER_ORGANIZATION:
            raise LedgerFull()
        evaluated_at = datetime.now(timezone.utc)
        decision, reason, _owner = route(event, evaluated_at)
        run_id = uuid4()
        await connection.execute('''
            INSERT INTO workspace_workflow_runs
                (organization_id, id, workflow, status, completed_at, event_key, input_fingerprint,
                 routing_decision, routing_reason, policy_version)
            VALUES ($1,$2,$3,'completed',$4,$5,$6,$7,$8,$9)
        ''', organization_id, run_id, WORKFLOW, evaluated_at, event.event_id, digest,
            decision, reason, POLICY_VERSION)
        return {'run_id': str(run_id), 'event_id': event.event_id, 'decision': decision,
                'reason': reason, 'policy_version': POLICY_VERSION, 'evaluated_at': evaluated_at, 'replayed': False}
