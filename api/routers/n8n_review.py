"""Opt-in local-only bridge for a read-only n8n CRM review."""
import hmac
import os

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from integrations.hubspot.client import DealBatch
from integrations.hubspot.crm_review import summarize_review

router = APIRouter(prefix='/integrations/n8n', tags=['Local automation'])


def authorize(authorization: str | None = Header(default=None)) -> None:
    # Fail closed unless explicitly enabled in development. Never expose this
    # bridge on a hosted or public demo just because a token was configured.
    enabled = (os.getenv('APP_ENV', '').lower() == 'development'
               and os.getenv('PUBLIC_DEMO', '').lower() != 'true'
               and os.getenv('N8N_CRM_REVIEW_ENABLED', '').lower() == 'true')
    token = os.getenv('N8N_CRM_REVIEW_TOKEN', '')
    if not enabled or len(token) < 32 or len(token) > 256 or any(c.isspace() for c in token):
        raise HTTPException(status_code=404, detail='Not found')
    prefix = 'Bearer '
    supplied = authorization[len(prefix):] if authorization and authorization.startswith(prefix) else ''
    if len(supplied) > 256 or not hmac.compare_digest(supplied.encode('utf-8'), token.encode('utf-8')):
        raise HTTPException(status_code=401, detail='Unauthorized')


class FieldPresence(BaseModel):
    model_config = ConfigDict(extra='forbid')
    owner_returned: StrictBool
    amount_returned: StrictBool


class ReviewPayload(BaseModel):
    model_config = ConfigDict(extra='forbid')
    records: list[FieldPresence] = Field(max_length=100)
    truncated: StrictBool


@router.post('/crm-review', dependencies=[Depends(authorize)])
async def review_presence(payload: ReviewPayload):
    # The bridge receives only booleans. Placeholders ensure the exact same
    # presence rule is applied without sending owner IDs or amounts to the API.
    records = [{'hubspot_owner_id': 'present' if x.owner_returned else None,
                'amount': 'present' if x.amount_returned else None}
               for x in payload.records]
    result = summarize_review(DealBatch(records=records, pages=1, truncated=payload.truncated))
    return JSONResponse({'result': result, 'mode': 'local_read_only_presence_review'},
                        headers={'Cache-Control': 'no-store'})
