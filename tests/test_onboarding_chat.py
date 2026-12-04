import json
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda
from api.main import app
from agents.onboarding_conversation import planner


def fake(data):
    return RunnableLambda(lambda _: AIMessage(content=json.dumps(data)))


def test_conversation_needs_missing_information(monkeypatch):
    monkeypatch.setattr(planner, 'get_model', lambda: fake({'role':'design','role_quote':'designer','systems':[]}))
    with TestClient(app) as c:
        data = c.post('/demo/onboarding-chat', json={'messages':['Onboard a designer.']}).json()
    assert data['status'] == 'needs_information' and data['actions'] == []
    assert 'Which systems' in data['questions'][0]


def test_conversation_uses_multiple_turns_and_requests_review(monkeypatch):
    monkeypatch.setattr(planner, 'get_model', lambda: fake({'role':'sales','role_quote':'sales','employee_name':'Alex Example','start_date':'Monday','systems':[{'system':'crm','quote':'HubSpot'},{'system':'email','quote':'email'}]}))
    with TestClient(app) as c:
        data = c.post('/demo/onboarding-chat', json={'messages':['Onboard a sales person named Alex Example starting Monday.','They need HubSpot and email.']}).json()
    assert data['status'] == 'ready_for_review'
    assert data['systems'] == ['crm','email']
    assert data['employee_name'] == 'Alex Example' and data['start_date'] == 'Monday'
    assert all(a['status'] == 'review_required' for a in data['actions'])
    assert data['actions'][0]['approver'] == 'CRM owner'


def test_hallucinated_evidence_is_ignored(monkeypatch):
    monkeypatch.setattr(planner, 'get_model', lambda: fake({'role':'sales','role_quote':'sales','systems':[{'system':'crm','quote':'HubSpot'}]}))
    with TestClient(app) as c:
        data = c.post('/demo/onboarding-chat', json={'messages':['Onboard a designer.']}).json()
    assert data['status'] == 'needs_information' and data['role'] is None and data['systems'] == []


def test_simulation_never_executes_provisioning():
    with TestClient(app) as c:
        data = c.post('/demo/onboarding-simulate', json={'role':'sales','systems':['email','crm'],'confirmation':'simulate'}).json()
    assert data['mode'] == 'simulation'
    assert data['events'][-1]['status'] == 'not_executed'
    assert any(e['step']=='google_workspace_account' for e in data['events'])
    assert 'No account' in data['note']


def test_provider_error_is_not_exposed(monkeypatch):
    def fail(_): raise RuntimeError('private token detail')
    monkeypatch.setattr(planner, 'get_model', lambda: RunnableLambda(fail))
    with TestClient(app) as c:
        response = c.post('/demo/onboarding-chat', json={'messages':['A designer needs email.']})
    assert response.status_code == 503 and 'private' not in response.text


def test_slack_request_is_a_fictional_review_not_an_invitation(monkeypatch):
    monkeypatch.setattr(planner, 'get_model', lambda: fake({'role':'sales','role_quote':'sales','employee_name':'Alex','start_date':'Monday','systems':[{'system':'slack','quote':'Slack'}]}))
    with TestClient(app) as c:
        data = c.post('/demo/onboarding-chat', json={'messages':['Onboard Alex in sales on Monday and provide Slack.']}).json()
        assert data['status'] == 'ready_for_review' and data['actions'][0]['approver'] == 'Slack workspace admin'
        simulation = c.post('/demo/onboarding-simulate', json={'role':'sales','systems':['slack'],'confirmation':'simulate'}).json()
    assert any(e['step']=='slack_invitation' and e['status']=='simulated_review_required' for e in simulation['events'])
    assert simulation['events'][-1]['status'] == 'not_executed'
