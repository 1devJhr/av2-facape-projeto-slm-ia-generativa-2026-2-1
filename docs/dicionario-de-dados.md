# Dicionário de dados (E2)

## 1. Fontes do corpus

Todas as fontes são atos oficiais da República, em **domínio público** (Lei 9.610/1998, art. 8º, IV). Coletadas em 2026-12-04 pelo `scripts/coletar_corpus.py`. URL e SHA-256 de cada arquivo ficam em `dados/processado/manifesto_bruto.csv`.

| Sigla | Ato | URL | Artigos extraídos |
|-------|-----|-----|-------------------|
| L10973 | Lei 10.973/2004 (Lei de Inovação) | planalto.gov.br/ccivil_03/_ato2004-2006/2004/lei/l10.973.htm | 41 |
| D9283 | Decreto 9.283/2018 (regulamento do Marco Legal de CT&I) | planalto.gov.br/ccivil_03/_ato2015-2018/2018/decreto/d9283.htm | 85 |
| L13243 | Lei 13.243/2016 (Marco Legal de CT&I) | planalto.gov.br/ccivil_03/_ato2015-2018/2016/lei/l13243.htm | 17 |
| L11196 | Lei 11.196/2005 (Lei do Bem) | planalto.gov.br/ccivil_03/_ato2004-2006/2005/lei/l11196.htm | 137 |
| L9279 | Lei 9.279/1996 (Propriedade Industrial) | planalto.gov.br/ccivil_03/leis/l9279.htm | 247 |

Os números exatos saem da execução do `scripts/processar_corpus.py`. Não há dados pessoais: são só textos legais.

## 2. Pipeline

```
scripts/coletar_corpus.py     -> dados/bruto/*.htm (fora do Git) + dados/processado/manifesto_bruto.csv
scripts/processar_corpus.py   -> dados/processado/artigos.csv
dados/anotacoes/itens.yaml    (anotação manual do grupo)
scripts/construir_splits.py   -> dados/splits/teste.csv, dados/splits/validacao.csv
```

Regras de limpeza: `dados/processado/regras-limpeza.txt`.

## 3. `dados/processado/artigos.csv`

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `id` | texto | `<sigla>-art<número>`, ex.: `L10973-art3-B` |
| `sigla` | texto | Ato de origem (tabela da seção 1) |
| `artigo` | texto | Número do artigo, com sufixo de letra se houver (`3-B`) |
| `n_caracteres` | inteiro | Tamanho do texto limpo |
| `sha256` | texto | 16 primeiros caracteres do SHA-256 do texto |
| `texto` | texto | Texto vigente do artigo, sem dispositivos revogados nem notas editoriais |

## 4. `dados/splits/teste.csv` e `validacao.csv`

| Coluna | Tipo | Descrição |
|--------|------|-----------|
| `id` | texto | `qa`, `rs`, `cl` ou `tf` + número |
| `split` | texto | `teste` ou `validacao` |
| `tarefa` | texto | `qa_factual`, `resumo_tecnico`, `classificacao_tematica`, `texto_formal` |
| `estrato` | texto | `favoravel` (caso típico), `borda` (exige detalhe ou tem ambiguidade), `adversario` (premissa falsa, fora do corpus ou pedido que a lei não ampara) |
| `fonte` | texto | `id` do artigo que fundamenta o ouro, ou `nenhuma` (pergunta fora do corpus) |
| `entrada` | texto | O que o modelo recebe: pergunta (QA), texto do artigo, truncado em 3.000 caracteres (resumo e classificação), ou situação (texto formal) |
| `ouro` | texto | Resposta de referência, resumo de referência, classe correta ou parecer de referência |
| `ouro_json` | JSON | Só em `texto_formal`: `tema`, `urgencia`, `palavras_chave`, `base_legal` |
| `hash_entrada` | texto | SHA-256 (16 caracteres) da entrada, usado na checagem de vazamento |

**Tamanho:** teste com 48 itens (12 por tarefa; 6 favoráveis, 4 de borda e 2 adversários por tarefa) e validação com 16 itens (4 por tarefa).

### Domínios de valores

- **Classes / temas:** `financiamento_fomento` (subvenção, financiamento, participação societária, encomenda tecnológica, apoio a inventor), `incentivo_fiscal` (Lei do Bem e deduções), `propriedade_intelectual` (patentes, marcas, desenho industrial, titularidade, licenciamento, ganhos do criador), `recursos_humanos_pd` (bolsas, afastamento e mobilidade de pesquisadores), `infraestrutura_pesquisa` (laboratórios, parques, incubadoras, ambientes de inovação), `cooperacao_ict_empresa` (acordos de parceria, serviços técnicos, alianças).
- **Urgência:** `alta` (prazo ou sanção iminente), `media` (decisão de projeto em curso), `baixa` (consulta exploratória).
- **Regra de desempate na classificação:** vale o **mecanismo jurídico principal** do artigo. Exemplo: o art. 19-A da Lei do Bem envolve ICT, mas o mecanismo é uma exclusão do lucro real, então a classe é `incentivo_fiscal`.

## 5. Anotação e qualidade

- O gabarito foi escrito a partir do texto vigente de cada artigo, que foi conferido no próprio `artigos.csv`.
- **Revisão cruzada:** cada item deve ser revisado pelo outro integrante antes do congelamento. Registrar a revisão no diário.
- **Anti-vazamento** (`construir_splits.py`, falha se violado):
  1. nenhuma entrada idêntica entre teste e validação;
  2. em resumo e classificação, nenhum artigo aparece nos dois splits da mesma tarefa;
  3. dentro da mesma tarefa, no máximo 20% de 8-gramas compartilhados. Fórmulas legais padrão, como "pesquisa tecnológica e desenvolvimento de inovação tecnológica", se repetem entre artigos e não contam como vazamento abaixo desse limiar.
- Os exemplos few-shot vêm só da validação.
- O conjunto de treino do LoRA (E6) exclui os artigos usados no teste e na validação (seção 6).

## 6. `dados/splits/treino.csv` (E6)

Gerado por `scripts/construir_treino.py`. Mesmas colunas de `teste.csv`, com `split` = `estrato` = `treino` e ids `tr-qa001`, `tr-rs001` etc.

- **Método:** destilação do baseline. O Qwen2.5-7B (professor) gera os ouros a partir de artigos que não são fonte de nenhum item de teste ou validação. Resumo e classificação usam o próprio prompt da tarefa com os 3 exemplos few-shot; QA e texto formal usam os prompts de geração de `prompts/treino/`, que criam a pergunta (ou a consulta) e a resposta (ou o parecer).
- **Pool:** artigos com pelo menos 40 palavras, sem 8-gramas compartilhados acima de 20% com o teste ou a validação e, na Lei 11.196, só o Capítulo III (arts. 17 a 26); os outros capítulos tratam de temas fora do domínio.
- **Tamanho:** 50 itens por tarefa (200 no total), com amostragem alternada entre os atos (seed 13).
- **Filtros:** schema válido, tamanhos dentro do pedido, confiança ≥ 0,7 na classificação, parecer citando o artigo e nenhuma entrada repetida. Os descartes ficam em `treino_manifesto.json`.
- **Anti-vazamento:** o script falha se houver fonte de teste ou validação, entrada idêntica ou mais de 20% de 8-gramas compartilhados com qualquer entrada ou ouro deles.
- **`treino_chat.jsonl`:** os mesmos itens no formato de conversa (system e user do prompt zero-shot v1 e a resposta no formato da tarefa), pronto para o treino do QLoRA.
- **Limitação:** os ouros de treino não foram escritos por pessoas; o LoRA aprende a imitar o 7B. Não há itens adversários no treino.
