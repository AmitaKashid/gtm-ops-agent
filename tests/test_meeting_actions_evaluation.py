from evaluation.meeting_actions import evaluate, score


def test_match_owner_and_deadline_and_count_false_positives():
    expected = [{'terms':['sales','data'], 'owner':'Alex', 'deadline_contains':'Wednesday'}]
    result = score(expected, [
        {'task':'Provide sample sales data', 'owner':'Alex', 'deadline':'Wednesday'},
        {'task':'Follow up', 'owner':'Unknown', 'deadline':None},
    ])
    assert result == {'matched':1, 'missed':0, 'extra_or_mismatched':1}


def test_wrong_owner_does_not_match_and_one_task_cannot_match_twice():
    expected = [{'terms':['plan'], 'owner':'Sam', 'deadline_contains':None}]*2
    assert score(expected, [{'task':'Write plan','owner':'Mia','deadline':None}]) == {'matched':0,'missed':2,'extra_or_mismatched':1}
    assert score(expected, [{'task':'Write plan','owner':'Sam','deadline':None}]) == {'matched':1,'missed':1,'extra_or_mismatched':0}


def test_unavailable_cases_are_reported_separately():
    cases = [{'id':'unavailable', 'input':{}, 'expected_tasks':[{'terms':['plan'], 'owner':'Sam'}]}]
    result = evaluate(cases, lambda _: {'completed':False, 'error':'provider down'})
    assert result['cases_unavailable'] == 1 and result['cases_scored'] == 0
    assert result['lexical_precision'] is None and result['lexical_recall'] is None
