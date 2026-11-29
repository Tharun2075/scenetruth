# Reproducible SceneTruth image: pinned Python, pinned uv, deps from uv.lock (no network models, no keys).
FROM python:3.11.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.19 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/app/.venv UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends make libfribidi0 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --extra dev --no-install-project
COPY scenetruth ./scenetruth
COPY tests ./tests
COPY scripts ./scripts
COPY brand-tokens ./brand-tokens
COPY Makefile ./
RUN uv sync --frozen --extra dev
CMD ["sh", "-c", "make test && make demo"]
