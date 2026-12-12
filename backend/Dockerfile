FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.8 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONUNBUFFERED=1
WORKDIR /app

# LightGBM needs the OpenMP runtime
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 && rm -rf /var/lib/apt/lists/*

# dependencies first (cached layer)
COPY pyproject.toml uv.lock .python-version README.md ./
RUN mkdir -p src/agri && touch src/agri/__init__.py && uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY migrations ./migrations
COPY data ./data
COPY docs ./docs
COPY docker/entrypoint.sh /entrypoint.sh
RUN uv sync --frozen --no-dev && chmod +x /entrypoint.sh

ENV PATH="/app/.venv/bin:$PATH" AGRI_ROOT=/app CHROMA_PATH=/app/var/chroma
EXPOSE 8000
ENTRYPOINT ["/entrypoint.sh"]
CMD ["uvicorn", "agri.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
