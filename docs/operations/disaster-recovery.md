# Disaster recovery

> Status: Phase 10 (v1.0.0). The table below is the design for a multi-site deployment; the single-machine
> build implements and tests the subset in "Tested on this build".

| Component | Failure | Behaviour | Recovery |
|---|---|---|---|
| Camera | Offline | Incident raised; other cameras continue | Automatic reconnect with back-off |
| Edge inference | GPU fault / overload | Frames dropped and counted; alert | Restart worker; fail over to a second worker if present |
| Kafka | Unavailable | Producers buffer (bounded) and retry; readiness reports degraded | Replay from buffer on recovery |
| PostgreSQL | Unavailable | Live view continues from Redis; writes queue in Kafka | Consumers catch up from Kafka offsets |
| Redis | Unavailable | Live view stale; rebuilt from the event stream | Restart; state is reconstructible |
| API | Crash | Orchestrator restarts it (liveness probe `/health`) | Stateless; any replica serves |

## Tested on this build (tests/failure/test_recovery.py, run on every `make test`)

| Failure | Measured behaviour |
|---|---|
| Camera stream stops (driver raises) | Camera goes to reconnecting, "offline" alert after the grace period, an incident opens; frames return, the alert clears and the incident timeline records it |
| PostgreSQL unreachable while running | Events are dropped and counted, video and API keep running, status shows Database down; writes resume when it returns |
| Local model server (Ollama) down | The assistant answers 503 with the fix (`ollama serve`); status shows AI Assistant down; the rest of the platform is unaffected |
| Damaged `cameras/zones/calibration/incidents.json` | Moved aside as `*.corrupt-<time>`, API starts empty, later saves do not overwrite the damaged originals |
| Damaged `users.json` | API refuses to start with a clear message (fails closed: no new admin can be created) |
| Redis or Kafka failing | Counted per transport; never blocks the pipeline (unit tests) |

Backup and restore drill (2026-11-24, scratch copy, PostgreSQL 16): `scripts/backup.sh` took 1 s
(28 KB incl. a `pg_dump`); `scripts/restore.sh` restored the files and the database in 1 s, keeping the
previous `data/` as `data.before-restore-<time>/`. Times grow with history size; re-measure on real data.

## Targets for a multi-site deployment

- Recovery time objective: 15 minutes for the site tier.
- Recovery point objective: 5 minutes of analytics data; no audit-log loss (synchronous write).
- Backups: PostgreSQL daily full + WAL archiving; restore tested, not assumed.
