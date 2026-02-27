FROM pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    HF_HOME=/runpod-volume/.cache/huggingface \
    TRANSFORMERS_CACHE=/runpod-volume/.cache/huggingface \
    OUTPUT_DIR=/runpod-volume/vectorstores

RUN apt-get update && \
    apt-get install -y --no-install-recommends git && \
    rm -rf /var/lib/apt/lists/*

# Dependencias minimas para pipeline de embeddings em GPU (via uv)
RUN pip install --no-cache-dir uv && \
    uv pip install --system --no-cache \
    "chromadb>=1.4.0" \
    "langchain-core>=0.3.0" \
    "langchain-text-splitters>=0.3.0" \
    "sentence-transformers>=3.0.0" \
    "huggingface-hub>=0.36.0" \
    "python-dotenv>=1.0.0" \
    "numpy>=1.26.0" \
    "tqdm>=4.66.0"

# Pre-cache do modelo para reduzir cold start no pod
RUN python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('BAAI/bge-m3')"

COPY embed_gpu.py /app/embed_gpu.py
COPY run_embed.sh /app/run_embed.sh

# Diretorio persistente esperado no RunPod network volume.
RUN mkdir -p /runpod-volume/vectorstores /runpod-volume/.cache/huggingface
RUN chmod +x /app/run_embed.sh

CMD ["/app/run_embed.sh"]
