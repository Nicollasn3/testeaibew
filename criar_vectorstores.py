"""
Script para criar e persistir todos os VectorStores usados pelo Router e pelos
agentes especialistas. Execute na raiz do projeto:

  python criar_vectorstores.py

Os vectorstores são salvos em data/vectorstores/. Nas próximas execuções do
chat (Streamlit) ou do worker Temporal, eles serão carregados do disco.

Opções:
  --forcar-recriacao   Recria todos os vectorstores do zero (ignora os já existentes)
  -q, --quiet          Reduz saída (apenas resumo)
"""
from __future__ import annotations
import argparse
import os
import sys
from huggingface_hub import hf_hub_download
import zipfile

# Garante que a raiz do projeto está no path
_RAIZ = os.path.abspath(os.path.dirname(__file__))
if _RAIZ not in sys.path:
    sys.path.insert(0, _RAIZ)

from dotenv import load_dotenv
load_dotenv()

token_hf = os.getenv("HF_TOKEN")

def _baixar_data():
    
    arquivo = hf_hub_download(
        repo_id="Algarys/bew_advogados",
        repo_type="dataset",
        filename="data.zip",
        revision="main",
        local_dir=_RAIZ,
        token=token_hf
    )
    destino_extracao = _RAIZ

    with zipfile.ZipFile(arquivo, "r") as zip_ref:
        zip_ref.extractall(destino_extracao)
    
    os.remove(arquivo)

from app.agents.tools.retriever import (
    VECTORSTORE_PERSIST_DIR,
    criarRetrieverBancoGeral,
    criarRetrieverPorAgente,
    listar_vectorstores_persistidos,
)

def main() -> None:
    
    parser = argparse.ArgumentParser(
        description="Cria e persiste os VectorStores para o assistente jurídico."
    )
    
    parser.add_argument(
        "--forcar-recriacao",
        action="store_true",
        help="Recria todos os vectorstores do zero",
    )
    
    parser.add_argument(
        "-q", "--quiet",
        action="store_true",
        help="Menos saída no console",
    )
    
    args = parser.parse_args()
    mostrar = not args.quiet

    print("=" * 60)
    print("CRIANDO VECTORSTORES (e persistindo em disco)")
    print("=" * 60)
    print(f"Diretório de persistência: {os.path.abspath(VECTORSTORE_PERSIST_DIR)}")
    if args.forcar_recriacao:
        print("Modo: FORÇAR RECRIAÇÃO (todos serão recriados)")
    else:
        print("Modo: criar apenas os que ainda não existem")
    print()

    forcar = args.forcar_recriacao

    _baixar_data()

    # 1. Banco Geral (usado pelo Router)
    print("\n[1/6] Banco Geral (Router)...")
    criarRetrieverBancoGeral(mostrar_progresso=mostrar, forcar_recriacao=forcar)

    # 2–6. Agentes especialistas
    agentes = ["civil", "penal", "trabalhista", "tributario", "empresarial"]
    for i, nome in enumerate(agentes, start=2):
        print(f"\n[{i}/6] {nome.capitalize()}...")
        criarRetrieverPorAgente(
            nome,
            mostrar_progresso=mostrar,
            forcar_recriacao=forcar,
        )

    # Resumo
    colecoes = listar_vectorstores_persistidos()
    print("\n" + "=" * 60)
    print("VECTORSTORES PERSISTIDOS")
    print("=" * 60)
    print(f"Pasta: {os.path.abspath(VECTORSTORE_PERSIST_DIR)}")
    print(f"Coleções: {len(colecoes)}")
    for c in sorted(colecoes):
        print(f"  - {c}")
    print("=" * 60)
    print("Pronto. Use o chat (Streamlit) ou o worker Temporal; eles carregarão do disco.")
    print()

if __name__ == "__main__":
    main()
