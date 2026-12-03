from fastapi.testclient import TestClient
from api.main import app


def test_fictional_examples_use_shared_routing_policy():
    client = TestClient(app)
    for scenario, decision, reason in [('qualified', 'sales', 'qualified_demo_request'), ('existing', 'existing_owner', 'open_opportunity'), ('unknown', 'review', 'customer_status_unknown')]:
        response = client.get('/demo/routing/' + scenario)
        assert response.status_code == 200
        assert response.headers['cache-control'] == 'no-store'
        assert response.json()['result']['decision'] == decision
        assert response.json()['result']['reason'] == reason
        assert response.json()['note'] == 'Fictional example. No action was taken.'
    assert client.get('/demo/routing/not-an-example').status_code == 404


def test_hosted_workspace_keeps_public_demo_route_out(monkeypatch):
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
    assert TestClient(isolated).get('/demo/routing/qualified').status_code == 404
