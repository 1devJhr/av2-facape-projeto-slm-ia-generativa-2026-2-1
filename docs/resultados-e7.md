# Resultados da E7 — energia, custo, água, GUS e estatística

Todos os números saem de `experiments/runs.csv` (144 rodadas), `logs/execucao/*.jsonl` e dos fatores de `configs/experimento-base.yaml` e `configs/gus-perfis.yaml`. São gerados por `python scripts/gerar_tabelas_e7.py`. Tabelas em `resultados/tabelas/e7_*`, figuras em `resultados/figuras/e7_pareto.png` e `e7_gus_perfis.png`.

## 1. Fatores (com fonte e data no YAML)

| Fator | Valor | Fonte |
|-------|-------|-------|
| Tarifa de energia | **R$ 1,07/kWh** | Neoenergia Pernambuco, B1 residencial: R$ 0,79886/kWh sem tributos (TUSD 0,53521 + TE 0,26365; ANEEL, REH nº 3.583/2026, vigente de 29/04/2026 a 28/04/2027), mais ICMS de 20%, PIS e COFINS |
| Câmbio | **R$ 5,5501/US$** | PTAX de venda do Banco Central, 30/11/2026 |
| PUE | 1,0 | máquina local, sem refrigeração de datacenter |
| Água da geração, cenário baixo | **2,0 L/kWh** | resfriamento de termelétricas, sem a evaporação dos reservatórios |
| Água da geração, cenário alto | **65,08 L/kWh** | Semertzidis, Spataru e Bleischwitz (2019): evaporação média de 163 hidrelétricas brasileiras, 2010–2016 (sem os 8 maiores valores). Supõe toda a energia vinda de hidrelétrica, por isso é limite superior |

O `runs.csv` foi gravado nas rodadas com fatores de referência (R$ 0,80/kWh e R$ 5,50/US$). Ele não foi alterado, porque é o log bruto: a E7 recalcula custo e água a partir da energia medida.

## 2. Totais do experimento (`e7_totais.md`)

| Item | Respostas | Energia | Custo | Água (baixo–alto) |
|------|----------:|--------:|------:|------------------:|
| Matriz completa, 144 rodadas | 1.728 | 116,5 Wh | R$ 0,12 | 0,23–7,6 L |
| Custo único: treino QLoRA (Colab T4) | — | 35,2 Wh | R$ 0,04 | 0,07–2,3 L |
| Custo único: destilação do treino (7B) | 200 | 13,5 Wh | R$ 0,01 | 0,03–0,9 L |

Em números absolutos, tudo é muito pequeno: as 144 rodadas gastaram o mesmo que uma lâmpada de LED de 9 W acesa por cerca de 13 horas. O que importa para a pergunta de pesquisa são as **razões** entre configurações, porque elas se mantêm em escala (por exemplo, um NIT respondendo milhares de consultas por mês).

## 3. Custo por 1.000 respostas (`e7_eficiencia.md`)

| Tarefa | Melhor SLM | R$/1.000 | Melhor 7B | R$/1.000 |
|--------|------------|---------:|-----------|---------:|
| qa_factual | Qwen-1.5B rag | 0,018 | 7B rag | 0,050 |
| resumo_tecnico | Llama-3B rag | 0,074 | 7B few-shot | 0,123 |
| classificacao_tematica | Llama-3B lora | 0,038 | 7B few-shot | 0,067 |
| texto_formal | Llama-3B lora | 0,116 | 7B rag | 0,188 |

"Melhor" aqui é o maior Q de cada modelo. A água segue a mesma proporção. Nas configurações desta tabela, vai de 0,03 a 0,35 L por 1.000 respostas no cenário baixo e de 1,1 a 11,4 L no cenário alto.

## 4. H1: o melhor SLM alcança 90% do melhor baseline? (`e7_h1.md`)

| Tarefa | Melhor SLM × melhor 7B | Razão de Q [IC95] | Energia | Latência | H1 |
|--------|------------------------|-------------------|--------:|---------:|----|
| qa_factual | Qwen-1.5B rag × 7B rag | **1,07** [0,86; 1,47] | **0,36×** | 0,42× | ✓ (pontual) |
| resumo_tecnico | Llama-3B rag × 7B few-shot | **0,97** [0,91; 1,04] | **0,60×** | 0,64× | ✓ (**IC inteiro ≥ 0,90**) |
| texto_formal | Llama-3B lora × 7B rag | 0,88 [0,70; 1,09] | 0,62× | 0,67× | ✗ |
| classificacao_tematica | Llama-3B lora × 7B few-shot | 0,86 [0,62; 1,00] | 0,56× | 0,63× | ✗ |

- IC95 por bootstrap pareado de itens (10.000 reamostragens, seed 13).
- Diferenças de Q por Wilcoxon pareado, com Holm sobre as 4 tarefas: **nenhuma é significativa** (p de Holm = 1). Os SLMs não são estatisticamente piores que o 7B em nenhuma tarefa, mas com 12 itens também não dá para afirmar que são equivalentes.
- **Em todas as tarefas, o melhor SLM gasta de 36% a 62% da energia do melhor 7B.**

**Conclusão de H1:** confirmada em QA e resumo, que são 2 das 4 tarefas, com o resumo como o caso mais robusto. Não confirmada em texto formal e classificação. A avaliação humana (E6) dá o mesmo quadro: rubrica do resumo com razão de 0,99 e 0,90, e do texto formal com 0,86 e 0,83.

## 5. GreenUtilityScore

`GUS = a·Q − b·Ê − c·Ĉ − d·L̂`. Ê, Ĉ e L̂ são normalizados por min-max entre as 12 configurações de cada tarefa (3 modelos × 4 cenários). Pesos em `configs/gus-perfis.yaml`, todos somando 1.

### 5.1 Vencedores (`e7_gus_vencedores.md`, `e7_gus_ic95.md`)

| Tarefa | Perfil qualidade (a = 0,70) | Perfil econômico (a = 0,50) | Orçamento restrito (a = 0,35) |
|--------|-----------------------------|-----------------------------|-------------------------------|
| classificacao_tematica | Llama-3B lora (P = 0,29) | Qwen-1.5B few-shot (0,63) | Qwen-1.5B few-shot (0,77) |
| qa_factual | Qwen-1.5B rag (0,91) | Qwen-1.5B rag (0,62) | Qwen-1.5B zero-shot (0,57) |
| resumo_tecnico | Qwen-1.5B few-shot (0,81) | Qwen-1.5B few-shot (1,00) | Qwen-1.5B few-shot (1,00) |
| texto_formal | Qwen-1.5B few-shot (0,96) | Qwen-1.5B few-shot (0,99) | Qwen-1.5B few-shot (0,99) |

P = probabilidade de ser o 1º colocado no bootstrap.

- **Um SLM vence o melhor 7B nas 12 combinações** de tarefa e perfil (`e7_gus_perfis.png`). Mesmo no perfil qualidade, a energia e a latência 2 a 3 vezes maiores do 7B custam mais do que a qualidade extra rende.
- **O Qwen2.5-1.5B com few-shot é a escolha mais estável** quando custo e energia pesam: vence 8 das 12 combinações, com probabilidade de 0,63 a 1,00.
- **A única disputa apertada é a classificação no perfil qualidade:** Llama-3B lora (GUS 0,522) contra 7B few-shot (0,512). No bootstrap, o Llama fica em 1º em 29% das vezes, o 7B em 16%, e outras configurações dividem o resto.

### 5.2 Sensibilidade (pesos ±0,10, demais renormalizados; `e7_sensibilidade.md`)

| Perfil | Variações em que o vencedor muda |
|--------|---------------------------------:|
| qualidade | 8 de 32, todas na classificação |
| econômico | 1 de 32 (QA: rag → zero-shot com a = 0,40) |
| orçamento restrito | 1 de 32 (QA: zero-shot → rag com a = 0,45) |

Os vencedores são robustos, exceto a classificação no perfil qualidade (empate técnico entre o Llama-3B lora e o 7B) e o QA nos extremos de peso da qualidade, onde a troca é entre cenários do **mesmo** modelo (Qwen-1.5B).

### 5.3 Texto formal com a rubrica humana (`e7_gus_texto_formal_humano.md`)

O protocolo define a rubrica humana como a métrica de Q do texto formal. Só 3 configurações foram avaliadas por humanos, então o GUS foi refeito entre elas. **O Qwen-1.5B few-shot vence nos 3 perfis** (GUS 0,37, 0,26 e 0,18), à frente do Llama-3B lora e do 7B rag: o mesmo vencedor da métrica automática.

## 6. Fronteira de Pareto: qualidade × energia (`e7_pareto.png`)

- **QA:** a fronteira inteira é do Qwen-1.5B (zero-shot, few-shot e rag). O 7B é dominado em todos os cenários.
- **Resumo:** o 7B só entra na ponta (few-shot, Q 0,52), pagando 1,7× a energia do Llama rag para ganhar 0,016 de Q.
- **Classificação e texto formal:** o 7B ocupa o topo da fronteira (Q mais alto), e os SLMs ocupam a parte barata. É aí que a escolha depende de quanto a qualidade vale.

## 7. Limitações da E7

- **Custo proporcional à energia:** sem API nem amortização de hardware, custo = energia × tarifa. Então Ĉ = Ê depois da normalização, e o peso efetivo da energia no GUS é b + c. Um perfil que separe custo de energia exigiria custo de hardware ou de nuvem.
- **Tarifa oficial, não a conta do grupo:** usou-se a tarifa homologada pela ANEEL mais tributos estimados, porque a fatura real não estava disponível.
- **Água muito incerta:** o cenário alto supõe 100% hidrelétrica; o real fica entre os dois cenários.
- **Q do GUS automático em 3 das 4 tarefas:** no texto formal, a métrica automática quase não acompanha a correção jurídica (E6, ρ = 0,09). O GUS com rubrica humana (5.3) cobre só as 3 configurações avaliadas.
- **Normalização dependente do conjunto:** a min-max depende das 12 configurações comparadas. Incluir ou tirar um modelo muda Ê, Ĉ e L̂.
- **Poder estatístico:** 12 itens por tarefa dão ICs largos. Nenhuma diferença de Q entre o melhor SLM e o melhor 7B é significativa depois de Holm.
- **Custos únicos fora do GUS:** o treino do LoRA (35 Wh) e a destilação (13,5 Wh) são declarados à parte. Eles se pagam só com volume. Na classificação, o Llama-3B lora gasta 0,027 Wh a menos por resposta que o 7B few-shot; o treino do adaptador do Llama (9,6 Wh) mais a destilação (13,5 Wh) se compensam depois de uns 850 pedidos. É só uma ordem de grandeza, porque o treino e a destilação foram medidos em outras máquinas.
