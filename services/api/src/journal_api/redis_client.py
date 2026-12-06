from collections.abc import Generator
from contextlib import contextmanager

import redis

from journal_api.config import Settings


@contextmanager
def open_redis_client(settings: Settings) -> Generator[redis.Redis]:
    with redis.Redis.from_url(
        settings.redis_url,
        socket_timeout=settings.redis_timeout_seconds,
        socket_connect_timeout=settings.redis_timeout_seconds,
    ) as client:
        yield client
