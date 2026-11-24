# Data flow

> Status: design; the event schemas become code in Phase 6.

## What is stored, where, for how long

| Data | Where | Retention (default) | Notes |
|---|---|---|---|
| Raw video | Not stored by the platform | — | Sources stay at the edge; demo clips are files in `data/` |
| Evidence snapshots | Object storage, blurred | 7 days | Only for incidents; faces blurred before storage |
| Detections | Not stored individually | — | Aggregated into tracks and analytics |
| Tracks (anonymised) | Redis (live), PostgreSQL (summary) | 24 h live, 30 days summary | No images, no embeddings in long-term storage |
| Re-ID embeddings | Memory / Redis only | Minutes (TTL) | Never written to disk |
| Zone analytics | PostgreSQL (time-partitioned) | 13 months | Aggregates only |
| Incidents, audit logs | PostgreSQL | 13 months / per policy | Append-only audit |

## Events (Kafka)

Topic naming: `aerovision.<domain>.<event>.v<version>`; partition key = camera ID (ordering per camera).

Every event shares an envelope:

```json
{
  "event_id": "uuid",
  "event_type": "PASSENGER_DENSITY_HIGH",
  "schema_version": 1,
  "occurred_at": "2026-11-24T09:15:02.123Z",
  "source": { "service": "analytics-service", "camera_id": "CAM-03", "zone_id": "security" },
  "payload": { }
}
```

Event types: `PERSON_DETECTED`, `PERSON_TRACK_UPDATED`, `REID_MATCHED`, `PASSENGER_DENSITY_HIGH`,
`QUEUE_THRESHOLD_EXCEEDED`, `CAMERA_OFFLINE`, `INFERENCE_LATENCY_HIGH`, `GPU_UTILISATION_HIGH`,
`ANOMALY_DETECTED`, `INCIDENT_CREATED`.

Schema rules: additive changes keep the version; removing or changing a field creates `v2` and both are
published during migration. Consumers are idempotent on `event_id`.
