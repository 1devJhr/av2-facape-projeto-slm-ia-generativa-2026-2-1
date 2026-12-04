"""Tabelas e figuras da E4 geradas a partir de experiments/runs.csv e logs/execucao/*.jsonl.

Uso: python scripts/gerar_tabelas_e4.py
Saídas:
  resultados/tabelas/e4_qualidade_eficiencia.csv / .md  (média ± dp nas 3 seeds)
  resultados/tabelas/e4_razao_slm_baseline.csv / .md    (Q_SLM/Q_baseline com IC95 bootstrap)
  resultados/tabelas/e4_zero_vs_few.csv / .md           (Wilcoxon pareado por item, H2)
  resultados/figuras/e4_qualidade.png, e4_qualidade_vs_energia.png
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
import yaml
from scipy.stats import wilcoxon

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from src.metricas import macro_f1  # noqa: E402

TAB = RAIZ / "resultados" / "tabelas"
FIG = RAIZ / "resultados" / "figuras"
CFG = yaml.safe_load((RAIZ / "configs" / "experimento-base.yaml").read_text(encoding="utf-8"))
BASELINE = "qwen2.5-7b-instruct-q4_k_m"
CENARIOS_E4 = ["zero_shot", "few_shot"]
NOMES = {
    "qwen2.5-7b-instruct-q4_k_m": "Qwen2.5-7B (baseline)",
    "qwen2.5-1.5b-instruct-q4_k_m": "Qwen2.5-1.5B",
    "llama-3.2-3b-instruct-q4_k_m": "Llama-3.2-3B",
}


def carregar() -> tuple[pd.DataFrame, pd.DataFrame]:
    runs = pd.read_csv(RAIZ / "experiments" / "runs.csv")
    runs = runs[(runs.status == "ok") & runs.cenario.isin(CENARIOS_E4)].copy()
    itens = []
    for _, r in runs.iterrows():
        for linha in (RAIZ / "logs" / "execucao" / f"{r.run_id}.jsonl").read_text(encoding="utf-8").splitlines():
            d = json.loads(linha)
            itens.append({"modelo": r.modelo, "tarefa": r.tarefa, "cenario": r.cenario, "seed": r.seed,
                          "id": d["id"], "q": d["q"], "ouro": d["ouro"], "predito": d.get("predito")})
    return runs, pd.DataFrame(itens)


def q_de_amostra(grupo: pd.DataFrame, tarefa: str) -> float:
    """Q da amostra, calculado como na rodada (Macro-F1 para classificação), média nas seeds."""
    if tarefa == "classificacao_tematica":
        return float(np.mean([macro_f1(list(g.ouro), list(g.predito)) for _, g in grupo.groupby("seed")]))
    return float(grupo.q.mean())


def tabela_qualidade(runs: pd.DataFrame) -> pd.DataFrame:
    runs = runs.assign(wh_por_item=runs.energia_kwh * 1000 / runs.n_itens)
    g = runs.groupby(["tarefa", "cenario", "modelo"])
    t = g.agg(Q_media=("qualidade", "mean"), Q_dp=("qualidade", "std"),
              formato_ok=("formato_ok_taxa", "mean"), schema_ok=("schema_ok_taxa", "mean"),
              latencia_ms=("latencia_ms_media", "mean"), wh_por_item=("wh_por_item", "mean"),
              custo_usd_1k=("custo_usd_1k", "mean"), agua_l=("agua_l", "sum"), rodadas=("run_id", "count"))
    return t.reset_index().round(4)


def _macro_f1_np(ouro: np.ndarray, pred: np.ndarray) -> float:
    """Macro-F1 sobre as classes presentes no ouro (igual a src.metricas.macro_f1)."""
    f1s = []
    for c in np.unique(ouro):
        tp = np.sum((pred == c) & (ouro == c))
        fp = np.sum((pred == c) & (ouro != c))
        fn = np.sum((pred != c) & (ouro == c))
        f1s.append(0.0 if tp == 0 else 2 * tp / (2 * tp + fp + fn))
    return float(np.mean(f1s))


def _q_amostra_np(tab: dict, idx: np.ndarray, tarefa: str) -> float:
    if tarefa == "classificacao_tematica":
        return float(np.mean([_macro_f1_np(tab["ouro"][idx], p[idx]) for p in tab["preds"]]))
    return float(tab["q"][idx].mean())


def _tabular(df: pd.DataFrame, ids: list[str], tarefa: str) -> dict:
    """Arrays alinhados por item: score médio nas seeds, ou ouro + predições por seed."""
    if tarefa == "classificacao_tematica":
        ouro = df.drop_duplicates("id").set_index("id").ouro.reindex(ids).to_numpy()
        preds = [g.set_index("id").predito.reindex(ids).to_numpy() for _, g in df.groupby("seed")]
        return {"ouro": ouro, "preds": preds}
    return {"q": df.groupby("id").q.mean().reindex(ids).to_numpy()}


def tabela_razao(itens: pd.DataFrame, n_boot: int, seed: int) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    linhas = []
    for (tarefa, cenario), sub in itens.groupby(["tarefa", "cenario"]):
        ids = sorted(sub.id.unique())
        base = _tabular(sub[sub.modelo == BASELINE], ids, tarefa)
        todos = np.arange(len(ids))
        for modelo in sorted(set(sub.modelo) - {BASELINE}):
            slm = _tabular(sub[sub.modelo == modelo], ids, tarefa)
            razao = _q_amostra_np(slm, todos, tarefa) / max(_q_amostra_np(base, todos, tarefa), 1e-9)
            boots = []
            for _ in range(n_boot):
                idx = rng.integers(0, len(ids), len(ids))
                qb = _q_amostra_np(base, idx, tarefa)
                if qb > 0:
                    boots.append(_q_amostra_np(slm, idx, tarefa) / qb)
            lo, hi = np.percentile(boots, [2.5, 97.5])
            linhas.append({"tarefa": tarefa, "cenario": cenario, "modelo": modelo,
                           "razao_Q": round(razao, 3), "ic95_inf": round(lo, 3), "ic95_sup": round(hi, 3),
                           "atinge_90pct": bool(lo >= 0.9), "ponto_atinge_90pct": bool(razao >= 0.9)})
    return pd.DataFrame(linhas)


def tabela_zero_vs_few(itens: pd.DataFrame) -> pd.DataFrame:
    """H2: few-shot melhora Q? Pareado por item (média nas 3 seeds do score por item)."""
    linhas = []
    por_item = itens.groupby(["modelo", "tarefa", "cenario", "id"]).q.mean().unstack("cenario").dropna()
    for (modelo, tarefa), sub in por_item.groupby(level=["modelo", "tarefa"]):
        dif = sub.few_shot - sub.zero_shot
        try:
            p = wilcoxon(sub.few_shot, sub.zero_shot, zero_method="zsplit").pvalue if (dif != 0).any() else 1.0
        except ValueError:
            p = 1.0
        linhas.append({"modelo": modelo, "tarefa": tarefa, "Q_item_zero": round(sub.zero_shot.mean(), 3),
                       "Q_item_few": round(sub.few_shot.mean(), 3), "delta": round(dif.mean(), 3),
                       "p_wilcoxon": round(float(p), 4), "n_itens": len(sub)})
    t = pd.DataFrame(linhas)
    # Holm-Bonferroni dentro de H2
    ordem = t.p_wilcoxon.sort_values().index
    m, ajust, maximo = len(t), {}, 0.0
    for k, i in enumerate(ordem):
        maximo = max(maximo, min(1.0, (m - k) * t.loc[i, "p_wilcoxon"]))
        ajust[i] = maximo
    t["p_holm"] = pd.Series(ajust).round(4)
    t["significativo_5pct"] = t.p_holm < 0.05
    return t


def salvar(df: pd.DataFrame, nome: str) -> None:
    df.to_csv(TAB / f"{nome}.csv", index=False)
    (TAB / f"{nome}.md").write_text(df.to_markdown(index=False) + "\n", encoding="utf-8")


def figuras(tq: pd.DataFrame) -> None:
    tarefas = list(dict.fromkeys(tq.tarefa))
    modelos = [m for m in NOMES if m in set(tq.modelo)]
    fig, eixos = plt.subplots(1, len(tarefas), figsize=(4 * len(tarefas), 4), sharey=True)
    largura = 0.38
    for ax, tarefa in zip(np.atleast_1d(eixos), tarefas):
        x = np.arange(len(modelos))
        for j, cen in enumerate(CENARIOS_E4):
            sub = tq[(tq.tarefa == tarefa) & (tq.cenario == cen)].set_index("modelo").reindex(modelos)
            ax.bar(x + (j - 0.5) * largura, sub.Q_media, largura, yerr=sub.Q_dp.fillna(0),
                   label=cen.replace("_", "-"), capsize=3)
        ax.set_xticks(x, [NOMES[m].replace(" (baseline)", "\n(baseline)") for m in modelos], fontsize=8)
        ax.set_title(tarefa, fontsize=10)
        ax.set_ylim(0, 1)
    np.atleast_1d(eixos)[0].set_ylabel("Q (média ± dp, 3 seeds)")
    np.atleast_1d(eixos)[0].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "e4_qualidade.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    marcadores = {"zero_shot": "o", "few_shot": "^"}
    for m in modelos:
        for cen in CENARIOS_E4:
            sub = tq[(tq.modelo == m) & (tq.cenario == cen)]
            ax.scatter(sub.wh_por_item, sub.Q_media, marker=marcadores[cen], s=45,
                       label=f"{NOMES[m]} · {cen.replace('_', '-')}")
    ax.set_xlabel("Energia por item (Wh)")
    ax.set_ylabel("Q (média nas 3 seeds)")
    ax.set_title("E4: qualidade × energia (cada ponto = 1 tarefa)")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "e4_qualidade_vs_energia.png", dpi=150)
    plt.close(fig)


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    runs, itens = carregar()
    print(f"rodadas E4 no runs.csv: {len(runs)}")
    tq = tabela_qualidade(runs)
    salvar(tq, "e4_qualidade_eficiencia")
    rep = CFG["reprodutibilidade"]
    salvar(tabela_razao(itens, rep["bootstrap_reamostragens"], rep["bootstrap_seed"]), "e4_razao_slm_baseline")
    salvar(tabela_zero_vs_few(itens), "e4_zero_vs_few")
    figuras(tq)
    print("tabelas em resultados/tabelas/, figuras em resultados/figuras/")


if __name__ == "__main__":
    main()
