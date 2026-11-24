import pytest
from fastapi.testclient import TestClient

from backend.config.settings import Environment, Settings
from backend.main import create_app


@pytest.fixture
def settings() -> Settings:
    return Settings(environment=Environment.TEST, log_json=False, _env_file=None)  # type: ignore[call-arg]


@pytest.fixture
def client(settings: Settings) -> TestClient:
    return TestClient(create_app(settings))
