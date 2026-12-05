import hashlib
import math
import re

from journal_api.model_client.base import EmbedResult

FAKE_MODEL_VERSION = "fake-1"
# Large on purpose: with few positions, unrelated words collide and skew scores.
DIMENSIONS = 4096
MIN_WORD_LENGTH = 4

_WORD_PATTERN = re.compile(r"\w+")


class FakeModelClient:
    """Stand-in for the model service: no network, no model download.

    Each word is hashed to one position of the vector and counted, so two
    texts that share words get similar vectors. The output is deterministic
    across runs and processes.
    """

    def embed(self, texts: list[str]) -> EmbedResult:
        return EmbedResult(
            model_version=FAKE_MODEL_VERSION,
            embeddings=[_embed_text(text) for text in texts],
        )

    def version(self) -> str:
        return FAKE_MODEL_VERSION


def _embed_text(text: str) -> list[float]:
    words = [
        word
        for word in _WORD_PATTERN.findall(text.lower())
        if len(word) >= MIN_WORD_LENGTH
    ]
    # A text with no usable word still needs a non-zero vector.
    if not words:
        words = [text]

    vector = [0.0] * DIMENSIONS
    for word in words:
        vector[_position(word)] += 1.0

    norm = math.sqrt(math.sumprod(vector, vector))
    return [value / norm for value in vector]


def _position(word: str) -> int:
    # hashlib, not the built-in hash(): hash() of a str changes on every run.
    digest = hashlib.sha256(word.encode("utf-8")).digest()
    return int.from_bytes(digest[:4], "big") % DIMENSIONS
