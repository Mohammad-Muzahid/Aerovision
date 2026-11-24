# Security Policy

## Reporting a vulnerability

Please report security issues privately to the maintainer rather than in a public issue. Include the affected
component, steps to reproduce and the impact you expect. You will get an acknowledgement within five working days.

## Scope

AeroVision 3D is an independent portfolio prototype that runs on synthetic data. It is not deployed to any
airport and processes no real passenger data. Reports are still welcome and are handled as if it were production.

## Practices

- Secrets come from environment variables or a secrets manager, never from code or git; only `.env.example`
  is committed.
- API input is validated by Pydantic models; responses carry security headers; requests carry an ID for audit.
- Authentication, role-based access (ADMIN, OPERATOR, ANALYST, VIEWER), audit logging and rate limiting arrive
  in Phase 9; see [docs/security/security-architecture.md](docs/security/security-architecture.md).
- Dependencies are pinned (`uv.lock`, `package-lock.json`) and scanned in CI (`pip-audit`, `npm audit`).
- People appear only as anonymised, short-lived IDs; see [docs/security/privacy.md](docs/security/privacy.md).
