import pytest
from fastapi.testclient import TestClient
from api.main import app

TOKEN = 'test-' + 'x' * 40
URL = '/integrations/n8n/crm-review'
PAYLOAD = {'records': [
    {'owner_returned': True, 'amount_returned': True},
    {'owner_returned': False, 'amount_returned': False},
    {'owner_returned': True, 'amount_returned': False},
], 'truncated': False}

@pytest.fixture
def enabled(monkeypatch):
    monkeypatch.setenv('APP_ENV', 'development')
    monkeypatch.setenv('PUBLIC_DEMO', 'false')
    monkeypatch.setenv('N8N_CRM_REVIEW_ENABLED', 'true')
    monkeypatch.setenv('N8N_CRM_REVIEW_TOKEN', TOKEN)
    return TestClient(app)


def test_bridge_applies_real_review_rule_to_flags_without_exposing_secret(enabled):
    response = enabled.post(URL, json=PAYLOAD, headers={'Authorization': 'Bearer ' + TOKEN})
    assert response.status_code == 200 and response.headers['cache-control'] == 'no-store'
    result = response.json()['result']
    assert (result['deals_read'], result['review_candidates']) == (3, 2)
    assert (result['owner_unreturned_or_empty'], result['amount_unreturned_or_empty']) == (1, 2)
    assert 'last_customer_contact' in result['checks_not_evaluated']
    assert TOKEN not in response.text


def test_missing_or_wrong_secret_is_rejected(enabled):
    assert enabled.post(URL, json=PAYLOAD).status_code == 401
    assert enabled.post(URL, json=PAYLOAD, headers={'Authorization': 'Bearer wrong'}).status_code == 401


@pytest.mark.parametrize('name,value', [('APP_ENV','production'), ('PUBLIC_DEMO','true'), ('N8N_CRM_REVIEW_ENABLED','false'), ('N8N_CRM_REVIEW_TOKEN','short')])
def test_bridge_is_disabled_without_local_opt_in(enabled, monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    assert enabled.post(URL, json=PAYLOAD, headers={'Authorization': 'Bearer ' + TOKEN}).status_code == 404


def test_bridge_rejects_raw_data_and_oversized_input(enabled):
    headers = {'Authorization': 'Bearer ' + TOKEN}
    assert enabled.post(URL, headers=headers, json={'records': [{'owner_returned': True, 'amount_returned': True, 'dealname': 'private'}], 'truncated': False}).status_code == 422
    assert enabled.post(URL, headers=headers, json={'records': [{'owner_returned': 'yes', 'amount_returned': True}], 'truncated': False}).status_code == 422
    assert enabled.post(URL, headers=headers, json={'records': [PAYLOAD['records'][0]] * 101, 'truncated': False}).status_code == 422


def test_empty_and_truncated_batches_are_preserved(enabled):
    response = enabled.post(URL, headers={'Authorization': 'Bearer ' + TOKEN}, json={'records': [], 'truncated': True})
    assert response.status_code == 200
    assert response.json()['result']['truncated'] is True
    assert response.json()['result']['review_candidates'] == 0


def test_bridge_does_not_read_external_services(enabled, monkeypatch):
    import httpx
    def forbidden(*args, **kwargs):
        raise AssertionError('The bridge must not call an external service')
    monkeypatch.setattr(httpx.AsyncClient, 'request', forbidden)
    response = enabled.post(URL, json=PAYLOAD, headers={'Authorization': 'Bearer ' + TOKEN})
    assert response.status_code == 200


def test_bridge_rejects_top_level_extra_data(enabled):
    response = enabled.post(URL, headers={'Authorization': 'Bearer ' + TOKEN}, json={**PAYLOAD, 'token': 'not permitted'})
    assert response.status_code == 422


def test_fictional_hubspot_response_flows_through_n8n_transform_and_api(enabled):
    """Exercise the two halves together without a real n8n or HubSpot server."""
    import json
    import subprocess
    from pathlib import Path
    workflow_path = Path(__file__).resolve().parents[1] / 'n8n/workflows/hubspot_gtm_local_review.json'
    script = r"""
const fs = require('fs');
const workflow = JSON.parse(fs.readFileSync(process.argv[1], 'utf8'));
const transform = workflow.nodes.find(n => n.name === 'Minimize to field presence');
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const output = new Function('$input', transform.parameters.jsCode)({first: () => ({json: input})});
process.stdout.write(JSON.stringify(output[0].json));
"""
    source = {'results': [
        {'id': 'private-id', 'properties': {'hubspot_owner_id': 'private-owner', 'amount': '0'}},
        {'id': 'other-id', 'properties': {'hubspot_owner_id': None, 'amount': None}},
    ]}
    completed = subprocess.run(['node', '-e', script, str(workflow_path)], input=json.dumps(source),
                               capture_output=True, text=True, check=True)
    payload = json.loads(completed.stdout)
    assert 'private' not in completed.stdout
    response = enabled.post(URL, json=payload, headers={'Authorization': 'Bearer ' + TOKEN})
    assert response.status_code == 200
    assert (response.json()['result']['deals_read'], response.json()['result']['review_candidates']) == (2, 1)
    assert 'private' not in response.text and TOKEN not in response.text
