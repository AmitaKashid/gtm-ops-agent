"""Reproducible, synthetic-only routing demonstration: python -m benchmarks.inbound.run."""
import hashlib
import json
from pathlib import Path

from gtm_engine.routing import PreviewRequest, preview

DATA = Path(__file__).with_name('cases.json')
AS_OF = '2026-12-03T12:00:00Z'


def evaluate():
    raw = DATA.read_bytes()
    cases = json.loads(raw)
    events = [{'event_id': c['id'], 'event_type': c['event_type'],
               'occurred_at': c.get('occurred_at', AS_OF), 'country': c['country'],
               'company_domain': c.get('domain', 'example.com'), 'employee_count': c['employees'],
               'known_customer': c['customer'], 'open_opportunity': c['opportunity'],
               'existing_owner': c.get('owner')} for c in cases]
    actual = preview(PreviewRequest(as_of=AS_OF, events=events))['results']
    replay = preview(PreviewRequest(as_of=AS_OF, events=events * 5))['results']
    return {
        'dataset_sha256': hashlib.sha256(raw).hexdigest(),
        'dataset': 'synthetic cases designed alongside the policy; not independently labeled',
        'cases': len(cases),
        'expected_decisions_matched': sum(row['decision'] == case['expected'] for row, case in zip(actual, cases)),
        'replay_input_events': len(replay),
        'replay_first_decisions': sum(row['decision'] not in {'duplicate', 'conflict'} for row in replay),
        'replay_duplicates': sum(row['decision'] == 'duplicate' for row in replay),
        'replay_scope': 'one batch only; does not deduplicate across requests',
        'messages_sent': 0,
    }


if __name__ == '__main__':
    print(json.dumps(evaluate(), indent=2))
