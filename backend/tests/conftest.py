"""Integration fixtures: a throw-away Postgres database (default agri_test on :5433), fully migrated and seeded."""
import os

import pytest

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql://agri:agri@127.0.0.1:5433/agri_test")
os.environ["DATABASE_URL"] = TEST_URL
os.environ.setdefault("EMBEDDING_PROVIDER", "hash")


@pytest.fixture(scope="session")
def db_ready():
    from agri.config import get_settings
    get_settings.cache_clear()
    from agri.db import migrate as mig
    from agri.db import seed
    from agri.db.pool import connect
    if "test" not in TEST_URL.rsplit("/", 1)[-1]:
        pytest.exit("refusing to wipe a database whose name does not contain 'test'")
    try:
        conn = connect(TEST_URL)
    except Exception as e:
        pytest.skip(f"postgres test database not available: {e}")
    with conn:
        conn.execute("drop schema public cascade; create schema public")
        conn.commit()
        mig.migrate(conn)
        seed.run(conn)
    return TEST_URL
