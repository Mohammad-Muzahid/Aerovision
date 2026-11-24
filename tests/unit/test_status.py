from backend.config.settings import Settings
from backend.schemas.health import ComponentState, ComponentStatus
from backend.services.status import component_statuses, is_ready


def test_configured_component_without_a_client_is_down_not_healthy():
    settings = Settings(redis_url="redis://localhost:6379", _env_file=None)  # type: ignore[call-arg]
    comps = {c.name: c for c in component_statuses(settings)}  # no app state: nothing was checked
    assert comps["Redis"].state is ComponentState.DOWN


def test_a_down_component_makes_the_service_not_ready():
    comps = [ComponentStatus(name="Kafka", state=ComponentState.DOWN, detail="unreachable")]
    assert is_ready(comps) is False
