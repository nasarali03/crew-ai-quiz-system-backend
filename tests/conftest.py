"""Tests run against a real PostgreSQL database that is wiped for every test.

docker exec ai-quiz-postgres createdb -U quiz quizdb_test
"""

import asyncio
import os
import subprocess
import sys

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL", "postgresql+asyncpg://quiz:quiz@127.0.0.1:5433/quizdb_test"
)
# Never let a test wipe a real database.
assert TEST_DATABASE_URL.rsplit("/", 1)[-1].endswith("_test"), "test database name must end in _test"

# Set before the app is imported: load_dotenv() does not override these.
os.environ.update(
    DATABASE_URL=TEST_DATABASE_URL,
    JWT_SECRET="test-secret-not-used-anywhere-else",
    SUPER_ADMIN_EMAILS="boss@example.com",
    GOOGLE_CLIENT_ID="",
    GROQ_API_KEY="test",
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.main import app
from app.services import account_emails

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_sql(sql: str, **params):
    async def go():
        engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
        async with engine.begin() as connection:
            result = await connection.execute(text(sql), params)
            rows = result.all() if result.returns_rows else []
        await engine.dispose()
        return rows

    return asyncio.run(go())


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    run_sql("DROP SCHEMA public CASCADE")
    run_sql("CREATE SCHEMA public")
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, check=True)


@pytest.fixture
def outbox(monkeypatch):
    """Capture account emails instead of sending them: (recipient, link)."""
    sent = []
    monkeypatch.setattr(account_emails, "deliver", lambda to, subject, body, link: sent.append((to, link)))
    return sent


@pytest.fixture
def client(migrated_database, outbox):
    run_sql("TRUNCATE admins CASCADE")
    with TestClient(app) as test_client:
        yield test_client
