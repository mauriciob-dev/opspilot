import psycopg
from psycopg_pool import AsyncConnectionPool

from opspilot_agent.config import Settings


class DatabaseUnavailableError(Exception):
    """The database could not be reached within the timeout."""


class Database:
    """Owns the async connection pool. Routes depend on this, not on psycopg."""

    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    @classmethod
    def from_settings(cls, settings: Settings) -> "Database":
        # open=False: the pool is opened explicitly in the app lifespan, not on import.
        pool = AsyncConnectionPool(
            str(settings.database_url), min_size=1, max_size=10, timeout=2.0, open=False
        )
        return cls(pool)

    async def open(self) -> None:
        await self._pool.open()

    async def close(self) -> None:
        await self._pool.close()

    async def ping(self) -> None:
        try:
            async with self._pool.connection() as conn:
                await conn.execute("SELECT 1")
        except psycopg.Error as exc:  # includes PoolTimeout
            raise DatabaseUnavailableError(str(exc)) from exc
