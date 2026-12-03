"""Read-only fictional examples for the public portfolio demo."""
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from gtm_engine.routing import PreviewRequest, preview

router = APIRouter(prefix='/demo', tags=['Public demo'])

# Fixed examples prevent visitor-supplied data from being processed or stored.
SCENARIOS = {
    'qualified': {'title': 'New demo request', 'event_type': 'demo_request', 'country': 'DE', 'company_domain': 'example.com', 'employee_count': 75, 'known_customer': False, 'open_opportunity': False},
    'existing': {'title': 'Existing opportunity', 'event_type': 'demo_request', 'country': 'DE', 'company_domain': 'example.com', 'employee_count': 75, 'known_customer': False, 'open_opportunity': True, 'existing_owner': 'Example owner'},
    'unknown': {'title': 'Unknown customer status', 'event_type': 'demo_request', 'country': 'DE', 'company_domain': 'example.com', 'employee_count': 75, 'known_customer': None, 'open_opportunity': False},
}


@router.get('/routing/{scenario}')
async def demo_routing(scenario: str):
    example = SCENARIOS.get(scenario)
    if example is None:
        raise HTTPException(status_code=404, detail='Example not found')
    now = datetime.now(timezone.utc)
    event = {'event_id': scenario, 'occurred_at': now, **{k: v for k, v in example.items() if k != 'title'}}
    result = preview(PreviewRequest(as_of=now, events=[event]))
    return JSONResponse({'title': example['title'], 'facts': {k: v for k, v in event.items() if k not in {'event_id', 'occurred_at'}}, 'result': result['results'][0], 'policy_version': result['policy_version'], 'note': 'Fictional example. No action was taken.'}, headers={'Cache-Control': 'no-store'})


@router.get('/crm-review')
async def demo_crm_review():
    """Run the real review rule on a fixed fictional connector-shaped batch."""
    from integrations.hubspot.client import DealBatch
    from integrations.hubspot.crm_review import summarize_review

    example = DealBatch(records=[
        {'hubspot_owner_id': 'example-owner-a', 'amount': '5000'},
        {'hubspot_owner_id': 'example-owner-b', 'amount': '12000'},
        {'hubspot_owner_id': 'example-owner-c', 'amount': None},
    ], pages=1, truncated=False)
    return JSONResponse({
        'mode': 'fictional_example',
        'result': summarize_review(example),
        'note': ('Fictional records; no HubSpot account was accessed and no CRM '
                 'change or notification was made.'),
    }, headers={'Cache-Control': 'no-store'})
