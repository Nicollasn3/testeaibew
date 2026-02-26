# ── Stage 1: build & install deps ──────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /app

# System deps for building native extensions (chromadb, etc.)
RUN apt-get update && \
    apt-get install -y --no-install-recommends gcc g++ && \
    rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./

# Stub para o hatchling achar o pacote durante o build de dependências
RUN mkdir -p app && touch app/__init__.py

# Install uv for fast dependency resolution, then install project deps
RUN pip install --no-cache-dir uv && \
    uv pip install --system --no-cache .

# ── Stage 2: runtime ──────────────────────────────────────────
FROM python:3.11-slim AS runtime

WORKDIR /app

# Copy installed packages from builder
COPY --from=builder /usr/local/lib/python3.11/site-packages /usr/local/lib/python3.11/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Copy application code
COPY app/ ./app/
COPY server.py ./
COPY main.py ./

# Create directories for persistent data
RUN mkdir -p /app/memory /app/data

# Default: run the FastAPI server
EXPOSE 8000

CMD ["uvicorn", "app.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
