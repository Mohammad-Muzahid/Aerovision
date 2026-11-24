# Security architecture

> Status: Phase 0 implements validated configuration, secure headers, request IDs and secret hygiene.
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
| Transport | TLS everywhere outside localhost; mTLS between services | Phase 10 |
| Containers | Non-root user, minimal base images | Done (API image) |

## Roles

| Role | Can |
|---|---|
| VIEWER | See dashboards |
| ANALYST | + analytics, Re-ID journeys (anonymised), exports |
| OPERATOR | + acknowledge and manage incidents, use the copilot |
| ADMIN | + cameras, zones, thresholds, users, retention settings |
