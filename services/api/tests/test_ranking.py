import pytest

from journal_api.ranking import rank_journals

EAST = [1.0, 0.0]
NORTH = [0.0, 1.0]
WEST = [-1.0, 0.0]
NORTH_EAST = [0.6, 0.8]


def test_returns_the_closest_journal() -> None:
    assert rank_journals(EAST, [NORTH, EAST], k=1) == [(1, 1.0)]


def test_sorts_by_score_highest_first() -> None:
    ranked = rank_journals(EAST, [NORTH, WEST, EAST, NORTH_EAST], k=4)

    assert [index for index, _ in ranked] == [2, 3, 0, 1]
    assert [score for _, score in ranked] == pytest.approx([1.0, 0.6, 0.0, -1.0])


def test_keeps_only_the_k_best() -> None:
    ranked = rank_journals(EAST, [NORTH, WEST, EAST, NORTH_EAST], k=2)

    assert [index for index, _ in ranked] == [2, 3]


def test_k_larger_than_the_number_of_journals_returns_all() -> None:
    ranked = rank_journals(EAST, [NORTH, EAST], k=5)

    assert [index for index, _ in ranked] == [1, 0]


def test_k_zero_returns_nothing() -> None:
    assert rank_journals(EAST, [NORTH, EAST], k=0) == []


def test_no_journals_returns_nothing() -> None:
    assert rank_journals(EAST, [], k=5) == []


def test_equal_scores_keep_the_original_order() -> None:
    ranked = rank_journals(EAST, [NORTH_EAST, NORTH_EAST, NORTH_EAST], k=3)

    assert [index for index, _ in ranked] == [0, 1, 2]


def test_negative_k_raises() -> None:
    with pytest.raises(ValueError, match="non-negative"):
        rank_journals(EAST, [NORTH], k=-1)
