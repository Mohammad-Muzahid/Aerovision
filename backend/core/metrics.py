"""Platform metrics for Prometheus, read from the running services at scrape time.

The HTTP counters live in the process-wide registry (``backend.core.middleware``). These gauges are built
fresh on every scrape from ``app.state``, so several apps in one process (tests) never collide and nothing
is kept that the services do not already know. Names are what ``infrastructure/monitoring`` queries.
"""

from __future__ import annotations

import time
from collections import Counter
from collections.abc import Iterator
from typing import Any

from prometheus_client import CollectorRegistry, generate_latest
from prometheus_client.core import GaugeMetricFamily
from prometheus_client.registry import Collector


class _Platform(Collector):
    def __init__(self, state: Any) -> None:
        self._state = state

    def collect(self) -> Iterator[GaugeMetricFamily]:
        s = self._state
        states = GaugeMetricFamily("aerovision_cameras", "Cameras by state", labels=["state"])
        fps = GaugeMetricFamily(
            "aerovision_camera_processed_fps", "Frames processed per second", labels=["camera"]
        )
        infer = GaugeMetricFamily(
            "aerovision_camera_inference_ms", "Detector inference time", labels=["camera"]
        )
        dropped = GaugeMetricFamily(
            "aerovision_camera_dropped_frames", "Frames dropped since start", labels=["camera"]
        )
        by_state: Counter[str] = Counter()
        for record, pipeline in s.cameras.list():
            stats = pipeline.stats() if pipeline is not None else None
            by_state[str(stats.state.value) if stats else "stopped"] += 1
            if stats is None:
                continue
            if stats.processed_fps is not None:
                fps.add_metric([record.id], stats.processed_fps)
            if stats.stage_ms.get("inference") is not None:
                infer.add_metric([record.id], float(stats.stage_ms["inference"] or 0.0))
            dropped.add_metric([record.id], stats.dropped_frames)
        for name, n in by_state.items():
            states.add_metric([name], n)
        yield from (states, fps, infer, dropped)

        alerts = GaugeMetricFamily("aerovision_alerts_active", "Active alerts", labels=["severity"])
        active, _ = s.monitor.alerts()
        for sev, n in Counter(str(a.severity.value) for a in active).items():
            alerts.add_metric([sev], n)
        yield alerts

        reid = s.cameras.reid
        if reid is not None:
            snap = reid.registry.snapshot(time.time())
            yield GaugeMetricFamily(
                "aerovision_reid_active_people",
                "People with a Re-ID identity in view",
                value=snap.active_people,
            )
            yield GaugeMetricFamily(
                "aerovision_reid_pending_tracks", "Re-ID candidates waiting", value=snap.pending_tracks
            )

        uplink = getattr(s, "uplink", None)
        if uplink is not None:
            u = uplink.status()
            yield GaugeMetricFamily(
                "aerovision_edge_uplink_connected",
                "1 when the site answered last time",
                value=int(u.connected),
            )
            yield GaugeMetricFamily(
                "aerovision_edge_uplink_backlog", "Events waiting to be sent to the site", value=u.backlog
            )
            yield GaugeMetricFamily(
                "aerovision_edge_uplink_dropped",
                "Events dropped because the outbox was full",
                value=u.dropped,
            )
        site = getattr(s, "edge", None)
        if site is not None and site.enabled:
            seen = GaugeMetricFamily(
                "aerovision_edge_node_last_seen_seconds",
                "Seconds since a node last delivered",
                labels=["node"],
            )
            for n in site.nodes():
                if n.last_seen is not None:
                    seen.add_metric([n.node], max(0.0, time.time() - n.last_seen))
            yield seen


def platform_metrics(state: Any) -> bytes:
    registry = CollectorRegistry(auto_describe=False)
    registry.register(_Platform(state))
    return generate_latest(registry)
