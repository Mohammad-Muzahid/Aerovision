# System architecture

> Status: Phase 0. The API, dashboard shell, configuration and hardware abstraction exist. Everything else in
> this document is the design that later phases implement.

## Goals and constraints

- Process several camera streams in near real time and turn them into operational facts: who is where (as
  anonymised tracks), how dense each zone is, how long queues are, which cameras are unhealthy.
- Develop entirely on an Apple Silicon Mac (PyTorch MPS) and deploy inference on NVIDIA hardware
  (TensorRT, DeepStream) without rewriting the application.
- Never present invented data. Unavailable values are shown as unavailable.
- Privacy by design: no identities, no face recognition, short retention.

## Layers

```text
┌──────────────────────────────────────────────────────────────────────────┐
│ Presentation   React dashboard (frontend/dashboard)                       │
├──────────────────────────────────────────────────────────────────────────┤
│ API            FastAPI (backend/)  REST /api/v1 · /health /ready /metrics │
├──────────────────────────────────────────────────────────────────────────┤
│ Intelligence   ai/  assistant (tools over platform data) · VLM · RAG        │
├──────────────────────────────────────────────────────────────────────────┤
│ Events         streaming/  Kafka topics with versioned schemas             │
├──────────────────────────────────────────────────────────────────────────┤
│ Vision         video/ ingestion → cv/ detection, tracking, Re-ID,          │
│                spatial, analytics                                          │
├──────────────────────────────────────────────────────────────────────────┤
│ Inference      inference/  InferenceBackend: MPS · ONNX · TensorRT · CPU  │
├──────────────────────────────────────────────────────────────────────────┤
│ State          PostgreSQL (facts, history) · Redis (live state, cache)    │
└──────────────────────────────────────────────────────────────────────────┘
```

Dependencies point downward only. `cv/` never imports `backend/`; `backend/` never imports a GPU library.

## Key decisions

| Decision | Choice | Why | Trade-off |
|---|---|---|---|
| Process layout until Phase 6 | One Python process | Fastest to iterate; no network hops while the pipeline is still changing | Services are extracted later, along boundaries already set by packages |
| Hardware abstraction | `InferenceBackend` interface selected by configuration | Same pipeline on MPS and TensorRT; NVIDIA code isolated | A small adapter per backend |
| Event backbone | Kafka (Phase 6) | Replayable, ordered per camera (partition key = camera ID), consumer groups for scale | Heavier than Redis Streams; justified by replay and the deployment target |
| Live state | Redis | Sub-millisecond reads for the dashboard; TTLs for short-lived track state | Not a system of record |
| System of record | PostgreSQL | Relational facts (cameras, zones, incidents, audit) with indexes; time-partitioned event tables | Raw video never stored in the database |
| API | FastAPI + Pydantic | Typed contracts, OpenAPI for free, async I/O | — |
| Dashboard | React + TypeScript + Vite + MUI | Typed client, mature component library, fast builds | MUI adds bundle size; pages will be code-split |
| Configuration | Environment variables via pydantic-settings | Twelve-factor, validated at start-up | — |

## Runtime topology (target, Phase 6+)

```text
cameras ──► camera-service ──► detection-service (GPU) ──► tracking-service ──► reid-service
                                       │                        │                    │
                                       └──────── Kafka: aerovision.<event>.v1 ───────┘
                                                        │
                       analytics-service · alert-service · ai-agent-service · persistence consumer
                                                        │
                                          PostgreSQL · Redis ──► API ──► dashboard
```

## Quality attributes

- **Observability:** structured JSON logs with request IDs, Prometheus metrics (`/metrics`), health and
  readiness probes, tracing (OpenTelemetry) from Phase 9.
- **Reliability:** cameras reconnect with back-off; a camera failure never stops other cameras; consumers are
  idempotent (event IDs); readiness fails only when a configured dependency is down.
- **Security:** see [security-architecture](../security/security-architecture.md).
- **Performance budget (target, to be measured):** frame-to-event latency under 200 ms at 15 FPS per camera.
