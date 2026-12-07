---
title: "Modelos de linguagem pequenos e locais para orientação sobre o marco legal brasileiro de CT&I: qualidade, energia, custo e água"
subtitle: "Projeto AV2 — Laboratório de IA Generativa (LabIA), FACAPE 2026.2 — ODS 9.5"
author:
  - João Gabriel de Souza Costa
  - João Henrique Marques dos Reis
date: "Dezembro de 2026"
lang: pt-BR
header-includes:
  - \usepackage{xurl}
abstract: |
  Pequenas empresas e grupos de pesquisa fora dos grandes centros precisam entender o marco legal de ciência, tecnologia e inovação (CT&I) para acessar instrumentos de apoio à P&D, mas raramente têm assessoria jurídica ou orçamento para modelos de linguagem pagos. Este trabalho mede se modelos de linguagem pequenos (SLMs) executados localmente alcançam a qualidade de um modelo aberto maior com menos energia, custo, água e latência. Comparamos dois SLMs (Qwen2.5-1.5B e Llama-3.2-3B) e um modelo de referência (Qwen2.5-7B), todos quantizados em 4 bits e servidos pelo llama.cpp numa GPU de consumo, em quatro tarefas sobre um corpus de 523 artigos de cinco atos legais (QA factual, resumo técnico, classificação temática e redação de pareceres) e quatro cenários (zero-shot, few-shot, RAG e QLoRA). Foram 144 rodadas (3 seeds), com energia medida por rodada, avaliação humana cega por dois avaliadores e um índice de utilidade sustentável (GreenUtilityScore, GUS) em três perfis de usuário. O melhor SLM chegou a 90% da qualidade do melhor 7B em QA (razão 1,07) e resumo (0,97; IC95 0,91–1,04), mas não em classificação (0,86) e pareceres (0,88), gastando de 36% a 62% da energia. A hipótese pré-registrada (SLM com RAG ≥ 90% em pelo menos 3 de 4 tarefas) não se confirmou: o critério foi atingido em 2 tarefas. Nenhuma técnica de adaptação venceu em todas as tarefas: o RAG ajudou no QA e prejudicou a classificação nos SLMs, e o LoRA corrigiu o formato dos pareceres sem acrescentar conhecimento factual. No GUS, um SLM superou o melhor 7B nas 12 combinações de tarefa e perfil, de forma robusta à variação de pesos. A avaliação humana mostrou que nenhum modelo redige pareceres juridicamente confiáveis e que a métrica automática dessa tarefa não acompanha a correção jurídica (ρ = 0,09).
---

# 1. Introdução

A meta 9.5 dos Objetivos de Desenvolvimento Sustentável (NAÇÕES UNIDAS BRASIL, 2026) pede o fortalecimento da pesquisa científica e da capacidade tecnológica, com aumento do gasto público e privado em P&D. No Brasil, parte desse gasto passa por instrumentos previstos em lei: incentivos fiscais da Lei do Bem (Lei 11.196/2005), subvenção econômica e encomendas tecnológicas da Lei de Inovação (Lei 10.973/2004) e do Marco Legal de CT&I (Lei 13.243/2016 e Decreto 9.283/2018), e regras de propriedade industrial (Lei 9.279/1996). Entender esse conjunto exige assessoria jurídica que pequenas empresas e grupos de pesquisa do interior, como no Sertão do São Francisco, em geral não têm.

Modelos de linguagem podem reduzir essa barreira, mas os modelos maiores costumam ser acessados por APIs pagas, com dados enviados a terceiros e custo ambiental pouco transparente. Modelos de linguagem pequenos (SLMs, aqui de 1,5 a 3 bilhões de parâmetros), quantizados e executados localmente, eliminam o custo por token e mantêm os dados na instituição. A dúvida é se mantêm qualidade suficiente.

**Pergunta de pesquisa.** Um SLM local, adaptado com few-shot, RAG ou LoRA, alcança qualidade comparável à de um modelo aberto maior (7B) em tarefas de orientação sobre o marco legal de CT&I, com menos energia, custo, água e latência?

As hipóteses foram registradas antes dos experimentos (protocolo 1.0.0, congelado em 04/12/2026):

- **H1:** o melhor SLM com RAG atinge pelo menos 90% da qualidade do modelo de referência em pelo menos 3 das 4 tarefas.
- **H2:** o few-shot melhora a qualidade em relação ao zero-shot nas tarefas de formato rígido (classificação e parecer).
- **H3:** o RAG reduz a alucinação no QA factual em todos os modelos.
- **H4:** no perfil de instituição com orçamento restrito, o GUS do melhor SLM supera o do modelo de referência.

**Contribuições:**

1. Um benchmark reproduzível em português sobre legislação de CT&I, com corpus de domínio público, conjunto de teste estratificado e 144 rodadas registradas por item.
2. Uma comparação de três técnicas de adaptação de SLMs com qualidade, energia, custo, água e latência medidos da mesma forma.
3. Avaliação humana cega mostrando os limites das métricas automáticas na redação jurídica.

# 2. Trabalhos relacionados

**SLMs e quantização.** As famílias Qwen2.5 e Llama 3.2 têm versões instruídas com poucos bilhões de parâmetros; a Llama 3.2 sai em 1B e 3B e lista o português entre as línguas suportadas. Quantizadas em 4 bits no formato GGUF, rodam em GPUs de consumo pelo llama.cpp, o que torna viável o uso local.

**Adaptação.** Exemplos no prompt (*few-shot*) exploram o aprendizado em contexto, sem atualizar os pesos do modelo. A geração aumentada por recuperação (RAG; LEWIS et al., 2020) injeta trechos de uma base externa no prompt e é a abordagem usual para conhecimento especializado. O LoRA (HU et al., 2021) treina matrizes de baixo posto com os pesos originais congelados, e o QLoRA (DETTMERS et al., 2023) faz o mesmo sobre um modelo base quantizado em 4 bits, tornando o ajuste fino viável numa única GPU.

**Custo ambiental da IA.** Ferramentas como o CodeCarbon estimam a energia de CPU, GPU e RAM de cada execução. A pegada hídrica inclui a água da geração elétrica. No Brasil, a evaporação nos reservatórios das hidrelétricas é a parcela dominante e muito variável entre usinas (SEMERTZIDIS; SPATARU; BLEISCHWITZ, 2019).

**Métricas e avaliação humana.** Métricas de sobreposição como ROUGE e F1 de tokens são baratas, mas medem forma, não correção. Por isso, avaliações de geração em domínios especializados costumam combinar métricas automáticas com rubricas humanas e medir a concordância entre avaliadores pelo kappa.

# 3. Método

O protocolo completo está em `docs/protocolo.md`, e todas as decisões e desvios em `docs/diario-experimental.md`.

## 3.1 Corpus e conjuntos de dados

**Corpus.** Cinco atos oficiais, coletados do Planalto em 04/12/2026: Lei 10.973/2004, Decreto 9.283/2018, Lei 13.243/2016, Lei 11.196/2005 e Lei 9.279/1996. Textos de lei não são protegidos por direito autoral (Lei 9.610/1998, art. 8º, IV). A limpeza removeu dispositivos revogados e notas editoriais, e a segmentação produziu **523 artigos**.

**Teste.** 48 itens anotados pelo grupo (12 por tarefa), estratificados em 6 favoráveis, 4 de borda e 2 adversários (premissa falsa, pergunta fora do corpus ou pedido que a lei não ampara), cada um citando o artigo-fonte.

**Validação.** 16 itens, de onde saem os exemplos few-shot e a calibração do RAG.

**Anti-vazamento.** A construção dos conjuntos falha se houver entrada idêntica, mesmo artigo na mesma tarefa ou mais de 20% de 8-gramas compartilhados entre os conjuntos.

**Treino do LoRA.** 200 itens (50 por tarefa) gerados por **destilação do modelo de referência** a partir de 243 artigos fora do teste e da validação, com filtros de formato e a mesma checagem de vazamento.

## 3.2 Tarefas e métricas de qualidade

| Tarefa | Entrada → saída | Métrica automática (Q ∈ [0, 1]) |
|---|---|---|
| QA factual | pergunta → resposta curta + fonte (JSON) | F1 de tokens contra o gabarito |
| Resumo técnico | artigo de lei → resumo de até 120 palavras | ROUGE-L F |
| Classificação temática | artigo → 1 de 6 classes (JSON) | Macro-F1 |
| Texto formal | consulta → parecer + tema, urgência e palavras-chave (JSON) | média de 5 critérios: schema, tema, urgência, palavras-chave e base legal citada |

As saídas em JSON são validadas contra um schema estrito (pydantic). Saída inválida recebe uma nova tentativa com mensagem de correção, e os custos das duas tentativas são somados.

## 3.3 Modelos e cenários

**Modelos.** Qwen2.5-7B-Instruct (referência), Qwen2.5-1.5B-Instruct e Llama-3.2-3B-Instruct, todos em GGUF Q4_K_M, servidos pelo llama.cpp (b12991, CUDA 13.5) com todas as camadas na GPU. A máquina de referência tem RTX 3060 12 GB, Ryzen 5 4600G e 24 GB de RAM.

**Geração.** Temperatura 0,2 e seeds 13, 29 e 47 (3 repetições de cada configuração).

**Cenários:**

- **Zero-shot:** prompt da tarefa (versionado em `prompts/`).
- **Few-shot:** o mesmo prompt com 3 exemplos da validação.
- **RAG:** os artigos do corpus são divididos em trechos de 400 tokens com 15% de sobreposição, sem cruzar artigos, e indexados com o embedder bge-m3. Os 3 trechos mais próximos por cosseno entram no prompt. Tamanho de trecho, k e reranking foram escolhidos numa ablação só na validação: nenhuma variação superou a configuração do protocolo (acerto@3 = 0,938).
- **LoRA:** QLoRA com base em 4 bits (nf4), r = 16, α = 32, dropout 0,05, 2 épocas, taxa de aprendizado 2·10⁻⁴, lote efetivo 8, perda só na resposta. Treinado no Colab (Tesla T4) e convertido para GGUF; o llama.cpp aplica o adaptador sobre a base Q4_K_M.

Matriz: 3 modelos × 4 tarefas × 4 cenários × 3 seeds = **144 rodadas**, cada uma sobre os 12 itens de teste da tarefa (1.728 respostas).

## 3.4 Eficiência

- **Energia:** CodeCarbon em modo máquina (CPU, GPU via NVML e RAM), envolvendo cada rodada. A recuperação do RAG entra na energia e na latência; a construção do índice, o treino do LoRA e a destilação são custos únicos, declarados à parte.
- **Latência:** tempo de parede por item.
- **Custo:** energia × tarifa residencial da Neoenergia Pernambuco (R$ 0,79886/kWh homologado pela ANEEL na REH nº 3.583/2026; com tributos, cerca de R$ 1,07/kWh, segundo CALCULADORA DO MUNDO, 2026), convertida para dólar pela PTAX de venda de 30/11/2026, R$ 5,5501 (BANCO CENTRAL DO BRASIL, 2026).
- **Água:** energia × fator da geração elétrica, em dois cenários: 2,0 L/kWh, valor adotado pelo grupo como ordem de grandeza do resfriamento termelétrico (hipótese, sem fonte única), e 65,08 L/kWh, a evaporação média de 163 hidrelétricas brasileiras em 2010–2016, sem os 8 valores extremos (SEMERTZIDIS; SPATARU; BLEISCHWITZ, 2019), este último como limite superior.

## 3.5 GreenUtilityScore

$GUS = a\cdot Q - b\cdot \hat{E} - c\cdot \hat{C} - d\cdot \hat{L}$, com energia (E), custo (C) e latência (L) normalizados por min-max entre as 12 configurações de cada tarefa. Os pesos dos três perfis somam 1:

| Perfil | a (Q) | b (E) | c (C) | d (L) |
|---|---|---|---|---|
| qualidade | 0,70 | 0,10 | 0,10 | 0,10 |
| econômico | 0,50 | 0,20 | 0,20 | 0,10 |
| instituição com orçamento restrito | 0,35 | 0,25 | 0,30 | 0,10 |

A sensibilidade varia cada peso em ±0,10, renormalizando os demais.

## 3.6 Estatística e avaliação humana

**Estatística.** A unidade de análise é o item, pareado entre configurações. Usamos IC95 por bootstrap de itens (10.000 reamostragens, seed 13) para Q, para a razão de Q e para o GUS; Wilcoxon pareado para as diferenças de Q; e Holm-Bonferroni dentro de cada família de comparações.

**Avaliação humana.** Os dois integrantes avaliaram, sem saber o modelo nem o cenário, a saída da seed 13 da melhor configuração de cada modelo:

- **Resumo e parecer:** 36 respostas de cada tarefa, com rubrica de 1 a 5 em quatro critérios (correção jurídica, completude, clareza e registro formal).
- **QA:** 36 respostas, julgadas só quanto à fidelidade à fonte (0/1).

Antes da avaliação houve calibração com 5 itens fora do teste. A ordem das respostas foi embaralhada (seed 47), e a chave ficou fora do repositório até o fim, com o hash registrado. A concordância foi medida pelo kappa ponderado quadrático (simples na fidelidade), com meta de 0,60.

# 4. Resultados

Todos os números desta seção estão em `experiments/runs.csv` e nas tabelas de `resultados/tabelas/`, geradas por script (`make repro`).

## 4.1 Qualidade e energia por configuração

A Tabela 1 resume Q (média das 3 seeds) e energia por resposta das 48 configurações; a Figura 1 mostra a qualidade por cenário.

**Tabela 1.** Q e energia por resposta (Wh), por tarefa, modelo e cenário. Fonte: `e7_eficiencia.csv`.

| Tarefa | Modelo | Zero-shot | Few-shot | RAG | LoRA |
|---|---|---|---|---|---|
| QA factual | Qwen2.5-7B | 0,135 · 0,033 | 0,250 · 0,041 | **0,363** · 0,047 | 0,166 · 0,046 |
| | Qwen2.5-1.5B | 0,137 · 0,010 | 0,205 · 0,012 | **0,390** · 0,017 | 0,094 · 0,015 |
| | Llama-3.2-3B | 0,175 · 0,025 | 0,216 · 0,029 | **0,373** · 0,030 | 0,177 · 0,022 |
| Resumo técnico | Qwen2.5-7B | 0,500 · 0,110 | **0,520** · 0,115 | 0,514 · 0,124 | 0,506 · 0,147 |
| | Qwen2.5-1.5B | 0,428 · 0,038 | 0,466 · 0,036 | **0,466** · 0,048 | 0,452 · 0,049 |
| | Llama-3.2-3B | 0,485 · 0,051 | 0,483 · 0,049 | **0,504** · 0,069 | 0,501 · 0,075 |
| Classificação | Qwen2.5-7B | **1,000** · 0,073 | **1,000** · 0,062 | **1,000** · 0,088 | 0,873 · 0,061 |
| | Qwen2.5-1.5B | 0,575 · 0,021 | 0,709 · 0,017 | 0,280 · 0,030 | **0,710** · 0,020 |
| | Llama-3.2-3B | 0,752 · 0,038 | 0,757 · 0,039 | 0,211 · 0,073 | **0,856** · 0,035 |
| Texto formal | Qwen2.5-7B | 0,643 · 0,162 | 0,666 · 0,135 | **0,678** · 0,175 | 0,667 · 0,198 |
| | Qwen2.5-1.5B | 0,432 · 0,040 | **0,547** · 0,040 | 0,459 · 0,050 | 0,502 · 0,060 |
| | Llama-3.2-3B | 0,275 · 0,176 | 0,541 · 0,083 | 0,222 · 0,217 | **0,594** · 0,108 |

![Qualidade (Q) por modelo e cenário nas quatro tarefas (média ± desvio-padrão nas 3 seeds).](../resultados/figuras/e6_qualidade_cenarios.png){width=100%}

**A melhor técnica depende da tarefa.**

- **QA:** o RAG é a melhor configuração dos três modelos. Ele aumenta o F1 em +0,23 (7B), +0,25 (Qwen-1.5B) e +0,20 (Llama), mas, com 12 itens, nenhum ganho resiste à correção de Holm.
- **Classificação e parecer:** o RAG **prejudica os SLMs**. Na classificação, o acerto do Qwen-1.5B cai 0,31 e o do Llama 0,47. Os modelos pequenos passam a classificar o contexto recuperado em vez do dispositivo pedido, concentrando as predições em "fomento" (26 de 36 no Llama). Um único artigo longo, o art. 2º da Lei 13.243/2016, que reescreve vários artigos da Lei de Inovação, ocupa 18% das posições recuperadas no teste.
- **LoRA:** é a melhor configuração do Llama na classificação e no parecer. No parecer, sobe o Q de 0,275 para 0,594 em relação ao zero-shot (p de Holm = 0,018), basicamente corrigindo o JSON (no zero-shot, só 5,5% das saídas tinham schema válido). O LoRA não ajuda no QA, que depende de conhecer o conteúdo do artigo.

**Recuperação.** O RAG acertou o artigo-fonte entre os 3 trechos em 73% das perguntas de QA e em 33% das consultas de parecer, que descrevem casos sem citar a lei. No QA, quando a fonte veio, o F1 foi de 0,46 a 0,49; quando não veio, de 0,10 a 0,14.

**Energia.** No mesmo cenário, o Qwen-1.5B gasta de 2,6 a 4,1 vezes menos energia por resposta que o 7B. O Llama gasta até 2,3 vezes menos, mas no parecer zero-shot e com RAG gasta mais que o 7B, porque gera respostas longas e fora do formato. A matriz completa consumiu 116,5 Wh (R$ 0,12); os custos únicos foram 35,2 Wh do treino QLoRA e 13,5 Wh da destilação.

## 4.2 H1: o melhor SLM alcança 90% do modelo de referência?

**Tabela 2.** Melhor SLM contra o melhor 7B por tarefa. IC95 por bootstrap pareado. Fonte: `e7_h1.csv`.

| Tarefa | Melhor SLM × melhor 7B | Razão de Q [IC95] | Energia | Latência |
|---|---|---|---|---|
| QA factual | Qwen-1.5B RAG × 7B RAG | **1,07** [0,86; 1,47] | 0,36× | 0,42× |
| Resumo técnico | Llama-3B RAG × 7B few-shot | **0,97** [0,91; 1,04] | 0,60× | 0,64× |
| Texto formal | Llama-3B LoRA × 7B RAG | 0,88 [0,70; 1,09] | 0,62× | 0,67× |
| Classificação | Llama-3B LoRA × 7B few-shot | 0,86 [0,62; 1,00] | 0,56× | 0,63× |

- **O critério de 90% foi atingido em 2 tarefas.** No resumo, o IC95 inteiro fica acima de 0,90.
- **Em nenhuma tarefa a diferença de Q é significativa** (Wilcoxon com Holm, p = 1).
- **Em todas, o melhor SLM gasta de 36% a 62% da energia.**

**H1 como foi pré-registrada** (SLM com RAG, contra o 7B com RAG; `e5_razao_slm_baseline.csv`): o QA atinge 90% na estimativa pontual (Qwen-1.5B 1,07 e Llama 1,03), e o resumo também (Llama 0,98 [0,91; 1,06] e Qwen-1.5B 0,91). O parecer (0,33–0,68) e a classificação (0,21–0,28) ficam muito abaixo. São 2 de 4 tarefas, abaixo das 3 exigidas: **H1 não se confirma.**

## 4.3 H2 e H3

**H2 (few-shot nas tarefas de formato rígido):** confirmada **parcialmente**. No parecer, o few-shot melhorou os três modelos; o ganho do Llama, de 0,275 para 0,541, é o único significativo (p de Holm = 0,006). Na classificação, os ganhos foram pequenos e não significativos.

**H3 (RAG reduz a alucinação no QA):** **não pôde ser testada como foi especificada**. A fidelidade humana foi medida só na melhor configuração de cada modelo, que foi o RAG nos três casos, então não há comparação com e sem RAG. Há evidência indireta favorável: o F1 sobe com RAG nos três modelos, embora nenhum ganho resista ao Holm. A fidelidade com RAG foi de 0,83 (Qwen-1.5B), 0,75 (7B) e 0,58 (Llama).

## 4.4 Avaliação humana

**Tabela 3.** Concordância entre avaliadores (kappa ponderado quadrático; simples na fidelidade). Fonte: `e6_concordancia.csv`.

| Tarefa | Correção jurídica | Completude | Clareza | Registro formal |
|---|---|---|---|---|
| Texto formal | **0,64** | 0,24 | 0,23 | 0,21 |
| Resumo técnico | 0,51 | 0,40 | 0,22 | 0,30 |
| QA (fidelidade) | **0,73** | — | — | — |

A concordância atingiu a meta nos critérios centrais para a pergunta: correção jurídica dos pareceres e fidelidade no QA. Os critérios de estilo ficaram abaixo, em parte porque um avaliador concentrou as notas em 4 e 5, o que reduz o kappa mesmo com concordância absoluta razoável. Esses critérios são reportados como pouco confiáveis.

Na rubrica normalizada (Tabela 4), os SLMs chegam a 90% do 7B no resumo, mas não no parecer. **Nenhum modelo é confiável como parecerista:** a correção jurídica média dos pareceres ficou entre 2,0 e 2,8 de 5. Os erros mais frequentes foram conclusões contrárias ao texto legal, artigos citados que não sustentam a conclusão e programas, prazos ou condições inventados.

**Tabela 4.** Rubrica humana normalizada (0–1) e fidelidade na melhor configuração de cada modelo. Fonte: `e6_avaliacao_humana.csv`.

| Tarefa | Qwen2.5-7B | Qwen2.5-1.5B | Llama-3.2-3B |
|---|---|---|---|
| Resumo técnico | 0,78 | 0,71 (razão 0,90) | 0,77 (razão 0,99) |
| Texto formal | 0,63 | 0,53 (razão 0,83) | 0,54 (razão 0,86) |
| QA (fidelidade) | 0,75 | 0,83 | 0,58 |

**A métrica automática não substitui a humana no parecer.** A correlação de Spearman entre a nota humana e o Q automático foi de 0,73 no QA (fidelidade × F1), 0,42 no resumo (rubrica × ROUGE-L) e só 0,09 na correção jurídica dos pareceres. Um parecer pode citar a lei esperada e concluir o contrário dela.

## 4.5 GUS e fronteira de Pareto (H4)

**Tabela 5.** Configuração vencedora do GUS em cada perfil e probabilidade de ser a 1ª no bootstrap. Fonte: `e7_gus_vencedores.csv` e `e7_gus_ic95.csv`.

| Tarefa | Qualidade | Econômico | Orçamento restrito |
|---|---|---|---|
| Classificação | Llama-3B LoRA (0,29) | Qwen-1.5B few-shot (0,63) | Qwen-1.5B few-shot (0,77) |
| QA factual | Qwen-1.5B RAG (0,91) | Qwen-1.5B RAG (0,62) | Qwen-1.5B zero-shot (0,57) |
| Resumo técnico | Qwen-1.5B few-shot (0,81) | Qwen-1.5B few-shot (1,00) | Qwen-1.5B few-shot (1,00) |
| Texto formal | Qwen-1.5B few-shot (0,96) | Qwen-1.5B few-shot (0,99) | Qwen-1.5B few-shot (0,99) |

- **Um SLM supera o melhor 7B nas 12 combinações de tarefa e perfil.** No perfil de orçamento restrito, isso vale nas 4 tarefas: **H4 se confirma.**
- **A decisão é robusta:** variando cada peso em ±0,10, o vencedor muda em 1 de 32 variações nos perfis econômico e orçamento restrito (sempre entre cenários do próprio Qwen-1.5B no QA), e em 8 de 32 no perfil qualidade, todas na classificação, onde o Llama-3B LoRA (GUS 0,522) e o 7B few-shot (0,512) estão praticamente empatados.
- **Rubrica humana no parecer:** refeito o GUS do parecer com a rubrica humana como Q (só entre as 3 configurações avaliadas), o Qwen-1.5B few-shot continua vencendo nos três perfis.

**Fronteira de Pareto** (Figura 2): no QA, todas as configurações não dominadas são do Qwen-1.5B. No resumo, o 7B só entra no extremo de maior qualidade, pagando 1,7 vez a energia do Llama com RAG para ganhar 0,016 de Q. Na classificação e no parecer, o 7B ocupa o topo da fronteira e os SLMs a parte barata.

![Qualidade × energia por resposta, com a fronteira de Pareto (bordas pretas e linha tracejada).](../resultados/figuras/e7_pareto.png){width=100%}

# 5. Discussão

**Para que serve um SLM local neste domínio.** Os resultados apoiam o uso de SLMs locais para **consulta factual com recuperação** e **resumo de dispositivos legais**: nessas tarefas, o melhor SLM empata com o modelo de 7B gastando de um terço a dois terços da energia, num computador de mesa. Para o NIT de uma instituição do interior, isso significa um assistente sem custo por consulta e sem enviar documentos a terceiros. Para **classificação** e, sobretudo, **pareceres**, a diferença de qualidade permanece. A avaliação humana mostra que nem o modelo de 7B redige pareceres confiáveis: o uso seguro é como rascunho revisado por um humano.

**Não há uma técnica de adaptação dominante.** O RAG traz o conhecimento que falta no QA, mas distrai os modelos pequenos quando a entrada já contém o texto a analisar. O LoRA ensina formato e estilo, mas não fatos novos, porque o treino destilado vem de artigos fora do teste. O few-shot, o mais barato, é a configuração mais equilibrada do Qwen-1.5B, e por isso domina o GUS quando energia e custo pesam. Na prática, a escolha deve ser feita **por tarefa**.

**O que o GUS acrescenta.** Pela qualidade sozinha, o 7B parece o melhor em três das quatro tarefas. Ao incluir energia, custo e latência, mesmo o perfil que pesa a qualidade em 70% prefere um SLM em quase todos os casos. Como a sensibilidade mostrou, a conclusão não depende de ajuste fino dos pesos.

**Limitações:**

- **Amostra:** 12 itens por tarefa dão intervalos largos; nenhuma diferença entre o melhor SLM e o 7B é significativa depois de Holm. A falta de significância não demonstra equivalência.
- **Escopo:** um único domínio jurídico (5 atos) e um só modelo de referência. O 7B não é um modelo de fronteira.
- **Métricas:** as métricas automáticas medem forma (F1, ROUGE-L, campos do JSON). No parecer, praticamente não acompanham a correção jurídica.
- **Avaliação humana:** feita pelos próprios integrantes, que conhecem os modelos. O cegamento é parcial, só a seed 13 foi avaliada, a configuração avaliada foi escolhida pelo Q automático no teste, e os critérios de estilo ficaram abaixo da meta de concordância.
- **LoRA:** treinado com saídas do 7B (destilação), inclusive os erros dele, e sobre a base nf4, enquanto foi aplicado sobre a base Q4_K_M. O treino e a destilação ocorreram em outras máquinas.
- **Eficiência:**
  - O custo não inclui hardware, então é proporcional à energia (Ĉ = Ê no GUS).
  - A tarifa é a oficial da distribuidora, não a conta do grupo.
  - A água vai de 2 a 65 L/kWh, conforme se inclua ou não a evaporação das hidrelétricas.
  - A energia é a da máquina inteira (CodeCarbon em modo máquina).

# 6. Conclusão

SLMs de 1,5B a 3B parâmetros, executados localmente numa GPU de consumo, alcançaram a qualidade de um modelo de 7B em QA factual com RAG e em resumo de dispositivos legais, com 36% a 60% da energia. Não alcançaram em classificação temática e na redação de pareceres. A hipótese pré-registrada de equivalência em 3 de 4 tarefas não se confirmou. Mesmo assim, pelo GreenUtilityScore um SLM é a melhor escolha em todas as tarefas e perfis avaliados, inclusive no perfil de instituição com orçamento restrito, que motivou o trabalho. A técnica de adaptação deve ser escolhida por tarefa: RAG para perguntas factuais, few-shot ou LoRA para tarefas de formato, e nunca sem revisão humana para pareceres. Como trabalhos futuros, ficam ampliar o conjunto de teste, incluir avaliadores externos com formação jurídica e testar recuperação com diversidade de fontes, para evitar o "documento-ímã" observado.

# Reprodutibilidade

**Disponível no repositório:**

- código (`src/`, `scripts/`, `notebooks/`) e configurações (`configs/`), com versões fixadas em `requirements.txt`;
- prompts versionados;
- splits e itens anotados;
- registro de cada rodada (`experiments/runs.csv`) e de cada item (`logs/execucao/`);
- log de energia;
- planilhas e chave da avaliação humana;
- diário experimental.

**Reprodução das tabelas e figuras.** `make repro` (ou `python scripts/repro.py`) regenera todas as tabelas e figuras a partir desses registros e confere se são idênticas às versionadas; também pode ser executado em contêiner Docker. Os pesos dos modelos, os adaptadores e o índice do RAG ficam fora do Git, identificados por SHA-256 em `configs/modelos.yaml`.

# Referências

\raggedright

BANCO CENTRAL DO BRASIL. **Série 1: taxa de câmbio livre, dólar americano (venda), diário**. Sistema Gerenciador de Séries Temporais (SGS). Brasília, DF: BCB, 2026. Disponível em: <https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados?formato=json&dataInicial=27/11/2026&dataFinal=30/11/2026>. Acesso em: 7 dez. 2026.

CALCULADORA DO MUNDO. **Neoenergia Pernambuco 2026**: tarifa e valor do kWh. [*S. l.*]: Calculadora do Mundo, 2026. Disponível em: <https://www.calculadoradomundo.com.br/energia/tarifa-energia-por-distribuidora/neoenergia-pernambuco>. Acesso em: 7 dez. 2026.

DETTMERS, Tim; PAGNONI, Artidoro; HOLTZMAN, Ari; ZETTLEMOYER, Luke. QLoRA: efficient finetuning of quantized LLMs. **arXiv**, 2023. Disponível em: <https://arxiv.org/abs/2305.14314>. Acesso em: 7 dez. 2026.

HU, Edward J. *et al.* LoRA: low-rank adaptation of large language models. **arXiv**, 2021. Disponível em: <https://arxiv.org/abs/2106.09685>. Acesso em: 7 dez. 2026.

LEWIS, Patrick *et al.* Retrieval-augmented generation for knowledge-intensive NLP tasks. **arXiv**, 2020. Disponível em: <https://arxiv.org/abs/2005.11401>. Acesso em: 7 dez. 2026.

NAÇÕES UNIDAS BRASIL. **Objetivo de Desenvolvimento Sustentável 9**: indústria, inovação e infraestrutura. Brasília, DF: ONU Brasil, 2026. Disponível em: <https://brasil.un.org/pt-br/sdgs/9>. Acesso em: 7 dez. 2026.

SEMERTZIDIS, Theodoros; SPATARU, Catalina; BLEISCHWITZ, Raimund. The nexus: estimation of water consumption for hydropower in Brazil. **Journal of Sustainable Development of Energy, Water and Environment Systems**, v. 7, n. 1, p. 122-138, 2019. DOI: 10.13044/j.sdewes.d6.0229. Disponível em: <http://www.sdewes.org/jsdewes/pid6.0229>. Acesso em: 7 dez. 2026.
