# Proposta — SLMs Sustentáveis para P&D e Inovação (ODS 9.5)

**Disciplina:** Laboratório de IA Generativa (LabIA) — FACAPE 2026.2
**Entrega:** E1 — Proposta e protocolo congelado
**Grupo:** grupo-XX *(preencher com o número oficial da turma)*
**Integrantes:** João Gabriel de Souza Costa; João Henrique Marques dos Reis
**Versão:** 1.0.0 — data de congelamento: ____/____/2026

---

## 1. Meta ODS e tema

- **ODS 9 — Indústria, Inovação e Infraestrutura:** construir infraestruturas resilientes, promover a industrialização inclusiva e sustentável e fomentar a inovação.
- **Meta 9.5:** fortalecer a pesquisa científica e melhorar as capacidades tecnológicas dos setores industriais, sobretudo em países em desenvolvimento, até 2030, incentivando a inovação e aumentando o número de trabalhadores de P&D e os gastos público e privado em P&D.

**Tema:** assistente de linguagem, rodando localmente, para orientar pesquisadores, ICTs (Instituições Científicas e Tecnológicas) e pequenas empresas sobre o marco legal brasileiro de ciência, tecnologia e inovação (CT&I): fomento, incentivos fiscais à P&D, propriedade intelectual e cooperação ICT–empresa.

## 2. Problema e relação com a meta

O acesso a instrumentos de apoio à P&D (Lei do Bem, subvenção econômica, encomendas tecnológicas, cooperação com ICTs) depende de entender um conjunto extenso de leis, decretos e guias. Pequenas empresas e grupos de pesquisa de regiões com menos estrutura, como o Sertão do São Francisco, em geral não têm equipe jurídica nem orçamento para consultorias ou APIs pagas de modelos grandes.

Um modelo de linguagem pequeno (SLM), executado em hardware modesto e sem custo por token, pode reduzir essa barreira. Isso contribui diretamente para a meta 9.5: mais empresas e pesquisadores conseguem acessar os instrumentos que **aumentam o gasto em P&D** e **ampliam a capacidade tecnológica local**. A pergunta é se esse ganho de acesso vem com qualidade suficiente e custo ambiental menor.

## 3. Pergunta de pesquisa e hipóteses

**Pergunta:** um SLM local (1,5B–3B parâmetros, quantizado), com few-shot, RAG ou LoRA, atinge qualidade comparável à de um modelo aberto maior (7B) nas tarefas de orientação sobre o marco legal de CT&I, com menor energia, custo, água e latência?

| ID | Hipótese | Como será testada |
|----|----------|-------------------|
| H1 | O melhor SLM com RAG atinge **≥ 90% da qualidade (Q)** do baseline grande em pelo menos 3 das 4 tarefas. | Razão Q_SLM / Q_baseline com IC95 por bootstrap |
| H2 | Few-shot melhora Q em relação ao zero-shot nas tarefas de formato rígido (classificação e texto formal). | Teste pareado por item (Wilcoxon / McNemar) |
| H3 | RAG reduz alucinação em QA factual (fidelidade maior) em todos os modelos. | Taxa de respostas fiéis ao trecho recuperado |
| H4 | No perfil `instituicao_orcamento_restrito`, o GUS do melhor SLM supera o do baseline. | GUS nos 3 perfis + análise de sensibilidade |

## 4. Corpus (domínio)

Documentos públicos e oficiais em pt-BR. Atos oficiais (leis, decretos) não têm proteção de direito autoral no Brasil (Lei 9.610/1998, art. 8º, IV). A lista completa, com URL, data de coleta e hash, fica em `docs/dicionario-de-dados.md` (E2).

Fontes planejadas:
1. Lei 10.973/2004 (Lei de Inovação) e Decreto 9.283/2018 (regulamentação).
2. Lei 13.243/2016 (Marco Legal de CT&I) e EC 85/2015.
3. Lei 11.196/2005, Capítulo III (Lei do Bem: incentivos fiscais à P&D).
4. Lei 9.279/1996 (Propriedade Industrial), trechos sobre patentes e titularidade.
5. Estratégia Nacional de CT&I (ENCTI) e guias públicos do MCTI/FINEP sobre instrumentos de fomento.

Nenhum dado pessoal é coletado. `dados/bruto/` não é versionado.

## 5. Desenho experimental (resumo)

- **3 modelos, todos locais e gratuitos** (GGUF Q4_K_M via llama.cpp, GPU RTX 3060): baseline grande `Qwen2.5-7B-Instruct` + 2 SLMs `Qwen2.5-1.5B-Instruct` e `Llama-3.2-3B-Instruct`.
- **4 tarefas** (padrão da disciplina): `qa_factual`, `resumo_tecnico`, `classificacao_tematica`, `texto_formal`.
- **4 cenários:** `zero_shot`, `few_shot`, `rag`, `lora`.
- **3 repetições** com seeds fixas `[13, 29, 47]`.
- **Matriz completa:** 3 × 4 × 4 × 3 = **144 rodadas** em `experiments/runs.csv` (E4 cobre as 72 rodadas de zero/few-shot).
- **Conjunto de teste:** 48 itens (12 por tarefa), estratificados em favorável / borda / adversário.

Detalhes congelados em `docs/protocolo.md` e `configs/`.

## 6. Métricas

Qualidade (Q) por tarefa, energia (E, kWh), custo (C, US$/1k respostas), latência (L, ms), água (W, litros) e o **GreenUtilityScore**: `GUS = a·Q − b·E − c·C − d·L`, em 3 perfis de pesos que somam 1,0.

## 7. Cronograma (alinhado às entregas)

| Entrega | Conteúdo | Responsável principal |
|---------|----------|------------------------|
| E1 | Proposta, protocolo, configs | Ambos |
| E2 | Coleta, limpeza, splits, dicionário de dados | João Henrique |
| E3 | Prompts, `src/inferencia.py`, `src/metricas.py` | João Gabriel |
| E4 | Baseline + SLMs zero/few-shot (72 rodadas) | Ambos |
| E5 | RAG + ablação (k, chunking, re-ranking) | João Henrique |
| E6 | LoRA/QLoRA + avaliação humana cega | João Gabriel |
| E7 | Energia, custo, água, GUS, estatística | Ambos |
| E8 | Artigo IMRaD, slides, Docker, README, defesa | Ambos |

*(A divisão é uma proposta inicial; os dois integrantes precisam conseguir explicar qualquer parte na defesa individual.)*

## 8. Riscos e mitigação

| Risco | Mitigação |
|-------|-----------|
| SLM local lento demais em CPU | Modelos ≤ 3B em Q4_K_M, contexto ≤ 4096, 3 threads; GPU, se houver, registrada no log |
| LoRA exige GPU | QLoRA 4-bit em Colab/Kaggle; adaptador fora do Git, convertido para GGUF |
| Custo financeiro | Nenhum: modelos abertos e locais; o custo reportado é só a energia elétrica |
| Vazamento teste → prompt | Exemplos few-shot e base do RAG separados do teste (split de validação) |
| Concordância humana baixa | Rubrica com âncoras e rodada de calibração com 5 itens fora do teste |
