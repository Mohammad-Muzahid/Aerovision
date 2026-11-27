# Kubernetes

Kustomize layout: `base/` (namespace, config, the API, network policies) and two overlays.

| Overlay | Runs | Notes |
|---|---|---|
| `overlays/site` | API (accepts edge nodes over mutual TLS on 8443), dashboard (2 replicas), PostgreSQL, Redis, HTTPS ingress | `kubectl apply -k infrastructure/kubernetes/overlays/site` |
| `overlays/edge` | API on a GPU node, forwarding events to the site | Needs a CUDA/TensorRT image (`aerovision-api-cuda`), which this repository does not build yet (docs/gpu) |

**Before applying** (replace `OWNER` in the image names with the registry owner):

```bash
# site
scripts/mtls.sh site site.example.internal          # private CA + site certificate in data/pki
kubectl create namespace aerovision
kubectl create secret generic aerovision-pki -n aerovision \
  --from-file=data/pki/ca.crt --from-file=data/pki/site.crt --from-file=data/pki/site.key
kubectl create secret generic aerovision-secrets -n aerovision --from-env-file=site.env
#   site.env (never commit it): POSTGRES_PASSWORD=…, AEROVISION_DATABASE_URL=postgresql+psycopg://aerovision:…@postgres:5432/aerovision,
#   AEROVISION_EDGE_TOKENS=terminal-1=…, AEROVISION_METRICS_TOKEN=…, AEROVISION_SESSION_SECRET=…
# model weights: copy models/ into the "models" volume once (for example with a temporary pod and kubectl cp)
kubectl apply -k infrastructure/kubernetes/overlays/site
```

For an edge node: `scripts/mtls.sh node terminal-1` on the site, copy `ca.crt`, `node-terminal-1.crt` and
`.key` to the node as secret `aerovision-pki` (keys `ca.crt`, `node.crt`, `node.key`), set
`AEROVISION_EDGE_TOKEN` in `aerovision-secrets`, and the site address in `overlays/edge/kustomization.yaml`.

**Design choices**

- The API runs as one replica with `Recreate`: it holds live camera connections and Re-ID state in memory.
  Capacity grows by adding edge nodes, each with its own cameras.
- Pod security `restricted`: every container runs as a non-root user with no privilege escalation and all
  capabilities dropped (checked by `tests/unit/test_infrastructure.py`).
- Network policies deny by default; the API is reachable from the dashboard and the monitoring namespace on
  8000, and from anywhere on 8443 where the TLS handshake demands a client certificate.
- **mTLS inside the cluster**: the namespace is annotated for Linkerd, which gives every pod-to-pod connection
  mutual TLS with no code change when Linkerd is installed. The edge → site link uses the platform's own
  mutual TLS (`scripts/mtls.sh`) because it crosses networks the mesh does not span.

**Checked:** `kustomize build` of both overlays passes `kubeconform -strict` for Kubernetes 1.31 (21 and 10
resources). **Not checked:** applying to a real cluster; none was available.
