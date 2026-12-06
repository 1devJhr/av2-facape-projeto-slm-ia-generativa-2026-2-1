# Resultados da E5 — cenário RAG

Todos os números saem de `experiments/runs.csv` e `logs/execucao/*.jsonl` (36 rodadas `rag`, 2026-12-06, mesma máquina da E4) e são gerados por `python scripts/gerar_tabelas_e5.py`. Tabelas em `resultados/tabelas/e5_*`, figuras em `resultados/figuras/e5_*`. Configuração: trecho de 400 tokens, k = 3, sem reranking (decidida na ablação, ver `docs/rag.md`).

## 1. Qualidade por tarefa (Q médio nas 3 seeds)

| Tarefa | Qwen2.5-7B | Qwen2.5-1.5B | Llama-3.2-3B | Efeito do RAG nos SLMs (vs. zero-shot) |
|--------|-----------:|-------------:|-------------:|----------------------------------------|
| qa_factual | 0,363 | 0,390 | 0,373 | **melhora**: +0,25 (Qwen-1.5B) e +0,20 (Llama), por item |
| resumo_tecnico | 0,514 | 0,466 | 0,504 | neutro: +0,02 a +0,04 |
| texto_formal | 0,678 | 0,459 | 0,222 | neutro no Qwen-1.5B; **piora** no Llama vs. few-shot (−0,32) |
| classificacao_tematica | 1,000 | 0,280 | 0,211 | **piora**: acerto por item cai 0,31 (Qwen-1.5B) e 0,47 (Llama) |

Fonte: `e5_qualidade_eficiencia.md` e `e5_rag_vs_zero_few.md`. Na classificação, o Q da rodada é o Macro-F1; o "acerto por item" da comparação pareada é a taxa de acerto.

**Significância.** Com 12 itens por tarefa e correção de Holm sobre as 24 comparações, só uma diferença é significativa a 5%: Llama-3.2-3B em `texto_formal`, rag pior que few-shot (p de Holm = 0,024). As demais, incluindo os ganhos no QA (p bruto de 0,006 a 0,07), não sobrevivem à correção e devem ser descritas como tendências.

## 2. H1: o SLM alcança 90% do baseline com RAG?

Razão Q_SLM / Q_baseline no cenário rag, com IC95 por bootstrap (`e5_razao_slm_baseline.md`):

| Tarefa | Qwen2.5-1.5B | Llama-3.2-3B |
|--------|-------------|--------------|
| qa_factual | 1,07 [0,86; 1,46] | 1,03 [0,90; 1,24] |
| resumo_tecnico | 0,91 [0,83; 0,97] | **0,98 [0,91; 1,06]** |
| texto_formal | 0,68 [0,56; 0,81] | 0,33 [0,20; 0,48] |
| classificacao_tematica | 0,28 [0,14; 0,52] | 0,21 [0,07; 0,38] |

- **Atinge 90% com o IC inteiro acima de 0,90:** só Llama-3.2-3B em resumo.
- **Atinge 90% na estimativa pontual:** os dois SLMs em QA e resumo.
- **Não atinge:** texto formal e classificação.

O RAG nivela QA: com os artigos no prompt, os SLMs empatam com o 7B (o 7B também sobe de 0,135 para 0,363), porque a resposta passa a depender mais de achar o artigo do que do tamanho do modelo.

## 3. Por que a classificação piora nos SLMs

Com os trechos no prompt, os SLMs classificam o contexto em vez do dispositivo pedido. As predições concentram-se em `financiamento_fomento`: 26 de 36 no Llama e 19 de 36 no Qwen-1.5B, contra 6 de 36 no 7B. O trecho mais recuperado em todo o teste é o art. 2º da Lei 13.243/2016, que reescreve vários artigos da Lei de Inovação: ele aparece em 26 das 144 posições recuperadas (18%). Funciona como um "documento-ímã", e o seu tema dominante (fomento) contamina a resposta dos modelos pequenos. O 7B ignora o ruído e mantém Q = 1,0.

Na classificação e no resumo a entrada já é o próprio artigo, então o RAG não traz informação nova, só distração. Isso era esperado no desenho (`docs/rag.md`, §3) e agora está medido.

## 4. Recuperação no teste (descritivo)

| Tarefa | Fonte entre os 3 trechos | Q com acerto / sem acerto (Qwen-1.5B) |
|--------|-------------------------:|---------------------------------------|
| classificacao_tematica | 100% | — |
| resumo_tecnico | 100% | — |
| qa_factual | 73% (8 de 11) | 0,49 / 0,13 |
| texto_formal | 33% (4 de 12) | 0,53 / 0,42 |

No QA, quando a fonte certa vem, o Q dos três modelos fica entre 0,46 e 0,49; quando não vem, cai para 0,10 a 0,14. **A qualidade do RAG é limitada pela recuperação**, sobretudo no texto formal, em que a consulta descreve um caso e não cita a lei. Na validação o acerto@3 tinha sido 0,938: o teste é mais difícil (itens de borda e adversários), e esses números não foram usados para ajustar nada.

Em 6 dos 48 itens (13%), dois dos três trechos vêm do mesmo artigo longo, o que desperdiça uma posição do contexto.

## 5. Custo do RAG

Razão rag / zero-shot por modelo e tarefa (`e5_custo_rag.md`):

- **Energia por item:** de 1,08× (7B, texto formal) a 1,91× (Llama, classificação). Os tokens extras do contexto pesam mais nos SLMs, cuja geração já é barata.
- **Latência:** de 1,07× a 1,93×. A recuperação em si custa só 15 a 31 ms por item; o resto é o prompt maior.
- **Total da matriz:** zero-shot 28,0 Wh, few-shot 23,7 Wh, rag 34,8 Wh (36 rodadas cada).

Mesmo com o RAG, o Qwen2.5-1.5B no QA gasta 0,017 Wh por item, contra 0,047 Wh do 7B com rag, para um Q igual ou maior: **2,8× menos energia**. É o ponto mais favorável à pergunta de pesquisa até aqui.

## 6. Falhas de formato

Llama-3.2-3B em `texto_formal` com RAG: 13 de 36 saídas com JSON inválido mesmo após a nova tentativa (chave fechada a mais, `palavras_chave` como texto). Só 1 de 36 com schema válido. Mantido como resultado, pelo mesmo critério da E4 (schema estrito).

## 7. O que levar para a E7 e o artigo

- O RAG ajuda onde a tarefa depende de conhecimento externo (QA) e atrapalha os SLMs onde a entrada já traz o texto (classificação).
- A melhor configuração por tarefa não é a mesma: few-shot para classificação e texto formal, rag para QA. O GUS da E7 deve comparar a melhor configuração de cada modelo, além da matriz completa.
- Limitações a declarar: 12 itens por tarefa (pouco poder estatístico), um "documento-ímã" no corpus, custo de montar o índice fora da medição e trechos repetidos do mesmo artigo.
