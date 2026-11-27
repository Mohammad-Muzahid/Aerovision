# Monitoring

| File | What |
|---|---|
| `prometheus/prometheus.yml` | Scrapes the API's `/metrics` every 15 s with a bearer token |
| `prometheus/rules.yml` | 9 alert rules on the platform itself: API down, cameras not live, low frame rate, slow API, critical alerts left open, edge uplink down, edge backlog growing, edge events dropped, edge node silent |
| `grafana/` | Data source and the *AeroVision 3D platform* dashboard (cameras, inference time, API latency, edge link) |

The API exports HTTP request counts and latency plus platform gauges read at scrape time
(`backend/core/metrics.py`): cameras by state, frames per second, inference time and dropped frames per camera,
active alerts by severity, Re-ID people and candidates, edge uplink state and backlog, and seconds since each
edge node last delivered.

**Run locally** (needs Docker): set `AEROVISION_METRICS_TOKEN` for the API, write the same value to
`data/metrics-token`, then `docker compose --profile monitoring up -d`. Prometheus on http://localhost:9090,
Grafana on http://localhost:3000 (admin password from `GRAFANA_ADMIN_PASSWORD`, else admin/admin, changed at
first login). In Kubernetes, point the scrape target at `api.aerovision:8000` from the `monitoring` namespace.

**Checked:** `promtool check config` and `check rules` pass (Prometheus 3.1.0); every metric the rules and
dashboard query is exported (`tests/unit/test_infrastructure.py`). **Not checked:** a running Prometheus and
Grafana, because Docker is not set up on this machine.
