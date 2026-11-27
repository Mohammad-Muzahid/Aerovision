# services — deployable units (Phase 6)

Each folder becomes one deployable service: a Dockerfile, an entry point and its configuration. The code
they run lives in the shared packages (`cv/`, `inference/`, `video/`, `streaming/`, `ai/`); a service is
the wiring, not a copy of the logic.

| Service | Responsibility |
|---|---|
| `camera-service` | Owns camera connections, publishes frames/metadata |
| `detection-service` | Runs detection on GPU workers |
| `tracking-service` | Per-camera tracking |
| `reid-service` | Cross-camera identity matching |
| `analytics-service` | Density, queues, flow; raises threshold events |
| `alert-service` | Incidents, lifecycle, notifications |
| `ai-agent-service` | The assistant and VLM |

Until Phase 6 everything runs in one process: splitting earlier would add network hops without benefit.
