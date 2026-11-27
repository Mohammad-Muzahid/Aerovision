# AeroVision 3D — developer commands. Run `make help` for the list.
SHELL := /bin/bash
.DEFAULT_GOAL := help

PY      := .venv/bin/python
UV      := uv
WEB     := frontend/dashboard
API_HOST ?= 127.0.0.1
API_PORT ?= 8000

.PHONY: help setup models models-extended depth db ai cert backup restore dev backend frontend test test-python test-web lint format typecheck docker-up docker-down benchmark clean

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

setup: ## Create .venv (API, CV extras, dev tools) and install the dashboard's packages
	$(UV) sync --extra cv --extra bench --extra kafka --extra depth
	$(MAKE) --no-print-directory models
	cd $(WEB) && npm ci
	@test -f .env || (cp .env.example .env && echo "Created .env from .env.example")

models-extended: ## Optional: build the YOLOE detector that also finds trolleys and wheelchairs (zero-shot, ~300 MB download)
	uv run python scripts/models/build_yoloe_airport.py

models: ## Download the model weights (YOLO26s detection, YOLO26n pose for face masking, OSNet Re-ID); skips files already present
	@mkdir -p models/detection models/reid
	@test -f models/detection/yolo26s.pt || curl -fL -o models/detection/yolo26s.pt \
		https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26s.pt
	@test -f models/detection/yolo26n-pose.pt || curl -fL -o models/detection/yolo26n-pose.pt \
		https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26n-pose.pt
	@test -f models/reid/osnet_x1_0_msmt17.pth || curl -fL -o models/reid/osnet_x1_0_msmt17.pth \
		https://huggingface.co/kaiyangzhou/osnet/resolve/main/osnet_x1_0_msmt17_combineall_256x128_amsgrad_ep150_stp60_lr0.0015_b64_fb10_softmax_labelsmooth_flip_jitter.pth
	@echo "Models ready."

DEPTH_MODEL := depth-anything/Depth-Anything-V2-Metric-Indoor-Small-hf
depth: ## Download the depth model for the 3D room scan (Depth Anything V2 Metric Indoor Small, ~100 MB, Apache-2.0)
	@mkdir -p models/depth/metric-indoor-small
	@for f in config.json preprocessor_config.json model.safetensors; do \
		test -f models/depth/metric-indoor-small/$$f || curl -fL -o models/depth/metric-indoor-small/$$f \
			https://huggingface.co/$(DEPTH_MODEL)/resolve/main/$$f || exit 1; done
	@echo "Depth model ready."

db: ## Create the local PostgreSQL database "aerovision" and point .env at it (history survives restarts)
	@command -v createdb >/dev/null || { echo "PostgreSQL is not installed: brew install postgresql@16 && brew services start postgresql@16"; exit 1; }
	@psql -lqt | cut -d'|' -f1 | grep -qw aerovision || createdb aerovision
	@touch .env
	@sed -i '' 's|^AEROVISION_DATABASE_URL=$$|AEROVISION_DATABASE_URL=postgresql+psycopg://localhost/aerovision|' .env
	@grep -q '^AEROVISION_DATABASE_URL=.' .env || echo 'AEROVISION_DATABASE_URL=postgresql+psycopg://localhost/aerovision' >> .env
	@echo "Database ready. Restart the API (make dev) to start recording history."

ai: ## Pull the local AI models (Ollama): chat qwen3:14b, embeddings, vision qwen2.5vl:3b (~13 GB once)
	@command -v ollama >/dev/null || { echo "Ollama is not installed: brew install ollama"; exit 1; }
	@curl -s -m 2 http://127.0.0.1:11434/api/tags >/dev/null || (ollama serve >/dev/null 2>&1 &) ; sleep 2
	ollama pull qwen3:14b
	ollama pull nomic-embed-text
	ollama pull qwen2.5vl:3b

dev: ## Run the API and the dashboard together (Ctrl+C stops both)
	@for port in $(API_PORT) 5173; do \
	  if lsof -nP -iTCP:$$port -sTCP:LISTEN >/dev/null 2>&1; then \
	    echo "Port $$port is already in use (AeroVision may already be running). Stop it first:"; \
	    echo "  lsof -nP -iTCP:$$port -sTCP:LISTEN    # shows the process; then: kill <PID>"; exit 1; fi; \
	done
	@trap 'kill 0' INT TERM; \
	if command -v ollama >/dev/null && ! curl -s -m 1 http://127.0.0.1:11434/api/tags >/dev/null; then \
	  echo "Starting Ollama for the AI assistant"; ollama serve >/dev/null 2>&1 & fi; \
	$(MAKE) --no-print-directory backend & \
	$(MAKE) --no-print-directory frontend & \
	wait

cert: ## Self-signed TLS certificate for localhost in data/tls (then: make backend HTTPS=1)
	@mkdir -p data/tls && chmod 700 data/tls
	openssl req -x509 -newkey rsa:2048 -nodes -days 825 -subj "/CN=localhost" \
		-addext "subjectAltName=DNS:localhost,IP:127.0.0.1" -keyout data/tls/key.pem -out data/tls/cert.pem 2>/dev/null
	@chmod 600 data/tls/key.pem && echo "Created data/tls/cert.pem (trust it in Keychain Access to avoid browser warnings)."

backup: ## Copy data/ (config, users, incidents, audit log) and the PostgreSQL history to backups/<time>/
	@scripts/backup.sh

restore: ## Restore the newest backup (or BACKUP=backups/<time>); stop the API first
	@scripts/restore.sh $(BACKUP)

backend: ## API only, with auto-reload, on http://$(API_HOST):$(API_PORT) (HTTPS=1 for TLS, needs make cert)
	.venv/bin/uvicorn backend.main:app $(if $(HTTPS),--ssl-keyfile data/tls/key.pem --ssl-certfile data/tls/cert.pem) --reload --reload-dir backend --reload-dir cv --reload-dir inference --reload-dir video \
		--timeout-graceful-shutdown 2 --no-access-log --host $(API_HOST) --port $(API_PORT)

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
	docker compose up -d postgres redis kafka kafka-topics

docker-down: ## Stop the local infrastructure
	docker compose down

benchmark: ## Measure models per backend on this machine (ARGS="--accuracy --models yolo26s" to narrow); stop cameras first
	$(PY) -m inference.benchmark.run $(ARGS)

clean: ## Remove caches and build output
	rm -rf .pytest_cache .mypy_cache .ruff_cache .coverage htmlcov $(WEB)/dist
