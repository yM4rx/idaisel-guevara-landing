import pytest
from pydantic_ai import models

models.ALLOW_MODEL_REQUESTS = False

from app.config import settings
from app.db import configure_database, init_db
from app.metering import current_client_ip


@pytest.fixture()
def temp_db(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path}/assistant_test.db"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setattr(settings, "database_url", url)
    configure_database(url)
    init_db()
    return url


@pytest.fixture(autouse=True)
def _reset_client_ip_context():
    token = current_client_ip.set(None)
    try:
        yield
    finally:
        current_client_ip.reset(token)
