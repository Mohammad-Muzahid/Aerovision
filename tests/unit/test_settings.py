import pytest
from pydantic import ValidationError

from backend.config.settings import InferenceBackendName, Settings


def test_defaults_need_no_environment():
    s = Settings(_env_file=None)  # type: ignore[call-arg]
    assert s.inference_backend is InferenceBackendName.AUTO
    assert s.database_url == ""


def test_backend_is_read_from_environment(monkeypatch):
    monkeypatch.setenv("AEROVISION_INFERENCE_BACKEND", "tensorrt")
    assert Settings(_env_file=None).inference_backend is InferenceBackendName.TENSORRT  # type: ignore[call-arg]


def test_invalid_values_are_rejected(monkeypatch):
    monkeypatch.setenv("AEROVISION_INFERENCE_BACKEND", "quantum")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]
    monkeypatch.delenv("AEROVISION_INFERENCE_BACKEND")
    monkeypatch.setenv("AEROVISION_API_PORT", "70000")
    with pytest.raises(ValidationError):
        Settings(_env_file=None)  # type: ignore[call-arg]
