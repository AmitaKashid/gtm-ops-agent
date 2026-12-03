import json
from integrations.hubspot.client import DealBatch
from integrations.hubspot.crm_review import summarize_review


def test_uses_crm_presence_policy_with_distinct_review_candidates_and_zero_value():
    batch = DealBatch([
        {'hubspot_owner_id': 'secret-owner', 'amount': '0'},
        {'hubspot_owner_id': None, 'amount': None},
        {'hubspot_owner_id': 'secret-owner', 'amount': '  '},
    ], pages=2, truncated=False)
    report = summarize_review(batch)
    assert report['deals_read'] == 3
    assert report['pages_read'] == 2
    assert report['review_candidates'] == 2
    assert report['owner_unreturned_or_empty'] == 1
    assert report['amount_unreturned_or_empty'] == 2
    assert 'secret-owner' not in json.dumps(report)
    assert 'last_customer_contact' in report['checks_not_evaluated']
    assert 'time_in_stage' in report['checks_not_evaluated']


def test_empty_and_truncated_results_are_reported_without_claiming_completeness():
    report = summarize_review(DealBatch([], pages=1, truncated=True))
    assert report['truncated'] is True
    assert report['deals_read'] == report['review_candidates'] == 0
    assert 'not confirmed CRM defects' in report['note']


def test_missing_both_fields_is_one_candidate_not_two():
    report = summarize_review(DealBatch([{}], pages=1, truncated=False))
    assert report['review_candidates'] == 1
    assert report['owner_unreturned_or_empty'] == report['amount_unreturned_or_empty'] == 1


def test_read_only_connector_output_flows_into_crm_review():
    import asyncio
    import httpx
    from integrations.hubspot.client import fetch_deals

    def handler(request):
        assert request.method == 'GET'
        return httpx.Response(200, json={'results': [
            {'id': '1', 'properties': {'hubspot_owner_id': '123', 'amount': '0'}},
            {'id': '2', 'properties': {'hubspot_owner_id': None, 'amount': None}},
        ]})

    batch = asyncio.run(fetch_deals('test-token', transport=httpx.MockTransport(handler)))
    result = summarize_review(batch)
    assert (result['deals_read'], result['review_candidates']) == (2, 1)
    assert 'test-token' not in json.dumps(result)


def test_cli_switches_to_review_without_exposing_token(monkeypatch, capsys):
    import sys
    from integrations.hubspot import __main__ as cli

    async def fake_fetch(token, max_records):
        assert token == 'private-token' and max_records == 10
        return DealBatch([{'hubspot_owner_id': '1', 'amount': None}], 1, False)

    monkeypatch.setenv('HUBSPOT_ACCESS_TOKEN', 'private-token')
    monkeypatch.setattr(cli, 'fetch_deals', fake_fetch)
    monkeypatch.setattr(sys, 'argv', ['hubspot', '--max-records', '10', '--crm-review'])
    assert cli.main() == 0
    output = capsys.readouterr().out
    assert json.loads(output)['review_candidates'] == 1
    assert 'private-token' not in output
