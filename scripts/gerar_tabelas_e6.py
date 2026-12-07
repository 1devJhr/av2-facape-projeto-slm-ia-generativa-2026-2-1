"""Tabelas e figuras da E6 (cenário LoRA) a partir de experiments/runs.csv e logs/execucao/*.jsonl.

Reaproveita as funções da E4/E5 (mesma agregação, mesmo bootstrap, mesmo Wilcoxon + Holm).

Uso: python scripts/gerar_tabelas_e6.py
Saídas:
  resultados/tabelas/e6_qualidade_eficiencia.csv / .md   (lora: média ± dp nas 3 seeds)
  resultados/tabelas/e6_razao_slm_baseline.csv / .md     (Q_SLM/Q_baseline no lora, IC95 bootstrap)
  resultados/tabelas/e6_lora_vs_outros.csv / .md         (Wilcoxon pareado por item contra zero/few/rag, Holm)
  resultados/tabelas/e6_custo_lora.csv / .md             (latência e energia do lora vs zero-shot)
  resultados/tabelas/e6_melhor_cenario.csv / .md         (melhor cenário de cada modelo em cada tarefa, 144 rodadas)
  resultados/tabelas/e6_humano_vs_automatico.csv / .md   (Spearman entre a nota humana e o Q automático, por resposta;
                                                          só depois de scripts/analisar_avaliacao_humana.py)
  resultados/figuras/e6_qualidade_cenarios.png           (4 cenários lado a lado)
"""
from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import spearmanr, wilcoxon

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import gerar_tabelas_e4 as e4  # noqa: E402
import gerar_tabelas_e5 as e5  # noqa: E402

TAB, FIG, NOMES, CFG = e4.TAB, e4.FIG, e4.NOMES, e4.CFG
CENARIOS = ["zero_shot", "few_shot", "rag", "lora"]
e5.CENARIOS = CENARIOS          # e5.carregar passa a ler os 4 cenários


def tabela_lora_vs(itens: pd.DataFrame) -> pd.DataFrame:
    por_item = itens.groupby(["modelo", "tarefa", "cenario", "id"]).q.mean().unstack("cenario")
    linhas = []
    for (modelo, tarefa), sub in por_item.groupby(level=["modelo", "tarefa"]):
        for ref in ("zero_shot", "few_shot", "rag"):
            par = sub[["lora", ref]].dropna()
            dif = par.lora - par[ref]
            try:
                p = wilcoxon(par.lora, par[ref], zero_method="zsplit").pvalue if (dif != 0).any() else 1.0
            except ValueError:
                p = 1.0
            linhas.append({"modelo": modelo, "tarefa": tarefa, "comparacao": f"lora - {ref}",
                           "Q_item_ref": round(par[ref].mean(), 3), "Q_item_lora": round(par.lora.mean(), 3),
                           "delta": round(dif.mean(), 3), "p_wilcoxon": round(float(p), 4), "n_itens": len(par)})
    t = pd.DataFrame(linhas)
    t["p_holm"] = e5.holm(t.p_wilcoxon).round(4)
    t["significativo_5pct"] = t.p_holm < 0.05
    return t


def tabela_custo(tq: pd.DataFrame) -> pd.DataFrame:
    piv = tq.set_index(["modelo", "tarefa", "cenario"])[["latencia_ms", "wh_por_item"]].unstack("cenario")
    linhas = []
    for (modelo, tarefa), r in piv.iterrows():
        linhas.append({"modelo": modelo, "tarefa": tarefa,
                       "latencia_ms_lora": round(r[("latencia_ms", "lora")], 1),
                       "latencia_razao_vs_zero": round(r[("latencia_ms", "lora")] / r[("latencia_ms", "zero_shot")], 2),
                       "wh_por_item_lora": round(r[("wh_por_item", "lora")], 4),
                       "wh_razao_vs_zero": round(r[("wh_por_item", "lora")] / r[("wh_por_item", "zero_shot")], 2)})
    return pd.DataFrame(linhas)


def tabela_melhor(tq: pd.DataFrame) -> pd.DataFrame:
    """Melhor cenário (maior Q médio) de cada modelo em cada tarefa, e a razão contra o melhor do baseline."""
    base = next(m for m in NOMES if "7b" in m)
    melhor = tq.loc[tq.groupby(["tarefa", "modelo"]).Q_media.idxmax()].copy()
    ref = melhor[melhor.modelo == base].set_index("tarefa").Q_media
    melhor["razao_vs_melhor_baseline"] = (melhor.Q_media / melhor.tarefa.map(ref)).round(3)
    return melhor[["tarefa", "modelo", "cenario", "Q_media", "Q_dp", "wh_por_item", "latencia_ms",
                   "razao_vs_melhor_baseline"]].reset_index(drop=True)


def tabela_humano_vs_auto(itens: pd.DataFrame) -> pd.DataFrame | None:
    """Correlação de Spearman, por resposta avaliada, entre a média dos avaliadores e o Q automático
    do mesmo item (seed das saídas avaliadas). Mostra o quanto a métrica automática acompanha o humano."""
    av = RAIZ / "resultados" / "avaliacao-humana"
    if not (av / "notas_long.csv").exists() or not (av / "chave.csv").exists():
        return None
    notas = pd.read_csv(av / "notas_long.csv")
    chave = pd.read_csv(av / "chave.csv")
    seed = CFG["avaliacao_humana"]["seed_saida"]
    auto = itens[itens.seed == seed][["modelo", "tarefa", "cenario", "id", "q"]].rename(columns={"id": "id_item"})
    chave = chave.merge(auto, on=["modelo", "tarefa", "cenario", "id_item"], how="left")
    linhas = []
    for criterio in ("media_rubrica", "correcao_juridica"):
        sel = notas if criterio == "media_rubrica" else notas[notas.criterio.isin(["correcao_juridica", "fidelidade"])]
        m = sel.groupby(["tarefa", "id_cego"]).nota.mean().reset_index().merge(chave[["id_cego", "q"]], on="id_cego")
        for tarefa, g in m.groupby("tarefa"):
            if criterio == "correcao_juridica" and tarefa == "qa_factual":
                continue
            nome = "fidelidade" if tarefa == "qa_factual" else criterio
            linhas.append({"tarefa": tarefa, "nota_humana": nome, "metrica_automatica": CFG_METRICA.get(tarefa, ""),
                           "spearman": round(float(spearmanr(g.nota, g.q).correlation), 2), "n_respostas": len(g)})
    return pd.DataFrame(linhas).sort_values(["tarefa", "nota_humana"]).reset_index(drop=True)


CFG_METRICA = {t["id"]: t["metrica"] for t in CFG["tarefas"]}
CFG_METRICA["texto_formal"] = "texto_formal_auto"


def figura(tq: pd.DataFrame) -> None:
    tarefas = list(dict.fromkeys(tq.tarefa))
    modelos = [m for m in NOMES if m in set(tq.modelo)]
    fig, eixos = plt.subplots(1, len(tarefas), figsize=(4.6 * len(tarefas), 4), sharey=True)
    largura = 0.2
    for ax, tarefa in zip(np.atleast_1d(eixos), tarefas):
        x = np.arange(len(modelos))
        for j, cen in enumerate(CENARIOS):
            sub = tq[(tq.tarefa == tarefa) & (tq.cenario == cen)].set_index("modelo").reindex(modelos)
            ax.bar(x + (j - 1.5) * largura, sub.Q_media, largura, yerr=sub.Q_dp.fillna(0),
                   label=cen.replace("_", "-"), capsize=2)
        ax.set_xticks(x, [NOMES[m].replace(" (baseline)", "\n(baseline)") for m in modelos], fontsize=8)
        ax.set_title(tarefa, fontsize=10)
        ax.set_ylim(0, 1.05)
    np.atleast_1d(eixos)[0].set_ylabel("Q (média ± dp, 3 seeds)")
    np.atleast_1d(eixos)[-1].legend(fontsize=8, ncol=2, loc="upper right")   # o painel do texto formal tem espaço no alto
    fig.tight_layout()
    fig.savefig(FIG / "e6_qualidade_cenarios.png", dpi=150)
    plt.close(fig)


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    runs, itens = e5.carregar()
    n_lora = int((runs.cenario == "lora").sum())
    print(f"rodadas no runs.csv: {len(runs)} (lora: {n_lora})")
    if n_lora == 0:
        raise SystemExit("nenhuma rodada lora no runs.csv")
    tq = e4.tabela_qualidade(runs)
    e4.salvar(tq[tq.cenario == "lora"].reset_index(drop=True), "e6_qualidade_eficiencia")
    rep = CFG["reprodutibilidade"]
    e4.salvar(e4.tabela_razao(itens[itens.cenario == "lora"], rep["bootstrap_reamostragens"],
                              rep["bootstrap_seed"]), "e6_razao_slm_baseline")
    e4.salvar(tabela_lora_vs(itens), "e6_lora_vs_outros")
    e4.salvar(tabela_custo(tq), "e6_custo_lora")
    e4.salvar(tabela_melhor(tq), "e6_melhor_cenario")
    hv = tabela_humano_vs_auto(itens)
    if hv is not None:
        e4.salvar(hv, "e6_humano_vs_automatico")
    figura(tq)
    print("tabelas em resultados/tabelas/, figura em resultados/figuras/")


if __name__ == "__main__":
    main()
