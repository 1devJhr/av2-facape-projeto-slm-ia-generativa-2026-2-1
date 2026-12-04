| tarefa                 | cenario   | modelo                       |   razao_Q |   ic95_inf |   ic95_sup | atinge_90pct   | ponto_atinge_90pct   |
|:-----------------------|:----------|:-----------------------------|----------:|-----------:|-----------:|:---------------|:---------------------|
| classificacao_tematica | few_shot  | llama-3.2-3b-instruct-q4_k_m |     0.757 |      0.589 |      1     | False          | False                |
| classificacao_tematica | few_shot  | qwen2.5-1.5b-instruct-q4_k_m |     0.709 |      0.539 |      0.964 | False          | False                |
| classificacao_tematica | zero_shot | llama-3.2-3b-instruct-q4_k_m |     0.752 |      0.543 |      0.942 | False          | False                |
| classificacao_tematica | zero_shot | qwen2.5-1.5b-instruct-q4_k_m |     0.575 |      0.406 |      0.842 | False          | False                |
| qa_factual             | few_shot  | llama-3.2-3b-instruct-q4_k_m |     0.865 |      0.585 |      1.211 | False          | False                |
| qa_factual             | few_shot  | qwen2.5-1.5b-instruct-q4_k_m |     0.818 |      0.426 |      1.27  | False          | False                |
| qa_factual             | zero_shot | llama-3.2-3b-instruct-q4_k_m |     1.297 |      0.584 |      3.242 | False          | True                 |
| qa_factual             | zero_shot | qwen2.5-1.5b-instruct-q4_k_m |     1.018 |      0.583 |      2.284 | False          | True                 |
| resumo_tecnico         | few_shot  | llama-3.2-3b-instruct-q4_k_m |     0.928 |      0.832 |      1.033 | False          | True                 |
| resumo_tecnico         | few_shot  | qwen2.5-1.5b-instruct-q4_k_m |     0.895 |      0.796 |      0.981 | False          | False                |
| resumo_tecnico         | zero_shot | llama-3.2-3b-instruct-q4_k_m |     0.969 |      0.885 |      1.069 | False          | True                 |
| resumo_tecnico         | zero_shot | qwen2.5-1.5b-instruct-q4_k_m |     0.856 |      0.771 |      0.941 | False          | False                |
| texto_formal           | few_shot  | llama-3.2-3b-instruct-q4_k_m |     0.813 |      0.681 |      0.952 | False          | False                |
| texto_formal           | few_shot  | qwen2.5-1.5b-instruct-q4_k_m |     0.821 |      0.708 |      0.945 | False          | False                |
| texto_formal           | zero_shot | llama-3.2-3b-instruct-q4_k_m |     0.427 |      0.284 |      0.565 | False          | False                |
| texto_formal           | zero_shot | qwen2.5-1.5b-instruct-q4_k_m |     0.672 |      0.545 |      0.811 | False          | False                |
