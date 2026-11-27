# infrastructure

| Folder | Contents |
|---|---|
| `docker/` | Dockerfiles (`api.Dockerfile`, `dashboard.Dockerfile`). Compose file is at the repository root |
| `kubernetes/` | Kustomize base and `site` / `edge` overlays, validated with kubeconform (see its README) |
| `monitoring/` | Prometheus scrape config and 9 alert rules, Grafana dashboard (see its README) |
| `ci-cd/` | How CI, release images and deployment fit together; the workflows live in `.github/workflows/` |
| `nginx/` | TLS reverse proxy for a single-machine install |
