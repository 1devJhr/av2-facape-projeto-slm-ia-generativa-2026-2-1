"""Ablação da recuperação do RAG (E5), só no split de validação (protocolo §3).

Mede a qualidade da recuperação sem gerar texto: para cada item da validação com
fonte conhecida, verifica se o artigo-fonte aparece entre os k trechos recuperados.
Varia top-k, tamanho do trecho e reranking conforme configs/experimento-base.yaml
(cenarios.rag.ablacao). Nada aqui olha o split de teste.

Uso: python scripts/ablacao_rag.py [--sem-reranking]
Saídas:
  resultados/tabelas/e5_ablacao_recuperacao.csv / .md   (acerto@k e MRR por configuração)
  resultados/tabelas/e5_ablacao_por_tarefa.csv / .md    (acerto@k por tarefa)

Métricas:
  acerto@k: fração dos itens cuja fonte está entre os k primeiros trechos.
  MRR: média de 1/posição do primeiro trecho da fonte (0 se não aparece no top-k máximo).
"""
from __future__ import annotations

import argparse
import csv
import os
import sys
from contextlib import ExitStack
from pathlib import Path

import pandas as pd
import yaml
from dotenv import load_dotenv

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from src import rag  # noqa: E402
from src.executar_rodadas import subir_servidor_auxiliar  # noqa: E402

TAB = RAIZ / "resultados" / "tabelas"


def posicao(fonte: str, fontes: list[str]) -> int | None:
    return fontes.index(fonte) + 1 if fonte in fontes else None


def avaliar(rec: rag.Recuperador, itens: list[dict], ks: list[int]) -> tuple[list[dict], float]:
    kmax = max(ks)
    linhas, tempos = [], []
    for it in itens:
        r = rec.recuperar(it["entrada"], top_k=kmax)
        tempos.append(r.latencia_ms)
        pos = posicao(it["fonte"], r.fontes)
        linhas.append({"id": it["id"], "tarefa": it["tarefa"], "fonte": it["fonte"], "posicao": pos,
                       **{f"acerto@{k}": float(pos is not None and pos <= k) for k in ks},
                       "rr": 1 / pos if pos else 0.0})
    return linhas, sum(tempos) / len(tempos)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--sem-reranking", action="store_true", help="pula as configurações com reranker")
    args = ap.parse_args()

    load_dotenv(RAIZ / ".env")
    cfg = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
    cfg_mod = yaml.safe_load((RAIZ / "configs" / "modelos.yaml").read_text(encoding="utf-8"))
    crag, abl = cfg["cenarios"]["rag"], cfg["cenarios"]["rag"]["ablacao"]
    if abl["split"] != "validacao":
        raise SystemExit("a ablação só pode usar o split de validação")
    with (RAIZ / "dados" / "splits" / "validacao.csv").open(encoding="utf-8") as f:
        itens = [r for r in csv.DictReader(f) if r["fonte"] != "nenhuma"]
    ks = sorted(abl["top_k"])
    rerankings = [r for r in abl["reranking"] if not (r and args.sem_reranking)]

    dir_logs = RAIZ / "logs" / "fumaca"   # logs de servidor da ablação ficam fora do Git
    resumo, por_tarefa = [], []
    with ExitStack() as pilha:
        cli = rag.ClienteEmbeddings(subir_servidor_auxiliar(pilha, cfg_mod["embedder"], dir_logs))
        reranker = None
        if any(rerankings):
            reranker = rag.ClienteReranker(subir_servidor_auxiliar(pilha, cfg_mod["reranker"], dir_logs))
        for chunk in abl["chunk_tokens"]:
            indice = rag.Indice.construir(cli, chunk, crag["sobreposicao"], cfg_mod["embedder"]["id"])
            for usar_rr in rerankings:
                rec = rag.Recuperador(cli, indice, max(ks), crag["limite_consulta_tokens"],
                                      reranker if usar_rr else None, crag["candidatos_rerank"])
                linhas, ms = avaliar(rec, itens, ks)
                df = pd.DataFrame(linhas)
                config = {"chunk_tokens": chunk, "reranking": "sim" if usar_rr else "nao"}
                resumo.append({**config, "n_trechos": len(indice.trechos), "n_itens": len(df),
                               **{f"acerto@{k}": round(df[f"acerto@{k}"].mean(), 3) for k in ks},
                               "mrr": round(df.rr.mean(), 3), "latencia_ms_consulta": round(ms, 1)})
                for tarefa, g in df.groupby("tarefa"):
                    por_tarefa.append({**config, "tarefa": tarefa, "n_itens": len(g),
                                       **{f"acerto@{k}": round(g[f"acerto@{k}"].mean(), 3) for k in ks}})
                print(f"chunk={chunk:4d} rerank={config['reranking']} "
                      + " ".join(f"acerto@{k}={resumo[-1][f'acerto@{k}']:.3f}" for k in ks)
                      + f" mrr={resumo[-1]['mrr']:.3f}", flush=True)

    TAB.mkdir(parents=True, exist_ok=True)
    for nome, dados in (("e5_ablacao_recuperacao", resumo), ("e5_ablacao_por_tarefa", por_tarefa)):
        df = pd.DataFrame(dados)
        df.to_csv(TAB / f"{nome}.csv", index=False)
        (TAB / f"{nome}.md").write_text(df.to_markdown(index=False) + "\n", encoding="utf-8")
    print(f"tabelas em {TAB.relative_to(RAIZ)}/ (split de validação, {len(itens)} itens)")


if __name__ == "__main__":
    main()
