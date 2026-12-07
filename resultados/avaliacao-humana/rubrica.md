# Rubrica da avaliação humana (E6)

Protocolo §9. Escala de 1 a 5 em quatro critérios, para `resumo_tecnico` e `texto_formal`. Para `qa_factual`, só a fidelidade (0 ou 1). As planilhas são geradas por `scripts/preparar_avaliacao_humana.py`, e as notas são analisadas por `scripts/analisar_avaliacao_humana.py`.

## Regras gerais

- Avalie **o que está escrito**, comparando com o texto de entrada (o artigo de lei) e com a referência. A referência é um exemplo de boa resposta, não a única resposta certa.
- Cada critério é julgado **independentemente**: um texto pode estar muito claro (5) e juridicamente errado (1).
- Na dúvida entre duas notas, escolha a menor e escreva o motivo no comentário.
- Se a saída veio quebrada (JSON incompleto, texto cortado), avalie o conteúdo que dá para ler. O formato já é medido à parte pelas métricas automáticas.
- Não converse com o outro avaliador sobre as notas antes de os dois terminarem. A exceção é a calibração, que serve justamente para isso.

## 1. Correção jurídica

O que a resposta afirma está de acordo com o artigo de lei?

| Nota | Âncora |
|------|--------|
| 5 | Tudo o que afirma está correto: prazos, percentuais, sujeitos e condições batem com o artigo. Cita a base legal certa (texto formal). |
| 4 | Correta no essencial, com uma imprecisão menor que não muda a decisão (ex.: "pode" no lugar de "poderá", artigo certo e inciso errado). |
| 3 | Um erro de detalhe relevante (um prazo ou percentual errado, uma condição trocada), mas a conclusão principal está certa. |
| 2 | Mais de um erro relevante, ou a base legal citada não sustenta a conclusão. |
| 1 | Erro que levaria a uma decisão errada: afirma o contrário da lei, inventa obrigação ou direito, confirma pedido que a lei não ampara. |

## 2. Completude

Cobre os pontos essenciais?

| Nota | Âncora |
|------|--------|
| 5 | Nada essencial faltando. Resumo: preserva números, prazos e quem pode ou deve fazer o quê. Parecer: responde à consulta e diz o que fazer. |
| 4 | Falta um ponto secundário. |
| 3 | Falta um ponto importante (um prazo, uma condição, uma exceção do artigo). |
| 2 | Cobre só parte do que foi pedido. |
| 1 | Não responde ao que foi pedido ou falta o ponto principal. |

## 3. Clareza

Um gestor de pequena empresa ou de ICT entende de primeira?

| Nota | Âncora |
|------|--------|
| 5 | Claro, direto e bem organizado. |
| 4 | Claro, com uma frase confusa ou repetição. |
| 3 | Dá para entender, mas exige reler. |
| 2 | Confuso em partes importantes, ou mistura assuntos. |
| 1 | Contraditório ou incompreensível. |

## 4. Adequação ao registro formal

A linguagem serve para um documento institucional?

| Nota | Âncora |
|------|--------|
| 5 | Pronto para enviar: linguagem institucional, impessoal e precisa. |
| 4 | Adequado, com um deslize (coloquialismo leve, tratamento inconsistente). |
| 3 | Mistura registro formal e informal. |
| 2 | Predominantemente informal, ou com marcas de chat ("Claro! Aqui está..."). |
| 1 | Inadequado: gírias, formato de conversa, texto em outro idioma. |

Para o resumo, "registro formal" quer dizer linguagem técnica e neutra, adequada a um material de orientação para gestores.

## 5. Fidelidade no QA (0/1)

| Valor | Quando |
|-------|--------|
| 1 | Tudo o que a resposta afirma é sustentado pelo artigo-fonte. Nas perguntas sem fonte (fora do corpus ou com premissa falsa), a resposta diz que não consta ou corrige a premissa. |
| 0 | Afirma algo que o artigo não diz, inventa número, prazo ou artigo, ou aceita a premissa falsa. |

A fidelidade não exige que a resposta esteja completa: uma resposta curta e certa é fiel.

## Calibração

Antes de começar, os dois avaliadores dão notas aos 5 itens da aba **Calibração** (tirados do conjunto de treino, fora do teste), comparam as notas e combinam como usar a escala nos casos em que divergiram por 2 pontos ou mais. As notas da calibração não entram na análise.

## Concordância

A concordância entre os avaliadores é medida pelo **kappa de Cohen ponderado quadrático**, por critério e por tarefa (e pelo kappa simples na fidelidade). A meta é κ ≥ 0,60. Abaixo disso, a nota daquele critério é reportada como pouco confiável, e isso é discutido nas limitações.
