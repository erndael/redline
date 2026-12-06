import hashlib
import json
import logging

import redis

from journal_api.model_client.base import (
    EmbedResult,
    ModelClient,
    ModelUnavailableError,
)

logger = logging.getLogger(__name__)


def embedding_key(model_version: str, text: str) -> str:
    return (
        f"embedding:{model_version}:{hashlib.sha256(text.encode('utf-8')).hexdigest()}"
    )


class CachingModelClient:
    def __init__(
        self, inner: ModelClient, redis_client: redis.Redis, ttl_seconds: int
    ) -> None:
        self._inner = inner
        self._redis_client = redis_client
        self._ttl_seconds = ttl_seconds

    def embed(self, texts: list[str]) -> EmbedResult:
        version = self.version()
        cached = self._read(version, texts)
        missing = [text for text in dict.fromkeys(texts) if text not in cached]
        logger.info("embedding cache: %d hits, %d misses", len(cached), len(missing))
        if missing:
            fresh = self._inner.embed(missing)
            if fresh.model_version != version:
                raise ModelUnavailableError("model version changed during the request")
            computed = dict(zip(missing, fresh.embeddings, strict=True))
            self._write(version, computed)
            cached.update(computed)
        return EmbedResult(
            model_version=version,
            embeddings=[cached[text] for text in texts],
        )

    def version(self) -> str:
        return self._inner.version()

    def _read(self, version: str, texts: list[str]) -> dict[str, list[float]]:
        keys = [embedding_key(version, text) for text in texts]
        try:
            raw = self._redis_client.mget(keys)
        except redis.RedisError as exc:
            logger.warning("embedding cache read failed: %s", exc)
            return {}
        return {
            text: json.loads(value)
            for text, value in zip(texts, raw, strict=True)
            if value is not None
        }

    def _write(self, version: str, vectors: dict[str, list[float]]) -> None:
        try:
            pipeline = self._redis_client.pipeline()
            for text, vector in vectors.items():
                pipeline.set(
                    embedding_key(version, text),
                    json.dumps(vector),
                    ex=self._ttl_seconds,
                )
            pipeline.execute()
        except redis.RedisError as exc:
            logger.warning("embedding cache write failed: %s", exc)
