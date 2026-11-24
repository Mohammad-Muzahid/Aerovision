# Disaster recovery

> Status: design.

| Component | Failure | Behaviour | Recovery |
|---|---|---|---|
| Camera | Offline | Incident raised; other cameras continue | Automatic reconnect with back-off |
| Edge inference | GPU fault / overload | Frames dropped and counted; alert | Restart worker; fail over to a second worker if present |
| Kafka | Unavailable | Producers buffer (bounded) and retry; readiness reports degraded | Replay from buffer on recovery |
| PostgreSQL | Unavailable | Live view continues from Redis; writes queue in Kafka | Consumers catch up from Kafka offsets |
| Redis | Unavailable | Live view stale; rebuilt from the event stream | Restart; state is reconstructible |
| API | Crash | Orchestrator restarts it (liveness probe `/health`) | Stateless; any replica serves |

## Targets (to be validated by failure tests in Phase 10)

- Recovery time objective: 15 minutes for the site tier.
- Recovery point objective: 5 minutes of analytics data; no audit-log loss (synchronous write).
- Backups: PostgreSQL daily full + WAL archiving; restore tested, not assumed.
