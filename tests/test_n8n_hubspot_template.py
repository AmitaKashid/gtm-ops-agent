import json
from pathlib import Path
from urllib.parse import urlparse


def test_read_only_template_uses_bearer_credential_and_bounded_endpoint():
    p = Path(__file__).resolve().parents[1] / 'n8n/workflows/hubspot_readonly_inventory.json'
    flow = json.loads(p.read_text(encoding='utf-8'))
    assert flow['active'] is False
    assert flow['settings']['timezone'] == 'Europe/Berlin'
    nodes = {n['name']:n for n in flow['nodes']}
    assert {'Manual test','Daily schedule','Read test deals','Summarize field coverage'} == set(nodes)
    request = nodes['Read test deals']['parameters']
    assert request['method'] == 'GET'
    assert request['authentication'] == 'genericCredentialType'
    assert request['genericAuthType'] == 'httpBearerAuth'
    url=urlparse(request['url'])
    assert url.scheme == 'https' and url.netloc == 'api.hubapi.com'
    assert url.path == '/crm/objects/2026-09/0-3' and 'limit=100' in url.query
    assert 'credentials' not in nodes['Read test deals']
    assert 'Authorization' not in json.dumps(flow)
    assert 'truncated' in nodes['Summarize field coverage']['parameters']['jsCode']
