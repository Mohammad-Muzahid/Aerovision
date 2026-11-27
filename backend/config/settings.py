"""Application settings, loaded from environment variables (prefix ``AEROVISION_``) and an optional ``.env``.

Every tunable value lives here so nothing is hard-coded in the application code. See ``.env.example``.
"""

from enum import StrEnum
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Environment(StrEnum):
    DEVELOPMENT = "development"
    TEST = "test"
    STAGING = "staging"
    PRODUCTION = "production"


class InferenceBackendName(StrEnum):
    """Which inference backend the pipeline uses; ``auto`` picks the best one this machine supports."""

    AUTO = "auto"
    CPU = "cpu"
    MPS = "mps"
    ONNX = "onnx"
    TENSORRT = "tensorrt"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="AEROVISION_", env_file=".env", extra="ignore")

    app_name: str = "AeroVision 3D"
    environment: Environment = Environment.DEVELOPMENT
    log_level: str = Field(default="INFO", pattern="^(DEBUG|INFO|WARNING|ERROR|CRITICAL)$")
    log_json: bool = True

    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    inference_backend: InferenceBackendName = InferenceBackendName.AUTO

    # Detection and tracking (Phase 1). Ultralytics YOLO, AGPL-3.0. The weights are downloaded on first use.
    model_weights: str = "models/detection/yolo26s.pt"
    detection_confidence: float = Field(default=0.35, ge=0.05, le=0.95)
    detection_image_size: int = Field(default=960, ge=320, le=1280)
    luggage_confidence: float = Field(default=0.2, ge=0.05, le=0.95)  # backpack, handbag, suitcase

    # Cross-camera Re-ID (Phase 3). OSNet x1.0 on MSMT17 (MIT weights; the dataset is for research use).
    reid_enabled: bool = True
    reid_weights: str = "models/reid/osnet_x1_0_msmt17.pth"
    reid_threshold: float = Field(default=0.6, ge=0.3, le=0.95)  # cosine similarity to link two tracks
    reid_threshold_low: float = Field(default=0.45, ge=0.2, le=0.95)  # below this: always a new identity
    reid_ttl_seconds: float = Field(default=1800.0, ge=60.0, le=86400.0)  # forget identities after this

    # AI assistant, RAG and VLM (Phase 7). Local models through Ollama: free, nothing leaves this machine.
    ai_enabled: bool = True
    ollama_url: str = "http://127.0.0.1:11434"
    ai_chat_model: str = "qwen3:14b"
    ai_embed_model: str = "nomic-embed-text"
    ai_vision_model: str = "qwen2.5vl:3b"

    # Privacy and security (Phase 9)
    ai_brain: str = "ollama"  # assistant brain: ollama, or a CLI signed in with a subscription (Settings)
    privacy_blur: bool = True  # pixelate heads in the shown video and VLM stills
    history_retention_days: int = Field(
        default=30, ge=1, le=3650
    )  # PostgreSQL rows older than this are deleted
    auth_enabled: bool = True  # sign-in and roles; only tests switch it off
    session_secret: str = ""  # empty: a random key in data/secret.key
    metrics_token: str = ""  # lets Prometheus read /metrics with "Authorization: Bearer <token>", no sign-in

    # Cameras added from the dashboard are remembered in this file (git-ignored: URLs can hold passwords)
    camera_store: str = "data/cameras.json"
    zone_store: str = ""  # empty = zones.json next to the camera store
    calibration_store: str = ""  # empty = calibration.json next to the camera store
    max_cameras: int = Field(default=4, ge=1, le=16)
    frame_max_width: int = Field(default=1280, ge=320, le=3840)  # larger frames are scaled down first
    autostart_cameras: bool = True  # reopen saved cameras when the API starts

    # Infrastructure (introduced in later phases). Empty means "not configured yet", which the
    # readiness check reports honestly instead of pretending the component is healthy.
    database_url: str = ""  # e.g. postgresql+psycopg://localhost/aerovision (`make db` creates it)
    timezone: str = "Asia/Dubai"  # local time for "busiest hour" and "per day" analytics
    redis_url: str = ""
    kafka_bootstrap_servers: str = ""

    # Edge-cloud split. An edge node sets edge_site_url and forwards its events there; a site lists the nodes
    # it accepts in edge_tokens ("node-a=token,node-b=token"; keep the tokens in Settings → Keys and secrets).
    edge_site_url: str = ""  # e.g. https://site.example:8443
    edge_node_id: str = ""  # empty: this machine's host name
    edge_token: str = ""
    edge_outbox: str = ""  # empty: edge-outbox.db next to the camera store
    edge_outbox_max: int = Field(default=100_000, ge=100, le=10_000_000)
    edge_ca_file: str = ""  # CA that signed the site's certificate (scripts/mtls.sh)
    edge_client_cert: str = ""  # this node's client certificate and key, for mutual TLS
    edge_client_key: str = ""
    edge_tokens: str = ""
    edge_mtls_port: int = Field(default=0, ge=0, le=65535)  # 0: ingest on the main port with a token only
    edge_mtls_host: str = "0.0.0.0"  # noqa: S104  the edge listener is meant to be reachable from nodes
    edge_mtls_cert: str = "data/pki/site.crt"
    edge_mtls_key: str = "data/pki/site.key"
    edge_mtls_ca: str = "data/pki/ca.crt"


@lru_cache
def get_settings() -> Settings:
    return Settings()
