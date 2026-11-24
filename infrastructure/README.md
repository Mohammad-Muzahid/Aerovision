# infrastructure

| Folder | Contents |
|---|---|
| `docker/` | Dockerfiles (`api.Dockerfile`, `dashboard.Dockerfile`). Compose file is at the repository root |
| `kubernetes/` | Manifests for the services (Phase 10) |
| `monitoring/` | Prometheus scrape config, Grafana dashboards, alert rules (Phase 9) |
| `ci-cd/` | Deployment pipelines and release notes. The CI workflow itself must live in `.github/workflows/` |
