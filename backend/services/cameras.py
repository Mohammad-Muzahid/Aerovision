"""The camera registry: which cameras exist, their pipelines, and where they are remembered between restarts.

Cameras are kept in a small JSON file (``AEROVISION_CAMERA_STORE``). PostgreSQL replaces it in Phase 6.
"""

from __future__ import annotations

import builtins
import json
import logging
import secrets
import threading
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from backend.config.settings import Settings
from backend.core.files import load_or_quarantine
from backend.schemas.health import ComponentState, ComponentStatus
from backend.services.floor_layout import FloorLayout, default_layout
from cv.analytics.zones import MIN_POINTS, Zone, ZoneAnalyzer, ZoneKind, ZoneStats
from cv.calibration.homography import Calibration, coverage
from cv.calibration.homography import solve as solve_calibration
from cv.detection.yolo import Detector
from cv.reid.registry import IdentityRegistry
from cv.reid.service import Embedder, ReidService
from cv.reid.transitions import TransitionGraph
from cv.spatial.floor import FloorMap
from video.pipelines.camera import CameraPipeline, CameraState
from video.sources.base import SourceKind, SourceSpec, VideoSource

log = logging.getLogger("aerovision.cameras")

SourceFactory = Callable[[SourceSpec], VideoSource]
DetectorFactory = Callable[[], Detector]


class CameraLimitError(RuntimeError):
    pass


class CameraNotFoundError(KeyError):
    pass


class ZoneNotFoundError(KeyError):
    pass


class ZoneError(ValueError):
    pass


@dataclass
class CameraRecord:
    id: str
    name: str
    kind: SourceKind
    target: str
    enabled: bool
    created_at: str
    mirror: bool = False  # flip left-right as the frame arrives (front cameras show a mirror image)

    @property
    def spec(self) -> SourceSpec:
        return SourceSpec(self.kind, self.target)


def default_source_factory(spec: SourceSpec) -> VideoSource:
    from video.sources.opencv_source import OpenCVSource  # noqa: PLC0415  needs OpenCV (cv extra)

    return OpenCVSource(spec)


def yolo_detector_factory(settings: Settings) -> DetectorFactory:
    def make() -> Detector:
        from cv.detection.types import LUGGAGE_CLASSES  # noqa: PLC0415
        from cv.detection.yolo import YoloTracker  # noqa: PLC0415  needs Ultralytics (cv extra)
        from inference.base.device import resolve_torch_device  # noqa: PLC0415

        device = resolve_torch_device(settings.inference_backend.value)
        return YoloTracker(
            settings.model_weights,
            device=device,
            confidence=settings.detection_confidence,
            image_size=settings.detection_image_size,
            class_confidence={c: settings.luggage_confidence for c in LUGGAGE_CLASSES},
        )

    return make


def osnet_factory(settings: Settings) -> Callable[[], Embedder]:
    def make() -> Embedder:
        from cv.reid.osnet import OsnetEmbedder  # noqa: PLC0415  needs the cv extra
        from inference.base.device import resolve_torch_device  # noqa: PLC0415

        weights = Path(settings.reid_weights)
        if not weights.is_file():
            raise FileNotFoundError(f"{weights} not found; run `make models` to download it")
        return OsnetEmbedder(weights, resolve_torch_device(settings.inference_backend.value))

    return make


class CameraManager:
    def __init__(
        self,
        settings: Settings,
        source_factory: SourceFactory = default_source_factory,
        detector_factory: DetectorFactory | None = None,
        embedder_factory: Callable[[], Embedder] | None = None,
    ) -> None:
        self.floor = FloorMap()
        self._calibration_store = self._settings_path(
            settings.calibration_store, settings, "calibration.json"
        )
        self.reid: ReidService | None = None
        self.transitions = TransitionGraph()  # least walking time between calibrated cameras (Re-ID)
        if settings.reid_enabled:
            self.reid = ReidService(
                embedder_factory or osnet_factory(settings),
                IdentityRegistry(
                    settings.reid_threshold,
                    settings.reid_ttl_seconds,
                    settings.reid_threshold_low,
                    self.transitions,
                ),
            )
        self._settings = settings
        self._store = Path(settings.camera_store)
        self._source_factory = source_factory
        self._detector_factory = detector_factory or yolo_detector_factory(settings)
        self._lock = threading.RLock()
        self._records: dict[str, CameraRecord] = {}
        self._pipelines: dict[str, CameraPipeline] = {}
        self._zone_store = (
            Path(settings.zone_store) if settings.zone_store else self._store.with_name("zones.json")
        )
        self._zones: dict[str, Zone] = {}
        self._layout_store = self._store.with_name("floor_layout.json")
        self.layout = default_layout()
        self.floor.set_size(self.layout.size())
        self._analyzers: dict[str, ZoneAnalyzer] = {}  # per camera; outlives pipeline restarts

    # ── lifecycle ────────────────────────────────────────────────────────────────────────────────────
    def load(self) -> None:
        if self.reid is not None:
            self.reid.start()
        self._load_zones()
        self._load_calibrations()
        self._set_layout(load_or_quarantine(self._layout_store, FloorLayout.model_validate, self.layout))
        no_records: builtins.list[CameraRecord] = []
        records = load_or_quarantine(
            self._store,
            lambda rows: [CameraRecord(**{**r, "kind": SourceKind(r["kind"])}) for r in rows],
            no_records,
        )
        with self._lock:
            for r in records:
                self._records[r.id] = r
                if r.enabled and self._settings.autostart_cameras:
                    self._start_pipeline(r)

    def shutdown(self, timeout: float = 5.0) -> None:
        """Signals every camera, then waits: one timeout in total, not one per camera."""
        with self._lock:
            pipelines = list(self._pipelines.values())
            self._pipelines.clear()
        for p in pipelines:
            p.stop(wait=False)
        for p in pipelines:
            if not p.join(timeout=timeout):
                log.warning("camera did not stop in time", extra={"camera": p.camera_id})
        if self.reid is not None:
            self.reid.stop()

    # ── registry ─────────────────────────────────────────────────────────────────────────────────────
    def add(self, name: str, spec: SourceSpec) -> CameraRecord:
        spec = spec.validated()  # raises SourceError
        with self._lock:
            if len(self._records) >= self._settings.max_cameras:
                raise CameraLimitError(
                    f"At most {self._settings.max_cameras} cameras (AEROVISION_MAX_CAMERAS)"
                )
            record = CameraRecord(
                id=f"cam-{secrets.token_hex(3)}",
                name=name.strip(),
                kind=spec.kind,
                target=spec.target,
                enabled=True,
                created_at=datetime.now(UTC).isoformat(timespec="seconds"),
            )
            self._records[record.id] = record
            self._save()
            self._start_pipeline(record)
        log.info("camera added", extra={"camera": record.id, "kind": record.kind.value})
        return record

    def remove(self, camera_id: str) -> None:
        with self._lock:
            self._get(camera_id)
            del self._records[camera_id]
            pipeline = self._pipelines.pop(camera_id, None)
            self._save()
            self._zones = {k: z for k, z in self._zones.items() if z.camera_id != camera_id}
            self._analyzers.pop(camera_id, None)
            self._save_zones()
            if self.floor.calibration(camera_id) is not None:
                self.floor.remove_calibration(camera_id)
                self._save_calibrations()
            if any(c.camera_id == camera_id for c in self.layout.cameras):
                pins = [c for c in self.layout.cameras if c.camera_id != camera_id]
                self._save_layout(self.layout.model_copy(update={"cameras": pins}))
        if pipeline:
            pipeline.stop(wait=False)
        if self.reid is not None:
            self.reid.forget_camera(camera_id)

    def restart_live(self) -> None:
        """Restarts every running camera so a new detector setting takes effect (runs in the background)."""
        with self._lock:
            running = list(self._pipelines.items())
            for camera_id, _ in running:
                del self._pipelines[camera_id]

        def restart() -> None:
            for _, p in running:
                p.stop(wait=False)
            for _, p in running:
                p.join(timeout=5.0)
            with self._lock:
                for camera_id, _ in running:
                    record = self._records.get(camera_id)
                    if record is not None and record.enabled:
                        self._start_pipeline(record)

        threading.Thread(target=restart, name="restart-cameras", daemon=True).start()

    def set_enabled(self, camera_id: str, enabled: bool) -> CameraRecord:
        with self._lock:
            record = self._get(camera_id)
            record.enabled = enabled
            self._save()
            if enabled:
                self._start_pipeline(record)
                return record
            pipeline = self._pipelines.pop(camera_id, None)
        if pipeline:
            pipeline.stop(wait=False)
        if self.reid is not None:
            self.reid.forget_camera(camera_id)
        return record

    def set_mirror(self, camera_id: str, mirror: bool) -> CameraRecord:
        """Flips the camera's image left-right from the next frame on; no restart. Tracks start over because
        every position moves; zones and calibration are in image coordinates, so they need redrawing."""
        with self._lock:
            record = self._get(camera_id)
            if record.mirror == mirror:
                return record
            record.mirror = mirror
            self._save()
            pipeline = self._pipelines.get(camera_id)
        if pipeline is not None:
            pipeline.reset_tracks()
        return record

    def list(self) -> list[tuple[CameraRecord, CameraPipeline | None]]:
        with self._lock:
            return [(r, self._pipelines.get(r.id)) for r in self._records.values()]

    def get(self, camera_id: str) -> tuple[CameraRecord, CameraPipeline | None]:
        with self._lock:
            return self._get(camera_id), self._pipelines.get(camera_id)

    def health(self) -> ComponentStatus:
        cams = self.list()
        if not cams:
            return ComponentStatus(
                name="CV Pipeline", state=ComponentState.NOT_CONFIGURED, detail="No cameras added yet"
            )
        running = [p for _, p in cams if p is not None]
        live = sum(1 for p in running if p.stats().state is CameraState.LIVE)
        if running and live == len(running):
            return ComponentStatus(
                name="CV Pipeline", state=ComponentState.HEALTHY, detail=f"{live} of {len(cams)} cameras live"
            )
        if not running:
            detail = f"All {len(cams)} cameras are switched off"
        else:
            detail = f"{live} of {len(running)} running cameras live"
        return ComponentStatus(name="CV Pipeline", state=ComponentState.DEGRADED, detail=detail)

    # ── zones ────────────────────────────────────────────────────────────────────────────────────────
    def zones(self) -> builtins.list[tuple[Zone, ZoneStats | None]]:
        with self._lock:
            out = []
            for z in self._zones.values():
                analyzer = self._analyzers.get(z.camera_id)
                pipeline = self._pipelines.get(z.camera_id)
                live = pipeline is not None and pipeline.stats().state is CameraState.LIVE
                stats = analyzer.snapshot().get(z.id) if analyzer and live else None
                out.append((z, stats))
            return out

    def save_zone(
        self,
        camera_id: str,
        name: str,
        kind: ZoneKind,
        points: Sequence[tuple[float, float]],
        capacity: int | None,
        zone_id: str | None = None,
    ) -> Zone:
        if len(points) < MIN_POINTS:
            raise ZoneError("A zone needs at least three points")
        if any(not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0) for x, y in points):
            raise ZoneError("Zone points must lie inside the image (0 to 1)")
        with self._lock:
            self._get(camera_id)
            if zone_id is not None and zone_id not in self._zones:
                raise ZoneNotFoundError(zone_id)
            zone = Zone(
                id=zone_id or f"zone-{secrets.token_hex(3)}",
                camera_id=camera_id,
                name=name.strip(),
                kind=kind,
                points=tuple((round(x, 4), round(y, 4)) for x, y in points),
                capacity=capacity,
            )
            self._zones[zone.id] = zone
            self._save_zones()
            self._push_zones(camera_id)
            return zone

    def delete_zone(self, zone_id: str) -> None:
        with self._lock:
            zone = self._zones.pop(zone_id, None)
            if zone is None:
                raise ZoneNotFoundError(zone_id)
            self._save_zones()
            self._push_zones(zone.camera_id)

    # ── internals (caller holds the lock) ───────────────────────────────────────────────────────────
    # ── calibration (Phase 4) ────────────────────────────────────────────────────────────────────────
    def save_calibration(
        self,
        camera_id: str,
        image_points: builtins.list[tuple[float, float]],
        floor_points: builtins.list[tuple[float, float]],
    ) -> Calibration:
        with self._lock:
            self._get(camera_id)
            cal = solve_calibration(camera_id, image_points, floor_points)
            self.floor.set_calibration(cal)
            self._save_calibrations()
            return cal

    def delete_calibration(self, camera_id: str) -> None:
        with self._lock:
            if self.floor.calibration(camera_id) is None:
                raise CameraNotFoundError(camera_id)
            self.floor.remove_calibration(camera_id)
            self._save_calibrations()

    # ── floor plan: rooms, drawn walls, camera positions ────────────────────────────────────────────────
    def save_layout(self, layout: FloorLayout, shift: tuple[float, float] = (0.0, 0.0)) -> FloorLayout:
        """Saves the floor plan. ``shift`` is how far the whole floor moved (a room added on the left or
        behind): calibrated floor points move with it, so cameras keep mapping to the same spots."""
        with self._lock:
            dx, dy = shift
            if dx or dy:
                for cal in self.floor.calibrations():
                    moved = [(x + dx, y + dy) for x, y in cal.floor_points]
                    self.floor.set_calibration(solve_calibration(cal.camera_id, cal.image_points, moved))
                self._save_calibrations()
            self._save_layout(layout)
            return self.layout

    def seed_layout(self, width: float, depth: float) -> None:
        """One room of this size, unless a floor plan is already saved (older versions kept one room size)."""
        with self._lock:
            if not self._layout_store.is_file():
                self._save_layout(default_layout(width, depth))

    def _set_layout(self, layout: FloorLayout) -> None:
        self.layout = layout
        self.floor.set_size(layout.size())

    def _save_layout(self, layout: FloorLayout) -> None:
        self._set_layout(layout)
        _write_json(self._layout_store, layout.model_dump())

    def _load_calibrations(self) -> None:
        def parse(rows: list[dict[str, Any]]) -> list[Calibration]:
            return [
                Calibration(
                    r["camera_id"],
                    [(float(p[0]), float(p[1])) for p in r["image_points"]],
                    [(float(p[0]), float(p[1])) for p in r["floor_points"]],
                    r["homography"],
                    float(r["error_m"]),
                )
                for r in rows
            ]

        no_cals: builtins.list[Calibration] = []
        for cal in load_or_quarantine(self._calibration_store, parse, no_cals):
            self.floor.set_calibration(cal)
        self._sync_transitions()

    def _sync_transitions(self) -> None:
        self.transitions.rebuild({c.camera_id: coverage(c) for c in self.floor.calibrations()})

    def _save_calibrations(self) -> None:
        _write_json(self._calibration_store, [asdict(c) for c in self.floor.calibrations()])
        self._sync_transitions()

    @staticmethod
    def _settings_path(value: str, settings: Settings, default_name: str) -> Path:
        return Path(value) if value else Path(settings.camera_store).with_name(default_name)

    def _get(self, camera_id: str) -> CameraRecord:
        try:
            return self._records[camera_id]
        except KeyError:
            raise CameraNotFoundError(camera_id) from None

    def _start_pipeline(self, record: CameraRecord) -> None:
        if record.id in self._pipelines:
            return
        pipeline = CameraPipeline(
            record.id,
            record.spec,
            self._source_factory,
            self._detector_factory,
            max_width=self._settings.frame_max_width,
            zones=self._analyzer(record.id),
            reid=self.reid,
            floor=self.floor,
            privacy=lambda: self._settings.privacy_blur,
            mirror=lambda: record.mirror,
        )
        self._pipelines[record.id] = pipeline
        pipeline.start()

    def _analyzer(self, camera_id: str) -> ZoneAnalyzer:
        if camera_id not in self._analyzers:
            self._analyzers[camera_id] = ZoneAnalyzer()
            self._push_zones(camera_id)
        return self._analyzers[camera_id]

    def _push_zones(self, camera_id: str) -> None:
        analyzer = self._analyzers.get(camera_id)
        if analyzer is not None:
            analyzer.set_zones([z for z in self._zones.values() if z.camera_id == camera_id])

    def _load_zones(self) -> None:
        def parse(rows: list[dict[str, Any]]) -> list[Zone]:
            return [
                Zone(
                    id=r["id"],
                    camera_id=r["camera_id"],
                    name=r["name"],
                    kind=ZoneKind(r["kind"]),
                    points=tuple((float(x), float(y)) for x, y in r["points"]),
                    capacity=r.get("capacity"),
                )
                for r in rows
            ]

        no_zones: builtins.list[Zone] = []
        zones = load_or_quarantine(self._zone_store, parse, no_zones)
        with self._lock:
            self._zones = {z.id: z for z in zones}

    def _save_zones(self) -> None:
        rows = [
            {
                "id": z.id,
                "camera_id": z.camera_id,
                "name": z.name,
                "kind": z.kind.value,
                "points": [list(p) for p in z.points],
                "capacity": z.capacity,
            }
            for z in self._zones.values()
        ]
        _write_json(self._zone_store, rows)

    def _save(self) -> None:
        rows = [{**asdict(r), "kind": r.kind.value} for r in self._records.values()]
        _write_json(self._store, rows)


def _write_json(path: Path, rows: object) -> None:
    """Atomic write, readable only by the owner (camera URLs may contain a password)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, indent=2))
    tmp.chmod(0o600)
    tmp.replace(path)
