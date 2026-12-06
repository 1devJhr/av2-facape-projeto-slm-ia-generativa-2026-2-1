"""Tabelas e figuras da E5 (cenário RAG) a partir de experiments/runs.csv e logs/execucao/*.jsonl.

Reaproveita as funções da E4 (mesma agregação, mesmo bootstrap, mesmo Wilcoxon + Holm).

Uso: python scripts/gerar_tabelas_e5.py
Saídas:
  resultados/tabelas/e5_qualidade_eficiencia.csv / .md   (rag: média ± dp nas 3 seeds)
  resultados/tabelas/e5_razao_slm_baseline.csv / .md     (Q_SLM/Q_baseline no rag, IC95 bootstrap; H1)
  resultados/tabelas/e5_rag_vs_zero_few.csv / .md        (Wilcoxon pareado por item, Holm)
  resultados/tabelas/e5_custo_rag.csv / .md              (latência e energia do rag vs zero/few)
  resultados/tabelas/e5_recuperacao_teste.csv / .md      (acerto da fonte no teste e Q com/sem acerto)
  resultados/figuras/e5_qualidade_cenarios.png, e5_qualidade_vs_energia.png
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import wilcoxon

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import gerar_tabelas_e4 as e4  # noqa: E402

TAB, FIG, NOMES, CFG = e4.TAB, e4.FIG, e4.NOMES, e4.CFG
CENARIOS = ["zero_shot", "few_shot", "rag"]


def carregar() -> tuple[pd.DataFrame, pd.DataFrame]:
    runs = pd.read_csv(RAIZ / "experiments" / "runs.csv")
    runs = runs[(runs.status == "ok") & runs.cenario.isin(CENARIOS)].copy()
    itens = []
    for _, r in runs.iterrows():
        for linha in (RAIZ / "logs" / "execucao" / f"{r.run_id}.jsonl").read_text(encoding="utf-8").splitlines():
            d = json.loads(linha)
            itens.append({"modelo": r.modelo, "tarefa": r.tarefa, "cenario": r.cenario, "seed": r.seed,
                          "id": d["id"], "q": d["q"], "ouro": d["ouro"], "predito": d.get("predito"),
                          "latencia_ms": d["latencia_ms"], "latencia_rec_ms": d.get("latencia_rec_ms"),
                          "fonte_recuperada": d.get("fonte_recuperada")})
    return runs, pd.DataFrame(itens)


def holm(p: pd.Series) -> pd.Series:
    ordem, m, ajust, maximo = p.sort_values().index, len(p), {}, 0.0
    for k, i in enumerate(ordem):
        maximo = max(maximo, min(1.0, (m - k) * p[i]))
        ajust[i] = maximo
    return pd.Series(ajust).reindex(p.index)


def tabela_rag_vs(itens: pd.DataFrame) -> pd.DataFrame:
    """rag contra zero-shot e contra few-shot, pareado por item (score médio nas 3 seeds).
    Para classificação o score por item é o acerto (0/1), como na E4."""
    por_item = itens.groupby(["modelo", "tarefa", "cenario", "id"]).q.mean().unstack("cenario")
    linhas = []
    for (modelo, tarefa), sub in por_item.groupby(level=["modelo", "tarefa"]):
        for ref in ("zero_shot", "few_shot"):
            par = sub[["rag", ref]].dropna()
            dif = par.rag - par[ref]
            try:
                p = wilcoxon(par.rag, par[ref], zero_method="zsplit").pvalue if (dif != 0).any() else 1.0
            except ValueError:
                p = 1.0
            linhas.append({"modelo": modelo, "tarefa": tarefa, "comparacao": f"rag - {ref}",
                           f"Q_item_ref": round(par[ref].mean(), 3), "Q_item_rag": round(par.rag.mean(), 3),
                           "delta": round(dif.mean(), 3), "p_wilcoxon": round(float(p), 4), "n_itens": len(par)})
    t = pd.DataFrame(linhas)
    t["p_holm"] = holm(t.p_wilcoxon).round(4)
    t["significativo_5pct"] = t.p_holm < 0.05
    return t


def tabela_custo(tq: pd.DataFrame) -> pd.DataFrame:
    """Quanto o rag custa a mais: latência e Wh por item contra zero-shot e few-shot."""
    piv = tq.set_index(["modelo", "tarefa", "cenario"])[["latencia_ms", "wh_por_item"]].unstack("cenario")
    linhas = []
    for (modelo, tarefa), r in piv.iterrows():
        linha = {"modelo": modelo, "tarefa": tarefa}
        for met in ("latencia_ms", "wh_por_item"):
            linha[f"{met}_rag"] = round(r[(met, "rag")], 4)
            for ref in ("zero_shot", "few_shot"):
                linha[f"{met}_razao_vs_{ref.split('_')[0]}"] = round(r[(met, "rag")] / r[(met, ref)], 2)
        linhas.append(linha)
    return pd.DataFrame(linhas)


def tabela_recuperacao(itens: pd.DataFrame) -> pd.DataFrame:
    """No teste: em quantos itens a fonte veio entre os 3 trechos, e o Q médio com e sem acerto.
    É descritivo: nada foi ajustado olhando estes números (a configuração saiu da validação)."""
    rag = itens[(itens.cenario == "rag") & itens.fonte_recuperada.notna()].copy()
    rag["acerto"] = rag.fonte_recuperada.astype(bool)
    linhas = []
    for tarefa, sub in rag.groupby("tarefa"):
        por_item = sub.drop_duplicates("id")
        linha = {"tarefa": tarefa, "n_itens": len(por_item), "acerto_fonte_top3": round(por_item.acerto.mean(), 3),
                 "latencia_rec_ms": round(sub.latencia_rec_ms.mean(), 1)}
        for modelo in [m for m in NOMES if m in set(sub.modelo)]:
            g = sub[sub.modelo == modelo]
            linha[f"Q_com_acerto_{modelo.split('-instruct')[0]}"] = round(g[g.acerto].q.mean(), 3)
            linha[f"Q_sem_acerto_{modelo.split('-instruct')[0]}"] = (round(g[~g.acerto].q.mean(), 3)
                                                                     if (~g.acerto).any() else np.nan)
        linhas.append(linha)
    return pd.DataFrame(linhas)


def figuras(tq: pd.DataFrame) -> None:
    tarefas = list(dict.fromkeys(tq.tarefa))
    modelos = [m for m in NOMES if m in set(tq.modelo)]
    fig, eixos = plt.subplots(1, len(tarefas), figsize=(4.3 * len(tarefas), 4), sharey=True)
    largura = 0.27
    for ax, tarefa in zip(np.atleast_1d(eixos), tarefas):
        x = np.arange(len(modelos))
        for j, cen in enumerate(CENARIOS):
            sub = tq[(tq.tarefa == tarefa) & (tq.cenario == cen)].set_index("modelo").reindex(modelos)
            ax.bar(x + (j - 1) * largura, sub.Q_media, largura, yerr=sub.Q_dp.fillna(0),
                   label=cen.replace("_", "-"), capsize=3)
        ax.set_xticks(x, [NOMES[m].replace(" (baseline)", "\n(baseline)") for m in modelos], fontsize=8)
        ax.set_title(tarefa, fontsize=10)
        ax.set_ylim(0, 1)
    np.atleast_1d(eixos)[0].set_ylabel("Q (média ± dp, 3 seeds)")
    np.atleast_1d(eixos)[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "e5_qualidade_cenarios.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    marcadores = {"zero_shot": "o", "few_shot": "^", "rag": "s"}
    cores = dict(zip(modelos, plt.rcParams["axes.prop_cycle"].by_key()["color"]))
    for m in modelos:
        for cen in CENARIOS:
            sub = tq[(tq.modelo == m) & (tq.cenario == cen)]
            ax.scatter(sub.wh_por_item, sub.Q_media, marker=marcadores[cen], s=45, color=cores[m],
                       label=f"{NOMES[m]} · {cen.replace('_', '-')}")
    ax.set_xlabel("Energia por item (Wh)")
    ax.set_ylabel("Q (média nas 3 seeds)")
    ax.set_title("E4 + E5: qualidade × energia (cada ponto = 1 tarefa)")
    ax.legend(fontsize=7, bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    fig.savefig(FIG / "e5_qualidade_vs_energia.png", dpi=150)
    plt.close(fig)


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    runs, itens = carregar()
    n_rag = int((runs.cenario == "rag").sum())
    print(f"rodadas no runs.csv: {len(runs)} (rag: {n_rag})")
    if n_rag == 0:
        raise SystemExit("nenhuma rodada rag no runs.csv")
    tq = e4.tabela_qualidade(runs)
    e4.salvar(tq[tq.cenario == "rag"].reset_index(drop=True), "e5_qualidade_eficiencia")
    rep = CFG["reprodutibilidade"]
    e4.salvar(e4.tabela_razao(itens[itens.cenario == "rag"], rep["bootstrap_reamostragens"],
                              rep["bootstrap_seed"]), "e5_razao_slm_baseline")
    e4.salvar(tabela_rag_vs(itens), "e5_rag_vs_zero_few")
    e4.salvar(tabela_custo(tq), "e5_custo_rag")
    e4.salvar(tabela_recuperacao(itens), "e5_recuperacao_teste")
    figuras(tq)
    print("tabelas em resultados/tabelas/, figuras em resultados/figuras/")


if __name__ == "__main__":
    main()
