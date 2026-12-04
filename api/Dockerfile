FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy

RUN pip install --no-cache-dir uv

WORKDIR /app

# Dependencias primero, para aprovechar la caché de capas
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY . .
RUN uv sync --frozen --no-dev

EXPOSE 8000

# Aplica migraciones y arranca la API
CMD ["sh", "-c", "uv run --no-dev alembic upgrade head && uv run --no-dev uvicorn kuttiwana.main:app --host 0.0.0.0 --port 8000"]
