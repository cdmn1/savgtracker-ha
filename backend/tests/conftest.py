import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="session")
def client():
    # Keep one AnyIO event loop for all requests so asyncpg pooled connections
    # are not accidentally reused across TestClient-created event loops.
    with TestClient(app) as test_client:
        yield test_client
