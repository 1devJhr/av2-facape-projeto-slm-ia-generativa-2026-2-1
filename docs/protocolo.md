# Protocolo experimental (congelado)

**Projeto:** SLMs Sustentáveis para P&D e Inovação (ODS 9.5)
**Versão do protocolo:** 1.0.0 — congelado em ____/____/2026
**Configs correspondentes:** `configs/experimento-base.yaml`, `configs/modelos.yaml`, `configs/gus-perfis.yaml`

> Depois de congelado, este protocolo não muda em silêncio. Qualquer alteração vira nova versão (1.0.1, 1.1.0…) com registro em `docs/diario-experimental.md` (data, o que mudou, por quê e quais rodadas ficam afetadas). Rodadas feitas em versões diferentes não se comparam.

---

## 1. Objetivo

Comparar 3 modelos locais (1 modelo maior de referência, 7B, e 2 SLMs de 1,5B e 3B) em 4 tarefas de orientação sobre o marco legal brasileiro de CT&I, em 4 cenários de adaptação, medindo qualidade, energia, custo, água e latência, e decidir pelo GreenUtilityScore (GUS) em 3 perfis.

**Critério de sucesso do SLM (padrão da disciplina):** Q_SLM ≥ 0,90 × Q_baseline, com E e C menores.

## 2. Fatores e níveis

| Fator | Níveis |
|-------|--------|
| Modelo (3) | `qwen2.5-7b-instruct-q4_k_m` (baseline grande) · `qwen2.5-1.5b-instruct-q4_k_m` (SLM) · `llama-3.2-3b-instruct-q4_k_m` (SLM). Todos locais, via llama.cpp com GPU (RTX 3060 12 GB) |
| Tarefa (4) | `qa_factual` · `resumo_tecnico` · `classificacao_tematica` · `texto_formal` |
| Cenário (4) | `zero_shot` · `few_shot` (3 exemplos) · `rag` (top-k = 3) · `lora` |
| Repetição (3) | seeds 13, 29, 47 |

**Matriz completa:** 3 × 4 × 4 × 3 = **144 rodadas**. Cada rodada processa todos os itens de teste da tarefa e vira uma linha em `experiments/runs.csv`. A saída por item fica em `logs/execucao/`.

- **E4:** cenários `zero_shot` e `few_shot` → 3 × 4 × 2 × 3 = **72 rodadas**.
- **E5:** `rag` (+ ablação, que não entra nas 144).
- **E6:** `lora`, aplicado aos 3 modelos (QLoRA). O conjunto de treino (`dados/splits/treino.csv`) é construído na E6 a partir de artigos que não aparecem no teste.

## 3. Corpus e splits

- **Fonte:** atos oficiais e guias públicos de CT&I (lista em `docs/proposta.md`, §4). Licença: domínio público (Lei 9.610/1998, art. 8º, IV) ou licença aberta indicada na fonte.
- **Bruto** em `dados/bruto/` (fora do Git) → **limpo** em `dados/processado/` (regras em `dados/processado/regras-limpeza.txt`) → **splits** em `dados/splits/`.
- **Splits:**
  - `teste.csv`: **48 itens, 12 por tarefa** (mínimo exigido: 40 no total e 8 por tarefa). Por tarefa: 6 favoráveis, 4 de borda e 2 adversários.
  - `validacao.csv`: 16 itens (4 por tarefa). É de onde saem os exemplos few-shot e onde se calibra o RAG (k, chunk). **Nunca** se ajusta nada olhando o teste.
  - `treino.csv`: pares instrução → resposta para LoRA, gerados a partir de documentos **diferentes** dos usados no teste.
- **Anti-vazamento:** checagem por hash de enunciado e por sobreposição de n-gramas (n = 8) entre teste e treino/validação; o script falha se houver interseção.
- **Rótulo-ouro:** escrito por um integrante e revisado pelo outro, citando artigo e lei de origem.

## 4. Tarefas e métricas de qualidade (Q ∈ [0, 1])

| Tarefa | Entrada → saída | Métrica Q | Formato |
|--------|-----------------|-----------|---------|
| `qa_factual` | Pergunta sobre o marco legal → resposta curta + fonte | F1 de tokens vs. ouro (normalizado), mais **fidelidade** (0/1, a resposta é sustentada pela fonte) | JSON `{resposta, fonte}` |
| `resumo_tecnico` | Trecho de lei/guia (≤ 1.500 tokens) → resumo em ≤ 120 palavras | ROUGE-L F vs. resumo-ouro, mais avaliação humana (E6) | texto |
| `classificacao_tematica` | Trecho → 1 de 6 classes | **Macro-F1** | JSON `{classe, confianca, justificativa}` |
| `texto_formal` | Situação → ofício/parecer formal + metadados | **E4 (automática):** média de 5 critérios 0/1 ou [0, 1]: schema válido, tema correto, urgência correta, cobertura das palavras-chave do ouro e citação da base legal esperada. **E6:** rubrica humana 1–5 normalizada | JSON `{parecer, tema, urgencia, palavras_chave}` |

**Classes de `classificacao_tematica`:** `financiamento_fomento`, `incentivo_fiscal`, `propriedade_intelectual`, `recursos_humanos_pd`, `infraestrutura_pesquisa`, `cooperacao_ict_empresa`.

**Métricas de formato (todas as tarefas com JSON):** `formato_ok` (JSON parseável) e `schema_ok` (pydantic com `extra="forbid"`). Item com formato inválido recebe Q = 0 naquele item. Há 1 retry por item, que é registrado.

## 5. Parâmetros congelados

| Parâmetro | Valor |
|-----------|-------|
| temperatura | 0,2 |
| top_p | 0,9 |
| max_tokens resposta | 512 |
| contexto (SLM) | 4096 |
| threads llama.cpp | 3 |
| quantização SLM | Q4_K_M |
| seeds | 13, 29, 47 |
| few-shot | 3 exemplos fixos por tarefa, do split de validação |
| RAG | embedder `bge-m3` local, chunk de 400 tokens com 15% de sobreposição, top-k = 3, cosseno sobre vetores normalizados |
| LoRA | QLoRA 4-bit, r = 16, α = 32, dropout 0,05, 2 épocas, lr 2e-4, só no SLM; adaptador fora do Git |

Os prompts são versionados em `prompts/<tarefa>_v<N>.txt`. Zero-shot e few-shot usam o mesmo system prompt; o few-shot acrescenta 3 pares user/assistant da validação (ids em `configs/experimento-base.yaml`). A versão do prompt entra em cada linha do `runs.csv`. Se a saída JSON for inválida, há 1 nova tentativa com mensagem de correção; tokens e latência das duas tentativas são somados.

## 6. Eficiência: energia, custo, latência e água

- **Latência (L):** ms por item, de parede (`time.perf_counter`), média por rodada. Inclui a recuperação no cenário RAG.
- **Energia (E, kWh):**
  - Local: **CodeCarbon** (`OfflineEmissionsTracker`, país BRA) envolvendo cada rodada; log em `logs/energia/`.
  - Como todos os modelos rodam na mesma máquina, a energia é medida do mesmo jeito para os 3 (CPU + GPU + RAM pelo CodeCarbon, com a GPU lida via NVML).
- **Custo (C, US$ por 1.000 respostas):**
  - Sem API: custo = energia × tarifa elétrica (R$/kWh convertido para US$, cotação e data registradas). A amortização do hardware fica de fora e é declarada.
- **Água (W, litros):** `W = E × PUE × WUE_site + E × PUE × WUE_fonte`. Fatores no YAML com fonte. Local: PUE = 1,0 e WUE só da geração elétrica; datacenter: PUE e WUE publicados pelo provedor ou médias da literatura.
- Todo fator tem **valor, unidade, fonte e data** em `configs/experimento-base.yaml`. Os logs brutos ficam em `logs/`.

## 7. GreenUtilityScore

`GUS = a·Q − b·Ê − c·Ĉ − d·L̂`, com a + b + c + d = 1,0.

- **Normalização min–max** de E, C e L sobre **o mesmo conjunto de referência** em todos os perfis: todas as rodadas da matriz completa (3 modelos × 4 cenários) **da mesma tarefa**. Q já está em [0, 1] e não é renormalizado.
- **Perfis** (definidos em `configs/gus-perfis.yaml`):

| Perfil | a (Q) | b (E) | c (C) | d (L) |
|--------|-------|-------|-------|-------|
| `qualidade` | 0,70 | 0,10 | 0,10 | 0,10 |
| `economico` | 0,50 | 0,20 | 0,20 | 0,10 |
| `instituicao_orcamento_restrito` | 0,35 | 0,25 | 0,30 | 0,10 |

- **Sensibilidade:** varrer cada peso em ±0,10 (renormalizando os outros para manter a soma em 1,0) e reportar em quais pesos a decisão SLM × baseline se inverte.
- **Fronteira de Pareto:** Q × E e Q × C por tarefa, marcando as configurações não dominadas.

## 8. Estatística

- Unidade de análise: o **item**, pareado entre configurações (mesmos itens e seeds).
- **IC95 por bootstrap** (10.000 reamostragens de itens, seed 13) para Q, para a razão Q_SLM/Q_baseline e para o GUS.
- **Comparações pareadas:** McNemar para métricas 0/1 (formato, fidelidade, acerto) e Wilcoxon de postos sinalizados para métricas contínuas (F1, ROUGE-L, rubrica).
- **Correção para comparações múltiplas:** Holm–Bonferroni dentro de cada hipótese.
- Tamanho de efeito: diferença de médias com IC95, mais r de Wilcoxon / odds ratio de McNemar.
- Variação entre seeds reportada como desvio-padrão das 3 repetições.

## 9. Avaliação humana cega (E6)

- **Escopo:** `resumo_tecnico` e `texto_formal` (os 12 itens de teste de cada uma), para a melhor configuração de cada modelo. Também uma amostra de 12 itens de `qa_factual` para fidelidade.
- **Cegamento:** saídas embaralhadas com IDs aleatórios (seed 47); a chave modelo ↔ ID fica num arquivo separado, aberto só depois das notas.
- **Avaliadores:** os 2 integrantes, mais 1 avaliador externo se possível; **todo item recebe ≥ 2 avaliações**.
- **Rubrica (1–5):** correção jurídica, completude, clareza, adequação ao registro formal. As âncoras de cada nota ficam em `resultados/avaliacao-humana/rubrica.md`.
- **Calibração:** 5 itens fora do teste antes de começar.
- **Concordância:** kappa de Cohen ponderado quadrático (alvo ≥ 0,60) ou ICC(2,k) (alvo ≥ 0,70). Abaixo do alvo, recalibra-se e repete-se, registrando no diário.

## 10. Registro: `experiments/runs.csv`

Uma linha por rodada (modelo × tarefa × cenário × seed). Colunas:

```
run_id,timestamp,protocolo_versao,config_versao,prompt_versao,modelo,tarefa,cenario,seed,repeticao,
n_itens,n_in_total,n_out_total,formato_ok_taxa,schema_ok_taxa,qualidade,metrica_qualidade,
latencia_ms_media,energia_kwh,custo_usd_1k,agua_l,hardware,status,observacao
```

- `status` ∈ {`ok`, `falha`, `nao_aplicavel`}. Rodadas com falha **não são apagadas**: são refeitas com novo `run_id` e a anterior fica marcada.
- Tabelas e figuras saem **só** de scripts que leem `runs.csv` (`resultados/tabelas/`, `resultados/figuras/`). Nada é digitado à mão.

## 11. Ameaças à validade

- **Interna:** o baseline de 7B é local, não um modelo de fronteira via API, então a comparação mede "SLM × modelo maior aberto"; a carga de fundo da máquina afeta a medição local (mitigação: máquina dedicada durante a rodada, mesmas condições).
- **Construto:** F1 de tokens e ROUGE subestimam respostas corretas com outras palavras (mitigação: avaliação humana e fidelidade).
- **Externa:** corpus restrito à legislação federal de CT&I; os resultados podem não valer para outros domínios.
- **Conclusão:** 48 itens dão pouco poder estatístico para diferenças pequenas; decidir pelos IC95, não por médias pontuais.

## 12. Reprodutibilidade

- `requirements.txt` com versões fixas, Python 3.12, Dockerfile com imagem de tag fixa (E8).
- Modelos GGUF identificados por repositório e hash SHA-256 em `configs/modelos.yaml` (os pesos não vão para o Git).
- Comando único `make repro` (E8) que regenera tabelas e figuras a partir de `runs.csv`.
