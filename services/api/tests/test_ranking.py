from journal_api.ranking import rank_journals


def test_rank_journals() -> None:
    assert rank_journals([1.0, 0.0], [[0.0, 1.0], [1.0, 0.0]], 1) == [(1, 1.0)]
