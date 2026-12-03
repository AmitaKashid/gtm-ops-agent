import asyncio
import json
from urllib.parse import parse_qs

import httpx
import pytest
from integrations.hubspot.client import DEALS_URL, HubSpotError, fetch_deals
from integrations.hubspot.report import summarize


def run(coro): return asyncio.run(coro)
def page(items, after=None):
    body = {'results': [{'id': str(i), 'properties': props} for i, props in items]}
    if after is not None: body['paging'] = {'next': {'after': after, 'link': 'https://evil.example/ignored'}}
    return body


def test_pagination_never_follows_links_and_only_gets_allowed_fields():
    requests = []
    def handler(req):
        requests.append(req)
        q = parse_qs(req.url.query.decode())
        assert req.method == 'GET' and str(req.url).split('?')[0] == DEALS_URL
        assert req.headers['authorization'] == 'Bearer test-token'
        assert q['properties'] == ['dealstage,amount,hubspot_owner_id,hs_lastmodifieddate']
        if 'after' not in q:
            return httpx.Response(200, json=page([('1', {'dealstage':'new', 'amount':'0', 'hubspot_owner_id':'123'})], 'cursor-1'))
        assert q['after'] == ['cursor-1']
        return httpx.Response(200, json=page([('2', {'amount':'5.25'})]))
    batch = run(fetch_deals('test-token', 2, transport=httpx.MockTransport(handler)))
    out = summarize(batch)
    assert (batch.pages, batch.truncated, len(requests)) == (2, False, 2)
    assert (out['deals_read'],out['amount_valid'],out['amount_zero']) == (2,2,1)
    assert 'test-token' not in json.dumps(out) and '123' not in json.dumps(out)


def test_truncated_result_is_not_described_as_complete():
    t=httpx.MockTransport(lambda req: httpx.Response(200,json=page([('1',{})],'next')))
    result=run(fetch_deals('fake',1,transport=t))
    assert result.truncated and result.pages == 1


@pytest.mark.parametrize('bad', [None, '', 'contains space', 'line\nbreak'])
def test_missing_or_malformed_token_is_rejected(bad):
    with pytest.raises(HubSpotError,match='token is required'):
        run(fetch_deals(bad))


@pytest.mark.parametrize('bad', [0,501,True])
def test_request_limit_is_bounded(bad):
    with pytest.raises(ValueError): run(fetch_deals('fake',bad))


def test_retry_is_bounded_and_respects_short_retry_after():
    calls=[]; waits=[]
    async def sleep(value): waits.append(value)
    def handler(req):
        calls.append(req)
        return httpx.Response(429,headers={'Retry-After':'1'}) if len(calls)==1 else httpx.Response(200,json=page([]))
    result=run(fetch_deals('fake',transport=httpx.MockTransport(handler),sleep=sleep))
    assert result.pages == 1 and len(calls)==2 and waits==[1.0]


def test_long_retry_after_fails_without_waiting():
    t=httpx.MockTransport(lambda req: httpx.Response(429,headers={'Retry-After':'30'}))
    with pytest.raises(HubSpotError,match='retry later'): run(fetch_deals('fake',transport=t))


@pytest.mark.parametrize('status', [301,401,403,429,500])
def test_failures_never_expose_response_body_or_token(status):
    async def sleep(_): pass
    t=httpx.MockTransport(lambda req: httpx.Response(status,text='super-secret-token'))
    with pytest.raises(HubSpotError) as error:
        run(fetch_deals('super-secret-token',transport=t,sleep=sleep))
    assert 'super-secret-token' not in str(error.value)


def test_repeated_cursor_and_duplicate_ids_are_rejected():
    for first, second in [(page([('1',{})],'same'),page([('2',{})],'same')), (page([('1',{})],'next'),page([('1',{})]))]:
        calls=[]
        def handler(req):
            calls.append(1)
            return httpx.Response(200,json=first if len(calls)==1 else second)
        with pytest.raises(HubSpotError,match='inconsistent'):
            run(fetch_deals('fake',10,transport=httpx.MockTransport(handler)))


def test_amount_values_are_not_treated_as_missing_if_zero():
    from integrations.hubspot.client import DealBatch
    batch=DealBatch([{'amount':'0'}, {'amount':None}, {'amount':'NaN'}, {'amount':'1.5'}],1,False)
    out=summarize(batch)
    assert (out['amount_valid'],out['amount_zero'],out['amount_unreturned_or_empty'],out['amount_invalid']) == (2,1,1,1)


def test_extra_provider_fields_are_not_retained():
    t=httpx.MockTransport(lambda req: httpx.Response(200,json=page([('1',{'dealstage':'new','dealname':'Private deal','email':'private@example.com'})])))
    batch=run(fetch_deals('fake',transport=t))
    assert 'dealname' not in batch.records[0] and 'email' not in batch.records[0]


def test_network_failure_is_bounded_and_sanitized():
    calls=[]; waits=[]
    async def sleep(value): waits.append(value)
    def handler(req):
        calls.append(1)
        raise httpx.ConnectError('secret test-token',request=req)
    with pytest.raises(HubSpotError) as error:
        run(fetch_deals('test-token',transport=httpx.MockTransport(handler),sleep=sleep))
    assert len(calls)==3 and waits==[0.25,0.5] and 'test-token' not in str(error.value)
