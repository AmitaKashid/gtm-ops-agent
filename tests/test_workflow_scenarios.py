import json
from pathlib import Path
import subprocess

from bs4 import BeautifulSoup
from fastapi.testclient import TestClient
from api.main import app

ROOT = Path(__file__).resolve().parents[1]


def test_workflow_forms_have_editable_fictional_examples_and_labeled_previews():
    page = BeautifulSoup((ROOT / 'docs/index.html').read_text(encoding='utf-8'), 'html.parser')
    for key in ('leads', 'emails', 'meetings', 'crm', 'competitors', 'hr'):
        workflow = page.select_one('#page-' + key)
        details = workflow.select_one('details.example-result')
        assert details and 'prewritten illustration' in details.get_text(' ', strip=True)
        assert 'No AI, CRM connection, or external action' in details.get_text(' ', strip=True)
        assert workflow.select_one('button[onclick="resetWorkflowExample(\'%s\')"]' % key)
    assert page.select_one('#lead-company')['value'] == 'Example Analytics'
    assert page.select_one('#email-sender')['value'] == 'alex@example.com'
    assert 'dashboard' in page.select_one('#meeting-transcript').text.lower()
    for field in ('lead-company', 'email-sender', 'meeting-transcript', 'crm-date', 'hr-chat-input'):
        assert page.select_one('label[for="%s"]' % field)


def test_default_crm_scenario_runs_the_real_workflow():
    script = r"""
const fs = require('fs'), vm = require('vm');
const html = fs.readFileSync('docs/index.html', 'utf8');
const code = html.split('<script>').at(-1).split('</script>')[0];
const context = vm.createContext({window:{},location:{hostname:'localhost'},document:{addEventListener(){}},Date});
vm.runInContext(code,context);
process.stdout.write(JSON.stringify(context.sampleDealsForDate('2026-01-10')));
"""
    completed = subprocess.run(['node', '-e', script], cwd=ROOT, text=True, capture_output=True, check=True)
    deals = json.loads(completed.stdout)
    response = TestClient(app).post('/crm/analyze', json={'deals': deals, 'scan_date':'2026-01-10'})
    assert response.status_code == 200
    result = response.json()
    assert result['completed'] is True and result['error'] is None
    assert (result['total_deals_count'],result['problematic_deals_count'],result['healthy_deals_count'],result['total_alerts_count']) == (3,2,1,3)
