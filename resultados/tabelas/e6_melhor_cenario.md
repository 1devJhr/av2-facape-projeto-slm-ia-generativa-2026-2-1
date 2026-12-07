| tarefa                 | modelo                       | cenario   |   Q_media |   Q_dp |   wh_por_item |   latencia_ms |   razao_vs_melhor_baseline |
|:-----------------------|:-----------------------------|:----------|----------:|-------:|--------------:|--------------:|---------------------------:|
| classificacao_tematica | llama-3.2-3b-instruct-q4_k_m | lora      |    0.8556 | 0.0481 |        0.0351 |       688.433 |                      0.856 |
| classificacao_tematica | qwen2.5-1.5b-instruct-q4_k_m | lora      |    0.7095 | 0.099  |        0.0196 |       444     |                      0.71  |
| classificacao_tematica | qwen2.5-7b-instruct-q4_k_m   | few_shot  |    1      | 0      |        0.0624 |      1101     |                      1     |
| qa_factual             | llama-3.2-3b-instruct-q4_k_m | rag       |    0.3728 | 0.04   |        0.0299 |       573.1   |                      1.027 |
| qa_factual             | qwen2.5-1.5b-instruct-q4_k_m | rag       |    0.3901 | 0.0213 |        0.0166 |       363.6   |                      1.074 |
| qa_factual             | qwen2.5-7b-instruct-q4_k_m   | rag       |    0.3631 | 0.0023 |        0.0468 |       865.2   |                      1     |
| resumo_tecnico         | llama-3.2-3b-instruct-q4_k_m | rag       |    0.5042 | 0.0151 |        0.0693 |      1291.8   |                      0.969 |
| resumo_tecnico         | qwen2.5-1.5b-instruct-q4_k_m | rag       |    0.4662 | 0.0162 |        0.0484 |      1036.97  |                      0.896 |
| resumo_tecnico         | qwen2.5-7b-instruct-q4_k_m   | few_shot  |    0.5202 | 0.0085 |        0.1149 |      2011.9   |                      1     |
| texto_formal           | llama-3.2-3b-instruct-q4_k_m | lora      |    0.5944 | 0.0597 |        0.1082 |      2075.83  |                      0.877 |
| texto_formal           | qwen2.5-1.5b-instruct-q4_k_m | few_shot  |    0.5467 | 0.0346 |        0.0396 |       848.9   |                      0.807 |
| texto_formal           | qwen2.5-7b-instruct-q4_k_m   | rag       |    0.6778 | 0.0102 |        0.1752 |      3077.93  |                      1     |
