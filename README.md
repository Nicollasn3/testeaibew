# Banco de Dados Jurídicos Brasileiros para RAG

Este repositório contém dados jurídicos brasileiros coletados e organizados para uso em sistemas RAG (Retrieval-Augmented Generation).

## 📁 Estrutura dos Dados

```
data/banks/
├── banco_geral/              # Constituição e Normas Estruturantes
│   ├── constituicao/         # Constituição Federal (1.169 artigos)
│   ├── adct/                 # ADCT completo
│   ├── emendas_constitucionais/  # 138 Emendas Constitucionais
│   └── lindb/                # LINDB (16 artigos)
│
├── leis_codigos/             # Códigos e Leis
│   └── codigos/              # 6 Códigos principais
│       ├── codigo_civil/
│       ├── codigo_penal/
│       ├── cpp/              # Código de Processo Penal
│       ├── clt/              # Consolidação das Leis do Trabalho
│       ├── ctn/              # Código Tributário Nacional
│       └── cdc/              # Código de Defesa do Consumidor
│
├── jurisprudencia_stf/       # Jurisprudência do STF
│   ├── sumulas_vinculantes/
│   ├── repercussao_geral/
│   └── decisoes/
│
├── jurisprudencia_stj/       # Jurisprudência do STJ
│   ├── sumulas/
│   └── recursos_repetitivos/
│
├── jurisprudencia_tribunais/ # Outros Tribunais
│   ├── tst/                  # Tribunal Superior do Trabalho
│   └── tse/                  # Tribunal Superior Eleitoral
│
├── doutrina/                 # Doutrina Aberta
│   ├── artigos/              # SciELO (42 artigos)
│   ├── teses/                # BDTD (3 teses)
│   └── dissertacoes/         # Repositórios públicos
│
└── lexml/                    # Dados do LexML
    ├── normas/               # 15 normas
    ├── jurisprudencia/
    └── codigos/
```

## 📊 Estatísticas

- **Total de arquivos:** ~169 arquivos
- **Tamanho total:** ~25 MB
- **Constituição:** 1.169 artigos extraídos
- **Emendas Constitucionais:** 138 coletadas
- **Códigos:** 6 códigos principais
- **Doutrina:** 42 artigos + 3 teses

## 📝 Formatos de Dados

- **TXT:** Texto limpo, pronto para processamento
- **HTML:** Versão original para referência
- **JSON:** Dados estruturados (artigos, súmulas, etc.)

## 🎯 Uso para RAG

Os dados estão organizados em bancos especializados, facilitando:
- Indexação por tipo de documento
- Busca semântica por área jurídica
- RAG especializado por domínio

## ⚠️ Nota

Este banco contém dados coletados automaticamente. Para dados mais completos, especialmente jurisprudência do STF e STJ, consulte o arquivo `RELATORIO_FALTANTE.md` para instruções de coleta manual.

## 📄 Licença

Dados públicos brasileiros - uso educacional e de pesquisa.

## 🚀 Template RunPod (execução automática)

Este projeto inclui um template pronto para rodar embeddings automaticamente no RunPod:

- Script de entrada: `run_embed.sh`
- Exemplo de variáveis: `runpod.env.example`
- Saída padrão persistente: `/runpod-volume/vectorstores`

### Build da imagem

```bash
docker buildx build --platform linux/amd64 --push -t SEU_USUARIO/testebew-embed:latest .
```

### Configuração do Pod/Template no RunPod

Use a imagem enviada para o registry e configure:

- **Container Image:** `SEU_USUARIO/testebew-embed:latest`
- **Container Disk:** pelo menos 20 GB
- **Volume Mount Path:** `/runpod-volume`
- **Environment Variables:** copie de `runpod.env.example`

Observação: esta imagem foi preparada para GPUs novas como RTX 5090
(base `pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime`).

Variável obrigatória:

- `HF_TOKEN`

Com isso, ao iniciar o pod, o `CMD` executa automaticamente:

```bash
/app/run_embed.sh
```
