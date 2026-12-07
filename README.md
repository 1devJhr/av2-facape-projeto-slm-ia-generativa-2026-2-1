# SLMs Sustentáveis para P&D e Inovação (ODS 9.5)

Projeto AV2 — Laboratório de IA Generativa (LabIA), FACAPE 2026.2.
**Integrantes:** João Gabriel de Souza Costa · João Henrique Marques dos Reis

Pergunta: um SLM local (1,5B–3B, quantizado) com few-shot, RAG ou LoRA alcança ≥ 90% da qualidade de um modelo aberto maior (7B), com menos energia, custo, água e latência, em tarefas de orientação sobre o marco legal brasileiro de CT&I?

## Entregáveis finais

- **Artigo:** [artigo/artigo.pdf](artigo/artigo.pdf) (fonte em [artigo/artigo.md](artigo/artigo.md))
- **Slides:** [slides/apresentacao.pptx](slides/apresentacao.pptx) (24 slides; fontes Electrolize e Cairo)
- **Roteiro da defesa:** [docs/defesa.md](docs/defesa.md)
- **Reprodução em um comando:** `make repro` (ou `python scripts/repro.py`)

**Resultado em uma linha:** o melhor SLM alcança 90% do 7B em 2 de 4 tarefas (QA e resumo) gastando 36–62% da energia; no GUS, um SLM vence o 7B nas 12 combinações de tarefa e perfil.

## Documentos

- [Proposta](docs/proposta.md)
- [Protocolo congelado](docs/protocolo.md)
- [Diário experimental](docs/diario-experimental.md)
- [Dicionário de dados](docs/dicionario-de-dados.md)
- [Resultados da E4](docs/resultados-e4.md)
- [RAG e ablação (E5)](docs/rag.md)
- [Resultados da E5](docs/resultados-e5.md)
- [Resultados da E6](docs/resultados-e6.md)
- [Resultados da E7](docs/resultados-e7.md)
- Configs: [experimento](configs/experimento-base.yaml) · [modelos](configs/modelos.yaml) · [perfis GUS](configs/gus-perfis.yaml)

## Estrutura

```
configs/      parâmetros congelados (YAML)
dados/        bruto/ (fora do Git), processado/, splits/
docs/         proposta, protocolo, diário, dicionário de dados, RAG
prompts/      prompts versionados por tarefa e cenário
src/          inferência, métricas, GUS
scripts/      geração de tabelas, figuras e do treino do LoRA
notebooks/    treino QLoRA no Colab (E6)
experiments/  runs.csv (uma linha por rodada)
logs/         execucao/, energia/, custo/
resultados/   metricas/, tabelas/, figuras/, avaliacao-humana/
artigo/       artigo.md (fonte) e artigo.pdf
slides/       apresentacao.pptx (o que será apresentado)
Dockerfile    contêiner para o make repro (sem GPU)
Makefile      alvos repro, docker-repro, artigo, fumaca, rodadas
```

## Ambiente

```bash
python3.14 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # ajuste os caminhos dos modelos e do llama.cpp
```

### Modelos e llama.cpp (fora do Git)

1. Baixe o llama.cpp `b12991` para Windows com CUDA 13.5 (`llama-b12991-bin-win-cuda-13.5-x64.zip` + `cudart-llama-bin-win-cuda-13.5-x64.zip`) em https://github.com/ggml-org/llama.cpp/releases e extraia os dois na pasta de `LABIA_DIR_LLAMA`.
2. Baixe os 3 GGUF listados em [configs/modelos.yaml](configs/modelos.yaml) para `LABIA_DIR_MODELOS` e confira o SHA-256.
3. Para a E5, baixe também o `embedder` (bge-m3) e o `reranker` (bge-reranker-v2-m3) do mesmo arquivo. O executor confere os hashes deles.

## Reprodução rápida (sem GPU)

Todas as 53 tabelas, a análise da avaliação humana e as figuras saem do `experiments/runs.csv`, dos logs e das planilhas versionadas. Para regenerar tudo e conferir com o que está no Git:

```bash
make repro                 # ou: python scripts/repro.py
make docker-repro          # o mesmo num contêiner limpo (python:3.14.10-slim; testado em 07/12/2026)
```

O `repro.py` falha se alguma tabela mudar; diferença em PNG só gera aviso (o matplotlib pode variar entre sistemas).

Outro alvo: `make artigo` (pandoc + xelatex).

## Reprodução completa (com GPU)

```bash
python scripts/coletar_corpus.py          # E2: baixa os atos para dados/bruto/
python scripts/processar_corpus.py        # E2: limpa e segmenta -> dados/processado/artigos.csv
python scripts/construir_splits.py        # E2: gera e valida dados/splits/
python -m src.executar_rodadas --cenarios zero_shot few_shot   # E4: 72 rodadas -> experiments/runs.csv
python scripts/gerar_tabelas_e4.py        # E4: tabelas e figuras a partir do runs.csv
python scripts/ablacao_rag.py             # E5: ablação da recuperação (só validação)
python -m src.executar_rodadas --cenarios rag   # E5: 36 rodadas -> experiments/runs.csv
python scripts/gerar_tabelas_e5.py        # E5: tabelas e figuras do rag a partir do runs.csv
python scripts/construir_treino.py        # E6: treino do LoRA por destilação (usa o 7B)
# notebooks/treinar_qlora.ipynb (Colab)   # E6: adaptadores QLoRA -> GGUF
python -m src.executar_rodadas --cenarios lora  # E6: 36 rodadas -> experiments/runs.csv
python scripts/preparar_avaliacao_humana.py  # E6: planilhas cegas
python scripts/analisar_avaliacao_humana.py  # E6: kappa e notas por modelo
python scripts/gerar_tabelas_e6.py        # E6: tabelas e figura do lora
python scripts/gerar_tabelas_e7.py        # E7: custo, água, GUS, Pareto e H1 final
```

O executor é retomável: rodadas já registradas com `status=ok` são puladas. Teste de fumaça (não grava no runs.csv; logs em `logs/fumaca/`, fora do Git): `python -m src.executar_rodadas --modelos qwen2.5-1.5b-instruct-q4_k_m --seeds 13 --limite-itens 2`.

## Status das entregas

| Entrega | Status |
|---------|--------|
| E1 — Proposta e protocolo | pronto: protocolo 1.0.0 congelado em 04/12/2026 |
| E2 — Corpus, splits e dicionário | pronto |
| E3 — Prompts, inferência e métricas | pronto |
| E4 — Baseline + SLMs zero/few-shot | pronto: 72 rodadas, ver [resultados](docs/resultados-e4.md) |
| E5 — RAG + ablação | pronto: 36 rodadas, ver [resultados](docs/resultados-e5.md) |
| E6 — LoRA/QLoRA + avaliação humana | pronto: 36 rodadas e avaliação humana, ver [resultados](docs/resultados-e6.md) |
| E7 — Energia, custo, água, GUS, estatística | pronto: ver [resultados](docs/resultados-e7.md) |
| E8 — Artigo, slides, pacote, defesa | pronto: [artigo](artigo/artigo.pdf), [slides](slides/apresentacao.pptx), `make repro`, [roteiro da defesa](docs/defesa.md) |
