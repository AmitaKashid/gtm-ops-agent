"""Synthetic regression cases: these are not measurements of live-model accuracy."""
import importlib

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from api.main import app


def model(text):
    return RunnableLambda(lambda _: AIMessage(content=text))


def broken_model():
    def fail(_):
        raise RuntimeError('private provider details')
    return RunnableLambda(fail)


@pytest.mark.parametrize('bad', [
    'ACTION_ITEMS: [broken json]',
    'DECISIONS_MADE: none',
    'ACTION_ITEMS: [{"task": ""}]',
    'ACTION_ITEMS: [{"task": "Do it", "owner": ["not a name"]}]',
])
def test_invalid_action_list_is_not_reported_as_empty(bad):
    module = importlib.import_module('agents.meeting_intelligence.nodes.extract_action_items')
    with pytest.raises(ValueError):
        module.parse_action_items_response(bad)


def test_fenced_actions_and_multiline_decisions_are_preserved():
    module = importlib.import_module('agents.meeting_intelligence.nodes.extract_action_items')
    result = module.parse_action_items_response(''' ACTION_ITEMS: ```json
[{"task":"Share draft", "owner":"Sam", "deadline":null}]
```
DECISIONS_MADE: Launch a pilot
- Review the draft
BLOCKERS_IDENTIFIED: Waiting for data''')
    assert result['action_items'][0]['task'] == 'Share draft'
    assert result['action_items'][0]['deadline'] is None
    assert 'Review the draft' in result['decisions_made']
    assert result['blockers_identified'] == 'Waiting for data'


def test_empty_action_list_is_a_valid_result():
    module = importlib.import_module('agents.meeting_intelligence.nodes.extract_action_items')
    assert module.parse_action_items_response('ACTION_ITEMS: []')['action_items'] == []


@pytest.mark.parametrize('failing', ['transcript', 'actions', 'summary'])
def test_meeting_provider_failure_stops_workflow(monkeypatch, failing):
    transcript = importlib.import_module('agents.meeting_intelligence.nodes.extract_transcript')
    actions = importlib.import_module('agents.meeting_intelligence.nodes.extract_action_items')
    summary = importlib.import_module('agents.meeting_intelligence.nodes.generate_summary')
    monkeypatch.setattr(transcript, 'get_llm', lambda: broken_model() if failing == 'transcript' else model('MEETING_TYPE: planning\nCLEANED_CONTENT: Notes'))
    monkeypatch.setattr(actions, 'get_llm', lambda: broken_model() if failing == 'actions' else model('ACTION_ITEMS: []'))
    monkeypatch.setattr(summary, 'get_llm', lambda: broken_model() if failing == 'summary' else model('SUMMARY: Notes'))
    with TestClient(app) as client:
        data = client.post('/meetings/analyze', json={'transcript': 'Sam will draft a plan.'}).json()
    assert data['completed'] is False
    assert data['error'] and 'private provider details' not in data['error']
    assert not data['notifications_ready']
    if failing == 'actions':
        assert data['action_items_count'] is None


@pytest.mark.parametrize('failing', ['classify', 'context', 'draft'])
def test_email_provider_failure_does_not_invent_response(monkeypatch, failing):
    classification = importlib.import_module('agents.email_triage.nodes.classify_email')
    context = importlib.import_module('agents.email_triage.nodes.extract_context')
    draft = importlib.import_module('agents.email_triage.nodes.draft_reply')
    monkeypatch.setattr(classification, 'get_llm', lambda: broken_model() if failing == 'classify' else model('CLASSIFICATION: SALES\nPRIORITY: MEDIUM\nSENTIMENT: NEUTRAL'))
    monkeypatch.setattr(context, 'get_llm', lambda: broken_model() if failing == 'context' else model('CORE_REQUEST: Product demo'))
    monkeypatch.setattr(draft, 'get_llm', lambda: broken_model() if failing == 'draft' else model('SUBJECT: Demo\nBODY: Hello'))
    with TestClient(app) as client:
        data = client.post('/emails/triage', json={'sender_email': 'alex@example.com', 'body': 'Could we arrange a demo?'}).json()
    assert data['completed'] is False
    assert data['error'] and 'private provider details' not in data['error']
    assert data['draft_reply_body'] is None


@pytest.mark.parametrize('bad', ['nothing useful', 'SCORE: MAYBE\nIS_QUALIFIED: true', 'SCORE: HIGH\nIS_QUALIFIED: perhaps'])
def test_invalid_lead_score_is_not_silently_guessed(bad):
    score = importlib.import_module('agents.lead_intelligence.nodes.score_lead')
    with pytest.raises(ValueError):
        score.parse_score_response(bad)


def test_missing_email_classification_is_not_silently_guessed():
    module = importlib.import_module('agents.email_triage.nodes.classify_email')
    with pytest.raises(ValueError):
        module.parse_classification_response('I cannot tell')


def test_action_parser_accepts_json_object_and_fences():
    actions = importlib.import_module('agents.meeting_intelligence.nodes.extract_action_items')
    parsed = actions.parse_action_items_response('```json\n{"action_items": [{"task": "Draft plan", "owner": "Sam", "deadline": null}], "decisions_made": "Pilot", "blockers_identified": "None"}\n```')
    assert parsed['action_items'][0]['owner'] == 'Sam'
    assert parsed['decisions_made'] == 'Pilot'


def test_meeting_retries_invalid_json_once(monkeypatch):
    actions = importlib.import_module('agents.meeting_intelligence.nodes.extract_action_items')
    transcript = importlib.import_module('agents.meeting_intelligence.nodes.extract_transcript')
    summary = importlib.import_module('agents.meeting_intelligence.nodes.generate_summary')
    calls = []
    def respond(_):
        calls.append(1)
        return AIMessage(content='malformed' if len(calls) == 1 else '{"action_items": [{"task":"Draft plan", "owner":"Sam", "deadline":null}]}')
    monkeypatch.setattr(transcript, 'get_llm', lambda: model('MEETING_TYPE: planning\nCLEANED_CONTENT: Notes'))
    monkeypatch.setattr(actions, 'get_llm', lambda: RunnableLambda(respond))
    monkeypatch.setattr(summary, 'get_llm', lambda: model('SUMMARY: Plan'))
    with TestClient(app) as client:
        data = client.post('/meetings/analyze', json={'transcript':'Sam will draft a plan.'}).json()
    assert data['completed'] is True and data['action_items'][0]['owner'] == 'Sam'
    assert len(calls) == 2
