# Reprodução em ambiente limpo das tabelas e figuras do projeto (sem GPU e sem modelos).
# Tag fixa: nunca usar :latest (bloqueador do checklist).
#   docker build -t labia-av2-slm:1.0.0 .
#   docker run --rm labia-av2-slm:1.0.0
# As rodadas de inferência (python -m src.executar_rodadas) exigem GPU, llama.cpp e os GGUF
# de configs/modelos.yaml e não rodam neste contêiner.
FROM python:3.14.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /projeto
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .

CMD ["python", "scripts/repro.py"]
