from benchmarks.inbound.run import evaluate


def test_synthetic_benchmark_is_reproducible():
    result = evaluate()
    assert result['cases'] == 15
    assert result['expected_decisions_matched'] == 15
    assert result['replay_input_events'] == 75
    assert result['replay_first_decisions'] == 15
    assert result['replay_duplicates'] == 60
    assert result['messages_sent'] == 0
