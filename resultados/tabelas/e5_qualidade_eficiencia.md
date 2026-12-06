| tarefa                 | cenario   | modelo                       |   Q_media |   Q_dp |   formato_ok |   schema_ok |   latencia_ms |   wh_por_item |   custo_usd_1k |   agua_l |   rodadas |
|:-----------------------|:----------|:-----------------------------|----------:|-------:|-------------:|------------:|--------------:|--------------:|---------------:|---------:|----------:|
| classificacao_tematica | rag       | llama-3.2-3b-instruct-q4_k_m |    0.2108 | 0.0589 |       1      |      0.6945 |      1360.1   |        0.0726 |         0.0106 |   0.0052 |         3 |
| classificacao_tematica | rag       | qwen2.5-1.5b-instruct-q4_k_m |    0.2802 | 0.0547 |       1      |      1      |       639.267 |        0.0301 |         0.0044 |   0.0022 |         3 |
| classificacao_tematica | rag       | qwen2.5-7b-instruct-q4_k_m   |    1      | 0      |       1      |      1      |      1584.33  |        0.0881 |         0.0128 |   0.0063 |         3 |
| qa_factual             | rag       | llama-3.2-3b-instruct-q4_k_m |    0.3728 | 0.04   |       1      |      1      |       573.1   |        0.0299 |         0.0044 |   0.0022 |         3 |
| qa_factual             | rag       | qwen2.5-1.5b-instruct-q4_k_m |    0.3901 | 0.0213 |       1      |      1      |       363.6   |        0.0166 |         0.0024 |   0.0012 |         3 |
| qa_factual             | rag       | qwen2.5-7b-instruct-q4_k_m   |    0.3631 | 0.0023 |       1      |      1      |       865.2   |        0.0468 |         0.0068 |   0.0034 |         3 |
| resumo_tecnico         | rag       | llama-3.2-3b-instruct-q4_k_m |    0.5042 | 0.0151 |       1      |      0.9722 |      1291.8   |        0.0693 |         0.0101 |   0.005  |         3 |
| resumo_tecnico         | rag       | qwen2.5-1.5b-instruct-q4_k_m |    0.4662 | 0.0162 |       1      |      0.8611 |      1036.97  |        0.0484 |         0.007  |   0.0035 |         3 |
| resumo_tecnico         | rag       | qwen2.5-7b-instruct-q4_k_m   |    0.5138 | 0.009  |       1      |      1      |      2233.73  |        0.1235 |         0.018  |   0.0089 |         3 |
| texto_formal           | rag       | llama-3.2-3b-instruct-q4_k_m |    0.2222 | 0.0299 |       0.6389 |      0.0278 |      3932.6   |        0.2171 |         0.0316 |   0.0156 |         3 |
| texto_formal           | rag       | qwen2.5-1.5b-instruct-q4_k_m |    0.4589 | 0.0107 |       1      |      1      |      1071.13  |        0.05   |         0.0073 |   0.0036 |         3 |
| texto_formal           | rag       | qwen2.5-7b-instruct-q4_k_m   |    0.6778 | 0.0102 |       1      |      0.9722 |      3077.93  |        0.1752 |         0.0255 |   0.0126 |         3 |
