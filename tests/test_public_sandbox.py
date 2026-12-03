from datetime import datetime, timezone
from itertools import product

from fastapi.testclient import TestClient
from api.main import app
from gtm_engine.public_sandbox import SandboxChoices, run_sandbox

AS_OF = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def expected_route(c):
    # Explicit reference decision table, separate from the routing function.
    if c.customer == 'unknown': return 'review', 'customer_status_unknown'
    if c.customer == 'existing': return 'customer_success', 'existing_customer'
    if c.opportunity == 'unknown': return 'review', 'opportunity_status_unknown'
    if c.opportunity == 'open':
        return ('existing_owner', 'open_opportunity') if c.owner == 'present' else ('review', 'opportunity_owner_unknown')
    if c.territory != 'dach': return 'review', 'territory_unknown_or_unsupported'
    if c.size == 'unknown': return 'review', 'company_size_unknown'
    if c.intent == 'demo_request' and c.size == 'large': return 'sales', 'qualified_demo_request'
    return 'nurture', 'fit_or_intent_below_threshold'


def test_all_648_bounded_scenarios_follow_the_documented_policy():
    values = product(['new','existing','unknown'], ['none','open','unknown'],
                     ['dach','other','unknown'], ['small','large','unknown'],
                     ['demo_request','content_download'], ['present','unavailable'],
                     ['present','unavailable'])
    count = 0
    for customer, opportunity, territory, size, intent, owner, amount in values:
        c = SandboxChoices(customer=customer, opportunity=opportunity, territory=territory,
                           size=size, intent=intent, owner=owner, amount=amount)
        result = run_sandbox(c, AS_OF)
        assert (result['route']['decision'], result['route']['reason']) == expected_route(c)
        assert result['replay'] == {'decision': 'duplicate', 'scope': 'single_batch_only'}
        assert result['crm_review']['review_candidates'] == int(owner == 'unavailable' or amount == 'unavailable')
        count += 1
    assert count == 648


def test_public_endpoint_is_fictional_bounded_and_does_not_cache():
    client = TestClient(app)
    response = client.get('/demo/sandbox', params={'customer':'new','opportunity':'none',
                          'territory':'dach','size':'large','intent':'demo_request',
                          'owner':'present','amount':'unavailable'})
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    body = response.json()
    assert body['mode'] == 'fictional_in_memory' and body['route']['decision'] == 'sales'
    assert body['replay']['decision'] == 'duplicate'
    assert body['crm_review']['review_candidates'] == 1
    assert 'No HubSpot access' in body['note']
    assert client.get('/demo/sandbox', params={'customer':'arbitrary text'}).status_code == 422
    assert client.get('/demo/sandbox', params={'unknown_field':'x'}).status_code == 400
    assert client.get('/demo/sandbox?customer=new&customer=existing').status_code == 400


def test_sandbox_does_not_call_hubspot(monkeypatch):
    import httpx
    def forbidden(*args, **kwargs): raise AssertionError('Network calls forbidden')
    monkeypatch.setattr(httpx.Client, 'send', forbidden)
    monkeypatch.setattr(httpx.AsyncClient, 'send', forbidden)
    result = run_sandbox(SandboxChoices(), AS_OF)
    assert result['mode'] == 'fictional_in_memory'


def test_hosted_workspace_blocks_public_sandbox(monkeypatch):
    from fastapi import FastAPI
    from api.middleware.hosted_workspace import HostedWorkspaceBoundary
    from api.routers.demo_routing import router
    monkeypatch.setenv('APP_ENV','production')
    monkeypatch.setenv('WORKSPACE_HOSTED_UI_ENABLED','true')
    monkeypatch.setenv('WORKSPACE_ENABLED','true')
    monkeypatch.setenv('PUBLIC_DEMO','false')
    isolated = FastAPI()
    isolated.add_middleware(HostedWorkspaceBoundary)
    isolated.include_router(router)
    assert TestClient(isolated).get('/demo/sandbox').status_code == 404
