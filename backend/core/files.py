"""Reading the JSON files in ``data/`` safely (Phase 10 hardening).

A damaged file (bad JSON, wrong shape) must neither stop the platform nor be silently overwritten by the
next save. ``load_or_quarantine`` moves it aside as ``<name>.corrupt-<UTC time>`` (kept for inspection),
logs an error, and returns the default. Files whose loss would weaken security (users) are not handled
here: they fail closed.
"""

from __future__ import annotations

import json
import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

log = logging.getLogger("aerovision.files")


def load_or_quarantine[T](path: Path, parse: Callable[[Any], T], default: T) -> T:
    if not path.is_file():
        return default
    try:
        return parse(json.loads(path.read_text()))
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        moved = path.with_name(f"{path.name}.corrupt-{stamp}")
        try:
            path.rename(moved)
        except OSError:
            moved = path
        log.error(
            "data file unreadable; moved aside and started empty",
            extra={"path": str(path), "moved_to": str(moved), "error": f"{type(exc).__name__}: {exc}"},
        )
        return default
