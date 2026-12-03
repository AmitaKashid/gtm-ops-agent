"""Bounded read-only HubSpot client. Credentials never enter URLs or logs."""
import asyncio
import math
from dataclasses import dataclass

import httpx

# Pin the API release and host; never follow provider-supplied links or redirects.
DEALS_URL = 'https://api.hubapi.com/crm/objects/2026-09/0-3'
PROPERTIES = ('dealstage', 'amount', 'hubspot_owner_id', 'hs_lastmodifieddate')


class HubSpotError(Exception):
    """Sanitized provider error with no response body or credentials."""


@dataclass(frozen=True)
class DealBatch:
    records: list[dict]
    pages: int
    truncated: bool


async def fetch_deals(token: str, max_records: int = 100, *, transport=None, sleep=asyncio.sleep) -> DealBatch:
    if not isinstance(token, str) or not token.strip() or any(c.isspace() for c in token):
        raise HubSpotError('A valid HubSpot access token is required.')
    if not isinstance(max_records, int) or isinstance(max_records, bool) or not 1 <= max_records <= 500:
        raise ValueError('max_records must be between 1 and 500')
    records, seen_ids, seen_cursors = [], set(), set()
    cursor = None
    pages = 0
    max_pages = math.ceil(max_records / 100) + 2
    async with httpx.AsyncClient(transport=transport, timeout=10.0, follow_redirects=False) as client:
        while pages < max_pages:
            params = {'limit': min(100, max_records - len(records)), 'properties': ','.join(PROPERTIES)}
            if cursor is not None:
                params['after'] = cursor
            for attempt in range(3):
                try:
                    response = await client.get(DEALS_URL, params=params, headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})
                except httpx.RequestError:
                    if attempt == 2:
                        raise HubSpotError('HubSpot is unreachable; check connectivity and try again.') from None
                    await sleep(0.25 * (2 ** attempt))
                    continue
                if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                    delay = 0.25 * (2 ** attempt)
                    retry_after = response.headers.get('Retry-After')
                    if retry_after is not None:
                        try: delay = max(delay, float(retry_after))
                        except ValueError: raise HubSpotError('HubSpot requested a retry later.') from None
                        if not math.isfinite(delay) or delay > 5:
                            raise HubSpotError('HubSpot requested a retry later.')
                    await sleep(delay)
                    continue
                break
            if response.status_code in {401, 403}:
                raise HubSpotError('HubSpot denied access; verify the token and deals read scope.')
            if response.status_code == 429:
                raise HubSpotError('HubSpot rate limit reached; try again later.')
            if response.status_code != 200:
                raise HubSpotError('HubSpot request failed; try again later.')
            try:
                data = response.json()
                if not isinstance(data, dict) or not isinstance(data.get('results'), list):
                    raise ValueError()
                items = data['results']
                if len(items) > params['limit']:
                    raise ValueError()
                for item in items:
                    if not isinstance(item, dict) or not isinstance(item.get('id'), str) or not item['id'] or not isinstance(item.get('properties'), dict):
                        raise ValueError()
                    if item['id'] in seen_ids:
                        raise ValueError()
                    seen_ids.add(item['id'])
                    records.append({key: item['properties'].get(key) for key in PROPERTIES})
                paging = data.get('paging') or {}
                if not isinstance(paging, dict): raise ValueError()
                nxt = paging.get('next')
                if nxt is not None and not isinstance(nxt, dict): raise ValueError()
                next_cursor = None if nxt is None else nxt.get('after')
                if nxt is not None and (not isinstance(next_cursor, str) or not 1 <= len(next_cursor) <= 512): raise ValueError()
            except (ValueError, TypeError):
                raise HubSpotError('HubSpot returned an invalid or inconsistent page.') from None
            pages += 1
            if next_cursor is None:
                return DealBatch(records=records, pages=pages, truncated=False)
            if next_cursor in seen_cursors:
                raise HubSpotError('HubSpot returned an invalid or inconsistent page.')
            if len(records) >= max_records:
                return DealBatch(records=records, pages=pages, truncated=True)
            seen_cursors.add(next_cursor)
            cursor = next_cursor
    raise HubSpotError('HubSpot pagination exceeded its safety limit.')
