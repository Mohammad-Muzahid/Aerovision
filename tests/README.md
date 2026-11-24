# tests

| Folder | What it covers | Needs |
|---|---|---|
| `unit/` | Pure logic: settings, status, device selection, algorithms | Nothing |
| `api/` | HTTP endpoints through FastAPI's test client | Nothing |
| `cv/` | Detection, tracking, Re-ID, calibration and geometry against known answers | Small fixtures |
| `integration/` | Real PostgreSQL, Redis, Kafka (`@pytest.mark.integration`) | `make docker-up` |
| `performance/` | Inference, API and event throughput | Hardware noted in results |
| `security/` | Input validation, auth, headers, failure modes | Nothing |

Run everything with `make test`. Dashboard tests live next to the dashboard (`frontend/dashboard/src/test`).
