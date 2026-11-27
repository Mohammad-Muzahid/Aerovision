"""AeroVision 3D API entry point. Run with ``make backend`` (uvicorn, auto-reload)."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from ai.llm import OllamaClient
from ai.tools.platform import PlatformContext
from backend import __version__
from backend.api import health, v1
from backend.api.v1.models import current as current_model
from backend.config.settings import Settings, get_settings
from backend.core.logging import configure_logging
from backend.core.middleware import access_control, request_context
from backend.repositories.history import HistoryStore
from backend.security.audit import AuditLog
from backend.security.auth import Sessions, UserStore
from backend.services.ai import AiService
from backend.services.cameras import CameraManager
from backend.services.conversations import ConversationStore
from backend.services.edge import EdgeSite, MtlsListener, parse_tokens
from backend.services.incidents import IncidentStore
from backend.services.monitor import Monitor
from backend.services.runtime_settings import RuntimeSettings
from streaming.events import EventBus
from streaming.uplink import Uplink


def create_app(settings: Settings | None = None, cameras: CameraManager | None = None) -> FastAPI:  # noqa: PLR0915
    settings = settings or get_settings()
    configure_logging(settings.log_level, settings.log_json)
    manager = cameras or CameraManager(settings)
    bus = EventBus.from_settings(settings.redis_url, settings.kafka_bootstrap_servers)
    history = HistoryStore(settings.database_url) if settings.database_url else None
    if history is not None:
        bus.subscribe(history.on_event)
    if manager.reid is not None:

        def on_handover(a: str, b: str, seconds: float) -> None:
            bus.publish("reid_handover", {"from_camera": a, "to_camera": b, "transit_seconds": seconds})

        manager.reid.registry.on_handover = on_handover
    monitor = Monitor(manager, bus=bus)
    copilot: AiService | None = None
    if settings.ai_enabled:
        ctx = PlatformContext(
            manager, monitor, history, None, settings.timezone, lambda: current_model(settings)
        )
        llm = OllamaClient(
            settings.ollama_url, settings.ai_chat_model, settings.ai_embed_model, settings.ai_vision_model
        )
        copilot = AiService(llm, ctx, Path(settings.camera_store).with_name("rag_index.npz"))
    log = logging.getLogger("aerovision")
    data_dir = Path(settings.camera_store).parent
    audit = AuditLog(data_dir / "audit.log")
    incidents = IncidentStore(data_dir / "incidents.json", bus)
    bus.subscribe(incidents.on_event)
    if history is not None:
        history.retention_days = lambda: settings.history_retention_days
    runtime = RuntimeSettings(
        settings, monitor, manager, Path(settings.camera_store).with_name("settings.json")
    )
    runtime.copilot = copilot
    edge_site = EdgeSite(
        bus,
        parse_tokens(settings.edge_tokens),
        data_dir / "edge_nodes.json",
        mtls=settings.edge_mtls_port > 0,
    )
    mtls_listener = (
        MtlsListener(
            edge_site,
            settings.edge_mtls_host,
            settings.edge_mtls_port,
            settings.edge_mtls_cert,
            settings.edge_mtls_key,
            settings.edge_mtls_ca,
        )
        if settings.edge_mtls_port and edge_site.enabled
        else None
    )
    uplink: Uplink | None = None
    if settings.edge_site_url:
        import socket  # noqa: PLC0415

        uplink = Uplink(
            settings.edge_site_url,
            settings.edge_node_id or socket.gethostname().split(".")[0],
            settings.edge_token,
            Path(settings.edge_outbox) if settings.edge_outbox else data_dir / "edge-outbox.db",
            max_rows=settings.edge_outbox_max,
            ca_file=settings.edge_ca_file,
            client_cert=settings.edge_client_cert,
            client_key=settings.edge_client_key,
        )
        bus.subscribe(uplink.on_event)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if history is not None:
            try:
                history.start()
                monitor.preload(history.recent_alerts())
            except Exception as exc:  # the platform still runs, with history in memory only
                app.state.history_error = f"{type(exc).__name__}: {str(exc).splitlines()[0]}"[:200]
                log.error("database unavailable", extra={"error": app.state.history_error})
        runtime.load()
        manager.load()
        monitor.start()
        if copilot is not None:
            copilot.start()
        if uplink is not None:
            uplink.start()
        if mtls_listener is not None:
            mtls_listener.start()
        yield
        if mtls_listener is not None:
            mtls_listener.stop()
        if uplink is not None:
            uplink.stop()
        monitor.stop()
        manager.shutdown()
        if history is not None:
            history.flush()
            history.stop()
        bus.close()
        if app.state.conversations is not None:
            app.state.conversations.close()

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Intelligent Airport Multi-Camera Computer Vision & AI Platform",
        lifespan=lifespan,
    )
    app.state.cameras = manager
    app.state.monitor = monitor
    app.state.bus = bus
    app.state.history = history
    app.state.history_error = None
    app.state.copilot = copilot
    app.state.conversations = (
        ConversationStore(data_dir / "conversations.db") if copilot is not None else None
    )
    app.state.runtime_settings = runtime
    app.state.audit = audit
    app.state.incidents = incidents
    app.state.edge = edge_site
    app.state.uplink = uplink
    app.state.auth_enabled = settings.auth_enabled
    app.state.metrics_token = settings.metrics_token
    app.state.users = UserStore(data_dir / "users.json")
    app.state.sessions = Sessions(data_dir / "secret.key", settings.session_secret)
    app.dependency_overrides[get_settings] = lambda: settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )
    app.middleware("http")(access_control)
    app.middleware("http")(request_context)
    app.include_router(health.router)
    app.include_router(v1.router)
    logging.getLogger("aerovision").info("api started", extra={"environment": settings.environment.value})
    return app


app = create_app()
