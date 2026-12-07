PY ?= python3

.PHONY: ajuda repro docker-repro artigo fumaca rodadas

ajuda:  ## lista os alvos
	@grep -E "^[a-z-]+:.*## " Makefile | sed "s/:.*## /\t/"

repro:  ## regenera todas as tabelas e figuras a partir do runs.csv e confere com as versionadas (sem GPU)
	$(PY) scripts/repro.py

docker-repro:  ## o mesmo, num contêiner limpo (python:3.14.10-slim)
	docker build -t labia-av2-slm:1.0.0 .
	docker run --rm labia-av2-slm:1.0.0

artigo:  ## gera artigo/artigo.pdf a partir de artigo/artigo.md (precisa de pandoc e xelatex)
	cd artigo && pandoc artigo.md -o artigo.pdf --pdf-engine=xelatex -V geometry:margin=2.2cm -V mainfont="DejaVu Serif" -V fontsize=10.5pt --resource-path=.

fumaca:  ## teste rápido de inferência, 2 itens, sem gravar no runs.csv (precisa de GPU, llama.cpp e .env)
	$(PY) -m src.executar_rodadas --modelos qwen2.5-1.5b-instruct-q4_k_m --seeds 13 --limite-itens 2

rodadas:  ## refaz as 144 rodadas (horas de GPU; o executor pula as que já estão no runs.csv)
	$(PY) -m src.executar_rodadas --cenarios zero_shot few_shot
	$(PY) -m src.executar_rodadas --cenarios rag
	$(PY) -m src.executar_rodadas --cenarios lora
