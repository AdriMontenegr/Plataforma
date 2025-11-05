from assessments_service import _apply_policy

def test_policy_best_keeps_max():
    assert _apply_policy([60, 80], 70, "best") == 80

def test_policy_last_overwrites():
    assert _apply_policy([60, 80], 70, "last") == 70

def test_policy_avg_mean():
    assert _apply_policy([60, 90], 90, "avg") == 80.0

def test_policy_empty_list_best():
    assert _apply_policy([], 75, "best") == 75

def test_policy_rounding_avg_two_decimals():
    assert _apply_policy([66.66], 66.66, "avg") == 66.66
