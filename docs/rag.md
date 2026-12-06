# E5 — Cenário RAG e ablação

## 1. Objetivo

Testar se dar ao modelo os artigos de lei relevantes, recuperados do próprio corpus, aproxima os SLMs do baseline de 7B (H1), e quanto isso custa em latência e energia. O RAG é o 3º dos 4 cenários da matriz (protocolo §2): 3 modelos × 4 tarefas × 3 seeds = **36 rodadas**.

## 2. Desenho

| Etapa | Escolha | Onde |
|-------|---------|------|
| Base de conhecimento | os 523 artigos de `dados/processado/artigos.csv` (5 atos) | `src/rag.py` → `ler_artigos` |
| Fragmentação | janelas de 400 tokens com 15% de sobreposição, medidas com o tokenizador do próprio bge-m3; **um trecho nunca cruza dois artigos**, então todo trecho tem uma fonte única (ex.: `L10973-art13`) | `fragmentar` |
| Embeddings | `bge-m3` Q8_0 (GGUF, MIT), servido por um segundo `llama-server --embedding --pooling cls` na porta 8081 | `configs/modelos.yaml` → `embedder` |
| Busca | cosseno sobre vetores normalizados (produto interno), top-k = 3 | `Indice.buscar` |
| Reranking | opcional: `bge-reranker-v2-m3` reordena os 20 melhores do cosseno; **desligado** no cenário até a ablação indicar o contrário | `Recuperador`, `reranking` no YAML |
| Consulta | a própria entrada do item; entradas longas (resumo e classificação recebem o artigo inteiro) são cortadas em 1.024 tokens | `limite_consulta_tokens` |
| Prompt | mesmo system prompt dos outros cenários; o bloco de `prompts/contexto_rag_v1.txt` com os trechos numerados e a referência (lei, artigo) entra antes do pedido do usuário. Sem exemplos few-shot | `montar_mensagens(contexto=...)` |
| Versão do prompt | `<tarefa>_v1+contexto_rag_v1` na coluna `prompt_versao` do runs.csv | `executar_rodada` |

### Medição (protocolo §6)

- O índice é montado **uma vez, antes das rodadas**, e guardado em `.cache/rag/` (fora do Git). Esse custo único fica fora da energia das rodadas e é declarado como limitação.
- A recuperação de cada item (tokenizar a consulta, gerar o embedding, buscar e, se houver, reranquear) **entra na latência do item e na energia da rodada**.
- O servidor do embedder fica no ar durante todas as rodadas rag. Por isso o cenário `rag` **roda sozinho** (`--cenarios rag`): misturado com outros cenários, o consumo ocioso do embedder entraria na energia deles. O executor recusa a mistura.
- O SHA-256 do embedder e do reranker é conferido antes de subir o servidor.

### Registro por item (`logs/execucao/<run_id>.jsonl`)

Além dos campos da E4: `recuperados` (fontes dos k trechos), `notas_recuperacao`, `latencia_rec_ms` e `fonte_recuperada` (se o artigo-fonte do item veio entre os k; `null` para itens sem fonte). Na linha do runs.csv, a coluna `observacao` traz k, chunk, reranking e a taxa de acerto da fonte na rodada.

## 3. Ablação (só na validação)

`scripts/ablacao_rag.py` avalia **a recuperação, sem gerar texto**, nos 16 itens de `dados/splits/validacao.csv`, variando:

- top-k ∈ {1, 3, 5}
- tamanho do trecho ∈ {200, 400, 800} tokens
- sem e com reranking

Métricas: **acerto@k** (o artigo-fonte do item está entre os k primeiros trechos) e **MRR**. Saídas em `resultados/tabelas/e5_ablacao_recuperacao.*` e `e5_ablacao_por_tarefa.*`.

Por que medir a recuperação e não a qualidade final: a ablação completa com geração custaria 3 modelos × 18 configurações × 16 itens, e a validação tem só 4 itens por tarefa, o que daria uma estimativa de Q muito ruidosa. A recuperação isola a parte que a ablação altera e é barata. Se o tempo permitir, a configuração escolhida e a padrão podem ser comparadas também com geração, sempre na validação.

**Regra de decisão:** mantém-se a configuração do protocolo (chunk 400, k = 3, sem reranking), a menos que outra configuração aumente o acerto@3 em pelo menos 2 itens (0,125) na validação. Qualquer troca é registrada no diário e no YAML **antes** das 36 rodadas no teste.

**Limitação conhecida:** nos itens de resumo e classificação a consulta é o próprio artigo, então a recuperação tende a achar o próprio artigo no topo. A tabela por tarefa mostra isso separadamente; a análise de H1 deve olhar QA e texto formal, onde a recuperação de fato traz informação nova.

## 4. Resultado da ablação e decisão

Tabelas completas em `resultados/tabelas/e5_ablacao_recuperacao.md` e `e5_ablacao_por_tarefa.md` (geradas por `scripts/ablacao_rag.py`).

- O acerto@3 ficou em 0,938 (15 de 16 itens) em todas as configurações sem reranker; nenhuma atingiu o ganho mínimo de 0,125 da regra de decisão.
- O reranker não aumentou o acerto@3 e multiplicou a latência da consulta por cerca de 20 (de ~30 ms para 580–830 ms).
- Resumo e classificação acertam a fonte em 100% dos casos, como esperado (a consulta é o próprio artigo). QA acerta 100% no top-3. **Texto formal é o ponto fraco**: só 1 de 4 consultas traz o artigo-fonte em 1º lugar, e 3 de 4 no top-3, porque a consulta descreve uma situação e não cita a lei.

**Decisão:** mantida a configuração do protocolo, com trecho de 400 tokens, k = 3 e sem reranking (registrado no diário em 2026-12-06). As latências da ablação foram medidas no notebook de desenvolvimento e só servem para comparar configurações entre si.

## 5. Como rodar

```bash
# 1. Modelos auxiliares (fora do Git, na pasta de LABIA_DIR_MODELOS)
curl -LO https://huggingface.co/gpustack/bge-m3-GGUF/resolve/main/bge-m3-Q8_0.gguf
curl -LO https://huggingface.co/gpustack/bge-reranker-v2-m3-GGUF/resolve/main/bge-reranker-v2-m3-Q8_0.gguf

# 2. Teste de fumaça (nada vai para o runs.csv; logs em logs/fumaca/)
python -m src.executar_rodadas --cenarios rag --modelos qwen2.5-1.5b-instruct-q4_k_m --seeds 13 --limite-itens 2

# 3. Ablação na validação
python scripts/ablacao_rag.py

# 4. Rodadas oficiais, na máquina de referência da E4 (RTX 3060 12 GB)
python -m src.executar_rodadas --cenarios rag
```

As rodadas oficiais precisam ser feitas na mesma máquina da E4, para energia e latência serem comparáveis (protocolo §6).
