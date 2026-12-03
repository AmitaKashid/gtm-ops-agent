"""Small synthetic meeting-action evaluation, not an estimate of real-world accuracy.

This scorer uses intentionally strict lexical matching and one-to-one task matching.
It does not evaluate summary quality, reasoning, or whether the transcript is factual.
"""
import argparse
import json
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

DATASET = Path(__file__).parent / 'datasets' / 'meeting_actions_synthetic.json'


def _matches(expected, actual):
    if not isinstance(actual, dict):
        return False
    task = str(actual.get('task') or '').casefold()
    if not all(term.casefold() in task for term in expected['terms']):
        return False
    actual_owner = str(actual.get('owner') or '').strip().casefold()
    expected_owner = str(expected.get('owner') or '').strip().casefold()
    if actual_owner != expected_owner:
        return False
    actual_deadline = str(actual.get('deadline') or '').strip().casefold()
    expected_deadline = expected.get('deadline_contains')
    return expected_deadline.casefold() in actual_deadline if expected_deadline else not actual_deadline


def score(expected, predicted):
    unmatched = list(predicted)
    matched = 0
    for item in expected:
        for index, candidate in enumerate(unmatched):
            if _matches(item, candidate):
                matched += 1
                unmatched.pop(index)
                break
    return {'matched': matched, 'missed': len(expected) - matched, 'extra_or_mismatched': len(unmatched)}


def evaluate(cases, analyze):
    total = {'matched': 0, 'missed': 0, 'extra_or_mismatched': 0}
    results = []
    for case in cases:
        try:
            response = analyze(case['input'])
            if not isinstance(response, dict) or response.get('completed') is not True or response.get('error') or not isinstance(response.get('action_items'), list):
                raise ValueError('Workflow did not return a completed action list')
            counts = score(case['expected_tasks'], response['action_items'])
            for key, value in counts.items():
                total[key] += value
            results.append({'id': case['id'], 'status': 'scored', **counts})
        except (URLError, OSError, ValueError, TimeoutError, json.JSONDecodeError):
            results.append({'id': case['id'], 'status': 'unavailable'})
    denom_p = total['matched'] + total['extra_or_mismatched']
    denom_r = total['matched'] + total['missed']
    return {
        'dataset': 'meeting_actions_synthetic_v1',
        'cases_total': len(cases), 'cases_scored': sum(r['status'] == 'scored' for r in results),
        'cases_unavailable': sum(r['status'] == 'unavailable' for r in results),
        **total,
        'lexical_precision': round(total['matched'] / denom_p, 4) if denom_p else None,
        'lexical_recall': round(total['matched'] / denom_r, 4) if denom_r else None,
        'cases': results,
        'limitations': 'Synthetic development cases; strict lexical matching can penalize correct paraphrases. Failed cases are excluded from ratios and reported separately. Not production accuracy.'
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--api-base', required=True, help='API base URL, e.g. https://your-service.example')
    parser.add_argument('--output', help='Optional path for aggregate JSON report')
    args = parser.parse_args()
    cases = json.loads(DATASET.read_text(encoding='utf-8'))
    def analyze(payload):
        request = Request(args.api_base.rstrip('/') + '/meetings/analyze', data=json.dumps(payload).encode('utf-8'), headers={'Content-Type':'application/json'}, method='POST')
        with urlopen(request, timeout=90) as response:
            return json.load(response)
    result = evaluate(cases, analyze)
    text = json.dumps(result, indent=2)
    print(text)
    if args.output:
        Path(args.output).write_text(text + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
