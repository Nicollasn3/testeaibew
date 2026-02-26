#!/usr/bin/env python3
"""
Script principal para coleta de dados jurídicos brasileiros usando Selenium.
Coleta CPC, jurisprudência do STF/STJ (2020-2025) e leis especiais.
"""

import sys
import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any

# Adiciona diretório src ao path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))

# Exponha a API FastAPI para uso com `uvicorn main:app`
from app.api.main import app as app


def print_banner():
    """Imprime banner do sistema."""
    print("\n" + "="*70)
    print("🏛️  COLETOR DE DADOS JURÍDICOS BRASILEIROS")
    print("   Sistema de coleta automatizada com Selenium/Undetected Chrome")
    print("   Período: 2020-2025")
    print("="*70)
    print(f"📅 Data: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print("="*70 + "\n")


def collect_all() -> Dict[str, Any]:
    """
    Executa a coleta completa de todos os dados jurídicos.
    
    Returns:
        Dicionário com resultados de todas as coletas
    """
    # Importa coletores apenas quando necessário (evita custo na inicialização da API)
    from src.collectors.cpc_collector import collect_cpc
    from src.collectors.stf_collector_v2 import collect_stf_v2
    from src.collectors.stj_collector_v2 import collect_stj_v2
    from src.collectors.leis_especiais_collector import collect_leis_especiais

    results = {
        "inicio": datetime.now().isoformat(),
        "periodo": "2020-2025",
        "coletas": {}
    }
    
    # 1. Coleta o CPC (prioridade alta)
    print("\n" + "🔷"*30)
    print("ETAPA 1/4: CÓDIGO DE PROCESSO CIVIL")
    print("🔷"*30)
    try:
        results["coletas"]["cpc"] = collect_cpc()
    except Exception as e:
        print(f"❌ Erro fatal na coleta do CPC: {e}")
        results["coletas"]["cpc"] = {"success": False, "error": str(e)}
    
    # 2. Coleta jurisprudência do STF (2020-2025)
    print("\n" + "🔷"*30)
    print("ETAPA 2/4: JURISPRUDÊNCIA DO STF (2020-2025)")
    print("🔷"*30)
    try:
        results["coletas"]["stf"] = collect_stf_v2()
    except Exception as e:
        print(f"❌ Erro fatal na coleta do STF: {e}")
        results["coletas"]["stf"] = {"success": False, "error": str(e)}
    
    # 3. Coleta jurisprudência do STJ (2020-2025)
    print("\n" + "🔷"*30)
    print("ETAPA 3/4: JURISPRUDÊNCIA DO STJ (2020-2025)")
    print("🔷"*30)
    try:
        results["coletas"]["stj"] = collect_stj_v2()
    except Exception as e:
        print(f"❌ Erro fatal na coleta do STJ: {e}")
        results["coletas"]["stj"] = {"success": False, "error": str(e)}
    
    # 4. Coleta leis especiais
    print("\n" + "🔷"*30)
    print("ETAPA 4/4: LEIS ESPECIAIS")
    print("🔷"*30)
    try:
        results["coletas"]["leis_especiais"] = collect_leis_especiais()
    except Exception as e:
        print(f"❌ Erro fatal na coleta de leis especiais: {e}")
        results["coletas"]["leis_especiais"] = {"success": False, "error": str(e)}
    
    results["fim"] = datetime.now().isoformat()
    
    return results


def print_summary(results: Dict[str, Any]):
    """Imprime resumo da coleta."""
    print("\n" + "="*70)
    print("📊 RESUMO FINAL DA COLETA (2020-2025)")
    print("="*70)
    
    # CPC
    cpc = results["coletas"].get("cpc", {})
    cpc_status = "✅" if cpc.get("success") else "❌"
    cpc_artigos = cpc.get("stats", {}).get("total_artigos", 0)
    print(f"\n{cpc_status} CÓDIGO DE PROCESSO CIVIL (CPC)")
    print(f"   Artigos extraídos: {cpc_artigos}")
    
    # STF
    stf = results["coletas"].get("stf", {})
    sumulas_stf = stf.get("sumulas_vinculantes", {})
    rg = stf.get("repercussao_geral", {})
    print(f"\n⚖️  JURISPRUDÊNCIA STF (2020-2025)")
    print(f"   {'✅' if sumulas_stf.get('success') else '❌'} Súmulas Vinculantes: {sumulas_stf.get('total', 0)}")
    print(f"   {'✅' if rg.get('success') else '❌'} Repercussão Geral: {rg.get('total', 0)} temas")
    
    # STJ
    stj = results["coletas"].get("stj", {})
    sumulas_stj = stj.get("sumulas", {})
    repetitivos = stj.get("recursos_repetitivos", {})
    print(f"\n⚖️  JURISPRUDÊNCIA STJ (2020-2025)")
    print(f"   {'✅' if sumulas_stj.get('success') else '❌'} Súmulas: {sumulas_stj.get('total', 0)}")
    print(f"   {'✅' if repetitivos.get('success') else '❌'} Recursos Repetitivos: {repetitivos.get('total', 0)} temas")
    
    # Leis Especiais
    leis = results["coletas"].get("leis_especiais", {})
    print(f"\n📚 LEIS ESPECIAIS")
    print(f"   Coletadas: {leis.get('coletadas', 0)}/{leis.get('total_leis', 0)}")
    
    print("\n" + "="*70)
    print("📁 Dados salvos em: data/banks/")
    print("="*70 + "\n")


def save_report(results: Dict[str, Any]):
    """Salva relatório de coleta em JSON."""
    report_path = PROJECT_ROOT / "data" / "coleta_report.json"
    report_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2, default=str)
        
    print(f"📝 Relatório salvo em: {report_path}")


def main():
    """Função principal."""
    print_banner()
    
    try:
        results = collect_all()
        print_summary(results)
        save_report(results)
        
        print("\n✅ Coleta finalizada com sucesso!")
        
    except KeyboardInterrupt:
        print("\n\n⚠️ Coleta interrompida pelo usuário")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Erro fatal: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
