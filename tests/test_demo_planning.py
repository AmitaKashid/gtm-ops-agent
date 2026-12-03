from fastapi.testclient import TestClient
from api.main import app


def test_competitor_snapshot_comparison_has_auditable_changes():
    with TestClient(app) as client:
        result = client.post('/demo/competitor-compare', json={
            'before': {'features':['Analytics','Exports'], 'monthly_price_eur':100},
            'after': {'features':['analytics','Alerts'], 'monthly_price_eur':120}}).json()
    assert result['added_features'] == ['Alerts'] and result['removed_features'] == ['Exports']
    assert result['unchanged_features'] == ['analytics']
    assert result['price_change_eur'] == 20 and result['price_change_percent'] == 20
    assert 'No external website' in result['note']


def test_price_change_cannot_divide_by_zero_and_oversized_features_rejected():
    with TestClient(app) as client:
        data = client.post('/demo/competitor-compare',json={'before':{'monthly_price_eur':0},'after':{'monthly_price_eur':10}}).json()
        assert data['price_change_eur'] == 10 and data['price_change_percent'] is None
        assert client.post('/demo/competitor-compare',json={'before':{'features':['x'*161]},'after':{}}).status_code == 422


def test_onboarding_plan_requires_review_and_explains_exceptions():
    with TestClient(app) as client:
        response = client.post('/demo/onboarding-plan', json={'role':'design','requested_systems':['email','crm','crm']})
    assert response.status_code == 200
    data = response.json()
    assert len(data['recommendations']) == 2
    assert all(item['status'] == 'review_required' for item in data['recommendations'])
    assert 'Outside' in data['recommendations'][1]['reason']
    assert set(data['baseline_not_requested']) == {'calendar','design'}
    assert 'no accounts created' in data['note']


def test_invalid_role_does_not_run_onboarding():
    with TestClient(app) as client:
        assert client.post('/demo/onboarding-plan',json={'role':'admin','requested_systems':['crm']}).status_code == 422


def test_planning_and_comparison_work_when_public_guard_is_enabled(monkeypatch):
    from fastapi import FastAPI
    from api.middleware.public_demo import PublicDemoMiddleware
    from api.routers.demo_planning import router
    monkeypatch.setenv('PUBLIC_DEMO', 'true')
    demo = FastAPI()
    demo.add_middleware(PublicDemoMiddleware)
    demo.include_router(router)
    with TestClient(demo) as client:
        plan = client.post('/demo/onboarding-plan', json={'role':'sales','requested_systems':['crm']})
        compare = client.post('/demo/competitor-compare', json={'before':{'features':[]},'after':{'features':['CSV export']}})
    assert plan.status_code == compare.status_code == 200
    assert plan.json()['recommendations'][0]['approver'] == 'CRM owner'
    assert compare.json()['added_features'] == ['CSV export']
