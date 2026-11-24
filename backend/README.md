# backend — the API

FastAPI application that serves the dashboard and other clients. It owns no computer vision: it reads results
the pipeline produces (directly in Phases 1–5, from Kafka and PostgreSQL from Phase 6).

| Folder | Contents |
|---|---|
| `api/` | Routes. `health.py` (`/health`, `/ready`, `/metrics`); `v1/` versioned API under `/api/v1` |
| `config/` | `settings.py`: every setting, read from `AEROVISION_*` environment variables |
| `core/` | Cross-cutting code: structured logging, middleware (request IDs, metrics, security headers) |
| `schemas/` | Pydantic request/response models: the API contract |
| `services/` | Business logic, independent of HTTP |
| `repositories/` | Data access (PostgreSQL, Redis) behind small interfaces — Phase 6 |
| `models/` | Database table definitions (SQLAlchemy) — Phase 6. Not ML models: those live in `/models` |

Entry point: `main.py` (`create_app()`). Run with `make backend`.
