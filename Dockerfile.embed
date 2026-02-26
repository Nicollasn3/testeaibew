FROM pytorch/pytorch:2.4.1-cuda12.1-cudnn9-runtime

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/app/.cache/huggingface

RUN apt-get update && \
    apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

# Dependencias minimas para pipeline de embeddings em GPU (via uv)
RUN pip install --no-cache-dir uv && \
    uv pip install --system --no-cache \
    "chromadb>=1.4.0" \
    "langchain-core>=0.3.0" \
    "langchain-text-splitters>=1.1.0" \
    "sentence-transformers>=3.0.0" \
    "huggingface-hub>=0.36.0" \
    "python-dotenv>=1.0.0" \
    "tqdm>=4.66.0"

# Pre-cache do modelo para reduzir cold start no pod
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"

COPY embed_gpu.py ./

# Mantem /app/vectorstores como output padrao no container
RUN mkdir -p /app/vectorstores

CMD ["python", "embed_gpu.py", "--mode", "agentes", "--download-data", "--force-recreate"]
