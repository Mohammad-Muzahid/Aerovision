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
copilot that answers questions from live data through tools, never by guessing.

## Status

| Phase | Scope | State |
|---|---|---|
| 0 | Foundation: structure, environments, health API, dashboard shell, tests, docs | **Done** |
| 1 | Core CV: video → YOLO → tracking → visualisation (Mac camera, Android phones, video files) | **Done** |
| 2 | Multi-camera: zones, occupancy and waiting time, alerts, capture timing across cameras | **Done** |
| 3 | Re-ID: embeddings, matching, cross-camera identity (global track IDs) | Next |
| 4 | Calibration and 3D: homography, triangulation, spatial view | Planned |
| 5 | GPU inference architecture: MPS, ONNX, benchmarks, TensorRT interface | Planned |
| 6 | Kafka and services: events, producers, consumers | Planned |
| 7 | AI/VLM: copilot, RAG, scene understanding | Planned |
| 8 | Full enterprise dashboard | Planned |
| 9 | Observability and security: incidents, RCA, auth, RBAC, audit | Planned |
| 10 | Production readiness: CI/CD, deployment, benchmarks, failure testing | Planned |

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

Needs Python 3.12, [uv](https://docs.astral.sh/uv/) and Node.js 20+. Docker is needed from Phase 6.

```bash
make setup      # Python env (with PyTorch/OpenCV) and dashboard packages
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
| `make benchmark` | Inference benchmark (available from Phase 5) |

API endpoints: `GET /health` (liveness), `GET /ready` (readiness, 503 if a configured dependency is down),
`GET /metrics` (Prometheus), `GET /api/v1/system/status`, `GET /api/v1/system/hardware`,
`/api/v1/cameras` (list, add, start, stop, remove, `/{id}/snapshot`, `/{id}/stream`), docs at `/docs`.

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
capacity for 5 s. They clear themselves 5 s after the condition ends. Limits today: counts and history are
in memory (PostgreSQL in Phase 6), and a person seen by two cameras is counted by each until Re-ID (Phase 3).

## Where things are

| Folder | Contents |
|---|---|
| `backend/` | FastAPI application: `api/` routes, `config/` settings, `core/` logging and middleware, `schemas/` API models, `services/` business logic, `repositories/` data access, `models/` database tables |
| `cv/` | Computer vision algorithms: `detection`, `tracking`, `reid`, `calibration`, `spatial`, `multiview` (3D geometry and triangulation), `analytics`, `common` |
| `inference/` | Hardware abstraction: `base/` interface and device detection, `mps/`, `onnx/`, `tensorrt/`, `benchmark/` |
| `video/` | Ingestion: `sources/` (files, webcam, synthetic), `rtsp/`, `gstreamer/` (NVIDIA/DeepStream), `pipelines/`, `metadata/` |
| `ai/` | `agents/` copilot, `vlm/` scene understanding, `rag/`, `prompts/`, `tools/` the copilot's data tools |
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
