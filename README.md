# SLMs Sustentáveis para P&D e Inovação (ODS 9.5)

Projeto AV2 — Laboratório de IA Generativa (LabIA), FACAPE 2026.2.
**Integrantes:** João Gabriel de Souza Costa · João Henrique Marques dos Reis

Pergunta: um SLM local (1,5B–3B, quantizado) com few-shot, RAG ou LoRA alcança ≥ 90% da qualidade de um modelo aberto maior (7B), com menos energia, custo, água e latência, em tarefas de orientação sobre o marco legal brasileiro de CT&I?

## Documentos

- [Proposta](docs/proposta.md)
- [Protocolo congelado](docs/protocolo.md)
- [Diário experimental](docs/diario-experimental.md)
- Configs: [experimento](configs/experimento-base.yaml) · [modelos](configs/modelos.yaml) · [perfis GUS](configs/gus-perfis.yaml)

## Estrutura

```
configs/      parâmetros congelados (YAML)
dados/        bruto/ (fora do Git), processado/, splits/
docs/         proposta, protocolo, diário, dicionário de dados, RAG
prompts/      prompts versionados por tarefa e cenário
src/          inferência, métricas, GUS
scripts/      geração de tabelas e figuras
experiments/  runs.csv (uma linha por rodada)
logs/         execucao/, energia/, custo/
resultados/   metricas/, tabelas/, figuras/, avaliacao-humana/
artigo/ slides/
```

## Ambiente

```bash
python3.14 -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # ajuste os caminhos dos modelos e do llama.cpp
```

## Status das entregas

| Entrega | Status |
|---------|--------|
| E1 — Proposta e protocolo | em revisão (falta congelar data e fatores de eficiência) |
| E2 — Corpus, splits e dicionário | pendente |
| E3 — Prompts, inferência e métricas | pendente |
| E4 — Baseline + SLMs zero/few-shot | pendente |
| E5 — RAG + ablação | pendente |
| E6 — LoRA/QLoRA + avaliação humana | pendente |
| E7 — Energia, custo, água, GUS, estatística | pendente |
| E8 — Artigo, slides, pacote, defesa | pendente |
