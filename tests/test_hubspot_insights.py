from fastapi.testclient import TestClient
from api.main import app
from integrations.hubspot.client import DealBatch
from integrations.hubspot.insights import review_batch


def test_presence_counts_are_traceable_and_zero_amount_is_present():
    batch = DealBatch(records=[{'hubspot_owner_id':None,'dealstage':'qualified','amount':0,'hs_lastmodifieddate':'2026-01-01'},
                               {'hubspot_owner_id':'A','dealstage':'','amount':None,'hs_lastmodifieddate':None}], pages=1, truncated=True)
    result=review_batch(batch)
    assert result['deals_read']==2 and result['candidates']==2 and result['checks_count']==3
    assert result['records'][0]['amount_returned'] is True
    assert len(result['records'][1]['verification_checks'])==2
    assert result['truncated'] is True and 'not last customer contact' in result['note']


def test_public_demo_uses_shared_rule_and_does_not_call_hubspot(monkeypatch):
    import integrations.hubspot.client as client
    monkeypatch.setattr(client,'fetch_deals',lambda *args,**kwargs: (_ for _ in ()).throw(AssertionError('unexpected network call')))
    with TestClient(app) as c:
        response=c.post('/demo/hubspot-insights',json={'records':[{'owner_returned':False,'stage_returned':True,'amount_returned':True,'last_modified_returned':True}]})
    assert response.status_code==200
    data=response.json()
    assert data['mode']=='fictional_example' and data['result']['candidates']==1
    assert data['result']['records'][0]['verification_checks']==['Verify whether an owner is assigned before routing.']


def test_public_demo_rejects_non_boolean_or_unexpected_fields():
    with TestClient(app) as c:
        assert c.post('/demo/hubspot-insights',json={'records':[{'owner_returned':'yes','stage_returned':True,'amount_returned':True,'last_modified_returned':True}]}).status_code==422
        assert c.post('/demo/hubspot-insights',json={'records':[{'owner_returned':False,'stage_returned':True,'amount_returned':True,'last_modified_returned':True,'token':'secret'}]}).status_code==422
