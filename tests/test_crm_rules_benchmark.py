import json

import pytest

from evaluation.crm_rules_benchmark import evaluate, load_dataset, metrics


def test_micro_scores_count_multiple_issue_types():
    result = metrics([{'stale', 'stuck'}, {'incomplete'}, set()],
                     [{'stale'}, {'stale'}, set()])
    assert result['micro']['tp'] == 1
    assert result['micro']['fp'] == 1
    assert result['micro']['fn'] == 2
    assert result['micro']['precision'] == 0.5
    assert result['micro']['recall'] == pytest.approx(1 / 3)
    assert result['exact_match'] == {'correct': 1, 'total': 3}


def test_invalid_dataset_duplicate_case_rejected(tmp_path):
    path = tmp_path / 'duplicates.json'
    path.write_text(json.dumps({'schema_version': 1, 'scan_date': '2026-02-10',
                                'cases': [{'id': 'same', 'expected': []}, {'id': 'same', 'expected': []}]}))
    with pytest.raises(ValueError, match='unique'):
        load_dataset(path)


def test_synthetic_benchmark_runs_graph_and_preserves_known_date_safety():
    report = evaluate(repeats=2, warmups=1)
    assert report['dataset']['cases'] == 32
    assert report['run']['graph_invocations'] == 64
    assert report['graph_errors'] == 0
    assert report['unsupported_stale_age_cases'] == 0
    rows = {case['id']: case for case in report['cases']}
    for name in ('missing_last_contact', 'invalid_last_contact', 'future_last_contact'):
        assert rows[name]['actual'] == ['incomplete']
    assert rows['zero_value_is_present']['actual'] == []
