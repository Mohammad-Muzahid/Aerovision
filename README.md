# AeroVision 3D

**Intelligent Airport Multi-Camera Computer Vision & AI Platform**

*Real-Time Vision • Multi-Camera Intelligence • 3D Spatial Analytics • Edge AI*

> Independent research and portfolio prototype inspired by real-world airport Computer Vision and AI engineering challenges.
> It is not affiliated with, endorsed by, or built for any airline or airport. It uses only synthetic data,
> public datasets, open-source models and publicly documented technologies. No real passenger data is used.

---

## What it does

AeroVision 3D processes several camera streams of a simulated airport and turns them into operational insight:
people and baggage detection, multi-object tracking, cross-camera re-identification (anonymised), passenger
flow and queue analytics, calibrated 3D positioning, incidents with root-cause analysis, and an AI operations
assistant that answers questions from live data through tools, never by guessing.

## Status

| Phase | Scope | State |
|---|---|---|
| 0 | Foundation: structure, environments, health API, dashboard shell, tests, docs | **Done** |
| 1 | Core CV: video → YOLO → tracking → visualisation (Mac camera, Android phones, video files) | **Done** |
| 2 | Multi-camera: zones, occupancy and waiting time, alerts, capture timing across cameras | **Done** |
| 3 | Re-ID: OSNet embeddings, cross-camera anonymous identities, handovers | **Done** |
| 4 | Calibration and 3D: ground-plane homography, live floor positions, 3D Spatial View | **Done** |
| 5 | Inference: benchmarks (MPS, CPU, ONNX, Core ML, TensorRT interface), Model Performance | **Done** |
| 6 | History and events: PostgreSQL, event bus (Redis Streams, Kafka), Analytics | **Done** |
| 7 | AI: local assistant with tools, runbook RAG, VLM scene review (Ollama) | **Done** |
| 8 | Settings: detection, Re-ID, alerts, privacy and AI, changed live | **Done** |
| 9 | Security: sign-in and roles, audit log, incidents, face pixelation, retention | **Done** |
| 10 | Hardening: TLS, failure and recovery tests, backup and restore, CI workflow | **Done** |
| 11 | Former design items: multi-view triangulation, Re-ID transition graph and two thresholds, vehicles, trolleys and wheelchairs (optional, zero-shot), edge-cloud split with mTLS, Kubernetes, Prometheus and Grafana | **Done** (cluster and Docker parts validated, not deployed) |

The dashboard only shows real data. Anything a later phase delivers is labelled with that phase, never filled
with invented numbers.

## Hardware: what runs where

| Runs on this Mac (Apple Silicon) | Needs NVIDIA hardware (deployment target) |
|---|---|
| PyTorch with the MPS (Metal) backend, OpenCV, NumPy | CUDA |
| YOLO detection, tracking, Re-ID, calibration, 3D geometry | TensorRT engines (FP16 / INT8) |
| ONNX Runtime (CPU, CoreML) | DeepStream and its GStreamer plugins |
| FastAPI, React dashboard, PostgreSQL, Redis, Kafka (Docker) | Jetson / data-centre GPU inference |

All inference goes through one interface, `InferenceBackend` (`inference/base/backend.py`), chosen by
`AEROVISION_INFERENCE_BACKEND` (`auto`, `cpu`, `mps`, `onnx`, `tensorrt`). NVIDIA-only code lives in
`inference/tensorrt/` and `video/gstreamer/` and is never imported on a Mac. See [docs/gpu](docs/gpu).

## Quick start

Needs Python 3.12, [uv](https://docs.astral.sh/uv/) and Node.js 20+. Optional: PostgreSQL (history),
Ollama (AI assistant), Redis or Kafka (event stream), Docker (containers).

```bash
make setup      # Python env (PyTorch, OpenCV), model weights, dashboard packages
make db         # optional: local PostgreSQL database for history (needs PostgreSQL installed)
make ai         # optional: pull the local AI models (needs Ollama: brew install ollama)
make dev        # API on http://127.0.0.1:8000 and dashboard on http://localhost:5173
make test       # all tests (Python and dashboard)
make lint       # ruff, mypy, TypeScript and oxlint
```

| Command | What it does |
|---|---|
| `make setup` | Creates `.venv` with uv (API, CV extras, dev tools) and installs the dashboard's npm packages |
| `make dev` | Runs the API and the dashboard together; Ctrl+C stops both |
| `make backend` | API only, with auto-reload (`uvicorn backend.main:app`) |
| `make frontend` | Dashboard only (Vite dev server) |
| `make test` | `pytest` with coverage, then the dashboard tests (Vitest) |
| `make lint` | `ruff check`, `mypy` and the dashboard's oxlint and type check |
| `make format` | `ruff format` and `ruff check --fix` |
| `make docker-up` / `make docker-down` | Starts / stops PostgreSQL, Redis and Kafka (needs Docker) |
| `make models` | Downloads YOLO26s and the OSNet Re-ID weights into `models/` |
| `make db` | Creates the local PostgreSQL database and sets `AEROVISION_DATABASE_URL` in `.env` |
| `make ai` | Pulls the local models for the assistant, runbook search and scene review (about 13 GB) |
| `make benchmark` | Measures every model and backend on this machine (`ARGS="--accuracy"` adds COCO128 AP) |
| `make cert` | Self-signed TLS certificate for localhost; then `make backend HTTPS=1` |
| `make backup` / `make restore` | Copies `data/` and the PostgreSQL history to `backups/<time>/`, and back |

**First start:** the dashboard asks you to create the admin account (only possible on this machine). Add more
users with roles (viewer, operator, admin) on **Security & Privacy**.

API: `/health`, `/ready`, `/metrics`, and under `/api/v1`: `cameras`, `zones`, `alerts`, `reid`,
`calibration`, `spatial`, `analytics`, `models`, `ai`, `incidents`, `settings`, `auth`, `security`,
`system`. Interactive docs at `/docs`. Everything except `/health`, `/ready` and sign-in needs a session.

## Cameras: this Mac and Android phones

Open **Live Cameras → Add camera** in the dashboard.

- **This computer:** choose the built-in camera. macOS asks once for camera permission for the app that runs
  the API (for example Terminal). If it was refused: System Settings → Privacy & Security → Camera, switch the
  app on, then restart `make dev`.
- **Android phone:** put the phone on the same Wi-Fi as the Mac, install **IP Webcam** (or **DroidCam**) from
  the Play Store, start its server, and type the phone's IP address (the app shows it, e.g. `192.168.1.23`).
  The dashboard builds the address (`http://<ip>:8080/video` for IP Webcam, `http://<ip>:4747/video` for
  DroidCam). Keep the phone plugged in and the app in the foreground.
- **Video file:** a path to an `.mp4`/`.mov` on this computer; it plays in a loop.

Frames are processed in memory and never written to disk. Track IDs are anonymous and per camera.

## Zones and alerts

On **Computer Vision**, pick a live camera and press **Draw zone**: click the corners of an area (a queue, a
desk, a gate), give it a type and, optionally, a capacity. A person is inside when their feet are inside the
shape. **Flight & Passenger Flow** then shows, per zone: people inside now, average and longest stay, entries
and exits, a level (normal, busy at 80 %, over capacity) and a one-hour occupancy chart.

Alerts are raised from measured state only: a camera that has sent no frames for 10 s, or a zone above its
capacity for 5 s (both adjustable in Settings). They clear themselves 5 s after the condition ends, and each
one opens an incident that a person resolves with a root cause.

## What else is on the dashboard

- **Re-ID Intelligence:** one anonymous ID per person across cameras, camera-to-camera handovers and times.
- **3D Spatial View:** calibrate a camera by clicking 4+ matching floor points on its image and on the map;
  people then appear on the terminal floor in 3D, with trails and a density grid.
- **Analytics:** history from PostgreSQL: people per zone over days, busiest hours, alerts per day.
- **Model Performance:** measured speed and accuracy per model and backend, and live per-camera timings.
- **AI Assistant:** questions answered by a local model from live data and the runbooks, with sources; VLM scene
  review whose findings an operator must confirm.
- **Incidents, Settings, Security & Privacy:** lifecycle with root cause; live settings; checks, users,
  audit log and what data is kept where.

## Where things are

| Folder | Contents |
|---|---|
| `backend/` | FastAPI application: `api/` routes, `config/` settings, `core/` logging and middleware, `schemas/` API models, `services/` business logic, `repositories/` data access, `models/` database tables |
| `cv/` | Computer vision algorithms: `detection`, `tracking`, `reid`, `calibration`, `spatial`, `multiview` (3D geometry and triangulation), `analytics`, `common` |
| `inference/` | Hardware abstraction: `base/` interface and device detection, `mps/`, `onnx/`, `tensorrt/`, `benchmark/` |
| `video/` | Ingestion: `sources/` (files, webcam, synthetic), `rtsp/`, `gstreamer/` (NVIDIA/DeepStream), `pipelines/`, `metadata/` |
| `ai/` | `agents/` assistant, `vlm/` scene understanding, `rag/`, `prompts/`, `tools/` the assistant's data tools |
| `streaming/` | Kafka event schemas, producers and consumers |
| `services/` | Deployable service units (Dockerfile and entry point each), extracted in Phase 6 |
| `frontend/dashboard/` | React + TypeScript + Vite + Material UI dashboard |
| `data/` | Datasets (git-ignored): `raw/`, `processed/`, `synthetic/` |
| `models/` | Model weights (git-ignored) with a README of sources and licences |
| `benchmarks/results/` | Benchmark output, one file per run, with the hardware it ran on |
| `infrastructure/` | `docker/`, `kubernetes/`, `monitoring/` (Prometheus, Grafana), `ci-cd/` |
| `tests/` | `unit/`, `api/`, `cv/`, `integration/`, `performance/`, `security/` |
| `scripts/` | `setup/`, `data/`, `models/`, `development/` helpers |
| `docs/` | Architecture, computer vision, GPU, operations and security documentation |

## Documentation

- Architecture: [system](docs/architecture/system-architecture.md), [CV pipeline](docs/architecture/cv-pipeline.md),
  [AI](docs/architecture/ai-architecture.md), [edge–cloud](docs/architecture/edge-cloud-architecture.md),
  [data flow](docs/architecture/data-flow.md)
- Computer vision: [detection](docs/computer-vision/detection.md), [tracking](docs/computer-vision/tracking.md),
  [Re-ID](docs/computer-vision/reid.md), [calibration](docs/computer-vision/camera-calibration.md), [3D](docs/computer-vision/3d-vision.md)
- GPU: [MPS](docs/gpu/mps.md), [CUDA](docs/gpu/cuda.md), [TensorRT](docs/gpu/tensorrt.md), [DeepStream](docs/gpu/deepstream.md)
- Operations: [incidents](docs/operations/incident-management.md), [RCA](docs/operations/root-cause-analysis.md),
  [disaster recovery](docs/operations/disaster-recovery.md)
- Security: [architecture](docs/security/security-architecture.md), [privacy](docs/security/privacy.md),
  [responsible AI](docs/security/responsible-ai.md)

## Responsible use

People are represented only by anonymised, short-lived IDs. No faces are stored or recognised. Model output
supports human operators and is never used for autonomous security decisions, whatever its confidence score.
See [docs/security/responsible-ai.md](docs/security/responsible-ai.md).

## Licence

AGPL-3.0 (GNU Affero General Public License v3), because it builds on Ultralytics YOLO, which is AGPL-3.0.
See [LICENSE](LICENSE). Third-party models and datasets keep their own licences (listed in `models/README.md`).
