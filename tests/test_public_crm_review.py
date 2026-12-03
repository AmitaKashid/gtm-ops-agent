from fastapi.testclient import TestClient
from api.main import app
from integrations.hubspot.client import DealBatch
from integrations.hubspot.crm_review import summarize_review


def test_fictional_review_uses_the_same_crm_presence_policy():
    response = TestClient(app).get('/demo/crm-review')
    assert response.status_code == 200
    assert response.headers['cache-control'] == 'no-store'
    data = response.json()
    assert data['mode'] == 'fictional_example'
    result = data['result']
    assert result == summarize_review(DealBatch([
        {'hubspot_owner_id': 'example-owner-a', 'amount': '5000'},
        {'hubspot_owner_id': 'example-owner-b', 'amount': '12000'},
        {'hubspot_owner_id': 'example-owner-c', 'amount': None},
    ], 1, False))
    assert (result['deals_read'], result['review_candidates']) == (3, 1)
    assert 'no HubSpot account was accessed' in data['note']
    assert 'example-owner' not in response.text


def test_hosted_workspace_blocks_public_review(monkeypatch):
    from fastapi import FastAPI
    from api.middleware.hosted_workspace import HostedWorkspaceBoundary
    from api.routers.demo_routing import router
    monkeypatch.setenv('APP_ENV', 'production')
    monkeypatch.setenv('WORKSPACE_HOSTED_UI_ENABLED', 'true')
    monkeypatch.setenv('WORKSPACE_ENABLED', 'true')
    monkeypatch.setenv('PUBLIC_DEMO', 'false')
    isolated = FastAPI()
    isolated.add_middleware(HostedWorkspaceBoundary)
    isolated.include_router(router)
    assert TestClient(isolated).get('/demo/crm-review').status_code == 404
