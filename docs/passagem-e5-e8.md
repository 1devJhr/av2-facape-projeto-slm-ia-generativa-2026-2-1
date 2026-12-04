# Passagem de bastão: o que está pronto (E1–E4) e o que falta (E5–E8)

## Pronto

| Entrega | Onde |
|---------|------|
| E1 | `docs/proposta.md`, `docs/protocolo.md`, `configs/` |
| E2 | `scripts/coletar_corpus.py`, `scripts/processar_corpus.py`, `dados/anotacoes/itens.yaml`, `scripts/construir_splits.py`, `dados/splits/`, `docs/dicionario-de-dados.md` |
| E3 | `prompts/`, `src/inferencia.py`, `src/metricas.py`, `src/executar_rodadas.py` |
| E4 | `experiments/runs.csv` (72 rodadas), `logs/execucao/*.jsonl`, `logs/energia/energia_rodadas.csv`, `scripts/gerar_tabelas_e4.py`, `resultados/tabelas/e4_*`, `resultados/figuras/e4_*`, `docs/resultados-e4.md` |

## Como rodar na sua máquina

1. Python 3.14: `pip install -r requirements.txt`.
2. Baixe o llama.cpp e os 3 GGUF (veja o README) e crie o `.env` a partir do `.env.example`.
3. A GPU é usada automaticamente (`n_gpu_layers: 99`). Sem GPU NVIDIA, use o build `win-cpu-x64` do llama.cpp e coloque `n_gpu_layers: 0` em `configs/modelos.yaml`, registrando isso no diário, porque energia e latência mudam e deixam de ser comparáveis com as rodadas da E4.

## O que falta, por entrega

### E5: RAG + ablação
- Crie `src/rag.py`: chunking (400 tokens, 15% de sobreposição) sobre `dados/processado/artigos.csv`, embeddings `bge-m3` locais e top-k = 3 por cosseno normalizado.
  - Dá para servir o bge-m3 GGUF com `llama-server --embedding`.
- Em `src/executar_rodadas.py`, adicione o cenário `rag`: antes de `montar_mensagens`, recupere os trechos e inclua-os no prompt com a instrução "responda só com base nisto".
- Rode `python -m src.executar_rodadas --cenarios rag` (36 rodadas).
- Ablação: k ∈ {1, 3, 5}, tamanho do chunk, com e sem re-ranking. Calibre na **validação**, nunca no teste.
- Escreva `docs/rag.md`.

### E6: LoRA/QLoRA + avaliação humana cega
- Monte `dados/splits/treino.csv` com artigos que **não** aparecem no teste (veja a coluna `fonte` do `teste.csv`).
- Treine com QLoRA (r = 16, α = 32, 2 épocas; pode ser no Colab), converta o adaptador para GGUF e passe `--lora` ao llama-server. Isso exige um pequeno ajuste em `ServidorLlama`.
- Rode o cenário `lora` (36 rodadas).
- Avaliação humana: `resumo_tecnico` e `texto_formal`, com saídas embaralhadas e ≥ 2 avaliadores por item. Rubrica em `resultados/avaliacao-humana/rubrica.md`. Meta: kappa ponderado ≥ 0,60.

### E7: energia, custo, água, GUS e estatística
- Os fatores de tarifa, câmbio e água em `configs/experimento-base.yaml` são **valores de referência**: troque pela conta de luz real e pela PTAX, cite as fontes e recalcule. A energia bruta está no runs.csv; custo e água são derivados.
- GUS nos 3 perfis (`configs/gus-perfis.yaml`), normalização min–max por tarefa sobre as 144 rodadas, análise de sensibilidade de ±0,10 e fronteira de Pareto.
- IC95 por bootstrap e testes pareados, como em `scripts/gerar_tabelas_e4.py`.

### E8: artigo, slides, pacote e defesa
- Artigo IMRaD em `artigo/`. Todo número precisa vir do `runs.csv`.
- Slides de 10 minutos em `slides/`.
- Dockerfile com imagem de tag fixa (nunca `:latest`), Makefile com `make repro` e README final.
- Cada integrante precisa saber explicar qualquer parte.

## Pontos de atenção
- **Nunca** commitar `dados/bruto/`, `.env` nem arquivos `.gguf`, `.safetensors` ou `.bin` (já estão no `.gitignore`).
- Qualquer mudança de parâmetro vai para `docs/diario-experimental.md`.
- O número do grupo e a data de congelamento ainda estão em aberto na proposta e no protocolo.
