# Security architecture

> Status: v1.0.0 implements sign-in with roles, signed HttpOnly session cookies, an audit log, owner-only data files, rate-limited sign-in, security headers (HSTS over TLS), face pixelation and history retention. See the table for what remains design.
> Authentication, RBAC, audit logging and rate limiting arrive in Phase 9.

## Controls

| Area | Control | Status |
|---|---|---|
| Secrets | Environment variables / secrets manager; only `.env.example` committed; `detect-private-key` pre-commit hook | Done |
| Configuration | Validated at start-up (pydantic-settings); invalid values stop the service | Done |
| HTTP | `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Cache-Control: no-store`; CORS allow-list | Done |
| Traceability | `X-Request-ID` on every request and log line | Done |
| Input validation | Pydantic models on every endpoint | Done for current endpoints |
| Authentication | OIDC (e.g. Keycloak in development) issuing JWTs; short-lived tokens | Phase 9 |
| Authorisation | Roles: ADMIN, OPERATOR, ANALYST, VIEWER; checked per endpoint | Phase 9 |
| Audit | Append-only audit log: who, what, when, from where, outcome | Phase 9 |
| Rate limiting | Per user and per IP, in Redis | Phase 9 |
| Dependencies | Lockfiles; `pip-audit` and `npm audit` in CI | Done (CI) |
| Transport | TLS everywhere outside localhost (`make cert` + `HTTPS=1`, or nginx in `infrastructure/nginx/`); mTLS between services | TLS done (v1.0.0); mTLS done for edge → site (`scripts/mtls.sh`, private CA); inside Kubernetes, a service mesh (Linkerd) adds mTLS between pods: see `infrastructure/kubernetes` |
| Containers | Non-root user, minimal base images | Done (API image) |

## Roles

| Role | Can |
|---|---|
| VIEWER | See dashboards |
| ANALYST | + analytics, Re-ID journeys (anonymised), exports |
| OPERATOR | + acknowledge and manage incidents, use the assistant |
| ADMIN | + cameras, zones, thresholds, users, retention settings |
