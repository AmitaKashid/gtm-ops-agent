"""Bounded fictional GTM experiment, with no external service calls."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict
from gtm_engine.routing import PreviewRequest, preview
from integrations.hubspot.client import DealBatch
from integrations.hubspot.crm_review import summarize_review


class SandboxChoices(BaseModel):
    model_config = ConfigDict(extra='forbid')
    customer: Literal['new', 'existing', 'unknown'] = 'new'
    opportunity: Literal['none', 'open', 'unknown'] = 'none'
    territory: Literal['dach', 'other', 'unknown'] = 'dach'
    size: Literal['small', 'large', 'unknown'] = 'large'
    intent: Literal['demo_request', 'content_download'] = 'demo_request'
    owner: Literal['present', 'unavailable'] = 'present'
    amount: Literal['present', 'unavailable'] = 'unavailable'


def run_sandbox(choices: SandboxChoices, as_of: datetime) -> dict:
    """Use the routing and review code paths on fictional values in memory."""
    customer = {'new': False, 'existing': True, 'unknown': None}[choices.customer]
    opportunity = {'none': False, 'open': True, 'unknown': None}[choices.opportunity]
    event = {'event_id': 'example-event', 'event_type': choices.intent, 'occurred_at': as_of,
             'country': {'dach': 'DE', 'other': 'OTHER', 'unknown': None}[choices.territory],
             'company_domain': 'example.com',
             'employee_count': {'small': 25, 'large': 75, 'unknown': None}[choices.size],
             'known_customer': customer, 'open_opportunity': opportunity,
             'existing_owner': 'Example owner' if choices.owner == 'present' else None}
    routing = preview(PreviewRequest(as_of=as_of, events=[event, event]))
    records = [{'hubspot_owner_id': 'example-owner' if choices.owner == 'present' else None,
                'amount': '1000' if choices.amount == 'present' else None}]
    review = summarize_review(DealBatch(records=records, pages=1, truncated=False))
    return {
        'mode': 'fictional_in_memory',
        'choices': choices.model_dump(),
        'route': routing['results'][0],
        'replay': {'decision': routing['results'][1]['decision'],
                   'scope': routing['scope']},
        'crm_review': {'review_candidates': review['review_candidates'],
                       'owner_unreturned_or_empty': review['owner_unreturned_or_empty'],
                       'amount_unreturned_or_empty': review['amount_unreturned_or_empty'],
                       'checks_not_evaluated': review['checks_not_evaluated']},
        'policy_version': routing['policy_version'],
        'note': ('Fictional values only. No HubSpot access, persistence, messages, '
                 'or CRM changes. Duplicate handling is limited to this request.'),
    }
