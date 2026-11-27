import pytest
from fastapi.testclient import TestClient

from backend.config.settings import Environment, Settings
from backend.main import create_app
from backend.services.cameras import CameraManager
from tests.fakes import FakeDetector, FakeSource


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(  # type: ignore[call-arg]
        environment=Environment.TEST,
        log_json=False,
        camera_store=str(tmp_path / "cameras.json"),
        reid_enabled=False,
        ai_enabled=False,  # tests that need the assistant use a fake model
        auth_enabled=False,  # tests/api/test_auth.py switches it on
        _env_file=None,
    )


@pytest.fixture
def cameras(settings: Settings) -> CameraManager:
    """A camera manager with synthetic frames and a scripted detector: no hardware, no model download."""
    return CameraManager(settings, source_factory=FakeSource, detector_factory=FakeDetector)


@pytest.fixture
def client(settings: Settings, cameras: CameraManager):
    with TestClient(create_app(settings, cameras)) as c:  # the context runs startup and shutdown
        yield c
