"""History from PostgreSQL: occupancy trends, busiest hours, alerts per day and camera-to-camera flow."""

from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from backend.config.settings import Settings, get_settings

router = APIRouter(prefix="/analytics", tags=["analytics"])


def _jsonable(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out = []
    for r in rows:
        row = {}
        for k, value in r.items():
            if isinstance(value, datetime) or hasattr(value, "isoformat"):
                row[k] = value.isoformat()
            elif value is not None and not isinstance(value, (int, float, str)):
                row[k] = float(value)  # Decimal from avg()
            else:
                row[k] = value
        out.append(row)
    return out


@router.get("/history")
def history(
    request: Request,
    days: int = Query(7, ge=1, le=90),
    bucket: str = Query("hour", pattern="^(minute|hour|day)$"),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> dict[str, Any]:
    store = request.app.state.history
    if store is None:
        return {
            "available": False,
            "reason": "No database configured (AEROVISION_DATABASE_URL). Run `make db`.",
        }
    if request.app.state.history_error or (problem := store.check()):
        return {"available": False, "reason": request.app.state.history_error or problem}
    since = datetime.now(UTC) - timedelta(days=days)
    tz = settings.timezone
    return {
        "available": True,
        "timezone": tz,
        "days": days,
        "bucket": bucket,
        "series": _jsonable(store.occupancy_series(since, bucket)),
        "hour_of_day": _jsonable(store.hour_of_day(since, tz)),
        "alerts_per_day": _jsonable(store.alerts_per_day(since, tz)),
        "handovers": _jsonable(store.handover_totals(since)),
        "stored": store.counts(),
        # zones that still exist: history keeps deleted ones, the page hides them unless asked
        "current_zones": [z.id for z, _ in request.app.state.cameras.zones()],
    }
