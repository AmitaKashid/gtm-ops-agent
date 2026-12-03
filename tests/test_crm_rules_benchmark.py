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
