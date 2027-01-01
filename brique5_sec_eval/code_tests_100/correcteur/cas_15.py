from facturation.budget import comparer_budget_reel


def test_comparer_budget_reel_1():
    assert comparer_budget_reel({"a":10,"b":5},{"a":12,"c":1}) == {"a":2,"b":-5,"c":1}


def test_comparer_budget_reel_2():
    assert comparer_budget_reel({},{}) == {}
