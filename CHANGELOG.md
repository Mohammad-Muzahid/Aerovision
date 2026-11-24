# Changelog

All notable changes are listed here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
