"""Evaluate the real CRM graph on an explicitly labeled synthetic rule set.

Run from the repository root: python -m evaluation.crm_rules_benchmark
No model provider, HTTP service, or external credentials are used.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import platform
import statistics
import subprocess
import sys
import time
from importlib.metadata import PackageNotFoundError, version
from datetime import date, datetime, timezone
from pathlib import Path

from agents.crm_hygiene.graph import crm_hygiene_graph

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DATASET = ROOT / 'evaluation' / 'datasets' / 'crm_rules_v1.json'
ISSUES = ('stale', 'incomplete', 'stuck')


def load_dataset(path: Path):
    raw = path.read_bytes()
    data = json.loads(raw)
    if data.get('schema_version') != 1 or not data.get('cases'):
        raise ValueError('Dataset must be schema version 1 and contain cases')
    date.fromisoformat(data['scan_date'])
    ids = set()
    for case in data['cases']:
        case_id = case.get('id')
        if not case_id or case_id in ids:
            raise ValueError('Case identifiers must be present and unique')
        ids.add(case_id)
        labels = case.get('expected')
        if not isinstance(labels, list) or len(labels) != len(set(labels)) or set(labels) - set(ISSUES):
            raise ValueError(f'Invalid expected labels for {case_id}')
    return data, hashlib.sha256(raw).hexdigest()


def deal_for(data, case):
    return {**data['defaults'], **case.get('overrides', {}),
            'deal_id': case['id'], 'deal_name': 'Fictional ' + case['id']}


def run_graph(deal, scan_date):
    state = {'raw_deals': [dict(deal)], 'scan_date': scan_date,
             'request_id': 'benchmark', 'error': None, 'completed': False}
    result = crm_hygiene_graph.invoke(state)
    if result.get('error') or not result.get('completed'):
        raise RuntimeError('CRM graph did not complete successfully')
    alerts = result.get('alerts', [])
    if any(alert.get('alert_type') not in ISSUES for alert in alerts):
        raise ValueError('Unknown alert type in graph output')
    return alerts


def stale_only_baseline(deal, scan_date):
    """Minimal comparator: flag only known last-contact dates >= 7 days old."""
    try:
        days = (date.fromisoformat(scan_date) - date.fromisoformat(deal['last_contact_date'])).days
    except (TypeError, ValueError, KeyError):
        return set()
    return {'stale'} if days >= 7 else set()


def metrics(expected, actual):
    counts = {}
    for issue in ISSUES:
        tp = sum(issue in e and issue in a for e, a in zip(expected, actual))
        fp = sum(issue not in e and issue in a for e, a in zip(expected, actual))
        fn = sum(issue in e and issue not in a for e, a in zip(expected, actual))
        counts[issue] = {'tp': tp, 'fp': fp, 'fn': fn}
    tp, fp, fn = (sum(c[k] for c in counts.values()) for k in ('tp', 'fp', 'fn'))
    return {'by_issue': {k: with_scores(v) for k, v in counts.items()},
            'micro': with_scores({'tp': tp, 'fp': fp, 'fn': fn}),
            'exact_match': {'correct': sum(e == a for e, a in zip(expected, actual)), 'total': len(expected)}}


def with_scores(counts):
    tp, fp, fn = counts['tp'], counts['fp'], counts['fn']
    return {**counts, 'precision': tp / (tp + fp) if tp + fp else None,
            'recall': tp / (tp + fn) if tp + fn else None,
            'f1': (2 * tp) / (2 * tp + fp + fn) if 2 * tp + fp + fn else None}


def git_revision():
    try:
        return subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True, stderr=subprocess.DEVNULL).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return None


def graph_source_hashes():
    paths = [ROOT / 'agents' / 'crm_hygiene' / 'graph.py',
             *sorted((ROOT / 'agents' / 'crm_hygiene' / 'nodes').glob('*.py'))]
    return {str(p.relative_to(ROOT)).replace('\\', '/'): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def dependency_version(name):
    try:
        return version(name)
    except PackageNotFoundError:
        return None


def evaluate(dataset_path=DEFAULT_DATASET, repeats=5, warmups=3):
    if repeats < 1 or warmups < 0:
        raise ValueError('repeats must be positive and warmups non-negative')
    data, dataset_hash = load_dataset(dataset_path)
    first = deal_for(data, data['cases'][0])
    for _ in range(warmups):
        run_graph(first, data['scan_date'])
    expected, actual, baseline, latencies, details = [], [], [], [], []
    for case in data['cases']:
        deal = deal_for(data, case)
        labels = set(case['expected'])
        expected.append(labels)
        baseline.append(stale_only_baseline(deal, data['scan_date']))
        runs, errors = [], []
        for _ in range(repeats):
            start = time.perf_counter_ns()
            try:
                alerts = run_graph(deal, data['scan_date'])
                runs.append(alerts)
            except Exception as exc:
                errors.append(type(exc).__name__)
            finally:
                latencies.append((time.perf_counter_ns() - start) / 1_000_000)
        predicted = {a['alert_type'] for a in runs[0]} if runs else set()
        if errors:
            predicted.add('__graph_error__')
        actual.append(predicted)
        unsupported_age = bool(case.get('unknown_last_contact') and runs and
                               any(a['alert_type'] == 'stale' and a.get('days_inactive') is not None for a in runs[0]))
        distinct_runs = {tuple(sorted(a['alert_type'] for a in run)) for run in runs}
        details.append({'id': case['id'], 'expected': sorted(labels), 'actual': sorted(predicted),
                        'matched': labels == predicted and not errors, 'errors': errors,
                        'repeat_consistent': len(distinct_runs) <= 1 and not errors,
                        'unknown_last_contact': bool(case.get('unknown_last_contact')),
                        'unsupported_stale_age': unsupported_age})
    ordered = sorted(latencies)
    return {
        'dataset': {'path': str(dataset_path.name), 'sha256': dataset_hash, 'cases': len(details),
                    'source': 'assistant-authored synthetic examples; not human-reviewed'},
        'run': {'generated_at_utc': datetime.now(timezone.utc).isoformat(), 'git_head': git_revision(),
                'python': platform.python_version(), 'platform': platform.platform(),
                'logical_cpus': os.cpu_count(), 'langgraph_version': dependency_version('langgraph'),
                'graph_source_sha256': graph_source_hashes(),
                'graph_invocations': len(latencies), 'repeats_per_case': repeats, 'warmups': warmups,
                'latency_scope': 'in-process graph invocation; excludes API, database, network and model providers'},
        'agent': metrics(expected, actual), 'stale_only_baseline': metrics(expected, baseline),
        'latency_ms': {'p50': statistics.median(ordered), 'p95_nearest_rank': ordered[math.ceil(0.95 * len(ordered)) - 1]},
        'graph_errors': sum(bool(row['errors']) for row in details),
        'non_deterministic_cases': sum(not row['repeat_consistent'] for row in details),
        'unknown_contact_date_cases': sum(row['unknown_last_contact'] for row in details),
        'unsupported_stale_age_cases': sum(row['unsupported_stale_age'] for row in details),
        'cases': details,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=DEFAULT_DATASET)
    parser.add_argument('--repeats', type=int, default=5)
    parser.add_argument('--warmups', type=int, default=3)
    parser.add_argument('--output', type=Path, help='Optional path for the full JSON report')
    args = parser.parse_args(argv)
    report = evaluate(args.dataset, args.repeats, args.warmups)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    summary = {k: v for k, v in report.items() if k != 'cases'}
    print(json.dumps(summary, indent=2))
    return 1 if report['graph_errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
