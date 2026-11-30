import math


def rank_journals(
    manuscript_vector: list[float], journal_vectors: list[list[float]], k: int
) -> list[tuple[int, float]]:
    if k < 0:
        raise ValueError("k must be non-negative")

    scores = [
        math.sumprod(manuscript_vector, journal_vector)
        for journal_vector in journal_vectors
    ]
    pairs = list(enumerate(scores))
    top = sorted(pairs, key=lambda pair: pair[1], reverse=True)[:k]
    return top
