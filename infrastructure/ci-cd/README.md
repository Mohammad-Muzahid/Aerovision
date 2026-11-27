# CI/CD

| Stage | Where | What |
|---|---|---|
| Every push and pull request | `.github/workflows/ci.yml` | Python lint, types and tests (with PostgreSQL and Redis); dashboard type check, lint, tests and build; **infrastructure**: `kustomize build` of both overlays checked by `kubeconform` against Kubernetes 1.31, `promtool check` of the Prometheus config and rules, and both images built (not pushed) |
| Version tag `v1.2.3` | `.github/workflows/release.yml` | Builds and pushes `ghcr.io/<owner>/aerovision-api:1.2.3` and `aerovision-dashboard:1.2.3` |
| Deploy | manual | Set the image tag in `infrastructure/kubernetes/overlays/*/kustomization.yaml`, then `kubectl apply -k` (see `infrastructure/kubernetes/README.md`). Roll back by applying the previous tag |

Nothing has run on GitHub yet: the repository is local only. Pushing it, and pushing a tag, need the owner's
approval. Locally the same checks pass (kustomize 5.5.0, kubeconform 0.6.7, promtool 3.1.0); the image
builds have not been run because Docker is not set up on this machine.

Deployment is deliberately not automatic: an airport operations system changes during an agreed window,
after the release has run on a staging site.
