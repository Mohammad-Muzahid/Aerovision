# AeroVision 3D — developer commands. Run `make help` for the list.
SHELL := /bin/bash
.DEFAULT_GOAL := help

PY      := .venv/bin/python
UV      := uv
WEB     := frontend/dashboard
API_HOST ?= 127.0.0.1
API_PORT ?= 8000

.PHONY: help setup models dev backend frontend test test-python test-web lint format typecheck docker-up docker-down benchmark clean

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (API, CV extras, dev tools) and install the dashboard's packages
	$(UV) sync --extra cv
	$(MAKE) --no-print-directory models
	cd $(WEB) && npm ci
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")

models: ## Download the model weights (YOLO26s detection, OSNet Re-ID); skips files already present
	@mkdir -p models/detection models/reid
	@test -f models/detection/yolo26s.pt || curl -fL -o models/detection/yolo26s.pt \
		https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt
	@test -f models/reid/osnet_x1_0_msmt17.pth || curl -fL -o models/reid/osnet_x1_0_msmt17.pth \
		https://huggingface.co/kaiyangzhou/osnet/resolve/main/osnet_x1_0_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip_jitter.pth
	@echo "Models ready."

dev: ## Run the API and the dashboard together (Ctrl+C stops both)
	@for port in $(API_PORT) 5173; do \
	  if lsof -nP -iTCP:$$port -sTCP:LISTEN >/dev/null 2>&1; then \
	    echo "Port $$port is already in use (AeroVision may already be running). Stop it first:"; \
	    echo "  lsof -nP -iTCP:$$port -sTCP:LISTEN    # shows the process; then: kill <PID>"; exit 1; fi; \
	done
	@trap 'kill 0' INT TERM; \
	$(MAKE) --no-print-directory backend & \
	$(MAKE) --no-print-directory frontend & \
	wait

backend: ## API only, with auto-reload, on http://$(API_HOST):$(API_PORT)
	.venv/bin/uvicorn backend.main:app --reload --reload-dir backend --reload-dir cv --reload-dir inference --reload-dir video \
		--timeout-graceful-shutdown 2 --host $(API_HOST) --port $(API_PORT)

frontend: ## Dashboard only, on http://localhost:5173
	cd $(WEB) && npm run dev

test: test-python test-web ## All tests

test-python: ## Python tests with coverage
	.venv/bin/pytest --cov --cov-report=term-missing:skip-covered

test-web: ## Dashboard tests (Vitest)
	cd $(WEB) && npm test

lint: ## ruff, mypy, and the dashboard's type check and linter
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .
	.venv/bin/mypy
	cd $(WEB) && npm run typecheck && npm run lint

typecheck: ## mypy and tsc only
	.venv/bin/mypy
	cd $(WEB) && npm run typecheck

format: ## Format and auto-fix Python
	.venv/bin/ruff format .
	.venv/bin/ruff check --fix .

docker-up: ## Start PostgreSQL, Redis and Kafka (needs Docker)
	@command -v docker >/dev/null || { echo "Docker is not installed. See README → Quick start."; exit 1; }
	docker compose up -d postgres redis kafka

docker-down: ## Stop the local infrastructure
	docker compose down

benchmark: ## Inference benchmark (Phase 5)
	@echo "The benchmark framework arrives in Phase 5 (inference/benchmark)."; exit 1

clean: ## Remove caches and build output
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov $(WEB)/dist
