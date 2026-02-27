#!/usr/bin/env bash
set -euo pipefail

# Template de execucao automatica para RunPod.
# Personalize via variaveis de ambiente no template/pod.

MODE="${MODE:-agentes}"
BASE_PATH="${BASE_PATH:-/app/data/Doutrinas (Markdown)}"
OUTPUT_DIR="${OUTPUT_DIR:-/runpod-volume/vectorstores}"
MODEL="${MODEL:-BAAI/bge-m3}"
EMBEDDING_DIM="${EMBEDDING_DIM:-1024}"
CHUNK_SIZE="${CHUNK_SIZE:-1000}"
CHUNK_OVERLAP="${CHUNK_OVERLAP:-100}"
ENCODE_BATCH_SIZE="${ENCODE_BATCH_SIZE:-1024}"
CHROMA_ADD_BATCH_SIZE="${CHROMA_ADD_BATCH_SIZE:-5000}"
IO_WORKERS="${IO_WORKERS:-8}"
FORCE_RECREATE="${FORCE_RECREATE:-true}"
DOWNLOAD_DATA="${DOWNLOAD_DATA:-true}"
REPO_ID="${REPO_ID:-Algarys/bew_advogados}"
DATASET_FILENAME="${DATASET_FILENAME:-data.zip}"
DATASET_REVISION="${DATASET_REVISION:-main}"

if [[ "${DOWNLOAD_DATA}" == "true" && -z "${HF_TOKEN:-}" ]]; then
  echo "[ERRO] HF_TOKEN nao definido e DOWNLOAD_DATA=true."
  exit 1
fi

mkdir -p "${OUTPUT_DIR}" /runpod-volume/.cache/huggingface

CMD=(
  python /app/embed_gpu.py
  --mode "${MODE}"
  --base-path "${BASE_PATH}"
  --output-dir "${OUTPUT_DIR}"
  --model "${MODEL}"
  --embedding-dim "${EMBEDDING_DIM}"
  --chunk-size "${CHUNK_SIZE}"
  --chunk-overlap "${CHUNK_OVERLAP}"
  --encode-batch-size "${ENCODE_BATCH_SIZE}"
  --chroma-add-batch-size "${CHROMA_ADD_BATCH_SIZE}"
  --io-workers "${IO_WORKERS}"
  --repo-id "${REPO_ID}"
  --dataset-filename "${DATASET_FILENAME}"
  --dataset-revision "${DATASET_REVISION}"
)

if [[ "${FORCE_RECREATE}" == "true" ]]; then
  CMD+=(--force-recreate)
fi

if [[ "${DOWNLOAD_DATA}" == "true" ]]; then
  CMD+=(--download-data)
fi

echo "[INFO] Executando pipeline:"
printf ' %q' "${CMD[@]}"
echo
"${CMD[@]}"
