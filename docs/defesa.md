# Roteiro da defesa (E8)

Apresentação: `slides/apresentacao.pptx` (24 slides, ~12 min). As falas de cada slide estão nas notas do apresentador.

| Slides | Quem | Assunto | Tempo |
|--------|------|---------|-------|
| 1–15 | João Henrique | tema, motivação (ODS 9.5), pergunta, hipóteses, desenho das 144 rodadas, cenários, pipeline, métricas, melhor cenário por tarefa, gráfico de qualidade por cenário, RAG | ~6 min |
| 16–24 | João Gabriel | LoRA, H1, avaliação humana, GUS, fronteira de Pareto, balanço das hipóteses, conclusão, recomendações, perguntas | ~6 min |

Antes da defesa: instalar as fontes Electrolize e Cairo (Google Fonts) no PC da apresentação, senão o PowerPoint troca a fonte e alguns títulos quebram linha. Levar também uma cópia em PDF (no PowerPoint: Arquivo > Exportar), gerada no próprio PC com as fontes instaladas. O slide final de créditos do Slidesgo é obrigatório na licença gratuita.

## Perguntas prováveis e respostas curtas

**Por que o baseline é um 7B local e não um modelo de API?**
Para medir a energia do mesmo jeito nos 3 modelos (CodeCarbon na mesma RTX 3060) e não ter custo de API. A troca foi registrada no diário antes de qualquer rodada.

**A H1 não se confirmou. O trabalho falhou?**
Não. A H1 era uma pergunta pré-registrada e a resposta foi "em 2 de 4 tarefas" (QA e resumo). Reportamos como está. A H4, que é a pergunta prática do ODS 9.5 (vale a pena com orçamento restrito?), foi confirmada nas 4 tarefas e resiste à variação de ±0,10 nos pesos.

**12 itens por tarefa não é pouco?**
É, e está nas limitações. Por isso usamos IC95 por bootstrap e Wilcoxon com correção de Holm: nenhuma diferença de Q entre o melhor SLM e o 7B é significativa, então não dá para dizer que o SLM é pior nem que é igual.

**Por que o RAG piorou a classificação?**
O artigo de entrada já está no prompt; o contexto recuperado traz outros artigos e o modelo pequeno passa a classificar o contexto. Um artigo longo (art. 2º da Lei 13.243) ocupa 18% das posições recuperadas. Não ajustamos nada olhando o teste; ficou registrado como resultado.

**O LoRA foi treinado com dados gerados pelo próprio 7B. Isso não vicia a comparação?**
É destilação: o LoRA aprende o formato do 7B, não fatos novos (no QA ele não ajuda). Os artigos de treino ficam fora do teste e da validação. Está declarado no artigo.

**Os avaliadores humanos são do grupo. A avaliação é confiável?**
O cegamento é parcial e isso está declarado. A concordância (kappa ponderado) passou da meta de 0,60 nos dois critérios que sustentam as conclusões: correção jurídica do texto formal (0,64) e fidelidade do QA (0,73). Os critérios de estilo ficaram abaixo e são tratados como pouco confiáveis.

**Por que a métrica automática do parecer não vale?**
A correlação de Spearman entre ela e a correção jurídica humana foi 0,09. Por isso o GUS do texto formal usa a nota humana, como o protocolo previa.

**De onde vêm os fatores de custo e água?**
Tarifa de R$ 1,07/kWh (Neoenergia PE, REH ANEEL 3.583/2026, com tributos), PTAX de 30/11/2026 e água entre 2,0 L/kWh (resfriamento de termelétricas) e 65,08 L/kWh (evaporação de hidrelétricas, Semertzidis et al. 2019, usado como limite superior). Estão no `configs/experimento-base.yaml` e são recalculados a partir da energia medida.

**Dá para reproduzir?**
Sim: `make repro` regenera as 53 tabelas a partir do `runs.csv` e confere com as versionadas. Refazer as rodadas exige GPU, o llama.cpp b12991 e os GGUF (hashes em `configs/modelos.yaml`).

**O que vocês recomendam para um NIT do interior?**
SLM local com RAG para QA e com few-shot ou RAG para resumo. Para pareceres, nenhum modelo testado dispensa revisão humana.
