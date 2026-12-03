"""Real PostgreSQL concurrency and tenant tests; use an isolated test database."""
import asyncio
import os
from datetime import datetime, timezone
from uuid import uuid4

import asyncpg
import pytest
from gtm_engine.routing import LeadEvent
from workspace_db.migrate import apply_migrations, load_migrations
from workspace_db.routing_ledger import EventConflict, record_decision
from workspace_security.authorization import AccessDenied
from workspace_security.identity import VerifiedIdentity

pytestmark = pytest.mark.skipif(not os.getenv('TEST_DATABASE_URL'), reason='TEST_DATABASE_URL not set')


def test_concurrent_replays_conflicts_and_tenant_isolation():
    async def run():
        url = os.environ['TEST_DATABASE_URL']
        owner = await asyncpg.connect(url)
        suffix = uuid4().hex
        schema, role = 'routing_test_' + suffix, 'routing_role_' + suffix
        org_a, org_b, user, viewer = uuid4(), uuid4(), uuid4(), uuid4()
        identity = VerifiedIdentity('https://id.example/', 'routing-member')
        reader = VerifiedIdentity('https://id.example/', 'routing-viewer')
        try:
            await owner.execute(f'CREATE SCHEMA "{schema}"')
            await owner.execute("SELECT set_config('search_path', $1, false)", schema)
            await apply_migrations(owner, load_migrations())
            await owner.execute('INSERT INTO workspace_organizations(id,name) VALUES($1,$2),($3,$4)',org_a,'Synthetic A',org_b,'Synthetic B')
            await owner.execute('INSERT INTO workspace_users(id,identity_issuer,identity_subject) VALUES($1,$2,$3),($4,$2,$5)',user,identity.issuer,identity.subject,viewer,reader.subject)
            await owner.execute("INSERT INTO workspace_memberships(organization_id,user_id,role) VALUES($1,$2,'member'),($3,$2,'member'),($1,$4,'viewer')",org_a,user,org_b,viewer)
            await owner.execute(f'CREATE ROLE "{role}" NOLOGIN')
            await owner.execute(f'GRANT USAGE ON SCHEMA "{schema}" TO "{role}"')
            await owner.execute(f'GRANT SELECT ON workspace_organizations, workspace_users, workspace_memberships TO "{role}"')
            await owner.execute(f'GRANT UPDATE (created_at) ON workspace_memberships TO "{role}"')
            await owner.execute(f'GRANT SELECT, INSERT ON workspace_workflow_runs TO "{role}"')
            event = LeadEvent(event_id='same-event', event_type='demo_request', occurred_at=datetime.now(timezone.utc), country='DE', company_domain='example.com', employee_count=75, known_customer=False, open_opportunity=False)
            async def submit():
                conn = await asyncpg.connect(url)
                try:
                    await conn.execute(f'SET ROLE "{role}"')
                    await conn.execute("SELECT set_config('search_path', $1, false)",schema)
                    return await record_decision(conn,identity,org_a,event)
                finally: await conn.close()
            results = await asyncio.gather(*(submit() for _ in range(12)))
            assert sum(not item['replayed'] for item in results) == 1
            assert sum(item['replayed'] for item in results) == 11
            assert len({item['run_id'] for item in results}) == 1
            conn = await asyncpg.connect(url)
            try:
                await conn.execute(f'SET ROLE "{role}"')
                await conn.execute("SELECT set_config('search_path', $1, false)",schema)
                other = await record_decision(conn,identity,org_b,event)
                assert not other['replayed'] and other['run_id'] != results[0]['run_id']
                with pytest.raises(EventConflict):
                    await record_decision(conn,identity,org_a,event.model_copy(update={'employee_count':49}))
                with pytest.raises(AccessDenied):
                    await record_decision(conn,reader,org_a,event)
                async with conn.transaction():
                    await conn.execute("SELECT set_config('app.organization_id',$1,true)",str(org_a))
                    assert await conn.fetchval('SELECT count(*) FROM workspace_workflow_runs') == 1
                async with conn.transaction():
                    await conn.execute("SELECT set_config('app.organization_id',$1,true)",str(org_b))
                    assert await conn.fetchval('SELECT count(*) FROM workspace_workflow_runs') == 1
            finally: await conn.close()
        finally:
            try:
                await owner.execute('SET search_path TO public')
                await owner.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
                await owner.execute(f'DROP ROLE IF EXISTS "{role}"')
            finally: await owner.close()
    asyncio.run(run())
