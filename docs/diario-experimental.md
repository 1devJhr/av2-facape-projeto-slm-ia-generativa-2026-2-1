# Diário experimental

Registre toda decisão e todo desvio do protocolo: data, quem, o que, por quê e impacto nas rodadas.

| Data | Quem | Decisão / evento | Motivo | Impacto |
|------|------|------------------|--------|---------|
| 2026-12-04 | Grupo | Criação da proposta e do protocolo v1.0.0 (rascunho) | Entrega E1 | Nenhuma rodada ainda |
| 2026-12-04 | Grupo | Escolha do domínio: marco legal de CT&I (Lei de Inovação, Marco Legal, Lei do Bem) | Relação direta com a meta 9.5 e corpus em domínio público | Define corpus da E2 |
| 2026-12-04 | Grupo | Modelos: gpt-4o-mini (baseline), Qwen2.5-1.5B e Llama-3.2-3B em Q4_K_M | Cabem em CPU com ≤ 4 GB de RAM; padrão das aulas | Define a matriz de 144 rodadas |
| 2026-12-04 | Grupo | Baseline trocado de `gpt-4o-mini` (API paga) para `Qwen2.5-7B-Instruct` Q4_K_M local | Evitar custo financeiro; o grupo tem uma RTX 3060 de 12 GB que roda os 3 modelos | Nenhuma rodada feita antes; protocolo ainda não congelado |
| 2026-12-04 | Grupo | Energia medida igual para os 3 modelos (CodeCarbon, CPU + GPU + RAM) | Todos locais, então a medição é comparável | Remove a estimativa por token que seria usada para a API |
| 2026-12-04 | Grupo | Corpus coletado (5 atos, 523 artigos) e splits gerados (48 de teste e 16 de validação) | E2 | Splits validados: contagens, estratos e vazamento |
| 2026-12-04 | Grupo | Vazamento detectado entre rs06 (art. 108 da LPI) e rs13 (art. 133 da LPI): 35 de 82 8-gramas em comum | Texto de prorrogação quase idêntico | rs13 trocado pelo art. 18 da Lei do Bem |
| 2026-12-04 | Grupo | `texto_formal` na E4 usa métrica automática (schema, tema, urgência, palavras-chave e base legal); a rubrica humana entra na E6 | A E4 precisa de Q automático para as 72 rodadas | Registrado em `metrica_qualidade` no runs.csv |
| 2026-12-04 | Grupo | E4 executada: 72 rodadas, sem falhas, com 51,6 Wh no total | Matriz zero/few-shot completa | Tabelas e figuras geradas por `scripts/gerar_tabelas_e4.py` |
| 2026-12-04 | Grupo | Observação: Llama-3.2-3B no zero-shot devolve `palavras_chave` como string (schema inválido em 94% dos itens de texto formal) | Comportamento do modelo; a nova tentativa não corrige | Mantido como resultado (schema estrito do protocolo); few-shot corrige (97%) |
| 2026-12-05 | João Gabriel | Teste de fumaça (`--limite-itens`) passa a gravar os logs em `logs/fumaca/`, fora do Git | Antes ele escrevia em `logs/energia/` e `logs/execucao/`, misturando testes de outra máquina com os logs oficiais | Nenhum log oficial alterado; E4 reproduzida sem diferenças |
| 2026-12-06 | João Gabriel | E5 implementada: `src/rag.py`, cenário `rag` no executor e `scripts/ablacao_rag.py` | Entrega E5 | Nenhuma rodada oficial ainda |
| 2026-12-06 | João Gabriel | Embedder: `bge-m3` Q8_0 (GGUF) em um segundo llama-server; reranker opcional: `bge-reranker-v2-m3` Q8_0 | Rodam locais no mesmo llama.cpp b12991, sem custo de API | Hashes em `configs/modelos.yaml`, conferidos antes de subir o servidor |
| 2026-12-06 | João Gabriel | Detalhes do RAG fixados no YAML: trechos não cruzam artigos, tokens do bge-m3, consulta cortada em 1.024 tokens, contexto em `prompts/contexto_rag_v1.txt`, sem few-shot, reranking desligado | O protocolo não detalhava esses pontos | `prompt_versao` = `<tarefa>_v1+contexto_rag_v1` |
| 2026-12-06 | João Gabriel | O cenário `rag` roda sozinho; o índice é montado antes das rodadas, fora da medição | O embedder ocioso entraria na energia de outros cenários; o índice é um custo único | Declarar o custo do índice como limitação no artigo |
| 2026-12-06 | João Gabriel | Ablação mede a recuperação (acerto@k e MRR) na validação, sem gerar texto; regra: só troca a configuração do protocolo se o acerto@3 subir ≥ 0,125 | A validação tem 4 itens por tarefa, pouco para comparar Q gerado | Decisão registrada aqui antes das 36 rodadas no teste |
| 2026-12-06 | João Gabriel | Ablação da recuperação na validação (16 itens): nenhuma configuração supera o acerto@3 da configuração do protocolo (0,938); o reranker não melhora o acerto@3 e sobe a latência por consulta de cerca de 30 ms para 580–830 ms | Regra de decisão definida antes da ablação (troca só com ganho ≥ 0,125) | Mantida a configuração do protocolo: chunk 400, k = 3, sem reranking. Tabelas em `resultados/tabelas/e5_ablacao_*`; latências medidas no notebook (RTX 3060 6 GB), servem só para comparar configurações entre si |
