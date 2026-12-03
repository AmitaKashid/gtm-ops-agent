import asyncio
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from gtm_engine.routing import LeadEvent
from workspace_db import routing_ledger as ledger

NOW = datetime.now(timezone.utc).replace(microsecond=0)
BASE = {'event_id':'test-event', 'event_type':'demo_request', 'occurred_at':NOW,
        'country':'DE', 'company_domain':'example.com', 'employee_count':75,
        'known_customer':False, 'open_opportunity':False}

class Transaction:
    async def __aenter__(self): pass
    async def __aexit__(self, *args): pass

class Connection:
    def __init__(self): self.rows = {}; self.limit = None
    def transaction(self): return Transaction()
    async def fetchrow(self, sql, org, workflow, key): return self.rows.get((org, workflow, key))
    async def fetchval(self, sql, org, workflow):
        return self.limit if self.limit is not None else sum(1 for k in self.rows if k[:2] == (org, workflow))
    async def execute(self, sql, *args):
        if 'INSERT INTO workspace_workflow_runs' in sql:
            org, run_id, workflow, at, key, digest, decision, reason, policy = args
            self.rows[(org, workflow, key)] = {'id':run_id, 'input_fingerprint':digest, 'routing_decision':decision, 'routing_reason':reason, 'policy_version':policy, 'completed_at':at}


def test_first_request_replay_conflict_and_organization_scope(monkeypatch):
    async def allow(*args): pass
    monkeypatch.setattr(ledger, 'require_membership', allow)
    async def run():
        c=Connection(); a,b=uuid4(),uuid4(); event=LeadEvent(**BASE)
        first=await ledger.record_decision(c, object(), a, event)
        replay=await ledger.record_decision(c, object(), a, event)
        other=await ledger.record_decision(c, object(), b, event)
        assert not first['replayed'] and replay['replayed']
        assert first['run_id'] == replay['run_id'] and first['run_id'] != other['run_id']
        assert first['decision'] == replay['decision'] == 'sales'
        with pytest.raises(ledger.EventConflict):
            await ledger.record_decision(c, object(), a, LeadEvent(**(BASE | {'employee_count':49})))
        assert len(c.rows) == 2
    asyncio.run(run())


def test_limit_still_allows_existing_event_replay(monkeypatch):
    async def allow(*args): pass
    monkeypatch.setattr(ledger, 'require_membership', allow)
    async def run():
        c=Connection(); org=uuid4(); event=LeadEvent(**BASE)
        await ledger.record_decision(c, object(), org, event)
        c.limit=ledger.MAX_EVENTS_PER_ORGANIZATION
        assert (await ledger.record_decision(c, object(), org, event))['replayed']
        with pytest.raises(ledger.LedgerFull):
            await ledger.record_decision(c, object(), org, LeadEvent(**(BASE | {'event_id':'new'})))
    asyncio.run(run())


def test_fingerprint_normalizes_equivalent_times_and_changes_with_facts():
    original=LeadEvent(**BASE)
    same=LeadEvent(**(BASE | {'occurred_at':NOW.isoformat().replace('+00:00','Z')}))
    changed=LeadEvent(**(BASE | {'employee_count':76}))
    assert ledger.fingerprint(original) == ledger.fingerprint(same)
    assert ledger.fingerprint(original) != ledger.fingerprint(changed)


def test_denied_membership_prevents_access_to_ledger(monkeypatch):
    from workspace_security.authorization import AccessDenied
    async def deny(*args): raise AccessDenied()
    monkeypatch.setattr(ledger, 'require_membership', deny)
    class NoAccess(Connection):
        async def execute(self, *args): raise AssertionError('No ledger access should occur')
    with pytest.raises(AccessDenied):
        asyncio.run(ledger.record_decision(NoAccess(), object(), uuid4(), LeadEvent(**BASE)))
