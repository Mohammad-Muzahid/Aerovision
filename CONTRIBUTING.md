# Contributing

## Set up

```bash
make setup     # Python 3.12 env with uv, dashboard packages, .env from .env.example
make dev       # API (8000) and dashboard (5173)
```

## Before you open a pull request

```bash
make lint      # ruff, ruff format --check, mypy (strict), tsc, oxlint
make test      # pytest with coverage, Vitest
```

Install the git hooks once with `.venv/bin/pre-commit install` so the same checks run on every commit.

## Conventions

- **Commits:** [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `perf:`, `test:`,
  `docs:`, `refactor:`, `chore:`, `ci:`. Describe the change, not the activity (`feat: add ByteTrack tracker`,
  not `update`).
- **Branches:** `feat/<short-name>`, `fix/<short-name>`; one phase or feature per pull request.
- **Python:** type hints everywhere (mypy strict on `backend/` and `inference/`); docstrings on public
  interfaces; configuration through `backend/config/settings.py`, never literals in code.
- **Hardware-specific code** stays behind `InferenceBackend` in `inference/<backend>/`. Nothing outside
  `inference/tensorrt/` or `video/gstreamer/` may import NVIDIA libraries.
- **No fabricated data.** Metrics, benchmarks and API responses come from real measurements. A value that is
  not available yet is shown as unavailable.
- **Documentation** changes ship with the code change that needs them, and `CHANGELOG.md` is updated.
- **Data and models** never go into git. Add the download step to `scripts/` and the source and licence to the
  folder's README.
