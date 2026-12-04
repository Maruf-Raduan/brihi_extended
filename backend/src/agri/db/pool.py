"""PostgreSQL connections (psycopg 3, plain SQL, no ORM)."""
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from agri.config import get_settings

_pool: ConnectionPool | None = None


def connect(url: str | None = None, **kw) -> psycopg.Connection:
    """One standalone connection (CLI, scripts, tests). Rows are dicts."""
    return psycopg.connect(url or get_settings().database_url, row_factory=dict_row, **kw)


def open_pool() -> ConnectionPool:
    global _pool
    if _pool is None:
        s = get_settings()
        # check: test each connection before handing it out. After a database restart (e.g. `docker compose up`
        # recreating the db container) the pooled connections are dead; without the check the next request fails
        # with "terminating connection due to administrator command" (HTTP 500 on login/register) until the API restarts.
        _pool = ConnectionPool(
            s.database_url, min_size=s.db_pool_min, max_size=s.db_pool_max,
            kwargs={"row_factory": dict_row}, open=False, check=ConnectionPool.check_connection,
        )
        _pool.open(wait=True, timeout=15)
    return _pool


def close_pool() -> None:
    global _pool
    if _pool is not None:
        _pool.close()
        _pool = None


@contextmanager
def connection() -> Iterator[psycopg.Connection]:
    """Pooled connection; commits on success, rolls back on error."""
    with open_pool().connection() as conn:
        yield conn
