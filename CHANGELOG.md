# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.5.0] — 2026-11-24 — Phase 4: Calibration and 3D Spatial View

### Added
- Ground-plane calibration per camera: click 4+ matching points on the camera's still image and on the terminal
  map; the API fits an image-to-floor homography and reports its mean error (`PUT/GET/DELETE /api/v1/calibration`).
  Stored in `data/calibration.json` (owner-only).
- Live floor positions (metres) of people seen by calibrated cameras, one dot per Re-ID identity across cameras,
  15 s trails and a 4 m density grid over 5 minutes (`GET /api/v1/spatial`).
- 3D Spatial View page (Three.js via @react-three/fiber): the simulated terminal, camera coverage, people,
  trails and density; 3D and top views. The Command Centre map shows the same live data in 2D.

## [0.4.0] — 2026-11-24 — Phase 3: Cross-camera Re-ID

### Added
- OSNet x1.0 (MSMT17) appearance embeddings for person tracks, sampled and embedded on a background worker.
- Global anonymous identities ("P12") linking tracks across cameras, with handovers and mean time between
  cameras. In memory only; forgotten 30 minutes after last seen.
- `GET /api/v1/reid`; Re-ID Intelligence page; global IDs on the video overlay and in the tracks table;
  "unique after Re-ID" on the Command Centre.
- `make models` downloads YOLO26s and OSNet.
- Settings: `AEROVISION_REID_ENABLED`, `_WEIGHTS`, `_THRESHOLD` (0.6), `_TTL_SECONDS` (1800).

### Changed
- One shared lock for all model calls (`inference/base/lock.py`).

## [0.3.1] — 2026-11-24 — Better luggage detection, live KPI tiles

### Changed
- Default detector is YOLO26s at 960 px input (was YOLO26n at 640). Measured on this Mac (MPS), on COCO128 for
  the four airport classes (a small sample of training images, so a comparison only, not an accuracy claim):
  handbag recall 0.00 → 0.42, backpack 0.33 → 0.50, person 0.67 → 0.83. Detect + track time per 1280×720 frame:
  median 13.9 ms → 18.4 ms.
- Luggage has its own confidence threshold (`AEROVISION_LUGGAGE_CONFIDENCE`, default 0.2; people stay at 0.35),
  and a tuned ByteTrack config (`cv/tracking/bytetrack_airport.yaml`) lets a track start at 0.2, so weaker bag
  detections are no longer dropped by the tracker.
- Command Centre: Busiest zone falls back to the zone with most people when no capacity is set; "Active
  incidents" becomes "Active alerts" and counts open alerts; the empty hints say what to do.

### Added
- `GET /api/v1/system/gpu`: whole-GPU utilisation and memory read from the OS (`ioreg` on macOS, `nvidia-smi`
  on NVIDIA), shown on the Command Centre GPU tile. Never estimated: unavailable shows a dash.

## [0.3.0] — 2026-11-24 — Phase 2: Zones, occupancy and alerts

### Added
- Zones drawn on a live camera's image (polygon, type, optional capacity), stored in `data/zones.json`
  next to the camera store (owner-only). Counted live per camera: occupancy, peak, entries, exits, average
  and longest stay, level (normal / busy at 80 % / over capacity). Briefly hidden people are not counted as
  leaving (1.5 s grace). Zones are drawn on the annotated stream.
- Monitor service: alerts for cameras offline for 10 s and zones over capacity for 5 s, cleared 5 s after
  the condition ends (no flapping); zone occupancy sampled every 5 s for one hour.
- API: `/api/v1/zones` (list, add, edit, delete), `/api/v1/alerts`, `/api/v1/analytics/occupancy`.
- Capture timestamps on every frame: per-camera capture-to-screen delay, and how far apart the cameras'
  newest frames were captured.
- Dashboard: zone drawing and zone list on Computer Vision; Flight & Passenger Flow page with zone cards,
  an occupancy chart (validated colour palette, hover readout, table view) and alerts; Command Centre KPIs for
  the busiest zone, zones over capacity and capture-to-screen delay; live alerts panel.
- Tests: 66 Python, 16 dashboard.

### Fixed
- Switching a camera off hung the API (camera released from the wrong thread); stop is now immediate.
- Ctrl+C and reloads waited forever while a browser was watching a stream.
- A restarted camera showed the previous run's numbers; a frame finishing after "stop" could mark it live.

### Changed
- Global track IDs across cameras moved to Phase 3, where Re-ID provides them.
- The Command Centre terminal map is labelled as the planned layout; placing real cameras on it needs
  calibration (Phase 4).

## [0.2.0] — 2026-11-24 — Phase 1: Core computer vision

### Added
- Live detection and tracking: Ultralytics YOLO26n (COCO person, backpack, handbag, suitcase) with ByteTrack,
  running on Apple MPS (or CPU/CUDA through `AEROVISION_INFERENCE_BACKEND`).
- `VideoSource` interface with an OpenCV implementation for this computer's camera (AVFoundation), network
  streams such as Android phones running IP Webcam or DroidCam (MJPEG/RTSP), and looping video files.
- Per-camera pipeline: a capture thread that keeps only the newest frame (no backlog), a processing thread,
  automatic reconnect with back-off, track trails, and measured timings for every stage.
- Camera API: add, list, switch on/off, remove, snapshot, and an annotated MJPEG live stream. Cameras are
  remembered in `data/cameras.json` (git-ignored, owner-only file mode, passwords masked in responses).
- Dashboard: Live Cameras wall with an Add Camera dialog (computer camera, Android phone, video file) and a
  Computer Vision page with stage timings, stream facts and the objects tracked now. Command Centre KPIs for
  cameras, people in view, frame processing time and pipeline FPS now show live values.
- Readiness reports the CV pipeline from the cameras' real state.
- Tests: 47 Python, 11 dashboard.

### Changed
- Licence is now AGPL-3.0 (was MIT), because Ultralytics YOLO is AGPL-3.0.
- `opencv-python` replaces `opencv-python-headless` (Ultralytics depends on the full build; both together
  conflict). NumPy moved to the core dependencies.
- Multi-camera support was pulled forward from Phase 2 so the two Android phones can be used now. Cross-camera
  identity, synchronisation and zones stay in Phases 2–3.

## [0.1.0] — 2026-11-24 — Phase 0: Foundation

### Added
- Project structure for the API, computer vision, inference, video, AI, streaming, services, infrastructure,
  tests, scripts, data, models and documentation, each folder with a README.
- Python 3.12 environment managed by uv (`pyproject.toml`, `uv.lock`); optional `cv` extra with PyTorch,
  torchvision, OpenCV and NumPy. PyTorch MPS verified on Apple M5 Pro.
- FastAPI service: `/health`, `/ready`, `/metrics` (Prometheus), `/api/v1/system/status`,
  `/api/v1/system/hardware`; typed settings from environment variables; JSON structured logs; request IDs;
  security headers; request count and latency metrics.
- `InferenceBackend` interface and real device detection (CPU, Apple MPS, CUDA).
- Dashboard shell (React 19, TypeScript, Vite, Material UI): navigation for all 13 sections, Command Centre with
  KPI cards, terminal map, platform status, alerts and compute panels, System Health page. Only live data is
  shown; values a later phase provides are marked with that phase.
- Tests: 14 Python (pytest), 5 dashboard (Vitest + Testing Library). Linting: ruff, mypy (strict), oxlint, tsc.
- Docker Compose for PostgreSQL, Redis and Kafka; Dockerfiles for the API and dashboard; CI workflow;
  pre-commit hooks.
- Documentation: architecture, computer vision, GPU (MPS, CUDA, TensorRT, DeepStream), operations and security.

### Decisions
- `cv/3d` is named `cv/multiview`: a Python package name cannot start with a digit.
- `benchmarks/results/` added so measured results have one obvious home.
- Dashboard linting uses oxlint (Vite's current default) instead of ESLint: same rule families, much faster.
