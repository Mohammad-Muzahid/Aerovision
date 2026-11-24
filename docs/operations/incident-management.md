# Incident management

> Status: design; implemented in Phase 9.

## Incident record

| Field | Meaning |
|---|---|
| ID | `INC-YYYYMMDD-NNNN` |
| Severity | CRITICAL, HIGH, MEDIUM, LOW |
| Detected time | When the triggering event occurred |
| Component | Camera, service or zone |
| Description | One sentence, plain language |
| Evidence | Events and metrics that triggered it (links, values, timestamps) |
| Possible causes | From the RCA template for this incident type |
| Recommended action | From the runbook |
| Status | See lifecycle |
| Resolution / Root cause | Filled when resolved |

## Lifecycle

```text
Detected ─► Acknowledged ─► Investigating ─► Mitigated ─► Resolved ─► Closed
```

Every transition records who, when and why (audit log). Only OPERATOR and ADMIN can move incidents forward.

## Types and default severity

| Type | Trigger (configurable) | Severity |
|---|---|---|
| CAMERA_OFFLINE | No frames for 30 s | HIGH |
| RTSP_LATENCY | Stream latency p95 > 1 s for 2 min | MEDIUM |
| GPU_OVERLOAD | Utilisation > 95 % or dropped frames > 5 % for 2 min | HIGH |
| MODEL_FAILURE | Inference errors or no output | CRITICAL |
| REID_ACCURACY_DEGRADATION | Match confidence median below baseline | LOW |
| HIGH_PASSENGER_DENSITY | Zone density above threshold for 3 min | HIGH |

Duplicate events for an open incident attach as evidence instead of creating new incidents.
