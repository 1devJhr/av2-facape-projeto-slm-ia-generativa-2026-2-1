# Resultados da E4: baseline + SLMs (zero-shot e few-shot)

**72 rodadas** = 3 modelos × 4 tarefas × 2 cenários × 3 seeds (13, 29, 47), executadas em 2026-12-04 numa RTX 3060 12 GB (llama.cpp b12991, CUDA 13.5). Cada rodada processa os 12 itens de teste da tarefa.

Todos os números abaixo saem de `experiments/runs.csv` e `logs/execucao/` pelo `scripts/gerar_tabelas_e4.py`:

- Tabelas: `resultados/tabelas/e4_qualidade_eficiencia.*`, `e4_razao_slm_baseline.*`, `e4_zero_vs_few.*`
- Figuras: `resultados/figuras/e4_qualidade.png`, `e4_qualidade_vs_energia.png`

## 1. Qualidade (Q, média nas 3 seeds)

| Tarefa (métrica) | Cenário | Qwen2.5-7B (baseline) | Llama-3.2-3B | Qwen2.5-1.5B |
|---|---|---|---|---|
| classificação (Macro-F1) | zero-shot | 1,000 | 0,752 | 0,575 |
| | few-shot | 1,000 | 0,757 | 0,709 |
| QA factual (F1 de tokens) | zero-shot | 0,135 | 0,175 | 0,137 |
| | few-shot | 0,250 | 0,216 | 0,205 |
| resumo técnico (ROUGE-L) | zero-shot | 0,500 | 0,485 | 0,428 |
| | few-shot | 0,520 | 0,483 | 0,466 |
| texto formal (automática) | zero-shot | 0,643 | 0,275 | 0,432 |
| | few-shot | 0,666 | 0,541 | 0,547 |

## 2. Eficiência (média por item)

| Modelo | Energia total nas 24 rodadas | Latência média por item |
|---|---|---|
| Qwen2.5-7B | 26,3 Wh | 1.618 ms |
| Llama-3.2-3B | 17,6 Wh | 1.107 ms |
| Qwen2.5-1.5B | 7,7 Wh | 569 ms |

O Qwen2.5-1.5B gasta cerca de **3,4× menos energia** e é cerca de **2,8× mais rápido** que o baseline. As 72 rodadas consumiram 51,6 Wh no total. Custo e água são derivados da energia com fatores de referência (ver `configs/experimento-base.yaml`), que a E7 deve refinar.

## 3. Hipóteses

**H1 (SLM ≥ 90% do baseline).** Razão Q_SLM/Q_baseline com IC95 por bootstrap (10.000 reamostragens de itens):

- **Pela estimativa pontual**, o Llama-3.2-3B passa de 90% no resumo (0,97 no zero-shot e 0,93 no few-shot). Os dois SLMs passam no QA zero-shot, mas nesse cenário o próprio baseline é fraco (0,135).
- **Com IC95**, nenhuma combinação garante ≥ 0,90 no limite inferior. Com 12 itens por tarefa, os intervalos são largos.
- **Classificação e texto formal** são onde o baseline de 7B mais se distancia.
- Até aqui, com zero-shot e few-shot apenas, H1 **não se confirma**. RAG (E5) e LoRA (E6) ainda podem mudar isso.

**H2 (few-shot melhora as tarefas de formato rígido).**

- Few-shot aumentou Q do texto formal em todos os modelos. O maior ganho foi no Llama-3.2-3B, de 0,27 para 0,54 por item, com Wilcoxon p = 0,0005 e p de Holm = 0,006, o único resultado significativo após a correção.
- Na classificação, os ganhos foram pequenos e não significativos.
- H2 se confirma **parcialmente**: forte no texto formal, nulo na classificação.

## 4. Observações de formato

- **Llama-3.2-3B, zero-shot:** schema válido em só 5,5% dos itens de texto formal. Ele devolve `palavras_chave` como texto em vez de lista e, às vezes, JSON inválido; a nova tentativa com mensagem de correção quase não ajuda. Na classificação, omite `confianca` em cerca de 25–30% dos itens. Com few-shot, o schema do texto formal sobe para 97%.
- **Qwen2.5-7B:** 100% de schema válido em todas as tarefas e cenários.

## 5. Limitações a declarar

- **QA factual:** o F1 de tokens é baixo para todos os modelos, inclusive o baseline, porque os modelos respondem com mais palavras que o gabarito curto. A métrica subestima respostas corretas e deve ser complementada pela avaliação humana (E6).
- **Texto formal:** a métrica da E4 é automática (schema, tema, urgência, palavras-chave e base legal). A rubrica humana entra na E6.
- **Energia:** medida pelo CodeCarbon no modo máquina (CPU, GPU via NVML e RAM). Inclui o consumo de fundo do PC durante a rodada.
- **Tamanho:** 12 itens por tarefa dão pouco poder estatístico; por isso a decisão se apoia em IC95, não em médias pontuais.
