# Resultados da E6 — LoRA e avaliação humana

Todos os números saem de `experiments/runs.csv`, `logs/execucao/*.jsonl`, `resultados/lora/*.json` e `resultados/avaliacao-humana/` e são gerados por `python scripts/gerar_tabelas_e6.py` e `python scripts/analisar_avaliacao_humana.py`. Tabelas em `resultados/tabelas/e6_*`, figura em `resultados/figuras/e6_qualidade_cenarios.png`. Com a E6, a matriz do protocolo está completa: **144 rodadas** (3 modelos × 4 tarefas × 4 cenários × 3 seeds), todas na máquina de referência.

## 1. Treino

| Modelo | Perda final | Tempo | Energia do treino |
|--------|------------:|------:|------------------:|
| Qwen2.5-1.5B | 0,596 | 4,4 min | 0,0057 kWh |
| Llama-3.2-3B | 0,579 | 7,4 min | 0,0096 kWh |
| Qwen2.5-7B | 0,404 | 15,3 min | 0,0199 kWh |

- **Dados:** 200 exemplos destilados do 7B (`dados/splits/treino.csv`).
- **Ambiente:** Colab, Tesla T4.
- **Hiperparâmetros:** QLoRA r = 16, α = 32, 2 épocas, lote efetivo 8 (protocolo §5).
- **Custo único:** os 35 Wh do treino dos 3 adaptadores ficam acima das 36 rodadas `lora` (30,1 Wh). É um custo único de preparação, que se dilui com o uso, e é declarado à parte; ele não entra na energia das rodadas.

## 2. Qualidade automática (Q médio nas 3 seeds)

| Tarefa | Qwen2.5-7B | Qwen2.5-1.5B | Llama-3.2-3B | Efeito do LoRA nos SLMs |
|--------|-----------:|-------------:|-------------:|-------------------------|
| classificacao_tematica | 0,873 | 0,710 | **0,856** | sobe vs. zero-shot; empata com o few-shot; muito acima do rag |
| texto_formal | 0,667 | 0,502 | **0,594** | Llama: +0,32 vs. zero-shot e +0,37 vs. rag (**únicas diferenças significativas**, p de Holm = 0,018) |
| resumo_tecnico | 0,506 | 0,452 | 0,501 | neutro |
| qa_factual | 0,166 | 0,094 | 0,177 | não ajuda; o rag é bem melhor |

Fonte: `e6_qualidade_eficiencia.md` e `e6_lora_vs_outros.md` (Wilcoxon pareado por item, Holm sobre as 36 comparações).

- **O LoRA ensina formato, não fatos.** No texto formal, o Llama passou a devolver o JSON certo (no zero-shot, 94% das saídas tinham `palavras_chave` como texto), e é daí que vem quase todo o ganho. No QA, que depende de conhecer o artigo, o LoRA não acrescenta nada. Faz sentido: os 200 exemplos de treino vêm de artigos que, por construção, não estão no teste.
- **No 7B, o LoRA piorou a classificação** (de 1,000 para 0,873). O adaptador foi treinado com saídas do próprio 7B, inclusive os erros de tema vistos no treino (`dicionario-de-dados.md`, §6), e reproduz esses erros. Com 12 itens, a diferença não é significativa.

## 3. A melhor técnica depende da tarefa (H1)

Melhor cenário de cada modelo em cada tarefa, contra o **melhor cenário do baseline** (`e6_melhor_cenario.md`):

| Tarefa | Melhor do 7B | Qwen2.5-1.5B | Llama-3.2-3B |
|--------|--------------|--------------|--------------|
| qa_factual | rag, 0,363 | **rag, 0,390 (1,07)** | **rag, 0,373 (1,03)** |
| resumo_tecnico | few-shot, 0,520 | rag, 0,466 (0,90) | **rag, 0,504 (0,97)** |
| texto_formal | rag, 0,678 | few-shot, 0,547 (0,81) | lora, 0,594 (0,88) |
| classificacao_tematica | few-shot, 1,000 | lora, 0,710 (0,71) | lora, 0,856 (0,86) |

Entre parênteses, a razão Q_SLM / Q_melhor do 7B. Em negrito, ≥ 0,90.

- **H1 vale em 2 das 4 tarefas:** em QA e resumo, o melhor SLM chega a 90% do melhor 7B. Em texto formal e classificação, não chega.
- **Não existe uma técnica que vença em tudo:** o rag é a melhor escolha em QA e resumo, o LoRA em classificação e texto formal (no Llama), e o few-shot ainda é a melhor opção do Qwen-1.5B no texto formal.
- **Com o IC95 inteiro acima de 0,90** (bootstrap, `e6_razao_slm_baseline.md`, comparando com o 7B no mesmo cenário), só o Llama-3.2-3B no resumo com LoRA: 0,99 [0,91; 1,08]. Os demais "atinge 90%" são estimativas pontuais com intervalos largos (12 itens por tarefa).

**Eficiência das melhores configurações:** no QA, o Qwen-1.5B com rag gasta 0,017 Wh por item, contra 0,047 Wh do 7B com rag (**2,8× menos**), com Q maior. No resumo, o Llama com rag gasta 0,069 Wh, contra 0,115 Wh do 7B few-shot (**1,7× menos**), com 97% do Q. A combinação dessas eficiências no GUS fica para a E7.

## 4. Custo do LoRA na inferência

Razão lora / zero-shot (`e6_custo_lora.md`): de 0,61× a 1,56× em energia por item. O adaptador em si quase não pesa (rank 16). O que muda é o tamanho da resposta: no texto formal do Llama, o LoRA gera respostas mais curtas e válidas e **gasta 39% menos energia** que o zero-shot. No Qwen-1.5B, as respostas ficaram mais longas no QA, no resumo e no texto formal (1,3× a 1,6×). Total da matriz: zero-shot 28,0 Wh, few-shot 23,7 Wh, rag 34,8 Wh e lora 30,1 Wh.

## 5. Avaliação humana

Protocolo §9. Dois avaliadores (os integrantes do grupo), cegos quanto ao modelo e ao cenário, deram notas às saídas da seed 13 na melhor configuração de cada modelo: 36 resumos e 36 pareceres na rubrica de 1 a 5 (4 critérios), e 36 respostas de QA na fidelidade (0/1). Houve 5 itens de calibração, tirados do treino. Rubrica em `resultados/avaliacao-humana/rubrica.md`.

### 5.1 Concordância (`e6_concordancia.md`)

| Tarefa | Correção jurídica | Completude | Clareza | Registro formal |
|--------|------------------:|-----------:|--------:|----------------:|
| texto_formal | **0,64** ✓ | 0,24 | 0,23 | 0,21 |
| resumo_tecnico | 0,51 | 0,40 | 0,22 | 0,30 |
| qa_factual (fidelidade) | **0,73** ✓ | — | — | — |

Kappa ponderado quadrático (simples na fidelidade). Meta: 0,60.

- **Os critérios centrais para a pergunta de pesquisa são confiáveis:** correção jurídica do parecer (0,64) e fidelidade do QA (0,73). A correção jurídica do resumo (0,51) fica perto da meta.
- **Os critérios de estilo não atingem a meta.** Um avaliador usou quase só 4 e 5 em clareza e registro formal (no texto formal, 29 notas 5 em registro). Com tão pouca variação, o kappa cai mesmo quando a concordância absoluta é razoável, um efeito conhecido do kappa com distribuições concentradas. Além disso, os avaliadores divergiram na régua do texto formal (médias de 2,8 e 3,7), apesar da calibração. Esses critérios são reportados como **pouco confiáveis**, e as conclusões não se apoiam neles.
- Um dos avaliadores aplicou a nota baixa ao mesmo tempo em correção e em completude quando a conclusão do parecer estava errada. Isso é defensável, porque a resposta errada não cobre o ponto pedido, mas ajuda a explicar o kappa baixo em completude.

### 5.2 Notas por modelo (`e6_avaliacao_humana.md`)

| Tarefa | Qwen2.5-7B | Qwen2.5-1.5B | Llama-3.2-3B |
|--------|-----------:|-------------:|-------------:|
| resumo_tecnico (rubrica 0–1) | 0,78 (few-shot) | 0,71 (rag) · razão 0,90 | **0,77 (rag) · razão 0,99** |
| texto_formal (rubrica 0–1) | 0,63 (rag) | 0,53 (few-shot) · razão 0,83 | 0,54 (lora) · razão 0,86 |
| texto_formal, só correção jurídica (1–5) | 2,79 | 2,00 | 2,00 |
| qa_factual (fidelidade) | 0,75 | **0,83** | 0,58 |

A avaliação humana confirma o quadro automático: no resumo, os SLMs chegam a 90% do 7B; no texto formal, não. **Nenhum modelo é confiável como parecerista**: a correção jurídica média fica entre 2 e 2,8, numa escala em que 2 significa "mais de um erro relevante". No QA com rag, o Qwen-1.5B foi o mais fiel à fonte.

### 5.3 A métrica automática não vê erro jurídico (`e6_humano_vs_automatico.md`)

Correlação de Spearman entre a nota humana média e o Q automático, por resposta:

| Tarefa | Nota humana × métrica automática | ρ |
|--------|----------------------------------|--:|
| qa_factual | fidelidade × F1 de tokens | **0,73** |
| resumo_tecnico | rubrica × ROUGE-L | 0,42 |
| resumo_tecnico | correção jurídica × ROUGE-L | 0,27 |
| texto_formal | rubrica × Q automático | 0,12 |
| texto_formal | correção jurídica × Q automático | **0,09** |

No texto formal, o Q automático (schema, tema, urgência, palavras-chave e citação da lei esperada) **não acompanha a correção jurídica**: um parecer pode citar a lei certa e concluir o contrário dela. Houve pareceres com Q automático de 0,84 que receberam correção jurídica 1 de um dos avaliadores. Por isso o protocolo define a rubrica humana como a métrica de qualidade do texto formal (`metrica: rubrica_humana_norm`), e a E7 usa a rubrica nessa tarefa.

## 6. Limitações

- **12 itens por tarefa:** pouco poder estatístico. Só 2 das 36 comparações do LoRA sobrevivem à correção de Holm.
- **Treino por destilação do 7B:** o LoRA aprende a imitar o baseline, inclusive os erros. Não há itens adversários no treino.
- **Base diferente no treino e na inferência:** o adaptador foi treinado sobre a base em 4 bits (nf4) e aplicado no llama.cpp sobre a base Q4_K_M.
- **Treino fora da máquina de referência:** foi feito no Colab (T4). A energia do treino é declarada à parte e não é comparável à energia das rodadas.
- **Avaliação humana:**
  - Os avaliadores são os integrantes do grupo, que conhecem os modelos; o estilo de escrita pode denunciar o modelo, então o cegamento é parcial.
  - A configuração avaliada foi escolhida pelo Q automático no teste.
  - Só a seed 13 foi avaliada.
  - Os critérios de estilo ficaram abaixo da meta de kappa.
