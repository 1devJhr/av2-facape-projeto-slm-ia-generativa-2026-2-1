"""Gera dados/splits/{teste,validacao}.csv a partir de dados/anotacoes/itens.yaml.

Uso: python scripts/construir_splits.py
- Anexa o texto do artigo-fonte (dados/processado/artigos.csv) como entrada
  de resumo_tecnico e classificacao_tematica.
- Valida contagens mínimas (>= 40 itens de teste, >= 8 por tarefa) e estratos.
- Falha se houver vazamento entre teste e validação (mesmo artigo de entrada,
  mesmo enunciado ou sobreposição de 8-gramas).
"""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
ANOT = RAIZ / "dados" / "anotacoes" / "itens.yaml"
ARTIGOS = RAIZ / "dados" / "processado" / "artigos.csv"
SPLITS = RAIZ / "dados" / "splits"
CFG = RAIZ / "configs" / "experimento-base.yaml"

MAX_CHARS_ENTRADA = 3000  # ~1.000 tokens; mantém o prompt dentro do contexto de 4096
LIMIAR_NGRAMA = 0.20
CAMPOS = ["id", "split", "tarefa", "estrato", "fonte", "entrada", "ouro", "ouro_json", "hash_entrada"]


def carregar_artigos() -> dict[str, str]:
    with ARTIGOS.open(encoding="utf-8") as f:
        return {r["id"]: r["texto"] for r in csv.DictReader(f)}


def ngramas(texto: str, n: int = 8) -> set[tuple[str, ...]]:
    t = texto.lower().split()
    return {tuple(t[i:i + n]) for i in range(len(t) - n + 1)}


def montar(anot: dict, artigos: dict[str, str]) -> list[dict]:
    linhas = []
    for tarefa, itens in anot.items():
        for it in itens:
            fonte = it["fonte"]
            if fonte != "nenhuma" and fonte not in artigos:
                sys.exit(f"ERRO: {it['id']} cita artigo inexistente {fonte}")
            if tarefa == "qa_factual":
                entrada, ouro, ouro_json = it["pergunta"], it["ouro"], {}
            elif tarefa == "resumo_tecnico":
                entrada, ouro, ouro_json = artigos[fonte][:MAX_CHARS_ENTRADA], it["ouro"], {}
            elif tarefa == "classificacao_tematica":
                entrada, ouro, ouro_json = artigos[fonte][:MAX_CHARS_ENTRADA], it["ouro"], {}
            elif tarefa == "texto_formal":
                entrada = it["situacao"]
                ouro = it["ouro"]["parecer"]
                ouro_json = {k: v for k, v in it["ouro"].items() if k != "parecer"}
            else:
                sys.exit(f"ERRO: tarefa desconhecida {tarefa}")
            linhas.append({
                "id": it["id"], "split": it["split"], "tarefa": tarefa,
                "estrato": it["estrato"], "fonte": fonte, "entrada": entrada,
                "ouro": ouro, "ouro_json": json.dumps(ouro_json, ensure_ascii=False),
                "hash_entrada": hashlib.sha256(entrada.encode("utf-8")).hexdigest()[:16],
            })
    return linhas


def validar(linhas: list[dict]) -> None:
    cfg = yaml.safe_load(CFG.read_text(encoding="utf-8"))
    classes = set(next(t for t in cfg["tarefas"] if t["id"] == "classificacao_tematica")["classes"])
    erros = []
    ids = Counter(l["id"] for l in linhas)
    erros += [f"id duplicado: {i}" for i, n in ids.items() if n > 1]
    teste = [l for l in linhas if l["split"] == "teste"]
    val = [l for l in linhas if l["split"] == "validacao"]
    if len(teste) < 40:
        erros.append(f"teste tem {len(teste)} itens (< 40)")
    alvo = cfg["splits"]["estratos"]
    for tarefa, n in Counter(l["tarefa"] for l in teste).items():
        if n < 8:
            erros.append(f"{tarefa}: {n} itens de teste (< 8)")
        estr = Counter(l["estrato"] for l in teste if l["tarefa"] == tarefa)
        if dict(estr) != alvo:
            erros.append(f"{tarefa}: estratos {dict(estr)} != {alvo}")
    for l in linhas:
        if l["tarefa"] == "classificacao_tematica" and l["ouro"] not in classes:
            erros.append(f"{l['id']}: classe inválida {l['ouro']}")
        if l["tarefa"] == "texto_formal" and json.loads(l["ouro_json"])["tema"] not in classes:
            erros.append(f"{l['id']}: tema inválido")
    # Vazamento: artigo de entrada, enunciado idêntico ou 8-gramas compartilhados.
    for t in teste:
        for v in val:
            if t["hash_entrada"] == v["hash_entrada"]:
                erros.append(f"vazamento (entrada idêntica): {t['id']} x {v['id']}")
            elif t["tarefa"] in ("resumo_tecnico", "classificacao_tematica") and t["tarefa"] == v["tarefa"] and t["fonte"] == v["fonte"]:
                erros.append(f"vazamento (mesmo artigo): {t['id']} x {v['id']}")
            elif t["tarefa"] == v["tarefa"]:
                # Fórmulas legais padrão se repetem entre artigos; só conta como
                # vazamento se > LIMIAR dos 8-gramas do item menor forem compartilhados.
                a, b = ngramas(t["entrada"]), ngramas(v["entrada"])
                if a and b and len(a & b) / min(len(a), len(b)) > LIMIAR_NGRAMA:
                    erros.append(f"vazamento (8-gramas {len(a & b)}/{min(len(a), len(b))}): {t['id']} x {v['id']}")
    if erros:
        sys.exit("ERRO:\n  " + "\n  ".join(erros))


def main() -> None:
    anot = yaml.safe_load(ANOT.read_text(encoding="utf-8"))
    linhas = montar(anot, carregar_artigos())
    validar(linhas)
    SPLITS.mkdir(parents=True, exist_ok=True)
    for split in ("teste", "validacao"):
        sub = [l for l in linhas if l["split"] == split]
        with (SPLITS / f"{split}.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CAMPOS)
            w.writeheader()
            w.writerows(sub)
        por_tarefa = dict(Counter(l["tarefa"] for l in sub))
        print(f"{split}.csv: {len(sub)} itens {por_tarefa}")
    print("validação ok: contagens, estratos, classes e vazamento")


if __name__ == "__main__":
    main()
