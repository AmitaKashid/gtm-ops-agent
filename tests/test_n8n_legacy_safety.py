"""Offline checks on inactive exports; does not prove a running integration."""
import json
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1] / 'n8n/workflows'


@pytest.mark.parametrize('name', ['lead_intelligence.json', 'email_triage.json'])
def test_legacy_notifications_require_success_and_stay_inactive(name):
    flow = json.loads((ROOT / name).read_text(encoding='utf-8'))
    assert flow['active'] is False
    node = next(n for n in flow['nodes'] if n['name'] == 'If')
    conditions = node['parameters']['conditions']
    assert conditions['combinator'] == 'and'
    assert any(c['leftValue'] == '={{ $json.completed }}' and c['operator']['operation'] == 'true' for c in conditions['conditions'])


@pytest.mark.parametrize('name', ['lead_intelligence.json', 'email_triage.json', 'meeting_intelligence.json'])
def test_webhook_fields_are_mapped_as_an_object_not_interpolated_json(name):
    flow = json.loads((ROOT / name).read_text(encoding='utf-8'))
    request = next(n for n in flow['nodes'] if n['name'] == 'HTTP Request')
    body = request['parameters']['jsonBody']
    assert body.startswith('={{ { ') and '$json.body.' in body
    assert '"{{' not in body and "$('Webhook')" not in body
    assert flow['active'] is False
