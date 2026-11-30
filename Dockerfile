# Reproducible SceneTruth image: pinned Python, pinned uv, deps from uv.lock (no network models, no keys).
FROM python:3.11.11-slim
COPY --from=ghcr.io/astral-sh/uv:0.12.19 /uv /usr/local/bin/uv
ENV UV_PROJECT_ENVIRONMENT=/app/.venv UV_LINK_MODE=copy PYTHONDONTWRITEBYTECODE=1 MPLBACKEND=Agg
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends make libfribidi0 && rm -rf /var/lib/apt/lists/*
COPY pyproject.toml uv.lock README.md LICENSE ./
RUN uv sync --frozen --extra dev --no-install-project
# keyless local VLM on CPU: torch (BSD-3, CPU wheels) + transformers (Apache-2.0), and the pinned
# SmolVLM-500M-Instruct weights (Apache-2.0) baked in, so `make demo-cpu` runs offline with no keys.
# CPU_VLM_* must equal CpuVLMAdapter.DEFAULT/REVISION (tests/test_cpu_vlm.py checks).
ARG CPU_VLM_REPO=HuggingFaceTB/SmolVLM-500M-Instruct
ARG CPU_VLM_REV=753c1752602b5e739af7a7fa6947a635051897a3
ENV HF_HOME=/app/hf
RUN uv pip install --no-cache --python /app/.venv/bin/python --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 \
 && uv pip install --no-cache --python /app/.venv/bin/python transformers==5.24.1 \
 && /app/.venv/bin/python -c "from huggingface_hub import snapshot_download as s; print(s('$CPU_VLM_REPO', revision='$CPU_VLM_REV', allow_patterns=['*.json', '*.txt', '*.jinja', 'model.safetensors']))"
COPY scenetruth ./scenetruth
COPY tests ./tests
COPY scripts ./scripts
COPY brand-tokens ./brand-tokens
COPY Makefile ./
RUN uv sync --frozen --extra dev --inexact
CMD ["sh", "-c", "make test && make demo && make demo-cpu"]
