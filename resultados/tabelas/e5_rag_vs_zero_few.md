| modelo                       | tarefa                 | comparacao      |   Q_item_ref |   Q_item_rag |   delta |   p_wilcoxon |   n_itens |   p_holm | significativo_5pct   |
|:-----------------------------|:-----------------------|:----------------|-------------:|-------------:|--------:|-------------:|----------:|---------:|:---------------------|
| llama-3.2-3b-instruct-q4_k_m | classificacao_tematica | rag - zero_shot |        0.778 |        0.306 |  -0.472 |       0.0156 |        12 |   0.3432 | False                |
| llama-3.2-3b-instruct-q4_k_m | classificacao_tematica | rag - few_shot  |        0.806 |        0.306 |  -0.5   |       0.0488 |        12 |   0.976  | False                |
| llama-3.2-3b-instruct-q4_k_m | qa_factual             | rag - zero_shot |        0.175 |        0.373 |   0.198 |       0.0576 |        12 |   1      | False                |
| llama-3.2-3b-instruct-q4_k_m | qa_factual             | rag - few_shot  |        0.216 |        0.373 |   0.156 |       0.1396 |        12 |   1      | False                |
| llama-3.2-3b-instruct-q4_k_m | resumo_tecnico         | rag - zero_shot |        0.485 |        0.504 |   0.019 |       0.3013 |        12 |   1      | False                |
| llama-3.2-3b-instruct-q4_k_m | resumo_tecnico         | rag - few_shot  |        0.483 |        0.504 |   0.022 |       0.8501 |        12 |   1      | False                |
| llama-3.2-3b-instruct-q4_k_m | texto_formal           | rag - zero_shot |        0.274 |        0.222 |  -0.052 |       0.6064 |        12 |   1      | False                |
| llama-3.2-3b-instruct-q4_k_m | texto_formal           | rag - few_shot  |        0.541 |        0.222 |  -0.319 |       0.001  |        12 |   0.024  | True                 |
| qwen2.5-1.5b-instruct-q4_k_m | classificacao_tematica | rag - zero_shot |        0.722 |        0.417 |  -0.306 |       0.125  |        12 |   1      | False                |
| qwen2.5-1.5b-instruct-q4_k_m | classificacao_tematica | rag - few_shot  |        0.778 |        0.417 |  -0.361 |       0.1406 |        12 |   1      | False                |
| qwen2.5-1.5b-instruct-q4_k_m | qa_factual             | rag - zero_shot |        0.137 |        0.39  |   0.253 |       0.0059 |        12 |   0.1357 | False                |
| qwen2.5-1.5b-instruct-q4_k_m | qa_factual             | rag - few_shot  |        0.205 |        0.39  |   0.185 |       0.0923 |        12 |   1      | False                |
| qwen2.5-1.5b-instruct-q4_k_m | resumo_tecnico         | rag - zero_shot |        0.428 |        0.466 |   0.038 |       0.0342 |        12 |   0.7182 | False                |
| qwen2.5-1.5b-instruct-q4_k_m | resumo_tecnico         | rag - few_shot  |        0.466 |        0.466 |   0.001 |       0.3394 |        12 |   1      | False                |
| qwen2.5-1.5b-instruct-q4_k_m | texto_formal           | rag - zero_shot |        0.432 |        0.459 |   0.027 |       0.3691 |        12 |   1      | False                |
| qwen2.5-1.5b-instruct-q4_k_m | texto_formal           | rag - few_shot  |        0.547 |        0.459 |  -0.088 |       0.2036 |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | classificacao_tematica | rag - zero_shot |        1     |        1     |   0     |       1      |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | classificacao_tematica | rag - few_shot  |        1     |        1     |   0     |       1      |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | qa_factual             | rag - zero_shot |        0.135 |        0.363 |   0.228 |       0.0703 |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | qa_factual             | rag - few_shot  |        0.25  |        0.363 |   0.113 |       0.375  |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | resumo_tecnico         | rag - zero_shot |        0.5   |        0.514 |   0.014 |       0.9097 |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | resumo_tecnico         | rag - few_shot  |        0.52  |        0.514 |  -0.006 |       0.6772 |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | texto_formal           | rag - zero_shot |        0.643 |        0.678 |   0.034 |       0.5566 |        12 |   1      | False                |
| qwen2.5-7b-instruct-q4_k_m   | texto_formal           | rag - few_shot  |        0.666 |        0.678 |   0.012 |       0.8623 |        12 |   1      | False                |
