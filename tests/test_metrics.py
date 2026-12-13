from nl_to_sql_agent.eval.metrics import results_match


def test_column_order_ignored():
    assert results_match([(1, "a"), (2, "b")], [("a", 1), ("b", 2)], ordered=False)


def test_row_order():
    g, p = [(1,), (2,)], [(2,), (1,)]
    assert results_match(g, p, ordered=False)
    assert not results_match(g, p, ordered=True)


def test_int_float():
    assert results_match([(1,)], [(1.0,)], ordered=False)


def test_different_rows():
    assert not results_match([(1,), (2,)], [(1,)], ordered=False)
    assert not results_match([(1,)], [(2,)], ordered=False)


def test_empty():
    assert results_match([], [], ordered=False)