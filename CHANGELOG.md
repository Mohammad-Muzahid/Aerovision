# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- AI Assistant conversations are saved (per user, `data/conversations.db`): a list beside the chat to reopen,
  continue or delete them; a continued chat gives the assistant its last 20 messages as memory.

### Changed
- AI Assistant answers no longer show source chips; only the model and time.
- The "AI Copilot" page is now "AI Assistant" (menu, page title, settings, status, docs); its address moves from `/copilot` to `/assistant`.
- 3D Spatial View toggle reads "Floor plan" and "3D scan" (no A/B prefixes).

### Added (the items that were design only)
- **Multi-view triangulation** (`cv/multiview/geometry.py`): each camera's pose (focal length, position, mount height) is recovered from its floor calibration; heads of the same Re-ID identity seen by 2+ calibrated cameras are triangulated (DLT, reprojection and height checks). Floor positions weight each camera by its calibration error, ignore a camera whose view cuts off the feet, and fall back to the triangulated head. 3D Spatial View shows each camera's estimated mount height and each person's height.
- **Re-ID two thresholds and camera transition graph**: candidates between the candidate and link thresholds wait for 8 images before a decision; ambiguous matches start a new identity; a match the person could not have walked to in the time (gap between calibrated cameras at 3 m/s) is refused. Settings has the candidate threshold; Re-ID Intelligence shows walking times, waiting tracks and refusals.
- **Vehicles** (COCO car, bus, truck) in the default model, and **trolleys and wheelchairs** with the optional YOLOE model (`make models-extended`), zero-shot and documented as unmeasured.
- **Kubernetes, monitoring, CI/CD**: Kustomize site and edge overlays (restricted pod security, network policies, Linkerd for in-cluster mTLS), Prometheus config with 9 alert rules, a Grafana dashboard, platform gauges on `/metrics` (scrapable with `AEROVISION_METRICS_TOKEN`), a CI job validating manifests, rules and image builds, and a tag-triggered release workflow. The dashboard image now runs unprivileged on port 8080.
- **Edge-cloud split**: an edge node forwards its events to a site through a disk-backed outbox that survives outages; the site deduplicates, keeps event times, and feeds history and incidents. **Mutual TLS** for that link with a private CA (`scripts/mtls.sh`). System Health → Edge link.

### Added (3D Spatial View: floor plan editor)
- **A · Floor plan** replaces the simulated terminal and the single room size. Draw your own floor:
  - **Add room**: name, width and depth, placed against the right, left, front or back of another room and lined up with it. Rooms may share a wall but not overlap. A room on the left or behind moves the whole floor right or down, and saved calibrations move with it, so cameras keep mapping to the same spots.
  - **Pencil**: click where a wall starts and where it ends; keep clicking to chain walls, Esc or double-click to stop. Points snap to 10 cm, to room corners and wall ends, and to straight lines within 8°.
  - **Place a camera**: click where it is mounted. Within 0.75 m of a wall it snaps onto the wall, facing into the room; turn it in 15° steps or remove it. Placed cameras show at that spot on every map and in 3D, even before calibration.
  - **Door**: click on a wall for a 0.9 m door, or press on a wall and drag along it for any width (ends land on 5 cm). Works on room sides and drawn walls; the plan shows the opening and the door swing.
  - Select a room, wall, door or camera to rename, resize or remove it; Undo, Discard and Save floor plan.
- The floor plan is saved to `data/floor_layout.json` (`GET`/`PUT /api/v1/spatial/layout`, saving is admin only). A room size saved by 1.0.1 becomes Room 1.
- The 3D view builds every room side as a see-through wall (a side two rooms share is built once) along with the walls you drew, leaves an opening at each door with the wall continuing above it, and paints room names on the floor.

### Changed
- A placed camera sits against its wall on the side it faces (2D maps), and in 3D it is a small camera model fixed to the wall (plate, arm, body tilted down, coloured by status) instead of a screen-facing icon, so walls hide it from behind. Its name floats just above it.
- New logo and browser icon: an aircraft inside a camera tracking ring, in the original navy and sky blue.
- Analytics: with only one hour (or day) of samples, the chart says so instead of "one every 0 s".
- Analytics shows only zones that still exist (a deleted zone's history stays in the database until the retention period ends). `GET /analytics/history` now returns `current_zones`.
- Command Centre: one camera tile size (one to four across by screen width); the S/M/L size switch, the move up/down buttons and Reset layout are gone. Sections keep their show/hide toggle.

### Removed
- The simulated terminal (demo map, its zones and planned camera positions) and the `floor_plan`, `room_width` and `room_depth` settings.

### Fixed
- 3D view: labels created before the canvas had finished setting up stayed empty (a room name or a camera label could be missing).
- 3D view: in a small room, zooming in stopped 15 m from the centre; the limits now follow the floor's size.

## [1.0.1] — 2026-11-25

### Added (3D Spatial View: your room)
- 3D Spatial View offers three views: **Terminal (demo)**, **A · My room** and **B · 3D scan**.
- A · My room: enter the room's width and depth (2–60 m); the 3D view, the Command Centre map and the calibration map draw your room (1 m grid, walls in 3D, 0.5 m density squares) instead of the simulated terminal. Calibrate cameras on the room's floor.
- B · 3D scan: one camera still → a coloured 3D point cloud, estimated on this Mac by Depth Anything V2 Metric Indoor Small (Apache-2.0, `make depth`, ~100 MB). An estimate, not a measurement; nothing is stored; faces stay pixelated when that setting is on.
- `lap` is now a declared dependency (ultralytics installed it on first use, which `uv sync` removed).

### Added (AI brain)
- Settings → AI brain: choose the copilot's brain from a dropdown: Ollama (local), Claude Code, OpenAI Codex or Gemini CLI. "Sign in with your account" opens the provider's own sign-in page; a code the page shows can be pasted back. Each tool keeps its own login in `~/.aerovision/brains/<id>`, separate from the same tool used elsewhere; Disconnect clears only that folder. Admins only.
- A subscription brain answers with its own tools switched off, from the live figures AeroVision runs first (cited as usual). Camera images never go to it: scene review and runbook search stay on the local models.

### Changed
- The camera wall (live view, switch on/off, remove, add camera) now sits at the top of the Command Centre; the separate Live Cameras page is gone and `/cameras` redirects there.
- Maps show one icon per camera position: a calibrated camera takes over the nearest planned position, whose icon turns green, amber or red, instead of a second icon appearing beside it.

### Added
- Command Centre: every camera's live view at the top (click one to open it in Computer Vision); sections
  (live cameras, terminal overview, key figures, compute) can be moved up or down, hidden, and the camera tiles
  sized S/M/L; the layout is remembered in the browser, with a Reset layout button.
- Cameras on the Command Centre map and the 3D view are CCTV icons: green live, amber off or starting, red
  failed, grey for the planned positions of the simulated terminal. A calibrated camera's icon stands where the
  camera is, estimated from its floor coverage. Key figures now sit under the terminal map, beside status and
  alerts, instead of in a separate section.
- Calibrated cameras open in Computer Vision when clicked: on the Command Centre map, on the 3D view's camera
  labels and in the 3D page's calibration list. Planned CAM-01..08 markers say they are not real cameras.
- Mirror per camera (Settings > Cameras, or `PATCH /api/v1/cameras/{id}` with `{"mirror": true}`). Frames are
  flipped as they arrive, so detection, zones, Re-ID and the shown video agree; applies at once, tracks restart.
  Zones and calibration are in image coordinates: redraw them after changing it.

### Fixed
- A person whose feet are below the image (close-up, box cut off at the bottom) never counted in a zone.
  Such a person now counts by the centre of the visible body; people whose feet are visible still count
  by where they stand. Zone corners clicked within 4 % of an image edge also snap onto it.
- One person standing on a zone's edge counted as dozens of entries and exits. A person now leaves a zone
  only after being outside it, or out of view, for the grace period (1.5 s); the visit ends when they left.
- Face masking covered the top fifth of each person box, which missed the face when the box started above
  the head (close-up or seated people). A YOLO26n pose model now finds the face (nose, eyes, ears) and the
  mask is placed there; a person with no face found falls back to the old box-top mask. `make models`
  downloads the pose model. Measured cost: 25 ms per frame on MPS (Apple GPU), one 1588 x 1104 test frame.
- The API console printed every dashboard poll (several per second) twice. Successful reads now log at DEBUG
  and uvicorn's duplicate access log is off; changes, errors and calls slower than 1 s still log at INFO.

## [1.0.0] — 2026-11-24 — Phase 10: Hardening

### Added
- TLS: `make cert` (self-signed for localhost) and `make backend HTTPS=1`; HSTS over HTTPS; the session
  cookie is Secure over HTTPS. `infrastructure/nginx/aerovision.conf` for exposing the platform with TLS,
  CSP, request-rate limits and MJPEG-friendly proxying.
- Failure and recovery tests (`tests/failure/`): camera stream dying and returning, PostgreSQL outage, model
  server down, damaged data files, damaged users file, audit log across restarts.
- `make backup` / `make restore` (`scripts/`): data files plus a `pg_dump`; restore keeps the previous data.
  Drill measured at 1 s each on a small dataset.
- GitHub Actions workflow (`.github/workflows/ci.yml`) with PostgreSQL and Redis services: lint, types, tests,
  dashboard build. Not run yet: nothing has been pushed.

### Fixed
- A camera driver that raised an exception while reading ended that camera's capture thread for good; it now
  reports the error and reconnects.
- Damaged data files were overwritten by the next save; they are now moved aside first.

## [0.10.0] — 2026-11-24 — Phase 9: Incidents, security and privacy

### Added
- Sign-in with roles (viewer, operator, admin) for every API call and video stream. Users in
  `data/users.json` (scrypt hashes, owner-only); HMAC-signed session cookie (HttpOnly, SameSite=Strict,
  12 h). The first admin is created from the dashboard, only on this machine. Failed sign-ins are rate
  limited (5 per 5 minutes per user and address). The last admin cannot be removed or demoted.
- Audit log (`data/audit.log`, owner-only): every change with user, route and status, and every sign-in
  attempt. Request bodies are never logged.
- Incidents: open → acknowledged → resolved (root cause required) → closed, with owner, notes and timeline.
  Alerts open incidents automatically (one per source; repeats and clears go on its timeline); confirmed VLM
  findings and operators can open them too. Stored in `data/incidents.json`, published on the event bus.
- Privacy: heads pixelated in the live video and VLM stills (on by default); PostgreSQL history deleted after
  `history_retention_days` (30 by default) every hour.
- Security & Privacy page (admins): live checks, data inventory with file permissions, what is never
  stored, users and roles, audit log. Incidents page with queue, details and lifecycle actions.

## [0.9.0] — 2026-11-24 — Phase 8: Settings

### Added
- Settings page and `GET/PUT /api/v1/settings`: detection model, input size, people and luggage confidence,
  Re-ID link threshold, alert timings, time zone and local AI models, changed while the platform runs.
  Validated (model file must exist, IANA time zone, safe model names), applied at once, saved to
  `data/settings.json` (owner-only) and re-applied on start. Detection changes restart live cameras.
- Infrastructure, secrets and paths stay in `.env` and are shown read-only.

## [0.8.0] — 2026-11-24 — Phase 7: AI copilot, RAG and VLM (local)

### Added
- AI Copilot page: questions answered by a local model (qwen3:14b via Ollama) that may only state what
  read-only tools return (cameras, zones, alerts, Re-ID, floor, stored history, model performance) or what
  the runbooks say. Every answer lists its sources. At most 4 rounds of tool calls.
- RAG: `docs/**/*.md` split by heading and embedded with nomic-embed-text, cached in `data/rag_index.npz`.
  Five new runbooks in `docs/operations/runbooks/` (camera offline, zone over capacity, slow pipeline,
  Re-ID mismatch, calibration).
- VLM scene review: a camera still goes to qwen2.5vl:3b; summary and findings are stored as "needs review"
  and an operator confirms or dismisses them. Never raised as alerts automatically.
- `make ai` pulls the models; `make dev` starts Ollama if it is installed and not running.
- API: `/api/v1/ai/status`, `/ai/ask`, `/ai/vlm/{camera_id}`, `/ai/vlm`, `/ai/vlm/{id}/review`.

### Measured
- Copilot answers in 3.7 s (one tool call) and 5.4 s (runbook search) on the M5 Pro; VLM scene review 5.5 s.
- The 3B vision model is not reliable: on the sample stream it described a street scene as an airport
  terminal. That is why every finding needs review.

## [0.7.0] — 2026-11-24 — Phase 6: History, events and infrastructure

### Added
- PostgreSQL history (`backend/repositories/history.py`): alerts, zone occupancy samples, camera state
  changes and Re-ID handovers, written in batches off the video path. `make db` creates a local database
  and sets `AEROVISION_DATABASE_URL`. Cleared alerts survive restarts.
- Event bus (`streaming/events.py`): every event goes to in-process subscribers, Redis Streams
  (`AEROVISION_REDIS_URL`) and Kafka (`AEROVISION_KAFKA_BOOTSTRAP_SERVERS`, `uv sync --extra kafka`).
  A transport that fails is counted and logged and never blocks the pipeline.
- `GET /api/v1/analytics/history` and the Analytics page: people per zone over 24 h / 7 / 30 days,
  busiest hours (heat grid, local time `AEROVISION_TIMEZONE`), alerts per day, camera-to-camera handovers.
- System status now checks Database, Redis and Kafka live (healthy / down / not configured).
- docker-compose: API wired to PostgreSQL, Redis and Kafka, Kafka topics created by `kafka-topics`.

### Tested
- PostgreSQL 16 (local) and Redis 8 (local) with integration tests. Kafka and the Docker images were
  not run: neither Kafka nor Docker is installed on the development Mac.

## [0.6.0] — 2026-11-24 — Phase 5: Benchmarks and Model Performance

### Added
- `make benchmark` (`inference/benchmark/run.py`): YOLO26 n/s/m at 640 and 960 px on PyTorch MPS,
  PyTorch CPU, ONNX Runtime, Core ML and TensorRT; time per frame (median, p90), FPS and, with
  `--accuracy`, COCO128 AP50 for the four airport classes. Results in `benchmarks/results/`.
- First run on this Mac (Apple M5 Pro): YOLO26s at 960 px takes a median 10.9 ms on MPS, 60.1 ms on
  CPU and 58.2 ms on ONNX Runtime. Core ML export failed with coremltools 9.0 and torch 2.15 (recorded,
  not hidden). TensorRT skipped: no NVIDIA GPU.
- `GET /api/v1/models/current`, `/api/v1/models/benchmarks`; Model Performance page with live per-camera
  timings, latency bars and the full results table.
- `inference/tensorrt/backend.py`: TensorRT backend that explains why it cannot run without CUDA.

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
