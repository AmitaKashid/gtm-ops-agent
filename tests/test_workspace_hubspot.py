from uuid import uuid4
from fastapi import FastAPI
from fastapi.testclient import TestClient
from api.routers import workspace
from integrations.hubspot.client import DealBatch, HubSpotError


class Transaction:
    async def __aenter__(self): return self
    async def __aexit__(self, *args): pass


class Connection:
    def transaction(self): return Transaction()


def make_app():
    app = FastAPI()
    app.include_router(workspace.router)
    app.dependency_overrides[workspace.workspace_identity] = lambda: object()
    app.dependency_overrides[workspace.workspace_connection] = lambda: Connection()
    return app


def test_feature_is_opt_in_and_bound_to_one_organization(monkeypatch):
    org, other = uuid4(), uuid4()
    monkeypatch.delenv('WORKSPACE_HUBSPOT_ENABLED', raising=False)
    with TestClient(make_app()) as client:
        assert client.post(f'/workspace/organizations/{org}/hubspot/review').status_code == 404
        monkeypatch.setenv('WORKSPACE_HUBSPOT_ENABLED','true')
        monkeypatch.setenv('WORKSPACE_HUBSPOT_ORGANIZATION_ID',str(org))
        monkeypatch.setenv('WORKSPACE_HUBSPOT_ACCESS_TOKEN','testtoken')
        assert client.post(f'/workspace/organizations/{other}/hubspot/review').status_code == 404


def test_only_authorized_admin_can_fetch_and_response_is_bounded(monkeypatch):
    org=uuid4(); calls=[]
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ENABLED','true')
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ORGANIZATION_ID',str(org))
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ACCESS_TOKEN','private-test-token')
    async def membership(conn, identity, organization_id, permission):
        assert organization_id == org and permission == workspace.Permission.MANAGE_MEMBERS
    async def fetch(token, limit):
        calls.append(limit)
        return DealBatch(records=[{'hubspot_owner_id':'A','amount':None,'dealstage':'B'}],pages=1,truncated=False)
    monkeypatch.setattr(workspace,'require_membership',membership)
    monkeypatch.setattr(workspace,'fetch_deals',fetch)
    with TestClient(make_app()) as client:
        response=client.post(f'/workspace/organizations/{org}/hubspot/review')
    assert response.status_code==200 and response.headers['cache-control']=='no-store'
    assert response.json()['result']['candidates']==1 and calls==[100]
    assert 'private-test-token' not in response.text


def test_denied_membership_never_calls_hubspot(monkeypatch):
    org=uuid4()
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ENABLED','true')
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ORGANIZATION_ID',str(org))
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ACCESS_TOKEN','private-test-token')
    async def denied(*args): raise workspace.AccessDenied()
    async def should_not_fetch(*args): raise AssertionError('unauthorized provider call')
    monkeypatch.setattr(workspace,'require_membership',denied)
    monkeypatch.setattr(workspace,'fetch_deals',should_not_fetch)
    with TestClient(make_app()) as client:
        assert client.post(f'/workspace/organizations/{org}/hubspot/review').status_code==403


def test_workspace_review_requires_authentication(monkeypatch):
    org = uuid4()
    monkeypatch.setenv('WORKSPACE_ENABLED','true')
    monkeypatch.delenv('PUBLIC_DEMO', raising=False)
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ENABLED','true')
    monkeypatch.setenv('WORKSPACE_HUBSPOT_ORGANIZATION_ID',str(org))
    app = FastAPI()
    app.include_router(workspace.router)
    with TestClient(app) as client:
        response = client.post(f'/workspace/organizations/{org}/hubspot/review')
    assert response.status_code == 401
