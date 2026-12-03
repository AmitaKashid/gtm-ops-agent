"""Explainable inbound routing preview. Supplied facts are not verified."""
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator


class LeadEvent(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    event_id: str = Field(min_length=1, max_length=64, pattern=r'^[A-Za-z0-9_-]+$')
    event_type: Literal['demo_request', 'pricing_view', 'content_download']
    occurred_at: datetime
    country: Literal['DE', 'AT', 'CH', 'OTHER'] | None = None
    company_domain: str | None = Field(default=None, max_length=253)
    employee_count: Annotated[int, Field(strict=True, ge=1, le=1_000_000)] | None = None
    known_customer: StrictBool | None = None
    open_opportunity: StrictBool | None = None
    existing_owner: str | None = Field(default=None, max_length=100)

    @field_validator('occurred_at')
    @classmethod
    def timestamp_has_timezone(cls, value):
        if value.utcoffset() is None:
            raise ValueError('Timestamp must include a timezone')
        return value

    @field_validator('company_domain', 'existing_owner')
    @classmethod
    def empty_is_unknown(cls, value):
        return value or None


class PreviewRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    as_of: datetime
    events: list[LeadEvent] = Field(min_length=1, max_length=100)

    @field_validator('as_of')
    @classmethod
    def timestamp_has_timezone(cls, value):
        if value.utcoffset() is None:
            raise ValueError('Timestamp must include a timezone')
        return value


def route(event: LeadEvent, as_of: datetime) -> tuple[str, str, str | None]:
    """Apply illustrative policy; route labels are proposals, not actions."""
    if event.occurred_at > as_of + timedelta(minutes=5):
        return 'review', 'event_in_future', None
    if event.occurred_at < as_of - timedelta(days=7):
        return 'review', 'event_stale', None
    if event.known_customer is None:
        return 'review', 'customer_status_unknown', None
    if event.known_customer:
        return 'customer_success', 'existing_customer', None
    if event.open_opportunity is None:
        return 'review', 'opportunity_status_unknown', None
    if event.open_opportunity:
        if not event.existing_owner:
            return 'review', 'opportunity_owner_unknown', None
        return 'existing_owner', 'open_opportunity', event.existing_owner
    if event.country not in {'DE', 'AT', 'CH'}:
        return 'review', 'territory_unknown_or_unsupported', None
    if not event.company_domain:
        return 'review', 'company_domain_unknown', None
    if event.employee_count is None:
        return 'review', 'company_size_unknown', None
    if event.event_type == 'demo_request' and event.employee_count >= 50:
        return 'sales', 'qualified_demo_request', None
    return 'nurture', 'fit_or_intent_below_threshold', None


def preview(request: PreviewRequest) -> dict:
    # Detect conflicts across the whole batch before proposing *any* route.
    # Identifiers have no persistence: repeated requests are independent.
    variants = defaultdict(set)
    for event in request.events:
        variants[event.event_id].add(event.model_dump_json())
    seen = set()
    results = []
    for event in request.events:
        if len(variants[event.event_id]) > 1:
            decision, reason, owner = 'conflict', 'event_id_payload_conflict', None
        elif event.event_id in seen:
            decision, reason, owner = 'duplicate', 'duplicate_within_batch', None
        else:
            decision, reason, owner = route(event, request.as_of)
            seen.add(event.event_id)
        results.append({'event_id': event.event_id, 'decision': decision, 'reason': reason, 'owner': owner})
    return {'policy_version': 'preview-v1', 'scope': 'single_batch_only', 'results': results}
