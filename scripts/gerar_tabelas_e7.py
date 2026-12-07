"""E7: energia, custo, água, GreenUtilityScore (GUS), Pareto e estatística final (protocolo §6–§8).

Uso: python scripts/gerar_tabelas_e7.py

Entradas: experiments/runs.csv (144 rodadas), logs/execucao/*.jsonl, configs/experimento-base.yaml
(fatores de custo e água), configs/gus-perfis.yaml (pesos) e, se existir, a avaliação humana.

Saídas (resultados/tabelas/ e resultados/figuras/):
  e7_eficiencia              Q, energia, latência, custo (R$ e US$ por 1.000 respostas) e água (baixo/alto)
                             de cada configuração (modelo x cenário x tarefa); recalculados com os fatores da E7
  e7_totais                  totais do experimento e custos únicos (treino do LoRA, destilação)
  e7_gus                     GUS dos 3 perfis para as 48 configurações, com normalização min-max por tarefa
  e7_gus_ic95                IC95 do GUS por bootstrap de itens e probabilidade de cada configuração ser a 1ª
  e7_gus_vencedores          melhor configuração de cada tarefa em cada perfil
  e7_sensibilidade           pesos ±0,10 (demais renormalizados): o vencedor muda?
  e7_gus_texto_formal_humano GUS do texto formal com a rubrica humana como Q (só as 3 configurações avaliadas)
  e7_h1                      H1 por tarefa: melhor SLM vs. melhor baseline (razão de Q com IC95, Wilcoxon + Holm,
                             razões de energia, latência, custo e água)
  e7_pareto.png              qualidade x energia com a fronteira de Pareto por tarefa
  e7_gus_perfis.png          GUS do vencedor e do melhor baseline em cada perfil

Notas de método:
- Custo = energia x tarifa (sem API, sem amortização de hardware). Por isso Ĉ = Ê depois da
  normalização: no GUS, o peso efetivo da energia é b + c. Declarado como limitação.
- Q do GUS: a métrica automática de cada tarefa (a mesma das E4–E6). No texto formal, a tabela
  e7_gus_texto_formal_humano repete o cálculo com a rubrica humana, que é a métrica definida no protocolo.
- O bootstrap reamostra itens (mesmos índices para todas as configurações da tarefa, ou seja, pareado),
  recalcula Q e mantém energia, custo e latência fixos por configuração.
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
sys.path.insert(0, str(RAIZ / "scripts"))
import gerar_tabelas_e4 as e4  # noqa: E402
import gerar_tabelas_e5 as e5  # noqa: E402

TAB, FIG, NOMES, CFG = e4.TAB, e4.FIG, e4.NOMES, e4.CFG
GUS = yaml.safe_load((RAIZ / "configs" / "gus-perfis.yaml").read_text(encoding="utf-8"))
CENARIOS = ["zero_shot", "few_shot", "rag", "lora"]
e5.CENARIOS = CENARIOS
BASE = e4.BASELINE
EF = CFG["eficiencia"]
TARIFA = EF["custo"]["tarifa_eletrica_brl_kwh"]["valor"]
PTAX = EF["custo"]["cotacao_usd_brl"]["valor"]
PUE = EF["agua"]["pue"]
WUE_BAIXO = EF["agua"]["wue_fonte_l_kwh"]["valor"]
WUE_ALTO = EF["agua"]["wue_fonte_alto_l_kwh"]["valor"]
CHAVE = ["tarefa", "modelo", "cenario"]


# ---------- Eficiência ----------
def tabela_eficiencia(runs: pd.DataFrame) -> pd.DataFrame:
    t = e4.tabela_qualidade(runs)[CHAVE[:1] + ["cenario", "modelo", "Q_media", "Q_dp", "formato_ok", "schema_ok",
                                               "latencia_ms", "wh_por_item"]]
    kwh_1k = t.wh_por_item                      # Wh por item x 1.000 itens = kWh por 1.000 respostas
    t["kwh_1k"] = kwh_1k.round(4)
    t["custo_brl_1k"] = (kwh_1k * TARIFA).round(4)
    t["custo_usd_1k"] = (kwh_1k * TARIFA / PTAX).round(4)
    t["agua_l_1k_baixo"] = (kwh_1k * PUE * WUE_BAIXO).round(3)
    t["agua_l_1k_alto"] = (kwh_1k * PUE * WUE_ALTO).round(2)
    return t[CHAVE + [c for c in t.columns if c not in CHAVE]].sort_values(CHAVE).reset_index(drop=True)


def tabela_totais(runs: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for nome, sub in [("matriz completa (144 rodadas)", runs)] + [(f"cenário {c}", runs[runs.cenario == c])
                                                                  for c in CENARIOS]:
        kwh = sub.energia_kwh.sum()
        linhas.append({"item": nome, "respostas": int(sub.n_itens.sum()), "energia_wh": round(kwh * 1000, 2),
                       "custo_brl": round(kwh * TARIFA, 4), "custo_usd": round(kwh * TARIFA / PTAX, 4),
                       "agua_l_baixo": round(kwh * PUE * WUE_BAIXO, 4), "agua_l_alto": round(kwh * PUE * WUE_ALTO, 3),
                       "observacao": "rodadas na máquina de referência (RTX 3060 12 GB)"})
    lora = sum(json.loads(p.read_text(encoding="utf-8"))["energia_treino_kwh"]
               for p in (RAIZ / "resultados" / "lora").glob("treino-*.json"))
    linhas.append({"item": "custo único: treino QLoRA (3 adaptadores)", "respostas": 0, "energia_wh": round(lora * 1000, 2),
                   "custo_brl": round(lora * TARIFA, 4), "custo_usd": round(lora * TARIFA / PTAX, 4),
                   "agua_l_baixo": round(lora * PUE * WUE_BAIXO, 4), "agua_l_alto": round(lora * PUE * WUE_ALTO, 3),
                   "observacao": "Colab (Tesla T4); energia não comparável à das rodadas; tarifa local aplicada só como referência"})
    man = RAIZ / "dados" / "splits" / "treino_manifesto.json"
    if man.exists():
        wh = json.loads(man.read_text(encoding="utf-8")).get("energia_geracao_wh")
        if isinstance(wh, (int, float)):
            linhas.append({"item": "custo único: destilação do treino (7B)", "respostas": 200, "energia_wh": round(wh, 2),
                           "custo_brl": round(wh / 1000 * TARIFA, 4), "custo_usd": round(wh / 1000 * TARIFA / PTAX, 4),
                           "agua_l_baixo": round(wh / 1000 * PUE * WUE_BAIXO, 4),
                           "agua_l_alto": round(wh / 1000 * PUE * WUE_ALTO, 3),
                           "observacao": "notebook de desenvolvimento (RTX 3060 6 GB); não comparável"})
    return pd.DataFrame(linhas)


# ---------- GUS ----------
def minmax(s: pd.Series) -> pd.Series:
    amp = s.max() - s.min()
    return (s - s.min()) / amp if amp > 0 else s * 0.0


def normalizar(ef: pd.DataFrame) -> pd.DataFrame:
    d = ef[CHAVE + ["Q_media", "wh_por_item", "custo_brl_1k", "latencia_ms"]].copy()
    for col, nome in (("wh_por_item", "E_norm"), ("custo_brl_1k", "C_norm"), ("latencia_ms", "L_norm")):
        d[nome] = d.groupby("tarefa")[col].transform(minmax)
    return d


def gus(q, e, c, l, p: dict):
    return p["a"] * q - p["b"] * e - p["c"] * c - p["d"] * l


def tabela_gus(norm: pd.DataFrame) -> pd.DataFrame:
    t = norm[CHAVE + ["Q_media", "E_norm", "C_norm", "L_norm"]].copy()
    for perfil, p in GUS["perfis"].items():
        t[f"gus_{perfil}"] = gus(t.Q_media, t.E_norm, t.C_norm, t.L_norm, p).round(4)
        t[f"rank_{perfil}"] = t.groupby("tarefa")[f"gus_{perfil}"].rank(ascending=False, method="min").astype(int)
    return t.round(4).sort_values(CHAVE).reset_index(drop=True)


def tabela_vencedores(tg: pd.DataFrame) -> pd.DataFrame:
    linhas = []
    for perfil in GUS["perfis"]:
        col = f"gus_{perfil}"
        for tarefa, sub in tg.groupby("tarefa"):
            top = sub.loc[sub[col].idxmax()]
            base = sub[sub.modelo == BASE].sort_values(col, ascending=False).iloc[0]
            slm = sub[sub.modelo != BASE].sort_values(col, ascending=False).iloc[0]
            linhas.append({"perfil": perfil, "tarefa": tarefa, "vencedor": f"{top.modelo} · {top.cenario}",
                           "gus_vencedor": top[col], "melhor_slm": f"{slm.modelo} · {slm.cenario}",
                           "gus_melhor_slm": slm[col], "melhor_baseline": f"{base.modelo} · {base.cenario}",
                           "gus_melhor_baseline": base[col], "slm_vence_baseline": bool(slm[col] > base[col])})
    return pd.DataFrame(linhas)


def pesos_variados(p: dict, chave: str, delta: float) -> dict | None:
    novo = min(1.0, max(0.0, p[chave] + delta))
    if abs(novo - p[chave]) < 1e-12:
        return None
    resto = 1.0 - novo
    outros = {k: v for k, v in p.items() if k != chave}
    soma = sum(outros.values())
    return {chave: novo, **{k: (v / soma * resto if soma > 0 else resto / len(outros)) for k, v in outros.items()}}


def tabela_sensibilidade(norm: pd.DataFrame) -> pd.DataFrame:
    delta = GUS["sensibilidade"]["delta"]
    linhas = []
    for perfil, p in GUS["perfis"].items():
        p = {k: p[k] for k in ("a", "b", "c", "d")}
        orig = {t: sub.loc[gus(sub.Q_media, sub.E_norm, sub.C_norm, sub.L_norm, p).idxmax()]
                for t, sub in norm.groupby("tarefa")}
        for chave in ("a", "b", "c", "d"):
            for sinal in (+1, -1):
                pv = pesos_variados(p, chave, sinal * delta)
                if pv is None:
                    continue
                for tarefa, sub in norm.groupby("tarefa"):
                    top = sub.loc[gus(sub.Q_media, sub.E_norm, sub.C_norm, sub.L_norm, pv).idxmax()]
                    o = orig[tarefa]
                    linhas.append({"perfil": perfil, "peso": chave, "delta": round(sinal * delta, 2),
                                   "pesos": " ".join(f"{k}={pv[k]:.3f}" for k in ("a", "b", "c", "d")),
                                   "tarefa": tarefa, "vencedor_original": f"{o.modelo} · {o.cenario}",
                                   "vencedor_variado": f"{top.modelo} · {top.cenario}",
                                   "mudou": bool((top.modelo, top.cenario) != (o.modelo, o.cenario))})
    return pd.DataFrame(linhas)


# ---------- Bootstrap ----------
def q_boot(itens: pd.DataFrame, n_boot: int, seed: int) -> dict:
    """Para cada tarefa: ids, configurações e matriz (n_boot x n_config) de Q reamostrado (pareado)."""
    rng = np.random.default_rng(seed)
    saida = {}
    for tarefa, sub in itens.groupby("tarefa"):
        ids = sorted(sub.id.unique())
        configs = sorted({(m, c) for m, c in zip(sub.modelo, sub.cenario)})
        tabs = {cfg: e4._tabular(sub[(sub.modelo == cfg[0]) & (sub.cenario == cfg[1])], ids, tarefa) for cfg in configs}
        idxs = rng.integers(0, len(ids), (n_boot, len(ids)))
        mat = np.empty((n_boot, len(configs)))
        for j, cfg in enumerate(configs):
            if tarefa == "classificacao_tematica":
                mat[:, j] = [e4._q_amostra_np(tabs[cfg], idx, tarefa) for idx in idxs]
            else:
                mat[:, j] = tabs[cfg]["q"][idxs].mean(axis=1)
        pontual = np.array([e4._q_amostra_np(tabs[cfg], np.arange(len(ids)), tarefa) for cfg in configs])
        saida[tarefa] = {"configs": configs, "boot": mat, "pontual": pontual, "ids": ids, "tabs": tabs}
    return saida


def tabela_gus_ic(norm: pd.DataFrame, qb: dict) -> pd.DataFrame:
    linhas = []
    for tarefa, b in qb.items():
        sub = norm[norm.tarefa == tarefa].set_index(["modelo", "cenario"]).loc[b["configs"]]
        for perfil, p in GUS["perfis"].items():
            pena = (p["b"] * sub.E_norm + p["c"] * sub.C_norm + p["d"] * sub.L_norm).to_numpy()
            g = p["a"] * b["boot"] - pena                      # n_boot x n_config
            prob_top = np.bincount(g.argmax(axis=1), minlength=len(b["configs"])) / len(g)
            lo, hi = np.percentile(g, [2.5, 97.5], axis=0)
            for j, (m, c) in enumerate(b["configs"]):
                linhas.append({"perfil": perfil, "tarefa": tarefa, "modelo": m, "cenario": c,
                               "gus": round(p["a"] * b["pontual"][j] - pena[j], 4),
                               "ic95_inf": round(lo[j], 4), "ic95_sup": round(hi[j], 4),
                               "prob_ser_1o": round(float(prob_top[j]), 3)})
    t = pd.DataFrame(linhas)
    return t.sort_values(["perfil", "tarefa", "gus"], ascending=[True, True, False]).reset_index(drop=True)


# ---------- H1 ----------
def tabela_h1(ef: pd.DataFrame, itens: pd.DataFrame, qb: dict) -> pd.DataFrame:
    linhas = []
    for tarefa, b in qb.items():
        sub = ef[ef.tarefa == tarefa]
        base = sub[sub.modelo == BASE].sort_values("Q_media", ascending=False).iloc[0]
        slm = sub[sub.modelo != BASE].sort_values("Q_media", ascending=False).iloc[0]
        jb = b["configs"].index((base.modelo, base.cenario))
        js = b["configs"].index((slm.modelo, slm.cenario))
        ok = b["boot"][:, jb] > 0
        razoes = b["boot"][ok, js] / b["boot"][ok, jb]
        lo, hi = np.percentile(razoes, [2.5, 97.5])
        razao = b["pontual"][js] / b["pontual"][jb]
        qi = itens[itens.tarefa == tarefa].groupby(["modelo", "cenario", "id"]).q.mean()
        a, c = qi.loc[(slm.modelo, slm.cenario)], qi.loc[(base.modelo, base.cenario)]
        try:
            p = wilcoxon(a, c, zero_method="zsplit").pvalue if (a != c).any() else 1.0
        except ValueError:
            p = 1.0
        linhas.append({"tarefa": tarefa, "melhor_slm": f"{slm.modelo} · {slm.cenario}",
                       "melhor_baseline": f"{base.modelo} · {base.cenario}",
                       "Q_slm": round(slm.Q_media, 3), "Q_baseline": round(base.Q_media, 3),
                       "razao_Q": round(razao, 3), "ic95_inf": round(lo, 3), "ic95_sup": round(hi, 3),
                       "p_wilcoxon": round(float(p), 4),
                       "razao_energia": round(slm.wh_por_item / base.wh_por_item, 3),
                       "razao_latencia": round(slm.latencia_ms / base.latencia_ms, 3),
                       "razao_custo": round(slm.custo_brl_1k / base.custo_brl_1k, 3),
                       "razao_agua": round(slm.agua_l_1k_baixo / base.agua_l_1k_baixo, 3),
                       "Q_90pct_pontual": bool(razao >= 0.9), "Q_90pct_ic95": bool(lo >= 0.9),
                       "mais_eficiente": bool(slm.wh_por_item < base.wh_por_item)})
    t = pd.DataFrame(linhas)
    t["p_holm"] = e5.holm(t.p_wilcoxon).round(4)
    t["h1_pontual"] = t.Q_90pct_pontual & t.mais_eficiente
    return t


def tabela_texto_formal_humano(ef: pd.DataFrame) -> pd.DataFrame | None:
    arq = TAB / "e6_avaliacao_humana.csv"
    if not arq.exists():
        return None
    h = pd.read_csv(arq)
    h = h[h.tarefa == "texto_formal"][["modelo", "cenario", "rubrica_norm"]]
    d = ef[ef.tarefa == "texto_formal"].merge(h, on=["modelo", "cenario"])
    d["Q_media"] = d.rubrica_norm
    n = normalizar(d)
    t = n[CHAVE + ["Q_media", "E_norm", "C_norm", "L_norm"]].rename(columns={"Q_media": "Q_rubrica_humana"})
    for perfil, p in GUS["perfis"].items():
        t[f"gus_{perfil}"] = gus(t.Q_rubrica_humana, t.E_norm, t.C_norm, t.L_norm, p).round(4)
    t["observacao"] = "normalização min-max só entre as 3 configurações avaliadas por humanos"
    return t.round(4)


# ---------- Figuras ----------
def pareto(sub: pd.DataFrame) -> pd.Series:
    """Não dominada: nenhuma outra configuração tem Q >= e energia <=, com uma das duas estrita."""
    flags = []
    for _, r in sub.iterrows():
        dom = ((sub.Q_media >= r.Q_media) & (sub.wh_por_item <= r.wh_por_item) &
               ((sub.Q_media > r.Q_media) | (sub.wh_por_item < r.wh_por_item))).any()
        flags.append(not dom)
    return pd.Series(flags, index=sub.index)


def figuras(ef: pd.DataFrame, venc: pd.DataFrame) -> None:
    tarefas = sorted(ef.tarefa.unique())
    modelos = [m for m in NOMES if m in set(ef.modelo)]
    cores = dict(zip(modelos, plt.rcParams["axes.prop_cycle"].by_key()["color"]))
    marc = {"zero_shot": "o", "few_shot": "^", "rag": "s", "lora": "D"}
    fig, eixos = plt.subplots(1, len(tarefas), figsize=(4.6 * len(tarefas), 4.2))
    for ax, tarefa in zip(eixos, tarefas):
        sub = ef[ef.tarefa == tarefa]
        for _, r in sub.iterrows():
            ax.scatter(r.wh_por_item, r.Q_media, color=cores[r.modelo], marker=marc[r.cenario], s=48,
                       edgecolor="black" if r.pareto else "none", linewidth=1.0)
        f = sub[sub.pareto].sort_values("wh_por_item")
        ax.step(f.wh_por_item, f.Q_media, where="post", color="grey", linestyle="--", linewidth=1)
        ax.set_title(tarefa, fontsize=10)
        ax.set_xlabel("Energia por item (Wh)")
        ax.set_ylim(0, 1.05)
    eixos[0].set_ylabel("Q (média nas 3 seeds)")
    alcas = [plt.Line2D([], [], color=cores[m], marker="o", linestyle="", label=NOMES[m]) for m in modelos]
    alcas += [plt.Line2D([], [], color="grey", marker=marc[c], linestyle="", label=c.replace("_", "-")) for c in CENARIOS]
    alcas += [plt.Line2D([], [], color="grey", linestyle="--", label="fronteira de Pareto")]
    fig.legend(handles=alcas, loc="lower center", ncol=8, fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    fig.savefig(FIG / "e7_pareto.png", dpi=150)
    plt.close(fig)

    perfis = list(GUS["perfis"])
    fig, eixos = plt.subplots(1, len(perfis), figsize=(4.8 * len(perfis), 3.8), sharey=True)
    for ax, perfil in zip(eixos, perfis):
        v = venc[venc.perfil == perfil].sort_values("tarefa")
        x = np.arange(len(v))
        ax.bar(x - 0.2, v.gus_melhor_slm, 0.4, label="melhor SLM")
        ax.bar(x + 0.2, v.gus_melhor_baseline, 0.4, label="melhor Qwen2.5-7B")
        ax.set_xticks(x, [t.replace("_", "\n") for t in v.tarefa], fontsize=8)
        ax.axhline(0, color="black", linewidth=0.6)
        ax.set_title(f"perfil: {perfil}", fontsize=10)
    eixos[0].set_ylabel("GUS")
    eixos[-1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "e7_gus_perfis.png", dpi=150)
    plt.close(fig)


def main() -> None:
    TAB.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    for perfil, p in GUS["perfis"].items():
        if abs(sum(p[k] for k in ("a", "b", "c", "d")) - 1) > 1e-9:
            raise SystemExit(f"pesos do perfil {perfil} não somam 1")
    runs, itens = e5.carregar()
    if len(runs) != 144:
        print(f"atenção: {len(runs)} rodadas ok no runs.csv (esperado 144)")
    ef = tabela_eficiencia(runs)
    ef["pareto"] = ef.groupby("tarefa", group_keys=False).apply(pareto)
    e4.salvar(ef, "e7_eficiencia")
    e4.salvar(tabela_totais(runs), "e7_totais")
    norm = normalizar(ef)
    tg = tabela_gus(norm)
    e4.salvar(tg, "e7_gus")
    venc = tabela_vencedores(tg)
    e4.salvar(venc, "e7_gus_vencedores")
    e4.salvar(tabela_sensibilidade(norm), "e7_sensibilidade")
    rep = CFG["reprodutibilidade"]
    qb = q_boot(itens, rep["bootstrap_reamostragens"], rep["bootstrap_seed"])
    e4.salvar(tabela_gus_ic(norm, qb), "e7_gus_ic95")
    e4.salvar(tabela_h1(ef, itens, qb), "e7_h1")
    th = tabela_texto_formal_humano(ef)
    if th is not None:
        e4.salvar(th, "e7_gus_texto_formal_humano")
    figuras(ef, venc)
    print(f"rodadas: {len(runs)}; tarifa R$ {TARIFA}/kWh, PTAX {PTAX}, água {WUE_BAIXO}–{WUE_ALTO} L/kWh")
    print("tabelas em resultados/tabelas/e7_*, figuras em resultados/figuras/e7_*")


if __name__ == "__main__":
    main()
