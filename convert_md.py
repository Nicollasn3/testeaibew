"""
Script de teste para parsing de PDFs usando PyMuPDF (pymupdf4llm).
Focado em alta velocidade para grandes volumes de Doutrinas.
"""

import os
import sys
import json
import argparse
import warnings
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Optional
from tqdm import tqdm
from concurrent.futures import ThreadPoolExecutor, as_completed

# Suprimir warnings
warnings.filterwarnings("ignore")

# Importações do PyMuPDF otimizado para LLM
try:
    import pymupdf4llm
    import pymupdf  # PyMuPDF (usar pymupdf em vez de fitz para evitar conflitos)
except ImportError:
    print("=" * 60)
    print("ERRO: Biblioteca 'pymupdf4llm' ou 'pymupdf' não encontrada!")
    print("=" * 60)
    print("\nInstale com:")
    print("  pip install pymupdf4llm")
    sys.exit(1)

# =============================================================================
# CONFIGURAÇÃO
# =============================================================================

BASE_DOUTRINAS_PATH = Path("data/Doutrinas")
OUTPUT_DIR = Path("data/pymupdf_output")

def listar_pdfs(pasta_base: Path, pasta_especifica: Optional[str] = None) -> List[Path]:
    if pasta_especifica:
        pasta_alvo = pasta_base / pasta_especifica
        if not pasta_alvo.exists():
            return []
        pasta_base = pasta_alvo
    
    return sorted(list(pasta_base.rglob("*.pdf")) + list(pasta_base.rglob("*.PDF")))

def processar_pdf_fast(caminho_pdf: Path) -> Dict:
    """
    Processa um único PDF usando PyMuPDF (Extremamente rápido).
    """
    # Calcula o caminho relativo para preservar a estrutura de diretórios
    try:
        pasta_relativa = caminho_pdf.parent.relative_to(BASE_DOUTRINAS_PATH)
    except ValueError:
        pasta_relativa = Path(caminho_pdf.parent.name)
    
    resultado = {
        "arquivo": str(caminho_pdf),
        "nome": caminho_pdf.name,
        "pasta_relativa": pasta_relativa,
        "sucesso": False,
        "erro": None,
        "num_paginas": 0,
        "conteudo": None,
        "tempo_processamento": 0
    }
    
    inicio = datetime.now()
    
    try:
        # Abrir apenas para metadados rápidos
        with pymupdf.open(str(caminho_pdf)) as doc:
            resultado["num_paginas"] = len(doc)
        
        resultado["conteudo"] = pymupdf4llm.to_markdown(
            str(caminho_pdf),
            write_images=False
        )
        
        resultado["sucesso"] = True
        
    except Exception as e:
        resultado["erro"] = f"{type(e).__name__}: {str(e)[:200]}"
    
    resultado["tempo_processamento"] = (datetime.now() - inicio).total_seconds()
    
    return resultado

def salvar_resultado(resultado: Dict, output_dir: Path, formato: str = "markdown"):
    if not resultado["sucesso"] or not resultado["conteudo"]:
        return
    
    pasta_saida = output_dir / resultado["pasta_relativa"]
    pasta_saida.mkdir(parents=True, exist_ok=True)
    
    extensao = ".md" if formato == "markdown" else ".txt"
    arquivo_saida = pasta_saida / f"{Path(resultado['nome']).stem}{extensao}"
    
    with open(arquivo_saida, "w", encoding="utf-8") as f:
        f.write(str(resultado["conteudo"]))

def main():
    
    parser = argparse.ArgumentParser(description="Conversão Ultra-Rápida de PDF para MD")
    parser.add_argument("--limite", "-l", type=int, default=None)
    parser.add_argument("--pasta", "-p", type=str, default=None)
    parser.add_argument("--salvar", "-s", action="store_true")
    parser.add_argument("--threads", "-t", type=int, default=4, help="Número de threads paralelas")
    args = parser.parse_args()
    
    if not BASE_DOUTRINAS_PATH.exists():
        print(f"[ERRO] {BASE_DOUTRINAS_PATH} nao existe.")
        sys.exit(1)
    
    print(f"[*] Listando PDFs em {BASE_DOUTRINAS_PATH}...")
    
    pdfs = listar_pdfs(BASE_DOUTRINAS_PATH, args.pasta)
    if args.limite: pdfs = pdfs[:args.limite]
    
    if args.salvar: OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    print(f"\n[*] Iniciando processamento de {len(pdfs)} arquivos com {args.threads} threads...")
    sys.stdout.flush()
    
    resultados = []
    inicio_total = datetime.now()
    
    # Processamento em paralelo com threads
    with ThreadPoolExecutor(max_workers=args.threads) as executor:
        futures = {executor.submit(processar_pdf_fast, pdf): pdf for pdf in pdfs}
        
        with tqdm(total=len(pdfs), desc="Extraindo", unit="pdf") as pbar:
            for future in as_completed(futures):
                res = future.result()
                resultados.append(res)
                if args.salvar: salvar_resultado(res, OUTPUT_DIR)
                pbar.update(1)

    tempo_total = (datetime.now() - inicio_total).total_seconds()
    sucessos = sum(1 for r in resultados if r["sucesso"])
    falhas = [r for r in resultados if not r["sucesso"]]
    
    print(f"\n{'='*40}")
    print(f"CONCLUIDO EM: {tempo_total:.2f}s")
    print(f"Sucessos: {sucessos}/{len(pdfs)}")
    print(f"Falhas: {len(falhas)}/{len(pdfs)}")
    print(f"Media: {tempo_total/max(len(pdfs),1):.2f}s por PDF")
    print(f"{'='*40}")
    
    # Mostrar resumo de erros
    if falhas:
        print(f"\nRESUMO DE ERROS:")
        erros_agrupados = {}
        for f in falhas:
            erro = f.get("erro", "Erro desconhecido")
            erro_tipo = erro.split(":")[0] if erro else "Desconhecido"
            erros_agrupados[erro_tipo] = erros_agrupados.get(erro_tipo, 0) + 1
        
        for tipo, count in sorted(erros_agrupados.items(), key=lambda x: -x[1]):
            print(f"  - {tipo}: {count} ocorrencias")
        
        # Mostrar primeiros 5 exemplos de erro
        print(f"\nEXEMPLOS DE ERROS (primeiros 5):")
        for f in falhas[:5]:
            print(f"  {f['nome']}")
            print(f"     -> {f.get('erro', 'Sem detalhes')}")

if __name__ == "__main__":
    main()