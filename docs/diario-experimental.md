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
