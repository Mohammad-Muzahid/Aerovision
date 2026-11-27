# Root-cause analysis

> Status: design; implemented with incidents in Phase 9.

Every technical incident gets an RCA with three strictly separated sections:

| Section | Contains | Source |
|---|---|---|
| **Observed** | Facts: events, metrics, probe results, timestamps | Platform data only |
| **Inferred** | Likely cause and confidence, with reasoning | Rules, then the AI assistant (marked as AI) |
| **Recommended** | Actions in order, with escalation point | Runbook for the incident type |

## Example (format)

```text
Incident:     CAM-04 stream failure
Observed:     RTSP timeout at 10:42:07; no frames since; network probe to host OK; RTSP DESCRIBE refused
Inferred:     Camera stream endpoint failed (network reachable, service not answering) — confidence: high
Recommended:  1. Restart the stream  2. Check the camera's web interface  3. Escalate to facilities if
              it persists beyond 15 minutes
```

Diagnostics are only reported if they were actually run. If a probe could not run, the RCA says so; it never
fills in an expected result.
