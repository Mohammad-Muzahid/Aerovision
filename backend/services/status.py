"""Reports the real state of every platform component. Components that a later phase introduces are
reported as ``not_configured`` with that phase, never as healthy."""

from backend.config.settings import Settings
from backend.schemas.health import ComponentState, ComponentStatus


def component_statuses(
    settings: Settings, cv_pipeline: ComponentStatus | None = None
) -> list[ComponentStatus]:
    """``cv_pipeline`` comes from the camera manager; without one, no camera has been added."""

    def planned(name: str, configured: str, phase: str) -> ComponentStatus:
        if not configured:
            return ComponentStatus(
                name=name, state=ComponentState.NOT_CONFIGURED, detail="Not configured yet", phase=phase
            )
        # a connection check replaces this when the client is added in that phase
        return ComponentStatus(
            name=name,
            state=ComponentState.DEGRADED,
            detail="Configured, connectivity check not implemented yet",
            phase=phase,
        )

    return [
        ComponentStatus(name="API", state=ComponentState.HEALTHY, detail="Serving requests"),
        cv_pipeline
        or ComponentStatus(
            name="CV Pipeline", state=ComponentState.NOT_CONFIGURED, detail="No cameras added yet"
        ),
        planned("Database", settings.database_url, "Phase 6"),
        planned("Redis", settings.redis_url, "Phase 6"),
        planned("Kafka", settings.kafka_bootstrap_servers, "Phase 6"),
        ComponentStatus(
            name="AI Agent",
            state=ComponentState.NOT_CONFIGURED,
            detail="Operations copilot not built yet",
            phase="Phase 7",
        ),
    ]


def is_ready(components: list[ComponentStatus]) -> bool:
    """Ready when nothing that is configured is down. Not-yet-configured components do not block."""
    return all(c.state != ComponentState.DOWN for c in components)
