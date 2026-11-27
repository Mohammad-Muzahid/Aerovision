"""Reports the real state of every platform component. Components that a later phase introduces are
reported as ``not_configured`` with that phase, never as healthy."""

from typing import Any

from backend.config.settings import Settings
from backend.schemas.health import ComponentState, ComponentStatus


def component_statuses(
    settings: Settings,
    cv_pipeline: ComponentStatus | None = None,
    state: Any = None,
) -> list[ComponentStatus]:
    """``cv_pipeline`` comes from the camera manager; ``state`` is ``app.state`` (history store, event bus,
    AI assistant), checked live so a configured but unreachable component shows as down."""

    def checked(name: str, configured: str, problem: str | None, ok: str) -> ComponentStatus:
        if not configured:
            return ComponentStatus(
                name=name, state=ComponentState.NOT_CONFIGURED, detail="Not configured (optional)"
            )
        if problem:
            return ComponentStatus(name=name, state=ComponentState.DOWN, detail=problem)
        return ComponentStatus(name=name, state=ComponentState.HEALTHY, detail=ok)

    history = getattr(state, "history", None)
    bus = getattr(state, "bus", None)
    db_problem = getattr(state, "history_error", None) or (history.check() if history is not None else None)
    redis = bus.transport("redis") if bus is not None else None
    kafka = bus.transport("kafka") if bus is not None else None
    copilot = getattr(state, "copilot", None)

    return [
        ComponentStatus(name="API", state=ComponentState.HEALTHY, detail="Serving requests"),
        cv_pipeline
        or ComponentStatus(
            name="CV Pipeline", state=ComponentState.NOT_CONFIGURED, detail="No cameras added yet"
        ),
        checked(
            "Database", settings.database_url, db_problem,
            f"PostgreSQL · {history.written} events written" if history is not None else "PostgreSQL",
        ),
        checked(
            "Redis", settings.redis_url, redis[0].check() if redis else "Redis client not created",
            f"Redis Streams · {redis[1].sent} events sent" if redis else "",
        ),
        checked(
            "Kafka", settings.kafka_bootstrap_servers,
            kafka[0].check() if kafka else "Kafka client not created (uv sync --extra kafka)",
            f"Kafka · {kafka[1].sent} events sent" if kafka else "",
        ),
        copilot.status() if copilot is not None else ComponentStatus(
            name="AI Assistant", state=ComponentState.NOT_CONFIGURED, detail="Not started"
        ),
    ]  # fmt: skip


def is_ready(components: list[ComponentStatus]) -> bool:
    """Ready when nothing that is configured is down. Not-yet-configured components do not block."""
    return all(c.state != ComponentState.DOWN for c in components)
