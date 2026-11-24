# API image with the CV pipeline (CPU inside Docker). The webcam cannot be passed into Docker on a Mac;
# phone and network cameras (http/rtsp) work. Mount ./models read-only (make models downloads the weights).
FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=ghcr.io/astral-sh/uv:0.5 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock README.md ./
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
RUN uv sync --frozen --no-dev --no-install-project --extra cv --extra kafka
COPY backend backend
COPY inference inference
COPY cv cv
COPY video video
COPY ai ai
COPY streaming streaming
RUN uv sync --frozen --no-dev --extra cv --extra kafka && mkdir -p data && useradd --uid 10001 --no-create-home app
RUN chown -R app data
USER app
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD [".venv/bin/uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
