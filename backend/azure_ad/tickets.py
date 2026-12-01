"""Single-use tickets: each ticket id (jti) can be claimed once; a second exchange is refused.

RedisTicketStore — use this in production (shared by every API worker/server).
MemoryTicketStore — default; correct only for ONE API process (local dev, tests).
Both fail closed: if the store errors, the exchange fails rather than allowing a replay.
"""
import time
from typing import Any, Protocol


class TicketStore(Protocol):
    async def claim(self, jti: str, ttl: int) -> bool:
        """True the first time `jti` is seen within `ttl` seconds, False afterwards."""
        ...


class MemoryTicketStore:
    def __init__(self) -> None:
        self._seen: dict[str, float] = {}

    async def claim(self, jti: str, ttl: int) -> bool:
        now = time.time()
        if len(self._seen) > 10_000:  # drop expired ids now and then
            self._seen = {k: exp for k, exp in self._seen.items() if exp > now}
        if self._seen.get(jti, 0) > now:
            return False
        self._seen[jti] = now + ttl
        return True


class RedisTicketStore:
    """`redis`: a redis.asyncio client, a zero-arg function returning one, or a redis:// URL."""

    def __init__(self, redis: Any, prefix: str = "azure_ad:ticket:") -> None:
        self._redis, self._prefix = redis, prefix

    def _client(self):
        if isinstance(self._redis, str):
            import redis.asyncio as aioredis  # only needed when this store is used
            self._redis = aioredis.Redis.from_url(self._redis)
        return self._redis() if callable(self._redis) and not hasattr(self._redis, "set") else self._redis

    async def claim(self, jti: str, ttl: int) -> bool:
        return bool(await self._client().set(f"{self._prefix}{jti}", 1, nx=True, ex=ttl))
