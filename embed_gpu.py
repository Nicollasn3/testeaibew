"""
Pipeline otimizado para criar embeddings em GPU (RunPod).

Uso comum:
  python embed_gpu.py --mode agentes --download-data

Saída padrão:
  vectorstores/
    banco_geral/
    agente_civil/
    agente_penal/
    ...

Multi-GPU:
  Com mais de 1 GPU disponível, cada coleção roda em paralelo em sua
  própria GPU (round-robin). Use --max-gpu-workers para limitar.
"""
from __future__ import annotations

import argparse
import json
import multiprocessing
import os
import shutil
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence

import chromadb
import numpy as np
import torch
from chromadb.api import ClientAPI
from dotenv import load_dotenv
from huggingface_hub import hf_hub_download
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sentence_transformers import SentenceTransformer
from tqdm import tqdm


load_dotenv()

BASE_DOUTRINAS_PATH = Path("data") / "Doutrinas (Markdown)"
VECTORSTORE_PERSIST_DIR = Path("vectorstores")
VECTORSTORE_META_FILE = "embedding_meta.json"

# Mesmo mapeamento usado no retriever para manter compatibilidade das colecoes.
PASTAS_BANCO_GERAL = [
    "CÓDIGOS-VADE MECUM E JURISPRUDÊNCIA",
    "DIREITO CONSTITUCIONAL",
    "DIREITOS HUMANOS",
    "INTRODUÇÃO AO ESTUDO DO DIREITO",
    "HERMENÊUTICA JURÍDICA",
    "FILOSOFIA DO DIREITO- etc",
    "METODOLOGIA-DICIONÁRIOS, PORTUGUÊS JURÍDICO E ETC",
    "ÉTICA PROFISSIONAL",
    "PRÁTICA JURÍDICA",
    "MANUAL DE RECURSOS",
    "PROCESSO CIVIL",
    "Juizados",
    "LGPD",
]

PASTAS_POR_AGENTE: Dict[str, List[str]] = {
    "civil": [
        "DIREITO CIVIL",
        "DIREITO DE FAMÍLIA",
        "DIREITO DE FAMÍLIAS-ALIENAÇÃO PARENTAL",
        "Direito de Seguros",
        "DANO MORAL-ASSÉDIO MORAL",
    ],
    "penal": [
        "DIREITO PENAL",
        "PROCESSO PENAL",
        "PACOTE ANTICRIME",
        "LEI ABUSO DE AUTORIDADE",
        "MEDICINA LEGAL",
        "PENAL MILITAR",
    ],
    "trabalhista": [
        "DIREITO DO TRABALHO",
        "PROCESSO DO TRABALHO",
    ],
    "tributario": [
        "DIREITO TRIBUTÁRIO",
        "DIREITO FINANCEIRO BRASILEIRO",
    ],
    "empresarial": [
        "DIREITO EMPRESARIAL-COMERCIAL",
        "ARBITRAGEM, MEDIAÇÃO E CONCILIAÇÃO",
    ],
}


@dataclass(frozen=True)
class EmbeddingConfig:
    model_name: str
    dimension: int
    normalize: bool
    e5_prefix: bool
    device: str
    batch_size: int


def build_config(args: argparse.Namespace) -> EmbeddingConfig:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    model_name = args.model
    e5_prefix = "e5" in model_name.lower()
    return EmbeddingConfig(
        model_name=model_name,
        dimension=args.embedding_dim,
        normalize=True,
        e5_prefix=e5_prefix,
        device=device,
        batch_size=args.encode_batch_size,
    )


def maybe_download_data(args: argparse.Namespace) -> None:
    if not args.download_data:
        return

    token_hf = os.getenv("HF_TOKEN")
    if not token_hf:
        raise RuntimeError("HF_TOKEN nao definido, mas --download-data foi informado.")

    print("Baixando dataset compactado do Hugging Face Hub...")
    archive_path = hf_hub_download(
        repo_id=args.repo_id,
        repo_type="dataset",
        filename=args.dataset_filename,
        revision=args.dataset_revision,
        local_dir=".",
        token=token_hf,
    )
    print(f"Extraindo {archive_path} ...")
    with zipfile.ZipFile(archive_path, "r") as zip_ref:
        zip_ref.extractall(".")
    os.remove(archive_path)
    print("Download e extracao finalizados.")


def list_markdown_files(base_path: Path, folders: Sequence[str]) -> List[Path]:
    files: List[Path] = []
    for folder in folders:
        path = base_path / folder
        if not path.exists():
            print(f"[AVISO] Pasta nao encontrada: {path}")
            continue
        files.extend(path.rglob("*.md"))
    return sorted(files)


def _read_single_md(path: Path) -> Document | None:
    try:
        content = path.read_text(encoding="utf-8")
        return Document(page_content=content, metadata={"source": str(path)})
    except Exception as exc:
        print(f"[ERRO] Falha ao ler arquivo {path}: {type(exc).__name__}: {exc}")
        return None


def load_documents(md_files: Sequence[Path], workers: int) -> List[Document]:
    if not md_files:
        return []
    docs: List[Document] = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for doc in tqdm(
            pool.map(_read_single_md, md_files),
            total=len(md_files),
            desc="Leitura .md",
            unit="arquivo",
        ):
            if doc is not None:
                docs.append(doc)
    return docs


def split_documents(
    docs: Sequence[Document],
    chunk_size: int,
    chunk_overlap: int,
) -> List[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    chunks = splitter.split_documents(list(docs))
    return chunks


def prepare_texts_for_model(texts: Iterable[str], config: EmbeddingConfig) -> List[str]:
    if not config.e5_prefix:
        return list(texts)
    return [f"passage: {text}" for text in texts]


def encode_chunks(
    model: SentenceTransformer,
    texts: Sequence[str],
    config: EmbeddingConfig,
) -> np.ndarray:
    prepared_texts = prepare_texts_for_model(texts, config)
    t0 = time.time()
    vectors = model.encode(
        prepared_texts,
        batch_size=config.batch_size,
        normalize_embeddings=config.normalize,
        convert_to_numpy=True,
        show_progress_bar=True,
    )
    elapsed = max(time.time() - t0, 1e-6)
    rate = len(texts) / elapsed
    print(f"Embeddings concluidos em {elapsed:.1f}s ({rate:.1f} chunks/s).")
    return vectors.astype(np.float32)


def remove_collection_dir(collection_dir: Path) -> None:
    if collection_dir.exists():
        shutil.rmtree(collection_dir)


def save_collection(
    client: ClientAPI,
    collection_name: str,
    chunks: Sequence[Document],
    vectors: np.ndarray,
    batch_size: int,
) -> None:
    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )

    total = len(chunks)
    for i in tqdm(range(0, total, batch_size), desc="Persistindo no Chroma", unit="batch"):
        end = min(i + batch_size, total)
        batch_chunks = chunks[i:end]
        ids = [f"{collection_name}_{j}" for j in range(i, end)]
        docs = [doc.page_content for doc in batch_chunks]
        metas = [doc.metadata for doc in batch_chunks]
        emb = vectors[i:end].tolist()
        collection.add(ids=ids, documents=docs, metadatas=metas, embeddings=emb)


def write_meta_file(
    persist_dir: Path,
    collection_name: str,
    config: EmbeddingConfig,
    chunk_size: int,
    chunk_overlap: int,
    total_docs: int,
    total_chunks: int,
) -> None:
    meta = {
        "provider": "huggingface",
        "model": config.model_name,
        "dimension": config.dimension,
        "normalized": config.normalize,
        "collection": collection_name,
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "total_docs": total_docs,
        "total_chunks": total_chunks,
    }
    with (persist_dir / VECTORSTORE_META_FILE).open("w", encoding="utf-8") as fp:
        json.dump(meta, fp, ensure_ascii=False, indent=2)


def create_collection(
    model: SentenceTransformer,
    base_path: Path,
    output_dir: Path,
    collection_name: str,
    folders: Sequence[str],
    config: EmbeddingConfig,
    args: argparse.Namespace,
) -> None:
    print("\n" + "=" * 72)
    print(f"COLECAO: {collection_name}")
    print("=" * 72)
    print(f"Pastas ({len(folders)}): {', '.join(folders)}")

    md_files = list_markdown_files(base_path, folders)
    print(f"Arquivos .md encontrados: {len(md_files)}")
    if not md_files:
        print(f"[SKIP] Colecao {collection_name} sem arquivos.")
        return

    docs = load_documents(md_files, args.io_workers)
    print(f"Documentos carregados: {len(docs)}")
    if not docs:
        print(f"[SKIP] Colecao {collection_name} sem documentos validos.")
        return

    chunks = split_documents(docs, args.chunk_size, args.chunk_overlap)
    print(f"Total de chunks: {len(chunks)}")
    if not chunks:
        print(f"[SKIP] Colecao {collection_name} sem chunks.")
        return

    texts = [doc.page_content for doc in chunks]
    vectors = encode_chunks(model, texts, config)
    if vectors.shape[1] != config.dimension:
        raise ValueError(
            f"Dimensao inesperada para {collection_name}: "
            f"{vectors.shape[1]} != {config.dimension}"
        )

    collection_dir = output_dir / collection_name
    if args.force_recreate:
        remove_collection_dir(collection_dir)
    collection_dir.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(collection_dir))
    save_collection(
        client=client,
        collection_name=collection_name,
        chunks=chunks,
        vectors=vectors,
        batch_size=args.chroma_add_batch_size,
    )

    write_meta_file(
        persist_dir=collection_dir,
        collection_name=collection_name,
        config=config,
        chunk_size=args.chunk_size,
        chunk_overlap=args.chunk_overlap,
        total_docs=len(docs),
        total_chunks=len(chunks),
    )

    print(f"[OK] Colecao persistida em: {collection_dir}")


def _collection_worker(
    gpu_id: int,
    collection_name: str,
    folders: List[str],
    args_dict: dict,
) -> None:
    """Worker de processo filho: processa uma coleção em uma GPU específica."""
    args = argparse.Namespace(**args_dict)
    device = f"cuda:{gpu_id}" if torch.cuda.is_available() else "cpu"
    model_name = args.model
    e5_prefix = "e5" in model_name.lower()
    config = EmbeddingConfig(
        model_name=model_name,
        dimension=args.embedding_dim,
        normalize=True,
        e5_prefix=e5_prefix,
        device=device,
        batch_size=args.encode_batch_size,
    )
    print(f"[GPU {gpu_id}] Iniciando colecao '{collection_name}'")
    model = SentenceTransformer(model_name, device=device)
    if device.startswith("cuda"):
        try:
            model.half()
        except RuntimeError as exc:
            print(
                f"[AVISO GPU {gpu_id}] fp16 indisponivel, usando fp32. "
                f"{type(exc).__name__}: {exc}"
            )
    create_collection(
        model=model,
        base_path=Path(args.base_path),
        output_dir=Path(args.output_dir),
        collection_name=collection_name,
        folders=folders,
        config=config,
        args=args,
    )
    print(f"[GPU {gpu_id}] Colecao '{collection_name}' concluida.")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cria vectorstores de doutrina com embedding acelerado por GPU."
    )
    parser.add_argument(
        "--mode",
        choices=["agentes", "full"],
        default="agentes",
        help="agentes: banco_geral + agentes principais | full: colecao unica",
    )
    parser.add_argument(
        "--base-path",
        default=str(BASE_DOUTRINAS_PATH),
        help="Pasta base contendo as doutrinas em markdown.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(VECTORSTORE_PERSIST_DIR),
        help="Diretorio de persistencia dos vectorstores.",
    )
    parser.add_argument(
        "--model",
        default="BAAI/bge-m3",
        help="Modelo sentence-transformers para embeddings.",
    )
    parser.add_argument(
        "--embedding-dim",
        type=int,
        default=1024,
        help="Dimensao esperada do embedding.",
    )
    parser.add_argument(
        "--chunk-size",
        type=int,
        default=1000,
        help="Tamanho de chunk.",
    )
    parser.add_argument(
        "--chunk-overlap",
        type=int,
        default=100,
        help="Sobreposicao de chunks.",
    )
    parser.add_argument(
        "--encode-batch-size",
        type=int,
        default=1024,
        help="Batch size do encode na GPU.",
    )
    parser.add_argument(
        "--chroma-add-batch-size",
        type=int,
        default=5000,
        help="Batch size para gravacao no Chroma.",
    )
    parser.add_argument(
        "--io-workers",
        type=int,
        default=max(4, min(16, multiprocessing.cpu_count())),
        help="Numero de workers para leitura de arquivos.",
    )
    parser.add_argument(
        "--force-recreate",
        action="store_true",
        help="Remove e recria colecoes existentes.",
    )
    parser.add_argument(
        "--download-data",
        action="store_true",
        help="Baixa e extrai data.zip do Hugging Face Hub antes de processar.",
    )
    parser.add_argument(
        "--repo-id",
        default="Algarys/bew_advogados",
        help="Repo ID do dataset no Hugging Face Hub.",
    )
    parser.add_argument(
        "--dataset-filename",
        default="data.zip",
        help="Arquivo compactado do dataset no Hub.",
    )
    parser.add_argument(
        "--dataset-revision",
        default="main",
        help="Revision/branch do dataset no Hub.",
    )
    parser.add_argument(
        "--max-gpu-workers",
        type=int,
        default=0,
        help=(
            "Numero maximo de GPUs a usar em paralelo. "
            "0 = usa todas as disponiveis (padrao)."
        ),
    )
    return parser.parse_args()


def _run_collections_parallel(
    collections: Dict[str, List[str]],
    args: argparse.Namespace,
    num_gpus: int,
) -> None:
    """Distribui coleções entre GPUs disponíveis usando processos separados."""
    args_dict = vars(args)
    ctx = multiprocessing.get_context("spawn")
    processes: List[multiprocessing.Process] = []

    print(f"Multi-GPU: {num_gpus} GPU(s) para {len(collections)} colecoes.")
    for idx, (col_name, folders) in enumerate(collections.items()):
        gpu_id = idx % num_gpus
        p = ctx.Process(
            target=_collection_worker,
            args=(gpu_id, col_name, list(folders), args_dict),
            name=f"worker-gpu{gpu_id}-{col_name}",
        )
        p.start()
        print(f"[SPAWN] '{col_name}' -> GPU {gpu_id} (pid={p.pid})")
        processes.append(p)

    failed: List[str] = []
    for p in processes:
        p.join()
        if p.exitcode != 0:
            failed.append(p.name)

    if failed:
        raise RuntimeError(f"Colecoes com falha: {', '.join(failed)}")


def main() -> None:
    args = parse_args()
    maybe_download_data(args)

    base_path = Path(args.base_path)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    if not base_path.exists():
        raise FileNotFoundError(f"Pasta base nao encontrada: {base_path}")

    num_gpus_available = torch.cuda.device_count() if torch.cuda.is_available() else 0
    max_workers = args.max_gpu_workers if args.max_gpu_workers > 0 else num_gpus_available
    num_gpus = max(1, max_workers)

    config = build_config(args)
    print("=" * 72)
    print("EMBEDDING PIPELINE GPU")
    print("=" * 72)
    print(f"Modelo: {config.model_name}")
    print(f"GPUs disponíveis: {num_gpus_available} | Workers: {num_gpus}")
    print(f"Chunk size/overlap: {args.chunk_size}/{args.chunk_overlap}")
    print(f"Batch encode: {config.batch_size}")
    print(f"Saida: {output_dir.resolve()}")

    if args.mode == "full":
        # Coleção única — sempre usa uma GPU
        model = SentenceTransformer(config.model_name, device=config.device)
        if config.device == "cuda":
            try:
                model.half()
            except RuntimeError as exc:
                print(
                    "[AVISO] fp16 indisponivel, usando fp32. "
                    f"{type(exc).__name__}: {exc}"
                )
        folders = sorted([p.name for p in base_path.iterdir() if p.is_dir()])
        create_collection(
            model=model,
            base_path=base_path,
            output_dir=output_dir,
            collection_name="doutrinas_full",
            folders=folders,
            config=config,
            args=args,
        )
    else:
        collections: Dict[str, List[str]] = {
            "banco_geral": PASTAS_BANCO_GERAL,
            "agente_civil": list(dict.fromkeys(PASTAS_BANCO_GERAL + PASTAS_POR_AGENTE["civil"])),
            "agente_penal": list(dict.fromkeys(PASTAS_BANCO_GERAL + PASTAS_POR_AGENTE["penal"])),
            "agente_trabalhista": list(
                dict.fromkeys(PASTAS_BANCO_GERAL + PASTAS_POR_AGENTE["trabalhista"])
            ),
            "agente_tributario": list(
                dict.fromkeys(PASTAS_BANCO_GERAL + PASTAS_POR_AGENTE["tributario"])
            ),
            "agente_empresarial": list(
                dict.fromkeys(PASTAS_BANCO_GERAL + PASTAS_POR_AGENTE["empresarial"])
            ),
        }

        if num_gpus > 1:
            _run_collections_parallel(collections, args, num_gpus)
        else:
            # Single GPU: carrega modelo uma vez e processa em sequência
            model = SentenceTransformer(config.model_name, device=config.device)
            if config.device == "cuda":
                try:
                    model.half()
                except RuntimeError as exc:
                    print(
                        "[AVISO] fp16 indisponivel, usando fp32. "
                        f"{type(exc).__name__}: {exc}"
                    )
            for collection_name, folders in collections.items():
                create_collection(
                    model=model,
                    base_path=base_path,
                    output_dir=output_dir,
                    collection_name=collection_name,
                    folders=folders,
                    config=config,
                    args=args,
                )

    print("\nConcluido.")


if __name__ == "__main__":
    main()
