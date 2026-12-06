| tarefa                 | cenario   | modelo                       |   razao_Q |   ic95_inf |   ic95_sup | atinge_90pct   | ponto_atinge_90pct   |
|:-----------------------|:----------|:-----------------------------|----------:|-----------:|-----------:|:---------------|:---------------------|
| classificacao_tematica | rag       | llama-3.2-3b-instruct-q4_k_m |     0.211 |      0.065 |      0.383 | False          | False                |
| classificacao_tematica | rag       | qwen2.5-1.5b-instruct-q4_k_m |     0.28  |      0.136 |      0.518 | False          | False                |
| qa_factual             | rag       | llama-3.2-3b-instruct-q4_k_m |     1.027 |      0.9   |      1.237 | False          | True                 |
| qa_factual             | rag       | qwen2.5-1.5b-instruct-q4_k_m |     1.074 |      0.863 |      1.456 | False          | True                 |
| resumo_tecnico         | rag       | llama-3.2-3b-instruct-q4_k_m |     0.981 |      0.906 |      1.063 | True           | True                 |
| resumo_tecnico         | rag       | qwen2.5-1.5b-instruct-q4_k_m |     0.907 |      0.832 |      0.969 | False          | True                 |
| texto_formal           | rag       | llama-3.2-3b-instruct-q4_k_m |     0.328 |      0.196 |      0.48  | False          | False                |
| texto_formal           | rag       | qwen2.5-1.5b-instruct-q4_k_m |     0.677 |      0.56  |      0.812 | False          | False                |
