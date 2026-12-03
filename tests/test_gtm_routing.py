from datetime import datetime, timezone

import pytest
from pydantic import ValidationError
from gtm_engine.routing import PreviewRequest, preview

NOW = datetime(2026, 12, 3, 12, tzinfo=timezone.utc)
BASE = {'event_id': 'evt-1', 'event_type': 'demo_request', 'occurred_at': NOW,
        'country': 'DE', 'company_domain': 'example.com', 'employee_count': 50,
        'known_customer': False, 'open_opportunity': False}


def run(*events):
    return preview(PreviewRequest(as_of=NOW, events=list(events)))['results']


@pytest.mark.parametrize(('change', 'decision', 'reason'), [
    ({}, 'sales', 'qualified_demo_request'),
    ({'country': 'AT'}, 'sales', 'qualified_demo_request'),
    ({'country': 'CH'}, 'sales', 'qualified_demo_request'),
    ({'employee_count': 49}, 'nurture', 'fit_or_intent_below_threshold'),
    ({'event_type': 'pricing_view'}, 'nurture', 'fit_or_intent_below_threshold'),
    ({'known_customer': True}, 'customer_success', 'existing_customer'),
    ({'known_customer': None}, 'review', 'customer_status_unknown'),
    ({'open_opportunity': None}, 'review', 'opportunity_status_unknown'),
    ({'open_opportunity': True}, 'review', 'opportunity_owner_unknown'),
    ({'open_opportunity': True, 'existing_owner': 'Owner'}, 'existing_owner', 'open_opportunity'),
    ({'country': 'OTHER'}, 'review', 'territory_unknown_or_unsupported'),
    ({'company_domain': ''}, 'review', 'company_domain_unknown'),
    ({'employee_count': None}, 'review', 'company_size_unknown'),
    ({'occurred_at': '2026-11-25T12:00:00Z'}, 'review', 'event_stale'),
    ({'occurred_at': '2026-12-03T12:06:00Z'}, 'review', 'event_in_future'),
])
def test_routing_rules(change, decision, reason):
    result = run(BASE | change)[0]
    assert (result['decision'], result['reason']) == (decision, reason)


def test_duplicates_are_only_detected_inside_a_batch():
    assert [r['decision'] for r in run(BASE, BASE, BASE)] == ['sales', 'duplicate', 'duplicate']
    assert run(BASE)[0]['decision'] == 'sales'


def test_conflicting_ids_hold_all_variants():
    result = run(BASE, BASE | {'employee_count': 49}, BASE)
    assert [r['decision'] for r in result] == ['conflict'] * 3


def test_rejects_bad_inputs():
    for bad in [BASE | {'known_customer': 'false'}, BASE | {'employee_count': True}, BASE | {'unknown': 1}, BASE | {'occurred_at': '2026-12-03T12:00:00'}]:
        with pytest.raises(ValidationError):
            PreviewRequest(as_of=NOW, events=[bad])
    with pytest.raises(ValidationError):
        PreviewRequest(as_of=NOW, events=[BASE] * 101)
